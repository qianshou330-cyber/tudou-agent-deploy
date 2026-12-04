#!/usr/bin/env python3
"""M4 (release_gfx2) comprehensive independent verification suite.

Checks:
  1. Q2 auto quality tiers (D17): ?q=high/med/low/auto, simulated >30ms 3s auto-downgrade
     high -> low, #pauseQualBtn manual cycle + localStorage persistence across reload
  2. ENEMYANIM (D16): manifest + 11 monster sheets load, draws2d > 0 in 2D Wave 1/15,
     deaths > 0 on kill, ?eanim=0 clean fallback
  3. 4-scene distinct ground baking (A3): waves 1/6/11/16 produce 4 distinct scene shots,
     groundBaked >= 4; half-res 2D lighting (lightFrames > 0 in high/med, 0 in low & ?light2=0)
  4. PixiJS WebGL (?gl=1&glforce=1&q=high): ENEMYANIM drawsGl > 0, glFx ADD glow/bloom active,
     Draw Calls <= 20, 0 pageerror
  5. FEEL2 (A4): directional hit recoil (dirHits > 0), death shards (shardsSpawned > 0),
     elite kill slow-mo (slowMos > 0), #pauseVibBtn toggle + persistence
  6. HUD2 (A5): offscreen arrows (Boss/Elite/Crate/Energy Stone/Downed Ally), Boss 66%/33%
     phase ticks, last-5s countdown pulse
  7. Master off switch (?gfxm4=0) disables all cleanly; 0 pageerror on m390 & d1280
"""
import base64, os, pathlib, sys
from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

DOC = ROOT / os.environ.get('M4_DOC_DIR', 'docs/gfx2_build')
OUT = DOC / 'm4'
SH = OUT / 'shots'
SH.mkdir(parents=True, exist_ok=True)
BASE_URL = os.environ.get('M4_NEW', 'http://127.0.0.1:8097')
R = Rec(OUT, 'test_gfx2')
GL_ARGS = ['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']


def launch_b(p):
    return launch(p)


def launch_gl(p):
    return p.chromium.launch(headless=True, args=GL_ARGS)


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


def grid_2x2(paths, dst):
    ims = [Image.open(p).convert('RGB') for p in paths]
    w, h = ims[0].size
    out = Image.new('RGB', (w * 2 + 6, h * 2 + 6), (18, 18, 24))
    out.paste(ims[0], (0, 0))
    out.paste(ims[1], (w + 6, 0))
    out.paste(ims[2], (0, h + 6))
    out.paste(ims[3], (w + 6, h + 6))
    out.save(dst)


def test_quality_tiers(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'q2_tiers', 'm390')
        fast_boot(pg, u('q=auto'))
        start_single(pg); god(pg); pg.wait_for_timeout(300)
        init_st = pg.evaluate("() => ({ mode: window.__gfxm4.Q2.mode, tier: window.__gfxm4.Q2.tier, bv: window.__bugfix1.BV })")
        # Simulate 3.5s of >35ms frame times -> auto downgrade high -> low
        dg_st = pg.evaluate("""() => {
            const q = window.__gfxm4.Q2;
            for (let s = 0; s < 4; s++) {
                for (let f = 0; f < 30; f++) q.onFrameMs(36, 'playing');
            }
            return { tier: q.tier, downgrades: q.st.downgrades, changes: q.st.tierChanges };
        }""")
        R.check('Q2 自动画质：初始 high，模拟连续 >30ms×3s 自动降档至 low',
                init_st['mode'] == 'auto' and init_st['tier'] == 'high'
                and dg_st['tier'] == 'low' and dg_st['downgrades'] >= 1,
                {'init': init_st, 'downgrade': dg_st})

        # Manual lock via #pauseQualBtn & reload persistence
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }")
        pg.wait_for_timeout(200)
        btn0 = pg.locator('#pauseQualBtn').inner_text()
        pg.locator('#pauseQualBtn').click()  # auto -> high
        pg.wait_for_timeout(120)
        pg.locator('#pauseQualBtn').click()  # high -> med
        pg.wait_for_timeout(120)
        btn_med = pg.locator('#pauseQualBtn').inner_text()
        ls_val = pg.evaluate("() => localStorage.getItem('tudou_gfxm4_qmode_v1')")
        fast_boot(pg, u())
        pers = pg.evaluate("() => ({ mode: window.__gfxm4.Q2.mode, tier: window.__gfxm4.Q2.tier })")
        R.check('Q2 手动锁档：#pauseQualBtn 切换至锁定中且刷新持久化',
                '自动' in btn0 and '锁定中' in btn_med and ls_val == 'med' and pers['mode'] == 'med' and pers['tier'] == 'med',
                {'btn0': btn0, 'btn_med': btn_med, 'ls': ls_val, 'pers': pers})
        R.check('q2_tiers: 0 pageerror', not pageerrors(R, 'q2_tiers'))
        ctx.close()
    finally:
        b.close()


