#!/usr/bin/env python3
"""[PERF1] M2 perf1：帧率面板 + 动态 DPR + 静态贴花层缓存 + 视口裁剪 + 匿名帧率上报，叠在 release_bugfix1 上。

输入：release_bugfix1（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_perf1），index.html 打补丁，其余文件原样复制。
源码：tools/perf1_src/perf1_core.js（md5 必须是 SRC_MD5），插在主脚本开头（Audio Engine 之前）。
开关：?perf1=0 全关；?perfhud=1 帧率面板；?autodpr=0 关动态 DPR；?dpr=1.5 锁定 DPR；
      ?decalcache=0 关贴花缓存；?cull=0 关视口裁剪；?perfbeacon=0 关 /__perf 上报。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [PERF1] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'perf1_src' / 'perf1_core.js'
SRC_MD5 = 'c8eac40dd0aa84ebdb16fe1aaee52e6a'
BASES = {'6faa2bd2bcd12c646c6485d6816299a2': 'release_bugfix1（M1 候选）'}
MARK = '[PERF1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_bugfix1，md5 6faa2bd2…）')
ap.add_argument('--out', default='release_perf1', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes(); md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES: sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html: sys.exit('拒绝：基线里已有 [PERF1]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5: sys.exit(f'拒绝：perf1_core.js md5 {src_md5} ≠ {SRC_MD5}（改过源码请同步更新 SRC_MD5）')
core = SRC.read_text(encoding='utf-8')

AUDIO = '  // ===== Audio Engine（sfx_upgrade v3'
DECALS_LOOP = (
    '    for (const [dKey, dx, dy, dsz, dAlpha] of mapDecals) {\n'
    '      ctx.save();\n'
    '      ctx.translate(dx, dy);\n'
    '      ctx.globalAlpha = dAlpha;\n'
    "      if (dKey !== 'prop_crater' && dKey !== 'prop_scrap') {\n"
    "        ctx.fillStyle = 'rgba(0,0,0,0.28)';\n"
    '        ctx.beginPath(); ctx.ellipse(0, dsz * 0.32, dsz * 0.42, dsz * 0.15, 0, 0, Math.PI * 2); ctx.fill();\n'
    '      }\n'
    '      drawHandSprite(dKey, dsz);\n'
    '      ctx.restore();\n'
    '    }\n'
)

A = [
    # ---------- 公共模块与版本戳 ----------
    ('P0 主脚本开头插入 PERF1 模块', AUDIO, core + AUDIO),
    ('P1 更新联机版本戳 BV → pf1-20261203',
     "      BV: 'bf1-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500,\n",
     "      BV: 'pf1-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PERF1] 新版本戳\n"),

    # ---------- B2 动态 DPR ----------
    ('P2 resizeCanvas 接入 PERF1.getDpr + 轻量 applyDpr 回调',
     '  function resizeCanvas() {\n'
     '    dpr = Math.min(window.devicePixelRatio || 1, 2);\n'
     '    viewW = window.innerWidth;\n'
     '    viewH = window.innerHeight;\n'
     '    canvas.width = Math.floor(viewW * dpr);\n'
     '    canvas.height = Math.floor(viewH * dpr);\n'
     '    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);\n'
     '    render();\n'
     '    try { layoutTopBanners(); } catch (e) {}\n'
     '  }\n',
     '  function resizeCanvas() {\n'
     '    dpr = PERF1.getDpr(); // [PERF1] B2 动态 / 锁定 DPR\n'
     '    viewW = window.innerWidth;\n'
     '    viewH = window.innerHeight;\n'
     '    canvas.width = Math.floor(viewW * dpr);\n'
     '    canvas.height = Math.floor(viewH * dpr);\n'
     '    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);\n'
     '    render();\n'
     '    try { layoutTopBanners(); } catch (e) {}\n'
     '  }\n'
     '  PERF1.bindDpr((nd) => { dpr = nd; canvas.width = Math.floor(viewW * dpr); canvas.height = Math.floor(viewH * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); }); // [PERF1] 切换 DPR 只重设画布，不重建贴图\n'),

    # ---------- B1/B2/B4 loop() 帧采样 ----------
    ('P3 loop() 每帧上报真实帧间隔给 PERF1',
     '    render();\n    if (window.__PERF && window.__PERF.frames) {\n',
     '    render();\n'
     '    try { PERF1.frame(raw * 1000, now, state, game, net); } catch (e) {} // [PERF1] B1/B2/B4\n'
     '    if (window.__PERF && window.__PERF.frames) {\n'),

    # ---------- B3 贴花层直接烘焙进地表纹理 + 视口子矩形绘制 ----------
    ('P4 render() 计算本帧视口包围盒',
     '    ctx.translate(viewW / 2 - game.camera.x + shakeX, viewH / 2 - game.camera.y + shakeY);\n',
     '    ctx.translate(viewW / 2 - game.camera.x + shakeX, viewH / 2 - game.camera.y + shakeY);\n'
     '    PERF1.beginFrame(game.camera.x, game.camera.y, viewW, viewH); // [PERF1] 视口包围盒\n'),
    ('P5a HITFX.arena 接入贴花烘焙与视口裁剪',
     '        if (k < 1 && scenePrev >= 0) {\n'
     '          c.drawImage(gradeTex(base, scenePrev), -HALF_ARENA, -HALF_ARENA);\n'
     '          c.globalAlpha = k; c.drawImage(gradeTex(base, sceneIdx), -HALF_ARENA, -HALF_ARENA); c.globalAlpha = 1;\n'
     '        } else c.drawImage(gradeTex(base, sceneIdx), -HALF_ARENA, -HALF_ARENA);\n',
     '        if (k < 1 && scenePrev >= 0) { // [PERF1] B3 贴花烘焙进地表 + 视口子矩形\n'
     '          PERF1.drawArenaTex(c, gradeTex(base, scenePrev), base, HALF_ARENA, HAND_DRAWN_IMGS);\n'
     '          c.globalAlpha = k; PERF1.drawArenaTex(c, gradeTex(base, sceneIdx), base, HALF_ARENA, HAND_DRAWN_IMGS); c.globalAlpha = 1;\n'
     '        } else PERF1.drawArenaTex(c, gradeTex(base, sceneIdx), base, HALF_ARENA, HAND_DRAWN_IMGS);\n'),
    ('P5b 非 HITFX 分支地表同样烘焙贴花与视口裁剪',
     '    if (!_hfA) ctx.drawImage(arenaTex, -HALF_ARENA, -HALF_ARENA);\n',
     '    if (!_hfA) PERF1.drawArenaTex(ctx, arenaTex, arenaTex, HALF_ARENA, HAND_DRAWN_IMGS); // [PERF1] B3\n'),
    ('P5c 贴花已烘焙到地表时跳过 12 次逐个绘制',
     DECALS_LOOP,
     '    if (!PERF1.decalsDone) { // [PERF1] B3 贴花已烘焙进地表时零额外绘制\n'
     + DECALS_LOOP +
     '    }\n'),
    ('P6a 裁剪：树',
     '    for (const tr of _sdTrees) {\n      const shx = tr.hitFlash > 0 ? rand(-3, 3) : 0;\n',
     '    for (const tr of _sdTrees) {\n      if (!PERF1.vis(tr.x, tr.y, 70)) continue; // [PERF1]\n      const shx = tr.hitFlash > 0 ? rand(-3, 3) : 0;\n'),
    ('P6b 裁剪：污渍与焦黑土坑',
     '    for (const sp of (game.splats || [])) {\n      ctx.save();\n',
     '    for (const sp of (game.splats || [])) {\n      if (!PERF1.vis(sp.x, sp.y, (sp.r || 16) * 1.6 + 12)) continue; // [PERF1]\n      ctx.save();\n'),
    ('P6c 裁剪：普通刷怪红叉',
     '    for (const s of game.spawns) {\n      if (BOSSANIM.drawSpawn(s, t)) continue; // [BOSSANIM]\n',
     '    for (const s of game.spawns) {\n      if (BOSSANIM.drawSpawn(s, t)) continue; // [BOSSANIM]\n      if (!PERF1.vis(s.x, s.y, 50)) continue; // [PERF1]\n'),
    ('P6d 裁剪：敌人（保留 activeBoss 与冲锋预警线）',
     '    for (const en of game.enemies) {\n      if (en.boss) activeBoss = en;\n      drawEnemy(en, t);\n    }\n',
     '    for (const en of game.enemies) {\n      if (en.boss) activeBoss = en;\n'
     "      if (!en.boss && !(en.kind === 'charger' && en.aiState === 'windup') && !PERF1.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue; // [PERF1]\n"
     '      drawEnemy(en, t);\n    }\n'),
    ('P6e 裁剪：客机敌人',
     '      for (const en of (sn.e || [])) {\n        const ie = net.interpEnemies[en[0]];\n        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];\n',
     '      for (const en of (sn.e || [])) {\n        const ie = net.interpEnemies[en[0]];\n        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];\n'
     '        if (!PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) continue; // [PERF1]\n'),
    ('P6f 裁剪：客机玩家子弹',
     '      for (const b of (sn.b || [])) {\n        const bt = b[4] || 1;\n',
     '      for (const b of (sn.b || [])) {\n        if (!PERF1.vis(b[0], b[1], 48)) continue; // [PERF1]\n        const bt = b[4] || 1;\n'),
    ('P6g 裁剪：客机敌弹',
     '      for (const eb of (sn.eb || [])) {\n        if (BULLETART.drawClientE(ctx, eb)) continue; // [BULLETART]\n',
     '      for (const eb of (sn.eb || [])) {\n        if (!PERF1.vis(eb[0], eb[1], 40)) continue; // [PERF1]\n        if (BULLETART.drawClientE(ctx, eb)) continue; // [BULLETART]\n'),
    ('P6h 裁剪：玩家子弹（非激光）',
     '    for (const b of game.bullets) {\n      const ang = Math.atan2(b.vy, b.vx);\n',
     '    for (const b of game.bullets) {\n      if (!b.isLaser && !PERF1.vis(b.x, b.y, 56)) continue; // [PERF1]\n      const ang = Math.atan2(b.vy, b.vx);\n'),
    ('P6i 裁剪：敌方酸液弹',
     '    for (const eb of game.enemyBullets) {\n      ctx.save();\n',
     '    for (const eb of game.enemyBullets) {\n      if (!PERF1.vis(eb.x, eb.y, 40)) continue; // [PERF1]\n      ctx.save();\n'),
    ('P6j 裁剪：碎块与弹壳',
     '    for (const db of (game.debris || [])) {\n      ctx.save(); ctx.translate(db.x, db.y - db.z);\n',
     '    for (const db of (game.debris || [])) {\n      if (!PERF1.vis(db.x, db.y, 32)) continue; // [PERF1]\n      ctx.save(); ctx.translate(db.x, db.y - db.z);\n'),
    ('P6k 裁剪：弹壳',
     '    for (const sh of (game.shells || [])) {\n      ctx.save();\n',
     '    for (const sh of (game.shells || [])) {\n      if (!PERF1.vis(sh.x, sh.y, 32)) continue; // [PERF1]\n      ctx.save();\n'),
    ('P6l 裁剪：粒子',
     '    for (const pt of game.particles) {\n      ctx.globalAlpha = clamp(pt.life / pt.maxLife, 0, 1) * (pt.isDust ? 0.65 : 1);\n',
     '    for (const pt of game.particles) {\n      if (!PERF1.vis(pt.x, pt.y, 32)) continue; // [PERF1]\n      ctx.globalAlpha = clamp(pt.life / pt.maxLife, 0, 1) * (pt.isDust ? 0.65 : 1);\n'),
    ('P6m 裁剪：伤害飘字',
     '    for (const ft of game.floatTexts) {\n      drawFloatTextItem(ft);\n    }\n',
     '    for (const ft of game.floatTexts) {\n      if (!PERF1.vis(ft.x, ft.y, 64)) continue; // [PERF1]\n      drawFloatTextItem(ft);\n    }\n'),

    # ---------- B4 匿名帧率上报钩子 ----------
    ('P7a startWave：新局初始化上报状态',
     '  function startWave(waveNum) {\n    try { sdCommitUndo(); } catch (e) {} // [SHOP_DEPTH]\n',
     '  function startWave(waveNum) {\n    if (waveNum === 1 || !PERF1.active) PERF1.onRunStart(); // [PERF1] B4\n    try { sdCommitUndo(); } catch (e) {} // [SHOP_DEPTH]\n'),
    ('P7b 客机收到 start：新局初始化上报状态',
     "      if (data.type === 'start') {\n        roomcapResetAfter(); // [ROOMCAP]\n",
     "      if (data.type === 'start') {\n        PERF1.onRunStart(); // [PERF1] B4\n        roomcapResetAfter(); // [ROOMCAP]\n"),
    ('P7c finishWave：第 5/10/15 波上报',
     '  function finishWave() {\n    SFX.waveClear();\n',
     '  function finishWave() {\n    PERF1.onWaveEnd(game.wave); // [PERF1] B4\n    SFX.waveClear();\n'),
    ('P7d 客机 wave_end：第 5/10/15 波上报',
     "    } else if (data.type === 'wave_end') {\n      net.clientReady = false;\n      const prevLv = game.level || 1;\n      game.wave = data.wave || game.wave;\n",
     "    } else if (data.type === 'wave_end') {\n      net.clientReady = false;\n      const prevLv = game.level || 1;\n      game.wave = data.wave || game.wave;\n      PERF1.onWaveEnd(game.wave); // [PERF1] B4\n"),
    ('P7e triggerGameOver：结算上报',
     '  function triggerGameOver(victory) {\n',
     '  function triggerGameOver(victory) {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n'),
    ('P7f quitBtn：中途退局上报',
     "  document.getElementById('quitBtn').addEventListener('click', () => {\n    state = 'title';\n",
     "  document.getElementById('quitBtn').addEventListener('click', () => {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n    state = 'title';\n"),
    ('P7g leaveRoomBtn：退出房间上报',
     "  document.getElementById('leaveRoomBtn').addEventListener('click', () => {\n    if (net.rcAfter || net.rcQueued) roomcapLeaveRoom(); // [ROOMCAP]\n",
     "  document.getElementById('leaveRoomBtn').addEventListener('click', () => {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n    if (net.rcAfter || net.rcQueued) roomcapLeaveRoom(); // [ROOMCAP]\n"),
]

for name, old, new in A:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败 [{name}]：命中 {c} 次（期望 1 次）\n  {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
out_idx = out / 'index.html'
out_idx.write_text(html, encoding='utf-8')
new_md5 = hashlib.md5(out_idx.read_bytes()).hexdigest()
print(f'OK: {base.name} ({md5[:8]}) -> {out.name} ({new_md5})')
print(f'    anchors={len(A)}, markers={html.count(MARK)}, delta={len(html.encode()) - len(raw):+d} B')
