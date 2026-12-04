#!/usr/bin/env python3
"""[RIG2] 9 层部件角色拆分设定表自动切图 + 一致性规范化 + 图集打包工具。

功能：
1. 读取 art_src/rig2/manifest.json 里的设定表与部件槽位定义；
2. 外缘泛洪去纯白底（保护描边内高光/白牙/鞋带），自动抠除前发人脸透明窗，
   去边缘白边抗锯齿（反预乘墨线颜色 #141118）；
3. 服装部件自动清理底边外露的裸色土豆肚皮（使衣服可无缝叠加任意肤色）；
4. 以每个设定表内「光头身体」的宽度为基准统一缩放（标准 @2x 身体宽 148px，
   对应 384×384 逻辑骨骼空间），保证所有角色描边粗细与体型完全一致；
5. 自动货架装箱输出单张 <=512×512 的 @2x.webp 与 @1x.webp 图集 + rig2.json，
   以及可选校验拼图（棋盘底检验零白边）。

用法：
  python3 tools/rig2_cut.py [--manifest art_src/rig2/manifest.json] [--out art_src/rig2/out] [--preview preview_dir]
"""
import argparse, collections, json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / 'art_src' / 'rig2' / 'manifest.json'
DEFAULT_OUT = ROOT / 'art_src' / 'rig2' / 'out'

REF_BODY_W_2X = 148   # 标准化后 @2x 身体宽度（像素），在 384×384 逻辑画布中清晰适配 512×512 图集
INK_RGB = np.array([20.0, 17.0, 24.0], dtype=np.float32)


