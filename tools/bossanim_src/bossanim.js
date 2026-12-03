  // ===== [BOSSANIM] Boss / 精英关键动作（Godot 烘焙序列帧）：出场、蓄力、大招前摇地面危险范围 =====
  // 只改绘制：不改数值、冷却、发射时机、判定、快照字段。前摇 = 原技能“下一发之前”的最后 wind 秒，结束那一帧就是原来开火那一帧。
  // 房主/单人：直接读 en.aiTimer（只读）+ 本帧瞄准点 en._baTx/_baTy（update 里记录，不参与逻辑）。
  // 客机：从已有快照推算——w（波次）推出场，eb（敌弹）在怪身边成批出现 = 开火，按原冷却预测下一发；方向取最近的活着的玩家。
  // 「特效：高/低」：高 = 2x 图集 + 怒吼；低 = 1x 图集、不播怒吼。地面危险范围两档都画。?bossanim=0 或 ?vfx=0 关闭，素材加载失败自动回退原版。
  const BOSSANIM = (function () {
    let off = false, forceQ = null, noSlice = false, diag = ''; // diag：测试用 nolanes / nobody
    try { const q = new URLSearchParams(location.search); off = q.get('bossanim') === '0' || q.get('vfx') === '0'; const f = q.get('bossanimq'); if (f === '1x' || f === '2x') forceQ = f; if (q.get('bossanimslice') === '0') noSlice = true; diag = q.get('bossanimdiag') || ''; } catch (e) {}
    const BASE = 'bossanim/';
    // 与 update() 的「Enemy AI & movement」一一对应（只读）
    const CFG = {
      boss_mid: { period: 2.1, wind: 0.70, step: 0.26, lane: 380, laneW: 26, zoneR: 78, fall: 0.42, dropH: 560, minHit: 4, near: 34, intro: 'boss' },
      inferno:  { period: 2.4, wind: 0.60, spreads: [-0.28, 0, 0.28], range: 440, lane: 290, laneW: 24, zoneR: 46, fall: 0.30, dropH: 380, minHit: 2, near: 26, intro: 'elite' }
    };
    const st = { ready: false, loading: false, fails: 0, framesDrawn: 0, lanesDrawn: 0, intros: 0, clientFires: 0, hostFires: 0, fallbacks: 0, tintMiss: 0, lanesCulled: 0, lanesCapped: 0, q: '2x' };
    const log = []; function L(k, kind, v) { log.push([Date.now(), k, kind, v == null ? 0 : Math.round(v)]); if (log.length > 96) log.shift(); } // 测试用事件记录（定长）
    let man = null; const img = {}; // key -> ImageBitmap|Image
    let wantQ = '2x';
    function quality() {
      if (forceQ) return forceQ;
      let q = 'high'; try { q = VFX2.quality; } catch (e) {}
      const dpr = window.devicePixelRatio || 1;
      return (q === 'low' || dpr < 1.5) ? '1x' : '2x';
    }
    function hiFx() { try { return VFX2.quality !== 'low'; } catch (e) { return true; } }
    function loadImg(src) {
      return new Promise((res, rej) => { const im = new Image(); im.onload = () => {
        if (window.createImageBitmap) createImageBitmap(im).then(res, () => res(im)); else res(im); }; im.onerror = () => rej(new Error('img ' + src)); im.src = src; });
    }
    function ensure() {
      if (off || st.loading || st.ready || st.fails > 0) return;
      st.loading = true; wantQ = quality(); st.q = wantQ;
      fetch(BASE + 'bossanim.json').then(r => { if (!r.ok) throw new Error('manifest ' + r.status); return r.json(); }).then(m => {
        man = m; const jobs = [];
        for (const id in m.enemies) for (const c in m.enemies[id].clips) {
          const k = id + '/' + c + (wantQ === '1x' ? '_1x' : '');
          const cl = m.enemies[id].clips[c];
          const cap = wantQ === '2x' ? (CAP2X[id] || 0) : 0;
          jobs.push(loadImg(BASE + k + '.webp').then(b => sliceFrames(b, cl, cap)).then(b => { img[id + '/' + c] = b; }));
        }
        for (const d in m.decal) jobs.push(loadImg(BASE + 'decal/' + d + '.webp').then(b => { img['decal/' + d] = b; }));
        return Promise.all(jobs);
      }).then(() => { st.ready = true; st.loading = false; }).catch(e => { st.fails++; st.loading = false; try { console.warn('[BOSSANIM] fallback', e && e.message); } catch (_) {} });
    }
    // 图集切成每帧一张小位图：大图集（2x 最大 1776×1296）每次取一小块画，手机和无头 Chrome 上都会反复整张上传/采样，
    // worst4 里 2x 的 render 从 2ms 涨到 30ms；切成单帧后每次只碰一张 ≤432px 的小图。失败就退回整张图集。
    // cap：单帧最大边长。熔岩屏幕上约 93 CSS px（DPR2 ≈ 186 设备像素），2x 帧 296px 多一倍像素，切的时候缩到 200，省一半显存/采样。
    function sliceFrames(b, cl, cap) {
      if (noSlice || !window.createImageBitmap) return b;
      const fw = b.width / cl.cols, jobs = [];
      const tw = cap && cap < fw ? cap : 0;
      for (let i = 0; i < cl.n; i++) jobs.push(createImageBitmap(b, (i % cl.cols) * fw, Math.floor(i / cl.cols) * fw, fw, fw, tw ? { resizeWidth: tw, resizeHeight: tw, resizeQuality: 'high' } : undefined));
      return Promise.all(jobs).then(fr => { try { if (b.close) b.close(); } catch (e) {} return { frames: fr, width: b.width, fw: tw || fw }; }, () => b);
    }
    const CAP2X = { inferno: 200 }; // Boss 屏幕上 216 CSS px，2x 432 正好，不缩
    function setQ() { // 切档：换图集
      if (!st.ready) return; const q = quality(); if (q === st.q) return;
      st.ready = false; for (const k in img) { const v = img[k]; try { if (v.frames) v.frames.forEach(f => f.close && f.close()); } catch (e) {} delete img[k]; } for (const cv of tcache.values()) cv.width = cv.height = 0; tcache.clear(); ensure();
    }
    // ---- 帧绘制 ----
    // 受击闪白：按（帧, 颜色）缓存着色结果（颜色只有两三种固定值），不再每次画都走临时画布——
    // 原来每个被打中的精英每帧都要「画进临时画布 → 着色 → 再画回来」，2x 图集下 worst4 的 render 从 2ms 涨到 31ms。
    // 闪白是纯色剪影，用 1x 分辨率缓存就够；LRU 最多 64 张（1x 分辨率，最坏约 12MB）。
    const tcache = new Map(); const TMAX = 64;
    function tinted(sh, id, clip, idx, sx, sy, fw, tint) {
      const k = id + '/' + clip + '/' + idx + '/' + tint;
      let cv = tcache.get(k);
      if (cv) { tcache.delete(k); tcache.set(k, cv); return cv; }
      const w = Math.max(8, Math.ceil(st.q === '2x' ? fw / 2 : fw));
      cv = document.createElement('canvas'); cv.width = w; cv.height = w;
      const c2 = cv.getContext('2d');
      c2.drawImage(sh, sx, sy, fw, fw, 0, 0, w, w);
      c2.globalCompositeOperation = 'source-atop'; c2.fillStyle = tint; c2.fillRect(0, 0, w, w);
      tcache.set(k, cv); st.tintMiss++;
      if (tcache.size > TMAX) { const k0 = tcache.keys().next().value; const c0 = tcache.get(k0); tcache.delete(k0); c0.width = c0.height = 0; }
      return cv;
    }
    function frame(ctx, id, clip, idx, size, tint) {
      if (diag === 'nobody') return false;
      if (diag === 'notint') tint = null;
      const em = man && man.enemies[id]; const sh = img[id + '/' + clip]; if (!em || !sh) return false;
      const c = em.clips[clip]; idx = Math.max(0, Math.min(c.n - 1, idx | 0));
      let src = sh, fw = sh.width / c.cols, sx = (idx % c.cols) * fw, sy = Math.floor(idx / c.cols) * fw;
      if (sh.frames) { src = sh.frames[idx]; fw = sh.fw; sx = 0; sy = 0; }
      const fh = fw;
      const D = size * em.pad;
      if (tint) ctx.drawImage(tinted(src, id, clip, idx, sx, sy, fw, tint), -D / 2, -D / 2, D, D);
      else ctx.drawImage(src, sx, sy, fw, fh, -D / 2, -D / 2, D, D);
      st.framesDrawn++;
      return true;
    }
    // 根据状态选帧：返回 [clip, idx] 或 null（= 原版精灵）
    function pick(S, cfg, now, prog) {
      if (S.landT0 != null) {
        const a = now - S.landT0;
        if (a >= 0 && a < 0.32) return ['land', Math.floor(a / 0.32 * 8)];
        if (hiFx() && a >= 0.32 && a < 0.92 && prog <= 0) return ['roar', Math.floor((a - 0.32) / 0.6 * 10)];
      }
      if (S.relT != null && now - S.relT >= 0 && now - S.relT < 0.24) return ['release', Math.floor((now - S.relT) / 0.24 * 6)];
      if (prog > 0) return ['charge', Math.round(prog * 11)];
      return null;
    }
    // ---- 地面危险范围 ----
    // 地面危险范围：先排队，每帧统一画——只画镜头里的，最多 MAXL 组（Boss 优先，其次快开火的）。
    // 满屏 9–10 只熔岩同时蓄力时，原来每条通道画两层整条贴图，软渲染下 fps 比原版低约 5；
    // 现在每条通道每个像素只画一次（已填满的部分画 fill，没填的部分画 line），并裁掉贴图上下透明边（80 行里只有 13–67 有内容）。
    const laneQ = []; const MAXL = 3; const LY0 = 13 / 80, LY1 = 67 / 80;
    function lanes(ctx, x, y, r, cfg, kind, ang, prog, fanN) {
      if (diag === 'nolanes') return;
      laneQ.push({ x, y, r, cfg, ang, prog, fanN, boss: !cfg.range });
    }
    function viewRect(ctx) {
      try {
        const inv = (W0 || ctx.getTransform()).inverse(); const cw = ctx.canvas.width, ch = ctx.canvas.height;
        let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
        for (const [px, py] of [[0, 0], [cw, 0], [0, ch], [cw, ch]]) { const q = inv.transformPoint({ x: px, y: py }); x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y); x1 = Math.max(x1, q.x); y1 = Math.max(y1, q.y); }
        return [x0, y0, x1, y1];
      } catch (e) { return null; }
    }
    function flushLanes(ctx, px, py) {
      if (!laneQ.length) return;
      const L0 = img['decal/lane_line'], L1 = img['decal/lane_fill'];
      if (!L0 || !L1) { laneQ.length = 0; return; }
      const vr = viewRect(ctx);
      const vis = [];
      for (const q of laneQ) {
        const R = q.cfg.lane + q.r;
        if (vr && (q.x + R < vr[0] || q.x - R > vr[2] || q.y + R < vr[1] || q.y - R > vr[3])) { st.lanesCulled++; continue; }
        q.d = px == null ? 0 : Math.hypot(q.x - px, q.y - py); vis.push(q);
      }
      laneQ.length = 0;
      vis.sort((a, b) => (b.boss - a.boss) || (b.prog - a.prog) || (a.d - b.d));
      if (vis.length > MAXL) st.lanesCapped += vis.length - MAXL;
      const sy0 = L1.height * LY0, sh = L1.height * (LY1 - LY0);
      for (let i = 0; i < vis.length && i < MAXL; i++) {
        const { x, y, r, cfg, ang, prog, fanN } = vis[i];
        const angs = [];
        if (cfg.spreads) for (const sp of cfg.spreads) angs.push(ang + sp);
        else for (let k = -fanN; k <= fanN; k++) angs.push(ang + k * cfg.step);
        const len = cfg.lane, H = cfg.laneW * (80 / 44), start = r * 0.55;
        const dy = -H / 2 + H * LY0, dh = H * (LY1 - LY0);
        const pulse = prog > 0.85 ? (0.75 + 0.25 * Math.sin(prog * 90)) : 1;
        const f = Math.max(0.02, Math.min(1, prog));
        const aLine = Math.min(1, 0.35 + prog * 1.2) * pulse, aFill = (0.55 + 0.45 * prog) * pulse;
        ctx.save(); ctx.translate(x, y);
        for (const a of angs) {
          ctx.save(); ctx.rotate(a);
          if (f < 1) { ctx.globalAlpha = aLine; ctx.drawImage(L0, L0.width * f, sy0, L0.width * (1 - f), sh, start + len * f, dy, len * (1 - f), dh); }
          ctx.globalAlpha = aFill; ctx.drawImage(L1, 0, sy0, L1.width * f, sh, start, dy, len * f, dh);
          ctx.restore();
          st.lanesDrawn++;
        }
        ctx.restore();
      }
    }
    function zone(ctx, x, y, R, p) {
      const Z0 = img['decal/zone_line'], Z1 = img['decal/zone_fill']; if (!Z0 || !Z1) return;
      ctx.save(); ctx.translate(x, y); ctx.scale(1, 0.62);
      ctx.globalAlpha = 0.5 + 0.5 * p; ctx.drawImage(Z0, -R, -R, R * 2, R * 2);
      const r2 = R * Math.max(0.08, p); ctx.globalAlpha = 0.6 + 0.4 * p; ctx.drawImage(Z1, -r2, -r2, r2 * 2, r2 * 2);
      ctx.restore();
    }
    function shadow(ctx, x, y, R, p) {
      ctx.save(); ctx.fillStyle = 'rgba(0,0,0,' + (0.15 + 0.35 * p) + ')';
      ctx.beginPath(); ctx.ellipse(x, y + R * 0.15, R * (0.35 + 0.55 * p), R * (0.14 + 0.2 * p), 0, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    }
    // ---- 房主 / 单人 ----
    const pend = []; // 正在下落的出场（spawn 队列里）
    const air = [];  // 本帧要在怪物之上画的下落身体
    function hostProg(en, cfg) {
      const tmr = en.aiTimer; if (tmr == null) return 0;
      if (cfg.range) { // 熔岩：只有目标在射程（+40 余量）里才会真的开火，不在射程就不摆蓄力、不画通道
        const tx = en._baTx, ty = en._baTy; const d = tx == null ? 1e9 : Math.hypot(tx - en.x, ty - en.y);
        if (d >= cfg.range + 40) return 0; // 原来停在 0.8 帧会让场上每只熔岩一直带着发光大图，满屏时拖帧；也避免“画了通道却不开火”
        if (tmr <= 0) return 1; // 冷却到了、目标在边缘：随时开火
      }
      if (tmr > cfg.wind || tmr <= 0) return 0;
      return 1 - tmr / cfg.wind;
    }
    function hostAng(en) {
      let tx = en._baTx, ty = en._baTy;
      if (tx == null) { const p = game.player; tx = p.x; ty = p.y; }
      return Math.atan2(ty - en.y, tx - en.x);
    }
    function S_of(o, now) { if (!o._ba) o._ba = { born: now, landT0: null, relT: null, lastT: null }; return o._ba; }
    let W0 = null; // 本帧世界坐标变换（含镜头和震屏），drawEnemy 里回到它
    function drawGround(ctx, t) {
      if (off) return;
      try { W0 = ctx.getTransform(); } catch (e) { W0 = null; }
      if (!wrapped) try { wrapAU(); } catch (e) {}
      air.length = 0;
      const es = game.enemies; if (!es) return;
      let need = false;
      for (let i = 0; i < es.length; i++) {
        const en = es[i]; const cfg = CFG[en.kind]; if (!cfg) continue; need = true;
        if (!st.ready) continue;
        const S = S_of(en, t);
        // 开火检测：aiTimer 只会在开火那一帧往上跳
        if (S.lastT != null && en.aiTimer > S.lastT + 0.3) { S.relT = t; st.hostFires++; L('fireH', en.kind); }
        S.lastT = en.aiTimer;
        // 出场：刚从 spawn 队列落地
        if (S.landT0 == null && !S.checked) {
          S.checked = true;
          for (let j = pend.length - 1; j >= 0; j--) { const q = pend[j]; if (q.kind === en.kind && Math.hypot(q.x - en.x, q.y - en.y) < 40 && t - q.t < 0.6) { S.landT0 = t; st.intros++; pend.splice(j, 1); break; } }
        }
        const prog = hostProg(en, cfg);
        en._baBusy = prog > 0 || (S.landT0 != null && t - S.landT0 < 0.92);
        if (prog > 0) {
          const fanN = ((game.diff && game.diff.bossFan) || 2) + 1;
          const show = !cfg.range || (en.aiTimer > 0 ? true : prog >= 1);
          if (show) lanes(ctx, en.x, en.y, en.radius, cfg, en.kind, hostAng(en), Math.min(1, prog), fanN);
        }
      }
      if (st.ready) { const p = game.player; flushLanes(ctx, p && p.x, p && p.y); } else laneQ.length = 0;
      if (need) ensure();
      for (let j = pend.length - 1; j >= 0; j--) if (t - pend[j].t > 1.5) pend.splice(j, 1);
    }
    function drawSpawn(s, t) {
      if (off) return false;
      const cfg = CFG[s.kind]; if (!cfg) return false;
      ensure(); if (!st.ready) return false;
      const p = Math.max(0, Math.min(1, 1 - s.timer / s.maxTimer));
      zone(ctx, s.x, s.y, cfg.zoneR, p); shadow(ctx, s.x, s.y, cfg.zoneR, p);
      if (s.timer <= cfg.fall) air.push({ kind: s.kind, x: s.x, y: s.y, h: cfg.dropH * Math.pow(s.timer / cfg.fall, 2) });
      if (s.timer < 0.25) { const q = pend.find(q => q.s === s); if (q) q.t = t; else pend.push({ s, kind: s.kind, x: s.x, y: s.y, t }); }
      return true;
    }
    const SIZE = { boss_mid: 134, inferno: 54 };
    function drawAir(ctx, t) {
      if (off || !st.ready) return;
      for (const a of air) {
        ctx.save(); ctx.translate(a.x, a.y - a.h - 10);
        frame(ctx, a.kind, 'fall', a.h > 120 ? 0 : 1, SIZE[a.kind] || 54, null);
        ctx.restore();
      }
      air.length = 0;
      for (const a of cAir) { ctx.save(); ctx.translate(a.x, a.y - a.h - 10); frame(ctx, a.kind, 'fall', a.h > 120 ? 0 : 1, a.size, null); ctx.restore(); }
      cAir.length = 0;
    }
    // 在 drawEnemy 里替换 drawHandSprite 那一步（已在 translate/flip/挤压之后）
    function drawBody(en, t, size, tint) {
      if (off || !st.ready) return false;
      const cfg = CFG[en.kind]; if (!cfg) return false;
      const S = en._ba; if (!S) return false;
      const pk = pick(S, cfg, t, hostProg(en, cfg)); if (!pk) return false;
      // 原版的跳动 / 冒出缩放（AnimUpgrade 给 Boss 的 spawnAnim=0.85 会把身体拉成细长条）不叠加：回到世界坐标重新摆
      if (W0) { ctx.setTransform(W0); ctx.translate(en.x, en.y); ctx.scale((game.player.x >= en.x) ? 1 : -1, 1); }
      return frame(ctx, en.kind, pk[0], pk[1], size, tint);
    }
    // ---- 客机 ----
    const C = {}; // eid -> 推算状态
    const cAir = [];
    let cWave = 0, cIntro = null, cLastSnapT = 0, cInit = false;
    function nowS() { return performance.now() / 1000; }
    function onClientSnap(data) {
      if (off) return;
      const now = nowS(); cLastSnapT = now;
      const w = data.w | 0;
      if (w && w !== cWave) {
        if (cWave && w === 10 && CFG.boss_mid) cIntro = { kind: 'boss_mid', x: 0, y: -280, t0: now, landed: false };
        cWave = w;
      }
      const ps = (data.p || []).filter(p => p && !p[11]);
      const eb = data.eb || [];
      const seen = {};
      let need = false;
      for (const e of (data.e || [])) {
        const cfg = CFG[e[1]]; if (!cfg) continue; need = true;
        const id = e[0]; seen[id] = 1;
        let S = C[id];
        if (!S) {
          S = C[id] = { kind: e[1], born: now, landT0: null, relT: null, lastFire: null, r: e[4] };
          if (cIntro && !cIntro.landed && cIntro.kind === e[1] && Math.hypot(e[2] - cIntro.x, e[3] - cIntro.y) < 60 && now - cIntro.t0 < 2.5) { S.landT0 = now; cIntro.landed = true; st.intros++; }
          else if (cInit && cfg.intro === 'elite') { S.landT0 = now; st.intros++; } // 精英：客机看不到 spawn 队列，只播落地
        }
        S.x = e[2]; S.y = e[3];
        // 开火：敌弹在怪身边成批出现
        let n = 0; const R = e[4] + cfg.near;
        for (let k = 0; k < eb.length; k++) { const b = eb[k]; if (Math.abs(b[0] - e[2]) < R && Math.abs(b[1] - e[3]) < R && Math.hypot(b[0] - e[2], b[1] - e[3]) < R) n++; }
        if (n >= cfg.minHit && (S.lastFire == null || now - S.lastFire > cfg.period * 0.5)) { S.lastFire = now - 0.03; S.relT = now; st.clientFires++; L('fireC', e[1]); }
        // 方向：最近的活着的玩家
        let best = null, bd = 1e9;
        for (const p of ps) { const d = Math.hypot(p[2] - e[2], p[3] - e[3]); if (d < bd) { bd = d; best = p; } }
        S.tx = best ? best[2] : null; S.ty = best ? best[3] : null; S.td = bd;
      }
      for (const id in C) if (!seen[id]) delete C[id];
      if (need || (cWave >= 9)) ensure();
      if (cIntro && now - cIntro.t0 > 3) cIntro = null;
      cInit = true;
    }
    function cProg(S, cfg, now) {
      if (S.lastFire == null) return 0;
      const per = cfg.period + (cfg.range ? 0 : 0.013); // 房主 aiTimer 到 0 后才在下一帧开火，实测周期 2.113s（联机日志 10 次平均）
      let next = S.lastFire + per;
      if (!cfg.range) { while (now > next + 0.25) { S.lastFire += per; next += per; } } // Boss 每 2.1s 必开火：漏看一批也接着推
      else if (now > next + 0.25) { if (S.td != null && S.td < cfg.range) S.lastFire = null; return 0; } // 熔岩：没在预测点开火（目标不在射程）就停，等下一次看到
      const rem = next - now;
      if (rem > cfg.wind || rem < -0.05) { S.inWin = false; return 0; }
      if (!S.inWin) { S.inWin = true; L('predC', S.kind, Date.now() + rem * 1000); }
      return Math.max(0, Math.min(1, 1 - rem / cfg.wind));
    }
    function drawGroundC(ctx, t, sn) {
      if (off) return;
      if (!st.ready) return;
      const now = nowS();
      if (cIntro && !cIntro.landed) {
        const cfg = CFG[cIntro.kind]; const a = now - cIntro.t0; const p = Math.min(1, a / 0.85);
        zone(ctx, cIntro.x, cIntro.y, cfg.zoneR, p); shadow(ctx, cIntro.x, cIntro.y, cfg.zoneR, p);
        const rem = 0.85 - a;
        if (rem <= cfg.fall && rem > -0.3) cAir.push({ kind: cIntro.kind, x: cIntro.x, y: cIntro.y, h: cfg.dropH * Math.pow(Math.max(0, rem) / cfg.fall, 2), size: SIZE[cIntro.kind] });
      }
      for (const id in C) {
        const S = C[id]; const cfg = CFG[S.kind];
        const ie = net.interpEnemies[id]; const x = ie ? ie.rx : S.x, y = ie ? ie.ry : S.y;
        const prog = cProg(S, cfg, now); S.prog = prog;
        if (prog > 0 && S.tx != null) {
          let tx = S.tx, ty = S.ty;
          lanes(ctx, x, y, S.r, cfg, S.kind, Math.atan2(ty - y, tx - x), prog, ((game.diff && game.diff.bossFan) || 2) + 1);
        }
      }
      try { W0 = ctx.getTransform(); } catch (e) { W0 = null; }
      const p = game.player; flushLanes(ctx, p && p.x, p && p.y);
    }
    // 客机：包 AnimUpgrade.drawClientEnemy（它只拿到 kind/x/y，按位置找回 eid）
    function clientBody(ctx, kind, x, y, radius, t, tint) {
      if (off || !st.ready || !CFG[kind]) return false;
      let S = null;
      for (const id in C) { const ie = net.interpEnemies[id]; if (ie && C[id].kind === kind && ie.rx === x && ie.ry === y) { S = C[id]; break; } }
      if (!S) return false;
      const now = nowS(); const pk = pick(S, CFG[kind], now, S.prog || 0); if (!pk) return false;
      ctx.save(); ctx.translate(x, y);
      if (pk[0] === 'charge' || pk[0] === 'land') { /* 蓄力/落地不跳 */ } else ctx.translate(0, -Math.abs(Math.sin(t * 7)) * 2);
      const ok = frame(ctx, kind, pk[0], pk[1], (radius || 16) * 2.8, tint);
      ctx.restore();
      return ok;
    }
    let wrapped = false;
    function wrapAU() {
      if (wrapped || !window.AnimUpgrade) return; wrapped = true;
      const AU = window.AnimUpgrade;
      const em = AU.enemyMotion, dce = AU.drawClientEnemy, dt = AU.drawTelegraph;
      AU.enemyMotion = function (en, t) { const m = em.call(this, en, t); if (!off && st.ready && en && en._baBusy && CFG[en.kind]) { m.hop *= 0.15; } return m; };
      AU.drawClientEnemy = function (ctx, kind, x, y, radius, t, drawFn, tint) { if (clientBody(ctx, kind, x, y, radius, t, tint)) return; return dce.apply(this, arguments); };
      // 已经画了地面危险范围的怪，不再叠原来的小虚线三角
      AU.drawTelegraph = function (ctx, en) { if (!off && st.ready && en && CFG[en.kind]) return; return dt.apply(this, arguments); };
    }
    try { wrapAU(); } catch (e) {}
    try { const _sq = VFX2.setQuality; VFX2.setQuality = function () { const r = _sq.apply(this, arguments); try { setQ(); } catch (e) {} return r; }; } catch (e) {}
    const api = { drawGround, drawSpawn, drawAir, drawBody, onClientSnap, drawGroundC, setQ, ensure, st, CFG,
      get on() { return !off; }, get ready() { return st.ready; }, cState() { return C; }, log };
    window.__bossanim = api;
    return api;
  })();
  // ===== end [BOSSANIM] =====
