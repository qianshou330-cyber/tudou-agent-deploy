  /* ===== [TAG_SET][ITEM_TRADE] M7b 武器6件质变套装 + 20件原创取舍/触发道具 ===== */
  const M7B = (function () {
    const q = location.search || '';
    const tagSetOn = !/(?:^|[?&])notagset=1(?:&|$)/.test(q);
    const itemTradeOn = !/(?:^|[?&])noitemtrade=1(?:&|$)/.test(q);

    const st = {
      rapidCnt: 0,
      bladeHits: 0,
      voltCnt: 0,
      sodaTimer: 0,
      waveBonus: {},
      waveBonusTxt: '',
      mines: [],
      bolts: []
    };

    // --- G2 8 武器类别 6 件质变描述 ---
    const SYN6_DESC = {
      '枪械': '+90射程 +22%攻速 · 子弹+1穿透',
      '速射': '+38%攻速 · 每10发必暴击',
      '精准': '+25%暴击 · 暴击击杀溅射',
      '重型': '+38%伤害 +14生命 · 命中10%眩晕',
      '利刃': '+18近战 +12%吸血 · 每5击回1血',
      '原始': '+24最大生命 · 低血增伤最高+25%',
      '科技': '+9再生 +25%攻速 · 每波临时无人机',
      '工程': '+3炮台 · 被围自动震爆清场'
    };

    // --- G3 6 件基础道具改版（增强收益 + 明确代价）---
    const BASE_REBALANCE = {
      glasses:  { desc: '+12% 暴击率，+45 射程，−4% 移速', effects: { crit: 12, range: 45, speedPct: -4 } },
      coffee:   { desc: '+18% 攻击速度，−3 最大生命', effects: { attackSpeed: 18, maxHp: -3 } },
      vest:     { desc: '+4 护甲，+8 最大生命，−5% 移速', effects: { armor: 4, maxHp: 8, speedPct: -5 } },
      fang:     { desc: '+9% 生命窃取，+12% 伤害，−2 生命再生', effects: { lifeSteal: 9, dmgPct: 12, hpRegen: -2 } },
      scope:    { desc: '+8 远程伤害，+14% 伤害，−6% 攻速', effects: { rangedDmg: 8, dmgPct: 14, attackSpeed: -6 } },
      dumbbell: { desc: '+9 近战伤害，+14% 伤害，−5% 移速', effects: { meleeDmg: 9, dmgPct: 14, speedPct: -5 } }
    };

    // --- G3 20 件原创取舍 / 触发道具（全部配齐手绘 icons/item_<id>@2x.webp，零 emoji）---
    const NEW_ITEMS = [
      { id: 'hard_biscuit',    name: '压缩饼干',   emoji: '', tier: 1, price: 24, desc: '+12 最大生命，−5% 移速', effects: { maxHp: 12, speedPct: -5 } },
      { id: 'gambler_die',     name: '赌徒骰',     emoji: '', tier: 2, price: 34, maxStack: 2, desc: '每波开始随机 1 项属性 +10，另 1 项 −5', effects: {} },
      { id: 'iced_soda',       name: '冰镇汽水',   emoji: '', tier: 1, price: 28, maxStack: 2, desc: '冲刺后 2 秒攻速 +30%，−1 护甲', effects: { armor: -1 } },
      { id: 'mine_pack',       name: '地雷背包',   emoji: '', tier: 2, price: 36, maxStack: 2, desc: '受击时原地掉落地雷炸伤敌人，−1 护甲', effects: { armor: -1 } },
      { id: 'mash_armor',      name: '土豆泥护甲', emoji: '', tier: 2, price: 36, desc: '+3 护甲，−8% 闪避', effects: { armor: 3, dodge: -8 } },
      { id: 'lucky_cat',       name: '招财猫',     emoji: '', tier: 2, price: 40, maxStack: 2, desc: '每存 50 材料伤害 +1%（单件最多 +20%），−4 收获', effects: { harvesting: -4 } },
      { id: 'chili_oil',       name: '辣油瓶',     emoji: '', tier: 1, price: 26, desc: '+15% 伤害，−5% 攻速', effects: { dmgPct: 15, attackSpeed: -5 } },
      { id: 'steel_spring',    name: '弹簧鞋垫',   emoji: '', tier: 1, price: 26, desc: '+14% 移速，+8% 闪避，−4 最大生命', effects: { speedPct: 14, dodge: 8, maxHp: -4 } },
      { id: 'rust_scope',      name: '生锈瞄准镜', emoji: '', tier: 1, price: 28, desc: '+55 射程，+10% 暴击，−6% 攻速', effects: { range: 55, crit: 10, attackSpeed: -6 } },
      { id: 'blood_chalice',   name: '鲜血圣杯',   emoji: '', tier: 3, price: 52, desc: '+10% 生命窃取，+16% 伤害，−3 生命再生', effects: { lifeSteal: 10, dmgPct: 16, hpRegen: -3 } },
      { id: 'lead_vest',       name: '重铅马甲',   emoji: '', tier: 3, price: 50, desc: '+5 护甲，+14 最大生命，−10% 移速', effects: { armor: 5, maxHp: 14, speedPct: -10 } },
      { id: 'overclock_chip',  name: '超频芯片',   emoji: '', tier: 3, price: 54, desc: '+26% 攻速，−2 护甲', effects: { attackSpeed: 26, armor: -2 } },
      { id: 'brass_knuckle',   name: '铜指虎',     emoji: '', tier: 2, price: 36, desc: '+10 近战伤害，−4 远程伤害', effects: { meleeDmg: 10, rangedDmg: -4 } },
      { id: 'sniper_bipod',    name: '狙击脚架',   emoji: '', tier: 2, price: 38, desc: '+10 远程伤害，+40 射程，−6% 移速', effects: { rangedDmg: 10, range: 40, speedPct: -6 } },
      { id: 'volt_capacitor',  name: '蓄电电容',   emoji: '', tier: 3, price: 54, maxStack: 2, desc: '每第 6 次攻击释放连锁闪电（3 怪），−6% 攻速', effects: { attackSpeed: -6 } },
      { id: 'greed_pouch',     name: '贪婪钱袋',   emoji: '', tier: 2, price: 34, desc: '+22 收获，+10 鸿运，−6% 伤害', effects: { harvesting: 22, fortune: 10, dmgPct: -6 } },
      { id: 'thorn_cloak',     name: '荆棘披风',   emoji: '', tier: 2, price: 38, maxStack: 2, desc: '受击向周围反弹护甲与波次伤害，−6% 闪避', effects: { dodge: -6 } },
      { id: 'frost_flask',     name: '寒霜药瓶',   emoji: '', tier: 2, price: 40, maxStack: 2, desc: '暴击使敌人减速 2 秒，+6% 暴击，−4% 移速', effects: { crit: 6, speedPct: -4 } },
      { id: 'adrenaline_shot', name: '肾上腺素',   emoji: '', tier: 3, price: 52, maxStack: 2, desc: '生命低于 45% 时攻速 +35%、移速 +15%，−6 最大生命', effects: { maxHp: -6 } },
      { id: 'ancient_totem',   name: '远古图腾',   emoji: '', tier: 4, price: 68, maxStack: 1, desc: '每波开始扣 3 血，+30% 伤害，+12% 暴击', effects: { dmgPct: 30, crit: 12 } }
    ];

    function injectData() {
      if (tagSetOn && typeof SYNERGIES !== 'undefined') {
        Object.keys(SYN6_DESC).forEach(k => {
          if (SYNERGIES[k] && SYNERGIES[k].desc) SYNERGIES[k].desc[2] = SYN6_DESC[k];
        });
      }
      if (itemTradeOn && typeof ITEMS !== 'undefined') {
        for (const it of ITEMS) {
          const rb = BASE_REBALANCE[it.id];
          if (rb) { it.desc = rb.desc; it.effects = { ...rb.effects }; }
        }
        for (const ni of NEW_ITEMS) {
          if (!ITEMS.some(x => x.id === ni.id)) ITEMS.push({ ...ni, effects: { ...ni.effects } });
        }
      }
    }
    function registerIcons() {
      if (!itemTradeOn) return;
      for (const ni of NEW_ITEMS) {
        HAND_DRAWN_URLS['item_' + ni.id] = 'icons/item_' + ni.id + '@2x.webp';
      }
    }

    function synLv(tag) {
      if (!tagSetOn || typeof getActiveSynergies !== 'function' || !game || !game.weapons) return 0;
      for (const s of getActiveSynergies()) if (s.tag === tag) return s.lv;
      return 0;
    }
    function hasSyn6(tag) { return synLv(tag) >= 3; }
    function itemCnt(id) { return (itemTradeOn && game && game.items) ? sdItemCount(game.items, id) : 0; }

    // --- 商店武器卡套装预览角标 ---
    function shopSynChip(offer) {
      if (!tagSetOn || !offer || offer.kind !== 'weapon' || offer.sold || !WEAPONS[offer.id]) return '';
      const cur = {};
      for (const s of getActiveSynergies()) cur[s.tag] = s.count;
      let best = null;
      for (const tg of (WEAPONS[offer.id].tags || [])) {
        const nxt = (cur[tg] || 0) + 1;
        const req = nxt <= 2 ? 2 : (nxt <= 4 ? 4 : 6);
        const comp = (nxt === 2 || nxt === 4 || nxt === 6);
        if (!best || (comp && !best.comp) || (comp === best.comp && nxt > best.nxt)) {
          best = { tg, nxt, req, comp };
        }
      }
      if (!best) return '';
      const txt = best.comp ? `凑齐 ${best.tg} ${best.nxt}/${best.req}` : `${best.tg} ${best.nxt}/${best.req}`;
      return `<span class="m7b-syn-prev${best.comp ? ' complete' : ''}">${txt}</span>`;
    }

    // --- G2 商店 15% 同武器 / 20% 同标签 / 65% 全池抽取 ---
    function pickFamilyWeighted(t, shelf, onlyMatching) {
      if (!tagSetOn || onlyMatching) return null;
      const ws = (game && game.weapons) || [];
      if (!ws.length) return null;
      const keys = Object.keys(WEAPONS).filter(id => sdFamWeight(id, t, shelf) > 0);
      if (!keys.length) return null;
      const ownedIds = [...new Set(ws.map(w => w.id))].filter(id => keys.indexOf(id) >= 0);
      const ownedTags = new Set();
      ws.forEach(w => (WEAPONS[w.id].tags || []).forEach(tg => ownedTags.add(tg)));
      const tagIds = keys.filter(id => ownedIds.indexOf(id) < 0 && (WEAPONS[id].tags || []).some(tg => ownedTags.has(tg)));
      const pickFrom = arr => {
        if (!arr.length) return null;
        let tot = 0;
        const wts = arr.map(id => {
          const dup = (shelf || []).filter(o => o && o.kind === 'weapon' && o.id === id && !o.sold).length;
          const wt = Math.pow(0.5, dup);
          tot += wt;
          return wt;
        });
        let r = gRnd() * tot;
        for (let i = 0; i < arr.length; i++) { r -= wts[i]; if (r <= 0) return arr[i]; }
        return arr[arr.length - 1];
      };
      const u = gRnd();
      if (u < 0.15 && ownedIds.length) return pickFrom(ownedIds);
      if (u < 0.35 && tagIds.length) return pickFrom(tagIds);
      return pickFrom(keys);
    }

    // --- 动态属性加成（原始 6 件 + 招财猫 + 冰镇汽水 + 肾上腺素 + 赌徒骰）---
    function applyDynamicStats(eff) {
      if (!game || !game.player) return eff;
      // G2 原始 6 件：生命越低伤害越高，最多 +25%
      if (hasSyn6('原始')) {
        const mx = Math.max(1, eff.maxHp || 20);
        const ratio = clamp(1 - (game.player.hp / mx), 0, 1);
        eff.dmgPct = (eff.dmgPct || 0) + Math.round(25 * ratio);
      }
      if (!itemTradeOn) return eff;
      // 赌徒骰本波临时属性
      Object.entries(st.waveBonus || {}).forEach(([k, v]) => { eff[k] = (eff[k] || 0) + v; });
      // 招财猫：每存 50 材料伤害 +1%（单件上限 +20%）
      const cat = itemCnt('lucky_cat');
      if (cat > 0) {
        const per = Math.min(20, Math.floor(Math.max(0, game.materials || 0) / 50));
        eff.dmgPct = (eff.dmgPct || 0) + per * cat;
      }
      // 冰镇汽水：冲刺后 2 秒攻速 +30%
      const soda = itemCnt('iced_soda');
      if (soda > 0 && st.sodaTimer > 0) {
        eff.attackSpeed = (eff.attackSpeed || 0) + 30 * soda;
      }
      // 肾上腺素：生命低于 45% 时攻速 +35%、移速 +15%
      const adr = itemCnt('adrenaline_shot');
      if (adr > 0) {
        const mx = Math.max(1, eff.maxHp || 20);
        if (game.player.hp / mx < 0.45) {
          eff.attackSpeed = (eff.attackSpeed || 0) + 35 * adr;
          eff.speedPct = (eff.speedPct || 0) + 15 * adr;
        }
      }
      return eff;
    }

    // --- 波次开始钩子（科技 6 件无人机 + 赌徒骰 + 远古图腾）---
    const GAMBLE_POOL = [
      ['dmgPct', '伤害', 10, 5], ['attackSpeed', '攻速', 10, 5], ['crit', '暴击', 10, 5],
      ['armor', '护甲', 4, 2], ['speedPct', '移速', 10, 5], ['harvesting', '收获', 10, 5],
      ['meleeDmg', '近战', 8, 4], ['rangedDmg', '远程', 8, 4]
    ];
    function onWaveStart(waveNum) {
      st.rapidCnt = 0;
      st.bladeHits = 0;
      st.voltCnt = 0;
      st.sodaTimer = 0;
      st.mines = [];
      st.bolts = [];
      st.waveBonus = {};
      st.waveBonusTxt = '';

      // G2 科技 6 件：每波生成 1 台跟随临时无人机
      if (hasSyn6('科技')) {
        game.turrets.push({
          x: game.player.x + 48, y: game.player.y - 36,
          cd: 0.2, angle: 0, m7bDrone: true, m7bOrbit: 0,
          dmg: Math.round(14 + waveNum * 4)
        });
        addFloatText(game.player.x, game.player.y - 46, '科技6件：无人机就位!', '#38bdf8', 14);
      }

      if (!itemTradeOn) return;
      // 赌徒骰：每件随机 1 项 +10 / 另 1 项 -5
      const gd = itemCnt('gambler_die');
      if (gd > 0) {
        const parts = [];
        for (let k = 0; k < gd; k++) {
          const i1 = gRandInt(0, GAMBLE_POOL.length - 1);
          let i2 = gRandInt(0, GAMBLE_POOL.length - 2);
          if (i2 >= i1) i2++;
          const a = GAMBLE_POOL[i1], b = GAMBLE_POOL[i2];
          st.waveBonus[a[0]] = (st.waveBonus[a[0]] || 0) + a[2];
          st.waveBonus[b[0]] = (st.waveBonus[b[0]] || 0) - b[3];
          parts.push(`${a[1]}+${a[2]} ${b[1]}-${b[3]}`);
        }
        st.waveBonusTxt = parts.join(' / ');
        addFloatText(game.player.x, game.player.y - 54, `赌徒骰：${st.waveBonusTxt}`, '#fde047', 13);
      }
      // 远古图腾：每波开始扣 3 血（最低留 1 血）
      const tot = itemCnt('ancient_totem');
      if (tot > 0 && game.player.hp > 1) {
        const lose = Math.min(game.player.hp - 1, 3 * tot);
        game.player.hp -= lose;
        addFloatText(game.player.x, game.player.y - 32, `远古图腾 -${lose}血`, '#f87171', 14);
      }
    }

    // --- 攻击触发（速射 6 件每 10 发必暴 + 蓄电电容每 6 攻连锁闪电）---
    function onWeaponFire(wInst, ws, wx, wy, target) {
      let forceCrit = false;
      if (hasSyn6('速射')) {
        st.rapidCnt++;
        if (st.rapidCnt % 10 === 0) forceCrit = true;
      }
      const vc = itemCnt('volt_capacitor');
      if (vc > 0) {
        st.voltCnt++;
        if (st.voltCnt % 6 === 0 && game.enemies.length > 0) {
          triggerChainLightning(wx, wy, target, vc);
        }
      }
      return { forceCrit };
    }
    function triggerChainLightning(sx, sy, firstTarget, stacks) {
      const dmg = Math.round((16 + (game.wave || 1) * 5) * (1 + (stacks - 1) * 0.6));
      const hit = new Set();
      let curX = sx, curY = sy;
      let next = firstTarget && !firstTarget.dead ? firstTarget : null;
      for (let hop = 0; hop < 3; hop++) {
        if (!next) {
          let best = null, bd = 260;
          for (const en of game.enemies) {
            if (en.dead || hit.has(en)) continue;
            const d = Math.hypot(en.x - curX, en.y - curY);
            if (d < bd) { bd = d; best = en; }
          }
          next = best;
        }
        if (!next) break;
        hit.add(next);
        st.bolts.push({ x1: curX, y1: curY, x2: next.x, y2: next.y, life: 0.22, maxLife: 0.22 });
        damageEnemy(next, dmg, 15, 1.5, 20, curX, curY);
        curX = next.x; curY = next.y;
        next = null;
      }
    }

    // --- 枪械 6 件：新子弹 +1 穿透 ---
    function tagNewBullet(b, forceCrit) {
      if (!b) return;
      if (hasSyn6('枪械')) b.pierce = (b.pierce || 0) + 1;
      if (forceCrit) b.crit = 100;
    }

    // --- 命中钩子（重型 6 件眩晕 + 利刃 6 件每 5 击回血 + 寒霜药瓶暴击减速 + 精准 6 件暴击击杀溅射）---
    let _inSplash = false;
    function onDamageApplied(enemy, finalDmg, isCrit, killed, isMelee) {
      if (!enemy) return;
      // 重型 6 件：10% 眩晕 0.6s
      if (hasSyn6('重型') && !enemy.boss && Math.random() < 0.10) {
        enemy.m7bStun = Math.max(enemy.m7bStun || 0, 0.6);
      }
      // 利刃 6 件：每 5 次近战命中回 1 血
      if (isMelee && hasSyn6('利刃')) {
        st.bladeHits++;
        if (st.bladeHits % 5 === 0) cb1Heal(game.player, 1);
      }
      // 寒霜药瓶：暴击减速 2 秒
      if (isCrit && itemCnt('frost_flask') > 0) {
        enemy.slowTimer = Math.max(enemy.slowTimer || 0, 2.0);
      }
      // 精准 6 件：暴击击杀溅射
      if (killed && isCrit && !_inSplash && hasSyn6('精准')) {
        _inSplash = true;
        try {
          const spDmg = Math.max(4, Math.round(finalDmg * 0.65));
          game.rings.push({ x: enemy.x, y: enemy.y, r: 12, maxR: 92, color: '#fbbf24', life: 0.28, maxLife: 0.28 });
          for (const o of [...game.enemies]) {
            if (!o.dead && o !== enemy && Math.hypot(o.x - enemy.x, o.y - enemy.y) < 92 + o.radius) {
              damageEnemy(o, spDmg, 0, 1, 45, enemy.x, enemy.y);
            }
          }
        } finally { _inSplash = false; }
      }
    }

    // --- 冲刺钩子（冰镇汽水）---
    function onDash(o) {
      if (!itemTradeOn) return;
      if (o === game.player && itemCnt('iced_soda') > 0) {
        st.sodaTimer = 2.0;
        addFloatText(o.x, o.y - 38, '冰镇汽水 攻速飙升!', '#38bdf8', 13);
      }
    }

    // --- 受击钩子（地雷背包 + 荆棘披风）---
    function onPlayerHurt(p) {
      if (!itemTradeOn || !p) return;
      const mp = itemCnt('mine_pack');
      if (mp > 0) {
        st.mines.push({
          x: p.x, y: p.y, arm: 0.35, life: 8.0,
          dmg: Math.round((32 + (game.wave || 1) * 8) * (1 + (mp - 1) * 0.55)),
          radius: 96
        });
      }
      const tc = itemCnt('thorn_cloak');
      if (tc > 0) {
        const eff = getEffectiveStats();
        const refDmg = Math.max(8, Math.round((Math.max(0, eff.armor || 0) * 2.5 + 10 + (game.wave || 1) * 3) * tc));
        game.rings.push({ x: p.x, y: p.y, r: 14, maxR: 118, color: '#a3e635', life: 0.26, maxLife: 0.26 });
        for (const en of [...game.enemies]) {
          if (!en.dead && Math.hypot(en.x - p.x, en.y - p.y) < 118 + en.radius) {
            damageEnemy(en, refDmg, 0, 1, 70, p.x, p.y);
          }
        }
      }
    }

    // --- 每帧更新（无人机跟随、工程 6 件炮台震爆、汽水计时、地雷、闪电）---
    function hostTick(dt) {
      if (st.sodaTimer > 0) st.sodaTimer = Math.max(0, st.sodaTimer - dt);
      // 敌人眩晕衰减
      for (const en of (game.enemies || [])) {
        if (en.m7bStun > 0) en.m7bStun = Math.max(0, en.m7bStun - dt);
      }
      // 炮台更新（无人机环绕 + 工程 6 件被围震爆）
      const eng6 = hasSyn6('工程');
      for (const t of (game.turrets || [])) {
        if (t.m7bDrone && game.player) {
          t.m7bOrbit = (t.m7bOrbit || 0) + dt * 2.4;
          const tx = game.player.x + Math.cos(t.m7bOrbit) * 66;
          const ty = game.player.y + Math.sin(t.m7bOrbit) * 66;
          t.x += (tx - t.x) * Math.min(1, dt * 8);
          t.y += (ty - t.y) * Math.min(1, dt * 8);
        }
        if (eng6) {
          if (t.m7bBlastCd > 0) t.m7bBlastCd -= dt;
          if (!(t.m7bBlastCd > 0)) {
            let near = 0;
            for (const en of game.enemies) {
              if (!en.dead && Math.hypot(en.x - t.x, en.y - t.y) < 115 + en.radius) near++;
            }
            if (near >= 3) {
              t.m7bBlastCd = 6.0;
              const bd = Math.round(24 + (game.wave || 1) * 6);
              game.rings.push({ x: t.x, y: t.y, r: 12, maxR: 128, color: '#22d3ee', life: 0.32, maxLife: 0.32 });
              addFloatText(t.x, t.y - 24, '炮台震爆!', '#22d3ee', 14);
              for (const en of [...game.enemies]) {
                if (!en.dead && Math.hypot(en.x - t.x, en.y - t.y) < 128 + en.radius) {
                  damageEnemy(en, bd, 15, 1.5, 110, t.x, t.y);
                }
              }
            }
          }
        }
      }
      // 地雷背包地雷
      for (let i = st.mines.length - 1; i >= 0; i--) {
        const m = st.mines[i];
        m.life -= dt;
        if (m.arm > 0) m.arm -= dt;
        let boom = m.life <= 0;
        if (!boom && m.arm <= 0) {
          for (const en of game.enemies) {
            if (!en.dead && Math.hypot(en.x - m.x, en.y - m.y) < 42 + en.radius) { boom = true; break; }
          }
        }
        if (boom) {
          st.mines.splice(i, 1);
          spawnExplosion(m.x, m.y, m.radius);
          for (const en of [...game.enemies]) {
            if (!en.dead && Math.hypot(en.x - m.x, en.y - m.y) < m.radius + en.radius) {
              damageEnemy(en, m.dmg, 10, 1.5, 95, m.x, m.y);
            }
          }
        }
      }
      // 闪电视觉衰减
      for (let i = st.bolts.length - 1; i >= 0; i--) {
        st.bolts[i].life -= dt;
        if (st.bolts[i].life <= 0) st.bolts.splice(i, 1);
      }
    }

    function drawWorld(ctx) {
      if (!ctx) return;
      for (const m of st.mines) {
        ctx.save();
        ctx.beginPath(); ctx.arc(m.x, m.y, 10, 0, Math.PI * 2);
        ctx.fillStyle = '#374151'; ctx.fill();
        ctx.lineWidth = 2; ctx.strokeStyle = '#0e0907'; ctx.stroke();
        ctx.beginPath(); ctx.arc(m.x, m.y, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = (m.arm <= 0 && Math.floor(m.life * 8) % 2 === 0) ? '#ef4444' : '#fbbf24';
        ctx.fill();
        ctx.restore();
      }
      for (const bl of st.bolts) {
        ctx.save();
        ctx.globalAlpha = Math.max(0, bl.life / bl.maxLife);
        ctx.strokeStyle = '#38bdf8';
        ctx.lineWidth = 3.5;
        ctx.beginPath();
        ctx.moveTo(bl.x1, bl.y1);
        ctx.lineTo((bl.x1 + bl.x2) * 0.5 + (Math.random() - 0.5) * 18, (bl.y1 + bl.y2) * 0.5 + (Math.random() - 0.5) * 18);
        ctx.lineTo(bl.x2, bl.y2);
        ctx.stroke();
        ctx.restore();
      }
    }

    const api = {
      tagSetOn, itemTradeOn, st, NEW_ITEMS, SYN6_DESC,
      injectData, registerIcons, synLv, hasSyn6, itemCnt,
      shopSynChip, pickFamilyWeighted, applyDynamicStats,
      onWaveStart, onWeaponFire, tagNewBullet, onDamageApplied, onDash, onPlayerHurt, hostTick, drawWorld
    };
    window.__m7b = api;
    return api;
  })();
  /* ===== end [TAG_SET][ITEM_TRADE] ===== */
