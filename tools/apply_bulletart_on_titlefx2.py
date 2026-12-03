#!/usr/bin/env python3
"""[BULLETART on TITLEFX2] 把美术的子弹 / 弹壳最终切图（art_bullets_shells/final，25 精灵 × @1x/@2x）接进 release_animfw4e_titlefx2（可重放）。
用法:
  python3 tools/apply_bulletart_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_bulletart
基线: index.html md5 只认 3f05d9cca10267349236b0c2c571cc22（release_animfw4e_titlefx2），其它一律拒绝；基线里已有 [BULLETART] 也拒绝。
素材: 只读 art_bullets_shells/final/*.png（50 张，不含 overview/ingame/compat_oldnames），整组 md5 必须是 ASSET_SET_MD5；
      画布尺寸 / 锚点取 sprites.json，构建时逐张核对 PNG 头里的宽高（@1x = canvas_1x，@2x = 2 倍），不符就退出。
JS 源: tools/bulletart_src/bulletart.js（md5 必须是 SRC_MD5；BULLETART 模块，插在 VFX1 之前，主闭包内）。
锚点 B1–B19 各必须在基线里恰好 1 次，否则报错退出且不写任何文件。
产物 = 基线目录原样复制 + art/bullets/（50 张 PNG）+ 改过的 index.html；不写标记文件。--out 已存在时拒绝；--help 不构建。
只改画面：判定半径 / 伤害 / 速度 / 随机序列不变；不碰 sfx/bgm/vfx_smoke/蛮牛冲撞、window.onload 主循环、REV、ANIMFW、TITLEFX。"""
import sys, hashlib, shutil, pathlib, argparse, json, struct
ROOT = pathlib.Path(__file__).resolve().parent.parent
ART = ROOT / 'art_bullets_shells' / 'final'
SRC = ROOT / 'tools' / 'bulletart_src' / 'bulletart.js'
BASE_MD5 = '3f05d9cca10267349236b0c2c571cc22'
SRC_MD5 = '8d04358f82a0c2cce6b7719440c60568'  # tools/bulletart_src/bulletart.js
ASSET_SET_MD5 = '4813d505c17ccc8cf06fe18fb8c58a8f'  # md5sum $(25×2 张 png 按名排序) | md5sum
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（index.html md5 必须是 3f05d9cc…，即 release_animfw4e_titlefx2）')
ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
a = ap.parse_args()
base = pathlib.Path(a.base) if pathlib.Path(a.base).is_absolute() else ROOT / a.base
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 != BASE_MD5: sys.exit(f'拒绝：基线 md5 {md5} ≠ {BASE_MD5}（只认 release_animfw4e_titlefx2）')
html = raw.decode('utf-8')
if '[BULLETART]' in html or 'BULLETART' in html: sys.exit('拒绝：基线里已有 BULLETART')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')

# ---- 素材核对 ----
spr = json.loads((ART / 'sprites.json').read_text(encoding='utf-8'))
if len(spr) != 25: sys.exit(f'sprites.json 应有 25 个精灵，实际 {len(spr)}')
files = []
for k, v in spr.items():
    files += [v['file'], v['file2x']]
    if v['file'] != k + '.png' or v['file2x'] != k + '@2x.png': sys.exit(f'{k} 文件名不符')
files.sort()
h = hashlib.md5()
for f in files:
    h.update(f"{hashlib.md5((ART / f).read_bytes()).hexdigest()}  {f}\n".encode())
if h.hexdigest() != ASSET_SET_MD5: sys.exit(f'素材整组 md5 {h.hexdigest()} ≠ {ASSET_SET_MD5}，美术改过图就请换新脚本')
def png_wh(p):
    b = p.read_bytes()[:24]
    if b[:8] != b'\x89PNG\r\n\x1a\n': sys.exit(f'{p.name} 不是 PNG')
    return struct.unpack('>II', b[16:24])
