import json, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '.')
import build_final as B
FB = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'; FR = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
def font(sz, b=True): return ImageFont.truetype(FB if b else FR, sz, index=2)
WK = '../../_draft/work/old_cap/'
D1 = Image.open(WK + 'full_dpr1.png').convert('RGB'); D2 = Image.open(WK + 'full_dpr2.png').convert('RGB')
G1 = D1.crop((1075, 380, 1250, 530)); G2 = D2.crop((2150, 760, 2500, 1060))
def tile(g, w, h):
    tw, th = g.size; t = Image.new('RGB', (tw * 2, th * 2))
    t.paste(g, (0, 0)); t.paste(g.transpose(Image.FLIP_LEFT_RIGHT), (tw, 0)); t.paste(g.transpose(Image.FLIP_TOP_BOTTOM), (0, th)); t.paste(g.transpose(Image.ROTATE_180), (tw, th))
    o = Image.new('RGB', (w, h))
    for x in range(0, w, t.width):
        for y in range(0, h, t.height): o.paste(t, (x, y))
    return o
meta = json.load(open('../sprites.json'))
arts = {it['name']: it['art'] for it in B.L}
W = 1600; CARD = 392; GAP = 8; CH = 150 + 62
order = {'玩家': [], '敌人': [], 'Boss': [], '弹壳': []}
for n, m in meta.items(): order[m['group']].append(n)
secs = [('玩家子弹（含 T3、火箭尾焰 2 帧、激光 3 级、炮台 2 色）', order['玩家'], (251, 191, 36)), ('敌人子弹', order['敌人'], (244, 63, 94)), ('Boss 子弹', order['Boss'], (192, 38, 211)), ('弹壳', order['弹壳'], (251, 154, 23))]
rows = sum((len(l) + 3) // 4 for _, l, _ in secs)
H = 190 + rows * (CH + 8) + len(secs) * 48 + 40
im = Image.new('RGB', (W, H), (22, 17, 15)); d = ImageDraw.Draw(im)
d.text((20, 16), '子弹 / 弹壳 · 最终切图总览（final）', font=font(40), fill=(255, 226, 120))
d.text((20, 70), f'共 {len(meta)} 个精灵 × @1x / @2x（@2x 严格 = @1x 的 2 倍）。每格：左 = 游戏内 1:1（CSS 像素，实机地面），右 = 放大 4×（母稿直出）；下方 = 文件名与尺寸。', font=font(18, False), fill=(222, 212, 200))
d.text((20, 98), '描边 #120605；朝右(+x)；弹壳水平放、底缘在左。T3 = 金色外光圈 + 略放大；火箭 f1/f2 弹体不变只换尾焰（建议 12 fps 交替）。Boss 荆棘魔球刺已收短（唯一与确认版不同的造型）。', font=font(18, False), fill=(222, 212, 200))
d.text((20, 126), '画布尺寸 = 画出来的显示尺寸（@1x 像素 = 游戏 CSS 像素，@2x 文件在 DPR≥1.5 时用并按 ÷2 画）。文件名后 ◎ = 锚点不在画布中心（激光）。', font=font(18, False), fill=(222, 212, 200))
y = 170
for title, names, col in secs:
    d.rectangle([20, y + 6, 30, y + 36], fill=col); d.text((42, y + 4), title, font=font(24), fill=col); y += 48
    for i, n in enumerate(names):
        x = 12 + (i % 4) * (CARD + GAP); yy = y + (i // 4) * (CH + 8)
        d.rounded_rectangle([x, yy, x + CARD - 1, yy + CH - 1], 8, fill=(34, 27, 24))
        a = arts[n]; m = meta[n]
        p1 = tile(G1, 64, 52); s1 = Image.fromarray(a.out(1)); p1.paste(s1, ((64 - s1.width) // 2, (52 - s1.height) // 2), s1)
        p4 = tile(G2, 98, 74).resize((196, 148), Image.BICUBIC); s4 = Image.fromarray(a.out(4)); p4.paste(s4, ((196 - s4.width) // 2, (148 - s4.height) // 2), s4)
        im.paste(p1, (x + 8, yy + 8 + 14)); im.paste(p4, (x + 80, yy + 6))
        d.rectangle([x + 8, yy + 22, x + 71, yy + 73], outline=(0, 0, 0), width=2); d.rectangle([x + 80, yy + 6, x + 275, yy + 153], outline=(0, 0, 0), width=2)
        d.text((x + 12, yy + 26), '1:1', font=font(13), fill=(255, 255, 255)); d.text((x + 84, yy + 134), '4×', font=font(14), fill=(255, 255, 255))
        # 右侧信息：尺寸
        tx = x + 284
        d.text((tx, yy + 8), '画布', font=font(14, False), fill=(190, 180, 170)); d.text((tx, yy + 26), f"{m['canvas_1x'][0]}×{m['canvas_1x'][1]}", font=font(16), fill=(255, 240, 200))
        d.text((tx, yy + 54), '可见', font=font(14, False), fill=(190, 180, 170)); d.text((tx, yy + 72), f"{m['visible_1x'][0]:g}×{m['visible_1x'][1]:g}", font=font(16), fill=(130, 220, 160))
        d.text((tx, yy + 100), '锚点', font=font(14, False), fill=(190, 180, 170)); d.text((tx, yy + 118), f"{m['anchor_norm'][0]:.3f},0.5", font=font(15), fill=(255, 214, 120))
        d.text((x + 10, yy + 158), n + (' ◎' if m['anchor_px_1x'][0] != m['canvas_1x'][0] / 2 else ''), font=font(17), fill=(255, 240, 200))
        d.text((x + 10, yy + 182), m['cn'], font=font(14, False), fill=(205, 197, 188))
    y += ((len(names) + 3) // 4) * (CH + 8)
im = im.crop((0, 0, W, y + 20)); im.save('../overview_final.png', optimize=True); print(im.size)
