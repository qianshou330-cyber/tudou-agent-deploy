"""全部子弹/弹壳的设计。每个函数返回 Art。朝右(+x)。"""
import math
from art_lib import *

GOLD = '#f5c14a'

def _t3(a, t3):
    if t3: a.set_aura(GOLD, 1.5, 0.95)
    return a

def ogive(L, h, nose, x0=None):
    """子弹外形：平后端 + 椭圆弹头。L 总长，h 半高，nose 弹头长。以中心对齐。"""
    x0 = -L / 2; xs = x0 + L - nose
    top = [(x0, -h), (xs, -h)]
    for i in range(1, 13):
        u = i / 12; top.append((xs + nose * u, -h * (1 - u ** 2.3) ** 0.5))
    bot = [(x, -y) for x, y in reversed(top[:-1])]
    return rpoly(top + bot, 0.8)

# ---------------- 玩家 ----------------
def smg(t3=False):
    a = Art(32, 22, lw=1.7, sc=1.16 if t3 else 1.0, seed=11)
    body = ogive(15, 3.2, 6)
    a.part(body.intersection(box(-3.4, -9, 9, 9)), '#fbbf24', '#d98a0a', hi=hline(-2.2, -1.75, 4.2, -1.5, 1.0), hi_col='#fff6c2')
    a.part(body.intersection(box(-9, -9, -3.4, 9)), '#f2760f', '#c2490a')
    a.line(LineString([(-3.4, -3.3), (-3.4, 3.3)]), 0.8)
    if t3: a.paint(hline(-1.0, -0.2, 5.5, -0.2, 1.3), '#ffffff', body)
    return _t3(a, t3).render()

def pistol(t3=False):
    a = Art(36, 24, lw=1.8, sc=1.14 if t3 else 1.0, seed=12)
    body = ogive(18, 3.9, 7.5)
    a.part(body.intersection(box(-5.2, -9, 12, 9)), '#60a5fa', '#2f6fd0', hi=hline(-3.2, -2.0, 3.6, -1.8, 1.15), hi_col='#e6f3ff')
    a.part(body.intersection(box(-12, -9, -5.2, 9)), '#3b7be0', '#2556b0')
    a.part(body.intersection(box(-5.6, -9, -3.7, 9)), '#fbbf24', '#d98a0a')
    a.line(LineString([(-5.6, -4), (-5.6, 4)]), 0.7); a.line(LineString([(-3.7, -4), (-3.7, 4)]), 0.7)
    if t3: a.paint(hline(-1.0, 0, 6.0, 0, 1.4), '#ffffff', body)
    return _t3(a, t3).render()

def shotgun(t3=False):
    a = Art(32, 24, lw=1.7, sc=1.2 if t3 else 1.0, seed=13)
    ball = ell(1.8, 0, 4.7)
    tail = poly([(-8.2, 0), (1.5, -3.9), (1.5, 3.9)])
    sh = unary_union([ball, tail]).buffer(0.25)
    a.part(sh, '#fb923c', '#d9560c', hi=ell(3.2, -1.9, 1.7, 1.2, -0.5), hi_col='#fff0d0')
    a.part(sh.intersection(box(-9, -9, -2.2, 9)), '#fcd34d', '#e5a50a')
    if t3: a.paint(ell(3.4, -1.7, 1.2, 0.9), '#ffffff', sh)
    return _t3(a, t3).render()

def rocket(t3=False, frame=1):
    a = Art(52, 30, lw=1.7, sc=1.12 if t3 else 1.0, seed=14)
    # 火焰（尾部）：f1 = 长焰；f2 = 短而宽的焰（弹体不变，只变尾焰）
    if frame == 1:
        fl = poly([(-10, -3.0), (-14, -4.4), (-19.5, 0), (-14, 4.4), (-10, 3.0)])
        fl = fl.buffer(-0.6).buffer(0.9)
        a.part(fl, '#ff7a1c', '#d9480f')
        a.part(ell(-13.4, 0, 3.8, 2.2).intersection(fl), '#fde047', None)
        a.part(ell(-12.0, 0, 1.9, 1.1), '#fffbe0', None)
    else:
        fl = poly([(-10, -3.2), (-13.2, -5.4), (-16.8, -1.6), (-18.3, 0.3), (-16.2, 2.0), (-13.2, 5.2), (-10, 3.2)])
        fl = fl.buffer(-0.6).buffer(0.9)
        a.part(fl, '#ff7a1c', '#d9480f')
        a.part(ell(-12.6, 0, 3.4, 2.7).intersection(fl), '#fde047', None)
        a.part(ell(-11.6, 0, 1.6, 1.3), '#fffbe0', None)
    # 尾翼
    for sgn in (-1, 1):
        a.part(rpoly([(-11.5, sgn * 3.3), (-12.5, sgn * 7.4), (-5.8, sgn * 3.3)], 0.5), '#ea580c', '#9a3412')
    # 箭身
    body = rpoly([(-11, -3.7), (6, -3.7), (6, 3.7), (-11, 3.7)], 0.9)
    a.part(body, '#fff0d6', '#e2b97c', hi=hline(-8, -2.2, 3.5, -2.2, 1.0), hi_col='#ffffff')
    a.part(body.intersection(box(-6.5, -9, -4.0, 9)), '#f97316', '#c2410c')
    # 弹头
    nose = poly([(5.5, -3.7), (8.5, -3.2), (12.2, 0), (8.5, 3.2), (5.5, 3.7)]).buffer(-0.5).buffer(0.5)
    a.part(nose, '#f97316', '#c2410c', hi=ell(7.8, -1.7, 1.5, 0.9, -0.3), hi_col='#ffd9a8')
    a.line(LineString([(5.8, -3.7), (5.8, 3.7)]), 0.8)
    return _t3(a, t3).render()

