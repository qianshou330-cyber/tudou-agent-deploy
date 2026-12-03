#!/usr/bin/env python3
"""[PANELFIT] 手机竖屏弹窗横向溢出修复（联机合作房间面板左侧被切）。

原因：联机房间「点击头像切换你的出战土豆」头像行是 7 列 grid（repeat(7, 1fr)），1fr 的最小宽度 = 按钮内容宽，
按钮里头像图片写死 38px（内联 style），每格至少 48px，7 格 + 6 个 5px 间隙 = 366px；
手机上卡片内容区只有 视口宽 − 68px（弹窗左右各 12px + 卡片边框 4px + 内边距 18px），视口 < 434px 时头像行就比卡片宽。
卡片自身是 overflow-y:auto（横向随之变成 auto），多出来的宽度变成卡片内部的横向滚动；
一旦卡片被横向滚到底（手指在面板上横划、点按时浏览器把元素滚进可视区等），标题、说明、状态行、头像行、P1/P3 卡片、
底部「退出房间」木牌整列左侧被切掉，右侧完整——就是牵手截图的样子。输房号那一行（input 默认最小宽）在 ≤ 约 410px 时也会撑出。
不是 translate 居中导致的：document 本身没有横向滚动，弹窗容器也没越界，溢出发生在卡片内部。

改法（只加一段 CSS，不改 JS / HTML 结构）：
- 所有弹窗左右留边加 safe-area（max(12px, env(safe-area-inset-left/right))；桌面 env=0，仍是 12px，不变）。
- 其余规则全部放在 @media (max-width: 639px)（与文件里已有的手机断点一致），桌面不受影响：
  联机卡片左右内边距 18→12px、禁止横向滚动（overflow-x:hidden，防止再出现「被滚到一边」）；
  头像按钮 min-width:0（grid 1fr 轨道不再被内容撑开；不改列数，chars_b1 加到 9 个角色也照样按 7 列换行），
  头像按格宽等比缩放（最大仍 38px）；P1–P4 卡片 min-width:0，文字可换行；输房号 input 允许收缩（min-width:0）；地区徽标行可换行。

用法：
  python3 tools/apply_panelfit.py [--src release_roomcap] [--out release_panelfit]
- 读 --src 目录（只读），整目录复制到 --out，再对 --out/index.html 做精确匹配替换；
  每个锚点必须恰好命中 1 次，否则报错退出，--out 不会留下半成品。
- 锚点只用 release_feel1 原有的文本，不依赖 [ROOMCAP]，所以也能直接打在 release_feel1 / release_shop_fix2_final 上（单独热修）。
"""
import argparse, pathlib, shutil, sys, tempfile

G = pathlib.Path('/workspace/share/uploaded_game')
ap = argparse.ArgumentParser()
ap.add_argument('--src', default='release_roomcap')
ap.add_argument('--out', default='release_panelfit')
a = ap.parse_args()
src = (G / a.src) if not a.src.startswith('/') else pathlib.Path(a.src)
out = (G / a.out) if not a.out.startswith('/') else pathlib.Path(a.out)
if src.resolve() == out.resolve(): sys.exit('输出目录不能等于输入目录')

html = (src / 'index.html').read_text()
if '[PANELFIT]' in html: sys.exit('输入里已经有 [PANELFIT] 标记，不重复打补丁')
st = {'s': html}
def rep(old, new, n=1):
    c = st['s'].count(old)
    if c != n: sys.exit(f'[index.html] 锚点命中 {c} 次（期望 {n}）：{old[:100]!r}')
    st['s'] = st['s'].replace(old, new)

# 校验：下面 CSS 依赖的结构必须在（只检查、不替换），结构变了就报错，不静默
for must in ['<div id="lobbyOverlay" class="overlay">\n    <div class="screen-card" style="max-width:460px;">',
             '<div id="lobbyCharPicker" class="lobby-char-picker"></div>',
             '<div id="lobbySlots" class="lobby-slots"></div>',
             '<input id="joinCodeInput" class="room-input"',
             '<span id="regionBadge"']:
    if st['s'].count(must) != 1: sys.exit(f'[index.html] 结构校验失败（命中 {st["s"].count(must)} 次）：{must[:80]!r}')

CSS = r"""  /* [PANELFIT] 手机竖屏弹窗不横向溢出（联机房间面板左侧被切）。桌面（>639px）除 safe-area 外不变 */
  .overlay { padding-left: max(12px, env(safe-area-inset-left)); padding-right: max(12px, env(safe-area-inset-right)); }
  @media (max-width: 639px) {
    .overlay > .screen-card { min-width: 0; max-width: 100%; }
    #lobbyOverlay > .screen-card { padding-left: 12px; padding-right: 12px; overflow-x: hidden; }
    #lobbyOverlay .modal-sub { overflow-wrap: anywhere; }
    #lobbyOverlay #regionBadge { max-width: 100%; white-space: normal; overflow-wrap: anywhere; }
    #regionBadge + .mini-util-btn { flex-shrink: 0; }
    #lobbyOverlay .room-input-row { min-width: 0; }
    #lobbyOverlay .room-input { min-width: 0; width: 0; letter-spacing: 6px; }
    #lobbyOverlay .btn-join { min-width: 0; flex-shrink: 0; padding-left: 12px; padding-right: 12px; }
    #lobbyCharPicker { gap: clamp(3px, 1.2vw, 5px); }
    #lobbyCharPicker .lcp-btn { min-width: 0; padding: 2px; }
    #lobbyCharPicker .lcp-btn img { width: 100% !important; height: auto !important; max-width: 38px; aspect-ratio: 1 / 1; }
    #lobbySlots .lobby-slot { min-width: 0; padding: 8px; gap: 6px; }
    #lobbySlots .lobby-slot > img { flex-shrink: 0; }
    #lobbySlots .lobby-slot > div { min-width: 0; overflow-wrap: anywhere; }
    #lobbyOverlay .shop-footer > * { min-width: 0; }
  }
</style>
</head>"""
rep('</style>\n</head>', CSS)

tmp = pathlib.Path(tempfile.mkdtemp(prefix='panelfit_', dir=str(out.parent)))
try:
    shutil.copytree(src, tmp / 'site', dirs_exist_ok=False)
    (tmp / 'site' / 'index.html').write_text(st['s'])
    if out.exists(): shutil.rmtree(out)
    shutil.move(str(tmp / 'site'), str(out))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
import hashlib
print(f'OK {src} → {out}  index.html md5 {hashlib.md5(st["s"].encode()).hexdigest()}')
