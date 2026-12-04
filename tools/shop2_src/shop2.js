  /* ===== [SHOP2] 商店改版展示后处理与手机常驻属性面板自适应（?shop2=0 一键关） ===== */
  const SHOP2 = (function () {
    const on = !/(?:^|[?&])shop2=0(?:&|$)/.test(location.search || '');
    if (on) document.documentElement.classList.add('shop2');

    function fitStats() {
      if (!on) return;
      const ov = document.getElementById('shopOverlay');
      if (!ov || !ov.classList.contains('active')) return;
      const html = document.documentElement;
      const isMobile = window.innerWidth <= 639;
      if (!isMobile || window.innerHeight < 760) {
        html.classList.remove('sp-pin-stats');
        return;
      }
      const card = document.querySelector('#shopOverlay .screen-card');
      const foot = document.querySelector('#shopOverlay .shop-footer');
      const bag = document.getElementById('ownedItemsRow');
      const slots = document.getElementById('weaponSlots');
      if (!card || !foot) return;
      // 先临时撤下常驻，测量底部实际剩余空白（优先用不受 cardSpringIn transform 缩放影响的 offsetTop/offsetHeight）
      html.classList.remove('sp-pin-stats');
      const refEl = (bag && bag.children.length) ? bag : slots;
      if (!refEl || card.offsetHeight < 100) return;
      let freeH = 0;
      if (foot.offsetParent && foot.offsetParent === refEl.offsetParent) {
        freeH = foot.offsetTop - (refEl.offsetTop + refEl.offsetHeight);
      } else {
        freeH = foot.getBoundingClientRect().top - refEl.getBoundingClientRect().bottom;
      }
      if (freeH >= 96) html.classList.add('sp-pin-stats');
    }

    function cleanTextNodes(el, fn) {
      if (!el) return;
      el.childNodes.forEach(n => {
        if (n.nodeType === 3) n.nodeValue = fn(n.nodeValue);
      });
    }

    function post() {
      if (!on) return;
      const grid = document.getElementById('shopGrid');
      if (!grid) return;
      // 1. 直接基于 getActiveSynergies() 计算套装凑齐（hot）与推进（warm）
      const synMap = {};
      try {
        if (typeof getActiveSynergies === 'function') {
          for (const sy of getActiveSynergies()) {
            const nextReq = sy.count < 2 ? 2 : (sy.count < 4 ? 4 : 6);
            synMap[sy.tag] = [sy.count, nextReq];
          }
        }
      } catch (e) {}

      grid.querySelectorAll('.shop-item').forEach(it => {
        it.querySelectorAll('.syn-tag').forEach(t => {
          const c = synMap[(t.textContent || '').trim()];
          if (!c) return;
          if (c[0] + 1 >= c[1]) t.classList.add('hot');
          else t.classList.add('warm');
        });
        const d = it.querySelector('.shop-desc');
        if (d && !d.dataset.sp2) {
          d.dataset.sp2 = '1';
          d.innerHTML = d.innerHTML
            .replace(/([+＋]\s?\d+(?:\.\d+)?%?)/g, '<b class="up">$1</b>')
            .replace(/([-－−]\s?\d+(?:\.\d+)?%?)/g, '<b class="dn">$1</b>');
        }
        const lk = it.querySelector('.lock-btn');
        it.classList.toggle('is-locked', !!(lk && lk.classList.contains('locked')));
      });

      // 2. 只改纯文本节点，去掉多余括号（绝不破坏 <img> 属性）
      cleanTextNodes(document.getElementById('shopRerollBtn'),
        s => s.replace(/刷新\s*\(/g, '刷新 ').replace(/\)\s*$/g, ''));
      document.querySelectorAll('#shopOverlay .section-label > span:first-child').forEach(s => {
        cleanTextNodes(s, t => t.replace(/\(\s*/g, '').replace(/\s*\)/g, '').replace(/\s*\/\s*6/g, ' / 6'));
      });

      // 3. 标记特工属性 0 值与负值
      document.querySelectorAll('#statsDrawer .stat-cell').forEach(c => {
        const v = (c.lastElementChild && c.lastElementChild.textContent || '').trim();
        const n = parseFloat(v);
        c.classList.toggle('z', n === 0);
        c.classList.toggle('neg', n < 0);
      });

      requestAnimationFrame(() => { fitStats(); setTimeout(fitStats, 120); setTimeout(fitStats, 340); });
    }

    window.addEventListener('resize', () => setTimeout(fitStats, 80));
    try { if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => setTimeout(fitStats, 40)); } catch (e) {}
    const api = { on, post, fitStats };
    window.__shop2 = api;
    return api;
  })();
  /* ===== end [SHOP2] ===== */