def watch(t3=False):
    a = Art(40, 22, lw=1.6, sc=1.15 if t3 else 1.0, seed=15)
    for sgn in (-1, 1):   # 尾羽
        a.part(rpoly([(-6.0, sgn * 1.4), (-11.5, sgn * 5.0), (-9.4, sgn * 0.9)], 0.4), '#f0f9ff', '#b4dbef')
    a.part(poly([(5.0, -1.25), (13.2, 0), (5.0, 1.25)]).buffer(0.2), '#e2e8f0', '#94a3b8')       # 针尖
    barrel = rpoly([(-4.6, -2.6), (5.2, -2.6), (5.2, 2.6), (-4.6, 2.6)], 0.9)
    a.part(barrel, '#38bdf8', '#0e86c8', hi=hline(-3, -1.5, 3.8, -1.5, 0.95), hi_col='#d6f2ff')
    a.part(rpoly([(-6.4, -3.3), (-4.4, -3.3), (-4.4, 3.3), (-6.4, 3.3)], 0.5), '#0e7490', '#0a4f63')   # 针座
    a.line(LineString([(1.2, -2.6), (1.2, 2.6)]), 0.7)
    if t3: a.paint(hline(-2.0, 0.3, 4.2, 0.3, 1.1), '#ffffff', barrel)
    return _t3(a, t3).render()

def laser(tier=1):
    col = {1: ('#cfe3f3', '#8fb2cf', '#ffffff'), 2: ('#60a5fa', '#2f6fd0', '#e6f3ff'), 3: ('#f5c14a', '#d4891a', '#fff6c2')}[tier]
    a = Art(48, 20, lw=1.8, seed=16 + tier)
    sl = capsule(-17, 17, 3.7)
    a.part(sl, col[0], col[1])
    a.part(ell(13.4, 0, 4.9, 4.5), col[0], col[1])                      # 弹头：更亮更大的光团
    a.part(capsule(-15, 14.5, 1.6), '#ffffff', None)
    a.part(ell(13.6, 0, 2.7, 2.5), '#ffffff', None)
    return a.render()

def turret(cyan=False):
    c = ('#22d3ee', '#0e9ab8', '#d6faff') if cyan else ('#34d399', '#12936a', '#d3fae9')
    a = Art(28, 16, lw=1.7, seed=21 + cyan)
    sh = rpoly([(-8.6, 0), (-4, -4.1), (5.2, -4.1), (9, 0), (5.2, 4.1), (-4, 4.1)], 1.0)
    a.part(sh, c[0], c[1], hi=hline(-2.5, -2.3, 4.0, -2.3, 1.0), hi_col=c[2])
    a.part(capsule(-4.2, 5.6, 1.2), '#ffffff', None)
    a.line(LineString([(-4.0, -4.0), (-4.0, 4.0)]), 0.7)
    return a.render()

# ---------------- 敌人 / Boss ----------------
def spitter():
    a = Art(28, 28, lw=1.9, seed=31)
    sh = unary_union([ell(0, 0, 6.9), ell(-5.2, -5.0, 2.1), ell(5.4, 5.2, 1.7), ell(6.8, -3.6, 1.2)])
    a.part(sh, '#f43f5e', '#b4163f', shade_k=1.5)
    a.part(ell(-2.3, -2.4, 2.5, 1.8, -0.7), '#ffe4e6', None)
    a.part(ell(2.3, 2.6, 1.5, 1.3), '#7a1030', None)
    return a.render()

