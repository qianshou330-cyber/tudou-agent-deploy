#!/usr/bin/env python3
"""[HOTFIX1] 老内核兼容专项复测：
1. 删除 CanvasRenderingContext2D.prototype.roundRect 与 OffscreenCanvasRenderingContext2D.prototype.roundRect，
   验证 polyfill 自动接管、开局打满 3 波（推进波次）0 pageerror、主画布战场像素非空；
2. 模拟 render 抛错：验证主循环不卡死、renderErrs 递增、连续 30 帧后出现刷新提示；
3. 验证 ?compat1=0 关闭开关有效；
4. 390 与 1280 两种视口截图存盘。
"""
import argparse, json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DELETE_RR = """
try { delete CanvasRenderingContext2D.prototype.roundRect; } catch (e) {}
try { if (typeof OffscreenCanvasRenderingContext2D !== 'undefined') delete OffscreenCanvasRenderingContext2D.prototype.roundRect; } catch (e) {}
"""

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8091/')
ap.add_argument('--out', default='docs/hotfix1_build')
a = ap.parse_args()

out = pathlib.Path(a.out)
if not out.is_absolute():
    out = ROOT / out
shots = out / 'shots'
shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'compat_test')


def canvas_non_empty(pg):
    return pg.evaluate("""() => {
      const c = document.getElementById('gameCanvas') || document.querySelector('canvas');
      if (!c) return { ok: false, reason: 'no canvas' };
      const t = document.createElement('canvas');
      t.width = 64; t.height = 64;
      const g = t.getContext('2d');
      g.drawImage(c, 0, 0, 64, 64);
      const d = g.getImageData(0, 0, 64, 64).data;
      let nonBlack = 0, uniq = new Set();
      for (let i = 0; i < d.length; i += 4) {
        if (d[i] + d[i + 1] + d[i + 2] > 20) nonBlack++;
        uniq.add((d[i] >> 4) + ',' + (d[i + 1] >> 4) + ',' + (d[i + 2] >> 4));
      }
      return { ok: nonBlack > 500 && uniq.size >= 8, nonBlack, colors: uniq.size, w: c.width, h: c.height };
    }""")


with sync_playwright() as p:
    b = launch(p)
    # 1. 无 roundRect 模拟老内核：390 手机 + 1280 电脑，推进 3 波
    for vp, (w, h), mob in [('m390', (390, 844), True), ('d1280', (1280, 800), False)]:
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if mob else 1, is_mobile=mob, has_touch=mob)
        ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
        ctx.add_init_script(DELETE_RR)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
        boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
        cinfo = pg.evaluate("() => window.__COMPAT1")
        R.check(f'{vp}: 无 roundRect 时 polyfill 生效', bool(cinfo and cinfo.get('on') and cinfo.get('polyfilled')), cinfo)

        # 开局打 3 波
        pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => document.getElementById('startBtn').click()")
        pg.wait_for_timeout(1400)
        pg.evaluate("() => { if (window.__dbg && window.__dbg.game && window.__dbg.game.player) window.__dbg.game.player.hp = 99999; }")
        for wv in (1, 2, 3):
            if wv > 1:
                pg.evaluate(f"() => {{ if (window.__dbg && window.__dbg.startWave) window.__dbg.startWave({wv}); }}")
            pg.wait_for_timeout(1200)
        px = canvas_non_empty(pg)
        R.check(f'{vp}: 老内核打满 3 波战场画面非空', bool(px.get('ok')), px)
        pg.screenshot(path=str(shots / f'compat_noRR_{vp}_w3.jpg'), type='jpeg', quality=85)
        # 再进商店验证商店 DOM/Canvas 也 0 报错
        pg.evaluate("() => { if (window.__dbg && window.__dbg.debugOpenShopDemo) window.__dbg.debugOpenShopDemo({ wave: 3, materials: 200 }); }")
        pg.wait_for_timeout(800)
        pg.screenshot(path=str(shots / f'compat_noRR_{vp}_shop.jpg'), type='jpeg', quality=85)
        R.check(f'{vp}: 老内核 3 波+商店 0 pageerror', len(errs) == 0, errs[:3])
        ctx.close()

    # 2. 主循环 render 抛错兜底验证
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    res = pg.evaluate("""() => {
      let c = 0;
      for (let i = 0; i < 31; i++) {
        window.__COMPAT1.runRender(() => { c++; throw new Error('injected render boom'); });
      }
      return {
        called: c,
        renderErrs: window.__COMPAT1.renderErrs,
        consecErrs: window.__COMPAT1.consecErrs,
        prompted: window.__COMPAT1.prompted,
        hasBar: !!document.getElementById('compat1ErrBar'),
      };
    }""")
    R.check('主循环 render 连续出错 30 次不抛未捕获异常且弹出刷新提示',
            res['called'] == 31 and res['renderErrs'] >= 31 and res['prompted'] and res['hasBar'] and len(errs) == 0,
            res)
    ctx.close()

    # 3. ?compat1=0 关闭开关验证
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    ctx.add_init_script(DELETE_RR)
    pg = ctx.new_page()
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1&compat1=0')
    off = pg.evaluate("() => ({ c: window.__COMPAT1, hasRR: typeof CanvasRenderingContext2D.prototype.roundRect })")
    R.check('?compat1=0 关闭 polyfill（roundRect 仍为 undefined）',
            off['c'] and off['c']['on'] is False and off['hasRR'] == 'undefined', off)
    ctx.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
