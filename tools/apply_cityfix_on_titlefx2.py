#!/usr/bin/env python3
"""[CITYFIX on TITLEFX2] 修「城市榜 / 城际对抗」面板左上角「返回」点不动（可重放补丁）。
用法:
  python3 tools/apply_cityfix_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_cityfix
基线: index.html md5 只认 3f05d9cca10267349236b0c2c571cc22（release_animfw4e_titlefx2），其它一律拒绝；基线里已有 [CITYFIX] 也拒绝。
根因: lbOpen() 里 card.onclick 的返回按钮只在 consent/confirm/unavail 三个视图关面板，其余视图（含根视图 near / global）一律 go('near') ——
      在「城际对抗」near 上点返回 = 重新拉一次 near，画面纹丝不动（原版 lbsrv 起就如此，非后来覆盖层引入）。
改法: 1 处锚点（card.onclick 的 back 行）：把「根视图」near / global / tier / prov / prog 也并入「关面板 + lbPaintEntry()」。
      people / history / settle / share / pick 仍回 near，其它按钮、接口、样式、ANIMFW、TITLEFX、sfx/bgm/vfx_smoke/蛮牛、onload、REV 一律不动。
锚点 C1 必须在基线里恰好 1 次，否则报错退出且不写任何文件。--out 已存在时拒绝；--help 不构建；不写标记文件。"""
import sys, hashlib, shutil, pathlib, argparse
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_MD5 = '3f05d9cca10267349236b0c2c571cc22'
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
if 'CITYFIX' in html: sys.exit('拒绝：基线里已有 CITYFIX')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
A = [
  ('C1 城市榜返回：根视图 near/global/tier/prov/prog 也关面板（原来只有 consent/confirm/unavail 关，其余 go(near) 原地重载）',
   "        if (t.dataset.act === 'back') { if (view === 'consent' || view === 'confirm' || view === 'unavail') back(); else go('near'); }\n",
   "        if (t.dataset.act === 'back') { if (view === 'consent' || view === 'confirm' || view === 'unavail' || view === 'near' || view === 'global' || view === 'tier' || view === 'prov' || view === 'prog') back(); else go('near'); } // [CITYFIX] 根视图返回=回大厅\n"),
]
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
for name, old, new in A: html = html.replace(old, new, 1)
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
