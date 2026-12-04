  /* ===== [THEME1] 通用节日主题框架（冬季默认 12/1–2/28，支持 ?theme=winter|off、设置开关、version.json 远程开关） ===== */
  const THEME1 = (function () {
    const OFF_KEY = 'tudou_theme_off';
    const qs = location.search || '';
    const mQs = qs.match(/(?:^|[?&])theme=(winter|off)(?:&|$)/i);
    const urlMode = mQs ? mQs[1].toLowerCase() : null;
    let remoteTheme = null;
    let current = 'off';
    let canvas = null, c2d = null, sprite = null;
    let flakes = [], bursts = [];
    let rafId = 0, lastTs = 0, ticks = 0, flurryLeft = 0;
    let origEmblemSrc = null, emblemApplied = false;

    function isReducedMotion() {
      try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
    }
    function isLowQuality() {
      try { return !!(typeof GFXM4 !== 'undefined' && GFXM4.Q2 && GFXM4.Q2.tier === 'low'); } catch (e) { return false; }
    }
    function isUserOff() {
      try { return localStorage.getItem(OFF_KEY) === '1'; } catch (e) { return false; }
    }
    function isWinterByBeijingDate() {
      const nowMs = (typeof window.__THEME1_NOW === 'number') ? window.__THEME1_NOW : Date.now();
      const bj = new Date(nowMs + 8 * 3600 * 1000);
      const m = bj.getUTCMonth() + 1; // 1..12
      const d = bj.getUTCDate();
      return m === 12 || m === 1 || (m === 2 && d <= 28);
    }

    function resolveTheme() {
      if (urlMode) return urlMode;
      if (isUserOff()) return 'off';
      if (remoteTheme === 'winter' || remoteTheme === 'off') return remoteTheme;
      return isWinterByBeijingDate() ? 'winter' : 'off';
    }

    function makeSnowSprite() {
      if (sprite) return sprite;
      const sc = document.createElement('canvas');
      sc.width = 16; sc.height = 16;
      const g = sc.getContext('2d');
      const gr = g.createRadialGradient(8, 8, 1, 8, 8, 7.5);
      gr.addColorStop(0, 'rgba(248,251,255,0.95)');
      gr.addColorStop(0.55, 'rgba(185,220,245,0.65)');
      gr.addColorStop(1, 'rgba(185,220,245,0)');
      g.fillStyle = gr; g.fillRect(0, 0, 16, 16);
      sprite = sc;
      return sprite;
    }

    function ensureDom() {
      const to = document.getElementById('titleOverlay');
      if (!to) return;
      const card = to.querySelector('.screen-card');
      if (card && !document.getElementById('theme1Lights')) {
        const lg = document.createElement('div');
        lg.id = 'theme1Lights';
        lg.setAttribute('aria-hidden', 'true');
        let bhtml = '';
        for (let i = 0; i < 12; i++) bhtml += `<span class="th1-bulb c${i % 4}"></span>`;
        lg.innerHTML = bhtml;
        card.insertBefore(lg, card.firstChild);
      }
      const sub = to.querySelector('.hero-sub');
      if (sub && !document.getElementById('theme1Ribbon')) {
        const rb = document.createElement('div');
        rb.id = 'theme1Ribbon';
        rb.textContent = '冬季限定 · 雪地行动';
        sub.insertAdjacentElement('afterend', rb);
      }
      if (!canvas) {
        canvas = document.createElement('canvas');
        canvas.id = 'theme1Snow';
        canvas.setAttribute('aria-hidden', 'true');
        to.appendChild(canvas);
        c2d = canvas.getContext('2d');
      }
    }

    function applyEmblem(enable) {
      const imgs = document.querySelectorAll('#titleOverlay .hero-emblem');
      if (!imgs.length) return;
      imgs.forEach(img => {
        if (origEmblemSrc == null) origEmblemSrc = img.getAttribute('src') || '';
        if (enable) {
          const want = (window.devicePixelRatio || 1) > 1.2 ? 'theme/winter/emblem_winter@2x.webp' : 'theme/winter/emblem_winter@1x.webp';
          if (img.getAttribute('src') !== want) {
            img.onerror = () => { img.onerror = null; if (origEmblemSrc) img.src = origEmblemSrc; img.classList.remove('th1-winter'); };
            img.src = want;
          }
          img.classList.add('th1-winter');
          emblemApplied = true;
        } else {
          if (origEmblemSrc && img.getAttribute('src') !== origEmblemSrc) img.src = origEmblemSrc;
          img.classList.remove('th1-winter');
          emblemApplied = false;
        }
      });
    }

    function seedFlakes() {
      const w = window.innerWidth || 390, h = window.innerHeight || 844;
      if (canvas) { canvas.width = w; canvas.height = h; }
      const area = w * h;
      let target = Math.max(36, Math.min(164, Math.round(area / 6000)));
      if (isLowQuality()) target = Math.max(18, Math.round(target * 0.5));
      flakes = [];
      for (let i = 0; i < target; i++) {
        const fg = i < target * 0.35;
        flakes.push({
          x: Math.random() * w, y: Math.random() * h,
          r: fg ? 7 : 3.6, vy: fg ? (40 + Math.random() * 14) : (18 + Math.random() * 10),
          ph: Math.random() * Math.PI * 2, amp: fg ? 18 : 9, a: fg ? 0.88 : 0.55
        });
      }
      flurryLeft = isLowQuality() ? 0 : 0.8;
    }

    function spawnSnowBurst(x, y) {
      if (current !== 'winter' || isReducedMotion() || !canvas || !canvas.classList.contains('active')) return;
      for (let i = 0; i < 8; i++) {
        bursts.push({
          x: x + (Math.random() - 0.5) * 44, y: y - 4,
          vx: (Math.random() - 0.5) * 48, vy: 35 + Math.random() * 65,
          life: 0.42, maxLife: 0.42, r: 4 + Math.random() * 3
        });
      }
    }

    function shouldAnimate() {
      if (current !== 'winter' || isReducedMotion() || document.hidden) return false;
      const to = document.getElementById('titleOverlay');
      return !!(to && to.classList.contains('active'));
    }

    function stopSnow() {
      if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
      if (canvas) canvas.classList.remove('active');
    }

    function frame(now) {
      rafId = 0;
      if (!shouldAnimate()) { stopSnow(); return; }
      if (lastTs && (now - lastTs) < 31) { rafId = requestAnimationFrame(frame); return; } // 限制 30fps
      const dt = Math.min(0.08, lastTs ? (now - lastTs) / 1000 : 0.033);
      lastTs = now;
      ticks++;
      const w = canvas.width, h = canvas.height;
      c2d.clearRect(0, 0, w, h);
      const sp = makeSnowSprite();
      const mult = flurryLeft > 0 ? 1.85 : 1;
      if (flurryLeft > 0) flurryLeft = Math.max(0, flurryLeft - dt);
      for (let i = 0; i < flakes.length; i++) {
        const f = flakes[i];
        f.ph += dt * 1.4;
        f.y += f.vy * mult * dt;
        f.x += Math.sin(f.ph) * f.amp * dt;
        if (f.y > h + 10) { f.y = -10; f.x = Math.random() * w; }
        if (f.x < -10) f.x = w + 10; else if (f.x > w + 10) f.x = -10;
        c2d.globalAlpha = f.a;
        const d = f.r * 2;
        c2d.drawImage(sp, f.x - f.r, f.y - f.r, d, d);
      }
      for (let i = bursts.length - 1; i >= 0; i--) {
        const b = bursts[i];
        b.life -= dt;
        if (b.life <= 0) { bursts.splice(i, 1); continue; }
        b.x += b.vx * dt; b.y += b.vy * dt; b.vy += 120 * dt;
        c2d.globalAlpha = b.life / b.maxLife;
        c2d.drawImage(sp, b.x - b.r, b.y - b.r, b.r * 2, b.r * 2);
      }
      c2d.globalAlpha = 1;
      rafId = requestAnimationFrame(frame);
    }

    function syncAnim() {
      if (shouldAnimate()) {
        if (!flakes.length) seedFlakes();
        if (canvas) canvas.classList.add('active');
        if (!rafId) { lastTs = 0; rafId = requestAnimationFrame(frame); }
      } else {
        stopSnow();
      }
    }

    function syncSettingsBtn() {
      const btn = document.getElementById('paThemeBtn');
      if (!btn) return;
      btn.textContent = isUserOff() ? '节日装扮：关' : '节日装扮：开';
    }

    function apply() {
      const next = resolveTheme();
      current = next;
      if (next === 'winter') {
        ensureDom();
        document.documentElement.setAttribute('data-theme', 'winter');
        applyEmblem(true);
        syncAnim();
      } else {
        document.documentElement.removeAttribute('data-theme');
        applyEmblem(false);
        stopSnow();
      }
      syncSettingsBtn();
    }

    function init() {
      const btn = document.getElementById('paThemeBtn');
      if (btn) {
        btn.addEventListener('click', () => {
          const nextOff = !isUserOff();
          try { if (nextOff) localStorage.setItem(OFF_KEY, '1'); else localStorage.removeItem(OFF_KEY); } catch (e) {}
          apply();
        });
      }
      const to = document.getElementById('titleOverlay');
      if (to) {
        to.addEventListener('pointerdown', ev => {
          const b = ev.target && ev.target.closest ? ev.target.closest('button') : null;
          if (b) { const rc = b.getBoundingClientRect(); spawnSnowBurst(rc.left + rc.width * 0.5, rc.top + 4); }
        }, { passive: true });
        new MutationObserver(() => syncAnim()).observe(to, { attributes: true, attributeFilter: ['class'] });
      }
      document.addEventListener('visibilitychange', () => syncAnim());
      window.addEventListener('resize', () => { if (current === 'winter') seedFlakes(); });
      apply();
    }

    window.addEventListener('DOMContentLoaded', () => setTimeout(init, 150));
    const api = {
      get active() { return current; },
      get ticks() { return ticks; },
      get flakeCount() { return flakes.length; },
      get emblemApplied() { return emblemApplied; },
      apply,
      applyRemote(th) { if (th === 'winter' || th === 'off') { remoteTheme = th; apply(); } },
      syncAnim,
      resolveTheme
    };
    window.__theme1 = api;
    return api;
  })();
  /* ===== end [THEME1] ===== */
