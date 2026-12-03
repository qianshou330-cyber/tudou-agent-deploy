  // ===== [PERF1] M2 性能框架：帧率面板 + 动态 DPR + 静态贴花层烘焙 + 视口裁剪 + 匿名帧率上报 =====
  // 总开关：?perf1=0 全关；分开关：?perfhud=1 帧率面板，?autodpr=0 关动态 DPR，?dpr=1.5 锁定 DPR，
  // ?decalcache=0 关贴花烘焙，?cull=0 关视口裁剪，?perfbeacon=0 关 /__perf 上报。
  const PERF1 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('perf1') !== '0';
    const dprParam = g('dpr');
    let dprLocked = false, lockedVal = 0;
    if (on && dprParam != null && dprParam !== '') {
      const v = parseFloat(dprParam);
      if (isFinite(v) && v >= 0.75 && v <= 2) { dprLocked = true; lockedVal = Math.round(v * 100) / 100; }
    }
    function nativeCap() { return Math.min(window.devicePixelRatio || 1, 2); }
    function isLowQuality() {
      try { return (g('vfxq') || localStorage.getItem('tudou_vfx_quality_v1')) === 'low'; } catch (e) { return false; }
    }
    function isReduceMotion() {
      try {
        if (localStorage.getItem('tudou_agent_reduce_motion') === '1') return true;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return true;
      } catch (e) {}
      return false;
    }
    const STEPS = [2, 1.5, 1.25, 1];
    function availSteps() {
      const cap = nativeCap();
      const out = [];
      if (cap > 1 && !STEPS.some(s => Math.abs(s - cap) < 0.02)) out.push(Math.round(cap * 100) / 100);
      for (const s of STEPS) if (s <= cap + 0.01) out.push(s);
      if (!out.length || out[out.length - 1] > 1.01) out.push(1);
      return out;
    }
    let curDpr = !on ? nativeCap() : (dprLocked ? lockedVal : (g('autodpr') !== '0' && isLowQuality() ? Math.min(nativeCap(), 1.25) : nativeCap()));
    let onDprCb = null;

    // 帧率采样（近 120 帧循环缓冲 + 1 秒桶 + 本段上报统计）
    const RING_N = 120, ring = new Float32Array(RING_N);
    let rIdx = 0, rLen = 0;
    let secMs = 0, secCnt = 0, slowSec = 0, fastSec = 0, lastSwitch = 0;
    let hudEl = null, lastHudAt = 0;
    // 视口裁剪包围盒（世界坐标，每帧 beginFrame 更新）
    let vx0 = -1e9, vx1 = 1e9, vy0 = -1e9, vy1 = 1e9;
    // 静态贴花层：直接烘焙进地表纹理（零额外透明层 overdraw；对原 arenaTex 副本缓存，不污染调色源）
    let baseDecSrc = null, baseDecCv = null, frameDecalsDone = false;
    // 12 个静态地貌贴花定义（与 render() 1.3 保持逐字一致）
    const MAP_DECALS = [
      ['prop_crater', -340, -240, 82, 0.88], ['prop_crater', 390, 220, 90, 0.88],
      ['prop_scrap',  260, -320, 68, 0.92],  ['prop_scrap', -410, 310, 64, 0.92],
      ['prop_skull', -170,  260, 52, 0.94],  ['prop_skull',  460, -110, 48, 0.94],
      ['prop_mush',  -480,  -40, 56, 0.96],  ['prop_mush',   130, -430, 54, 0.96],
      ['prop_mush',   180,  420, 52, 0.96],  ['ground_rock', -440, -390, 52, 0.95],
      ['ground_rock', 470,  360, 54, 0.95],  ['ground_rock', -120, -470, 44, 0.95]
    ];
    // 匿名上报状态
    const WAVE_MARKS = { 5: 1, 10: 1, 15: 1 };
    const MAX_BEACONS = 4;
    let runActive = false, beaconsSent = 0, exitSent = false, sentWaves = {};
    let segFrames = 0, segSumMs = 0, segMaxE = 0, segSamples = [];

    function resetSeg() { segFrames = 0; segSumMs = 0; segMaxE = 0; segSamples.length = 0; }
    function resetDprTimers() { secMs = 0; secCnt = 0; slowSec = 0; fastSec = 0; }
    function pct95(arr, len) {
      if (!len) return 0;
      const a = new Array(len);
      for (let i = 0; i < len; i++) a[i] = arr[i];
      a.sort((x, y) => x - y);
      return a[Math.min(len - 1, Math.floor(len * 0.95))];
    }
    function bucketNum(v, cuts) {
      const n = Number(v); if (!isFinite(n) || n <= 0) return 0;
      for (let i = cuts.length - 1; i >= 0; i--) if (n >= cuts[i]) return cuts[i];
      return cuts[0];
    }
    function uaClass() {
      const u = (navigator.userAgent || '');
      if (/MicroMessenger/i.test(u)) return 'wechat';
      if (/iPhone|iPad|iPod/i.test(u)) return 'ios';
      if (/Android/i.test(u)) return 'android';
      return 'desktop';
    }
    function swClass() {
      const w = Math.min(window.innerWidth || 0, window.screen ? (window.screen.width || 9999) : 9999) || window.innerWidth || 0;
      return w < 420 ? 's' : (w < 900 ? 'm' : 'l');
    }
    function ensureHud() {
      if (hudEl) return hudEl;
      const d = document.createElement('div');
      d.id = 'perf1Hud';
      d.setAttribute('aria-hidden', 'true');
      d.style.cssText = 'position:fixed;right:8px;top:calc(env(safe-area-inset-top,0px) + 88px);z-index:65;pointer-events:none;padding:5px 8px;border-radius:8px;background:rgba(10,14,26,.78);color:#e2e8f0;font:600 11px/1.35 ui-monospace,SFMono-Regular,Menlo,monospace;border:1px solid rgba(148,163,184,.35);white-space:pre;text-shadow:0 1px 1px rgba(0,0,0,.6)';
      document.body.appendChild(d);
      hudEl = d;
      return d;
    }
    function decalsReady(imgs) {
      if (!imgs) return false;
      for (let i = 0; i < MAP_DECALS.length; i++) {
        const im = imgs[MAP_DECALS[i][0]];
        if (!im || !im.complete || !(im.naturalWidth > 0)) return false;
      }
      return true;
    }
    function stampDecals(cv, imgs) {
      const gc = cv.getContext('2d');
      const ox = cv.width / 2, oy = cv.height / 2;
      for (let i = 0; i < MAP_DECALS.length; i++) {
        const [dKey, dx, dy, dsz, dAlpha] = MAP_DECALS[i];
        const im = imgs[dKey];
        gc.save(); gc.translate(ox + dx, oy + dy); gc.globalAlpha = dAlpha;
        if (dKey !== 'prop_crater' && dKey !== 'prop_scrap') {
          gc.fillStyle = 'rgba(0,0,0,0.28)';
          gc.beginPath(); gc.ellipse(0, dsz * 0.32, dsz * 0.42, dsz * 0.15, 0, 0, Math.PI * 2); gc.fill();
        }
        gc.drawImage(im, -dsz / 2, -dsz / 2, dsz, dsz);
        gc.restore();
      }
      cv._p1Dec = 1;
    }

    const P = {
      VER: 'pf1-20261203',
      on,
      hud: on && g('perfhud') === '1',
      autodpr: on && g('autodpr') !== '0',
      cache: on && g('decalcache') !== '0',
      cull: on && g('cull') !== '0',
      beacon: on && g('perfbeacon') !== '0',
      dprLocked,
      cfg: { downMs: 26, upMs: 18.5, downSec: 3, upSec: 10, cooldownMs: 5000 },
      st: {
        dpr: curDpr, dprDown: 0, dprUp: 0, lastAvgMs: 0, lastP95Ms: 0,
        decalBuilt: 0, decalHit: 0, decalMiss: 0, culled: 0,
        beaconSent: 0, beaconSkip: 0, beacons: []
      },
      bindDpr(cb) { onDprCb = cb; },
      get active() { return runActive; },
      get decalsDone() { return frameDecalsDone; },
      getDpr() {
        if (!P.on) return nativeCap();
        if (P.dprLocked) return lockedVal;
        const cap = nativeCap();
        if (curDpr > cap) curDpr = cap;
        P.st.dpr = curDpr;
        return curDpr;
      },
      setDpr(val) {
        const v = Math.max(0.75, Math.min(2, Math.round(val * 100) / 100));
        if (Math.abs(v - curDpr) < 0.01) return false;
        curDpr = v; P.st.dpr = v;
        if (onDprCb) try { onDprCb(v); } catch (e) {}
        return true;
      },
      showHud(flag) {
        P.hud = !!flag;
        if (P.hud) { ensureHud().style.display = 'block'; }
        else if (hudEl) { hudEl.style.display = 'none'; }
      },
      frame(rawMs, now, stName, gObj, netObj) {
        if (!P.on) return;
        const playing = stName === 'playing';
        if (!playing) {
          resetDprTimers();
        } else if (rawMs > 0 && rawMs < 250) {
          ring[rIdx] = rawMs; rIdx = (rIdx + 1) % RING_N; if (rLen < RING_N) rLen++;
          segFrames++; segSumMs += rawMs;
          if (segSamples.length < 600) segSamples.push(rawMs);
          else if ((segFrames & 3) === 0) segSamples[segFrames % 600] = rawMs;
          let ne = 0;
          try { ne = netObj && netObj.mode === 'client' ? ((netObj.remoteSnap && netObj.remoteSnap.e && netObj.remoteSnap.e.length) || 0) : ((gObj && gObj.enemies && gObj.enemies.length) || 0); } catch (e) {}
          if (ne > segMaxE) segMaxE = ne;
          secMs += rawMs; secCnt++;
          if (secMs >= 1000) {
            const avg = secMs / secCnt;
            P.st.lastAvgMs = Math.round(avg * 10) / 10;
            secMs = 0; secCnt = 0;
            if (avg > P.cfg.downMs) { slowSec++; fastSec = 0; }
            else if (avg <= P.cfg.upMs) { fastSec++; slowSec = 0; }
            else { slowSec = 0; fastSec = 0; }
            if (P.autodpr && !P.dprLocked && (now - lastSwitch) >= P.cfg.cooldownMs) {
              const steps = availSteps();
              let idx = steps.findIndex(s => Math.abs(s - curDpr) < 0.03);
              if (idx < 0) idx = 0;
              if (slowSec >= P.cfg.downSec && idx < steps.length - 1) {
                if (P.setDpr(steps[idx + 1])) { P.st.dprDown++; lastSwitch = now; }
                slowSec = 0; fastSec = 0;
              } else if (fastSec >= P.cfg.upSec && idx > 0) {
                if (P.setDpr(steps[idx - 1])) { P.st.dprUp++; lastSwitch = now; }
                slowSec = 0; fastSec = 0;
              }
            }
          }
        }
        if (P.hud && (now - lastHudAt >= 500 || !hudEl)) {
          lastHudAt = now;
          const el = ensureHud(); el.style.display = 'block';
          let sum = 0; for (let i = 0; i < rLen; i++) sum += ring[i];
          const avgMs = rLen ? sum / rLen : 0;
          const fps = avgMs > 0 ? Math.round(1000 / avgMs) : 0;
          const p95 = Math.round(pct95(ring, rLen));
          P.st.lastP95Ms = p95;
          let eN = 0, bN = 0, pN = 0, wv = 0;
          try {
            wv = (gObj && gObj.wave) || 0;
            if (netObj && netObj.mode === 'client' && netObj.remoteSnap) {
              const sn = netObj.remoteSnap;
              eN = (sn.e && sn.e.length) || 0;
              bN = ((sn.b && sn.b.length) || 0) + ((sn.eb && sn.eb.length) || 0);
            } else if (gObj) {
              eN = (gObj.enemies && gObj.enemies.length) || 0;
              bN = ((gObj.bullets && gObj.bullets.length) || 0) + ((gObj.enemyBullets && gObj.enemyBullets.length) || 0);
            }
            pN = (gObj && gObj.particles && gObj.particles.length) || 0;
          } catch (e) {}
          const modeTag = P.dprLocked ? 'lock' : (P.autodpr ? 'auto' : 'fix');
          el.textContent = `FPS ${fps}  P95 ${p95}ms\nDPR ${curDpr.toFixed(2)}(${modeTag}) W${wv}\nE${eN} B${bN} P${pN}`;
        }
      },
      beginFrame(camX, camY, vw, vh) {
        const pad = 40;
        vx0 = camX - vw / 2 - pad; vx1 = camX + vw / 2 + pad;
        vy0 = camY - vh / 2 - pad; vy1 = camY + vh / 2 + pad;
        frameDecalsDone = false;
      },
      vis(x, y, pad) {
        if (!P.cull) return true;
        const p = pad || 48;
        if (x + p < vx0 || x - p > vx1 || y + p < vy0 || y - p > vy1) { P.st.culled++; return false; }
        return true;
      },
      // 将地表贴图（含烘焙的 12 个贴花）按视口相交子矩形绘出，零额外透明层 overdraw
      drawArenaTex(c, tex, base, halfArena, imgs) {
        let src = tex;
        let baked = false;
        if (P.cache && tex) {
          if (tex._p1Dec) {
            baked = true;
          } else if (decalsReady(imgs)) {
            if (tex === base) {
              if (baseDecSrc !== base || !baseDecCv) {
                const cv = document.createElement('canvas');
                cv.width = base.width; cv.height = base.height;
                cv.getContext('2d').drawImage(base, 0, 0);
                stampDecals(cv, imgs);
                baseDecSrc = base; baseDecCv = cv; P.st.decalBuilt++;
              }
              src = baseDecCv; baked = true;
            } else {
              stampDecals(tex, imgs);
              P.st.decalBuilt++; baked = true;
            }
          } else {
            P.st.decalMiss++;
          }
        }
        if (baked) { frameDecalsDone = true; P.st.decalHit++; }
        if (P.cull && src && src.width) {
          const ix0 = Math.max(-halfArena, Math.floor(vx0));
          const iy0 = Math.max(-halfArena, Math.floor(vy0));
          const ix1 = Math.min(halfArena, Math.ceil(vx1));
          const iy1 = Math.min(halfArena, Math.ceil(vy1));
          if (ix1 > ix0 && iy1 > iy0) {
            const sx = ix0 + halfArena, sy = iy0 + halfArena, sw = ix1 - ix0, sh = iy1 - iy0;
            c.drawImage(src, sx, sy, sw, sh, ix0, iy0, sw, sh);
          }
        } else if (src) {
          c.drawImage(src, -halfArena, -halfArena);
        }
      },
      sendBeacon(waveNum, reason) {
        if (!P.on || !P.beacon) { P.st.beaconSkip++; return false; }
        if (isReduceMotion()) { P.st.beaconSkip++; return false; }
        if (beaconsSent >= MAX_BEACONS) { P.st.beaconSkip++; return false; }
        if (segFrames < 10 || !(segSumMs > 0)) { P.st.beaconSkip++; return false; }
        const avgMs = segSumMs / segFrames;
        const p95 = Math.round(pct95(segSamples, segSamples.length));
        const params = {
          v: P.VER,
          w: Math.max(0, waveNum | 0),
          fa: Math.round(1000 / Math.max(1, avgMs)),
          f5: p95,
          d: Math.round(curDpr * 100) / 100,
          ne: segMaxE | 0,
          c: bucketNum(navigator.hardwareConcurrency, [2, 4, 8]),
          m: bucketNum(navigator.deviceMemory, [2, 4, 8]),
          sw: swClass(),
          ua: uaClass(),
          gl: 0
        };
        const qs = Object.keys(params).map(k => k + '=' + encodeURIComponent(params[k])).join('&');
        beaconsSent++; P.st.beaconSent++;
        P.st.beacons.push({ reason, qs, params });
        if (P.st.beacons.length > 8) P.st.beacons.shift();
        resetSeg();
        try { fetch('/__perf?' + qs, { method: 'GET', keepalive: true, credentials: 'omit', cache: 'no-store' }).catch(() => {}); } catch (e) {}
        return true;
      },
      onRunStart() {
        runActive = true; beaconsSent = 0; exitSent = false; sentWaves = {};
        resetSeg(); resetDprTimers();
      },
      onWaveEnd(waveNum) {
        if (!P.on || !runActive) return;
        const w = waveNum | 0;
        if (WAVE_MARKS[w] && !sentWaves[w]) {
          sentWaves[w] = 1;
          P.sendBeacon(w, 'w' + w);
        }
      },
      onRunExit(waveNum) {
        if (!P.on || !runActive || exitSent) return;
        exitSent = true; runActive = false;
        P.sendBeacon(waveNum || 0, 'exit');
      }
    };
    window.addEventListener('pagehide', () => { try { P.onRunExit(game && game.wave); } catch (e) {} });
    if (P.hud) {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => P.showHud(true));
      else P.showHud(true);
    }
    try { window.__perf1 = P; } catch (e) {}
    return P;
  })();
  // ===== end [PERF1] 公共模块 =====

