#!/usr/bin/env python3
"""[PN1] 不停机更新公告弹窗补丁（基线：release_icon1）：
- 先调用 build_patchnotes.py 校验 patch_notes/notes.json（字数、黑名单、零 emoji、字形覆盖）；
- 将最近 5 版公告内嵌进 index.html，并生成 <out>/version.json 与 docs/CHANGELOG_PLAYER.md；
- 接入设置面板「更新公告」按钮与红点、波次间隙横幅、结算/大厅更新小卡。
开关：?pn1=0 一键关闭。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_CSS = ROOT / 'tools' / 'pn1_src' / 'pn1.css'
SRC_JS = ROOT / 'tools' / 'pn1_src' / 'pn1.js'
NOTES = ROOT / 'patch_notes' / 'notes.json'
BASES = {
    '57ba50153b3fe48a950393af35b565b8': 'release_icon1（M7_AUDIT + ICON1）',
}
MARK = '[PN1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_icon1）')
ap.add_argument('--out', default='release_pn1', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [PN1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

# 先强制跑 build_patchnotes.py 校验
subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--notes', str(NOTES)], check=True)
data = json.loads(NOTES.read_text(encoding='utf-8'))
embed_data = {'theme': data.get('theme', 'winter'), 'versions': (data.get('versions') or [])[:5]}
pn_css = SRC_CSS.read_text(encoding='utf-8')
pn_js = SRC_JS.read_text(encoding='utf-8').replace('__PN1_DATA_JSON__', json.dumps(embed_data, ensure_ascii=False))

anchors = [
    ('PN1-01 head 注入 pn1.css',
     '</head>',
     f'<style id="pn1Style">\n{pn_css}\n</style>\n</head>'),

    ('PN1-02 设置面板新增更新公告入口按钮',
     '      <button id="paTCloseBtn" class="btn-primary" type="button">完成</button>',
     '      <button id="paPnBtn" class="btn-secondary" type="button">更新公告</button><!-- [PN1] -->\n      <button id="paTCloseBtn" class="btn-primary" type="button">完成</button>'),

    ('PN1-03 注入 PN1 核心模块',
     '  // ===== end [M6] 公共模块 =====\n',
     '  // ===== end [M6] 公共模块 =====\n\n' + pn_js + '\n'),

    ('PN1-04 finishWave 波次间隙通知 PN1.onWaveGap',
     '    try { M6.onWaveFinish(game.wave); } catch (e) {} // [M6]\n',
     '    try { M6.onWaveFinish(game.wave); } catch (e) {} // [M6]\n    try { PN1.onWaveGap(); } catch (e) {} /* [PN1] */\n'),

    ('PN1-05 triggerGameOver 通知 PN1.onLobbyOrEnd',
     '    try { M6.onGameEnd(victory); } catch (e) {} // [M6]\n',
     '    try { M6.onGameEnd(victory); } catch (e) {} // [M6]\n    try { setTimeout(() => PN1.onLobbyOrEnd(), 600); } catch (e) {} /* [PN1] */\n'),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'),
                '--notes', str(NOTES), '--out-version', str(out / 'version.json')], check=True)

out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_pn1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 已写 version.json')
