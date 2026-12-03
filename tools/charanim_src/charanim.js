/* [CHARANIM] 角色序列帧动画（Godot 4.4.1 烘焙）· 第一版只有全能土豆 balanced（不戴帽 base / 戴熟练度帽 hat4）
 * 五套：idle 待机（选角卡片 + 局内站立）、walk 走路、hit 受击、death 死亡（局内 / 联机倒地 / 失败结算）、victory 胜利（胜利结算）。
 * 图集在骨骼 384 空间里画：沿用 PotatoGameRig 原来的 base 矩阵（朝向翻转、缩放、受击着色缓冲都不变），
 * 并且每帧把 Godot 导出的骨骼世界矩阵写回 rig.bones[*].world，装备/帽子/武器环挂点跟着动。
 * 不加任何联机字段：全部从现有的 moving / walkPhase / hitFlash / 倒地时间推算。
 * 回退：?charanim=0 全关；图集没加载好或加载失败、冲刺 / 蓄力 / 大招 / 复活动作期间 → 原来的程序骨骼。
 * 档位：特效「低」或 DPR<1.5 → 1x 图集，其余 2x。?charanimscale=1x|2x 测试用。
 */
(function (G) {
  'use strict';
  const TAU = Math.PI * 2;
  let Q; try { Q = new URLSearchParams(location.search); } catch (e) { Q = { get: () => null }; }
  const BASE = (function () {
    const s = document.currentScript && document.currentScript.src;
    return s ? s.replace(/[^/]+(\?.*)?$/, '') : 'charanim/';
  })();
  const HEROES = { balanced: true };
  const CLIPS = ['idle', 'walk', 'hit', 'death', 'victory'];
  const CA = {
    on: Q.get('charanim') !== '0', v: 1, packs: Object.create(null), err: [],
    stats: { baked: 0, fallback: 0, loads: 0, fails: 0, sel: 0, end: 0 },
    hatFn: null, qualityFn: null, pending: null, _dead0: 0
  };
  G.CharAnim = CA;

  CA.bind = function (o) { if (o.hat) CA.hatFn = o.hat; if (o.quality) CA.qualityFn = o.quality; };
  function quality() {
    try { if (CA.qualityFn) return CA.qualityFn(); } catch (e) {}
    try { return localStorage.getItem('tudou_vfx_quality_v1') || 'high'; } catch (e) { return 'high'; }
  }
  function scaleKey() {
    const f = Q.get('charanimscale'); if (f === '1x' || f === '2x') return f;
    const dpr = G.devicePixelRatio || 1;
    return (quality() === 'low' || dpr < 1.5) ? '1x' : '2x';
  }
  CA.scaleKey = scaleKey;

  function loadImg(url) {
    // 加载后转成 ImageBitmap：提前解码好，避免局内第一次 drawImage 时同步解码卡顿（实测首轮渲染尖刺）
    return new Promise((res, rej) => {
      const im = new Image();
      im.onload = () => {
        if (typeof createImageBitmap !== 'function') return res(im);
        createImageBitmap(im).then(bm => res(bm), () => res(im));
      };
      im.onerror = () => rej(new Error('img ' + url)); im.src = url;
    });
  }
  function loadPack(cid, variant, sk) {
    const key = cid + '|' + variant + '|' + sk;
    if (CA.packs[key]) return CA.packs[key];
    const P = CA.packs[key] = { key, cid, variant, sk, state: 'loading', json: null, imgs: {}, mats: {} };
    CA.stats.loads++;
    const dir = BASE + cid + '/' + variant + '/';
    P.promise = fetch(dir + 'anim.json').then(r => { if (!r.ok) throw new Error('anim.json ' + r.status); return r.json(); })
      .then(js => {
        P.json = js;
        return Promise.all(CLIPS.map(c => {
          const f = js.clips[c].sheets[sk].file;
          return loadImg(dir + f + '.webp').catch(() => loadImg(dir + f + '.png')).then(im => { P.imgs[c] = im; });
        }));
      })
      .then(() => {
        P.state = 'ready';
        // 换档后释放另一档（省内存），同一英雄同一造型只留一档
        for (const k in CA.packs) { const o = CA.packs[k]; if (o !== P && o.cid === cid && o.variant === variant && o.state === 'ready') delete CA.packs[k]; }
      })
      .catch(e => { P.state = 'error'; CA.stats.fails++; CA.err.push(key + ': ' + e.message); console.warn('[CHARANIM]', key, e); });
    return P;
  }
  // 当前档没好就先用另一档（已加载的），都没有返回 null → 回退原骨骼
  function pack(cid, variant) {
    if (!CA.on || !HEROES[cid]) return null;
    const sk = scaleKey();
    const P = loadPack(cid, variant, sk);
    if (P.state === 'ready') return P;
    const o = CA.packs[cid + '|' + variant + '|' + (sk === '2x' ? '1x' : '2x')];
    return (o && o.state === 'ready') ? o : null;
  }
  function variantOf(cid, st) {
    let want = false;
    if (st && st.hat4 !== undefined) want = !!st.hat4;
    else { try { want = !!(CA.hatFn && CA.hatFn(cid)); } catch (e) {} }
    return want ? 'hat4' : 'base';
  }
  CA.has = function (cid, st) { return !!pack(cid, variantOf(cid, st)); };
  CA.preload = function () { if (!CA.on) return; for (const cid in HEROES) { loadPack(cid, variantOf(cid, null), scaleKey()); } };

  function frameAt(c, tSec) {
    const n = c.frames;
    let f = Math.floor(Math.max(0, tSec) * c.fps + 1e-6);
    if (c.loop) { const lf = Math.max(0, c.loopFrom || 0); if (f >= n) f = lf + ((f - lf) % (n - lf)); }
    else if (f > n - 1) f = n - 1;
    return f;
  }
  CA.frameAt = frameAt;

  // 局内选帧：返回 null = 用原来的程序骨骼
  CA.route = function (cid, st) {
    if (!CA.on || !HEROES[cid] || !st) return null;
    if (!st.caClip) {
      if ((st.dashTime || 0) > 0 || (st.chargeP || 0) > 0 || (st.ultLift || 0) > 0) { CA.stats.fallback++; return null; }
      if (typeof st.poseFn === 'function') { CA.stats.fallback++; return null; } // 复活 / 祈祷等专用动作
    }
    if (st.caDead === false) CA._dead0 = 0; // 只有本机玩家的 st 带 caDead（true/false）
    const variant = variantOf(cid, st);
    const P = pack(cid, variant);
    if (!P) { CA.stats.fallback++; return null; }
    const C = P.json.clips;
    let clip, frame;
    if (st.caClip) { clip = st.caClip; frame = frameAt(C[clip], st.caT || 0); }
    else if (st.caDead) {
      const now = performance.now();
      if (!CA._dead0) CA._dead0 = now;
      clip = 'death'; frame = frameAt(C.death, (now - CA._dead0) / 1000);
    } else if ((st.hitFlash || 0) > 0) {
      clip = 'hit'; frame = Math.min(C.hit.frames - 1, Math.floor((1 - Math.min(1, st.hitFlash / 0.22)) * C.hit.frames));
    } else if (st.moving) {
      const ph = ((st.walkPhase || 0) % TAU + TAU) % TAU;
      clip = 'walk'; frame = Math.min(C.walk.frames - 1, Math.floor(ph / TAU * C.walk.frames));
    } else {
      clip = 'idle'; frame = frameAt(C.idle, (st.t || 0) + (st.caSeed || 0));
    }
    // 闪白帧（受击 / 死亡开头 3 帧）不再叠红色受击着色，让白闪看得见
    const noTint = (clip === 'hit' || clip === 'death') && frame <= 2;
    return { cid, variant, clip, frame, P, noTint };
  };
  CA.resetDead = function () { CA._dead0 = 0; };

  function frameMats(P, clip, f) {
    const k = clip + f;
    let m = P.mats[k];
    if (!m) {
      m = {}; const b = P.json.clips[clip].bones[f];
      for (const n in b) m[n] = new DOMMatrix(b[n]);
      P.mats[k] = m;
    }
    return m;
  }
  function blit(ctx, P, clip, f) {
    const c = P.json.clips[clip], sh = c.sheets[P.sk], im = P.imgs[clip];
    const cw = sh.cell[0], ch = sh.cell[1], pad = sh.pad;
    const sx = (f % sh.cols) * (cw + 2 * pad) + pad, sy = Math.floor(f / sh.cols) * (ch + 2 * pad) + pad;
    ctx.drawImage(im, sx, sy, cw, ch, c.rect[0], c.rect[1], sh.src[0], sh.src[1]);
  }

  // 给 PotatoRig 实例打补丁：armed 时 solve 写入烘焙骨骼矩阵，draw 改成画一帧图集
  function patchRig(rig, variant) {
    if (!rig || rig.__ca) return;
    rig.__ca = variant;
    const proto = Object.getPrototypeOf(rig);
    rig.solve = function () {
      proto.solve.call(this);
      const p = CA.pending;
      if (!p || p.variant !== this.__ca) return;
      const m = frameMats(p.P, p.clip, p.frame);
      for (const n in m) if (this.bones[n]) this.bones[n].world = m[n];
    };
    rig.draw = function (ctx, base) {
      const p = CA.pending;
      if (!p || p.variant !== this.__ca) return proto.draw.call(this, ctx, base);
      this.solve();
      ctx.setTransform(base);
      ctx.globalAlpha = 1;
      blit(ctx, p.P, p.clip, p.frame);
      CA.stats.baked++;
    };
  }
  CA.arm = function (sel) {
    const R = G.PotatoGameRig; if (!R || !R.rigs) return;
    patchRig(R.rigs[sel.cid], 'base');
    patchRig(R.rigs[sel.cid + '#hat4'], 'hat4');
    CA.pending = sel;
  };
  CA.disarm = function () { CA.pending = null; };

  // 直接画一帧（选角卡片 / 结算画面用）：骨骼空间 (192,192) 落在 (x,y)，384 → size
  CA.drawClip = function (ctx, P, clip, f, x, y, size, facing) {
    const s = size / 384;
    ctx.save();
    ctx.translate(x, y); ctx.scale((facing || 1) * s, s); ctx.translate(-192, -192);
    blit(ctx, P, clip, f);
    ctx.restore();
  };

  // ---------- 选角卡片：全能土豆头像换成待机动画 ----------
  const sel = new Set();
  let selRaf = 0, selT0 = 0;
  CA.decorateSelect = function (grid, ids) {
    if (!CA.on || !grid) return;
    const cards = grid.querySelectorAll('.char-card');
    ids.forEach((cid, i) => {
      if (!HEROES[cid]) return;
      const av = cards[i] && cards[i].querySelector('.char-avatar');
      const im = av && av.querySelector('img');
      if (!im) return;
      let cv = av.querySelector('canvas.ca-idle');
      if (!cv) {
        cv = document.createElement('canvas'); cv.className = 'ca-idle';
        cv.style.cssText = 'position:absolute;pointer-events:none;display:none;';
        if (getComputedStyle(av).position === 'static') av.style.position = 'relative';
        av.appendChild(cv);
      }
      sel.add({ cv, im, cid });
    });
    if (!selRaf) { selT0 = selT0 || performance.now(); selRaf = requestAnimationFrame(selTick); }
  };
  function selTick(now) {
    selRaf = 0;
    for (const o of sel) {
      if (!o.cv.isConnected) { sel.delete(o); continue; }
      const P = pack(o.cid, variantOf(o.cid, null));
      if (!P) { o.cv.style.display = 'none'; o.im.style.visibility = ''; continue; }
      const w = o.im.offsetWidth, h = o.im.offsetHeight;
      if (!w || !h) continue;
      const dpr = Math.min(3, G.devicePixelRatio || 1);
      const bw = Math.round(w * dpr), bh = Math.round(h * dpr);
      if (o.cv.width !== bw || o.cv.height !== bh) { o.cv.width = bw; o.cv.height = bh; }
      const st = o.cv.style;
      const L = o.im.offsetLeft + 'px', T = o.im.offsetTop + 'px';
      if (st.left !== L) st.left = L; if (st.top !== T) st.top = T;
      if (st.width !== w + 'px') { st.width = w + 'px'; st.height = h + 'px'; }
      if (st.display !== 'block') { st.display = 'block'; o.im.style.visibility = 'hidden'; }
      const g = o.cv.getContext('2d');
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, bw, bh);
      const f = frameAt(P.json.clips.idle, (now - selT0) / 1000);
      // 与原立绘同一取景：骨骼 384 空间画满头像框
      CA.drawClip(g, P, 'idle', f, bw / 2, bh / 2, bw, 1);
      CA.stats.sel++;
    }
    if (sel.size) selRaf = requestAnimationFrame(selTick);
  }

  // ---------- 结算画面：胜利 = victory（跳起空翻 → 举枪循环），失败 = death（倒地定格） ----------
  function hookEndPose() {
    const AU = G.AnimUpgrade;
    if (!AU || AU.__ca || typeof AU._drawEndPose !== 'function') return !!(AU && AU.__ca);
    AU.__ca = 1;
    const orig = AU._drawEndPose;
    AU._drawEndPose = function (c) {
      let game = null; try { game = this.game(); } catch (e) {}
      const cid = (game && game.char && game.char.id) || 'balanced';
      const P = (CA.on && HEROES[cid]) ? pack(cid, variantOf(cid, null)) : null;
      if (!P) return orig.call(this, c);
      const ctx = c.getContext('2d');
      const w = c.width, h = c.height, t = this._endT || 0, win = !!this._endWin;
      ctx.clearRect(0, 0, w, h);
      ctx.save();
      ctx.translate(w / 2, h * 0.72);
      ctx.fillStyle = 'rgba(0,0,0,0.35)';
      ctx.beginPath(); ctx.ellipse(0, 8, 36, 12, 0, 0, Math.PI * 2); ctx.fill();
      const size = 92, clip = win ? 'victory' : 'death';
      const f = frameAt(P.json.clips[clip], t);
      // 脚底（骨骼 y≈348）踩在影子上
      CA.drawClip(ctx, P, clip, f, 0, 8 - (348 - 192) * size / 384, size, 1);
      ctx.restore();
      ctx.font = '800 15px PotatoSans, "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.lineWidth = 4; ctx.strokeStyle = '#141118';
      ctx.fillStyle = win ? '#fde047' : '#fda4af';
      const cap = win ? '闪亮登场！' : '下回一定……';
      ctx.strokeText(cap, w / 2, 22);
      ctx.fillText(cap, w / 2, 22);
      CA.stats.end++;
    };
    return true;
  }
  CA.hookEndPose = hookEndPose;

  function init() { hookEndPose(); CA.preload(); }
  if (CA.on) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
    G.addEventListener && G.addEventListener('load', hookEndPose);
  }
})(typeof window !== 'undefined' ? window : globalThis);
