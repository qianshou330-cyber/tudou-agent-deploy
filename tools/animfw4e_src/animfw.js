  // ===== [ANIMFW] 角色序列帧动画框架（Godot 导出图集：idle 选角 / victory 结算 / walk / hit / death，可选 stand）=====
  // 纯本地渲染：不加、不改任何快照字段，不改协议、不改游戏逻辑，不消耗 Math.random。
  // 客机由已有快照推算：位置变化 = walk，血量 p[5] 下降 = hit，倒地（已有 rv 字段 / p[11]）= death。
  // 清单 anim/index.json；默认只启用 placeholder!==true 的角色（真素材）；?animfw=1 连占位一起开；?animfw=0 全关。
  // 任何一步失败（清单 / JSON / 图集 / 某个状态缺失）→ 该角色或该状态回退到原版骨骼画法，不抛错、不画白块。
  // 低档特效（localStorage tudou_vfx_quality_v1=low 或 ?vfxq=low）用 1x 图集；高档且 DPR≥1.5 用 2x。按需懒加载，首屏不阻塞。
  // [animfw3] 内存：按“状态图集”为单位加载（选角卡片只加载 idle；局内只加载在场角色的 walk/stand/hit/death；结算页才加载 victory），
  //   切成每帧小位图（可选 JSON trim = 去透明边）后立即 close 整张图集；一段时间没被画到的单位自动释放（close 位图），再用到时重新加载。
  //   hat4 变体只在戴上四件套帽子时才加载；联机里别的玩家的角色只要在画就保留。同时最多解码 2 张图集，限制瞬时峰值。
  // [animfw4] 选角页只为“当前选中的角色”预加载 idle + stand + walk（戴四件套帽子则只预加载 hat4 的），优先于别的卡片；hit / death 仍等进局再加载。
  //   点开始时还没加载完的单位不取消（继续加载）；局内 stand/walk/hit 图集没好但 idle 已在内存 → 先画 idle，不再退原版骨骼（尸体 death 除外）。
  // [animfw4c] 选中角色（含默认）JSON 一就绪立即预加载（不等 0.15s / 不被 0.25s 节流挡第一次；戴帽等 hat4 JSON 时先下基础造型）；
  //   2x 没好时同时加载同状态 1x 并先画 1x（1x 优先级最高），2x 到了自动切回；点开始不取消在飞请求；idle 优先级低于 stand/walk。
  // [animfw4d] 任何情况都不中止在飞图集请求；站立图集（st.stand，否则 st.walk）1x 最先、walk 1x 其次，同一图集 2x 等 1x 下完才开；
  //   翻卡换人 1x 立即排（0.15s 只限 2x）；戴帽等 hat4 JSON 时先下基础 1x，hat 站立 1x 没好先画基础；选角页其余角色（按卡片显示的造型）站立 1x 预载。
  // [animfw4e] 对局中绝不退回整身骨骼：清单 / 角色 JSON / 图集没到 → 用内存里同角色（同造型优先）任意已加载的帧，都没有就这一帧不画主角（返回 true）；
  //   对局中选中角色的站立 / walk 图集和每个角色最后画过的那张不按到期释放；rAF 停摆期间 gc 暂停、到期时间顺延；页面 load 前翻卡 / 已进局也立即排选中角色 1x。
  const ANIMFW = (function () {
    const BASE = 'anim/';
    const FOOT_Y = 24;                 // 锚点（脚底中心）对齐到角色原点下方 24 游戏像素（66px 角色的脚底，影子中心 y=22 附近）
    const HERO_PX = 66;                // rigDrawHero 默认绘制尺寸；size 参数按比例缩放
    const STATES = ['idle', 'victory', 'walk', 'hit', 'death', 'stand'];
    const LOOP_DEF = { idle: true, victory: true, walk: true, stand: true, hit: false, death: false };
    const GEAR_DEF = { idle: true, victory: true, walk: true, stand: true, hit: true, death: false };
    const CORPSE_TINT = 'rgba(110,110,125,0.45)'; // revive.js drawCorpse 的尸体染色（用来认出尸体那一次调用）
    const GEAR_RE = /^(hat|hat4|hat4_.+|ledger|basket)$/; // 帽子 / 专属件骨骼：叠在序列帧上面
    let mode = 'auto', manifest = 'index.json', vfxqUrl = null, bmpMode = 'bitmap', cutOff = false, keepMul = 1, trimOff = false; // bmpMode: bitmap（默认）| canvas | img（仅测试对比用）
    try {
      const q = new URLSearchParams(location.search);
      if (q.get('animfwprof') === '1') setTimeout(() => api.prof(true), 0);
      const v = q.get('animfw'); if (v === '1') mode = 'force'; else if (v === '0') mode = 'off';
      const m = q.get('animfwm'); if (m && /^[A-Za-z0-9_-]+\.json$/.test(m)) manifest = m;
      const vq = q.get('vfxq'); if (vq === 'low' || vq === 'high') vfxqUrl = vq;
      const bm = q.get('animfwbmp'); if (bm === 'img' || bm === 'canvas') bmpMode = bm; else if (bm === 'nocut') cutOff = true;
      const kp = +q.get('animfwkeep'); if (kp > 0 && kp <= 600) keepMul = kp;          // 测试用：保留时长倍数
      if (q.get('animfwtrim') === '0') trimOff = true;                                // 测试用：不用 trim 提示
    } catch (e) {}
    const chars = Object.create(null);
    const stats = { srcKind: '', cuts: 0, cutShared: 0, cutEmpty: 0, cutFail: 0, cutBytes: 0, trimUsed: 0, trimBad: 0, noTint: 0, varDraws: 0, draws: 0, corpse: 0, fbNotReady: 0, fbNoState: 0, idleFb: 0, selSwitch: 0, selAbort: 0, lowResDraws: 0, arrive: {}, tinted: 0, gearPasses: 0, cards: 0, endShown: 0, loadMs: {}, errors: [] };
    // 位图内存账本（字节，按实际解码 / 切出的位图宽×高×4 计）：atlasB = 还活着的整张图集，cutB = 还活着的切块
    const mem = { atlasB: 0, cutB: 0, peakB: 0, peakAtlasB: 0, peakCutB: 0, loads: 0, reloads: 0, frees: 0, maxConc: 0 };
    function memAdd(a, c) { mem.atlasB += a; mem.cutB += c; const t = mem.atlasB + mem.cutB; if (t > mem.peakB) mem.peakB = t; if (mem.atlasB > mem.peakAtlasB) mem.peakAtlasB = mem.atlasB; if (mem.cutB > mem.peakCutB) mem.peakCutB = mem.cutB; }
    const api = { on: false, mode, manifest, chars, stats, mem, draw };
    let manPend = false;   // [animfw4e] 清单还在路上（此时 api.on 已为 true，局内主角不画骨骼）
    function warn(msg) { if (stats.errors.length < 30) stats.errors.push(String(msg)); try { console.warn('[ANIMFW]', msg); } catch (e) {} }

    // ---------- 画质档 ----------
    let qCache = 'high', qAt = -9;
    function quality(now) {
      if (now - qAt < 1) return qCache; qAt = now;
      if (vfxqUrl) return (qCache = vfxqUrl);
      try { qCache = localStorage.getItem('tudou_vfx_quality_v1') === 'low' ? 'low' : 'high'; } catch (e) { qCache = 'high'; }
      return qCache;
    }
    function wantRes(now) { return quality(now) === 'low' ? 1 : ((window.devicePixelRatio || 1) >= 1.5 ? 2 : 1); }

    // ---------- 清单 ----------
    function okPath(p) { return typeof p === 'string' && /^[A-Za-z0-9_\/.-]+\.json$/.test(p) && p.indexOf('..') < 0; }
    function mkRec(id, jsonRel, placeholder) { return { id, url: BASE + jsonRel, dir: BASE + jsonRel.replace(/[^\/]*$/, ''), placeholder, status: 'new', st: null, atlases: null, units: {}, pfAt: -9, variants: null, hatAt: -9, hatV: false, isVar: false }; }
    // 造型变体：rec.variants[名字] = 完整的角色记录（自己的 JSON / 图集 / 状态）。目前游戏里只有一种条件：hat4（戴 4 级熟练度帽）。
    // path：来自清单时相对 anim/，来自角色 JSON 时相对该 JSON 所在目录（fromManifest=false）。
    function addVariant(rec, name, path, fromManifest) {
      if (rec.isVar || !/^[A-Za-z0-9_]+$/.test(name) || !okPath(path)) { warn('bad variant ' + rec.id + '.' + name); return; }
      const rel = fromManifest ? path : (rec.url.slice(BASE.length).replace(/[^\/]*$/, '') + path);
      if (okPath(rel) && rel.indexOf('..') < 0) { rec.variants = rec.variants || {}; if (!rec.variants[name]) { const v = mkRec(rec.id + '#' + name, rel, rec.placeholder); v.isVar = true; rec.variants[name] = v; } }
    }
    function boot() {
      if (mode === 'off') return;
      manPend = true; api.on = true;   // [animfw4e]
      fetch(BASE + manifest, { cache: 'no-cache' }).then(r => r.ok ? r.json() : Promise.reject(new Error('manifest ' + r.status))).then(j => {
        const list = (j && j.chars) || {};
        let n = 0;
        for (const cid of Object.keys(list)) {
          const e = list[cid] || {};
          if (!okPath(e.json)) { warn('bad entry ' + cid); continue; }
          if (e.placeholder === true && mode !== 'force') continue;   // 占位素材默认不启用
          const rec = chars[cid] = mkRec(cid, e.json, e.placeholder === true);
          if (e.variants && typeof e.variants === 'object') for (const vn of Object.keys(e.variants)) addVariant(rec, vn, e.variants[vn], true);
          n++;
        }
        manPend = false; api.on = n > 0;
        if (api.on) {
          setInterval(gc, 1000); startHb(); setInterval(selWatch, 250);   // [animfw4e] rAF 心跳（停摆检测）+ 选中角色 1x 看门（load 前 / 进局后都排）
          const dom = () => { watchScreens(); scanCards(); };
          if (document.readyState === 'complete') dom(); else window.addEventListener('load', () => setTimeout(dom, 0));
          try { const t0 = performance.now() / 1000; for (const id in chars) ensure(chars[id], t0); const cid = curSel(), b = cid && chars[cid]; if (b) variantRec(b, cid, null, null, t0); } catch (e) {}   // [animfw4] 9 个角色的基础 JSON（各几十 KB）+ 选中角色 hat4 的 JSON 先拉，进局前就绪
        }
      }).catch(err => { if (manPend) { manPend = false; api.on = false; } warn(err && err.message || err); });
    }

    // ---------- 解析 JSON（兼容：统一网格 / frames 数组 / TexturePacker·Aseprite frames 哈希 + frameTags）----------
    function num(v, d) { v = +v; return isFinite(v) ? v : d; }
    function rectOf(fr) {           // [x,y,w,h] | {x,y,w,h} | {frame:{x,y,w,h}, spriteSourceSize, sourceSize, rotated}
      if (Array.isArray(fr)) return { x: num(fr[0], 0), y: num(fr[1], 0), w: num(fr[2], 0), h: num(fr[3], 0), ox: 0, oy: 0, sw: num(fr[2], 0), sh: num(fr[3], 0), dur: 0 };
      if (!fr || typeof fr !== 'object') return null;
      if (fr.rotated) throw new Error('rotated frames not supported');
      const f = fr.frame || fr;
      const r = { x: num(f.x, 0), y: num(f.y, 0), w: num(f.w, 0), h: num(f.h, 0), ox: 0, oy: 0, sw: 0, sh: 0, dur: num(fr.duration, 0) };
      const ss = fr.spriteSourceSize, so = fr.sourceSize;
      if (ss && fr.trimmed !== false) { r.ox = num(ss.x, 0); r.oy = num(ss.y, 0); }
      r.sw = so ? num(so.w, r.w) : r.w; r.sh = so ? num(so.h, r.h) : r.h;
      return r;
    }
    function anchorOf(a, sw, sh, def) {   // 返回 1x 像素；{x,y,unit:'px'|'norm'} 或 [x,y]（≤1 视为归一化）
      if (a == null) return def;
      let x, y, unit;
      if (Array.isArray(a)) { x = num(a[0], 0.5); y = num(a[1], 1); unit = (Math.abs(x) <= 1 && Math.abs(y) <= 1) ? 'norm' : 'px'; }
      else { x = num(a.x, 0.5); y = num(a.y, 1); unit = a.unit === 'norm' ? 'norm' : 'px'; }
      return unit === 'norm' ? [x * sw, y * sh] : [x, y];
    }
    function vec(v) { return Array.isArray(v) ? [num(v[0], 0), num(v[1], 0)] : (v && typeof v === 'object' ? [num(v.x, 0), num(v.y, 0)] : null); }
    function parse(rec, j) {
      if (!j || typeof j !== 'object') throw new Error('json');
      const sc = num(j.scale, 1) || 1;
      const flipSrc = j.facing === 'left' ? -1 : 1;
      const atl = {};                               // name -> {1:url, 2:url}
      function addAtlas(a, key) {
        if (!a) return null;
        if (typeof a === 'string') a = { '1x': a };
        const u1 = a['1x'] || a.x1 || a.image, u2 = a['2x'] || a.x2 || null;
        if (typeof u1 !== 'string' || !/^[A-Za-z0-9_\/.-]+$/.test(u1) || u1.indexOf('..') >= 0) throw new Error('atlas path');
        if (u2 != null && (typeof u2 !== 'string' || !/^[A-Za-z0-9_\/.-]+$/.test(u2) || u2.indexOf('..') >= 0)) throw new Error('atlas2x path');
        const k2 = rec.dir + u1;                        // [animfw3] 按图集 URL 去重：多个状态用同一张图只加载 / 切一次
        if (!atl[k2]) atl[k2] = { 1: rec.dir + u1, 2: u2 ? rec.dir + u2 : null };
        else if (u2 && !atl[k2][2]) atl[k2][2] = rec.dir + u2;
        return k2;
      }
      const defAtlas = addAtlas(j.atlas || (j.meta && j.meta.image), '_');
      // 全局 frames：数组或哈希（哈希按键的插入顺序 = 帧序号，Aseprite / TexturePacker 都是这样）
      let gFrames = null, gNames = null;
      const safe = f => { try { return rectOf(f); } catch (e) { warn(rec.id + ' frame: ' + e.message); return null; } };
      if (Array.isArray(j.frames)) { gFrames = j.frames.map(safe); gNames = j.frames.map(f => (f && f.filename) || ''); }
      else if (j.frames && typeof j.frames === 'object') { gNames = Object.keys(j.frames); gFrames = gNames.map(k => safe(j.frames[k])); }
      const tags = {}; for (const t of ((j.meta && j.meta.frameTags) || [])) if (t && t.name) tags[t.name] = t;
      let sdefs = j.states;
      if (!sdefs || typeof sdefs !== 'object') {     // 没写 states：按 frameTags 自动建（名字要是 idle/walk/...）
        sdefs = {}; for (const n of STATES) if (tags[n]) sdefs[n] = { tag: n };
      }
      const gAnchor = j.anchor, gAttach = j.attach || {}, gGrid = j.grid || null, gOff = vec(j.offset) || [0, 0];
      const out = {};
      for (const name of STATES) {
        const s = sdefs[name];
        if (!s) continue;
        try {
          const aKey = s.atlas ? addAtlas(s.atlas, name) : defAtlas;
          if (!aKey) throw new Error('no atlas');
          let rects = [];
          if (Array.isArray(s.frames)) {
            for (const f of s.frames) {
              if (typeof f === 'number' && gFrames) rects.push(Object.assign({}, gFrames[f]));
              else if (typeof f === 'string' && gNames && gNames.indexOf(f) >= 0) rects.push(Object.assign({}, gFrames[gNames.indexOf(f)]));
              else rects.push(rectOf(f));
            }
          } else if (s.tag != null || (s.from != null && gFrames)) {
            const t = s.tag != null ? tags[s.tag] : { from: s.from, to: s.to, direction: s.direction };
            if (!t || !gFrames) throw new Error('tag ' + s.tag);
            const idx = []; for (let i = num(t.from, 0); i <= num(t.to, -1); i++) idx.push(i);
            if (t.direction === 'reverse') idx.reverse();
            else if (t.direction === 'pingpong') for (let i = idx.length - 2; i > 0; i--) idx.push(idx[i]);
            rects = idx.map(i => Object.assign({}, gFrames[i]));
          } else if (s.prefix != null && gNames) {
            const ks = gNames.map((k, i) => [k, i]).filter(p => p[0].indexOf(s.prefix) === 0);
            ks.sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }));
            rects = ks.map(p => Object.assign({}, gFrames[p[1]]));
          } else {
            const g = s.grid || gGrid;
            if (!g) throw new Error('no frames/grid');
            rects = { grid: g, row: s.row, start: s.start, count: s.count }; // 网格：图集加载后再展开（cols/rows 可只给其一）
          }
          if (Array.isArray(rects) && !rects.length) throw new Error('0 frames');
          if (Array.isArray(rects)) for (const r of rects) if (!r || !(r.w > 0 && r.h > 0)) throw new Error('bad rect');
          const fps = num(s.fps, num(j.fps, 0));
          out[name] = {
            name, atlas: aKey, rects, fps: fps > 0 ? fps : 10, useDur: !(fps > 0),
            loop: s.loop != null ? !!s.loop : (s.loopFrom != null ? true : LOOP_DEF[name]),
            loopFrom: Math.max(0, Math.floor(num(s.loopFrom, 0))), loopT: 0,
            noTint: s.noTint === true ? true : (Array.isArray(s.noTint) ? s.noTint : null), nt: null,
            gear: s.gear != null ? !!s.gear : GEAR_DEF[name],
            anchorSpec: s.anchor != null ? s.anchor : gAnchor,
            attach: s.attach || {}, attachFrames: Array.isArray(s.attachFrames) ? s.attachFrames : null,
            trim: (s.trim && typeof s.trim === 'object') ? s.trim : null,
            frames: null, n: 0, cum: null, total: 0, bbox: null
          };
        } catch (e) { warn(rec.id + '.' + name + ': ' + (e && e.message)); }
      }
      if (j.variants && typeof j.variants === 'object' && !rec.variants) for (const vn of Object.keys(j.variants)) addVariant(rec, vn, j.variants[vn], false);
      rec.def = { scale: sc, flipSrc, off: gOff, gAttach };
      rec.atlases = atl;
      rec.st = out;
    }
    // 图集就绪后把每个状态展开成扁平帧表（只在加载时分配，绘制时零分配）
    function finalize(rec, name, img1xW, img1xH) {
      const s = rec.st[name]; if (!s || s.frames) return;
      let rects = s.rects;
      if (!Array.isArray(rects)) {
        const g = rects.grid;
        let cols = num(g.cols, 0), rows = num(g.rows, 0), fw = num(g.frameW, 0), fh = num(g.frameH, 0);
        const mg = num(g.margin, 0), sp = num(g.spacing, 0);
        if (!fw && cols) fw = Math.floor((img1xW - 2 * mg + sp) / cols) - sp;
        if (!fh && rows) fh = Math.floor((img1xH - 2 * mg + sp) / rows) - sp;
        if (!cols && fw) cols = Math.max(1, Math.floor((img1xW - 2 * mg + sp) / (fw + sp)));
        if (!(fw > 0 && fh > 0 && cols > 0)) throw new Error(name + ' grid');
        const start = rects.start != null ? num(rects.start, 0) : num(rects.row, 0) * cols;
        const count = rects.count != null ? num(rects.count, 0) : (rows ? cols * rows - start : cols);
        const arr = [];
        for (let i = 0; i < count; i++) { const k = start + i, c = k % cols, r = Math.floor(k / cols); arr.push({ x: mg + c * (fw + sp), y: mg + r * (fh + sp), w: fw, h: fh, ox: 0, oy: 0, sw: fw, sh: fh, dur: 0 }); }
        rects = arr;
      }
      const n = rects.length; if (!n) throw new Error(name + ' 0 frames');
      const sc = rec.def.scale;
      const F = new Float32Array(n * 8);           // sx sy sw sh dx dy (1x 像素，dx/dy 相对锚点) + 无用 2 位
      const A = new Float32Array(n * 6);           // hat x,y  weapon x,y  gear x,y（游戏像素，已乘 scale）
      const cum = new Float32Array(n);
      let tot = 0, x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      const ga = rec.def.gAttach, sa = s.attach;
      for (let i = 0; i < n; i++) {
        const r = rects[i];
        if (r.x + r.w > img1xW + 0.5 || r.y + r.h > img1xH + 0.5) throw new Error(name + ' frame ' + i + ' 超出图集');
        const an = anchorOf(s.anchorSpec, r.sw, r.sh, [r.sw / 2, r.sh]);
        F[i * 8] = r.x; F[i * 8 + 1] = r.y; F[i * 8 + 2] = r.w; F[i * 8 + 3] = r.h;
        F[i * 8 + 4] = r.ox - an[0]; F[i * 8 + 5] = r.oy - an[1];
        x0 = Math.min(x0, F[i * 8 + 4]); y0 = Math.min(y0, F[i * 8 + 5]); x1 = Math.max(x1, F[i * 8 + 4] + r.w); y1 = Math.max(y1, F[i * 8 + 5] + r.h);
        const fa = (s.attachFrames && s.attachFrames[i]) || {};
        const keys = ['hat', 'weapon', 'gear'];
        for (let k = 0; k < 3; k++) {
          const v = vec(fa[keys[k]]) || vec(sa[keys[k]]) || vec(ga[keys[k]]) || [0, 0];
          A[i * 6 + k * 2] = v[0] * sc; A[i * 6 + k * 2 + 1] = v[1] * sc;
        }
        tot += s.useDur ? Math.max(0.016, (r.dur || 100) / 1000) : 1 / s.fps;
        cum[i] = tot;
      }
      if (s.loopFrom >= n) { warn(rec.id + '.' + name + ': loopFrom ' + s.loopFrom + ' >= 帧数 ' + n + '，改为 0'); s.loopFrom = 0; }
      s.loopT = s.loopFrom > 0 ? cum[s.loopFrom - 1] : 0;      // 第 loopFrom 帧的起始时间
      if (s.noTint === true) s.nt = 1; else if (s.noTint) { s.nt = new Uint8Array(n); for (const f of s.noTint) if (f >= 0 && f < n) s.nt[f | 0] = 1; }
      s.frames = F; s.att = A; s.n = n; s.cum = cum; s.total = tot; s.bbox = [x0, y0, x1, y1]; s.rects = null;
    }

    // ---------- 懒加载 / 释放（animfw3：单位 = 一个角色记录的一张状态图集 × 一档分辨率）----------
    const KEEP_CARD = 2, KEEP_GAME = 10, KEEP_END = 3, KEEP_SEL = 4;   // 秒：最后一次被画到 / 被预取后保留多久，过期由 gc 释放
    const MAXQ = 2;                                        // 同时解码的图集数（限制瞬时峰值）
    const PF_STATES = ['walk', 'stand', 'hit', 'death'];  // 局内在场角色预取的状态（victory 只在结算页加载）
    function nowS() { return performance.now() / 1000; }
    function closeSrc(x) {
      if (!x) return;
      try { if (typeof x.close === 'function') x.close(); else if (x.getContext) { x.width = 0; x.height = 0; } else if ('src' in x) x.src = ''; } catch (e) {}
    }
    // 图集解码：fetch → blob → createImageBitmap（不经 <img>，避免 img 自己再留一份解码缓存）；不支持就走 <img> 旧路径
    function toSource(im) {
      if (bmpMode === 'img') { stats.srcKind = 'img'; return Promise.resolve(im); }
      const viaCanvas = () => {
        try { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext('2d').drawImage(im, 0, 0); stats.srcKind = 'canvas'; im.src = ''; return c; } catch (e) { stats.srcKind = 'img'; return im; }
      };
      if (bmpMode === 'canvas' || typeof createImageBitmap !== 'function') return Promise.resolve(viaCanvas());
      return createImageBitmap(im).then(b => { stats.srcKind = 'bitmap'; im.src = ''; return b; }, () => viaCanvas());
    }
    function loadImg(url) {
      return new Promise((res, rej) => {
        const im = new Image(); im.decoding = 'async';
        im.onload = () => { (im.decode ? im.decode().catch(() => {}) : Promise.resolve()).then(() => toSource(im)).then(res); };
        im.onerror = () => rej(new Error('img ' + url));
        im.src = url;
      });
    }
    function fetchSrc(url, signal, prio) {
      if (bmpMode !== 'bitmap' || typeof createImageBitmap !== 'function' || typeof fetch !== 'function') return loadImg(url);
      const init = {}; if (signal) init.signal = signal; if (prio) init.priority = prio;   // Fetch Priority：当下要用的 high，hit/death 预取 low（不支持的浏览器忽略）
      return fetch(url, init).then(r => r.ok ? r.blob() : Promise.reject(new Error('img ' + r.status + ' ' + url)))
        .then(b => createImageBitmap(b).then(bm => { stats.srcKind = 'bitmap'; return bm; }, () => loadImg(url)));
    }
    function ensure(rec, now) {          // 只拉 JSON（几十 KB，常驻）；图集按状态在 need() 里加载
      if (rec.status !== 'new') return;
      rec.status = 'loading'; const t0 = performance.now();
      fetch(rec.url, { cache: 'no-cache' }).then(r => r.ok ? r.json() : Promise.reject(new Error('json ' + r.status))).then(j => {
        parse(rec, j);
        if (!Object.keys(rec.st).length) throw new Error('no usable states');
        rec.status = 'ready';
        try { if (titleOn(nowS())) selectPrefetch(nowS(), true); } catch (e) {}   // [animfw4d] 选角页上任何 JSON 到了马上重排（选中角色 + 其余角色站立 1x）
        stats.loadMs[rec.id] = Math.round(performance.now() - t0);
      }).catch(e => { rec.status = 'failed'; warn(rec.id + ': ' + (e && e.message || e)); });
    }
    function unit(R, akey, res) {
      const k = akey + '@' + res;
      let U = R.units[k];
      if (!U) U = R.units[k] = { k, R, akey, res, url: R.atlases[akey][res], state: 'new', img: null, fr: {}, cache: null, keep: 0, pr: 0, gen: 0, a: 0, c: 0, ever: false, hold: false, ac: null };
      return U;
    }
    function resOf(R, s, res) { const a = R.atlases[s.atlas]; return (res === 2 && a && a[2]) ? 2 : 1; }
    const queue = []; let qRun = 0;
    function need(U, now, keep, prio) {
      const until = now + keep * keepMul; if (until > U.keep) U.keep = until;
      if (prio > U.pr) U.pr = prio;
      if (U.state === 'new') { U.state = 'queued'; queue.push(U); pump(); }
    }
    const running = [];
    function pump() {                                 // [animfw4d] 不再 abort 任何在飞请求（selAbort 恒 0）
      const tp = performance.now();
      let critRun = 0; for (const r of running) if (r._crit && tp - r._t0 < 25000) critRun++;   // 关键 1x 在下（25 秒看门狗防卡死）
      for (;;) {
        let bi = -1;
        for (let i = 0; i < queue.length; i++) {
          const U = queue[i];
          if (U.state !== 'queued') { queue.splice(i, 1); i--; continue; }
          if (U.res === 2) { const L = U.R.units[U.akey + '@1']; if (L && (L.state === 'queued' || L.state === 'loading')) continue; }   // 同一图集：1x 先独占下完，2x 才开
          if (bi < 0 || U.pr > queue[bi].pr) bi = i;
        }
        if (bi < 0) break;
        const U = queue[bi], crit = U.pr >= 4;           // pr：8 hat 站立 1x / 7 站立 1x / 5 walk 1x / 4 其余角色站立 1x、联机 1x / 3 选中 2x / 2 选中 idle / 1 卡片 idle / 0 预取
        if (qRun >= (crit ? MAXQ + 2 : U.pr >= 3 ? MAXQ + 1 : MAXQ)) break;   // 关键 1x 可多占 2 位，选中 / 当前状态 2x 多占 1 位（上一个角色、卡片在飞的不中止，也不把它们饿死）
        if (!crit && critRun > 0) break;
        queue.splice(bi, 1);
        if (U.keep < nowS() && !U.hold) { U.state = 'new'; U.pr = 0; continue; }   // 排队期间已经不需要了：不开（没在飞，不算中止）
        qRun++; if (qRun > mem.maxConc) mem.maxConc = qRun;
        U._crit = crit; U._t0 = tp; if (crit) critRun++;
        const sel = U.pr >= 3; if (sel) { selRun++; selT0 = tp; }
        running.push(U); const done = () => { const ri = running.indexOf(U); if (ri >= 0) running.splice(ri, 1); qRun--; if (sel) selRun--; pump(); };
        loadUnit(U).then(done, done);
      }
    }
    function loadUnit(U) {
      const R = U.R, gen = ++U.gen, t0 = performance.now();
      U.state = 'loading'; mem.loads++; if (U.ever) mem.reloads++;
      let ac = null; try { ac = typeof AbortController === 'function' ? new AbortController() : null; } catch (e) {}
      U.ac = ac;
      return fetchSrc(U.url, ac && ac.signal, U.pr >= 1 ? 'high' : 'low').then(im => {
        if (U.gen !== gen) { closeSrc(im); return; }     // 加载途中被释放了
        const W = im.naturalWidth || im.width, H = im.naturalHeight || im.height;
        for (const name of Object.keys(R.st)) {          // 帧表在第一次加载到该图集时展开（1x 坐标，两档共用）
          const s = R.st[name]; if (s.atlas !== U.akey || s.frames) continue;
          try { finalize(R, name, W / U.res, H / U.res); } catch (e) { warn(R.id + '.' + name + ': ' + e.message); delete R.st[name]; }
        }
        U.img = im; U.a = W * H * 4; memAdd(U.a, 0);
        U.state = 'ok'; U.ever = true; U.pr = 0;
        stats.arrive[R.id + ':' + U.akey.replace(/^.*\//, '') + '@' + U.res + 'x'] = Math.round(performance.now());   // [animfw4c] 到达（切完前）的页面时间
        if (U.hold && !titleOn(nowS())) { U.hold = false; const kp = nowS() + 1.5; if (U.keep < kp) U.keep = kp; }   // 点开始后才到的：留 1.5 秒给局内接手
        stats.loadMs[R.id + ':' + U.akey.replace(/^.*\//, '') + '@' + U.res + 'x'] = Math.round(performance.now() - t0);
        return Promise.resolve(cutUnit(U, im, gen)).then(() => { try { if (titleOn(nowS())) selectPrefetch(nowS(), true); } catch (e) {} });   // [animfw4d] 切完（可画）后重排
      }).catch(e => {
        if (U.gen !== gen) return;
        U.state = 'failed'; U.hold = false; warn(R.id + ' ' + U.url + ': ' + (e && e.message || e));
      });
    }
    // 按帧切块：每个用到的帧一个小 ImageBitmap（同图集里矩形相同的帧只切一次，例如 idle / stand；网格里没用到的格子不切）。
    // 有 trim 提示（JSON states.X.trim = {"1":[x,y,w,h,…], "2":[…]}，该档像素、相对帧左上角）时只切不透明部分；全透明帧不切、不画。
    // 原因（SwiftShader 实测）：整张图集（~2048 宽）作为绘制源时 render() 间歇卡 30ms+；每帧一个小纹理没有这个问题。
    // 全部切完且无失败 → 立即 close 整张图集；有失败的状态继续从图集画。
    function trimOf(s, res, fw, fh) {
      if (trimOff || !s.trim) return null;
      const T = s.trim[res] || s.trim[String(res)];
      if (!Array.isArray(T) || T.length !== s.n * 4) { stats.trimBad++; return null; }
      for (let i = 0; i < s.n; i++) { const x = T[i * 4], y = T[i * 4 + 1], w = T[i * 4 + 2], h = T[i * 4 + 3]; if (!(x >= 0 && y >= 0 && w >= 0 && h >= 0 && x + w <= fw[i] && y + h <= fh[i])) { stats.trimBad++; return null; } }
      stats.trimUsed++;
      return T;
    }
    function cutUnit(U, im, gen) {
      if (bmpMode !== 'bitmap' || cutOff || typeof createImageBitmap !== 'function') return;   // 不切：一直从图集画
      const R = U.R, res = U.res, cache = new Map(), jobs = [], plan = {};
      for (const name of Object.keys(R.st)) {
        const s = R.st[name]; if (s.atlas !== U.akey || !s.frames) continue;
        const n = s.n, fx = new Array(n), fy = new Array(n), fw = new Array(n), fh = new Array(n);
        for (let i = 0; i < n; i++) { const o = i * 8; fx[i] = Math.round(s.frames[o] * res); fy[i] = Math.round(s.frames[o + 1] * res); fw[i] = Math.round(s.frames[o + 2] * res); fh[i] = Math.round(s.frames[o + 3] * res); }
        const T = trimOf(s, res, fw, fh);
        const arr = new Array(n); plan[name] = arr;
        for (let i = 0; i < n; i++) {
          let ax = fx[i], ay = fy[i], w = fw[i], h = fh[i];
          if (T) { ax += T[i * 4]; ay += T[i * 4 + 1]; w = T[i * 4 + 2]; h = T[i * 4 + 3]; }
          const key = ax + '|' + ay + '|' + w + '|' + h;
          let c = cache.get(key);
          if (!c) {
            c = { bm: null, ax, ay, w, h, empty: !(w > 0 && h > 0) }; cache.set(key, c);
            if (c.empty) stats.cutEmpty++;
            else { stats.cutBytes += w * h * 4; jobs.push(createImageBitmap(im, ax, ay, w, h).then(b => { c.bm = b; }, () => {})); }
          } else stats.cutShared++;
          arr[i] = c;
        }
      }
      return Promise.all(jobs).then(() => {
        if (U.gen !== gen) { for (const c of cache.values()) closeSrc(c.bm); return; }
        let allOk = true, bytes = 0;
        for (const name in plan) {
          const arr = plan[name]; let ok = true;
          for (let i = 0; i < arr.length; i++) if (!arr[i].empty && !arr[i].bm) { ok = false; break; }
          if (ok) U.fr[name] = arr; else { allOk = false; stats.cutFail++; }
        }
        for (const c of cache.values()) if (c.bm) bytes += c.w * c.h * 4;
        U.cache = cache; U.c = bytes; memAdd(0, bytes); stats.cuts += cache.size;
        if (allOk && U.img) { closeSrc(U.img); memAdd(-U.a, 0); U.a = 0; U.img = null; }   // 整张图集不再需要 → 立即释放
      });
    }
    function freeUnit(U) {
      U.gen++;
      U.ac = null;                                     // [animfw4d] 不再 abort（只会释放已 ok 的单位）
      if (U.cache) for (const c of U.cache.values()) { closeSrc(c.bm); c.bm = null; }
      closeSrc(U.img);
      memAdd(-U.a, -U.c); U.a = 0; U.c = 0; U.img = null; U.cache = null; U.fr = {}; U.pr = 0;
      U.state = 'new'; U.hold = false; mem.frees++;
    }
    function eachRec(fn) { for (const id in chars) { const r = chars[id]; fn(r); if (r.variants) for (const vn in r.variants) fn(r.variants[vn]); } }
    let beat = 0, hbOn = false;
    function startHb() {                               // [animfw4e] 自己的 rAF 心跳：rAF 停了（切后台 / 主线程卡死）gc 不按墙钟释放；恢复时把所有到期时间顺延停摆的时长
      if (hbOn) return; hbOn = true; beat = nowS();
      const f = () => { const n = nowS(), gap = n - beat; if (gap > 1) { eachRec(R => { for (const k in R.units) R.units[k].keep += gap; }); stats.stallShift = (stats.stallShift || 0) + 1; } beat = n; requestAnimationFrame(f); };
      requestAnimationFrame(f);
    }
    function inGame() { try { return state === 'playing' || state === 'paused' || state === 'levelup' || state === 'shop'; } catch (e) { return false; } }
    function protSet(now) {                            // [animfw4e] 对局中不按到期释放：选中角色当前造型的站立 / walk（2x 在就只留 2x）+ 每个角色最后画过的那张
      const S = new Set(), cid = curSel(), b = cid && chars[cid];
      const add = R => { if (!R || R.status !== 'ready') return; for (const ps of [standOf(R), R.st.walk]) { if (!ps || !R.atlases[ps.atlas]) continue; const H = R.units[ps.atlas + '@2'], L = R.units[ps.atlas + '@1']; if (H && H.state === 'ok') S.add(H); else if (L) S.add(L); } };
      if (b) { const v = variantRec(b, cid, null, null, now); if (v && v.status === 'ready') add(v); else add(b); }
      for (const id in chars) { const r = chars[id]; if (r.lastU) S.add(r.lastU); }
      return S;
    }
    function gameWarm(now) {                           // [animfw4e] 已进局：选中角色当前造型站立 1x（hat 8 / 基础 7）、walk 1x（5）、两者 2x（3）—— 不等主角第一次被画（原版骨骼库没到时 rigDrawHero 根本不会调到这里）
      const cid = curSel(), b = cid && chars[cid]; if (!b) return;
      if (b.status !== 'ready') { ensure(b, now); return; }
      const v = variantRec(b, cid, null, null, now), R = v && v.status === 'ready' ? v : b, w = wantRes(now);
      const pend = !!(v && v.status !== 'ready');      // hat4 JSON 还没到：先排基础站立 / walk 1x（规则 4），不排基础 2x；JSON 到了下一次看门就排 hat 的
      const sS = standOf(R), sW = R.st.walk;
      for (const [ps, pr] of [[sS, R !== b ? 8 : 7], [sW, 5]]) {
        if (!ps || !R.atlases[ps.atlas]) continue;
        const H = R.units[ps.atlas + '@2'];
        if (!(w === 2 && resOf(R, ps, 2) === 2 && H && H.state === 'ok')) need(unit(R, ps.atlas, 1), now, KEEP_GAME, pr);
        if (!pend && w === 2 && resOf(R, ps, 2) === 2) need(unit(R, ps.atlas, 2), now, KEEP_GAME, 3);
      }
    }
    function selWatch() {
      try { const now = nowS(); if (inGame()) gameWarm(now); else if (titleOn(now) && curSel() !== selId) selectPrefetch(now, true); } catch (e) {}
    }
    function gc() {
      const now = nowS();
      if (now - beat > 1) { stats.gcSkip = (stats.gcSkip || 0) + 1; return; }   // [animfw4e] rAF 停摆中：不释放
      const P = inGame() ? protSet(now) : null;
      eachRec(R => { for (const k in R.units) { const U = R.units[k]; if (U.state === 'ok' && now > U.keep && !(U.hold && titleOn(now)) && !(P && P.has(U))) freeUnit(U); } });   // [animfw4c] 在飞的不取消（加载完再按 keep 释放；点开始后选角页请求照样下完）
    }
    function keepAlive(rec, now) {     // 灵魂等不走序列帧的调用：角色还在场，已加载的素材续命，不新加载
      const until = now + KEEP_GAME * keepMul;
      const f = R => { for (const k in R.units) { const U = R.units[k]; if (U.state !== 'new' && U.keep < until) U.keep = until; } };
      f(rec); if (rec.variants) for (const vn in rec.variants) f(rec.variants[vn]);
    }
    let tlAt = -9, tlV = false;   // 选角页 / 联机房间（state 仍是 title）
    function titleOn(now) { if (now - tlAt > 0.25) { tlAt = now; const el = document.getElementById('titleOverlay'); tlV = !!(el && el.classList.contains('active')); try { if (state === 'title') tlV = true; } catch (e) {} } return tlV; }
    const PF_TITLE = ['walk', 'stand'];
    function prefetch(R, now, onTitle) {   // 在场角色：低优先级预取，并续命
      if (now - R.pfAt < 0.5) return; R.pfAt = now;
      const w = wantRes(now);
      for (const n of (onTitle ? PF_TITLE : PF_STATES)) { const ps = R.st[n]; if (ps) need(unit(R, ps.atlas, resOf(R, ps, w)), now, KEEP_GAME, 0); }
    }
    // 选绘制源：优先要的那档；没好就用另一档已加载的（不闪白）；都没有 → false（调用方回退原版骨骼）。结果放在 cur.r / cur.cuts / cur.img
    // ---------- [animfw4] 选角页：只为“当前选中的角色”预加载（idle 给卡片 + stand + walk；戴四件套帽子只用 hat4 的），优先级 3 ----------
    let selId = null, selRun = 0, selAt = -9, selT0 = 0, selSince = 0, selGo = false, selDone = false; const SEL_DELAY = 0.15;
    function curSel() { try { return selectedCharId; } catch (e) { return null; } }
    function selUnits(rec, fn) { const f = R => { for (const k in R.units) fn(R.units[k]); }; f(rec); if (rec.variants) for (const vn in rec.variants) f(rec.variants[vn]); }
    function selSync(now, cid) {                      // [animfw4d] 选中变了：上一个角色的单位不再 hold；排队中的降到最低优先级并很快过期（不再新开）；在飞的照常下完，不中止
      if (cid === selId) return;
      const old = selId && chars[selId];
      if (old) selUnits(old, U => { U.hold = false; if (U.state === 'queued' && U.pr > 1) U.pr = 1; if (U.keep > now + 0.5) U.keep = now + 0.5; });
      selGo = !selId;                                  // 第一次（默认选中）2x 也立即开始；翻卡换人 2x 等 0.15s（1x 不等）
      selId = cid; selSince = now; selDone = false; stats.selSwitch++;
    }
    function standOf(R) { return (R && R.st && (R.st.stand || R.st.walk)) || null; }   // 进局站立画的图集：st.stand，没有就 st.walk
    function selectPrefetch(now, force) {
      if (!force && selDone && now - selAt < 0.25) return; selAt = now;
      const cid = curSel(); selSync(now, cid);
      const base = cid && chars[cid]; if (!base) return;
      if (base.status !== 'ready') { ensure(base, now); return; }
      const v = variantRec(base, cid, null, null, now), vr = v && v.status === 'ready' ? v : null;
      const w = wantRes(now);
      let all = !(v && !vr);
      const req = (R, ps, res, pr, keep) => { if (!ps || !R.atlases[ps.atlas]) return null; const U = unit(R, ps.atlas, res); need(U, now, keep || KEEP_SEL, pr); if (U.state !== 'ok' && U.state !== 'failed') { U.hold = true; all = false; } return U; };
      const fin = U => !!U && (U.state === 'ok' || U.state === 'failed');
      const R = vr || base, sS = standOf(R), sW = R.st.walk;
      // 1) 1x：站立最先（hat 的 8 插到最前；基础 7），walk 1x 其次（5，和站立不同图集才排）
      const req1 = (RR, ps, pr) => {                   // 该图集 2x 已在内存：1x 不排、不再 hold，返回 2x
        if (!ps || !RR.atlases[ps.atlas]) return null;
        const H = RR.units[ps.atlas + '@2'];
        if (w === 2 && resOf(RR, ps, 2) === 2 && H && H.state === 'ok') { const L = RR.units[ps.atlas + '@1']; if (L) L.hold = false; return H; }
        return req(RR, ps, 1, pr);
      };
      const stand1 = sS ? req1(R, sS, vr ? 8 : 7) : null;
      if (sW && (!sS || sW.atlas !== sS.atlas)) req1(R, sW, 5);
      // 2) 戴帽：hat4 JSON 没到，或 hat 站立 1x 还没好 → 基础站立 1x + walk 1x 也下并 hold；hat 站立 1x 好了 → 基础的不再 hold（排队中的不开，在飞的下完）
      if (v) {
        if (!vr || !fin(stand1)) { const bS = standOf(base), bW = base.st.walk; req1(base, bS, 7); if (bW && (!bS || bW.atlas !== bS.atlas)) req1(base, bW, 5); }
        else for (const k in base.units) { const U = base.units[k]; if (U.hold) { U.hold = false; if (U.state === 'queued') { U.pr = 0; U.keep = 0; } else if (U.keep > now + 0.5) U.keep = now + 0.5; } }
      }
      // 3) 2x / idle：第一次选中立即，翻卡换人等 0.15s；2x 由 pump 保证等同图集 1x 下完
      if (!selGo && now - selSince >= SEL_DELAY) selGo = true;
      if (selGo && w === 2) {
        for (const ps of [sS, sW]) if (ps && R.atlases[ps.atlas] && resOf(R, ps, 2) === 2) { const H = req(R, ps, 2, 3); if (fin(H)) { const L = R.units[ps.atlas + '@1']; if (L) L.hold = false; } }   // 2x 到了：1x 不再 hold
        const iS = R.st.idle;
        if (iS && R.atlases[iS.atlas] && resOf(R, iS, 2) === 2) { const H = unit(R, iS.atlas, 2); if (!fin(H)) req(R, iS, 1, 2); req(R, iS, 2, 2); if (fin(H)) { const L = R.units[iS.atlas + '@1']; if (L && iS.atlas !== (sS && sS.atlas)) L.hold = false; } }
      } else if (!selGo) all = false;
      selDone = all;
      if (stand1 ? fin(stand1) : true) othersStand(now, cid);
    }
    // [animfw4d] 选角页：选中的站立 1x 好了以后，其余每个角色按“卡片实际显示的造型”（戴帽卡片 → hat4）排站立图集 1x（pr4，选角页上 hold），asap 换人时已有
    function othersStand(now, cid) {
      if (!titleOn(now) || wantRes(now) !== 2) return;
      for (const id in chars) {
        if (id === cid) continue;
        const b = chars[id]; if (b.status === 'new') ensure(b, now); if (b.status !== 'ready') continue;
        const v = variantRec(b, id, null, null, now); if (v && v.status !== 'ready') continue;   // hat4 JSON 还没到：到了会再排
        const R = v || b, ps = standOf(R); if (!ps || !R.atlases[ps.atlas]) continue;
        const H = R.units[ps.atlas + '@2']; if (H && H.state === 'ok') { const L = R.units[ps.atlas + '@1']; if (L) L.hold = false; continue; }   // 该图集 2x 已在内存（卡片 idle 和站立同图集时）：不另下 1x，已有的 1x 不再 hold
        const U = unit(R, ps.atlas, 1); need(U, now, KEEP_CARD, 4); U.hold = true;
      }
    }
    function usable(U, s) { return !!(U && U.state === 'ok' && s.frames && (U.fr[s.name] || U.img)); }
    function setCur(U, s) { cur.U = U; cur.r = U.res; cur.cuts = U.fr[s.name] || null; cur.img = cur.cuts ? null : U.img; }
    function srcFor(R, s, now, keep, res, mayLoad, prio) {
      if (!R.atlases[s.atlas]) return false;
      const w = resOf(R, s, res), U = unit(R, s.atlas, w);
      if (mayLoad) {
        if (w === 2 && U.state !== 'ok' && (co1x || U.state === 'failed')) need(unit(R, s.atlas, 1), now, keep, U.state === 'failed' ? prio : (prio >= 3 ? 7 : prio + 3));   // [animfw4d] 2x 没好：先排 1x（先独占下完、先画）
        need(U, now, keep, prio);
      }
      if (usable(U, s)) { const u = now + keep * keepMul; if (u > U.keep) U.keep = u; setCur(U, s); return true; }
      const O = R.units[s.atlas + '@' + (w === 2 ? 1 : 2)];
      if (usable(O, s)) { const u = now + keep * keepMul; if (u > O.keep) O.keep = u; setCur(O, s); if (O.res < w) stats.lowResDraws++; return true; }
      return false;
    }
    const cur = { r: 1, cuts: null, img: null, U: null };
    let co1x = false;

    // ---------- 状态机（每个角色槽位一份，常驻对象，不每帧分配）----------
    const trk = {};
    function tracker(key, cid) {
      let t = trk[key];
      if (!t) t = trk[key] = { cid: '', hp: -1, mvT: -9, hitT0: -9, deadT0: -9, seen: -9, state: '', frame: 0, res: 0, v: '' };
      if (t.cid !== cid) { t.cid = cid; t.hp = -1; t.hitT0 = -9; t.deadT0 = -9; }
      return t;
    }
    const info = { hp: -1, dead: false };
    function actorInfo(slot) {     // 只读现有状态：房主/单机读 game，客机读 net.remoteSnap.p
      info.hp = -1; info.dead = false;
      try {
        if (net.mode === 'client') {
          const p = net.remoteSnap && net.remoteSnap.p;
          if (p) for (let i = 0; i < p.length; i++) if (p[i][0] === slot) { info.hp = +p[i][5]; info.dead = !!p[i][11]; break; }
        } else if (slot === 0) { info.hp = game.player.hp; info.dead = game.player.hp <= 0; }
        else { const al = game.allies || []; for (let i = 0; i < al.length; i++) if (al[i].slot === slot) { info.hp = al[i].hp; info.dead = !!al[i].dead; break; } }
      } catch (e) {}
      return info;
    }
    function frameAt(s, t) {          // t 秒 → 帧号
      if (s.n === 1) return 0;
      if (!s.loop && t >= s.total) return s.n - 1;
      let tt;
      if (!s.loop) tt = t;
      else if (s.loopT > 0 && t >= s.total) tt = s.loopT + ((t - s.loopT) % (s.total - s.loopT));   // loopFrom：播完一遍后只循环 [loopFrom, 末帧]
      else tt = t % s.total;
      if (tt < 0) tt = 0;
      if (!s.useDur) return Math.min(s.n - 1, Math.floor(tt * s.fps));
      const c = s.cum; for (let i = 0; i < s.n; i++) if (tt < c[i]) return i;
      return s.n - 1;
    }

    // ---------- revive.js 尸体：包一层 REV.drawWorld，按同样顺序认出第几具尸体 ----------
    let revWrapped = false, inRev = false, corpseI = 0, worldM = null;
    function wrapRev() {
      if (revWrapped) return; revWrapped = true;
      if (!REV || typeof REV.drawWorld !== 'function') return;
      const o = REV.drawWorld;
      REV.drawWorld = function (ctx, t) {
        inRev = true; corpseI = 0; worldM = null;
        try {
          const S = REV.S; let anyDown = false;
          if (S && S.slots) for (const k in S.slots) if (S.slots[k] && S.slots[k].down) { anyDown = true; break; }
          if (anyDown) worldM = ctx.getTransform();
          return o.apply(this, arguments);
        } finally { inRev = false; }
      };
    }
    function corpseSlot() {
      const S = REV && REV.S; if (!S) return null;
      let i = 0;
      for (const k in S.anims) { const A = S.anims[k]; if (A && A.death && S.slots[k] && S.slots[k].down) { if (i === corpseI) { corpseI++; return +k; } i++; } }
      corpseI++; return null;
    }

    // ---------- 画一帧（零分配）----------
    let tb = null, tg = null;
    function blit(ctx, s, fi, sc, r, tint) {          // 绘制源在 cur.cuts（按帧切块）或 cur.img（图集），由 srcFor 设置
      const F = s.frames, o = fi * 8, cb = cur.cuts, img = cur.img;
      const sx = F[o], sy = F[o + 1], sw = F[o + 2], sh = F[o + 3];
      const dx = F[o + 4] * sc, dy = F[o + 5] * sc, dw = sw * sc, dh = sh * sc;
      let c = null, cx = 0, cy = 0;
      if (cb) { c = cb[fi]; if (c.empty) return; cx = c.ax / r - sx; cy = c.ay / r - sy; }   // 切块相对帧左上角的偏移（1x 单位）
      if (!tint) { if (c) ctx.drawImage(c.bm, dx + cx * sc, dy + cy * sc, c.w / r * sc, c.h / r * sc); else ctx.drawImage(img, sx * r, sy * r, sw * r, sh * r, dx, dy, dw, dh); return; }
      const W = Math.ceil(sw * r), H = Math.ceil(sh * r);
      if (!tb) { tb = document.createElement('canvas'); tb.width = 256; tb.height = 256; tg = tb.getContext('2d'); }
      if (tb.width < W || tb.height < H) { tb.width = Math.max(tb.width, W); tb.height = Math.max(tb.height, H); }
      tg.setTransform(1, 0, 0, 1, 0, 0); tg.globalAlpha = 1; tg.globalCompositeOperation = 'source-over';
      tg.clearRect(0, 0, W, H);
      if (c) tg.drawImage(c.bm, cx * r, cy * r, c.w, c.h); else tg.drawImage(img, sx * r, sy * r, sw * r, sh * r, 0, 0, W, H);
      tg.globalCompositeOperation = 'source-atop';
      tg.fillStyle = typeof tint === 'function' ? tint(tg) : tint;
      tg.fillRect(0, 0, W, H);
      tg.globalCompositeOperation = 'source-over';
      ctx.drawImage(tb, 0, 0, W, H, dx, dy, dw, dh);
      stats.tinted++;
    }
    // 配件：同一套骨骼只画帽子/专属件 + 道具 + 环绕武器，身体骨骼全部隐藏
    const hideCache = new WeakMap(), hideCache2 = new WeakMap();
    const GEAR_RE2 = /^(ledger|basket)$/;   // 帽子已烤进图（变体）时：只剩专属件继续由骨骼叠画
    let pfOrig = null, hbNow = false, ntNow = false;
    function hidePose(B, k, s2) {
      if (pfOrig) { try { pfOrig(B, k, s2); } catch (e) {} }
      const hc = hbNow ? hideCache2 : hideCache, re = hbNow ? GEAR_RE2 : GEAR_RE;
      let hl = hc.get(B);
      if (!hl) { hl = []; for (const n in B) if (!re.test(n)) hl.push(n); hc.set(B, hl); }
      for (let i = 0; i < hl.length; i++) { const b = B[hl[i]]; if (b) b.hidden = true; }
    }
    const pass = [{}, {}, {}];
    function gearPasses(ctx, charId, x, y, st, opt, s, fi, k, facing, hatBaked, noTint) {
      const A = s.att, o = fi * 6;
      hbNow = hatBaked; ntNow = noTint;
      const sameAll = A[o] === A[o + 2] && A[o + 1] === A[o + 3] && A[o] === A[o + 4] && A[o + 1] === A[o + 5];
      pfOrig = st.poseFn || null;
      const mv = st.moving, wp = st.walkPhase, hf = st.hitFlash, dt = st.dashTime;
      st.moving = false; st.walkPhase = 0; st.hitFlash = 0; st.dashTime = 0; st.poseFn = hidePose;
      try {
        if (sameAll) one(ctx, charId, x, y, st, opt, 0, A[o] * facing * k, A[o + 1] * k, false, false);
        else {
          one(ctx, charId, x, y, st, opt, 0, A[o] * facing * k, A[o + 1] * k, true, true);               // 帽子/专属件
          one(ctx, charId, x, y, st, opt, 1, A[o + 4] * facing * k, A[o + 5] * k, false, true);          // 道具 + 大招光环
          if (!opt.skipWeapons) one(ctx, charId, x, y, st, opt, 2, A[o + 2] * facing * k, A[o + 3] * k, true, false); // 武器
        }
      } finally { st.moving = mv; st.walkPhase = wp; st.hitFlash = hf; st.dashTime = dt; st.poseFn = pfOrig; pfOrig = null; }
    }
    function one(ctx, charId, x, y, st, opt, i, ox, oy, skipGear, skipWeapons) {
      const p = pass[i];
      p.tint = ntNow ? null : (opt.tint || null); p.size = opt.size || HERO_PX; p.skipGear = !!(opt.skipGear || skipGear); p.skipWeapons = !!(opt.skipWeapons || skipWeapons); p.skipHalo = p.skipGear;
      ctx.save(); ctx.translate(ox, oy);
      try { PotatoGameRig.draw(ctx, charId, x, y, st, p); } catch (e) {}
      ctx.restore();
      stats.gearPasses++;
    }

    // 当前是否戴四件套（4 级熟练度）帽子：判定与游戏里一致 —— 绘制调用带 st.hat4（联机各槽位由 raHatSlot 给出）就用它；
    // 没带（单机本机）就问游戏自己的 raWear(角色)；联机尸体按槽位问 raHatSlot。raWear 读存档，所以每 0.5 秒才问一次。
    function wantHat(rec, cid, st, slot, now) {
      if (st && st.hat4 !== undefined) return !!st.hat4;
      if (slot != null && net.mode !== 'solo' && typeof raHatSlot === 'function') { try { return !!raHatSlot(slot, cid); } catch (e) { return false; } }
      if (now - rec.hatAt > 0.5) { rec.hatAt = now; try { rec.hatV = typeof raWear === 'function' ? !!raWear(cid) : false; } catch (e) { rec.hatV = false; } }
      return rec.hatV;
    }
    function variantRec(rec, cid, st, slot, now) {      // 返回要用的变体记录（可能还没加载好），不需要变体返回 null
      const v = rec.variants && rec.variants.hat4; if (!v || v.status === 'failed') return null;
      if (!wantHat(rec, cid, st, slot, now)) return null;
      if (v.status === 'new') ensure(v, now);           // 第一次要用才懒加载
      return v;
    }
    // 调试计时（?animfwprof=1 或 __animfw.prof(true) 打开；默认关，关时每次 draw 只多一次布尔判断）
    let profOn = false; const PD = { draw: [0, 0, 0, 0], gear: [0, 0, 0, 0], blit: [0, 0, 0, 0] }; // [次数, 总ms, 最大ms, >3ms 次数]
    function pacc(a, d) { a[0]++; a[1] += d; if (d > a[2]) a[2] = d; if (d > 3) a[3]++; }
    api.prof = function (on) { profOn = on !== false; if (on === true) for (const k in PD) PD[k] = [0, 0, 0, 0]; };
    api.profData = PD;
    // rigDrawHero 末尾调用：返回 true = 已用序列帧画完；false = 走原版骨骼
    function draw(ctx, charId, x, y, st, opt) {
      if (!profOn) return drawIn(ctx, charId, x, y, st, opt);
      const t0 = performance.now(); const r = drawIn(ctx, charId, x, y, st, opt); pacc(PD.draw, performance.now() - t0); return r;
    }
    function drawIn(ctx, charId, x, y, st, opt) {
      const rec = chars[charId]; if (!rec) { if (manPend && !inRev && inGame()) { stats.hidePend = (stats.hidePend || 0) + 1; return true; } return false; }   // [animfw4e] 清单没到：局内不画主角，不画骨骼
      if (!revWrapped) wrapRev();
      const now = performance.now() / 1000;
      if (rec.status !== 'ready') { ensure(rec, now); stats.fbNotReady++; if (rec.status !== 'failed' && !inRev && inGame()) { stats.hideGame = (stats.hideGame || 0) + 1; return true; } return false; }   // [animfw4e] 角色 JSON 没到：局内不画（JSON 失败才退原版）
      let state = null, t = now, key = null, facing = st.facing || 1, corpse = null;
      if (inRev) {
        if (opt.tint !== CORPSE_TINT) { keepAlive(rec, now); return false; }   // 灵魂等：原版（素材续命，不释放）
        const slot = corpseSlot(); if (slot == null) return false;
        const D = REV.S.anims[slot] && REV.S.anims[slot].death; if (!D) return false;
        state = 'death'; t = Math.max(0, REV.S.clock - D.t0); corpse = D; facing = D.facing || 1; key = slot;
        const tr = tracker('s' + slot, charId); tr.state = 'death'; tr.deadT0 = now - t; tr.seen = now;
      } else if (st.skipGear && opt.tint) {
        state = 'walk'; t = 0;                            // 冲刺残影：取 walk 第 0 帧
      } else {
        const coop = net.mode !== 'solo';
        key = coop ? (REV && REV.S && REV.S.cur != null ? REV.S.cur : null) : 0;
        if (key == null) state = st.moving ? 'walk' : 'stand';
        else {
          const tr = tracker('s' + key, charId), I = actorInfo(key);
          if (now - tr.seen > 1) { tr.hp = I.hp; tr.hitT0 = -9; }  // 隔了很久（新一局/重连）只同步血量，不算受击
          tr.seen = now;
          if (I.hp >= 0) { if (tr.hp >= 0 && I.hp < tr.hp && I.hp > 0) tr.hitT0 = now; tr.hp = I.hp; }
          if (st.moving) tr.mvT = now;
          const mv = now - tr.mvT < 0.12;
          const hs = rec.st.hit;
          if (I.dead) { if (tr.deadT0 < 0) tr.deadT0 = now; state = 'death'; t = now - tr.deadT0; }
          else {
            tr.deadT0 = -9;
            if (now - tr.hitT0 < (hs && hs.total ? hs.total : 0.25)) { state = 'hit'; t = now - tr.hitT0; }
            else state = mv ? 'walk' : 'stand';
          }
          tr.state = state;
        }
      }
      const gNow = !inRev && inGame();   // [animfw4e] 对局中（尸体 / 灵魂除外）
      let R = rec, hb = false, baseLoad = true, hatPend = false, vv = null;          // R = 实际用的记录（基础造型或变体）；hb = 帽子已烤进图；baseLoad = 允许加载基础造型素材
      if (rec.variants) {
        const v = variantRec(rec, charId, st, key, now);
        if (v) { vv = v; baseLoad = false; hatPend = true; if (v.status === 'ready') { if (v.st[state] || (state === 'stand' && v.st.walk)) { R = v; hb = true; } else baseLoad = true; } }   // 戴帽：不加载基础造型（变体缺该状态时才用基础）
      }
      let s = R.st[state];
      if (state === 'stand' && !s) { s = R.st.walk; t = 0; }     // 没配 stand：walk 第 0 帧
      if (!s) { stats.fbNoState++; if (key != null && trk['s' + key]) trk['s' + key].fb = state; if (!gNow) return false; }   // [animfw4e] 局内缺该状态：下面找同角色已加载的帧  // 该状态缺失 → 原版
      const wres = wantRes(now);
      if (!inRev && selId !== null) { const cs = curSel(); if (cs !== selId) selSync(now, cs); }   // [animfw4] 点开始时选中已变：上一个预加载的立刻取消
      // [animfw4] 单机选角页：世界里画的是默认英雄（balanced），被选角面板盖住；它不是选中的角色就不为它加载 / 预取，已有的也不续命（不再白占带宽和内存）
      const bgHero = !inRev && net.mode === 'solo' && titleOn(now) && charId !== curSel();
      const mayL = (R !== rec || baseLoad) && !bgHero;
      co1x = true; let ok = !!s && srcFor(R, s, now, bgHero ? 0 : KEEP_GAME, wres, mayL, (!inRev && net.mode === 'solo' && !bgHero) ? 3 : 1); co1x = false;   // [animfw4c] 只有这里 2x 没好时同时补 1x   // 先排当前状态（stand），再预取其它
      if (mayL && !inRev && wres === 2) for (const n of ['stand', 'walk']) {   // [animfw4d] 本机：站立 1x（7）之后 walk 1x（5）也排（2x 已好的不排）
        const ps = n === 'stand' ? standOf(R) : R.st.walk; if (!ps || !R.atlases[ps.atlas] || resOf(R, ps, 2) !== 2) continue;
        const H = R.units[ps.atlas + '@2']; if (H && H.state === 'ok') continue;
        need(unit(R, ps.atlas, 1), now, KEEP_GAME, net.mode === 'solo' ? (n === 'stand' ? 7 : 5) : 4);
      }
      if (mayL) prefetch(R, now, titleOn(now));   // 选角页 / 房间里的英雄预览只预取 walk/stand（进局不闪骨骼），局内再加 hit/death
      if (!ok && R !== rec) {                            // 变体还在加载：基础造型已在内存就先用它，不额外加载
        let bs = rec.st[state]; if (state === 'stand' && !bs) bs = rec.st.walk;
        if (bs && srcFor(rec, bs, now, 1, wres, false, 0)) { ok = true; R = rec; s = bs; hb = false; }
      }
      if (!ok && !corpse && state !== 'death') {         // [animfw4] 这个状态的图集还没好：同一造型的 idle 已在内存就先画 idle（戴帽时只用 hat4 的 idle，不退没帽子的基础造型）
        const is = R.st.idle;
        const ss = state !== 'stand' ? standOf(R) : null;   // [animfw4d] hit / walk 没好：同造型站立已在内存就先画站立（受击红色照常叠）
        if (ss && srcFor(R, ss, now, 1, wres, false, 0)) { s = ss; hb = R !== rec; ok = true; stats.standFb = (stats.standFb || 0) + 1; }
        else if (is && srcFor(R, is, now, 1, wres, false, 0)) { s = is; t = now; hb = R !== rec; ok = true; stats.idleFb++; }
        else if (R !== rec && rec.st.idle && srcFor(rec, rec.st.idle, now, 1, wres, false, 0)) { R = rec; s = rec.st.idle; t = now; hb = false; ok = true; stats.idleFb++; }   // [animfw4d] hat 没好：基础造型已在内存就先画基础，不画骨骼
        else if (state === 'stand' && R.st.walk && R.st.walk !== s && srcFor(R, R.st.walk, now, 1, wres, false, 0)) { s = R.st.walk; t = 0; hb = R !== rec; ok = true; stats.walkFb = (stats.walkFb || 0) + 1; }   // [animfw4d] 站立 / idle 都没好但 walk 已在内存：walk 第 0 帧
      }
      if (!ok && gNow) {                                // [animfw4e] 局内最后兜底：同角色（要戴帽先 hat4，再基础）内存里任意已加载的 站立 / walk / idle / hit / death（1x、2x 都算），一律不加载；受击红色照常叠
        const C = vv && vv.status === 'ready' ? [vv, rec] : [rec];
        for (let ci = 0; ci < C.length && !ok; ci++) {
          const RR = C[ci]; if (!RR.st) continue;
          const L5 = [standOf(RR), RR.st.walk, RR.st.idle, RR.st.hit, RR.st.death];
          for (let li = 0; li < L5.length; li++) {
            const ps = L5[li]; if (!ps) continue;
            if (srcFor(RR, ps, now, 1, wres, false, 0)) { R = RR; s = ps; hb = RR !== rec; ok = true; t = (ps === RR.st.walk && state !== 'walk' && state !== 'hit') ? 0 : now; stats.lastFb = (stats.lastFb || 0) + 1; break; }
          }
        }
      }
      if (!ok && gNow) {                                // [animfw4e] 什么都没有：这一帧不画主角（不画骨骼）；只有图集下载失败（站立 1x 失败）才退原版
        const dead = RR => { const ps = standOf(RR); if (!ps || !RR.atlases || !RR.atlases[ps.atlas]) return true; const L = RR.units[ps.atlas + '@1']; return !!(L && L.state === 'failed'); };
        if (!(dead(rec) && (!vv || vv.status !== 'ready' || dead(vv)))) { stats.hideGame = (stats.hideGame || 0) + 1; if (key != null && trk['s' + key]) trk['s' + key].fb = 'hidden'; return true; }
      }
      if (!ok) { stats.fbNotReady++; if (key != null && trk['s' + key]) trk['s' + key].fb = 'loading'; return false; }   // 没加载好 → 原版骨骼
      const fi = frameAt(s, t);
      const k = (opt.size || HERO_PX) / HERO_PX, sc = R.def.scale * k, r = cur.r;
      if (key != null && trk['s' + key]) { const tr = trk['s' + key]; tr.frame = fi; tr.res = r; tr.fb = null; tr.v = hb ? 'hat4' : ''; }
      // 素材自带闪白的帧（JSON noTint）不叠红色受击着色，否则白闪被盖住
      let tint = corpse ? null : (opt.tint || null);
      const nt = !!(tint && s.nt && (s.nt === 1 || s.nt[fi]));
      if (nt) { tint = null; stats.noTint++; }
      if (hb) stats.varDraws++;
      ctx.save();
      if (corpse) {
        if (worldM) ctx.setTransform(worldM);
        ctx.translate(corpse.x, corpse.y);
      } else ctx.translate(x, y);
      if (!corpse && st.invuln > 0 && Math.floor(st.invuln * 18) % 2 === 0) ctx.globalAlpha *= 0.55;
      ctx.translate(R.def.off[0] * k * facing, (FOOT_Y + R.def.off[1]) * k);
      if (facing * R.def.flipSrc < 0) ctx.scale(-1, 1);
      if (profOn) { const t2 = performance.now(); blit(ctx, s, fi, sc, r, tint); pacc(PD.blit, performance.now() - t2); }
      else blit(ctx, s, fi, sc, r, tint);
      ctx.restore();
      stats.draws++;
      if (!corpse && cur.U) { rec.lastU = cur.U; }   // [animfw4e] 最后画过的单位：局内 gc 不释放
      if (corpse) { stats.corpse++; ctx.globalAlpha = 0; return true; } // 尸体后面的叉叉眼由 drawCorpse 的 save/restore 包着：本次调用内藏掉
      if (s.gear && window.PotatoGameRig) {
        if (profOn) { const t1 = performance.now(); gearPasses(ctx, charId, x, y, st, opt, s, fi, k, facing, hb, nt); pacc(PD.gear, performance.now() - t1); }
        else gearPasses(ctx, charId, x, y, st, opt, s, fi, k, facing, hb, nt);
      }
      return true;
    }

    // ---------- 选角 idle / 结算 victory（小画布，帧号变了才重画）----------
    const cards = [];   // {cv, g, img(el), cid, last}
    let endCv = null, endKind = null, loopOn = false;
    function fitDraw(g, W, H, rec, s, fi) {               // 调用前已由 srcFor 设好 cur
      const b = s.bbox, bw = b[2] - b[0], bh = b[3] - b[1];
      const k = Math.min(W * 0.92 / bw, H * 0.92 / bh);
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
      g.translate(W / 2 - (b[0] + bw / 2) * k, H / 2 - (b[1] + bh / 2) * k);
      blit(g, s, fi, k, cur.r, null);
      g.setTransform(1, 0, 0, 1, 0, 0);
      return true;
    }
    function scanCards() {
      if (!api.on || manPend) return;
      const grid = document.getElementById('charGrid'); if (!grid) return;
      cards.length = 0;
      const els = grid.querySelectorAll('.char-card');
      for (let i = 0; i < els.length; i++) {
        const ch = CHARACTERS[i]; if (!ch || !chars[ch.id]) continue;
        const av = els[i].querySelector('.char-avatar'); if (!av) continue;
        const im = av.querySelector('img');
        let cv = av.querySelector('canvas.af-cv');
        if (!cv) { cv = document.createElement('canvas'); cv.className = 'af-cv'; av.classList.add('af-av'); av.appendChild(cv); }
        cards.push({ cv, g: cv.getContext('2d'), img: im, cid: ch.id, last: -1, w: 0 });
      }
      stats.cards = cards.length;
      kick();
    }
    function watchScreens() {
      const st = document.createElement('style');
      st.textContent = '.af-av{position:relative}.af-av canvas.af-cv{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;display:none}' +
        '#afEndPose{display:none;margin:6px auto 2px;width:160px;height:160px}#endOverlay.af-end-on #auEndPose{display:none!important}'; // 与 anim-upgrade 的 #auEndPose 同尺寸同位置：有序列帧时替换它，不多占版面
      document.head.appendChild(st);
      const grid = document.getElementById('charGrid');
      if (grid) new MutationObserver(scanCards).observe(grid, { childList: true });
      const ov = document.getElementById('endOverlay');
      if (ov) new MutationObserver(onEnd).observe(ov, { attributes: true, attributeFilter: ['class'] });
      const tt = document.getElementById('titleOverlay');
      if (tt) new MutationObserver(kick).observe(tt, { attributes: true, attributeFilter: ['class'] });
    }
    function onEnd() {
      const ov = document.getElementById('endOverlay');
      if (!ov || !ov.classList.contains('active')) { if (endCv && endCv.style.display !== 'none') endCv.style.display = 'none'; if (ov && ov.classList.contains('af-end-on')) ov.classList.remove('af-end-on'); endKind = null; return; } // 只在确有变化时改 class（改 class 会再触发本观察器）
      if (endKind) return;
      let cid = null; try { cid = game && game.char && game.char.id; } catch (e) {}
      endKind = state === 'victory' ? 'victory' : 'death';
      api.endChar = cid; api.endKind = endKind;
      if (!cid || !chars[cid]) return;
      if (!endCv) {
        endCv = document.createElement('canvas'); endCv.id = 'afEndPose';
        const au = document.getElementById('auEndPose'), sub = document.getElementById('endSub');
        if (au && au.parentNode) au.parentNode.insertBefore(endCv, au.nextSibling); else if (sub && sub.parentNode) sub.parentNode.insertBefore(endCv, sub);
      }
      endCv._t0 = null; endCv._last = -1; endCv._rec = null;
      kick();
    }
    function kick() { if (!loopOn && api.on && !manPend) { loopOn = true; requestAnimationFrame(tick); } }
    function sizeCv(cv) {
      const dpr = Math.min(3, window.devicePixelRatio || 1);
      const w = Math.max(1, Math.round(cv.clientWidth * dpr)), h = Math.max(1, Math.round(cv.clientHeight * dpr));
      if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; return true; }
      return false;
    }
    function estH(s) { if (s.bbox) return Math.max(1, s.bbox[3] - s.bbox[1]); const g = s.rects && s.rects.grid; return Math.max(1, (g && num(g.frameH, 0)) || (Array.isArray(s.rects) && s.rects[0] && s.rects[0].sh) || HERO_PX); }
    function resFor(cv, s, now) { if (quality(now) === 'low') return 1; const h = cv.height > 8 ? cv.height : 160 * Math.min(3, window.devicePixelRatio || 1); return (h * 0.92 / estH(s)) > 1.25 ? 2 : 1; }   // 画布还没显示时按 160 CSS px 估
    // 小画布：选记录（戴帽且变体就绪 → 变体），返回 {R,s} 并设好 cur；没有可画的返回 null
    const pickOut = { R: null, s: null };
    function pickSmall(base, cid, name, cv, now, keep, prio, noLoad) {
      if (base.status !== 'ready') { ensure(base, now); return null; }
      let R = base, baseLoad = true;
      if (base.variants) { const v = variantRec(base, cid, null, null, now); if (v) { baseLoad = false; if (v.status === 'ready') { if (v.st[name]) R = v; else baseLoad = true; } } }
      const s = R.st[name]; if (!s) return (pickOut.R = R, pickOut.s = null, pickOut);
      const res = resFor(cv, s, now);
      if (srcFor(R, s, now, keep, res, (R !== base || baseLoad) && !noLoad, prio || 1)) return (pickOut.R = R, pickOut.s = s, pickOut);
      if (R !== base && base.st[name] && srcFor(base, base.st[name], now, 1, res, false, 0)) return (pickOut.R = base, pickOut.s = base.st[name], pickOut);
      return null;
    }
    function tick() {
      const now = performance.now() / 1000;
      const title = document.getElementById('titleOverlay');
      const tOn = title && title.classList.contains('active');
      const eOv = document.getElementById('endOverlay');
      const eOn = endCv && eOv && eOv.classList.contains('active') && endKind;
      if (tOn) selectPrefetch(now);
      if (tOn) for (const c of cards) {                  // 卡片只加载 idle（戴四件套帽子：只加载 hat4 的 idle）
        const base = chars[c.cid]; if (!base) continue;
        if (c.cv.style.display !== 'block') { c.cv.style.display = 'block'; }
        const resized = sizeCv(c.cv);
        const p = pickSmall(base, c.cid, 'idle', c.cv, now, KEEP_CARD, c.cid === selId ? 2 : 1, !selGo);
        if (p && !p.s) { c.cv.style.display = 'none'; if (c.img) c.img.style.visibility = ''; continue; }   // 没有 idle → 原头像
        if (!p) continue;                                // 还在加载：原头像先顶着
        const tag = p.R.id + '@' + cur.r;
        if (c.tag !== tag) { c.tag = tag; c.last = -1; }
        const fi = frameAt(p.s, now);
        if (fi !== c.last || resized) { if (fitDraw(c.g, c.cv.width, c.cv.height, p.R, p.s, fi)) { c.last = fi; if (c.img) c.img.style.visibility = 'hidden'; } }
      }
      if (eOn) {                                        // 结算页才加载 victory（失败 = death，局内多半还在内存）
        const base = chars[api.endChar];
        const p = base ? pickSmall(base, api.endChar, endKind, endCv, now, KEEP_END) : null;
        const s = p && p.s;
        if (s) {
          if (endCv._t0 == null) endCv._t0 = now;       // 素材到位才从第 0 帧开始播（懒加载不吞掉开头）
          const tag = p.R.id + '@' + cur.r;
          if (endCv._rec !== tag) { endCv._rec = tag; endCv._last = -1; }
          if (endCv.style.display !== 'block') { endCv.style.display = 'block'; if (!eOv.classList.contains('af-end-on')) eOv.classList.add('af-end-on'); }
          sizeCv(endCv);
          const fi = frameAt(s, now - endCv._t0);
          if (fi !== endCv._last) { if (fitDraw(endCv.getContext('2d'), endCv.width, endCv.height, p.R, s, fi)) endCv._last = fi; }
          api.endFrame = fi;
        } else if (p === null && base && base.status !== 'failed') { /* 还在加载：原版 #auEndPose 先顶着 */ }
        else if (endCv.style.display !== 'none') { endCv.style.display = 'none'; if (eOv.classList.contains('af-end-on')) eOv.classList.remove('af-end-on'); } // 没有该状态 → 留原版 #auEndPose
      }
      if (tOn || eOn) requestAnimationFrame(tick); else loopOn = false;
    }

    try {
      Object.defineProperty(window, '__animfw', { configurable: true, get() {
        const uinfo = R => { const o = {}; for (const k in R.units) { const U = R.units[k]; if (U.state !== 'new') o[U.akey.replace(/^.*\//, '') + '@' + U.res] = { state: U.state, atlasB: U.a, cutB: U.c, keepIn: Math.round((U.keep - performance.now() / 1000) * 10) / 10 }; } return o; };
        const c = {}; for (const k of Object.keys(chars)) { const r = chars[k]; c[k] = { variants: r.variants ? Object.fromEntries(Object.entries(r.variants).map(([vn, v]) => [vn, { status: v.status, states: v.st ? Object.keys(v.st) : [], loaded: v.st ? Object.keys(v.st).filter(n => v.st[n].frames) : [], units: uinfo(v) }])) : null, status: r.status, placeholder: r.placeholder, states: r.st ? Object.keys(r.st) : [], loaded: r.st ? Object.keys(r.st).filter(n => r.st[n].frames) : [], units: uinfo(r) }; }
        const t = {}; for (const k of Object.keys(trk)) t[k] = { cid: trk[k].cid, state: trk[k].state, frame: trk[k].frame, res: trk[k].res, fb: trk[k].fb || null, v: trk[k].v || '' };
        return { sel: { id: selId, run: selRun }, mem: Object.assign({}, mem), gc, prof: api.prof, profData: JSON.parse(JSON.stringify(PD)), on: api.on, mode, manifest, quality: quality(performance.now() / 1000 + 2), wantRes: wantRes(performance.now() / 1000 + 2), chars: c, trk: t, stats: JSON.parse(JSON.stringify(stats)), cards: cards.length, end: { kind: api.endKind || null, char: api.endChar || null, frame: api.endFrame == null ? null : api.endFrame, shown: !!(endCv && endCv.style.display === 'block') } };
      } });
    } catch (e) {}
    boot();   // [animfw4] 清单 + 选中角色 JSON 马上拉（只有几十 KB）；图集预加载在 load 之后由选角页 tick 触发
    return api;
  })();

