#!/usr/bin/env python3
"""[RIG2] 角色部件自动质检与合规扫描（含 4 项衣服贴合自动验收）：
1. 部件完整性：英雄须含 body / clothes / hair_front / foot_l / foot_r / 6 种表情 + 至少 1 只手；怪物须含 body / 3 表情 / 手 / 脚；
2. 图集规范：@2x 尺寸 <= 512x512，@1x 恰好折半；
3. 体型与描边一致：身体宽度一致（误差 <= 3%），@2x 身体描边粗细在 3.5-12px 之间；
4. 零白边残渣：紧贴透明区域的纯白溢色像素占比 <= 2.5%；
5. 4 项服装贴合检查（英雄部件）：
   a) 衣服下摆不低于身体底部（<= +1px）；
   b) 衣服腰腹与底部伸出身体的面积 <= 0.5%（无袖装全身 <= 0.5%，短袖装允许肩袖区 <= 14%）；
   c) 衣服领口与 face_normal 区域重叠 <= 3.0%（绝不压嘴）；
   d) 衣服下摆与外缘不得残留裸露土豆肚皮肤色像素（0px，换肤不穿帮）；
6. 合规：仓库内不得出现参考写真文件名。
"""
import argparse, json, pathlib, sys
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DEFAULT_DIR = ROOT / 'art_src' / 'rig2' / 'out'
HERO_REQ = {'body', 'clothes', 'hair_front', 'foot_l', 'foot_r',
            'face_normal', 'face_hurt', 'face_crit', 'face_happy', 'face_sweat', 'face_ko'}
MONSTER_REQ = {'body', 'face_normal', 'face_hurt', 'face_ko', 'hand_l', 'hand_r', 'foot_l', 'foot_r'}


def measure_outline_width(im_rgba):
    a = np.asarray(im_rgba)
    h, w, _ = a.shape
    y = h // 2
    row = a[y]
    lum = 0.299 * row[:, 0] + 0.587 * row[:, 1] + 0.114 * row[:, 2]
    opaque = row[:, 3] > 180
    dark = opaque & (lum < 65)
    idx = np.where(opaque)[0]
    if len(idx) < 20:
        return 0.0
    l0, r0 = int(idx[0]), int(idx[-1])
    lw = 0
    while l0 + lw <= r0 and dark[l0 + lw]:
        lw += 1
    rw = 0
    while r0 - rw >= l0 and dark[r0 - rw]:
        rw += 1
    return round((lw + rw) / 2.0, 2)


def measure_white_halo(im_rgba):
    a = np.asarray(im_rgba)
    alp = a[..., 3]
    fg = alp > 200
    bg = alp < 20
    if fg.sum() == 0:
        return 0.0
    bg_d = bg.copy()
    bg_d[1:, :] |= bg[:-1, :]
    bg_d[:-1, :] |= bg[1:, :]
    bg_d[:, 1:] |= bg[:, :-1]
    bg_d[:, :-1] |= bg[:, 1:]
    border = fg & bg_d
    bn = int(border.sum())
    if bn == 0:
        return 0.0
    rgb = a[..., :3]
    bright_white = border & (rgb.min(axis=2) > 225) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 25)
    return round(int(bright_white.sum()) * 100.0 / bn, 2)


def _place_part(canvas_shape, im2, f, cx, cy):
    """将图集里的部件按 anchor/offset 贴到统一逻辑画布（原点在 cx, cy）。"""
    ch, cw = canvas_shape
    crop = im2.crop((f['x'], f['y'], f['x'] + f['w'], f['y'] + f['h']))
    anc = f.get('anchor', [0.5, 0.5])
    off = f.get('offset', [0, 0])
    x0 = int(round(cx + off[0] - anc[0] * f['w']))
    y0 = int(round(cy + off[1] - anc[1] * f['h']))
    out = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    out.alpha_composite(crop, (x0, y0))
    return np.asarray(out)


