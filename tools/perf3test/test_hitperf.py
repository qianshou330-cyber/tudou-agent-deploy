#!/usr/bin/env python3
"""[HITPERF] PC 网页版地图中央 60+ FPS 优化 + 怪物命中动画重塑专项验收（8 项 + 实机帧耗时对比 + 2D/WebGL 4帧受击连拍图）。"""
import argparse, base64, io, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FONT_PATH = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'


def launch_gl(pw):
    return pw.chromium.launch(
        executable_path='/usr/bin/google-chrome',
        headless=True,
        args=[
            '--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle',
            '--use-angle=swiftshader-webgl', '--enable-webgl',
            '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required',
        ],
    )


def measure_pc_perf(pg, px, py, flash_n=25, frames=45):
    return pg.evaluate("""async ({ px, py, flash_n, frames }) => {
        const g = window.__dbg.game;
        const kinds = ['chaser','spitter','sniper','bruiser','charger','swarmer','healer','bomber','ghost','shielder'];
        g.wave = 15; g.waveTimer = 55;
        g.player.x = px; g.player.y = py; g.camera.x = px; g.camera.y = py;
        g.enemies = []; g.drops = []; g.trees = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = [];
        for (let i = 0; i < 75; i++) {
            const a = i * 2.39996, r = 75 + Math.sqrt(i / 75) * 540;
            g.enemies.push({
                eid: 70000 + i, id: 70000 + i, kind: kinds[i % kinds.length],
                x: Math.max(-620, Math.min(620, Math.cos(a) * r)),
                y: Math.max(-620, Math.min(620, Math.sin(a) * r)),
                vx: 0, vy: 0, radius: 16, hp: 99999, maxHp: 99999,
                dmg: 1, speed: 0, color: '#f472b6', hitFlash: 0, _wf: 0,
                spawnAnim: 0, aiState: 'move', aiTimer: 99, dead: false, s2Freeze: 0, elite: (i % 15 === 0), boss: false
            });
        }
        for (let i = 0; i < 12; i++) {
            const a = (Math.PI * 2 * i) / 12;
            g.trees.push({ x: Math.cos(a) * 320, y: Math.sin(a) * 320, hp: 100, maxHp: 100, hitFlash: 0, radius: 22 });
        }
        for (let i = 0; i < 70; i++) {
            const a = i * 1.9, r = 50 + (i / 70) * 560;
            g.drops.push({ x: Math.cos(a) * r, y: Math.sin(a) * r, kind: 'mat', val: 2, xp: 2, magnet: false });
        }
        for (let i = 0; i < 20; i++) {
            const a = (Math.PI * 2 * i) / 20;
            g.bullets.push({ x: px + Math.cos(a) * 140, y: py + Math.sin(a) * 140, vx: 0, vy: 0, dmg: 1, radius: 5, life: 99, color: '#fde047', tier: 2, hitSet: new Set() });
        }
        for (const w of (g.weapons || [])) w.cd = 999;

        const dts = [];
        let last = performance.now();
        for (let f = 0; f < frames + 10; f++) {
            g.player.x = px; g.player.y = py; g.camera.x = px; g.camera.y = py;
            if (flash_n > 0) {
                let c = 0;
                for (const en of g.enemies) {
                    if (Math.abs(en.x - px) < 750 && Math.abs(en.y - py) < 480) {
                        en.hitFlash = 0.11; en._wf = 2; en._wfCrit = (c % 3 === 0);
                        if (window.HITPERF && window.HITPERF.on) {
                            en._hpHitT = 0.10; en._hpHitMax = 0.13; en._hpFlashT = 0.05; en._hpFlashMax = 0.06;
                            en._hpDx = 1; en._hpDy = 0; en._hpPow = (c % 3 === 0) ? 1.4 : 1.0; en._hpCrit = (c % 3 === 0) ? 1 : 0; en._hpTilt = 0.14;
                        }
                        if (++c >= flash_n) break;
                    }
                }
            }
            await new Promise(r => requestAnimationFrame(r));
            const now = performance.now();
            if (f >= 10) dts.push(now - last);
            last = now;
        }
        dts.sort((a, b) => a - b);
        const avg = dts.reduce((s, x) => s + x, 0) / dts.length;
        const cv = document.getElementById('gameCanvas');
        return {
            avg: +avg.toFixed(2),
            p50: +dts[Math.floor(dts.length * 0.5)].toFixed(2),
            p95: +dts[Math.floor(dts.length * 0.95)].toFixed(2),
            fps: +(1000 / avg).toFixed(1),
            cv: cv.width + 'x' + cv.height,
            hpSt: window.HITPERF ? Object.assign({}, window.HITPERF.st) : null,
        };
    }""", {'px': px, 'py': py, 'flash_n': flash_n, 'frames': frames})


