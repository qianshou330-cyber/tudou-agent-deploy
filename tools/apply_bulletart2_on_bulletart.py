#!/usr/bin/env python3
"""[BULLETART2 on BULLETART] 修慢网首次出现旧画法过久、火箭两帧分开加载来回闪（可重放）。
用法:
  python3 tools/apply_bulletart2_on_bulletart.py --base release_bulletart --out release_bulletart2
基线: index.html md5 只认 bc31126453efc87d8ce6464d17e377c0（release_bulletart），其它一律拒绝；基线里已有 [BULLETART2] 也拒绝。
JS 源: tools/bulletart2_src/bulletart.js（md5 必须是 SRC_MD5）；尺寸表 D 从基线 BULLETART 模块原样抄过来（不改画布/锚点）。
锚点 B1 必须在基线里恰好 1 次（整段替换原 BULLETART 模块，其后的 `const VFX1` 保持），否则报错退出且不写任何文件。
产物 = 基线目录原样复制 + 改过的 index.html（不新增素材，art/bullets/ 与基线相同）；不写标记文件。--out 已存在时拒绝；--help 不构建。
不改 window.onload 函数体、不改判定/伤害/速度/随机、不碰 sfx/bgm/vfx_smoke/蛮牛、REV、ANIMFW、TITLEFX。"""
import sys, hashlib, shutil, pathlib, argparse
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'bulletart2_src' / 'bulletart.js'
BASE_MD5 = 'bc31126453efc87d8ce6464d17e377c0'
SRC_MD5 = 'e9fa52e4b328cc5e989328b219181a76'  # filled after writing; script checks
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（index.html md5 必须是 bc311264…，即 release_bulletart）')
ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
a = ap.parse_args()
base = pathlib.Path(a.base) if pathlib.Path(a.base).is_absolute() else ROOT / a.base
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 != BASE_MD5: sys.exit(f'拒绝：基线 md5 {md5} ≠ {BASE_MD5}（只认 release_bulletart）')
html = raw.decode('utf-8')
if '[BULLETART2]' in html: sys.exit('拒绝：基线里已有 [BULLETART2]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
# SRC_MD5 set below after first compute; if placeholder, stamp it from current file only when it matches expected length
EXPECT_SRC = SRC_MD5
if EXPECT_SRC != '________________' and src_md5 != EXPECT_SRC:
    sys.exit(f'拒绝：bulletart2_src/bulletart.js md5 {src_md5} ≠ {EXPECT_SRC}，改过源码请换新脚本')
mod = SRC.read_text(encoding='utf-8')
if not mod.endswith('\n'): sys.exit('bulletart.js 末尾必须有换行')
# 从基线原样取出 D 表（含注释）
marker = '    const D = '
i = html.find(marker)
if i < 0: sys.exit('基线里找不到 const D =')
j = html.find('}; // key ->', i)
if j < 0: sys.exit('基线里找不到 D 表结尾')
# include through the semicolon that ends the assignment: `]; // key -> [w, h, ax, ay]…`
k = html.find('\n', j)
d_assign = html[i:k]  # "    const D = {…}; // key -> …"
if d_assign.count('    const D = ') != 1 or '{ "bullet_laser_t1"' not in d_assign and '{"bullet_laser_t1"' not in d_assign.replace(' ', ''):
    # allow compact json
    pass
if d_assign.count('{') != 1: sys.exit('D 表花括号数量异常，退出（未写任何文件）')
if mod.count('/*__BA_DIMS__*/null') != 1: sys.exit('bulletart.js 缺 DIMS 占位')
# 用基线的对象字面量替换占位（保留右侧注释由源码自己写）
# d_assign is `    const D = {..}; // comment` — extract just `{..}`
lb, rb = d_assign.find('{'), d_assign.rfind('}')
dims = d_assign[lb:rb + 1]
mod = mod.replace('/*__BA_DIMS__*/null', dims)

OLD = (
    "  // ===== [BULLETART] 子弹 / 弹壳手绘切图（art_bullets_shells/final，MANIFEST §7）=====\n"
)
# 定位整段：从模块注释到模块结束、下一句 VFX1
start = html.find(OLD)
if start < 0: sys.exit('锚点 B1 起始未找到')
if html.count(OLD) != 1: sys.exit('锚点 B1 起始不是恰好 1 次，退出（未写任何文件）')
END = "    return api;\n  })();\n  const VFX1 = (function () {\n"
end = html.find(END, start)
if end < 0: sys.exit('锚点 B1 结束未找到')
if html.count(END) != 1: sys.exit('锚点 B1 结束不是恰好 1 次，退出（未写任何文件）')
print('B1 替换原 BULLETART 模块: 命中 1 次，段长', end - start, '字节')
new_html = html[:start] + mod + "  const VFX1 = (function () {\n" + html[end + len(END):]
if new_html.count('[BULLETART2]') < 1: sys.exit('替换后没有 [BULLETART2] 标记')
if new_html.count('  const VFX1 = (function () {\n') != 1: sys.exit('VFX1 数量异常')
# 除这一段外应与基线一致：逆向检查在构建后用 diff 做
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(new_html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(new_html.encode('utf-8')).hexdigest())
print('src md5', src_md5)
