  // ===== [PIXI1] M3 渐进式 PixiJS v8 WebGL 渲染层 + 统一视野镜头（D14）+ 可读性降噪（G1/G2）=====
  // 总开关：?pixi1=0 全关；分开关：?gl=1 启用 PixiJS WebGL（D23 默认关闭，?gl=0 强制 2D），
  // ?glforce=1 测试用禁用性能熔断，?cam1=0 经典 1:1 视野，?zoom=0.75 调试锁缩放，?read1=0 关可读性降噪。
  const PIXI1 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('pixi1') !== '0';
    const VIEW_KEY = 'tudou_agent_view_v1';

    // ---------- 1. CAM1：镜头统一视野 + 经典视野开关（D14） ----------
    let classic = false;
    try { classic = localStorage.getItem(VIEW_KEY) === 'classic'; } catch (e) {}
    const camParam = g('cam1');
    const camOn = on && camParam !== '0';
    let zoomLock = 0;
    const zp = g('zoom');
    if (camOn && zp != null && zp !== '') {
      const zv = parseFloat(zp);
      if (isFinite(zv) && zv >= 0.4 && zv <= 1.6) zoomLock = Math.round(zv * 1000) / 1000;
    }
    const CAM1 = {
      on: camOn,
      get classic() { return classic; },
      set classic(v) {
        classic = !!v;
        try { localStorage.setItem(VIEW_KEY, classic ? 'classic' : 'unified'); } catch (e) {}
        CAM1.syncBtn();
      },
      zoom() {
        if (!CAM1.on || classic) return 1;
        if (zoomLock > 0) return zoomLock;
        const sw = Math.min(viewW || window.innerWidth || 800, viewH || window.innerHeight || 600);
        const z = Math.max(0.58, Math.min(1.15, sw / 760));
        return Math.round(z * 1000) / 1000;
      },
      syncBtn() {
        const b = document.getElementById('pauseViewBtn');
        if (b) b.textContent = classic ? '视野：经典 1:1' : '视野：统一（推荐）';
      },
      toggle() {
        CAM1.classic = !classic;
        try { resizeCanvas(); } catch (e) {}
        try { showToast(classic ? '已切换为经典 1:1 视野' : '已切换为统一自适应视野'); } catch (e) {}
        return classic;
      },
      initBtn() {
        const b = document.getElementById('pauseViewBtn');
        if (!b || b._cam1Bound) return;
        b._cam1Bound = 1;
        CAM1.syncBtn();
        b.addEventListener('click', () => { CAM1.toggle(); });
      }
    };

    // ---------- 2. READ1：满屏可读性（G1 主角定位环/重叠剪影 + G2 血条与光环降噪） ----------
    const readOn = on && g('read1') !== '0';
    const eliteShowSet = new Set();
    const READ1 = {
      on: readOn,
      MAX_ELITE_BARS: 4,
      NORMAL_BAR_SEC: 2.0,
      MAX_HEALER_RINGS: 6,
      st: { eliteBarsShown: 0, normalBarsShown: 0, healerRings: 0, silDraws: 0, glTopPass: 0, ringDraws: 0 },
      markHurt(en, t) {
        if (en) en._hurtAt = t;
      },
      prepFrame(enemies, player, t) {
        eliteShowSet.clear();
        READ1.st.eliteBarsShown = 0;
        READ1.st.normalBarsShown = 0;
        READ1.st.healerRings = 0;
        if (!READ1.on || !enemies || !enemies.length) return;
        const px = player ? player.x : 0, py = player ? player.y : 0;
        const cands = [];
        for (let i = 0; i < enemies.length; i++) {
          const en = enemies[i];
          if (en && en.elite && !en.boss && en.hp < en.maxHp) {
            const dx = en.x - px, dy = en.y - py;
            cands.push({ en, d2: dx * dx + dy * dy });
          }
        }
        if (cands.length > READ1.MAX_ELITE_BARS) cands.sort((a, b) => a.d2 - b.d2);
        const lim = Math.min(cands.length, READ1.MAX_ELITE_BARS);
        for (let i = 0; i < lim; i++) eliteShowSet.add(cands[i].en);
      },
      showHpBar(en, t) {
        if (!en || en.boss) return false;
        if (!READ1.on) return (en.hp < en.maxHp || en.elite);
        if (en.elite) {
          if (en.hp < en.maxHp && eliteShowSet.has(en)) { READ1.st.eliteBarsShown++; return true; }
          return false;
        }
        if (en.hp < en.maxHp && (t - (en._hurtAt != null ? en._hurtAt : -99)) <= READ1.NORMAL_BAR_SEC) {
          READ1.st.normalBarsShown++;
          return true;
        }
        return false;
      },
      hpBarWidth(en) {
        return (READ1.on && en && en.elite) ? (en.radius * 1.65) : ((en && en.radius || 16) * 2.1);
      },
      slowRingStyle() {
        return READ1.on
          ? { stroke: 'rgba(56,189,248,0.62)', fill: 'rgba(56,189,248,0.11)', lw: 1.5 }
          : { stroke: '#38bdf8', fill: 'rgba(56,189,248,0.22)', lw: 2.5 };
      },
      allowHealerRing() {
        if (!READ1.on) return true;
        READ1.st.healerRings++;
        return READ1.st.healerRings <= READ1.MAX_HEALER_RINGS;
      },
      drawHeroRing(c, x, y, color, dashReady, t) {
        if (!READ1.on) return;
        READ1.st.ringDraws++;
        const pulse = dashReady ? (0.52 + Math.sin(t * 6.5) * 0.16) : 0.32;
        c.save();
        c.translate(x, y);
        c.strokeStyle = color || '#38bdf8';
        c.globalAlpha = pulse;
        c.lineWidth = dashReady ? 2.4 : 1.7;
        c.beginPath();
        c.ellipse(0, 22, dashReady ? 24 : 21, dashReady ? 9.2 : 8, 0, 0, Math.PI * 2);
        c.stroke();
        c.restore();
      },
      drawOverlapSilhouette(c, gObj, netObj, t, glOn) {
        if (!READ1.on || !gObj) return;
        if (glOn) { READ1.st.glTopPass++; return; }
        const ens = (netObj && netObj.mode === 'client')
          ? ((netObj.remoteSnap && netObj.remoteSnap.e) || [])
          : (gObj.enemies || []);
        if (ens.length < 2) return;
        const p = gObj.player;
        if (!p) return;
        let overlap = 0;
        if (netObj && netObj.mode === 'client') {
          const pl = (netObj.remoteSnap && netObj.remoteSnap.p || []).find(u => u[0] === netObj.mySlot);
          if (!pl || pl[11]) return;
          const ip = netObj.interpPlayers && netObj.interpPlayers[pl[0]];
          const px = ip ? ip.rx : pl[2], py = ip ? ip.ry : pl[3];
          for (let i = 0; i < ens.length; i++) {
            const e = ens[i], ie = netObj.interpEnemies && netObj.interpEnemies[e[0]];
            const ex = ie ? ie.rx : e[2], ey = ie ? ie.ry : e[3], er = (e[4] || 18) + 28;
            if ((ex - px) * (ex - px) + (ey - py) * (ey - py) <= er * er) { if (++overlap >= 2) break; }
          }
          if (overlap >= 2) {
            READ1.st.silDraws++;
            c.save(); c.translate(px, py);
            c.globalAlpha = 0.45;
            c.strokeStyle = '#ffffff'; c.lineWidth = 3.2;
            c.beginPath(); c.ellipse(0, -2, 22, 26, 0, 0, Math.PI * 2); c.stroke();
            c.fillStyle = (COOP_COLORS && COOP_COLORS[pl[0]]) || '#38bdf8';
            c.globalAlpha = 0.22;
            c.fill();
            c.restore();
          }
          return;
        }
        const px = p.x, py = p.y;
        for (let i = 0; i < ens.length; i++) {
          const e = ens[i];
          if (!e || e.dead) continue;
          const er = (e.radius || 18) + 28;
          if ((e.x - px) * (e.x - px) + (e.y - py) * (e.y - py) <= er * er) { if (++overlap >= 2) break; }
        }
        if (overlap >= 2) {
          READ1.st.silDraws++;
          const col = (gObj.char && gObj.char.color) || '#38bdf8';
          c.save(); c.translate(px, py);
          c.globalAlpha = 0.45;
          c.strokeStyle = '#ffffff'; c.lineWidth = 3;
          c.beginPath(); c.ellipse(0, -2, 21, 25, 0, 0, Math.PI * 2); c.stroke();
          c.strokeStyle = col; c.lineWidth = 2; c.globalAlpha = 0.72;
          c.beginPath(); c.ellipse(0, -2, 24, 28, 0, 0, Math.PI * 2); c.stroke();
          c.restore();
        }
      }
    };

    // ---------- 3. GLS：PixiJS v8 渐进式双层 WebGL 渲染后端（D23 默认关闭） ----------
    const wantGl = on && g('gl') === '1';
    const glForce = g('glforce') === '1';
    const PIXI_URL = 'vendor/pixi-8.23.0.min.js';
    const ATLAS_JSON = 'atlas/m3_world.json';
    const MAX_POOL = 960;
    const HAND_SIZE_MAP = { chaser: 50, charger: 62, spitter: 56, bomber: 54, splitter: 66, bruiser: 84, boss: 126, boss_mid: 134, boss_final: 152, swarmer: 44, sniper: 56, healer: 56, shielder: 62, ghost: 56, inferno: 74 };

    let glCanvas = null, app = null, worldRoot = null, arenaSprite = null, batchLayer = null, fxAddLayer = null;
    let atlasTextures = null, arenaBaseTex = null, arenaSrcRef = null, arenaDecTag = -1;
    let pool = [], poolUsed = 0, addPool = [], addUsed = 0;
    let glReady = false, glBooting = false, glFellBack = false, glErrCnt = 0;
    let curDrawCalls = 0, slowMsSum = 0, slowMsCnt = 0, slowStreak = 0;
    const dynTexCache = Object.create(null);

    const st = {
      wantGl,
      glReady: false,
      fellBack: false,
      fallbackReason: '',
      pixiVersion: '',
      atlasLoaded: false,
      atlasFrames: 0,
      drawCalls: 0,
      maxDrawCalls: 0,
      poolSize: 0,
      poolPeak: 0,
      spritesLast: 0,
      framesGl: 0,
      arenaUploads: 0,
      ctxLost: 0,
      errors: []
    };

    // M4 扩展钩子（允许后续 M4 注入怪物序列帧与 GL 后处理/光晕）
    const ext = { enemyTex: null, postSync: null, preRender: null };

    function hexInt(css, def) {
      if (typeof css === 'number') return css;
      if (typeof css === 'string' && css[0] === '#' && css.length === 7) {
        const v = parseInt(css.slice(1), 16);
        if (!isNaN(v)) return v;
      }
      return def != null ? def : 0xffffff;
    }

    function applyCanvasMode(isGl) {
      const gc = document.getElementById('gameCanvas');
      if (gc) {
        if (isGl) {
          gc.style.position = 'relative';
          gc.style.zIndex = '1';
          gc.style.background = 'transparent';
        } else {
          gc.style.background = '#171a24';
        }
      }
      if (glCanvas) glCanvas.style.display = isGl ? 'block' : 'none';
    }

    function fallback(reason, toastIt) {
      if (glFellBack) return;
      glReady = false;
      glFellBack = true;
      st.glReady = false;
      st.fellBack = true;
      st.fallbackReason = String(reason || 'unknown');
      applyCanvasMode(false);
      if (toastIt) {
        try { showToast('图形加速已切换为兼容模式'); } catch (e) {}
      }
    }

    function loadScript(src, timeoutMs) {
      return new Promise((resolve, reject) => {
        if (window.PIXI && window.PIXI.Application) return resolve();
        const s = document.createElement('script');
        let done = false;
        const timer = setTimeout(() => { if (!done) { done = true; reject(new Error('load_timeout')); } }, timeoutMs || 25000);
        s.src = src;
        s.async = true;
        try { s.fetchPriority = 'high'; } catch (e) {}
        s.onload = () => { if (!done) { done = true; clearTimeout(timer); resolve(); } };
        s.onerror = () => { if (!done) { done = true; clearTimeout(timer); reject(new Error('load_error')); } };
        document.head.appendChild(s);
      });
    }

    function loadImage(url) {
      return new Promise((resolve, reject) => {
        const im = new Image();
        im.onload = () => resolve(im);
        im.onerror = () => reject(new Error('img_err:' + url));
        im.src = url;
      });
    }

    async function loadAtlas() {
      const resp = await fetch(ATLAS_JSON, { cache: 'default' });
      if (!resp.ok) throw new Error('atlas_json_' + resp.status);
      const data = await resp.json();
      const dir = ATLAS_JSON.replace(/[^/]*$/, '');
      let img;
      try {
        img = await loadImage(dir + (data.meta && data.meta.image || 'm3_world_0.webp'));
      } catch (e) {
        img = await loadImage(dir + (data.meta && data.meta.fallbackImage || 'm3_world_0.png'));
      }
      const baseTex = window.PIXI.Texture.from(img);
      const sheet = new window.PIXI.Spritesheet(baseTex, data);
      await sheet.parse();
      atlasTextures = sheet.textures;
      st.atlasLoaded = true;
      st.atlasFrames = Object.keys(atlasTextures).length;
    }

    function instrumentGl(gl) {
      if (!gl || gl._p1Wrapped) return;
      gl._p1Wrapped = 1;
      for (const fn of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']) {
        if (typeof gl[fn] === 'function') {
          const orig = gl[fn].bind(gl);
          gl[fn] = function () { curDrawCalls++; return orig.apply(gl, arguments); };
        }
      }
    }

    async function bootGl() {
      if (!wantGl || glBooting || glReady || glFellBack) return;
      glBooting = true;
      try {
        await loadScript(PIXI_URL, 25000);
        if (!window.PIXI || !window.PIXI.Application) throw new Error('no_pixi');
        st.pixiVersion = window.PIXI.VERSION || '8';
        if (!document.getElementById('gameCanvas') && document.readyState === 'loading') {
          await new Promise(r => document.addEventListener('DOMContentLoaded', r, { once: true }));
        }
        const host = document.getElementById('app');
        const gc = document.getElementById('gameCanvas');
        if (!host || !gc) throw new Error('no_canvas_host');
        glCanvas = document.createElement('canvas');
        glCanvas.id = 'glCanvas';
        glCanvas.setAttribute('aria-hidden', 'true');
        glCanvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0;background:#0c0a0f;display:none;';
        host.insertBefore(glCanvas, gc);
        glCanvas.addEventListener('webglcontextlost', (e) => {
          try { e.preventDefault(); } catch (err) {}
          st.ctxLost++;
          fallback('webglcontextlost', true);
        }, false);

        const vw = viewW || window.innerWidth || 800;
        const vh = viewH || window.innerHeight || 600;
        const res = dpr || 1;
        app = new window.PIXI.Application();
        await app.init({
          canvas: glCanvas,
          width: vw,
          height: vh,
          resolution: res,
          autoDensity: false,
          preference: 'webgl',
          antialias: false,
          powerPreference: 'high-performance',
          backgroundColor: 0x0c0a0f,
          autoStart: false,
          preserveDrawingBuffer: false
        });
        if (!app.renderer || !app.renderer.gl) throw new Error('no_webgl_ctx');
        instrumentGl(app.renderer.gl);

        worldRoot = new window.PIXI.Container();
        arenaSprite = new window.PIXI.Sprite(window.PIXI.Texture.EMPTY);
        arenaSprite.anchor.set(0.5, 0.5);
        batchLayer = new window.PIXI.Container();
        fxAddLayer = new window.PIXI.Container();
        worldRoot.addChild(arenaSprite);
        worldRoot.addChild(batchLayer);
        worldRoot.addChild(fxAddLayer);
        app.stage.addChild(worldRoot);

        // 先异步加载主图集，尽量快就绪后再切换显示（避免首帧闪烁）
        try { await loadAtlas(); } catch (ae) { st.errors.push('atlas:' + (ae && ae.message || ae)); }

        if (!glFellBack) {
          glReady = true;
          st.glReady = true;
          applyCanvasMode(true);
          try { resizeCanvas(); } catch (e) {}
        }
      } catch (err) {
        st.errors.push(String(err && err.message || err));
        fallback(err && err.message || 'init_fail', false);
      } finally {
        glBooting = false;
      }
    }

    function getTex(key, imgs) {
      if (atlasTextures && atlasTextures[key]) return atlasTextures[key];
      if (dynTexCache[key]) return dynTexCache[key];
      const im = imgs && imgs[key];
      if (im && im.complete && im.naturalWidth > 0 && window.PIXI) {
        const tx = window.PIXI.Texture.from(im);
        dynTexCache[key] = tx;
        return tx;
      }
      return null;
    }

    function allocSprite(isAdd) {
      const arr = isAdd ? addPool : pool;
      const idx = isAdd ? addUsed : poolUsed;
      const cap = isAdd ? 256 : MAX_POOL;
      if (idx >= cap) return null;
      let sp = arr[idx];
      if (!sp) {
        sp = new window.PIXI.Sprite(window.PIXI.Texture.EMPTY);
        sp.anchor.set(0.5, 0.5);
        if (isAdd) sp.blendMode = 'add';
        arr[idx] = sp;
        (isAdd ? fxAddLayer : batchLayer).addChild(sp);
      }
      if (isAdd) addUsed++; else poolUsed++;
      sp.visible = true;
      sp.alpha = 1;
      sp.tint = 0xffffff;
      sp.rotation = 0;
      sp.scale.set(1, 1);
      return sp;
    }

    function putSprite(tex, x, y, w, h, rot, alpha, tint, flipX, isAdd) {
      if (!tex) return null;
      const sp = allocSprite(isAdd);
      if (!sp) return null;
      sp.texture = tex;
      if (tex.defaultAnchor) sp.anchor.set(tex.defaultAnchor.x, tex.defaultAnchor.y);
      else sp.anchor.set(0.5, 0.5);
      sp.x = x;
      sp.y = y;
      const fw = tex.width || 1, fh = tex.height || 1;
      const sx = (w != null ? w / fw : 1) * (flipX ? -1 : 1);
      const sy = h != null ? h / fh : Math.abs(sx);
      sp.scale.set(sx, sy);
      sp.rotation = rot || 0;
      sp.alpha = alpha != null ? alpha : 1;
      sp.tint = tint != null ? tint : 0xffffff;
      return sp;
    }

    function syncArena(arenaTex, imgs, hitfxObj, perf1Obj, halfArena) {
      let src = arenaTex;
      try {
        if (hitfxObj && hitfxObj.getArenaTex) src = hitfxObj.getArenaTex(arenaTex) || arenaTex;
      } catch (e) {}
      try {
        if (perf1Obj && perf1Obj.getBakedArena) src = perf1Obj.getBakedArena(src, arenaTex, imgs) || src;
      } catch (e) {}
      if (!src) return;
      const decTag = src._p1Dec ? 1 : 0;
      if (src !== arenaSrcRef || decTag !== arenaDecTag) {
        if (arenaBaseTex) {
          try { arenaBaseTex.destroy(true); } catch (e) {}
        }
        arenaBaseTex = window.PIXI.Texture.from(src);
        arenaSprite.texture = arenaBaseTex;
        arenaSprite.width = halfArena * 2;
        arenaSprite.height = halfArena * 2;
        arenaSprite.x = 0;
        arenaSprite.y = 0;
        arenaSrcRef = src;
        arenaDecTag = decTag;
        st.arenaUploads++;
      }
    }

    function renderFrame(gObj, netObj, cam, sx, sy, z, t, arenaTex, imgs, baObj, hitfxObj, perf1Obj) {
      if (!glReady || glFellBack || !app) return false;
      try {
        poolUsed = 0;
        addUsed = 0;

        // 同步相机与缩放（与 Canvas2D 世界变换逐像素一致）
        worldRoot.position.set(viewW / 2, viewH / 2);
        worldRoot.scale.set(z, z);
        worldRoot.pivot.set(cam.x - sx, cam.y - sy);

        // 1. 烘焙地表纹理（仅在切换场景或贴花烘焙完成时上传）
        syncArena(arenaTex, imgs, hitfxObj, perf1Obj, HALF_ARENA);

        const texShadow = getTex('fx_shadow', imgs);
        const texDot = getTex('fx_dot', imgs);
        const texDotOl = getTex('fx_dot_ol', imgs);
        const texPlus = getTex('fx_plus', imgs);
        const texGlow = getTex('fx_glow', imgs);
        const texRing = getTex('fx_ring', imgs);
        const texEbFb = getTex('fx_ebullet', imgs);

        // 2. 树（主/客统一）
        const trees = (netObj && netObj.mode === 'client')
          ? ((netObj.remoteSnap && netObj.remoteSnap.tr) || []).map(a => ({ x: a[0], y: a[1], hitFlash: 0, cb1Grow: a[2] ? 1 : 0, raSt: a[3] != null ? a[3] : 0 }))
          : (gObj.trees || []);
        for (let i = 0; i < trees.length; i++) {
          const tr = trees[i];
          if (!perf1Obj.vis(tr.x, tr.y, 70)) continue;
          let al = 1;
          try { al = sdTreeAlpha(tr.x, tr.y); } catch (e) {}
          if (tr.cb1Grow > 0) al *= 0.8;
          const tk = (typeof raTreeKey === 'function') ? raTreeKey(tr) : 'alien_tree';
          const ts = (typeof raTreeSize === 'function') ? raTreeSize(tr) : 74;
          putSprite(texShadow, tr.x, tr.y + 22, 44, 16, 0, 0.85 * al, 0xffffff, false);
          const tt = getTex(tr.hitFlash > 0 ? (tk + '__w') : tk, imgs) || getTex('alien_tree', imgs);
          putSprite(tt, tr.x, tr.y, ts, ts, 0, al, 0xffffff, false);
        }

        // 3. 击杀污渍与爆炸焦黑坑
        const splats = gObj.splats || [];
        for (let i = 0; i < splats.length; i++) {
          const sp = splats[i];
          if (!perf1Obj.vis(sp.x, sp.y, (sp.r || 16) * 1.6 + 12)) continue;
          const fade = Math.max(0, Math.min(1, sp.life / Math.min(sp.maxLife || 1, 4)));
          if (sp.isScorch) {
            const cr = getTex('exp_crater', imgs);
            if (cr) putSprite(cr, sp.x, sp.y, sp.r * 2.55, sp.r * 2.55, sp.rot, fade * 0.88, 0xffffff, false);
          } else {
            putSprite(texDot, sp.x, sp.y, sp.r * 2, sp.r * 1.36, sp.rot, Math.max(0, Math.min(1, sp.life / (sp.maxLife || 1))) * 0.25, hexInt(sp.color, 0x334155), false);
          }
        }

        // 4. 刷怪预警红叉
        const spawns = gObj.spawns || [];
        const texSpawnX = getTex('ui_spawn_x', imgs);
        for (let i = 0; i < spawns.length; i++) {
          const s = spawns[i];
          if (s.kind && (s.kind === 'boss' || s.kind === 'boss_mid' || s.kind === 'boss_final')) continue;
          if (!perf1Obj.vis(s.x, s.y, 50)) continue;
          const pulse = 1 - s.timer / (s.maxTimer || 1);
          const sc = (0.72 + Math.sin(pulse * Math.PI) * 0.46) * 38;
          putSprite(texSpawnX, s.x, s.y, sc, sc, 0, 0.55 + pulse * 0.45, 0xffffff, false);
        }

        // 5. 掉落物（材料与回血果在 GL；稀有宝箱留顶层 2D 以保光柱与文字）
        const isClient = netObj && netObj.mode === 'client' && netObj.remoteSnap;
        const texMat = getTex('drop_mat_hand', imgs);
        const texFruit = getTex('drop_fruit_hand', imgs);
        if (isClient) {
          const drs = netObj.remoteSnap.d || [];
          for (let i = 0; i < drs.length; i++) {
            const dr = drs[i];
            if (dr[0] === 2) continue;
            if (!perf1Obj.vis(dr[1], dr[2], 32)) continue;
            const hop = Math.abs(Math.sin(t * 4.5 + dr[1] * 0.08)) * 3.5;
            putSprite(texShadow, dr[1], dr[2] + 8, 14, 6, 0, 0.78, 0xffffff, false);
            putSprite(dr[0] === 1 ? texFruit : texMat, dr[1], dr[2] - hop, 26, 26, 0, 1, 0xffffff, false);
          }
        } else {
          const drops = gObj.drops || [];
          for (let i = 0; i < drops.length; i++) {
            const d = drops[i];
            if (d.kind === 'crate') continue;
            if (!perf1Obj.vis(d.x, d.y, 32)) continue;
            const hop = Math.abs(Math.sin(t * 4.5 + d.x * 0.08)) * 3.5;
            putSprite(texShadow, d.x, d.y + 8, 14, 6, 0, 0.78, 0xffffff, false);
            const sz = d.kind === 'mat' ? ((d.val || 1) >= 5 ? 30 : 26) : 28;
            putSprite(d.kind === 'mat' ? texMat : texFruit, d.x, d.y - hop, sz, sz, 0, 1, 0xffffff, false);
          }
        }

        // 6. 非 Boss 敌人主体 + 影子（全部在单图集批处理内；Boss 与 BOSSANIM 精英留顶层 2D）
        if (isClient) {
          const ens = netObj.remoteSnap.e || [];
          const ipMap = netObj.interpEnemies || {};
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i], kind = en[1];
            if (isTopEnemyKind(kind)) continue;
            const ie = ipMap[en[0]];
            const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3], er = en[4] || 18;
            if (!perf1Obj.vis(ex, ey, er * 3 + 48)) continue;
            const wf = (ie && ie._wf > 0);
            if (wf) ie._wf--;
            const sz = er * 2.8;
            const phase = t * 9.5 + ex * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            putSprite(texShadow, ex, ey + er * 0.86, er * 1.76, er * 0.68, 0, 0.85, 0xffffff, false);
            const tKey = wf ? ('en_' + kind + '__w') : ('en_' + kind);
            const tx = getTex(tKey, imgs) || getTex('en_' + kind, imgs);
            putSprite(tx, ex, ey - hop, sz, sz, Math.sin(phase) * 0.08, 1, 0xffffff, false);
          }
        } else {
          const ens = gObj.enemies || [];
          const px = gObj.player ? gObj.player.x : 0;
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i];
            if (!en || isTopEnemy(en)) continue;
            if (!perf1Obj.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue;
            const phase = t * (en.kind === 'spitter' ? 12 : 9.5) + en.x * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            const hitSq = (en.hitFlash > 0 ? 0.14 : 0);
            let sqX = 1 + Math.cos(phase * 2) * 0.08 + hitSq;
            let sqY = 1 - Math.cos(phase * 2) * 0.08 - hitSq * 0.7;
            let spY = 0;
            if (en.spawnAnim > 0) {
              const p = 1 - en.spawnAnim / 0.26;
              if (p < 0.55) { const k = p / 0.55; sqX *= 0.32 + k * 0.86; sqY *= 1.55 - k * 0.7; spY = -Math.sin(k * Math.PI) * 14; }
              else { const k = (p - 0.55) / 0.45; sqX *= 1.18 - k * 0.18; sqY *= 0.85 + k * 0.15; }
            }
            const sz = HAND_SIZE_MAP[en.kind] || 54;
            const faceLeft = px < en.x;
            const flashWhite = (en._wf > 0) || (en.hitFlash > 0 && !(typeof FEEL1 !== 'undefined' && FEEL1.on));
            if (en._wf > 0) en._wf--;
            const fuseFlash = en.kind === 'bomber' && en.aiState === 'fuse' && Math.floor(t * 20) % 2 === 0;
            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);
            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;
            if (!tx) tx = getTex(flashWhite ? ('en_' + en.kind + '__w') : ('en_' + en.kind), imgs) || getTex('en_' + en.kind, imgs);
            const tint = fuseFlash ? 0xffe678 : 0xffffff;
            putSprite(tx, en.x, en.y - hop + spY, sz * sqX, sz * sqY, Math.sin(phase) * 0.09, 1, tint, faceLeft);
          }
        }

        // 7. 玩家子弹与敌方子弹（含 bulletart2 图集帧）
        const baD = (baObj && baObj.D) ? baObj.D : null;
        if (isClient) {
          const bs = netObj.remoteSnap.b || [];
          for (let i = 0; i < bs.length; i++) {
            const b = bs[i];
            if (!perf1Obj.vis(b[0], b[1], 48)) continue;
            const bt = b[4] || 1, br = b[3] || 4;
            if (bt >= 2 && texGlow) putSprite(texGlow, b[0], b[1], br * (bt >= 3 ? 6.4 : 4.4), br * (bt >= 3 ? 6.4 : 4.4), 0, bt >= 3 ? 0.45 : 0.28, hexInt(b[2], 0xfde047), false);
            const texB = getTex(bt >= 3 ? 'bullet_heavy' : 'bullet_pellet', imgs) || texDotOl;
            putSprite(texB, b[0], b[1], Math.max(12, br * 3.4), Math.max(12, br * 3.4), b[6] || 0, 1, 0xffffff, false);
          }
          const ebs = netObj.remoteSnap.eb || [];
          for (let i = 0; i < ebs.length; i++) {
            const eb = ebs[i];
            if (!perf1Obj.vis(eb[0], eb[1], 40)) continue;
            const sz = Math.max(14, (eb[2] || 6) * 2.6);
            putSprite(texEbFb, eb[0], eb[1], sz, sz, 0, 1, 0xffffff, false);
          }
        } else {
          const bs = gObj.bullets || [];
          for (let i = 0; i < bs.length; i++) {
            const b = bs[i];
            if (!b.isLaser && !perf1Obj.vis(b.x, b.y, 56)) continue;
            const ang = Math.atan2(b.vy, b.vx);
            const tier = b.tier || 1;
            let baKey = null;
            try {
              if (baObj && baObj.on) {
                baKey = b.isLaser ? baObj.pKey('laser', tier, t) : baObj.pKey(baObj.hostWid(b), tier, t);
              }
            } catch (e) {}
            if (tier >= 2 && texGlow) {
              const gSz = Math.max(20, b.radius * (tier >= 3 ? 6.2 : 4.2));
              putSprite(texGlow, b.x, b.y, gSz, gSz, 0, tier >= 3 ? 0.45 : 0.28, hexInt(b.color, 0xfde047), false);
            }
            const baTex = baKey ? getTex('ba_' + baKey, imgs) : null;
            if (baTex && baD && baD[baKey]) {
              const dm = baD[baKey];
              putSprite(baTex, b.x, b.y, dm[0], dm[1], ang, 1, 0xffffff, false);
            } else {
              const fbKey = b.isLaser ? 'bullet_energy' : (tier >= 3 ? 'bullet_heavy' : 'bullet_pellet');
              const bw = Math.max(10, b.radius * (tier >= 3 ? 3.8 : 3.4));
              putSprite(getTex(fbKey, imgs) || texDotOl, b.x, b.y, bw, bw, ang, 1, 0xffffff, false);
            }
          }
          const ebs = gObj.enemyBullets || [];
          for (let i = 0; i < ebs.length; i++) {
            const eb = ebs[i];
            if (!perf1Obj.vis(eb.x, eb.y, 40)) continue;
            const ang = Math.atan2(eb.vy || 0, eb.vx || 1);
            let ek = null;
            if (eb.fromKind === 'sniper') ek = 'ebullet_sniper';
            else if (eb.fromKind === 'inferno') ek = 'ebullet_inferno';
            else if (eb.fromKind === 'boss_final') ek = 'ebullet_boss_final';
            else if (eb.fromKind === 'boss' || eb.fromKind === 'boss_mid') ek = 'ebullet_boss';
            else if (eb.fromKind === 'spitter') ek = 'ebullet_spitter';
            const eTex = ek ? getTex('ba_' + ek, imgs) : null;
            if (eTex && baD && baD[ek]) {
              const dm = baD[ek];
              putSprite(eTex, eb.x, eb.y, dm[0], dm[1], ek === 'ebullet_sniper' ? ang : 0, 1, 0xffffff, false);
            } else {
              const sz = Math.max(14, (eb.radius || 6) * 2.6);
              putSprite(texEbFb, eb.x, eb.y, sz, sz, 0, 1, 0xffffff, false);
            }
          }
        }

        // 8. 碎屑、弹壳、死亡弹爆、圆环、爆炸、粒子
        const debris = gObj.debris || [];
        for (let i = 0; i < debris.length; i++) {
          const db = debris[i];
          if (!perf1Obj.vis(db.x, db.y, 32)) continue;
          putSprite(texDotOl, db.x, db.y - (db.z || 0), db.r * 2.2, db.r * 2.2, 0, Math.max(0, Math.min(1, db.life / 0.5)), hexInt(db.color, 0xffffff), false);
        }
        const pops = gObj.popAnims || [];
        for (let i = 0; i < pops.length; i++) {
          const pa = pops[i];
          const prog = 1 - pa.life / (pa.maxLife || 1);
          const sc = (1 + prog * 0.52) * pa.r * 2.5;
          const tx = getTex('en_' + pa.kind + '__w', imgs) || getTex('en_' + pa.kind, imgs);
          putSprite(tx, pa.x, pa.y, sc, sc, 0, (1 - prog) * 0.85, 0xffffff, false);
        }
        const shells = gObj.shells || [];
        const texShell = getTex('ba_shell_pistol', imgs) || getTex('bullet_shell', imgs);
        for (let i = 0; i < shells.length; i++) {
          const sh = shells[i];
          if (!perf1Obj.vis(sh.x, sh.y, 32)) continue;
          putSprite(texShell, sh.x, sh.y - (sh.z || 0), 14, 10, sh.rot, Math.max(0, Math.min(1, sh.life / 0.5)), 0xffffff, false);
        }
        const rings = gObj.rings || [];
        for (let i = 0; i < rings.length; i++) {
          const rg = rings[i];
          if (rg.smoke) continue;
          const prog = 1 - rg.life / (rg.maxLife || 1);
          const curR = rg.r + (rg.maxR - rg.r) * prog;
          putSprite(texRing, rg.x, rg.y, curR * 2, curR * 2, 0, (1 - prog) * 0.75, hexInt(rg.color, 0xfbbf24), false);
        }
        const exps = gObj.explosions || [];
        for (let i = 0; i < exps.length; i++) {
          const ex = exps[i];
          const p = Math.max(0, Math.min(1, 1 - ex.life / (ex.maxLife || 1)));
          const fi = Math.min(11, Math.floor(p * 12));
          const sp = fi <= 2 ? (0.95 + fi * 0.08) : (1.14 + p * 0.18);
          const al = p > 0.86 ? Math.max(0, Math.min(1, 1 - (p - 0.86) / 0.14)) : 1;
          const sz = ex.r * 2.25 * sp;
          putSprite(getTex('exp_f' + fi, imgs), ex.x, ex.y, sz, sz, ex.rot || 0, al, 0xffffff, false);
        }
        const parts = gObj.particles || [];
        for (let i = 0; i < parts.length; i++) {
          const pt = parts[i];
          if (!perf1Obj.vis(pt.x, pt.y, 32)) continue;
          const al = Math.max(0, Math.min(1, pt.life / (pt.maxLife || 1))) * (pt.isDust ? 0.65 : 1);
          const tx = pt.shape === 'plus' ? texPlus : texDotOl;
          putSprite(tx, pt.x, pt.y, pt.r * 2.2, pt.r * 2.2, 0, al, hexInt(pt.color, 0xffffff), false);
        }

        // M4 发光/后处理同步钩子
        if (ext.postSync) ext.postSync(putSprite, texGlow, texRing, gObj, netObj, t, z);

        // 隐藏池尾部未用精灵（对象池零分配、总量严格有界）
        for (let i = poolUsed; i < pool.length; i++) pool[i].visible = false;
        for (let i = addUsed; i < addPool.length; i++) addPool[i].visible = false;

        st.poolSize = pool.length + addPool.length;
        if (st.poolSize > st.poolPeak) st.poolPeak = st.poolSize;
        st.spritesLast = poolUsed + addUsed;

        if (ext.preRender) ext.preRender(app, worldRoot, gObj, t);

        curDrawCalls = 0;
        app.renderer.render(app.stage);
        st.drawCalls = curDrawCalls;
        if (curDrawCalls > st.maxDrawCalls) st.maxDrawCalls = curDrawCalls;
        st.framesGl++;
        glErrCnt = 0;
        return true;
      } catch (err) {
        glErrCnt++;
        if (st.errors.length < 20) st.errors.push(String(err && err.message || err));
        if (glErrCnt >= 3) fallback('render_errors', true);
        return false;
      }
    }

    function onFrameMs(rawMs, stName) {
      if (!glReady || glFellBack || glForce || stName !== 'playing') return;
      if (!(rawMs > 0 && rawMs < 250)) return;
      slowMsSum += rawMs; slowMsCnt++;
      if (slowMsSum >= 1000) {
        const avg = slowMsSum / slowMsCnt;
        slowMsSum = 0; slowMsCnt = 0;
        if (avg > 45) {
          slowStreak++;
          if (slowStreak >= 5) fallback('perf_breaker_' + Math.round(avg) + 'ms', true);
        } else {
          slowStreak = 0;
        }
      }
    }

    function resize(vw, vh, res) {
      if (!app || !app.renderer || glFellBack) return;
      try { app.renderer.resize(vw, vh, res); } catch (e) {}
    }

    if (wantGl) {
      if (document.head) setTimeout(bootGl, 0);
      else document.addEventListener('DOMContentLoaded', bootGl, { once: true });
    }

    function isTopEnemyKind(kind) {
      if (kind === 'boss' || kind === 'boss_mid' || kind === 'boss_final') return true;
      try { if (typeof BOSSANIM !== 'undefined' && BOSSANIM.on && BOSSANIM.ready && BOSSANIM.CFG && BOSSANIM.CFG[kind]) return true; } catch (e) {}
      return false;
    }
    function isTopEnemy(en) {
      return !!(en && (en.boss || isTopEnemyKind(en.kind)));
    }

    const api = {
      VER: 'px1-20261204',
      on,
      CAM1,
      READ1,
      ext,
      st,
      glActive() { return glReady && !glFellBack; },
      glState() { return !wantGl ? 0 : (glReady && !glFellBack ? 1 : 2); },
      isTopEnemy,
      isTopEnemyKind,
      renderFrame,
      resize,
      onFrameMs,
      fallback,
      getApp() { return app; },
      getWorldRoot() { return worldRoot; },
      getFxAddLayer() { return fxAddLayer; },
      getAtlasTextures() { return atlasTextures; },
      putSprite
    };
    try { window.__pixi1 = api; window.__cam1 = CAM1; window.__read1 = READ1; } catch (e) {}
    return api;
  })();
  // ===== end [PIXI1] 公共模块 =====
