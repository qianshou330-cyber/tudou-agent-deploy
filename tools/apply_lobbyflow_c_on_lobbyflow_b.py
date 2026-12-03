#!/usr/bin/env python3
"""[LOBBYFLOW-C] 大厅改版 C 步：记住上次选角 / 难度 + 结算文案「回到大厅」。

输入：release_lobbyflow_b（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_lobbyflow_c），index.html 打补丁，其余文件原样复制。
源码：tools/lobbyflow_c_src/lobbyflow_c.js（md5 必须是 SRC_MD5）。
规则：每个锚点恰好命中 1 次；输入已含 [LOBBYFLOW-C] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'lobbyflow_c_src' / 'lobbyflow_c.js'
SRC_MD5 = '278c6c8f8de04ffadcb72db40c3798a8'
BASES = {'cd58c35cb56bdbbfa1991b4c4cd38ef9': 'lobbyflow_b'}
MARK = '[LOBBYFLOW-C]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_lobbyflow_b，md5 cd58c35c…）')
ap.add_argument('--out', default='release_lobbyflow_c', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes(); md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES: sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html: sys.exit('拒绝：基线里已有 [LOBBYFLOW-C]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5: sys.exit(f'拒绝：lobbyflow_c.js md5 {src_md5} ≠ {SRC_MD5}（改过源码请同步更新 SRC_MD5）')
mod = SRC.read_text(encoding='utf-8')

END_B = '  // ===== end [LOBBYFLOW] / [LOBBYFLOW-B] =====\n'
A = [
    ('C1 结算待领取提示：「回到选角界面」→「回到大厅」（PLAN §7.6）',
     '回到选角界面，在「特工任务」里领取', '回到大厅，在「特工任务」里领取'),
    ('C2 LOBBYFLOW-B 模块之后插 LOBBYFLOW-C 模块（lastsel 读写）', END_B, END_B + mod),
]
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
for name, old, new in A: html = html.replace(old, new, 1)
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
