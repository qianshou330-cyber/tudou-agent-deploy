  /* ===== [TA1] 土豆特工专属艺术字定向包装与数字字体预热（?nota=1 一键关） ===== */
  const TA1 = (function () {
    const on = !/(?:^|[?&])nota=1(?:&|$)/.test(location.search || '');
    let fontReady = false;
    if (on) {
      document.documentElement.classList.add('ta');
      try {
        if (document.fonts && document.fonts.load) {
          document.fonts.load('900 18px "TANum"').then(() => { fontReady = true; }).catch(() => {});
        }
      } catch (e) {}
    }

    function wrapEl(el, variant) {
      if (!on || !el) return;
      const existing = el.querySelector('.ta-hero');
      if (existing) {
        const cur = existing.textContent.trim();
        if (existing.getAttribute('data-text') !== cur) existing.setAttribute('data-text', cur);
        return;
      }
      const fullTxt = (el.textContent || '').trim();
      if (fullTxt && !el.getAttribute('aria-label')) el.setAttribute('aria-label', fullTxt);
      for (const n of Array.from(el.childNodes)) {
        if (n.nodeType === 3 && n.nodeValue && n.nodeValue.trim()) {
          const t = n.nodeValue.replace(/^\s+|\s+$/g, '');
          const s = document.createElement('span');
          s.className = 'ta-hero' + (variant ? (' ta-' + variant) : '');
          s.textContent = t;
          s.setAttribute('data-text', t);
          s.setAttribute('aria-hidden', 'true');
          n.replaceWith(s);
        }
      }
    }

    function refreshTitles() {
      if (!on) return;
      const shopMain = document.querySelector('#shopTitle .sd-title-main');
      if (shopMain) wrapEl(shopMain, '');
      const ids = [
        ['levelUpTitle', ''], ['crateModalTitle', ''], ['pauseModalTitle', 'white'],
        ['endTitle', ''], ['lobbyTitle', ''], ['paTTitle', '']
      ];
      for (const [id, v] of ids) {
        const el = document.getElementById(id);
        if (el) {
          const isVic = (id === 'endTitle' && /通关|胜利/.test(el.textContent || ''));
          wrapEl(el, isVic ? 'green' : v);
        }
      }
      document.querySelectorAll('.pn-plaque, .m6-wood-title').forEach(el => wrapEl(el, ''));
    }

    function isNumDamage(s) {
      return /^[-+!0-9.,%×x]+$/.test(String(s || '').trim());
    }

    function floatFont(sz, raw) {
      if (on && fontReady && isNumDamage(raw)) {
        return `900 ${sz}px "TANum", PotatoSans, "PingFang SC", sans-serif`;
      }
      return `900 ${sz}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`;
    }

    window.addEventListener('DOMContentLoaded', () => setTimeout(refreshTitles, 120));
    const api = {
      on,
      get fontReady() { return fontReady; },
      wrap: wrapEl,
      refreshTitles,
      floatFont
    };
    window.__ta1 = api;
    return api;
  })();
  /* ===== end [TA1] ===== */
