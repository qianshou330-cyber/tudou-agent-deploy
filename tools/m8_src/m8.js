  /* ===== [CHAR_RULE][DANGER] M8 S3 赛季：角色规则化 + 6 新原创角色 + 危险 0-5 + 辅助滑块 + S3 榜 ===== */
  const M8 = (function () {
    const q = location.search || '';
    const charRuleOn = !/(?:^|[?&])nocharrule=1(?:&|$)/.test(q);
    const dangerOn = !/(?:^|[?&])nodanger=1(?:&|$)/.test(q);
    const unlockAll = /(?:^|[?&])(?:unlock|cb1_unlock)=1(?:&|$)/.test(q);

    const UNLOCK_KEY = 'tudou_s3_unlocks_v1';
    const ASSIST_KEY = 'tudou_m8_assist';
    const MIG_KEY = 'tudou_s3_clears_migrated';

    let unlocks = { chars: [], dashKills: 0 };
    try {
      const raw = localStorage.getItem(UNLOCK_KEY);
      if (raw) {
        const p = JSON.parse(raw);
        if (p && Array.isArray(p.chars)) unlocks.chars = p.chars;
        if (p && typeof p.dashKills === 'number') unlocks.dashKills = p.dashKills;
      }
    } catch (e) {}
    function saveUnlocks() { try { localStorage.setItem(UNLOCK_KEY, JSON.stringify(unlocks)); } catch (e) {} }

    let assist = { hp: 100, dmg: 100 };
    try {
      const raw = localStorage.getItem(ASSIST_KEY);
      if (raw) {
        const p = JSON.parse(raw);
        if (p) {
          assist.hp = clamp(Math.round((Number(p.hp) || 100) / 5) * 5, 50, 100);
          assist.dmg = clamp(Math.round((Number(p.dmg) || 100) / 5) * 5, 50, 100);
        }
      }
    } catch (e) {}
    function saveAssist() { try { localStorage.setItem(ASSIST_KEY, JSON.stringify(assist)); } catch (e) {} }
    function isAssistMode() { return dangerOn && (assist.hp < 100 || assist.dmg < 100); }

    let lbDangerFilter = null; // null = 全部, 0..5 = 指定危险等级
    let _selfBoomCd = 0;
    let _detDropCd = 0;
    let _stillSec = 0;
    let _waveKillsStart = 0;

    // --- G5 危险 0-5 阶梯 ---
    const DANGER_DEFS = [
      { id: 0, name: '危险 0', shortName: '危险0', hpMult: 0.82, dmgMult: 0.80, spawnMult: 0.88, matMult: 1.00, bossFan: 1, desc: '入门友好，怪更脆更缓' },
      { id: 1, name: '危险 1', shortName: '危险1', hpMult: 1.05, dmgMult: 1.03, spawnMult: 1.02, matMult: 1.00, bossFan: 2, desc: '经典普通难度' },
      { id: 2, name: '危险 2', shortName: '危险2', hpMult: 1.15, dmgMult: 1.08, spawnMult: 1.09, matMult: 1.08, bossFan: 2, hasForecast: true, desc: '精英强化 + 商店波次预告' },
      { id: 3, name: '危险 3', shortName: '危险3', hpMult: 1.22, dmgMult: 1.11, spawnMult: 1.16, matMult: 1.15, bossFan: 3, hasForecast: true, desc: '困难：高血高压精英潮' },
      { id: 4, name: '危险 4', shortName: '危险4', hpMult: 1.38, dmgMult: 1.20, spawnMult: 1.25, matMult: 1.22, bossFan: 3, hasForecast: true, extraAggro: true, desc: '高压异变：怪物提速 + 更多远程狙击' },
      { id: 5, name: '危险 5', shortName: '危险5', hpMult: 1.52, dmgMult: 1.27, spawnMult: 1.34, matMult: 1.30, bossFan: 4, hasForecast: true, extraAggro: true, dualBoss: true, desc: '噩梦：第 20 波双 Boss 同台' }
    ];

    // --- G4 6 个新原创规则角色（手绘立绘 icons/char_<id>@2x.webp，零 emoji）---
    const NEW_CHARS = [
      {
        id: 'onearm', name: '独臂土豆', emoji: '', color: '#e0a96d', weapon: 'smg', maxWeapons: 1,
        desc: '只能装备 1 把武器，武器伤害 ×2、攻速 +50%；专属冲刺【单手装填】短冷却冲刺',
        shortStats: '限 1 武 · 伤害 ×2 · +50% 攻速',
        skillName: '单手装填', skillHint: '3.0 秒短 CD 疾冲',
        bonuses: { maxHp: 21, attackSpeed: 50 },
        locked: true, s3UnlockDesc: '只用 1 把武器通过第 10 波'
      },
      {
        id: 'ironhead', name: '铁头土豆', emoji: '', color: '#94a3b8', weapon: 'cleaver', noWeapons: true, maxWeapons: 0,
        desc: '不能拿武器；超短冷却【铁头撞击】冲刺撞人巨额伤害，受击原地爆炸清场',
        shortStats: '0 武器 · 撞击巨伤 · 受击爆炸',
        skillName: '铁头撞击', skillHint: '1.8 秒冲刺撞爆沿途敌人',
        bonuses: { maxHp: 34, armor: 4, speedPct: 12, meleeDmg: 8 },
        locked: true, s3UnlockDesc: '冲刺累计击杀 300 个敌人'
      },
      {
        id: 'turretbro', name: '站桩土豆', emoji: '', color: '#60a5fa', weapon: 'pistol',
        desc: '移动时不能开火；站定不动时攻速 +55%、护甲 +2',
        shortStats: '移动停火 · 站定 +55% 攻速 +2 护甲',
        skillName: '架枪稳姿', skillHint: '快速换位后立刻架枪',
        bonuses: { maxHp: 20, armor: 0, rangedDmg: 2 },
        locked: true, s3UnlockDesc: '单波内连续 15 秒不移动'
      },
      {
        id: 'loudmouth', name: '大嗓门土豆', emoji: '', color: '#f97316', weapon: 'shotgun',
        desc: '敌人数量 +50%，击杀材料与经验 +60%，越打越肥',
        shortStats: '怪多 +50% · 材料经验 +60%',
        skillName: '高声挑衅', skillHint: '冲刺震退近身怪群',
        bonuses: { maxHp: 22, dmgPct: 6, pickupRange: 45 },
        locked: true, s3UnlockDesc: '单波击杀 200 个敌人'
      },
      {
        id: 'pacifist', name: '和平土豆', emoji: '', color: '#34d399', weapon: 'cleaver', noWeapons: true, maxWeapons: 0,
        desc: '不能攻击也无法装武器；每波结束按场上存活敌人数发放高额材料与经验',
        shortStats: '不攻击 · 活怪结账 · 高闪避高再生',
        skillName: '礼貌绕行', skillHint: '2.4 秒闪避滑步',
        bonuses: { maxHp: 24, hpRegen: 2, dodge: 13, speedPct: 12, harvesting: 8 },
        locked: true, s3UnlockDesc: '以 0 把武器撑过第 5 波'
      },
      {
        id: 'sprout', name: '豆苗土豆', emoji: '', color: '#84cc16', weapon: 'knife', noLevelPicks: true,
        desc: '升级不能选属性强化；所有商店道具的基础属性效果 ×2',
        shortStats: '不选升级 · 道具属性 ×2 · +6 收获',
        skillName: '破土新芽', skillHint: '冲刺并小幅回复生命',
        bonuses: { maxHp: 20, armor: 1, harvesting: 6, fortune: 4 },
        locked: true, s3UnlockDesc: '单局同时拥有 15 件道具'
      }
    ];

    // --- 注入数据：DIFFS、老角色增强与规则、6 个新角色、存档迁移 ---
    function injectData() {
      if (dangerOn && typeof DIFFS !== 'undefined') {
        DIFFS.length = 0;
        DANGER_DEFS.forEach(d => DIFFS.push({ ...d }));
        // 自动迁移旧 3 档通关星级（1->2, 2->4, 3->6），不丢任何进度
        try {
          if (!localStorage.getItem(MIG_KEY)) {
            const map = { 1: 2, 2: 4, 3: 6 };
            let changed = false;
            Object.keys(charClears || {}).forEach(k => {
              const v = charClears[k];
              if (map[v]) { charClears[k] = map[v]; changed = true; }
            });
            if (changed) localStorage.setItem('tudou_agent_clears_v1', JSON.stringify(charClears));
            localStorage.setItem(MIG_KEY, '1');
          }
        } catch (e) {}
        if (selectedDiff === 0) selectedDiff = 1; // 默认从危险 1（经典普通）起步
      }

      if (charRuleOn && typeof CHARACTERS !== 'undefined') {
        // P1-5 数值平衡：加强 ranger / shopkeeper / orchard / vampire(补偿-20%最大生命) 开局属性，并更新 6 老角色标志规则文案
        const patchBase = {
          brawler:    { shortStats: '+6 近战 · 近战伤 +30% · 远程 −40%', ruleDesc: '近战武器伤害 +30%，冲撞减冷却', ruleCost: '远程武器伤害 −40%' },
          ranger:     { bonuses: { maxHp: 21, rangedDmg: 8, crit: 12, range: 60 }, shortStats: '+8 远程 · 射程 +30% · 不出近战', ruleDesc: '射程额外 +30%，定身瞄准暴击 +15%', ruleCost: '商店不会刷新近战武器' },
          engineer:   { bonuses: { maxHp: 21, harvesting: 13, hpRegen: 2, extraTurrets: 1 }, shortStats: '炮台随收获强成长 · 武器伤 −25%', ruleDesc: '炮台伤害随收获成长（+0.40×收获）', ruleCost: '自身武器伤害 −25%' },
          demoman:    { shortStats: '+15% 伤害 · 爆炸范围 +40% · 近爆自伤', ruleDesc: '爆炸半径 +40%，爆炸击杀连锁再爆', ruleCost: '贴身 75 像素内爆炸会自伤 20%' },
          vampire:    { bonuses: { maxHp: 26, armor: 1, lifeSteal: 18, speedPct: 12, attackSpeed: 12, dmgPct: 12 }, shortStats: '窃取翻倍 · 再生无效 · 生命 −20%', ruleDesc: '生命窃取翻倍，溢出变血盾', ruleCost: '生命再生归零，最大生命 −20%' },
          detective:  { shortStats: '暴击掉材料 · +18% 暴击 · 伤害 −10%', ruleDesc: '暴击时额外掉落材料（0.45s 冷却）', ruleCost: '基础伤害 −10%' },
          shopkeeper: { bonuses: { maxHp: 21, harvesting: 10, dmgPct: 6 }, shortStats: '21 生命 · +10 收获 · +6% 伤害' },
          orchard:    { bonuses: { maxHp: 28, hpRegen: 2, meleeDmg: 6, dmgPct: 6 }, shortStats: '28 生命 · +2 再生 · +6 近战' }
        };
        for (const ch of CHARACTERS) {
          const p = patchBase[ch.id];
          if (!p) continue;
          if (p.bonuses) ch.bonuses = { ...ch.bonuses, ...p.bonuses };
          if (p.shortStats) ch.shortStats = p.shortStats;
          if (p.ruleDesc && CB1 && CB1.RULE_TXT && CB1.RULE_TXT[ch.id]) {
            CB1.RULE_TXT[ch.id].desc = p.ruleDesc;
            CB1.RULE_TXT[ch.id].cost = p.ruleCost;
          }
        }
        if (CB1 && CB1.RULE) {
          CB1.RULE.brawler.ranged_weapon_dmg_mult = 0.60;
          CB1.RULE.engineer.turret_dmg_per_harvest = 0.40;
        }
        for (const nc of NEW_CHARS) {
          if (!CHARACTERS.some(c => c.id === nc.id)) CHARACTERS.push({ ...nc, bonuses: { ...nc.bonuses } });
          if (CB1 && CB1.DASH_CD) {
            CB1.DASH_CD.onearm = 3.0; CB1.DASH_CD.ironhead = 1.8; CB1.DASH_CD.turretbro = 3.2;
            CB1.DASH_CD.loudmouth = 3.5; CB1.DASH_CD.pacifist = 2.4; CB1.DASH_CD.sprout = 3.2;
          }
          if (CB1 && CB1.RULE_TXT) {
            CB1.RULE_TXT[nc.id] = { name: nc.skillName, desc: nc.desc, cost: nc.s3UnlockDesc ? ('解锁：' + nc.s3UnlockDesc) : '' };
          }
        }
      }
    }

    function registerIcons() {
      if (!charRuleOn) return;
      for (const nc of NEW_CHARS) {
        const u = 'icons/char_' + nc.id + '@2x.webp';
        HAND_DRAWN_URLS['hero_' + nc.id] = u;
        HAND_DRAWN_URLS['hero_' + nc.id + '_combat'] = u;
      }
    }

    function isS3Char(cid) { return NEW_CHARS.some(c => c.id === cid); }
    function isUnlocked(cid) {
      if (!isS3Char(cid)) return null; // 交回原 cb1Unlocked
      if (unlockAll || (typeof CB1_Q !== 'undefined' && CB1_Q.unlock)) return true;
      return unlocks.chars.indexOf(cid) >= 0;
    }
    function unlockChar(cid) {
      if (!isS3Char(cid)) return;
      if (unlocks.chars.indexOf(cid) >= 0) return;
      unlocks.chars.push(cid);
      saveUnlocks();
      const ch = NEW_CHARS.find(c => c.id === cid);
      showToast(`新特工解锁：${ch ? ch.name : cid}！`);
      try { SFX.levelUp(); } catch (e) {}
    }

    function curCharId() { return (game && game.char && game.char.id) || 'balanced'; }
    function maxWeaponSlots(cid) {
      if (!charRuleOn) return 6;
      cid = cid || curCharId();
      if (cid === 'onearm') return 1;
      if (cid === 'ironhead' || cid === 'pacifist') return 0;
      return 6;
    }
    function canOfferWeapon(wid) {
      if (!charRuleOn || !WEAPONS[wid]) return true;
      const cid = curCharId();
      if (maxWeaponSlots(cid) <= 0) return false;
      if (cid === 'ranger' && WEAPONS[wid].type === 'melee') return false;
      return true;
    }
    function canFireWeapons() {
      if (!charRuleOn || !game || !game.player) return true;
      const cid = curCharId();
      if (cid === 'ironhead' || cid === 'pacifist') return false;
      if (cid === 'turretbro') {
        const spd = Math.hypot(game.player.vx || 0, game.player.vy || 0);
        if (spd > 16) return false;
      }
      return true;
    }

    // --- G4 常驻属性修正 ---
    function applyStaticMods(eff, cid) {
      if (!charRuleOn) return eff;
      cid = cid || curCharId();
      if (cid === 'ranger') {
        eff.range = (eff.range || 0) + Math.round(Math.max(0, eff.range || 0) * 0.30) + 60;
      } else if (cid === 'vampire') {
        eff.lifeSteal = (eff.lifeSteal || 0) * 2;
        eff.hpRegen = 0;
        eff.maxHp = Math.max(10, Math.round((eff.maxHp || 20) * 0.80));
      } else if (cid === 'detective') {
        eff.dmgPct = (eff.dmgPct || 0) - 10;
      } else if (cid === 'turretbro' && game && game.player) {
        const moving = Math.hypot(game.player.vx || 0, game.player.vy || 0) > 16;
        if (!moving) {
          eff.attackSpeed = (eff.attackSpeed || 0) + 55;
          eff.armor = (eff.armor || 0) + 2;
        }
      }
      return eff;
    }

    // --- G4 武器伤害修正 ---
    function adjustWeaponStats(ws, wInst) {
      if (!charRuleOn || !ws || !ws.def) return ws;
      const cid = curCharId();
      if (cid === 'brawler' && ws.def.type === 'melee') {
        ws.dmg = Math.max(1, Math.round(ws.dmg * 1.30));
      } else if (cid === 'engineer') {
        ws.dmg = Math.max(1, Math.round(ws.dmg * 0.75));
      } else if (cid === 'onearm') {
        ws.dmg = Math.max(1, Math.round(ws.dmg * 2.0));
      }
      return ws;
    }

    // --- G4 爆破范围 +40% 与贴身自伤 20% ---
    function adjustSplashRadius(r) {
      if (!charRuleOn || !r) return r;
      if (curCharId() === 'demoman') return Math.round(r * 1.40);
      return r;
    }
    function onExplosion(x, y, radius, dmg) {
      if (!charRuleOn || curCharId() !== 'demoman' || !game || !game.player) return;
      if (_selfBoomCd > 0) return;
      const p = game.player;
      if (Math.hypot(p.x - x, p.y - y) < 75) {
        _selfBoomCd = 0.6;
        const selfDmg = Math.max(1, Math.round((dmg || 10) * 0.20));
        if (p.hp > 1) {
          p.hp = Math.max(1, p.hp - selfDmg);
          addFloatText(p.x, p.y - 34, `贴爆自伤 -${selfDmg}`, '#fb923c', 13);
        }
      }
    }

    // --- G4 侦探暴击掉材料 + 冲刺击杀追踪 ---
    function onEnemyDamaged(enemy, isCrit, killed) {
      if (!charRuleOn || !enemy) return;
      if (isCrit && curCharId() === 'detective' && _detDropCd <= 0) {
        _detDropCd = 0.45;
        game.drops.push({ x: enemy.x, y: enemy.y, kind: 'mat', val: 1, xp: 1, magnet: false });
      }
      if (killed && game && game.player && (game.player.dashTime || 0) > 0) {
        unlocks.dashKills = (unlocks.dashKills || 0) + 1;
        if (unlocks.dashKills >= 300) unlockChar('ironhead');
        else if (unlocks.dashKills % 20 === 0) saveUnlocks();
      }
    }

    // --- G4 铁头土豆受击爆炸 ---
    function onPlayerHurt(p) {
      if (!charRuleOn || !p || curCharId() !== 'ironhead') return;
      const eff = getEffectiveStats();
      const bd = Math.round(30 + (game.wave || 1) * 10 + (eff.maxHp || 20) * 1.2);
      spawnExplosion(p.x, p.y, 150);
      game.rings.push({ x: p.x, y: p.y, r: 16, maxR: 150, color: '#94a3b8', life: 0.34, maxLife: 0.34 });
      addFloatText(p.x, p.y - 40, '铁头反震!', '#e2e8f0', 15);
      for (const en of [...game.enemies]) {
        if (!en.dead && Math.hypot(en.x - p.x, en.y - p.y) < 150 + en.radius) {
          damageEnemy(en, bd, 15, 1.6, 130, p.x, p.y);
        }
      }
    }

    // --- G4 新角色专属冲刺 ---
    function onDash(o, dx, dy) {
      if (!charRuleOn || !o) return false;
      const cid = cb1Cid(o);
      if (!isS3Char(cid)) return false;
      if (cid === 'ironhead') {
        o.dashTime = 0.24; o.invuln = Math.max(o.invuln || 0, 0.42);
        o.dashVx = dx * 860; o.dashVy = dy * 860;
        const eff = cb1Stats(o);
        const dmg = Math.round(40 + (game.wave || 1) * 14 + (eff.meleeDmg || 0) * 3);
        o._m8IronDmg = dmg;
        addFloatText(o.x, o.y - 30, '铁头冲撞!', '#cbd5e1', 14);
        return true;
      } else if (cid === 'sprout') {
        o.dashTime = 0.18; o.invuln = Math.max(o.invuln || 0, 0.32);
        o.dashVx = dx * 760; o.dashVy = dy * 760;
        cb1Heal(o, 2);
        addFloatText(o.x, o.y - 30, '破土新芽 +2血', '#84cc16', 13);
        return true;
      } else if (cid === 'loudmouth') {
        o.dashTime = 0.18; o.invuln = Math.max(o.invuln || 0, 0.32);
        o.dashVx = dx * 760; o.dashVy = dy * 760;
        game.rings.push({ x: o.x, y: o.y, r: 16, maxR: 130, color: '#f97316', life: 0.28, maxLife: 0.28 });
        for (const en of game.enemies) {
          if (en.dead || en.boss) continue;
          const d = Math.hypot(en.x - o.x, en.y - o.y);
          if (d < 130) {
            const ang = Math.atan2(en.y - o.y, en.x - o.x);
            en.x = clamp(en.x + Math.cos(ang) * 70, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);
            en.y = clamp(en.y + Math.sin(ang) * 70, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);
          }
        }
        return true;
      } else {
        o.dashTime = 0.18; o.invuln = Math.max(o.invuln || 0, 0.34);
        o.dashVx = dx * 780; o.dashVy = dy * 780;
        return true;
      }
    }

    // --- 每帧 tick（冷却、铁头冲撞伤害、站桩解锁检测）---
    function hostTick(dt) {
      if (_selfBoomCd > 0) _selfBoomCd = Math.max(0, _selfBoomCd - dt);
      if (_detDropCd > 0) _detDropCd = Math.max(0, _detDropCd - dt);
      if (!game || !game.player) return;
      const p = game.player;
      // 站桩解锁检测：任意角色单波连续 15 秒不移动
      if (Math.hypot(p.vx || 0, p.vy || 0) <= 12) {
        _stillSec += dt;
        if (_stillSec >= 15) unlockChar('turretbro');
      } else {
        _stillSec = 0;
      }
      // 铁头土豆冲刺碰撞巨伤
      if (charRuleOn && curCharId() === 'ironhead' && (p.dashTime || 0) > 0) {
        if (!p._m8Hit) p._m8Hit = new Set();
        const dmg = p._m8IronDmg || (40 + (game.wave || 1) * 14);
        for (const en of [...game.enemies]) {
          if (en.dead || p._m8Hit.has(en.eid)) continue;
          if (Math.hypot(en.x - p.x, en.y - p.y) < p.radius + en.radius + 26) {
            p._m8Hit.add(en.eid);
            damageEnemy(en, dmg, 20, 1.6, 150, p.x, p.y);
            game.rings.push({ x: en.x, y: en.y, r: 10, maxR: 54, color: '#cbd5e1', life: 0.2, maxLife: 0.2 });
          }
        }
      } else if (p._m8Hit) {
        p._m8Hit = null;
      }
    }

    // --- 波次开始/结束钩子（和平土豆活怪结账、双 Boss、角色解锁检测）---
    function onWaveStart(waveNum) {
      _stillSec = 0;
      _waveKillsStart = (game && game.kills) || 0;
      // G5 危险 5 第 20 波双 Boss（伴生机械屠夫霸主）
      if (dangerOn && game && game.diff && game.diff.dualBoss && waveNum === 20) {
        queueSpawn('boss_mid', 220, -240);
        showToast('危险 5 警报：双 Boss 同台降临！');
      }
      syncAssistUI();
    }
    function onWaveFinish(waveNum) {
      if (!game) return;
      const cid = curCharId();
      // 和平土豆：按存活敌人数给材料与经验
      if (charRuleOn && cid === 'pacifist') {
        const alive = (game.enemies || []).filter(e => !e.dead).length;
        if (alive > 0) {
          const matGain = alive * 2;
          const xpGain = alive * 3;
          game.materials += matGain;
          gainXp(xpGain);
          showToast(`和平结账：放生 ${alive} 只怪，获得 +${matGain} 材料`);
        }
      }
      // 解锁挑战检测
      const wk = (game.kills || 0) - _waveKillsStart;
      if (wk >= 200) unlockChar('loudmouth');
      if (waveNum >= 10 && (game.weapons || []).length <= 1) unlockChar('onearm');
      if (waveNum >= 5 && (game.weapons || []).length === 0) unlockChar('pacifist');
      if ((game.items || []).length >= 15) unlockChar('sprout');
    }
    function onItemAcquire() {
      if (game && (game.items || []).length >= 15) unlockChar('sprout');
    }

    // --- 豆苗土豆道具属性 ×2 + 升级不选属性 ---
    function itemEffectMult() { return (charRuleOn && curCharId() === 'sprout') ? 2 : 1; }
    function skipLevelPicks() { return charRuleOn && curCharId() === 'sprout'; }

    // --- 大嗓门土豆 +50% 刷怪 / +60% 材料与经验 ---
    function spawnRateMult() { return (charRuleOn && curCharId() === 'loudmouth') ? 1.5 : 1.0; }
    function maxEnemyMult() { return (charRuleOn && curCharId() === 'loudmouth') ? 1.5 : 1.0; }
    function matXpMult() { return (charRuleOn && curCharId() === 'loudmouth') ? 1.6 : 1.0; }

    // --- G5 怪物生成系数（危险伤害 + D4 高压提速 + 辅助滑块）---
    function enemyHpFactor() { return dangerOn ? (assist.hp / 100) : 1; }
    function enemyDmgFactor(dCfg) {
      const dm = (dangerOn && dCfg && dCfg.dmgMult) ? dCfg.dmgMult : 1.0;
      return dm * (dangerOn ? (assist.dmg / 100) : 1.0);
    }
    function enemySpeedFactor(dCfg) { return (dangerOn && dCfg && dCfg.extraAggro) ? 1.10 : 1.0; }
    function bossP3DmgMult(en) { return (en && en.boss && (en.s2Phase || 1) >= 3) ? 0.90 : 1.0; }

    // --- G5 危险 0-5 按钮渲染与逐级解锁 ---
    function maxUnlockedDanger(cid) {
      if (!dangerOn) return 2;
      if (unlockAll || (typeof CB1_Q !== 'undefined' && CB1_Q.unlock)) return 5;
      const stars = (charClears && charClears[cid]) || 0; // stars = maxCleared + 1
      return clamp(Math.max(1, stars), 1, 5); // 危险 0 与 危险 1 默认全开放，通关 D1(stars=2) 开 D2...
    }
    function renderDangerButtons() {
      if (!dangerOn) return;
      const row = document.getElementById('diffRow');
      if (!row) return;
      row.classList.add('m8-danger-row');
      const maxU = maxUnlockedDanger(selectedCharId);
      if (selectedDiff > maxU) selectedDiff = maxU;
      row.innerHTML = DANGER_DEFS.map(d => {
        const locked = d.id > maxU;
        const act = (!locked && selectedDiff === d.id);
        return `<button class="diff-btn${act ? ' active' : ''}${locked ? ' m8-d-locked' : ''}" data-diff="${d.id}" type="button" title="${locked ? ('需用当前角色通关危险 ' + (d.id - 1)) : d.desc}">${d.shortName}</button>`;
      }).join('');
      row.querySelectorAll('.diff-btn').forEach(btn => {
        btn.addEventListener('click', () => {
          const id = Number(btn.getAttribute('data-diff')) || 0;
          if (id > maxUnlockedDanger(selectedCharId)) {
            showToast(`用当前特工通关危险 ${id - 1} 后解锁危险 ${id}`);
            return;
          }
          selectedDiff = id;
          row.querySelectorAll('.diff-btn').forEach(b => b.classList.toggle('active', Number(b.getAttribute('data-diff')) === id));
        });
      });
    }

    // --- G5 第 11-18 波商店精英/怪群预告（危险 2+）---
    const FORECAST_MAP = {
      11: '重装狂暴怪与远程狙击集结，优先补充护甲或射程',
      12: '精英领主现身，击杀可抢夺稀有宝箱',
      13: '分裂虫与幽灵成群袭来，备好穿透或范围清屏',
      14: '高密度治疗怪+盾卫推进，优先集火高爆发',
      15: '中后期 Boss【外星母体】降临，保持移速与回复',
      16: '双线冲锋与自爆潮，留好冲刺躲避爆炸',
      17: '高频精英与远程弹幕混合波，叠高闪避与吸血',
      18: '终战前最后高危怪群，把握机会合成 T3/T4 武器'
    };
    function renderShopForecast() {
      const ov = document.getElementById('shopOverlay');
      if (!ov) return;
      let bar = document.getElementById('m8ForecastBar');
      if (!bar) {
        const hdr = ov.querySelector('.shop-header');
        if (!hdr) return;
        bar = document.createElement('div');
        bar.id = 'm8ForecastBar';
        hdr.insertAdjacentElement('afterend', bar);
      }
      const nextW = (game && game.wave ? game.wave + 1 : 0);
      const show = dangerOn && game && game.diff && game.diff.id >= 2 && nextW >= 11 && nextW <= 18;
      if (!show) { bar.classList.remove('show'); return; }
      const txt = FORECAST_MAP[nextW] || '高危精英怪群逼近，做好战备';
      const ico = (typeof UI_ICONS !== 'undefined' && UI_ICONS.warn) ? UI_ICONS.warn(15) : '';
      bar.innerHTML = `${ico}<span><b>第 ${nextW} 波预告</b>：${txt}</span>`;
      bar.classList.add('show');
    }

    // --- G5 辅助滑块 UI（设置面板内）---
    function syncAssistUI() {
      const am = isAssistMode();
      let badge = document.getElementById('m8AssistBadge');
      if (!badge && document.body) {
        badge = document.createElement('div');
        badge.id = 'm8AssistBadge';
        badge.textContent = '辅助模式 · 本局不计入排行榜';
        document.body.appendChild(badge);
      }
      if (badge) badge.classList.toggle('show', am && (state === 'playing' || state === 'shop'));
      const note = document.getElementById('m8AssistNote');
      if (note) note.textContent = am ? '已开启辅助减负：本局不计入排行榜，恢复 100% 后自动恢复上榜' : '默认 100% 正常计分；下调后转为辅助模式（不计入排行榜）';
    }
    function initAssistPanel() {
      if (!dangerOn) return;
      const stack = document.querySelector('#paSettingsOverlay .btn-stack');
      if (!stack || document.getElementById('m8AssistPanel')) return;
      const panel = document.createElement('div');
      panel.id = 'm8AssistPanel';
      panel.className = 'm8-assist-panel';
      panel.innerHTML = `
        <div class="m8-assist-title"><span>辅助难度滑块</span><span>50%–100%</span></div>
        <label class="pa-vol-row"><span>敌人血量</span><input id="m8AssistHp" type="range" min="50" max="100" step="5" value="${assist.hp}"><b id="m8AssistHpVal">${assist.hp}%</b></label>
        <label class="pa-vol-row"><span>敌人伤害</span><input id="m8AssistDmg" type="range" min="50" max="100" step="5" value="${assist.dmg}"><b id="m8AssistDmgVal">${assist.dmg}%</b></label>
        <div id="m8AssistNote" class="m8-assist-note"></div>
      `;
      const closeBtn = document.getElementById('paTCloseBtn');
      if (closeBtn && closeBtn.parentNode === stack) stack.insertBefore(panel, closeBtn);
      else stack.appendChild(panel);
      const hpIn = document.getElementById('m8AssistHp');
      const dmgIn = document.getElementById('m8AssistDmg');
      const hpV = document.getElementById('m8AssistHpVal');
      const dmgV = document.getElementById('m8AssistDmgVal');
      const onChg = () => {
        assist.hp = clamp(Number(hpIn.value) || 100, 50, 100);
        assist.dmg = clamp(Number(dmgIn.value) || 100, 50, 100);
        hpV.textContent = assist.hp + '%';
        dmgV.textContent = assist.dmg + '%';
        saveAssist();
        syncAssistUI();
      };
      hpIn.addEventListener('input', onChg);
      dmgIn.addEventListener('input', onChg);
      syncAssistUI();
    }

    // --- G5 S3 排行榜扩展（sv=3, danger, assistMod, S3/S2/S1 切换 + 危险筛选）---
    let lbSeason = dangerOn ? 3 : 2;
    function setSeason(s) { lbSeason = (s === 1 || s === 2 || s === 3) ? s : (dangerOn ? 3 : 2); return lbSeason; }
    function setDangerFilter(d) { lbDangerFilter = (d === null || d === '' || isNaN(Number(d))) ? null : clamp(Number(d), 0, 5); return lbDangerFilter; }
    function lbQueryExtra() {
      let q2 = '&season=' + lbSeason;
      if (dangerOn && lbSeason === 3 && lbDangerFilter !== null) q2 += '&danger=' + lbDangerFilter;
      return q2;
    }
    function lbToggleHtml() {
      const sBtns = [
        [3, 'S3 赛季'], [2, 'S2 赛季'], [1, 'S1 荣誉榜']
      ].map(([sv, lbl]) => `<button type="button" data-s2season="${sv}" style="padding:5px 10px;border-radius:8px;border:2px solid ${lbSeason === sv ? '#fbbf24' : '#475569'};background:${lbSeason === sv ? '#451a03' : '#1e293b'};color:#fff;font-weight:800;font-size:12px;cursor:pointer;">${lbl}</button>`).join('');
      let dBar = '';
      if (dangerOn && lbSeason === 3) {
        const opts = [[null, '全部'], [0, '危险0'], [1, '危险1'], [2, '危险2'], [3, '危险3'], [4, '危险4'], [5, '危险5']];
        dBar = `<div class="m8-danger-filter">${opts.map(([dv, lbl]) => `<button type="button" class="m8-df-btn${lbDangerFilter === dv ? ' active' : ''}" data-m8df="${dv === null ? 'all' : dv}">${lbl}</button>`).join('')}</div>`;
      }
      return `<div id="s2SeasonBar" style="display:flex;gap:6px;justify-content:center;margin:6px 0 6px;">${sBtns}</div>${dBar}`;
    }
    function augmentRunPayload(pl) {
      if (!pl) return pl;
      if (dangerOn) {
        pl.sv = 3;
        pl.danger = (game && game.diff && game.diff.id != null) ? game.diff.id : (typeof selectedDiff === 'number' ? selectedDiff : 1);
        pl.assistMod = isAssistMode();
      }
      return pl;
    }
    function shouldSubmitLb() {
      if (isAssistMode()) {
        try { showToast('辅助模式对局不计入排行榜'); } catch (e) {}
        return false;
      }
      return true;
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initAssistPanel);
    else setTimeout(initAssistPanel, 0);

    const api = {
      VER: 'v2-s3-20261204',
      charRuleOn, dangerOn, NEW_CHARS, DANGER_DEFS,
      get assist() { return { ...assist }; },
      setAssist(hp, dmg) {
        assist.hp = clamp(Number(hp) || 100, 50, 100);
        assist.dmg = clamp(Number(dmg) || 100, 50, 100);
        saveAssist();
        const hi = document.getElementById('m8AssistHp'), di = document.getElementById('m8AssistDmg');
        if (hi) { hi.value = assist.hp; const v = document.getElementById('m8AssistHpVal'); if (v) v.textContent = assist.hp + '%'; }
        if (di) { di.value = assist.dmg; const v = document.getElementById('m8AssistDmgVal'); if (v) v.textContent = assist.dmg + '%'; }
        syncAssistUI();
      },
      isAssistMode, injectData, registerIcons,
      isS3Char, isUnlocked, unlockChar,
      maxWeaponSlots, canOfferWeapon, canFireWeapons,
      applyStaticMods, adjustWeaponStats, adjustSplashRadius, onExplosion,
      onEnemyDamaged, onPlayerHurt, onDash, hostTick, onWaveStart, onWaveFinish, onItemAcquire,
      itemEffectMult, skipLevelPicks, spawnRateMult, maxEnemyMult, matXpMult,
      enemyHpFactor, enemyDmgFactor, enemySpeedFactor, bossP3DmgMult,
      maxUnlockedDanger, renderDangerButtons, renderShopForecast, syncAssistUI,
      get lbSeason() { return lbSeason; }, setSeason,
      get lbDangerFilter() { return lbDangerFilter; }, setDangerFilter,
      lbQueryExtra, lbToggleHtml, augmentRunPayload, shouldSubmitLb
    };
    window.__m8 = api;
    return api;
  })();
  /* ===== end [CHAR_RULE][DANGER] ===== */
