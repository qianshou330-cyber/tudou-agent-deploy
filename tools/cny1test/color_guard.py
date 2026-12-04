#!/usr/bin/env python3
"""[CNY1] P1-④ 新春功能色对比度自动守卫（4 场景 × 2 新春主题 = 8 组）：
校验 W1 荒漠黄昏 / W6 毒雾丛林 / W11 冰原之夜 / W16 熔岩炼狱 在「瑞雪迎春」与「红火新春」下：
  1. 战斗地面与敌方弹幕（#FF2A55 / #F43F5E）CIE Lab ΔE ≥ 35；
  2. 战斗地面与经验材料（#4DFF4D）ΔE ≥ 45；
  3. 战斗地面与稀有宝箱（#FFD700）ΔE ≥ 40；
  4. 采样地面像素中高饱和大红/亮金占比 < 2%（绝不让新春装饰盖住功能色）。
"""
import argparse, datetime, io, math, pathlib, statistics, sys
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8206/')
ap.add_argument('--out', default='docs/v21_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
R = Rec(out, 'color_guard')


def srgb_to_lab(rgb):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = lin(rgb[0]), lin(rgb[1]), lin(rgb[2])
    x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047
    y = (r * 0.2126729 + g * 0.7151522 + b * 0.0721750) / 1.00000
    z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / 1.08883
    def f(t):
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t + 16 / 116)
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(rgb1, rgb2):
    l1, a1, b1 = srgb_to_lab(rgb1)
    l2, a2, b2 = srgb_to_lab(rgb2)
    return math.sqrt((l1 - l2) ** 2 + (a1 - a2) ** 2 + (b1 - b2) ** 2)


def is_loud_red_or_gold(r, g, b):
    # 高饱和亮红或亮金判定
    mx, mn = max(r, g, b), min(r, g, b)
    if mx < 165 or (mx - mn) < 85:
        return False
    # 大红（R 主导，G/B 显著偏低）
    if r == mx and r >= 185 and g <= 95 and b <= 105:
        return True
    # 亮金（R/G 高，B 显著偏低）
    if r >= 205 and g >= 160 and b <= 85:
        return True
    return False


FUNC_COLORS = {
    'enemy_bullet': (244, 63, 94),   # #F43F5E
    'enemy_bullet_hi': (255, 42, 85), # #FF2A55
    'exp_mat': (77, 255, 77),        # #4DFF4D
    'crate_gold': (255, 215, 0),     # #FFD700
}

SCENES = [(1, 'W1荒漠黄昏'), (6, 'W6毒雾丛林'), (11, 'W11冰原之夜'), (16, 'W16熔岩炼狱')]
PHASES = [('warm', '瑞雪迎春'), ('red', '红火新春')]

with sync_playwright() as p:
    b = launch(p)
    for ph, ph_label in PHASES:
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
        ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
        pg = ctx.new_page()
        boot(pg, a.url + f'?nosplash=1&tutorial=0&rctest=1&gl=0&cny_phase={ph}')
        pg.wait_for_function("() => window.__cny1 && window.__cny1.lobbyAtlasReady", timeout=10000)
        pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
        pg.wait_for_timeout(200)
        pg.evaluate("() => document.getElementById('startBtn').click()")
        pg.wait_for_timeout(600)

        for wave_num, sc_name in SCENES:
            # 切至对应波次（清理怪/子弹，只采样纯地表含新春暗纹的 4 个空旷区块）
            pg.evaluate(f"""() => {{
              if (window.__dbg && window.__dbg.startWave) window.__dbg.startWave({wave_num});
              const g = window.__dbg.game;
              if (g) {{
                g.enemies = []; g.bullets = []; g.enemyBullets = []; g.drops = []; g.spawns = []; g.trees = [];
                g.player.invuln = 30; g.player.x = 0; g.player.y = 0;
              }}
            }}""")
            pg.wait_for_timeout(320)
            png = pg.screenshot()
            im = Image.open(io.BytesIO(png)).convert('RGB')
            # 在避开中心角色和顶部 HUD 的 4 个战场地面框采样
            boxes = [(40, 180, 150, 310), (240, 180, 350, 310), (40, 520, 150, 650), (240, 520, 350, 650)]
            rs, gs, bs = [], [], []
            loud = 0
            total = 0
            for x0, y0, x1, y1 in boxes:
                for y in range(y0, y1, 3):
                    for x in range(x0, x1, 3):
                        r, g, b_ = im.getpixel((x, y))
                        rs.append(r); gs.append(g); bs.append(b_)
                        total += 1
                        if is_loud_red_or_gold(r, g, b_):
                            loud += 1
            med = (int(statistics.median(rs)), int(statistics.median(gs)), int(statistics.median(bs)))
            de_eb = round(min(delta_e(med, FUNC_COLORS['enemy_bullet']), delta_e(med, FUNC_COLORS['enemy_bullet_hi'])), 1)
            de_mat = round(delta_e(med, FUNC_COLORS['exp_mat']), 1)
            de_cr = round(delta_e(med, FUNC_COLORS['crate_gold']), 1)
            loud_pct = round(loud * 100.0 / max(1, total), 2)
            ok = (de_eb >= 35.0 and de_mat >= 45.0 and de_cr >= 40.0 and loud_pct < 2.0)
            R.check(f'P1-④ 配色守卫：{ph_label} × {sc_name}', ok, {
                'ground_median_rgb': med, 'dE_enemy_bullet': de_eb, 'dE_exp_mat': de_mat,
                'dE_crate_gold': de_cr, 'loud_red_gold_pct': loud_pct
            })
        ctx.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
