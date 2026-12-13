/* PotatoRevive — 联机「芯片祈祷复活」玩法（土豆特工）
 * 队友倒下 → 弹跳砸地 → 掉出带头像的发光芯片 → 活着的队友捡起顶在头上
 * → 带到地图中心 ALLIN Logo 念咒祈祷 2.5s → Logo 光柱 → 队友头朝下从天而降插进地里
 * → 抖两下弹出 → 金身无敌 3 秒 → 金皮碎裂恢复原色。
 * 主机权威：状态 + 事件进快照 rv 字段（可选、向后兼容）；客机只负责表现。
 * 只通过 create(api) 拿到游戏内部函数，不依赖 index.html 的局部变量名。
 */
(function (G) {
  'use strict';

  const CFG = {
    LOGO_X: 0, LOGO_Y: -30,        // 地图中心 ALLIN Logo（地表图案中心）
    NPC_X: 118, NPC_Y: -52,        // 商人 NPC 站位（Logo 右侧；shop_npc 模块可用 setNpc 覆盖）
    MORPH_T: 0.45,                 // 商人 → 大祭司 变身时长
    PRAY_R: 125,                   // 祈祷区半径
    PRAY_T: 2.5,                   // 念咒读条秒数
    HIT_PENALTY: 0.4,              // 祈祷时挨打倒退进度
    HIT_COOL: 0.5,                 // 挨打后多久才能接着念
    PICK_R: 36,                    // 捡芯片半径
    CHIP_DELAY: 0.55,              // 死亡后多久芯片才弹出可捡
    REVIVE_ANIM: 1.7,              // 从天而降 + 插地 + 弹出 总时长（期间冻结 + 无敌）
    GOLD_T: 3.0,                   // 金身无敌秒数（落地后开始计）
    REVIVE_HP: 0.5,                // 复活血量比例
    CHANT_EVERY: 1.05,             // 换一句咒语的间隔
    SPARKLE_EVERY: 0.12
  };

  const CHANTS = [
    '土豆土豆快显灵，薯条管够不收钱！',
    '天灵灵地灵灵，队友快点给我醒！',
    '芯片插好……关机重启试试～',
    'ALLIN 保佑，一把复活！',
    '阿门阿弥陀佛哈利路亚！',
    '薯片之神，请赐我一个队友！',
    '番茄酱加满，复活就在下一行！',
    '土豆发芽不是病，起来接着拼！',
    '咒语忘了……喵喵喵？',
    '信号满格，队友上线！',
    '一二三，起！——起啊！',
    '马铃薯大帝，显灵吧！',
    '芯片芯片别生锈，队友回来请喝粥！',
    '我念得这么认真你好意思不起来？'
  ];
  const KNEEL_LINES = ['大仙保佑！', '拜拜拜拜！', '灵验灵验！', '信土豆，得永生！', '我磕我磕我磕磕磕'];
  const SOUL_CHEER = ['拜得好！再用力！', '大祭司靠谱吗……', '我感觉我要活了！'];
  const SOUL_LINES = ['救我～', '我还能抢救一下', '芯片在这！', '快去 LOGO！', '好冷啊……'];

  function create(api) {
    const S = {
      clock: 0,
      seq: 0,              // 事件序号（主机）
      lastSeen: -1,        // 客机已播放到的事件序号
      events: [],          // 主机：最近事件 [seq,type,slot,x,y]
      slots: {},           // slot -> { down, dx, dy, gold, rev, pr, pray, ch, cool, lastHp, ...}
      chips: [],           // { id, owner, x, y, carrier, born }
      anims: {},           // slot -> { death:{t0,x,y,charId,facing}, revive:{t0,x,y}, shatter:{t0} , land:{t0}}
      beam: -99,           // logo 光柱开始时间
      chipId: 1,
      sparkleAcc: 0,
      chantShown: {},      // slot -> {ch, t0}
      priest: { on: 0, ch: 0, chantAcc: 0, onAt: -99, offAt: -99 },   // 大祭司（商人 NPC 变身）状态，主机权威
      npc: null,           // 外部 NPC：{ x, y, draw(ctx,x,y,t,ps), costume:'self'|undefined }
      cur: null            // 当前正在画的 slot（给 rigOverride 用）
    };
    const T = { DEATH: 1, REVIVE: 2, GOLD_END: 3, PRAY_HIT: 4, PICK: 5, DROP: 6 };

    const game = () => api.getGame();
    const net = () => api.getNet();
    const isHost = () => net().mode === 'host';
    const isClient = () => net().mode === 'client';
    const coop = () => net().mode !== 'solo';
    const slot = (s) => (S.slots[s] || (S.slots[s] = { down: 0, gold: 0, rev: 0, pr: 0, pray: 0, ch: 0, cool: 0, chantAcc: 0 }));
    const rand = (a, b) => a + Math.random() * (b - a);
    const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    function tone(f0, f1, d, type, v) { try { api.SFX.tone(f0, f1, d, type, v); } catch (e) {} }
    // [RELEASE_MERGE] 音效师 revive_manifest_v2.1：有新音效就播新音效，没加载好时退回原来的合成音
    function xs(id, o) { try { return !!(G.PotatoSfxExtra && G.PotatoSfxExtra.play(id, o)); } catch (e) { return false; } }
    function colorOf(s) { return (api.COOP_COLORS && api.COOP_COLORS[s]) || '#fde047'; }

    // ---------- 参与者（主机读真实对象，客机读快照 + 插值位置） ----------
    function actors() {
      const g = game(); const out = [];
      if (isClient()) {
        const sn = net().remoteSnap; if (!sn) return out;
        for (const pl of (sn.p || [])) {
          const ip = net().interpPlayers[pl[0]];
          out.push({ slot: pl[0], charId: pl[1], x: ip ? ip.rx : pl[2], y: ip ? ip.ry : pl[3], facing: pl[4] || 1, hp: pl[5], dead: !!pl[11], items: pl[13] || [] });
        }
        return out;
      }
      const p = g.player;
      out.push({ slot: 0, ref: p, isHostP: true, charId: g.char.id, x: p.x, y: p.y, facing: p.facing || 1, hp: p.hp, dead: !!slot(0).down, items: g.items || [] });
      for (const al of (g.allies || [])) out.push({ slot: al.slot, ref: al, charId: al.charId, x: al.x, y: al.y, facing: al.facing || 1, hp: al.hp, dead: !!al.dead, items: al.items || [], isBot: al.isBot });
      return out;
    }
    function actorBySlot(s) { return actors().find(a => a.slot === s) || null; }

    // ---------- 事件（主机生成，主机本地+客机都用 playEvent 表现） ----------
    function emit(type, s, x, y) {
      const e = [++S.seq, type, s, Math.round(x), Math.round(y)];
      S.events.push(e); if (S.events.length > 10) S.events.shift();
      playEvent(e);
    }
    function playEvent(e) {
      if (!S._timers) S._timers = new Set();
      const later = (fn, ms) => { const h = setTimeout(() => { S._timers.delete(h); try { fn(); } catch (err) {} }, ms); S._timers.add(h); return h; };
      const [, type, s, x, y] = e;
      const A = S.anims[s] || (S.anims[s] = {});
      const a = actorBySlot(s);
      if (type === T.DEATH) {
        A.death = { t0: S.clock, x, y, charId: a ? a.charId : 'balanced', facing: a ? a.facing : 1, items: a ? a.items : [] };
        A.revive = null; A.shatter = null;
        tone(720, 140, 0.32, 'square', 0.08); later(() => tone(180, 70, 0.18, 'sine', 0.12), 330);
        later(() => xs('revive_chip_drop'), 200);
        api.addFloatText(x, y - 40, '啊——我挂了！', '#f87171', 16);
        api.shake(6);
      } else if (type === T.REVIVE) {
        A.revive = { t0: S.clock, x, y }; A.death = null; A.shatter = null;
        S.beam = S.clock;
        if (!xs('revive_pillar')) tone(1400, 180, 0.55, 'sawtooth', 0.06);
        later(() => {
          if (!xs('revive_land_plop')) tone(110, 45, 0.22, 'square', 0.14); api.shake(10);
          api.addFloatText(x, y - 30, '噗！', '#fde68a', 22);
          for (let i = 0; i < 6; i++) { const an = rand(Math.PI, Math.PI * 2), sp = rand(60, 140); api.pushFx('debris', { x, y: y + 12, vx: Math.cos(an) * sp, vy: Math.sin(an) * sp * 0.4, z: 6, vz: rand(120, 210), r: rand(3, 5), color: '#5c4b40', life: 0.9, maxLife: 0.9 }); }
        }, 420);
        later(() => api.addFloatText(x, y - 60, '拔……拔不出来！', '#fde047', 15), 700);
        later(() => { if (!xs('revive_bounce')) tone(300, 900, 0.18, 'triangle', 0.09); }, 1250);
        later(() => xs('revive_gold_on'), Math.round(CFG.REVIVE_ANIM * 1000));
        api.addFloatText(CFG.LOGO_X, CFG.LOGO_Y - 120, '土豆显灵！', '#fde047', 24);
      } else if (type === T.GOLD_END) {
        A.shatter = { t0: S.clock };
        for (let i = 0; i < 9; i++) {
          const ang = rand(0, Math.PI * 2), sp = rand(70, 170);
          api.pushFx('debris', { x: x + rand(-12, 12), y: y + rand(-24, 10), vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp, z: 14, vz: rand(110, 200), r: rand(3, 5.5), color: i % 3 ? '#fbbf24' : '#fff7c2', life: 1.1, maxLife: 1.1 });
        }
        api.addFloatText(x, y - 52, '咔嚓！金身到期～', '#fde047', 15);
        if (!xs('revive_gold_peel')) { tone(2400, 900, 0.09, 'square', 0.06); later(() => tone(1800, 600, 0.12, 'triangle', 0.06), 70); }
      } else if (type === T.PRAY_HIT) {
        api.addFloatText(x, y - 92, '哎哟！咒语念错了！', '#f87171', 14);
        if (!xs('revive_interrupt')) tone(300, 120, 0.15, 'sawtooth', 0.07);
      } else if (type === T.PICK) {
        api.addFloatText(x, y - 70, '芯片到手！去 LOGO！', '#4ade80', 14);
        if (!xs('revive_chip_pickup')) tone(660, 1320, 0.12, 'triangle', 0.08);
      } else if (type === T.DROP) {
        if (!xs('revive_chip_drop')) tone(500, 200, 0.1, 'triangle', 0.06);
      }
    }

    // ---------- 主机逻辑 ----------
    function onDown(s, x, y) {
      if (!isHost() || !coop()) return;
      const st = slot(s);
      if (st.down) return;
      Object.assign(st, { down: 1, dx: x, dy: y, pr: 0, pray: 0, gold: 0, rev: 0 });
      // 倒下的人身上的芯片掉下来
      for (const c of S.chips) if (c.carrier === s) { c.carrier = -1; c.x = clamp(x + rand(-20, 20), -api.HALF_ARENA + 30, api.HALF_ARENA - 30); c.y = clamp(y + rand(-10, 20), -api.HALF_ARENA + 30, api.HALF_ARENA - 30); c.born = S.clock; emit(T.DROP, s, c.x, c.y); } // [AUDITFIX] PHYS-17
      const ang = rand(0, Math.PI * 2);
      const cx = clamp(x + Math.cos(ang) * 46, -api.HALF_ARENA + 30, api.HALF_ARENA - 30);
      const cy = clamp(y + Math.sin(ang) * 30 + 10, -api.HALF_ARENA + 30, api.HALF_ARENA - 30);
      S.chips.push({ id: S.chipId++, owner: s, x: cx, y: cy, fx: x, fy: y, carrier: -1, born: S.clock });
      emit(T.DEATH, s, x, y);
      checkAllDown();
    }
    function onHostDown() {
      if (!isHost() || !coop()) return false;
      const g = game();
      const anyAlive = (g.allies || []).some(a => !a.dead);
      if (!anyAlive) return false;
      const p = g.player;
      p.hp = 0; p.invuln = 99;
      onDown(0, p.x, p.y);
      return true;
    }
    function checkAllDown() {
      const g = game();
      const hostAlive = !slot(0).down;
      const allyAlive = (g.allies || []).some(a => !a.dead);
      if (!hostAlive && !allyAlive) {
        S.chips = [];
        api.triggerGameOver(false);
      }
    }
    function startRevive(s, idx, by) {
      const g = game(); const st = slot(s);
      // 落点：Logo 前方、跪拜者的另一侧，避免和跪着的人叠在一起
      const side = by && by.x > CFG.LOGO_X ? -1 : 1;
      const lx = CFG.LOGO_X + side * (70 + idx * 56);
      const ly = CFG.LOGO_Y + 80;
      if (s === 0) {
        const p = g.player; const mx = api.getEffectiveStats().maxHp;
        p.hp = Math.max(1, Math.ceil(mx * CFG.REVIVE_HP)); p.x = lx; p.y = ly; p.vx = 0; p.vy = 0;
        p.invuln = CFG.REVIVE_ANIM + CFG.GOLD_T;
      } else {
        const al = (g.allies || []).find(a => a.slot === s); if (!al) return;
        al.dead = false; al.hp = Math.max(1, Math.ceil(al.maxHp * CFG.REVIVE_HP)); al.x = lx; al.y = ly; al.vx = 0; al.vy = 0;
        al.invuln = CFG.REVIVE_ANIM + CFG.GOLD_T;
      }
      Object.assign(st, { down: 0, rev: CFG.REVIVE_ANIM, gold: 0, lx, ly, pr: 0, pray: 0 });
      emit(T.REVIVE, s, lx, ly);
    }
    function setPos(s, x, y) {
      const g = game();
      if (s === 0) { g.player.x = x; g.player.y = y; g.player.vx = 0; g.player.vy = 0; }
      else { const al = (g.allies || []).find(a => a.slot === s); if (al) { al.x = x; al.y = y; al.vx = 0; al.vy = 0; } }
    }
    function setInvuln(s, v) {
      const g = game();
      if (s === 0) g.player.invuln = Math.max(g.player.invuln || 0, v);
      else { const al = (g.allies || []).find(a => a.slot === s); if (al) al.invuln = Math.max(al.invuln || 0, v); }
    }

    function hostUpdate(dt) {
      const g = game();
      const acts = actors();
      const present = new Set(acts.map(a => a.slot));
      // 掉线的人：芯片删除
      S.chips = S.chips.filter(c => present.has(c.owner));
      for (const a of acts) {
        const st = slot(a.slot);
        // 波次开始等外部途径复活了 → 清理
        if (st.down && !a.dead && a.slot !== 0) { st.down = 0; S.chips = S.chips.filter(c => c.owner !== a.slot); }
        if (st.down && a.slot === 0) { g.player.hp = 0; g.player.invuln = 99; }
        if (st.rev > 0) {
          st.rev -= dt; setPos(a.slot, st.lx, st.ly); setInvuln(a.slot, st.rev + CFG.GOLD_T);
          if (st.rev <= 0) { st.rev = 0; st.gold = CFG.GOLD_T; }
        } else if (st.gold > 0) {
          st.gold -= dt;
          setInvuln(a.slot, Math.max(0.0001, st.gold));
          if (st.gold <= 0) {
            st.gold = 0;
            if (a.slot === 0) g.player.invuln = 0.0; else { const al = (g.allies || []).find(x => x.slot === a.slot); if (al) al.invuln = 0; }
            emit(T.GOLD_END, a.slot, a.x, a.y);
          }
        }
      }
      // 芯片：拾取 / 跟随 / 掉落
      const living = acts.filter(a => !a.dead && !(slot(a.slot).rev > 0));
      for (const c of S.chips) {
        if (c.carrier >= 0) {
          const car = acts.find(a => a.slot === c.carrier);
          if (!car || car.dead) { c.carrier = -1; c.born = S.clock - CFG.CHIP_DELAY + 0.4; emit(T.DROP, c.owner, c.x, c.y); continue; }
          c.x = car.x; c.y = car.y;
        } else if (S.clock - c.born > CFG.CHIP_DELAY) {
          for (const a of living) {
            if (Math.hypot(a.x - c.x, a.y - c.y) < CFG.PICK_R) { c.carrier = a.slot; emit(T.PICK, a.slot, a.x, a.y); break; }
          }
        }
      }
      // 祈祷
      for (const a of living) {
        const st = slot(a.slot);
        const carried = S.chips.filter(c => c.carrier === a.slot);
        const _pdx = (a.x - CFG.LOGO_X) / CFG.PRAY_R, _pdy = (a.y - (CFG.LOGO_Y + 10)) / (CFG.PRAY_R * 0.72);
        const inZone = (_pdx * _pdx + _pdy * _pdy) <= 1; // [AUDITFIX] PHYS-14 椭圆祈祷圈精准对齐视觉
        if (st.cool > 0) st.cool -= dt;
        const hurt = st.lastHp != null && a.hp < st.lastHp;
        st.lastHp = a.hp;
        if (carried.length && inZone && st.cool <= 0) {
          if (hurt && st.pray) {
            st.pr = Math.max(0, st.pr - CFG.HIT_PENALTY); st.cool = CFG.HIT_COOL; st.pray = 0;
            emit(T.PRAY_HIT, a.slot, a.x, a.y);
            continue;
          }
          if (!st.pray) { st.pray = 1; st.ch = Math.floor(Math.random() * KNEEL_LINES.length); }
          st.pr += dt / CFG.PRAY_T;
          if (st.pr >= 1) {
            st.pr = 0; st.pray = 0;
            carried.forEach((c, i) => startRevive(c.owner, i, a));
            S.chips = S.chips.filter(c => c.carrier !== a.slot);
          }
        } else {
          st.pray = 0;
          if (!inZone) st.pr = Math.max(0, st.pr - dt * 0.5);
        }
      }
      for (const a of acts) if (a.dead || !S.chips.some(c => c.carrier === a.slot)) { const st = slot(a.slot); if (a.dead) st.pray = 0; }
      // 大祭司：有人跪拜时变身跳大神，念咒每 CHANT_EVERY 换一句
      const P = S.priest;
      const anyPray = Object.values(S.slots).some(x => x.pray || x.rev > 0);
      if (anyPray && !P.on) { P.on = 1; P.onAt = S.clock; P.chantAcc = 0; P.ch = Math.floor(Math.random() * CHANTS.length); }
      else if (!anyPray && P.on && S.clock - (P.lastPray || 0) > 0.6) { P.on = 0; P.offAt = S.clock; }
      if (anyPray) P.lastPray = S.clock;
      if (P.on) {
        P.chantAcc += dt;
        if (P.chantAcc >= CFG.CHANT_EVERY) { P.chantAcc = 0; let n = Math.floor(Math.random() * CHANTS.length); if (n === P.ch) n = (n + 1) % CHANTS.length; P.ch = n; }
      }
    }

    function clearTimers() {
      if (S._timers) { S._timers.forEach(h => clearTimeout(h)); S._timers.clear(); }
    }
    function stopAudioNow() {
      SX.on = 0; SX.chantDelay = 0; SX.kow = 0.55;
      try { if (G.PotatoSfxExtra) G.PotatoSfxExtra.stop('rv_chant', 60); } catch (e) {}
    }
    function onWaveStart() { // [AUDITFIX] COMBAT-02/FLOW-04 清全量倒地/金身/冷却/大祭司（onAt/offAt=-99 防单人 clock=0 永久 morph=1）
      clearTimers();
      S.chips = [];
      for (const k of Object.keys(S.slots)) {
        const st = S.slots[k];
        st.down = 0; st.pray = 0; st.pr = 0; st.rev = 0; st.gold = 0; st.cool = 0; st.lastHp = null;
      }
      for (const k of Object.keys(S.anims)) { S.anims[k].death = null; S.anims[k].revive = null; S.anims[k].shatter = null; }
      S.priest.on = 0; S.priest.onAt = -99; S.priest.offAt = -99;
      stopAudioNow();
    }

    function reset() { // [AUDITFIX] FLOW-04 清计时器/seq/音频彻底复位
      clearTimers();
      S.slots = {}; S.chips = []; S.anims = {}; S.events = []; S.seq = 0; S.lastSeen = -1; S.beam = -99; S.chantShown = {};
      S.priest = { on: 0, ch: 0, chantAcc: 0, onAt: -99, offAt: -99 };
      stopAudioNow();
    }

    // ---------- 每帧（主机/客机共用） ----------
    // [RELEASE_MERGE] 大祭司变身 / 念咒循环（chant_1）/ 磕头 —— 主机和客机都按 priest.on、slots.pray 本地出声
    const SX = { on: 0, chantDelay: 0, kow: 0.5 };
    function sfxTick(dt) {
      const X = G.PotatoSfxExtra; if (!X) return;
      const P = S.priest, playing = api.getState() === 'playing';
      if (P.on && playing && !SX.on) { SX.on = 1; X.play('revive_priest_transform'); SX.chantDelay = 0.45; }
      if ((!P.on || !playing) && SX.on) { SX.on = 0; X.stop('rv_chant', 140); }
      if (SX.on) { if (SX.chantDelay > 0) SX.chantDelay -= dt; else if (!X.looping('rv_chant')) X.loop('rv_chant', 'revive_chant', { gain: 0.9 }); }
      const anyPray = playing && Object.values(S.slots).some(st => st.pray);
      if (anyPray) { SX.kow += dt; if (SX.kow >= 0.967) { SX.kow = 0; X.play('revive_kowtow', { gain: 0.8 }); } } else SX.kow = 0.55;
    }
    function update(dt) {
      if (!coop()) { if (SX.on) stopAudioNow(); return; } // [AUDITFIX] FLOW-04 兜底停音
      S.clock += dt;
      try { sfxTick(dt); } catch (e) {}
      if (isHost() && api.getState() === 'playing') hostUpdate(dt);
      // 金身闪光粒子（纯表现，两端各自生成，走 FX_CAPS.particles）
      S.sparkleAcc += dt;
      if (S.sparkleAcc >= CFG.SPARKLE_EVERY) {
        S.sparkleAcc = 0;
        for (const a of actors()) {
          const st = S.slots[a.slot];
          if (st && st.gold > 0 && !a.dead) {
            api.pushFx('particles', { x: a.x + rand(-20, 20), y: a.y + rand(-34, 12), vx: rand(-14, 14), vy: rand(-70, -35), r: rand(2.6, 4.2), color: Math.random() < 0.5 ? '#fde047' : '#fff7c2', life: 0.5, maxLife: 0.5, shape: 'plus' });
          }
        }
      }
    }

    // ---------- 快照 ----------
    function snap() {
      if (!coop()) return undefined;
      const s = [];
      for (const k of Object.keys(S.slots)) {
        const st = S.slots[k];
        if (!st.down && !st.gold && !st.rev && !st.pray && !st.pr) continue;
        s.push([+k, st.down ? 1 : 0, Math.round((st.gold || 0) * 10), Math.round((st.rev || 0) * 10), Math.round((st.pr || 0) * 100), st.pray ? 1 : 0, st.ch || 0, Math.round(st.dx || 0), Math.round(st.dy || 0)]);
      }
      return {
        s,
        c: S.chips.map(c => [c.id, c.owner, Math.round(c.x), Math.round(c.y), c.carrier, Math.round(c.fx || c.x), Math.round(c.fy || c.y)]),
        e: S.events.slice(-6), // [AUDITFIX] COOP-06 限宽省流量
        pz: [S.priest.on ? 1 : 0, S.priest.ch]
      };
    }
    function applySnap(rv) {
      if (!rv) return;
      const seen = new Set();
      for (const r of (rv.s || [])) {
        const st = slot(r[0]); seen.add(r[0]);
        st.down = r[1]; st.gold = r[2] / 10; st.rev = r[3] / 10; st.pr = r[4] / 100; st.pray = r[5]; st.ch = r[6]; st.dx = r[7]; st.dy = r[8];
      }
      for (const k of Object.keys(S.slots)) if (!seen.has(+k)) { const st = S.slots[k]; st.down = 0; st.gold = 0; st.rev = 0; st.pr = 0; st.pray = 0; }
      const old = new Map(S.chips.map(c => [c.id, c]));
      S.chips = (rv.c || []).map(r => {
        const o = old.get(r[0]);
        return { id: r[0], owner: r[1], x: r[2], y: r[3], carrier: r[4], fx: r[5], fy: r[6], born: o ? o.born : S.clock };
      });
      if (rv.pz) {
        const P = S.priest;
        if (rv.pz[0] && !P.on) P.onAt = S.clock;
        if (!rv.pz[0] && P.on) P.offAt = S.clock;
        P.on = rv.pz[0]; P.ch = rv.pz[1];
      }
      const evs = rv.e || [];
      if (S.lastSeen < 0) {
        // 中途加入：不回放旧事件，只补上倒地尸体
        S.lastSeen = evs.length ? evs[evs.length - 1][0] : 0;
        for (const k of Object.keys(S.slots)) { const st = S.slots[k]; if (st.down) { const A = S.anims[k] || (S.anims[k] = {}); const a = actorBySlot(+k); A.death = { t0: S.clock - 5, x: st.dx, y: st.dy, charId: a ? a.charId : 'balanced', facing: 1, items: [] }; } }
        return;
      }
      for (const e of evs) if (e[0] > S.lastSeen) { S.lastSeen = e[0]; playEvent(e); }
      if (evs.length && evs[evs.length - 1][0] < S.lastSeen - 5) S.lastSeen = evs[evs.length - 1][0]; // 主机重开
    }

    // ---------- 查询（给 index.html 挂点用） ----------
    function isDown(s) { const st = S.slots[s]; return !!(st && st.down); }
    function frozen(s) { const st = S.slots[s]; return !!(st && (st.down || st.rev > 0 || st.pray)); }
    function enemyTarget(p, en) {
      if (!isDown(0)) return p;
      let best = p, bd = 1e9;
      for (const al of (game().allies || [])) {
        if (al.dead) continue;
        const d = Math.hypot(al.x - en.x, al.y - en.y);
        if (d < bd) { bd = d; best = al; }
      }
      return best;
    }
    function botGoal(al) {
      if (S.chips.some(c => c.carrier === al.slot)) return { x: CFG.LOGO_X, y: CFG.LOGO_Y + 30 };
      let best = null, bd = 520;
      for (const c of S.chips) {
        if (c.carrier >= 0) continue;
        const d = Math.hypot(c.x - al.x, c.y - al.y);
        if (d < bd) { bd = d; best = c; }
      }
      return best ? { x: best.x, y: best.y } : null;
    }

    // ---------- 画角色：挂在三处画英雄的地方 ----------
    function reviveAge(s) { const A = S.anims[s]; return A && A.revive ? S.clock - A.revive.t0 : 99; }
    function prayMove(t) { return Math.floor(t / 1.3) % 3; }

    // 返回 false = 本帧不画这个角色（倒地，由 drawWorld 画尸体）
    function heroPre(s, ctx, x, y, t) {
      if (!coop()) return true;
      const st = S.slots[s];
      const ra = reviveAge(s);
      if (st && st.down && ra > CFG.REVIVE_ANIM) return false;
      S.cur = s;
      ctx.save();
      if (ra < CFG.REVIVE_ANIM) {
        // 从天而降，头朝下插进地里，蹬腿，弹出翻身
        let yOff = 0, rot = Math.PI, sx = 1, sy = 1, clipY = null;
        if (ra < 0.42) { const k = ra / 0.42; yOff = -560 * (1 - k * k); }
        else if (ra < 1.22) {
          const k = ra - 0.42; clipY = y + 16;
          const jolt = (Math.abs(k - 0.35) < 0.06 || Math.abs(k - 0.62) < 0.06) ? 1 : 0;
          rot = Math.PI + Math.sin(k * 40) * 0.05 + jolt * 0.12;
          sx = 1 + (k < 0.12 ? (0.12 - k) * 2.2 : 0) + jolt * 0.08; sy = 1 - (k < 0.12 ? (0.12 - k) * 2.0 : 0);
          yOff = -12;
        } else {
          const k = (ra - 1.22) / (CFG.REVIVE_ANIM - 1.22);
          yOff = -Math.sin(k * Math.PI) * 95; rot = Math.PI + k * Math.PI;
          if (k > 0.85) { sx = 1.25; sy = 0.78; }
        }
        if (clipY != null) { ctx.beginPath(); ctx.rect(x - 400, y - 400, 800, clipY - (y - 400)); ctx.clip(); }
        ctx.translate(x, y + yOff); ctx.rotate(rot); ctx.scale(sx, sy); ctx.translate(-x, -y);
      } else if (st && st.pray) {
        // 跪下 + 朝大祭司方向磕头（头点地、一下一下）
        const f = npcPos().x >= x ? 1 : -1;
        const bow = Math.pow(Math.max(0, Math.sin(t * 6.5)), 0.6);
        ctx.translate(x, y + 22);
        ctx.translate(0, 4);
        ctx.scale(1.06, 0.84);
        ctx.rotate(f * (0.35 + 0.95 * bow));
        ctx.translate(-x, -(y + 22));
      } else if (st && st.gold > CFG.GOLD_T - 0.25) {
        const k = (CFG.GOLD_T - st.gold) / 0.25;
        ctx.translate(x, y + 22); ctx.scale(1 + 0.25 * (1 - k), 1 - 0.22 * (1 - k)); ctx.translate(-x, -(y + 22));
      }
      return true;
    }
    function heroPost(s, ctx) {
      if (S.cur === s) { ctx.restore(); S.cur = null; }
    }

    function goldTint(s) {
      return function (g) {
        const ph = ((S.clock * 1.25) % 1.4) / 1.4;      // 高光扫过
        const bx = 20 + ph * 140;
        const gr = g.createLinearGradient(bx - 40, 40, bx + 40, 120);
        gr.addColorStop(0, 'rgba(232,160,20,0.80)');
        gr.addColorStop(0.42, 'rgba(255,210,60,0.80)');
        gr.addColorStop(0.5, 'rgba(255,255,230,0.96)');
        gr.addColorStop(0.58, 'rgba(255,210,60,0.80)');
        gr.addColorStop(1, 'rgba(200,130,10,0.82)');
        return gr;
      };
    }
    // rigDrawHero 里调用：返回 { tint, poseFn, invuln } 覆盖
    function rigOverride(st0) {
      const s = S.cur; if (s == null) return null;
      const st = S.slots[s] || {};
      const ra = reviveAge(s);
      const out = {};
      if (ra < CFG.REVIVE_ANIM) {
        out.invuln = 0;
        out.poseFn = function (B) {   // 插地蹬腿 + 手乱挥
          const k = S.clock * 22;
          if (B.foot_l) { B.foot_l.rot = Math.sin(k) * 1.2; B.foot_l.dy = -Math.abs(Math.sin(k)) * 34; }
          if (B.foot_r) { B.foot_r.rot = -Math.sin(k + 1.4) * 1.2; B.foot_r.dy = -Math.abs(Math.sin(k + 1.4)) * 34; }
          if (B.arm_l) B.arm_l.rot = -1.6 + Math.sin(k * 0.8) * 0.6;
          if (B.arm_r) B.arm_r.rot = 1.6 - Math.sin(k * 0.8) * 0.6;
          if (B.eye_l) B.eye_l.sy = 1.4; if (B.eye_r) B.eye_r.sy = 1.4;
        };
      } else if (st.pray) {
        const t = S.clock;
        const a = actorBySlot(s);
        if (a) out.facing = npcPos().x >= a.x ? 1 : -1;
        out.poseFn = function (B) {   // 跪拜：脚折起来，双手举过头顶一拜一拜
          const bow = Math.max(0, Math.sin(t * 6.5));
          if (B.foot_l) { B.foot_l.rot = 1.1; B.foot_l.dy = -10; }
          if (B.foot_r) { B.foot_r.rot = 1.1; B.foot_r.dy = -10; }
          if (B.arm_l) B.arm_l.rot = -2.3 + bow * 0.9;
          if (B.arm_r) B.arm_r.rot = 2.3 - bow * 0.9;
          if (B.eye_l) B.eye_l.hidden = bow > 0.4; if (B.eye_r) B.eye_r.hidden = bow > 0.4;
        };
      }
      if (st.gold > 0 && ra >= CFG.REVIVE_ANIM) { out.tint = goldTint(s); out.invuln = 0; }
      const A = S.anims[s];
      if (A && A.shatter && S.clock - A.shatter.t0 < 0.3) out.tint = 'rgba(255,255,255,' + (0.85 * (1 - (S.clock - A.shatter.t0) / 0.3)).toFixed(2) + ')';
      return out;
    }

    // ---------- 世界层（角色下面）：尸体 / 灵魂 / 祈祷区 / 插地土坑 ----------
    function drawWorld(ctx, t) {
      if (!coop()) return;
      drawNpc(ctx, t);
      const carrying = S.chips.some(c => c.carrier >= 0);
      if (carrying || Object.values(S.slots).some(s => s.pray)) {
        const pulse = 0.5 + 0.5 * Math.sin(t * 5);
        ctx.save();
        ctx.translate(CFG.LOGO_X, CFG.LOGO_Y);
        ctx.strokeStyle = 'rgba(253,224,71,' + (0.55 + pulse * 0.4) + ')';
        ctx.lineWidth = 4; ctx.setLineDash([14, 10]); ctx.lineDashOffset = -t * 30;
        ctx.beginPath(); ctx.ellipse(0, 10, CFG.PRAY_R, CFG.PRAY_R * 0.72, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = 'rgba(253,224,71,0.10)'; ctx.fill();
        if (!Object.values(S.slots).some(s => s.pray)) label(ctx, 0, -CFG.PRAY_R * 0.72 - 6, '带芯片进圈，跪拜大祭司复活', '#fde047', 15);
        ctx.restore();
      }
      // 插地时的土坑
      for (const k of Object.keys(S.anims)) {
        const A = S.anims[k];
        if (A.revive) {
          const ra = S.clock - A.revive.t0;
          if (ra > 0.38 && ra < 1.6) {
            ctx.save(); ctx.translate(A.revive.x, A.revive.y + 10);
            ctx.fillStyle = '#3b2a1e'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2.5;
            ctx.beginPath(); ctx.ellipse(0, 0, 30, 10, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
            if (ra < 0.55) { ctx.strokeStyle = '#fde68a'; ctx.lineWidth = 3; for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2; ctx.beginPath(); ctx.moveTo(Math.cos(a) * 34, Math.sin(a) * 12); ctx.lineTo(Math.cos(a) * 52, Math.sin(a) * 20); ctx.stroke(); } }
            ctx.restore();
          }
        }
        if (A.death && S.slots[k] && S.slots[k].down) drawCorpse(ctx, +k, A.death, t);
      }
      // 地上芯片的影子
      for (const c of S.chips) if (c.carrier < 0) {
        ctx.fillStyle = 'rgba(0,0,0,0.35)';
        ctx.beginPath(); ctx.ellipse(c.x, c.y + 20, 15, 5, 0, 0, Math.PI * 2); ctx.fill();
      }
    }

    function drawCorpse(ctx, s, D, t) {
      const a = S.clock - D.t0;
      // 弹跳：起跳 vz=430，重力 1500，恢复系数 0.42
      let z = 0, rot = 0, sq = 0;
      const bounces = [[0, 430]]; let tt = a, v = 430, t0 = 0; let air = true;
      for (let i = 0; i < 3; i++) {
        const dur = 2 * v / 1500;
        if (tt < dur) { z = v * tt - 0.5 * 1500 * tt * tt; break; }
        tt -= dur; t0 += dur; v *= 0.42;
        if (i === 2) { air = false; }
      }
      if (air && z > 0) rot = Math.min(a, 0.95) * 13 * D.facing; else rot = Math.PI / 2 * D.facing;
      const landT = a; if (z <= 0.5) { sq = Math.max(0, 0.25 - (landT % 0.3)) ; }
      const lying = a > 0.95;
      ctx.save();
      ctx.translate(D.x, D.y + 22);
      ctx.fillStyle = 'rgba(0,0,0,0.38)';
      ctx.beginPath(); ctx.ellipse(0, 0, 26, 8, 0, 0, Math.PI * 2); ctx.fill();
      ctx.translate(0, -z);
      if (lying) { ctx.rotate(Math.PI / 2 * D.facing); ctx.scale(1.08, 0.9); ctx.translate(-20 * D.facing * 0, -22); }
      else { ctx.translate(0, -22); ctx.rotate(rot); ctx.scale(1 + sq, 1 - sq); }
      S.cur = null;
      const poseFn = function (B) {
        if (B.eye_l) B.eye_l.hidden = true; if (B.eye_r) B.eye_r.hidden = true;
        if (B.arm_l) B.arm_l.rot = lying ? -0.4 + Math.sin(t * 3) * 0.08 : -2.2;
        if (B.arm_r) B.arm_r.rot = lying ? 0.4 : 2.2;
        if (B.foot_l) B.foot_l.rot = lying ? -0.3 + Math.sin(t * 6) * 0.15 : 0.8;
        if (B.foot_r) B.foot_r.rot = lying ? 0.3 : -0.8;
        if (B.mouth) B.mouth.sy = 0.5;
      };
      api.rigDrawHero(ctx, D.charId, 0, 0, { facing: D.facing, moving: false, t, items: [], weapons: [], skipWeapons: true, poseFn }, 'rgba(110,110,125,0.45)');
      // 叉叉眼
      ctx.strokeStyle = '#141118'; ctx.lineWidth = 2.6;
      for (const ex of [-8, 8]) { ctx.beginPath(); ctx.moveTo(ex - 4, -10); ctx.lineTo(ex + 4, -2); ctx.moveTo(ex + 4, -10); ctx.lineTo(ex - 4, -2); ctx.stroke(); }
      ctx.restore();
      if (lying) {
        // 头上转圈的小星星
        for (let i = 0; i < 3; i++) {
          const an = t * 4 + i * 2.09;
          star(ctx, D.x + Math.cos(an) * 22, D.y - 2 + Math.sin(an) * 7, 5, '#fde047');
        }
        // 半透明灵魂飘在上面挥手
        const bob = Math.sin(t * 2.4) * 6;
        ctx.save(); ctx.globalAlpha = 0.42;
        api.rigDrawHero(ctx, D.charId, D.x + Math.sin(t * 1.3) * 8, D.y - 56 + bob, { facing: D.facing, moving: false, t, items: [], weapons: [], skipWeapons: true, poseFn: function (B) { if (B.arm_r) B.arm_r.rot = 2.4 + Math.sin(t * 9) * 0.5; if (B.foot_l) B.foot_l.hidden = true; if (B.foot_r) B.foot_r.hidden = true; } }, 'rgba(190,235,255,0.75)', 40);
        ctx.restore();
        const carried = S.chips.some(c => c.owner === s && c.carrier >= 0);
        const lines = carried ? SOUL_CHEER : SOUL_LINES;
        const li = Math.floor((t + s) / 3.2) % lines.length;
        if (((t + s) % 3.2) < 1.8) bubble(ctx, D.x, D.y - 92 + bob, lines[li], 12, colorOf(s), 1, D.y + 30);
      }
    }

    // ---------- 顶层（角色上面）：芯片 / 咒语气泡 / 进度环 / Logo 光柱 ----------
    function drawTop(ctx, t) {
      if (!coop()) return;
      const acts = actors();
      const charOf = (s) => { const a = acts.find(x => x.slot === s); return a ? a.charId : (S.anims[s] && S.anims[s].death ? S.anims[s].death.charId : 'balanced'); };
      // Logo 光柱
      const ba = S.clock - S.beam;
      if (ba >= 0 && ba < 1.7) {
        const k = ba < 0.15 ? ba / 0.15 : (ba > 1.2 ? 1 - (ba - 1.2) / 0.5 : 1);
        const w = 70 + Math.sin(ba * 30) * 8;
        ctx.save(); ctx.translate(CFG.LOGO_X, CFG.LOGO_Y);
        ctx.globalAlpha = 0.85 * k;
        const gr = ctx.createLinearGradient(-w, 0, w, 0);
        gr.addColorStop(0, 'rgba(253,224,71,0)'); gr.addColorStop(0.3, 'rgba(253,224,71,0.75)');
        gr.addColorStop(0.5, 'rgba(255,255,240,1)'); gr.addColorStop(0.7, 'rgba(253,224,71,0.75)'); gr.addColorStop(1, 'rgba(253,224,71,0)');
        ctx.fillStyle = gr; ctx.fillRect(-w, -1200, w * 2, 1240);
        ctx.strokeStyle = '#fff7c2'; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.ellipse(0, 30, 40 + ba * 160, (40 + ba * 160) * 0.35, 0, 0, Math.PI * 2); ctx.globalAlpha = 0.7 * (1 - ba / 1.7); ctx.stroke();
        ctx.restore();
      }
      // 芯片
      for (const c of S.chips) {
        if (c.carrier >= 0) {
          const car = acts.find(a => a.slot === c.carrier); if (!car) continue;
          const idx = S.chips.filter(o => o.carrier === c.carrier).indexOf(c);
          const st = S.slots[c.carrier] || {};
          const hop = st.pray ? Math.abs(Math.sin(t * 9)) * 8 : Math.sin(t * 4 + idx) * 3;
          drawChip(ctx, car.x + idx * 14, car.y - 64 - idx * 8 - hop, charOf(c.owner), colorOf(c.owner), 0.95, t, 1);
        } else {
          const age = S.clock - c.born;
          let x = c.x, y = c.y;
          if (age < CFG.CHIP_DELAY && c.fx != null) { // 从尸体里抛出来
            const k = clamp((age - 0.2) / (CFG.CHIP_DELAY - 0.2), 0, 1);
            if (age < 0.2) continue;
            x = c.fx + (c.x - c.fx) * k; y = c.fy + (c.y - c.fy) * k - Math.sin(k * Math.PI) * 70;
          } else y += Math.sin(t * 3.2 + c.id) * 5 - 6;
          drawChip(ctx, x, y, charOf(c.owner), colorOf(c.owner), 1.1, t, 0);
        }
      }
      // 祈祷：咒语气泡 + 进度环
      for (const a of acts) {
        const st = S.slots[a.slot]; if (!st || !st.pray || a.dead) continue;
        if (((S.clock + a.slot) % 2.6) < 1.3) bubble(ctx, a.x, a.y - 84, KNEEL_LINES[(st.ch + Math.floor((S.clock + a.slot) / 2.6)) % KNEEL_LINES.length], 11, colorOf(a.slot), 0.85, a.y + 66);
        ctx.save(); ctx.translate(a.x, a.y + 22);
        ctx.lineWidth = 6; ctx.strokeStyle = 'rgba(20,17,24,0.6)';
        ctx.beginPath(); ctx.ellipse(0, 0, 32, 12, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.strokeStyle = '#fde047'; ctx.lineWidth = 4.5;
        ctx.beginPath(); ctx.ellipse(0, 0, 32, 12, 0, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * clamp(st.pr, 0, 1)); ctx.stroke();
        ctx.restore();
        label(ctx, a.x, a.y + 52, '膜拜中 ' + Math.round(clamp(st.pr, 0, 1) * 100) + '%', '#fde047', 13);
      }
      // 大祭司念咒气泡
      const P = S.priest;
      if (P.on) {
        const np = npcPos();
        const sh = S.chantShown.npc || (S.chantShown.npc = { ch: -1, t0: 0 });
        if (sh.ch !== P.ch) { sh.ch = P.ch; sh.t0 = S.clock; mumble(); }
        const pop = clamp((S.clock - sh.t0) / 0.15, 0, 1);
        bubble(ctx, np.x, np.y - 128, CHANTS[P.ch % CHANTS.length], 14, '#a855f7', 0.6 + 0.4 * pop, np.y + 52);
      }
    }
    let lastMumble = 0;
    function mumble() {
      if (S.clock - lastMumble < 0.5) return; lastMumble = S.clock;
      if (G.PotatoSfxExtra && G.PotatoSfxExtra.looping('rv_chant')) return;
      if (!S._timers) S._timers = new Set();
      for (let i = 0; i < 4; i++) { const h = setTimeout(() => { S._timers.delete(h); if (coop() && api.getState() === 'playing') tone(rand(260, 520), rand(200, 480), 0.07, 'square', 0.035); }, i * 85); S._timers.add(h); } // [AUDITFIX]
    }

    // ---------- 屏幕层：边缘箭头 + 倒地提示 ----------
    function drawScreen(ctx, w, h) {
      if (!coop() || api.getState() !== 'playing') return;
      const g = game();
      const mySlot = isClient() ? net().mySlot : 0;
      const me = actorBySlot(mySlot);
      const cam = g.camera;
      const _z = (G.__pixi1 && G.__pixi1.CAM1 && typeof G.__pixi1.CAM1.zoom === 'function') ? G.__pixi1.CAM1.zoom() : 1;
      const toScreen = (x, y) => [w / 2 + (x - cam.x) * _z, h / 2 + (y - cam.y) * _z]; // [AUDITFIX] REND-06
      const myDown = isDown(mySlot);
      const iCarry = S.chips.some(c => c.carrier === mySlot);
      const targets = [];
      for (const c of S.chips) if (c.carrier < 0) targets.push({ x: c.x, y: c.y, color: colorOf(c.owner), txt: '芯片' });
      if (iCarry) targets.push({ x: CFG.LOGO_X, y: CFG.LOGO_Y, color: '#fde047', txt: 'LOGO' });
      for (const tg of targets) {
        const [sx, sy] = toScreen(tg.x, tg.y);
        const m = 46;
        if (sx > m && sx < w - m && sy > m + 40 && sy < h - m) continue;
        const cx = w / 2, cy = h / 2;
        const ang = Math.atan2(sy - cy, sx - cx);
        const rx = (w / 2 - m), ry = (h / 2 - m - 20);
        const f = Math.min(rx / Math.abs(Math.cos(ang) || 1e-6), ry / Math.abs(Math.sin(ang) || 1e-6));
        const ax = cx + Math.cos(ang) * f, ay = cy + Math.sin(ang) * f;
        const bob = Math.sin(S.clock * 8) * 4;
        ctx.save(); ctx.translate(ax - Math.cos(ang) * bob, ay - Math.sin(ang) * bob); ctx.rotate(ang);
        ctx.fillStyle = tg.color; ctx.strokeStyle = '#141118'; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(20, 0); ctx.lineTo(-10, -14); ctx.lineTo(-4, 0); ctx.lineTo(-10, 14); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.restore();
        label(ctx, ax - Math.cos(ang) * 34, ay - Math.sin(ang) * 30 + 4, tg.txt, tg.color, 12);
      }
      if (myDown) {
        ctx.save();
        ctx.fillStyle = 'rgba(40,40,60,0.28)'; ctx.fillRect(0, 0, w, h);
        ctx.restore();
        const mine = S.chips.find(c => c.owner === mySlot);
        const txt = mine && mine.carrier >= 0 ? '队友捡到你的芯片了！等他去 LOGO 磕头～' : '你倒下了！等队友捡芯片去 LOGO 拜大祭司复活';
        bubble(ctx, w / 2, h * 0.2, txt, Math.max(13, Math.min(17, w / 26)), '#f87171');
      }
      if (me && !myDown) {
        const st = S.slots[mySlot];
        if (st && st.gold > 0) label(ctx, w / 2, h * 0.2, '金身无敌 ' + st.gold.toFixed(1) + 's', '#fde047', Math.max(16, Math.min(22, w / 20)));
      }
    }

    // ---------- 商人 NPC / 大祭司（可插拔） ----------
    // 共用约定：shop_npc 模块调用 REV.setNpc({ x, y, draw(ctx, x, y, t, ps), costume }) 即可接管绘制。
    //   ps = priestState()：{ on, morph(0..1 变身进度), danceT, ch, chant, arms:{l,r}, bodyRot, hop, spin }
    //   costume === 'self' 表示 NPC 模块自己画祭司袍/高帽；否则本模块在其上叠画占位祭司服饰。
    function npcPos() { const n = S.npc; return n && n.x != null ? { x: n.x, y: n.y } : { x: CFG.NPC_X, y: CFG.NPC_Y }; }
    function setNpc(n) { S.npc = n || null; }
    function priestState() {
      const P = S.priest;
      const morph = P.on ? clamp((S.clock - P.onAt) / CFG.MORPH_T, 0, 1) : clamp(1 - (S.clock - P.offAt) / CFG.MORPH_T, 0, 1);
      const dt = S.clock - P.onAt, t = S.clock;
      const move = Math.floor(dt / 1.2) % 3;           // 0 摇摆挥手 1 原地转圈 2 抽风跳
      let armL = -0.3, armR = 0.3, bodyRot = 0, hop = 0, spin = 1;
      if (morph > 0.99) {
        if (move === 0) { armL = -2.4 + Math.sin(t * 14) * 0.7; armR = 2.4 + Math.sin(t * 14 + 2) * 0.7; bodyRot = Math.sin(t * 7) * 0.3; hop = Math.abs(Math.sin(t * 7)) * 10; }
        else if (move === 1) { armL = -1.6; armR = 1.6; spin = Math.cos(t * 12); hop = Math.abs(Math.sin(t * 6)) * 14; }
        else { armL = -2.8 + Math.random() * 0.8; armR = 2.8 - Math.random() * 0.8; bodyRot = Math.sin(t * 23) * 0.18; hop = Math.abs(Math.sin(t * 11)) * 22; }
      }
      return { on: !!P.on, morph, danceT: dt, move, ch: P.ch, chant: CHANTS[P.ch % CHANTS.length], arms: { l: armL, r: armR }, bodyRot, hop, spin };
    }
    function drawNpc(ctx, t) {
      const np = npcPos(); const ps = priestState();
      // 变身烟雾
      const sinceOn = S.clock - S.priest.onAt;
      if (S.priest.on && sinceOn < CFG.MORPH_T + 0.2) {
        ctx.save(); ctx.globalAlpha = clamp(1 - sinceOn / (CFG.MORPH_T + 0.2), 0, 1);
        for (let i = 0; i < 7; i++) { const a = i / 7 * Math.PI * 2 + sinceOn * 3; const r = 18 + sinceOn * 70; ctx.fillStyle = i % 2 ? '#e9d5ff' : '#f5f5f4'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(np.x + Math.cos(a) * r, np.y - 10 + Math.sin(a) * r * 0.6, 14, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
        ctx.restore();
        if (sinceOn < 0.5) label(ctx, np.x, np.y - 90 - sinceOn * 30, '变身！', '#e9d5ff', 18);
      }
      if (S.npc && typeof S.npc.draw === 'function') {
        try { S.npc.draw(ctx, np.x, np.y, t, ps); } catch (e) {}
        if (S.npc.costume !== 'self' && ps.morph > 0) drawPriestCostume(ctx, np.x, np.y, t, ps);
        return;
      }
      drawPlaceholderMerchant(ctx, np.x, np.y, t, ps);
      if (ps.morph > 0) drawPriestCostume(ctx, np.x, np.y, t, ps);
    }
    // 占位商人土豆（等 shop_npc 的正式形象接入后不再使用）
    function drawPlaceholderMerchant(ctx, x, y, t, ps) {
      ctx.save();
      ctx.fillStyle = 'rgba(0,0,0,0.38)'; ctx.beginPath(); ctx.ellipse(x, y + 30, 26, 8, 0, 0, Math.PI * 2); ctx.fill();
      ctx.translate(x, y + 28 - ps.hop); ctx.rotate(ps.bodyRot); ctx.scale(ps.spin === 1 ? 1 : (Math.abs(ps.spin) < 0.2 ? 0.2 * Math.sign(ps.spin || 1) : ps.spin), 1);
      const breathe = Math.sin(t * 3) * 0.03;
      ctx.lineWidth = 3; ctx.strokeStyle = '#141118';
      // 脚
      ctx.fillStyle = '#7c4a2a';
      for (const fx of [-11, 11]) { ctx.beginPath(); ctx.ellipse(fx, 0, 9, 5, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
      // 大背包
      ctx.fillStyle = '#8b5a2b'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-30, -54, 22, 36, 6) : ctx.rect(-30, -54, 22, 36); ctx.fill(); ctx.stroke();
      // 身体
      ctx.fillStyle = '#c99a5b';
      ctx.beginPath(); ctx.ellipse(0, -28, 22 * (1 + breathe), 28 * (1 - breathe), 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = 'rgba(120,80,40,0.35)'; for (const [sx, sy] of [[-9, -38], [8, -20], [11, -44]]) { ctx.beginPath(); ctx.arc(sx, sy, 2.2, 0, Math.PI * 2); ctx.fill(); }
      // 围裙
      ctx.fillStyle = '#16a34a'; ctx.beginPath(); ctx.moveTo(-14, -26); ctx.lineTo(14, -26); ctx.lineTo(12, -4); ctx.lineTo(-12, -4); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#fde047'; ctx.font = '900 9px PotatoSans, sans-serif'; ctx.textAlign = 'center'; ctx.fillText('$', 0, -12);
      // 眼睛 + 八字胡
      ctx.fillStyle = '#141118';
      ctx.beginPath(); ctx.arc(-7, -40, 2.8, 0, Math.PI * 2); ctx.arc(7, -40, 2.8, 0, Math.PI * 2); ctx.fill();
      ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-1, -33); ctx.quadraticCurveTo(-8, -29, -13, -34); ctx.moveTo(1, -33); ctx.quadraticCurveTo(8, -29, 13, -34); ctx.stroke();
      if (ps.morph > 0.99) { ctx.beginPath(); ctx.ellipse(0, -27, 4, 2 + Math.abs(Math.sin(t * 16)) * 3, 0, 0, Math.PI * 2); ctx.fill(); }
      // 手臂（大祭司状态下由 ps.arms 驱动）
      ctx.lineWidth = 3;
      for (const [side, rot] of [[-1, ps.arms.l], [1, ps.arms.r]]) {
        ctx.save(); ctx.translate(side * 19, -30); ctx.rotate(rot);
        ctx.strokeStyle = '#141118'; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, 18); ctx.stroke();
        ctx.fillStyle = '#c99a5b'; ctx.beginPath(); ctx.arc(0, 20, 5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.restore();
      }
      ctx.restore();
      if (ps.morph < 0.05) label(ctx, x, y - 40, '商人', '#4ade80', 11);
    }
    // 占位祭司服饰：紫色袍 + 金边 + 尖高帽（画眼睛符号）+ 铃铛法杖，随 ps 摆动
    function drawPriestCostume(ctx, x, y, t, ps) {
      const m = ps.morph;
      ctx.save();
      ctx.translate(x, y + 28 - ps.hop); ctx.rotate(ps.bodyRot);
      ctx.scale((ps.spin === 1 ? 1 : (Math.abs(ps.spin) < 0.2 ? 0.2 * Math.sign(ps.spin || 1) : ps.spin)), 1);
      ctx.globalAlpha = m;
      ctx.lineWidth = 3; ctx.strokeStyle = '#141118';
      // 袍子
      ctx.fillStyle = '#7e22ce';
      ctx.beginPath(); ctx.moveTo(-19, -24); ctx.quadraticCurveTo(0, -18, 19, -24); ctx.lineTo(27 + Math.sin(t * 9) * 3, -1); ctx.lineTo(-27 + Math.sin(t * 9 + 1) * 3, -1); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = '#fbbf24'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-25, -5); ctx.lineTo(25, -5); ctx.moveTo(0, -20); ctx.lineTo(0, -3); ctx.stroke();
      // 金色披肩领 + 胸前大圆牌
      ctx.fillStyle = '#fbbf24'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.ellipse(0, -22, 18, 6, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -12, 6, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      // 高帽
      ctx.save(); ctx.translate(0, -54); ctx.rotate(Math.sin(t * 8) * 0.25);
      ctx.fillStyle = '#6b21a8'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(-16, 2); ctx.lineTo(16, 2); ctx.quadraticCurveTo(6, -30, 4 + Math.sin(t * 6) * 6, -52); ctx.quadraticCurveTo(-6, -28, -16, 2); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#fbbf24'; ctx.beginPath(); ctx.ellipse(0, -16, 6, 4, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#141118'; ctx.beginPath(); ctx.arc(0, -16, 1.8, 0, Math.PI * 2); ctx.fill();
      star(ctx, 4 + Math.sin(t * 6) * 6, -54, 5, '#fde047');
      ctx.restore();
      // 法杖（握在右手）
      ctx.save(); ctx.translate(19, -30); ctx.rotate(ps.arms.r); ctx.translate(0, 20); ctx.rotate(-ps.arms.r * 0.6);
      ctx.strokeStyle = '#141118'; ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(0, 16); ctx.lineTo(0, -40); ctx.stroke();
      ctx.strokeStyle = '#a16207'; ctx.lineWidth = 3.5; ctx.beginPath(); ctx.moveTo(0, 16); ctx.lineTo(0, -40); ctx.stroke();
      for (const [bx, by] of [[-6, -38], [6, -34], [0, -46]]) { ctx.fillStyle = '#fde047'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.arc(bx + Math.sin(t * 20 + bx) * 2, by, 3.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke(); }
      ctx.restore();
      ctx.restore();
      if (m > 0.99) label(ctx, x, y + 50, '大祭司', '#c084fc', 12);
    }

    // ---------- 小绘制工具（手绘风：粗黑描边 + 微抖动） ----------
    function label(ctx, x, y, txt, color, size) {
      ctx.save();
      ctx.font = `900 ${size}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`;
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.lineWidth = Math.max(3, size * 0.28); ctx.strokeStyle = '#141118'; ctx.lineJoin = 'round';
      ctx.strokeText(txt, x, y); ctx.fillStyle = color; ctx.fillText(txt, x, y);
      ctx.restore();
    }
    // [SHOP_DEPTH] 气泡避开顶部 HUD / 屏幕边缘：超宽折行、左右夹回、顶部越界时翻到角色下方（below = 翻转后气泡中心的世界 y）
    function bubble(ctx, x, y, txt, size, edge, sc, below) {
      ctx.save();
      ctx.font = `900 ${size}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`;
      ctx.translate(x, y); if (sc) ctx.scale(sc, sc);
      const BS = window.BubbleSafe, k = sc || 1;
      const lines = BS ? BS.wrap(ctx, txt, BS.maxLocalW(ctx) - 26) : [txt];
      const tw = Math.max(...lines.map(l => ctx.measureText(l).width));
      const lh = size + 4, bw = tw + 22, bh = size + 16 + (lines.length - 1) * lh;
      let l = -bw / 2, tp = -bh / 2, flip = false;
      if (BS) {
        const f = BS.fit(ctx, l, tp, bw, bh + 10, below != null ? (below - y) / k - bh / 2 - 10 : null);
        l += f.dx; tp += f.dy; flip = f.flip;
      }
      const tx = Math.max(l + 14, Math.min(l + bw - 14, 0));
      ctx.fillStyle = '#fffdf4'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 3;
      ctx.beginPath();
      const r = 10;
      ctx.moveTo(l + r, tp);
      if (flip) { ctx.lineTo(tx - 6, tp); ctx.lineTo(tx, tp - 10); ctx.lineTo(tx + 8, tp); }
      ctx.lineTo(l + bw - r, tp); ctx.quadraticCurveTo(l + bw, tp, l + bw, tp + r);
      ctx.lineTo(l + bw, tp + bh - r); ctx.quadraticCurveTo(l + bw, tp + bh, l + bw - r, tp + bh);
      if (!flip) { ctx.lineTo(tx + 8, tp + bh); ctx.lineTo(tx, tp + bh + 10); ctx.lineTo(tx - 6, tp + bh); }
      ctx.lineTo(l + r, tp + bh); ctx.quadraticCurveTo(l, tp + bh, l, tp + bh - r);
      ctx.lineTo(l, tp + r); ctx.quadraticCurveTo(l, tp, l + r, tp);
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = edge; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(l + 8, tp + bh - 4); ctx.lineTo(l + bw - 8, tp + bh - 4); ctx.stroke();
      ctx.fillStyle = '#141118'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      lines.forEach((ln, i) => ctx.fillText(ln, l + bw / 2, tp + 8 + size / 2 + 1 + i * lh));
      ctx.restore();
    }
    function star(ctx, x, y, r, color) {
      ctx.save(); ctx.translate(x, y); ctx.fillStyle = color; ctx.strokeStyle = '#141118'; ctx.lineWidth = 1.6;
      ctx.beginPath();
      for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2; const rr = i % 2 ? r * 0.45 : r; ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); }
      ctx.closePath(); ctx.fill(); ctx.stroke(); ctx.restore();
    }
    function drawChip(ctx, x, y, charId, color, scale, t, carried) {
      ctx.save(); ctx.translate(x, y); ctx.scale(scale, scale);
      // 发光
      const pulse = 0.55 + 0.45 * Math.sin(t * 6);
      const gl = ctx.createRadialGradient(0, 0, 6, 0, 0, 36);
      gl.addColorStop(0, color); gl.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.globalAlpha = 0.45 + pulse * 0.35; ctx.fillStyle = gl;
      ctx.beginPath(); ctx.arc(0, 0, 36, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1;
      ctx.rotate(Math.sin(t * 2.2) * 0.12);
      // 金色针脚
      ctx.fillStyle = '#fbbf24'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 1.5;
      for (let i = -1; i <= 1; i++) {
        for (const [px, py, pw, ph] of [[-22, i * 7 - 2, 6, 4], [16, i * 7 - 2, 6, 4], [i * 7 - 2, -22, 4, 6], [i * 7 - 2, 16, 4, 6]]) {
          ctx.fillRect(px, py, pw, ph); ctx.strokeRect(px, py, pw, ph);
        }
      }
      // 板子（手绘抖边）
      ctx.fillStyle = '#15803d'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 3;
      ctx.beginPath();
      const pts = [[-17, -16], [0, -17.5], [16.5, -17], [17.5, 0], [17, 16.5], [0, 17.5], [-16.5, 17], [-17.5, 0]];
      pts.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)));
      ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = '#4ade80'; ctx.lineWidth = 1.6;
      ctx.beginPath(); ctx.moveTo(-13, -11); ctx.lineTo(-6, -11); ctx.lineTo(-3, -8); ctx.moveTo(13, 11); ctx.lineTo(6, 11); ctx.lineTo(3, 8); ctx.stroke();
      // 头像
      ctx.fillStyle = '#fffdf4'; ctx.strokeStyle = color; ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.arc(0, 0, 11, 0, Math.PI * 2); ctx.fill();
      ctx.save(); ctx.clip();
      ctx.translate(0, 3);
      api.drawHandSprite(api.heroDrawKey(charId), 26);
      ctx.restore();
      ctx.beginPath(); ctx.arc(0, 0, 11, 0, Math.PI * 2); ctx.stroke();
      // 闪光
      if ((t * 1.3) % 2 < 0.25) star(ctx, 13, -13, 5, '#fff');
      ctx.restore();
    }

    return {
      CFG, CHANTS, S,
      update, snap, applySnap, reset, onWaveStart,
      onDown, onHostDown, checkAllDown, isDown, frozen, enemyTarget, botGoal,
      heroPre, heroPost, rigOverride,
      drawWorld, drawTop, drawScreen,
      setNpc, npcPos, priestState
    };
  }

  G.PotatoRevive = { create, CFG, CHANTS };
})(typeof window !== 'undefined' ? window : globalThis);
