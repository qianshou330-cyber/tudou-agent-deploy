  // ===== [LOBBYFLOW] A 步：大厅 HOME / 选角页 SELECT / 设置半屏 / 返回栈（design_lobby_flow/PLAN.md §3.2 §6 §7） =====
  // 只管界面：#titleOverlay 的 data-view（home|select）与 data-sheet（''|settings|mode）。state 始终是 'title'，不新增 overlay，不改 setOverlay 的 id 列表。
  // 不碰联机网络逻辑 / 消息 / 存档字段（减少动态复用 tudou_agent_reduce_motion 与暂停菜单同一按钮逻辑）。
  // 返回栈：非根界面时保证当前历史条目上有 1 条 guard；按返回（popstate）= 退一层，若仍非根再补 guard；回到大厅根时 history.back() 吃掉 guard，
  // 所以大厅根不拦截（再按返回就是浏览器默认离开页面），也不会死循环。保留 URL（含 ?room=），不改 hash。
  try {
    (function lobbyflowInit() {
      const ov = document.getElementById('titleOverlay');
      if (!ov) return;
      const $ = id => document.getElementById(id);
      const lsGet = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
      const LFlog = [];
      const note = (ev, o) => { try { LFlog.push(Object.assign({ ev, t: Math.round(performance.now()) }, o || {})); if (LFlog.length > 200) LFlog.shift(); } catch (e) {} };
      const ui = { view: 'home', sheet: '', intent: { kind: 'single', code: '' } };
      if (!ov.dataset.view) ov.dataset.view = 'home';
      if (ov.dataset.sheet == null) ov.dataset.sheet = '';

      // ---------- 视图 ----------
      function setView(v, why) {
        if (v !== 'home' && v !== 'select') v = 'home';
        const from = ov.dataset.view;
        ui.view = v; ov.dataset.view = v;
        ov.classList.toggle('lf-sel', v === 'select');   // 触发 ANIMFW 已有的 #titleOverlay class 观察器 → kick()（不改 ANIMFW）
        if (v === 'select') paintSelect(); else paintHome();
        if (from !== v) note('view', { from, to: v, why: why || '' });
        schedSync();
      }
      function setSheet(s, why) {
        if (s !== 'settings' && s !== 'mode') s = '';
        const from = ov.dataset.sheet || '';
        ui.sheet = s; ov.dataset.sheet = s;
        if (s === 'settings') { syncReduce(); }
        if (from !== s) note('sheet', { from, to: s, why: why || '' });
        schedSync();
      }
      function tutForced() { try { return sessionStorage.getItem('forceTutorialOnce') === '1'; } catch (e) { return false; } }
      function newbieTut() { try { return !tutIsVeteran() && tutShouldRunCombat(); } catch (e) { return false; } }
      function paintHome() {
        const b = $('lfTutBadge'); if (b) b.hidden = !newbieTut();
      }
      function paintSelect() {
        const lab = $('lfModeLabel'); if (lab) lab.textContent = '单人游玩';
        const tag = $('lfModeTag'), tx = $('lfModeTagText'), x = $('lfTagClearBtn');
        if (!tag || !tx) return;
        let q = null; try { q = tutQuery(); } catch (e) {}
        if (q !== 'off' && tutForced()) { tag.hidden = false; tag.classList.add('is-replay'); tx.textContent = '本局重玩教学'; if (x) x.hidden = false; }
        else {
          let run = false; try { run = tutShouldRunCombat(); } catch (e) {}
          tag.classList.remove('is-replay'); if (x) x.hidden = true;
          if (run) { tag.hidden = false; tx.textContent = '含新手教学（可跳过）'; } else { tag.hidden = true; tx.textContent = ''; }
        }
        paintHead();
      }
      function paintHead() {
        const el = $('lfSelHead'); if (!el) return;
        const ch = CHARACTERS.find(c => c.id === selectedCharId); if (!ch) { el.innerHTML = ''; return; }
        let url = ''; try { url = HAND_DRAWN_URLS['hero_' + ch.id] || getCharPortraitDataURL(ch.id); } catch (e) {}
        let lv = 1, unl = true; try { lv = cb1M(ch.id).lv; unl = cb1Unlocked(ch.id); } catch (e) {}
        let rec = false; try { rec = ch.id === 'balanced' && !tutIsVeteran(); } catch (e) {}
        const w = (WEAPONS[ch.weapon] || {}).name || '';
        el.innerHTML = `<img src="${url}" alt=""><div><div class="lf-sel-name">${ch.name}${rec ? '<span class="tut-rec">推荐</span>' : ''}</div><div class="lf-sel-sub">${unl ? 'Lv.' + lv + ' 熟练度' : '未解锁'} · ${w}</div></div>`;
      }
      renderCharacterSelect = (function (orig) { return function () { const r = orig.apply(this, arguments); try { if (ov.dataset.view === 'select') paintHead(); } catch (e) {} return r; }; })(renderCharacterSelect);

      // ---------- 减少动态（Q9：同一个 tudou_agent_reduce_motion，复用暂停菜单按钮的切换逻辑） ----------
      function syncReduce() {
        const on = lsGet(MOTION_KEY) === '1';
        const b = $('lfReduceBtn'); if (b) b.textContent = '减少动态：' + (on ? '已开启' : '已关闭');
        document.documentElement.classList.toggle('lf-rm', on);
      }
      syncReduce();

      // ---------- 按钮 ----------
      const on = (id, fn) => { const el = $(id); if (el) el.addEventListener('click', fn); };
      on('singleBtn', () => { try { SFX.init(); } catch (e) {} ui.intent = { kind: 'single', code: '' }; setSheet(''); setView('select', 'single'); focusLater('startBtn'); });
      on('lfBackBtn', () => { try { SFX.init(); } catch (e) {} setView('home', 'back_btn'); focusLater('singleBtn'); });
      on('lfSettingsBtn', () => { try { SFX.init(); } catch (e) {} setSheet('settings', 'btn'); focusLater('paTitleSoundBtn'); });
      on('lfSheetCloseBtn', () => { setSheet('', 'close_btn'); focusLater('lfSettingsBtn'); });
      ov.querySelectorAll('[data-lf-close]').forEach(m => m.addEventListener('click', () => setSheet('', 'mask')));
      on('lfReduceBtn', () => {
        const rb = $('pauseReduceBtn');
        if (rb) rb.click();
        else { const o = lsGet(MOTION_KEY) === '1'; try { localStorage.setItem(MOTION_KEY, o ? '0' : '1'); } catch (e) {} }
        syncReduce();
      });
      // 重玩教学（Q5）：原处理（写 forceTutorialOnce + 提示）照旧，之后跳到选角页（单人）并显示「本局重玩教学 ✕」
      on('tutReplayBtn', () => { ui.intent = { kind: 'single', code: '' }; setSheet('', 'replay'); setView('select', 'replay'); });
      on('lfTagClearBtn', () => { try { sessionStorage.removeItem('forceTutorialOnce'); } catch (e) {} try { showToast('已取消本局重玩教学'); } catch (e) {} paintSelect(); });
      // 暂停「返回选角界面」/ 结算「更换土豆特工」：单人 → 选角页（单人），联机 → 大厅（P5 真正离房、文案改动属于 B 步）
      let wasCoop = false;
      document.addEventListener('click', e => { const t = e.target && e.target.closest && e.target.closest('#quitBtn,#backTitleBtn'); if (t) { try { wasCoop = isCoopMode(); } catch (err) { wasCoop = false; } } }, true);
      ['quitBtn', 'backTitleBtn'].forEach(id => on(id, () => { setSheet('', id); setView(wasCoop ? 'home' : 'select', id); }));
      function focusLater(id) { setTimeout(() => { try { if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return; const el = $(id); if (el && el.offsetParent) el.focus({ preventScroll: true }); } catch (e) {} }, 30); }

      // ---------- 上层弹层（都不在 setOverlay 里） ----------
      const isOn = (id, cls) => { const el = $(id); return !!(el && el.classList.contains(cls)); };
      function topLayer() {
        if (isOn('saveImgLayer', 'on')) return 'saveimg';
        if (isOn('paSettingsOverlay', 'active')) return 'sound';
        if (isOn('lbOverlay', 'on')) return 'lb';
        if (isOn('cb1TaskOv', 'on')) return 'tasks';
        return '';
      }
      function introOn() { try { const I = window.__TITLEFX_INTRO; return !!(I && I.state === 'playing'); } catch (e) { return false; } }
      function isRoot() {
        let st = ''; try { st = state; } catch (e) {}
        if (st !== 'title') return false;
        if (!ov.classList.contains('active')) return false;
        if (ov.dataset.view !== 'home' || ov.dataset.sheet) return false;
        if (topLayer()) return false;
        return true;
      }

      // ---------- 返回一层（popstate / Esc 共用） ----------
      let shopTip = false;
      function backOne(src) {
        const L = topLayer();
        if (L === 'saveimg') { const c = document.querySelector('#saveImgLayer .sil-close'); if (c) c.click(); return 'saveimg'; }
        if (L === 'sound') { const c = $('paTCloseBtn'); if (c) c.click(); return 'sound'; }
        if (L === 'lb') {   // 城市榜内部先退一层（与面板自带「返回」同一处理，含 cityfix），没有返回键就直接关
          const bk = document.querySelector('#lbCard [data-act="back"]');
          if (bk) bk.click(); else { const o = $('lbOverlay'); if (o) o.classList.remove('on'); try { lbPaintEntry(); } catch (e) {} }
          return 'lb';
        }
        if (L === 'tasks') { const c = document.querySelector('#cb1TaskOv #cb1TaskClose'); if (c) c.click(); else { const o = $('cb1TaskOv'); if (o) o.classList.remove('on'); } return 'tasks'; }
        let st = ''; try { st = state; } catch (e) {}
        if (st === 'playing' || st === 'paused') { try { togglePause(); } catch (e) {} return st === 'playing' ? 'pause' : 'resume'; }
        if (st === 'shop' || st === 'levelup' || st === 'crate') { if (!shopTip) { shopTip = true; try { showToast(st === 'shop' ? '购物中，请先点开波' : '请先完成本次选择'); } catch (e) {} } return 'ignore_' + st; }
        if (st === 'gameover' || st === 'victory') {
          const br = $('backRoomBtn');
          let coop = false; try { coop = isCoopMode(); } catch (e) {}
          if (coop) { if (br && br.style.display !== 'none') { br.click(); return 'end_room'; } return 'end_stay'; }
          const bt = $('backTitleBtn'); if (bt) bt.click(); return 'end_select';
        }
        if (isOn('guideOverlay', 'active')) { const c = $('guideCloseBtn'); if (c) c.click(); return 'guide'; }
        if (isOn('lobbyOverlay', 'active')) {
          const ent = $('lobbyEntryView');
          if (ent && ent.style.display !== 'none') { const c = $('lobbyBackBtn'); if (c) c.click(); return 'lobby_entry'; }
          try { showToast('在房间里请点「退出房间」离开'); } catch (e) {}   // 房间页返回 + 退出确认属于 B 步（§6），A 步不擅自断开
          return 'room_stay';
        }
        if (ov.classList.contains('active')) {
          if (ov.dataset.sheet) { setSheet('', src); return 'sheet'; }
          if (ov.dataset.view === 'select') { setView('home', src); return 'select'; }
        }
        return '';
      }

      // ---------- History API ----------
      const H = { ok: !!(window.history && history.pushState), backing: false, pend: false, pushes: 0, pops: 0 };
      const hasGuard = () => { try { return !!(history.state && history.state.lfGuard); } catch (e) { return false; } };
      function sync() {
        H.pend = false;
        if (!H.ok || H.backing) return;
        const root = isRoot();
        try {
          if (!root && !hasGuard()) { history.pushState({ lfGuard: 1 }, ''); H.pushes++; }
          else if (root && hasGuard()) { H.backing = true; history.back(); }
        } catch (e) {}
      }
      function schedSync() { if (!H.pend) { H.pend = true; setTimeout(sync, 0); } }
      window.addEventListener('popstate', () => {
        H.pops++;
        if (H.backing) { H.backing = false; note('pop_self'); schedSync(); return; }
        if (hasGuard()) { schedSync(); return; }        // 前进键回到 guard：不动
        if (introOn()) { schedSync(); return; }
        const r = backOne('popstate'); note('back', { src: 'popstate', r });
        schedSync();
      });
      // 状态变化（开局 / 暂停 / 结算 / 弹层开关）统一兜底同步
      const mo = new MutationObserver(schedSync);
      ['titleOverlay', 'guideOverlay', 'lobbyOverlay', 'pauseOverlay', 'endOverlay', 'shopOverlay', 'levelUpOverlay', 'crateOverlay', 'paSettingsOverlay', 'lbOverlay'].forEach(id => { const el = $(id); if (el) mo.observe(el, { attributes: true, attributeFilter: ['class'] }); });
      new MutationObserver(() => { const t = $('cb1TaskOv'); if (t && !t._lfObs) { t._lfObs = 1; mo.observe(t, { attributes: true, attributeFilter: ['class'] }); } const s = $('saveImgLayer'); if (s && !s._lfObs) { s._lfObs = 1; mo.observe(s, { attributes: true, attributeFilter: ['class'] }); } }).observe(document.body, { childList: true });
      let lastSt = null;
      setInterval(() => { let st = ''; try { st = state; } catch (e) {} if (st !== lastSt) { lastSt = st; schedSync(); if (st === 'title') { if (ov.dataset.view === 'select') paintSelect(); else paintHome(); } } }, 300);

      // ---------- 按钮里的图片防拖（电脑鼠标按住按钮移动 >4px 后松手，<img> 被当拖拽会吞掉 click）----------
      // 范围只限 #titleOverlay / #lbOverlay 里 button 和 .char-card 内的 img；只关「图片拖拽」，不改 touch-action / overflow，角色条的触屏横滑不受影响。
      const NODRAG = '#titleOverlay button img, #titleOverlay .char-card img, #lbOverlay button img';
      const noDrag = () => { document.querySelectorAll(NODRAG).forEach(im => { if (im.getAttribute('draggable') !== 'false') im.setAttribute('draggable', 'false'); }); };
      let ndT = 0; const ndMo = new MutationObserver(() => { if (!ndT) ndT = requestAnimationFrame(() => { ndT = 0; noDrag(); }); });
      ['titleOverlay', 'lbOverlay'].forEach(id => { const el = $(id); if (el) ndMo.observe(el, { childList: true, subtree: true }); });
      noDrag();

      // ---------- 键盘（Q8 / §7.4）：只在标题层激活、无弹层、焦点不在输入框时；输入房号时全部屏蔽 ----------
      window.addEventListener('keydown', e => {
        let st = ''; try { st = state; } catch (err) {}
        if (st !== 'title' || introOn() || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
        const ae = document.activeElement;
        const typing = ae && (ae.tagName === 'INPUT' || ae.tagName === 'TEXTAREA' || ae.tagName === 'SELECT' || ae.isContentEditable);
        if (typing) return;
        if (e.code === 'Escape') {
          if (isOn('paSettingsOverlay', 'active') || isOn('saveImgLayer', 'on')) return;   // 它们自带 Esc 处理
          const r = backOne('esc');
          if (!r && isRoot()) { setSheet('settings', 'esc'); focusLater('paTitleSoundBtn'); }
          note('back', { src: 'esc', r: r || 'open_settings' });
          return;
        }
        if (!ov.classList.contains('active') || topLayer() || ov.dataset.sheet) return;
        const k = e.code;
        if (ov.dataset.view === 'home') {
          if (k === 'Digit1' || k === 'Numpad1') { e.preventDefault(); $('singleBtn').click(); }
          else if (k === 'Digit2' || k === 'Numpad2') { e.preventDefault(); $('openLobbyBtn').click(); }
          else if (k === 'KeyT') { const b = $('cb1TaskBtn'); if (b) { e.preventDefault(); b.click(); } }
          else if (k === 'KeyC') { const b = $('lbEntry'); if (b) { e.preventDefault(); b.click(); } }
          return;
        }
        if (ov.dataset.view === 'select') {
          const isBtn = ae && ae !== document.body && (ae.tagName === 'BUTTON' || ae.tagName === 'A');
          const dirs = { ArrowLeft: -1, KeyA: -1, ArrowRight: 1, KeyD: 1, ArrowUp: -3, KeyW: -3, ArrowDown: 3, KeyS: 3 };
          if (k in dirs) {
            const n = CHARACTERS.length; let i = CHARACTERS.findIndex(c => c.id === selectedCharId); if (i < 0) i = 0;
            let d = dirs[k];
            if (Math.abs(d) === 3 && window.matchMedia('(max-width: 639px)').matches) d = d > 0 ? 1 : -1;   // 手机角色条是一行
            if (Math.abs(d) === 3 && window.matchMedia('(max-width: 926px) and (max-height: 500px)').matches) d = d > 0 ? 5 : -5;
            const j = Math.max(0, Math.min(n - 1, i + d));
            if (j !== i) { const c = document.querySelectorAll('#charGrid .char-card')[j]; if (c) c.click(); }
            e.preventDefault(); return;
          }
          if (k === 'Digit1' || k === 'Digit2' || k === 'Digit3' || k === 'Numpad1' || k === 'Numpad2' || k === 'Numpad3') {
            const dv = Number(k.slice(-1)) - 1; const b = document.querySelector(`#diffRow .diff-btn[data-diff="${dv}"]`);
            if (b && b.offsetParent) { e.preventDefault(); b.click(); }
            return;
          }
          if ((k === 'Enter' || k === 'NumpadEnter') && !isBtn) { e.preventDefault(); $('startBtn').click(); }
        }
      });

      paintHome();
      schedSync();
      try { Object.defineProperty(window, '__lobbyflow', { configurable: true, get() { return { ui: JSON.parse(JSON.stringify(ui)), view: ov.dataset.view, sheet: ov.dataset.sheet, root: isRoot(), guard: hasGuard(), top: topLayer(), H: Object.assign({}, H), log: LFlog.slice(), setView, setSheet, backOne }; } }); } catch (e) {}
    })();
  } catch (e) { console.warn('lobbyflow init', e); }
  // ===== end [LOBBYFLOW] =====

