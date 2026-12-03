#!/usr/bin/env python3
"""[AVATARFIT] 拼图：读 gaps/avatarfit/shots/，写 gaps/avatarfit/compare/。"""
import pathlib
from PIL import Image, ImageDraw, ImageFont
D = pathlib.Path('/workspace/share/uploaded_game/gaps/avatarfit'); S, C = D / 'shots', D / 'compare'; C.mkdir(exist_ok=True)
F = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def font(n): return ImageFont.truetype(F, n)
RED, GRN, GRY = (248, 113, 113), (74, 222, 128), (200, 200, 200)
SIZES = ['320x568', '360x640', '375x667', '390x844', '412x915']
def row(cols, title, out, sc=1.0):
    ims = [Image.open(p) for _, p, _ in cols]
    if sc != 1: ims = [i.resize((int(i.width * sc), int(i.height * sc))) for i in ims]
    pad, head = 24, 90; h = max(i.height for i in ims)
    o = Image.new('RGB', (sum(i.width for i in ims) + pad * (len(ims) + 1), h + head + pad), (24, 24, 28)); d = ImageDraw.Draw(o)
    d.text((pad, 10), title, fill=(255, 255, 255), font=font(30)); x = pad
    for (lab, _, col), im in zip(cols, ims):
        d.text((x, 50), lab, fill=col, font=font(24)); o.paste(im, (x, head)); d.rectangle([x - 3, head - 3, x + im.width + 2, head + im.height + 2], outline=col, width=3); x += im.width + pad
    o.save(out); print(out)
for s in ['360x640', '390x844']:
    row([('修前·房主（4_save_album）', S / 'before_9' / f'{s}_room_host.png', RED), ('修后·房主（5_avatarfit）', S / 'after_9' / f'{s}_room_host.png', GRN),
         ('修前·好友', S / 'before_9' / f'{s}_room_guest.png', RED), ('修后·好友', S / 'after_9' / f'{s}_room_guest.png', GRN)],
        f'联机房间 2 人，9 个头像（?cb1unlock=1）{s}', C / f'room_9_{s}.png')
# 五种尺寸总览：三排 修前9 / 修后9 / 修后7（好友视角）
sc = 0.5; rows = [('修前 9 个', 'before_9', RED), ('修后 9 个', 'after_9', GRN), ('修后 7 个', 'after_7', GRN)]
ims = [[Image.open(S / d / f'{s}_room_guest.png') for s in SIZES] for _, d, _ in rows]
ims = [[i.resize((int(i.width * sc), int(i.height * sc))) for i in r] for r in ims]
pad, head, lab = 20, 70, 36; colw = [max(r[k].width for r in ims) for k in range(5)]; rh = [max(i.height for i in r) for r in ims]
o = Image.new('RGB', (sum(colw) + pad * 6, head + sum(lab + h + pad for h in rh)), (24, 24, 28)); d = ImageDraw.Draw(o)
d.text((pad, 14), '联机房间 2 人（好友视角）五种尺寸总览：修前 9 个 / 修后 9 个 / 修后 7 个', fill=(255, 255, 255), font=font(28))
y = head
for (name, _, col), r, h in zip(rows, ims, rh):
    x = pad
    for s, im, w in zip(SIZES, r, colw):
        d.text((x, y), f'{s} {name}', fill=col, font=font(18)); o.paste(im, (x, y + lab)); x += w + pad
    y += lab + h + pad
o.save(C / 'overview_5sizes.png'); print(C / 'overview_5sizes.png')
