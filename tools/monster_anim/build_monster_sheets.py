#!/usr/bin/env python3
"""[M4 / D16] Deterministic offline monster sprite-sheet animation builder.

Generates 3-action sprite sheets (walk 6f, attack 4f, death 6f) at @1x (96x96)
and @2x (192x192) in WebP + PNG fallback for all 11 non-BOSSANIM enemy kinds,
starting from the existing hand-drawn Krita sprites in release_perf2/index.html.
Output format (art/monsters/manifest.json + sheets) matches BOSSANIM conventions
so artists can drop in refined Godot/hand-drawn sheets with zero code changes.
"""
import argparse, base64, hashlib, io, json, math, pathlib, re
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

MONSTERS = {
    'chaser':   {'accent': (168, 85, 247),  'style': 'hop',    'fps': {'walk': 10, 'attack': 12, 'death': 14}},
    'charger':  {'accent': (249, 115, 22),  'style': 'stomp',  'fps': {'walk': 10, 'attack': 14, 'death': 14}},
    'spitter':  {'accent': (236, 72, 153),  'style': 'pulse',  'fps': {'walk': 11, 'attack': 12, 'death': 14}},
    'bomber':   {'accent': (239, 68, 68),   'style': 'wobble', 'fps': {'walk': 12, 'attack': 16, 'death': 16}},
    'splitter': {'accent': (45, 212, 191),  'style': 'squish', 'fps': {'walk': 9,  'attack': 11, 'death': 14}},
    'swarmer':  {'accent': (163, 230, 53),  'style': 'flutter','fps': {'walk': 14, 'attack': 14, 'death': 16}},
    'sniper':   {'accent': (192, 132, 252), 'style': 'stalk',  'fps': {'walk': 9,  'attack': 12, 'death': 14}},
    'healer':   {'accent': (52, 211, 153),  'style': 'float',  'fps': {'walk': 9,  'attack': 10, 'death': 14}},
    'shielder': {'accent': (96, 165, 250),  'style': 'march',  'fps': {'walk': 8,  'attack': 10, 'death': 13}},
    'ghost':    {'accent': (56, 189, 248),  'style': 'phase',  'fps': {'walk': 10, 'attack': 12, 'death': 14}},
    'bruiser':  {'accent': (239, 68, 68),   'style': 'stomp',  'fps': {'walk': 8,  'attack': 11, 'death': 13}},
}

ROWS = [('walk', 6), ('attack', 4), ('death', 6)]
COLS = 6


def fit_sprite(img: Image.Image, target_px: int) -> Image.Image:
    im = img.convert('RGBA')
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    im.thumbnail((target_px, target_px), Image.Resampling.LANCZOS)
    return im


def place_transformed(cell: int, spr: Image.Image, sx=1.0, sy=1.0, rot_deg=0.0, dx=0.0, dy=0.0, alpha=1.0):
    canvas = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
    nw = max(2, int(round(spr.width * sx)))
    nh = max(2, int(round(spr.height * sy)))
    s = spr.resize((nw, nh), Image.Resampling.LANCZOS)
    if abs(rot_deg) > 0.05:
        s = s.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
    if alpha < 0.999:
        a = s.getchannel('A').point(lambda v: int(v * alpha))
        s.putalpha(a)
    px = int(round(cell * 0.5 - s.width * 0.5 + dx))
    py = int(round(cell * 0.56 - s.height * 0.5 + dy))
    canvas.alpha_composite(s, (px, py))
    return canvas


def tint_overlay(img: Image.Image, rgb, strength: float) -> Image.Image:
    if strength <= 0.001:
        return img
    rgba = img.convert('RGBA')
    a = rgba.getchannel('A')
    over = Image.new('RGBA', rgba.size, (rgb[0], rgb[1], rgb[2], 0))
    over.putalpha(a.point(lambda v: int(v * min(1.0, strength))))
    out = rgba.copy()
    out.alpha_composite(over)
    return out


