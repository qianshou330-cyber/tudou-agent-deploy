#!/usr/bin/env python3
"""ANIMFW2：animfw 框架升级补丁（在 animfw 产物之上，旧脚本 tools/apply_animfw.py 与 tools/animfw_src/ 原样保留）。
新增三项（模块源 tools/animfw2_src/animfw.js）：
  1. 性能：图集加载后转 ImageBitmap（回退：离屏 canvas → 原 Image），并处理每帧绘制开销（见 animfw_build/README2.md）。
  2. loopFrom：状态可配 loopFrom（帧号），播完后从该帧起循环（charanim 胜利动作 = 18）。
  3. 造型变体 variants：戴四件套帽子（游戏里的 raWear / st.hat4 判定）换一套图；受击闪白帧不叠红色着色（noTint）。
用法:
  python3 tools/apply_animfw2.py --base release_charanim --out release_animfw2
允许的基线（二选一，都靠“内容”判定，不靠整文件 md5，方便程序2 合并后的 release_merge1 也能用）:
  A) 升级：index.html 里含 animfw 旧模块原文（tools/animfw_src/animfw.js，md5 d52adf35…）恰好 1 次 —— release_animfw / release_charanim 属于这种；
     唯一的文本锚点 = 旧模块原文整段（它后面紧跟 `  const HERO_ANCHORS = {`），替换成新模块；其它一个字不动。
  B) 全新：index.html 已含 lbfix1（有 `week: null` 标记，例如 72e43522…，或叠了 vfx2fix / godotfx 之后的合并版）且没有 ANIMFW，按旧脚本的 2 个锚点插入新模块（A1 HERO_ANCHORS、A2 rigDrawHero 末尾）并带上 anim/ 占位清单。
素材步骤（只在 A 模式、且基线 anim/index.json 里有 balanced 条目时做）:
  - 复制 tools/animfw2_src/assets/balanced_hat4/ → anim/balanced_hat4/（目标已存在则停止）；
  - anim/index.json 的 balanced 条目加 variants:{hat4:"balanced_hat4/balanced.json"}（已有 variants 则不动）；
  - balanced.json 与 balanced_hat4.json 的 hit / death 状态加 noTint 帧号（缺省才加，已有则不动）：hit [0,1,2]、death [0,1,2] = 素材自带闪白的帧。
每个锚点必须恰好出现 1 次，否则报错退出；--out 已存在时拒绝覆盖；--help 不触发构建。"""
import argparse, hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC1 = os.path.join(HERE, 'animfw_src')      # 旧版（保留）
SRC2 = os.path.join(HERE, 'animfw2_src')     # 新版
OLD_MOD_MD5 = 'd52adf356e57458930e6b6ab42dae49f'
RAW_VFX2 = '59b6401cbdb366f3ecbb401db958a301'
A1 = "  const HERO_ANCHORS = {\n"
A2 = ("    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n"
      "    return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n")
A2_NEW = ("    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n"
          "    if (ANIMFW.on && ANIMFW.draw(ctx, charId, x, y, st, opt)) return true; // [ANIMFW] 有序列帧就画序列帧，否则原版骨骼\n"
          "    return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n")
NOTINT = {'hit': [0, 1, 2], 'death': [0, 1, 2]}

def md5b(b): return hashlib.md5(b).hexdigest()

def dump(d, trail):
    return json.dumps(d, indent=1, ensure_ascii=False) + ('\n' if trail else '')

