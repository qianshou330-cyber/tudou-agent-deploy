/* [TITLEFX] 开场动画（Godot 烘焙序列帧 + canvas 时间轴，3.9–4.1 秒）。每次启动只在第一次进入标题页时播一次，点任意处 / 跳过 / Esc / 空格 / 回车跳过。
   不用 <video>：微信内置浏览器自动播放 / 同层渲染不可靠；序列帧图集 2x ≈ 1.1MB、1x ≈ 0.7MB，页面 load 之后才开始下载，不占首屏。
   播放条件：开屏存在且未用 ?nosplash=1；未开「减少动态」（存档或系统设置）；非省流量模式；非自动化浏览器（navigator.webdriver，保证老自测脚本不受影响）。
   ?intro=1 强制播（测试用，忽略以上条件），?intro=0 / ?tfx=0 关闭。特效「低」或 DPR<1.5 用 1x 图集、少一些火星。
   素材没在开屏结束时加载好（已下完一半才最多多等 1 秒，否则不等）、或加载失败 → 不播，直接进标题页（原版流程）。播完淡出落到原标题页，标题页本身不改。
   调试：window.__TITLEFX_INTRO（state / reason / res / times / seek(t)）。 */
(function () {
  var Q = location.search, S = window.__SPLASH || {};
  function qp(k) { var m = new RegExp('(?:^|[?&])' + k + '=([^&]*)').exec(Q); return m ? decodeURIComponent(m[1]) : null; }
  function ls(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  var force = qp('intro') === '1', off = qp('intro') === '0' || qp('tfx') === '0';
  var reduce = ls('tudou_agent_reduce_motion') === '1';
  try { reduce = reduce || window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) {}
  var saveData = !!(navigator.connection && navigator.connection.saveData);
  var auto = !!navigator.webdriver;
  var lowQ = (qp('vfxq') || ls('tudou_vfx_quality_v1')) === 'low';
  var dpr = Math.min(window.devicePixelRatio || 1, 2);
  var I = window.__TITLEFX_INTRO = { state: 'idle', reason: '', res: (!lowQ && dpr >= 1.5) ? '2x' : '1x', low: lowQ, times: { t0: S.t0 || Date.now() }, loaded: 0, fails: 0 };
  var reason = off ? 'off' : (force ? '' : (S.skip ? 'nosplash' : reduce ? 'reduce' : saveData ? 'savedata' : auto ? 'webdriver' : (!document.getElementById('splash') ? 'nosplash' : '')));
  if (reason) { I.state = 'skip'; I.reason = reason; return; }
  var BASE = 'titlefx/', M = null, IMG = {}, ready = false, failed = false, started = false;
  var DUR = 4.05;
  function now() { return (window.performance && performance.now) ? performance.now() : Date.now(); }
  function mark(k) { I.times[k] = Date.now() - I.times.t0; }

  function load() {
    if (I.state !== 'idle') return; I.state = 'loading'; mark('loadStart');
    var x = new XMLHttpRequest();
    x.open('GET', BASE + 'titlefx.json', true);
    x.onload = function () {
      try { M = JSON.parse(x.responseText); } catch (e) { return fail('json'); }
      if (x.status !== 200 || !M || !M.groups) return fail('json');
      var names = M.groups.intro, left = names.length;
      names.forEach(function (n) {
        var r = M.sheets[n] && M.sheets[n].res[I.res];
        if (!r) { left = -1; return fail('sheet ' + n); }
        var im = new Image(); im.decoding = 'async';
        im.onload = function () {
          var done = function () { IMG[n] = im; I.loaded++; if (--left === 0) { ready = true; mark('ready'); if (waiter) waiter(); } };
          if (im.decode) im.decode().then(done, done); else done();
        };
        im.onerror = function () { fail('img ' + n); };
        im.src = BASE + r.src;
      });
    };
    x.onerror = function () { fail('xhr'); };
    x.send();
  }
  function fail(why) { if (failed) return; failed = true; I.fails++; I.reason = 'loadfail:' + why; if (waiter) waiter(); }
  var waiter = null;
  // 开屏想关的时候先问这里：素材好了马上关；没好最多再等 1.2 秒
  window.__TFX_HOLD = function (close) {
    if (started || ready || failed || I.state === 'skip') { close(); return; }
    // 已下完一半以上才值得等（4G 下通常再 0.3–1 秒就好）；慢网（3G）直接放行，不白等
    var tot = (M && M.groups && M.groups.intro.length) || 99;
    if (I.loaded < tot / 2) { I.reason = 'notready'; close(); return; }
    var t = setTimeout(function () { waiter = null; close(); }, 1000);
    waiter = function () { clearTimeout(t); waiter = null; close(); };
  };
  if (document.readyState === 'complete') load(); else window.addEventListener('load', function () { setTimeout(load, 0); });
  if (force && !document.getElementById('splash')) { // ?nosplash=1&intro=1：没有开屏，素材好了直接播
    var iv = setInterval(function () { if (ready || failed) { clearInterval(iv); if (ready) start(); else { I.state = 'skip'; } } }, 50);
  }
  // 开屏开始淡出（加 .out）的同一帧把开场层垫在它下面
  (function watch() {
    var sp = document.getElementById('splash'); if (!sp) return;
    var mo = new MutationObserver(function () {
      if (!sp.classList.contains('out')) return; mo.disconnect(); mark('splashOut');
      if (ready && !failed) start(); else { I.state = 'skip'; I.reason = I.reason || 'notready'; }
    });
    mo.observe(sp, { attributes: true, attributeFilter: ['class'] });
  })();

  // ---------- 播放 ----------
  var root, cv, cx, W, H, U, t0, raf = 0, ending = false, seekT = null, rng = 1, sparks = [], fingers = 0;
  function R() { rng = (rng * 16807) % 2147483647; return (rng - 1) / 2147483646; }
  function ent(n) { return M.sheets[n]; }
  function drawF(n, i, x, y, sc, a, flip) {
    var e = ent(n), r = e.res[I.res], im = IMG[n]; if (!im) return;
    i = Math.max(0, Math.min(e.n - 1, i | 0));
    var p = r.pad || 0, sx = (i % r.cols) * (r.fw + 2 * p) + p, sy = Math.floor(i / r.cols) * (r.fh + 2 * p) + p;
    var k = sc / r.ppx;
    cx.save(); cx.globalAlpha *= a == null ? 1 : a; cx.translate(x, y); if (flip) cx.scale(-1, 1);
    cx.drawImage(im, sx, sy, r.fw, r.fh, -r.ox * k, -r.oy * k, r.fw * k, r.fh * k);
    cx.restore();
  }
  function size() {
    W = window.innerWidth; H = window.innerHeight;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    cv.style.width = W + 'px'; cv.style.height = H + 'px';
    U = Math.max(0.72, Math.min(1.9, Math.min(W / 390, H / 660)));
  }
  function start() {
    if (started) return; started = true; I.state = 'playing'; mark('introStart');
    root = document.createElement('div'); root.id = 'tfxIntro';
    root.setAttribute('aria-label', '开场动画，点击跳过');
    root.style.cssText = 'position:fixed;inset:0;z-index:99990;background:#1a100a;overflow:hidden;touch-action:manipulation;-webkit-user-select:none;user-select:none;opacity:1;transition:opacity .4s ease;cursor:pointer';
    cv = document.createElement('canvas'); cv.style.cssText = 'position:absolute;left:0;top:0;display:block';
    var sk = document.createElement('button'); sk.type = 'button'; sk.textContent = '跳过 ›';
    sk.style.cssText = 'position:absolute;right:calc(12px + env(safe-area-inset-right,0px));top:calc(12px + env(safe-area-inset-top,0px));z-index:2;min-height:34px;padding:0 14px;border-radius:99px;border:2px solid #2a160c;background:rgba(42,22,12,.62);color:#ffecbe;font:900 14px "PingFang SC","Noto Sans CJK SC",sans-serif;letter-spacing:.1em;cursor:pointer';
    root.appendChild(cv); root.appendChild(sk);
    document.body.appendChild(root);
    cx = cv.getContext('2d'); size();
    window.addEventListener('resize', size);
    // 跳过穿透：遮罩在 pointerdown/touchstart/touchend/click 上都 preventDefault+stopPropagation。
    // 关键是 finish() 不再立刻 pointerEvents=none（否则 touchend 和合成 click 会打到标题页右上角声音按钮）。
    function eat(e) { e.preventDefault(); e.stopPropagation(); }
    root.addEventListener('pointerdown', function (e) { eat(e); fingers++; if (!ending) skip('tap'); }, true);
    root.addEventListener('pointerup', function (e) { eat(e); if (fingers > 0) fingers--; }, true);
    root.addEventListener('pointercancel', function (e) { eat(e); if (fingers > 0) fingers--; }, true);
    root.addEventListener('touchstart', eat, true);
    root.addEventListener('touchend', eat, true);
    root.addEventListener('mousedown', eat, true);
    root.addEventListener('mouseup', eat, true);
    root.addEventListener('click', eat, true);
    window.addEventListener('keydown', onKey, true);
    var n = I.low ? 6 : 12;
    for (var i = 0; i < n; i++) sparks.push({ a: R() * 6.283, d: 0.55 + R() * 0.55, t: 2.0 + R() * 1.3, s: 0.6 + R() * 0.7 });
    t0 = now(); raf = requestAnimationFrame(tick);
  }
  function onKey(e) { if (e.code === 'Escape' || e.code === 'Space' || e.code === 'Enter') { e.preventDefault(); e.stopPropagation(); skip('key'); } }
  function skip(why) { if (ending) return; I.skipped = why; I.skipAt = +((now() - t0) / 1000).toFixed(2); finish(0.25); }
  function finish(fade) {
    if (ending) return; ending = true;
    root.style.transition = 'opacity ' + fade + 's ease'; root.style.opacity = '0';
    // 淡出期间保持接收事件，并在 document 捕获层吃 leftover touchend/click。
    // 若淡出结束时手指还按着（自然播完撞上一次点击，或跳过的 touchend 还没到），等到抬手后再拆遮罩，并多留 50ms 吃合成 click。
    var swallow = function (e) { e.preventDefault(); e.stopPropagation(); };
    var kinds = ['pointerup', 'pointerdown', 'touchstart', 'touchend', 'mousedown', 'mouseup', 'click'];
    kinds.forEach(function (k) { document.addEventListener(k, swallow, true); });
    window.removeEventListener('keydown', onKey, true);
    // fingers 在 root 的 pointerdown 里加；document 捕获抬手，避免遮罩已淡出但事件目标已不在 root 上时漏计。
    function trackUp(e) { if (fingers > 0) fingers--; }
    document.addEventListener('pointerup', trackUp, true);
    document.addEventListener('pointercancel', trackUp, true);
    function removeNow() {
      document.removeEventListener('pointerup', trackUp, true);
      document.removeEventListener('pointercancel', trackUp, true);
      kinds.forEach(function (k) { document.removeEventListener(k, swallow, true); });
      cancelAnimationFrame(raf); window.removeEventListener('resize', size);
      if (root.parentNode) root.parentNode.removeChild(root);
      I.state = 'done'; mark('introEnd');
      try { window.dispatchEvent(new Event('tfxintrodone')); } catch (e) {}
    }
    setTimeout(function waitClear() {
      if (fingers > 0) { setTimeout(waitClear, 40); return; }
      setTimeout(removeNow, 50);
    }, fade * 1000 + 30);
  }
  function tick() {
    if (seekT != null) return;
    var t = (now() - t0) / 1000;
    draw(t);
    if (!ending && t >= DUR - 0.42) finish(0.42);
    if (!ending || root.parentNode) raf = requestAnimationFrame(tick);
  }
  I.seek = function (t) { if (!started) return false; seekT = t; cancelAnimationFrame(raf); root.style.opacity = t > DUR - 0.42 ? String(Math.max(0, 1 - (t - (DUR - 0.42)) / 0.42)) : '1'; draw(t); return true; };
  I.start = function () { if (ready) start(); return started; };

  function shadow(x, y, w, a) { cx.save(); cx.globalAlpha = a == null ? 0.35 : a; cx.fillStyle = '#000'; cx.beginPath(); cx.ellipse(x, y, w, w * 0.28, 0, 0, 6.283); cx.fill(); cx.restore(); }
  function cl(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
  function eo(x) { x = cl(x); return 1 - Math.pow(1 - x, 3); }
  function ei(x) { x = cl(x); return x * x * x; }
  function star4(x, y, r, rot, col) {
    cx.save(); cx.translate(x, y); cx.rotate(rot); cx.beginPath();
    for (var i = 0; i < 8; i++) { var rr = i % 2 ? r * 0.36 : r, a = i * Math.PI / 4; cx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); }
    cx.closePath(); cx.fillStyle = col; cx.fill(); cx.lineWidth = Math.max(1.5, r * 0.16); cx.strokeStyle = '#2a160c'; cx.stroke(); cx.restore();
  }
  // 敌人：出场时间、终点、死亡时间
  var EN = [
    { n: 'en_bomber', dx: 40, dy: 6, die: 1.34, enter: 0.18, sc: 0.8 },
    { n: 'en_chaser', dx: 112, dy: 18, die: 1.52, enter: 0.30, sc: 0.82 },
    { n: 'en_swarmer', dx: 128, dy: -92, die: 1.70, enter: 0.42, sc: 0.74 }
  ];
  function draw(t) {
    var c = cx; c.setTransform(dpr, 0, 0, dpr, 0, 0);
    var mx = W / 2, gy = H * (H > W ? 0.64 : 0.72), ly = H * (H > W ? 0.3 : 0.27);
    // 震屏
    var sh = 0;
    EN.forEach(function (e) { var d = t - e.die; if (d >= 0 && d < 0.25) sh = Math.max(sh, 6 * (1 - d / 0.25)); });
    var ds = t - 1.86; if (ds >= 0 && ds < 0.4) sh = Math.max(sh, 11 * (1 - ds / 0.4));
    var shx = sh ? (Math.sin(t * 97) * sh * U) : 0, shy = sh ? (Math.cos(t * 83) * sh * U) : 0;
    c.fillStyle = '#1a100a'; c.fillRect(0, 0, W, H);
    c.save(); c.translate(shx, shy);
    // 背景：放射光（Godot 烘焙）缓慢旋转，砸标题时变亮
    var rayA = 0.55 + 0.35 * eo((t - 1.86) / 0.3) - 0.1 * cl((t - 2.4) / 1.2);
    var RS = Math.max(W, H) * 1.6;
    c.save(); c.translate(mx, ly); c.rotate(t * 0.12); c.globalAlpha = Math.max(0, rayA) * cl(t / 0.3 + 0.4);
    drawF('rays', 0, 0, 0, RS / 512 * 2 / 1, 1); c.restore();
    var gl = c.createRadialGradient(mx, ly, 0, mx, ly, Math.max(W, H) * 0.42);
    gl.addColorStop(0, 'rgba(255,190,90,' + (0.34 + 0.25 * eo((t - 1.86) / 0.25) * (1 - cl((t - 2.2) / 1.0))).toFixed(3) + ')'); gl.addColorStop(1, 'rgba(255,170,60,0)');
    c.fillStyle = gl; c.fillRect(-20, -20, W + 40, H + 40);
    // 地面：暗色椭圆 + 暗角
    var g = c.createRadialGradient(mx, gy + 20 * U, 10, mx, gy + 20 * U, Math.max(W, H) * 0.75);
    g.addColorStop(0, 'rgba(70,46,26,0.55)'); g.addColorStop(0.35, 'rgba(40,26,16,0.25)'); g.addColorStop(1, 'rgba(8,5,3,0.85)');
    c.fillStyle = g; c.fillRect(-20, -20, W + 40, H + 40);
    // 敌人
    EN.forEach(function (e, k) {
      if (t < e.enter) return;
      var tx = mx + e.dx * U, ty = gy + e.dy * U;
      var p = eo((t - e.enter) / 0.95), x = W + 90 * U + (tx - W - 90 * U) * p;
      if (t < e.die) {
        if (e.dy > -40) shadow(x, ty + 2 * U, 34 * U * e.sc / 0.8, 0.3);
        var fr = Math.floor((t - e.enter) * 16) % 10;
        var hit = t > e.die - 0.12;
        drawF(e.n, fr, x, ty, e.sc * U, 1, true);
        if (hit) { c.save(); c.globalCompositeOperation = 'lighter'; drawF(e.n, fr, x, ty, e.sc * U, 0.55, true); c.restore(); }
      }
      var d = t - e.die;
      if (d >= 0 && d < 16 / 24) drawF('exp', Math.floor(d * 24), x, ty - 26 * U * e.sc, 0.78 * U, 1);
    });
    // 主角：走进来 → 掏枪扫射 → 胜利动作
    var hx = mx - 92 * U, hy = gy, hs = 1.25 * U;
    if (t < 1.9) {
      var wp = eo(t / 1.05), x0 = -60 * U, px = x0 + (hx - x0) * wp;
      var fr = t < 1.05 ? Math.floor(t * 26.667) % 16 : 0;
      shadow(px + 4 * hs, hy + 2 * U, 44 * hs, 0.38);
      drawF('hero_walk', fr, px, hy, hs, 1);
      if (t > 0.98) {
        var gp = eo((t - 0.98) / 0.12), rec = 0;
        var fi = t - 1.12; if (fi > 0 && t < 1.72) rec = (fi % 0.075) < 0.035 ? 1 : 0;
        var gx = px + (47 - rec * 3) * hs, gyy = hy - 27 * hs;
        drawF('wpn_smg', 0, gx, gyy, 0.55 * hs * (0.6 + 0.4 * gp), gp);
        if (rec) drawF('muzzle_star', 0, gx + 34 * hs, gyy - 2 * hs, (0.7 + R() * 0.3) * hs, 1);
        // 子弹
        if (t > 1.12 && t < 1.78) {
          for (var b = 0; b < 6; b++) {
            var bt = (t - 1.12) - b * 0.075; if (bt < 0 || bt > 0.2) continue;
            var tgt = EN[0]; for (var q = 0; q < EN.length; q++) if (1.12 + b * 0.075 + 0.1 < EN[q].die) { tgt = EN[q]; break; }
            var ex = mx + tgt.dx * U, ey = gy + tgt.dy * U - 22 * U * tgt.sc;
            var bx = gx + 34 * hs + (ex - gx) * cl(bt / 0.1), by = gyy + (ey - gyy) * cl(bt / 0.1);
            if (bt < 0.1) { c.save(); c.fillStyle = '#ffe27a'; c.strokeStyle = '#2a160c'; c.lineWidth = 2; c.beginPath(); c.ellipse(bx, by, 7 * U, 3.2 * U, Math.atan2(ey - gyy, ex - gx), 0, 6.283); c.fill(); c.stroke(); c.restore(); }
          }
        }
      }
    } else {
      var vt = t - 1.9, vf = Math.floor(vt * 20); if (vf >= 42) vf = 18 + (vf - 18) % 24;
      var vx = hx + (mx - 10 * U - hx) * eo((t - 1.95) / 0.7); // 胜利动作时跳到画面正中
      shadow(vx + 4 * hs, hy + 2 * U, 44 * hs, 0.38);
      drawF('hero_vic', vf, vx, hy, hs, 1);
    }
    c.restore();
    // 标题：1.70 落下 → 1.86 砸地（冲击星爆 + 白闪）→ 回弹 → 闪光扫过 → 3.63 飞向标题页的「土豆特工」并淡出
    if (t > 1.62) {
      c.save(); c.translate(shx, shy);
      var bd = t - 1.86;
      if (bd >= 0 && bd < 10 / 30) drawF('burst', Math.floor(bd * 30), mx, ly, 1.25 * U, 1);
      var lw = Math.min(W * 0.86, 440 * U), ls = lw / 440;
      var fall = cl((t - 1.62) / 0.24), s = 2.6 - 1.6 * ei(fall), a = cl(fall * 2.2), sx = s, sy = s, yy = ly - 40 * U * (1 - ei(fall));
      if (bd >= 0) { var k = Math.exp(-bd * 7) * Math.cos(bd * 26); sx = 1 + 0.14 * k; sy = 1 - 0.14 * k; yy = ly; }
      var ot = cl((t - 3.63) / 0.38), tr = null;
      if (ot > 0) {
        var ht = document.querySelector('#titleOverlay .hero-title');
        var rr = ht && ht.getBoundingClientRect();
        if (rr && rr.width > 0) tr = { x: rr.left + rr.width / 2, y: rr.top + rr.height / 2, s: rr.height / (131 * ls) };
      }
      var lx = mx, lyy = yy;
      if (tr) { var e3 = eo(ot); lx = mx + (tr.x - mx) * e3; lyy = yy + (tr.y - yy) * e3; sx = sy = 1 + (tr.s - 1) * e3; }
      c.save(); c.translate(lx, lyy); c.scale(sx, sy); c.globalAlpha = a;
      drawF('logo', 0, 0, 0, ls, 1);
      // 闪光扫过（只高档）
      if (!I.low && t > 2.3 && t < 2.85) {
        var sp = (t - 2.3) / 0.55, r = ent('logo').res[I.res], k2 = ls / r.ppx, lw2 = r.fw * k2, lh2 = r.fh * k2;
        var oc = I._oc || (I._oc = document.createElement('canvas')); oc.width = Math.ceil(lw2 * dpr); oc.height = Math.ceil(lh2 * dpr);
        var o = oc.getContext('2d'); o.setTransform(dpr, 0, 0, dpr, 0, 0); o.clearRect(0, 0, lw2, lh2);
        o.drawImage(IMG.logo, 0, 0, r.fw, r.fh, 0, 0, lw2, lh2);
        o.globalCompositeOperation = 'source-atop';
        var gx2 = -lw2 * 0.3 + lw2 * 1.6 * sp, gg = o.createLinearGradient(gx2 - 60, 0, gx2 + 60, lh2 * 0.4);
        gg.addColorStop(0, 'rgba(255,255,255,0)'); gg.addColorStop(0.5, 'rgba(255,255,240,0.75)'); gg.addColorStop(1, 'rgba(255,255,255,0)');
        o.fillStyle = gg; o.fillRect(0, 0, lw2, lh2);
        c.drawImage(oc, -r.ox * k2, -r.oy * k2, lw2, lh2);
      }
      c.restore();
      c.restore();
      // 火星
      sparks.forEach(function (p) {
        var d = t - p.t; if (d < 0 || d > 0.5) return;
        var k = Math.sin(d / 0.5 * Math.PI);
        star4(mx + Math.cos(p.a) * lw * 0.55 * p.d, ly + Math.sin(p.a) * 95 * U * p.d, 11 * U * p.s * k, d * 3, '#ffe27a');
      });
      // 白闪
      if (bd >= 0 && bd < 0.16) { c.fillStyle = 'rgba(255,248,220,' + (0.55 * (1 - bd / 0.16)).toFixed(3) + ')'; c.fillRect(0, 0, W, H); }
    }
    // 开头 0.25s 从开屏的深色淡入（开屏自己也在淡出）
    if (t < 0.25) { c.fillStyle = 'rgba(26,16,10,' + (1 - t / 0.25).toFixed(3) + ')'; c.fillRect(0, 0, W, H); }
  }
})();
