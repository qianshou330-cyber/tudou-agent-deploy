#!/usr/bin/env python3
"""[TITLEFX2 on ANIMFW4e] 把修过跳过穿透的标题页 / 波次转场叠到 release_animfw4e 上（可重放）。
只读复用 titlefx_build/out/pack/titlefx 素材；源码用 tools/titlefx2_src/（intro.js 修了跳过穿透，wave.js 与 titlefx_src 相同）。
不改 tools/titlefx_src、tools/apply_titlefx.py、tools/apply_titlefx_on_animfw4e.py。
用法:
  python3 tools/apply_titlefx2_on_animfw4e.py --base release_animfw4e --out release_animfw4e_titlefx2
基线: index.html md5 只认 bb276bb7881b8968ae45808e1a57fd04（release_animfw4e），其它一律拒绝。
锚点（与 tools/apply_titlefx.py 的 A1–A4 相同，各必须在基线里恰好 1 次，否则报错退出且不写任何文件）；基线里已有 [TITLEFX] 就拒绝。
产物 = 基线目录原样复制 + titlefx/ + 改过的 index.html（不写标记文件，使与线上 85088e2b 的差异只有 index.html + anim/ + titlefx/）。
--out 已存在时拒绝；--help 不构建。"""
import sys, hashlib, shutil, pathlib, argparse
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'titlefx2_src'
PACK = ROOT / 'titlefx_build' / 'out' / 'pack' / 'titlefx'
BASE_MD5 = 'bb276bb7881b8968ae45808e1a57fd04'
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（内含 index.html，md5 必须是 bb276bb7…，即 release_animfw4e）')
ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
a = ap.parse_args()
base = pathlib.Path(a.base) if pathlib.Path(a.base).is_absolute() else ROOT / a.base
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
html = (base / 'index.html').read_text(encoding='utf-8')
md5 = hashlib.md5(html.encode('utf-8')).hexdigest()
if md5 != BASE_MD5: sys.exit(f'拒绝：基线 md5 {md5} ≠ {BASE_MD5}（只认 release_animfw4e）')
if '[TITLEFX]' in html: sys.exit('拒绝：基线里已有 [TITLEFX]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
intro = (SRC / 'intro.js').read_text(encoding='utf-8')
wave = (SRC / 'wave.js').read_text(encoding='utf-8')
if not (PACK / 'titlefx.json').exists(): sys.exit('缺素材：titlefx_build/out/pack/titlefx')
A = [
  ('A1 开屏自动关闭前先问开场动画（素材没好最多再等 1.2 秒）',
   "    setTimeout(close, wait + 250);\n",
   "    setTimeout(function () { if (window.__TFX_HOLD) window.__TFX_HOLD(close); else close(); }, wait + 250); // [TITLEFX]\n"),
  ('A2 开屏脚本之后插入开场动画脚本',
   "  el.addEventListener('click', function (e) { e.stopPropagation(); }, true);\n})();\n</script>\n",
   "  el.addEventListener('click', function (e) { e.stopPropagation(); }, true);\n})();\n</script>\n<script>\n" + intro + "</script>\n"),
  ('A3 render() 之前插入波次转场模块（主闭包内）',
   "  function render() {\n    enforceFxCaps();\n",
   wave + "  function render() {\n    enforceFxCaps();\n"),
  ('A4 屏幕空间 Boss 横幅之前画波次转场',
   "    // 屏幕空间：Boss 降临红黑警戒横幅（easeOutCubic 滑入停留滑出）\n",
   "    try { TITLEFX_WAVE.draw(viewW, viewH); } catch (e) { if (!TITLEFX_WAVE.err) { TITLEFX_WAVE.err = String(e); console.warn('[TITLEFX]', e); } } // [TITLEFX]\n"
   "    // 屏幕空间：Boss 降临红黑警戒横幅（easeOutCubic 滑入停留滑出）\n"),
]
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出')
for name, old, new in A: html = html.replace(old, new, 1)
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
shutil.copytree(PACK, out / 'titlefx')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
