#!/usr/bin/env python3
"""[MERGE_BA2_LFC] 把子弹美术 bulletart2 叠到大厅改版 lobbyflow C 上 → 合并候选 release_merged_v1。

做法（可重放、不手改）：
  1. 用 difflib 计算 参考旧版 titlefx2(3f05d9cc) → 参考新版 bulletart2(7e865721) 的逐块差异（每块带 3 行上下文）；
  2. 每块的「旧文本」必须在基线 lobbyflow C 里恰好命中 1 次，然后替换成「新文本」（等同补丁锚点规则）；
  3. 复制基线目录 → 新目录，写 index.html；再从 art_bullets_shells/final 复制 50 张子弹 / 弹壳图到 art/bullets/（整组 md5 必须是 4813d505…）。
规则：三个输入的 md5 都要在白名单；任一块命中次数 ≠ 1 就退出且不写文件；--out 已存在拒绝；--help 不构建。
"""
import argparse, difflib, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ART = ROOT / 'art_bullets_shells' / 'final'
ASSET_SET_MD5 = '4813d505c17ccc8cf06fe18fb8c58a8f'
BASES = {'76f8a4c6ba68ab1ecc42e65f651d4f44': 'lobbyflow_c'}
REF_OLD = '3f05d9cca10267349236b0c2c571cc22'   # release_animfw4e_titlefx2
REF_NEW = '7e8657218d4308673f1f6a28002d55f0'   # release_bulletart2
CTX = 3

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', default='release_lobbyflow_c', help='基线（lobbyflow C，76f8a4c6…）')
ap.add_argument('--ref-old', default='release_animfw4e_titlefx2', help='参考旧版（titlefx2，3f05d9cc…）')
ap.add_argument('--ref-new', default='release_bulletart2', help='参考新版（bulletart2，7e865721…）')
ap.add_argument('--out', default='release_merged_v1', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, ro, rn, out = P(a.base), P(a.ref_old), P(a.ref_new), P(a.out)


def load(d, want, name):
    raw = (d / 'index.html').read_bytes(); m = hashlib.md5(raw).hexdigest()
    if (isinstance(want, dict) and m not in want) or (isinstance(want, str) and m != want):
        sys.exit(f'拒绝：{name} md5 {m} 不符（期望 {want if isinstance(want, str) else list(want)}）')
    return raw.decode('utf-8')


b_html, o_html, n_html = load(base, BASES, '基线'), load(ro, REF_OLD, '参考旧版'), load(rn, REF_NEW, '参考新版')
if 'BULLETART' in b_html: sys.exit('拒绝：基线里已有 BULLETART')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')

# ---- 素材整组核对（与 apply_bulletart_on_titlefx2.py 同一算法）----
spr = json.loads((ART / 'sprites.json').read_text(encoding='utf-8'))
files = sorted(f for v in spr.values() for f in (v['file'], v['file2x']))
h = hashlib.md5()
for f in files: h.update(f"{hashlib.md5((ART / f).read_bytes()).hexdigest()}  {f}\n".encode())
if h.hexdigest() != ASSET_SET_MD5: sys.exit(f'素材整组 md5 {h.hexdigest()} ≠ {ASSET_SET_MD5}')
for f in files:   # 参考新版里的图必须与素材源逐个一致
    if hashlib.md5((rn / 'art' / 'bullets' / f).read_bytes()).hexdigest() != hashlib.md5((ART / f).read_bytes()).hexdigest():
        sys.exit(f'参考新版 art/bullets/{f} 与素材源不一致')

# ---- 逐块差异 → 精确替换 ----
ol, nl = o_html.splitlines(keepends=True), n_html.splitlines(keepends=True)
sm = difflib.SequenceMatcher(None, ol, nl, autojunk=False)
hunks = []
for grp in sm.get_grouped_opcodes(CTX):
    i1, i2, j1, j2 = grp[0][1], grp[-1][2], grp[0][3], grp[-1][4]
    hunks.append((i1 + 1, ''.join(ol[i1:i2]), ''.join(nl[j1:j2])))
print(f'参考差异：{len(hunks)} 块')
html = b_html
for no, old, new in hunks:
    n = html.count(old)
    print(f'  块 @旧版第 {no} 行：命中 {n} 次')
    if n != 1: sys.exit('有块命中次数 ≠ 1，退出（未写任何文件）；需要人工解决冲突后换新脚本')
for no, old, new in hunks: html = html.replace(old, new, 1)
for mk in ('BULLETART', '[LOBBYFLOW]', '[LOBBYFLOW-B]', '[LOBBYFLOW-C]'):
    if mk not in html: sys.exit(f'合并结果缺少标记 {mk}')

shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
dst = out / 'art' / 'bullets'; dst.mkdir(parents=True)
for f in files: shutil.copy2(ART / f, dst / f)
print('素材', len(files), '张 →', dst)
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
