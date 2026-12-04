#!/usr/bin/env python3
"""[EBTOP] WebGL 敌方子弹置顶独立专项测试（7 项校验 + 顶层 2D 像素对比验证）。"""
import argparse, base64, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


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


def sample_top_canvas_around_player(pg, dx=0, dy=0):
    """直接读取顶层 2D 画布（#gameCanvas）在玩家世界坐标偏移 (dx, dy) 处的像素 RGB 与红度指标。"""
    return pg.evaluate(f"""() => {{
        const cv = document.getElementById('gameCanvas');
        const c = cv.getContext('2d');
        const g = window.__dbg.game;
        const z = window.__cam1 ? window.__cam1.zoom() : 1;
        const dpr = cv.width / Math.max(1, cv.clientWidth || window.innerWidth);
        const cssW = cv.clientWidth || window.innerWidth;
        const cssH = cv.clientHeight || window.innerHeight;
        const sx = Math.round((cssW / 2 + (g.player.x + ({dx}) - g.camera.x) * z) * dpr);
        const sy = Math.round((cssH / 2 + (g.player.y + ({dy}) - g.camera.y) * z) * dpr);
        const r = Math.max(2, Math.round(5 * dpr));
        const img = c.getImageData(sx - r, sy - r, r * 2 + 1, r * 2 + 1).data;
        let maxChroma = 0, bulletPx = 0;
        for (let i = 0; i < img.length; i += 4) {{
            const R = img[i], G = img[i+1], B = img[i+2], A = img[i+3];
            if (A < 180) continue;
            const isRed = (R > 180 && R - G > 70);
            const isPurple = (R > 110 && B > 140 && Math.min(R, B) - G > 45);
            if (isRed || isPurple) bulletPx++;
            const ch = Math.max(R - G, B - G);
            if (ch > maxChroma) maxChroma = ch;
        }}
        return {{ sx, sy, maxChroma, bulletPx }};
    }}""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8199/')
    ap.add_argument('--out', default='docs/v201_build')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'ebtop_test')

    with sync_playwright() as p:
        # ---- Part A: WebGL 开启 + EBTOP 默认启用（核心验证：玩家身上、Boss 身上、上限与优先级、像素对比）----
        bgl = launch_gl(p)
        try:
            ctx = bgl.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            errs, bad_reqs = [], []
            pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
            pg.on('response', lambda r: bad_reqs.append((r.status, r.url)) if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url else None)

            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=1&glsoft=1&glforce=1')
            pg.wait_for_function("() => window.__pixi1 && window.__pixi1.glActive()", timeout=20000)
            start_single(pg)
            pg.wait_for_timeout(400)
            god(pg)

            # 1. 在玩家头顶/身体边缘放 1 颗敌弹（r=27px，在 66px 角色贴图与武器环内、但在 24px 碰撞箱外）+ 远处放 1 颗敌弹
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                g.enemies = []; g.spawns = []; g.bullets = []; g.particles = []; g.floatTexts = [];
                g.player.invuln = 999;
                g.enemyBullets = [
                    { x: g.player.x, y: g.player.y - 27, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss' },
                    { x: g.player.x + 220, y: g.player.y, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss' }
                ];
            }""")
            pg.wait_for_timeout(250)
            st1 = pg.evaluate("() => ({ gl: window.__pixi1.glActive(), eb: Object.assign({}, window.__ebtop.st) })")
            px_on = sample_top_canvas_around_player(pg, 0, -27)
            R.check('EBTOP-1 GL 模式下近身敌弹置顶，远距敌弹保留 GL 批处理',
                    st1['gl'] and st1['eb']['lastHostCount'] == 1 and st1['eb']['lastNearPlayer'] == 1 and st1['eb']['lastOverBoss'] == 0,
                    st1)
            R.check('EBTOP-2 顶层 2D 画布角色重叠处像素确实被敌弹覆盖（未被角色身体挡住）',
                    px_on['bulletPx'] >= 15 and px_on['maxChroma'] >= 70,
                    px_on)

            # 截一张真实 GL 画面留档（玩家 + Boss 身上敌弹清晰可见）
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                const bx = g.player.x + 110, by = g.player.y - 70;
                g.enemies = [{ id: 9999, kind: 'boss', boss: true, elite: false, x: bx, y: by, vx: 0, vy: 0, radius: 42, hp: 5000, maxHp: 5000, dmg: 5, speed: 0, hitFlash: 0, spawnAnim: 0, aiState: 'idle', aiTimer: 99 }];
                g.enemyBullets = [
                    { x: g.player.x, y: g.player.y - 27, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss' },
                    { x: g.player.x + 30, y: g.player.y + 8, vx: 0, vy: 0, dmg: 1, radius: 8, life: 99, ek: 'inferno' },
                    { x: bx, y: by, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss_final' },
                    { x: bx - 18, y: by + 12, vx: 0, vy: 0, dmg: 1, radius: 8, life: 99, ek: 'boss' }
                ];
            }""")
            pg.wait_for_timeout(250)
            st2 = pg.evaluate("() => Object.assign({}, window.__ebtop.st)")
            R.check('EBTOP-3 Boss 身体上发射的敌弹同样置顶可见',
                    st2['lastNearPlayer'] == 2 and st2['lastOverBoss'] == 2 and st2['lastHostCount'] == 4,
                    st2)

            cdp = ctx.new_cdp_session(pg)
            raw = base64.b64decode(cdp.send('Page.captureScreenshot', {'format': 'png'})['data'])
            p_png = shots / 'ebtop_gl_on.png'
            p_png.write_bytes(raw)
            Image.open(p_png).convert('RGB').save(shots / 'ebtop_gl_on.jpg', 'JPEG', quality=88)
            p_png.unlink(missing_ok=True)

            # 4. 硬上限 24 颗 + 玩家附近绝对优先于 Boss（绕玩家 30..44px 环形布 30 颗，避开碰撞箱）
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                const bx = g.player.x + 140, by = g.player.y - 80;
                g.enemies = [{ id: 9998, kind: 'boss', boss: true, elite: false, x: bx, y: by, vx: 0, vy: 0, radius: 42, hp: 5000, maxHp: 5000, dmg: 5, speed: 0, hitFlash: 0, spawnAnim: 0, aiState: 'idle', aiTimer: 99 }];
                g.enemyBullets = [];
                for (let i = 0; i < 30; i++) {
                    const a = (Math.PI * 2 * i) / 30;
                    const rr = 31 + (i % 3) * 5;
                    g.enemyBullets.push({ x: g.player.x + Math.cos(a) * rr, y: g.player.y + Math.sin(a) * rr, vx: 0, vy: 0, dmg: 1, radius: 7, life: 99, ek: 'spitter' });
                }
                for (let i = 0; i < 15; i++) {
                    g.enemyBullets.push({ x: bx + (i % 3) * 5, y: by + Math.floor(i / 3) * 5, vx: 0, vy: 0, dmg: 1, radius: 7, life: 99, ek: 'boss' });
                }
            }""")
            pg.wait_for_timeout(250)
            st4 = pg.evaluate("() => Object.assign({}, window.__ebtop.st)")
            R.check('EBTOP-4 每帧补画硬封顶 24 颗，且玩家附近优先于 Boss',
                    st4['lastHostCount'] == 24 and st4['lastNearPlayer'] == 24 and st4['lastOverBoss'] == 0 and st4['lastCapped'] >= 6,
                    st4)

            R.check('EBTOP-5 GL 运行全程 0 pageerror、0 静态 4xx/5xx',
                    len(errs) == 0 and len(bad_reqs) == 0,
                    {'errs': errs, 'bad': bad_reqs})
            ctx.close()
        finally:
            bgl.close()

        # ---- Part B: ?ebtop=0 一键关闭（回退到补丁前：顶层 2D 不补画，玩家身体会盖住敌弹）----
        bgl2 = launch_gl(p)
        try:
            ctx = bgl2.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=1&glsoft=1&glforce=1&ebtop=0')
            pg.wait_for_function("() => window.__pixi1 && window.__pixi1.glActive()", timeout=20000)
            start_single(pg)
            pg.wait_for_timeout(400)
            god(pg)
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                g.enemies = []; g.spawns = []; g.bullets = []; g.particles = []; g.floatTexts = [];
                g.player.invuln = 999;
                g.enemyBullets = [{ x: g.player.x, y: g.player.y - 27, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss' }];
            }""")
            pg.wait_for_timeout(250)
            st_off = pg.evaluate("() => ({ on: window.__ebtop.on, cnt: window.__ebtop.st.lastHostCount })")
            px_off = sample_top_canvas_around_player(pg, 0, -27)
            R.check('EBTOP-6 ?ebtop=0 一键关闭生效（顶层不补画，敌弹像素明显低于开启态）',
                    (not st_off['on']) and st_off['cnt'] == 0 and px_off['bulletPx'] < px_on['bulletPx'] // 2,
                    {'st': st_off, 'px_off': px_off, 'px_on': px_on})
            ctx.close()
        finally:
            bgl2.close()

        # ---- Part C: 2D 模式不受影响 ----
        b2d = launch(p)
        try:
            ctx = b2d.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            boot(pg, a.url + '?nosplash=1&tutorial=0&gl=0')
            start_single(pg)
            pg.wait_for_timeout(300)
            god(pg)
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                g.enemyBullets = [{ x: g.player.x, y: g.player.y, vx: 0, vy: 0, dmg: 1, radius: 9, life: 99, ek: 'boss' }];
            }""")
            pg.wait_for_timeout(200)
            st2d = pg.evaluate("() => ({ gl: window.__pixi1.glActive(), cnt: window.__ebtop.st.lastHostCount })")
            R.check('EBTOP-7 2D 模式走原有路径（overlay 计数为 0，行为不变）',
                    (not st2d['gl']) and st2d['cnt'] == 0,
                    st2d)
            ctx.close()
        finally:
            b2d.close()

    sys.exit(0 if R.save() else 1)


if __name__ == '__main__':
    main()