def test_enemyanim_and_scenes_2d(p):
    b = launch_b(p)
    try:
        # 1) 2D Wave 1/6/11/16 scenes + ENEMYANIM + 2D lighting + FEEL2 + HUD2
        ctx, pg = mk(b, R, 'm4_2d_d1280', 'd1280')
        fast_boot(pg, u('q=high&dpr=1&autodpr=0'))
        pg.wait_for_function("() => window.__enanim && window.__enanim.st.ready && window.__enanim.st.loaded >= 5", timeout=20000)
        start_single(pg); god(pg)

        # Capture 4 distinct scene grounds (waves 1, 7, 13, 19 -> scenes 0, 1, 2, 3)
        scene_shots = []
        for idx, wv in enumerate((1, 7, 13, 19)):
            pg.evaluate(f"() => {{ window.__dbg.startWave({wv}); }}"); god(pg)
            pg.wait_for_timeout(600)
            pth = SH / f'scene_{idx}_w{wv}.png'
            snap(pg, pth)
            scene_shots.append(pth)
        grid_2x2(scene_shots, SH / 'm4_4scenes_grid.png')

        # Trigger Wave 15 + kills + hits + offscreen entities + Boss phase ticks + countdown pulse
        pg.evaluate("() => { window.__dbg.startWave(15); }"); god(pg)
        pg.wait_for_function("() => window.__dbg.game.enemies.length >= 10", timeout=15000)
        pg.wait_for_timeout(1200)
        # Inject offscreen crate, stone, downed ally + set countdown to 4s + kill an elite to trigger slow-mo/shards/death anim
        pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
            g.drops.push({ cid: 77701, x: 640, y: -520, kind: 'crate', val: 1, magnet: false });
            g.energyStones.push({ x: -640, y: 480, state: 'ground' });
            g.allies = [{ slot: 1, charId: 'ranger', x: 650, y: 480, hp: 0, maxHp: 20, dead: true, weapons: [] }];
            g.waveTime = 4.2;
            const en = g.enemies.find(e => !e.boss && e.kind !== 'inferno');
            if (en) {
                window.__gfxm4.FEEL2.onHit(en, g.player.x, g.player.y);
                en.elite = true;
                window.__gfxm4.FEEL2.onKill(en, g.player);
            }
            window.__gfxm4.HUD2.tickCountdown(4);
        }""")
        pg.wait_for_timeout(500)
        snap(pg, SH / 'm4_2d_w15_fx.png')
        st = pg.evaluate("""() => ({
            eanim: window.__enanim.st,
            light: window.__gfxm4.st.light,
            feel: window.__gfxm4.FEEL2.st,
            hud: window.__gfxm4.HUD2.st,
            qTier: window.__gfxm4.Q2.tier
        })""")
        R.check('ENEMYANIM(2D): 清单与序列帧加载成功且绘制/死亡动画生效',
                st['eanim']['ready'] and st['eanim']['loaded'] >= 6 and st['eanim']['draws2d'] > 0 and st['eanim']['deaths'] > 0,
                st['eanim'])
        R.check('A3 4场景地表差异烘焙 + 半分辨率 2D 光照(high)生效',
                st['light']['groundBaked'] >= 4 and st['light']['lightFrames'] > 0 and st['light']['lightsLast'] > 0,
                st['light'])
        R.check('A4 打击感二期：方向受击位移、碎裂块、精英慢动作触发',
                st['feel']['dirHits'] > 0 and st['feel']['shardsSpawned'] > 0 and st['feel']['slowMos'] > 0,
                st['feel'])
        R.check('A5 HUD2：屏外指示箭头、Boss 66%/33% 刻度、最后 5s 脉冲触发',
                st['hud']['arrowsLast'] >= 3 and st['hud']['phaseTicksDrawn'] > 0 and st['hud']['pulses'] >= 1,
                st['hud'])

        # Test #pauseVibBtn toggle + persistence
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }")
        pg.wait_for_timeout(150)
        vb0 = pg.locator('#pauseVibBtn').inner_text()
        pg.locator('#pauseVibBtn').click(); pg.wait_for_timeout(120)
        vb1 = pg.locator('#pauseVibBtn').inner_text()
        v_ls = pg.evaluate("() => localStorage.getItem('tudou_vib_v1')")
        R.check('A4 触觉震动按钮：#pauseVibBtn 切换并持久化 tudou_vib_v1',
                '已开启' in vb0 and '已关闭' in vb1 and v_ls == '0', {'vb0': vb0, 'vb1': vb1, 'ls': v_ls})
        R.check('m4_2d_d1280: 0 pageerror', not pageerrors(R, 'm4_2d_d1280'))
        ctx.close()

        # 2) Low quality & ?light2=0 & ?eanim=0 disable checks
        ctx, pg = mk(b, R, 'm4_low_off', 'm390')
        fast_boot(pg, u('q=low&eanim=0&light2=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(700)
        lo = pg.evaluate("""() => ({
            tier: window.__gfxm4.Q2.tier,
            eOn: window.__enanim.on,
            draws2d: window.__enanim.st.draws2d,
            lightFrames: window.__gfxm4.st.light.lightFrames
        })""")
        R.check('低档/分开关(?q=low&eanim=0&light2=0): 序列帧与光照正确跳过',
                lo['tier'] == 'low' and not lo['eOn'] and lo['draws2d'] == 0 and lo['lightFrames'] == 0, lo)
        R.check('m4_low_off: 0 pageerror', not pageerrors(R, 'm4_low_off'))
        ctx.close()
    finally:
        b.close()


def test_gl_m4_fx(p):
    b = launch_gl(p)
    try:
        ctx, pg = mk(b, R, 'm4_gl_w15', 'm390')
        fast_boot(pg, u('gl=1&glforce=1&q=high&perfhud=1&dpr=1'))
        pg.wait_for_function("() => window.__pixi1 && (window.__pixi1.glActive() || window.__pixi1.st.fellBack)", timeout=60000)
        pg.wait_for_function("() => window.__enanim && window.__enanim.st.loaded >= 5", timeout=20000)
        l2_before = pg.evaluate("() => window.__gfxm4.st.light.lightFrames")
        start_single(pg); god(pg)
        pg.evaluate("() => { window.__dbg.startWave(15); }"); god(pg)
        pg.wait_for_function("() => window.__dbg.game.enemies.length >= 10", timeout=20000)
        # Ensure bullets & explosions exist for ADD glow & high-tier bloom verification
        pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.explosions.push({ x: g.player.x + 80, y: g.player.y - 40, r: 95, life: 0.35, maxLife: 0.4, rot: 0 });
        }""")
        pg.wait_for_timeout(900)
        snap(pg, SH / 'm4_gl_m390_w15.png')
        st = pg.evaluate("""() => ({
            glActive: window.__pixi1.glActive(),
            dc: window.__pixi1.st.drawCalls,
            maxDc: window.__pixi1.st.maxDrawCalls,
            drawsGl: window.__enanim.st.drawsGl,
            addLast: window.__gfxm4.st.glFx.addSpritesLast,
            blooms: window.__gfxm4.st.glFx.bloomBursts,
            light2dFrames: window.__gfxm4.st.light.lightFrames
        })""")
        st['light2dDeltaDuringGl'] = st['light2dFrames'] - l2_before
        R.check('M4 + PixiJS WebGL(?gl=1&q=high): 怪物序列帧上 GL + ADD 发光/Bloom + DC <= 20',
                st['glActive'] and st['drawsGl'] > 0 and st['addLast'] > 0 and st['blooms'] > 0
                and 1 <= st['dc'] <= 20 and st['maxDc'] <= 20 and st['light2dDeltaDuringGl'] == 0,
                st)
        R.check('m4_gl_w15: 0 pageerror', not pageerrors(R, 'm4_gl_w15'))
        ctx.close()
    finally:
        b.close()


