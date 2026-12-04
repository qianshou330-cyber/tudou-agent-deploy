#!/usr/bin/env python3
"""[THEME1] 冬季动态主题 UI 补丁（基线：release_pn1）：
- W1 静态换装（积雪/霜冻/冷色夜空/彩灯串/冬季限定丝带/冬季徽章）+ W2 大厅动态（双层飘雪/点按钮抖雪/初雪/围巾微摆）；
- 修复原型 2 处细节：彩灯不压最高纪录、积雪不盖「含新手教学」角标；
- 通用节日主题框架（?theme=winter|off > 设置开关 > version.json 远程开关 > 北京时间 12/1–2/28）；
- 进战斗后完全停止飘雪循环，战斗 0 开销。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'theme1_src' / 'theme1.css'
SRC_JS = ROOT / 'tools' / 'theme1_src' / 'theme1.js'
TH_ASSETS = ROOT / 'art_src' / 'theme_winter' / 'out'
BASES = {
    'c7df0c03d71ae139ea908b355bf7ba3a': 'release_pn1（ICON1 + PN1）',
}
MARK = '[THEME1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_pn1）')
ap.add_argument('--out', default='release_theme1', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

if not (TH_ASSETS / 'emblem_winter@2x.webp').is_file():
    sys.exit(f'拒绝：缺少冬季徽章 {TH_ASSETS}/emblem_winter@2x.webp，请先运行 python3 tools/icon_cut.py')

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [THEME1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

th_css = SRC_CSS.read_text(encoding='utf-8')
th_js = SRC_JS.read_text(encoding='utf-8')

anchors = [
    ('TH1-01 head 注入 theme1.css',
     '</head>',
     f'<style id="theme1Style">\n{th_css}\n</style>\n</head>'),

    ('TH1-02 设置面板新增「节日装扮」开关',
     '      <button id="paTCloseBtn" class="btn-primary" type="button">完成</button>',
     '      <button id="paThemeBtn" class="btn-secondary" type="button">节日装扮：开</button><!-- [THEME1] -->\n      <button id="paTCloseBtn" class="btn-primary" type="button">完成</button>'),

    ('TH1-03 注入 THEME1 核心引擎',
     '  /* ===== end [PN1] ===== */\n',
     '  /* ===== end [PN1] ===== */\n\n' + th_js + '\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
tw = out / 'theme' / 'winter'
tw.mkdir(parents=True, exist_ok=True)
for fn in ('emblem_winter@1x.webp', 'emblem_winter@2x.webp'):
    shutil.copy2(TH_ASSETS / fn, tw / fn)

out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_theme1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 冬季徽章已拷贝')
