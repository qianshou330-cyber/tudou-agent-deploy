#!/usr/bin/env python3
"""[CHAR_RULE][DANGER] M8 S3 赛季大包补丁（基线：release_m7b → 终版候选 release_v2_s3）：
- G4 [CHAR_RULE] (?nocharrule=1): 6 老角色标志规则 + P1-5 开局属性平衡 + 6 个新原创规则角色（手绘立绘 icons/char_<id>@2x.webp，零 emoji，含解锁挑战）；
- G5 [DANGER] (?nodanger=1): 危险 0-5 阶梯、逐级解锁、6 星徽章、旧档自动迁移不丢进度、W11-18 商店精英预告、设置辅助滑块（禁用榜单）、S3/S2/S1 榜切换与危险筛选、P1-5 Boss P3 伤害 -10%；
- 版本戳更新为 v2-s3-20261204，同步生成 release_v2_s3/version.json。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'm8_src' / 'm8.css'
SRC_JS = ROOT / 'tools' / 'm8_src' / 'm8.js'
BASES = {
    'f4b8403dd4c82101c2c1c53791226ded': 'release_m7b',
}
MARK = '[CHAR_RULE]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_m7b）')
ap.add_argument('--out', default='release_v2_s3', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [CHAR_RULE]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

css = SRC_CSS.read_text(encoding='utf-8')
js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('M8-01 head 注入 m8.css',
     '</head>',
     f'<style id="m8Style">\n{css}\n</style>\n</head>'),

    ('M8-02 注入 M8 核心模块',
     '  /* ===== end [TAG_SET][ITEM_TRADE] ===== */\n',
     '  /* ===== end [TAG_SET][ITEM_TRADE] ===== */\n\n' + js + '\n'),

    ('M8-03a 更新联机版本戳 BV → v2-s3-20261204',
     "      BV: 'm6-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [M6] 新版本戳\n",
     "      BV: 'v2-s3-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, /* [CHAR_RULE][DANGER] */\n"),

    ('M8-03b 更新 PERF1.VER → v2-s3-20261204',
     "      VER: 'm6-20261204', // [M6]\n",
     "      VER: 'v2-s3-20261204', /* [CHAR_RULE][DANGER] */\n"),

    ('M8-04 DIFFS 与 charClears 加载后注入 M8 数据（危险 0-5 + 6 新角色 + 老角色规则与平衡 + 旧星迁移）',
     '  function saveCharClear(charId, diffIdx) {\n',
     '  M8.injectData(); /* [CHAR_RULE][DANGER] */\n  function saveCharClear(charId, diffIdx) {\n'),

    ('M8-05 HAND_DRAWN_URLS 注册 6 新角色手绘立绘',
     '  M7B.registerIcons(); /* [ITEM_TRADE] */\n  const HAND_DRAWN_IMGS = {};\n',
     '  M7B.registerIcons(); /* [ITEM_TRADE] */\n  M8.registerIcons(); /* [CHAR_RULE] */\n  const HAND_DRAWN_IMGS = {};\n'),

    ('M8-06 cb1Unlocked 接管 6 新角色解锁状态',
     '  function cb1Unlocked(cid) {\n    const ch = CHARACTERS.find(c => c.id === cid);\n',
     '  function cb1Unlocked(cid) {\n    const _m8u = M8.isUnlocked(cid); if (_m8u !== null) return _m8u; /* [CHAR_RULE] */\n    const ch = CHARACTERS.find(c => c.id === cid);\n'),

    ('M8-07 startSolo 未解锁 S3 新角色时展示专属解锁挑战文案',
     '    if (!cb1Unlocked(selectedCharId)) { const _t = cb1TaskDef((CHARACTERS.find(c => c.id === selectedCharId) || {}).unlockTask); const _r = _t && cb1TaskState(_t.id).rw === 1; showToast(_r ? \'奖励待领取：去「特工任务」领取后就能选\' : `未解锁：${_t ? _t.desc : \'\'}`); return; } // [CHARS_B1] [UIPOLISH]\n',
     '    if (!cb1Unlocked(selectedCharId)) { const _ch = CHARACTERS.find(c => c.id === selectedCharId) || {}; if (_ch.s3UnlockDesc) { showToast(`未解锁：${_ch.s3UnlockDesc}`); return; } const _t = cb1TaskDef(_ch.unlockTask); const _r = _t && cb1TaskState(_t.id).rw === 1; showToast(_r ? \'奖励待领取：去「特工任务」领取后就能选\' : `未解锁：${_t ? _t.desc : \'\'}`); return; } /* [CHAR_RULE] */\n'),

    ('M8-08 renderCharacterSelect 兼容 0 武器角色并刷新危险 0-5 按钮',
     '            <div class="char-wpn" style="display:flex;align-items:center;gap:4px;"><img src="${HAND_DRAWN_URLS[\'wpn_\' + ch.weapon] || \'\'}" alt="" style="width:18px;height:18px;object-fit:contain;"><span>${wDef.name}</span></div>\n',
     '            <div class="char-wpn" style="display:flex;align-items:center;gap:4px;">${ch.noWeapons ? \'<span>空手战斗</span>\' : `<img src="${HAND_DRAWN_URLS[\'wpn_\' + ch.weapon] || \'\'}" alt="" style="width:18px;height:18px;object-fit:contain;"><span>${wDef ? wDef.name : \'\'}</span>`}</div>\n'),

    ('M8-09 renderCharacterSelect 末尾渲染危险 0-5 逐级解锁按钮',
     '    cb1RenderPicks(); // [CHARS_B1] 规则 / 开局武器 / 天赋\n',
     '    cb1RenderPicks(); // [CHARS_B1] 规则 / 开局武器 / 天赋\n    try { M8.renderDangerButtons(); } catch (e) {} /* [DANGER] */\n'),

    ('M8-10 createFreshGame 兼容 0 武器角色（铁头/和平）',
     '      weapons: [createWeaponInstance(_cb1ld.w || ch.weapon, 1)],\n',
     '      weapons: (M8.charRuleOn && ch.noWeapons) ? [] : [createWeaponInstance(_cb1ld.w || ch.weapon, 1)], /* [CHAR_RULE] */\n'),

    ('M8-11 getEffectiveStats 接入 M8 角色常驻属性修正',
     '    M7B.applyDynamicStats(eff); /* [TAG_SET][ITEM_TRADE] */\n    return eff;\n',
     '    M7B.applyDynamicStats(eff); /* [TAG_SET][ITEM_TRADE] */\n    M8.applyStaticMods(eff, game.char ? game.char.id : \'balanced\'); /* [CHAR_RULE] */\n    return eff;\n'),

    ('M8-12 getWeaponStats 接入狂战+30%近战/机械-25%武伤/独臂×2伤害',
     '  function getWeaponStats(wInst) {\n    return S2.adjustWeaponStats(wInst, cb1WeaponStats(wInst, getEffectiveStats(), null), null); // [CHARS_B1][S2]\n  }\n',
     '  function getWeaponStats(wInst) {\n    return M8.adjustWeaponStats(S2.adjustWeaponStats(wInst, cb1WeaponStats(wInst, getEffectiveStats(), null), null), wInst); /* [CHAR_RULE] */\n  }\n'),

    ('M8-13 sdFamWeight 接入武器槽上限与神枪手禁近战',
     '    if (ws.length >= 6 && !canMergeWeapon(id, t)) return 0;\n',
     '    if (!M8.canOfferWeapon(id)) return 0; /* [CHAR_RULE] */\n    if (ws.length >= M8.maxWeaponSlots() && !canMergeWeapon(id, t)) return 0;\n'),

    ('M8-14 buyOffer 与商店展示接入动态武器槽上限（独臂1/铁头和平0）',
     '      const canAdd = game.weapons.length < 6;\n',
     '      const canAdd = game.weapons.length < M8.maxWeaponSlots(); /* [CHAR_RULE] */\n'),

    ('M8-15 renderShop 满槽判定接入 M8.maxWeaponSlots()',
     '      const fullAndNoMerge = offer.kind === \'weapon\' && game.weapons.length >= 6 && !canMergeWeapon(offer.id, offer.tier);\n',
     '      const _m8MaxW = M8.maxWeaponSlots();\n      const fullAndNoMerge = offer.kind === \'weapon\' && (_m8MaxW <= 0 || (game.weapons.length >= _m8MaxW && !canMergeWeapon(offer.id, offer.tier))); /* [CHAR_RULE] */\n'),

    ('M8-16 renderShop 接入 W11-18 商店预告条与辅助提示',
     '    try { M7A.attachShopPreviews(); } catch (e) {} /* [SHOP_READ] */\n',
     '    try { M7A.attachShopPreviews(); } catch (e) {} /* [SHOP_READ] */\n    try { M8.renderShopForecast(); M8.syncAssistUI(); } catch (e) {} /* [DANGER] */\n'),

    ('M8-17a 豆苗土豆自动开箱道具属性效果 ×2',
     '        game.items.push(it.id);\n        Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v; });\n',
     '        game.items.push(it.id);\n        const _m8Ma = M8.itemEffectMult(); Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * _m8Ma; }); try { M8.onItemAcquire(); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-17b 豆苗土豆手动开箱道具属性效果 ×2',
     '    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]\n    Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v; });\n',
     '    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]\n    const _m8Mb = M8.itemEffectMult(); Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * _m8Mb; }); try { M8.onItemAcquire(); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-18 sdApplyItemEffects 豆苗土豆商店买道具属性 ×2 + 解锁检测',
     '  function sdApplyItemEffects(it, sign) { Object.entries(it.effects || {}).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * sign; }); }\n',
     '  function sdApplyItemEffects(it, sign) { const _m8M = M8.itemEffectMult(); Object.entries(it.effects || {}).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * sign * _m8M; }); if (sign > 0) try { M8.onItemAcquire(); } catch (e) {} } /* [CHAR_RULE] */\n'),

    ('M8-19 豆苗土豆跳过升级选属性',
     '      game.pendingLevelUps++;\n',
     '      if (!M8.skipLevelPicks()) game.pendingLevelUps++; /* [CHAR_RULE] */\n'),

    ('M8-20 update() 武器自动开火接入站桩移动停火与铁头/和平禁攻',
     '    const wCount = _hostDown ? 0 : game.weapons.length;\n',
     '    const wCount = (_hostDown || !M8.canFireWeapons()) ? 0 : game.weapons.length; /* [CHAR_RULE] */\n'),

    ('M8-21 update() 刷怪上限与速率接入大嗓门 +50% 敌人',
     '    const maxEnemies = Math.min(95, 16 + game.wave * 4 + (pCnt - 1) * 14);\n'
     '    if (game.spawnTimer <= 0 && game.enemies.length + game.spawns.length < maxEnemies) {\n'
     '      const pack = randInt(2, 2 + Math.min(4, Math.floor(game.wave / 2)));\n'
     '      spawnEnemyPack(pack);\n'
     '      const coopSpd = 1 + (pCnt - 1) * 0.35;\n'
     '      game.spawnTimer = Math.max(0.42, (2.3 - game.wave * 0.13) / (((game.diff && game.diff.spawnMult) || 1) * coopSpd));\n',
     '    const maxEnemies = Math.min(135, Math.round((16 + game.wave * 4 + (pCnt - 1) * 14) * M8.maxEnemyMult())); /* [CHAR_RULE] */\n'
     '    if (game.spawnTimer <= 0 && game.enemies.length + game.spawns.length < maxEnemies) {\n'
     '      const pack = randInt(2, 2 + Math.min(4, Math.floor(game.wave / 2)));\n'
     '      spawnEnemyPack(pack);\n'
     '      const coopSpd = 1 + (pCnt - 1) * 0.35;\n'
     '      game.spawnTimer = Math.max(0.32, (2.3 - game.wave * 0.13) / (((game.diff && game.diff.spawnMult) || 1) * coopSpd * M8.spawnRateMult()));\n'),

    ('M8-22 materializeEnemy 接入危险伤害/辅助滑块/D4提速',
     '    const hpScale = (1 + (w - 1) * 0.38 + Math.max(0, w - 5) * 0.22) * dCfg.hpMult * coopHpMult * _m7aE;\n'
     '    const spdScale = 1 + Math.min(0.45, (w - 1) * 0.035);\n'
     '    const dmgScale = Math.max(1, Math.round((3 + w * 1.1) * _m7aE));\n',
     '    const hpScale = (1 + (w - 1) * 0.38 + Math.max(0, w - 5) * 0.22) * dCfg.hpMult * coopHpMult * _m7aE * M8.enemyHpFactor(); /* [DANGER] */\n'
     '    const spdScale = (1 + Math.min(0.45, (w - 1) * 0.035)) * M8.enemySpeedFactor(dCfg);\n'
     '    const dmgScale = Math.max(1, Math.round((3 + w * 1.1) * _m7aE * M8.enemyDmgFactor(dCfg)));\n'),

    ('M8-23 killEnemy 材料与经验接入大嗓门 +60%',
     '    const _cb1Mat = M7A.wave1MatBonus(cb1KillMatMult(enemy), game.wave); /* [EARLY_EASE] */\n',
     '    const _cb1Mat = Math.max(1, Math.round(M7A.wave1MatBonus(cb1KillMatMult(enemy), game.wave) * M8.matXpMult())); /* [EARLY_EASE][CHAR_RULE] */\n'),

    ('M8-24 Boss P3 伤害 -10% (P1-5 平衡) 与爆破手爆炸范围 +40% / 自伤',
     '          splashRadius: def.splashRadius ? def.splashRadius + (wInst.tier - 1) * 14 : 0,\n',
     '          splashRadius: def.splashRadius ? M8.adjustSplashRadius(def.splashRadius + (wInst.tier - 1) * 14) : 0, /* [CHAR_RULE] */\n'),

    ('M8-25 火箭爆炸触发爆破手贴身自伤检测',
     '            spawnExplosion(b.x, b.y, b.splashRadius);\n',
     '            spawnExplosion(b.x, b.y, b.splashRadius);\n            try { M8.onExplosion(b.x, b.y, b.splashRadius, b.dmg); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-26 Boss P3 子弹伤害 -10% (P1-5)',
     '              game.enemyBullets.push({ x: en.x, y: en.y, vx: Math.cos(a) * 235, vy: Math.sin(a) * 235, dmg: en.dmg, radius: 7.5, life: 3.1, ek: \'boss_final\' }); // [BULLETART]\n',
     '              game.enemyBullets.push({ x: en.x, y: en.y, vx: Math.cos(a) * 235, vy: Math.sin(a) * 235, dmg: Math.max(1, Math.round(en.dmg * M8.bossP3DmgMult(en))), radius: 7.5, life: 3.1, ek: \'boss_final\' }); /* [DANGER] */\n'),

    ('M8-27 damageEnemy 接入侦探暴击掉材料与铁头冲刺击杀统计',
     '    try { M7B.onDamageApplied(enemy, finalDmg, isCrit, _m7bKilled, !!window._m7bIsMelee); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n',
     '    try { M7B.onDamageApplied(enemy, finalDmg, isCrit, _m7bKilled, !!window._m7bIsMelee); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n    try { M8.onEnemyDamaged(enemy, isCrit, _m7bKilled); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-28 hurtPlayer 接入铁头土豆受击反震爆炸',
     '    try { M7B.onPlayerHurt(p); } catch (e) {} /* [ITEM_TRADE] */\n',
     '    try { M7B.onPlayerHurt(p); } catch (e) {} /* [ITEM_TRADE] */\n    try { M8.onPlayerHurt(p); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-29 cb1Dash 接入 6 新角色专属冲刺',
     '    try { M7B.onDash(o); } catch (e) {} /* [ITEM_TRADE] */\n',
     '    try { M7B.onDash(o); } catch (e) {} /* [ITEM_TRADE] */\n    if (M8.onDash(o, dx, dy)) { game.rings.push({ x: o.x, y: o.y, r: 12, maxR: 72, color: \'#fbbf24\', life: 0.25, maxLife: 0.25 }); return; } /* [CHAR_RULE] */\n'),

    ('M8-30 update() 接入 M8.hostTick',
     '    try { M7B.hostTick(dt); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n',
     '    try { M7B.hostTick(dt); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n    try { M8.hostTick(dt); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-31 startWave 接入 M8.onWaveStart（双 Boss 与辅助徽标）',
     '    try { M7B.onWaveStart(waveNum); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n',
     '    try { M7B.onWaveStart(waveNum); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n    try { M8.onWaveStart(waveNum); } catch (e) {} /* [CHAR_RULE][DANGER] */\n'),

    ('M8-32 finishWave 接入和平结账与新角色解锁挑战',
     '    try { PN1.onWaveGap(); } catch (e) {} /* [PN1] */\n',
     '    try { PN1.onWaveGap(); } catch (e) {} /* [PN1] */\n    try { M8.onWaveFinish(game.wave); } catch (e) {} /* [CHAR_RULE] */\n'),

    ('M8-33 排行榜提交接入 S3 danger / sv=3 / assistMod 且辅助模式不提交',
     '      return S2.augmentRunPayload({\n'
     '        runId: (crypto.randomUUID ? crypto.randomUUID() : (Date.now() + \'-\' + Math.random().toString(16).slice(2))),\n'
     '        mode: (isCoopMode() && net.mode === \'host\') ? \'coop_host\' : \'solo\',\n'
     '        wave, kills, durationSec: dur, diff, humanCount: humans,\n'
     '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()\n'
     '      }); // [S2]\n',
     '      return M8.augmentRunPayload(S2.augmentRunPayload({\n'
     '        runId: (crypto.randomUUID ? crypto.randomUUID() : (Date.now() + \'-\' + Math.random().toString(16).slice(2))),\n'
     '        mode: (isCoopMode() && net.mode === \'host\') ? \'coop_host\' : \'solo\',\n'
     '        wave, kills, durationSec: dur, diff, humanCount: humans,\n'
     '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()\n'
     '      })); /* [DANGER] */\n'),

    ('M8-34 辅助模式阻止向排行榜提交成绩',
     '      try { const payload = lbCollectRun(!!v); if (payload && payload.wave >= 3) LbApi.submitRun(payload); } catch (e) {}\n',
     '      try { const payload = lbCollectRun(!!v); if (payload && payload.wave >= 3 && M8.shouldSubmitLb()) LbApi.submitRun(payload); } catch (e) {} /* [DANGER] */\n'),

    ('M8-35 排行榜查询携带 S3 赛季与危险等级筛选',
     "      const r = await lbFetch('/board?playerId=' + encodeURIComponent(pid) + (tab ? '&tab=' + encodeURIComponent(tab) : '') + S2.seasonQuery()); // [S2]\n",
     "      const r = await lbFetch('/board?playerId=' + encodeURIComponent(pid) + (tab ? '&tab=' + encodeURIComponent(tab) : '') + (M8.dangerOn ? M8.lbQueryExtra() : S2.seasonQuery())); /* [DANGER] */\n"),

    ('M8-36 排行榜弹窗渲染 S3/S2/S1 切换与危险等级筛选栏',
     '        card.innerHTML = `${top(\'城际对抗\')}${S2.seasonToggleHtml()}${tabs(view === \'global\' ? \'global\' : \'near\')}\n',
     '        card.innerHTML = `${top(\'城际对抗\')}${M8.dangerOn ? M8.lbToggleHtml() : S2.seasonToggleHtml()}${tabs(view === \'global\' ? \'global\' : \'near\')}\n'),

    ('M8-37 排行榜点击响应 S3/S2/S1 与危险等级筛选',
     '        const t = ev.target.closest(\'[data-act],[data-tab],[data-id],[data-tier],[data-s2season]\');\n'
     '        if (!t) return;\n'
     '        if (t.dataset.s2season) { S2.setSeason(Number(t.dataset.s2season)); go(view); return; } // [S2]\n',
     '        const t = ev.target.closest(\'[data-act],[data-tab],[data-id],[data-tier],[data-s2season],[data-m8df]\');\n'
     '        if (!t) return;\n'
     '        if (t.dataset.s2season) { S2.setSeason(Number(t.dataset.s2season)); M8.setSeason(Number(t.dataset.s2season)); go(view); return; } /* [DANGER] */\n'
     '        if (t.dataset.m8df) { M8.setDangerFilter(t.dataset.m8df === \'all\' ? null : Number(t.dataset.m8df)); go(view); return; } /* [DANGER] */\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
# 同步最新 version.json（v2.0.0 + winter 主题）到产物目录
subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', str(out / 'version.json')], check=True)
out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_m8_s3] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | [CHAR_RULE] {html.count("[CHAR_RULE]")} | [DANGER] {html.count("[DANGER]")}')
