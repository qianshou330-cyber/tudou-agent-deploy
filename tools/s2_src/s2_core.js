  // ===== [S2] M5 新赛季玩法：波次编队/8事件(B1) + 精英6词缀(B2) + 8武器进化/8机制道具(B3) + Boss三阶段/无尽词条(B4) =====
  // 总开关：?s2=0 一键全关（退回 S1 规则，不进商店池，不改联机快照）。
  const S2 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('s2') !== '0';

    // ---------- 1. 8 个机制道具定义（B3，通过 s2: true 控制 ?s2=0 隔离） ----------
    const EXTRA_ITEMS = [
      { id: 'orbit_sat',     name: '轨道卫星',   emoji: '🛰️', tier: 2, price: 42, maxStack: 2, s2: true, desc: '2 颗环绕能量球持续撞击敌人（2 件增至 3 颗）', effects: {} },
      { id: 'ricochet',      name: '弹射弹簧',   emoji: '🪃', tier: 2, price: 44, maxStack: 1, s2: true, desc: '远程子弹命中后向附近另一敌人弹射 1 次（75% 伤害）', effects: {} },
      { id: 'revenge_heart', name: '复仇之心',   emoji: '💔', tier: 2, price: 38, maxStack: 1, s2: true, desc: '受击时向四周爆发 8 发反击弹幕（冷却 2 秒）', effects: { maxHp: 3 } },
      { id: 'mag_coil',      name: '磁暴线圈',   emoji: '⚡', tier: 2, price: 40, maxStack: 1, s2: true, desc: '每拾取 20 份材料触发一次大范围电击震荡', effects: { pickupRange: 25 } },
      { id: 'lucky_coin',    name: '幸运硬币',   emoji: '🪙', tier: 1, price: 28, maxStack: 2, s2: true, desc: '暴击时 5% 概率额外掉落 +1 材料（2 件 10%）', effects: { crit: 4 } },
      { id: 'berserk_mask',  name: '狂战士面具', emoji: '👹', tier: 3, price: 52, maxStack: 1, s2: true, desc: '血量越低伤害越高，最多额外 +40% 伤害', effects: {} },
      { id: 'flame_boots',   name: '冲刺火靴',   emoji: '🔥', tier: 2, price: 36, maxStack: 1, s2: true, desc: '冲刺路径留下持续 2 秒的灼烧火径', effects: { speedPct: 6 } },
      { id: 'scarecrow',     name: '替身稻草人', emoji: '🧸', tier: 3, price: 56, maxStack: 1, s2: true, desc: '每波 1 次：受到致命伤保留 1 点生命并隐身无敌 1 秒', effects: {} }
    ];

    // ---------- 2. 8 个 T4 武器进化配方（B3） ----------
    const EVOLUTIONS = {
      smg:     { evoId: 'gatling',        pairItem: 'coffee',  name: '加特林',     tag: '连射预热 +80% 攻速',   color: '#fbbf24' },
      shotgun: { evoId: 'dragon_breath',  pairItem: 'vest',    name: '龙息霰弹',   tag: '弹丸落点留 2s 燃烧区', color: '#f97316' },
      laser:   { evoId: 'prism_laser',    pairItem: 'glasses', name: '棱镜激光',   tag: '命中折射至 2 名敌人',  color: '#38bdf8' },
      rocket:  { evoId: 'cluster_rocket', pairItem: 'scope',   name: '集束火箭',   tag: '爆裂出 4 枚追踪子雷',  color: '#fb923c' },
      knife:   { evoId: 'shadow_blade',   pairItem: 'boots',   name: '影刃',       tag: '冲刺掷出 3 把影飞刀',  color: '#e2e8f0' },
      scythe:  { evoId: 'reaper_scythe',  pairItem: 'fang',    name: '死神镰',     tag: '每 10 杀下次挥斩翻倍', color: '#f43f5e' },
      wrench:  { evoId: 'drone_wrench',   pairItem: 'magnet',  name: '无人机扳手', tag: '炮台化作无人机随身护航', color: '#34d399' },
      watch:   { evoId: 'frost_watch',    pairItem: 'lemon',   name: '冰封手表',   tag: '3 次减速冰冻目标 1s',  color: '#67e8f9' }
    };
    const MAX_EVOS_PER_RUN = 2;

    // ---------- 3. 6 个精英词缀（B2） ----------
    const AFFIXES = {
      swift:  { id: 'swift',  name: '疾风', short: '疾', color: '#38bdf8' },
      shield: { id: 'shield', name: '护盾', short: '盾', color: '#60a5fa' },
      split:  { id: 'split',  name: '分裂', short: '裂', color: '#2dd4bf' },
      frenzy: { id: 'frenzy', name: '狂暴', short: '狂', color: '#ef4444' },
      vortex: { id: 'vortex', name: '引力', short: '引', color: '#a855f7' },
      vamp:   { id: 'vamp',   name: '吸血', short: '吸', color: '#34d399' }
    };
    const AFFIX_LIST = Object.keys(AFFIXES);

    // ---------- 4. 8 个波次事件（原 3 + 新 5，B1） ----------
    const WAVE_EVENTS = [
      { id: 'trees',        name: '果树丰收', desc: '满地外星果树，打爆狂回血！' },
      { id: 'bombers',      name: '自爆狂潮', desc: '大量自爆虫来袭，引爆连环清屏！' },
      { id: 'elites',       name: '双倍精英', desc: '重装精英倍增，击杀精英有机会掉宝箱！' },
      { id: 'elite_rush',   name: '词缀强袭', desc: '词缀精英频现，击杀掉落额外丰厚材料！' },
      { id: 'sniper_net',   name: '狙击交叉网', desc: '虚空狙击手三角包夹，注意红线走位！' },
      { id: 'phalanx_push', name: '铁甲推进阵', desc: '盾卫+医疗方阵压境，优先绕后切治疗！' },
      { id: 'frenzy_tide',  name: '极速虫潮', desc: '幼蝗与冲锋编队疾驰来袭！' },
      { id: 'treasure_rain',name: '星核财宝雨', desc: '战场额外生长资源树与高额材料！' }
    ];

    // ---------- 5. 无尽模式全局词条（W21+ 每 5 波 3 选 1，B4） ----------
    const MUTATIONS = [
      { id: 'mut_swift',   name: '极速狂潮', mult: 1.20, desc: '所有敌人移速 +25%，无尽积分 ×1.20' },
      { id: 'mut_dual',    name: '双词缀精英', mult: 1.25, desc: '所有精英必带 2 条词缀，无尽积分 ×1.25' },
      { id: 'mut_tax',     name: '战时通胀', mult: 1.15, desc: '商店物价 +25%，无尽积分 ×1.15' },
      { id: 'mut_wither',  name: '枯萎荒原', mult: 1.20, desc: '生命再生与果子回血减半，无尽积分 ×1.20' },
      { id: 'mut_danmaku', name: '弹幕风暴', mult: 1.30, desc: '远程弹速 +20% 且射击冷却 -25%，无尽积分 ×1.30' }
    ];

    const st = {
      formations: 0,
      affixedElites: 0,
      evolutions: 0,
      bossPhases: 0,
      mutationsPicked: 0,
      itemProcs: { orbit_sat: 0, ricochet: 0, revenge_heart: 0, mag_coil: 0, lucky_coin: 0, berserk_mask: 0, flame_boots: 0, scarecrow: 0 },
      evoProcs: { gatling: 0, dragon_breath: 0, prism_laser: 0, cluster_rocket: 0, shadow_blade: 0, reaper_scythe: 0, drone_wrench: 0, frost_watch: 0 }
    };

    let lbSeason = 2; // 默认看 S2 新赛季，可切 S1 荣誉榜

    function itemCnt(items, id) {
      if (!on || !items) return 0;
      let n = 0;
      for (let i = 0; i < items.length; i++) if (items[i] === id) n++;
      return n;
    }

    function hasMut(id) {
      return !!(on && typeof game !== 'undefined' && game && game.s2Muts && game.s2Muts.includes(id));
    }

    function injectItems() {
      if (!on || typeof ITEMS === 'undefined') return;
      for (const it of EXTRA_ITEMS) {
        if (!ITEMS.some(x => x.id === it.id)) ITEMS.push(it);
      }
    }

    function itemAllowed(it) {
      if (!it) return true;
      if (it.s2 && !on) return false;
      return true;
    }

    // ---------- 波次初始化：编队节拍、8 事件、每波状态复位 ----------
    function pickWaveEvent(waveNum) {
      if (!on) return null;
      if (waveNum < 4 || waveNum >= 20 || waveNum === 10 || waveNum === 15) return null;
      if (Math.random() >= (waveNum >= 11 ? 0.58 : 0.45)) return null;
      return WAVE_EVENTS[randInt(0, WAVE_EVENTS.length - 1)];
    }

    function pickEventMonster(evId) {
      if (!on || !evId) return null;
      if (evId === 'bombers' && Math.random() < 0.42) return 'bomber';
      if (evId === 'elites' && Math.random() < 0.24) return Math.random() < 0.55 ? 'bruiser' : 'inferno';
      if (evId === 'elite_rush' && Math.random() < 0.26) return Math.random() < 0.5 ? 'bruiser' : 'inferno';
      if (evId === 'sniper_net' && Math.random() < 0.40) return 'sniper';
      if (evId === 'phalanx_push' && Math.random() < 0.45) return Math.random() < 0.65 ? 'shielder' : 'healer';
      if (evId === 'frenzy_tide' && Math.random() < 0.48) return Math.random() < 0.6 ? 'swarmer' : 'charger';
      return null;
    }

    function buildWaveSchedule(waveNum) {
      const list = [];
      if (waveNum < 2) return list;
      const pool = ['ring'];
      if (waveNum >= 3) pool.push('line');
      if (waveNum >= 5) pool.push('sniper_tri');
      if (waveNum >= 8) pool.push('phalanx');
      if (waveNum >= 9) pool.push('escort');
      const f1 = pool[randInt(0, pool.length - 1)];
      list.push({ at: 0.28, kind: f1, done: false });
      if (waveNum >= 5) {
        const f2 = pool[(pool.indexOf(f1) + 1) % pool.length];
        list.push({ at: 0.66, kind: f2, done: false });
      }
      return list;
    }

    function onWaveStart(waveNum) {
      if (!on || !game) return;
      if (waveNum === 1) {
        game.s2EvoCount = 0;
        game.s2Muts = [];
        game.s2MutMult = 1.0;
        game.s2MatAcc = 0;
      }
      game.s2Formations = buildWaveSchedule(waveNum);
      game.s2Telegraphs = [];
      game.s2BurnZones = [];
      game.s2Bomblets = [];
      game.s2Vortexes = [];
      game.s2BossBubbles = [];
      game.s2ScarecrowUsed = false;
      game.s2RevengeCd = 0;
      game.s2OrbitAng = 0;
      game.s2OrbitHitCd = new Map();
      // 无人机扳手：把玩家自己的炮台标记为随身无人机
      const hasDrone = (game.weapons || []).some(w => w.evolved === 'drone_wrench');
      if (hasDrone && game.turrets) {
        game.turrets.forEach((t, idx) => {
          if (!t.owner) { t.s2Drone = true; t.s2OrbitIdx = idx; }
        });
      }
      if (game.waveEvent && game.waveEvent.id === 'treasure_rain') {
        for (let k = 0; k < 6; k++) {
          game.drops.push({ x: rand(-340, 340), y: rand(-340, 340), kind: 'mat', val: 2, xp: 3, magnet: false });
        }
      }
    }

    function clampArena(v, pad) {
      const lim = HALF_ARENA - (pad || 65);
      return Math.max(-lim, Math.min(lim, v));
    }

    function triggerFormation(kind) {
      if (!on || !game || !game.player) return false;
      const p = game.player;
      const pCnt = isCoopMode() ? Math.max(1, 1 + (game.allies ? game.allies.length : 0)) : 1;
      const maxE = Math.min(95, 16 + game.wave * 4 + (pCnt - 1) * 14);
      const room = maxE - (game.enemies.length + game.spawns.length);
      if (room < 3) return false;
      st.formations++;
      if (kind === 'ring') {
        const n = Math.min(room, Math.min(14, 10 + Math.floor(game.wave / 4)));
        const rad = 285;
        game.s2Telegraphs.push({ type: 'ring', x: p.x, y: p.y, r: rad, color: '#f87171', label: '包围圈警告!', life: 1.2, maxLife: 1.2 });
        for (let i = 0; i < n; i++) {
          const a = (Math.PI * 2 * i) / n;
          const sx = clampArena(p.x + Math.cos(a) * rad), sy = clampArena(p.y + Math.sin(a) * rad);
          game.spawns.push({ x: sx, y: sy, kind: i % 3 === 0 ? 'swarmer' : 'chaser', timer: 1.2, maxTimer: 1.2 });
        }
      } else if (kind === 'line') {
        const n = Math.min(room, 6);
        const side = Math.random() < 0.5 ? -1 : 1;
        const sx = clampArena(p.x + side * 360);
        game.s2Telegraphs.push({ type: 'line', x: sx, y: p.y, side, color: '#fb923c', label: '冲锋纵队!', life: 1.0, maxLife: 1.0 });
        for (let i = 0; i < n; i++) {
          const sy = clampArena(p.y + (i - (n - 1) / 2) * 58);
          game.spawns.push({ x: sx, y: sy, kind: 'charger', timer: 1.0, maxTimer: 1.0 });
        }
      } else if (kind === 'sniper_tri') {
        const n = Math.min(room, game.wave >= 12 ? 4 : 3);
        const rad = 340;
        const pts = [];
        for (let i = 0; i < n; i++) {
          const a = (Math.PI * 2 * i) / n + 0.4;
          const sx = clampArena(p.x + Math.cos(a) * rad), sy = clampArena(p.y + Math.sin(a) * rad);
          pts.push([sx, sy]);
          game.spawns.push({ x: sx, y: sy, kind: 'sniper', timer: 1.1, maxTimer: 1.1 });
        }
        game.s2Telegraphs.push({ type: 'tri', pts, color: '#c084fc', label: '狙击三角网!', life: 1.1, maxLife: 1.1 });
      } else if (kind === 'phalanx') {
        const ang = rand(0, Math.PI * 2);
        const cx = clampArena(p.x + Math.cos(ang) * 300), cy = clampArena(p.y + Math.sin(ang) * 300);
        const perp = ang + Math.PI / 2;
        game.s2Telegraphs.push({ type: 'ring', x: cx, y: cy, r: 90, color: '#60a5fa', label: '盾墙方阵!', life: 1.1, maxLife: 1.1 });
        const shN = Math.min(4, Math.max(2, room - 2));
        for (let i = 0; i < shN; i++) {
          const off = (i - (shN - 1) / 2) * 44;
          game.spawns.push({ x: clampArena(cx + Math.cos(perp) * off), y: clampArena(cy + Math.sin(perp) * off), kind: 'shielder', timer: 1.1, maxTimer: 1.1 });
        }
        for (let i = 0; i < Math.min(2, room - shN); i++) {
          const off = (i - 0.5) * 48;
          game.spawns.push({ x: clampArena(cx + Math.cos(ang) * 52 + Math.cos(perp) * off), y: clampArena(cy + Math.sin(ang) * 52 + Math.sin(perp) * off), kind: 'healer', timer: 1.1, maxTimer: 1.1 });
        }
      } else if (kind === 'escort') {
        const ang = rand(0, Math.PI * 2);
        const cx = clampArena(p.x + Math.cos(ang) * 310), cy = clampArena(p.y + Math.sin(ang) * 310);
        game.s2Telegraphs.push({ type: 'ring', x: cx, y: cy, r: 100, color: '#fbbf24', label: '精英护卫队!', life: 1.1, maxLife: 1.1 });
        game.spawns.push({ x: cx, y: cy, kind: game.wave >= 13 ? 'inferno' : 'bruiser', timer: 1.1, maxTimer: 1.1 });
        const gn = Math.min(6, room - 1);
        for (let i = 0; i < gn; i++) {
          const ga = (Math.PI * 2 * i) / gn;
          game.spawns.push({ x: clampArena(cx + Math.cos(ga) * 65), y: clampArena(cy + Math.sin(ga) * 65), kind: 'swarmer', timer: 1.1, maxTimer: 1.1 });
        }
      }
      return true;
    }

    // ---------- B2 精英词缀生成、效果、渲染与联机同步 ----------
    function applySpawnAttrs(en) {
      if (!on || !en || !game) return;
      // 30% 追击怪获得绕后侧翼偏置（P2）
      if (en.kind === 'chaser' && Math.random() < 0.30) {
        en._flankSide = Math.random() < 0.5 ? 1 : -1;
      }
      // 无尽词条：极速狂潮
      if (hasMut('mut_swift')) en.speed *= 1.25;
      // Boss 三阶段初始化
      if (en.boss) {
        en.s2Phase = 1;
        en.s2Invuln = 0;
        return;
      }
      // 精英词缀：第 6 波起 1 条，第 15 波起至多 2 条（或无尽 mut_dual 必带 2 条）
      if (en.elite && game.wave >= 6) {
        let cnt = 1;
        if (hasMut('mut_dual') || (game.wave >= 15 && Math.random() < 0.55)) cnt = 2;
        const pool = AFFIX_LIST.slice();
        const picked = [];
        for (let k = 0; k < cnt && pool.length; k++) {
          const idx = randInt(0, pool.length - 1);
          picked.push(pool.splice(idx, 1)[0]);
        }
        en.s2Aff = picked;
        st.affixedElites++;
        if (picked.includes('swift')) en.speed *= 1.40;
        if (picked.includes('shield')) {
          en.s2ShieldMax = Math.max(12, Math.round(en.maxHp * 0.30));
          en.s2Shield = en.s2ShieldMax;
        }
        if (picked.includes('vortex')) en.s2VortexCd = 3.2;
        if (picked.includes('vamp')) en.s2VampCd = 1.0;
        // 词缀额外奖励：每条 +50% 材料
        en.mat = Math.round((en.mat || 8) * (1 + 0.5 * picked.length));
      }
    }

    function enemyMoveTarget(en, tg) {
      if (!on || !en || !en._flankSide || !tg) return tg;
      const dx = tg.x - en.x, dy = tg.y - en.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 110 && dist < 440) {
        const nx = -dy / dist, ny = dx / dist;
        return { x: tg.x + nx * 120 * en._flankSide, y: tg.y + ny * 120 * en._flankSide };
      }
      return tg;
    }

    function tickEnemy(en, dt) {
      if (!on || !en || en.dead) return;
      if (en.s2Freeze > 0) { en.s2Freeze = Math.max(0, en.s2Freeze - dt); }
      if (en.s2Invuln > 0) { en.s2Invuln = Math.max(0, en.s2Invuln - dt); }
      // 无尽弹幕风暴：加速远程怪冷却
      if (hasMut('mut_danmaku') && (en.kind === 'spitter' || en.kind === 'sniper' || en.kind === 'inferno' || en.boss)) {
        en.aiTimer -= dt * 0.25;
      }
      // B4 Boss 三阶段切换检测（66% / 33%）
      if (en.boss && en.maxHp > 0) {
        const ratio = en.hp / en.maxHp;
        if ((en.s2Phase || 1) === 1 && ratio <= 0.66) {
          triggerBossPhase(en, 2);
        } else if ((en.s2Phase || 1) === 2 && ratio <= 0.33) {
          triggerBossPhase(en, 3);
        }
      }
      // B2 词缀持续行为
      if (!en.s2Aff || !en.s2Aff.length) return;
      if (en.s2Aff.includes('frenzy') && !en._s2FrenzyOn && en.hp / Math.max(1, en.maxHp) < 0.40) {
        en._s2FrenzyOn = true;
        en.speed *= 1.50;
        addFloatText(en.x, en.y - en.radius - 14, '狂暴!', '#ef4444', 15);
        game.rings.push({ x: en.x, y: en.y, r: 14, maxR: 72, color: '#ef4444', life: 0.3, maxLife: 0.3 });
      }
      if (en.s2Aff.includes('vortex')) {
        en.s2VortexCd = (en.s2VortexCd || 0) - dt;
        if (en.s2VortexCd <= 0) {
          en.s2VortexCd = 4.0;
          game.s2Vortexes.push({ x: en.x, y: en.y, r: 240, life: 1.0, maxLife: 1.0 });
          game.rings.push({ x: en.x, y: en.y, r: 220, maxR: 28, color: '#a855f7', life: 0.45, maxLife: 0.45 });
        }
      }
      if (en.s2Aff.includes('vamp')) {
        en.s2VampCd = (en.s2VampCd || 0) - dt;
        if (en.s2VampCd <= 0) {
          en.s2VampCd = 1.0;
          for (const o of game.enemies) {
            if (!o.dead && o !== en && Math.hypot(o.x - en.x, o.y - en.y) < 155) {
              o.hp = Math.min(o.maxHp, o.hp + Math.max(2, Math.round(o.maxHp * 0.02)));
            }
          }
        }
      }
    }

    function triggerBossPhase(en, nextPhase) {
      en.s2Phase = nextPhase;
      en.s2Invuln = 1.0;
      en.speed *= 1.12;
      st.bossPhases++;
      game.shake = Math.max(game.shake, 1.35);
      const line = nextPhase === 2 ? '「二阶段启动！护卫集结！」' : '「终极狂暴！虚空湮灭！」';
      game.s2BossBubbles.push({ en, text: line, life: 2.8, maxLife: 2.8 });
      game.rings.push({ x: en.x, y: en.y, r: 20, maxR: 230, color: nextPhase === 3 ? '#c084fc' : '#f97316', life: 0.55, maxLife: 0.55 });
      addParticles(en.x, en.y, nextPhase === 3 ? '#c084fc' : '#f97316', 20, 240);
      showToast(`${en.bossName || 'Boss'} 进入第 ${nextPhase} 阶段！`);
      // 召唤 3-4 只护卫 + 一圈警告弹幕
      const escortN = nextPhase === 3 ? 4 : 3;
      for (let k = 0; k < escortN; k++) {
        const a = (Math.PI * 2 * k) / escortN;
        game.spawns.push({ x: clampArena(en.x + Math.cos(a) * 110), y: clampArena(en.y + Math.sin(a) * 110), kind: nextPhase === 3 ? 'ghost' : 'swarmer', timer: 0.85, maxTimer: 0.85 });
      }
      const shots = nextPhase === 3 ? 10 : 6;
      for (let k = 0; k < shots; k++) {
        const a = (Math.PI * 2 * k) / shots;
        game.enemyBullets.push({ x: en.x, y: en.y, vx: Math.cos(a) * 215, vy: Math.sin(a) * 215, dmg: en.dmg, radius: 7, life: 2.6, ek: 'boss' });
      }
    }

    // 护盾词缀与 Boss 转阶段无敌结算（在 damageEnemy 扣血前调用）
    function preDamage(en, finalDmg, isCrit) {
      if (!on || !en) return { dmg: finalDmg, noKb: false };
      if (en.s2Invuln > 0) {
        addFloatText(en.x, en.y - en.radius - 10, '无敌!', '#fde047', 13);
        return { dmg: 0, noKb: true };
      }
      let rem = finalDmg;
      let noKb = false;
      if (en.s2Shield > 0) {
        noKb = true;
        const take = Math.min(en.s2Shield, rem);
        en.s2Shield -= take;
        rem -= take;
        if (en.s2Shield <= 0) {
          addFloatText(en.x, en.y - en.radius - 12, '破盾!', '#60a5fa', 15);
          game.rings.push({ x: en.x, y: en.y, r: 10, maxR: 54, color: '#60a5fa', life: 0.25, maxLife: 0.25 });
        }
      }
      // 幸运硬币：暴击额外掉材料
      const coinCnt = itemCnt(game.items, 'lucky_coin');
      if (isCrit && coinCnt > 0 && Math.random() < coinCnt * 0.05) {
        st.itemProcs.lucky_coin++;
        game.drops.push({ x: en.x + rand(-10, 10), y: en.y + rand(-10, 10), kind: 'mat', val: 1, xp: 1, magnet: false });
      }
      return { dmg: rem, noKb };
    }

    // 击杀联动：分裂词缀、双词缀精英宝箱加成、死神镰计数
    function onKill(en) {
      if (!on || !en || !game) return;
      // 死神镰计数
      for (const w of (game.weapons || [])) {
        if (w.evolved === 'reaper_scythe') {
          w._s2ReaperKills = (w._s2ReaperKills || 0) + 1;
          if (w._s2ReaperKills >= 10) {
            w._s2ReaperKills = 0;
            w._s2ReaperReady = true;
            addFloatText(game.player.x, game.player.y - 34, '死神镰充能!', '#f43f5e', 14);
          }
        }
      }
      // 双词缀精英额外 +10% 宝箱概率
      if (en.elite && !en.boss && en.s2Aff && en.s2Aff.length >= 2 && (game.waveCratesSpawned || 0) < 2 && Math.random() < 0.10) {
        game.waveCratesSpawned = (game.waveCratesSpawned || 0) + 1;
        game.drops.push({ cid: uidCounter++, x: en.x, y: en.y, kind: 'crate', val: 1, magnet: false });
        addFloatText(en.x, en.y - 36, '词缀稀有宝箱!', '#fbbf24', 16);
      }
      // 分裂词缀：死亡生成 3 只小怪
      if (en.s2Aff && en.s2Aff.includes('split') && game.enemies.length < 90) {
        for (let k = 0; k < 3; k++) {
          const a = (Math.PI * 2 * k) / 3;
          game.enemies.push({
            eid: uidCounter++,
            x: clampArena(en.x + Math.cos(a) * 24, 20),
            y: clampArena(en.y + Math.sin(a) * 24, 20),
            vx: 0, vy: 0, kind: 'swarmer', radius: 13,
            hp: Math.max(8, Math.round(en.maxHp * 0.15)),
            maxHp: Math.max(8, Math.round(en.maxHp * 0.15)),
            speed: Math.max(130, en.speed * 1.15), dmg: Math.max(2, en.dmg - 2),
            color: '#2dd4bf', mat: 1, xp: 2, elite: false, boss: false,
            hitFlash: 0.1, aiTimer: 1, aiState: 'move', chargeVx: 0, chargeVy: 0
          });
        }
      }
    }

    // ---------- B3 武器进化与机制道具战斗逻辑 ----------
    function canEvolve(wInst) {
      if (!on || !wInst || !game || wInst.tier !== 3 || wInst.evolved) return null;
      if ((game.s2EvoCount || 0) >= MAX_EVOS_PER_RUN) return null;
      const rec = EVOLUTIONS[wInst.id];
      if (!rec) return null;
      if (!game.items || !game.items.includes(rec.pairItem)) return null;
      const baseP = typeof sdWeaponPrice === 'function' ? sdWeaponPrice(wInst.id, 3, game.wave || 1) : Math.round((WEAPONS[wInst.id].price || 20) * 3);
      const cost = Math.round(baseP * 1.5);
      return { ...rec, cost };
    }

    function doEvolve(slotIdx) {
      if (!on || !game || !game.weapons[slotIdx]) return false;
      const wInst = game.weapons[slotIdx];
      const info = canEvolve(wInst);
      if (!info) return false;
      if (typeof cb1CanPay === 'function' ? !cb1CanPay(info.cost) : game.materials < info.cost) {
        showToast(`材料不足，进化需要 ${info.cost}`);
        return false;
      }
      try { sdCommitUndo(); } catch (e) {}
      game.materials -= info.cost;
      try { cb1OnSpend(info.cost, 1); } catch (e) {}
      wInst.tier = 4;
      wInst.evolved = info.evoId;
      wInst.evoName = info.name;
      game.s2EvoCount = (game.s2EvoCount || 0) + 1;
      st.evolutions++;
      try { SFX.merge(); } catch (e) {}
      showToast(`武器进化成功！【${info.name}】(${info.tag})`);
      try { renderShop(); } catch (e) {}
      try { renderCombatWeaponBar(); } catch (e) {}
      return true;
    }

    function displayWeaponName(wInst, def) {
      if (on && wInst && wInst.evoName) return wInst.evoName;
      return def ? def.name : '';
    }

    function adjustWeaponStats(wInst, ws, owner) {
      if (!on || !wInst || !ws || !game) return ws;
      const isP = !owner || owner === game.player;
      const items = isP ? game.items : (owner.items || []);
      // 狂战士面具：损失血量越高伤害越高（最多 +40%）
      if (itemCnt(items, 'berserk_mask') > 0 && game.player) {
        const effMax = isP ? (getEffectiveStats().maxHp || 20) : (owner.maxHp || 20);
        const curHp = isP ? game.player.hp : owner.hp;
        const miss = Math.max(0, Math.min(1, 1 - curHp / Math.max(1, effMax)));
        if (miss > 0.05) {
          ws.dmg = Math.max(1, Math.round(ws.dmg * (1 + miss * 0.40)));
          st.itemProcs.berserk_mask++;
        }
      }
      // 加特林：连射预热最高 +80% 攻速
      if (wInst.evolved === 'gatling' && (wInst._s2Spin || 0) > 0) {
        ws.cd = Math.max(0.06, ws.cd / (1 + wInst._s2Spin * 0.80));
        st.evoProcs.gatling++;
      }
      // 死神镰充能：下次挥斩范围 ×2、伤害 ×1.5
      if (wInst.evolved === 'reaper_scythe' && wInst._s2ReaperReady) {
        ws.range = Math.round(ws.range * 2.0);
        ws.dmg = Math.round(ws.dmg * 1.5);
      }
      return ws;
    }

    function onWeaponFire(wInst, ws, wx, wy) {
      if (!on || !wInst) return;
      if (wInst.evolved === 'gatling') {
        wInst._s2Spin = Math.min(1, (wInst._s2Spin || 0) + 0.14);
        wInst._s2SpinIdle = 1.0;
      }
      if (wInst.evolved === 'reaper_scythe' && wInst._s2ReaperReady) {
        wInst._s2ReaperReady = false;
        st.evoProcs.reaper_scythe++;
        game.rings.push({ x: wx, y: wy, r: 24, maxR: ws.range, color: '#f43f5e', life: 0.28, maxLife: 0.28 });
      }
    }

    function tagNewBullet(b, wInst) {
      if (!on || !b) return;
      if (wInst && wInst.evolved) b.s2Evo = wInst.evolved;
      const items = (b.own && b.own.items) ? b.own.items : (game && game.items);
      if (itemCnt(items, 'ricochet') > 0 && !b.s2Bounced) b.s2Bounce = 1;
    }

    function onBulletHit(b, en) {
      if (!on || !b || !en || !game) return;
      // 龙息霰弹：留下 2s 燃烧地面区
      if (b.s2Evo === 'dragon_breath') {
        st.evoProcs.dragon_breath++;
        if (game.s2BurnZones.length < 28) {
          game.s2BurnZones.push({ x: b.x, y: b.y, r: 44, dmg: Math.max(3, Math.round(b.dmg * 0.45)), life: 2.0, maxLife: 2.0, tick: 0.15 });
        }
      }
      // 棱镜激光：折射至附近 2 名敌人
      if (b.s2Evo === 'prism_laser' && !b._s2Refracted) {
        b._s2Refracted = true;
        const cands = game.enemies.filter(o => !o.dead && o !== en && Math.hypot(o.x - en.x, o.y - en.y) < 250)
          .sort((a, c) => Math.hypot(a.x - en.x, a.y - en.y) - Math.hypot(c.x - en.x, c.y - en.y)).slice(0, 2);
        for (const o of cands) {
          st.evoProcs.prism_laser++;
          damageEnemy(o, Math.max(2, Math.round(b.dmg * 0.65)), b.crit, b.critMult, 25, en.x, en.y);
          game.rings.push({ x: o.x, y: o.y, r: 6, maxR: 28, color: '#38bdf8', life: 0.2, maxLife: 0.2 });
        }
      }
      // 集束火箭：爆裂 4 枚子雷
      if (b.s2Evo === 'cluster_rocket' && !b._s2Clustered) {
        b._s2Clustered = true;
        st.evoProcs.cluster_rocket++;
        for (let k = 0; k < 4; k++) {
          const a = (Math.PI * 2 * k) / 4 + 0.4;
          game.s2Bomblets.push({
            x: b.x, y: b.y, vx: Math.cos(a) * 190, vy: Math.sin(a) * 190,
            dmg: Math.max(5, Math.round(b.dmg * 0.5)), r: 58, life: 0.35
          });
        }
      }
      // 冰封手表：累计 3 次减速冻结 1.0s
      if (b.s2Evo === 'frost_watch' && !en.dead) {
        en._s2Frost = (en._s2Frost || 0) + 1;
        if (en._s2Frost >= 3) {
          en._s2Frost = 0;
          en.s2Freeze = Math.max(en.s2Freeze || 0, 1.0);
          st.evoProcs.frost_watch++;
          addFloatText(en.x, en.y - en.radius - 16, '冰封!', '#67e8f9', 15);
          game.rings.push({ x: en.x, y: en.y, r: 10, maxR: en.radius * 1.9, color: '#67e8f9', life: 0.32, maxLife: 0.32 });
        }
      }
      // 弹射弹簧：向附近另一敌人弹射 1 次
      if ((b.s2Bounce || 0) > 0) {
        let best = null, bestD = 260;
        for (const o of game.enemies) {
          if (o.dead || o === en || (b.hitSet && b.hitSet.has(o))) continue;
          const d = Math.hypot(o.x - b.x, o.y - b.y);
          if (d < bestD) { bestD = d; best = o; }
        }
        if (best) {
          b.s2Bounce--;
          b.s2Bounced = true;
          st.itemProcs.ricochet++;
          const spd = Math.hypot(b.vx, b.vy) || 640;
          const ang = Math.atan2(best.y - b.y, best.x - b.x);
          game.bullets.push({
            x: b.x, y: b.y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd,
            dmg: Math.max(1, Math.round(b.dmg * 0.75)), crit: b.crit, critMult: b.critMult,
            pierce: 0, own: b.own, life: 0.55, radius: b.radius, color: '#38bdf8',
            wid: b.wid, tier: b.tier, s2Bounced: true, hitSet: new Set([en])
          });
        }
      }
    }

    function onDash(actor, dx, dy) {
      if (!on || !actor || !game) return;
      const isP = actor === game.player;
      const items = isP ? game.items : (actor.items || []);
      const weapons = isP ? game.weapons : (actor.weapons || []);
      // 冲刺火靴：在脚下留下 2 秒燃烧区
      if (itemCnt(items, 'flame_boots') > 0) {
        st.itemProcs.flame_boots++;
        for (let k = 0; k < 2; k++) {
          game.s2BurnZones.push({
            x: actor.x - dx * k * 34, y: actor.y - dy * k * 34,
            r: 42, dmg: Math.max(4, Math.round(6 + game.wave * 2.2)), life: 2.0, maxLife: 2.0, tick: 0.1
          });
        }
      }
      // 影刃：冲刺释放 3 把飞刀
      const sb = weapons.find(w => w.evolved === 'shadow_blade');
      if (sb) {
        st.evoProcs.shadow_blade++;
        const baseA = Math.atan2(dy || 0, dx || 1);
        const ws = getWeaponStats(sb);
        for (const off of [-0.32, 0, 0.32]) {
          const a = baseA + off;
          game.bullets.push({
            x: actor.x, y: actor.y, vx: Math.cos(a) * 760, vy: Math.sin(a) * 760,
            dmg: Math.max(6, Math.round(ws.dmg * 0.85)), crit: ws.crit, critMult: ws.critMult,
            pierce: 1, own: isP ? null : actor, life: 0.55, radius: 5.5, color: '#e2e8f0',
            wid: 'pistol', tier: 4, hitSet: new Set()
          });
        }
      }
    }

    function onPlayerHurt(p) {
      if (!on || !p || !game) return;
      // 复仇之心：受击发射 8 向反击弹幕（2s CD）
      if (itemCnt(game.items, 'revenge_heart') > 0 && (game.s2RevengeCd || 0) <= 0) {
        game.s2RevengeCd = 2.0;
        st.itemProcs.revenge_heart++;
        const dmg = Math.max(8, Math.round((12 + game.wave * 3) * (1 + (game.stats.dmgPct || 0) / 100)));
        for (let k = 0; k < 8; k++) {
          const a = (Math.PI * 2 * k) / 8;
          game.bullets.push({
            x: p.x, y: p.y, vx: Math.cos(a) * 580, vy: Math.sin(a) * 580,
            dmg, crit: game.stats.crit || 5, critMult: 1.6, pierce: 1, own: null,
            life: 0.65, radius: 5.5, color: '#f43f5e', wid: 'smg', tier: 3, hitSet: new Set()
          });
        }
        game.rings.push({ x: p.x, y: p.y, r: 12, maxR: 76, color: '#f43f5e', life: 0.28, maxLife: 0.28 });
      }
    }

    function tryScarecrowSave(p) {
      if (!on || !p || !game || game.s2ScarecrowUsed) return false;
      if (itemCnt(game.items, 'scarecrow') <= 0) return false;
      game.s2ScarecrowUsed = true;
      st.itemProcs.scarecrow++;
      p.hp = 1;
      p.invuln = 1.05;
      addFloatText(p.x, p.y - 36, '替身稻草人保命!', '#fde047', 17);
      game.rings.push({ x: p.x, y: p.y, r: 16, maxR: 130, color: '#fde047', life: 0.4, maxLife: 0.4 });
      return true;
    }

    function onPickupMat(val) {
      if (!on || !game || itemCnt(game.items, 'mag_coil') <= 0) return;
      game.s2MatAcc = (game.s2MatAcc || 0) + (val || 1);
      if (game.s2MatAcc >= 20) {
        game.s2MatAcc -= 20;
        st.itemProcs.mag_coil++;
        const p = game.player;
        const dmg = Math.max(10, Math.round((16 + game.wave * 4) * (1 + (game.stats.dmgPct || 0) / 100)));
        game.rings.push({ x: p.x, y: p.y, r: 18, maxR: 185, color: '#38bdf8', life: 0.36, maxLife: 0.36 });
        addFloatText(p.x, p.y - 32, '磁暴震荡!', '#38bdf8', 15);
        for (const en of game.enemies) {
          if (!en.dead && Math.hypot(en.x - p.x, en.y - p.y) <= 185 + en.radius) {
            damageEnemy(en, dmg, game.stats.crit || 5, 1.5, 95, p.x, p.y);
          }
        }
      }
    }

    function hostTick(dt) {
      if (!on || !game || state !== 'playing' || net.mode === 'client') return;
      if (game.s2RevengeCd > 0) game.s2RevengeCd = Math.max(0, game.s2RevengeCd - dt);
      // 1. 编队节拍调度
      if (game.s2Formations && !game._rigtest && game.waveMaxTime > 0) {
        const prog = 1 - game.waveTime / game.waveMaxTime;
        for (const f of game.s2Formations) {
          if (!f.done && prog >= f.at) {
            f.done = true;
            triggerFormation(f.kind);
          }
        }
      }
      // 2. 加特林预热衰减
      for (const w of (game.weapons || [])) {
        if (w.evolved === 'gatling' && (w._s2Spin || 0) > 0) {
          w._s2SpinIdle = (w._s2SpinIdle || 0) - dt;
          if (w._s2SpinIdle <= 0) w._s2Spin = Math.max(0, w._s2Spin - dt * 1.4);
        }
      }
      // 3. 无人机扳手随身跟随
      if (game.turrets && game.player) {
        const tNow = game.animTime || 0;
        for (let i = 0; i < game.turrets.length; i++) {
          const tr = game.turrets[i];
          if (!tr.s2Drone) continue;
          st.evoProcs.drone_wrench++;
          const ang = tNow * 2.0 + (tr.s2OrbitIdx || i) * 2.1;
          const tx = game.player.x + Math.cos(ang) * 76;
          const ty = game.player.y + Math.sin(ang) * 76;
          tr.x += (tx - tr.x) * Math.min(1, dt * 8);
          tr.y += (ty - tr.y) * Math.min(1, dt * 8);
        }
      }
      // 4. 轨道卫星
      const satN = itemCnt(game.items, 'orbit_sat');
      if (satN > 0 && game.player) {
        const orbs = satN >= 2 ? 3 : 2;
        game.s2OrbitAng = (game.s2OrbitAng || 0) + dt * 3.1;
        const dmg = Math.max(6, Math.round((9 + game.wave * 2.5) * (1 + (game.stats.dmgPct || 0) / 100)));
        const now = game.animTime || 0;
        for (let k = 0; k < orbs; k++) {
          const a = game.s2OrbitAng + (Math.PI * 2 * k) / orbs;
          const ox = game.player.x + Math.cos(a) * 86;
          const oy = game.player.y + Math.sin(a) * 86;
          for (const en of game.enemies) {
            if (en.dead) continue;
            if (Math.hypot(en.x - ox, en.y - oy) < en.radius + 14) {
              const last = game.s2OrbitHitCd.get(en.eid) || -9;
              if (now - last >= 0.42) {
                game.s2OrbitHitCd.set(en.eid, now);
                st.itemProcs.orbit_sat++;
                damageEnemy(en, dmg, game.stats.crit || 5, 1.5, 45, ox, oy);
              }
            }
          }
        }
      }
      // 5. 燃烧地面区（龙息霰弹 / 冲刺火靴）
      for (let i = (game.s2BurnZones || []).length - 1; i >= 0; i--) {
        const z = game.s2BurnZones[i];
        z.life -= dt;
        z.tick -= dt;
        if (z.tick <= 0) {
          z.tick = 0.35;
          for (const en of game.enemies) {
            if (!en.dead && Math.hypot(en.x - z.x, en.y - z.y) <= z.r + en.radius) {
              damageEnemy(en, z.dmg, 0, 1, 0, z.x, z.y);
            }
          }
        }
        if (z.life <= 0) game.s2BurnZones.splice(i, 1);
      }
      // 6. 集束子雷
      for (let i = (game.s2Bomblets || []).length - 1; i >= 0; i--) {
        const bm = game.s2Bomblets[i];
        bm.x += bm.vx * dt; bm.y += bm.vy * dt;
        bm.vx *= 0.92; bm.vy *= 0.92;
        bm.life -= dt;
        if (bm.life <= 0) {
          game.rings.push({ x: bm.x, y: bm.y, r: 8, maxR: bm.r, color: '#fb923c', life: 0.24, maxLife: 0.24 });
          addParticles(bm.x, bm.y, '#fb923c', 8, 160);
          for (const en of game.enemies) {
            if (!en.dead && Math.hypot(en.x - bm.x, en.y - bm.y) <= bm.r + en.radius) {
              damageEnemy(en, bm.dmg, 10, 1.5, 65, bm.x, bm.y);
            }
          }
          game.s2Bomblets.splice(i, 1);
        }
      }
      // 7. 引力漩涡牵引
      for (let i = (game.s2Vortexes || []).length - 1; i >= 0; i--) {
        const vx = game.s2Vortexes[i];
        vx.life -= dt;
        const p = game.player;
        if (p) {
          const dx = vx.x - p.x, dy = vx.y - p.y, d = Math.hypot(dx, dy);
          if (d > 24 && d < vx.r) {
            p.x = clampArena(p.x + (dx / d) * 85 * dt, 24);
            p.y = clampArena(p.y + (dy / d) * 85 * dt, 24);
          }
        }
        if (vx.life <= 0) game.s2Vortexes.splice(i, 1);
      }
      // 8. 预警与 Boss 台词气泡计时
      for (let i = (game.s2Telegraphs || []).length - 1; i >= 0; i--) {
        game.s2Telegraphs[i].life -= dt;
        if (game.s2Telegraphs[i].life <= 0) game.s2Telegraphs.splice(i, 1);
      }
      for (let i = (game.s2BossBubbles || []).length - 1; i >= 0; i--) {
        game.s2BossBubbles[i].life -= dt;
        if (game.s2BossBubbles[i].life <= 0) game.s2BossBubbles.splice(i, 1);
      }
    }

    // ---------- 世界绘制：燃烧区、轨道卫星、编队预警、词缀光环与护盾、Boss 气泡 ----------
    function drawWorld(c, t) {
      if (!on || !game) return;
      // 燃烧地面区
      for (const z of (game.s2BurnZones || [])) {
        const al = Math.min(1, z.life / 0.5) * 0.42;
        c.save();
        c.fillStyle = `rgba(249, 115, 22, ${al.toFixed(3)})`;
        c.strokeStyle = `rgba(254, 215, 170, ${(al * 1.4).toFixed(3)})`;
        c.lineWidth = 2;
        c.beginPath(); c.arc(z.x, z.y, z.r, 0, Math.PI * 2); c.fill(); c.stroke();
        c.restore();
      }
      // 集束子雷
      for (const bm of (game.s2Bomblets || [])) {
        c.save();
        c.fillStyle = '#fb923c'; c.strokeStyle = '#fef08a'; c.lineWidth = 2;
        c.beginPath(); c.arc(bm.x, bm.y, 7, 0, Math.PI * 2); c.fill(); c.stroke();
        c.restore();
      }
      // 编队预警图形
      for (const tl of (game.s2Telegraphs || [])) {
        const pulse = 0.45 + 0.35 * Math.sin(t * 14);
        c.save();
        c.strokeStyle = tl.color; c.globalAlpha = pulse; c.lineWidth = 3;
        c.setLineDash([10, 8]);
        if (tl.type === 'ring') {
          c.beginPath(); c.arc(tl.x, tl.y, tl.r, 0, Math.PI * 2); c.stroke();
        } else if (tl.type === 'line') {
          c.beginPath(); c.moveTo(tl.x, tl.y - 160); c.lineTo(tl.x, tl.y + 160); c.stroke();
        } else if (tl.type === 'tri' && tl.pts && tl.pts.length >= 3) {
          c.beginPath(); c.moveTo(tl.pts[0][0], tl.pts[0][1]);
          for (let k = 1; k < tl.pts.length; k++) c.lineTo(tl.pts[k][0], tl.pts[k][1]);
          c.closePath(); c.stroke();
        }
        c.setLineDash([]);
        c.restore();
      }
      // 轨道卫星
      const satN = itemCnt(game.items, 'orbit_sat');
      if (satN > 0 && game.player && net.mode !== 'client') {
        const orbs = satN >= 2 ? 3 : 2;
        for (let k = 0; k < orbs; k++) {
          const a = (game.s2OrbitAng || 0) + (Math.PI * 2 * k) / orbs;
          const ox = game.player.x + Math.cos(a) * 86;
          const oy = game.player.y + Math.sin(a) * 86;
          c.save();
          c.fillStyle = '#38bdf8'; c.strokeStyle = '#ffffff'; c.lineWidth = 2;
          c.beginPath(); c.arc(ox, oy, 9, 0, Math.PI * 2); c.fill(); c.stroke();
          c.restore();
        }
      }
      // Boss 阶段台词气泡
      for (const bb of (game.s2BossBubbles || [])) {
        if (!bb.en || bb.en.dead) continue;
        c.save();
        c.font = '800 13px PotatoSans, "PingFang SC", sans-serif';
        const tw = c.measureText(bb.text).width + 18;
        const bx = bb.en.x - tw / 2, by = bb.en.y - bb.en.radius - 58;
        c.fillStyle = 'rgba(15, 23, 42, 0.9)'; c.strokeStyle = '#fbbf24'; c.lineWidth = 2;
        c.beginPath(); c.roundRect(bx, by, tw, 26, 8); c.fill(); c.stroke();
        c.fillStyle = '#fef08a'; c.textAlign = 'center'; c.textBaseline = 'middle';
        c.fillText(bb.text, bb.en.x, by + 13);
        c.restore();
      }
    }

    function drawEnemyAffixes(c, x, y, r, affList, shieldPct, frozen, invuln) {
      if (!on) return;
      if (frozen) {
        c.save();
        c.fillStyle = 'rgba(103, 232, 249, 0.28)'; c.strokeStyle = '#67e8f9'; c.lineWidth = 2;
        c.beginPath(); c.arc(x, y, r + 5, 0, Math.PI * 2); c.fill(); c.stroke();
        c.restore();
      }
      if (invuln) {
        c.save();
        c.strokeStyle = '#fde047'; c.lineWidth = 3.5;
        c.beginPath(); c.arc(x, y, r + 9, 0, Math.PI * 2); c.stroke();
        c.restore();
      }
      if (affList && affList.length) {
        const a0 = AFFIXES[affList[0]];
        if (a0) {
          c.save();
          c.strokeStyle = a0.color; c.lineWidth = 2.4; c.globalAlpha = 0.85;
          c.beginPath(); c.ellipse(x, y + r * 0.72, r * 1.15, r * 0.42, 0, 0, Math.PI * 2); c.stroke();
          const tag = affList.map(k => (AFFIXES[k] ? AFFIXES[k].short : '')).join('·');
          c.font = '900 10px PotatoSans, "PingFang SC", sans-serif';
          c.textAlign = 'center';
          c.strokeStyle = '#0f172a'; c.lineWidth = 3;
          c.strokeText(tag, x, y - r - 18);
          c.fillStyle = a0.color;
          c.fillText(tag, x, y - r - 18);
          c.restore();
        }
      }
      if (shieldPct > 0) {
        const bw = r * 1.8;
        c.save();
        c.fillStyle = 'rgba(15, 23, 42, 0.85)';
        c.fillRect(x - bw / 2, y - r - 14, bw, 4);
        c.fillStyle = '#60a5fa';
        c.fillRect(x - bw / 2, y - r - 14, bw * Math.min(1, shieldPct), 4);
        c.restore();
      }
    }

    // 联机快照：可选扩展第 7 项（旧客机自动忽略）
    function netEnemyEntry(e, baseArr) {
      if (on && e && e.s2Aff && e.s2Aff.length) {
        baseArr.push(e.s2Aff);
      }
      return baseArr;
    }

    // ---------- B4 无尽模式 W21+ 每 5 波词条 3 选 1 弹窗 ----------
    function maybePromptMutation(nextWave, onDone) {
      if (!on || !endlessMode || nextWave < 21 || ((nextWave - 21) % 5 !== 0) || net.mode === 'client') {
        onDone();
        return;
      }
      if (!game.s2Muts) game.s2Muts = [];
      let avail = MUTATIONS.filter(m => !game.s2Muts.includes(m.id));
      if (!avail.length) avail = MUTATIONS.slice();
      const picks = [];
      const pool = avail.slice();
      while (picks.length < 3 && pool.length) {
        picks.push(pool.splice(randInt(0, pool.length - 1), 1)[0]);
      }
      let ov = document.getElementById('s2MutOverlay');
      if (!ov) {
        ov = document.createElement('div');
        ov.id = 's2MutOverlay';
        ov.style.cssText = 'position:fixed;inset:0;z-index:90;background:rgba(10,12,20,0.84);display:none;align-items:center;justify-content:center;padding:16px;';
        document.body.appendChild(ov);
      }
      ov.innerHTML = `<div style="max-width:460px;width:100%;background:#1e1b26;border:3px solid #f59e0b;border-radius:16px;padding:18px;color:#f8fafc;text-align:center;">
        <div style="font-size:20px;font-weight:900;color:#fbbf24;margin-bottom:4px;">无尽第 ${nextWave} 波 · 全局词条</div>
        <div style="font-size:13px;color:#cbd5e1;margin-bottom:14px;">选 1 项环境挑战，叠加无尽积分倍率（当前 ×${(game.s2MutMult || 1).toFixed(2)}）</div>
        <div id="s2MutList" style="display:flex;flex-direction:column;gap:10px;">
          ${picks.map(m => `<button type="button" data-mut="${m.id}" style="padding:12px;border-radius:10px;border:2px solid #fbbf24;background:#2a2536;color:#fff;text-align:left;cursor:pointer;">
            <div style="font-weight:900;font-size:15px;color:#fde047;">${m.name} <span style="float:right;color:#38bdf8;">×${m.mult.toFixed(2)}</span></div>
            <div style="font-size:12px;color:#cbd5e1;margin-top:4px;">${m.desc}</div>
          </button>`).join('')}
        </div>
      </div>`;
      ov.style.display = 'flex';
      ov.querySelectorAll('[data-mut]').forEach(btn => {
        btn.addEventListener('click', () => {
          const m = MUTATIONS.find(x => x.id === btn.dataset.mut);
          if (m) {
            if (!game.s2Muts.includes(m.id)) game.s2Muts.push(m.id);
            game.s2MutMult = Math.min(3.0, Math.round(((game.s2MutMult || 1) * m.mult) * 100) / 100);
            st.mutationsPicked++;
            showToast(`无尽词条已激活：${m.name}（总倍率 ×${game.s2MutMult.toFixed(2)}）`);
          }
          ov.style.display = 'none';
          onDone();
        });
      });
    }

    function priceMult() {
      return hasMut('mut_tax') ? 1.25 : 1.0;
    }

    function healMult() {
      return hasMut('mut_wither') ? 0.5 : 1.0;
    }

    // ---------- 排行榜 S2 / S1 荣誉榜切换 ----------
    function augmentRunPayload(pl) {
      if (!on || !pl) return pl;
      pl.sv = 2;
      if (typeof endlessMode !== 'undefined' && endlessMode && game) {
        pl.endlessWave = game.wave | 0;
        pl.mutMult = game.s2MutMult || 1.0;
      }
      return pl;
    }

    function seasonQuery() {
      return on ? ('&season=' + lbSeason) : '';
    }

    function seasonToggleHtml() {
      if (!on) return '';
      return `<div id="s2SeasonBar" style="display:flex;gap:8px;justify-content:center;margin:6px 0 8px;">
        <button type="button" data-s2season="2" style="padding:5px 12px;border-radius:8px;border:2px solid ${lbSeason === 2 ? '#fbbf24' : '#475569'};background:${lbSeason === 2 ? '#451a03' : '#1e293b'};color:#fff;font-weight:800;font-size:12px;cursor:pointer;">S2 新赛季</button>
        <button type="button" data-s2season="1" style="padding:5px 12px;border-radius:8px;border:2px solid ${lbSeason === 1 ? '#fbbf24' : '#475569'};background:${lbSeason === 1 ? '#451a03' : '#1e293b'};color:#fff;font-weight:800;font-size:12px;cursor:pointer;">S1 荣誉榜</button>
      </div>`;
    }

    function setSeason(s) {
      lbSeason = (s === 1) ? 1 : 2;
      return lbSeason;
    }

    const api = {
      VER: 's2-20261204',
      on,
      EXTRA_ITEMS,
      EVOLUTIONS,
      AFFIXES,
      WAVE_EVENTS,
      MUTATIONS,
      st,
      get lbSeason() { return lbSeason; },
      setSeason,
      injectItems,
      itemAllowed,
      pickWaveEvent,
      pickEventMonster,
      onWaveStart,
      triggerFormation,
      applySpawnAttrs,
      enemyMoveTarget,
      tickEnemy,
      preDamage,
      onKill,
      canEvolve,
      doEvolve,
      displayWeaponName,
      adjustWeaponStats,
      onWeaponFire,
      tagNewBullet,
      onBulletHit,
      onDash,
      onPlayerHurt,
      tryScarecrowSave,
      onPickupMat,
      hostTick,
      drawWorld,
      drawEnemyAffixes,
      netEnemyEntry,
      maybePromptMutation,
      priceMult,
      healMult,
      augmentRunPayload,
      seasonQuery,
      seasonToggleHtml
    };
    try { window.__s2 = api; } catch (e) {}
    return api;
  })();
  // ===== end [S2] 公共模块 =====
