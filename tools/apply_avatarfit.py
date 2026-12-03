#!/usr/bin/env python3
"""[AVATARFIT] 手机上联机房间头像行：可点区域 ≥ 44×44 CSS px，放不下就换行，最后一行居中，不横向滑动。只改 CSS。

背景：[PANELFIT] 让 7 列 grid 的头像按格宽缩小，320/360/390 宽时头像按钮只有 34.4/39.7/43.7px；chars_b1 9 个角色时第二行靠左。
改法：只在 @media (max-width: 639px) 里把 #lobbyCharPicker 从 grid 改成 flex-wrap + justify-content:center，
      每个按钮宽 = max(44px, 一行放 7 个时的格宽)，aspect-ratio 1:1 → 宽屏仍一行 7 个、等分铺满，窄屏 44px 换行、最后一行居中。
      桌面（>639px）一条规则都不命中，样子不变。不改 JS / HTML，不碰疾冲、吸血按钮、HUD 右下角和角色代码。

用法：
  python3 tools/apply_avatarfit.py [--src stack_final/4_save_album] [--out stack_final/5_avatarfit]
- 读 --src（只读），整目录复制到 --out，再对 --out/index.html 精确匹配替换；锚点必须恰好命中 1 次，否则报错退出，--out 不留半成品。
- 输入里已有 [AVATARFIT] 标记就报错退出（不重复打）。
- 唯一替换锚点 `</style>\\n</head>`：在它前面插入样式块，位置在 [PANELFIT] 样式块之后，所以同优先级时本块生效。
"""
import argparse, hashlib, pathlib, shutil, sys, tempfile

G = pathlib.Path('/workspace/share/uploaded_game')
ap = argparse.ArgumentParser()
ap.add_argument('--src', default='stack_final/4_save_album')
ap.add_argument('--out', default='stack_final/5_avatarfit')
a = ap.parse_args()
src = (G / a.src) if not a.src.startswith('/') else pathlib.Path(a.src)
out = (G / a.out) if not a.out.startswith('/') else pathlib.Path(a.out)
if src.resolve() == out.resolve(): sys.exit('输出目录不能等于输入目录')

html = (src / 'index.html').read_text()
if '[AVATARFIT]' in html: sys.exit('输入里已经有 [AVATARFIT] 标记，不重复打补丁')
st = {'s': html}
def rep(old, new, n=1):
    c = st['s'].count(old)
    if c != n: sys.exit(f'[index.html] 锚点命中 {c} 次（期望 {n}）：{old[:100]!r}')
    st['s'] = st['s'].replace(old, new)

# 结构校验（只检查、不替换）：头像行容器和按钮类名必须在，结构变了就报错
for must, n in [('<div id="lobbyCharPicker" class="lobby-char-picker"></div>', 1), ('btn.className = `lcp-btn ', 1), ('  .lcp-btn {\n', 1)]:
    if st['s'].count(must) != n: sys.exit(f'[index.html] 结构校验失败（命中 {st["s"].count(must)} 次，期望 {n}）：{must[:80]!r}')

CSS = r"""  /* [AVATARFIT] 手机联机房间头像行：可点区域 ≥44×44，放不下就换行，最后一行居中，不横向滑动。桌面（>639px）不变 */
  @media (max-width: 639px) {
    #lobbyCharPicker { --lcp-gap: 4px; display: flex; flex-wrap: wrap; justify-content: center; align-items: flex-start; gap: 6px var(--lcp-gap); }
    #lobbyCharPicker .lcp-btn { box-sizing: border-box; flex: 0 0 max(44px, calc((100% - 6 * var(--lcp-gap)) / 7 - 0.1px)); width: max(44px, calc((100% - 6 * var(--lcp-gap)) / 7 - 0.1px)); min-width: 44px; min-height: 44px; aspect-ratio: 1 / 1; }
    #lobbyCharPicker .lcp-btn img { width: 100% !important; height: auto !important; max-width: 38px; aspect-ratio: 1 / 1; }
  }
</style>
</head>"""
rep('</style>\n</head>', CSS)

tmp = pathlib.Path(tempfile.mkdtemp(prefix='avatarfit_', dir=str(out.parent)))
try:
    shutil.copytree(src, tmp / 'site')
    (tmp / 'site' / 'index.html').write_text(st['s'])
    if out.exists(): shutil.rmtree(out)
    shutil.move(str(tmp / 'site'), str(out))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f'OK {src} → {out}  index.html md5 {hashlib.md5(st["s"].encode()).hexdigest()}')