def render_walk_frame(spr: Image.Image, cell: int, i: int, n: int, cfg: dict) -> Image.Image:
    p = (i / float(n)) * math.tau
    st = cfg['style']
    sx, sy, rot, dx, dy, al = 1.0, 1.0, 0.0, 0.0, 0.0, 1.0
    if st == 'hop':
        h = abs(math.sin(p))
        sx = 1.08 - h * 0.14
        sy = 0.92 + h * 0.16
        dy = -h * cell * 0.09
        rot = math.sin(p) * 7.5
    elif st == 'stomp':
        h = max(0.0, math.sin(p))
        sx = 1.12 - h * 0.16
        sy = 0.88 + h * 0.16
        dy = -h * cell * 0.07
        rot = math.cos(p) * 5.0
    elif st == 'flutter':
        h = math.sin(p * 2)
        sx = 1.0 + h * 0.09
        sy = 1.0 - h * 0.09
        dy = -abs(math.sin(p)) * cell * 0.11
        rot = math.sin(p) * 11.0
    elif st == 'float':
        dy = math.sin(p) * cell * 0.08 - cell * 0.03
        sx = 1.0 + math.cos(p) * 0.05
        sy = 1.0 - math.cos(p) * 0.05
        rot = math.sin(p) * 4.5
    elif st == 'phase':
        dy = math.sin(p) * cell * 0.07 - cell * 0.03
        dx = math.cos(p) * cell * 0.04
        al = 0.72 + 0.28 * (0.5 + 0.5 * math.sin(p))
        rot = math.sin(p) * 6.0
    elif st == 'squish':
        s = math.sin(p)
        sx = 1.0 + s * 0.14
        sy = 1.0 - s * 0.12
        dy = -abs(s) * cell * 0.05
    elif st == 'wobble':
        s = math.sin(p)
        sx = 1.06 + s * 0.08
        sy = 0.95 - s * 0.08
        rot = s * 10.0
        dy = -abs(math.cos(p)) * cell * 0.06
    elif st == 'march':
        s = math.sin(p)
        sx = 1.05 - abs(s) * 0.06
        sy = 0.96 + abs(s) * 0.07
        dy = -abs(s) * cell * 0.05
        rot = s * 4.0
    else:  # pulse / stalk
        s = math.sin(p)
        sx = 1.0 + s * 0.08
        sy = 1.0 - s * 0.07
        dy = -abs(s) * cell * 0.06
        rot = math.cos(p) * 5.0
    frame = place_transformed(cell, spr, sx=sx, sy=sy, rot_deg=rot, dx=dx, dy=dy, alpha=al)
    # Subtle animated accent spark on bomber / ghost / healer
    if st in ('wobble', 'phase', 'float'):
        d = ImageDraw.Draw(frame)
        ac = cfg['accent']
        r = max(2, cell // 24)
        ang = p + 0.5
        ox = int(cell * 0.5 + math.cos(ang) * cell * 0.26)
        oy = int(cell * 0.28 + math.sin(ang) * cell * 0.09)
        d.ellipse([ox - r, oy - r, ox + r, oy + r], fill=(ac[0], ac[1], ac[2], 190))
    return frame


def render_attack_frame(spr: Image.Image, cell: int, i: int, n: int, cfg: dict) -> Image.Image:
    # 0: crouch/coil -> 1: deep charge glow -> 2: lunge forward bright -> 3: follow-through settle
    ac = cfg['accent']
    if i == 0:
        f = place_transformed(cell, spr, sx=1.12, sy=0.86, rot_deg=-7, dx=-cell * 0.04, dy=cell * 0.05)
        return tint_overlay(f, ac, 0.16)
    if i == 1:
        f = place_transformed(cell, spr, sx=1.18, sy=0.80, rot_deg=-11, dx=-cell * 0.07, dy=cell * 0.07)
        f = tint_overlay(f, ac, 0.34)
        glow = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
        d = ImageDraw.Draw(glow)
        r = int(cell * 0.34)
        d.ellipse([cell // 2 - r, cell // 2 - r, cell // 2 + r, cell // 2 + r], outline=(ac[0], ac[1], ac[2], 210), width=max(2, cell // 32))
        glow = glow.filter(ImageFilter.GaussianBlur(max(1, cell // 64)))
        glow.alpha_composite(f)
        return glow
    if i == 2:
        f = place_transformed(cell, spr, sx=0.88, sy=1.16, rot_deg=11, dx=cell * 0.09, dy=-cell * 0.04)
        f = tint_overlay(f, (255, 248, 220), 0.38)
        return f
    f = place_transformed(cell, spr, sx=1.04, sy=0.96, rot_deg=3, dx=cell * 0.03, dy=0)
    return tint_overlay(f, ac, 0.12)


def render_death_frame(spr: Image.Image, cell: int, i: int, n: int, cfg: dict) -> Image.Image:
    p = i / float(max(1, n - 1))  # 0.0 -> 1.0
    ac = cfg['accent']
    if i == 0:
        f = place_transformed(cell, spr, sx=1.16, sy=1.16, rot_deg=-6)
        return tint_overlay(f, (255, 255, 255), 0.78)
    canvas = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
    # Split sprite into 4 quadrants flying outward + shrinking + fading
    if p < 0.85:
        body_a = max(0.0, 1.0 - p * 1.15)
        sc = 1.0 + p * 0.32
        base = place_transformed(cell, spr, sx=sc, sy=sc, rot_deg=p * 28, alpha=body_a)
        base = tint_overlay(base, (255, 255, 255) if i == 1 else ac, 0.45 * (1 - p))
        half = cell // 2
        spread = int(p * cell * 0.22)
        quads = [
            ((0, 0, half, half), (-spread, -spread)),
            ((half, 0, cell, half), (spread, -spread)),
            ((0, half, half, cell), (-spread, spread)),
            ((half, half, cell, cell), (spread, spread)),
        ]
        for box, (ox, oy) in quads:
            piece = base.crop(box)
            canvas.alpha_composite(piece, (box[0] + ox, box[1] + oy))
    # Comic pop particles dispersing outward
    d = ImageDraw.Draw(canvas)
    pa = int(230 * max(0.0, 1.0 - p * 0.95))
    if pa > 8:
        for k in range(6):
            ang = k * (math.tau / 6.0) + 0.35
            dist = cell * (0.12 + p * 0.34)
            px = int(cell * 0.5 + math.cos(ang) * dist)
            py = int(cell * 0.5 + math.sin(ang) * dist)
            pr = max(2, int((cell * 0.065) * (1.0 - p * 0.65)))
            d.ellipse([px - pr - 1, py - pr - 1, px + pr + 1, py + pr + 1], fill=(20, 17, 24, pa))
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(ac[0], ac[1], ac[2], pa))
    return canvas


def build_sheet(raw_bytes: bytes, cell: int, cfg: dict) -> Image.Image:
    spr = fit_sprite(Image.open(io.BytesIO(raw_bytes)), int(cell * 0.72))
    sheet = Image.new('RGBA', (cell * COLS, cell * len(ROWS)), (0, 0, 0, 0))
    for r_idx, (act, count) in enumerate(ROWS):
        for c_idx in range(count):
            if act == 'walk':
                fr = render_walk_frame(spr, cell, c_idx, count, cfg)
            elif act == 'attack':
                fr = render_attack_frame(spr, cell, c_idx, count, cfg)
            else:
                fr = render_death_frame(spr, cell, c_idx, count, cfg)
            sheet.paste(fr, (c_idx * cell, r_idx * cell))
    return sheet


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base', default='release_perf2', help='Base release dir containing index.html')
    ap.add_argument('--out', default='art/monsters', help='Output monster sheets dir')
    args = ap.parse_args()

    base = pathlib.Path(args.base)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    html = (base / 'index.html').read_text(encoding='utf-8')
    inline_map = {}
    for k, fmt, b64 in re.findall(r"['\"]?([a-zA-Z0-9_]+)['\"]?\s*:\s*['\"]data:image/(webp|png);base64,([A-Za-z0-9+/=]+)['\"]", html):
        inline_map[k] = base64.b64decode(b64)

    manifest = {
        'version': 'm4-eanim-v1',
        'draft': True,
        'note': 'Procedural skeletal-deformation draft sheets (D16); drop-in replaceable by artist/Godot sheets.',
        'cols': COLS,
        'rows': {'walk': {'row': 0, 'n': 6}, 'attack': {'row': 1, 'n': 4}, 'death': {'row': 2, 'n': 6}},
        'anchor': [0.5, 0.56],
        'monsters': {}
    }

    total_webp = 0
    for kind, cfg in MONSTERS.items():
        key = 'en_' + kind
        if key not in inline_map:
            raise RuntimeError(f'Missing monster sprite {key}')
        entry = {'fps': cfg['fps'], 'sheets': {}}
        for tag, cell in (('1x', 96), ('2x', 192)):
            sh = build_sheet(inline_map[key], cell, cfg)
            wp = out / f'{kind}_{tag}.webp'
            pp = out / f'{kind}_{tag}.png'
            sh.save(wp, format='WEBP', quality=86, method=4)
            sh.save(pp, format='PNG', optimize=True)
            total_webp += wp.stat().st_size
            entry['sheets'][tag] = {
                'webp': wp.name,
                'png': pp.name,
                'fw': cell,
                'fh': cell,
                'w': sh.width,
                'h': sh.height,
            }
        manifest['monsters'][kind] = entry

    m_path = out / 'manifest.json'
    m_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')
    m_path.write_bytes(m_bytes)
    mh = hashlib.sha256(m_bytes).hexdigest()[:16]
    print(f'[build_monster_sheets] Built {len(MONSTERS)} monsters x (1x+2x webp/png) -> {out}')
    print(f'  Total WebP size: {total_webp / 1024:.1f} KB | manifest sha256: {mh}')


if __name__ == '__main__':
    main()
