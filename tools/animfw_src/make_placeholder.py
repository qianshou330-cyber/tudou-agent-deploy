#!/usr/bin/env python3
"""ANIMFW 占位序列帧生成器（只用于验证流程，不是正式美术）。
用法: python3 tools/animfw_src/make_placeholder.py --out tools/animfw_src/anim
产出:
  placeholder/balanced.png / balanced_2x.png + balanced.json   统一网格（grid）写法，6 个状态（含 stand）
  placeholder/brawler.png  / brawler_2x.png  + brawler.json    Aseprite/TexturePacker 风格 frames 哈希 + frameTags，裁边(trimmed)，无 hit/stand
  placeholder/engineer_badimg.json                             图集文件故意不存在（只给回退测试清单用）
  index.json                 正式清单：两个占位角色，placeholder=true（默认不启用）
  index_fallback_test.json   回退测试清单：brawler 指向不存在的 JSON、engineer 图集缺失
每帧都写状态名 + 帧号 + 分辨率（1x/2x），脚底中心画品红十字（= 锚点）。
"""
import argparse, json, math, os, sys
from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FW, FH = 72, 104           # 1x 帧尺寸（脚下 26px 放文字，避免被帽子/武器挡住）
AX, AY = 36, 76            # 1x 锚点（脚底中心）
STATE_COL = {'idle': (59, 130, 246), 'walk': (34, 197, 94), 'stand': (6, 182, 212),
             'hit': (239, 68, 68), 'death': (100, 116, 139), 'victory': (234, 179, 8)}
LABEL = {'idle': 'IDLE', 'walk': 'WALK', 'stand': 'STAND', 'hit': 'HIT', 'death': 'DEATH', 'victory': 'WIN'}

def font(sz):
    try: return ImageFont.truetype(FONT, sz)
    except Exception: return ImageFont.load_default()

def frame(state, i, n, body, s, bg_rect):
    """画一帧，s = 分辨率倍数（1 或 2）。返回 RGBA。"""
    W, H = FW * s, FH * s
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = STATE_COL[state]
    p = i / max(1, n - 1) if n > 1 else 0
    ph = 2 * math.pi * i / n
    if bg_rect:
        d.rounded_rectangle([1 * s, 1 * s, W - 1 * s, H - 1 * s], radius=8 * s, fill=col + (70,), outline=col + (255,), width=2 * s)
    else:
        d.ellipse([AX * s - 30 * s, 18 * s, AX * s + 30 * s, 78 * s], fill=col + (90,), outline=col + (255,), width=2 * s)
        d.rounded_rectangle([4 * s, (AY + 3) * s, W - 4 * s, H - 1 * s], radius=4 * s, fill=col + (200,))
    cx, foot = AX * s, AY * s
    bob = 0; lean = 0; dx = 0; rot = 0; arms_up = False; grey = False
    if state == 'idle': bob = round(math.sin(ph) * 2 * s)
    elif state == 'stand': bob = round(math.sin(ph) * 1 * s)
    elif state == 'walk': bob = -round(abs(math.sin(ph)) * 5 * s)
    elif state == 'hit': dx = -round((1 - p) * 5 * s)
    elif state == 'victory': bob = -round(abs(math.sin(ph)) * 8 * s); arms_up = True
    elif state == 'death': rot = p * 90; grey = p > 0.5; dx = -round(p * 24 * s); bob = -round(p * 18 * s)
    bc = (150, 150, 160) if grey else body
    if state == 'hit' and i % 2 == 0: bc = (255, 255, 255)
    # 身体：单独画在小图上再旋转（死亡）
    bw, bh = 40 * s, 50 * s
    L = bh + 12 * s                      # 身体画在 2L×2L 小图上，脚底中心 = 小图中心，旋转不裁切
    b = Image.new('RGBA', (2 * L, 2 * L), (0, 0, 0, 0)); bd = ImageDraw.Draw(b)
    ox, oy = L - bw // 2, L - bh
    bd.ellipse([ox, oy, ox + bw, oy + bh], fill=bc + (255,), outline=(20, 17, 24, 255), width=3 * s)
    ey = oy + 17 * s
    if state == 'death' and p > 0.6:
        for ex in (ox + 13 * s, ox + 27 * s):
            bd.line([ex - 4 * s, ey - 4 * s, ex + 4 * s, ey + 4 * s], fill=(20, 17, 24, 255), width=2 * s)
            bd.line([ex + 4 * s, ey - 4 * s, ex - 4 * s, ey + 4 * s], fill=(20, 17, 24, 255), width=2 * s)
    else:
        for ex in (ox + 13 * s, ox + 27 * s):
            bd.ellipse([ex - 4 * s, ey - 4 * s, ex + 4 * s, ey + 4 * s], fill=(255, 255, 255, 255), outline=(20, 17, 24, 255), width=1 * s)
            bd.ellipse([ex - 2 * s, ey - 2 * s, ex + 2 * s, ey + 2 * s], fill=(20, 17, 24, 255))
    if arms_up:
        bd.line([ox + 2 * s, oy + 28 * s, ox - 8 * s, oy + 6 * s], fill=(20, 17, 24, 255), width=3 * s)
        bd.line([ox + bw - 2 * s, oy + 28 * s, ox + bw + 8 * s, oy + 6 * s], fill=(20, 17, 24, 255), width=3 * s)
    if rot:
        b = b.rotate(-rot, resample=Image.BICUBIC, expand=False, center=(L, L))
    bx = cx - L + dx
    by = foot - L + bob
    if state == 'walk':  # 交替小脚
        f1 = round(math.sin(ph) * 6 * s)
        d.ellipse([cx - 14 * s + f1, foot - 5 * s, cx - 4 * s + f1, foot + 3 * s], fill=(20, 17, 24, 255))
        d.ellipse([cx + 4 * s - f1, foot - 5 * s, cx + 14 * s - f1, foot + 3 * s], fill=(20, 17, 24, 255))
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); layer.paste(b, (bx, by), b); im.alpha_composite(layer)
    # 文字：状态名 + 帧号 + 分辨率
    f1, f2 = font(11 * s), font(10 * s)
    t1 = LABEL[state]; t2 = f'{i}/{n}  {s}x'
    for (t, ft, y) in ((t1, f1, (AY + 3) * s), (t2, f2, (AY + 14) * s)):
        w = d.textlength(t, font=ft)
        x = (W - w) / 2
        d.text((x, y), t, font=ft, fill=(255, 255, 255, 255), stroke_width=max(1, s), stroke_fill=(20, 17, 24, 255))
    # 锚点十字（脚底中心）
    m = (236, 72, 153, 255)
    d.line([cx - 5 * s, foot, cx + 5 * s, foot], fill=m, width=max(1, s)); d.line([cx, foot - 5 * s, cx, foot + 5 * s], fill=m, width=max(1, s))
    return im