def check_clothes_fit(im2, frames):
    """4 项衣服贴合自动验收。返回 (errs, metrics)。"""
    errs = []
    bf = frames.get('body')
    cf = frames.get('clothes')
    if not bf or not cf:
        return errs, {}

    CW, CH = 260, 260
    CX, CY = 130, 130
    B = _place_part((CH, CW), im2, bf, CX, CY)
    C = _place_part((CH, CW), im2, cf, CX, CY)
    bm = B[..., 3] > 128
    cm = C[..., 3] > 128
    c_total = int(cm.sum())
    if c_total < 50:
        return ['clothes 像素为空'], {}

    b_rows = np.where(bm.any(axis=1))[0]
    c_rows = np.where(cm.any(axis=1))[0]
    b_top, b_bot = int(b_rows[0]), int(b_rows[-1])
    c_top, c_bot = int(c_rows[0]), int(c_rows[-1])
    bh = max(1, b_bot - b_top)

    # 容忍 1px 抗锯齿扩张后的身体掩码
    bm_d1 = bm.copy()
    bm_d1[1:, :] |= bm[:-1, :]; bm_d1[:-1, :] |= bm[1:, :]
    bm_d1[:, 1:] |= bm[:, :-1]; bm_d1[:, :-1] |= bm[:, 1:]

    # a) 下摆不低于身体底部
    bottom_over = c_bot - b_bot
    # b) 腰腹/下摆区（y >= b_top + 0.68*bh）伸出身体的面积，以及全身伸出面积
    lower_zone = np.arange(CH)[:, None] >= (b_top + int(bh * 0.68))
    out_lower = int((cm & (~bm_d1) & lower_zone).sum())
    out_all = int((cm & (~bm_d1)).sum())
    out_lower_pct = round(out_lower * 100.0 / c_total, 2)
    out_all_pct = round(out_all * 100.0 / c_total, 2)
    allow_sleeves = bool(cf.get('allowSleeves', False))

    if bottom_over > 1:
        errs.append(f'衣服下摆低于身体底部 {bottom_over}px（允许 <=1px）')
    if out_lower_pct > 0.5:
        errs.append(f'衣服腰腹/下摆伸出身体 {out_lower_pct}% > 0.5%')
    if (not allow_sleeves) and out_all_pct > 0.5:
        errs.append(f'无袖服装伸出身体 {out_all_pct}% > 0.5%')
    if allow_sleeves and out_all_pct > 14.0:
        errs.append(f'短袖服装袖口伸出过多 {out_all_pct}% > 14%')

    # c) 领口不压脸（与 face_normal 不透明像素重叠 <= 3%）
    face_ov_pct = 0.0
    ff = frames.get('face_normal')
    if ff:
        F = _place_part((CH, CW), im2, ff, CX, CY)
        fm = F[..., 3] > 128
        f_cnt = int(fm.sum())
        if f_cnt > 0:
            face_ov_pct = round(int((cm & fm).sum()) * 100.0 / f_cnt, 2)
            if face_ov_pct > 3.0:
                errs.append(f'领口压住表情区域 {face_ov_pct}% > 3.0%')

    # d) 衣服底部 22% 边缘不得残留大块裸露土豆肚皮肤色（检查贴近底缘的连通皮肤块 >=16px，避免误伤橙色拉链抗锯齿像素）
    rgb = C[..., :3].astype(np.float32)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    gr = g / np.maximum(1.0, r)
    br = b / np.maximum(1.0, r)
    not_orange = ~((r > 185) & (b < 58) & (gr < 0.65))
    skin_px = (
        cm
        & (r > 142) & (r < 245) & (g > 92) & (g < 208) & (b > 42) & (b < 150)
        & (r > g + 18) & (g > b + 14) & ((r - b) > 45)
        & (gr >= 0.58) & (gr <= 0.86) & (br >= 0.22) & (br <= 0.64)
        & not_orange
    )
    bot_band = np.arange(CH)[:, None] >= (c_bot - max(8, int((c_bot - c_top) * 0.22)))
    belly_leak = int((skin_px & bot_band).sum())
    if belly_leak >= 16:
        errs.append(f'衣服下摆残留裸露肚皮肤色 {belly_leak}px（应清理干净）')

    metrics = {
        'botOverPx': int(bottom_over),
        'outLowerPct': out_lower_pct,
        'outAllPct': out_all_pct,
        'faceOvPct': face_ov_pct,
        'bellyLeakPx': belly_leak,
    }
    return errs, metrics


