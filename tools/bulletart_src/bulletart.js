  // ===== [BULLETART] 子弹 / 弹壳手绘切图（art_bullets_shells/final，MANIFEST §7）=====
  // 规则：按 @1x 画布像素 = 1 个游戏像素画（drawImage(img, -ax, -ay, w, h)，w/h/锚点取 @1x，见 D）；DPR≥1.5 用 @2x 文件但仍按 @1x 宽高画。
  // 懒加载：某张图第一次要画时才发请求（首包不含任何子弹图）；@2x 失败退 @1x，再失败就标坏。没加载好 / 坏图 / ?bulletart=0 → 返回 false，调用处走原来的画法。
  // 只改画面：判定半径、伤害、速度都不动；不消耗 Math.random。
  const BULLETART = (function () {
    let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
    const on = !(qs && qs.get('bulletart') === '0');
    const BASE = 'art/bullets/';
    const D = /*__BA_DIMS__*/null; // key -> [w, h, ax, ay]（@1x 画布宽高 + 锚点像素，构建时由 sprites.json 生成）
    const HI = (window.devicePixelRatio || 1) >= 1.5;
    const C = {};
    const st = { req: 0, ok: 0, err: 0, fallback2x: 0, drawn: {}, miss: 0 };
    function load(key) {
      const e = { img: new Image(), ok: false, bad: false, hi: HI };
      e.img.decoding = 'async';
      e.img.onload = function () { if (e.img.naturalWidth > 0) { e.ok = true; st.ok++; } else e.img.onerror(); };
      e.img.onerror = function () {
        if (e.hi) { e.hi = false; st.fallback2x++; e.img.src = BASE + key + '.png'; return; }
        e.bad = true; st.err++;
      };
      st.req++;
      e.img.src = BASE + key + (e.hi ? '%402x' : '') + '.png'; // '@' 写成 %40：与 retention/ 一致，避免 Pages/wrangler 307 跳转
      return e;
    }
    function img(key) {
      if (!on || !key || !D || !D[key]) return null;
      const e = C[key] || (C[key] = load(key));
      return e.ok ? e.img : null;
    }
    // 在当前变换下按锚点画；没好返回 false
    function draw(c, key) {
      const im = img(key); if (!im) { if (key) st.miss++; return false; }
      const d = D[key];
      c.drawImage(im, -d[2], -d[3], d[0], d[1]);
      st.drawn[key] = (st.drawn[key] || 0) + 1;
      return true;
    }
    const PLAIN = { smg: 1, pistol: 1, shotgun: 1, watch: 1 };
    // 玩家子弹选图：wid = 武器 id / 'turret'（绿）/ 'turret2'（过载青）；tier≥3 用 _t3；激光按等级 t1/t2/t3；火箭 12fps 两帧
    function pKey(wid, tier, t) {
      const tr = tier || 1, t3 = tr >= 3;
      if (wid === 'turret') return 'bullet_turret';
      if (wid === 'turret2') return 'bullet_turret_cyan';
      if (wid === 'laser') return 'bullet_laser_t' + (t3 ? 3 : (tr >= 2 ? 2 : 1));
      if (wid === 'rocket') return 'bullet_rocket' + (t3 ? '_t3' : '') + '_f' + ((Math.floor((t || 0) * 12) % 2) + 1);
      if (PLAIN[wid]) return 'bullet_' + wid + (t3 ? '_t3' : '');
      return null;
    }
    function hostWid(b) {
      if (b.cb1Turret) return b.color === '#22d3ee' ? 'turret2' : 'turret';
      return b.wid || null;
    }
    // 老房主（快照没有 b[5]）：按颜色 + 半径近似。激光 r=6 且颜色是等级色；#fb923c 霰弹 / 火箭同色同半径，只能当霰弹画（未区分）
    const COLOR_WID = { '#fbbf24': 'smg', '#60a5fa': 'pistol', '#fb923c': 'shotgun', '#38bdf8': 'watch', '#34d399': 'turret', '#22d3ee': 'turret2' };
    function widFromOld(color, r) {
      if (r === 6) return 'laser';
      return COLOR_WID[color] || null;
    }
    // 老房主（快照没有 eb[3]）：客机拿不到速度，只能按半径：≤6 吐酸怪（狙击也按它画）、7 Boss 扇形、7.5 炼狱火球（母皇环也按它画）
    function ekFromR(r) { if (!(r > 0)) return null; if (r <= 6) return 'spitter'; if (r < 7.25) return 'boss'; return 'inferno'; }
    // 快照编码（新房主）：sn.b 末尾 [5] 武器 id（未知 0）、[6] 朝向（弧度，两位小数，客机旋转用）；sn.eb 末尾 [3] 种类、狙击矛多 [4] 朝向
    function ang2(vx, vy) { return Math.round(Math.atan2(vy || 0, vx || 0) * 100) / 100; }
    function netB(b) { return [Math.round(b.x), Math.round(b.y), b.color, b.radius, b.tier || 1, hostWid(b) || 0, ang2(b.vx, b.vy)]; }
    function netEb(b) { return b.ek === 'sniper' ? [Math.round(b.x), Math.round(b.y), b.radius, 'sniper', ang2(b.vx, b.vy)] : [Math.round(b.x), Math.round(b.y), b.radius, b.ek || 0]; }
    // 老房主没有朝向：用上一帧快照里同色最近的子弹估方向（估不出就朝右）
    let prevSn = null, curSn = null, prevB = null; const estA = new WeakMap();
    function prep(sn) {
      if (sn === curSn) return;
      prevSn = curSn; curSn = sn; prevB = prevSn && prevSn.b;
      const bs = sn.b || [];
      for (const b of bs) {
        if (typeof b[6] === 'number' || !prevB) continue;
        let best = null, bd = 140;
        for (const p of prevB) { if (p[2] !== b[2]) continue; const d = Math.hypot(b[0] - p[0], b[1] - p[1]); if (d > 1 && d < bd) { bd = d; best = p; } }
        if (best) estA.set(b, Math.atan2(b[1] - best[1], b[0] - best[0]));
      }
    }
    // 客机：已 translate 到子弹坐标；画好返回 true
    function drawClientB(c, b, t) {
      const wid = (b.length > 5 && b[5]) ? b[5] : (b.length > 5 ? null : widFromOld(b[2], b[3]));
      const key = pKey(wid, b[4] || 1, t); if (!key || !img(key)) return false;
      const a = typeof b[6] === 'number' ? b[6] : (estA.get(b) || 0);
      c.save(); c.rotate(a); const okd = draw(c, key); c.restore(); return okd;
    }
    function drawClientE(c, eb) {
      const ek = eb.length > 3 ? (eb[3] || null) : ekFromR(eb[2]);
      const key = ek ? 'ebullet_' + ek : null; if (!key || !img(key)) return false;
      c.save(); c.translate(eb[0], eb[1]);
      if (ek === 'sniper' && typeof eb[4] === 'number') c.rotate(eb[4]);
      const okd = draw(c, key); c.restore(); return okd;
    }
    // 房主 / 单机敌弹：狙击矛按飞行方向转，其它中心对称不转
    function drawEnemy(c, eb) {
      const key = eb.ek ? 'ebullet_' + eb.ek : null; if (!key || !img(key)) return false;
      if (eb.ek === 'sniper') c.rotate(Math.atan2(eb.vy, eb.vx));
      return draw(c, key);
    }
    const api = { on, D, img, draw, pKey, hostWid, widFromOld, ekFromR, netB, netEb, prep, drawClientB, drawClientE, drawEnemy, st, C };
    try { window.__bulletart = api; } catch (e) {}
    return api;
  })();