def patch_notint(path):
    t = open(path, encoding='utf-8').read(); d = json.loads(t); trail = t.endswith('\n')
    n = 0
    for st, fr in NOTINT.items():
        s = (d.get('states') or {}).get(st)
        if s is not None and 'noTint' not in s: s['noTint'] = list(fr); n += 1
    if n: open(path, 'w', encoding='utf-8').write(dump(d, trail))
    return n

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True, help='基线目录（内含 index.html）')
    ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
    a = ap.parse_args()
    src = os.path.join(a.base, 'index.html')
    if not os.path.isfile(src): sys.exit(f'找不到 {src}')
    raw = open(src, 'rb').read(); m = md5b(raw)
    if os.path.exists(a.out): sys.exit(f'{a.out} 已存在，不覆盖')
    old_p = os.path.join(SRC1, 'animfw.js'); new_p = os.path.join(SRC2, 'animfw.js')
    for p in (old_p, new_p):
        if not os.path.isfile(p): sys.exit(f'缺少 {p}')
    old = open(old_p, 'rb').read()
    if md5b(old) != OLD_MOD_MD5: sys.exit(f'tools/animfw_src/animfw.js 已不是旧版（md5 {md5b(old)}），停止')
    old = old.decode('utf-8'); new = open(new_p, 'rb').read().decode('utf-8')
    if '</script' in new.lower(): sys.exit('模块里不能出现 </script')
    s = raw.decode('utf-8')
    if m == RAW_VFX2: sys.exit('基线是未修的 release_vfx2：请先跑 tools/apply_lbfix1.py')
    n_old = s.count(old + A1)
    if n_old == 1:
        mode = 'upgrade'
        if s.count(old) != 1: sys.exit('旧模块原文出现次数不是 1')
        s2 = s.replace(old + A1, new + A1)
    elif n_old == 0 and 'ANIMFW' not in s:
        if 'week: null }; } }); } catch (e) {}' not in s: sys.exit('基线没有 lbfix1 的标记（week: null），也不含 animfw 旧模块：请先套 lbfix1')
        mode = 'fresh'
        for name, anc in (('A1 HERO_ANCHORS', A1), ('A2 rigDrawHero 末尾', A2)):
            c = s.count(anc)
            if c != 1: sys.exit(f'锚点 {name} 出现 {c} 次，应为 1')
        s2 = s.replace(A1, new + A1).replace(A2, A2_NEW)
    else:
        sys.exit(f'无法判定基线：旧模块+HERO_ANCHORS 出现 {n_old} 次，且基线含 ANIMFW 字样={"ANIMFW" in s}')
    if mode == 'fresh' and os.path.exists(os.path.join(a.base, 'anim')): sys.exit('基线里已有 anim/ 目录，停止（避免覆盖）')
    if mode == 'upgrade':
        ah = os.path.join(a.base, 'anim', 'balanced_hat4')
        if os.path.exists(ah): sys.exit('基线里已有 anim/balanced_hat4/，停止（避免覆盖）')
    out_b = s2.encode('utf-8')
    shutil.copytree(a.base, a.out)
    open(os.path.join(a.out, 'index.html'), 'wb').write(out_b)
    notes = []
    if mode == 'fresh':
        shutil.copytree(os.path.join(SRC1, 'anim'), os.path.join(a.out, 'anim')); notes.append('复制 anim/ 占位清单（旧版 animfw_src/anim）')
    else:
        idx = os.path.join(a.out, 'anim', 'index.json')
        if os.path.isfile(idx):
            t = open(idx, encoding='utf-8').read(); d = json.loads(t); trail = t.endswith('\n')
            e = (d.get('chars') or {}).get('balanced')
            hat_src = os.path.join(SRC2, 'assets', 'balanced_hat4')
            if e and os.path.isdir(hat_src) and isinstance(e.get('json'), str):
                if 'variants' not in e:
                    shutil.copytree(hat_src, os.path.join(a.out, 'anim', 'balanced_hat4'))
                    e['variants'] = {'hat4': 'balanced_hat4/balanced.json'}
                    open(idx, 'w', encoding='utf-8').write(dump(d, trail))
                    notes.append('anim/balanced_hat4/ + index.json balanced.variants.hat4')
                    notes.append('noTint 补到 balanced_hat4.json: %d 处' % patch_notint(os.path.join(a.out, 'anim', 'balanced_hat4', 'balanced.json')))
                bj = os.path.join(a.out, 'anim', os.path.dirname(e['json']), os.path.basename(e['json']))
                if os.path.isfile(bj): notes.append('noTint 补到 %s: %d 处' % (e['json'], patch_notint(bj)))
    print(('升级 animfw 旧模块' if mode == 'upgrade' else '全新插入') + ':', m, '->', md5b(out_b))
    print('animfw2.js', md5b(new.encode('utf-8')))
    for n in notes: print(' -', n)

if __name__ == '__main__':
    main()
