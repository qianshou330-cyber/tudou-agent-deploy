#!/usr/bin/env python3
"""[TELFIX] 远程怪蓄力预警异常膨胀（巨型粉色/紫色/蓝色圆盘）专项复现与修复验收（6 项 + 修前/修后实机并排对照图）。"""
import argparse, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FONT_PATH = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'


def count_pink_disc_pixels(pg):
    """统计主画布 #gameCanvas 中精确匹配 spitter 蓄力粉色 #f472b6 (244,114,182) 或近粉高饱和的像素数。"""
    return pg.evaluate("""() => {
        const cv = document.getElementById('gameCanvas');
        const c = cv.getContext('2d');
        const w = cv.width, h = cv.height;
        const d = c.getImageData(0, 0, w, h).data;
        let exactPink = 0, nearPink = 0;
        for (let i = 0; i < d.length; i += 4) {
            const R = d[i], G = d[i + 1], B = d[i + 2], A = d[i + 3];
            if (A < 180) continue;
            if (Math.abs(R - 244) <= 12 && Math.abs(G - 114) <= 12 && Math.abs(B - 182) <= 12) {
                exactPink++;
            }
            if (R > 215 && B > 150 && R - G > 90 && B - G > 35) {
                nearPink++;
            }
        }
        return { w, h, exactPink, nearPink, total: w * h };
    }""")


