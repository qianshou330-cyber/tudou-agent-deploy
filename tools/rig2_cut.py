#!/usr/bin/env python3
"""[RIG2] 9 层部件角色拆分设定表自动切图 + 统一身体模板贴身配准 + 一致性规范化 + 图集打包工具。

功能：
1. 读取 art_src/rig2/manifest.json 里的设定表与部件槽位定义；
2. 外缘泛洪去纯白底（保护描边内高光/白牙/鞋带），自动抠除前发人脸透明窗，
   去边缘白边抗锯齿（反预乘墨线颜色 #141118）；
3. 支持 body_from（如 "shared_base"）：所有特工共用同一份规范化光头土豆身体，保证全员体型、描边与换装 100% 一致；
4. 支持两档服装贴身管线：
   - 模板重绘提取（source + fit="template"）：从直接画在统一身体模板上的服装图中精确配准、
     拓扑剥离裸露的头部/底肚/袖口土豆肤色（自动保护衣身内部徽章），清除头部与底部多余轮廓线，
     下摆与腰身严格贴合身体轮廓并共享身体描边（允许短袖按 allow_sleeves 保留肩侧小袖口）；
   - 自动逐行贴身（fit="body"）：对独立平铺衣服按身体轮廓逐行形变 + 蒙版裁切 + 共享描边；
5. 以每个设定表内「光头身体」的宽度为基准统一缩放（标准 @2x 身体宽 148px，rigSpace=240）；
6. 自动货架装箱输出单张 <=512×512 的 @2x.webp 与 @1x.webp 图集 + rig2.json + 校验拼图。

用法：
  python3 tools/rig2_cut.py [--manifest art_src/rig2/manifest.json] [--out art_src/rig2/out] [--preview preview_dir]
"""
import argparse, collections, json, math, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / 'art_src' / 'rig2' / 'manifest.json'
DEFAULT_OUT = ROOT / 'art_src' / 'rig2' / 'out'

REF_BODY_W_2X = 148   # 标准化后 @2x 身体宽度（像素）
INK_RGB = np.array([20.0, 17.0, 24.0], dtype=np.float32)


def dilate_mask(m, steps=1):
    out = m.copy()
    for _ in range(steps):
        nxt = out.copy()
        nxt[1:, :] |= out[:-1, :]
        nxt[:-1, :] |= out[1:, :]
        nxt[:, 1:] |= out[:, :-1]
        nxt[:, :-1] |= out[:, 1:]
        out = nxt
    return out


def erode_mask(m, steps=1):
    out = m.copy()
    for _ in range(steps):
        nxt = out.copy()
        nxt[1:, :] &= out[:-1, :]
        nxt[:-1, :] &= out[1:, :]
        nxt[:, 1:] &= out[:, :-1]
        nxt[:, :-1] &= out[:, 1:]
        out = nxt
    return out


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

    bg_b = bg == 1
    bg_d1 = dilate_mask(bg_b, 1)
    bg_d2 = dilate_mask(bg_d1, 1)
    edge1 = (~bg_b) & bg_d1
    edge2 = (~bg_b) & bg_d2 & (~edge1)

    rgb = a.astype(np.float32)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    sat = (mx.astype(np.float32) - mn.astype(np.float32))
    alpha = np.where(bg_b, 0.0, 255.0).astype(np.float32)

    e1_gray = edge1 & (sat < 42) & (lum > 75)
    a_e1 = np.clip((242.0 - lum) / 185.0, 0.0, 1.0) * 255.0
    alpha = np.where(e1_gray, a_e1, alpha)
    for c in range(3):
        rgb[..., c] = np.where(e1_gray, INK_RGB[c], rgb[..., c])

    e2_gray = edge2 & (sat < 36) & (lum > 150)
    a_e2 = np.clip((245.0 - lum) / 110.0, 0.0, 1.0) * 255.0
    alpha = np.where(e2_gray, a_e2, alpha)
    for c in range(3):
        rgb[..., c] = np.where(e2_gray, INK_RGB[c], rgb[..., c])

    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)]).astype(np.uint8)
    im = Image.fromarray(out, 'RGBA')
    bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
    return im.crop(bb) if bb else im