dims = {}
for k, v in sorted(spr.items()):
    w, hh = v['canvas_1x']; ax, ay = v['anchor_px_1x']
    if png_wh(ART / v['file']) != (w, hh): sys.exit(f'{k} @1x 尺寸不符')
    if png_wh(ART / v['file2x']) != (2 * w, 2 * hh): sys.exit(f'{k} @2x 不是 2 倍')
    if list(v['canvas_2x']) != [2 * w, 2 * hh]: sys.exit(f'{k} canvas_2x 不符')
    if k != 'bullet_laser_t1' and k != 'bullet_laser_t2' and k != 'bullet_laser_t3':
        if (ax, ay) != (w / 2, hh / 2): sys.exit(f'{k} 锚点不是画布中心')
    else:
        if (w, hh, ax, ay) != (48, 20, 29, 10): sys.exit(f'{k} 激光画布/锚点不是 48×20 @ (29,10)')
    dims[k] = [w, hh, int(ax) if ax == int(ax) else ax, int(ay) if ay == int(ay) else ay]
dims_js = json.dumps(dims, separators=(',', ':'), ensure_ascii=False)
if hashlib.md5(SRC.read_bytes()).hexdigest() != SRC_MD5: sys.exit('bulletart.js md5 不符，改过源码请换新脚本')
mod = SRC.read_text(encoding='utf-8')
if mod.count('/*__BA_DIMS__*/null') != 1: sys.exit('bulletart.js 缺 DIMS 占位')
mod = mod.replace('/*__BA_DIMS__*/null', dims_js)

