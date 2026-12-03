  // ===== [BULLETART] 子弹 / 弹壳手绘切图（art_bullets_shells/final，MANIFEST §7）=====
  // 规则：按 @1x 画布像素 = 1 个游戏像素画（drawImage(img, -ax, -ay, w, h)，w/h/锚点取 @1x，见 D）；DPR≥1.5 用 @2x 文件但仍按 @1x 宽高画。
  // 加载：[BULLETART2] window.onload 之后、标题页可点（开屏和 #tfxIntro 都已去掉）才开始预加载，优先级 fetchPriority=low，同时最多 2 路，避免抢首包/进局资源。点开始后暂停新请求，直到 state==='playing' 再继续。开局武器优先，再其它玩家弹、敌弹、弹壳。只取当前 DPR 那一档。玩游戏时某张图第一次要画仍会按需发起（high）。没加载好 / 坏图 / ?bulletart=0 → 返回 false，调用处走原来的画法。
  // 火箭：[BULLETART2] _f1/_f2（T3 为 t3_f1/f2）两帧都到才切新图，否则一直走旧画法，避免两帧分开到达时新旧来回闪。
  // 只改画面：判定半径、伤害、速度都不动；不消耗 Math.random。
  const BULLETART = (function () {
    let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
    const on = !(qs && qs.get('bulletart') === '0');
    const BASE = 'art/bullets/';
    const D = /*__BA_DIMS__*/null; // key -> [w, h, ax, ay]（@1x 画布宽高 + 锚点像素，构建时从基线抄过来）
    const HI = (window.devicePixelRatio || 1) >= 1.5;
    const C = {};
    const st = { req: 0, ok: 0, err: 0, fallback2x: 0, drawn: {}, miss: 0, pre: 0, preStart: 0, holdN: 0 };
    const PAIR = { bullet_rocket_f1: 'bullet_rocket_f2', bullet_rocket_f2: 'bullet_rocket_f1', bullet_rocket_t3_f1: 'bullet_rocket_t3_f2', bullet_rocket_t3_f2: 'bullet_rocket_t3_f1' };
    const PLAIN = { smg: 1, pistol: 1, shotgun: 1, watch: 1 };
    let inflight = 0, preOn = false, startHeld = false, lastSel = null;
    function load(key, prio) {
      const e = { img: new Image(), ok: false, bad: false, hi: HI, pre: prio === 'low' };
      e.img.decoding = 'async';
      try { e.img.fetchPriority = prio || 'auto'; } catch (err) {}
      inflight++;
      if (e.pre) st.pre++;
      const done = function () { inflight = Math.max(0, inflight - 1); if (preOn) tickPre(); };
      e.img.onload = function () { if (e.img.naturalWidth > 0) { e.ok = true; st.ok++; done(); } else e.img.onerror(); };
      e.img.onerror = function () {
        if (e.hi) { e.hi = false; st.fallback2x++; e.img.src = BASE + key + '.png'; return; }
        e.bad = true; st.err++; done();
      };
      st.req++;
      e.img.src = BASE + key + (e.hi ? '%402x' : '') + '.png'; // '@' 写成 %40：与 retention/ 一致，避免 Pages/wrangler 307 跳转
      return e;
    }
    function ensure(key, prio) {
      if (!on || !key || !D || !D[key]) return null;
      if (!C[key]) C[key] = load(key, prio);
      const o = PAIR[key];
      if (o && !C[o]) C[o] = load(o, prio);
      return C[key];
    }
    function ready(key) {
      const e = key && C[key]; if (!e || !e.ok) return false;
      const o = PAIR[key]; return !o || (C[o] && C[o].ok);
    }
    function img(key) {
      if (!on || !key || !D || !D[key]) return null;
      ensure(key, 'high');
      return ready(key) ? C[key].img : null;
    }
    // 在当前变换下按锚点画；没好（含火箭缺一帧）返回 false
    function draw(c, key) {
      const im = img(key); if (!im) { if (key) st.miss++; return false; }
      const d = D[key];
      c.drawImage(im, -d[2], -d[3], d[0], d[1]);
      st.drawn[key] = (st.drawn[key] || 0) + 1;
      return true;
    }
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
    function keysForWid(wid) {
      if (wid === 'rocket') return ['bullet_rocket_f1', 'bullet_rocket_f2', 'bullet_rocket_t3_f1', 'bullet_rocket_t3_f2'];
      if (wid === 'laser') return ['bullet_laser_t1', 'bullet_laser_t2', 'bullet_laser_t3'];
      if (PLAIN[wid]) return ['bullet_' + wid, 'bullet_' + wid + '_t3'];
      if (wid === 'wrench' || wid === 'turret' || wid === 'turret2') return ['bullet_turret', 'bullet_turret_cyan'];
      return [];
    }
    function preferWids() {
      const ids = [];
      function add(w) { if (w && ids.indexOf(w) < 0) ids.push(w); }
      try {
        const cid = (typeof selectedCharId !== 'undefined' && selectedCharId) || 'balanced';
        const ch = (typeof CHARACTERS !== 'undefined') ? CHARACTERS.find(c => c.id === cid) : null;
        if (ch && ch.weapon) add(ch.weapon);
        if (typeof cb1Loadout === 'function') { const ld = cb1Loadout(cid); if (ld && ld.w) add(ld.w); }
      } catch (err) {}
      try { if (typeof game !== 'undefined' && game && game.weapons) for (const w of game.weapons) add(w.id); } catch (err) {}
      return ids;
    }
    function allKeysInOrder() {
      const out = [], seen = {};
      function add(k) { if (k && D[k] && !seen[k]) { seen[k] = 1; out.push(k); } }
      for (const w of preferWids()) for (const k of keysForWid(w)) add(k);
      for (const w of ['pistol', 'smg', 'shotgun', 'rocket', 'laser', 'watch', 'wrench']) for (const k of keysForWid(w)) add(k);
      for (const k of ['ebullet_spitter', 'ebullet_sniper', 'ebullet_inferno', 'ebullet_boss', 'ebullet_boss_final']) add(k);
      const shells = { pistol: 'shell_pistol', smg: 'shell_smg', shotgun: 'shell_shotgun' };
      for (const w of preferWids()) if (shells[w]) add(shells[w]);
      for (const k of ['shell_pistol', 'shell_smg', 'shell_shotgun']) add(k);
      return out;
    }
    function titleReady() {
      try { return !!(document.getElementById('startBtn') && !document.getElementById('splash') && !document.getElementById('tfxIntro')); }
      catch (err) { return false; }
    }
    function holding() {
      try { if (typeof state !== 'undefined' && state === 'playing') { startHeld = false; return false; } } catch (err) {}
      return startHeld;
    }
    function tickPre() {
      if (!on || !preOn) return;
      if (!titleReady() || holding()) { setTimeout(tickPre, 80); return; }
      try {
        const cid = (typeof selectedCharId !== 'undefined') ? selectedCharId : null;
        if (cid && cid !== lastSel) lastSel = cid;
      } catch (err) {}
      const q = allKeysInOrder();
      for (let i = 0; i < q.length && inflight < 2; i++) {
        const k = q[i];
        if (!C[k]) ensure(k, 'low');
      }
      if (inflight === 0 && q.every(k => C[k])) return;
      if (inflight < 2) setTimeout(tickPre, 80);
    }
    function bindStartHold() {
      function arm() { if (!startHeld) { startHeld = true; st.holdN++; } }
      ['startBtn', 'startCoopBtn'].forEach(function (id) {
        const el = document.getElementById(id);
        if (el && !el.__ba2Hold) { el.__ba2Hold = 1; el.addEventListener('click', arm, true); }
      });
    }
    function bootPreload() {
      if (!on) return;
      const wait = function () {
        if (!titleReady()) { setTimeout(wait, 50); return; }
        preOn = true; st.preStart = Math.round(performance.now()); bindStartHold(); tickPre();
      };
      wait();
    }
    if (on) {
      if (document.readyState === 'complete') setTimeout(bootPreload, 0);
      else window.addEventListener('load', function () { setTimeout(bootPreload, 0); });
    }
    const api = { on, D, img, draw, pKey, hostWid, widFromOld, ekFromR, netB, netEb, prep, drawClientB, drawClientE, drawEnemy, ready, ensure, st, C, PAIR };
    try { window.__bulletart = api; } catch (e) {}
    return api;
  })();
