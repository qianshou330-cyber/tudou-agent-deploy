#!/usr/bin/env python3
"""[PANELFIT] 修前/修后对比拼图。读 gaps/panelfit/shots/{before,after}/，写 gaps/panelfit/compare/。"""
import pathlib
from PIL import Image, ImageDraw, ImageFont
D = pathlib.Path('/workspace/share/uploaded_game/gaps/panelfit'); B, A, C = D / 'shots/before', D / 'shots/after', D / 'compare'
C.mkdir(exist_ok=True)
FONT = next((p for p in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'] if pathlib.Path(p).exists()), None)
def font(n): return ImageFont.truetype(FONT, n) if FONT else ImageFont.load_default()
SIZES = ['320x568', '360x640', '375x667', '390x844', '412x915']
def grid(cols, title, out, colw=None):
    """cols: [(标签, 路径, 边框色)]"""
    ims = [Image.open(p) for _, p, _ in cols]
    h = max(i.height for i in ims); pad = 24; head = 90
    W = sum(i.width for i in ims) + pad * (len(ims) + 1)
    o = Image.new('RGB', (W, h + head + pad), (24, 24, 28)); d = ImageDraw.Draw(o)
    d.text((pad, 10), title, fill=(255, 255, 255), font=font(30))
    x = pad
    for (lab, _, col), im in zip(cols, ims):
        d.text((x, 50), lab, fill=col, font=font(26)); o.paste(im, (x, head)); d.rectangle([x - 3, head - 3, x + im.width + 2, head + im.height + 2], outline=col, width=3); x += im.width + pad
    o.save(out); return out
RED, GRN, GRY = (248, 113, 113), (74, 222, 128), (200, 200, 200)
made = []
for s in SIZES:
    made.append(grid([('修前·刚进房', B / f'{s}_room_guest.png', RED), ('修前·面板被横划后（同牵手截图）', B / f'{s}_room_guest_scrolled.png', RED),
                      ('修后·同场景', A / f'{s}_room_guest_scrolled.png', GRN), ('修后·滚到底', A / f'{s}_room_guest_bottom.png', GRN)],
                     f'联机房间 2 人（好友视角）{s}　左：release_roomcap　右：release_panelfit', C / f'room_{s}.png'))
    made.append(grid([('修前', B / f'{s}_lobby_entry.png', RED), ('修后', A / f'{s}_lobby_entry.png', GRN),
                      ('修前·房主', B / f'{s}_room_host.png', RED), ('修后·房主', A / f'{s}_room_host.png', GRN),
                      ('修前·排队', B / f'{s}_room_queue.png', RED), ('修后·排队', A / f'{s}_room_queue.png', GRN)],
                     f'联机大厅输房号 / 房主视角 / 排队面板 {s}', C / f'lobby_host_queue_{s}.png'))
# 五种尺寸总览：每列一个尺寸，上排修前（被横划后），下排修后
def overview(name, fb, fa, title):
    ims_b = [Image.open(B / fb.format(s)) for s in SIZES]; ims_a = [Image.open(A / fa.format(s)) for s in SIZES]
    sc = 0.5; ims_b = [i.resize((int(i.width * sc), int(i.height * sc))) for i in ims_b]; ims_a = [i.resize((int(i.width * sc), int(i.height * sc))) for i in ims_a]
    pad = 20; head = 70; lab = 40; hb = max(i.height for i in ims_b); ha = max(i.height for i in ims_a)
    W = sum(i.width for i in ims_b) + pad * 6; H = head + lab + hb + pad + lab + ha + pad
    o = Image.new('RGB', (W, H), (24, 24, 28)); d = ImageDraw.Draw(o); d.text((pad, 14), title, fill=(255, 255, 255), font=font(28))
    x = pad
    for s, ib, ia in zip(SIZES, ims_b, ims_a):
        d.text((x, head), f'{s} 修前', fill=RED, font=font(20)); o.paste(ib, (x, head + lab))
        y2 = head + lab + hb + pad; d.text((x, y2), f'{s} 修后', fill=GRN, font=font(20)); o.paste(ia, (x, y2 + lab)); x += ib.width + pad
    o.save(C / name); return C / name
made.append(overview('overview_room_5sizes.png', '{}_room_guest_scrolled.png', '{}_room_guest_scrolled.png', '联机房间 2 人，五种尺寸总览（上：修前被横划后＝牵手截图现象；下：修后）'))
made.append(overview('overview_lobby_entry_5sizes.png', '{}_lobby_entry.png', '{}_lobby_entry.png', '联机大厅输房号，五种尺寸总览（上：修前；下：修后）'))
# 桌面修前修后
DB, DA = D / 'shots/desktop_before', D / 'shots/desktop_after'
for s in ['1280x720', '1920x1080']:
    for sc in ['room_guest', 'lobby_entry', 'end_coop_host']:
        if (DB / f'{s}_{sc}.png').exists() and (DA / f'{s}_{sc}.png').exists():
            made.append(grid([('修前', DB / f'{s}_{sc}.png', GRY), ('修后', DA / f'{s}_{sc}.png', GRY)], f'桌面 {s} {sc}（应一致；背景是实时游戏画面，会有动态差异）', C / f'desktop_{s}_{sc}.png'))
for m in made: print(m)
