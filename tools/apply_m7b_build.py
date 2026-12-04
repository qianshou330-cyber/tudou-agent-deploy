#!/usr/bin/env python3
"""[TAG_SET][ITEM_TRADE] M7b 构筑深度补丁（基线：release_m7a → release_m7b）：
- G2 [TAG_SET] (?notagset=1): 8 个武器类别 6 件质变效果 + 商店武器卡套装预览角标 + SD.fam 15%/20%/65% 同武器/同标签/全池权重；
- G3 [ITEM_TRADE] (?noitemtrade=1): 6 件基础道具强收益+代价改版 + 20 件原创取舍/触发道具（全手绘 icons/item_<id>@2x.webp，零 emoji）。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'm7b_src' / 'm7b.css'
SRC_JS = ROOT / 'tools' / 'm7b_src' / 'm7b.js'
BASES = {
    '4c22caba9e6cf2c9700826056e0f01b1': 'release_m7a',
}
MARK = '[TAG_SET]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_m7a）')
ap.add_argument('--out', default='release_m7b', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [TAG_SET]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

css = SRC_CSS.read_text(encoding='utf-8')
js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('M7B-01 head 注入 m7b.css',
     '</head>',
     f'<style id="m7bStyle">\n{css}\n</style>\n</head>'),

    ('M7B-02 注入 M7B 核心模块',
     '  /* ===== end [EARLY_EASE][PACE][SHOP_READ] ===== */\n',
     '  /* ===== end [EARLY_EASE][PACE][SHOP_READ] ===== */\n\n' + js + '\n'),

    ('M7B-03 ITEMS 声明后注入 20 件新道具、6 件改版与 6 件套装描述',
     '  S2.injectItems(); // [S2] 注入 8 个新机制道具\n',
     '  S2.injectItems(); // [S2] 注入 8 个新机制道具\n  M7B.injectData(); /* [TAG_SET][ITEM_TRADE] */\n'),

    ('M7B-03b HAND_DRAWN_URLS 就绪后注册 20 件新道具手绘图标',
     '  const HAND_DRAWN_IMGS = {};\n',
     '  M7B.registerIcons(); /* [ITEM_TRADE] */\n  const HAND_DRAWN_IMGS = {};\n'),

    ('M7B-04 getEffectiveStats 接入原始6件低血增伤与招财猫/汽水/肾上腺素/赌徒骰',
     '    if (game.player) eff.speedPct = (eff.speedPct || 0) + cb1DynSpd(game.player);\n    return eff;\n',
     '    if (game.player) eff.speedPct = (eff.speedPct || 0) + cb1DynSpd(game.player);\n    M7B.applyDynamicStats(eff); /* [TAG_SET][ITEM_TRADE] */\n    return eff;\n'),

    ('M7B-05 sdPickFamily 接入 15%/20%/65% 族权重',
     '  function sdPickFamily(t, shelf, onlyMatching) {\n    const keys = Object.keys(WEAPONS), wts = []; let tot = 0;\n',
     '  function sdPickFamily(t, shelf, onlyMatching) {\n    const _m7bPick = M7B.pickFamilyWeighted(t, shelf, onlyMatching); if (_m7bPick) return _m7bPick; /* [TAG_SET] */\n    const keys = Object.keys(WEAPONS), wts = []; let tot = 0;\n'),

    ('M7B-06 startWave 接入 M7B.onWaveStart（科技无人机/赌徒骰/远古图腾）',
     '    try { S2.onWaveStart(waveNum); } catch (e) {} // [S2]\n',
     '    try { S2.onWaveStart(waveNum); } catch (e) {} // [S2]\n    try { M7B.onWaveStart(waveNum); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n'),

    ('M7B-07 fireWeapon 接入速射6件必暴与蓄电电容连锁闪电',
     '    try { S2.onWeaponFire(wInst, ws, wx, wy); } catch (e) {} // [S2]\n',
     '    try { S2.onWeaponFire(wInst, ws, wx, wy); } catch (e) {} // [S2]\n    const _m7bFire = M7B.onWeaponFire(wInst, ws, wx, wy, target); /* [TAG_SET][ITEM_TRADE] */\n'),

    ('M7B-08 新子弹接入枪械6件+1穿透与速射必暴',
     '        S2.tagNewBullet(game.bullets[game.bullets.length - 1], wInst); // [S2]\n',
     '        S2.tagNewBullet(game.bullets[game.bullets.length - 1], wInst); // [S2]\n        M7B.tagNewBullet(game.bullets[game.bullets.length - 1], _m7bFire && _m7bFire.forceCrit); /* [TAG_SET] */\n'),

    ('M7B-09 近战命中接入速射必暴与利刃6件标记',
     '            HITFX.setSrc(def.id); damageEnemy(en, ws.dmg, ws.crit, ws.critMult, def.knockback || 90, wx, wy); HITFX.clr(); // [HITFX]\n',
     '            window._m7bIsMelee = true; HITFX.setSrc(def.id); damageEnemy(en, ws.dmg, (_m7bFire && _m7bFire.forceCrit) ? 100 : ws.crit, ws.critMult, def.knockback || 90, wx, wy); HITFX.clr(); window._m7bIsMelee = false; /* [TAG_SET] */\n'),

    ('M7B-10 damageEnemy 接入重型眩晕/利刃回血/寒霜减速/精准暴击溅射',
     '    if (enemy.hp <= 0) {\n'
     '      if (isCrit) { game.hitStop = Math.max(game.hitStop, 0.022); try { M7A.onCritKill(enemy, finalDmg); } catch (e) {} } /* [SHOP_READ] */\n'
     '      killEnemy(enemy);\n'
     '      return true;\n'
     '    }\n'
     '    return false;\n',
     '    const _m7bKilled = enemy.hp <= 0;\n'
     '    if (_m7bKilled) {\n'
     '      if (isCrit) { game.hitStop = Math.max(game.hitStop, 0.022); try { M7A.onCritKill(enemy, finalDmg); } catch (e) {} } /* [SHOP_READ] */\n'
     '      killEnemy(enemy);\n'
     '    }\n'
     '    try { M7B.onDamageApplied(enemy, finalDmg, isCrit, _m7bKilled, !!window._m7bIsMelee); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n'
     '    return _m7bKilled;\n'),

    ('M7B-11 cb1Dash 接入冰镇汽水攻速爆发',
     '    try { S2.onDash(o, dx, dy); } catch (e) {} // [S2]\n',
     '    try { S2.onDash(o, dx, dy); } catch (e) {} // [S2]\n    try { M7B.onDash(o); } catch (e) {} /* [ITEM_TRADE] */\n'),

    ('M7B-12 hurtPlayer 接入地雷背包与荆棘披风',
     '    try { S2.onPlayerHurt(p); } catch (e) {} // [S2] 复仇之心\n',
     '    try { S2.onPlayerHurt(p); } catch (e) {} // [S2] 复仇之心\n    try { M7B.onPlayerHurt(p); } catch (e) {} /* [ITEM_TRADE] */\n'),

    ('M7B-13 update() 接入 M7B.hostTick',
     '    try { S2.hostTick(dt); } catch (e) {} // [S2]\n',
     '    try { S2.hostTick(dt); } catch (e) {} // [S2]\n    try { M7B.hostTick(dt); } catch (e) {} /* [TAG_SET][ITEM_TRADE] */\n'),

    ('M7B-14 敌人移动接入重型6件眩晕定身',
     '      const slowMult = (en.s2Freeze || 0) > 0 ? 0 : ((en.slowTimer || 0) > 0 ? 0.48 : 1.0); // [S2]\n',
     '      const slowMult = ((en.s2Freeze || 0) > 0 || (en.m7bStun || 0) > 0) ? 0 : ((en.slowTimer || 0) > 0 ? 0.48 : 1.0); /* [S2][TAG_SET] */\n'),

    ('M7B-15 世界层绘制 M7B 地雷与闪电',
     '    try { S2.drawWorld(ctx, t); } catch (e) {} // [S2]\n',
     '    try { S2.drawWorld(ctx, t); } catch (e) {} // [S2]\n    try { M7B.drawWorld(ctx); } catch (e) {} /* [ITEM_TRADE] */\n'),

    ('M7B-16 商店卡片顶部挂接套装预览角标',
     '<div class="shop-card-top">${offer.clearance ? \'<span class="sd-tag sd-clear">清仓5折</span>\' : \'\'}${offer.diced ? `<span class="sd-tag sd-dice">${sdDiceIcon(15)}开盅</span>` : \'\'}<span class="tier-badge">${badgeName}</span></div>',
     '<div class="shop-card-top">${M7B.shopSynChip(offer)}${offer.clearance ? \'<span class="sd-tag sd-clear">清仓5折</span>\' : \'\'}${offer.diced ? `<span class="sd-tag sd-dice">${sdDiceIcon(15)}开盅</span>` : \'\'}<span class="tier-badge">${badgeName}</span></div>'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_m7b_build] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | [TAG_SET] {html.count("[TAG_SET]")} | [ITEM_TRADE] {html.count("[ITEM_TRADE]")}')