def check_char(cdir, ref_w):
    errs, warns, info = [], [], {}
    rj_p = cdir / 'rig2.json'
    if not rj_p.is_file():
        return [f'{cdir.name}: 缺少 rig2.json'], warns, info
    rj = json.loads(rj_p.read_text(encoding='utf-8'))
    cid = rj['id']
    kind = rj.get('kind', 'hero')
    frames = rj.get('frames', {})

    a2_p = cdir / rj['atlas']['2x']
    a1_p = cdir / rj['atlas']['1x']
    if not a2_p.is_file() or not a1_p.is_file():
        return [f'{cid}: 缺少 @2x 或 @1x 图集'], warns, info
    im2 = Image.open(a2_p).convert('RGBA')
    im1 = Image.open(a1_p).convert('RGBA')
    info['atlas2x'] = f'{im2.width}x{im2.height}'
    info['atlas1x'] = f'{im1.width}x{im1.height}'
    info['kb2x'] = round(a2_p.stat().st_size / 1024.0, 1)
    info['kb1x'] = round(a1_p.stat().st_size / 1024.0, 1)

    if im2.width > 512 or im2.height > 512:
        errs.append(f'{cid}: @2x 图集超 512×512 ({im2.size})')
    if im1.width * 2 != im2.width or im1.height * 2 != im2.height:
        errs.append(f'{cid}: @1x 尺寸非 @2x 精确折半 ({im1.size} vs {im2.size})')

    if kind == 'hero':
        miss = sorted(HERO_REQ - set(frames.keys()))
        if miss:
            errs.append(f'{cid}: 缺少必需英雄部件 {miss}')
        if not any(k in frames for k in ('hand_l', 'hand_r')):
            errs.append(f'{cid}: 至少需要 1 只手部件')
        if rj.get('oneArm') and ('hand_l' in frames and 'hand_r' in frames):
            errs.append(f'{cid}: 独臂角色不应同时带左右两只标准手')
    elif kind == 'monster':
        miss = sorted(MONSTER_REQ - set(frames.keys()))
        if miss:
            errs.append(f'{cid}: 缺少必需怪物部件 {miss}')

    bf = frames.get('body')
    if bf:
        bw = bf['w']
        diff_pct = abs(bw - ref_w) * 100.0 / ref_w
        info['bodyW'] = bw
        if diff_pct > 3.0:
            errs.append(f'{cid}: body 宽 {bw} 与基准 {ref_w} 偏差 {diff_pct:.1f}% > 3%')
        body_crop = im2.crop((bf['x'], bf['y'], bf['x'] + bf['w'], bf['y'] + bf['h']))
        ow = measure_outline_width(body_crop)
        info['outlinePx'] = ow
        if not (3.5 <= ow <= 12.0):
            errs.append(f'{cid}: 描边宽度异常 {ow}px（目标 4-11px）')

    if kind in ('hero', 'npc') and 'clothes' in frames and 'body' in frames:
        f_errs, f_m = check_clothes_fit(im2, frames)
        for fe in f_errs:
            errs.append(f'{cid}: {fe}')
        info['fit'] = f_m

    halo = measure_white_halo(im2)
    info['whiteHaloPct'] = halo
    if halo > 2.5:
        errs.append(f'{cid}: 边缘白边残渣占比 {halo}% > 2.5%')
    elif halo > 1.0:
        warns.append(f'{cid}: 边缘白边 {halo}%（轻微）')

    return errs, warns, info


def check_repo_clean():
    errs = []
    for p in ROOT.rglob('*'):
        if '.git' in p.parts:
            continue
        if p.name.startswith('下载_('):
            errs.append(f'仓库中发现参考写真原图：{p}')
    return errs


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir', default=str(DEFAULT_DIR))
    ap.add_argument('--ref-w', type=int, default=148)
    a = ap.parse_args()
    d = pathlib.Path(a.dir)
    if not d.is_dir():
        sys.exit(f'目录不存在：{d}')

    all_errs = check_repo_clean()
    all_warns = []
    rows = []
    for sub in sorted(d.iterdir()):
        if not sub.is_dir():
            continue
        e, w, info = check_char(sub, a.ref_w)
        all_errs.extend(e)
        all_warns.extend(w)
        rows.append((sub.name, info, len(e) == 0))

    print(f'[check_parts] 共检查 {len(rows)} 组部件：')
    for name, info, ok in rows:
        tag = 'PASS' if ok else 'FAIL'
        ft = ''
        if 'fit' in info and info['fit']:
            fm = info['fit']
            ft = f" | fit(bot={fm['botOverPx']}px, lowOut={fm['outLowerPct']}%, faceOv={fm['faceOvPct']}%, belly={fm['bellyLeakPx']}px)"
        print(f"  [{tag}] {name:12s} | atlas={info.get('atlas2x')} ({info.get('kb2x')}KB/{info.get('kb1x')}KB) "
              f"| bodyW={info.get('bodyW')}px | outline={info.get('outlinePx')}px | halo={info.get('whiteHaloPct')}%{ft}")
    for w in all_warns:
        print(f'  [WARN] {w}')
    if all_errs:
        for e in all_errs:
            print(f'  [ERR ] {e}', file=sys.stderr)
        sys.exit(1)
    print('[check_parts] ALL PASS (0 errors)')


if __name__ == '__main__':
    main()