T = "  // [BULLETART]"
A = [
  ('B1 VFX1 之前插入 BULLETART 模块（主闭包内，ctx 已定义）',
   "  const VFX1 = (function () {\n",
   mod + "  const VFX1 = (function () {\n"),
  ('B2 SHELL_DIM 三款改 [16,10]（新图画布 20×14 = dim+4）；旧 SPR 回退保留原尺寸',
   "    const SHELL_DIM = { smg: [7, 3], pistol: [8.5, 3.4], shotgun: [10, 4.6] };\n",
   "    const SHELL_DIM = { smg: [16, 10], pistol: [16, 10], shotgun: [16, 10] }; // [BULLETART] 新切图 shell_*：画布 20×14 = dim + 4\n"
   "    const SHELL_DIM_SPR = { smg: [7, 3], pistol: [8.5, 3.4], shotgun: [10, 4.6] }; // [BULLETART] 图没好时回退旧预渲染 SPR，用原尺寸\n"),
  ('B3 _drawShell：SPR.* → shell_*（没好回退 SPR）',
   "        const spr = SPR[s.kind]; if (!spr) return;\n",
   "        const _baS = BULLETART.img('shell_' + s.kind); const spr = _baS || SPR[s.kind]; if (!spr) return; // [BULLETART]\n"),
  ('B4 _drawShell：尺寸按图选',
   "        const dim = SHELL_DIM[s.kind];\n",
   "        const dim = _baS ? SHELL_DIM[s.kind] : SHELL_DIM_SPR[s.kind]; // [BULLETART]\n"),
  ('B5 fireWeapon：玩家子弹带武器 id',
   "          isLaser: def.id === 'laser',\n",
   "          isLaser: def.id === 'laser', wid: def.id, // [BULLETART] 选图用\n"),
  ('B6 吐酸怪弹 ek=spitter',
   "            radius: 6,\n            life: 2.6\n          });\n",
   "            radius: 6,\n            life: 2.6, ek: 'spitter' // [BULLETART]\n          });\n"),
  ('B7 狙击怪弹 ek=sniper',
   "dmg: en.dmg, radius: 6, life: 2.2 });",
   "dmg: en.dmg, radius: 6, life: 2.2, ek: 'sniper' }); // [BULLETART]"),
  ('B8 炼狱怪 3 连扇形 ek=inferno',
   "dmg: en.dmg, radius: 7.5, life: 2.4 });",
   "dmg: en.dmg, radius: 7.5, life: 2.4, ek: 'inferno' }); // [BULLETART]"),
  ('B9 终极母皇 12 向环 ek=boss_final',
   "dmg: en.dmg, radius: 7.5, life: 3.1 });",
   "dmg: en.dmg, radius: 7.5, life: 3.1, ek: 'boss_final' }); // [BULLETART]"),
  ('B10 Boss / boss_mid（含母皇）扇形 ek=boss',
   "              radius: 7,\n              life: 2.8\n",
   "              radius: 7,\n              life: 2.8, ek: 'boss' // [BULLETART]\n"),
  ('B11 激光：切图（锚点 29,10 = 左移 5px），没好回退原画线',
   "      if (b.isLaser) {\n        ctx.strokeStyle = '#141118'; ctx.lineWidth = 10; ctx.lineCap = 'round';\n",
   "      if (b.isLaser && BULLETART.draw(ctx, BULLETART.pKey('laser', b.tier, t))) { // [BULLETART] 激光按等级 t1/t2/t3\n"
   "      } else if (b.isLaser) {\n        ctx.strokeStyle = '#141118'; ctx.lineWidth = 10; ctx.lineCap = 'round';\n"),
  ('B12 其它玩家子弹 / 炮台弹：切图（T2/T3 拖尾保留在上面），没好回退 drawHandSprite → 椭圆',
   "        if (!drawHandSprite(bKey, Math.max(bw, 10))) {\n",
   "        if (!BULLETART.draw(ctx, BULLETART.pKey(BULLETART.hostWid(b), b.tier, t)) && !drawHandSprite(bKey, Math.max(bw, 10))) { // [BULLETART]\n"),
  ('B13 敌弹：按 ek 选图，狙击矛按飞行方向转',
   "    for (const eb of game.enemyBullets) {\n      ctx.save();\n      ctx.translate(eb.x, eb.y);\n",
   "    for (const eb of game.enemyBullets) {\n      ctx.save();\n      ctx.translate(eb.x, eb.y);\n"
   "      if (BULLETART.drawEnemy(ctx, eb)) { ctx.restore(); continue; } // [BULLETART]\n"),
  ('B14 VFX 关闭时的旧抛壳兜底用 shell_pistol',
   "      if (!drawHandSprite('bullet_shell', 12)) {\n",
   "      if (!BULLETART.draw(ctx, 'shell_pistol') && !drawHandSprite('bullet_shell', 12)) { // [BULLETART]\n"),
  ('B15 客机玩家子弹：同一套图（老房主按颜色/半径回退）',
   "      for (const b of (sn.b || [])) {\n        const bt = b[4] || 1;\n",
   "      BULLETART.prep(sn); // [BULLETART] 老房主没朝向时按上一帧估\n      for (const b of (sn.b || [])) {\n        const bt = b[4] || 1;\n"),
  ('B16 客机玩家子弹：画图，没好回退原圆点',
   "        ctx.fillStyle = bt >= 3 ? '#fde047' : b[2];\n        ctx.beginPath(); ctx.arc(0, 0, b[3], 0, Math.PI * 2); ctx.fill();\n",
   "        if (!BULLETART.drawClientB(ctx, b, t)) { // [BULLETART]\n"
   "        ctx.fillStyle = bt >= 3 ? '#fde047' : b[2];\n        ctx.beginPath(); ctx.arc(0, 0, b[3], 0, Math.PI * 2); ctx.fill();\n        }\n"),
  ('B17 客机敌弹：同一套图（老房主按半径回退）',
   "      for (const eb of (sn.eb || [])) {\n        ctx.fillStyle = '#f43f5e';",
   "      for (const eb of (sn.eb || [])) {\n        if (BULLETART.drawClientE(ctx, eb)) continue; // [BULLETART]\n        ctx.fillStyle = '#f43f5e';"),
  ('B18 快照 sn.b 末尾加 [5] 武器 id、[6] 朝向',
   "      b: game.bullets.slice(0, 48).map(b => [Math.round(b.x), Math.round(b.y), b.color, b.radius, b.tier || 1]),\n",
   "      b: game.bullets.slice(0, 48).map(BULLETART.netB), // [BULLETART] [x,y,color,r,tier, wid, ang]：前 5 项不变，旧客机忽略后两项\n"),
  ('B19 快照 sn.eb 末尾加 [3] 种类（狙击矛 [4] 朝向）',
   "      eb: game.enemyBullets.slice(0, 36).map(b => [Math.round(b.x), Math.round(b.y), b.radius]),\n",
   "      eb: game.enemyBullets.slice(0, 36).map(BULLETART.netEb), // [BULLETART] [x,y,r, ek(, ang)]：前 3 项不变\n"),
]
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
for name, old, new in A: html = html.replace(old, new, 1)
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
dst = out / 'art' / 'bullets'; dst.mkdir(parents=True)
for f in files: shutil.copy2(ART / f, dst / f)
print('素材', len(files), '张 →', dst, '共', sum((dst / f).stat().st_size for f in files), '字节')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
