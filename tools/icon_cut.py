#!/usr/bin/env python3
"""[ICON1 / THEME1 / M7B / M8] 美术图标与徽章批处理切图管线：
- 洋红底（#FF00FF）抠透明 + 去边缘洋红溢色 + 裁空边居中 -> 64px（1x）与 160px（@2x）webp；
- 角色肖像 -> 128px（1x）与 256px（@2x）webp；
- 冬季徽章白底外缘泛洪抠透明（保护黑描边内的白色积雪）-> 192px（@1x）与 384px（@2x）webp。
用法：python3 tools/icon_cut.py [--out-icons art_src/icon1/out_icons] [--out-theme art_src/theme_winter/out]
"""
import argparse, collections, json, pathlib, sys
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'art_src' / 'icon1'
TH_SRC = ROOT / 'art_src' / 'theme_winter'


def chroma_key_magenta(cell):
    a = np.asarray(cell.convert('RGB')).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mag = np.clip(((r + b) / 2.0 - g - 58.0) / 90.0, 0.0, 1.0) * np.clip((np.minimum(r, b) - 115.0) / 60.0, 0.0, 1.0)
    alpha = 1.0 - mag
    # 边缘去洋红溢色
    spill = np.clip((np.minimum(r, b) - g) / 255.0, 0.0, 1.0) * (mag > 0.02)
    r2 = r - spill * (r - g) * 0.85
    b2 = b - spill * (b - g) * 0.85
    out = np.dstack([r2, g, b2, alpha * 255.0]).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(out, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 36 else 0).getbbox()
    return im.crop(bb) if bb else im


def flood_key_white(im_rgb):
    """只从四边外部泛洪扣除纯白底，保留粗黑描边内部雪块为不透明白色。"""
    a = np.asarray(im_rgb.convert('RGB'))
    h, w, _ = a.shape
    is_bg_cand = (a[..., 0] > 235) & (a[..., 1] > 235) & (a[..., 2] > 235)
    vis = np.zeros((h, w), dtype=np.uint8)
    q = collections.deque()
    for x in range(w):
        if is_bg_cand[0, x]: vis[0, x] = 1; q.append((0, x))
        if is_bg_cand[h - 1, x]: vis[h - 1, x] = 1; q.append((h - 1, x))
    for y in range(h):
        if is_bg_cand[y, 0] and not vis[y, 0]: vis[y, 0] = 1; q.append((y, 0))
        if is_bg_cand[y, w - 1] and not vis[y, w - 1]: vis[y, w - 1] = 1; q.append((y, w - 1))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not vis[ny, nx] and is_bg_cand[ny, nx]:
                vis[ny, nx] = 1
                q.append((ny, nx))
    alpha = np.where(vis == 1, 0, 255).astype(np.uint8)
    # 1px 边缘柔和抗锯齿
    from PIL import ImageFilter
    rgba = np.dstack([a, alpha])
    im = Image.fromarray(rgba, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 32 else 0).getbbox()
    return im.crop(bb) if bb else im


def save_square(ic, out_dir, name, sizes):
    s = max(ic.width, ic.height)
    pad = int(s * 0.06)
    sq = Image.new('RGBA', (s + pad * 2, s + pad * 2), (0, 0, 0, 0))
    sq.alpha_composite(ic, ((sq.width - ic.width) // 2, (sq.height - ic.height) // 2))
    for px, suf in sizes:
        sq.resize((px, px), Image.LANCZOS).save(out_dir / f'{name}{suf}.webp', 'WEBP', quality=86, method=6)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out-icons', default=str(SRC / 'out_icons'))
    ap.add_argument('--out-theme', default=str(TH_SRC / 'out'))
    a = ap.parse_args()
    out_ic = pathlib.Path(a.out_icons)
    out_ic.mkdir(parents=True, exist_ok=True)
    out_th = pathlib.Path(a.out_theme)
    out_th.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((SRC / 'manifest.json').read_text(encoding='utf-8'))
    count = 0
    for sh_cfg in manifest['sheets']:
        p = SRC / sh_cfg['file']
        if not p.is_file():
            sys.exit(f'缺少原图：{p}')
        im = Image.open(p)
        cols, rows = sh_cfg['cols'], sh_cfg['rows']
        cw, ch = im.width / cols, im.height / rows
        sizes = [(sh_cfg.get('size1x', 64), ''), (sh_cfg.get('size2x', 160), '@2x')]
        m = sh_cfg.get('margin', 6)
        if sh_cfg.get('split') == 'valley':
            # 按纯洋红背景自动找行/列谷底切分，避免跨格裁切
            a = np.asarray(im.convert('RGB')).astype(np.float32)
            r, g, b = a[..., 0], a[..., 1], a[..., 2]
            fg = ~((np.minimum(r, b) > 150) & (((r + b) / 2.0 - g) > 85))
            def split_1d(proj, parts):
                # 找最宽的 0 区间作为切点
                n = len(proj)
                cuts = [0]
                for idx in range(1, parts):
                    center = int(n * idx / parts)
                    lo, hi = max(0, center - n // (parts * 3)), min(n, center + n // (parts * 3))
                    win = proj[lo:hi]
                    best = lo + int(np.argmin(win))
                    cuts.append(best)
                cuts.append(n)
                return cuts
            row_cuts = split_1d(fg.sum(axis=1), rows)
            for rr in range(rows):
                y0, y1 = row_cuts[rr], row_cuts[rr + 1]
                col_cuts = split_1d(fg[y0:y1].sum(axis=0), cols)
                for cc in range(cols):
                    k = rr * cols + cc
                    nm = sh_cfg['names'][k]
                    if not nm:
                        continue
                    x0, x1 = col_cuts[cc], col_cuts[cc + 1]
                    cell = im.crop((x0, y0, x1, y1))
                    ic = chroma_key_magenta(cell)
                    save_square(ic, out_ic, nm, sizes)
                    count += 1
        else:
            for k, nm in enumerate(sh_cfg['names']):
                if not nm:
                    continue
                c, r = k % cols, k // cols
                cell = im.crop((int(c * cw) + m, int(r * ch) + m, int((c + 1) * cw) - m, int((r + 1) * ch) - m))
                ic = chroma_key_magenta(cell)
                save_square(ic, out_ic, nm, sizes)
                count += 1

    # 冬季徽章
    wem = TH_SRC / 'winter_emblem_src.jpg'
    if wem.is_file():
        ic = flood_key_white(Image.open(wem))
        save_square(ic, out_th, 'emblem_winter', [(192, '@1x'), (384, '@2x')])

    tot_kb = sum(p.stat().st_size for p in out_ic.glob('*.webp')) // 1024
    th_kb = sum(p.stat().st_size for p in out_th.glob('*.webp')) // 1024
    print(f'[icon_cut] OK: {count} icons cut ({tot_kb} KB total in {out_ic}), theme assets {th_kb} KB in {out_th}')


if __name__ == '__main__':
    main()
