#!/usr/bin/env python3
"""M3 (release_pixi1) comprehensive independent verification suite.

Checks:
  1. D23 default-off: 0 requests to vendor/pixi or atlas/*, glState===0, 0 pageerror
  2. PixiJS v8 WebGL (?gl=1&glforce=1) on m390 & d1280 Wave 15:
     - atlas loaded, #glCanvas mounted, Draw Calls <= 20, pool bounded across 5 wave cycles
  3. 2D vs GL side-by-side visual screenshot & perceptual diff
  4. WEBGL_lose_context resilience: auto fallback to 2D, toast shown, glState===2, 0 pageerror
  5. /__perf beacon gl field (gl=1 active, gl=2 after fallback)
  6. CAM1 unified camera (m390 zoom~0.58, d1280 zoom~1.053), zoomed crate click accuracy,
     #pauseViewBtn toggle + localStorage persistence across reload, unified vs classic screenshot
  7. READ1 readability (elite HP bars <= 4, normal HP bar 2s timeout, hero locator ring & 2D overlap silhouette)
  8. Master off switch (?pixi1=0)
"""
import base64, json, os, pathlib, sys, urllib.parse
from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

DOC = ROOT / os.environ.get('M3_DOC_DIR', 'docs/pixi1_build')
OUT = DOC / 'm3'
SH = OUT / 'shots'
SH.mkdir(parents=True, exist_ok=True)
BASE_URL = os.environ.get('M3_NEW', 'http://127.0.0.1:8096')
R = Rec(OUT, 'test_pixi1')


def u(qs=''):
    q = 'nosplash=1&tutorial=0' + (('&' + qs) if qs else '')
    return BASE_URL + '/?' + q


def fast_boot(pg, url):
    pg.goto(url, wait_until='domcontentloaded')
    pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=25000)
    pg.wait_for_function("() => document.getElementById('titleOverlay').classList.contains('active')", timeout=15000)
    pg.evaluate("() => { const g = document.getElementById('guideOverlay'); if (g && g.classList.contains('active')) { const c = document.getElementById('guideCloseBtn'); if (c) c.click(); } }")
    pg.wait_for_timeout(250)


def snap(pg, dst):
    cdp = pg.context.new_cdp_session(pg)
    try:
        res = cdp.send('Page.captureScreenshot', {'format': 'png'})
        pathlib.Path(dst).write_bytes(base64.b64decode(res['data']))
    finally:
        cdp.detach()


def pair_img(p1, p2, dst):
    a, b = Image.open(p1).convert('RGB'), Image.open(p2).convert('RGB')
    h = max(a.height, b.height)
    out = Image.new('RGB', (a.width + b.width + 6, h), (20, 20, 26))
    out.paste(a, (0, 0))
    out.paste(b, (a.width + 6, 0))
    out.save(dst)


BROWSER_ARGS = ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']


def launch_b(p):
    return p.chromium.launch(headless=True, args=BROWSER_ARGS)


def clean_close(ctx, pg):
    try:
        ctx.close()
    except Exception:
        pass


def test_default_off(p):
    b = launch_b(p)
    try:
        for vp in ('m390', 'd1280'):
            ctx, pg = mk(b, R, f'default_{vp}', vp)
            try:
                gl_reqs = []
                pg.on('request', lambda req: gl_reqs.append(req.url) if ('vendor/pixi' in req.url or '/atlas/' in req.url) else None)
                fast_boot(pg, u())
                start_single(pg); god(pg); pg.wait_for_timeout(600)
                st = pg.evaluate("""() => ({
                    on: window.__pixi1.on,
                    glActive: window.__pixi1.glActive(),
                    glState: window.__pixi1.glState(),
                    hasGlCanvas: !!document.getElementById('glCanvas'),
                    zoom: window.__cam1.zoom(),
                    bv: window.__bugfix1.BV
                })""")
                R.check(f'D23 默认关闭({vp}): 0 个 pixi/atlas 请求且无 #glCanvas',
                        len(gl_reqs) == 0 and not st['glActive'] and st['glState'] == 0 and not st['hasGlCanvas'],
                        {'reqs': gl_reqs, 'st': st})
                R.check(f'default_{vp}: 0 pageerror', not pageerrors(R, f'default_{vp}'))
            finally:
                clean_close(ctx, pg)
    finally:
        b.close()


