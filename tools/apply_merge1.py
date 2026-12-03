#!/usr/bin/env python3
"""[MERGE1] 一步合并：release_vfx2（线上 59b6401c）→ lbfix1 → vfx2fix → godotfx → animfw → release_merge1/

复用各分支原脚本：tools/merge1_src/stage_*.py 是原脚本的逐字副本（apply_lbfix1 / apply_vfx2fix / apply_godotfx / apply_animfw），
本脚本 import 它们的锚点和替换文本（不调用它们的 main()，所以它们各自的 BASES 白名单不生效，改由本脚本的 BASES 管输入），
片段也用 merge1_src/ 里的副本（vfx2fix.frag.js / gfx1.js / animfw.js）。godotfx 的可调参数在 tools/merge1_src/godotfx_params.json。

规则：输入 index.html md5 必须在 BASES（只认 59b6401c，打过任何补丁的都会被拒）；每个锚点必须恰好命中 1 次，否则报错退出；
各分支标记（[VFX2FIX] / [GODOTFX] / ANIMFW / week: null）在输入里出现即拒绝；--help 不构建；--check-only 只做内存试套不写文件；
--selftest 用同样的阶段代码分别单独套出 4 个分支，核对和原分支 md5 一致（证明复用的是同一份补丁逻辑）。
用法：
  python3 tools/apply_merge1.py                      # 默认 --src release_vfx2 --out release_merge1
  python3 tools/apply_merge1.py --src release_vfx2 --out /tmp/m1 [--params 另一份参数.json]
  python3 tools/apply_merge1.py --check-only | --selftest
"""
import argparse, hashlib, importlib.util, json, pathlib, shutil, struct, sys
sys.dont_write_bytecode = True  # 不在 tools/merge1_src/ 留 __pycache__

ROOT = pathlib.Path(__file__).resolve().parent.parent
MS = ROOT / 'tools' / 'merge1_src'
BASES = {'59b6401cbdb366f3ecbb401db958a301': 'release_vfx2（线上 20261202-110245）'}
# 分支原产物 md5（--selftest 用；默认参数下各阶段单独套 59b6 必须得到这些）
BRANCH_MD5 = {'lbfix1': '72e43522a7b4d42e7d2beace093dd998', 'vfx2fix': 'e3a1c64455173dfb3220e9f23d510820',
              'godotfx': 'e930fb2fd4c3f7538f705ecef0171b14', 'lbfix1+animfw': '201239f5ab3758b38058e9c4ffe8b013'}
GFX_ASSETS = ['{f}.webp', '{f}.png', '{f}@2x.webp', '{f}@2x.png']
ANIM_DIR = ROOT / 'tools' / 'animfw_src' / 'anim'
# 德邦总管 14:2x 转达：角色动画素材这次不进 release_merge1，只合代码框架。默认只写一个空清单 anim/index.json（没有任何角色条目、没有图集），
# 这样 ANIMFW 启动时取清单得 200、n=0 → on=false，不再请求任何动画素材，也没有 404。--anim none：连清单也不写（会多 1 条 anim/index.json 404）；
# --anim full：照 apply_animfw.py 复制 tools/animfw_src/anim/（占位素材，只供测试）。
EMPTY_MANIFEST = {'version': 1, 'note': '[MERGE1] 角色动画素材这次不上线：空清单，ANIMFW 默认不启用（on=false），不请求任何动画素材。正式素材做完后单独上。', 'chars': {}}
BUILD_INFO = '.merge1_build.json'


def die(msg):
    print('[apply_merge1] 错误：' + msg, file=sys.stderr); sys.exit(1)


def md5b(b): return hashlib.md5(b).hexdigest()
def md5(p): return md5b(pathlib.Path(p).read_bytes())


