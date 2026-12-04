#!/usr/bin/env python3
"""[GFXM4] M4 画质自动档位(D17) + 11 种怪物序列帧(D16) + 分场景地表与 2D 光照(A3) + 打击感二期(A4) + 屏外指示(A5) 补丁。

输入：release_pixi1（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_gfx2），拷贝全部静态资源 + art/monsters/，补丁 index.html。
开关：?gfxm4=0 全关；?q=auto|high|med|low；?eanim=0；?light2=0；?feel2=0；?hud2=0。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [GFXM4] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'gfx2_src' / 'gfx2_core.js'
SRC_MD5 = '9c29021842024e322230d49ccfd4e315'
MONSTERS_DIR = ROOT / 'art' / 'monsters'
BASES = {'4c5eb69a44a9d4e8a98c195e4b5d72c4': 'release_pixi1（M3 PixiJS v8 + 统一视野 + 可读性候选）'}
MARK = '[GFXM4]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_pixi1，md5 4c5eb69a…）')
ap.add_argument('--out', default='release_gfx2', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [GFXM4]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5:
    sys.exit(f'拒绝：gfx2_core.js md5 {src_md5} ≠ {SRC_MD5}')
if not (MONSTERS_DIR / 'manifest.json').is_file():
    sys.exit(f'拒绝：缺少怪物序列帧清单 {MONSTERS_DIR / "manifest.json"}，请先运行 tools/monster_anim/build_monster_sheets.py')

core = SRC.read_text(encoding='utf-8')
PIXI1_END = '  // ===== end [PIXI1] 公共模块 =====\n'

A = [
    # 0. 插入 GFXM4 模块 + 更新版本戳
    ('M4-01 在 PIXI1 之后插入 GFXM4 公共模块',
     PIXI1_END,
     PIXI1_END + '\n' + core),
    ('M4-02a 更新联机版本戳 BV → gx2-20261204',
     "      BV: 'px1-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PIXI1] 新版本戳\n",
     "      BV: 'gx2-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [GFXM4] 新版本戳\n"),
    ('M4-02b 更新 PERF1.VER → gx2-20261204',
     "      VER: 'px1-20261204', // [PIXI1]\n",
     "      VER: 'gx2-20261204', // [GFXM4]\n"),

    # 1. 暂停设置弹窗增加画质自动档位与触觉震动按钮（D17 / A4）
    ('M4-03a 暂停弹窗增加 #pauseQualBtn 与 #pauseVibBtn',
     '        <button id="pauseViewBtn" class="btn-secondary" type="button">视野：统一（推荐）</button><!-- [PIXI1] -->\n',
     '        <button id="pauseViewBtn" class="btn-secondary" type="button">视野：统一（推荐）</button><!-- [PIXI1] -->\n'
     '        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [GFXM4] -->\n'
     '          <button id="pauseQualBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">画质：自动(高)</button>\n'
     '          <button id="pauseVibBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">震动：已开启</button>\n'
     '        </div>\n'),
    ('M4-03b 初始化 M4 暂停设置按钮事件',
     '    try { PIXI1.CAM1.initBtn(); } catch (e) {} // [PIXI1]\n',
     '    try { PIXI1.CAM1.initBtn(); } catch (e) {} // [PIXI1]\n'
     '    try { GFXM4.initUI(); } catch (e) {} // [GFXM4]\n'),

    # 2. 分场景地表细节烘焙进 HITFX.gradeTex（A3，2D 与 WebGL 共享）
    ('M4-04 HITFX.gradeTex 接入 4 场景差异地表细节烘焙',
     '      graded[i] = { base, cv, baked: !!gr };\n      return cv;\n',
     '      try { GFXM4.decorateSceneGround(cv, i); } catch (e) {} // [GFXM4] A3\n'
     '      graded[i] = { base, cv, baked: !!gr };\n      return cv;\n'),

    # 3. startWave 重置自动画质（第 1 波）+ 预载本波怪物序列帧
    ('M4-05 startWave 通知 GFXM4 自动画质复位与本波怪物序列帧预载',
     '    if (waveNum === 1 || !PERF1.active) PERF1.onRunStart(); // [PERF1] B4\n',
     '    if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} } // [PERF1][GFXM4]\n'
     '    try { const _rw = WAVE_ROSTERS[waveNum <= 20 ? waveNum : (11 + ((waveNum - 1) % 10))] || WAVE_ROSTERS[20]; GFXM4.ENEMYANIM.prefetchWave(_rw.pool); } catch (e) {} // [GFXM4]\n'),

    # 4. 打击感二期钩子：damageEnemy / killEnemy / hurtPlayer / update
    ('M4-06a damageEnemy 接入方向性受击位移',
     '    PIXI1.READ1.markHurt(enemy, game.animTime || 0); // [PIXI1]\n',
     '    PIXI1.READ1.markHurt(enemy, game.animTime || 0); // [PIXI1]\n'
     '    GFXM4.FEEL2.onHit(enemy, srcX, srcY); // [GFXM4] A4\n'),
    ('M4-06b killEnemy 接入死亡序列帧、碎裂块与精英/Boss 慢动作',
     '    enemy.dead = true;\n    cb1OnKill(enemy); // [CHARS_B1] 嫌犯 / 炮台击杀掉材料 / 连锁爆炸 / 任务计数\n',
     '    enemy.dead = true;\n    try { GFXM4.FEEL2.onKill(enemy, game.player); } catch (e) {} // [GFXM4] A4\n    cb1OnKill(enemy); // [CHARS_B1] 嫌犯 / 炮台击杀掉材料 / 连锁爆炸 / 任务计数\n'),
    ('M4-06c hurtPlayer 接入触觉震动',
     '    SFX.hurt();\n    addFloatText(p.x, p.y - 28, `-${dmg}`, \'#f87171\', 17);\n',
     '    SFX.hurt();\n    try { GFXM4.FEEL2.onHurt(); } catch (e) {} // [GFXM4] A4\n    addFloatText(p.x, p.y - 28, `-${dmg}`, \'#f87171\', 17);\n'),
    ('M4-06d update(dt) 接入慢动作时间缩放与碎裂/死亡动画更新',
     '    if (state !== \'playing\') return;\n    if (game.hitStop > 0) {\n',
     '    if (state !== \'playing\') return;\n    dt = GFXM4.FEEL2.scaleDt(dt); // [GFXM4] A4\n    GFXM4.FEEL2.update(dt, game.enemies); // [GFXM4] A4\n    if (game.hitStop > 0) {\n'),

    # 5. drawEnemy() 接入方向性受击位移 + ENEMYANIM 怪物序列帧（D16）
    ('M4-07a drawEnemy 接入方向受击位移',
     '    ctx.save();\n    ctx.translate(0, -hop + spY);\n',
     '    ctx.save();\n    const _hk2 = GFXM4.FEEL2.hitOffset(en); if (_hk2) ctx.translate(_hk2.x, _hk2.y); // [GFXM4] A4\n    ctx.translate(0, -hop + spY);\n'),
    ('M4-07b drawEnemy 接入 ENEMYANIM 序列帧（BOSSANIM 之后、drawHandSprite 之前）',
     "    if (!BOSSANIM.drawBody(en, t, handSizeMap[en.kind] || 54, hitTint) && !drawHandSprite('en_' + en.kind, handSizeMap[en.kind] || 54, hitTint)) { // [BOSSANIM]\n",
     "    if (!BOSSANIM.drawBody(en, t, handSizeMap[en.kind] || 54, hitTint) && !GFXM4.ENEMYANIM.draw(ctx, en, t, handSizeMap[en.kind] || 54, hitTint) && !drawHandSprite('en_' + en.kind, handSizeMap[en.kind] || 54, hitTint)) { // [BOSSANIM][GFXM4]\n"),

    # 6. render() 接入死亡动画与碎裂块、半分辨率 2D 光照、低血减动兼容、屏外箭头、Boss 阶段刻度
    ('M4-08a 世界层绘制怪物死亡序列帧与碎裂块',
     '    ctx.globalAlpha = 1;\n\n    try { sdDrawMega(ctx); } catch (e) {} // [SHOP_DEPTH]\n',
     '    ctx.globalAlpha = 1;\n    try { GFXM4.FEEL2.drawShards(ctx); } catch (e) {} // [GFXM4] A4/D16\n\n    try { sdDrawMega(ctx); } catch (e) {} // [SHOP_DEPTH]\n'),
    ('M4-08b 屏幕空间叠加半分辨率 2D 光照层与低血减少动态兼容',
     '    ctx.restore();\n\n    if (state === \'playing\') {\n      const effMax = getEffectiveStats().maxHp;\n      const hpRatio = game.player.hp / Math.max(1, effMax);\n      if (hpRatio < 0.32) {\n        const pulse = 0.22 + Math.abs(Math.sin(t * 6.5)) * 0.22;\n',
     '    ctx.restore();\n'
     '    try { GFXM4.drawLighting(ctx, game, net, viewW, viewH, game.camera, _camZ, (HITFX && HITFX.st ? HITFX.st.scene : 0) || 0); } catch (e) {} // [GFXM4] A3\n\n'
     '    if (state === \'playing\') {\n      const effMax = getEffectiveStats().maxHp;\n      const hpRatio = game.player.hp / Math.max(1, effMax);\n      if (hpRatio < 0.32) {\n        const _rmLow = (function(){ try { return localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\'; } catch(e){ return false; } })(); // [GFXM4] A4\n        const pulse = _rmLow ? 0.26 : (0.22 + Math.abs(Math.sin(t * 6.5)) * 0.22);\n'),
    ('M4-08c 屏幕空间绘制屏外指示箭头与 Boss 出场氛围框',
     '    ShopNPC.drawScreen(ctx);\n',
     '    ShopNPC.drawScreen(ctx);\n'
     '    try { GFXM4.HUD2.drawOffscreen(ctx, game, net, viewW, viewH, _camZ); GFXM4.drawBossEntranceFx(ctx, game, viewW, viewH); } catch (e) {} // [GFXM4] A5\n'),
    ('M4-08d Boss 血条增加 66%/33% 阶段刻度',
     '      ctx.fillStyle = \'#e11d48\';\n'
     '      ctx.beginPath(); ctx.roundRect(bx + 3, by + 3, Math.max(0, (bw - 6) * pct), 14, 7); ctx.fill();\n',
     '      ctx.fillStyle = \'#e11d48\';\n'
     '      ctx.beginPath(); ctx.roundRect(bx + 3, by + 3, Math.max(0, (bw - 6) * pct), 14, 7); ctx.fill();\n'
     '      GFXM4.HUD2.drawBossPhaseTicks(ctx, bx, by, bw); // [GFXM4] A5\n'),

    # 7. updateHUD 倒计时最后 5 秒脉冲 + loop 喂帧耗时给自动画质
    ('M4-09a updateHUD 接入最后 5 秒脉冲',
     '      PERF2.updateHudFast(hpPct, `${Math.ceil(p.hp)} / ${effH.maxHp}${cb1ShieldTag(0)}`, xpPct, `LV.${game.level}`, `第 ${game.wave} 波`, String(sec), sec <= 5, String(game.materials), game.bag);\n',
     '      PERF2.updateHudFast(hpPct, `${Math.ceil(p.hp)} / ${effH.maxHp}${cb1ShieldTag(0)}`, xpPct, `LV.${game.level}`, `第 ${game.wave} 波`, String(sec), sec <= 5, String(game.materials), game.bag);\n'
     '      GFXM4.HUD2.tickCountdown(sec); // [GFXM4] A5\n'),
    ('M4-09b loop() 喂帧耗时给 GFXM4.Q2 自动画质档位',
     '    try { PIXI1.onFrameMs(raw * 1000, state); } catch (e) {} // [PIXI1] 性能熔断监测\n',
     '    try { PIXI1.onFrameMs(raw * 1000, state); } catch (e) {} // [PIXI1] 性能熔断监测\n'
     '    try { GFXM4.Q2.onFrameMs(raw * 1000, state); } catch (e) {} // [GFXM4] D17 自动画质\n'),
]

for desc, old, new in A:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:120]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
shutil.copytree(MONSTERS_DIR, out / 'art' / 'monsters', dirs_exist_ok=True)

out_bytes = (out / 'index.html').read_bytes()
out_md5 = hashlib.md5(out_bytes).hexdigest()
marks = html.count(MARK)
print(f'[apply_gfx2] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(A)} 全命中 | [GFXM4] 标记 {marks} 处 | index.html 增量 {len(out_bytes) - len(raw):+d} B')