def test_webgl_batching_and_pool(p):
    for vp in ('m390', 'd1280'):
        b = launch_b(p)
        try:
            ctx, pg = mk(b, R, f'gl_{vp}', vp)
            try:
                reqs = []
                pg.on('request', lambda req: reqs.append(req.url) if ('vendor/pixi' in req.url or '/atlas/' in req.url) else None)
                fast_boot(pg, u('gl=1&glforce=1&perfhud=1&dpr=1'))
                pg.wait_for_function("() => window.__pixi1 && (window.__pixi1.glActive() || window.__pixi1.st.fellBack)", timeout=60000)
                start_single(pg); god(pg)
                pg.evaluate("() => { window.__dbg.startWave(15); }"); god(pg)
                pg.wait_for_function("() => window.__dbg && window.__dbg.game && window.__dbg.game.enemies.length >= 12", timeout=20000)
                pg.keyboard.down('KeyD'); pg.wait_for_timeout(700); pg.keyboard.up('KeyD'); god(pg)
                st = pg.evaluate("""() => {
                    const p = window.__pixi1;
                    const g = window.__dbg.game;
                    const gc = document.getElementById('gameCanvas');
                    const glc = document.getElementById('glCanvas');
                    const hud = document.getElementById('perf1Hud');
                    return {
                        pixiVer: p.st.pixiVersion,
                        glActive: p.glActive(),
                        glState: p.glState(),
                        atlasLoaded: p.st.atlasLoaded,
                        atlasFrames: p.st.atlasFrames,
                        drawCalls: p.st.drawCalls,
                        maxDrawCalls: p.st.maxDrawCalls,
                        framesGl: p.st.framesGl,
                        spritesLast: p.st.spritesLast,
                        poolSize: p.st.poolSize,
                        enemies: g.enemies.length,
                        gcBg: gc ? gc.style.background : '',
                        glVis: glc ? getComputedStyle(glc).display : '',
                        hudTxt: hud ? hud.textContent : '',
                        errors: p.st.errors
                    };
                }""")
                snap(pg, SH / f'gl_{vp}_w15.png')
                R.check(f'PixiJS WebGL({vp}): 本地加载成功且图集完整',
                        st['glActive'] and st['glState'] == 1 and st['atlasLoaded'] and st['atlasFrames'] >= 80
                        and any('vendor/pixi-8.23.0.min.js' in r for r in reqs)
                        and all(r.startswith(BASE_URL) for r in reqs),
                        {'reqs': reqs, 'ver': st['pixiVer'], 'frames': st['atlasFrames'], 'errors': st['errors']})
                R.check(f'PixiJS WebGL({vp}): 第 15 波 Draw Call <= 20 且批处理绘制正常',
                        st['framesGl'] >= 8 and st['enemies'] >= 10 and st['spritesLast'] >= 20 and 1 <= st['drawCalls'] <= 20 and st['maxDrawCalls'] <= 20
                        and 'GL:' in st['hudTxt'],
                        {'dc': st['drawCalls'], 'maxDc': st['maxDrawCalls'], 'sprites': st['spritesLast'], 'enemies': st['enemies'], 'hud': st['hudTxt']})

                # 5 waves pool leak check (on d1280)
                if vp == 'd1280':
                    peaks = []
                    for wv in (3, 7, 11, 15, 18):
                        pg.evaluate(f"() => {{ window.__dbg.startWave({wv}); }}"); god(pg)
                        pg.wait_for_timeout(600)
                        peaks.append(pg.evaluate("() => ({ pool: window.__pixi1.st.poolSize, peak: window.__pixi1.st.poolPeak, dc: window.__pixi1.st.drawCalls })"))
                    R.check('对象池无泄漏：连续切 5 个波次池总量有界(<=960)且 DC<=20',
                            all(x['pool'] <= 960 and x['dc'] <= 20 for x in peaks), peaks)

                R.check(f'gl_{vp}: 0 pageerror', not pageerrors(R, f'gl_{vp}'))
            finally:
                clean_close(ctx, pg)
        finally:
            b.close()


