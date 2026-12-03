  // ===== [GODOTFX2] Godot 渲染的卡通「叶川之怒」（design/vfx_godot_wrath/，gaps/godotfx2/README.md）=====
  // 替换 11.75 层的 16 帧 wrath_f 手绘旋涡：火焰旋涡核心 4 帧沸腾循环（代码旋转）+ 青/金两道带尖刺冲击环（按弧段贴条带，任意半径厚度不变、不糊）
  // + 金色光芒尖刺 + 青色能量碎片四散。只改绘制：wrathVfxTimer / wrathMaxTime / 快照 wt / 随机数消耗全部不变（碎片方向用固定哈希）。
  // 档位跟 VFX2「特效：高/低」：高档且 DPR≥1.5 用 @2x，否则 @1x；低档光芒 8 根、碎片 6 片、环分段减半。
  // 没加载好 / webp、png 都失败 / ?gfx2=0 → 返回 false，调用处照旧画原 16 帧 wrath_f。
  const GFX2 = (function () {
    let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
    const O = {
      on: !(qs && qs.get('gfx2') === '0'),
      base: 'vfx_godot/', lowDpr: 1.5, fmt: ['webp', 'png'], delayMs: 2500,
      coreMax: 440,        // 核心帧边长（世界单位）；@2x 每帧 768px（桌面镜头约 0.9 CSS/世界单位，DPR2 下约 1:1）
      coreFps: 12,         // 核心沸腾循环帧率（4 帧循环）
      seg: { high: 44, low: 88 },   // 冲击环每段弧长（世界单位）
      rays: { high: 12, low: 8 }, shards: { high: 12, low: 6 },
      skip: {}            // 仅测试：{ core, rays, rings, shards, glow } 置 true 跳过该层
    };
    const M = __GFX2_META__; // make_sheets.py 生成：核心每帧包围盒、部件矩形（@1x）
    const st = { loads: 0, loaded: 0, fails: 0, drawn: 0, fallback: 0, swaps: 0, segs: 0 };
    const IMG = {}; let cur = null, started = false;
    function quality() { try { return (typeof VFX2 !== 'undefined' && VFX2.quality === 'low') ? 'low' : 'high'; } catch (e) { return 'high'; } }
    function resNow() { return quality() === 'low' ? '1x' : ((window.devicePixelRatio || 1) >= O.lowDpr ? '2x' : '1x'); }
    function cut(im, x, y, w, h) { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; cv.getContext('2d').drawImage(im, x, y, w, h, 0, 0, w, h); return cv; }
    // 解码后切成小画布（核心按帧包围盒），大图随即释放
    function slice(e) {
      const k = e.k, C = M.core, fs = C.fs * k, P = M.parts;
      e.core = C.bb.map((b, i) => cut(e.im.core, (i % C.cols) * fs + b[0] * k, ((i / C.cols) | 0) * fs + b[1] * k, b[2] * k, b[3] * k));
      const R = (n) => { const r = P[n]; return cut(e.im.parts, r[0] * k, r[1] * k, r[2] * k, r[3] * k); };
      e.ringC = R('ring_cyan'); e.ringG = R('ring_gold'); e.ray = R('ray');
      e.shard = [0, 1, 2, 3].map(i => R('shard' + i));
      e.im = null;
    }
    function loadOne(e, key, file) {
      let fi = 0;
      const go = () => {
        if (fi >= O.fmt.length) { e.fail = true; st.fails++; return; }
        const im = new Image(); st.loads++;
        const ok = () => { e.im[key] = im; st.loaded++; if (e.im.core && e.im.parts && !e.fail) { try { slice(e); e.ok = true; } catch (er) { e.fail = true; st.fails++; } } };
        im.onload = () => { if (!(im.naturalWidth > 0)) { fi++; go(); return; } if (im.decode) im.decode().then(ok, ok); else ok(); };
        im.onerror = () => { fi++; go(); };
        im.src = O.base + file + (e.k === 2 ? '@2x' : '') + '.' + O.fmt[fi];
      };
      go();
    }
    function mk(r) { const e = IMG[r] = { r, k: r === '2x' ? 2 : 1, im: {}, ok: false, fail: false }; loadOne(e, 'core', 'wrath_core'); loadOne(e, 'parts', 'wrath_parts'); return e; }
    function want() {
      const r = resNow();
      const e = IMG[r] || mk(r);
      if (e.ok && cur !== e) { cur = e; st.swaps++; for (const k in IMG) if (IMG[k] !== e && IMG[k].ok) delete IMG[k]; }
      if (!cur && e.fail) { const r2 = r === '2x' ? '1x' : '2x'; const o = IMG[r2] || mk(r2); if (o.ok) cur = o; }
      return cur;
    }
    if (O.on) { try { setTimeout(() => { started = true; want(); }, O.delayMs); } catch (e) {} }
    const H = (i, s) => { const v = Math.sin(i * 12.9898 + s * 78.233) * 43758.5453; return v - Math.floor(v); };
    const cl = (v) => v < 0 ? 0 : (v > 1 ? 1 : v);
    // 冲击环：把横向无缝条带按弧段贴成圆（条带上沿=外沿）；每段直接 setTransform，屏幕外的段跳过
    function ring(c, cv, k, base, R, T, a0, alpha, lo) {
      if (alpha <= 0.01 || R <= 4) return;
      const P = M.parts, bodyK = P._ring_body[1] - P._ring_body[0];
      const bw = cv.width, bh = cv.height;                   // 条带源宽、源高
      const Hd = T / bodyK, s = Hd / bh;                       // 世界单位/源像素
      const per = bw / 8, circ = Math.PI * 2 * R;
      const nP = Math.max(4, Math.round(circ / (per * s)));    // 整圈整数个尖刺周期 → 无接缝
      const N = Math.max(16, Math.min(220, Math.ceil(circ / O.seg[lo ? 'low' : 'high'])));
      const sw = nP * per / N, dA = Math.PI * 2 / N, L = 2 * R * Math.sin(dA / 2) * 1.05;
      const A = base.a, B = base.b, Cc = base.c, D = base.d, E = base.e, F = base.f;
      const cw = c.canvas.width, ch = c.canvas.height, sc = Math.hypot(A, B), mg = (Hd + L) * sc;
      c.globalAlpha = alpha;
      for (let i = 0; i < N; i++) {
        const th = a0 + (i + 0.5) * dA, ct = Math.cos(th), sn = Math.sin(th);
        const tx = ct * R, ty = sn * R;
        const ex = A * tx + Cc * ty + E, ey = B * tx + D * ty + F;
        if (ex < -mg || ey < -mg || ex > cw + mg || ey > ch + mg) continue;
        // 局部 x 轴 = 切向，局部 +y = 指向圆心
        const cp = -sn, sp = ct; // cos/sin(th+90°)
        c.setTransform(A * cp + Cc * sp, B * cp + D * sp, -A * sp + Cc * cp, -B * sp + D * cp, ex, ey);
        const sx = (i * sw) % bw, sw2 = Math.min(sw * 1.05, bw);
        if (sx + sw2 <= bw) c.drawImage(cv, sx, 0, sw2, bh, -L / 2, -Hd / 2, L, Hd);
        else { const w1 = bw - sx, f = w1 / sw2; // 跨条带尾部：分两段取（条带横向无缝）
          c.drawImage(cv, sx, 0, w1, bh, -L / 2, -Hd / 2, L * f, Hd);
          c.drawImage(cv, 0, 0, sw2 - w1, bh, -L / 2 + L * f, -Hd / 2, L * (1 - f), Hd); }
        st.segs++;
      }
      c.setTransform(base);
    }
    // 11.75 层调用；画了返回 true（含开场全屏闪光）
    function draw(c, g) {
      if (!O.on) return false;
      const e = started ? want() : null;
      if (!e || !e.ok) { st.fallback++; return false; }
      const maxT = g.wrathMaxTime || 1.90;
      const p = cl(1 - g.wrathVfxTimer / maxT), T = p * maxT, lo = quality() === 'low', k = e.k;
      if (p < 0.10) { // 与原版相同的全屏黄光一闪
        c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = '#fde047';
        c.globalAlpha = (1 - p / 0.10) * 0.28; c.fillRect(-HALF_ARENA, -HALF_ARENA, ARENA_SIZE, ARENA_SIZE); c.restore();
      }
      // 核心尺寸：0.10 前回弹弹出，0.55 后加速旋转向内坍缩（缩到 0.2），0.80 后淡出
      const q0 = cl(p / 0.10), back = 1 + 2.2 * Math.pow(q0 - 1, 3) + 1.2 * Math.pow(q0 - 1, 2);
      let D = O.coreMax * (p < 0.10 ? Math.max(0.05, back) : 1);
      const qc = cl((p - 0.55) / 0.45);
      if (qc > 0) D *= 1 - 0.8 * qc * qc;
      const coreA = p > 0.80 ? cl(1 - (p - 0.80) / 0.20) : 1;
      c.save();
      // 底光（同原版：青→金，加色）
      if (!O.skip.glow) { c.globalCompositeOperation = 'lighter'; c.globalAlpha = coreA * 0.22;
      c.fillStyle = p < 0.5 ? '#22d3ee' : '#fbbf24';
      c.beginPath(); c.arc(0, 0, D * 0.62, 0, Math.PI * 2); c.fill(); }
      c.globalCompositeOperation = 'source-over';
      const base = c.getTransform(); st.sc = Math.hypot(base.a, base.b);
      // 金色光芒尖刺（核心背后，旋转外射）
      { const q = (p - 0.02) / 0.40;
        if (q > 0 && q < 1 && !O.skip.rays) {
          const n = O.rays[lo ? 'low' : 'high'], rc = e.ray, rp = M.parts._ray_pad;
          const grow = 1 - Math.pow(1 - cl(q / 0.45), 3), fade = q > 0.6 ? 1 - (q - 0.6) / 0.4 : 1;
          c.globalAlpha = cl(fade * 1.2);
          for (let j = 0; j < n; j++) {
            const th = j * Math.PI * 2 / n + p * 0.9 + (H(j, 3) - 0.5) * 0.25;
            const len = (j % 2 ? 480 : 720) * (0.85 + 0.3 * H(j, 5)) * grow * (q > 0.6 ? 1 - (q - 0.6) / 0.4 * 0.5 : 1);
            if (len < 8) continue;
            const w = len * 0.13, r0 = 40 + D * 0.12;       // 比贴图原比例(1:4)更细，纯色平涂横向压缩不影响清晰度
            c.setTransform(base); c.rotate(th + Math.PI / 2);
            c.drawImage(rc, -w / 2, -(r0 + len) + len * rp * 0.25, w, len);
          }
          c.setTransform(base);
        } }
      // 冲击环：先金后青（青在上）
      { const q = (p - 0.12) / 0.48;
        if (q > 0 && q < 1 && !O.skip.rings) { const ee = 1 - Math.pow(1 - q, 2.2); ring(c, e.ringG, k, base, 80 + 870 * ee, 40 - 28 * q, -p * 0.6, q > 0.75 ? (1 - q) / 0.25 : 1, lo); } }
      { const q = p / 0.45;
        if (q > 0 && q < 1 && !O.skip.rings) { const ee = 1 - Math.pow(1 - q, 2.2); ring(c, e.ringC, k, base, 120 + 1030 * ee, 46 - 32 * q, p * 0.8, q > 0.75 ? (1 - q) / 0.25 : 1, lo); } }
      // 青色能量碎片四散
      { const q = (p - 0.05) / 0.65;
        if (q > 0 && q < 1 && !O.skip.shards) {
          const n = O.shards[lo ? 'low' : 'high'];
          for (let j = 0; j < n; j++) {
            const h1 = H(j, 11), h2 = H(j, 13), th = j * Math.PI * 2 / n + (h1 - 0.5) * 0.45;
            const dist = 60 + 700 * (0.7 + 0.3 * h2) * (1 - Math.pow(1 - q, 2.5));
            const sz = 92 * (0.8 + 0.4 * h1) * (q < 0.08 ? q / 0.08 : 1);
            c.globalAlpha = q > 0.7 ? (1 - q) / 0.3 : 1;
            c.setTransform(base); c.translate(Math.cos(th) * dist, Math.sin(th) * dist); c.rotate(th + q * 7 * (h2 - 0.5) * 2);
            c.drawImage(e.shard[j % 4], -sz / 2, -sz / 2, sz, sz);
          }
          c.setTransform(base);
        } }
      // 火焰旋涡核心（4 帧沸腾循环 + 代码旋转）
      if (!O.skip.core) { const C = M.core, fr = Math.floor(T * O.coreFps) % C.n, b = C.bb[fr], cv = e.core[fr], s = D / C.fs;
        c.globalAlpha = coreA; c.rotate(T * 2.4 + qc * qc * 5);
        c.drawImage(cv, (b[0] - C.fs / 2) * s, (b[1] - C.fs / 2) * s, b[2] * s, b[3] * s); }
      c.restore();
      st.drawn++;
      return true;
    }
    const api = { O, st, IMG, draw, resNow, ready() { return !!(cur && cur.ok); }, preload() { started = true; return want(); }, get res() { return cur ? cur.r : null; } };
    try { window.__gfx2 = api; } catch (e) {}
    return api;
  })();

