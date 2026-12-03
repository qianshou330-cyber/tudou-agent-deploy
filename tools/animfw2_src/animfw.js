  // ===== [ANIMFW] 角色序列帧动画框架（Godot 导出图集：idle 选角 / victory 结算 / walk / hit / death，可选 stand）=====
  // 纯本地渲染：不加、不改任何快照字段，不改协议、不改游戏逻辑，不消耗 Math.random。
  // 客机由已有快照推算：位置变化 = walk，血量 p[5] 下降 = hit，倒地（已有 rv 字段 / p[11]）= death。
  // 清单 anim/index.json；默认只启用 placeholder!==true 的角色（真素材）；?animfw=1 连占位一起开；?animfw=0 全关。
  // 任何一步失败（清单 / JSON / 图集 / 某个状态缺失）→ 该角色或该状态回退到原版骨骼画法，不抛错、不画白块。
  // 低档特效（localStorage tudou_vfx_quality_v1=low 或 ?vfxq=low）用 1x 图集；高档且 DPR≥1.5 用 2x。按需懒加载，首屏不阻塞。
  const ANIMFW = (function () {
    const BASE = 'anim/';
    const FOOT_Y = 24;                 // 锚点（脚底中心）对齐到角色原点下方 24 游戏像素（66px 角色的脚底，影子中心 y=22 附近）
    const HERO_PX = 66;                // rigDrawHero 默认绘制尺寸；size 参数按比例缩放
    const STATES = ['idle', 'victory', 'walk', 'hit', 'death', 'stand'];
    const LOOP_DEF = { idle: true, victory: true, walk: true, stand: true, hit: false, death: false };
    const GEAR_DEF = { idle: true, victory: true, walk: true, stand: true, hit: true, death: false };
    const CORPSE_TINT = 'rgba(110,110,125,0.45)'; // revive.js drawCorpse 的尸体染色（用来认出尸体那一次调用）
    const GEAR_RE = /^(hat|hat4|hat4_.+|ledger|basket)$/; // 帽子 / 专属件骨骼：叠在序列帧上面
    let mode = 'auto', manifest = 'index.json', vfxqUrl = null, bmpMode = 'bitmap', cutOff = false; // bmpMode: bitmap（默认）| canvas | img（仅测试对比用）
    try {
      const q = new URLSearchParams(location.search);
      if (q.get('animfwprof') === '1') setTimeout(() => api.prof(true), 0);
      const v = q.get('animfw'); if (v === '1') mode = 'force'; else if (v === '0') mode = 'off';
      const m = q.get('animfwm'); if (m && /^[A-Za-z0-9_-]+\.json$/.test(m)) manifest = m;
      const vq = q.get('vfxq'); if (vq === 'low' || vq === 'high') vfxqUrl = vq;
      const bm = q.get('animfwbmp'); if (bm === 'img' || bm === 'canvas') bmpMode = bm; else if (bm === 'nocut') cutOff = true;
    } catch (e) {}
    const chars = Object.create(null);
    const stats = { srcKind: '', cuts: 0, cutFail: 0, cutBytes: 0, noTint: 0, varDraws: 0, draws: 0, corpse: 0, fbNotReady: 0, fbNoState: 0, tinted: 0, gearPasses: 0, cards: 0, endShown: 0, loadMs: {}, errors: [] };
    const api = { on: false, mode, manifest, chars, stats, draw };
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
    function mkRec(id, jsonRel, placeholder) { return { id, url: BASE + jsonRel, dir: BASE + jsonRel.replace(/[^\/]*$/, ''), placeholder, status: 'new', st: null, atlases: null, res: 0, variants: null, hatAt: -9, hatV: false, isVar: false }; }
    // 造型变体：rec.variants[名字] = 完整的角色记录（自己的 JSON / 图集 / 状态）。目前游戏里只有一种条件：hat4（戴 4 级熟练度帽）。
    // path：来自清单时相对 anim/，来自角色 JSON 时相对该 JSON 所在目录（fromManifest=false）。
    function addVariant(rec, name, path, fromManifest) {
      if (rec.isVar || !/^[A-Za-z0-9_]+$/.test(name) || !okPath(path)) { warn('bad variant ' + rec.id + '.' + name); return; }
      const rel = fromManifest ? path : (rec.url.slice(BASE.length).replace(/[^\/]*$/, '') + path);
      if (okPath(rel) && rel.indexOf('..') < 0) { rec.variants = rec.variants || {}; if (!rec.variants[name]) { const v = mkRec(rec.id + '#' + name, rel, rec.placeholder); v.isVar = true; rec.variants[name] = v; } }
    }
    function boot() {
      if (mode === 'off') return;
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
        api.on = n > 0;
        if (api.on) { watchScreens(); scanCards(); }
      }).catch(err => warn(err && err.message || err));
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
        atl[key] = { 1: rec.dir + u1, 2: u2 ? rec.dir + u2 : null };
        return key;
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

    // ---------- 懒加载 ----------
    // 图集解码后转成 ImageBitmap：drawImage 直接用已解码的位图，避免 HTMLImageElement 在绘制时反复走解码缓存 / 纹理上传。
    // 回退：没有 createImageBitmap（或失败）→ 整张图集拷到离屏 canvas → 再不行就用原 Image。
    function toSource(im) {
      if (bmpMode === 'img') return Promise.resolve(im);
      const viaCanvas = () => {
        try { const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; c.getContext('2d').drawImage(im, 0, 0); stats.srcKind = 'canvas'; return c; } catch (e) { stats.srcKind = 'img'; return im; }
      };
      if (bmpMode === 'canvas' || typeof createImageBitmap !== 'function') return Promise.resolve(viaCanvas());
      return createImageBitmap(im).then(b => { stats.srcKind = 'bitmap'; return b; }, () => viaCanvas());
    }
    function loadImg(url) {
      return new Promise((res, rej) => {
        const im = new Image(); im.decoding = 'async';
        im.onload = () => { (im.decode ? im.decode().catch(() => {}) : Promise.resolve()).then(() => toSource(im)).then(res); };
        im.onerror = () => rej(new Error('img ' + url));
        im.src = url;
      });
    }
    function ensure(rec, now) {
      if (rec.status === 'new') {
        rec.status = 'loading'; const t0 = performance.now();
        fetch(rec.url, { cache: 'no-cache' }).then(r => r.ok ? r.json() : Promise.reject(new Error('json ' + r.status))).then(j => {
          parse(rec, j);
          if (!Object.keys(rec.st).length) throw new Error('no usable states');
          rec.imgs = {}; rec.status = 'json';
          stats.loadMs[rec.id] = Math.round(performance.now() - t0);
          loadRes(rec, wantRes(now));
        }).catch(e => { rec.status = 'failed'; warn(rec.id + ': ' + (e && e.message || e)); });
        return;
      }
      if (rec.status === 'json' || rec.status === 'ready') {
        let w = wantRes(now);
        if (w === 2) for (const k in rec.atlases) if (!rec.atlases[k][2]) { w = 1; break; }
        const sl = rec.imgs[w];
        if (!sl) loadRes(rec, w); else if (sl.state === 'ok') rec.res = w;
      }
    }
    function loadRes(rec, res) {
      const keys = Object.keys(rec.atlases);
      if (res === 2 && keys.some(k => !rec.atlases[k][2])) res = 1;  // 没给 2x → 用 1x
      if (rec.imgs[res] && rec.imgs[res].state) return;
      const slot = rec.imgs[res] = { state: 'loading', map: {} };
      const t0 = performance.now();
      Promise.all(keys.map(k => loadImg(rec.atlases[k][res]).then(im => { slot.map[k] = im; }))).then(() => {
        const any = slot.map[keys[0]];
        // 尺寸核对：2x 图集必须正好是 1x 坐标的 2 倍
        for (const name of Object.keys(rec.st)) {
          const s = rec.st[name], im = slot.map[s.atlas];
          try { finalize(rec, name, (im.naturalWidth || im.width) / res, (im.naturalHeight || im.height) / res); }
          catch (e) { warn(rec.id + '.' + name + ': ' + e.message); delete rec.st[name]; }
        }
        slot.state = 'ok'; rec.res = res; rec.status = 'ready';
        stats.loadMs[rec.id + '@' + res + 'x'] = Math.round(performance.now() - t0);
        void any;
        startCuts(rec, slot, res);
      }).catch(e => {
        slot.state = 'failed'; warn(rec.id + ' ' + res + 'x: ' + (e && e.message || e));
        if (res === 2) loadRes(rec, 1);
        else if (!rec.res) rec.status = 'failed';
      });
    }
    // 按帧切块：每帧一个小 ImageBitmap（去掉图集边距，idle/stand 共用同一块）。
    // 原因（SwiftShader 实测）：整张图集（~2048 宽）作为绘制源时，纹理被换出 / 重传会让 render() 间歇卡 30ms+；每帧一个小纹理没有这个问题。
    // 切块是异步的：没切完 / 失败的状态仍然从图集画（atlas 路径），全部切完且无失败才释放图集位图。
    function startCuts(rec, slot, res) {
      slot.cuts = {};
      if (bmpMode !== 'bitmap' || cutOff || typeof createImageBitmap !== 'function') return;
      const cache = new Map(), jobs = [], names = Object.keys(rec.st), plan = {};
      for (const name of names) {
        const s = rec.st[name], im = slot.map[s.atlas]; if (!s.frames || !im) continue;
        const arr = new Array(s.n); plan[name] = arr;
        for (let i = 0; i < s.n; i++) {
          const o = i * 8, sx = Math.round(s.frames[o] * res), sy = Math.round(s.frames[o + 1] * res), sw = Math.round(s.frames[o + 2] * res), sh = Math.round(s.frames[o + 3] * res);
          const key = s.atlas + '|' + sx + '|' + sy + '|' + sw + '|' + sh;
          let c = cache.get(key);
          if (!c) { c = { bm: null }; cache.set(key, c); stats.cutBytes += sw * sh * 4; jobs.push(createImageBitmap(im, sx, sy, sw, sh).then(b => { c.bm = b; }, () => {})); }
          arr[i] = c;
        }
      }
      const t0 = performance.now();
      Promise.all(jobs).then(() => {
        const okAtlas = {};
        for (const k in rec.atlases) okAtlas[k] = true;
        for (const name of Object.keys(plan)) {
          const arr = plan[name]; let ok = true; const out = new Array(arr.length);
          for (let i = 0; i < arr.length; i++) { if (!arr[i].bm) { ok = false; break; } out[i] = arr[i].bm; }
          if (ok) slot.cuts[name] = out; else { okAtlas[rec.st[name].atlas] = false; stats.cutFail++; }
        }
        stats.cuts += cache.size; stats.loadMs[rec.id + '@' + res + 'x cuts'] = Math.round(performance.now() - t0);
        // 图集不再被任何状态需要 → 释放位图内存（canvas / img 回退没有 close）
        for (const k in slot.map) {
          const im = slot.map[k];
          if (okAtlas[k] && im && typeof im.close === 'function') { slot.map[k] = null; slot.gone = slot.gone || {}; slot.gone[k] = true; try { im.close(); } catch (e) {} }
        }
      }).catch(e => { warn(rec.id + ' cuts: ' + (e && e.message || e)); });
    }
    // 选绘制源：优先当前档位分辨率，没好就用另一档（不闪白）。结果放在 cur.r / cur.cuts / cur.img
    function pickSrc(rec, s) {
      const w = rec.res;
      let sl = rec.imgs[w];
      if (srcOk(sl, s)) return (cur.r = w, cur.cuts = sl.cuts && sl.cuts[s.name] || null, cur.img = cur.cuts ? null : sl.map[s.atlas], true);
      const o = w === 2 ? 1 : 2; sl = rec.imgs[o];
      if (srcOk(sl, s)) return (cur.r = o, cur.cuts = sl.cuts && sl.cuts[s.name] || null, cur.img = cur.cuts ? null : sl.map[s.atlas], true);
      return false;
    }
    function srcOk(sl, s) { return !!(sl && sl.state === 'ok' && ((sl.cuts && sl.cuts[s.name]) || sl.map[s.atlas])); }
    const cur = { r: 1, cuts: null, img: null };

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
    function blit(ctx, s, fi, sc, r, tint) {          // 绘制源在 cur.cuts（按帧切块）或 cur.img（图集），由 pickSrc 设置
      const F = s.frames, o = fi * 8, cb = cur.cuts, img = cur.img;
      const sx = F[o], sy = F[o + 1], sw = F[o + 2], sh = F[o + 3];
      const dx = F[o + 4] * sc, dy = F[o + 5] * sc, dw = sw * sc, dh = sh * sc;
      if (!tint) { if (cb) ctx.drawImage(cb[fi], dx, dy, dw, dh); else ctx.drawImage(img, sx * r, sy * r, sw * r, sh * r, dx, dy, dw, dh); return; }
      const W = Math.ceil(sw * r), H = Math.ceil(sh * r);
      if (!tb) { tb = document.createElement('canvas'); tb.width = 256; tb.height = 256; tg = tb.getContext('2d'); }
      if (tb.width < W || tb.height < H) { tb.width = Math.max(tb.width, W); tb.height = Math.max(tb.height, H); }
      tg.setTransform(1, 0, 0, 1, 0, 0); tg.globalAlpha = 1; tg.globalCompositeOperation = 'source-over';
      tg.clearRect(0, 0, W, H);
      if (cb) tg.drawImage(cb[fi], 0, 0, W, H); else tg.drawImage(img, sx * r, sy * r, sw * r, sh * r, 0, 0, W, H);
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
      const rec = chars[charId]; if (!rec) return false;
      if (!revWrapped) wrapRev();
      const now = performance.now() / 1000;
      if (rec.status !== 'ready') { ensure(rec, now); stats.fbNotReady++; return false; }
      if ((stats.draws & 63) === 0) {                   // 档位变化时换分辨率（懒加载另一档）
        ensure(rec, now);
        if (rec.variants) for (const vn in rec.variants) { const v = rec.variants[vn]; if (v.status !== 'new') ensure(v, now); }
      }
      let state = null, t = now, key = null, facing = st.facing || 1, corpse = null;
      if (inRev) {
        if (opt.tint !== CORPSE_TINT) return false;       // 灵魂等：原版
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
            if (now - tr.hitT0 < (hs ? hs.total : 0.25)) { state = 'hit'; t = now - tr.hitT0; }
            else state = mv ? 'walk' : 'stand';
          }
          tr.state = state;
        }
      }
      let R = rec, hb = false;                           // R = 实际用的记录（基础造型或变体）；hb = 帽子已烤进图
      if (rec.variants) { const v = variantRec(rec, charId, st, key, now); if (v && v.status === 'ready' && (v.st[state] || (state === 'stand' && v.st.walk))) { R = v; hb = true; } }
      let s = R.st[state];
      if (state === 'stand' && !s) { s = R.st.walk; t = 0; }     // 没配 stand：walk 第 0 帧
      if (!s || !s.frames) { stats.fbNoState++; if (key != null && trk['s' + key]) trk['s' + key].fb = state; return false; }  // 该状态缺失 → 原版
      if (!pickSrc(R, s)) { stats.fbNotReady++; return false; }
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
    function fitDraw(g, W, H, rec, s, fi) {
      if (!pickSrc(rec, s)) return false;
      const b = s.bbox, bw = b[2] - b[0], bh = b[3] - b[1];
      const k = Math.min(W * 0.92 / bw, H * 0.92 / bh);
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
      g.translate(W / 2 - (b[0] + bw / 2) * k, H / 2 - (b[1] + bh / 2) * k);
      blit(g, s, fi, k, cur.r, null);
      g.setTransform(1, 0, 0, 1, 0, 0);
      return true;
    }
    function scanCards() {
      if (!api.on) return;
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
      endCv._t0 = performance.now() / 1000; endCv._last = -1;
      kick();
    }
    function kick() { if (!loopOn && api.on) { loopOn = true; requestAnimationFrame(tick); } }
    function sizeCv(cv) {
      const dpr = Math.min(3, window.devicePixelRatio || 1);
      const w = Math.max(1, Math.round(cv.clientWidth * dpr)), h = Math.max(1, Math.round(cv.clientHeight * dpr));
      if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; return true; }
      return false;
    }
    function tick() {
      const now = performance.now() / 1000;
      const title = document.getElementById('titleOverlay');
      const tOn = title && title.classList.contains('active');
      const eOv = document.getElementById('endOverlay');
      const eOn = endCv && eOv && eOv.classList.contains('active') && endKind;
      if (tOn) for (const c of cards) {
        let rec = chars[c.cid]; if (!rec) continue;
        if (rec.status !== 'ready') { ensure(rec, now); continue; }
        if (rec.variants) { const v = variantRec(rec, c.cid, null, null, now); if (v && v.status === 'ready' && v.st.idle) rec = v; }   // 戴四件套帽子：头像也用 hat4 套图
        if (c.rec !== rec) { c.rec = rec; c.last = -1; }
        const s = rec.st.idle; if (!s || !s.frames) { c.cv.style.display = 'none'; if (c.img) c.img.style.visibility = ''; continue; } // 没有 idle → 原头像
        if (c.cv.style.display !== 'block') { c.cv.style.display = 'block'; }
        const resized = sizeCv(c.cv);
        const fi = frameAt(s, now);
        if (fi !== c.last || resized) { if (fitDraw(c.g, c.cv.width, c.cv.height, rec, s, fi)) { c.last = fi; if (c.img) c.img.style.visibility = 'hidden'; } }
      }
      if (eOn) {
        let rec = chars[api.endChar];
        if (rec && rec.status !== 'ready') ensure(rec, now);
        if (rec && rec.status === 'ready' && rec.variants) { const v = variantRec(rec, api.endChar, null, null, now); if (v && v.status === 'ready' && v.st[endKind]) rec = v; }
        if (rec && endCv._rec !== rec) { endCv._rec = rec; endCv._last = -1; }
        const s = rec && rec.status === 'ready' && rec.st[endKind];
        if (s && s.frames) {
          if (endCv.style.display !== 'block') { endCv.style.display = 'block'; if (!eOv.classList.contains('af-end-on')) eOv.classList.add('af-end-on'); }
          sizeCv(endCv);
          const fi = frameAt(s, now - endCv._t0);
          if (fi !== endCv._last) { if (fitDraw(endCv.getContext('2d'), endCv.width, endCv.height, rec, s, fi)) endCv._last = fi; }
          api.endFrame = fi;
        } else if (endCv.style.display !== 'none') { endCv.style.display = 'none'; if (eOv.classList.contains('af-end-on')) eOv.classList.remove('af-end-on'); } // 没有该状态 → 留原版 #auEndPose
      }
      if (tOn || eOn) requestAnimationFrame(tick); else loopOn = false;
    }

    try {
      Object.defineProperty(window, '__animfw', { configurable: true, get() {
        const c = {}; for (const k of Object.keys(chars)) { const r = chars[k]; c[k] = { variants: r.variants ? Object.fromEntries(Object.entries(r.variants).map(([vn, v]) => [vn, { status: v.status, res: v.res, states: v.st ? Object.keys(v.st).filter(n => v.st[n].frames) : [] }])) : null, status: r.status, placeholder: r.placeholder, res: r.res, states: r.st ? Object.keys(r.st).filter(n => r.st[n].frames || r.st[n].rects) : [] }; }
        const t = {}; for (const k of Object.keys(trk)) t[k] = { cid: trk[k].cid, state: trk[k].state, frame: trk[k].frame, res: trk[k].res, fb: trk[k].fb || null, v: trk[k].v || '' };
        return { prof: api.prof, profData: JSON.parse(JSON.stringify(PD)), on: api.on, mode, manifest, quality: quality(performance.now() / 1000 + 2), wantRes: wantRes(performance.now() / 1000 + 2), chars: c, trk: t, stats: JSON.parse(JSON.stringify(stats)), cards: cards.length, end: { kind: api.endKind || null, char: api.endChar || null, frame: api.endFrame == null ? null : api.endFrame, shown: !!(endCv && endCv.style.display === 'block') } };
      } });
    } catch (e) {}
    if (document.readyState === 'complete') setTimeout(boot, 200); else window.addEventListener('load', () => setTimeout(boot, 200));
    return api;
  })();

