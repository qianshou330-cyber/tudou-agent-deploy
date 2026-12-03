  // ===== [GODOTFX] Godot 渲染的 16 帧卡通爆炸序列帧（design/vfx_godot_explosion/，gaps/godotfx/README.md）=====
  // 替换 11.8 层的 12 帧 exp_f 手绘爆炸（火箭溅射 / 自爆怪 / 爆破帽技能·地雷·连锁 / 精英·Boss 死亡 / 叶川之怒秒杀，全部走 spawnExplosion）。
  // 只改绘制：game.explosions 的生成、寿命、上限（FX_CAPS.explosions 高 8 / 低 4）、随机数消耗、快照全部不变。
  // 档位跟 VFX2「特效：高/低」：高档且 DPR≥1.5 用 @2x（512/帧），否则 @1x（256/帧）；切档后新图加载好才换，旧图释放。
  // 没加载好 / webp、png 都失败 / ?gfx=0 → 返回 false，调用处照旧画 exp_f 12 帧（原程序特效）。
  const GFX1 = (function () {
    let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
    const O = {
      on: !(qs && qs.get('gfx') === '0'),
      base: 'vfx_godot/',
      file: 'exp_godot_sheet',
      n: 16, cols: 4, fs: 256, ax: 128, ay: 133, // @1x 帧边长、锚点（爆炸原点）
      worldMul: 2.6,                              // 屏上帧边长 = 半径 r × 2.6（火球峰值半径 ≈ 0.8r，烟外沿 ≈ 1.25r）
      fadeFrom: 0.88,                             // 最后 12% 再整体淡出（帧里烟已缩小）
      split: !(qs && qs.get('gfxsplit') === '0'),   // 解码后按帧切小画布（默认开）
      lowDpr: 1.5, fmt: ['webp', 'png'], delayMs: 1200
    };
    const BB = __GFX1_BB__; // @1x 每帧不透明包围盒 [x,y,w,h]（外扩 2px），apply_godotfx.py 构建时从素材算出
    const st = { loads: 0, loaded: 0, fails: 0, drawn: 0, fallback: 0, swaps: 0 };
    const IMG = {}; let cur = null, started = false;
    function quality() { try { return (typeof VFX2 !== 'undefined' && VFX2.quality === 'low') ? 'low' : 'high'; } catch (e) { return 'high'; } }
    function resNow() { return quality() === 'low' ? '1x' : ((window.devicePixelRatio || 1) >= O.lowDpr ? '2x' : '1x'); }
    // 解码后按帧切成小画布（只保留包围盒），避免每帧从 2048² 大图取样（无头 SwiftShader 实测大图 drawImage 主线程 +20ms/帧）
    function slice(im, k) {
      const out = [], fs = O.fs * k;
      for (let i = 0; i < O.n; i++) {
        const b = BB[i]; if (!b || b[2] <= 0) { out.push(null); continue; }
        const cv = document.createElement('canvas'); cv.width = b[2] * k; cv.height = b[3] * k;
        cv.getContext('2d').drawImage(im, (i % O.cols) * fs + b[0] * k, ((i / O.cols) | 0) * fs + b[1] * k, b[2] * k, b[3] * k, 0, 0, b[2] * k, b[3] * k);
        out.push(cv);
      }
      return out;
    }
    function load(e) {
      if (e.fi >= O.fmt.length) { e.fail = true; st.fails++; return; }
      const im = new Image(); st.loads++;
      const ok = () => { e.img = im; if (O.split) { try { e.fr = slice(im, e.r === '2x' ? 2 : 1); } catch (er) { e.fr = null; } } e.ok = true; st.loaded++; };
      im.onload = () => { if (!(im.naturalWidth > 0)) { e.fi++; load(e); return; } if (im.decode) im.decode().then(ok, ok); else ok(); };
      im.onerror = () => { e.fi++; load(e); };
      im.src = O.base + O.file + (e.r === '2x' ? '@2x' : '') + '.' + O.fmt[e.fi];
    }
    function want() {
      const r = resNow();
      let e = IMG[r];
      if (!e) { e = IMG[r] = { r, img: null, ok: false, fail: false, fi: 0 }; load(e); }
      if (e.ok && cur !== e) { cur = e; st.swaps++; for (const k in IMG) if (IMG[k] !== e && IMG[k].ok) delete IMG[k]; }
      if (!cur && e.fail) { const o = IMG[r === '2x' ? '1x' : '2x']; if (!o) { IMG[r === '2x' ? '1x' : '2x'] = { r: r === '2x' ? '1x' : '2x', img: null, ok: false, fail: false, fi: 0 }; load(IMG[r === '2x' ? '1x' : '2x']); } else if (o.ok) cur = o; }
      return cur;
    }
    if (O.on) { try { setTimeout(() => { started = true; want(); }, O.delayMs); } catch (e) {} }
    // 11.8 层每个爆炸调用一次；画了返回 true
    function draw(c, ex) {
      if (!O.on) return false;
      const e = started ? want() : null;
      if (!e || !e.ok) { st.fallback++; return false; }
      const p = Math.min(1, Math.max(0, 1 - ex.life / ex.maxLife));
      const fr = Math.min(O.n - 1, Math.floor(p * O.n));
      const k = e.r === '2x' ? 2 : 1, fs = O.fs * k, sc = ex.r * O.worldMul / O.fs;
      const b = BB[fr]; if (!b || b[2] <= 0) return true;
      c.save();
      c.translate(ex.x, ex.y);
      c.rotate(ex.rot);
      c.globalAlpha = p > O.fadeFrom ? Math.max(0, 1 - (p - O.fadeFrom) / (1 - O.fadeFrom)) : 1;
      if (e.fr && e.fr[fr]) c.drawImage(e.fr[fr], (b[0] - O.ax) * sc, (b[1] - O.ay) * sc, b[2] * sc, b[3] * sc);
      else c.drawImage(e.img, (fr % O.cols) * fs + b[0] * k, ((fr / O.cols) | 0) * fs + b[1] * k, b[2] * k, b[3] * k,
        (b[0] - O.ax) * sc, (b[1] - O.ay) * sc, b[2] * sc, b[3] * sc);
      c.restore();
      st.drawn++;
      return true;
    }
    const api = { O, st, IMG, draw, resNow, ready() { return !!(cur && cur.ok); }, preload() { started = true; return want(); }, get res() { return cur ? cur.r : null; } };
    try { window.__gfx1 = api; } catch (e) {}
    return api;
  })();

