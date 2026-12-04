#!/usr/bin/env python3
"""Deterministic PixiJS v8 world texture atlas packer for M3 (release_pixi1).

Extracts world sprites from release_perf2/index.html (HAND_DRAWN_DATA) and
release_perf2/art/bullets/*@2x.png, generates white hit-flash silhouettes and
procedural FX sprites, and packs everything into a single PixiJS Spritesheet
atlas (atlas/m3_world_0.webp + atlas/m3_world_0.png + atlas/m3_world.json).
"""
import argparse, base64, io, json, math, pathlib, re, hashlib
from PIL import Image, ImageDraw, ImageFilter

WORLD_INLINE_KEYS = [
    # Enemies (all non-boss + bosses fallback)
    'en_chaser', 'en_charger', 'en_spitter', 'en_bruiser', 'en_bomber',
    'en_splitter', 'en_swarmer', 'en_sniper', 'en_healer', 'en_shielder',
    'en_ghost', 'en_inferno',
    # Trees, drops, props, turrets, stones, spawn X, scorch, effects
    'alien_tree', 'drop_crate', 'drop_mat_hand', 'drop_fruit_hand',
    'turret_hand', 'ui_spawn_x', 'exp_crater',
    'energy_stone', 'energy_stone_charged',
    'altar_socket_empty', 'altar_socket_lit',
    'bullet_pellet', 'bullet_heavy', 'bullet_crit', 'bullet_energy', 'bullet_shell',
    'muzzle_star', 'hit_spark', 'slash_arc',
    'exp_f0', 'exp_f1', 'exp_f2', 'exp_f3', 'exp_f4', 'exp_f5',
    'exp_f6', 'exp_f7', 'exp_f8', 'exp_f9', 'exp_f10', 'exp_f11',
]

WHITE_SILHOUETTE_KEYS = {
    'en_chaser', 'en_charger', 'en_spitter', 'en_bruiser', 'en_bomber',
    'en_splitter', 'en_swarmer', 'en_sniper', 'en_healer', 'en_shielder',
    'en_ghost', 'en_inferno', 'alien_tree',
}

MAX_DIM_MAP = {
    'exp_crater': 128,
}
DEFAULT_MAX_DIM = 148
EXP_MAX_DIM = 148


def make_white_silhouette(img: Image.Image) -> Image.Image:
    rgba = img.convert('RGBA')
    alpha = rgba.getchannel('A')
    white = Image.new('RGBA', rgba.size, (255, 255, 255, 0))
    white.putalpha(alpha)
    return white


