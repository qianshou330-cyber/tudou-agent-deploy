    // ===== [VFXSEQ] 通用序列帧播放：美术手绘 16 帧枪口烟（design/vfx_smoke/DELIVERY.md）=====
    // 锚点、缩放、播放时长、每把枪上限、全场上限（共用 CAPS.smoke：高 24 / 低 12）、高/低联动全部是参数，不硬编码在绘制里。
    // 运行时改：VFX1.seq.config({ sizeMul: 1, flash: 'B' })、VFX1.seq.gun('smg', { scale: 0.42 })。?vfxseq=0 关掉 → vfx1 程序烟。
    // 懒加载：只加载当前装备（本机 + 联机各玩家快照里）的枪用到的套；高档且 DPR≥1.5 用 @2x（每张约 16MB 显存），低档/低 DPR 用 @1x，低档也可设为不加载。
    // 没加载好、低档不加载、加载失败（webp→png 都失败）→ 这一股回退 vfx1 程序烟。不消耗 Math.random（抖动用 VFX1 自己的 rr）。
    const SEQ = (function () {
      let qs = null; try { qs = new URLSearchParams(location.search); } catch (e) {}
      const O = {
        on: !(qs && qs.get('vfxseq') === '0'),
        base: 'vfx_smoke/',        // 素材目录（相对 index.html）
        flash: 'B',                // 牵手定：B=只有烟（sheets_smokeonly/），保留游戏原 muzzle_star 和品质色；'A'=火光烟一体（sheets/）。rocket 没有 B 版，用 A（尾焰向后，不和原星重叠）
        sizeMul: 1,                // 牵手定：按美术各枪缩放，不再乘 0.8
        jitterRot: 0.12,           // 每股随机旋转 ±rad
        jitterScale: 0.08,         // 每股随机缩放 ±比例
        res: 'auto',               // 'auto'：高档且 DPR≥lowDpr 用 @2x，否则 @1x；也可强制 '1x' / '2x'
        lowRes: '1x',              // 低档：'1x' 或 'none'（不加载序列帧，全部用 vfx1 程序烟）
        lowDpr: 1.5,
        fmt: ['webp', 'png'],      // 依次尝试；全部失败 → 该套回退程序烟
        endFrame: 15,              // 牵手定：碎块保持现状（播满 16 帧）；参数保留，可提前到第 N 帧结束
        scanGap: 1                 // 扫描当前装备做懒加载的间隔（秒）
      };
      // 套：帧数、列数、@1x 帧边长、@1x 锚点（枪口）、A/B 文件名
      const SETS = {
        std:     { n: 16, cols: 4, fs: 256, ax: 56, ay: 128, A: 'smoke_std_sheet',     B: 'smokeonly_std_sheet' },
        shotgun: { n: 16, cols: 4, fs: 256, ax: 56, ay: 128, A: 'smoke_shotgun_sheet', B: 'smokeonly_shotgun_sheet' },
        rocket:  { n: 16, cols: 4, fs: 256, ax: 56, ay: 128, A: 'smoke_rocket_sheet',  B: null }
        // cool 套（冷色）牵手定不用：不打包、不配置
      };
      // 每把枪：套、缩放（屏上边长 = fs × scale）、播放时长（按时间驱动，帧 = floor(age/life×n)）、旋转（aim=瞄准角；back=瞄准角+π，位置在发射管后方 14px）、
      // 每把枪同时最多几股（美术按基础射速算 smg 2、其余 1；攻速加成后左轮等会快于烟寿命，统一给 2，保证每发都有烟，全场上限兜底）、是否启用。缩放/时长按 DELIVERY.md §4。
      const G = {
        smg:     { set: 'std',     scale: 0.42, life: 0.35, rot: 'aim',  perGun: 2, on: true },
        pistol:  { set: 'std',     scale: 0.52, life: 0.45, rot: 'aim',  perGun: 2, on: true },
        shotgun: { set: 'shotgun', scale: 0.40, life: 0.50, rot: 'aim',  perGun: 2, on: true },
        rocket:  { set: 'rocket',  scale: 0.48, life: 0.50, rot: 'back', perGun: 2, on: true }
        // 激光、麻醉手表牵手定不加序列帧烟：不在表里 → 照旧走 vfx1（激光两颗青色小方块火花、手表白色小圈，都不是烟）
      };
      // 每帧不透明包围盒（@1x 像素 [x, y, w, h]，外扩 2px）：apply_vfxsmoke.py 构建时从打包的 @1x 素材算出填入。只画包围盒，透明区不画（面积约 17–28%）
      const BB = __VFXSEQ_BB__;
      const ss = { loads: 0, loaded: 0, fails: 0, spawned: 0, fallback: 0, loadingSkip: 0, capSkip: 0, perGunSkip: 0, drawn: 0, peak: 0, purged: 0 };
      const IMG = {}; // 'file(@2x)' -> { k, r, img, ok, fail, fi }
      let quality = 'high', scanT = 0;
      function resNow() {
        if (quality === 'low') return O.lowRes === 'none' ? null : '1x';
        if (O.res === '1x' || O.res === '2x') return O.res;
        return (window.devicePixelRatio || 1) >= O.lowDpr ? '2x' : '1x';
      }
      function fileOf(id) { const S = SETS[id]; return (O.flash === 'B' && S.B) ? S.B : S.A; }
      function load(e) {
        if (e.fi >= O.fmt.length) { e.fail = true; ss.fails++; return; }
        const im = new Image(); ss.loads++;
        const ok = () => { if (IMG[e.k] !== e) return; e.img = im; e.ok = true; ss.loaded++; };
        im.onload = () => {
          if (!(im.naturalWidth > 0)) { e.fi++; load(e); return; }
          if (im.decode) im.decode().then(ok, ok); else ok(); // 先解码，避免第一次 drawImage 卡一帧
        };
        im.onerror = () => { e.fi++; load(e); };
        im.src = O.base + e.k + '.' + O.fmt[e.fi];
      }
      function request(setId) {
        const r = resNow(); if (!r || !SETS[setId]) return null;
        const k = fileOf(setId) + (r === '2x' ? '@2x' : '');
        let e = IMG[k];
        if (!e) { e = IMG[k] = { k, r, bb: BB[fileOf(setId)] || null, img: null, ok: false, fail: false, fi: 0 }; load(e); }
        return e;
      }
      // 换档/换方案后丢掉不再用的图（正在播的烟仍持有引用，播完即可回收显存）
      function purge() {
        const r = resNow();
        const keep = {}; if (r) for (const id in SETS) keep[fileOf(id) + (r === '2x' ? '@2x' : '')] = 1;
        for (const k in IMG) if (!keep[k]) { delete IMG[k]; ss.purged++; }
      }
      function want(id) { const g = G[id]; if (O.on && g && g.on) request(g.set); }
      function spawn(id, mx, my, ang, wx, wy, gap) {
        if (!O.on) return false;
        const g = G[id]; if (!g || !g.on) return false;
        const e = request(g.set);
        if (e && !e.ok && !e.fail) { ss.loadingSkip++; return true; } // 正在加载（一般只有换枪后第一发）：这一发不出烟，免得新旧两种烟混着出现
        if (!e || !e.ok) { ss.fallback++; return false; } // 低档设为不加载 / 加载失败 → vfx1 程序烟
        let T = null;
        if (gap) {
          T = gap.sq || (gap.sq = []); let live = 0;
          for (let i = 0; i < T.length; i++) if (now - T[i] < g.life) live++;
          if (live >= g.perGun) { ss.perGunSkip++; return true; }
        }
        if (smN >= CAPS.smoke) { ss.capSkip++; st.smokeSkipCap++; return true; } // 与程序烟同一上限：满了不生成、不删旧的
        const s = sm[smN++], back = g.rot === 'back';
        s.kind = 'seq'; s.e = e; s.S = SETS[g.set];
        s.x = back ? wx - Math.cos(ang) * 14 : mx; s.y = back ? wy - Math.sin(ang) * 14 : my;
        s.ang = (back ? ang + Math.PI : ang) + rr(-O.jitterRot, O.jitterRot);
        s.sc = g.scale * O.sizeMul * (1 + rr(-O.jitterScale, O.jitterScale));
        s.life = g.life; s.max = g.life; s.vx = 0; s.vy = 0; s.sz = 0; s.rot = 0;
        if (T) { T.push(now); if (T.length > 4) T.shift(); }
        ss.spawned++; if (smN > st.smokePeak) st.smokePeak = smN;
        let n = 0; for (let i = 0; i < smN; i++) if (sm[i].kind === 'seq') n++; if (n > ss.peak) ss.peak = n;
        return true;
      }
      function draw(c, s, M) {
        const e = s.e, S = s.S; if (!e || !e.img) return;
        const p = 1 - s.life / s.max, f = Math.floor(p * S.n);
        if (f > O.endFrame) return;
        const fr = Math.min(S.n - 1, Math.max(0, f)), k = e.r === '2x' ? 2 : 1, fs = S.fs * k;
        const cs = Math.cos(s.ang), sn = Math.sin(s.ang), fl = cs < 0 ? -1 : 1; // 朝左：旋转后再竖向翻转一次，保持「光从左上来」
        c.globalAlpha = 1; // 帧里自带淡出，不再叠透明度；混合 source-over
        c.setTransform(M.a * cs + M.c * sn, M.b * cs + M.d * sn, fl * (M.c * cs - M.a * sn), fl * (M.d * cs - M.b * sn), M.a * s.x + M.c * s.y + M.e, M.b * s.x + M.d * s.y + M.f);
        const b = e.bb && e.bb[fr];
        if (b) { if (b[2] > 0) c.drawImage(e.img, (fr % S.cols) * fs + b[0] * k, ((fr / S.cols) | 0) * fs + b[1] * k, b[2] * k, b[3] * k, (b[0] - S.ax) * s.sc, (b[1] - S.ay) * s.sc, b[2] * s.sc, b[3] * s.sc); }
        else c.drawImage(e.img, (fr % S.cols) * fs, ((fr / S.cols) | 0) * fs, fs, fs, -S.ax * s.sc, -S.ay * s.sc, S.fs * s.sc, S.fs * s.sc);
        c.setTransform(M);
        ss.drawn++;
      }
      function tick(dt) { // 懒加载：本机 + 同屏队友当前装备
        scanT -= dt; if (scanT > 0 || !O.on) return; scanT = O.scanGap;
        try {
          for (const w of (game.weapons || [])) if (w) want(w.id);
          for (const al of (game.allies || [])) for (const w of ((al && al.weapons) || [])) if (w) want(w.id);
        } catch (e) {}
      }
      let rowT = -9;
      function scanRows(rows) { // 客机：快照玩家行 pl[12] = [[武器id, …], …]
        if (!O.on || now - rowT < O.scanGap) return; rowT = now;
        for (const pl of rows || []) for (const w of (pl && pl[12]) || []) if (w) want(w[0]);
      }
      const api = {
        O, SETS, G, st: ss, IMG,
        config(o) { Object.assign(O, o || {}); purge(); scanT = 0; rowT = -9; return Object.assign({}, O); },
        gun(id, o) { if (G[id]) Object.assign(G[id], o || {}); scanT = 0; rowT = -9; return G[id]; },
        preload(ids) { for (const id of ids || Object.keys(G)) want(id); },
        resNow, counts() { let n = 0; for (let i = 0; i < smN; i++) if (sm[i].kind === 'seq') n++; return { seq: n, loaded: Object.keys(IMG).filter((k) => IMG[k].ok) }; }
      };
      return { api, spawn, draw, tick, scanRows, setQ(q) { quality = q === 'low' ? 'low' : 'high'; purge(); scanT = 0; rowT = -9; } };
    })();