def is_potato_skin_mask(rgba_arr):
    """精准匹配土豆暖棕肤色（含顶部雀斑与底部阴影色），不误伤高饱和橙拉链/红色/深蓝/白色布料。"""
    rgb = rgba_arr[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    alp = rgba_arr[..., 3]
    gr = g / np.maximum(1.0, r)
    br = b / np.maximum(1.0, r)
    # 主肤色 + 底部阴影暖棕 + 额头小斑点（暖黄褐：R>G>B，排除高饱和亮橙 R>205 & B<46 & G/R<0.60，排除深红 G/R<0.52）
    not_bright_orange = ~((r > 200) & (b < 46) & (gr < 0.62))
    return (
        (alp > 90)
        & (r > 130) & (r < 248)
        & (g > 82) & (g < 212)
        & (b > 28) & (b < 155)
        & (r > g + 16) & (g > b + 12)
        & ((r - b) > 42)
        & (gr >= 0.54) & (gr <= 0.87)
        & (br >= 0.16) & (br <= 0.65)
        & not_bright_orange
    )


def trim_clothes_belly(im_rgba):
    """旧版兜底：清理独立上衣下摆下方外露的裸色土豆肚皮。"""
    a = np.asarray(im_rgba).copy()
    h, w, _ = a.shape
    rgb = a[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    alp = a[..., 3]
    y_start = int(h * 0.72)
    skin = np.zeros((h, w), dtype=bool)
    skin[y_start:] = is_potato_skin_mask(a[y_start:])
    if skin.sum() < 150:
        return im_rgba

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

    col_top = {}
    for cy, cx in best_comp:
        if cx not in col_top or cy < col_top[cx]:
            col_top[cx] = cy
    xs_sorted = sorted(col_top.keys())
    x_min, x_max = xs_sorted[0], xs_sorted[-1]
    for x in range(max(0, x_min - 10), min(w, x_max + 11)):
        ref_x = min(max(x, x_min), x_max)
        y0 = col_top.get(ref_x, min(col_top.values()))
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


def _measure_body_span(mask, y_lo_frac, y_hi_frac):
    """测量二值轮廓在给定相对高度区间内的平均宽度与中心 X。"""
    h, w = mask.shape
    rows = np.where(mask.any(axis=1))[0]
    if len(rows) < 4:
        return float(w), w / 2.0, 0, h - 1
    y0, y1 = int(rows[0]), int(rows[-1])
    bh = max(1, y1 - y0)
    ya = int(y0 + bh * y_lo_frac)
    yb = int(y0 + bh * y_hi_frac)
    widths, centers = [], []
    for y in range(ya, yb + 1):
        xs = np.where(mask[y])[0]
        if len(xs) >= 8:
            widths.append(xs[-1] - xs[0] + 1)
            centers.append((xs[0] + xs[-1]) * 0.5)
    if not widths:
        return float(w), w / 2.0, y0, y1
    return float(np.median(widths)), float(np.median(centers)), y0, y1


def extract_clothes_from_template(tpl_rgb, body_2x, pcfg):
    """[Option B] 从直接画在统一土豆身体模板上的服装图中精确提取贴身服装层：
    - 按头部与底部肚皮轮廓配准到 body_2x（允许肩侧短袖向外自然伸出）；
    - 仅剥离触及额头、底肚或外轮廓袖口的裸露肤色（保护胸口土豆徽章等内部图案）；
    - 清除裸头顶与裸底肚的黑色轮廓线，保留衣服完整描边；
    - 腰腹与下摆严格裁切到 body_2x 内并共享身体描边，确保下摆不掉出身体、换肤零穿帮；
    - 返回 (clothes_2x_img, anchor, offset) 使 clothes 与 body 0.0px 对齐。
    """
    raw_fg = flood_remove_white(
        tpl_rgb,
        white_thr=pcfg.get('white_thr', 226),
        chroma_thr=pcfg.get('chroma_thr', 28),
    )
    rf = np.asarray(raw_fg)
    rmask = rf[..., 3] > 128

    B = np.asarray(body_2x.convert('RGBA'))
    bh, bw = B.shape[:2]
    bmask = B[..., 3] > 128

    # 1. 利用上下裸露区域（额头 0.14..0.34 与 下腹 0.80..0.95）配准宽高与中心（避开肩侧短袖）
    rw_head, rcx_h, ry0, ry1 = _measure_body_span(rmask, 0.14, 0.34)
    rw_bot, rcx_b, _, _ = _measure_body_span(rmask, 0.80, 0.94)
    bw_head, bcx_h, by0, by1 = _measure_body_span(bmask, 0.14, 0.34)
    bw_bot, bcx_b, _, _ = _measure_body_span(bmask, 0.80, 0.94)

    rh_body = max(1.0, float(ry1 - ry0 + 1))
    bh_body = max(1.0, float(by1 - by0 + 1))
    sy = bh_body / rh_body
    sx_h = bw_head / max(1.0, rw_head)
    sx_b = bw_bot / max(1.0, rw_bot)
    sx = 0.5 * (sx_h + sx_b)
    # 防止极端长宽比扭曲：限制 sx/sy 差异在 ±14% 内
    sx = max(sy * 0.86, min(sy * 1.14, sx))

    scaled_w = max(8, int(round(raw_fg.width * sx)))
    scaled_h = max(8, int(round(raw_fg.height * sy)))
    rs_im = raw_fg.resize((scaled_w, scaled_h), Image.LANCZOS)

    PAD = 24
    cw = bw + PAD * 2
    ch = bh + PAD * 2
    canvas = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    rcx = 0.5 * (rcx_h + rcx_b) * sx
    bcx = 0.5 * (bcx_h + bcx_b)
    px0 = int(round(PAD + bcx - rcx))
    py0 = int(round(PAD + by0 - ry0 * sy))
    canvas.alpha_composite(rs_im, (px0, py0))

    arr = np.asarray(canvas).copy()
    body_pad = np.zeros((ch, cw, 4), dtype=np.uint8)
    body_pad[PAD:PAD + bh, PAD:PAD + bw] = B
    bp_mask = body_pad[..., 3] > 128

    # 2. 拓扑剥离裸露土豆肤色（只删触及头区/底肚区/外轮廓袖口区的肤色连通域，保护胸口徽章！）
    skin = is_potato_skin_mask(arr)
    # 允许可选指定不参与衣服的纯肤色扩展（如雀斑偏暗褐色）
    rgb = arr[..., :3].astype(np.float32)
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # 在额头顶部区域（y < PAD + bh*0.42）里的雀斑点与暖棕阴影直接并入肤色种子
    y_grid = np.arange(ch)[:, None]
    head_zone = (y_grid < PAD + int(bh * pcfg.get('head_cut', 0.44))) & (arr[..., 3] > 80)
    belly_zone = (y_grid > PAD + int(bh * pcfg.get('belly_cut', 0.80))) & (arr[..., 3] > 80)
    body_inner_er = erode_mask(bp_mask, 11)
    body_rim = bp_mask & (~body_inner_er)
    armhole_zone = body_rim & (y_grid >= PAD + int(bh * 0.42)) & (y_grid <= PAD + int(bh * 0.80))

    # 在纯头顶区里把略深雀斑（非黑描边、暖色）也标为 skin，避免残留小点
    freckle = head_zone & (lum > 75) & (rgb[..., 0] > rgb[..., 2] + 18)
    skin_all = skin | freckle

    outside_zone = (~bp_mask) & (arr[..., 3] > 80)
    seed_mask = skin_all & (head_zone | belly_zone | armhole_zone | outside_zone)
    rm_skin = np.zeros((ch, cw), dtype=bool)
    q = collections.deque()
    sy_idx, sx_idx = np.where(seed_mask)
    for yy, xx in zip(sy_idx.tolist(), sx_idx.tolist()):
        rm_skin[yy, xx] = True
        q.append((yy, xx))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < ch and 0 <= nx < cw and skin_all[ny, nx] and not rm_skin[ny, nx]:
                rm_skin[ny, nx] = True
                q.append((ny, nx))

    # 同时清掉紧贴被删肤色的 1px 暖棕抗锯齿边（保留深黑描边 lum < 85）
    rm_d1 = dilate_mask(rm_skin, 1)
    tan_aa = rm_d1 & (~rm_skin) & (arr[..., 3] > 0) & (lum >= 85) & (rgb[..., 0] > rgb[..., 2] + 14)
    arr[rm_skin | tan_aa, 3] = 0

    # 3. 区分「衣服布料」与「黑色描边」：凡是不贴近衣服布料的孤立黑线（裸头顶拱线、裸底肚底弧）一律清除
    remain = arr[..., 3] > 60
    # 黑色描边定义为低亮度低饱和像素；深蓝/深炭黑布料仍保留（炭黑背心亮度约 38..68，描边 < 30 且外围紧贴裸头/裸底肚）
    # 更稳健的判定：非纯墨线的像素 OR 位于 [neck_min, hem_max] 内部的有色/中等深灰布料
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    is_pure_ink = (lum < 34) & (sat < 22)
    # 头部与底肚纯裸区的孤立黑线：头顶区（y < PAD + bh*0.40）和底肚最底缘（触及 rm_skin 底部以下）不应存在任何衣服
    clothes_core = remain & (~is_pure_ink)
    # 防止头顶极边缘有半像素暖灰残留被当成衣服核心：只在 [0.34*bh, 0.94*bh] 内算衣服核心
    clothes_core &= (y_grid >= PAD + int(bh * 0.34)) & (y_grid <= PAD + int(bh * 0.95))
    # 去掉面积极小的噪点连通域（< 18px）
    vis = np.zeros((ch, cw), dtype=np.uint8)
    clean_core = np.zeros((ch, cw), dtype=bool)
    cy_i, cx_i = np.where(clothes_core)
    for yy, xx in zip(cy_i.tolist(), cx_i.tolist()):
        if vis[yy, xx]:
            continue
        qq = collections.deque([(yy, xx)])
        vis[yy, xx] = 1
        pts = []
        while qq:
            py, px = qq.popleft()
            pts.append((py, px))
            for ny, nx in ((py - 1, px), (py + 1, px), (py, px - 1), (py, px + 1)):
                if 0 <= ny < ch and 0 <= nx < cw and clothes_core[ny, nx] and not vis[ny, nx]:
                    vis[ny, nx] = 1
                    qq.append((ny, nx))
        if len(pts) >= 18:
            for py, px in pts:
                clean_core[py, px] = True

    # 允许衣服核心向外扩张 7px 保留完整粗黑描边（含领口/下摆/袖口黑边），其外孤立黑弧全清
    keep_zone = dilate_mask(clean_core, 7)
    arr[~keep_zone, 3] = 0

    # 4. 轮廓安全裁切 + 共享身体描边
    allow_sleeves = bool(pcfg.get('allow_sleeves', False))
    max_sleeve_px = int(pcfg.get('max_sleeve_px', 14))
    if allow_sleeves:
        # 仅肩袖高度带（0.38..0.68）允许袖口适度伸出身体，其余腰腹与底部 100% 裁切在身体内
        sleeve_band = (y_grid >= PAD + int(bh * 0.38)) & (y_grid <= PAD + int(bh * 0.68))
        allowed_mask = bp_mask | (dilate_mask(bp_mask, max_sleeve_px) & sleeve_band)
    else:
        allowed_mask = bp_mask
    arr[~allowed_mask, 3] = 0

    # 下半身外轮廓与身体共享同一条黑边（消除双线打架）
    b_lum = 0.299 * body_pad[..., 0].astype(np.float32) + 0.587 * body_pad[..., 1].astype(np.float32) + 0.114 * body_pad[..., 2].astype(np.float32)
    b_ink_ring = bp_mask & (~erode_mask(bp_mask, 7)) & (b_lum < 80)
    near_cloth = dilate_mask(clean_core, 4) & (y_grid >= PAD + int(bh * 0.58))
    snap_ring = b_ink_ring & near_cloth
    arr[snap_ring, :3] = body_pad[snap_ring, :3]
    arr[snap_ring, 3] = np.maximum(arr[snap_ring, 3], body_pad[snap_ring, 3])

    # 5. 紧裁切并严格对齐到偶数像素，反算相对 body(anchor=[0.5,0.52], offset=[0,0]) 的精确 offset
    out_im = Image.fromarray(arr, 'RGBA')
    bb = out_im.getchannel('A').point(lambda v: 255 if v > 16 else 0).getbbox()
    if not bb:
        raise RuntimeError('extract_clothes_from_template 提取结果为空！请检查服装模板图与参数')
    x0, y0, x1, y1 = bb
    # 扩成偶数尺寸，避免 @1x 折半错位
    w0, h0 = x1 - x0, y1 - y0
    if w0 % 2 == 1:
        if x1 < cw: x1 += 1
        else: x0 = max(0, x0 - 1)
    if h0 % 2 == 1:
        if y1 < ch: y1 += 1
        else: y0 = max(0, y0 - 1)
    cropped = out_im.crop((x0, y0, x1, y1))
    nw, nh = cropped.size

    # body 在 canvas 上的锚点世界位置：(PAD + 0.5*bw, PAD + 0.52*bh) -> 对应角色逻辑坐标 (0, 0)
    body_ax = PAD + 0.5 * bw
    body_ay = PAD + 0.52 * bh
    # cropped 锚点取 [0.5, 0.5] 时其锚点在 canvas 上的位置：(x0 + 0.5*nw, y0 + 0.5*nh)
    off_x = round((x0 + 0.5 * nw) - body_ax, 2)
    off_y = round((y0 + 0.5 * nh) - body_ay, 2)
    return cropped, [0.5, 0.5], [off_x, off_y]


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
    ordered = sorted(items, key=lambda kv: (-kv[1].height, -kv[1].width))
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


def cut_sheet(cfg, base_dir, out_dir, preview_dir=None, shared_bodies=None):
    cid = cfg['id']
    raw_path = base_dir / cfg['raw']
    if not raw_path.is_file():
        raise FileNotFoundError(f'缺少原图：{raw_path}')
    raw = Image.open(raw_path).convert('RGB')

    # 1. 计算本张设定表的归一化缩放比例
    if 'body' in cfg['parts'] and 'crop' in cfg['parts']['body']:
        body_raw = flood_remove_white(raw.crop(cfg['parts']['body']['crop']))
        scale = REF_BODY_W_2X / float(body_raw.width)
    else:
        scale = float(cfg.get('sheetScale', 0.45))

    # 确定规范化后的身体图（若指定 body_from，则所有特工 100% 共用共享光头身体！）
    body_from = cfg.get('body_from')
    canonical_body = None
    if body_from and shared_bodies and body_from in shared_bodies:
        canonical_body = shared_bodies[body_from]

    cut_2x = {}
    meta_parts = {}

    # 若未在 parts 里显式配置 body，但配置了 body_from（非 overlay），自动注入共享身体
    parts_items = list(cfg['parts'].items())
    if canonical_body is not None and 'body' not in cfg['parts'] and cfg.get('kind') != 'overlay':
        parts_items.insert(0, ('body', {'layer': 'body', 'anchor': [0.5, 0.52], 'offset': [0, 0]}))

    # 先确保 body 已就绪，便于 clothes_tpl 与之配准
    for pname, pcfg in parts_items:
        if pname != 'body':
            continue
        if canonical_body is not None:
            part_2x = canonical_body.copy()
            nw, nh = part_2x.size
        else:
            part_im = flood_remove_white(
                raw.crop(pcfg['crop']),
                white_thr=pcfg.get('white_thr', 226),
                chroma_thr=pcfg.get('chroma_thr', 28),
            )
            s = scale * float(pcfg.get('mul', 1.0))
            nw = max(4, (int(round(part_im.width * s)) + 1) & ~1)
            nh = max(4, (int(round(part_im.height * s)) + 1) & ~1)
            part_2x = part_im.resize((nw, nh), Image.LANCZOS)
        cut_2x['body'] = part_2x
        meta_parts['body'] = {
            'layer': pcfg['layer'],
            'anchor': pcfg.get('anchor', [0.5, 0.52]),
            'offset': pcfg.get('offset', [0, 0]),
            'w': nw,
            'h': nh,
        }
        if shared_bodies is not None and cid not in shared_bodies:
            shared_bodies[cid] = part_2x

    body_ref_im = cut_2x.get('body') or canonical_body

    # 处理其余部件
    for pname, pcfg in parts_items:
        if pname == 'body':
            continue

        # 模板贴身服装提取管线（Option B）
        if pcfg.get('fit') == 'template' and pcfg.get('source'):
            if body_ref_im is None:
                raise RuntimeError(f'{cid}.{pname}: fit=template 需要 body 基准')
            src_p = base_dir / pcfg['source']
            if not src_p.is_file():
                raise FileNotFoundError(f'缺少服装模板图：{src_p}')
            tpl_rgb = Image.open(src_p).convert('RGB')
            if 'crop' in pcfg:
                tpl_rgb = tpl_rgb.crop(pcfg['crop'])
            part_2x, auto_anc, auto_off = extract_clothes_from_template(tpl_rgb, body_ref_im, pcfg)
            nw, nh = part_2x.size
            dx, dy = pcfg.get('nudge', [0, 0])
            cut_2x[pname] = part_2x
            meta_parts[pname] = {
                'layer': pcfg['layer'],
                'anchor': auto_anc,
                'offset': [round(auto_off[0] + dx, 2), round(auto_off[1] + dy, 2)],
                'w': nw,
                'h': nh,
                'allowSleeves': bool(pcfg.get('allow_sleeves', False)),
            }
            continue

        # 支持从独立外部文件切部件
        src_img = Image.open(base_dir / pcfg['source']).convert('RGB') if pcfg.get('source') else raw
        crop_im = src_img.crop(pcfg['crop']) if 'crop' in pcfg else src_img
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
        if pcfg.get('hollow_bottom_oval'):
            oa = np.asarray(part_im).copy()
            oh, ow = oa.shape[:2]
            yy, xx = np.ogrid[:oh, :ow]
            cx_o, cy_o = ow * 0.5, oh * float(pcfg.get('oval_cy', 0.78))
            rx_o, ry_o = ow * float(pcfg.get('oval_rx', 0.42)), oh * float(pcfg.get('oval_ry', 0.40))
            in_ov = (((xx - cx_o) / max(1.0, rx_o)) ** 2 + ((yy - cy_o) / max(1.0, ry_o)) ** 2) <= 1.0
            oa[in_ov, 3] = 0
            part_im = Image.fromarray(oa, 'RGBA')
            bb_o = part_im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
            if bb_o:
                part_im = part_im.crop(bb_o)
        if pcfg.get('open_chin_bridge'):
            part_im = open_hair_chin_bridge(part_im, pcfg.get('chin_y', 0.72), pcfg.get('chin_x0', 0.28), pcfg.get('chin_x1', 0.72))
        if pcfg.get('flip_x'):
            part_im = part_im.transpose(Image.FLIP_LEFT_RIGHT)

        s = (float(pcfg['abs_scale']) if 'abs_scale' in pcfg else scale) * float(pcfg.get('mul', 1.0))
        nw = max(4, (int(round(part_im.width * s)) + 1) & ~1)
        nh = max(4, (int(round(part_im.height * s)) + 1) & ~1)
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
        'squad': cfg.get('squad', ''),
        'defaultSkin': cfg.get('defaultSkin', 'normal'),
        'rigSpace': 240,
        'scale2x': 2,
        'refBodyW': REF_BODY_W_2X,
        'oneArm': bool(cfg.get('oneArm', False)),
        'atlas': {'w': aw, 'h': ah, '2x': 'atlas_2x.webp', '1x': 'atlas_1x.webp'},
        'layersOrder': [
            'back', 'hair_back', 'foot_l', 'foot_r', 'body',
            'clothes', 'face', 'face_acc', 'hair_front', 'head_acc', 'hands'
        ],
        'frames': frames,
    }
    (c_out / 'rig2.json').write_text(json.dumps(rig_json, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    if preview_dir:
        preview_dir.mkdir(parents=True, exist_ok=True)
        chk = make_checker(aw, ah, tile=16)
        chk.alpha_composite(atlas_2x, (0, 0))
        dr = ImageDraw.Draw(chk)
        for pname, f in frames.items():
            dr.rectangle([f['x'], f['y'], f['x'] + f['w'] - 1, f['y'] + f['h'] - 1], outline=(239, 68, 68, 160), width=1)
        chk.convert('RGB').save(preview_dir / f'{cid}_atlas_check.jpg', 'JPEG', quality=90)

    kb2 = (c_out / 'atlas_2x.webp').stat().st_size / 1024.0
    kb1 = (c_out / 'atlas_1x.webp').stat().st_size / 1024.0
    print(f'[rig2_cut] {cid:12s} | {len(frames):2d} parts | atlas {aw}x{ah} | @2x={kb2:.1f}KB @1x={kb1:.1f}KB | scale={scale:.3f}')
    return rig_json


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifest', default=str(DEFAULT_MANIFEST))
    ap.add_argument('--out', default=str(DEFAULT_OUT))
    ap.add_argument('--preview', default='')
    ap.add_argument('--only', default='', help='仅处理指定 id（逗号分隔），会自动先加载 shared_base')
    a = ap.parse_args()

    mpath = pathlib.Path(a.manifest)
    cfg_all = json.loads(mpath.read_text(encoding='utf-8'))
    base_dir = mpath.parent
    out_dir = pathlib.Path(a.out)
    prev_dir = pathlib.Path(a.preview) if a.preview else None

    only_set = set(x.strip() for x in a.only.split(',') if x.strip()) if a.only else None
    shared_bodies = {}
    # 总是先处理 kind=='shared' 的基准表，保证 shared_bodies 就绪
    sheets = sorted(cfg_all['sheets'], key=lambda s: (0 if s.get('kind') == 'shared' else 1))
    for sh in sheets:
        if only_set and sh.get('kind') != 'shared' and sh['id'] not in only_set:
            continue
        cut_sheet(sh, base_dir, out_dir, prev_dir, shared_bodies)


if __name__ == '__main__':
    main()
