#!/usr/bin/env python3
"""ANIMFW：角色序列帧动画框架（Godot 导出图集）补丁。
只改 index.html 的 2 处锚点，另外复制 anim/（占位素材 + 清单）。不加、不改快照字段。
用法:
  python3 tools/apply_lbfix1.py --base release_vfx2 --out <临时目录>      # 先修 __lb 测试钩子
  python3 tools/apply_animfw.py --base <临时目录> --out release_animfw
允许的基线（index.html md5）: 72e43522a7b4d42e7d2beace093dd998 = 当前 vfx2 59b6401c + lbfix1。
源文件: tools/animfw_src/animfw.js（模块）、tools/animfw_src/anim/（清单与占位图集，可用 make_placeholder.py 重新生成）。
每个锚点必须恰好出现 1 次，否则报错退出；--out 已存在时拒绝覆盖；--help 不触发构建。
"""
import argparse, hashlib, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'animfw_src')
BASES = {'72e43522a7b4d42e7d2beace093dd998': 'vfx2 59b6401c + lbfix1'}
RAW_VFX2 = '59b6401cbdb366f3ecbb401db958a301'

# 锚点 1：模块定义，插在 HERO_ANCHORS 之前（同一函数作用域，能直接用 game / net / state / REV / CHARACTERS）
A1 = "  const HERO_ANCHORS = {\n"
# 锚点 2：rigDrawHero 末尾，骨骼绘制之前先问序列帧（st 上的道具/武器绘制回调已就绪）
A2 = ("    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n"
      "    return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n")
A2_NEW = ("    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n"
          "    if (ANIMFW.on && ANIMFW.draw(ctx, charId, x, y, st, opt)) return true; // [ANIMFW] 有序列帧就画序列帧，否则原版骨骼\n"
          "    return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n")

def md5b(b): return hashlib.md5(b).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True, help='基线目录（内含 index.html）')
    ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
    a = ap.parse_args()
    src = os.path.join(a.base, 'index.html')
    if not os.path.isfile(src): sys.exit(f'找不到 {src}')
    raw = open(src, 'rb').read(); m = md5b(raw)
    if m == RAW_VFX2: sys.exit('基线是未修的 release_vfx2（59b6401c）：请先跑 tools/apply_lbfix1.py --base release_vfx2 --out <临时目录>，再用那个目录做 --base')
    if m not in BASES: sys.exit(f'基线 md5 {m} 不在允许列表 {list(BASES)}')
    if os.path.exists(a.out): sys.exit(f'{a.out} 已存在，不覆盖')
    mod_p = os.path.join(SRC, 'animfw.js'); anim_p = os.path.join(SRC, 'anim')
    if not os.path.isfile(mod_p) or not os.path.isfile(os.path.join(anim_p, 'index.json')): sys.exit('缺少 tools/animfw_src/animfw.js 或 tools/animfw_src/anim/index.json')
    if os.path.exists(os.path.join(a.base, 'anim')): sys.exit('基线里已经有 anim/ 目录，停止（避免覆盖）')
    mod = open(mod_p, 'rb').read().decode('utf-8')
    if '</script' in mod.lower(): sys.exit('模块里不能出现 </script')
    s = raw.decode('utf-8')
    for name, anc in (('A1 HERO_ANCHORS', A1), ('A2 rigDrawHero 末尾', A2)):
        c = s.count(anc)
        if c != 1: sys.exit(f'锚点 {name} 出现 {c} 次，应为 1')
    if 'ANIMFW' in s: sys.exit('基线里已有 ANIMFW，停止')
    s = s.replace(A1, mod + A1).replace(A2, A2_NEW)
    out_b = s.encode('utf-8')
    shutil.copytree(a.base, a.out)
    open(os.path.join(a.out, 'index.html'), 'wb').write(out_b)
    shutil.copytree(anim_p, os.path.join(a.out, 'anim'))
    print(BASES[m], '->', md5b(out_b))
    print('animfw.js', md5b(mod.encode('utf-8')))

if __name__ == '__main__':
    main()