def measure_combat_freeze(pg):
    return pg.evaluate("""async () => {
        const g = window.__dbg.game;
        g.wave = 15; g.waveTimer = 55;
        g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
        g.enemies = []; g.drops = []; g.bullets = []; g.enemyBullets = [];
        for (let i = 0; i < 55; i++) {
            const a = i * 2.39996, r = 85 + Math.sqrt(i / 55) * 320;
            g.enemies.push({
                eid: 75000 + i, id: 75000 + i, kind: i % 2 === 0 ? 'chaser' : 'spitter',
                x: Math.cos(a) * r, y: Math.sin(a) * r,
                vx: 0, vy: 0, radius: 16, hp: 50, maxHp: 50,
                dmg: 1, speed: 0, color: '#f472b6', hitFlash: 0, _wf: 0,
                spawnAnim: 0, aiState: 'move', aiTimer: 99, dead: false, s2Freeze: 0, elite: false, boss: false
            });
        }
        g.stats.crit = 45; g.stats.atkSpeed = 80;
        g.weapons = [
            { id: 'smg', tier: 2, cd: 0, angle: 0, recoil: 0 },
            { id: 'smg', tier: 2, cd: 0.04, angle: 0, recoil: 0 },
            { id: 'shotgun', tier: 2, cd: 0.08, angle: 0, recoil: 0 },
            { id: 'smg', tier: 2, cd: 0.12, angle: 0, recoil: 0 },
        ];
        const stops0 = window.__hitfx.st.stops;
        const t0 = performance.now();
        let total = 0, frozen = 0, maxGap = 0, prev = t0;
        while (performance.now() - t0 < 2800) {
            g.player.x = 0; g.player.y = 0;
            await new Promise(r => requestAnimationFrame(r));
            const now = performance.now();
            maxGap = Math.max(maxGap, now - prev);
            prev = now;
            total++;
            if ((g.hitStop || 0) > 0) frozen++;
        }
        return {
            total, frozen,
            frozenPct: +(frozen * 100 / Math.max(1, total)).toFixed(1),
            hitfxStops: window.__hitfx.st.stops - stops0,
            maxGap: +maxGap.toFixed(1),
        };
    }""")


def capture_hit_row(pg, is_crit, use_cdp=False, cdp=None):
    """在 4 个精确时间点（命中前 / 22ms 冲击峰 / 72ms 弹性回弹 / 125ms 回正）截取怪物居中特写。"""
    pg.evaluate("""() => {
        const g = window.__dbg.game;
        g.wave = 5; g.waveTimer = 50;
        g.player.x = -115; g.player.y = 0; g.camera.x = -50; g.camera.y = 0;
        g.spawns = []; g.drops = []; g.trees = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = []; g.rings = [];
        for (const w of (g.weapons || [])) w.cd = 999;
        g.enemies = [
            {
                eid: 88001, id: 88001, kind: 'bruiser', x: 5, y: 0, vx: 0, vy: 0, radius: 24,
                hp: 99999, maxHp: 99999, dmg: 1, speed: 0, color: '#ef4444',
                hitFlash: 0, _wf: 0, spawnAnim: 0, aiState: 'move', aiTimer: 99, dead: false, s2Freeze: 0, elite: false, boss: false
            }
        ];
    }""")
    pg.wait_for_timeout(150)

    stages = [
        ('idle', None),
        ('peak', 0.020),
        ('rebound', 0.072),
        ('settled', 0.125),
    ]
    crops = []
    # 拍照期间仅在测试脚本内临时定格 HITPERF.tick，使 22ms/72ms/125ms 相位精确到 ±1ms（不改动游戏渲染管线）
    pg.evaluate("() => { window.__origHpTick = window.HITPERF.tick; window.HITPERF.tick = () => {}; }")
    try:
        for name, elapsed in stages:
            pos = pg.evaluate("""async ({ elapsed, is_crit }) => {
                const g = window.__dbg.game;
                const en = g.enemies[0];
                g.player.x = -115; g.player.y = 0;
                g.floatTexts = []; g.rings = [];
                for (const w of (g.weapons || [])) w.cd = 999;
                window.HITPERF.reset();
                en._hpHitT = 0; en._hpFlashT = 0; en.hitFlash = 0; en._wf = 0;
                if (elapsed != null) {
                    window.HITPERF.onHit(en, -115, 0, is_crit, is_crit);
                    en.hitFlash = Math.max(0, 0.11 - elapsed);
                    window.__origHpTick(elapsed, g.enemies);
                }
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
                const z = window.__cam1 ? window.__cam1.zoom() : 1;
                const sx = window.innerWidth / 2 + (en.x - g.camera.x) * z;
                const sy = window.innerHeight / 2 + (en.y - g.camera.y) * z;
                return { sx: Math.round(sx), sy: Math.round(sy) };
            }""", {'elapsed': elapsed, 'is_crit': is_crit})
            if use_cdp and cdp:
                raw = base64.b64decode(cdp.send('Page.captureScreenshot', {'format': 'png'})['data'])
                im = Image.open(io.BytesIO(raw)).convert('RGB')
            else:
                raw = pg.screenshot(type='png')
                im = Image.open(io.BytesIO(raw)).convert('RGB')
            W, H = im.size
            cx = max(110, min(W - 110, pos['sx'] - 16))
            cy = max(100, min(H - 100, pos['sy']))
            crops.append(im.crop((cx - 110, cy - 100, cx + 110, cy + 100)))
    finally:
        pg.evaluate("() => { if (window.__origHpTick) { window.HITPERF.tick = window.__origHpTick; delete window.__origHpTick; } }")
    return crops


