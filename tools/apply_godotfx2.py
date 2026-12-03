#!/usr/bin/env python3
"""[GODOTFX2] 用 Godot 渲染的卡通「叶川之怒」替换 11.75 层的 16 帧 wrath_f 旋涡（只改绘制，逻辑/快照/随机数不变）。

输入：release_merge1（1513feef，线上 20261202-150355），只接受 BASES 里的 md5。
输出：release_godotfx2/（默认）。index.html 打补丁；其它文件原样复制；另外复制 design/vfx_godot_wrath/sheets/ 的 8 张图集到 vfx_godot/。
每个锚点必须恰好命中 1 次；输入已含 [GODOTFX2] 报错；--check-only 只做文本试套；--out 指定输出目录。
"""
import argparse, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_JS = ROOT / 'tools' / 'godotfx_src' / 'gfx2.js'
SHEETS = ROOT / 'design' / 'vfx_godot_wrath' / 'sheets'
ASSETS = [f'wrath_{n}{r}.{x}' for n in ('core', 'parts') for r in ('', '@2x') for x in ('webp', 'png')]
MARK = '[GODOTFX2]'
BASES = {'1513feef4e00e2f6f916fedeb1f0f7f2': 'merge1（线上 20261202-150355）', 'e930fb2fd4c3f7538f705ecef0171b14': 'godotfx（旧基线，仅对照）'}


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def die(msg):
    print('[apply_godotfx2] 错误：' + msg, file=sys.stderr); sys.exit(1)


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1: die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return text.replace(old, new, 1)


A_MODULE = "  function triggerYechuanWrath() {\n"
A_DRAW_OLD = """    if (game.wrathVfxTimer > 0) {
      const maxT = game.wrathMaxTime || 1.90;
"""
A_DRAW_NEW = """    if (game.wrathVfxTimer > 0 && !GFX2.draw(ctx, game)) { // [GODOTFX2] Godot 卡通版；没加载好/失败/?gfx2=0 → 下面原 16 帧
      const maxT = game.wrathMaxTime || 1.90;
"""


def build(src_html):
    s = src_html
    if MARK in s: die('输入已含 [GODOTFX2]')
    meta = json.loads((SHEETS / 'wrath_sheets.json').read_text(encoding='utf-8'))
    assert meta['core']['n'] == 4 and len(meta['core']['bb']) == 4
    js = SRC_JS.read_text(encoding='utf-8').replace('__GFX2_META__', json.dumps(meta, separators=(',', ':')))
    s = rep(s, A_MODULE, js + A_MODULE, '模块插入点（triggerYechuanWrath 前）')
    s = rep(s, A_DRAW_OLD, A_DRAW_NEW, '11.75 叶川之怒绘制')
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_merge1'))
    ap.add_argument('--out', default=str(ROOT / 'release_godotfx2'))
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = pathlib.Path(a.src); h = md5(src / 'index.html')
    if h not in BASES: die(f'输入 index.html md5 {h} 不在 BASES 里')
    out_html = build((src / 'index.html').read_text(encoding='utf-8'))
    if a.check_only: print('check-only ok，2 个锚点各 1 次'); return
    out = pathlib.Path(a.out)
    if out.resolve() == src.resolve(): die('--out 不能等于输入')
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(out_html, encoding='utf-8')
    (out / 'vfx_godot').mkdir(exist_ok=True)
    for f in ASSETS: shutil.copy2(SHEETS / f, out / 'vfx_godot' / f)
    print('ok', out, 'index.html md5', md5(out / 'index.html'))


if __name__ == '__main__':
    main()
