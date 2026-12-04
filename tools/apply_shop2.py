#!/usr/bin/env python3
"""[SHOP2] 商店界面改版补丁（基线：release_ta1 → 产出 v1.1.0 视觉大包 release_v1_1）：
- 单层稀有度边框 + 顶部吊牌 + 粗墨边木牌系按钮 + 购买按钮底部对齐；
- 套装凑齐金底提示 + 描述数值绿/红高亮 + 手机高屏动态常驻「特工属性」面板 + 电脑加宽到 880px；
- 零数值改动、零联机协议改动、保持全部 DOM ID/类名不变。
开关：?shop2=0 一键关闭。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'shop2_src' / 'shop2.css'
SRC_JS = ROOT / 'tools' / 'shop2_src' / 'shop2.js'
BASES = {
    '72715a9dffd8721b4068feecc093f0c7': 'release_ta1',
}
MARK = '[SHOP2]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_ta1）')
ap.add_argument('--out', default='release_v1_1', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [SHOP2]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

sp_css = SRC_CSS.read_text(encoding='utf-8')
sp_js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('SP2-01 head 注入 shop2.css',
     '</head>',
     f'<style id="shop2Style">\n{sp_css}\n</style>\n</head>'),

    ('SP2-02 注入 SHOP2 核心模块',
     '  /* ===== end [TA1] ===== */\n',
     '  /* ===== end [TA1] ===== */\n\n' + sp_js + '\n'),

    ('SP2-03 renderShop 末尾接入 SHOP2.post()',
     '    if (game._doShopEnter) {\n',
     '    try { SHOP2.post(); } catch (e) {} /* [SHOP2] */\n    if (game._doShopEnter) {\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_shop2] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处')
