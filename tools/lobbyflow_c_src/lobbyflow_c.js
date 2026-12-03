  // ===== [LOBBYFLOW-C] 记住上次选的角色和难度（PLAN §7.7 / Q6）=====
  // 存档：localStorage['tudou_agent_lastsel_v1'] = {"v":1,"cid":"balanced","diff":0}（只新增这一个可选键，老版本忽略）
  // 读：启动时；cid 必须在 CHARACTERS 里且已解锁，否则用 balanced；diff 取 0/1/2。?rigtest=1 / ?char= 测试入口优先，不读。
  // 写：选角页主按钮（开始 / 创建 / 加入 / 房间换角色都是 #startBtn，含 Enter 键触发的 click）点击时；未解锁角色不写。
  try {
    (function () {
      const KEY = 'tudou_agent_lastsel_v1';
      const okDiff = d => (d === 0 || d === 1 || d === 2) ? d : 0;
      function read() {
        try { const o = JSON.parse(localStorage.getItem(KEY) || 'null'); return (o && o.v === 1 && typeof o.cid === 'string') ? o : null; } catch (e) { return null; }
      }
      function write(why) {
        try {
          if (typeof cb1Unlocked === 'function' && !cb1Unlocked(selectedCharId)) return false;
          localStorage.setItem(KEY, JSON.stringify({ v: 1, cid: selectedCharId, diff: okDiff(selectedDiff) }));
          return true;
        } catch (e) { return false; }
      }
      function apply() {
        const q = String((typeof location !== 'undefined' && location.search) || '');
        if (/(?:^|[?&])(rigtest=1|char=)/.test(q)) return 'skip_test';
        const o = read(); if (!o) return 'none';
        let cid = 'balanced';
        try { if (CHARACTERS.some(c => c.id === o.cid) && (typeof cb1Unlocked !== 'function' || cb1Unlocked(o.cid))) cid = o.cid; } catch (e) {}
        const d = okDiff(o.diff);
        selectedCharId = cid; selectedDiff = d;
        try { document.querySelectorAll('.diff-btn').forEach(b => b.classList.toggle('active', (Number(b.getAttribute('data-diff')) || 0) === d)); } catch (e) {}
        try { renderCharacterSelect(); } catch (e) {}
        return cid === o.cid ? 'applied' : 'fallback';
      }
      const how = apply();
      document.addEventListener('click', e => {
        const t = e.target && e.target.closest && e.target.closest('#startBtn');
        if (t) write('start');
      }, true);
      Object.defineProperty(window, '__lastsel', { configurable: true, get() { return { boot: how, saved: read(), cid: selectedCharId, diff: selectedDiff }; } });
    })();
  } catch (e) { console.warn('lastsel init', e); }
  // ===== end [LOBBYFLOW-C] =====