def test_gl_vs_2d_visual(p):
    paths = {}
    for mode in ('2d', 'gl'):
        b = launch_b(p)
        try:
            ctx, pg = mk(b, R, f'vis_{mode}', 'd1280')
            try:
                qs = 'gl=1&glforce=1&cam1=0&dpr=1&hitfxtrim=0&vfxq=low' if mode == 'gl' else 'gl=0&cam1=0&dpr=1&hitfxtrim=0&vfxq=low'
                fast_boot(pg, u(qs))
                if mode == 'gl':
                    pg.wait_for_function("() => window.__pixi1 && (window.__pixi1.glActive() || window.__pixi1.st.fellBack)", timeout=60000)
                start_single(pg); god(pg)
                pg.wait_for_timeout(600)
                pg.evaluate("""() => {
                    const g = window.__dbg.game;
                    g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
                    g.enemies.length = 0; g.bullets.length = 0; g.enemyBullets.length = 0;
                    g.particles.length = 0; g.spawns.length = 0; g.floatTexts.length = 0;
                    g.drops.length = 0; g.trees.length = 0;
                    g.trees.push({ x: -240, y: -140, hp: 20, maxHp: 20, hitFlash: 0, cb1Grow: 0 });
                    g.trees.push({ x: 260, y: 120, hp: 20, maxHp: 20, hitFlash: 0, cb1Grow: 0 });
                    g.drops.push({ x: -120, y: 90, kind: 'mat', val: 1, magnet: false });
                    g.drops.push({ x: 140, y: -90, kind: 'fruit', val: 1, magnet: false });
                    g.enemies.push({ id: 9001, kind: 'chaser', x: -180, y: 20, radius: 18, hp: 40, maxHp: 40, hitFlash: 0, spawnAnim: 0, aiState: 'chase', color: '#ef4444' });
                    g.enemies.push({ id: 9002, kind: 'spitter', x: 190, y: -20, radius: 18, hp: 40, maxHp: 40, hitFlash: 0, spawnAnim: 0, aiState: 'chase', color: '#a855f7' });
                    ['hud','combatWeaponBar','dashBtn','touchHint','toast'].forEach(id => { const e = document.getElementById(id); if (e) e.style.display = 'none'; });
                }""")
                pg.wait_for_timeout(300)
                pth = SH / f'vis_{mode}.png'
                snap(pg, pth)
                paths[mode] = pth
                R.check(f'vis_{mode}: 0 pageerror', not pageerrors(R, f'vis_{mode}'))
            finally:
                clean_close(ctx, pg)
        finally:
            b.close()

    a, c = Image.open(paths['2d']).convert('RGB'), Image.open(paths['gl']).convert('RGB')
    pa = list(getattr(a, 'get_flattened_data', a.getdata)())
    pc = list(getattr(c, 'get_flattened_data', c.getdata)())
    w, h = a.size
    diff_px = 0; tot = 0; sum_abs = 0
    for y in range(h):
        for x in range(w):
            r1, g1, b1 = pa[y * w + x]
            r2, g2, b2 = pc[y * w + x]
            d = abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
            tot += 1; sum_abs += d
            if d > 36:
                diff_px += 1
    diff_pct = round(diff_px * 100 / max(1, tot), 3)
    mae = round(sum_abs / max(1, tot * 3), 3)
    pair_img(paths['2d'], paths['gl'], SH / 'gl_vs_2d_pair.png')
    R.check('GL vs 2D 画面一致性：感知差异 < 3% 且 MAE < 4', diff_pct < 3.0 and mae < 4.0, {'diff_pct': diff_pct, 'mae': mae})