def flood_remove_white(im_rgb, seeds_extra=None, white_thr=226, chroma_thr=28):
    """从四边（及可选内部透明窗种子）泛洪扣除白底，并对 1-2px 边缘做反白边墨线柔化。"""
    a = np.asarray(im_rgb.convert('RGB'), dtype=np.uint8)
    h, w, _ = a.shape
    mn = a.min(axis=2)
    mx = a.max(axis=2)
    is_white = (mn >= white_thr) & ((mx - mn) <= chroma_thr)

    bg = np.zeros((h, w), dtype=np.uint8)
    q = collections.deque()

    def seed(y, x):
        if 0 <= y < h and 0 <= x < w and not bg[y, x] and is_white[y, x]:
            bg[y, x] = 1
            q.append((y, x))

    for x in range(w):
        seed(0, x)
        seed(h - 1, x)
    for y in range(h):
        seed(y, 0)
        seed(y, w - 1)
    if seeds_extra:
        for sy, sx in seeds_extra:
            # 在种子点附近找一个白色像素起步
            for dy in range(-12, 13, 2):
                for dx in range(-12, 13, 2):
                    seed(sy + dy, sx + dx)

    while q:
        cy, cx = q.popleft()
        if cy > 0 and not bg[cy - 1, cx] and is_white[cy - 1, cx]:
            bg[cy - 1, cx] = 1; q.append((cy - 1, cx))
        if cy + 1 < h and not bg[cy + 1, cx] and is_white[cy + 1, cx]:
            bg[cy + 1, cx] = 1; q.append((cy + 1, cx))
        if cx > 0 and not bg[cy, cx - 1] and is_white[cy, cx - 1]:
            bg[cy, cx - 1] = 1; q.append((cy, cx - 1))
        if cx + 1 < w and not bg[cy, cx + 1] and is_white[cy, cx + 1]:
            bg[cy, cx + 1] = 1; q.append((cy, cx + 1))

    # 扩张 2px 寻找与透明背景相邻的 JPEG 抗锯齿过渡像素（消除白边晕）
    def dilate1(m):
        out = m.copy()
        out[1:, :] |= m[:-1, :]
        out[:-1, :] |= m[1:, :]
        out[:, 1:] |= m[:, :-1]
        out[:, :-1] |= m[:, 1:]
        return out

    bg_d1 = dilate1(bg)
    bg_d2 = dilate1(bg_d1)
    edge1 = (bg == 0) & (bg_d1 == 1)
    edge2 = (bg == 0) & (bg_d2 == 1) & (~edge1)

    rgb = a.astype(np.float32)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    sat = (mx.astype(np.float32) - mn.astype(np.float32))
    alpha = np.where(bg == 1, 0.0, 255.0).astype(np.float32)

    # edge1（紧贴白底的灰白过渡像素）：按亮度反算透明度，并把颜色拉向黑描边色
    e1_gray = edge1 & (sat < 42) & (lum > 75)
    a_e1 = np.clip((242.0 - lum) / 185.0, 0.0, 1.0) * 255.0
    alpha = np.where(e1_gray, a_e1, alpha)
    # 去白底混合：C_fg = (C - (1-a)*255) / max(a, 0.15)，但偏灰的直接归墨线色
    for c in range(3):
        rgb[..., c] = np.where(e1_gray, INK_RGB[c], rgb[..., c])

    # edge2（第二圈轻微发白像素）
    e2_gray = edge2 & (sat < 36) & (lum > 150)
    a_e2 = np.clip((245.0 - lum) / 110.0, 0.0, 1.0) * 255.0
    alpha = np.where(e2_gray, a_e2, alpha)
    for c in range(3):
        rgb[..., c] = np.where(e2_gray, INK_RGB[c], rgb[..., c])

    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)]).astype(np.uint8)
    im = Image.fromarray(out, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
    return im.crop(bb) if bb else im


def trim_clothes_belly(im_rgba):
    """清理上衣设定图下摆下方外露的裸色土豆肚皮（及下方外弧黑边），绝不误伤橙色拉链等衣服彩色细节。"""
    a = np.asarray(im_rgba).copy()
    h, w, _ = a.shape
    rgb = a[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    alp = a[..., 3]
    # 精准匹配土豆肤色（#E3AE72 / #C88C4E：高亮度暖棕，B 通道在 55..145，G/R 在 0.62..0.84；排除高饱和橙色 B<50）
    y_start = int(h * 0.72)
    skin = np.zeros((h, w), dtype=bool)
    skin[y_start:] = (
        (alp[y_start:] > 120)
        & (r[y_start:] > 155) & (r[y_start:] < 245)
        & (g[y_start:] > 105) & (g[y_start:] < 205)
        & (b[y_start:] > 52) & (b[y_start:] < 150)
        & ((r[y_start:] - b[y_start:]) > 45)
        & ((g[y_start:] / np.maximum(1.0, r[y_start:])) > 0.60)
        & ((g[y_start:] / np.maximum(1.0, r[y_start:])) < 0.86)
    )
    if skin.sum() < 150:
        return im_rgba

    # 只取位于水平中段且面积最大的底部肚皮连通域（避免碰任何衣身小装饰）
    vis = np.zeros((h, w), dtype=np.uint8)
    best_comp = []
    for y in range(y_start, h):
        for x in range(w):
            if skin[y, x] and not vis[y, x]:
                q = collections.deque([(y, x)])
                vis[y, x] = 1
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if y_start <= ny < h and 0 <= nx < w and skin[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = 1
                            q.append((ny, nx))
                if len(pts) > len(best_comp):
                    best_comp = pts
    if len(best_comp) < 150:
        return im_rgba

    belly = np.zeros((h, w), dtype=bool)
    for cy, cx in best_comp:
        belly[cy, cx] = True

    # 记录肚皮每一列最顶行 y_top；在肚皮列区间内（左右各扩 8px 清理外弧黑边角）把 y_top 及以下全部清空
    col_top = {}
    for cy, cx in best_comp:
        if cx not in col_top or cy < col_top[cx]:
            col_top[cx] = cy
    xs_sorted = sorted(col_top.keys())
    x_min, x_max = xs_sorted[0], xs_sorted[-1]
    for x in range(max(0, x_min - 10), min(w, x_max + 11)):
        # 边缘外扩列用端点高度
        ref_x = min(max(x, x_min), x_max)
        if ref_x in col_top:
            y0 = col_top[ref_x]
        else:
            y0 = min(col_top.values())
        # 仅清除紧邻的半棕抗锯齿，不越过深黑下摆边线
        while y0 > y_start and alp[y0 - 1, x] > 40:
            rr, gg, bb = r[y0 - 1, x], g[y0 - 1, x], b[y0 - 1, x]
            if rr > 125 and bb > 45 and (rr - bb) > 35:
                y0 -= 1
            else:
                break
        a[y0:, x, 3] = 0

    im = Image.fromarray(a, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
    return im.crop(bb) if bb else im


def open_hair_chin_bridge(im_rgba, y_frac=0.72, x_lo=0.28, x_hi=0.72):
    """清除前发人脸窗底部的闭合暗棕桥接弧，让左右两绺前发自然垂在衣领两侧不遮挡衣服。"""
    a = np.asarray(im_rgba).copy()
    h, w, _ = a.shape
    y0 = int(h * y_frac)
    x0 = int(w * x_lo)
    x1 = int(w * x_hi)
    a[y0:, x0:x1, 3] = 0
    im = Image.fromarray(a, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
    return im.crop(bb) if bb else im


def shelf_pack(items, max_size=512, pad=4):
    """按高度降序货架装箱，返回 (atlas_w, atlas_h, rects_dict)。"""
    # items: list of (name, PIL.Image)
    ordered = sorted(items, key=lambda kv: (-kv[1].height, -kv[1].width))
    # 尝试最小可行宽度（256 -> 384 -> 512）
    for target_w in (256, 384, 512):
        if target_w > max_size:
            continue
        x, y, row_h = pad, pad, 0
        rects = {}
        ok = True
        for name, im in ordered:
            w, h = im.size
            if w + pad * 2 > target_w:
                ok = False; break
            if x + w + pad > target_w:
                x = pad
                y += row_h + pad
                row_h = 0
            if y + h + pad > max_size:
                ok = False; break
            rects[name] = (x, y, w, h)
            x += w + pad
            if h > row_h:
                row_h = h
        if ok:
            total_h = y + row_h + pad
            # 向上取整到 16 的倍数（且为偶数，确保 @1x 精确折半）
            ah = ((total_h + 15) // 16) * 16
            ah = min(max_size, max(64, ah))
            return target_w, ah, rects
    raise RuntimeError(f'部件过多，无法装入 {max_size}x{max_size} 图集')


def make_checker(w, h, tile=16):
    ys = (np.arange(h) // tile)[:, None]
    xs = (np.arange(w) // tile)[None, :]
    c = np.where(((xs + ys) & 1) == 0, 210, 175).astype(np.uint8)
    rgb = np.stack([c, c, c], axis=-1)
    return Image.fromarray(rgb, 'RGB').convert('RGBA')


def cut_sheet(cfg, base_dir, out_dir, preview_dir=None):
    cid = cfg['id']
    raw_path = base_dir / cfg['raw']
    if not raw_path.is_file():
        raise FileNotFoundError(f'缺少原图：{raw_path}')
    raw = Image.open(raw_path).convert('RGB')

    # 1. 先切身体，用来确定本张设定表的归一化缩放比例
    body_box = cfg['parts']['body']['crop']
    body_raw = flood_remove_white(raw.crop(body_box))
    scale = REF_BODY_W_2X / float(body_raw.width)

    cut_2x = {}
    meta_parts = {}
    for pname, pcfg in cfg['parts'].items():
        box = pcfg['crop']
        crop_im = raw.crop(box)
        seeds = None
        if pcfg.get('hollow_center'):
            cw, ch = crop_im.size
            cx = int(cw * pcfg.get('hollow_x', 0.5))
            cy = int(ch * pcfg.get('hollow_y', 0.55))
            seeds = [(cy, cx)]
        part_im = flood_remove_white(
            crop_im,
            seeds_extra=seeds,
            white_thr=pcfg.get('white_thr', 226),
            chroma_thr=pcfg.get('chroma_thr', 28),
        )
        if pcfg.get('trim_belly'):
            part_im = trim_clothes_belly(part_im)
        if pcfg.get('open_chin_bridge'):
            part_im = open_hair_chin_bridge(part_im, pcfg.get('chin_y', 0.72), pcfg.get('chin_x0', 0.28), pcfg.get('chin_x1', 0.72))

        # 归一化缩放（可选微调系数 mul）
        s = scale * float(pcfg.get('mul', 1.0))
        nw = max(4, int(round(part_im.width * s)))
        nh = max(4, int(round(part_im.height * s)))
        # 保证偶数像素，@1x 折半无模糊偏移
        nw = max(4, (nw + 1) & ~1)
        nh = max(4, (nh + 1) & ~1)
        part_2x = part_im.resize((nw, nh), Image.LANCZOS)
        cut_2x[pname] = part_2x
        meta_parts[pname] = {
            'layer': pcfg['layer'],
            'anchor': pcfg.get('anchor', [0.5, 0.5]),
            'offset': pcfg.get('offset', [0, 0]),
            'w': nw,
            'h': nh,
        }

    # 2. 打包 @2x 与 @1x 图集
    aw, ah, rects = shelf_pack(list(cut_2x.items()), max_size=512, pad=4)
    atlas_2x = Image.new('RGBA', (aw, ah), (0, 0, 0, 0))
    frames = {}
    for pname, (rx, ry, rw, rh) in rects.items():
        atlas_2x.alpha_composite(cut_2x[pname], (rx, ry))
        frames[pname] = {
            'x': rx, 'y': ry, 'w': rw, 'h': rh,
            **meta_parts[pname],
        }

    c_out = out_dir / cid
    c_out.mkdir(parents=True, exist_ok=True)
    atlas_2x.save(c_out / 'atlas_2x.webp', 'WEBP', quality=90, method=6)
    atlas_1x = atlas_2x.resize((aw // 2, ah // 2), Image.LANCZOS)
    atlas_1x.save(c_out / 'atlas_1x.webp', 'WEBP', quality=88, method=6)

    rig_json = {
        'id': cid,
        'kind': cfg.get('kind', 'hero'),
        'name': cfg.get('name', cid),
        'rigSpace': 240,
        'scale2x': 2,
        'refBodyW': REF_BODY_W_2X,
        'oneArm': bool(cfg.get('oneArm', False)),
        'atlas': {'w': aw, 'h': ah, '2x': 'atlas_2x.webp', '1x': 'atlas_1x.webp'},
        'layersOrder': [
            'back', 'hair_back', 'body', 'foot_l', 'foot_r',
            'clothes', 'face', 'face_acc', 'hair_front', 'head_acc', 'hands'
        ],
        'frames': frames,
    }
    (c_out / 'rig2.json').write_text(json.dumps(rig_json, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    if preview_dir:
        preview_dir.mkdir(parents=True, exist_ok=True)
        chk = make_checker(aw, ah, tile=16)
        chk.alpha_composite(atlas_2x, (0, 0))
        # 画红色淡框与标签方便人工核验每个切件无白边
        dr = ImageDraw.Draw(chk)
        for pname, f in frames.items():
            dr.rectangle([f['x'], f['y'], f['x'] + f['w'] - 1, f['y'] + f['h'] - 1], outline=(239, 68, 68, 160), width=1)
        chk.convert('RGB').save(preview_dir / f'{cid}_atlas_check.jpg', 'JPEG', quality=90)

    kb2 = (c_out / 'atlas_2x.webp').stat().st_size / 1024.0
    kb1 = (c_out / 'atlas_1x.webp').stat().st_size / 1024.0
    print(f'[rig2_cut] {cid:10s} | {len(frames):2d} parts | atlas {aw}x{ah} | @2x={kb2:.1f}KB @1x={kb1:.1f}KB | scale={scale:.3f}')
    return rig_json


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifest', default=str(DEFAULT_MANIFEST))
    ap.add_argument('--out', default=str(DEFAULT_OUT))
    ap.add_argument('--preview', default='')
    ap.add_argument('--only', default='', help='只切指定角色 ID（逗号分隔）')
    a = ap.parse_args()

    mpath = pathlib.Path(a.manifest)
    manifest = json.loads(mpath.read_text(encoding='utf-8'))
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_dir = pathlib.Path(a.preview) if a.preview else None
    only = {s.strip() for s in a.only.split(',') if s.strip()} if a.only else None

    total = 0
    for cfg in manifest['sheets']:
        if only and cfg['id'] not in only:
            continue
        cut_sheet(cfg, mpath.parent, out_dir, prev_dir)
        total += 1
    print(f'[rig2_cut] DONE: {total} sheet(s) -> {out_dir}')


if __name__ == '__main__':
    main()
