#!/usr/bin/env python3
"""[BOSSANIM] Boss / 精英关键动作（出场、蓄力、大招前摇地面危险范围）。只改绘制。

输入：release_gfx2hitfx（a219a18f，线上 20261202-174124；也接受 release_merge1 1513feef、release_vfx2 59b6401c），只接受 BASES 里的 md5。输出：release_bossanim/（默认）。
index.html 插 1 个模块 + 8 处钩子；其它文件原样复制，另加 bossanim/（Godot 烘焙图集 + bossanim.json，来自 bossanim_build/out/pack/bossanim）。
每个锚点必须恰好命中 1 次；输入已含 [BOSSANIM] 报错；--out 不允许指向 release_godotfx* / release_charanim* / release_animfw / release_merge1 / release_vfx2fix；--check-only 只试套。
"""
import argparse, hashlib, pathlib, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
MOD = ROOT / 'tools' / 'bossanim_src' / 'bossanim.js'
PACK = ROOT / 'bossanim_build' / 'out' / 'pack' / 'bossanim'
MARK = '[BOSSANIM]'
BASES = {'a219a18fbe68c44c812ba8f5c1fb52d6': 'gfx2hitfx（线上 20261202-174124）', '1513feef4e00e2f6f916fedeb1f0f7f2': 'merge1（线上 20261202-150355）', '59b6401cbdb366f3ecbb401db958a301': 'vfx2（旧线上）'}
FORBID = ('release_gfx2hitfx', 'release_godotfx', 'release_charanim', 'release_animfw', 'release_merge1', 'release_vfx2fix')
T = "        en._baTx = _tg.x; en._baTy = _tg.y; // [BOSSANIM] 只记录本帧瞄准点给绘制用，不参与逻辑\n"
# (说明, 原文, 新文)
EDITS = [
    ('模块（drawEnemy 定义前）', "  function drawEnemy(en, t) {\n", None),  # None = 插模块
    ('drawEnemy 身体：先试 Godot 帧', "    if (!drawHandSprite('en_' + en.kind, handSizeMap[en.kind] || 54, hitTint)) {\n",
     "    if (!BOSSANIM.drawBody(en, t, handSizeMap[en.kind] || 54, hitTint) && !drawHandSprite('en_' + en.kind, handSizeMap[en.kind] || 54, hitTint)) { // [BOSSANIM]\n"),
    ('render 刷怪预警：Boss/精英换成落点圈 + 下落', "    for (const s of game.spawns) {\n      const pulse = 1 - s.timer / s.maxTimer;\n",
     "    for (const s of game.spawns) {\n      if (BOSSANIM.drawSpawn(s, t)) continue; // [BOSSANIM]\n      const pulse = 1 - s.timer / s.maxTimer;\n"),
    ('render 第 7 层前：地面危险范围', "    // 7. 敌人（从 Sprite Sheet 渲染",
     "    BOSSANIM.drawGround(ctx, t); // [BOSSANIM] 地面危险范围（怪物下面）\n    // 7. 敌人（从 Sprite Sheet 渲染"),
    ('render 第 8 层前：下落中的身体', "    // 8. 玩家土豆与联机队友",
     "    BOSSANIM.drawAir(ctx, t); // [BOSSANIM] 下落中的 Boss/精英（怪物上面）\n    // 8. 玩家土豆与联机队友"),
    ('render 客机敌人循环前：地面危险范围', "      for (const en of (sn.e || [])) {\n        const ie = net.interpEnemies[en[0]];\n",
     "      BOSSANIM.drawGroundC(ctx, t, sn); // [BOSSANIM]\n      for (const en of (sn.e || [])) {\n        const ie = net.interpEnemies[en[0]];\n"),
    ('handleClientSnapshot：推算（VFX1.onClientSnap 前；HITFX 改过 VFX2.clientHits 那行）', "    try { VFX1.onClientSnap(data); } catch (e) {}",
     "    try { BOSSANIM.onClientSnap(data); } catch (e) {} // [BOSSANIM] 从 w / e / eb / p 推算出场和开火\n    try { VFX1.onClientSnap(data); } catch (e) {}"),
    ('AI 熔岩分支：记录瞄准点', "      } else if (en.kind === 'inferno') {\n        en.vx = (dx / dist) * en.speed;\n",
     "      } else if (en.kind === 'inferno') {\n" + T + "        en.vx = (dx / dist) * en.speed;\n"),
    ('AI Boss 分支：记录瞄准点', "      } else if (en.boss) {\n        en.vx = (dx / dist) * en.speed;\n",
     "      } else if (en.boss) {\n" + T + "        en.vx = (dx / dist) * en.speed;\n"),
]
def md5(p): return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()
def die(m): print('[apply_bossanim] 错误：' + m, file=sys.stderr); sys.exit(1)
def main():
    ap = argparse.ArgumentParser(description='[BOSSANIM] release_merge1 → release_bossanim')
    ap.add_argument('--src', default='release_merge1'); ap.add_argument('--out', default='release_bossanim')
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = (ROOT / a.src).resolve(); out = (ROOT / a.out).resolve()
    if any(out.name.startswith(f) for f in FORBID): die('不允许写到 ' + out.name)
    s = (src / 'index.html').read_text(encoding='utf-8')
    if MARK in s: die('输入已含 ' + MARK)
    for desc, old, new in EDITS:
        n = s.count(old); print(f'  {n}  {desc}')
        if n != 1: die(f'锚点「{desc}」命中 {n} 次')
    if a.check_only: return
    h = md5(src / 'index.html')
    if h not in BASES: die(f'输入 md5 {h} 不在 BASES')
    if src == out: die('输出不能等于输入')
    mod = MOD.read_text(encoding='utf-8')
    for desc, old, new in EDITS:
        s = s.replace(old, (mod + old) if new is None else new, 1)
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(s, encoding='utf-8')
    shutil.copytree(PACK, out / 'bossanim')
    print('out', out, 'index md5', md5(out / 'index.html'))
if __name__ == '__main__': main()