def grid_char(out, cid, body):
    order = [('idle', 6, 6), ('walk', 8, 12), ('stand', 4, 4), ('hit', 4, 12), ('death', 6, 8), ('victory', 6, 8)]
    cols = 8
    for s, name in ((1, f'{cid}.png'), (2, f'{cid}_2x.png')):
        at = Image.new('RGBA', (cols * FW * s, len(order) * FH * s), (0, 0, 0, 0))
        for r, (st, n, _) in enumerate(order):
            for i in range(n):
                at.alpha_composite(frame(st, i, n, body, s, True), (i * FW * s, r * FH * s))
        at.save(os.path.join(out, name), optimize=True)
    states = {}
    for r, (st, n, fps) in enumerate(order):
        states[st] = {'row': r, 'count': n, 'fps': fps, 'loop': st in ('idle', 'walk', 'stand', 'victory')}
    states['walk']['attach'] = {'hat': [0, 0]}
    states['victory']['attachFrames'] = [{'hat': [0, -2 * k]} for k in range(6)]
    j = {
        'format': 'tudou-animfw', 'version': 1, 'char': cid, 'placeholder': True,
        'note': '占位素材：统一网格写法。每个状态占一行（row），从第 0 列起 count 帧。',
        'scale': 1, 'facing': 'right',
        'anchor': {'x': AX, 'y': AY, 'unit': 'px'},
        'atlas': {'1x': f'{cid}.png', '2x': f'{cid}_2x.png'},
        'grid': {'frameW': FW, 'frameH': FH, 'cols': cols},
        'attach': {'hat': [0, 0], 'weapon': [0, 0], 'gear': [0, 0]},
        'states': states,
    }
    json.dump(j, open(os.path.join(out, f'{cid}.json'), 'w'), ensure_ascii=False, indent=1)