def build_filmstrip(rows_data, out_jpg: pathlib.Path):
    """拼接 3 行 × 4 列受击动画连拍对比图。"""
    cell_w, cell_h = 220, 200
    col_hdr, row_hdr, gap = 36, 42, 8
    cols = 4
    rows = len(rows_data)
    W = cols * cell_w + (cols + 1) * gap
    H = col_hdr + rows * (row_hdr + cell_h + gap) + gap
    canvas = Image.new('RGB', (W, H), (16, 18, 26))
    draw = ImageDraw.Draw(canvas)
    try:
        font_h = ImageFont.truetype(FONT_PATH, 16)
        font_r = ImageFont.truetype(FONT_PATH, 17)
    except Exception:
        font_h = font_r = ImageFont.load_default()

    col_titles = ['0ms（命中前）', '22ms（白闪+挤压+接触火花）', '72ms（弹性过冲回弹）', '125ms（稳回原态）']
    for ci, ct in enumerate(col_titles):
        x0 = gap + ci * (cell_w + gap)
        draw.rectangle([x0, 4, x0 + cell_w, col_hdr - 2], fill=(32, 38, 54))
        draw.text((x0 + 8, 10), ct, fill=(235, 242, 255), font=font_h)

    y = col_hdr + gap
    for title, bg_col, crops in rows_data:
        draw.rectangle([gap, y, W - gap, y + row_hdr - 4], fill=bg_col)
        draw.text((gap + 12, y + 9), title, fill=(255, 250, 240), font=font_r)
        y += row_hdr
        for ci, im in enumerate(crops):
            x0 = gap + ci * (cell_w + gap)
            canvas.paste(im, (x0, y))
            draw.rectangle([x0, y, x0 + cell_w - 1, y + cell_h - 1], outline=(72, 84, 110), width=1)
        y += cell_h + gap

    canvas.save(out_jpg, 'JPEG', quality=90)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--url', default='http://127.0.0.1:8212/')
    ap.add_argument('--out', default='docs/v202_hp_build')
    ap.add_argument('--expect-ver', default='2.0.2')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'
    shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'hitperf_test')

    errs, bad_reqs = [], []

    def attach(pg):
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('response', lambda r: bad_reqs.append((r.status, r.url))
              if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url else None)

    film_rows = []
    bench_summary = {}

    with sync_playwright() as p:
        # ---- Part 1: PC 1920x1080 修前(?hitperf=0) vs 修后(默认) 2D 帧耗时与冻结帧硬对比 ----
        b1 = launch(p)
        try:
            # 1a. 修前基线（?hitperf=0, 锁高画质）
            ctx0 = b1.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=1)
            ctx0.add_init_script("""
                localStorage.setItem('tudou_pn_seen','9.9.9');
                localStorage.setItem('tudou_gfx_qual_v1', JSON.stringify({mode:'lock', tier:'high'}));
            """)
            pg0 = ctx0.new_page()
            attach(pg0)
            boot(pg0, a.url + '?nosplash=1&tutorial=0&gl=0&autodpr=0&hitfxtrim=0&hitperf=0')
            start_single(pg0); pg0.wait_for_timeout(1500); god(pg0)
            b_center = measure_pc_perf(pg0, 0, 0, flash_n=25)
            b_edge = measure_pc_perf(pg0, 600, 600, flash_n=0)
            b_freeze = measure_combat_freeze(pg0)
            hp_off_check = pg0.evaluate("() => ({ on: window.HITPERF.on, pose: window.HITPERF.enemyHitPose(window.__dbg.game.enemies[0]) })")
            ctx0.close()

            # 1b. 修后默认（HITPERF 开启, 同样锁高画质 + 2D 兜底路径）
            ctx1 = b1.new_context(viewport={'width': 1920, 'height': 1080}, device_scale_factor=1)
            ctx1.add_init_script("""
                localStorage.setItem('tudou_pn_seen','9.9.9');
                localStorage.setItem('tudou_gfx_qual_v1', JSON.stringify({mode:'lock', tier:'high'}));
            """)
            pg1 = ctx1.new_page()
            attach(pg1)
            boot(pg1, a.url + '?nosplash=1&tutorial=0&gl=0&autodpr=0&hitfxtrim=0')
            start_single(pg1); pg1.wait_for_timeout(1500); god(pg1)
            a_center = measure_pc_perf(pg1, 0, 0, flash_n=25)
            a_edge = measure_pc_perf(pg1, 600, 600, flash_n=0)
            a_freeze = measure_combat_freeze(pg1)

            # 精英连杀 24ms 轻顿帧 + 0.8s 冷却验证
            elite_stop = pg1.evaluate("""() => {
                const g = window.__dbg.game;
                window.HITPERF.reset();
                g.hitStop = 0; g.animTime = 10.0;
                const s1 = window.HITPERF.triggerKillHitStop(g, true);
                const hs1 = g.hitStop;
                g.animTime = 10.2;
                const s2 = window.HITPERF.triggerKillHitStop(g, true);
                g.animTime = 11.0;
                const s3 = window.HITPERF.triggerKillHitStop(g, true);
                return { s1, hs1, s2, s3, st: Object.assign({}, window.HITPERF.st) };
            }""")
            ctx1.close()

            drop_pct = round((1 - a_center['avg'] / max(0.1, b_center['avg'])) * 100, 1)
            bench_summary = {
                'before_center': b_center, 'before_edge': b_edge, 'before_freeze': b_freeze,
                'after_center': a_center, 'after_edge': a_edge, 'after_freeze': a_freeze,
                'center_drop_pct': drop_pct,
            }

            R.check(
                'HITPERF-1 消除普通暴击高频冻结（冻结帧从高占比降至 0%）+ 精英击杀 24ms 轻顿帧与 0.8s 冷却生效',
                b_freeze['hitfxStops'] >= 3 and b_freeze['frozenPct'] >= 5.0
                and a_freeze['hitfxStops'] == 0 and a_freeze['frozen'] == 0
                and elite_stop['s1'] is True and abs(elite_stop['hs1'] - 0.024) < 1e-6
                and elite_stop['s2'] is False and elite_stop['s3'] is True,
                {'before': b_freeze, 'after': a_freeze, 'elite': elite_stop},
            )
            R.check(
                'HITPERF-2 PC 1920x1080 地图中央 2D 帧耗时大幅下降（含 25 怪同时受击闪白）',
                a_center['avg'] < b_center['avg'] * 0.80,
                {'before_center_ms': b_center['avg'], 'after_center_ms': a_center['avg'],
                 'drop_pct': drop_pct, 'before_edge_ms': b_edge['avg'], 'after_edge_ms': a_edge['avg'],
                 'before_cv': b_center['cv'], 'after_cv': a_center['cv']},
            )
            hp_st = a_center['hpSt'] or {}
            R.check(
                'HITPERF-3 2D 怪物受击闪白 100% 走预烘焙纯白剪影（0 运行时离屏 drawTintedFrame 回退）',
                hp_st.get('whiteBaked', 0) >= 5 and hp_st.get('white2dDraws', 0) >= 50 and hp_st.get('tintedFallbacks', 0) == 0,
                hp_st,
            )

            # ---- Part 2: 2D 怪物受击 4 帧连拍（普通 + 暴击）& 手机设置开关 + PN1 公告 ----
            ctx2 = b1.new_context(viewport={'width': 960, 'height': 640}, device_scale_factor=1)
            ctx2.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg2 = ctx2.new_page()
            attach(pg2)
            boot(pg2, a.url + '?nosplash=1&tutorial=0&gl=0')
            start_single(pg2); pg2.wait_for_timeout(1200); god(pg2)
            film_rows.append(('2D 普通命中（纯白剪影56ms + 入射弹退挤压 + 3条接触点锐利火花）', (30, 64, 110), capture_hit_row(pg2, False)))
            film_rows.append(('2D 暴击命中（暖金白闪72ms + 强弹性歪头 + 4角金白交叉星芒）', (120, 66, 18), capture_hit_row(pg2, True)))
            ctx2.close()

            # 手机 390 大厅设置「高速渲染」按钮与 PN1 2.0.2 公告
            ctx3 = b1.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx3.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg3 = ctx3.new_page()
            attach(pg3)
            boot(pg3, a.url + '?nosplash=1&tutorial=0')
            pg3.click('#lfSettingsBtn'); pg3.wait_for_timeout(180)
            pg3.click('#paTitleSoundBtn'); pg3.wait_for_timeout(200)
            gl_cycle = []
            for _ in range(4):
                gl_cycle.append(pg3.evaluate("() => ({ txt: document.getElementById('paTGlBtn')?.textContent, ls: localStorage.getItem('tudou_gl_pref_v1') })"))
                pg3.click('#paTGlBtn'); pg3.wait_for_timeout(80)
            pg3.screenshot(path=str(shots / 'hitperf_settings_m390.jpg'), type='jpeg', quality=88)
            pg3.click('#paTCloseBtn'); pg3.wait_for_timeout(120)

            vj = pg3.evaluate("async () => (await fetch('version.json')).json()")
            pn_txt = pg3.evaluate("""() => {
                window.__pn1.open();
                const getTxt = () => (document.getElementById('pnOverlay') || document.body).innerText || '';
                let t = getTxt();
                const hb = document.getElementById('pnHistBtn');
                if (hb) { hb.click(); t += '\\n' + getTxt(); }
                window.__pn1.close();
                return t;
            }""")
            ctx3.close()

            R.check(
                'HITPERF-7 ?hitperf=0 一键回退完全生效',
                hp_off_check['on'] is False and hp_off_check['pose'] is None,
                hp_off_check,
            )
        finally:
            b1.close()

        # ---- Part 3: ANGLE WebGL 验证 PC 默认自动开 WebGL（无 ?gl=1）、顶层透明非黑屏、GL 纯白序列帧、跳过 2D 壳、用户关闭开关 ----
        bgl = launch_gl(p)
        try:
            # 3a. PC 1280x720 不传 ?gl=1（仅 ?glsoft=1&glforce=1 模拟真显卡 PC）
            ctx_gl = bgl.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1)
            ctx_gl.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg_gl = ctx_gl.new_page()
            attach(pg_gl)
            boot(pg_gl, a.url + '?nosplash=1&tutorial=0&glsoft=1&glforce=1')
            pg_gl.wait_for_function("() => window.__pixi1 && window.__pixi1.glActive()", timeout=20000)
            start_single(pg_gl); pg_gl.wait_for_timeout(1200); god(pg_gl)

            # 截屏核验非黑屏（确保 #gameCanvas 正确开 alpha，不会用不透明黑布盖住 #pixiCanvas！）
            cdp = ctx_gl.new_cdp_session(pg_gl)
            raw_gl = base64.b64decode(cdp.send('Page.captureScreenshot', {'format': 'png'})['data'])
            im_gl = Image.open(io.BytesIO(raw_gl)).convert('RGB')
            # 统计中央 600x400 区域平均亮度
            crop_mid = im_gl.crop((340, 160, 940, 560))
            pxs = list(crop_mid.getdata())
            avg_luma = round(sum((r + g + b) / 3.0 for r, g, b in pxs) / len(pxs), 1)

            # 验证 WebGL 预烘焙纯白序列帧纹理 & 无叠加怪跳过 2D 壳
            gl_st = pg_gl.evaluate("""async () => {
                const g = window.__dbg.game;
                g.enemies = []; g.spawns = [];
                for (let i = 0; i < 12; i++) {
                    g.enemies.push({
                        eid: 89000 + i, id: 89000 + i, kind: 'chaser',
                        x: -200 + i * 35, y: -40, vx: 0, vy: 0, radius: 16,
                        hp: 99999, maxHp: 99999, dmg: 1, speed: 0, color: '#f472b6',
                        hitFlash: 0, _wf: 0, spawnAnim: 0, aiState: 'move', aiTimer: 99, dead: false, s2Freeze: 0, elite: false, boss: false
                    });
                }
                // 前 4 只怪受击，后 8 只满血无状态怪应跳过 2D 外壳
                for (let i = 0; i < 4; i++) window.HITPERF.onHit(g.enemies[i], -300, -40, true, false);
                await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))));
                return {
                    glActive: window.__pixi1.glActive(),
                    glState: window.__pixi1.glState(),
                    probe: window.__perf3.glProbeInfo,
                    hpSt: Object.assign({}, window.HITPERF.st),
                };
            }""")

            # 同步拍下 WebGL 暴击命中 4 帧连拍并拼合 3×4 连拍大图
            film_rows.append(('WebGL 暴击命中（纯白序列帧不闪回旧图 + 统一弹性挤压/歪头/星芒）', (22, 92, 70), capture_hit_row(pg_gl, True, use_cdp=True, cdp=cdp)))
            film_jpg = shots / 'hitperf_hit_filmstrip.jpg'
            build_filmstrip(film_rows, film_jpg)

            # 运行时通过暂停/设置按钮将高速渲染切换为关闭 → 立即切回 2D
            gl_user_off = pg_gl.evaluate("""() => {
                while (window.HITPERF.glPref() !== 'off') window.HITPERF.cycleGlPref(window.__pixi1);
                return {
                    pref: window.HITPERF.glPref(),
                    glActive: window.__pixi1.glActive(),
                    reason: window.__pixi1.st.fallbackReason,
                };
            }""")
            ctx_gl.close()

            # 3b. 验证 user_off 持久化后刷新 PC 网页版保持 2D
            ctx_off = bgl.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1)
            ctx_off.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9'); localStorage.setItem('tudou_gl_pref_v1','off');")
            pg_off = ctx_off.new_page()
            attach(pg_off)
            boot(pg_off, a.url + '?nosplash=1&tutorial=0&glsoft=1&glforce=1')
            pg_off.wait_for_timeout(400)
            off_probe = pg_off.evaluate("() => ({ mode: window.__perf3.glProbeInfo.mode, glActive: window.__pixi1.glActive() })")
            ctx_off.close()

            R.check(
                'HITPERF-4 PC 默认自动开启 WebGL（无需 ?gl=1）+ 顶层透明非黑屏 + GL 预烘焙纯白序列帧 + 跳过无叠加 2D 壳',
                gl_st['glActive'] and gl_st['hpSt']['pcGlForced']
                and avg_luma > 40
                and gl_st['hpSt']['whiteGlDraws'] > 0
                and gl_st['hpSt']['glShellSkipped'] > 0,
                {'avg_luma': avg_luma, 'gl_st': gl_st},
            )
            R.check(
                'HITPERF-5 设置「高速渲染：自动 / 开启 / 关闭」循环持久化 + 运行时切关闭立即退 2D + 刷新保持 2D',
                [x['txt'] for x in gl_cycle] == ['高速渲染：自动', '高速渲染：开启', '高速渲染：关闭', '高速渲染：自动']
                and gl_user_off['pref'] == 'off' and (not gl_user_off['glActive']) and gl_user_off['reason'] == 'user_off'
                and off_probe['mode'] == 'user_off' and (not off_probe['glActive']),
                {'cycle': gl_cycle, 'runtime_off': gl_user_off, 'reload_off': off_probe},
            )
            R.check(
                'HITPERF-6 2D & WebGL 怪物普通/暴击命中 4 帧连拍效果图生成完成',
                film_jpg.exists() and film_jpg.stat().st_size > 20000,
                {'path': str(film_jpg), 'kb': round(film_jpg.stat().st_size / 1024, 1)},
            )
            R.check(
                'HITPERF-8 version.json & PN1 v2.0.2 公告含优化项 + 全程 0 pageerror / 0 静态 4xx/5xx',
                vj.get('ver') == a.expect_ver and vj.get('theme') == 'winter'
                and ('高速渲染' in pn_txt) and ('怪物受击动画' in pn_txt) and ('大粉色圆盘' in pn_txt)
                and len(errs) == 0 and len(bad_reqs) == 0,
                {'vj': vj, 'errs': errs, 'bad_reqs': bad_reqs},
            )
        finally:
            bgl.close()

    (out / 'hitperf_bench.json').write_text(json.dumps(bench_summary, ensure_ascii=False, indent=2), encoding='utf-8')
    sys.exit(0 if R.save() else 1)


if __name__ == '__main__':
    main()
