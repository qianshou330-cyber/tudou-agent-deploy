  // ===== [HITFX] Godot 美术工厂第二批：打击感 / 场景 / 掉落演出（design/godot_hitfx/，gaps/hitfx/README.md）=====
  // 1) 打击感：按武器出不同命中序列帧（子弹/霰弹/激光/麻醉针/刀光/血镰/扳手），暴击大爆点 + 单人顿帧，击杀白闪 pop。
  // 2) 场景：每 5 波换场景（荒漠 → 毒林 → 冰原夜 → 熔岩）：地表调色交叉淡入、场外两层视差深渊、地面摇草/云影/光柱/烟/飘尘。
  // 3) 掉落：宝箱光柱、宝箱被拿走时开箱序列帧、开箱弹窗开箱动画、升级卡牌翻面揭示。
  // 纯表现层：不改游戏逻辑/随机数（自带 PRNG，不碰 Math.random）；联机只加 1 个可选顶层快照字段 hf（每条 ft 的武器码），旧客机忽略；
  // 新客机遇旧房主（无 hf）→ 命中照旧走 VFX2 火花。顿帧只在单人（联机房主会拖慢所有人，跳过）。
  // 档位跟「特效：高/低」（低：@1x、上限减半、无云影/光柱/烟、草不摇、无全屏闪）；「震屏」关或「减少动态」开 → 不顿帧、不全屏闪、卡牌不翻面。
  // ?hitfx=0 全关（回到 merge1 表现）；素材没加载好/加载失败 → 各处自动退回原画法。
  const HITFX = (function () {
    let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
    const OFF = !!(qs && qs.get('hitfx') === '0');
    const SKIP = {}; try { ((qs && qs.get('hitfxskip')) || '').split(',').forEach(k => { if (k) SKIP[k] = 1; }); } catch (e) {} // 仅测性能用：shadow,grass,shaft,wisp,mote,hits,arena,backdrop,cliff
    const M = __HITFX_MANIFEST__;
    const P = __HITFX_PARAMS__;
    let seed = 0x3C6EF372 >>> 0;
    function rnd() { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
    const st = { loads: 0, loaded: 0, fails: 0, hostHits: 0, clientHits: 0, drawn: 0, skipCap: 0, crits: 0, kills: 0, stops: 0, flashes: 0,
      hfTx: 0, hfRx: 0, trim: 0, trims: 0, ftEma: 0, scene: 0, sceneSwaps: 0, crates: 0, crateOpens: 0, modalChest: 0, cards: 0, fallback: 0 };
    function low() { try { return typeof VFX2 !== 'undefined' && VFX2.quality === 'low'; } catch (e) { return false; } }
    function calm() { // 震屏关 / 减少动态 → 不顿帧、不全屏闪
      try { if (window.AnimUpgrade && AnimUpgrade.shakeEnabled === false) return true; } catch (e) {}
      try { if (localStorage.getItem('tudou_agent_reduce_motion') === '1') return true; } catch (e) {}
      try { return !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
    }
    function resNow() { return (!low() && (window.devicePixelRatio || 1) >= 1.5) ? 2 : 1; }
    function coop() { try { return net.mode === 'host' || net.mode === 'client'; } catch (e) { return false; } }
    // ---------- 素材加载（webp → png；按帧切小画布，避免大图取样）----------
    const IMG = {}; let started = false;
    function load(name, k, cb) {
      const key = name + '@' + k; if (IMG[key]) return IMG[key];
      const e = IMG[key] = { ok: false, fail: false, img: null, fi: 0, fr: null };
      const fmts = ['webp', 'png'];
      const go = () => {
        if (e.fi >= fmts.length) { e.fail = true; st.fails++; return; }
        const im = new Image(); st.loads++;
        im.onload = () => {
          if (!(im.naturalWidth > 0)) { e.fi++; go(); return; }
          const fin = () => { e.img = im; try { if (cb) cb(e, im); } catch (er) {} e.ok = true; st.loaded++; };
          if (im.decode) im.decode().then(fin, fin); else fin();
        };
        im.onerror = () => { e.fi++; go(); };
        im.src = P.base + name + (k === 2 ? '@2x' : '') + '.' + fmts[e.fi];
      };
      go();
      return e;
    }
    function sliceGrid(meta, k, nOf, bbOf) { // → fr[row][i] = {cv, b}（b 为 @1x 包围盒）
      return (e, im) => {
        const rows = [], fw = meta.fw * k, fh = meta.fh * k, nr = Math.round(im.naturalHeight / fh);
        for (let r = 0; r < nr; r++) {
          const out = [];
          for (let i = 0; i < nOf(r); i++) {
            const b = bbOf ? bbOf(r, i) : [0, 0, meta.fw, meta.fh];
            if (!b || b[2] <= 0) { out.push(null); continue; }
            const cv = document.createElement('canvas'); cv.width = b[2] * k; cv.height = b[3] * k;
            cv.getContext('2d').drawImage(im, i * fw + b[0] * k, r * fh + b[1] * k, b[2] * k, b[3] * k, 0, 0, b[2] * k, b[3] * k);
            out.push({ cv, b });
          }
          rows.push(out);
        }
        e.fr = rows;
      };
    }
    function sliceLinear(meta, k, perRow) { // 多行图集按顺序展开成 1 行
      return (e, im) => {
        const out = [], fw = meta.fw * k, fh = meta.fh * k, cols = Math.round(im.naturalWidth / fw);
        for (let i = 0; i < meta.n; i++) {
          const b = meta.bbox ? meta.bbox[i] : [0, 0, meta.fw, meta.fh];
          if (!b || b[2] <= 0) { out.push(null); continue; }
          const cv = document.createElement('canvas'); cv.width = b[2] * k; cv.height = b[3] * k;
          cv.getContext('2d').drawImage(im, (i % cols) * fw + b[0] * k, ((i / cols) | 0) * fh + b[1] * k, b[2] * k, b[3] * k, 0, 0, b[2] * k, b[3] * k);
          out.push({ cv, b });
        }
        e.fr = out;
      };
    }
    const A = {}; // 当前分辨率的资源
    let resCur = 0;
    function want() {
      const k = resNow();
      if (k !== resCur) { resCur = k; for (const key in A) delete A[key]; }
      if (!A.hit) {
        A.hit = load(M.hit.file, k, sliceGrid(M.hit, k, (r) => M.hit.n[r] || 0, (r, i) => (M.hit.bbox[r] || [])[i]));
        A.pillar = load(M.pillar.file, k, sliceLinear(M.pillar, k));
        A.chest = load(M.chest.file, k, sliceLinear(M.chest, k));
        A.grass = load(M.grass.file, k, sliceGrid(M.grass, k, () => M.grass.n, null));
        A.motes = load(M.motes.file, k, sliceLinear({ fw: M.motes.fw, fh: M.motes.fh, n: M.motes.n }, k));
      }
      return A;
    }
    const S1 = {}; // 场景大图（1 档）
    function scn(name, cb) { return S1[name] || (S1[name] = load(name, 1, cb)); }
    if (!OFF) { try { setTimeout(() => { started = true; want(); scn('shadow'); scn(M.shafts.file, sliceLinear({ fw: M.shafts.fw, fh: M.shafts.fh, n: M.shafts.n }, 1)); scn(M.wisps.file, sliceLinear({ fw: M.wisps.fw, fh: M.wisps.fh, n: M.wisps.n }, 1)); }, P.delayMs); } catch (e) {} }
    function ready(e) { return started && e && e.ok && e.fr; }
    // ---------- 1. 打击感 ----------
    const ROW = {}; M.hit.rows.forEach((r, i) => { ROW[r] = i; });
    const WROW = { smg: 'bullet', pistol: 'bullet', shotgun: 'shotgun', laser: 'laser', watch: 'needle', knife: 'slash', spear: 'slash', cleaver: 'slash', scythe: 'blood', wrench: 'blunt', rocket: 'shotgun', blast: 'shotgun' };
    const LIFE = P.life, SIZE = P.size;
    const POOL = []; for (let i = 0; i < 40; i++) POOL.push({});
    let poolN = 0, now = 0, lastStop = -9, flashT = 0, flashA = 0;
    // 自适应两级：帧时间 EMA 持续约 2 秒 >24ms（<≈42fps）→ 1 级：砍纯氛围层（云影/光柱/烟/远景第二层，飘粒减半）；再 2 秒仍慢 → 2 级：草不摇、无飘粒、命中上限 28→capTrim。
    // <19ms 约 4 秒降一级；?hitfxtrim=0 关掉自适应
    const TRIM_OFF = !!(qs && qs.get('hitfxtrim') === '0'); let trim = 0, ftEma = 16.7, ftLast = 0, trimHi = 0, trimLo = 0;
    function trimTick() {
      const t = performance.now(); if (ftLast) { const d = Math.min(100, t - ftLast); ftEma += (d - ftEma) * 0.05; } ftLast = t;
      if (TRIM_OFF) return;
      if (ftEma > P.trimMs) { trimHi += 1; trimLo = 0; if (trim < 2 && trimHi > 120) { trim++; trimHi = 0; st.trims++; } }
      else if (ftEma < P.untrimMs) { trimLo += 1; trimHi = 0; if (trim && trimLo > 240) { trim--; trimLo = 0; } }
      else { trimHi = Math.max(0, trimHi - 1); }
      st.trim = trim; st.ftEma = Math.round(ftEma * 10) / 10;
    }
    let src = null; // 当前这次 damageEnemy 的武器（调用处设置/清空）
    const tagged = new WeakMap();
    function capHits() { return low() ? P.capLow : (trim >= 2 ? P.capTrim : P.capHigh); }
    function camOK(x, y, m) { const c = game.camera || { x: 0, y: 0 }; return Math.abs(x - c.x) <= viewW / 2 + m && Math.abs(y - c.y) <= viewH / 2 + m; }
    function push(row, x, y, rot, size, life) {
      if (poolN >= POOL.length || (row !== ROW.kill && poolN >= capHits())) { st.skipCap++; return; }
      const s = POOL[poolN++]; s.row = row; s.x = x; s.y = y; s.rot = rot; s.size = size; s.life = s.max = life;
    }
    function spawnHit(code, ex, ey, er, a, crit) {
      const k = low() ? P.lowScale : 1;
      const rowName = M.hit.rows[code] || 'bullet';
      const r = (er || 14) * 0.55;
      const hx = ex - Math.cos(a) * r, hy = ey - Math.sin(a) * r - 4;
      if (!camOK(hx, hy, 60)) return;
      if (crit) push(ROW.crit, ex, ey - 4, rnd() * 6.283, SIZE.crit * k * (0.92 + 0.16 * rnd()), LIFE.crit);
      const rot = (rowName === 'slash' || rowName === 'blood') ? a + (rnd() - 0.5) * 0.5 : (rowName === 'bullet' || rowName === 'shotgun' ? a : rnd() * 6.283);
      push(code, hx, hy, rot, (SIZE[rowName] || 56) * k * (0.9 + 0.2 * rnd()), LIFE[rowName] || 0.18);
    }
    function codeOf(id) { const r = WROW[id]; return r != null ? ROW[r] : ROW.bullet; }
    function hitStop(crit, killed) {
      if (!crit || coop() || calm() || !P.hitstopMs) return;
      if (game.animTime - lastStop < P.hitstopCd) return;
      lastStop = game.animTime;
      const s = (low() ? P.hitstopLowMs : P.hitstopMs) / 1000;
      game.hitStop = Math.max(game.hitStop || 0, s); st.stops++;
    }
    function bulletId(b) { // 子弹对象推断武器（不改子弹结构）
      if (!b) return null;
      if (b.isLaser) return 'laser';
      if (b.splashRadius > 0) return 'rocket';
      if (b.slowDur > 0) return 'watch';
      if (b.color === '#fb923c') return 'shotgun';
      if (b.color === '#60a5fa') return 'pistol';
      return 'smg';
    }
    // ---------- 2. 场景 ----------
    const SCENES = P.scenes;
    let sceneIdx = 0, scenePrev = -1, sceneT0 = -9, lastWave = 0;
    const graded = {}; // idx → canvas
    let cliffG = null; // 峭壁投影渐变（世界坐标固定，建一次）
    function waveNow() { try { if (net.mode === 'client' && net.remoteSnap && net.remoteSnap.w) return net.remoteSnap.w; } catch (e) {} return game.wave || 1; }
    function sceneOf(w) { return Math.max(0, Math.min(SCENES.length - 1, Math.floor(((w || 1) - 1) / P.wavesPerScene))); }
    function gradeTex(base, i) {
      const S = SCENES[i];
      if (SKIP.bake) { if (!S.grade) return base; }
      const gr = SKIP.bake ? null : A.grass && ready(A.grass) ? A.grass : null; // 草图集好了才烘（烘进去的草 = 不摇的那 2/3，运行时零开销）
      if (!S.grade && !gr) return base;
      if (graded[i] && graded[i].base === base && (graded[i].baked || !gr)) return graded[i].cv;
      for (const k in graded) if (+k !== i && +k !== scenePrev) delete graded[k];
      const cv = document.createElement('canvas'); cv.width = base.width; cv.height = base.height;
      const g = cv.getContext('2d'); g.drawImage(base, 0, 0);
      if (S.grade) {
        g.globalCompositeOperation = 'multiply'; g.fillStyle = S.grade[0]; g.fillRect(0, 0, cv.width, cv.height);
        g.globalCompositeOperation = 'source-over'; g.globalAlpha = S.grade[2]; g.fillStyle = S.grade[1]; g.fillRect(0, 0, cv.width, cv.height);
      }
      g.globalAlpha = 1; g.globalCompositeOperation = 'destination-in'; g.drawImage(base, 0, 0); // 保持原透明边
      g.globalCompositeOperation = 'source-over';
      if (gr) {
        const row = gr.fr[S.grass] || gr.fr[0], D = decoFor(i), gs = P.grassSize, ox = base.width / 2, oy = base.height / 2;
        g.globalAlpha = 0.95;
        for (const q of D.g) {
          if (q.anim) continue;
          const f = row[q.ph]; if (!f) continue;
          const sc = gs * q.sc / M.grass.fw;
          g.save(); g.translate(ox + q.x, oy + q.y); if (q.fl < 0) g.scale(-1, 1); drawImg(g, f, 0, 0, sc, 64, 64, M.grass.anchor[0], M.grass.anchor[1]); g.restore();
        }
        g.globalAlpha = 1;
      }
      graded[i] = { base, cv, baked: !!gr };
      return cv;
    }
    function updScene() {
      const w = waveNow();
      if (w !== lastWave) {
        lastWave = w;
        const ni = sceneOf(w);
        if (ni !== sceneIdx) { scenePrev = sceneIdx; sceneIdx = ni; sceneT0 = now; st.sceneSwaps++; }
        st.scene = sceneIdx;
        const S = SCENES[sceneIdx];
        if (S.far) { scn(S.far); scn(S.mid); }
      }
    }
    // 场景装饰位置（每个场景固定种子，避开中央祭坛 r<230 和边缘）
    const DECO = [];
    function decoFor(i) {
      if (DECO[i]) return DECO[i];
      let s = (0x9E3779B9 ^ (i * 2654435761)) >>> 0;
      const r = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
      const g = [], H = HALF_ARENA - 60;
      let guard = 0;
      while (g.length < P.grassN && guard++ < 600) {
        const x = (r() * 2 - 1) * H, y = (r() * 2 - 1) * H;
        if (Math.hypot(x, y) < 230) continue;
        if (g.some(q => Math.hypot(q.x - x, q.y - y) < 90)) continue;
        g.push({ x, y, ph: (r() * 8) | 0, sc: 0.8 + r() * 0.4, fl: r() < 0.5 ? -1 : 1, anim: g.length % P.grassAnimEvery === 0 });
      }
      const sh = [], sf = [], wi = [];
      for (let k = 0; k < 3; k++) sh.push({ x: (r() * 2 - 1) * H, y: (r() * 2 - 1) * H, sp: 10 + r() * 8, sc: 1.4 + r() * 0.8 });
      for (let k = 0; k < 3; k++) sf.push({ x: (r() * 2 - 1) * H, y: (r() * 2 - 1) * H, ph: r() * 6.283, sc: 0.9 + r() * 0.4 });
      for (let k = 0; k < 4; k++) wi.push({ x: (r() * 2 - 1) * H, y: (r() * 2 - 1) * H, sp: 6 + r() * 6, ph: r() * 6.283, sc: 1 + r() * 0.6 });
      return (DECO[i] = { g, sh, sf, wi });
    }
    function drawImg(c, fr, x, y, sc, fw, fh, ax, ay) { const b = fr.b; c.drawImage(fr.cv, x + (b[0] - ax) * sc, y + (b[1] - ay) * sc, b[2] * sc, b[3] * sc); }
    // ---------- 3. 掉落 ----------
    const crates = new Map(); let crateFrame = 0, crateLastT = 0;
    const OPEN = []; // 地图上的开箱动画
    // ---------- 样式（卡牌翻面 / 开箱弹窗）----------
    function css() {
      if (document.getElementById('hitfxCss')) return;
      const s = document.createElement('style'); s.id = 'hitfxCss';
      const cb = P.base + 'cardback' + (resNow() === 2 ? '@2x' : '') + '.webp', tr = P.base + 'tierrays' + (resNow() === 2 ? '@2x' : '') + '.webp';
      s.textContent = `
  .upgrade-card.hfx-card { position: relative; overflow: hidden; isolation: isolate; }
  .upgrade-card.hfx-card > * { position: relative; z-index: 1; animation: hfxFace 0.34s cubic-bezier(.2,1.3,.4,1) both; animation-delay: var(--hfx-d, 0s); }
  .upgrade-card.hfx-flip::after { content: ""; position: absolute; inset: 0; z-index: 3; pointer-events: none; border-radius: inherit; background: #3a2a22 url("${cb}") center/cover no-repeat;
    transform-origin: 50% 50%; animation: hfxBack 0.3s ease-in both; animation-delay: var(--hfx-d, 0s); }
  .upgrade-card.hfx-hi::before { content: ""; position: absolute; left: 50%; top: 38%; width: 190%; aspect-ratio: 1; z-index: 0; pointer-events: none; transform: translate(-50%, -50%);
    background: url("${tr}") center/contain no-repeat; opacity: 0; animation: hfxRaysIn 0.4s ease-out forwards, hfxSpin 9s linear infinite; animation-delay: calc(var(--hfx-d, 0s) + 0.18s), 0s; }
  .upgrade-card.tier-3.hfx-hi::before { filter: hue-rotate(235deg) saturate(1.4); }
  @keyframes hfxBack { 0% { transform: perspective(500px) rotateY(0deg); opacity: 1; } 99% { transform: perspective(500px) rotateY(90deg); opacity: 1; } 100% { transform: perspective(500px) rotateY(90deg); opacity: 0; } }
  @keyframes hfxFace { 0%, 45% { transform: scale(0.82); opacity: 0; } 100% { transform: none; opacity: 1; } }
  @keyframes hfxRaysIn { to { opacity: 0.5; } }
  @keyframes hfxSpin { from { rotate: 0deg; } to { rotate: 360deg; } }
  .hfx-chestwrap { position: relative; }
  .hfx-chest { position: absolute; left: 50%; top: 50%; width: 132px; height: 132px; transform: translate(-50%, -54%); pointer-events: none; z-index: 2; }
  .hfx-pop { animation: hfxPop 0.42s cubic-bezier(.2,1.5,.4,1) both; animation-delay: var(--hfx-pd, 0.5s); }
  @keyframes hfxPop { 0% { transform: scale(0.2); opacity: 0; } 100% { transform: none; opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { .upgrade-card.hfx-flip::after, .hfx-chest { display: none !important; } .upgrade-card.hfx-card > *, .hfx-pop { animation: none !important; } .upgrade-card.hfx-hi::before { animation: none !important; opacity: 0.4; } }
`;
      document.head.appendChild(s);
    }
    const api = {
      on: !OFF, st, P, M,
      get scene() { return sceneIdx; },
      // —— 打击感 ——
      setSrc(id) { src = id; },
      setBullet(b) { src = bulletId(b); },
      clr() { src = null; },
      pf() { try { return net.mode === 'host' ? net.pendingFloats.length : -1; } catch (e) { return -1; } },
      // damageEnemy 里 VFX2.hit 之前调用；画了返回 true（调用处就不画 VFX2 火花）
      hit(enemy, crit, sx, sy, pf0, killed) {
        if (OFF || !enemy) return false;
        const code = codeOf(src || 'smg');
        if (pf0 >= 0) { try { for (let i = pf0; i < net.pendingFloats.length; i++) tagged.set(net.pendingFloats[i], code); } catch (e) {} }
        if (crit) { st.crits++; hitStop(true, killed); }
        const e = started ? want().hit : null;
        if (!ready(e)) { st.fallback++; return false; }
        st.hostHits++;
        const a = (sx || sy) ? Math.atan2(enemy.y - sy, enemy.x - sx) : rnd() * 6.283;
        spawnHit(code, enemy.x, enemy.y, enemy.radius, a, crit);
        return true;
      },
      // 房主快照：ft 每条对应的武器码（'0'..'8'，未知 '-'）；全是未知时不发
      netHf(fts) {
        if (OFF || !fts || !fts.length) return undefined;
        let s = '', any = false;
        for (const f of fts) { const c = tagged.get(f); if (c != null) { s += c; any = true; } else s += '-'; }
        if (any) st.hfTx++;
        return any ? s : undefined;
      },
      // 客机：hf + ft 反推命中；画了返回 true（调用处就不走 VFX2.clientHits）
      clientHits(fts, hf, interp) {
        if (OFF || !fts || !fts.length || !interp || typeof hf !== 'string') return false;
        const e = started ? want().hit : null;
        if (!ready(e)) { st.fallback++; return false; }
        st.hfRx++;
        const list = Object.values(interp);
        const me = net.interpPlayers && net.interpPlayers[net.mySlot];
        for (let i = 0; i < fts.length; i++) {
          const f = fts[i], txt = String(f[2] || '');
          if (!/^\d+!?$/.test(txt)) continue;
          let best = null, bd = 1e9;
          for (const ie of list) {
            const dx = f[0] - ie.tx, dy = f[1] - (ie.ty - (ie.r || 16) - 4);
            if (Math.abs(dx) > 24 || Math.abs(dy) > 20) continue;
            const q = dx * dx + dy * dy; if (q < bd) { bd = q; best = ie; }
          }
          if (!best) continue;
          st.clientHits++;
          const ex = best.rx != null ? best.rx : best.tx, ey = best.ry != null ? best.ry : best.ty;
          const a = me ? Math.atan2(ey - me.ry, ex - me.rx) : rnd() * 6.283;
          const ch = hf.charAt(i), code = (ch >= '0' && ch <= '9') ? +ch : ROW.bullet;
          spawnHit(code, ex, ey, best.r, a, txt.indexOf('!') !== -1);
        }
        return true;
      },
      // 所有死亡（房主/客机都经过 spawnDeathFx）
      kill(x, y, opts) {
        if (OFF) return;
        st.kills++;
        const e = started ? want().hit : null;
        const big = !!(opts && (opts.elite || opts.boss));
        if (big && !low() && !calm()) { flashT = 0.12; flashA = opts.boss ? 0.32 : 0.2; st.flashes++; }
        if (!ready(e) || !camOK(x, y, 80)) return;
        const r = (opts && opts.radius) || 16;
        const k = low() ? P.lowScale : 1;
        push(ROW.kill, x, y - 2, rnd() * 6.283, Math.max(56, Math.min(170, r * 3.1 + 22)) * k * (big ? 1.25 : 1), LIFE.kill * (big ? 1.2 : 1));
      },
      update(dt) {
        if (OFF) return;
        now += dt;
        let j = 0;
        for (let i = 0; i < poolN; i++) { const s = POOL[i]; s.life -= dt; if (s.life > 0) { if (j !== i) { const tmp = POOL[j]; POOL[j] = s; POOL[i] = tmp; } j++; } }
        poolN = j;
        if (flashT > 0) flashT = Math.max(0, flashT - dt);
        for (let i = OPEN.length - 1; i >= 0; i--) { OPEN[i].t += dt; if (OPEN[i].t > P.chestLife) OPEN.splice(i, 1); }
      },
      // 世界层（VFX2.draw 之后）：命中/击杀/开箱
      draw(c) {
        if (OFF) return;
        // 宝箱消失 → 开箱（只认上一帧还在、相隔 <0.3s 的）
        const tnow = performance.now() / 1000;
        if (crates.size) {
          for (const [key, v] of crates) {
            if (v.f === crateFrame) continue;
            if (v.f === crateFrame - 1 && tnow - crateLastT < 0.3 && state === 'playing') { OPEN.push({ x: v.x, y: v.y, t: 0 }); st.crateOpens++; }
            crates.delete(key);
          }
        }
        crateFrame++; crateLastT = tnow;
        const R = started ? want() : null, a00 = c.globalAlpha;
        if (R && ready(R.chest) && OPEN.length) {
          const meta = M.chest, sc = P.chestWorld / meta.fw;
          for (const o of OPEN) {
            if (!camOK(o.x, o.y, 120)) continue;
            const p = Math.min(1, o.t / P.chestLife), fi = Math.min(meta.n - 1, Math.floor(p * meta.n));
            const fr = R.chest.fr[fi]; if (!fr) continue;
            c.globalAlpha = p > 0.8 ? Math.max(0, 1 - (p - 0.8) / 0.2) : 1;
            drawImg(c, fr, o.x, o.y + 8, sc, meta.fw, meta.fh, meta.anchor[0], meta.anchor[1]);
          }
          c.globalAlpha = a00;
        }
        if (!poolN || !R || !ready(R.hit) || SKIP.hits) return;
        const fr = R.hit.fr, a0 = c.globalAlpha;
        const BM = c.getTransform();
        for (let i = 0; i < poolN; i++) {
          const s = POOL[i], n = M.hit.n[s.row] || 8;
          const p = 1 - s.life / s.max, fi = Math.min(n - 1, Math.floor(p * n));
          const f = fr[s.row] && fr[s.row][fi]; if (!f) continue;
          const sc = s.size / M.hit.fw, cs = Math.cos(s.rot) * sc, sn = Math.sin(s.rot) * sc;
          c.setTransform(BM.a * cs + BM.c * sn, BM.b * cs + BM.d * sn, BM.c * cs - BM.a * sn, BM.d * cs - BM.b * sn, BM.a * s.x + BM.c * s.y + BM.e, BM.b * s.x + BM.d * s.y + BM.f);
          c.globalAlpha = p > 0.85 ? Math.max(0, 1 - (p - 0.85) / 0.15) : 1;
          c.drawImage(f.cv, f.b[0] - 64, f.b[1] - 64, f.b[2], f.b[3]);
          st.drawn++;
        }
        c.setTransform(BM); c.globalAlpha = a0;
      },
      // 世界层最后：精英/Boss 击杀全屏白闪（覆盖当前视野）
      drawTop(c) {
        if (OFF || flashT <= 0) return;
        const cam = game.camera || { x: 0, y: 0 };
        c.save(); c.globalAlpha = flashA * (flashT / 0.12); c.fillStyle = '#fffbe8';
        c.fillRect(cam.x - viewW / 2 - 60, cam.y - viewH / 2 - 60, viewW + 120, viewH + 120); c.restore();
      },
      // —— 场景 ——
      // render() 开头：画场外深渊（替代纯黑底）；只在视野露出场外时画
      backdrop(c) {
        if (OFF || SKIP.backdrop) return false;
        updScene();
        const S = SCENES[sceneIdx], cam = game.camera || { x: 0, y: 0 };
        const edge = HALF_ARENA - 30;
        if (Math.abs(cam.x) + viewW / 2 < edge && Math.abs(cam.y) + viewH / 2 < edge) return false;
        const far = S.far ? S1[S.far] : null, mid = S.mid ? S1[S.mid] : null;
        if (!far || !far.ok) return false;
        try {
          if (!far.pat) far.pat = c.createPattern(far.img, 'repeat');
          c.save(); c.fillStyle = far.pat;
          const ox = -((cam.x * P.parFar) % 512) - 512, oy = -((cam.y * P.parFar) % 512) - 512;
          c.translate(ox, oy); c.fillRect(0, 0, viewW + 1024, viewH + 1024); c.restore();
          if (mid && mid.ok && !trim && !low()) {
            if (!mid.pat) mid.pat = c.createPattern(mid.img, 'repeat');
            c.save(); c.fillStyle = mid.pat;
            const mx = -((cam.x * P.parMid + now * 6) % 512) - 512, my = -((cam.y * P.parMid) % 512) - 512;
            c.translate(mx, my); c.fillRect(0, 0, viewW + 1024, viewH + 1024); c.restore();
          }
          return true;
        } catch (e) { return false; }
      },
      // 地表：画调色后的场景地表（换场景时 1.6s 交叉淡入）；返回 true = 已画（调用处不再画原图）
      arena(c, base) {
        if (OFF || !base || SKIP.arena) return false;
        updScene();
        const k = Math.min(1, (now - sceneT0) / P.sceneFade);
        if (k < 1 && scenePrev >= 0) {
          c.drawImage(gradeTex(base, scenePrev), -HALF_ARENA, -HALF_ARENA);
          c.globalAlpha = k; c.drawImage(gradeTex(base, sceneIdx), -HALF_ARENA, -HALF_ARENA); c.globalAlpha = 1;
        } else c.drawImage(gradeTex(base, sceneIdx), -HALF_ARENA, -HALF_ARENA);
        // 峭壁外沿投影（场外一圈渐变，像深渊落差）
        const S = SCENES[sceneIdx], g = P.cliffShade;
        const cmC = game.camera || { x: 0, y: 0 };
        if (S.far && !SKIP.cliff && (Math.abs(cmC.x) + viewW / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + viewH / 2 > HALF_ARENA - 10)) {
          c.save();
          if (!cliffG) cliffG = [];
          const sides = [[-HALF_ARENA - g, -HALF_ARENA - g, ARENA_SIZE + 2 * g, g, 0, 1], [-HALF_ARENA - g, HALF_ARENA, ARENA_SIZE + 2 * g, g, 0, -1], [-HALF_ARENA - g, -HALF_ARENA, g, ARENA_SIZE, 1, 0], [HALF_ARENA, -HALF_ARENA, g, ARENA_SIZE, -1, 0]];
          for (let si = 0; si < 4; si++) {
            const sd = sides[si];
            const gr = cliffG[si] || (cliffG[si] = sd[4] ? c.createLinearGradient(sd[4] > 0 ? sd[0] + g : sd[0], 0, sd[4] > 0 ? sd[0] : sd[0] + g, 0) : c.createLinearGradient(0, sd[5] > 0 ? sd[1] + g : sd[1], 0, sd[5] > 0 ? sd[1] : sd[1] + g));
            if (!gr._hf) { gr.addColorStop(0, 'rgba(6,4,8,0.85)'); gr.addColorStop(1, 'rgba(6,4,8,0)'); gr._hf = 1; }
            c.fillStyle = gr; c.fillRect(sd[0], sd[1], sd[2], sd[3]);
          }
          c.restore();
        }
        return true;
      },
      // 地面装饰层（地表装饰之后、角色/怪之前）：草、云影、光柱、烟、飘尘
      ground(c, t) {
        if (OFF || !started) return;
        trimTick();
        const R = want(), lo = low(), S = SCENES[sceneIdx], D = decoFor(sceneIdx);
        const cam = game.camera || { x: 0, y: 0 }, mw = viewW / 2 + 80, mh = viewH / 2 + 80;
        const vis = (x, y, m) => Math.abs(x - cam.x) < mw + m && Math.abs(y - cam.y) < mh + m;
        const k = Math.min(1, (now - sceneT0) / P.sceneFade);
        const a0 = c.globalAlpha;
        // 云影（高档）
        const shd = S1.shadow;
        if (!lo && !trim && !SKIP.shadow && shd && shd.ok && S.shadowA) {
          c.globalAlpha = S.shadowA * k;
          for (const s of D.sh) {
            const span = ARENA_SIZE + 600, x = ((s.x + now * s.sp + HALF_ARENA + 300) % span + span) % span - HALF_ARENA - 300, y = s.y;
            const sz = 256 * s.sc * 1.6;
            if (!vis(x, y, sz)) continue;
            c.drawImage(shd.img, x - sz / 2, y - sz / 2, sz, sz);
          }
        }
        // 草
        if (!SKIP.grass && ready(R.grass)) {
          const row = R.grass.fr[S.grass] || R.grass.fr[0], gs = P.grassSize;
          c.globalAlpha = 0.95 * k;
          const baked = !SKIP.bake && graded[sceneIdx] && graded[sceneIdx].baked && !SKIP.arena;
          const step = lo ? 2 : 1;
          for (let i = 0; i < D.g.length; i += step) {
            const q = D.g[i];
            if (baked && (!q.anim || lo || trim >= 2)) continue; // 烘进地表的不再画；低档整片都用烘好的
            if (!vis(q.x, q.y, 40)) continue;
            const fi = lo ? q.ph : ((Math.floor(t * 7 + q.ph)) % 8 + 8) % 8, f = row[fi]; if (!f) continue;
            const sc = gs * q.sc / M.grass.fw;
            if (q.fl < 0) { c.save(); c.translate(q.x, q.y); c.scale(-1, 1); drawImg(c, f, 0, 0, sc, 64, 64, M.grass.anchor[0], M.grass.anchor[1]); c.restore(); }
            else drawImg(c, f, q.x, q.y, sc, 64, 64, M.grass.anchor[0], M.grass.anchor[1]);
          }
        }
        // 光柱（高档）
        const sf = S1[M.shafts.file];
        if (!lo && !trim && !SKIP.shaft && ready(sf) && S.shaftA) {
          const f = sf.fr[S.shaft]; 
          if (f) for (const s of D.sf) {
            const x = s.x + Math.sin(now * 0.12 + s.ph) * 60, y = s.y;
            const h = 520 * s.sc, w = 130 * s.sc;
            if (!vis(x, y, h)) continue;
            c.globalAlpha = S.shaftA * k * (0.65 + 0.35 * Math.sin(now * 0.7 + s.ph));
            c.save(); c.translate(x, y); c.rotate(-0.42); c.drawImage(f.cv, -w / 2, -h / 2, w, h); c.restore();
          }
        }
        // 烟（高档，毒林/熔岩）
        const wi = S1[M.wisps.file];
        if (!lo && !trim && !SKIP.wisp && ready(wi) && S.wisp != null) {
          const f = wi.fr[S.wisp];
          if (f) for (const s of D.wi) {
            const span = ARENA_SIZE + 400, x = ((s.x + now * s.sp + HALF_ARENA + 200) % span + span) % span - HALF_ARENA - 200, y = s.y + Math.sin(now * 0.3 + s.ph) * 20;
            const sz = 230 * s.sc; if (!vis(x, y, sz)) continue;
            c.globalAlpha = S.wispA * k * (0.6 + 0.4 * Math.sin(now * 0.5 + s.ph));
            c.drawImage(f.cv, x - sz / 2, y - sz / 2, sz, sz * 0.6);
          }
        }
        // 飘尘 / 孢子 / 雪 / 余烬（跟着视野循环）
        if (!SKIP.mote && trim < 2 && ready(R.motes)) {
          const f = R.motes.fr[S.mote]; const n = (lo || trim) ? P.motesLow : P.motesHigh;
          if (f) {
            const W2 = viewW + 160, H2 = viewH + 160, x0 = cam.x - W2 / 2, y0 = cam.y - H2 / 2;
            for (let i = 0; i < n; i++) {
              const h1 = ((i * 2654435761) >>> 0) / 4294967296, h2 = ((i * 2246822519 + 7) >>> 0) / 4294967296, h3 = ((i * 3266489917 + 3) >>> 0) / 4294967296;
              const vx = S.moteV[0] * (0.6 + 0.8 * h3), vy = S.moteV[1] * (0.6 + 0.8 * h1);
              const x = x0 + ((((h1 * W2 + now * vx + Math.sin(now * 1.3 + i) * 10) - (x0 % W2)) % W2) + W2) % W2;
              const y = y0 + ((((h2 * H2 + now * vy) - (y0 % H2)) % H2) + H2) % H2;
              const sz = (5 + 6 * h3) * (S.moteS || 1);
              c.globalAlpha = (0.35 + 0.4 * h2) * k * (0.6 + 0.4 * Math.sin(now * 2 + i));
              c.drawImage(f.cv, x - sz / 2, y - sz / 2, sz, sz);
            }
          }
        }
        c.globalAlpha = a0;
      },
      // —— 掉落 ——
      crateSeen(key, x, y) { if (OFF) return; const k = key || (Math.round(x) + ',' + Math.round(y)); crates.set(k, { x, y, f: crateFrame }); },
      // 宝箱光柱（在宝箱绘制前调用，ctx 已平移到宝箱位置）
      pillar(c, t) {
        if (OFF || !started) return false;
        const R = want(); if (!ready(R.pillar)) return false;
        const meta = M.pillar, n = meta.n, fi = ((Math.floor(t * 10)) % n + n) % n, f = R.pillar.fr[fi]; if (!f) return false;
        const sc = P.pillarW / meta.fw; const a0 = c.globalAlpha;
        c.globalAlpha = a0 * (low() ? 0.8 : 1);
        drawImg(c, f, 0, 10, sc, meta.fw, meta.fh, meta.anchor[0], meta.anchor[1]);
        if (!low()) { const op = c.globalCompositeOperation; c.globalCompositeOperation = 'lighter'; c.globalAlpha = a0 * P.pillarGlow * (0.8 + 0.2 * Math.sin(t * 6)); drawImg(c, f, 0, 10, sc, meta.fw, meta.fh, meta.anchor[0], meta.anchor[1]); c.globalCompositeOperation = op; }
        c.globalAlpha = a0; st.crates++;
        return true;
      },
      // 开箱弹窗：在物品图标上叠一个开箱序列帧，物品延迟弹出（不改弹窗布局）
      crateModal() {
        if (OFF) return;
        try {
          css();
          const box = document.getElementById('crateContent'); if (!box) return;
          const holder = box.firstElementChild; if (!holder) return;
          const R = started ? want() : null;
          const reduce = calm() && (function () { try { return localStorage.getItem('tudou_agent_reduce_motion') === '1'; } catch (e) { return false; } })();
          if (!R || !ready(R.chest) || reduce) return;
          holder.classList.add('hfx-chestwrap');
          const item = holder.firstElementChild; if (item) { item.classList.add('hfx-pop'); item.style.setProperty('--hfx-pd', (low() ? 0.3 : 0.5) + 's'); }
          const cv = document.createElement('canvas'); cv.className = 'hfx-chest';
          const k = resNow(); cv.width = 132 * k; cv.height = 132 * k;
          holder.appendChild(cv);
          const g = cv.getContext('2d'), meta = M.chest, dur = (low() ? 0.6 : 0.9) * 1000, t0 = performance.now();
          st.modalChest++;
          const tick = () => {
            if (!cv.isConnected) return;
            const p = Math.min(1, (performance.now() - t0) / dur), fi = Math.min(meta.n - 1, Math.floor(p * meta.n)), f = R.chest.fr[fi];
            g.clearRect(0, 0, cv.width, cv.height);
            const fade = p > 0.55 ? Math.max(0, 1 - (p - 0.55) / 0.45) : 1;
            g.globalAlpha = fade;
            if (f) { const sc = cv.width / meta.fw; g.drawImage(f.cv, f.b[0] * sc, f.b[1] * sc, f.b[2] * sc, f.b[3] * sc); }
            if (p < 1) requestAnimationFrame(tick); else cv.remove();
          };
          requestAnimationFrame(tick);
        } catch (e) {}
      },
      // 升级卡牌：卡背翻开 + 高品质卡后光芒（不改卡片尺寸，点击不受影响）
      card(el, i, tier) {
        if (OFF || !el) return;
        try {
          css();
          el.classList.add('hfx-card');
          el.style.setProperty('--hfx-d', (low() ? i * 0.03 : i * 0.08) + 's');
          if (!calm()) el.classList.add('hfx-flip');
          if ((tier || 1) >= 3) el.classList.add('hfx-hi');
          st.cards++;
        } catch (e) {}
      },
      reset() { poolN = 0; OPEN.length = 0; crates.clear(); flashT = 0; lastWave = 0; scenePrev = -1; sceneT0 = -9; }
    };
    try { window.__hitfx = api; } catch (e) {}
    return api;
  })();

