  // ===== [GFXM4] M4 画质自动档位(D17) + 11 种怪物序列帧(D16) + 分场景地表与 2D 光照(A3) + 打击感二期(A4) + 屏外指示(A5) =====
  // 总开关：?gfxm4=0 全关；分开关：?q=auto|high|med|low，?eanim=0，?light2=0，?feel2=0，?hud2=0。
  const GFXM4 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('gfxm4') !== '0';
    const QMODE_KEY = 'tudou_gfxm4_qmode_v1';
    const VIB_KEY = 'tudou_vib_v1';

    function isReduceMotion() {
      try {
        if (localStorage.getItem('tudou_agent_reduce_motion') === '1') return true;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return true;
      } catch (e) {}
      return false;
    }

    // ---------- 1. Q2 自动画质三档（低/中/高 + 手动锁定，D17） ----------
    const qParam = g('q');
    let qMode = 'auto';
    try {
      const saved = localStorage.getItem(QMODE_KEY);
      if (saved === 'auto' || saved === 'high' || saved === 'med' || saved === 'low') qMode = saved;
    } catch (e) {}
    if (qParam === 'auto' || qParam === 'high' || qParam === 'med' || qParam === 'low') qMode = qParam;

    let curTier = qMode === 'auto' ? (isReduceMotion() ? 'low' : 'high') : qMode;
    let secMs = 0, secCnt = 0, overMed = 0, overLow = 0;

    function syncVfx2Storage(tier) {
      try {
        if (window.__vfx2 && typeof window.__vfx2.setQuality === 'function') {
          window.__vfx2.setQuality(tier === 'low' ? 'low' : 'high');
        }
      } catch (e) {}
    }

    const Q2 = {
      get mode() { return qMode; },
      get tier() { return on ? curTier : 'low'; },
      st: { downgrades: 0, lastAvgMs: 0, tierChanges: [] },
      setMode(m) {
        if (m !== 'auto' && m !== 'high' && m !== 'med' && m !== 'low') return;
        qMode = m;
        try { localStorage.setItem(QMODE_KEY, m); } catch (e) {}
        curTier = m === 'auto' ? (isReduceMotion() ? 'low' : 'high') : m;
        secMs = 0; secCnt = 0; overMed = 0; overLow = 0;
        syncVfx2Storage(curTier);
        Q2.syncBtn();
      },
      cycle() {
        const order = ['auto', 'high', 'med', 'low'];
        const next = order[(order.indexOf(qMode) + 1) % order.length];
        Q2.setMode(next);
        const lbl = { auto: '自动（当前:' + tierName(curTier) + '）', high: '锁定高', med: '锁定中', low: '锁定低' }[next];
        try { showToast('画质档位：' + lbl); } catch (e) {}
        return next;
      },
      onRunStart() {
        secMs = 0; secCnt = 0; overMed = 0; overLow = 0;
        if (qMode === 'auto') {
          curTier = isReduceMotion() ? 'low' : 'high';
          syncVfx2Storage(curTier);
          Q2.syncBtn();
        }
      },
      onFrameMs(rawMs, stName) {
        if (!on || qMode !== 'auto' || stName !== 'playing') return;
        if (!(rawMs > 0 && rawMs < 250)) return;
        secMs += rawMs; secCnt++;
        if (secMs >= 1000) {
          const avg = secMs / secCnt;
          Q2.st.lastAvgMs = Math.round(avg * 10) / 10;
          secMs = 0; secCnt = 0;
          if (avg > 30) { overLow++; overMed++; }
          else if (avg > 22) { overMed++; overLow = 0; }
          else { overMed = 0; overLow = 0; }
          if (curTier !== 'low' && overLow >= 3) {
            curTier = 'low'; overLow = 0; overMed = 0;
            Q2.st.downgrades++; Q2.st.tierChanges.push(['low', Q2.st.lastAvgMs]);
            syncVfx2Storage(curTier); Q2.syncBtn();
          } else if (curTier === 'high' && overMed >= 3) {
            curTier = 'med'; overMed = 0;
            Q2.st.downgrades++; Q2.st.tierChanges.push(['med', Q2.st.lastAvgMs]);
            syncVfx2Storage(curTier); Q2.syncBtn();
          }
        }
      },
      syncBtn() {
        const b = document.getElementById('pauseQualBtn');
        if (!b) return;
        const tn = tierName(curTier);
        b.textContent = qMode === 'auto' ? `画质：自动(${tn})` : `画质：锁定${tn}`;
      }
    };
    function tierName(t) { return t === 'high' ? '高' : (t === 'med' ? '中' : '低'); }

    // ---------- 2. ENEMYANIM：11 种普通怪序列帧动画（D16，2D + PixiJS 通用） ----------
    const eanimOn = on && g('eanim') !== '0';
    const EBASE = 'art/monsters/';
    let manifest = null, manState = 'new';
    const sheets = Object.create(null); // kind -> { st, img, fw, fh, res, pixiFrames }
    const queue = [];
    let inflight = 0;
    const deathAnims = []; // { kind, x, y, size, flip, t, max }
    let tintCanvas = null, tintCtx = null;

    const eSt = { ready: false, loaded: 0, draws2d: 0, drawsGl: 0, deaths: 0, fallbacks: 0, errors: [] };

    function wantRes() {
      return (Q2.tier === 'high' && (window.devicePixelRatio || 1) >= 1.5) ? '2x' : '1x';
    }

    function loadImg(url) {
      return new Promise((res, rej) => {
        const im = new Image();
        im.onload = () => res(im);
        im.onerror = () => rej(new Error('img:' + url));
        im.src = url;
      });
    }

    function pumpQueue() {
      if (!eanimOn || !manifest) return;
      while (inflight < 2 && queue.length) {
        const kind = queue.shift();
        const rec = sheets[kind];
        if (!rec || rec.st !== 'queued') continue;
        const meta = manifest.monsters && manifest.monsters[kind];
        if (!meta) { rec.st = 'err'; continue; }
        const resTag = wantRes();
        const sm = meta.sheets[resTag] || meta.sheets['1x'];
        if (!sm) { rec.st = 'err'; continue; }
        rec.st = 'loading'; rec.res = resTag; rec.fw = sm.fw; rec.fh = sm.fh;
        inflight++;
        loadImg(EBASE + sm.webp)
          .catch(() => loadImg(EBASE + sm.png))
          .then(im => {
            rec.img = im; rec.st = 'ok'; rec.pixiFrames = null;
            eSt.loaded++;
          })
          .catch(err => {
            rec.st = 'err';
            if (eSt.errors.length < 16) eSt.errors.push(kind + ':' + (err && err.message || err));
          })
          .finally(() => { inflight--; pumpQueue(); });
      }
    }

    function ensureKind(kind, urgent) {
      if (!eanimOn || !manifest || !manifest.monsters || !manifest.monsters[kind]) return null;
      let rec = sheets[kind];
      if (!rec) {
        rec = sheets[kind] = { st: 'queued', img: null, fw: 96, fh: 96, res: '1x', pixiFrames: null };
        if (urgent) queue.unshift(kind); else queue.push(kind);
        pumpQueue();
      }
      return rec.st === 'ok' ? rec : null;
    }

    function bootManifest() {
      if (!eanimOn || manState !== 'new') return;
      manState = 'loading';
      fetch(EBASE + 'manifest.json', { cache: 'default' })
        .then(r => r.ok ? r.json() : Promise.reject(new Error('http_' + r.status)))
        .then(j => {
          manifest = j;
          manState = 'ok';
          eSt.ready = true;
          // 优先预载前几波常见怪
          ['chaser', 'swarmer', 'charger', 'spitter', 'bomber'].forEach(k => ensureKind(k, false));
        })
        .catch(err => {
          manState = 'err';
          if (eSt.errors.length < 16) eSt.errors.push('manifest:' + (err && err.message || err));
        });
    }

    function frameInfo(en, t) {
      const m = manifest && manifest.monsters && manifest.monsters[en.kind];
      const rows = manifest && manifest.rows;
      if (!m || !rows) return null;
      const isAtk = en.aiState === 'windup' || en.aiState === 'fuse' || en.aiState === 'aim';
      const act = isAtk ? 'attack' : 'walk';
      const rDef = rows[act] || rows.walk;
      const fps = (m.fps && m.fps[act]) || 10;
      const ph = ((en.eid || 0) * 0.37) + t * fps;
      const col = ((Math.floor(ph) % rDef.n) + rDef.n) % rDef.n;
      return { row: rDef.row, col, act };
    }

    function drawTintedFrame(c, img, sx, sy, fw, fh, drawSize, tint) {
      if (!tintCanvas) {
        tintCanvas = document.createElement('canvas');
        tintCtx = tintCanvas.getContext('2d');
      }
      if (tintCanvas.width !== fw || tintCanvas.height !== fh) {
        tintCanvas.width = fw; tintCanvas.height = fh;
      }
      tintCtx.globalCompositeOperation = 'source-over';
      tintCtx.clearRect(0, 0, fw, fh);
      tintCtx.drawImage(img, sx, sy, fw, fh, 0, 0, fw, fh);
      tintCtx.globalCompositeOperation = 'source-atop';
      tintCtx.fillStyle = tint;
      tintCtx.fillRect(0, 0, fw, fh);
      tintCtx.globalCompositeOperation = 'source-over';
      c.drawImage(tintCanvas, -drawSize / 2, -drawSize * 0.56, drawSize, drawSize);
    }

    const ENEMYANIM = {
      on: eanimOn,
      st: eSt,
      prefetchWave(rosterPool) {
        if (!eanimOn || !manifest) return;
        if (Array.isArray(rosterPool)) {
          for (let i = 0; i < rosterPool.length; i++) ensureKind(rosterPool[i][0], true);
        }
      },
      draw(c, en, t, size, hitTint) {
        if (!eanimOn || !en || en.boss) return false;
        const rec = ensureKind(en.kind, true);
        if (!rec || !rec.img) { eSt.fallbacks++; return false; }
        const fi = frameInfo(en, t);
        if (!fi) return false;
        const drawSz = size * 1.28;
        const sx = fi.col * rec.fw, sy = fi.row * rec.fh;
        if (hitTint) drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);
        else c.drawImage(rec.img, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);
        eSt.draws2d++;
        return true;
      },
      getPixiTex(en, t, flashWhite) {
        if (!eanimOn || flashWhite || !en || en.boss || !window.PIXI) return null;
        const rec = ensureKind(en.kind, true);
        if (!rec || !rec.img) return null;
        const fi = frameInfo(en, t);
        if (!fi) return null;
        if (!rec.pixiFrames) {
          const base = window.PIXI.Texture.from(rec.img);
          const grid = {};
          const rows = manifest.rows;
          for (const act of Object.keys(rows)) {
            const rd = rows[act];
            for (let c = 0; c < rd.n; c++) {
              const rect = new window.PIXI.Rectangle(c * rec.fw, rd.row * rec.fh, rec.fw, rec.fh);
              grid[rd.row + '_' + c] = new window.PIXI.Texture({ source: base.source, frame: rect, defaultAnchor: { x: 0.5, y: 0.56 } });
            }
          }
          rec.pixiFrames = grid;
        }
        const tx = rec.pixiFrames[fi.row + '_' + fi.col];
        if (tx) eSt.drawsGl++;
        return tx || null;
      },
      spawnDeath(en, faceLeft) {
        if (!eanimOn || !en || en.boss) return;
        const rec = sheets[en.kind];
        if (!rec || rec.st !== 'ok') return;
        if (deathAnims.length >= 24) deathAnims.shift();
        const szMap = { chaser: 50, charger: 62, spitter: 56, bomber: 54, splitter: 66, bruiser: 84, swarmer: 44, sniper: 56, healer: 56, shielder: 62, ghost: 56 };
        deathAnims.push({ kind: en.kind, x: en.x, y: en.y, size: (szMap[en.kind] || 56) * 1.28, flip: faceLeft ? -1 : 1, t: 0, max: 0.36 });
        eSt.deaths++;
      },
      updateDeaths(dt) {
        for (let i = deathAnims.length - 1; i >= 0; i--) {
          deathAnims[i].t += dt;
          if (deathAnims[i].t >= deathAnims[i].max) deathAnims.splice(i, 1);
        }
      },
      drawDeaths(c) {
        if (!eanimOn || !deathAnims.length || !manifest) return;
        const rd = manifest.rows && manifest.rows.death;
        if (!rd) return;
        for (let i = 0; i < deathAnims.length; i++) {
          const d = deathAnims[i], rec = sheets[d.kind];
          if (!rec || !rec.img) continue;
          const p = Math.min(0.999, d.t / d.max);
          const col = Math.floor(p * rd.n);
          c.save();
          c.translate(d.x, d.y);
          c.scale(d.flip, 1);
          c.drawImage(rec.img, col * rec.fw, rd.row * rec.fh, rec.fw, rec.fh, -d.size / 2, -d.size * 0.56, d.size, d.size);
          c.restore();
        }
      }
    };

    // ---------- 3. 分场景地表细节烘焙 + 半分辨率 2D 光照层（A3） ----------
    const lightOn = on && g('light2') !== '0';
    let lCv = null, lCtx = null;
    const glowBmps = Object.create(null);
    const lSt = { groundBaked: 0, lightFrames: 0, lightsLast: 0 };

    const SCENE_LIGHT = [
      { amb: 'rgba(28, 16, 8, 0.10)',  tint: '#ffedd5' }, // 0 荒漠黄昏
      { amb: 'rgba(8, 28, 16, 0.16)',  tint: '#bbf7d0' }, // 1 毒雾丛林
      { amb: 'rgba(10, 18, 42, 0.24)', tint: '#bae6fd' }, // 2 冰原之夜
      { amb: 'rgba(34, 8, 6, 0.18)',   tint: '#fecaca' }  // 3 熔岩炼狱
    ];

    function makeGlowBmp(rgbStr) {
      if (glowBmps[rgbStr]) return glowBmps[rgbStr];
      const cv = document.createElement('canvas');
      cv.width = 96; cv.height = 96;
      const c = cv.getContext('2d');
      const gr = c.createRadialGradient(48, 48, 2, 48, 48, 48);
      gr.addColorStop(0, `rgba(${rgbStr}, 0.92)`);
      gr.addColorStop(0.45, `rgba(${rgbStr}, 0.42)`);
      gr.addColorStop(1, `rgba(${rgbStr}, 0)`);
      c.fillStyle = gr;
      c.fillRect(0, 0, 96, 96);
      glowBmps[rgbStr] = cv;
      return cv;
    }

    function decorateSceneGround(cv, sceneIdx) {
      if (!on || !cv || cv._m4Gnd) return;
      cv._m4Gnd = 1;
      lSt.groundBaked++;
      const c = cv.getContext('2d');
      const W = cv.width, H = cv.height, cx = W / 2, cy = H / 2;
      let s = (sceneIdx + 1) * 7919 + 421;
      const rnd = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646; };
      c.save();
      if (sceneIdx === 0) {
        // 荒漠黄昏：风蚀沙纹与裂纹
        c.strokeStyle = 'rgba(245, 208, 150, 0.11)';
        c.lineWidth = 3;
        for (let i = 0; i < 28; i++) {
          const x = 110 + rnd() * (W - 220), y = 110 + rnd() * (H - 220);
          if (Math.hypot(x - cx, y - cy) < 210) continue;
          c.beginPath(); c.moveTo(x - 36, y); c.quadraticCurveTo(x, y - 8, x + 36, y + 3); c.stroke();
        }
      } else if (sceneIdx === 1) {
        // 毒雾丛林：苔藓斑块与微光孢子洼
        for (let i = 0; i < 24; i++) {
          const x = 100 + rnd() * (W - 200), y = 100 + rnd() * (H - 200), r = 18 + rnd() * 28;
          if (Math.hypot(x - cx, y - cy) < 210) continue;
          c.fillStyle = i % 3 === 0 ? 'rgba(52, 211, 153, 0.12)' : 'rgba(22, 101, 52, 0.16)';
          c.beginPath(); c.ellipse(x, y, r, r * 0.65, rnd() * 3, 0, Math.PI * 2); c.fill();
        }
      } else if (sceneIdx === 2) {
        // 冰原之夜：冰晶裂纹与寒霜面
        c.strokeStyle = 'rgba(186, 230, 253, 0.18)';
        c.lineWidth = 2;
        for (let i = 0; i < 26; i++) {
          const x = 100 + rnd() * (W - 200), y = 100 + rnd() * (H - 200);
          if (Math.hypot(x - cx, y - cy) < 210) continue;
          const a = rnd() * Math.PI * 2, len = 26 + rnd() * 44;
          c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len);
          c.lineTo(x + Math.cos(a + 0.6) * len * 1.35, y + Math.sin(a + 0.6) * len * 1.35); c.stroke();
        }
      } else {
        // 熔岩炼狱：炙热熔岩岩缝
        for (let i = 0; i < 22; i++) {
          const x = 110 + rnd() * (W - 220), y = 110 + rnd() * (H - 220);
          if (Math.hypot(x - cx, y - cy) < 210) continue;
          const a = rnd() * Math.PI * 2, len = 28 + rnd() * 52;
          c.strokeStyle = 'rgba(251, 146, 60, 0.24)'; c.lineWidth = 4;
          c.beginPath(); c.moveTo(x, y); c.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len); c.stroke();
          c.strokeStyle = 'rgba(254, 240, 138, 0.28)'; c.lineWidth = 1.5;
          c.stroke();
        }
      }
      c.restore();
    }

    function drawLighting(c, gObj, netObj, vw, vh, cam, z, sceneIdx) {
      if (!lightOn || Q2.tier === 'low') return;
      if (typeof PIXI1 !== 'undefined' && PIXI1.glActive && PIXI1.glActive()) return;
      const S = SCENE_LIGHT[sceneIdx % SCENE_LIGHT.length] || SCENE_LIGHT[0];
      const isHigh = Q2.tier === 'high';
      const w2sX = wx => vw / 2 + (wx - cam.x) * z;
      const w2sY = wy => vh / 2 + (wy - cam.y) * z;
      let cnt = 0;
      c.save();
      // 极轻量氛围微调（source-over 快速路径，避免全屏 multiply 拖垮 2D 软渲染帧率）
      c.globalCompositeOperation = 'source-over';
      c.fillStyle = S.amb;
      c.fillRect(0, 0, vw, vh);
      // 局部加法光源（仅绘制光源包围盒，SIMD 快路径）
      c.globalCompositeOperation = 'lighter';
      function punch(wx, wy, radWorld, rgb, alpha) {
        const sx = w2sX(wx), sy = w2sY(wy), r = radWorld * z;
        if (sx + r < 0 || sx - r > vw || sy + r < 0 || sy - r > vh) return;
        c.globalAlpha = isHigh ? alpha : alpha * 0.72;
        c.drawImage(makeGlowBmp(rgb), sx - r, sy - r, r * 2, r * 2);
        cnt++;
      }

      if (gObj.player) punch(gObj.player.x, gObj.player.y, 155, '255,244,214', 0.14);
      for (const al of (gObj.allies || [])) if (!al.dead) punch(al.x, al.y, 120, '200,235,255', 0.12);
      if (gObj.altarCharge > 0 || gObj.altarCount > 0) punch(0, 0, gObj.altarCharge > 0 ? 240 : 130, '56,220,255', 0.18);
      for (const st of (gObj.energyStones || [])) punch(st.x, st.y, 70, '56,220,255', 0.18);
      const bs = gObj.bullets || [];
      const bCap = isHigh ? 14 : 6;
      for (let i = 0; i < bs.length && i < bCap; i++) punch(bs[i].x, bs[i].y, bs[i].isLaser ? 85 : 46, bs[i].isLaser ? '90,210,255' : '255,220,120', 0.16);
      for (const ex of (gObj.explosions || [])) punch(ex.x, ex.y, (ex.r || 80) * 1.5, '255,170,80', 0.24);

      c.restore();
      lSt.lightFrames++; lSt.lightsLast = cnt;
    }

    // ---------- 4. 打击感二期（A4：方向受击位移、死亡碎裂块、精英慢动作、低血脉冲、震动） ----------
    const feelOn = on && g('feel2') !== '0';
    let vibOn = true;
    try { if (localStorage.getItem(VIB_KEY) === '0') vibOn = false; } catch (e) {}
    const shards = []; // { x, y, vx, vy, rot, vr, sz, col, life, max }
    let slowTimer = 0;
    const fSt = { dirHits: 0, shardsSpawned: 0, slowMos: 0, vibs: 0 };

    function vibrate(ms) {
      if (!feelOn || !vibOn) return;
      fSt.vibs++;
      try { if (navigator && typeof navigator.vibrate === 'function') navigator.vibrate(ms); } catch (e) {}
    }

    const FEEL2 = {
      on: feelOn,
      st: fSt,
      get vib() { return vibOn; },
      toggleVib() {
        vibOn = !vibOn;
        try { localStorage.setItem(VIB_KEY, vibOn ? '1' : '0'); } catch (e) {}
        FEEL2.syncBtn();
        try { showToast(vibOn ? '触觉震动：已开启' : '触觉震动：已关闭'); } catch (e) {}
        return vibOn;
      },
      syncBtn() {
        const b = document.getElementById('pauseVibBtn');
        if (b) b.textContent = vibOn ? '震动：已开启' : '震动：已关闭';
      },
      onHit(en, srcX, srcY) {
        if (!feelOn || !en) return;
        const a = Math.atan2(en.y - srcY, en.x - srcX);
        en._hkx = Math.cos(a) * 4.5;
        en._hky = Math.sin(a) * 4.5;
        en._hkt = 0.10;
        fSt.dirHits++;
      },
      hitOffset(en) {
        if (!feelOn || !en || !(en._hkt > 0)) return null;
        const k = en._hkt / 0.10;
        return { x: (en._hkx || 0) * k, y: (en._hky || 0) * k };
      },
      onKill(en, pObj) {
        if (!feelOn || !en) return;
        const faceLeft = pObj ? (pObj.x < en.x) : false;
        ENEMYANIM.spawnDeath(en, faceLeft);
        if (Q2.tier !== 'low') {
          const n = en.elite || en.boss ? 6 : 4;
          const col = en.color || '#f87171';
          for (let i = 0; i < n; i++) {
            if (shards.length >= 72) shards.shift();
            const ang = (Math.PI * 2 * i) / n + (Math.random() - 0.5) * 0.5;
            const spd = 110 + Math.random() * 140;
            shards.push({ x: en.x, y: en.y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd - 35, rot: ang, vr: (Math.random() - 0.5) * 14, sz: 4 + Math.random() * 4.5, col, life: 0.35, max: 0.35 });
            fSt.shardsSpawned++;
          }
        }
        if (en.elite || en.boss) {
          if (!isCoopMode() && !isReduceMotion()) { slowTimer = Math.max(slowTimer, 0.12); fSt.slowMos++; }
          vibrate(15);
        }
      },
      onHurt() { vibrate(30); },
      scaleDt(dt) {
        if (!feelOn || !(slowTimer > 0)) return dt;
        slowTimer = Math.max(0, slowTimer - dt);
        return dt * 0.38;
      },
      update(dt, enemies) {
        ENEMYANIM.updateDeaths(dt);
        if (enemies) {
          for (let i = 0; i < enemies.length; i++) {
            if (enemies[i]._hkt > 0) enemies[i]._hkt = Math.max(0, enemies[i]._hkt - dt);
          }
        }
        for (let i = shards.length - 1; i >= 0; i--) {
          const s = shards[i];
          s.x += s.vx * dt; s.y += s.vy * dt; s.vy += 320 * dt; s.rot += s.vr * dt; s.life -= dt;
          if (s.life <= 0) shards.splice(i, 1);
        }
      },
      drawShards(c) {
        ENEMYANIM.drawDeaths(c);
        if (!feelOn || !shards.length) return;
        for (let i = 0; i < shards.length; i++) {
          const s = shards[i], al = Math.max(0, s.life / s.max);
          c.save();
          c.translate(s.x, s.y);
          c.rotate(s.rot);
          c.globalAlpha = al;
          c.fillStyle = s.col;
          c.strokeStyle = '#141118';
          c.lineWidth = 1.5;
          c.fillRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);
          c.strokeRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);
          c.restore();
        }
      }
    };

    // ---------- 5. HUD2 屏外指示箭头 + Boss 阶段刻度 + 倒计时最后 5 秒脉冲（A5） ----------
    const hudOn = on && g('hud2') !== '0';
    let lastPulseSec = -1;
    const hSt = { arrowsLast: 0, phaseTicksDrawn: 0, pulses: 0 };

    function drawEdgeArrow(c, wx, wy, cam, vw, vh, z, col, label) {
      const sx = vw / 2 + (wx - cam.x) * z;
      const sy = vh / 2 + (wy - cam.y) * z;
      const pad = 28;
      if (sx >= pad && sx <= vw - pad && sy >= pad + 56 && sy <= vh - pad - 44) return false;
      const ang = Math.atan2(sy - vh / 2, sx - vw / 2);
      const cos = Math.cos(ang), sin = Math.sin(ang);
      const maxX = vw / 2 - pad, maxY = vh / 2 - pad - 36;
      const tx = Math.abs(cos) > 1e-4 ? Math.abs(maxX / cos) : 1e9;
      const ty = Math.abs(sin) > 1e-4 ? Math.abs(maxY / sin) : 1e9;
      const d = Math.min(tx, ty);
      const ax = vw / 2 + cos * d, ay = vh / 2 + sin * d;
      const distW = Math.hypot(wx - cam.x, wy - cam.y);
      const sc = Math.max(0.75, Math.min(1.2, 1.25 - distW / 1600));
      c.save();
      c.translate(ax, ay);
      c.save();
      c.rotate(ang); c.scale(sc, sc);
      c.fillStyle = col; c.strokeStyle = '#0e0b0a'; c.lineWidth = 2.5;
      c.beginPath(); c.moveTo(12, 0); c.lineTo(-7, -7); c.lineTo(-3, 0); c.lineTo(-7, 7); c.closePath();
      c.fill(); c.stroke();
      c.restore();
      if (label) {
        c.font = '800 10px PotatoSans, "PingFang SC", sans-serif';
        c.textAlign = 'center';
        c.strokeStyle = '#0e0b0a'; c.lineWidth = 3;
        c.strokeText(label, 0, 18);
        c.fillStyle = col; c.fillText(label, 0, 18);
      }
      c.restore();
      return true;
    }

    const HUD2 = {
      on: hudOn,
      st: hSt,
      drawOffscreen(c, gObj, netObj, vw, vh, z) {
        if (!hudOn || state !== 'playing' || !gObj) return;
        const cam = gObj.camera || { x: 0, y: 0 };
        let cnt = 0;
        const isClient = netObj && netObj.mode === 'client' && netObj.remoteSnap;
        if (isClient) {
          const sn = netObj.remoteSnap;
          let elN = 0;
          for (const en of (sn.e || [])) {
            const flag = en[5] || 0;
            if (flag === 2) { if (drawEdgeArrow(c, en[2], en[3], cam, vw, vh, z, '#ef4444', 'BOSS')) cnt++; }
            else if (flag === 1 && elN < 3) { if (drawEdgeArrow(c, en[2], en[3], cam, vw, vh, z, '#fbbf24', '精英')) { cnt++; elN++; } }
          }
          for (const dr of (sn.d || [])) {
            if (dr[0] === 2 && drawEdgeArrow(c, dr[1], dr[2], cam, vw, vh, z, '#fde047', '宝箱')) cnt++;
          }
          let stN = 0;
          for (const es of (sn.es || [])) {
            if (!es[2] && stN < 3 && drawEdgeArrow(c, es[0], es[1], cam, vw, vh, z, '#22d3ee', '能量石')) { cnt++; stN++; }
          }
          for (const pl of (sn.p || [])) {
            if (pl[0] !== netObj.mySlot && pl[11]) {
              const steps = Math.max(1, Math.round(Math.hypot(pl[2] - cam.x, pl[3] - cam.y) / 40));
              if (drawEdgeArrow(c, pl[2], pl[3], cam, vw, vh, z, '#38bdf8', `救队友 ${steps}步`)) cnt++;
            }
          }
          hSt.arrowsLast = cnt;
          return;
        }
        // 1. Boss & Elites (cap 3 elites)
        let elN = 0;
        for (const en of (gObj.enemies || [])) {
          if (en.dead) continue;
          if (en.boss) { if (drawEdgeArrow(c, en.x, en.y, cam, vw, vh, z, '#ef4444', 'BOSS')) cnt++; }
          else if (en.elite && elN < 3) { if (drawEdgeArrow(c, en.x, en.y, cam, vw, vh, z, '#fbbf24', '精英')) { cnt++; elN++; } }
        }
        // 2. Crates
        for (const d of (gObj.drops || [])) {
          if (d.kind === 'crate' && drawEdgeArrow(c, d.x, d.y, cam, vw, vh, z, '#fde047', '宝箱')) cnt++;
        }
        // 3. Ground Energy Stones (max 3)
        let stN = 0;
        for (const st of (gObj.energyStones || [])) {
          if (st.state === 'ground' && stN < 3 && drawEdgeArrow(c, st.x, st.y, cam, vw, vh, z, '#22d3ee', '能量石')) { cnt++; stN++; }
        }
        // 4. Downed coop teammates (B6/A5)
        for (const al of (gObj.allies || [])) {
          if (al.dead) {
            const steps = Math.max(1, Math.round(Math.hypot(al.x - cam.x, al.y - cam.y) / 40));
            if (drawEdgeArrow(c, al.x, al.y, cam, vw, vh, z, '#38bdf8', `救队友 ${steps}步`)) cnt++;
          }
        }
        hSt.arrowsLast = cnt;
      },
      drawBossPhaseTicks(c, bx, by, bw) {
        if (!hudOn) return;
        c.save();
        c.fillStyle = 'rgba(15, 23, 42, 0.85)';
        c.strokeStyle = '#fef08a';
        c.lineWidth = 1.4;
        for (const pct of [0.33, 0.66]) {
          const tx = bx + 3 + (bw - 6) * pct;
          c.fillRect(tx - 1, by + 2, 2, 16);
          c.beginPath(); c.moveTo(tx, by + 1); c.lineTo(tx, by + 19); c.stroke();
        }
        c.restore();
        hSt.phaseTicksDrawn++;
      },
      tickCountdown(sec) {
        if (!hudOn) return;
        if (sec > 0 && sec <= 5 && sec !== lastPulseSec) {
          lastPulseSec = sec;
          hSt.pulses++;
          const el = document.getElementById('waveTimer');
          if (el) {
            el.style.transform = 'scale(1.22)';
            setTimeout(() => { try { el.style.transform = ''; } catch (e) {} }, 180);
          }
        } else if (sec > 5) {
          lastPulseSec = -1;
        }
      }
    };

    // ---------- 6. PixiJS GL 档位专属发光 / Bloom（接入 PIXI1.ext） ----------
    const glFxSt = { addSpritesLast: 0, bloomBursts: 0 };
    function bindPixiHooks() {
      if (!on || typeof PIXI1 === 'undefined' || !PIXI1.ext) return;
      PIXI1.ext.enemyTex = (en, t, flashWhite) => ENEMYANIM.getPixiTex(en, t, flashWhite);
      PIXI1.ext.postSync = (putSprite, texGlow, texRing, gObj, netObj, t) => {
        const tier = Q2.tier;
        if (tier === 'low' || !texGlow) { glFxSt.addSpritesLast = 0; return; }
        let added = 0;
        // 中档 + 高档：ADD 发光拖尾（子弹 / 火箭 / 精英光环 / 能量石）
        const bs = gObj.bullets || [];
        for (let i = 0; i < bs.length && i < 48; i++) {
          const b = bs[i];
          const sz = b.splashRadius > 0 ? 44 : (b.isLaser ? 36 : ((b.tier || 1) >= 2 ? 26 : 18));
          const col = b.splashRadius > 0 ? 0xfb923c : (b.isLaser ? 0x38bdf8 : 0xfde047);
          if (putSprite(texGlow, b.x, b.y, sz, sz, 0, b.splashRadius > 0 ? 0.55 : 0.34, col, false, true)) added++;
        }
        const ens = gObj.enemies || [];
        for (let i = 0; i < ens.length; i++) {
          const en = ens[i];
          if (en && en.elite && !en.boss) {
            const pulse = 1 + Math.sin(t * 6 + (en.eid || 0)) * 0.12;
            const sz = en.radius * 3.4 * pulse;
            if (putSprite(texGlow, en.x, en.y, sz, sz, 0, 0.30, 0xfbbf24, false, true)) added++;
          }
        }
        // 高档专属：爆炸加法 bloom 光晕 + 冲击环
        if (tier === 'high') {
          for (const ex of (gObj.explosions || [])) {
            const p = Math.max(0, Math.min(1, 1 - ex.life / (ex.maxLife || 1)));
            const sz = (ex.r || 80) * (2.6 + p * 1.4);
            if (putSprite(texGlow, ex.x, ex.y, sz, sz, 0, (1 - p) * 0.65, 0xfb923c, false, true)) { added++; glFxSt.bloomBursts++; }
            if (texRing && putSprite(texRing, ex.x, ex.y, sz * 0.72, sz * 0.72, 0, (1 - p) * 0.55, 0xfef08a, false, true)) added++;
          }
        }
        glFxSt.addSpritesLast = added;
      };
    }

    function initUI() {
      const qb = document.getElementById('pauseQualBtn');
      if (qb && !qb._m4Bound) { qb._m4Bound = 1; Q2.syncBtn(); qb.addEventListener('click', () => Q2.cycle()); }
      const vb = document.getElementById('pauseVibBtn');
      if (vb && !vb._m4Bound) { vb._m4Bound = 1; FEEL2.syncBtn(); vb.addEventListener('click', () => FEEL2.toggleVib()); }
    }

    if (on) {
      bindPixiHooks();
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { setTimeout(bootManifest, 400); initUI(); });
      else { setTimeout(bootManifest, 400); setTimeout(initUI, 0); }
    }

    const api = {
      VER: 'gx2-20261204',
      on,
      Q2,
      ENEMYANIM,
      FEEL2,
      HUD2,
      st: { light: lSt, glFx: glFxSt },
      decorateSceneGround,
      drawLighting,
      initUI,
      drawBossEntranceFx(c, gObj, vw, vh) {
        if (!on || Q2.tier !== 'high' || !gObj || !(gObj.bossBannerTimer > 0) || isReduceMotion()) return;
        const p = Math.min(1, gObj.bossBannerTimer / 1.65);
        c.save();
        c.strokeStyle = `rgba(239, 68, 68, ${(0.35 * p).toFixed(3)})`;
        c.lineWidth = 14;
        c.strokeRect(7, 7, vw - 14, vh - 14);
        c.strokeStyle = `rgba(56, 189, 248, ${(0.22 * p).toFixed(3)})`;
        c.lineWidth = 5;
        c.strokeRect(14, 14, vw - 28, vh - 28);
        c.restore();
      }
    };
    try { window.__gfxm4 = api; window.__enanim = ENEMYANIM; } catch (e) {}
    return api;
  })();
  // ===== end [GFXM4] 公共模块 =====
