  // ===== [PERF2] 桌面 60fps 专项优化（?perf2=0 一键退回 perf1）=====
  // 1) HITFX.backdrop 外框精确裁剪 + 场内跳过全屏黑底（大屏减少 90%–98.5% 无效像素填充）
  // 2) 像素面积预算封顶初始 DPR（220 万像素上限：手机保持 DPR=2，电脑 1440/1920 告别 5–8M 像素画布）
  // 3) HUD 脏检查 + 移除 loop() 每帧强制同步重排（LayoutCount 120+ → ≤2）+ 移除 .hud-center backdrop-filter
  // 4) 主画布 { alpha: false } + 大屏 HITFX 敏锐轻档
  const PERF2 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('perf2') !== '0' && g('perf1') !== '0';
    const wantAlpha = !on || g('gl') === '1';
    const MAX_PX = 2.2e6; // 约等效 1080p+ 像素预算（手机 390×844=33 万不受影响，仍保留 DPR=2）

    // HUD 元素与上次写入值缓存（零重复 DOM 写入）
    const hudC = { init: false };
    const dashC = { init: false };
    let lastHintOp = null, lastTopPx = -1, lastCoopHudAt = 0;

    // 计算当前屏幕中位于地表 [-halfArena+pad, +halfArena-pad] 之外的最多 4 条精确矩形条
    function outerRects(vw, vh, camX, camY, halfArena, pad) {
      const p = pad || 0;
      const ax0 = Math.floor(vw / 2 - camX - halfArena + p);
      const ay0 = Math.floor(vh / 2 - camY - halfArena + p);
      const ax1 = Math.ceil(vw / 2 - camX + halfArena - p);
      const ay1 = Math.ceil(vh / 2 - camY + halfArena - p);
      const out = [];
      if (ay0 > 0) out.push([0, 0, vw, Math.min(vh, ay0)]);
      if (ay1 < vh) out.push([0, Math.max(0, ay1), vw, vh - Math.max(0, ay1)]);
      const my0 = Math.max(0, ay0), my1 = Math.min(vh, ay1);
      if (my1 > my0) {
        if (ax0 > 0) out.push([0, my0, Math.min(vw, ax0), my1 - my0]);
        if (ax1 < vw) out.push([Math.max(0, ax1), my0, vw - Math.max(0, ax1), my1 - my0]);
      }
      return out;
    }

    const P2 = {
      VER: 'pf2-20261203',
      on,
      wantAlpha,
      MAX_PX,
      st: { clearSkip: 0, bdTrim: 0, hudSkip: 0, hudWrite: 0, coopSkip: 0, layoutSkip: 0 },
      budgetCap(rawDpr) {
        if (!P2.on) return rawDpr;
        const area = Math.max(1, (window.innerWidth || 800) * (window.innerHeight || 600));
        const b = Math.max(1, Math.min(2, Math.sqrt(MAX_PX / area)));
        return Math.min(rawDpr, Math.round(b * 100) / 100);
      },
      allowLowStep() {
        if (!P2.on) return false;
        return ((window.innerWidth || 0) * (window.innerHeight || 0)) > 1.2e6;
      },
      outerRects,
      clearOuter(c, vw, vh, camX, camY, halfArena) {
        if (!P2.on) { c.fillStyle = '#0c0a0f'; c.fillRect(0, 0, vw, vh); return; }
        const rects = outerRects(vw, vh, camX, camY, halfArena, 24);
        if (!rects.length) { P2.st.clearSkip++; return; }
        c.fillStyle = '#0c0a0f';
        for (let i = 0; i < rects.length; i++) {
          const r = rects[i];
          c.fillRect(r[0], r[1], r[2], r[3]);
        }
      },
      fillPatternOuter(c, pat, ox, oy, vw, vh, camX, camY, halfArena) {
        if (!P2.on) {
          c.save(); c.fillStyle = pat; c.translate(ox, oy); c.fillRect(0, 0, vw + 1024, vh + 1024); c.restore();
          return;
        }
        const rects = outerRects(vw, vh, camX, camY, halfArena, 24);
        if (!rects.length) { P2.st.bdTrim++; return; }
        c.save();
        c.fillStyle = pat;
        c.translate(ox, oy);
        for (let i = 0; i < rects.length; i++) {
          const r = rects[i];
          c.fillRect(r[0] - ox, r[1] - oy, r[2], r[3]);
        }
        c.restore();
        P2.st.bdTrim++;
      },
      updateHudFast(hpPct, hpTxt, xpPct, xpTxt, waveTxt, sec, urgent, mat, bag) {
        if (!hudC.init) {
          hudC.hpFill = document.getElementById('hpFill');
          hudC.hpText = document.getElementById('hpText');
          hudC.xpFill = document.getElementById('xpFill');
          hudC.xpText = document.getElementById('xpText');
          hudC.waveTitle = document.getElementById('waveTitle');
          hudC.waveTimer = document.getElementById('waveTimer');
          hudC.matText = document.getElementById('matText');
          hudC.bagPill = document.getElementById('bagPill');
          hudC.init = true;
        }
        let wrote = 0;
        const hpS = (hpPct / 100).toFixed(3);
        if (hudC.vHpW !== hpS) { hudC.vHpW = hpS; hudC.hpFill.style.transform = `scaleX(${hpS})`; wrote++; }
        if (hudC.vHpT !== hpTxt) { hudC.vHpT = hpTxt; hudC.hpText.textContent = hpTxt; wrote++; }
        const xpS = (xpPct / 100).toFixed(3);
        if (hudC.vXpW !== xpS) { hudC.vXpW = xpS; hudC.xpFill.style.transform = `scaleX(${xpS})`; wrote++; }
        if (hudC.vXpT !== xpTxt) { hudC.vXpT = xpTxt; hudC.xpText.textContent = xpTxt; wrote++; }
        if (hudC.vWv !== waveTxt) { hudC.vWv = waveTxt; hudC.waveTitle.textContent = waveTxt; wrote++; }
        if (hudC.vSec !== sec) { hudC.vSec = sec; hudC.waveTimer.textContent = sec; wrote++; }
        if (hudC.vUrg !== urgent) { hudC.vUrg = urgent; hudC.waveTimer.classList.toggle('urgent', urgent); wrote++; }
        if (hudC.vMat !== mat) { hudC.vMat = mat; hudC.matText.textContent = mat; wrote++; }
        if (hudC.vBag !== bag) {
          hudC.vBag = bag;
          if (bag > 0) { hudC.bagPill.style.display = 'inline-block'; hudC.bagPill.textContent = `存${bag}`; }
          else { hudC.bagPill.style.display = 'none'; }
          wrote++;
        }
        if (wrote) P2.st.hudWrite++; else P2.st.hudSkip++;
      },
      updateDashFast(arcOff, cooling, lblTxt) {
        if (!dashC.init) {
          dashC.btn = document.getElementById('dashBtn');
          dashC.arc = document.getElementById('dashCdArc');
          dashC.lbl = document.getElementById('dashLabel');
          dashC.init = !!(dashC.btn && dashC.arc && dashC.lbl);
          if (!dashC.init) return false;
        }
        if (dashC.vOff !== arcOff) { dashC.vOff = arcOff; dashC.arc.style.strokeDashoffset = arcOff; }
        if (dashC.vCool !== cooling) { dashC.vCool = cooling; dashC.btn.classList.toggle('cooling', cooling); }
        if (dashC.vLbl !== lblTxt) { dashC.vLbl = lblTxt; dashC.lbl.textContent = lblTxt; }
        return true;
      },
      setHintOpacity(hintEl, op) {
        if (!P2.on) { hintEl.style.opacity = op; return false; }
        if (lastHintOp === op) return false;
        const becameVisible = lastHintOp !== '1' && op === '1';
        lastHintOp = op;
        hintEl.style.opacity = op;
        return becameVisible;
      },
      applyTopBanner(toast, hint, topPx) {
        if (P2.on && topPx === lastTopPx) { P2.st.layoutSkip++; return; }
        lastTopPx = topPx;
        toast.style.top = topPx + 'px';
        hint.style.top = topPx + 'px';
        hint.style.bottom = 'auto';
      },
      coopHudShouldSkip(force) {
        if (!P2.on || force) return false;
        const now = performance.now();
        if (now - lastCoopHudAt < 100) { P2.st.coopSkip++; return true; }
        lastCoopHudAt = now;
        return false;
      },
      resetLayoutCache() { lastTopPx = -1; lastCoopHudAt = 0; }
    };
    if (P2.on) {
      try {
        const s = document.createElement('style');
        s.id = 'perf2Css';
        s.textContent = '.hud-center{backdrop-filter:none!important;background:rgba(15,18,28,0.90)!important;}'
          + '#hpFill,#xpFill{width:100%!important;transform-origin:left center;transition:transform 0.12s ease-out!important;will-change:transform;}'
          + '.hud-center,.bar-wrap,.mat-pill{contain:layout style;}';
        document.head.appendChild(s);
      } catch (e) {}
    }
    try { window.__perf2 = P2; } catch (e) {}
    return P2;
  })();
  // ===== end [PERF2] 公共模块 =====

