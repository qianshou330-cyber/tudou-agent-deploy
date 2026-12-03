  // ===== [TITLEFX] 波次转场（Godot 烘焙的横幅展开序列帧 + 屏幕空间暗角收拢，1.25 秒）=====
  // 每次进入新的一波（state 变成 playing 且波次号变了）各端自己播：房主 / 单人看 game.wave，客机看快照里已有的 w；不加快照字段。
  // 只在 canvas 上画、不接收点击，不挡摇杆 / 按钮；商店、升级、开箱等界面打开时（state≠playing）不画。教学进行中（#tutLayer 显示）不播。
  // 「特效：高」= 暗角收拢 + 2x 横幅；「低」= 只有横幅（1x）；「减少动态」= 不移动、不缩放，只淡入淡出。
  // 素材没加载好 / 加载失败 → 不画（原版的「第 N 波开始！」提示条照常显示）。?wavefx=0 / ?tfx=0 关闭。调试：window.__titlefxWave
  const TITLEFX_WAVE = (function () {
    const Q = location.search;
    const off = /(?:^|[?&])(?:wavefx|tfx)=0(?:&|$)/.test(Q);
    const DUR = 1.25;
    const api = { on: !off, shown: 0, skippedTut: 0, fails: 0, ready: false, res: null, last: null, active: null, frames: 0 };
    let M = null, imgs = {}, loading = false, lastKey = null, lastGame = null;
    function quality() { try { return (new URLSearchParams(location.search).get('vfxq') || localStorage.getItem('tudou_vfx_quality_v1')) === 'low' ? 'low' : 'high'; } catch (e) { return 'high'; } }
    function reduce() {
      try { if (localStorage.getItem('tudou_agent_reduce_motion') === '1') return true; } catch (e) {}
      try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
    }
    function wantRes() { return (quality() === 'low' || (window.devicePixelRatio || 1) < 1.5) ? '1x' : '2x'; }
    function load(res) {
      if (loading || off) return; loading = true; api.res = res;
      const go = (m) => {
        let left = m.groups.wave.length;
        m.groups.wave.forEach((n) => {
          const r = m.sheets[n].res[res]; const im = new Image();
          im.onload = () => { const fin = () => { imgs[n] = im; if (--left === 0) { api.ready = true; } }; if (im.decode) im.decode().then(fin, fin); else fin(); };
          im.onerror = () => { api.fails++; };
          im.src = 'titlefx/' + r.src;
        });
      };
      fetch('titlefx/titlefx.json').then(r => r.ok ? r.json() : Promise.reject(new Error('http ' + r.status))).then(m => { M = m; go(m); }).catch(() => { api.fails++; });
    }
    // 首屏后再拉（不和首屏抢带宽）；切档后下一次转场前换图
    function kick() { setTimeout(() => load(wantRes()), 1500); }
    if (!off) { if (document.readyState === 'complete') kick(); else window.addEventListener('load', kick); }
    function waveNow() {
      if (net && net.mode === 'client') return (net.remoteSnap && net.remoteSnap.w) || 0;
      return (game && game.wave) || 0;
    }
    // 与 [HITFX] 每 5 波换场景（第 6/11/16 波，地面 1.6 秒交叉淡入）配合：换场景那一波不再收暗角（避免两层同时变暗），改在横幅下加一行新场景名；没有 HITFX 或 ?hitfx=0 时照旧
    const SCENE_NAMES = ['荒漠黄昏', '毒雾丛林', '冰原之夜', '熔岩炼狱'];
    function sceneSwap(w) {
      try { if (!window.__hitfx || /(?:^|[?&])hitfx=0(?:&|$)/.test(location.search)) return null; } catch (e) { return null; }
      if (w > 1 && w <= 16 && (w - 1) % 5 === 0) return SCENE_NAMES[(w - 1) / 5] || null;
      return null;
    }
    function isBoss(w) { return w === 10 || w === 15 || w === 20 || (w > 20 && w % 5 === 0); }
    function tutOn() { const tl = document.getElementById('tutLayer'); return !!(tl && !tl.hidden && tl.offsetParent !== null); }
    function trigger(w) {
      if (!api.ready) { if (!loading) load(wantRes()); return; }
      if (tutOn()) { api.skippedTut++; return; }
      let topY = 0;
      try { const tb = document.getElementById('toast'); if (tb && tb.classList.contains('show')) { const r = tb.getBoundingClientRect(); topY = r.bottom; } } catch (e) {}
      api.active = { w, t0: performance.now(), boss: isBoss(w), scene: sceneSwap(w), reduce: reduce(), low: quality() === 'low', topY };
      api.shown++; api.last = { w, at: Date.now(), boss: api.active.boss, scene: api.active.scene, reduce: api.active.reduce, low: api.active.low };
    }
    function frame(n, i, x, y, sc, a) {
      const e = M.sheets[n], r = e.res[api.res], im = imgs[n]; if (!im) return false;
      i = Math.max(0, Math.min(e.n - 1, i | 0));
      const sx = (i % r.cols) * (r.fw + 2 * r.pad) + r.pad, sy = Math.floor(i / r.cols) * (r.fh + 2 * r.pad) + r.pad, k = sc / r.ppx;
      ctx.save(); ctx.globalAlpha = a; ctx.drawImage(im, sx, sy, r.fw, r.fh, x - r.ox * k, y - r.oy * k, r.fw * k, r.fh * k); ctx.restore();
      return true;
    }
    function eob(x) { const c1 = 1.70158, c3 = c1 + 1; x = Math.min(1, Math.max(0, x)); return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); }
    function eo(x) { x = Math.min(1, Math.max(0, x)); return 1 - Math.pow(1 - x, 3); }
    api.draw = function (vw0, vh0) {
      if (off) return;
      ctx.save();
      try { draw2(); } finally { ctx.restore(); }
    };
    function draw2() {
      // 自己定屏幕坐标（CSS px），不依赖调用处的变换
      const vw = canvas.clientWidth || window.innerWidth, vh = canvas.clientHeight || window.innerHeight, k = canvas.width / vw;
      ctx.setTransform(k, 0, 0, k, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
      if (state !== 'playing') { if (api.active && state !== 'paused') api.active = null; return; }
      const w = waveNow();
      if (game !== lastGame) { lastGame = game; lastKey = null; }
      if (w > 0 && w !== lastKey) { lastKey = w; trigger(w); }
      const A = api.active; if (!A) return;
      const el = api.fixEl != null ? api.fixEl : (performance.now() - A.t0) / 1000; // fixEl：录像 / 自测用定格
      if (el >= DUR) { if (api.fixEl == null) api.active = null; return; }
      api.frames++;
      const name = A.boss ? 'ribbon_red' : 'ribbon_green';
      if (!imgs[name]) return;
      const e = M.sheets[name];
      // 1) 暗角收拢（只高档且没开减少动态）：屏幕中间一直是亮的，玩家始终看得见
      if (!A.low && !A.reduce && !A.scene && el < 0.5) {
        const cx = vw / 2, cy = vh / 2, diag = Math.hypot(vw, vh) / 2, q = el / 0.5, e2 = q * q * (3 - 2 * q);
        const r0 = diag * (0.2 + 1.0 * e2);
        const g = ctx.createRadialGradient(cx, cy, r0, cx, cy, r0 + diag * 0.3);
        const a = 0.82 * (1 - e2);
        g.addColorStop(0, 'rgba(12,10,15,0)'); g.addColorStop(1, `rgba(12,10,15,${a.toFixed(3)})`);
        ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, vw, vh); ctx.restore();
      }
      // 2) 横幅：放在提示条下方、屏幕上部（避开中间的角色）
      const tw = Math.min(vw * 0.8, 330), sc = tw / (e.res[api.res].fw / e.res[api.res].ppx) * 1.0;
      let y = Math.max(vh * 0.25, (A.topY || 0) + 52 * sc + 10);
      if (A.boss) y = Math.max(y, 175 + 52 * sc); // Boss 波：让开顶部红黑警戒横幅（y 115–163）
      let fi, a = 1, dy = 0;
      if (A.reduce) { fi = e.n - 1; a = Math.min(1, el / 0.15, (DUR - el) / 0.3); }
      else { fi = Math.min(e.n - 1, Math.floor(el * e.fps)); if (el > 0.95) { const k = (el - 0.95) / 0.3; a = 1 - k; dy = -26 * eo(k); } }
      if (a <= 0) return;
      frame(name, fi, vw / 2, y + dy, sc, a);
      // 3) 文字（实时字，跟线上「第 N 波」一致）
      const tp = A.reduce ? 1 : eob((el - 0.12) / 0.22);
      if (!A.reduce && el < 0.12) return;
      const txt = `第 ${A.w} 波`, fs = Math.round(34 * sc);
      ctx.save();
      ctx.globalAlpha = a; ctx.translate(vw / 2, y + dy + 2 * sc); ctx.scale(0.4 + 0.6 * tp, 0.4 + 0.6 * tp);
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = `900 ${fs}px PotatoSans, "PingFang SC", sans-serif`;
      ctx.lineJoin = 'round'; ctx.strokeStyle = A.boss ? '#3a0606' : '#0f2a0b'; ctx.lineWidth = Math.max(4, fs * 0.2);
      ctx.strokeText(txt, 0, 0);
      ctx.fillStyle = A.boss ? '#ffe3a1' : '#fffbe8'; ctx.fillText(txt, 0, 0);
      ctx.restore();
      if (A.scene && (A.reduce || el > 0.4)) {
        const sa = a * (A.reduce ? 1 : Math.min(1, (el - 0.4) / 0.2)), sfs = Math.round(17 * Math.max(0.9, sc));
        ctx.save(); ctx.globalAlpha = sa; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.font = `900 ${sfs}px PotatoSans, "PingFang SC", sans-serif`; ctx.lineJoin = 'round'; ctx.strokeStyle = '#0f2a0b'; ctx.lineWidth = Math.max(3, sfs * 0.25);
        const sy = y + dy + 40 * sc, st = `— ${A.scene} —`;
        ctx.strokeText(st, vw / 2, sy); ctx.fillStyle = '#ffe9a8'; ctx.fillText(st, vw / 2, sy);
        ctx.restore();
      }
    }
    window.__titlefxWave = api;
    return api;
  })();