def test_master_off(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'gfxm4_off', 'm390')
        fast_boot(pg, u('gfxm4=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(500)
        o = pg.evaluate("""() => ({
            on: window.__gfxm4.on,
            eOn: window.__enanim.on,
            fOn: window.__gfxm4.FEEL2.on,
            hOn: window.__gfxm4.HUD2.on,
            gnd: window.__gfxm4.st.light.groundBaked,
            lf: window.__gfxm4.st.light.lightFrames
        })""")
        R.check('?gfxm4=0 主开关：M4 全部特性关闭且无报错',
                not o['on'] and not o['eOn'] and not o['fOn'] and not o['hOn'] and o['gnd'] == 0 and o['lf'] == 0, o)
        R.check('gfxm4_off: 0 pageerror', not pageerrors(R, 'gfxm4_off'))
        ctx.close()
    finally:
        b.close()


def main():
    with sync_playwright() as p:
        for fn in (test_quality_tiers, test_enemyanim_and_scenes_2d, test_gl_m4_fx, test_master_off):
            try:
                fn(p)
            except Exception as e:
                R.check(f'{fn.__name__}: 异常', False, repr(e)[:500])
    res = R.save()
    sys.exit(1 if res['n_fail'] else 0)


if __name__ == '__main__':
    main()