def hash_char(out, cid, body):
    order = [('idle', 6, 140), ('walk', 8, 80), ('death', 6, 120), ('victory', 6, 110)]
    frames, tags, idx = {}, [], 0
    crops = []
    for st, n, dur in order:
        tags.append({'name': st, 'from': idx, 'to': idx + n - 1, 'direction': 'forward'})
        for i in range(n):
            f1 = frame(st, i, n, body, 1, False); f2 = frame(st, i, n, body, 2, False)
            bb = f1.getbbox() or (0, 0, 1, 1)
            bb = (max(0, bb[0] - 1), max(0, bb[1] - 1), min(FW, bb[2] + 1), min(FH, bb[3] + 1))
            c1 = f1.crop(bb); c2 = f2.crop(tuple(v * 2 for v in bb))
            crops.append((f'{cid} {idx}.aseprite', c1, c2, bb, dur)); idx += 1
    # 简单行装箱（1x 宽 512），2x 位置 = 1x × 2
    AW = 512; x = y = rowh = 0; pos = []
    for name, c1, c2, bb, dur in crops:
        if x + c1.width > AW: x = 0; y += rowh + 1; rowh = 0
        pos.append((x, y)); x += c1.width + 1; rowh = max(rowh, c1.height)
    AH = y + rowh
    a1 = Image.new('RGBA', (AW, AH), (0, 0, 0, 0)); a2 = Image.new('RGBA', (AW * 2, AH * 2), (0, 0, 0, 0))
    for (name, c1, c2, bb, dur), (px, py) in zip(crops, pos):
        a1.alpha_composite(c1, (px, py)); a2.alpha_composite(c2, (px * 2, py * 2))
        frames[name] = {'frame': {'x': px, 'y': py, 'w': c1.width, 'h': c1.height}, 'rotated': False, 'trimmed': True,
                        'spriteSourceSize': {'x': bb[0], 'y': bb[1], 'w': c1.width, 'h': c1.height},
                        'sourceSize': {'w': FW, 'h': FH}, 'duration': dur}
    a1.save(os.path.join(out, f'{cid}.png'), optimize=True); a2.save(os.path.join(out, f'{cid}_2x.png'), optimize=True)
    j = {
        'format': 'tudou-animfw', 'version': 1, 'char': cid, 'placeholder': True,
        'note': '占位素材：Aseprite/TexturePacker 风格 frames 哈希 + meta.frameTags，裁边帧（trimmed）。故意不给 hit / stand：受击回退原版骨骼画法，站立用 walk 第 0 帧。',
        'scale': 1, 'facing': 'right',
        'anchor': {'x': 0.5, 'y': AY / FH, 'unit': 'norm'},
        'atlas': {'1x': f'{cid}.png', '2x': f'{cid}_2x.png'},
        'frames': frames,
        'meta': {'app': 'placeholder (Aseprite-like)', 'image': f'{cid}.png', 'size': {'w': AW, 'h': AH}, 'scale': '1', 'frameTags': tags},
        'states': {
            'idle': {'tag': 'idle', 'loop': True},
            'walk': {'tag': 'walk', 'loop': True},
            'death': {'tag': 'death', 'loop': False},
            'victory': {'tag': 'victory', 'loop': True},
        },
    }
    json.dump(j, open(os.path.join(out, f'{cid}.json'), 'w'), ensure_ascii=False, indent=1)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    ph = os.path.join(a.out, 'placeholder'); os.makedirs(ph, exist_ok=True)
    grid_char(ph, 'balanced', (245, 158, 11))
    hash_char(ph, 'brawler', (220, 38, 38))
    bad = json.load(open(os.path.join(ph, 'balanced.json')))
    bad['char'] = 'engineer'; bad['atlas'] = {'1x': 'no_such_engineer.png', '2x': 'no_such_engineer_2x.png'}
    bad['note'] = '回退测试：图集文件故意不存在。只被 index_fallback_test.json 引用。'
    json.dump(bad, open(os.path.join(ph, 'engineer_badimg.json'), 'w'), ensure_ascii=False, indent=1)
    idx = {'version': 1,
           'note': '角色序列帧清单。placeholder=true 的条目默认不启用，只有 ?animfw=1 才启用；Godot 正式素材放 anim/<角色id>/ 并把 placeholder 设为 false（或删掉该字段）。',
           'chars': {'balanced': {'json': 'placeholder/balanced.json', 'placeholder': True},
                     'brawler': {'json': 'placeholder/brawler.json', 'placeholder': True}}}
    json.dump(idx, open(os.path.join(a.out, 'index.json'), 'w'), ensure_ascii=False, indent=1)
    t = {'version': 1, 'note': '仅测试用：?animfw=1&animfwm=index_fallback_test.json。brawler 的 JSON 不存在；engineer 的图集不存在；balanced 正常。',
         'chars': {'balanced': {'json': 'placeholder/balanced.json', 'placeholder': True},
                   'brawler': {'json': 'placeholder/no_such_brawler.json', 'placeholder': True},
                   'engineer': {'json': 'placeholder/engineer_badimg.json', 'placeholder': True}}}
    json.dump(t, open(os.path.join(a.out, 'index_fallback_test.json'), 'w'), ensure_ascii=False, indent=1)
    print('ok', a.out)

if __name__ == '__main__':
    main()