def test_context_loss_and_beacon(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'ctx_loss', 'm390')
        try:
            reqs = []
            pg.route('**/__perf*', lambda route: (reqs.append(route.request.url), route.fulfill(status=204, body='')))
            fast_boot(pg, u('gl=1&glforce=1&rctest=1&dpr=1'))
            pg.wait_for_function("() => window.__pixi1 && (window.__pixi1.glActive() || window.__pixi1.st.fellBack)", timeout=60000)
            start_single(pg); god(pg)
            pg.evaluate("() => { window.__dbg.startWave(5); }"); god(pg)
            pg.wait_for_timeout(900)
            pg.evaluate("() => { window.__perf1.sendBeacon(5, 'gl_active_test'); }")
            pg.wait_for_timeout(200)
            lost_ok = pg.evaluate("""() => {
                const app = window.__pixi1.getApp();
                const gl = app && app.renderer && app.renderer.gl;
                const ext = gl && gl.getExtension('WEBGL_lose_context');
                if (ext) { ext.loseContext(); return true; }
                const c = document.getElementById('glCanvas');
                if (c) { c.dispatchEvent(new Event('webglcontextlost')); return true; }
                return false;
            }""")
            pg.wait_for_timeout(500)
            st = pg.evaluate("""() => ({
                glActive: window.__pixi1.glActive(),
                glState: window.__pixi1.glState(),
                fellBack: window.__pixi1.st.fellBack,
                reason: window.__pixi1.st.fallbackReason,
                ctxLost: window.__pixi1.st.ctxLost,
                glDisp: document.getElementById('glCanvas') ? document.getElementById('glCanvas').style.display : '',
                gcBg: document.getElementById('gameCanvas') ? document.getElementById('gameCanvas').style.background : '',
                toastTxt: document.getElementById('toast') ? document.getElementById('toast').textContent : ''
            })""")
            pg.wait_for_timeout(700)
            pg.evaluate("() => { window.__perf1.sendBeacon(6, 'gl_fallback_test'); }")
            pg.wait_for_timeout(250)
            gl_vals = [urllib.parse.parse_qs(urllib.parse.urlsplit(x).query).get('gl', [''])[0] for x in reqs]
            R.check('WEBGL_lose_context：自动回退 2D、隐藏 #glCanvas 并弹提示',
                    lost_ok and not st['glActive'] and st['fellBack'] and st['glState'] == 2
                    and st['ctxLost'] >= 1 and st['glDisp'] == 'none' and '兼容模式' in st['toastTxt'],
                    st)
            R.check('/__perf 上报 gl 字段：运行中 gl=1，回退后 gl=2',
                    '1' in gl_vals and '2' in gl_vals, {'gl_vals': gl_vals, 'reqs': reqs})
            R.check('ctx_loss: 0 pageerror', not pageerrors(R, 'ctx_loss'))
        finally:
            clean_close(ctx, pg)
    finally:
        b.close()


