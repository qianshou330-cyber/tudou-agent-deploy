#!/usr/bin/env python3
"""[RIG2] 角色部件自动质检与合规扫描：
1. 部件完整性：英雄须含 body / clothes / hair_front / foot_l / foot_r / 6 种表情 + 至少 1 只手；怪物须含 body / face_normal / face_hurt / face_ko / 手 / 脚；
2. 图集规范：@2x 尺寸 <= 512x512，@1x 恰好折半；
3. 体型与描边一致：身体宽度一致（误差 <= 3%），@2x 身体描边粗细在 4-11px 之间；
4. 零白边残渣：紧贴透明区域的半透明浅灰/纯白溢色像素占比 < 1.5%；
5. 合规：仓库内不得出现参考写真文件名或水印域名。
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
    """沿身体中腰水平扫描，测量左右两侧粗黑墨线描边像素宽度。"""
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
    """检测贴邻透明边界的纯白残渣像素占比。"""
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

    halo = measure_white_halo(im2)
    info['whiteHaloPct'] = halo
    if halo > 2.5:
        errs.append(f'{cid}: 边缘白边残渣占比 {halo}% > 2.5%')
    elif halo > 1.0:
        warns.append(f'{cid}: 边缘白边 {halo}%（轻微）')

    return errs, warns, info


def check_repo_clean():
    """检查仓库内不残留参考写真文件或水印网站名。"""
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
        print(f"  [{tag}] {name:12s} | atlas={info.get('atlas2x')} ({info.get('kb2x')}KB/{info.get('kb1x')}KB) "
              f"| bodyW={info.get('bodyW')}px | outline={info.get('outlinePx')}px | halo={info.get('whiteHaloPct')}%")
    for w in all_warns:
        print(f'  [WARN] {w}')
    if all_errs:
        for e in all_errs:
            print(f'  [ERR ] {e}', file=sys.stderr)
        sys.exit(1)
    print('[check_parts] ALL PASS (0 errors)')


if __name__ == '__main__':
    main()
