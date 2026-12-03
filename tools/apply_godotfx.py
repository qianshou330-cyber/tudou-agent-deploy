#!/usr/bin/env python3
"""[GODOTFX] 用 Godot 渲染的 16 帧卡通爆炸序列帧替换 11.8 层的 12 帧 exp_f 爆炸（只改绘制，逻辑/快照/随机数不变）。

输入：release_vfx2（59b6401c，线上版），只接受 BASES 里的 md5。
输出：release_godotfx/（默认）。index.html 打补丁；其它文件原样复制；另外复制 design/vfx_godot_explosion/sheets/ 的 4 张图集到 vfx_godot/。
每个锚点必须恰好命中 1 次；输入已含 [GODOTFX] 报错；--check-only 只做文本试套；--out 指定输出目录。
"""
import argparse, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_JS = ROOT / 'tools' / 'godotfx_src' / 'gfx1.js'
SHEETS = ROOT / 'design' / 'vfx_godot_explosion' / 'sheets'
ASSETS = ['exp_godot_sheet.webp', 'exp_godot_sheet.png', 'exp_godot_sheet@2x.webp', 'exp_godot_sheet@2x.png']
MARK = '[GODOTFX]'
BASES = {'59b6401cbdb366f3ecbb401db958a301': 'vfx2'}


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def die(msg):
    print('[apply_godotfx] 错误：' + msg, file=sys.stderr); sys.exit(1)


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1: die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return text.replace(old, new, 1)


A_MODULE = "  function spawnExplosion(x, y, radius = 96, leaveScorch = true) {\n"
A_DRAW_OLD = """      ctx.save();
      ctx.translate(ex.x, ex.y);
      ctx.rotate(ex.rot);
      ctx.globalAlpha = alpha;
      drawHandSprite('exp_f' + frameIdx, ex.r * 2.25 * scalePop);
      ctx.restore();
"""
A_DRAW_NEW = """      if (GFX1.draw(ctx, ex)) continue; // [GODOTFX] Godot 16 帧序列；没加载好/失败/?gfx=0 → 下面原 12 帧
      ctx.save();
      ctx.translate(ex.x, ex.y);
      ctx.rotate(ex.rot);
      ctx.globalAlpha = alpha;
      drawHandSprite('exp_f' + frameIdx, ex.r * 2.25 * scalePop);
      ctx.restore();
"""


def build(src_html):
    s = src_html
    if MARK in s: die('输入已含 [GODOTFX]')
    meta = json.loads((SHEETS / 'exp_godot_sheet.json').read_text(encoding='utf-8'))
    js = SRC_JS.read_text(encoding='utf-8').replace('__GFX1_BB__', json.dumps(meta['bbox'], separators=(',', ':')))
    assert meta['frames'] == 16 and meta['anchor_1x'] == [128, 133]
    s = rep(s, A_MODULE, js + A_MODULE, '模块插入点（spawnExplosion 前）')
    s = rep(s, A_DRAW_OLD, A_DRAW_NEW, '11.8 爆炸绘制')
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_vfx2'))
    ap.add_argument('--out', default=str(ROOT / 'release_godotfx'))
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
