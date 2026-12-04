#!/usr/bin/env python3
"""[M6] 长线留存补丁：每日挑战+确定性种子(B5.1) + 图鉴与集齐徽章(B5.2) + 30项成就(B5.3) + 联机战术标记(B6)。

输入：release_s2（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_m6），拷贝全部静态资源并补丁 index.html。
开关：?m6=0 一键全关（不改动正常局随机数，不发联机 m6_ping，不显示每日/图鉴入口）。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [M6] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'm6_src' / 'm6_core.js'
SRC_MD5 = '981da355069b3d10b453284985526cc9'
BASES = {'646afb3b7598b7b3dff53fdb067bdd60': 'release_s2（M5 新赛季玩法候选）'}
MARK = '[M6]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_s2）')
ap.add_argument('--out', default='release_m6', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [M6]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5:
    sys.exit(f'拒绝：m6_core.js md5 {src_md5} ≠ {SRC_MD5}')

core = SRC.read_text(encoding='utf-8')
S2_END = '  // ===== end [S2] 公共模块 =====\n'

A = [
    # 0. 插入 M6 公共模块 + 更新版本戳
    ('M6-01 在 S2 之后插入 M6 公共模块',
     S2_END,
     S2_END + '\n' + core),
    ('M6-02a 更新联机版本戳 BV → m6-20261204',
     "      BV: 's2-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [S2] 新版本戳\n",
     "      BV: 'm6-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [M6] 新版本戳\n"),
    ('M6-02b 更新 PERF1.VER → m6-20261204',
     "      VER: 's2-20261204', // [S2]\n",
     "      VER: 'm6-20261204', // [M6]\n"),

    # 1. 特工任务弹窗注入「成就 (X/30)」页签（B5.3）
    ('M6-03 cb1OpenTasks 注入 30 项成就页签',
     '    ov.classList.add(\'on\');\n    uipMigNote(ov); uipBadge();\n',
     '    ov.classList.add(\'on\');\n    try { M6.injectAchTabIntoTasksModal(ov); } catch (e) {} // [M6]\n    uipMigNote(ov); uipBadge();\n'),

    # 2. 战斗、波次、击杀、进化、道具、结算全链路联动图鉴/成就/每日挑战
    ('M6-04a startWave 通知 M6 波次开始',
     '    try { S2.onWaveStart(waveNum); } catch (e) {} // [S2]\n',
     '    try { S2.onWaveStart(waveNum); } catch (e) {} // [S2]\n    try { M6.onWaveStart(waveNum); } catch (e) {} // [M6]\n'),
    ('M6-04b finishWave 通知 M6 波次完成（无伤/通关成就）',
     '  function finishWave() {\n    PERF1.onWaveEnd(game.wave); // [PERF1] B4\n',
     '  function finishWave() {\n    PERF1.onWaveEnd(game.wave); // [PERF1] B4\n    try { M6.onWaveFinish(game.wave); } catch (e) {} // [M6]\n'),
    ('M6-04c materializeEnemy 记录怪物图鉴',
     '    S2.applySpawnAttrs(game.enemies[game.enemies.length - 1]); // [S2]\n',
     '    S2.applySpawnAttrs(game.enemies[game.enemies.length - 1]); // [S2]\n    try { M6.onEnemySpawn(game.enemies[game.enemies.length - 1]); } catch (e) {} // [M6]\n'),
    ('M6-04d killEnemy 记录怪物图鉴与击杀/词缀/Boss成就',
     '    try { S2.onKill(enemy); } catch (e) {} // [S2]\n',
     '    try { S2.onKill(enemy); } catch (e) {} // [S2]\n    try { M6.onEnemyKill(enemy); } catch (e) {} // [M6]\n'),
    ('M6-04e hurtPlayer 标记本波受伤（用于无伤成就）',
     '    try { GFXM4.FEEL2.onHurt(); } catch (e) {} // [GFXM4] A4\n',
     '    try { GFXM4.FEEL2.onHurt(); } catch (e) {} // [GFXM4] A4\n    try { M6.onPlayerHurt(); } catch (e) {} // [M6]\n'),
    ('M6-04f1 拾取宝箱触发成就（主循环）',
     "            addFloatText(p.x, p.y - 28, '+1 战利品宝箱!', '#fbbf24', 16);\n          } else if (d.kind === 'fruit') {\n          const prev = p.hp;\n",
     "            addFloatText(p.x, p.y - 28, '+1 战利品宝箱!', '#fbbf24', 16);\n            try { M6.onCratePickup(); } catch (e) {} // [M6]\n          } else if (d.kind === 'fruit') {\n          const prev = p.hp;\n"),
    ('M6-04f2 拾取宝箱触发成就（联机同步分支）',
     "            addFloatText(p.x, p.y - 28, '+1 战利品宝箱!', '#fbbf24', 16);\n          } else if (d.kind === 'fruit') {\n            p.hp = Math.min(getEffectiveStats().maxHp, p.hp + d.val);\n",
     "            addFloatText(p.x, p.y - 28, '+1 战利品宝箱!', '#fbbf24', 16);\n            try { M6.onCratePickup(); } catch (e) {} // [M6]\n          } else if (d.kind === 'fruit') {\n            p.hp = Math.min(getEffectiveStats().maxHp, p.hp + d.val);\n"),
    ('M6-04g 购买/宝箱拿道具记录图鉴与机制道具成就',
     '      game.items.push(it.id);\n      sdApplyItemEffects(it, 1);\n',
     '      game.items.push(it.id);\n      sdApplyItemEffects(it, 1);\n      try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]\n'),
    ('M6-04h 宝箱装备道具记录图鉴',
     '    const it = game.currentCrateItem.item;\n    game.items.push(it.id);\n',
     '    const it = game.currentCrateItem.item;\n    game.items.push(it.id);\n    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]\n'),
    ('M6-04i S2 武器进化联动图鉴与进化成就',
     '      game.s2EvoCount = (game.s2EvoCount || 0) + 1;\n      st.evolutions++;\n',
     '      game.s2EvoCount = (game.s2EvoCount || 0) + 1;\n      st.evolutions++;\n      try { if (typeof M6 !== \'undefined\') M6.onEvolve(info.evoId, game.s2EvoCount); } catch (e) {} // [M6]\n'),
    ('M6-04j S2 Boss 三阶段联动成就',
     '      en.s2Phase = nextPhase;\n      en.s2Invuln = 1.0;\n',
     '      en.s2Phase = nextPhase;\n      en.s2Invuln = 1.0;\n      try { if (typeof M6 !== \'undefined\') M6.onBossPhase(nextPhase); } catch (e) {} // [M6]\n'),
    ('M6-04k triggerGameOver 结算每日挑战并复位 RNG6',
     '  function triggerGameOver(victory) {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n',
     '  function triggerGameOver(victory) {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n    try { M6.onGameEnd(victory); } catch (e) {} // [M6]\n'),
    ('M6-04l quitBtn 返回大厅关闭每日挑战与 RNG6',
     '  document.getElementById(\'quitBtn\').addEventListener(\'click\', () => {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n',
     '  document.getElementById(\'quitBtn\').addEventListener(\'click\', () => {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n    try { M6.onQuitToTitle(); } catch (e) {} // [M6]\n'),
    ('M6-04m startSolo 确保正常局禁用 RNG6',
     '    resetNet();\n    endlessMode = false;\n    game = createFreshGame(selectedCharId);\n',
     '    try { M6.onQuitToTitle(); } catch (e) {} // [M6] 普通局确保原生随机\n    resetNet();\n    endlessMode = false;\n    game = createFreshGame(selectedCharId);\n'),

    # 3. 联机战术标记（B6）更新、渲染、主/客消息收发
    ('M6-05a update() 每帧推进战术标记计时',
     '    if (state !== \'playing\') return;\n    dt = GFXM4.FEEL2.scaleDt(dt); // [GFXM4] A4\n',
     '    if (state !== \'playing\') return;\n    dt = GFXM4.FEEL2.scaleDt(dt); // [GFXM4] A4\n    M6.tickPings(dt); // [M6]\n'),
    ('M6-05b 世界层绘制联机战术标记与图鉴徽章',
     '    try { S2.drawWorld(ctx, t); } catch (e) {} // [S2]\n',
     '    try { S2.drawWorld(ctx, t); } catch (e) {} // [S2]\n    try { M6.drawWorldPingsAndHat(ctx, game, t); } catch (e) {} // [M6]\n'),
    ('M6-05c 房主接收客机 m6_ping 消息并广播',
     "    if (data.type === 'vdrain') { vdOnPeerMsg(peerId, data); return; } // [VAMP_DRAIN]\n",
     "    if (data.type === 'vdrain') { vdOnPeerMsg(peerId, data); return; } // [VAMP_DRAIN]\n    if (data.type === 'm6_ping') { M6.onNetPing(data, peerId); return; } // [M6]\n"),
    ('M6-05d 客机接收房主广播的 m6_ping 消息',
     "    } else if (data.type === 'crate_alert') {\n",
     "    } else if (data.type === 'm6_ping') {\n      M6.onNetPing(data, null); // [M6]\n    } else if (data.type === 'crate_alert') {\n"),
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
print(f'[apply_m6] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(A)} 全命中 | [M6] 标记 {marks} 处 | index.html 增量 {len(out_bytes) - len(raw):+d} B')
