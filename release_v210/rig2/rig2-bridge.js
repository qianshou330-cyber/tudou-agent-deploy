/*!
 * [RIG2] 《土豆特工》9 层部件系统运行时接入层（rig2/rig2-bridge.js）
 * 负责：
 *  - 15 名特工 + 商人 + 局内 16 道具 + 2027 羊年皮肤的按需加载、预解码与选角立绘渲染
 *  - D33 每把武器 1 只浮动小手球 360° 瞄准（独臂特工严格 1 手）
 *  - D34 局内道具外观映射（同部位高品阶优先、同品阶后捡优先）与「优先显示皮肤」开关
 *  - 6 种动态表情（normal / hurt / crit / happy / sweat / ko）、阵亡四散、胜利跳跃
 *  - P1-① 脚底原点 + 0.12s 待机↔走路平滑过渡；P1-② 敌人零分配 y-sort 插入排序；P1-③ 暴击飘字 80ms 弹跳
 *  - 联机可选快照字段 ap / eq 编解码（老客机/老房主 100% 向后兼容）
 *  - ?rig2=0 一键回退旧序列帧/骨骼
 */
(function (global) {
  'use strict';

  const SKIN_PRIO_KEY = 'tudou_rig2_skin_prio_v1';
  const ASSETS_BASE = 'rig2/assets';

  const ALL_CHARS = [
    'balanced', 'onearm', 'brawler', 'ranger', 'vampire',
    'detective', 'shopkeeper', 'orchard', 'demoman', 'ironhead',
    'engineer', 'turretbro', 'pacifist', 'sprout', 'loudmouth'
  ];
  const CHAR_SET = new Set(ALL_CHARS);

  const SQUAD_OF = {
    balanced: 'street', onearm: 'street', brawler: 'street', ranger: 'street', vampire: 'street',
    detective: 'street', shopkeeper: 'street', orchard: 'street', demoman: 'street', ironhead: 'street',
    engineer: 'iceblue', turretbro: 'iceblue', pacifist: 'iceblue', sprout: 'iceblue', loudmouth: 'iceblue'
  };
  const SQUAD_META = {
    street:  { name: '街头校园', bg: 'rgba(249,115,22,0.18)', bd: 'rgba(251,146,60,0.65)', fg: '#fdba74' },
    iceblue: { name: '冰蓝机宠', bg: 'rgba(56,189,248,0.18)', bd: 'rgba(56,189,248,0.65)', fg: '#7dd3fc' }
  };

  // D34: 16 件局内道具 -> 部件映射（tier 用于同部位高品阶优先，同品阶按拾取顺序后捡优先）
  const ITEM_VISUALS = {
    // Back 背部挂件
    dropturret:   { slot: 'back',     frame: 'item_turret_mount', tier: 3 },
    mine_pack:    { slot: 'back',     frame: 'item_mine_pack',    tier: 2 },
    thorn_cloak:  { slot: 'back',     frame: 'item_thorn_cape',   tier: 2 },
    greed_pouch:  { slot: 'back',     frame: 'item_greed_sack',   tier: 2 },
    // Feet 鞋子（左右双图层）
    flame_boots:  { slot: 'feet',     frameL: 'item_fire_boot_l',   frameR: 'item_fire_boot_r',   tier: 3 },
    steel_spring: { slot: 'feet',     frameL: 'item_spring_boot_l', frameR: 'item_spring_boot_r', tier: 1 },
    boots:        { slot: 'feet',     frameL: 'item_jet_boot_l',    frameR: 'item_jet_boot_r',    tier: 1 },
    // Clothes 服装
    lead_vest:    { slot: 'clothes',  frame: 'item_lead_vest',    tier: 3 },
    vest:         { slot: 'clothes',  frame: 'item_kevlar',       tier: 2 },
    mash_armor:   { slot: 'clothes',  frame: 'item_mash_armor',   tier: 2 },
    // Face_Acc 面饰
    berserk_mask: { slot: 'face_acc', frame: 'item_berserk_mask', tier: 3 },
    fang:         { slot: 'face_acc', frame: 'item_vamp_fangs',   tier: 2 },
    scope:        { slot: 'face_acc', frame: 'item_rust_scope',   tier: 2 },
    glasses:      { slot: 'face_acc', frame: 'item_tac_goggles',  tier: 1 },
    rust_scope:   { slot: 'face_acc', frame: 'item_rust_scope',   tier: 1 },
    // Head_Acc 头饰
    clover:       { slot: 'head_acc', frame: 'item_clover_clip',  tier: 2 },
    megaphone:    { slot: 'head_acc', frame: 'item_antenna',      tier: 2 },
    magnet:       { slot: 'head_acc', frame: 'item_antenna',      tier: 1 },
    // Body 换肤色
    frost_flask:  { slot: 'skinTint', tint: 'frost', tier: 2 },
    chili_oil:    { slot: 'skinTint', tint: 'chili', tier: 1 }
  };

  function isEnabledByUrl() {
    try {
      const q = new URLSearchParams(global.location ? global.location.search : '');
      return q.get('rig2') !== '0';
    } catch (e) { return true; }
  }

  function create() {
    const on = isEnabledByUrl() && !!global.PotatoRig2;
    let skinPrio = false;
    try { skinPrio = localStorage.getItem(SKIN_PRIO_KEY) === '1'; } catch (e) {}

    const loadedSet = new Set();
    const pendingSet = new Set();
    const portraitCache = new Map();
    const remoteAp = Object.create(null); // slot -> cosmetic compact object
    const remoteEq = Object.create(null); // slot -> item id array
    const entityWalkState = new WeakMap();
    const slotWalkState = Object.create(null);

    const st = {
      on,
      draws: 0,
      merchantDraws: 0,
      portraitRenders: 0,
      predecoded: 0,
      ysortCalls: 0,
      critBounces: 0,
      lastHandCount: 0,
      lastCharId: '',
      lastSlots: {}
    };

    function wantRes() {
      try {
        if (localStorage.getItem('tudou_vfx_quality_v1') === 'low' && (global.devicePixelRatio || 1) < 1.5) return '1x';
      } catch (e) {}
      return '2x';
    }

    function has(charId) {
      return on && CHAR_SET.has(charId);
    }

    function loadPack(id) {
      if (!on || !global.PotatoRig2) return Promise.resolve(null);
      const res = wantRes();
      const got = global.PotatoRig2.getChar(id, res);
      if (got) { loadedSet.add(id); return Promise.resolve(got); }
      pendingSet.add(id);
      return global.PotatoRig2.loadChar(ASSETS_BASE, id, res).then(rec => {
        pendingSet.delete(id);
        loadedSet.add(id);
        if (rec && rec.img && typeof rec.img.decode === 'function') {
          rec.img.decode().then(() => { st.predecoded++; }).catch(() => {});
        }
        return rec;
      }).catch(() => {
        pendingSet.delete(id);
        return null;
      });
    }

    function getPack(id) {
      if (!on || !global.PotatoRig2) return null;
      const res = wantRes();
      const rec = global.PotatoRig2.getChar(id, res);
      if (!rec && !pendingSet.has(id)) loadPack(id);
      return rec;
    }

    function predecodeRun(charId, allyIds) {
      if (!on) return Promise.resolve();
      const ids = new Set(['item_gear', 'merchant', 'cny_cosmetics']);
      if (charId && CHAR_SET.has(charId)) ids.add(charId);
      if (Array.isArray(allyIds)) {
        for (const a of allyIds) if (a && CHAR_SET.has(a)) ids.add(a);
      }
      const ps = [];
      ids.forEach(id => ps.push(loadPack(id)));
      return Promise.all(ps).then(() => {});
    }

    function preloadAllChars(onEach) {
      if (!on) return Promise.resolve();
      const ps = ALL_CHARS.map(id => loadPack(id).then(rec => {
        if (rec && onEach) { try { onEach(id, rec); } catch (e) {} }
        return rec;
      }));
      loadPack('item_gear');
      loadPack('cny_cosmetics');
      return Promise.all(ps).then(() => {});
    }

    // D34: 解析局内道具数组 -> 各槽位胜出道具（高品阶优先，同品阶后捡优先）
    function resolveItemSlots(itemsArr) {
      const win = {};
      if (!itemsArr || !itemsArr.length) return win;
      for (let i = 0; i < itemsArr.length; i++) {
        const id = itemsArr[i];
        const m = ITEM_VISUALS[id];
        if (!m) continue;
        const cur = win[m.slot];
        if (!cur || m.tier >= cur.tier) {
          win[m.slot] = { id, tier: m.tier, spec: m, idx: i };
        }
      }
      return win;
    }

    // 合并「局内道具外观」与「新春皮肤外观」（遵循 D34 优先级）
    function buildVisuals(charId, itemsArr, cosmeticsObj, skinPrioOpt) {
      const useSkinPrio = (typeof skinPrioOpt === 'boolean') ? skinPrioOpt : skinPrio;
      const itemPack = getPack('item_gear');
      const cnyPack = getPack('cny_cosmetics');
      const itemWin = resolveItemSlots(itemsArr);
      const cos = cosmeticsObj || null;

      const overrides = {};
      let skinTint = null;
      let handSpark = false;
      let trail = '';

      function applyItemSlot(slotKey) {
        const w = itemWin[slotKey];
        if (!w) return;
        if (slotKey === 'skinTint') {
          skinTint = w.spec.tint;
          return;
        }
        if (!itemPack) return;
        if (slotKey === 'feet') {
          overrides.foot_l = { rec: itemPack, frame: w.spec.frameL };
          overrides.foot_r = { rec: itemPack, frame: w.spec.frameR };
        } else {
          overrides[slotKey] = { rec: itemPack, frame: w.spec.frame };
        }
      }

      function applyCosmeticSlot(slotKey) {
        if (!cos) return;
        if (slotKey === 'skinTint') {
          if (cos.skinTint) skinTint = cos.skinTint;
          return;
        }
        if (!cnyPack) return;
        if (slotKey === 'feet' && cos.feet) {
          if (cos.feet === 'cny_sheep_shoe') {
            overrides.foot_l = { rec: cnyPack, frame: 'cny_sheep_shoe_l' };
            overrides.foot_r = { rec: cnyPack, frame: 'cny_sheep_shoe_r' };
          }
        } else if (slotKey === 'head_acc' && cos.head_acc) {
          const hideBangs = (cos.head_acc === 'cny_sheep_hat' || cos.head_acc === 'cny_lion_hat' || cos.head_acc === 'cny_melon_hat');
          overrides.head_acc = { rec: cnyPack, frame: cos.head_acc, hideBangs };
        } else if (slotKey === 'face' && cos.face) {
          overrides.face = { rec: cnyPack, frame: cos.face };
        } else if (cos[slotKey]) {
          overrides[slotKey] = { rec: cnyPack, frame: cos[slotKey] };
        }
      }

      const slots = ['back', 'feet', 'clothes', 'face_acc', 'head_acc', 'skinTint'];
      if (useSkinPrio) {
        for (let i = 0; i < slots.length; i++) applyItemSlot(slots[i]);
        for (let i = 0; i < slots.length; i++) applyCosmeticSlot(slots[i]);
      } else {
        for (let i = 0; i < slots.length; i++) applyCosmeticSlot(slots[i]);
        for (let i = 0; i < slots.length; i++) applyItemSlot(slots[i]);
      }
      // 皮肤专属表情 / 手部特效 / 拖尾（不与道具冲突）
      if (cos) {
        applyCosmeticSlot('face');
        if (cos.handFx === 'cny_firecracker_band') handSpark = true;
        if (cos.trail) trail = cos.trail;
      }

      return { overrides, skinTint, handSpark, trail, itemWin };
    }

    function getLocalCosmetics(charId) {
      try {
        if (typeof global.__RIG2_COSMETIC_PROVIDER === 'function') {
          return global.__RIG2_COSMETIC_PROVIDER(charId) || null;
        }
      } catch (e) {}
      return null;
    }

    function getWalkTracker(keyObj, slotId) {
      if (keyObj && typeof keyObj === 'object') {
        let tr = entityWalkState.get(keyObj);
        if (!tr) { tr = { _r2wb: 0, lastT: 0 }; entityWalkState.set(keyObj, tr); }
        return tr;
      }
      const k = 's_' + (slotId == null ? 0 : slotId);
      if (!slotWalkState[k]) slotWalkState[k] = { _r2wb: 0, lastT: 0 };
      return slotWalkState[k];
    }

    // 转换游戏武器实例 -> PotatoRig2 weapons 数组（D33）
    function mapWeapons(weapons, size, deps) {
      if (!weapons || !weapons.length) return [];
      const toRig = 240 / (size || 72);
      const out = [];
      const imgs = (deps && deps.imgs) || {};
      const wKeyFn = (deps && deps.weaponDrawKey) || ((id) => 'wpn_' + id);
      const wDefs = (deps && deps.WEAPONS) || {};
      const feel = (deps && deps.FEEL1) || null;
      const auraFn = (deps && deps.drawOrbitAura) || null;
      const t = (deps && deps.t) || 0;

      for (let i = 0; i < weapons.length; i++) {
        const w = weapons[i];
        if (!w) continue;
        const def = wDefs[w.id] || {};
        const key = wKeyFn(w.id, w.tier || 1);
        const img = imgs[key] || imgs['wpn_' + w.id] || null;
        let recoil = 0, thrust = 0, sweepRot = 0;
        if (def.type === 'melee') {
          const sa = w.swingAnim || 0;
          thrust = (feel && feel.on ? feel.thrust(sa) : Math.sin(sa * Math.PI) * 24) * toRig;
          sweepRot = (def.swingStyle === 'sweep' && sa > 0)
            ? (feel && feel.on ? feel.sweepRot(sa) : (sa - 0.5) * 1.4)
            : 0;
        } else {
          const rk = (feel && feel.on) ? feel.recoilK(w.recoil || 0) : (w.recoil || 0);
          recoil = rk * ((feel && feel.on) ? feel.RECOIL_PX : 9) * toRig;
        }
        const tier = w.tier || 1;
        out.push({
          id: w.id,
          tier,
          angle: w.angle || 0,
          img,
          w: 146,
          h: 146,
          recoil,
          thrust,
          sweepRot,
          drawAura: (auraFn && tier >= 2) ? function (c) {
            c.save();
            c.scale(toRig, toRig);
            auraFn(tier, t, c);
            c.restore();
          } : null
        });
      }
      return out;
    }

    // 统一角色绘制入口（单人/房主/队友/客机/灵魂/尸体/冲刺残影）
    function drawHero(ctx, charId, x, y, heroSt, tint, size, deps) {
      if (!on || !CHAR_SET.has(charId)) return false;
      const rec = getPack(charId);
      if (!rec) return false;

      const t = (heroSt && typeof heroSt.t === 'number') ? heroSt.t : 0;
      const drawSize = size || 72;
      const isSoul = !!(deps && deps.isSoul);
      const isCorpse = !!(deps && deps.isCorpse);
      const isGhost = !!(heroSt && heroSt.skipGear && heroSt.skipWeapons && tint);

      // 计算 6 种表情状态与 0.12s 平滑步态过渡（P1-①）
      let animState = 'idle';
      let walkBlend = 0;
      if (isCorpse) {
        animState = 'death';
      } else if (isSoul || isGhost) {
        animState = 'idle';
      } else if (heroSt && heroSt.hitFlash > 0) {
        animState = 'hit';
      } else if (heroSt && heroSt.critUntil && heroSt.critUntil > t) {
        animState = 'crit';
      } else if (heroSt && heroSt.happyUntil && heroSt.happyUntil > t) {
        animState = 'happy';
      } else if (heroSt && heroSt.lowHp) {
        animState = 'lowhp';
      } else {
        const moving = !!(heroSt && heroSt.moving);
        const tr = getWalkTracker(heroSt && heroSt.entRef, heroSt && heroSt.slotId);
        const dt = tr.lastT ? Math.min(0.08, Math.max(0.004, t - tr.lastT)) : 0.016;
        tr.lastT = t;
        walkBlend = global.PotatoRig2.blendWalk(tr, moving, dt);
        animState = walkBlend > 0.02 ? 'walk' : 'idle';
      }

      // 外观叠穿（道具 + 皮肤，按 D34 优先级）
      let cosmetics = null;
      if (heroSt && heroSt.cosmetics) cosmetics = heroSt.cosmetics;
      else if (heroSt && heroSt.slotId != null && remoteAp[heroSt.slotId]) cosmetics = remoteAp[heroSt.slotId];
      else if (!heroSt || heroSt.isLocal !== false) cosmetics = getLocalCosmetics(charId);

      const items = (heroSt && !heroSt.skipGear) ? (heroSt.items || []) : [];
      const vis = (isSoul || isGhost)
        ? { overrides: {}, skinTint: null, handSpark: false, trail: '', itemWin: {} }
        : buildVisuals(charId, items, cosmetics);

      const skipWeapons = !!(heroSt && heroSt.skipWeapons);
      const weapons = skipWeapons ? [] : mapWeapons(heroSt && heroSt.weapons, drawSize, Object.assign({}, deps || {}, { t }));

      ctx.save();
      if (heroSt && heroSt.invuln > 0 && !isSoul && !isCorpse && Math.floor(heroSt.invuln * 18) % 2 === 0) {
        ctx.globalAlpha *= 0.55;
      }
      // 略微上移 5px 让脚底阴影与脚下标识环对齐（y=+22 附近）
      const oy = (isSoul || isGhost) ? 0 : -5;
      const ok = global.PotatoRig2.draw(ctx, rec, x, y + oy, {
        size: drawSize,
        state: animState,
        t: isCorpse ? 0.35 : t,
        walkBlend,
        facing: (heroSt && heroSt.facing === -1) ? -1 : 1,
        hitDir: (heroSt && heroSt.hitDir) || 0,
        skinTint: vis.skinTint,
        overrides: vis.overrides,
        weapons,
        skipWeapons,
        skipHands: isGhost,
        hideFeet: isSoul,
        handSpark: vis.handSpark,
        tint: (heroSt && heroSt.hitFlash > 0 && tint === 'rgba(255, 70, 70, 0.65)') ? null : tint,
        flash: !!(heroSt && heroSt.hitFlash > 0),
        showShadow: (heroSt && typeof heroSt.showShadow === 'boolean') ? heroSt.showShadow : (!isSoul && !isGhost)
      });
      ctx.restore();

      if (ok) {
        st.draws++;
        st.lastCharId = charId;
        if (!isSoul && !isGhost) {
          st.lastHandCount = rec.def.oneArm ? 1 : (weapons.length > 0 ? Math.min(6, weapons.length) : 2);
          st.lastSlots = {
            back: vis.overrides.back ? vis.overrides.back.frame : null,
            clothes: vis.overrides.clothes ? vis.overrides.clothes.frame : null,
            face_acc: vis.overrides.face_acc ? vis.overrides.face_acc.frame : null,
            head_acc: vis.overrides.head_acc ? vis.overrides.head_acc.frame : null,
            foot_l: vis.overrides.foot_l ? vis.overrides.foot_l.frame : null,
            skinTint: vis.skinTint || rec.def.defaultSkin || 'normal'
          };
        }
      }
      return ok;
    }

    // 波间商人（RIG2 + 新春瓜皮帽/红唐装自动切换）
    function drawMerchant(ctx, npc, x, y, t, opts) {
      if (!on || !npc || npc.form === 'priest') return false;
      const rec = getPack('merchant');
      if (!rec) return false;
      const festive = !!(global.__cny1 && typeof global.__cny1.merchantFestive === 'function' && global.__cny1.merchantFestive());
      const cnyPack = festive ? getPack('cny_cosmetics') : null;
      const ov = {};
      if (festive && cnyPack) {
        ov.head_acc = { rec: cnyPack, frame: 'cny_melon_hat', hideBangs: true };
        ov.clothes = { rec: cnyPack, frame: 'cny_tangzhuang' };
      }
      const moving = !!(npc.target && Math.hypot(npc.target.x - npc.x, npc.target.y - npc.y) > 4);
      const tr = getWalkTracker(npc, 'merchant');
      const dt = tr.lastT ? Math.min(0.08, Math.max(0.004, t - tr.lastT)) : 0.016;
      tr.lastT = t;
      const wb = global.PotatoRig2.blendWalk(tr, moving, dt);

      ctx.save();
      ctx.translate(x, y);
      global.PotatoRig2.draw(ctx, rec, 0, -34, {
        size: 86,
        state: wb > 0.02 ? 'walk' : (npc.anim === 'wave' ? 'happy' : 'idle'),
        t,
        walkBlend: wb,
        facing: (npc.facing === -1) ? -1 : 1,
        overrides: ov,
        showShadow: true
      });
      // 保留原有商人的名牌与台词气泡
      if (npc.showName || (opts && opts.showName)) {
        ctx.font = '700 16px "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", PotatoSans, sans-serif';
        ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        const label = (festive ? '新春军火铺 · ' : '') + (npc.name || '薯老爹') + (festive ? '' : ' · 军火铺');
        const tw = ctx.measureText(label).width + 16;
        ctx.fillStyle = festive ? 'rgba(90,14,18,0.9)' : 'rgba(20,13,9,0.86)';
        ctx.strokeStyle = festive ? '#fbbf24' : '#d4a017';
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-tw / 2, 12, tw, 22, 11); else ctx.rect(-tw / 2, 12, tw, 22);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = festive ? '#fde047' : '#fff1c2';
        ctx.fillText(label, 0, 23.5);
        ctx.textBaseline = 'alphabetic';
      }
      if (npc.bubble && !(opts && opts.hideBubble) && global.PotatoNPC && global.PotatoNPC.drawBubble) {
        const age = npc.bubble.max - npc.bubble.life;
        const pop = age < 0.14 ? 0.5 + (age / 0.14) * 0.6 : (age < 0.24 ? 1.1 - ((age - 0.14) / 0.1) * 0.1 : 1);
        const fade = npc.bubble.life < 0.2 ? npc.bubble.life / 0.2 : 1;
        ctx.globalAlpha = fade;
        global.PotatoNPC.drawBubble(ctx, npc.bubble.text, 0, -96, pop, false, 40);
        ctx.globalAlpha = 1;
      }
      ctx.restore();
      st.merchantDraws++;
      return true;
    }

    // 渲染选角卡片静态立绘缓存
    function getPortraitDataURL(charId, cosmetics) {
      if (!on || !CHAR_SET.has(charId)) return null;
      const rec = getPack(charId);
      if (!rec) return null;
      const cKey = cosmetics ? JSON.stringify(cosmetics) : '';
      const ck = charId + '@' + rec.res + '|' + cKey;
      if (portraitCache.has(ck)) return portraitCache.get(ck);
      const cv = document.createElement('canvas');
      cv.width = 112; cv.height = 112;
      const g = cv.getContext('2d');
      const vis = buildVisuals(charId, [], cosmetics, true);
      global.PotatoRig2.draw(g, rec, 56, 62, {
        size: 94, state: 'idle', t: 0.2, facing: 1,
        skinTint: vis.skinTint, overrides: vis.overrides,
        showShadow: true
      });
      const url = cv.toDataURL('image/png');
      portraitCache.set(ck, url);
      st.portraitRenders++;
      return url;
    }

    function invalidatePortraits() {
      portraitCache.clear();
    }

    function decorateCharSelect() {
      if (!on) return;
      const grid = document.getElementById('charGrid');
      if (!grid) return;
      const cards = grid.querySelectorAll('.char-card');
      const cos = getLocalCosmetics(null);
      cards.forEach(card => {
        const cid = card.getAttribute('data-char-id');
        if (!cid || !CHAR_SET.has(cid)) return;
        // 补小队轻标签（街头校园 / 冰蓝机宠，零 emoji）
        const nm = card.querySelector('.char-name');
        if (nm && !nm.querySelector('.r2-squad-tag')) {
          const sq = SQUAD_META[SQUAD_OF[cid]];
          if (sq) {
            const sp = document.createElement('span');
            sp.className = 'r2-squad-tag';
            sp.textContent = sq.name;
            sp.style.cssText = `display:inline-block;margin-left:5px;padding:1px 5px;border-radius:6px;font-size:9px;font-weight:800;vertical-align:middle;background:${sq.bg};border:1px solid ${sq.bd};color:${sq.fg};line-height:1.35;`;
            nm.appendChild(sp);
          }
        }
        // 更新头像为 RIG2 实时立绘
        const img = card.querySelector('.char-avatar img');
        const isSel = card.classList.contains('selected');
        if (img) {
          const url = getPortraitDataURL(cid, cos);
          if (url) {
            img.src = url;
            if (isSel) {
              const hImg = document.querySelector('#lfSelHead > img');
              if (hImg) hImg.src = url;
            }
          } else {
            loadPack(cid).then(rec => {
              if (!rec) return;
              const u2 = getPortraitDataURL(cid, getLocalCosmetics(cid));
              if (u2 && img.isConnected) img.src = u2;
              if (u2 && card.classList.contains('selected')) {
                const hImg = document.querySelector('#lfSelHead > img');
                if (hImg) hImg.src = u2;
              }
            });
          }
        }
      });
    }

    // 结算页 RIG2 动态姿势（胜利跳跃比耶 / 阵亡四散）
    let endRaf = 0, endCv = null, endT0 = 0, endMode = null, endCid = null;
    function stopEndPose() {
      if (endRaf) { cancelAnimationFrame(endRaf); endRaf = 0; }
      if (endCv) endCv.style.display = 'none';
      const ov = document.getElementById('endOverlay');
      if (ov) ov.classList.remove('r2-end-on');
      endMode = null;
    }
    function startEndPose(charId, isVictory) {
      if (!on || !CHAR_SET.has(charId)) return;
      const ov = document.getElementById('endOverlay');
      if (!ov) return;
      if (!endCv) {
        endCv = document.createElement('canvas');
        endCv.id = 'r2EndPose';
        endCv.width = 240; endCv.height = 240;
        endCv.style.cssText = 'display:none;margin:6px auto 2px;width:156px;height:156px;';
        const au = document.getElementById('auEndPose');
        if (au && au.parentNode) au.parentNode.insertBefore(endCv, au.nextSibling);
      }
      endCid = charId;
      endMode = isVictory ? 'victory' : 'death';
      endT0 = performance.now() / 1000;
      loadPack(charId).then(rec => {
        if (!rec || !ov.classList.contains('active')) return;
        ov.classList.add('r2-end-on');
        endCv.style.display = 'block';
        const g = endCv.getContext('2d');
        const tickEnd = () => {
          endRaf = 0;
          if (!ov.classList.contains('active')) { stopEndPose(); return; }
          const dt = performance.now() / 1000 - endT0;
          g.clearRect(0, 0, endCv.width, endCv.height);
          const vis = buildVisuals(endCid, [], getLocalCosmetics(endCid), true);
          global.PotatoRig2.draw(g, rec, 120, 140, {
            size: 148,
            state: endMode,
            t: endMode === 'death' ? Math.min(1.05, dt) : dt,
            facing: 1,
            skinTint: vis.skinTint,
            overrides: vis.overrides,
            showShadow: true
          });
          if (endMode === 'victory' || dt < 1.15) endRaf = requestAnimationFrame(tickEnd);
        };
        if (endRaf) cancelAnimationFrame(endRaf);
        endRaf = requestAnimationFrame(tickEnd);
      });
    }

    // D34: 「优先显示皮肤」开关管理（暂停菜单 + 大厅设置同步）
    function syncSkinPrioUi() {
      const txt = skinPrio ? '外观显示：优先皮肤' : '外观显示：优先道具';
      for (const id of ['pauseSkinPrioBtn', 'paTSkinPrioBtn']) {
        const b = document.getElementById(id);
        if (b) b.textContent = txt;
      }
    }
    function setSkinPrio(val) {
      skinPrio = !!val;
      try { localStorage.setItem(SKIN_PRIO_KEY, skinPrio ? '1' : '0'); } catch (e) {}
      syncSkinPrioUi();
      invalidatePortraits();
      return skinPrio;
    }
    function toggleSkinPrio() {
      const nxt = setSkinPrio(!skinPrio);
      try { if (typeof global.showToast === 'function') global.showToast(nxt ? '外观：已切换为优先显示皮肤' : '外观：已切换为优先显示道具'); } catch (e) {}
      return nxt;
    }
    function bindUi() {
      for (const id of ['pauseSkinPrioBtn', 'paTSkinPrioBtn']) {
        const b = document.getElementById(id);
        if (b && !b._r2Bound) { b._r2Bound = 1; b.addEventListener('click', toggleSkinPrio); }
      }
      syncSkinPrioUi();
    }

    // P1-② 零分配近似有序插入排序（按 y 坐标升序）
    function sortByY(buf, len, getY) {
      st.ysortCalls++;
      for (let i = 1; i < len; i++) {
        const cur = buf[i];
        const cy = getY(cur);
        let j = i - 1;
        while (j >= 0 && getY(buf[j]) > cy) {
          buf[j + 1] = buf[j];
          j--;
        }
        buf[j + 1] = cur;
      }
    }

    // P1-③ 暴击飘字出生前 80ms 1.5x -> 1.0x 弹性缩放
    function critPopScale(ft, isCrit) {
      if (!on || !isCrit || !ft) return 1;
      const maxL = ft.maxLife || 0.75;
      const age = maxL - (ft.life != null ? ft.life : maxL);
      if (age >= 0 && age < 0.08) {
        st.critBounces++;
        const p = age / 0.08;
        return 1.5 - 0.5 * (1 - (1 - p) * (1 - p));
      }
      return 1;
    }

    // 联机快照可选字段 ap（外观）与 eq（道具顺序）
    function buildNetAp(charId, allies) {
      if (!on) return undefined;
      const out = {};
      let hasAny = false;
      const localCos = getLocalCosmetics(charId);
      if (localCos && Object.keys(localCos).length) {
        out[0] = localCos;
        hasAny = true;
      }
      if (Array.isArray(allies)) {
        for (let i = 0; i < allies.length; i++) {
          const al = allies[i];
          if (al && al._r2Ap) { out[al.slot] = al._r2Ap; hasAny = true; }
        }
      }
      return hasAny ? out : undefined;
    }
    function buildNetEq(hostItems, allies) {
      if (!on) return undefined;
      const out = {};
      let hasAny = false;
      const filterVis = arr => {
        if (!arr || !arr.length) return null;
        const r = [];
        for (let i = 0; i < arr.length; i++) if (ITEM_VISUALS[arr[i]]) r.push(arr[i]);
        return r.length ? r : null;
      };
      const h = filterVis(hostItems);
      if (h) { out[0] = h; hasAny = true; }
      if (Array.isArray(allies)) {
        for (let i = 0; i < allies.length; i++) {
          const al = allies[i];
          const a = al ? filterVis(al.items) : null;
          if (a) { out[al.slot] = a; hasAny = true; }
        }
      }
      return hasAny ? out : undefined;
    }
    function onClientSnap(data) {
      if (!data) return;
      if (data.ap && typeof data.ap === 'object') {
        for (const k of Object.keys(data.ap)) remoteAp[k] = data.ap[k];
      }
      if (data.eq && typeof data.eq === 'object') {
        for (const k of Object.keys(data.eq)) remoteEq[k] = data.eq[k];
      }
    }

    // 启动首屏静默预热基础图集（仅 ~80KB，不阻塞首屏）
    if (on) {
      global.addEventListener('DOMContentLoaded', () => {
        bindUi();
        setTimeout(() => { loadPack('item_gear'); loadPack('balanced'); }, 120);
      });
    }

    const api = {
      VER: 'rig2-bridge-20261204',
      on,
      st,
      ALL_CHARS,
      SQUAD_OF,
      SQUAD_META,
      ITEM_VISUALS,
      skipEnShadow: false,
      get skinPrio() { return skinPrio; },
      has,
      loadPack,
      getPack,
      predecodeRun,
      preloadAllChars,
      resolveItemSlots,
      buildVisuals,
      drawHero,
      drawMerchant,
      getPortraitDataURL,
      invalidatePortraits,
      decorateCharSelect,
      startEndPose,
      stopEndPose,
      setSkinPrio,
      toggleSkinPrio,
      bindUi,
      sortByY,
      critPopScale,
      buildNetAp,
      buildNetEq,
      onClientSnap,
      remoteAp,
      remoteEq,
      loadedIds() { return Array.from(loadedSet); }
    };
    return api;
  }

  global.RIG2Bridge = { create };
})(typeof window !== 'undefined' ? window : globalThis);
