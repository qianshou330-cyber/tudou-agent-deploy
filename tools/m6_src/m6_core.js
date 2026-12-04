  // ===== [M6] 长线留存：每日挑战(B5.1) + 图鉴(B5.2) + 30项成就(B5.3) + 联机战术标记(B6) =====
  // 总开关：?m6=0 一键全关（不改动正常局随机数，不发联机 ping 消息，不展示每日/图鉴入口）。
  const M6 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('m6') !== '0';
    const DAILY_KEY = 'tudou_daily_v1';
    const CODEX_KEY = 'tudou_codex_v1';
    const ACH_KEY = 'tudou_ach_v1';
    const DAILY_MAX_ATTEMPTS = 3;

    // ---------- 1. RNG6：Mulberry32 确定性种子随机器（仅每日挑战局激活） ----------
    const _origRand = Math.random.bind(Math);
    let rngActive = false, rngSeed = 0, rngState = 0;

    function hashStr(str) {
      let h = 2166136261 >>> 0;
      for (let i = 0; i < str.length; i++) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619) >>> 0;
      }
      return h >>> 0;
    }

    function mulberry32Next() {
      rngState = (rngState + 0x6D2B79F5) >>> 0;
      let t = rngState;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }

    const RNG6 = {
      get active() { return rngActive; },
      get seed() { return rngSeed; },
      enable(seed) {
        if (!on) return;
        rngSeed = (seed >>> 0) || 1;
        rngState = rngSeed;
        rngActive = true;
        Math.random = mulberry32Next;
      },
      disable() {
        rngActive = false;
        Math.random = _origRand;
      }
    };

    // ---------- 2. B5.1 每日挑战（北京时间 YYYY-MM-DD 确定性种子，每日 3 次） ----------
    function bjDateStr() {
      const ov = g('dailydate');
      if (ov && /^\d{4}-\d{2}-\d{2}$/.test(ov)) return ov;
      const d = new Date(Date.now() + 8 * 3600 * 1000);
      return d.toISOString().slice(0, 10);
    }

    function getDailySpec(dateStr) {
      const dt = dateStr || bjDateStr();
      const seed = hashStr('tudou_daily|' + dt);
      const chars = ['balanced', 'brawler', 'ranger', 'engineer', 'demoman', 'vampire', 'detective'];
      const wpns = ['smg', 'pistol', 'shotgun', 'laser', 'knife', 'spear', 'cleaver', 'wrench', 'rocket', 'scythe', 'watch'];
      const muts = (typeof S2 !== 'undefined' && S2.MUTATIONS) ? S2.MUTATIONS : [{ id: 'mut_swift', name: '极速狂潮', mult: 1.2, desc: '敌人移速 +25%' }];
      const charId = chars[seed % chars.length];
      const wpnId = wpns[(seed >>> 4) % wpns.length];
      const mut = muts[(seed >>> 8) % muts.length];
      const diff = ((seed >>> 12) % 2); // 0 普通 or 1 困难
      return { date: dt, seed, charId, wpnId, mut, diff };
    }

    function loadDaily() {
      const dt = bjDateStr();
      try {
        const d = JSON.parse(localStorage.getItem(DAILY_KEY) || 'null');
        if (d && d.date === dt) return d;
      } catch (e) {}
      return { date: dt, attempts: 0, bestScore: 0, bestWave: 0 };
    }
    function saveDaily(d) {
      try { localStorage.setItem(DAILY_KEY, JSON.stringify(d)); } catch (e) {}
    }

    let dailyRunActive = false;
    let dailyRunSpec = null;

    function startDailyChallenge() {
      if (!on) return false;
      const rec = loadDaily();
      if (rec.attempts >= DAILY_MAX_ATTEMPTS) {
        try { showToast(`今日每日挑战次数已用完（${DAILY_MAX_ATTEMPTS}/${DAILY_MAX_ATTEMPTS}），明天再来！`); } catch (e) {}
        return false;
      }
      const spec = getDailySpec(rec.date);
      rec.attempts++;
      saveDaily(rec);
      dailyRunActive = true;
      dailyRunSpec = spec;
      const ov = document.getElementById('m6DailyOverlay');
      if (ov) ov.style.display = 'none';
      try { SFX.init(); } catch (e) {}
      resetNet();
      endlessMode = false;
      selectedDiff = spec.diff;
      RNG6.enable(spec.seed);
      game = createFreshGame(spec.charId);
      game._m6Daily = true;
      game._m6DailyDate = spec.date;
      game._m6DailySeed = spec.seed;
      // 固定开局武器
      if (typeof createWeaponInstance === 'function' && typeof WEAPONS !== 'undefined' && WEAPONS[spec.wpnId]) {
        game.weapons = [createWeaponInstance(spec.wpnId, 1)];
      }
      startWave(1);
      // 应用每日词条（在 startWave(1) 复位之后写入）
      game.s2Muts = [spec.mut.id];
      game.s2MutMult = spec.mut.mult;
      unlockAch('daily_first');
      showToast(`每日挑战【${spec.date}】启动！词条：${spec.mut.name}（第 ${rec.attempts}/${DAILY_MAX_ATTEMPTS} 次）`);
      return true;
    }

    async function fetchDailyBoard(dateStr) {
      const dt = dateStr || bjDateStr();
      const pid = (typeof lbPlayerId === 'function') ? lbPlayerId() : 'anon';
      try {
        const base = (typeof LB_BASE !== 'undefined') ? LB_BASE : '/api/lb';
        const r = await fetch(`${base}/daily?date=${encodeURIComponent(dt)}&playerId=${encodeURIComponent(pid)}`, { cache: 'no-store' });
        if (!r.ok) return null;
        return await r.json();
      } catch (e) { return null; }
    }

    async function submitDailyRun(victory) {
      if (!dailyRunActive || !game) return null;
      const spec = dailyRunSpec || getDailySpec();
      const wave = game.wave | 0, kills = game.kills | 0;
      const score = Math.round((wave * 1000 + kills * 10 + (victory ? 5000 : 0)) * (spec.mut.mult || 1));
      const rec = loadDaily();
      if (score > rec.bestScore) rec.bestScore = score;
      if (wave > rec.bestWave) rec.bestWave = wave;
      saveDaily(rec);
      if (victory) unlockAch('daily_clear');
      const pid = (typeof lbPlayerId === 'function') ? lbPlayerId() : 'anon';
      const payload = {
        playerId: pid,
        date: spec.date,
        runId: 'daily-' + spec.date + '-' + Date.now() + '-' + Math.floor(_origRand() * 1e6),
        wave, kills,
        durationSec: Math.max(60, Math.round(((performance.now() - (typeof T !== 'undefined' && T._runT0 ? T._runT0 : performance.now())) / 1000))),
        diff: spec.diff,
        charId: spec.charId,
        cleared20: !!victory
      };
      dailyRunActive = false;
      RNG6.disable();
      try {
        const base = (typeof LB_BASE !== 'undefined') ? LB_BASE : '/api/lb';
        const r = await fetch(`${base}/daily`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        return await r.json();
      } catch (e) { return { accepted: false, offline: true, localScore: score }; }
    }

    function openDailyModal() {
      if (!on) return;
      const spec = getDailySpec();
      const rec = loadDaily();
      const rem = Math.max(0, DAILY_MAX_ATTEMPTS - rec.attempts);
      const ch = (typeof CHARACTERS !== 'undefined' ? CHARACTERS.find(c => c.id === spec.charId) : null) || { name: spec.charId };
      const wp = (typeof WEAPONS !== 'undefined' ? WEAPONS[spec.wpnId] : null) || { name: spec.wpnId };
      let ov = document.getElementById('m6DailyOverlay');
      if (!ov) {
        ov = document.createElement('div');
        ov.id = 'm6DailyOverlay';
        ov.style.cssText = 'position:fixed;inset:0;z-index:92;background:rgba(10,12,20,0.85);display:none;align-items:center;justify-content:center;padding:16px;';
        document.body.appendChild(ov);
        ov.addEventListener('click', ev => { if (ev.target === ov) ov.style.display = 'none'; });
      }
      ov.innerHTML = `<div style="max-width:440px;width:100%;max-height:86vh;overflow-y:auto;background:#1e1b26;border:3px solid #38bdf8;border-radius:16px;padding:18px;color:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <strong style="font-size:19px;color:#38bdf8;">📅 每日挑战 · ${spec.date}</strong>
          <button type="button" id="m6DailyClose" style="background:#334155;color:#fff;border:0;border-radius:8px;padding:4px 10px;cursor:pointer;">关闭</button>
        </div>
        <div style="background:#2a2536;border-radius:10px;padding:12px;font-size:13px;line-height:1.7;margin-bottom:12px;">
          <div>固定特工：<b>${ch.name}</b> · 固定武器：<b>${wp.name}</b></div>
          <div>今日词条：<b style="color:#fbbf24;">${spec.mut.name}</b>（${spec.mut.desc}）</div>
          <div>固定种子：<code>#${spec.seed}</code> · 难度：<b>${spec.diff === 1 ? '困难' : '普通'}</b></div>
          <div>今日剩余次数：<b style="color:${rem > 0 ? '#4ade80' : '#f87171'};">${rem} / ${DAILY_MAX_ATTEMPTS}</b> · 今日最佳：<b>${rec.bestScore}</b> 分（第 ${rec.bestWave} 波）</div>
        </div>
        <button type="button" id="m6DailyStartBtn" ${rem <= 0 ? 'disabled' : ''} style="width:100%;padding:12px;border-radius:10px;border:0;background:${rem > 0 ? 'linear-gradient(135deg,#0284c7,#38bdf8)' : '#475569'};color:#fff;font-size:15px;font-weight:900;cursor:${rem > 0 ? 'pointer' : 'not-allowed'};margin-bottom:12px;">
          ${rem > 0 ? `开始每日挑战（剩余 ${rem} 次）` : '今日 3 次挑战已用完'}
        </button>
        <div style="font-size:13px;font-weight:800;color:#fde047;margin-bottom:6px;">今日排行榜</div>
        <div id="m6DailyBoard" style="font-size:12px;color:#cbd5e1;min-height:48px;">正在加载今日榜…</div>
      </div>`;
      ov.style.display = 'flex';
      document.getElementById('m6DailyClose').onclick = () => { ov.style.display = 'none'; };
      document.getElementById('m6DailyStartBtn').onclick = () => startDailyChallenge();
      fetchDailyBoard(spec.date).then(b => {
        const el = document.getElementById('m6DailyBoard');
        if (!el) return;
        if (!b || !Array.isArray(b.rows)) { el.textContent = '今日榜暂不可用，成绩将先保存本地'; return; }
        if (!b.rows.length) { el.textContent = '今日暂无上榜记录，快来拿下首杀！'; return; }
        el.innerHTML = b.rows.slice(0, 10).map((r, i) =>
          `<div style="display:flex;justify-content:space-between;padding:4px 6px;border-bottom:1px solid rgba(255,255,255,0.08);">
            <span>${i + 1}. ${r.name || '特工'}（第 ${r.wave} 波）</span><b style="color:#38bdf8;">${r.score}</b>
          </div>`).join('');
      });
    }

    // ---------- 3. B5.2 图鉴系统（怪物 / 武器+进化 / 道具，集齐赠装饰帽徽） ----------
    const MONSTER_LIST = [
      { id: 'chaser', name: '异星追猎虫', tag: '普通' },
      { id: 'swarmer', name: '幼蝗蜂', tag: '普通' },
      { id: 'charger', name: '重甲冲锋兽', tag: '普通' },
      { id: 'spitter', name: '酸液喷吐虫', tag: '普通' },
      { id: 'bomber', name: '赤焰自爆虫', tag: '普通' },
      { id: 'splitter', name: '裂变母虫', tag: '普通' },
      { id: 'sniper', name: '虚空狙击手', tag: '普通' },
      { id: 'healer', name: '孢子医疗虫', tag: '普通' },
      { id: 'shielder', name: '铁壁盾卫', tag: '普通' },
      { id: 'ghost', name: '幽影闪现者', tag: '普通' },
      { id: 'bruiser', name: '重装暴徒', tag: '精英' },
      { id: 'inferno', name: '熔岩喷火巨兽', tag: '精英' },
      { id: 'boss_mid', name: '机械屠夫霸主', tag: 'Boss' },
      { id: 'boss', name: '外星母体', tag: 'Boss' },
      { id: 'boss_final', name: '虚空混沌母皇', tag: 'Boss' }
    ];

    function loadCodex() {
      try {
        const d = JSON.parse(localStorage.getItem(CODEX_KEY) || 'null');
        if (d && d.m && d.w && d.i) return d;
      } catch (e) {}
      return { m: {}, w: {}, i: {}, hat: '' };
    }
    let codex = loadCodex();
    function saveCodex() {
      try { localStorage.setItem(CODEX_KEY, JSON.stringify(codex)); } catch (e) {}
    }

    function codexUnlock(cat, id) {
      if (!on || !id) return false;
      const bucket = codex[cat];
      if (!bucket) return false;
      const prev = bucket[id] || 0;
      bucket[id] = prev + 1;
      if (prev === 0) {
        checkCodexRewards();
        saveCodex();
        return true;
      }
      if (bucket[id] % 5 === 0) saveCodex();
      return false;
    }

    function codexStats() {
      const mTot = MONSTER_LIST.length;
      const mGot = MONSTER_LIST.filter(x => codex.m[x.id]).length;
      const wBase = (typeof WEAPONS !== 'undefined') ? Object.keys(WEAPONS) : [];
      const wEvo = (typeof S2 !== 'undefined' && S2.EVOLUTIONS) ? Object.values(S2.EVOLUTIONS).map(e => 'evo_' + e.evoId) : [];
      const wTot = wBase.length + wEvo.length;
      const wGot = [...wBase, ...wEvo].filter(id => codex.w[id]).length;
      const iAll = (typeof ITEMS !== 'undefined') ? ITEMS.map(x => x.id) : [];
      const iTot = iAll.length;
      const iGot = iAll.filter(id => codex.i[id]).length;
      return { mGot, mTot, wGot, wTot, iGot, iTot, hat: codex.hat || '' };
    }

    function checkCodexRewards() {
      const s = codexStats();
      if (s.mGot >= 5) unlockAch('codex_m5');
      if (s.wGot >= 5) unlockAch('codex_w5');
      if (s.iGot >= 8) unlockAch('codex_i8');
      if (s.mTot > 0 && s.mGot >= s.mTot && codex.hat !== 'crown') {
        codex.hat = 'crown'; unlockAch('codex_complete');
        try { showToast('图鉴集齐奖励：解锁装饰徽章【猎王皇冠】！'); } catch (e) {}
      } else if (s.wTot > 0 && s.wGot >= s.wTot && !codex.hat) {
        codex.hat = 'star'; unlockAch('codex_complete');
        try { showToast('武器图鉴集齐奖励：解锁装饰徽章【军械星徽】！'); } catch (e) {}
      } else if (s.iTot > 0 && s.iGot >= s.iTot && !codex.hat) {
        codex.hat = 'gem'; unlockAch('codex_complete');
        try { showToast('道具图鉴集齐奖励：解锁装饰徽章【收藏家宝石】！'); } catch (e) {}
      }
    }

    function openCodexModal(initTab) {
      if (!on) return;
      let tab = initTab || 'm';
      let ov = document.getElementById('m6CodexOverlay');
      if (!ov) {
        ov = document.createElement('div');
        ov.id = 'm6CodexOverlay';
        ov.style.cssText = 'position:fixed;inset:0;z-index:92;background:rgba(10,12,20,0.85);display:none;align-items:center;justify-content:center;padding:16px;';
        document.body.appendChild(ov);
        ov.addEventListener('click', ev => { if (ev.target === ov) ov.style.display = 'none'; });
      }
      const render = () => {
        const s = codexStats();
        let rows = '';
        if (tab === 'm') {
          rows = MONSTER_LIST.map(x => {
            const cnt = codex.m[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#4ade80' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#fbbf24;">${x.tag}</span></div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? ('记录：' + cnt) : '未遭遇'}</div>
            </div>`;
          }).join('');
        } else if (tab === 'w') {
          const list = [];
          if (typeof WEAPONS !== 'undefined') Object.values(WEAPONS).forEach(w => list.push({ id: w.id, name: w.name, tag: '基础' }));
          if (typeof S2 !== 'undefined' && S2.EVOLUTIONS) Object.values(S2.EVOLUTIONS).forEach(e => list.push({ id: 'evo_' + e.evoId, name: e.name, tag: 'T4进化' }));
          rows = list.map(x => {
            const cnt = codex.w[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#38bdf8' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#38bdf8;">${x.tag}</span></div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? '已收录' : '未获得'}</div>
            </div>`;
          }).join('');
        } else {
          const list = (typeof ITEMS !== 'undefined') ? ITEMS : [];
          rows = list.map(x => {
            const cnt = codex.i[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#c084fc' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? (x.emoji + ' ' + x.name) : '???'}</div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? x.desc.slice(0, 22) : '未获得'}</div>
            </div>`;
          }).join('');
        }
        ov.innerHTML = `<div style="max-width:480px;width:100%;max-height:84vh;overflow-y:auto;background:#1e1b26;border:3px solid #a855f7;border-radius:16px;padding:16px;color:#f8fafc;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <strong style="font-size:18px;color:#e9d5ff;">📖 特工图鉴 ${s.hat ? '👑' : ''}</strong>
            <button type="button" id="m6CodexClose" style="background:#334155;color:#fff;border:0;border-radius:8px;padding:4px 10px;cursor:pointer;">关闭</button>
          </div>
          <div style="display:flex;gap:8px;margin-bottom:10px;">
            <button type="button" data-ctab="m" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'm' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">怪物 ${s.mGot}/${s.mTot}</button>
            <button type="button" data-ctab="w" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'w' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">武器 ${s.wGot}/${s.wTot}</button>
            <button type="button" data-ctab="i" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'i' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">道具 ${s.iGot}/${s.iTot}</button>
          </div>
          <div style="font-size:11px;color:#cbd5e1;margin-bottom:10px;">集齐任意一类图鉴即可永久解锁装饰徽章！当前：${s.hat ? '已佩戴徽章' : '待集齐'}</div>
          <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;">${rows}</div>
        </div>`;
        document.getElementById('m6CodexClose').onclick = () => { ov.style.display = 'none'; };
        ov.querySelectorAll('[data-ctab]').forEach(b => { b.onclick = () => { tab = b.dataset.ctab; render(); }; });
      };
      render();
      ov.style.display = 'flex';
    }

    // ---------- 4. B5.3 30 项成就系统（融入「特工任务」弹窗 Tab） ----------
    const ACHIEVEMENTS = [
      { id: 'first_blood',    name: '初出茅庐',   desc: '完成首次击杀' },
      { id: 'kill_50',        name: '清场能手',   desc: '单局累计击杀 50 只敌人' },
      { id: 'kill_200',       name: '百人斩特工', desc: '单局累计击杀 200 只敌人' },
      { id: 'kill_500',       name: '战场收割机', desc: '单局累计击杀 500 只敌人' },
      { id: 'wave_5',         name: '稳步前行',   desc: '抵达第 5 波' },
      { id: 'wave_10',        name: '中场突破',   desc: '抵达第 10 波' },
      { id: 'wave_15',        name: '冰原激战',   desc: '抵达第 15 波' },
      { id: 'wave_20_clear',  name: '星球守护者', desc: '通关第 20 波' },
      { id: 'no_hit_wave',    name: '毫发无伤',   desc: '无伤通过任意一整波' },
      { id: 'combo_30',       name: '连杀狂潮',   desc: '达成 30 连杀' },
      { id: 'boss_mid_kill',  name: '屠夫克星',   desc: '击败机械屠夫霸主' },
      { id: 'boss_kill',      name: '母体终结者', desc: '击败外星母体' },
      { id: 'boss_final_kill',name: '虚空征服者', desc: '击败虚空混沌母皇' },
      { id: 'boss_phase3',    name: '直面狂暴',   desc: '将 Boss 逼入第三阶段' },
      { id: 'affix_kill',     name: '词缀猎手',   desc: '击杀 1 只带词缀精英' },
      { id: 'dual_affix_kill',name: '双缀克星',   desc: '击杀 1 只双词缀精英' },
      { id: 'evo_first',      name: '武器觉醒',   desc: '完成首次 T4 武器进化' },
      { id: 'evo_double',     name: '双神兵在手', desc: '单局进化 2 把 T4 武器' },
      { id: 'full_armory',    name: '全副武装',   desc: '同时装备 6 把武器' },
      { id: 'mech_item',      name: '黑科技达人', desc: '获得任意 1 件 S2 机制道具' },
      { id: 'rich_500',       name: '星核大亨',   desc: '单局持有超过 500 材料' },
      { id: 'crate_open',     name: '寻宝专家',   desc: '拾取稀有战利品宝箱' },
      { id: 'endless_21',     name: '无尽启程',   desc: '进入无尽第 21 波并选择词条' },
      { id: 'endless_25',     name: '深渊行者',   desc: '无尽模式抵达第 25 波' },
      { id: 'daily_first',    name: '每日打卡',   desc: '参与 1 次每日挑战' },
      { id: 'daily_clear',    name: '今日之星',   desc: '通关 1 次每日挑战' },
      { id: 'coop_ping',      name: '战术指挥官', desc: '联机中发送 1 次战术标记' },
      { id: 'codex_m5',       name: '怪物学者',   desc: '怪物图鉴收录达到 5 种' },
      { id: 'codex_w5',       name: '军火专家',   desc: '武器图鉴收录达到 5 种' },
      { id: 'codex_complete', name: '全图鉴大师', desc: '集齐任意一类图鉴' }
    ];

    function loadAch() {
      try {
        const d = JSON.parse(localStorage.getItem(ACH_KEY) || 'null');
        if (d && typeof d === 'object') return d;
      } catch (e) {}
      return {};
    }
    let achMap = loadAch();
    function saveAch() {
      try { localStorage.setItem(ACH_KEY, JSON.stringify(achMap)); } catch (e) {}
    }
    const st = { achUnlocked: Object.keys(achMap).length, pingsSent: 0, pingsRecv: 0, dailyStarts: 0 };

    function unlockAch(id) {
      if (!on || !id || achMap[id]) return false;
      const def = ACHIEVEMENTS.find(x => x.id === id);
      if (!def) return false;
      achMap[id] = Date.now();
      st.achUnlocked = Object.keys(achMap).length;
      saveAch();
      try { showToast(`🏆 成就解锁：${def.name}（${def.desc}）`); } catch (e) {}
      return true;
    }

    function injectAchTabIntoTasksModal(ov) {
      if (!on || !ov) return;
      const card = ov.querySelector('.uip-card');
      if (!card || card.querySelector('#m6TaskTabs')) return;
      const list = card.querySelector('.uip-list');
      if (!list) return;
      const bar = document.createElement('div');
      bar.id = 'm6TaskTabs';
      bar.style.cssText = 'display:flex;gap:8px;margin:6px 0 8px;';
      const got = Object.keys(achMap).length;
      bar.innerHTML = `
        <button type="button" data-m6tt="tasks" style="flex:1;padding:6px;border-radius:8px;border:2px solid #fbbf24;background:#451a03;color:#fff;font-weight:800;font-size:12px;cursor:pointer;">特工任务</button>
        <button type="button" data-m6tt="ach" style="flex:1;padding:6px;border-radius:8px;border:2px solid #475569;background:#1e293b;color:#fff;font-weight:800;font-size:12px;cursor:pointer;">成就 (${got}/${ACHIEVEMENTS.length})</button>
      `;
      const achPane = document.createElement('div');
      achPane.id = 'm6AchPane';
      achPane.style.cssText = 'display:none;max-height:52vh;overflow-y:auto;padding-right:4px;';
      list.parentNode.insertBefore(bar, list);
      list.parentNode.insertBefore(achPane, list.nextSibling);

      const paintAch = () => {
        const gNow = Object.keys(achMap).length;
        const ab = bar.querySelector('[data-m6tt="ach"]');
        if (ab) ab.textContent = `成就 (${gNow}/${ACHIEVEMENTS.length})`;
        achPane.innerHTML = ACHIEVEMENTS.map(a => {
          const ok = !!achMap[a.id];
          return `<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;margin-bottom:6px;border-radius:8px;background:${ok ? 'rgba(34,197,94,0.16)' : 'rgba(30,41,59,0.75)'};border:1px solid ${ok ? '#4ade80' : '#334155'};">
            <div><div style="font-weight:800;font-size:13px;color:${ok ? '#fef08a' : '#cbd5e1'};">${ok ? '🏆 ' : '🔒 '}${a.name}</div><div style="font-size:11px;color:#94a3b8;">${a.desc}</div></div>
            <span style="font-size:11px;font-weight:800;color:${ok ? '#4ade80' : '#64748b'};">${ok ? '已达成' : '未达成'}</span>
          </div>`;
        }).join('');
      };
      bar.addEventListener('click', ev => {
        const btn = ev.target.closest('[data-m6tt]');
        if (!btn) return;
        const isAch = btn.dataset.m6tt === 'ach';
        list.style.display = isAch ? 'none' : '';
        achPane.style.display = isAch ? 'block' : 'none';
        bar.querySelectorAll('button').forEach(x => {
          const act = x === btn;
          x.style.borderColor = act ? '#fbbf24' : '#475569';
          x.style.background = act ? '#451a03' : '#1e293b';
        });
        if (isAch) paintAch();
      });
    }

    // ---------- 5. B6 联机战术标记（集合 / 宝箱 / 小心，可选 WS 消息 m6_ping） ----------
    const PING_KINDS = [
      { id: 'gather', label: '集合!', color: '#38bdf8' },
      { id: 'crate',  label: '宝箱!', color: '#fbbf24' },
      { id: 'danger', label: '小心!', color: '#ef4444' }
    ];
    let pingKindIdx = 0;
    const activePings = []; // { x, y, kind, slot, life, maxLife }

    function addLocalPing(x, y, kindId, slot) {
      if (!on) return;
      if (activePings.length >= 8) activePings.shift();
      activePings.push({ x: Math.round(x), y: Math.round(y), kind: kindId || 'gather', slot: slot || 0, life: 4.0, maxLife: 4.0 });
      try { SFX.pickup(1.3); } catch (e) {}
    }

    function sendCoopPing(wx, wy, kindId) {
      if (!on || !isCoopMode() || state !== 'playing') return false;
      const k = kindId || PING_KINDS[pingKindIdx++ % PING_KINDS.length].id;
      const slot = net.mode === 'client' ? (net.mySlot || 1) : 0;
      addLocalPing(wx, wy, k, slot);
      st.pingsSent++;
      unlockAch('coop_ping');
      const msg = { type: 'm6_ping', x: Math.round(wx), y: Math.round(wy), kind: k, slot };
      if (net.mode === 'client') {
        if (net.hostConn && net.hostConn.open) { try { net.hostConn.send(msg); } catch (e) {} }
      } else if (net.mode === 'host') {
        Object.values(net.conns || {}).forEach(c => { try { c.conn.send(msg); } catch (e) {} });
      }
      return true;
    }

    function onNetPing(data, fromPeerId) {
      if (!on || !data || data.type !== 'm6_ping') return false;
      addLocalPing(data.x || 0, data.y || 0, data.kind || 'gather', data.slot || 0);
      st.pingsRecv++;
      if (net.mode === 'host' && fromPeerId) {
        Object.entries(net.conns || {}).forEach(([pid, c]) => {
          if (pid !== fromPeerId) { try { c.conn.send(data); } catch (e) {} }
        });
      }
      return true;
    }

    let _lastPingVis = false;
    function syncPingBtn() {
      const pb = document.getElementById('m6PingBtn');
      if (!pb) return;
      const want = !!(on && state === 'playing' && isCoopMode());
      if (want !== _lastPingVis) {
        _lastPingVis = want;
        pb.style.display = want ? 'flex' : 'none';
      }
    }

    function tickPings(dt) {
      syncPingBtn();
      for (let i = activePings.length - 1; i >= 0; i--) {
        activePings[i].life -= dt;
        if (activePings[i].life <= 0) activePings.splice(i, 1);
      }
    }

    function drawWorldPingsAndHat(c, gObj, t) {
      if (!on) return;
      syncPingBtn();
      // 图鉴集齐装饰徽章（主角头顶）
      if (codex.hat && gObj && gObj.player && state === 'playing' && net.mode !== 'client') {
        const sym = codex.hat === 'crown' ? '👑' : (codex.hat === 'star' ? '⭐' : '💎');
        c.save();
        c.font = '16px sans-serif';
        c.textAlign = 'center';
        c.fillText(sym, gObj.player.x, gObj.player.y - 36 + Math.sin(t * 4) * 2);
        c.restore();
      }
      // 联机战术标记信标
      for (const pg of activePings) {
        const def = PING_KINDS.find(k => k.id === pg.kind) || PING_KINDS[0];
        const prog = 1 - pg.life / pg.maxLife;
        const pulse = (prog * 3) % 1;
        c.save();
        c.strokeStyle = def.color;
        c.globalAlpha = Math.min(1, pg.life) * (1 - pulse * 0.7);
        c.lineWidth = 3;
        c.beginPath(); c.arc(pg.x, pg.y, 16 + pulse * 36, 0, Math.PI * 2); c.stroke();
        c.globalAlpha = Math.min(1, pg.life);
        c.fillStyle = 'rgba(15, 23, 42, 0.88)'; c.strokeStyle = def.color; c.lineWidth = 2;
        c.beginPath(); c.roundRect(pg.x - 32, pg.y - 34, 64, 22, 8); c.fill(); c.stroke();
        c.fillStyle = def.color; c.font = '900 12px PotatoSans, "PingFang SC", sans-serif';
        c.textAlign = 'center'; c.textBaseline = 'middle';
        c.fillText(`P${(pg.slot | 0) + 1} ${def.label}`, pg.x, pg.y - 23);
        c.restore();
      }
    }

    // ---------- 6. 战斗事件追踪（自动更新图鉴与成就） ----------
    let waveHurt = false;
    function onWaveStart(waveNum) {
      if (!on || !game) return;
      waveHurt = false;
      if (waveNum >= 5) unlockAch('wave_5');
      if (waveNum >= 10) unlockAch('wave_10');
      if (waveNum >= 15) unlockAch('wave_15');
      if (waveNum >= 21 && endlessMode) unlockAch('endless_21');
      if (waveNum >= 25 && endlessMode) unlockAch('endless_25');
      for (const w of (game.weapons || [])) {
        codexUnlock('w', w.id);
        if (w.evolved) codexUnlock('w', 'evo_' + w.evolved);
      }
      if ((game.weapons || []).length >= 6) unlockAch('full_armory');
      for (const id of (game.items || [])) codexUnlock('i', id);
      syncPingBtn();
    }

    function onWaveFinish(waveNum) {
      if (!on) return;
      if (!waveHurt && waveNum >= 1) unlockAch('no_hit_wave');
      if (game && game.materials >= 500) unlockAch('rich_500');
      if (waveNum === 20 && !endlessMode) unlockAch('wave_20_clear');
      syncPingBtn();
    }

    function onEnemySpawn(en) {
      if (!on || !en) return;
      codexUnlock('m', en.kind);
    }

    function onEnemyKill(en) {
      if (!on || !en || !game) return;
      codexUnlock('m', en.kind);
      unlockAch('first_blood');
      if (game.kills >= 50) unlockAch('kill_50');
      if (game.kills >= 200) unlockAch('kill_200');
      if (game.kills >= 500) unlockAch('kill_500');
      if ((game.combo || 0) >= 30) unlockAch('combo_30');
      if (en.kind === 'boss_mid') unlockAch('boss_mid_kill');
      if (en.kind === 'boss') unlockAch('boss_kill');
      if (en.kind === 'boss_final') unlockAch('boss_final_kill');
      if (en.s2Aff && en.s2Aff.length >= 1) unlockAch('affix_kill');
      if (en.s2Aff && en.s2Aff.length >= 2) unlockAch('dual_affix_kill');
    }

    function onBossPhase(phase) {
      if (on && phase >= 3) unlockAch('boss_phase3');
    }

    function onEvolve(evoId, totalEvos) {
      if (!on) return;
      codexUnlock('w', 'evo_' + evoId);
      unlockAch('evo_first');
      if (totalEvos >= 2) unlockAch('evo_double');
    }

    function onAcquireItem(itemId) {
      if (!on || !itemId) return;
      codexUnlock('i', itemId);
      if (typeof S2 !== 'undefined' && S2.EXTRA_ITEMS && S2.EXTRA_ITEMS.some(x => x.id === itemId)) {
        unlockAch('mech_item');
      }
    }

    function onCratePickup() {
      if (on) unlockAch('crate_open');
    }

    function onPlayerHurt() { waveHurt = true; }

    function onGameEnd(victory) {
      const pb = document.getElementById('m6PingBtn');
      if (pb) { _lastPingVis = false; pb.style.display = 'none'; }
      if (victory) unlockAch('wave_20_clear');
      if (dailyRunActive) submitDailyRun(victory);
      else RNG6.disable();
    }

    function onQuitToTitle() {
      const pb = document.getElementById('m6PingBtn');
      if (pb) { _lastPingVis = false; pb.style.display = 'none'; }
      dailyRunActive = false;
      RNG6.disable();
    }

    // ---------- 7. UI 初始化：大厅每日挑战/图鉴按钮、暂停图鉴按钮、联机标记按钮与右键监听 ----------
    function initUI() {
      if (!on) return;
      const acts = document.querySelector('#titleOverlay .title-actions');
      if (acts && !document.getElementById('m6DailyBtn')) {
        const db = document.createElement('button');
        db.id = 'm6DailyBtn'; db.type = 'button'; db.className = 'btn-secondary';
        db.style.cssText = 'order:5;min-height:46px;';
        db.textContent = '📅 每日挑战';
        db.addEventListener('click', () => openDailyModal());
        acts.appendChild(db);
      }
      if (acts && !document.getElementById('m6CodexBtn')) {
        const cb = document.createElement('button');
        cb.id = 'm6CodexBtn'; cb.type = 'button'; cb.className = 'btn-secondary';
        cb.style.cssText = 'order:6;min-height:46px;';
        cb.textContent = '📖 图鉴';
        cb.addEventListener('click', () => openCodexModal('m'));
        acts.appendChild(cb);
      }
      const pStack = document.querySelector('#pauseOverlay .btn-stack');
      if (pStack && !document.getElementById('pauseCodexBtn')) {
        const pcb = document.createElement('button');
        pcb.id = 'pauseCodexBtn'; pcb.type = 'button'; pcb.className = 'btn-secondary';
        pcb.textContent = '📖 图鉴';
        pcb.addEventListener('click', () => openCodexModal('m'));
        const qBtn = document.getElementById('quitBtn');
        if (qBtn && qBtn.parentElement === pStack) pStack.insertBefore(pcb, qBtn);
        else pStack.appendChild(pcb);
      }
      // 联机手机端紧凑战术标记按钮
      if (!document.getElementById('m6PingBtn')) {
        const pb = document.createElement('button');
        pb.id = 'm6PingBtn'; pb.type = 'button';
        pb.textContent = '📍标记';
        pb.style.cssText = 'position:fixed;right:14px;bottom:148px;z-index:25;display:none;align-items:center;justify-content:center;padding:8px 12px;border-radius:999px;border:2px solid #38bdf8;background:rgba(15,23,42,0.86);color:#e0f2fe;font-weight:900;font-size:12px;cursor:pointer;';
        pb.addEventListener('click', () => {
          const px = (net.mode === 'client' && net.interpPlayers && net.interpPlayers[net.mySlot])
            ? net.interpPlayers[net.mySlot].rx : (game && game.player ? game.player.x : 0);
          const py = (net.mode === 'client' && net.interpPlayers && net.interpPlayers[net.mySlot])
            ? net.interpPlayers[net.mySlot].ry : (game && game.player ? game.player.y : 0);
          sendCoopPing(px, py);
        });
        document.body.appendChild(pb);
      }
      // 桌面端联机右键战术标记
      const gc = document.getElementById('gameCanvas');
      if (gc && !gc._m6PingBound) {
        gc._m6PingBound = 1;
        gc.addEventListener('contextmenu', ev => {
          if (!on || !isCoopMode() || state !== 'playing') return;
          ev.preventDefault();
          const rect = gc.getBoundingClientRect();
          const z = (typeof PIXI1 !== 'undefined' && PIXI1.CAM1) ? PIXI1.CAM1.zoom() : 1;
          const wx = (game && game.camera ? game.camera.x : 0) + (ev.clientX - rect.left - rect.width / 2) / z;
          const wy = (game && game.camera ? game.camera.y : 0) + (ev.clientY - rect.top - rect.height / 2) / z;
          sendCoopPing(wx, wy);
        });
      }
    }

    if (on) {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(initUI, 50));
      else setTimeout(initUI, 50);
    }

    const api = {
      VER: 'm6-20261204',
      on,
      RNG6,
      ACHIEVEMENTS,
      MONSTER_LIST,
      PING_KINDS,
      st,
      bjDateStr,
      getDailySpec,
      loadDaily,
      startDailyChallenge,
      openDailyModal,
      openCodexModal,
      codexUnlock,
      codexStats,
      unlockAch,
      getAchMap() { return achMap; },
      injectAchTabIntoTasksModal,
      sendCoopPing,
      onNetPing,
      getActivePings() { return activePings; },
      tickPings,
      drawWorldPingsAndHat,
      onWaveStart,
      onWaveFinish,
      onEnemySpawn,
      onEnemyKill,
      onBossPhase,
      onEvolve,
      onAcquireItem,
      onCratePickup,
      onPlayerHurt,
      onGameEnd,
      onQuitToTitle,
      initUI
    };
    try { window.__m6 = api; } catch (e) {}
    return api;
  })();
  // ===== end [M6] 公共模块 =====
