#!/usr/bin/env python3
"""[CHARANIM→ANIMFW] 把 Godot 烘焙的 9 个角色动画按程序的 release_animfw 格式接进去（不改框架代码、不改 index.html）。
输入：release_animfw/（index.html md5 必须是 BASES 里的），charanim_build/out/animfw/<hero>/（export_animfw.py 生成）。
第 2 版：hat4 变体在 out/animfw/<hero>/hat4/，清单写 variants.hat4（animfw2 读，v1 框架忽略）；release_charanim2 = apply_animfw2 升级它。
输出：release_charanim/（默认，以 release_animfw 为基线，已存在先删）。只做两件事：复制 anim/<hero>/ 素材；anim/index.json 里该角色指向正式素材、去掉 placeholder。
用法：python3 tools/apply_charanim_fw.py [--out DIR] [--check-only]"""
import argparse, hashlib, json, pathlib, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'release_animfw'
ASSETS = ROOT / 'charanim_build' / 'out' / 'animfw'
HEROES = ['balanced', 'brawler', 'ranger', 'engineer', 'demoman', 'vampire', 'detective', 'shopkeeper', 'orchard']  # 9 个角色全部接正式素材（brawler 的 placeholder 条目被替换）
BASES = {'201239f5ab3758b38058e9c4ffe8b013': 'release_animfw（vfx2 59b6401c + lbfix1 + animfw）'}
def md5(p): return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()
ap = argparse.ArgumentParser(); ap.add_argument('--out', default=str(ROOT / 'release_charanim')); ap.add_argument('--check-only', action='store_true')
a = ap.parse_args()
m = md5(SRC / 'index.html')
if m not in BASES: sys.exit(f'[apply_charanim_fw] 基线 index.html md5 {m} 不在允许列表')
man = json.loads((SRC / 'anim' / 'index.json').read_text())
for h in HEROES:
    if not (ASSETS / h / f'{h}.json').exists(): sys.exit(f'缺 {h} 素材，先跑 export_animfw.py')
    man['chars'][h] = {'json': f'{h}/{h}.json', 'source': 'godot charanim_build'}
    if (ASSETS / h / 'hat4' / f'{h}.json').exists(): man['chars'][h]['variants'] = {'hat4': f'{h}/hat4/{h}.json'}   # animfw2 §9；放在角色目录下，避免和 apply_animfw2 的 anim/balanced_hat4 冲突
if a.check_only: print('check ok', m); sys.exit(0)
out = pathlib.Path(a.out)
if out.exists(): shutil.rmtree(out)
shutil.copytree(SRC, out)
for h in HEROES:
    shutil.copytree(ASSETS / h, out / 'anim' / h, ignore=shutil.ignore_patterns('*.webp'))  # 规范用 png；webp 备份留在 charanim_build
(out / 'anim' / 'index.json').write_text(json.dumps(man, ensure_ascii=False, indent=1) + '\n')
print('ok', out, 'index.html md5', md5(out / 'index.html'), 'manifest md5', md5(out / 'anim' / 'index.json'))