def make_side_by_side(before_png: pathlib.Path, after_png: pathlib.Path, out_jpg: pathlib.Path, title_l: str, title_r: str):
    im_l = Image.open(before_png).convert('RGB')
    im_r = Image.open(after_png).convert('RGB')
    h = max(im_l.height, im_r.height)
    bar = 54
    gap = 12
    W = im_l.width + im_r.width + gap
    H = h + bar
    canvas = Image.new('RGB', (W, H), (18, 20, 28))
    canvas.paste(im_l, (0, bar))
    canvas.paste(im_r, (im_l.width + gap, bar))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype(FONT_PATH, 18)
    except Exception:
        font = ImageFont.load_default()
    draw.rectangle([0, 0, im_l.width, bar], fill=(120, 22, 58))
    draw.rectangle([im_l.width + gap, 0, W, bar], fill=(18, 84, 62))
    draw.text((10, 15), title_l, fill=(255, 240, 246), font=font)
    draw.text((im_l.width + gap + 10, 15), title_r, fill=(235, 255, 245), font=font)
    canvas.save(out_jpg, 'JPEG', quality=90)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--url', default='http://127.0.0.1:8209/')
    ap.add_argument('--out', default='docs/v202_build')
    ap.add_argument('--expect-ver', default='2.0.2')
    ap.add_argument('--expect-theme', default='winter')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'
    shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'telfix_test')

    before_png = shots / '_tmp_telfix_before_m390.png'
    after_png = shots / '_tmp_telfix_after_m390.png'
    pair_jpg = shots / 'telfix_before_after_m390.jpg'
    d1280_jpg = shots / 'telfix_after_d1280.jpg'

    errs, bad_reqs = [], []

    def attach_guards(pg):
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('response', lambda r: bad_reqs.append((r.status, r.url))
              if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url else None)

    with sync_playwright() as p:
        # ---- Part 1: ?telfix=0 复现巨型粉色圆盘（Arena 世界坐标 [-680, +680]） ----
        b1 = launch(p)
        try:
            ctx = b1.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            attach_guards(pg)
            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=0&telfix=0')
            start_single(pg)
            pg.wait_for_timeout(350)
            god(pg)

            # 1a. 验证 ?telfix=0 下射程外（460px）spitter 的 aiTimer 持续跌成负数
            drift = pg.evaluate("""async () => {
                const g = window.__dbg.game;
                g.enemies = []; g.spawns = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = [];
                g.player.x = -140; g.player.y = 120; g.camera.x = -140; g.camera.y = 120;
                for (const w of (g.weapons || [])) w.cd = 999;
                const sp = {
                    id: 91001, kind: 'spitter', boss: false, elite: false,
                    x: 200, y: -190, vx: 0, vy: 0, radius: 16,
                    hp: 999999, maxHp: 999999, dmg: 1, speed: 0, color: '#f472b6',
                    hitFlash: 0, spawnAnim: 0, aiState: 'move', aiTimer: 0.05, dead: false
                };
                g.enemies = [sp];
                await new Promise(r => setTimeout(r, 450));
                return {
                    on: window.__telfix && window.__telfix.on,
                    dist: Math.round(Math.hypot(sp.x - g.player.x, sp.y - g.player.y)),
                    aiTimerAfter450ms: sp.aiTimer,
                };
            }""")

            # 1b. 模拟风筝 26 秒后的 aiTimer = -26（距玩家 460px，w≈75.3，粉盘中心飞 460px 正好落在玩家与屏幕正中央！）
            pg.evaluate("""async () => {
                const g = window.__dbg.game;
                g.spawns = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = []; g.muzzleFlashes = [];
                g.player.x = -140; g.player.y = 120; g.camera.x = -140; g.camera.y = 120;
                for (const w of (g.weapons || [])) w.cd = 999;
                const sp = g.enemies[0];
                sp.x = 200; sp.y = -190; sp.speed = 0; sp.aiTimer = -26.0; sp._auTel = 0;
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
            }""")
            px_before = count_pink_disc_pixels(pg)
            w_before = pg.evaluate("() => window.AnimUpgrade.telegraphWindow(window.__dbg.game.enemies[0])")
            pg.screenshot(path=str(before_png))

            R.check(
                'TELFIX-1 ?telfix=0 完整复现巨型粉色圆盘（射程外 aiTimer 负漂 + w>50 + 巨面积 #f472b6 实心圆）',
                (drift['on'] is False) and drift['dist'] >= 450 and drift['aiTimerAfter450ms'] < -0.15
                and w_before > 50 and px_before['nearPink'] > 30000 and px_before['exactPink'] > 5000,
                {'drift': drift, 'w_before': round(w_before, 2), 'px_before': px_before},
            )
            ctx.close()
        finally:
            b1.close()

        # ---- Part 2: 默认修复开启（390 手机）：射程外零负漂、射程内柔和蓄力珠、极值防爆、四类怪+冰冻+联机队友 ----
        b2 = launch(p)
        try:
            ctx = b2.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            attach_guards(pg)
            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=0')
            start_single(pg)
            pg.wait_for_timeout(350)
            god(pg)

            # T2: 4 类远程/闪现怪全在合法场内且位于射程外，持续运行 900ms，aiTimer 恒 === 0（绝不负漂）、零粉盘
            t2 = pg.evaluate("""async () => {
                const g = window.__dbg.game;
                g.spawns = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = []; g.muzzleFlashes = [];
                g.player.x = -140; g.player.y = 120; g.camera.x = -140; g.camera.y = 120;
                for (const w of (g.weapons || [])) w.cd = 999;
                const mk = (id, kind, x, y) => ({
                    id, kind, boss: false, elite: false, x, y, vx: 0, vy: 0, radius: 16,
                    hp: 999999, maxHp: 999999, dmg: 1, speed: 0, color: '#f472b6',
                    hitFlash: 0, spawnAnim: 0, aiState: 'move', aiTimer: 0.05, dead: false, s2Freeze: 0
                });
                g.enemies = [
                    mk(92001, 'spitter',  200, -190),  // dist=460 (>440)
                    mk(92002, 'sniper',   340, -240),  // dist=600 (>560)
                    mk(92003, 'inferno',  220,  440),  // dist=481 (>440)
                    mk(92004, 'ghost',   -510, -170),  // dist=470 (>420)
                ];
                await new Promise(r => setTimeout(r, 900));
                return {
                    on: window.__telfix && window.__telfix.on,
                    timers: g.enemies.map(e => ({
                        kind: e.kind,
                        dist: Math.round(Math.hypot(e.x - g.player.x, e.y - g.player.y)),
                        t: e.aiTimer,
                        w: window.AnimUpgrade.telegraphWindow(e),
                    }))
                };
            }""")
            px_out = count_pink_disc_pixels(pg)
            R.check(
                'TELFIX-2 默认开启：四类怪射程外久留 aiTimer 稳停 0 绝不负漂、无假预警、零粉色大圆盘',
                t2['on'] is True
                and all(item['t'] == 0 and item['w'] == 0 for item in t2['timers'])
                and px_out['exactPink'] < 500,
                {'t2': t2, 'px_out': px_out},
            )

            # T3: 射程外零假预警 & 射程内正常柔和蓄力珠（并截修后图拼并排对照图）
            t3 = pg.evaluate("""async () => {
                const g = window.__dbg.game;
                g.spawns = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = []; g.muzzleFlashes = [];
                g.player.x = -140; g.player.y = 120; g.camera.x = -140; g.camera.y = 120;
                for (const w of (g.weapons || [])) w.cd = 999;
                const spFar = {
                    id: 93001, kind: 'spitter', boss: false, elite: false,
                    x: 200, y: -190, vx: 0, vy: 0, radius: 16,
                    hp: 999999, maxHp: 999999, dmg: 1, speed: 0, color: '#f472b6',
                    hitFlash: 0, spawnAnim: 0, aiState: 'move', aiTimer: 0, dead: false, s2Freeze: 0
                };
                const wFar = window.AnimUpgrade.telegraphWindow(spFar);

                // 同框放：右上射程外 spFar(无大粉盘) + 视野射程内正在蓄力的 spNear(粉珠) & snNear(紫珠)
                const spNear = Object.assign({}, spFar, { id: 93002, x: -140 + 115, y: 120 - 95, aiTimer: 0.12 });
                const snNear = Object.assign({}, spFar, { id: 93003, kind: 'sniper', color: '#c084fc', x: -140 - 105, y: 120 - 125, aiTimer: 0.22 });
                g.enemies = [spFar, spNear, snNear];
                const wNear = window.AnimUpgrade.telegraphWindow(spNear);
                await new Promise(r => requestAnimationFrame(() => {
                    spFar.aiTimer = 0; spNear.aiTimer = 0.14; snNear.aiTimer = 0.22;
                    requestAnimationFrame(r);
                }));
                return { wFar, wNear };
            }""")
            px_after = count_pink_disc_pixels(pg)
            pg.screenshot(path=str(after_png))
            make_side_by_side(
                before_png, after_png, pair_jpg,
                '修前 (?telfix=0)：风筝26s 爆成467px粉盘',
                '修后 (默认)：5~8px柔和蓄力珠，无大粉盘',
            )
            R.check(
                'TELFIX-3 射程外零假预警 & 射程内正常 5~8px 柔和蓄力珠（已生成修前/修后并排对照图）',
                t3['wFar'] == 0 and 0.60 <= t3['wNear'] <= 0.72 and px_after['exactPink'] < 1500 and pair_jpg.exists(),
                {'t3': t3, 'px_after': px_after, 'pair_kb': round(pair_jpg.stat().st_size / 1024, 1)},
            )

            # T4: 极值容错 —— 即使强行注入 aiTimer=-999 & _auTel=75.3，依然钳制到 w=1 绝不炸屏
            t4 = pg.evaluate("""async () => {
                const g = window.__dbg.game;
                const beforeClamp = window.__telfix.clamped;
                const sp = g.enemies[1]; // spNear（在射程内）
                sp.aiTimer = -999;
                const wDirect = window.AnimUpgrade.telegraphWindow(sp);
                sp._auTel = 75.3;
                const cv = document.getElementById('gameCanvas');
                const c = cv.getContext('2d');
                window.AnimUpgrade.drawTelegraph(c, sp);
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                return {
                    wDirect,
                    clampedDelta: window.__telfix.clamped - beforeClamp,
                };
            }""")
            px_extreme = count_pink_disc_pixels(pg)
            R.check(
                'TELFIX-4 极值防御：强注 aiTimer=-999 / _auTel=75.3 仍强钳 w=1、触发封顶计数、不炸屏',
                t4['wDirect'] == 1 and t4['clampedDelta'] >= 2 and px_extreme['exactPink'] < 1500,
                {'t4': t4, 'px_extreme': px_extreme},
            )

            # T5: 四类怪 + healer + boss + 冰冻/死亡 + 联机队友射程兼容全矩阵
            t5 = pg.evaluate("""() => {
                const g = window.__dbg.game;
                const AU = window.AnimUpgrade;
                g.player.x = -140; g.player.y = 120; g.player.hp = 50;
                const mk = (kind, dx, dy, t, extra) => Object.assign({
                    kind, boss: kind === 'boss', x: -140 + dx, y: 120 + dy,
                    radius: 16, aiTimer: t, dead: false, s2Freeze: 0, aiState: 'move'
                }, extra || {});
                const res = {
                    spitterFar:   AU.telegraphWindow(mk('spitter', 500, 0, 0.1)),
                    spitterNear:  AU.telegraphWindow(mk('spitter', 250, 0, 0.1)),
                    spitterNeg:   AU.telegraphWindow(mk('spitter', 250, 0, -50)),
                    sniperFar:    AU.telegraphWindow(mk('sniper', 620, 0, 0.1)),
                    sniperNear:   AU.telegraphWindow(mk('sniper', 400, 0, 0.2)),
                    sniperNeg:    AU.telegraphWindow(mk('sniper', 400, 0, -50)),
                    infernoFar:   AU.telegraphWindow(mk('inferno', 500, 0, 0.1)),
                    infernoNear:  AU.telegraphWindow(mk('inferno', 260, 0, 0.15)),
                    ghostTooNear: AU.telegraphWindow(mk('ghost', 80, 0, 0.1)),
                    ghostTooFar:  AU.telegraphWindow(mk('ghost', 470, 0, 0.1)),
                    ghostMid:     AU.telegraphWindow(mk('ghost', 260, 0, 0.1)),
                    healerNeg:    AU.telegraphWindow(mk('healer', 200, 0, -30)),
                    bossNeg:      AU.telegraphWindow(mk('boss', 300, 0, -30)),
                    frozenZero:   AU.telegraphWindow(mk('spitter', 200, 0, 0.1, { s2Freeze: 1.5 })),
                    deadZero:     AU.telegraphWindow(mk('spitter', 200, 0, 0.1, { dead: true })),
                };
                // 联机场景：房主远在 900px，但存活队友在 150px 内
                const prevAllies = g.allies;
                g.allies = [{ x: -140 + 850, y: 120, dead: false }];
                res.coopAllyNear = AU.telegraphWindow(mk('spitter', 900, 0, 0.12));
                g.allies = [{ x: -140 + 850, y: 120, dead: true }];
                res.coopDeadAlly = AU.telegraphWindow(mk('spitter', 900, 0, 0.12));
                g.allies = prevAllies;
                return res;
            }""")
            R.check(
                'TELFIX-5 四类怪射程过滤 + 冰冻/死亡早退 + 负值封顶 + 联机队友兼容全通过',
                t5['spitterFar'] == 0 and 0 < t5['spitterNear'] <= 1 and t5['spitterNeg'] == 1
                and t5['sniperFar'] == 0 and 0 < t5['sniperNear'] <= 1 and t5['sniperNeg'] == 1
                and t5['infernoFar'] == 0 and 0 < t5['infernoNear'] <= 1
                and t5['ghostTooNear'] == 0 and t5['ghostTooFar'] == 0 and 0 < t5['ghostMid'] <= 1
                and t5['healerNeg'] == 1 and t5['bossNeg'] == 1
                and t5['frozenZero'] == 0 and t5['deadZero'] == 0
                and 0 < t5['coopAllyNear'] <= 1 and t5['coopDeadAlly'] == 0,
                t5,
            )
            ctx.close()
        finally:
            b2.close()

        # ---- Part 3: 电脑 1280x720 + version.json & PN1 公告核验 + 0 pageerror ----
        b3 = launch(p)
        try:
            ctx = b3.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            attach_guards(pg)
            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=0')
            vj = pg.evaluate("async () => (await fetch('version.json')).json()")
            pn_info = pg.evaluate("""(expectVer) => {
                if (!window.__pn1) return null;
                window.__pn1.open();
                const getTxt = () => (document.getElementById('pnOverlay') || document.body).innerText || '';
                const tCur = getTxt();
                let tPast = '';
                const hb = document.getElementById('pnHistBtn');
                if (hb) { hb.click(); tPast = getTxt(); }
                window.__pn1.close();
                const allTxt = tCur + '\\n' + tPast;
                return {
                    ver: window.__pn1.version,
                    hasExpect: tCur.includes(expectVer),
                    has202: allTxt.includes('2.0.2') && allTxt.includes('大粉色圆盘'),
                };
            }""", a.expect_ver)
            start_single(pg)
            pg.wait_for_timeout(350)
            god(pg)
            pg.evaluate("""async () => {
                const g = window.__dbg.game;
                g.spawns = []; g.bullets = []; g.enemyBullets = []; g.muzzleFlashes = [];
                g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
                for (const w of (g.weapons || [])) w.cd = 999;
                const sp = {
                    id: 94001, kind: 'spitter', boss: false, elite: false,
                    x: 155, y: -85, vx: 0, vy: 0, radius: 16,
                    hp: 999999, maxHp: 999999, dmg: 1, speed: 0, color: '#f472b6',
                    hitFlash: 0, spawnAnim: 0, aiState: 'move', aiTimer: 0.22, dead: false, s2Freeze: 0
                };
                const sn = {
                    id: 94002, kind: 'sniper', boss: false, elite: false,
                    x: -165, y: -95, vx: 0, vy: 0, radius: 16,
                    hp: 999999, maxHp: 999999, dmg: 1, speed: 0, color: '#c084fc',
                    hitFlash: 0, spawnAnim: 0, aiState: 'move', aiTimer: 0.28, dead: false, s2Freeze: 0
                };
                g.enemies = [sp, sn];
                await new Promise(r => requestAnimationFrame(() => {
                    sp.aiTimer = 0.20; sn.aiTimer = 0.26;
                    requestAnimationFrame(r);
                }));
            }""")
            tmp_d = shots / '_tmp_telfix_d1280.png'
            pg.screenshot(path=str(tmp_d))
            Image.open(tmp_d).convert('RGB').save(d1280_jpg, 'JPEG', quality=88)
            tmp_d.unlink(missing_ok=True)

            R.check(
                'TELFIX-6 version.json & PN1 公告匹配 + 手机390/电脑1280 全程 0 pageerror / 0 静态 4xx/5xx',
                vj.get('ver') == a.expect_ver and vj.get('theme') == a.expect_theme
                and pn_info and pn_info['ver'] == a.expect_ver and pn_info['hasExpect'] and pn_info['has202']
                and len(errs) == 0 and len(bad_reqs) == 0,
                {'vj': vj, 'pn': pn_info, 'errs': errs, 'bad_reqs': bad_reqs},
            )
            ctx.close()
        finally:
            b3.close()

    # 清理临时 PNG，仅保留压缩 JPG
    before_png.unlink(missing_ok=True)
    after_png.unlink(missing_ok=True)
    sys.exit(0 if R.save() else 1)


if __name__ == '__main__':
    main()