def test_camera_and_readability(p):
    b = launch_b(p)
    try:
        # Unified camera zoom on m390 & d1280 + crate click + #pauseViewBtn persistence
        ctx, pg = mk(b, R, 'cam_m390', 'm390')
        fast_boot(pg, u('autodpr=0'))
        start_single(pg); god(pg)
        pg.wait_for_timeout(500)
        z_m = pg.evaluate("() => window.__cam1.zoom()")
        snap(pg, SH / 'cam_unified_m390.png')
        R.check('CAM1 统一视野(m390): zoom ≈ 0.58', 0.55 <= z_m <= 0.62, {'zoom': z_m})

        # Test zoomed crate click coordinate conversion!
        click_pos = pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
            const cid = 987654;
            g.drops.push({ cid, x: 180, y: 90, kind: 'crate', val: 1, magnet: false });
            const z = window.__cam1.zoom();
            const rect = document.getElementById('gameCanvas').getBoundingClientRect();
            return {
                x: rect.left + window.innerWidth / 2 + 180 * z,
                y: rect.top + window.innerHeight / 2 + 90 * z,
                cid
            };
        }""")
        pg.mouse.click(click_pos['x'], click_pos['y'])
        pg.wait_for_timeout(300)
        claimed = pg.evaluate(f"() => !window.__dbg.game.drops.some(d => d.cid === {click_pos['cid']})")
        R.check('CAM1 缩放后点击宝箱：世界坐标反算准确命中', claimed, click_pos)

        # Toggle classic view via #pauseViewBtn and verify reload persistence
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }")
        pg.wait_for_timeout(200)
        btn_before = pg.locator('#pauseViewBtn').inner_text()
        pg.locator('#pauseViewBtn').click()
        pg.wait_for_timeout(250)
        btn_after = pg.locator('#pauseViewBtn').inner_text()
        z_classic = pg.evaluate("() => ({ z: window.__cam1.zoom(), ls: localStorage.getItem('tudou_agent_view_v1') })")
        pg.locator('#resumeBtn').click(); pg.wait_for_timeout(300)
        snap(pg, SH / 'cam_classic_m390.png')
        pair_img(SH / 'cam_unified_m390.png', SH / 'cam_classic_m390.png', SH / 'cam_m390_pair.png')
        R.check('CAM1 经典视野切换：#pauseViewBtn 生效并写入 tudou_agent_view_v1',
                '统一' in btn_before and '经典' in btn_after and z_classic['z'] == 1 and z_classic['ls'] == 'classic',
                {'before': btn_before, 'after': btn_after, 'state': z_classic})

        # Reload and verify persistence
        fast_boot(pg, u('autodpr=0'))
        z_persist = pg.evaluate("() => ({ z: window.__cam1.zoom(), classic: window.__cam1.classic })")
        R.check('CAM1 刷新保持经典视野偏好', z_persist['z'] == 1 and z_persist['classic'], z_persist)
        R.check('cam_m390: 0 pageerror', not pageerrors(R, 'cam_m390'))
        ctx.close()

        # Desktop 1280 zoom check
        ctx, pg = mk(b, R, 'cam_d1280', 'd1280')
        fast_boot(pg, u('autodpr=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(300)
        z_d = pg.evaluate("() => window.__cam1.zoom()")
        R.check('CAM1 统一视野(d1280): zoom ≈ 1.05', 1.0 <= z_d <= 1.15, {'zoom': z_d})
        R.check('cam_d1280: 0 pageerror', not pageerrors(R, 'cam_d1280'))
        ctx.close()

        # READ1 Readability checks on m390 Wave 15 (2D)
        ctx, pg = mk(b, R, 'read1_w15', 'm390')
        fast_boot(pg, u('autodpr=0'))
        start_single(pg); god(pg)
        pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
            g.enemies.length = 0; g.bullets.length = 0; g.weapons.length = 0;
            const t = g.animTime || 1;
            const mkEn = (o) => Object.assign({ vx: 0, vy: 0, speed: 0, dmg: 0, hitFlash: 0, spawnAnim: 0, aiState: 'chase', aiTimer: 99, slowTimer: 0, dead: false }, o);
            for (let i = 0; i < 8; i++) {
                g.enemies.push(mkEn({ eid: 5000+i, kind: 'bruiser', elite: true, boss: false, x: (i-3.5)*45, y: -60, radius: 24, hp: 50, maxHp: 100, color: '#fbbf24' }));
            }
            for (let i = 0; i < 3; i++) {
                g.enemies.push(mkEn({ eid: 6000+i, kind: 'chaser', elite: false, boss: false, x: i*10 - 10, y: 4, radius: 18, hp: 40, maxHp: 40, color: '#ef4444' }));
            }
            g.enemies.push(mkEn({ eid: 6100, kind: 'chaser', elite: false, boss: false, x: -90, y: 60, radius: 18, hp: 20, maxHp: 40, _hurtAt: t - 5.0, color: '#ef4444' }));
            g.enemies.push(mkEn({ eid: 6101, kind: 'chaser', elite: false, boss: false, x: 90, y: 60, radius: 18, hp: 20, maxHp: 40, _hurtAt: t, color: '#ef4444' }));
        }""")
        pg.wait_for_timeout(250)
        rd = pg.evaluate("""() => ({
            eliteBars: window.__read1.st.eliteBarsShown,
            normalBars: window.__read1.st.normalBarsShown,
            silDraws: window.__read1.st.silDraws,
            ringDraws: window.__read1.st.ringDraws
        })""")
        R.check('READ1 G2 精英血条上限 ≤4 且普通怪仅 2s 受伤显示',
                rd['eliteBars'] == 4 and rd['normalBars'] <= 2, rd)
        R.check('READ1 G1 主角脚下定位环与 2D 重叠剪影触发',
                rd['ringDraws'] > 0 and rd['silDraws'] > 0, rd)
        R.check('read1_w15: 0 pageerror', not pageerrors(R, 'read1_w15'))
        ctx.close()
    finally:
        b.close()


def test_master_off(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'pixi1_off', 'm390')
        fast_boot(pg, u('pixi1=0&gl=1'))
        start_single(pg); god(pg); pg.wait_for_timeout(400)
        o = pg.evaluate("""() => ({
            on: window.__pixi1.on,
            glActive: window.__pixi1.glActive(),
            camOn: window.__cam1.on,
            zoom: window.__cam1.zoom(),
            readOn: window.__read1.on
        })""")
        R.check('?pixi1=0 主开关：全关闭且 zoom=1、不启 GL',
                not o['on'] and not o['glActive'] and not o['camOn'] and o['zoom'] == 1 and not o['readOn'], o)
        R.check('pixi1_off: 0 pageerror', not pageerrors(R, 'pixi1_off'))
        ctx.close()
    finally:
        b.close()


def main():
    with sync_playwright() as p:
        for fn in (test_default_off, test_webgl_batching_and_pool, test_gl_vs_2d_visual,
                   test_context_loss_and_beacon, test_camera_and_readability, test_master_off):
            try:
                fn(p)
            except Exception as e:
                R.check(f'{fn.__name__}: 异常', False, repr(e)[:500])
    res = R.save()
    sys.exit(1 if res['n_fail'] else 0)


if __name__ == '__main__':
    main()