def sniper():
    a = Art(40, 20, lw=1.9, seed=32)
    for sgn in (-1, 1):
        a.part(rpoly([(-8.8, sgn * 1.4), (-13.8, sgn * 5.4), (-11.5, sgn * 0.8)], 0.4), '#7e22ce', '#4c1180')
    head = poly([(-8.5, -3.2), (2.5, -3.2), (13.2, 0), (2.5, 3.2), (-8.5, 3.2)]).buffer(-0.7).buffer(0.7)
    a.part(head, '#a855f7', '#6a22b8', hi=hline(-6, -1.6, 4.5, -1.2, 1.0), hi_col='#f1e0ff')
    a.part(poly([(2.5, -3.2), (13.2, 0), (2.5, 3.2), (5.2, 0)]).buffer(-0.3).buffer(0.3), '#fb7185', '#c01c47')   # 红色矛尖
    a.line(LineString([(-2.0, -3.1), (-2.0, 3.1)]), 0.8)
    return a.render()

def inferno():
    a = Art(34, 34, lw=1.9, seed=33)
    a.part(star(0, 0, 10.2, 5.2, 6, -0.4, skew=0.26), '#e11d48', '#9c1034', shade_k=1.5)
    a.part(star(0, 0, 6.8, 3.4, 6, -0.2, skew=0.26), '#fb923c', '#d9560c', shade_k=1.0)
    a.part(ell(0, 0.2, 2.9), '#fde68a', None)
    a.part(ell(-0.7, -0.8, 1.2, 0.9), '#fffdf0', None)
    return a.render()

def boss():
    a = Art(34, 34, lw=1.9, seed=34)
    a.part(star(0, 0, 8.9, 6.1, 8, math.pi / 8), '#c026d3', '#7a1a8c', shade_k=1.5)
    a.part(ell(0, 0, 5.4), '#a21caf', '#6d1478', hi=ell(-1.8, -2.0, 2.0, 1.4, -0.7), hi_col='#f5c2ff')
    a.part(ell(-1.9, -2.0, 1.25, 0.9, -0.7), '#fdf4ff', None)
    return a.render()

def boss_final():
    a = Art(36, 36, lw=1.9, seed=35)
    beads = unary_union([ell(9.1 * math.cos(k * math.pi / 3 + 0.3), 9.1 * math.sin(k * math.pi / 3 + 0.3), 1.9) for k in range(6)])
    a.part(unary_union([ell(0, 0, 8.2), beads]), '#8b5cf6', '#5224b8', shade_k=1.4)
    a.part(ell(0, 0, 5.4), '#1a0b33', None)
    a.part(star(0, 0, 4.6, 0.9, 4, 0), '#f0abfc', None)      # 核心里的洋红十字星芒（不是眼睛）
    a.part(ell(0, 0, 1.0), '#ffffff', None)
    return a.render()

# ---------------- 弹壳（水平放，底缘在左） ----------------
def _shell(L, H, rimH, base, shade, hi, rimc, rimsh, neck=0.8, cw=20, ch=14, seed=41, cap=None, capL=0, lw=1.3):
    a = Art(cw, ch, lw=lw, seed=seed, shade_off=(-0.2, -0.6))
    x0 = -L / 2
    body = poly([(x0, -H / 2), (L / 2 - 1.2, -H / 2), (L / 2, -H / 2 * neck), (L / 2, H / 2 * neck), (L / 2 - 1.2, H / 2), (x0, H / 2)])
    a.part(body, base, shade, hi=hline(x0 + 2.6, -H / 2 + 0.75, L / 2 - 1.6, -H / 2 + 0.75, 0.8), hi_col=hi)
    if cap:
        a.part(body.intersection(box(x0 - 1, -9, x0 + capL, 9)), cap[0], cap[1])
        a.line(LineString([(x0 + capL, -H / 2), (x0 + capL, H / 2)]), 0.6)
    a.part(rpoly([(x0 - 0.9, -rimH / 2), (x0 + 0.7, -rimH / 2), (x0 + 0.7, rimH / 2), (x0 - 0.9, rimH / 2)], 0.25), rimc, rimsh)
    a.paint(ell(L / 2 - 0.15, 0, 0.55, H / 2 * neck * 0.8), '#3a1a08', None)    # 弹口暗洞
    return a.render()

def shell_smg():     return _shell(7.6, 2.4, 3.0, '#fbd02e', '#d99a0a', '#fff6c0', '#c98a14', '#8f5c08', neck=0.78, seed=41)
def shell_pistol():  return _shell(8.6, 3.9, 4.8, '#fb9a17', '#d46a08', '#ffe0a0', '#c2601a', '#8a3a0a', neck=0.82, seed=42)
def shell_shotgun(): return _shell(7.8, 5.4, 6.0, '#ef4444', '#b01c1c', '#ffc2c2', '#fbbf24', '#c98a14', neck=0.92, seed=43, cap=('#fbbf24', '#d98a0a'), capL=2.8, lw=1.3)
