#!/usr/bin/env python3
"""[EARLY_EASE][PACE][SHOP_READ] M7a 手感与节奏补丁（基线：release_v1_1 → release_m7a）：
- G1 [EARLY_EASE] (?noease=1): 商店首刷/连刷降价、前 5 波升级刷新固定 2、前 5 波怪血/伤线性缓和、前 2 波商店保底 2 武 + 2 道具含同标签、第 1 波击杀材料 +20%；
- G6 [PACE] (?nopace=1): 每波时长 min(60, 15+5×波)、第 20 波 90s Boss 战、单人暂停菜单 2× 加速开关（联机不提供，加速局照常计分）；
- G7 [SHOP_READ] (?noshopread=1): 商店卡片悬停/点按浮窗预览属性变化与秒伤对比、套装升级音效与提示、暴击击杀回馈。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'm7a_src' / 'm7a.css'
SRC_JS = ROOT / 'tools' / 'm7a_src' / 'm7a.js'
BASES = {
    '2548ecf0ae49e85ae64c18ac4be2f917': 'release_v1_1',
}
MARK = '[EARLY_EASE]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_v1_1）')
ap.add_argument('--out', default='release_m7a', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [EARLY_EASE]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

css = SRC_CSS.read_text(encoding='utf-8')
js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('M7A-01 head 注入 m7a.css',
     '</head>',
     f'<style id="m7aStyle">\n{css}\n</style>\n</head>'),

    ('M7A-02 注入 M7A 核心模块',
     '  /* ===== end [SHOP2] ===== */\n',
     '  /* ===== end [SHOP2] ===== */\n\n' + js + '\n'),

    ('M7A-03 G1 升级首刷价',
     '    game.levelRerollCost = Math.max(3, Math.round(3 + game.wave * 1.2));\n',
     '    game.levelRerollCost = M7A.levelFirstReroll(game.wave); /* [EARLY_EASE] */\n'),

    ('M7A-04 G1 升级连刷价',
     '    game.levelRerollCost = Math.round(game.levelRerollCost * 1.45 + 1);\n',
     '    game.levelRerollCost = M7A.nextLevelReroll(game.levelRerollCost, game.wave); /* [EARLY_EASE] */\n'),

    ('M7A-05 G1 商店首刷价',
     '    game.shopRerollCost = Math.max(4, Math.round(3 + game.wave * 1.5));\n',
     '    game.shopRerollCost = M7A.shopFirstReroll(game.wave); /* [EARLY_EASE] */\n'),

    ('M7A-06 G1 商店连刷价',
     '    game.shopRerollCost = Math.round(game.shopRerollCost * 1.35 + 2);\n',
     '    game.shopRerollCost = M7A.nextShopReroll(game.shopRerollCost, game.wave); /* [EARLY_EASE] */\n'),

    ('M7A-07 G1 前 2 波商店保底 2 武 + 2 道具含同标签',
     '    sdPity(out);\n    sdClearance(out);\n',
     '    try { M7A.ensureEarlyShelf(out, game.wave || 1); } catch (e) {} /* [EARLY_EASE] */\n    sdPity(out);\n    sdClearance(out);\n'),

    ('M7A-08 G1 前 5 波怪物血量与伤害线性缓和',
     '    const hpScale = (1 + (w - 1) * 0.38 + Math.max(0, w - 5) * 0.22) * dCfg.hpMult * coopHpMult;\n'
     '    const spdScale = 1 + Math.min(0.45, (w - 1) * 0.035);\n'
     '    const dmgScale = Math.round(3 + w * 1.1);\n',
     '    const _m7aE = M7A.earlyEnemyMult(w, dCfg); /* [EARLY_EASE] */\n'
     '    const hpScale = (1 + (w - 1) * 0.38 + Math.max(0, w - 5) * 0.22) * dCfg.hpMult * coopHpMult * _m7aE;\n'
     '    const spdScale = 1 + Math.min(0.45, (w - 1) * 0.035);\n'
     '    const dmgScale = Math.max(1, Math.round((3 + w * 1.1) * _m7aE));\n'),

    ('M7A-09 G1 第 1 波击杀材料 +20%',
     '    const _cb1Mat = cb1KillMatMult(enemy); // [CHARS_B1] 果农击杀材料 ×0.85（概率取整）\n',
     '    const _cb1Mat = M7A.wave1MatBonus(cb1KillMatMult(enemy), game.wave); /* [EARLY_EASE] */\n'),

    ('M7A-10 G6 每波时长与第 20 波 90s',
     '    game.waveMaxTime = Math.min(55, 20 + waveNum * 3);\n',
     '    game.waveMaxTime = M7A.waveDuration(waveNum); /* [PACE] */\n'),

    ('M7A-11 G6 loop() 单人 2× 加速安全切片',
     '    const sl = BF1.slice(raw);\n'
     '    if (sl === null) update(dt);\n'
     '    else { let rem = sl, n = 0; do { const s = Math.min(rem, 0.05); update(s); rem -= s; n++; } while (rem > 1e-4 && n < 4 && state === \'playing\'); BF1.st.slices += n; BF1.st.sliced++; }\n',
     '    const _spd = (state === \'playing\') ? M7A.effectiveSpeed() : 1; /* [PACE] */\n'
     '    const sl = BF1.slice(raw);\n'
     '    if (_spd > 1) { let rem = Math.min(0.4, (sl !== null ? sl : dt) * _spd), n = 0; do { const s = Math.min(rem, 0.05); update(s); rem -= s; n++; } while (rem > 1e-4 && n < 8 && state === \'playing\'); }\n'
     '    else if (sl === null) update(dt);\n'
     '    else { let rem = sl, n = 0; do { const s = Math.min(rem, 0.05); update(s); rem -= s; n++; } while (rem > 1e-4 && n < 4 && state === \'playing\'); BF1.st.slices += n; BF1.st.sliced++; }\n'),

    ('M7A-12 G6 状态切换同步倍速按钮与徽标',
     '    renderCombatWeaponBar();\n',
     '    renderCombatWeaponBar();\n    try { M7A.syncSpeedUI(); } catch (e) {} /* [PACE] */\n'),

    ('M7A-13 G6 暂停与退出时同步倍速 UI',
     '    if (id === \'shopOverlay\') try { SHOP2.fitStats(); } catch (e) {}\n' if 'if (id === \'shopOverlay\')' in html else '  function setOverlay(id) {\n',
     '  function setOverlay(id) {\n    try { M7A.syncSpeedUI(); M7A.hideTip(); } catch (e) {} /* [PACE][SHOP_READ] */\n'),

    ('M7A-14 G7 renderShop 挂载悬停/点按属性与秒伤预览',
     '    try { SHOP2.post(); } catch (e) {} /* [SHOP2] */\n',
     '    try { SHOP2.post(); } catch (e) {} /* [SHOP2] */\n    try { M7A.attachShopPreviews(); } catch (e) {} /* [SHOP_READ] */\n'),

    ('M7A-15 G7 购买时检测套装升级并给音效与提示',
     '    let undo = null, label = \'\', canUndo = false;\n',
     '    const _m7aSyn0 = M7A.snapshotSynergies(); /* [SHOP_READ] */\n    let undo = null, label = \'\', canUndo = false;\n'),

    ('M7A-16 G7 buyOffer 末尾触发套装升级反馈',
     '    ShopNPC.onBuy();\n    renderShop();\n',
     '    ShopNPC.onBuy();\n    try { M7A.checkSynergyUp(_m7aSyn0); } catch (e) {} /* [SHOP_READ] */\n    renderShop();\n'),

    ('M7A-17 G7 暴击击杀专属反馈',
     '      if (isCrit) game.hitStop = Math.max(game.hitStop, 0.022);\n      killEnemy(enemy);\n',
     '      if (isCrit) { game.hitStop = Math.max(game.hitStop, 0.022); try { M7A.onCritKill(enemy, finalDmg); } catch (e) {} } /* [SHOP_READ] */\n      killEnemy(enemy);\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_m7a_ease] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | [EARLY_EASE] {html.count("[EARLY_EASE]")} | [PACE] {html.count("[PACE]")} | [SHOP_READ] {html.count("[SHOP_READ]")}')