def load(name):
    p = MS / f'stage_{name}.py'
    if not p.is_file(): die(f'缺 {p}')
    spec = importlib.util.spec_from_file_location(f'merge1_stage_{name}', p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def once(s, old, new, name):
    n = s.count(old)
    if n != 1: die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return s.replace(old, new, 1)


# ---------- 阶段 ----------
def st_lbfix1(s):
    m = load('lbfix1')
    if m.NEW in s: die('输入已含 lbfix1 的 week: null')
    return once(s, m.OLD, m.NEW, 'lbfix1 window.__lb week')


def st_vfx2fix(s):
    m = load('vfx2fix')
    if m.MARK in s: die('输入已含 [VFX2FIX]')
    if '[VFX2]' not in s: die('输入没有 [VFX2]')
    m.FRAG = MS / 'vfx2fix.frag.js'
    F = m.frags()
    for desc, key, old in m.ANCHORS:
        if key not in F: die(f'vfx2fix 片段缺 //@@ {key}')
        s = once(s, old, F[key], 'vfx2fix ' + desc)
    if m.MARK not in s: die('vfx2fix 之后没有 [VFX2FIX] 标记')
    return s


def img_size(p):
    b = p.read_bytes()
    if b[:8] == b'\x89PNG\r\n\x1a\n': return struct.unpack('>II', b[16:24])
    die(f'{p} 不是 PNG')


def gfx_params(path):
    P = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]+', str(P['file'])): die('file 只能是字母数字_-')
    for k in ('worldMul', 'fadeFrom', 'lowDpr', 'delayMs'):
        if not isinstance(P[k], (int, float)) or P[k] <= 0: die(f'参数 {k} 必须是正数')
    if not P['fadeFrom'] < 1: die('fadeFrom 必须 < 1')
    sd = pathlib.Path(P['sheets_dir']); sd = sd if sd.is_absolute() else ROOT / sd
    meta = json.loads((sd / (P['file'] + '.json')).read_text(encoding='utf-8'))
    n, cols = int(meta['frames']), int(meta['cols'])
    w, h = img_size(sd / (P['file'] + '.png'))
    if w % cols: die('图集宽度不能被 cols 整除')
    fs = w // cols
    if len(meta['bbox']) != n: die('bbox 数量和 frames 不一致')
    if n > cols * (h // fs): die('图集行数不够放 frames')
    w2, _ = img_size(sd / (P['file'] + '@2x.png'))
    if w2 != w * 2: die('@2x 图集宽度不是 @1x 的 2 倍')
    for a in GFX_ASSETS:
        if not (sd / a.format(f=P['file'])).is_file(): die(f'缺素材 {sd / a.format(f=P["file"])}')
    return P, sd, meta, (n, cols, fs, int(meta['anchor_1x'][0]), int(meta['anchor_1x'][1]))


def st_godotfx(s, params):
    m = load('godotfx')
    if m.MARK in s: die('输入已含 [GODOTFX]')
    P, sd, meta, (n, cols, fs, ax, ay) = gfx_params(params)
    js = (MS / 'gfx1.js').read_text(encoding='utf-8')
    num = lambda v: repr(float(v)).rstrip('0').rstrip('.') if isinstance(v, float) else str(int(v))
    subs = [  # (gfx1.js 原文, 替换, 名字) —— 原文精确匹配 1 次
        ("      base: 'vfx_godot/',\n", "      base: 'vfx_godot/',\n", 'base'),
        ("      file: 'exp_godot_sheet',\n", f"      file: '{P['file']}',\n", 'file'),
        ("      n: 16, cols: 4, fs: 256, ax: 128, ay: 133,", f"      n: {n}, cols: {cols}, fs: {fs}, ax: {ax}, ay: {ay},", 'n/cols/fs/ax/ay（来自图集 json）'),
        ("      worldMul: 2.6,  ", f"      worldMul: {num(P['worldMul'])},  ", 'worldMul'),
        ("      fadeFrom: 0.88,  ", f"      fadeFrom: {num(P['fadeFrom'])},  ", 'fadeFrom'),
        ("      lowDpr: 1.5, fmt: ['webp', 'png'], delayMs: 1200\n", f"      lowDpr: {num(P['lowDpr'])}, fmt: ['webp', 'png'], delayMs: {int(P['delayMs'])}\n", 'lowDpr/delayMs'),
    ]
    for old, new, name in subs:
        js = once(js, old, new, 'gfx1.js 参数 ' + name)
    js = once(js, '__GFX1_BB__', json.dumps(meta['bbox'], separators=(',', ':')), 'gfx1.js __GFX1_BB__')
    s = once(s, m.A_MODULE, js + m.A_MODULE, 'godotfx 模块插入点（spawnExplosion 前）')
    s = once(s, m.A_DRAW_OLD, m.A_DRAW_NEW, 'godotfx 11.8 爆炸绘制')
    return s, sd, P['file']


def st_animfw(s):
    m = load('animfw')
    if 'ANIMFW' in s: die('输入已含 ANIMFW')
    mod = (MS / 'animfw.js').read_text(encoding='utf-8')
    if '</script' in mod.lower(): die('animfw.js 里不能出现 </script')
    s = once(s, m.A1, mod + m.A1, 'animfw A1 HERO_ANCHORS 前')
    s = once(s, m.A2, m.A2_NEW, 'animfw A2 rigDrawHero 末尾')
    return s


def build(html, params, stages=('lbfix1', 'vfx2fix', 'godotfx', 'animfw')):
    info = {}
    for name in stages:
        if name == 'godotfx': html, info['sheets'], info['file'] = st_godotfx(html, params)
        else: html = {'lbfix1': st_lbfix1, 'vfx2fix': st_vfx2fix, 'animfw': st_animfw}[name](html)
    return html, info


def selftest(src_html):
    ok = True
    for key, stages in (('lbfix1', ('lbfix1',)), ('vfx2fix', ('vfx2fix',)), ('godotfx', ('godotfx',)), ('lbfix1+animfw', ('lbfix1', 'animfw'))):
        h, _ = build(src_html, MS / 'godotfx_params.json', stages)
        got = md5b(h.encode('utf-8')); good = got == BRANCH_MD5[key]; ok &= good
        print(f'[apply_merge1] selftest {key:14s} {got} {"= 原分支" if good else "≠ 原分支 " + BRANCH_MD5[key]}')
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default='release_vfx2', help='输入目录（默认 release_vfx2，index.html 必须是 59b6401c）')
    ap.add_argument('--out', default='release_merge1', help='输出目录（默认 release_merge1；已存在时只允许覆盖本脚本的旧产物）')
    ap.add_argument('--params', default=str(MS / 'godotfx_params.json'), help='godotfx 参数 json（默认 tools/merge1_src/godotfx_params.json）')
    ap.add_argument('--anim', choices=('empty', 'none', 'full'), default='empty', help='anim/ 目录：empty=只写空清单（默认，不带素材）/ none=不建 anim/ / full=复制占位素材（仅测试）')
    ap.add_argument('--check-only', action='store_true', help='内存试套，不写文件')
    ap.add_argument('--selftest', action='store_true', help='各阶段单独套 59b6，核对等于原分支 md5')
    a = ap.parse_args()
    rp = lambda p: (pathlib.Path(p) if pathlib.Path(p).is_absolute() else ROOT / p).resolve()
    src, out = rp(a.src), rp(a.out)
    if not (src / 'index.html').is_file(): die(f'找不到 {src}/index.html')
    h = md5(src / 'index.html')
    if h not in BASES: die(f'输入 index.html md5 {h} 不在 BASES {list(BASES)}（已打过补丁的输入一律拒绝）')
    html = (src / 'index.html').read_text(encoding='utf-8')
    if a.selftest: sys.exit(0 if selftest(html) else 1)
    new, info = build(html, a.params)
    nb = new.encode('utf-8')
    if a.check_only: print(f'[apply_merge1] check-only ok：4 个阶段全部锚点各 1 次，产物 md5 将是 {md5b(nb)}（未写文件）'); return
    if out == src: die('--out 不能等于 --src')
    for bad in ('release_vfx2', 'release_vfx2fix', 'release_godotfx', 'release_animfw', 'release_lbfix1'):
        if out == (ROOT / bad).resolve(): die(f'不允许写 {bad}/')
    if out.exists():
        if not (out / BUILD_INFO).is_file(): die(f'{out} 已存在且不是 apply_merge1 的产物，拒绝覆盖')
        shutil.rmtree(out)
    if (src / 'vfx_godot').exists() or (src / 'anim').exists(): die('输入目录里已有 vfx_godot/ 或 anim/')
    shutil.copytree(src, out)
    (out / 'index.html').write_bytes(nb)
    (out / 'vfx_godot').mkdir()
    for f in GFX_ASSETS: shutil.copy2(info['sheets'] / f.format(f=info['file']), out / 'vfx_godot' / f.format(f=info['file']))
    if a.anim == 'full':
        if not (ANIM_DIR / 'index.json').is_file(): die(f'缺 {ANIM_DIR}/index.json')
        shutil.copytree(ANIM_DIR, out / 'anim')
    elif a.anim == 'empty':
        (out / 'anim').mkdir()
        (out / 'anim' / 'index.json').write_text(json.dumps(EMPTY_MANIFEST, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    srcs = {p.name: md5(p) for p in sorted(MS.iterdir()) if p.is_file()}
    (out / BUILD_INFO).write_text(json.dumps({'base': h, 'index': md5b(nb), 'stages': ['lbfix1', 'vfx2fix', 'godotfx', 'animfw'], 'anim': a.anim,
        'params': json.loads(pathlib.Path(a.params).read_text(encoding='utf-8')), 'merge1_src': srcs,
        'script': md5(__file__)}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'[apply_merge1] 输入 {src}/index.html {h}')
    print(f'[apply_merge1] 输出 {out}/index.html {md5b(nb)}')


if __name__ == '__main__':
    main()
