  // ===== [LOBBYFLOW] A 步：大厅 HOME / 选角页 SELECT / 设置半屏 / 返回栈（design_lobby_flow/PLAN.md §3.2 §6 §7） =====
  // ===== [LOBBYFLOW-B] B 步：联机半屏（意图 host / join）、选角页按意图分派、邀请链接落选角页、房间页「详细选角」(edit)、退出房间确认、
  //       P5 联机暂停「退出并离开房间」、结算「离开房间」、返回栈补全联机层。网络逻辑 / 消息字段 / 存档字段不改（char 消息统一走 sendMyCharMsg，字段不变）。
  var lfbHooks = {};   // [LOBBYFLOW-B] 主闭包级：startBtn 绑定（按意图分派）与 window.onload 的 ?room= 调用这里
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
      // ---------- [LOBBYFLOW-B] 意图 ----------
      function setIntent(kind, code, invite) {
        if (!['single', 'host', 'join', 'edit'].includes(kind)) kind = 'single';
        ui.intent = { kind, code: kind === 'join' ? String(code || '') : '', invite: !!(invite && kind === 'join') };
        note('intent', { kind, code: ui.intent.code, invite: ui.intent.invite });
      }
      const isGuestEdit = () => ui.intent.kind === 'edit' && (() => { try { return net.mode === 'client'; } catch (e) { return false; } })();
      function soloStartHtml() { let ico = ''; try { ico = UI_ICONS.sword(18) + ' '; } catch (e) {} return ico + '开始战斗'; }   // 与 initUIIcons 的 setH('startBtn') 同一写法
      function paintIntent() {
        const k = ui.intent.kind, sb = $('startBtn'), lab = $('lfModeLabel');
        if (lab) {
          lab.classList.toggle('lf-invite', !!ui.intent.invite);
          lab.textContent = k === 'host' ? '联机 · 建房' : k === 'join' ? (ui.intent.invite ? `好友邀请你加入房间 ${ui.intent.code}` : `联机 · 加入 ${ui.intent.code}`) : k === 'edit' ? '房间 · 换角色' : '单人游玩';
        }
        if (sb) {
          if (k === 'single') { const h = soloStartHtml(); if (sb.innerHTML !== h) sb.innerHTML = h; }
          else sb.textContent = k === 'host' ? '创建房间' : k === 'join' ? `加入房间 ${ui.intent.code}` : '确定，回房间';
        }
        // Q10：加入（及客机换角色）不显示难度，写「难度由房主决定」
        ov.dataset.diffHost = (k === 'join' || isGuestEdit()) ? '0' : '1';
        const bb = $('lfBackBtn'); if (bb) bb.textContent = k === 'edit' ? '‹ 回房间' : '‹ 返回';
      }
      function tutForced() { try { return sessionStorage.getItem('forceTutorialOnce') === '1'; } catch (e) { return false; } }
      function newbieTut() { try { return !tutIsVeteran() && tutShouldRunCombat(); } catch (e) { return false; } }
      function paintHome() {
        const b = $('lfTutBadge'); if (b) b.hidden = !newbieTut();
      }
      function paintSelect() {
        paintIntent();
        const tag = $('lfModeTag'), tx = $('lfModeTagText'), x = $('lfTagClearBtn');
        if (!tag || !tx) return;
        if (ui.intent.kind !== 'single') { tag.hidden = true; tag.classList.remove('is-replay'); if (x) x.hidden = true; tx.textContent = ''; paintHead(); return; }   // 联机教学规则不变（D3），模式条不写教学提示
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
      on('singleBtn', () => { try { SFX.init(); } catch (e) {} setIntent('single'); setSheet(''); setView('select', 'single'); focusLater('startBtn'); });
      on('lfBackBtn', () => { try { SFX.init(); } catch (e) {} backFromSelect('back_btn'); });
      on('lfSettingsBtn', () => { try { SFX.init(); } catch (e) {} setSheet('settings', 'btn'); focusLater('paTitleSoundBtn'); });
      on('lfSheetCloseBtn', () => { setSheet('', 'close_btn'); focusLater('lfSettingsBtn'); });
      ov.querySelectorAll('[data-lf-close]').forEach(m => m.addEventListener('click', () => closeSheet('mask')));
      on('lfReduceBtn', () => {
        const rb = $('pauseReduceBtn');
        if (rb) rb.click();
        else { const o = lsGet(MOTION_KEY) === '1'; try { localStorage.setItem(MOTION_KEY, o ? '0' : '1'); } catch (e) {} }
        syncReduce();
      });
      // 重玩教学（Q5）：原处理（写 forceTutorialOnce + 提示）照旧，之后跳到选角页（单人）并显示「本局重玩教学 ✕」
      on('tutReplayBtn', () => { setIntent('single'); setSheet('', 'replay'); setView('select', 'replay'); });
      on('lfTagClearBtn', () => { try { sessionStorage.removeItem('forceTutorialOnce'); } catch (e) {} try { showToast('已取消本局重玩教学'); } catch (e) {} paintSelect(); });
      // 暂停「返回选角界面」/ 结算「更换土豆特工」：单人 → 选角页（单人）；联机 → 大厅（B：暂停里先确认，再 roomcapLeaveRoom() + resetNet() 真正离房；结算「离开房间」原处理已 roomcapLeaveRoom()）
      let wasCoop = false, quitBypass = false;
      document.addEventListener('click', e => {
        const t = e.target && e.target.closest && e.target.closest('#quitBtn,#backTitleBtn,#leaveRoomBtn');
        if (!t) return;
        let coop = false; try { coop = isCoopMode(); } catch (err) {}
        if (t.id === 'leaveRoomBtn') {   // 退出房间（Q4）：房主有其他真人 / 客机已连上 → 先确认
          lastRoom = { code: (() => { try { return net.roomCode || ''; } catch (err) { return ''; } })(), guest: (() => { try { return net.mode === 'client'; } catch (err) { return false; } })() };
          if (leaveBypass || !leaveNeedsConfirm()) return;
          e.stopImmediatePropagation(); e.preventDefault();
          askConfirm('确定退出房间？', lastRoom.guest ? '退出后可用房号重新加入。' : '你是房主，退出后房间交给最早加入的队友；没有队友时解散。', '退出房间', () => { leaveBypass = true; try { $('leaveRoomBtn').click(); } finally { leaveBypass = false; } });
          return;
        }
        if (t.id === 'quitBtn' && coop && !quitBypass) {   // P5：联机暂停「退出并离开房间」
          e.stopImmediatePropagation(); e.preventDefault();
          const host = (() => { try { return net.mode === 'host'; } catch (err) { return false; } })();
          askConfirm('退出并离开房间？', host ? '你是房主，退出后房间交给最早加入的队友；没有队友时解散。本局进度不保留。' : '退出后本局进度不保留，可用房号重新加入。', '退出并离开', () => {
            try { roomcapLeaveRoom(); } catch (err) {}
            try { if (isCoopMode()) resetNet(); } catch (err) {}
            quitBypass = true; wasCoop = true;
            try { $('quitBtn').click(); } finally { quitBypass = false; }
            note('p5_leave', {});
          }, () => { try { if (state === 'paused') togglePause(); } catch (err) {} });   // 取消 = 继续游戏
          return;
        }
        if (!quitBypass) wasCoop = coop;
      }, true);
      ['quitBtn', 'backTitleBtn'].forEach(id => on(id, () => { setSheet('', id); if (!wasCoop) setIntent('single'); setView(wasCoop ? 'home' : 'select', id); }));
      // 暂停 / 结算按钮文案按单人 / 联机切换（P5）
      function paintEndBtns() {
        let coop = false; try { coop = isCoopMode(); } catch (e) {}
        let ico = ''; try { ico = UI_ICONS.home(16) + ' '; } catch (e) {}
        const q = $('quitBtn'), b = $('backTitleBtn');
        const qt = ico + (coop ? '退出并离开房间' : '返回选角界面'), bt = ico + (coop ? '离开房间' : '更换土豆特工');
        if (q && q.innerHTML !== qt) q.innerHTML = qt;
        if (b && b.innerHTML !== bt) b.innerHTML = bt;
      }
      ['pauseOverlay', 'endOverlay'].forEach(id => { const el = $(id); if (el) new MutationObserver(() => { if (el.classList.contains('active')) paintEndBtns(); }).observe(el, { attributes: true, attributeFilter: ['class'] }); });

      // ---------- [LOBBYFLOW-B] 确认框（退出房间 / 退出并离开房间）----------
      let lastRoom = { code: '', guest: false }, leaveBypass = false;
      const cf = document.createElement('div'); cf.id = 'lfConfirm'; cf.setAttribute('role', 'dialog'); cf.setAttribute('aria-modal', 'true');
      cf.innerHTML = '<div class="lfc-card"><h3 id="lfcTitle"></h3><p id="lfcText"></p><div class="lfc-row"><button id="lfcNo" class="btn-secondary" type="button">取消</button><button id="lfcYes" class="btn-primary" type="button"></button></div></div>';
      document.body.appendChild(cf);
      let cfYes = null, cfNo = null;
      function askConfirm(title, text, yes, onYes, onNo) {
        $('lfcTitle').textContent = title; $('lfcText').textContent = text; $('lfcYes').textContent = yes;
        cfYes = onYes; cfNo = onNo || null; cf.classList.add('on'); note('confirm', { title }); schedSync(); focusLater('lfcNo');
      }
      function closeConfirm(ok) {
        if (!cf.classList.contains('on')) return;
        cf.classList.remove('on'); const f = ok ? cfYes : cfNo; cfYes = cfNo = null; schedSync();
        if (f) { try { f(); } catch (e) { console.warn('lobbyflow confirm', e); } }
      }
      $('lfcYes').addEventListener('click', () => closeConfirm(true));
      document.addEventListener('keydown', e => { if (cf.classList.contains('on') && e.key === 'Escape') { e.stopImmediatePropagation(); e.preventDefault(); closeConfirm(false); } }, true);   // 局内暂停时 Esc 不穿透到游戏的继续键
      $('lfcNo').addEventListener('click', () => closeConfirm(false));
      cf.addEventListener('click', e => { if (e.target === cf) closeConfirm(false); });
      function leaveNeedsConfirm() {
        try {
          if (net.mode === 'host') return (net.roster || []).some(r => r && !r.isBot && r.slot !== 0);
          if (net.mode === 'client') return !!(net.hostConn && net.hostConn.open);
        } catch (e) {}
        return false;
      }

      // ---------- [LOBBYFLOW-B] 联机半屏（Q7）：「建房联机」不再直接开 #lobbyOverlay ----------
      function openMode(why, code) {
        try { SFX.init(); } catch (e) {}
        try { detectServerRegion(); updateRegionBadge(); } catch (e) {}
        mirrorRegion();
        if (code != null) { const ji = $('lfJoinInput'); if (ji) ji.value = code; }
        setSheet('mode', why || 'open'); focusLater('lfCreateBtn');
      }
      function closeSheet(why) {
        const was = ov.dataset.sheet;
        setSheet('', why);
        if (was === 'mode') { try { resetNet(); } catch (e) {} }   // §6：关闭联机半屏仍调 resetNet()
      }
      document.addEventListener('click', e => {
        const t = e.target && e.target.closest && e.target.closest('#openLobbyBtn');
        if (!t) return;
        e.stopImmediatePropagation(); e.preventDefault();   // 原处理（直接开 #lobbyOverlay）不再走
        openMode('btn');
      }, true);
      function mirrorRegion() { const s = $('regionBadge'), d = $('lfRegionText'); if (s && d && d.textContent !== s.textContent) d.textContent = s.textContent; }
      { const s = $('regionBadge'); if (s) new MutationObserver(mirrorRegion).observe(s, { childList: true, characterData: true, subtree: true }); }
      on('lfRegionBtn', () => { const b = $('switchRegionBtn'); if (b) b.click(); mirrorRegion(); });
      on('lfModeCloseBtn', () => { closeSheet('close_btn'); focusLater('openLobbyBtn'); });
      on('lfCreateBtn', () => { try { SFX.init(); } catch (e) {} setIntent('host'); setSheet('', 'create'); setView('select', 'host'); focusLater('startBtn'); });
      function joinFromSheet() {
        try { SFX.init(); } catch (e) {}
        const v = String(($('lfJoinInput') || {}).value || '').trim();
        if (!/^\d{4}$/.test(v)) { try { showToast('请输入完整的 4 位数字房间号'); } catch (e) {} return; }
        const ji = $('joinCodeInput'); if (ji) ji.value = v;
        setIntent('join', v); setSheet('', 'join'); setView('select', 'join'); focusLater('startBtn');
      }
      on('lfJoinBtn', joinFromSheet);
      { const ji = $('lfJoinInput'); if (ji) { ji.addEventListener('input', () => { const c = ji.value.replace(/\D/g, '').slice(0, 4); if (c !== ji.value) ji.value = c; }); ji.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); joinFromSheet(); } }); } }
      // #lobbyBackBtn（入口视图「返回大厅」）：原处理 resetNet() + 回标题层；这里保证落大厅
      on('lobbyBackBtn', () => { setSheet('', 'lobby_back'); setIntent('single'); setView('home', 'lobby_back'); });
      // 房间页「详细选角」→ 选角页（edit）
      on('lfEditBtn', () => { try { SFX.init(); } catch (e) {} setIntent('edit'); setSheet('', 'edit'); try { renderCharacterSelect(); } catch (e) {} setOverlay('titleOverlay'); setView('select', 'edit'); focusLater('startBtn'); });
      // 原代码把 #lobbyOverlay 切回「入口视图」的所有路径（退出房间 / 取消排队 / 房主离开 / 回房失败）→ 改落联机半屏，房号保留（客机）
      function entryToMode() {
        const lo = $('lobbyOverlay'), ent = $('lobbyEntryView');
        if (!lo || !ent || !lo.classList.contains('active') || ent.style.display === 'none') return;
        const code = lastRoom.guest ? lastRoom.code : (($('lfJoinInput') || {}).value || '');
        setOverlay('titleOverlay'); setIntent('single'); setView('home', 'room_exit'); openMode('room_exit', code);
        lastRoom = { code: '', guest: false };
      }
      { const ent = $('lobbyEntryView'), lo = $('lobbyOverlay'); const m = new MutationObserver(() => setTimeout(entryToMode, 0)); if (ent) m.observe(ent, { attributes: true, attributeFilter: ['style'] }); if (lo) m.observe(lo, { attributes: true, attributeFilter: ['class'] }); }
      // 进房前记下房号 / 身份（房主离开 → 客机落联机半屏时保留房号）
      setInterval(() => { try { if (net.mode === 'client' && net.roomCode) lastRoom = { code: net.roomCode, guest: true }; } catch (e) {} }, 500);

      // ---------- [LOBBYFLOW-B] 选角页主按钮：按意图分派（startBtn 绑定处调 lfbHooks.start）----------
      lfbHooks.start = () => {
        const k = ui.intent.kind;
        if (k === 'single') return false;
        try { if (!cb1Unlocked(selectedCharId)) return false; } catch (e) {}   // 未解锁：交给 startSolo() 出原提示（它会直接 return，不开局）
        try { SFX.init(); } catch (e) {}
        if (k === 'host') { note('start', { k }); setOverlay('lobbyOverlay'); startHostRoom(); return true; }
        if (k === 'join') { note('start', { k, code: ui.intent.code }); const ji = $('joinCodeInput'); if (ji) ji.value = ui.intent.code; setOverlay('lobbyOverlay'); joinFriendRoom(ui.intent.code); return true; }
        if (k === 'edit') { editDone('confirm'); return true; }
        return false;
      };
      function editDone(why) {
        let r = ''; try { r = sendMyCharMsg(selectedCharId); } catch (e) {}
        note('edit_done', { why, r });
        let inRoom = false; try { inRoom = isCoopMode(); } catch (e) {}
        if (!inRoom) { setIntent('single'); setView('home', 'edit_lost'); openMode('edit_lost', lastRoom.guest ? lastRoom.code : ''); return; }
        setOverlay('lobbyOverlay');
        try { renderLobbySlots(); } catch (e) {}
      }
      function backFromSelect(src) {
        const k = ui.intent.kind;
        if (k === 'edit') { editDone(src); return 'edit_back'; }                       // §6：等同「确定」
        if (k === 'host' || k === 'join') { const c = k === 'join' ? ui.intent.code : null; setIntent('single'); setView('home', src); openMode(src, c); return 'select_mode'; }
        setView('home', src); focusLater('singleBtn'); return 'select';
      }
      // 邀请链接（Q2）：window.onload 里 ?room=NNNN 调这里 → 落选角页（加入），顶部「好友邀请你加入房间 NNNN」，一键加入；URL 保留 ?room=
      lfbHooks.invite = code => {
        if (!/^\d{4}$/.test(String(code || ''))) return false;
        const ji = $('lfJoinInput'); if (ji) ji.value = code;
        setIntent('join', code, true); setSheet('', 'invite'); setOverlay('titleOverlay'); setView('select', 'invite');
        note('invite', { code });
        return true;
      };
      function focusLater(id) { setTimeout(() => { try { if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches) return; const el = $(id); if (el && el.offsetParent) el.focus({ preventScroll: true }); } catch (e) {} }, 30); }

      // ---------- 上层弹层（都不在 setOverlay 里） ----------
      const isOn = (id, cls) => { const el = $(id); return !!(el && el.classList.contains(cls)); };
      function topLayer() {
        if (isOn('lfConfirm', 'on')) return 'confirm';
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
        if (L === 'confirm') { closeConfirm(false); return 'confirm'; }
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
          const lv = $('leaveRoomBtn'); if (lv) lv.click();   // §6：房间页返回 = 「退出房间」（有真人时先确认；对局中加入等待下一波同样确认）
          return 'room_leave';
        }
        if (ov.classList.contains('active')) {
          if (ov.dataset.sheet) { closeSheet(src); return 'sheet'; }
          if (ov.dataset.view === 'select') return backFromSelect(src);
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
          if (isOn('lfConfirm', 'on')) { closeConfirm(false); return; }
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
      try { Object.defineProperty(window, '__lobbyflow', { configurable: true, get() { return { ui: JSON.parse(JSON.stringify(ui)), view: ov.dataset.view, sheet: ov.dataset.sheet, root: isRoot(), guard: hasGuard(), top: topLayer(), H: Object.assign({}, H), log: LFlog.slice(), setView, setSheet, setIntent, backOne, B: 1 }; } }); } catch (e) {}
    })();
  } catch (e) { console.warn('lobbyflow init', e); }
  // ===== end [LOBBYFLOW] / [LOBBYFLOW-B] =====

