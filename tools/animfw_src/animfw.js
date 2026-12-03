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
    let mode = 'auto', manifest = 'index.json', vfxqUrl = null;
    try {
      const q = new URLSearchParams(location.search);
      const v = q.get('animfw'); if (v === '1') mode = 'force'; else if (v === '0') mode = 'off';
      const m = q.get('animfwm'); if (m && /^[A-Za-z0-9_-]+\.json$/.test(m)) manifest = m;
      const vq = q.get('vfxq'); if (vq === 'low' || vq === 'high') vfxqUrl = vq;
    } catch (e) {}
    const chars = Object.create(null);
    const stats = { draws: 0, corpse: 0, fbNotReady: 0, fbNoState: 0, tinted: 0, gearPasses: 0, cards: 0, endShown: 0, loadMs: {}, errors: [] };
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
    function boot() {
      if (mode === 'off') return;
      fetch(BASE + manifest, { cache: 'no-cache' }).then(r => r.ok ? r.json() : Promise.reject(new Error('manifest ' + r.status))).then(j => {
        const list = (j && j.chars) || {};
        let n = 0;
        for (const cid of Object.keys(list)) {
          const e = list[cid] || {};
          if (typeof e.json !== 'string' || !/^[A-Za-z0-9_\/.-]+\.json$/.test(e.json) || e.json.indexOf('..') >= 0) { warn('bad entry ' + cid); continue; }
          if (e.placeholder === true && mode !== 'force') continue;   // 占位素材默认不启用
          chars[cid] = { id: cid, url: BASE + e.json, dir: BASE + e.json.replace(/[^\/]*$/, ''), placeholder: e.placeholder === true, status: 'new', st: null, atlases: null, res: 0 };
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
            loop: s.loop != null ? !!s.loop : LOOP_DEF[name],
            gear: s.gear != null ? !!s.gear : GEAR_DEF[name],
            anchorSpec: s.anchor != null ? s.anchor : gAnchor,
            attach: s.attach || {}, attachFrames: Array.isArray(s.attachFrames) ? s.attachFrames : null,
            frames: null, n: 0, cum: null, total: 0, bbox: null
          };
        } catch (e) { warn(rec.id + '.' + name + ': ' + (e && e.message)); }
      }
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
      s.frames = F; s.att = A; s.n = n; s.cum = cum; s.total = tot; s.bbox = [x0, y0, x1, y1]; s.rects = null;
    }

    // ---------- 懒加载 ----------
    function loadImg(url) {
      return new Promise((res, rej) => {
        const im = new Image(); im.decoding = 'async';
        im.onload = () => { (im.decode ? im.decode().catch(() => {}) : Promise.resolve()).then(() => res(im)); };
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
          try { finalize(rec, name, im.naturalWidth / res, im.naturalHeight / res); }
          catch (e) { warn(rec.id + '.' + name + ': ' + e.message); delete rec.st[name]; }
        }
        slot.state = 'ok'; rec.res = res; rec.status = 'ready';
        stats.loadMs[rec.id + '@' + res + 'x'] = Math.round(performance.now() - t0);
        void any;
      }).catch(e => {
        slot.state = 'failed'; warn(rec.id + ' ' + res + 'x: ' + (e && e.message || e));
        if (res === 2) loadRes(rec, 1);
        else if (!rec.res) rec.status = 'failed';
      });
    }
    function imgFor(rec, s) {        // 优先当前档位分辨率，没好就用另一档（不闪白）
      const w = rec.res;
      let sl = rec.imgs[w];
      if (sl && sl.state === 'ok' && sl.map[s.atlas]) return (cur.r = w, sl.map[s.atlas]);
      const o = w === 2 ? 1 : 2; sl = rec.imgs[o];
      if (sl && sl.state === 'ok' && sl.map[s.atlas]) return (cur.r = o, sl.map[s.atlas]);
      return null;
    }
    const cur = { r: 1 };

    // ---------- 状态机（每个角色槽位一份，常驻对象，不每帧分配）----------
    const trk = {};
    function tracker(key, cid) {
      let t = trk[key];
      if (!t) t = trk[key] = { cid: '', hp: -1, mvT: -9, hitT0: -9, deadT0: -9, seen: -9, state: '', frame: 0, res: 0 };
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
      let tt = s.loop ? (t % s.total) : t; if (tt < 0) tt = 0;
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
    function blit(ctx, img, s, fi, sc, r, tint) {
      const F = s.frames, o = fi * 8;
      const sx = F[o], sy = F[o + 1], sw = F[o + 2], sh = F[o + 3];
      const dx = F[o + 4] * sc, dy = F[o + 5] * sc, dw = sw * sc, dh = sh * sc;
      if (!tint) { ctx.drawImage(img, sx * r, sy * r, sw * r, sh * r, dx, dy, dw, dh); return; }
      const W = Math.ceil(sw * r), H = Math.ceil(sh * r);
      if (!tb) { tb = document.createElement('canvas'); tb.width = 256; tb.height = 256; tg = tb.getContext('2d'); }
      if (tb.width < W || tb.height < H) { tb.width = Math.max(tb.width, W); tb.height = Math.max(tb.height, H); }
      tg.setTransform(1, 0, 0, 1, 0, 0); tg.globalAlpha = 1; tg.globalCompositeOperation = 'source-over';
      tg.clearRect(0, 0, W, H);
      tg.drawImage(img, sx * r, sy * r, sw * r, sh * r, 0, 0, W, H);
      tg.globalCompositeOperation = 'source-atop';
      tg.fillStyle = typeof tint === 'function' ? tint(tg) : tint;
      tg.fillRect(0, 0, W, H);
      tg.globalCompositeOperation = 'source-over';
      ctx.drawImage(tb, 0, 0, W, H, dx, dy, dw, dh);
      stats.tinted++;
    }
    // 配件：同一套骨骼只画帽子/专属件 + 道具 + 环绕武器，身体骨骼全部隐藏
    const hideCache = new WeakMap();
    let pfOrig = null;
    function hidePose(B, k, s2) {
      if (pfOrig) { try { pfOrig(B, k, s2); } catch (e) {} }
      let hl = hideCache.get(B);
      if (!hl) { hl = []; for (const n in B) if (!GEAR_RE.test(n)) hl.push(n); hideCache.set(B, hl); }
      for (let i = 0; i < hl.length; i++) { const b = B[hl[i]]; if (b) b.hidden = true; }
    }
    const pass = [{}, {}, {}];
    function gearPasses(ctx, charId, x, y, st, opt, s, fi, k, facing) {
      const A = s.att, o = fi * 6;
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
      p.tint = opt.tint || null; p.size = opt.size || HERO_PX; p.skipGear = !!(opt.skipGear || skipGear); p.skipWeapons = !!(opt.skipWeapons || skipWeapons); p.skipHalo = p.skipGear;
      ctx.save(); ctx.translate(ox, oy);
      try { PotatoGameRig.draw(ctx, charId, x, y, st, p); } catch (e) {}
      ctx.restore();
      stats.gearPasses++;
    }

    // rigDrawHero 末尾调用：返回 true = 已用序列帧画完；false = 走原版骨骼
    function draw(ctx, charId, x, y, st, opt) {
      const rec = chars[charId]; if (!rec) return false;
      if (!revWrapped) wrapRev();
      const now = performance.now() / 1000;
      if (rec.status !== 'ready') { ensure(rec, now); stats.fbNotReady++; return false; }
      if ((stats.draws & 63) === 0) ensure(rec, now);   // 档位变化时换分辨率（懒加载另一档）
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
      let s = rec.st[state];
      if (state === 'stand' && !s) { s = rec.st.walk; t = 0; }     // 没配 stand：walk 第 0 帧
      if (!s || !s.frames) { stats.fbNoState++; if (key != null && trk['s' + key]) trk['s' + key].fb = state; return false; }  // 该状态缺失 → 原版
      const img = imgFor(rec, s); if (!img) { stats.fbNotReady++; return false; }
      const fi = frameAt(s, t);
      const k = (opt.size || HERO_PX) / HERO_PX, sc = rec.def.scale * k, r = cur.r;
      if (key != null && trk['s' + key]) { const tr = trk['s' + key]; tr.frame = fi; tr.res = r; tr.fb = null; }
      ctx.save();
      if (corpse) {
        if (worldM) ctx.setTransform(worldM);
        ctx.translate(corpse.x, corpse.y);
      } else ctx.translate(x, y);
      if (!corpse && st.invuln > 0 && Math.floor(st.invuln * 18) % 2 === 0) ctx.globalAlpha *= 0.55;
      ctx.translate(rec.def.off[0] * k * facing, (FOOT_Y + rec.def.off[1]) * k);
      if (facing * rec.def.flipSrc < 0) ctx.scale(-1, 1);
      blit(ctx, img, s, fi, sc, r, corpse ? null : (opt.tint || null));
      ctx.restore();
      stats.draws++;
      if (corpse) { stats.corpse++; ctx.globalAlpha = 0; return true; } // 尸体后面的叉叉眼由 drawCorpse 的 save/restore 包着：本次调用内藏掉
      if (s.gear && window.PotatoGameRig) gearPasses(ctx, charId, x, y, st, opt, s, fi, k, facing);
      return true;
    }

    // ---------- 选角 idle / 结算 victory（小画布，帧号变了才重画）----------
    const cards = [];   // {cv, g, img(el), cid, last}
    let endCv = null, endKind = null, loopOn = false;
    function fitDraw(g, W, H, rec, s, fi) {
      const im = imgFor(rec, s); if (!im) return false;
      const b = s.bbox, bw = b[2] - b[0], bh = b[3] - b[1];
      const k = Math.min(W * 0.92 / bw, H * 0.92 / bh);
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
      g.translate(W / 2 - (b[0] + bw / 2) * k, H / 2 - (b[1] + bh / 2) * k);
      blit(g, im, s, fi, k, cur.r, null);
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
        const rec = chars[c.cid]; if (!rec) continue;
        if (rec.status !== 'ready') { ensure(rec, now); continue; }
        const s = rec.st.idle; if (!s || !s.frames) { c.cv.style.display = 'none'; if (c.img) c.img.style.visibility = ''; continue; } // 没有 idle → 原头像
        if (c.cv.style.display !== 'block') { c.cv.style.display = 'block'; }
        const resized = sizeCv(c.cv);
        const fi = frameAt(s, now);
        if (fi !== c.last || resized) { if (fitDraw(c.g, c.cv.width, c.cv.height, rec, s, fi)) { c.last = fi; if (c.img) c.img.style.visibility = 'hidden'; } }
      }
      if (eOn) {
        const rec = chars[api.endChar];
        if (rec && rec.status !== 'ready') ensure(rec, now);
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
        const c = {}; for (const k of Object.keys(chars)) { const r = chars[k]; c[k] = { status: r.status, placeholder: r.placeholder, res: r.res, states: r.st ? Object.keys(r.st).filter(n => r.st[n].frames || r.st[n].rects) : [] }; }
        const t = {}; for (const k of Object.keys(trk)) t[k] = { cid: trk[k].cid, state: trk[k].state, frame: trk[k].frame, res: trk[k].res, fb: trk[k].fb || null };
        return { on: api.on, mode, manifest, quality: quality(performance.now() / 1000 + 2), wantRes: wantRes(performance.now() / 1000 + 2), chars: c, trk: t, stats: JSON.parse(JSON.stringify(stats)), cards: cards.length, end: { kind: api.endKind || null, char: api.endChar || null, frame: api.endFrame == null ? null : api.endFrame, shown: !!(endCv && endCv.style.display === 'block') } };
      } });
    } catch (e) {}
    if (document.readyState === 'complete') setTimeout(boot, 200); else window.addEventListener('load', () => setTimeout(boot, 200));
    return api;
  })();