def make_procedural_sprites():
    out = {}
    # 1. Soft oval shadow (64x28)
    sh = Image.new('RGBA', (64, 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse([4, 4, 60, 24], fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(1.5))
    out['fx_shadow'] = (sh, (0.5, 0.5))

    # 2. Clean white circle (32x32)
    dot = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(dot)
    d.ellipse([2, 2, 29, 29], fill=(255, 255, 255, 255))
    out['fx_dot'] = (dot, (0.5, 0.5))

    # 3. Cartoon outlined white circle (32x32)
    dol = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(dol)
    d.ellipse([1, 1, 30, 30], fill=(20, 17, 24, 255))
    d.ellipse([5, 5, 26, 26], fill=(255, 255, 255, 255))
    out['fx_dot_ol'] = (dol, (0.5, 0.5))

    # 4. Outlined white plus cross (32x32)
    pl = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(pl)
    d.rectangle([10, 2, 22, 30], fill=(20, 17, 24, 255))
    d.rectangle([2, 10, 30, 22], fill=(20, 17, 24, 255))
    d.rectangle([12, 4, 20, 28], fill=(255, 255, 255, 255))
    d.rectangle([4, 12, 28, 20], fill=(255, 255, 255, 255))
    out['fx_plus'] = (pl, (0.5, 0.5))

    # 5. Soft radial white glow (64x64)
    gl = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    px = gl.load()
    for y in range(64):
        for x in range(64):
            dist = math.hypot(x - 31.5, y - 31.5) / 31.5
            if dist < 1.0:
                a = int(round(255 * ((1.0 - dist) ** 2.1)))
                px[x, y] = (255, 255, 255, a)
    out['fx_glow'] = (gl, (0.5, 0.5))

    # 6. Crisp white ring (96x96)
    rg = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(rg)
    d.ellipse([4, 4, 91, 91], outline=(255, 255, 255, 255), width=6)
    out['fx_ring'] = (rg, (0.5, 0.5))

    # 7. High-contrast enemy orb fallback (32x32)
    eb = Image.new('RGBA', (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(eb)
    d.ellipse([1, 1, 30, 30], fill=(20, 17, 24, 255))
    d.ellipse([5, 5, 26, 26], fill=(244, 63, 94, 255))
    d.ellipse([9, 8, 17, 16], fill=(255, 228, 230, 255))
    out['fx_ebullet'] = (eb, (0.5, 0.5))

    # 8. Solid white 4x4 pixel
    wh = Image.new('RGBA', (4, 4), (255, 255, 255, 255))
    out['fx_white'] = (wh, (0.5, 0.5))
    return out


def pack_shelf(items, max_w=2048, pad=3):
    """items: list of (name, img, anchor). Returns (sheet_img, frames_dict)."""
    # Sort descending by height then name for deterministic tight packing
    ordered = sorted(items, key=lambda x: (-x[1].height, -x[1].width, x[0]))
    x, y, row_h = pad, pad, 0
    placements = []
    for name, img, anchor in ordered:
        w, h = img.size
        if x + w + pad > max_w:
            x = pad
            y += row_h + pad
            row_h = 0
        placements.append((name, img, anchor, x, y))
        x += w + pad
        if h > row_h:
            row_h = h
    total_h = y + row_h + pad
    # Round height up to multiple of 16 (and verify <= 2048)
    sheet_h = ((total_h + 15) // 16) * 16
    if sheet_h > 2048:
        raise RuntimeError(f'Atlas height overflow: {sheet_h} > 2048')
    sheet = Image.new('RGBA', (max_w, sheet_h), (0, 0, 0, 0))
    frames = {}
    for name, img, anchor, px, py in placements:
        sheet.paste(img, (px, py))
        w, h = img.size
        frames[name] = {
            'frame': {'x': px, 'y': py, 'w': w, 'h': h},
            'rotated': False,
            'trimmed': False,
            'spriteSourceSize': {'x': 0, 'y': 0, 'w': w, 'h': h},
            'sourceSize': {'w': w, 'h': h},
            'anchor': {'x': round(anchor[0], 4), 'y': round(anchor[1], 4)},
        }
    return sheet, frames


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base', default='release_perf2', help='Base release dir')
    ap.add_argument('--out', default='atlas', help='Output atlas dir')
    args = ap.parse_args()

    base = pathlib.Path(args.base)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    html = (base / 'index.html').read_text(encoding='utf-8')
    inline_map = {}
    for k, fmt, b64 in re.findall(r"['\"]?([a-zA-Z0-9_]+)['\"]?\s*:\s*['\"]data:image/(webp|png);base64,([A-Za-z0-9+/=]+)['\"]", html):
        inline_map[k] = base64.b64decode(b64)

    items = []
    # 1. Inline HAND_DRAWN_DATA sprites
    for key in WORLD_INLINE_KEYS:
        if key not in inline_map:
            raise RuntimeError(f'Missing inline sprite: {key}')
        im = Image.open(io.BytesIO(inline_map[key])).convert('RGBA')
        max_dim = MAX_DIM_MAP.get(key, EXP_MAX_DIM if key.startswith('exp_f') else DEFAULT_MAX_DIM)
        if max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        items.append((key, im, (0.5, 0.5)))
        if key in WHITE_SILHOUETTE_KEYS:
            items.append((key + '__w', make_white_silhouette(im), (0.5, 0.5)))

    # 2. Retention tree sprites if present in release_perf2/retention/
    ret_dir = base / 'retention'
    if ret_dir.is_dir():
        for p in sorted(ret_dir.rglob('*.webp')):
            stem = p.stem
            if any(stem.startswith(pref) for pref in ('ra_sapling', 'ra_orchard')):
                im = Image.open(p).convert('RGBA')
                if max(im.size) > DEFAULT_MAX_DIM:
                    im.thumbnail((DEFAULT_MAX_DIM, DEFAULT_MAX_DIM), Image.Resampling.LANCZOS)
                items.append((stem, im, (0.5, 0.5)))

    # 3. BulletArt2 sprites (@2x for retina crispness) + exact anchors from BULLETART.D
    ba_m = re.search(r'const D = (\{[^\n]+\});', html)
    ba_meta = json.loads(ba_m.group(1)) if ba_m else {}
    bdir = base / 'art' / 'bullets'
    for k, vals in sorted(ba_meta.items()):
        w1, h1, ax, ay = vals
        p2 = bdir / f'{k}@2x.png'
        p1 = bdir / f'{k}.png'
        src = p2 if p2.is_file() else p1
        if not src.is_file():
            raise RuntimeError(f'Missing bullet sprite: {src}')
        im = Image.open(src).convert('RGBA')
        anc = (ax / float(w1), ay / float(h1))
        items.append(('ba_' + k, im, anc))

    # 4. Procedural FX sprites
    for k, (im, anc) in sorted(make_procedural_sprites().items()):
        items.append((k, im, anc))

    sheet, frames = pack_shelf(items, max_w=2048, pad=3)

    webp_path = out / 'm3_world_0.webp'
    png_path = out / 'm3_world_0.png'
    json_path = out / 'm3_world.json'

    sheet.save(webp_path, format='WEBP', quality=90, method=6)
    sheet.save(png_path, format='PNG', optimize=True)

    meta = {
        'app': 'tudou-agent-pack-atlas',
        'version': '1.0',
        'image': 'm3_world_0.webp',
        'fallbackImage': 'm3_world_0.png',
        'format': 'RGBA8888',
        'size': {'w': sheet.width, 'h': sheet.height},
        'scale': '1',
    }
    doc = {'frames': frames, 'meta': meta}
    json_path.write_text(json.dumps(doc, separators=(',', ':')), encoding='utf-8')

    h_webp = hashlib.sha256(webp_path.read_bytes()).hexdigest()[:16]
    h_json = hashlib.sha256(json_path.read_bytes()).hexdigest()[:16]
    print(f'[pack_atlas] Packed {len(frames)} frames into {sheet.width}x{sheet.height}')
    print(f'  {webp_path} ({webp_path.stat().st_size:,} B, sha256:{h_webp})')
    print(f'  {png_path} ({png_path.stat().st_size:,} B)')
    print(f'  {json_path} ({json_path.stat().st_size:,} B, sha256:{h_json})')


if __name__ == '__main__':
    main()
