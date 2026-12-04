#!/usr/bin/env python3
"""[TA1] 土豆特工艺术字补丁（基线：release_theme1）：
- 思源黑 Black 现有中文字体 + Lilita One 数字子集（fonts/ta-num.woff2，6.5KB，SIL OFL 1.1）；
- L1–L5 五级艺术字体系、@supports 旧内核降级、定向 TA1.wrap（非全页监听）、画布伤害飘字支持 TANum、与 THEME1 冰蓝渐变联动。
开关：?nota=1 一键关闭。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'ta1_src' / 'ta1.css'
SRC_JS = ROOT / 'tools' / 'ta1_src' / 'ta1.js'
FONT_SRC = ROOT / 'art_src' / 'ta1' / 'ta-num.woff2'
OFL_SRC = ROOT / 'art_src' / 'ta1' / 'OFL-LilitaOne.txt'
BASES = {
    '4b0d76eb8a78c644e89ef2db71c742eb': 'release_theme1（ICON1 + PN1 + THEME1）',
}
MARK = '[TA1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_theme1）')
ap.add_argument('--out', default='release_ta1', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

if not FONT_SRC.is_file() or not OFL_SRC.is_file():
    sys.exit(f'拒绝：缺少字体资产 {FONT_SRC} 或 {OFL_SRC}')

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [TA1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

ta_css = SRC_CSS.read_text(encoding='utf-8')
ta_js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('TA1-01 head 注入 ta1.css',
     '</head>',
     f'<style id="ta1Style">\n{ta_css}\n</style>\n</head>'),

    ('TA1-02 注入 TA1 核心模块',
     '  /* ===== end [THEME1] ===== */\n',
     '  /* ===== end [THEME1] ===== */\n\n' + ta_js + '\n'),

    ('TA1-03 renderShop 标题写入后定向调用 TA1.refreshTitles()',
     "    document.getElementById('shopMatText').textContent = game.materials;\n",
     "    document.getElementById('shopMatText').textContent = game.materials;\n    try { TA1.refreshTitles(); } catch (e) {} /* [TA1] */\n"),

    ('TA1-04 setOverlay 弹窗打开时定向调用 TA1.refreshTitles()',
     "    if (id === 'shopOverlay' || id === 'levelUpOverlay' || id === 'crateOverlay') {",
     "    try { if (id) TA1.refreshTitles(); } catch (e) {} /* [TA1] */\n    if (id === 'shopOverlay' || id === 'levelUpOverlay' || id === 'crateOverlay') {"),

    ('TA1-05 PN1 完整公告渲染后定向调用 TA1.refreshTitles()',
     "        const okb = ov.querySelector('#pnOkBtn');\n        if (okb) okb.focus({ preventScroll: true });",
     "        try { if (typeof TA1 !== 'undefined') TA1.refreshTitles(); } catch (e) {} /* [TA1] */\n        const okb = ov.querySelector('#pnOkBtn');\n        if (okb) okb.focus({ preventScroll: true });"),

    ('TA1-06 画布伤害飘字支持 TANum 数字字体',
     '    ctx.font = `900 ${sz}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`;\n',
     '    ctx.font = (typeof TA1 !== \'undefined\' ? TA1.floatFont(sz, raw) : `900 ${sz}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`); /* [TA1] */\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
fdir = out / 'fonts'
fdir.mkdir(exist_ok=True)
shutil.copy2(FONT_SRC, fdir / 'ta-num.woff2')
shutil.copy2(OFL_SRC, fdir / 'OFL-LilitaOne.txt')
rm = fdir / 'README.md'
if rm.is_file():
    rt = rm.read_text(encoding='utf-8')
    if 'ta-num.woff2' not in rt:
        rt += '\n| ta-num.woff2 | Lilita One（数字与符号子集，6.5KB） | 商店价格、材料数、波次倒计时、画布伤害飘字 | Google Fonts: https://github.com/google/fonts/tree/main/ofl/lilitaone | SIL OFL 1.1，见 OFL-LilitaOne.txt |\n'
        rm.write_text(rt, encoding='utf-8')

out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_ta1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 已拷贝 fonts/ta-num.woff2')
