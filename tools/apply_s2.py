#!/usr/bin/env python3
"""[S2] M5 新赛季玩法补丁：波次编队/8事件(B1) + 精英6词缀(B2) + 8武器进化/8机制道具(B3) + Boss三阶段/无尽词条(B4) + S2/S1榜切换。

输入：release_gfx2（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_s2），拷贝全部静态资源并补丁 index.html。
开关：?s2=0 一键全关（退回 S1 规则与道具池，不扩展联机快照）。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [S2] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 's2_src' / 's2_core.js'
SRC_MD5 = '21eefc17b42071e09a3d3dc42538d3e4'
BASES = {'fa34f2e65d2c134cc0141b49663c71ec': 'release_gfx2（M4 画质自动档位 + 怪物序列帧候选）'}
MARK = '[S2]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_gfx2）')
ap.add_argument('--out', default='release_s2', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [S2]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5:
    sys.exit(f'拒绝：s2_core.js md5 {src_md5} ≠ {SRC_MD5}')

core = SRC.read_text(encoding='utf-8')
GFXM4_END = '  // ===== end [GFXM4] 公共模块 =====\n'

A = [
    # 0. 插入 S2 公共模块 + 更新版本戳
    ('M5-01 在 GFXM4 之后插入 S2 公共模块',
     GFXM4_END,
     GFXM4_END + '\n' + core),
    ('M5-02a 更新联机版本戳 BV → s2-20261204',
     "      BV: 'gx2-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [GFXM4] 新版本戳\n",
     "      BV: 's2-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [S2] 新版本戳\n"),
    ('M5-02b 更新 PERF1.VER → s2-20261204',
     "      VER: 'gx2-20261204', // [GFXM4]\n",
     "      VER: 's2-20261204', // [S2]\n"),

    # 1. ITEMS 注入 8 个新机制道具 + sdItemAllowed / 商店价格倍率
    ('M5-03a ITEMS 声明后注入 8 个 S2 机制道具',
     "    { id: 'megaphone', name: '应援喇叭', emoji: '📣', tier: 2, price: 30, maxStack: 1, coopOnly: true, desc: '联机专属：半径 160 内队友 +12% 攻速、+6% 移速（自己不受益，不叠加）', effects: {} }\n  ];\n",
     "    { id: 'megaphone', name: '应援喇叭', emoji: '📣', tier: 2, price: 30, maxStack: 1, coopOnly: true, desc: '联机专属：半径 160 内队友 +12% 攻速、+6% 移速（自己不受益，不叠加）', effects: {} }\n  ];\n  S2.injectItems(); // [S2] 注入 8 个新机制道具\n"),
    ('M5-03b sdItemAllowed 接入 S2.itemAllowed',
     '  function sdItemAllowed(it, items) {\n    if (!it || it.disabled) return false;\n',
     '  function sdItemAllowed(it, items) {\n    if (!it || it.disabled || !S2.itemAllowed(it)) return false; // [S2]\n'),
    ('M5-03c 商店价格接入无尽战时通胀倍率',
     '  function sdWeaponPrice(id, tier, w) { return Math.round((WEAPONS[id].price * (1 + (tier - 1) * 0.80)) * (1 + w * 0.11)); }\n'
     '  function sdItemPrice(it, w) { return Math.round(it.price * (1 + w * 0.12)); }\n',
     '  function sdWeaponPrice(id, tier, w) { return Math.round((WEAPONS[id].price * (1 + (tier - 1) * 0.80)) * (1 + w * 0.11) * S2.priceMult()); } // [S2]\n'
     '  function sdItemPrice(it, w) { return Math.round(it.price * (1 + w * 0.12) * S2.priceMult()); } // [S2]\n'),

    # 2. startWave 8 事件 + 编队初始化 + pickWaveMonster 扩展 + materializeEnemy 词缀/绕后/Boss阶段
    ('M5-04a startWave 扩展至 8 种波次事件',
     "    if (waveNum >= 4 && waveNum < 20 && waveNum !== 10 && waveNum !== 15 && Math.random() < (waveNum >= 11 ? 0.55 : 0.42)) {\n"
     "      const evs = [\n"
     "        { id: 'trees',   name: '果树丰收', desc: '满地外星果树，打爆狂回血！' },\n"
     "        { id: 'bombers', name: '自爆狂潮', desc: '大量自爆虫来袭，引爆连环清屏！' },\n"
     "        { id: 'elites',  name: '双倍精英', desc: '重装精英倍增，击杀精英有机会掉 1 个宝箱！' }\n"
     "      ];\n"
     "      game.waveEvent = evs[randInt(0, evs.length - 1)];\n"
     "    }\n",
     "    if (S2.on) { game.waveEvent = S2.pickWaveEvent(waveNum); } // [S2] 8 种波次事件\n"
     "    else if (waveNum >= 4 && waveNum < 20 && waveNum !== 10 && waveNum !== 15 && Math.random() < (waveNum >= 11 ? 0.55 : 0.42)) {\n"
     "      const evs = [\n"
     "        { id: 'trees',   name: '果树丰收', desc: '满地外星果树，打爆狂回血！' },\n"
     "        { id: 'bombers', name: '自爆狂潮', desc: '大量自爆虫来袭，引爆连环清屏！' },\n"
     "        { id: 'elites',  name: '双倍精英', desc: '重装精英倍增，击杀精英有机会掉 1 个宝箱！' }\n"
     "      ];\n"
     "      game.waveEvent = evs[randInt(0, evs.length - 1)];\n"
     "    }\n"),
    ('M5-04b startWave 调用 S2.onWaveStart（编队节拍与无人机炮台）',
     '    cb1OnWaveStart(waveNum);\n    renderCombatWeaponBar();\n',
     '    cb1OnWaveStart(waveNum);\n    try { S2.onWaveStart(waveNum); } catch (e) {} // [S2]\n    renderCombatWeaponBar();\n'),
    ('M5-04c pickWaveMonster 接入 8 事件刷怪权重',
     "    if (evId === 'bombers' && Math.random() < 0.42) return 'bomber';\n"
     "    if (evId === 'elites' && Math.random() < 0.24) return Math.random() < 0.55 ? 'bruiser' : 'inferno';\n",
     "    const _s2EvM = S2.pickEventMonster(evId); if (_s2EvM) return _s2EvM; // [S2]\n"
     "    if (!S2.on && evId === 'bombers' && Math.random() < 0.42) return 'bomber';\n"
     "    if (!S2.on && evId === 'elites' && Math.random() < 0.24) return Math.random() < 0.55 ? 'bruiser' : 'inferno';\n"),
    ('M5-04d materializeEnemy 接入 S2.applySpawnAttrs（词缀、侧翼、Boss 阶段）',
     "      chargeVx: 0,\n      chargeVy: 0,\n      spawnAnim: 0.26\n    });\n",
     "      chargeVx: 0,\n      chargeVy: 0,\n      spawnAnim: 0.26\n    });\n    S2.applySpawnAttrs(game.enemies[game.enemies.length - 1]); // [S2]\n"),

    # 3. 战斗结算：武器属性/开火/子弹标记/命中/击杀/受伤/稻草人/拾取/冲刺
    ('M5-05a getWeaponStats 接入加特林/狂战士/死神镰修正',
     '  function getWeaponStats(wInst) {\n    return cb1WeaponStats(wInst, getEffectiveStats(), null); // [CHARS_B1] 公式不变，加角色规则；客机同函数\n  }\n',
     '  function getWeaponStats(wInst) {\n    return S2.adjustWeaponStats(wInst, cb1WeaponStats(wInst, getEffectiveStats(), null), null); // [CHARS_B1][S2]\n  }\n'),
    ('M5-05b damageEnemy 接入护盾词缀/Boss转阶段无敌/幸运硬币',
     '    const finalDmg = Math.max(1, Math.round(rawDmg * (isCrit ? critMult : 1)));\n'
     '    enemy.hp -= finalDmg;\n',
     '    const finalDmg = Math.max(1, Math.round(rawDmg * (isCrit ? critMult : 1)));\n'
     '    const _s2Pre = S2.preDamage(enemy, finalDmg, isCrit); // [S2]\n'
     '    if (_s2Pre.dmg <= 0 && _s2Pre.noKb) return false;\n'
     '    enemy.hp -= _s2Pre.dmg;\n'),
    ('M5-05c damageEnemy 护盾词缀免击退',
     '    if (knockback > 0 && !enemy.boss) {\n',
     '    if (knockback > 0 && !enemy.boss && !_s2Pre.noKb) { // [S2]\n'),
    ('M5-05d killEnemy 接入 S2.onKill（分裂词缀、双词缀宝箱、死神镰充能）',
     '    try { GFXM4.FEEL2.onKill(enemy, game.player); } catch (e) {} // [GFXM4] A4\n',
     '    try { GFXM4.FEEL2.onKill(enemy, game.player); } catch (e) {} // [GFXM4] A4\n'
     '    try { S2.onKill(enemy); } catch (e) {} // [S2]\n'),
    ('M5-05e hurtPlayer 接入复仇之心与替身稻草人保命',
     '    if (p.hp <= 0) {\n      if (REV && REV.onHostDown()) return;\n      triggerGameOver(false);\n    }\n',
     '    try { S2.onPlayerHurt(p); } catch (e) {} // [S2] 复仇之心\n'
     '    if (p.hp <= 0) {\n      if (S2.tryScarecrowSave(p)) return; // [S2] 替身稻草人\n      if (REV && REV.onHostDown()) return;\n      triggerGameOver(false);\n    }\n'),
    ('M5-05f fireWeapon 接入进化标记与开火钩子',
     '    const def = ws.def;\n    if (def.type === \'ranged\') {\n',
     '    const def = ws.def;\n    try { S2.onWeaponFire(wInst, ws, wx, wy); } catch (e) {} // [S2]\n    if (def.type === \'ranged\') {\n'),
    ('M5-05g 新生成远程子弹挂载进化与弹射标记',
     '          tier: wInst.tier,\n          hitSet: new Set()\n        });\n      }\n',
     '          tier: wInst.tier,\n          hitSet: new Set()\n        });\n        S2.tagNewBullet(game.bullets[game.bullets.length - 1], wInst); // [S2]\n      }\n'),
    ('M5-05h 子弹命中敌人接入 S2.onBulletHit（龙息/棱镜/集束/冰封/弹射）',
     '          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n',
     '          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n'
     '          try { S2.onBulletHit(b, en); } catch (e) {} // [S2]\n'),
    ('M5-05i cb1Dash 接入冲刺火靴与影刃飞刀',
     '    o._dashOn = true; o._ramHits = 0; o._ramRefund = 0; o._ramCur = 1;\n',
     '    o._dashOn = true; o._ramHits = 0; o._ramRefund = 0; o._ramCur = 1;\n    try { S2.onDash(o, dx, dy); } catch (e) {} // [S2]\n'),
    ('M5-05j 拾取材料接入磁暴线圈与果子枯萎词条',
     '          game.materials += gain;\n          gainXp(d.xp);\n',
     '          game.materials += gain;\n          try { S2.onPickupMat(gain); } catch (e) {} // [S2]\n          gainXp(d.xp);\n'),
    ('M5-05k 果子回血接入枯萎荒原倍率',
     '          p.hp = Math.min(game.stats.maxHp, p.hp + d.val);\n',
     '          p.hp = Math.min(game.stats.maxHp, p.hp + Math.max(1, Math.round(d.val * S2.healMult()))); // [S2]\n'),

    # 4. update() 主循环：S2.hostTick、敌人词缀/Boss阶段/绕后/冰封/软分离加强
    ('M5-06a update() 接入 S2.hostTick',
     '    sdHostTick(dt); // [SHOP_DEPTH] 过热/拔刀鞘/随身炮台/应援喇叭\n',
     '    sdHostTick(dt); // [SHOP_DEPTH] 过热/拔刀鞘/随身炮台/应援喇叭\n    try { S2.hostTick(dt); } catch (e) {} // [S2]\n'),
    ('M5-06b 敌人循环接入 S2.tickEnemy 与侧翼绕后目标',
     '      const _tg = cb1AimTarget(p, en, dt); // [CHARS_B1] 远程怪瞄最近的玩家，近战照旧\n',
     '      S2.tickEnemy(en, dt); // [S2]\n      const _tg = S2.enemyMoveTarget(en, cb1AimTarget(p, en, dt)); // [CHARS_B1][S2]\n'),
    ('M5-06c 敌人移动接入冰封手表冻结与软分离加强(0.35→0.58)',
     '      const slowMult = (en.slowTimer || 0) > 0 ? 0.48 : 1.0;\n'
     '      en.x = clamp(en.x + en.vx * slowMult * dt, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n'
     '      en.y = clamp(en.y + en.vy * slowMult * dt, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n\n'
     '      // Soft separation\n'
     '      for (let j = i - 1; j >= 0; j--) {\n'
     '        const o = game.enemies[j];\n'
     '        const sx = en.x - o.x, sy = en.y - o.y;\n'
     '        const minD = en.radius + o.radius;\n'
     '        const d2 = sx * sx + sy * sy;\n'
     '        if (d2 > 0.01 && d2 < minD * minD) {\n'
     '          const d = Math.sqrt(d2);\n'
     '          const push = (minD - d) * 0.35;\n',
     '      const slowMult = (en.s2Freeze || 0) > 0 ? 0 : ((en.slowTimer || 0) > 0 ? 0.48 : 1.0); // [S2]\n'
     '      en.x = clamp(en.x + en.vx * slowMult * dt, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n'
     '      en.y = clamp(en.y + en.vy * slowMult * dt, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n\n'
     '      // Soft separation\n'
     '      for (let j = i - 1; j >= 0; j--) {\n'
     '        const o = game.enemies[j];\n'
     '        const sx = en.x - o.x, sy = en.y - o.y;\n'
     '        const minD = en.radius + o.radius;\n'
     '        const d2 = sx * sx + sy * sy;\n'
     '        if (d2 > 0.01 && d2 < minD * minD) {\n'
     '          const d = Math.sqrt(d2);\n'
     '          const push = (minD - d) * (S2.on ? 0.58 : 0.35); // [S2] P2 软分离加强\n'),

    # 5. 绘制与联机快照扩展
    ('M5-07a 世界层绘制 S2 燃烧区/子雷/编队预警/轨道卫星/Boss 气泡',
     '    try { GFXM4.FEEL2.drawShards(ctx); } catch (e) {} // [GFXM4] A4/D16\n',
     '    try { GFXM4.FEEL2.drawShards(ctx); } catch (e) {} // [GFXM4] A4/D16\n    try { S2.drawWorld(ctx, t); } catch (e) {} // [S2]\n'),
    ('M5-07b drawEnemy 绘制词缀光环、护盾条、冰封与转阶段无敌',
     '    if (PIXI1.READ1.showHpBar(en, t)) { // [PIXI1] G2\n',
     '    S2.drawEnemyAffixes(ctx, 0, 0, en.radius, en.s2Aff, en.s2ShieldMax ? (en.s2Shield || 0) / en.s2ShieldMax : 0, (en.s2Freeze || 0) > 0, (en.s2Invuln || 0) > 0); // [S2]\n    if (PIXI1.READ1.showHpBar(en, t)) { // [PIXI1] G2\n'),
    ('M5-07c 联机快照 e 条目追加可选词缀数组（第 7 项，旧客机忽略）',
     '      e: game.enemies.slice(0, 55).map(e => [e.eid || 0, e.kind, Math.round(e.x), Math.round(e.y), e.radius, e.boss ? 2 : (e.elite ? 1 : 0)]),\n',
     '      e: game.enemies.slice(0, 55).map(e => S2.netEnemyEntry(e, [e.eid || 0, e.kind, Math.round(e.x), Math.round(e.y), e.radius, e.boss ? 2 : (e.elite ? 1 : 0)])), // [S2]\n'),
    ('M5-07d 联机客机渲染词缀光环与短标',
     '      for (const en of (sn.e || [])) {\n        if (_glOn && !PIXI1.isTopEnemyKind(en[1])) continue; // [PIXI1]\n        const ie = net.interpEnemies[en[0]];\n        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];\n',
     '      for (const en of (sn.e || [])) {\n        const ie = net.interpEnemies[en[0]];\n        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];\n        if (en[6] && en[6].length && PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) S2.drawEnemyAffixes(ctx, ex, ey, en[4] || 18, en[6], 0, false, false); // [S2]\n        if (_glOn && !PIXI1.isTopEnemyKind(en[1])) continue; // [PIXI1]\n'),

    # 6. 商店检视条：T4 武器进化按钮与进化名显示
    ('M5-08a 商店槽位检视条加入 T4 武器进化按钮',
     '      const mergeIdxs = wInst.tier < MAX_WEAPON_TIER ? collectMergeIndices(wInst.id, wInst.tier, game.selectedSlot) : [];\n\n'
     '      insp.className = \'visible\';\n'
     '      insp.innerHTML = `\n'
     '        <div class="insp-info">\n'
     '          <strong class="tier-text-${weaponVisualTier(wInst.tier)}">${ws.def.name} (${weaponTierName(wInst.tier)})</strong><br>\n'
     '          <span style="color:var(--muted);">伤害 ${ws.dmg} · 冷却 ${ws.cd.toFixed(2)}s · 暴击 ${Math.round(ws.crit)}%${wInst.q ? ` · 淬火 ${wInst.q}/3` : \'\'}</span>${_sdLoss.length ? `<br><span class="sd-loss">⚠ ${_sdLoss.join(\'；\')}</span>` : \'\'}\n'
     '        </div>\n'
     '        <div class="insp-btns">\n'
     '          ${mergeIdxs.length >= MERGE_NEED ? `<button id="doMergeBtn" class="btn-merge" type="button">${UI_ICONS.merge(13)} 三合一进阶</button>` : \'\'}\n'
     '          ${_sdMeltT ? `<button id="doMeltBtn" class="btn-sell sd-melt" type="button" ${sdShopLocked() ? \'disabled\' : \'\'}>熔入 →</button>` : \'\'}\n'
     '          ${game.weapons.length > 1 ? `<button id="doSellBtn" class="btn-sell" type="button" ${(sdShopLocked() || cb1InDebt()) ? \'disabled\' : \'\'}>${cb1InDebt() ? \'欠款中不能卖\' : `${_sdRefund ? \'退货\' : \'回收\'} +${sellVal}`}</button>` : \'\'}\n'
     '        </div>\n'
     '      `;\n',
     '      const mergeIdxs = wInst.tier < MAX_WEAPON_TIER ? collectMergeIndices(wInst.id, wInst.tier, game.selectedSlot) : [];\n'
     '      const _s2Evo = S2.canEvolve(wInst); // [S2]\n\n'
     '      insp.className = \'visible\';\n'
     '      insp.innerHTML = `\n'
     '        <div class="insp-info">\n'
     '          <strong class="tier-text-${weaponVisualTier(wInst.tier)}">${S2.displayWeaponName(wInst, ws.def)} (${wInst.evolved ? \'T4进化\' : weaponTierName(wInst.tier)})</strong><br>\n'
     '          <span style="color:var(--muted);">伤害 ${ws.dmg} · 冷却 ${ws.cd.toFixed(2)}s · 暴击 ${Math.round(ws.crit)}%${wInst.q ? ` · 淬火 ${wInst.q}/3` : \'\'}</span>${_sdLoss.length ? `<br><span class="sd-loss">⚠ ${_sdLoss.join(\'；\')}</span>` : \'\'}\n'
     '        </div>\n'
     '        <div class="insp-btns">\n'
     '          ${_s2Evo ? `<button id="doEvolveBtn" class="btn-merge" type="button" style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;">⚡ 进化→${_s2Evo.name} (${_s2Evo.cost})</button>` : \'\'}\n'
     '          ${mergeIdxs.length >= MERGE_NEED ? `<button id="doMergeBtn" class="btn-merge" type="button">${UI_ICONS.merge(13)} 三合一进阶</button>` : \'\'}\n'
     '          ${_sdMeltT ? `<button id="doMeltBtn" class="btn-sell sd-melt" type="button" ${sdShopLocked() ? \'disabled\' : \'\'}>熔入 →</button>` : \'\'}\n'
     '          ${game.weapons.length > 1 ? `<button id="doSellBtn" class="btn-sell" type="button" ${(sdShopLocked() || cb1InDebt()) ? \'disabled\' : \'\'}>${cb1InDebt() ? \'欠款中不能卖\' : `${_sdRefund ? \'退货\' : \'回收\'} +${sellVal}`}</button>` : \'\'}\n'
     '        </div>\n'
     '      `;\n'
     '      const evoBtn = document.getElementById(\'doEvolveBtn\');\n'
     '      if (evoBtn) evoBtn.addEventListener(\'click\', () => S2.doEvolve(game.selectedSlot));\n'),

    # 7. 无尽模式 W21+ 每 5 波词条弹窗（ShopNPC + 经典商店按钮）
    ('M5-09a ShopNPC 开下一波接入无尽词条 3 选 1',
     '      } else if (net.mode !== \'client\') {\n        startWave(game.wave + 1);\n      }\n',
     '      } else if (net.mode !== \'client\') {\n        S2.maybePromptMutation(game.wave + 1, () => startWave(game.wave + 1)); // [S2]\n      }\n'),
    ('M5-09b #nextWaveBtn 接入无尽词条 3 选 1',
     '    if (net.mode === \'host\' && Object.keys(net.conns).length > 0) {\n'
     '      if (net.hostReady) return;\n'
     '      net.hostReady = true;\n'
     '      SFX.merge();\n'
     '      checkCoopAllReady();\n'
     '      return;\n'
     '    }\n'
     '    startWave(game.wave + 1);\n',
     '    if (net.mode === \'host\' && Object.keys(net.conns).length > 0) {\n'
     '      if (net.hostReady) return;\n'
     '      net.hostReady = true;\n'
     '      SFX.merge();\n'
     '      checkCoopAllReady();\n'
     '      return;\n'
     '    }\n'
     '    S2.maybePromptMutation(game.wave + 1, () => startWave(game.wave + 1)); // [S2]\n'),

    # 8. 城市榜前端：S2 提交字段 + S2 新赛季 / S1 荣誉榜切换
    ('M5-10a LbApi.getBoards 携带 season 参数',
     "      const r = await lbFetch('/board?playerId=' + encodeURIComponent(pid) + (tab ? '&tab=' + encodeURIComponent(tab) : ''));\n",
     "      const r = await lbFetch('/board?playerId=' + encodeURIComponent(pid) + (tab ? '&tab=' + encodeURIComponent(tab) : '') + S2.seasonQuery()); // [S2]\n"),
    ('M5-10b lbCollectRun 携带可选 sv=2 / endlessWave / mutMult',
     '      return {\n'
     '        runId: (crypto.randomUUID ? crypto.randomUUID() : (Date.now() + \'-\' + Math.random().toString(16).slice(2))),\n'
     '        mode: (isCoopMode() && net.mode === \'host\') ? \'coop_host\' : \'solo\',\n'
     '        wave, kills, durationSec: dur, diff, humanCount: humans,\n'
     '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()\n'
     '      };\n',
     '      return S2.augmentRunPayload({\n'
     '        runId: (crypto.randomUUID ? crypto.randomUUID() : (Date.now() + \'-\' + Math.random().toString(16).slice(2))),\n'
     '        mode: (isCoopMode() && net.mode === \'host\') ? \'coop_host\' : \'solo\',\n'
     '        wave, kills, durationSec: dur, diff, humanCount: humans,\n'
     '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()\n'
     '      }); // [S2]\n'),
    ('M5-10d 城际榜界面插入 S2 新赛季 / S1 荣誉榜切换栏',
     '        card.innerHTML = `${top(\'城际对抗\')}${tabs(view === \'global\' ? \'global\' : \'near\')}\n',
     '        card.innerHTML = `${top(\'城际对抗\')}${S2.seasonToggleHtml()}${tabs(view === \'global\' ? \'global\' : \'near\')}\n'),
    ('M5-10e 排行榜事件代理支持 [data-s2season] 切换',
     '        const t = ev.target.closest(\'[data-act],[data-tab],[data-id],[data-tier]\');\n        if (!t) return;\n',
     '        const t = ev.target.closest(\'[data-act],[data-tab],[data-id],[data-tier],[data-s2season]\');\n        if (!t) return;\n'
     '        if (t.dataset.s2season) { S2.setSeason(Number(t.dataset.s2season)); go(view); return; } // [S2]\n'),
]

for desc, old, new in A:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')

out_bytes = (out / 'index.html').read_bytes()
out_md5 = hashlib.md5(out_bytes).hexdigest()
marks = html.count(MARK)
print(f'[apply_s2] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(A)} 全命中 | [S2] 标记 {marks} 处 | index.html 增量 {len(out_bytes) - len(raw):+d} B')
