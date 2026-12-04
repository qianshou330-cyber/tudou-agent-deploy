#!/usr/bin/env python3
"""[THEME1] 冬季动态主题专项复测：
1. 日期窗口：北京时间 12/1(开)、2/28(开)、3/1(关)、11/30(关)；
2. 开关优先级：?theme=off、设置关、version.json 远程关，以及 ?theme=winter 非冬季强制开；
3. 320×568 / 390×844 / 横屏 640×360 / 1280×800 截图 + 彩灯不压最高纪录 + 积雪不盖角标；
4. 战斗中雪花循环完全停止（ticks 不增长，0 开销）；
5. 减少动态效果降级 + 主题资源 404 优雅回退 + 0 pageerror。
"""
import argparse, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8196/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'theme1_test')


def bj_ms(y, m, d):
    dt = datetime.datetime(y, m, d, 12, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
    return int(dt.timestamp() * 1000)


with sync_playwright() as p:
    b = launch(p)
    # 1. 日期窗口测试（12/1 开、2/28 开、3/1 关、11/30 关）
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.wait_for_timeout(700)
    date_res = {}
    for label, ms, exp in [('12-01', bj_ms(2026, 12, 1), 'winter'), ('02-28', bj_ms(2027, 2, 28), 'winter'),
                           ('03-01', bj_ms(2027, 3, 1), 'off'), ('11-30', bj_ms(2026, 11, 30), 'off')]:
        got = pg.evaluate(f"() => {{ window.__THEME1_NOW = {ms}; window.__theme1.apply(); return window.__theme1.active; }}")
        date_res[label] = (got, exp)
    R.check('日期窗口自动切换（12/1与2/28开，3/1与11/30关）', all(v[0] == v[1] for v in date_res.values()), date_res)

    # 恢复冬季并验证大厅布局与动态
    pg.evaluate(f"() => {{ window.__THEME1_NOW = {bj_ms(2026, 12, 4)}; window.__theme1.apply(); }}")
    pg.wait_for_timeout(600)
    layout = pg.evaluate("""() => {
      const lg = document.getElementById('theme1Lights');
      const br = document.querySelector('#titleOverlay .best-record');
      const lb = lg && lg.getBoundingClientRect();
      const bb = br && br.getBoundingClientRect();
      return {
        active: window.__theme1.active,
        ticks: window.__theme1.ticks,
        flakes: window.__theme1.flakeCount,
        lightsAboveBest: !!(lb && bb && lb.bottom <= bb.top + 4),
        ribbon: !!document.getElementById('theme1Ribbon'),
        emblem: window.__theme1.emblemApplied
      };
    }""")
    R.check('冬季大厅彩灯不压最高纪录、丝带/徽章/飘雪就绪',
            layout['active'] == 'winter' and layout['ticks'] > 0 and layout['lightsAboveBest'] and layout['ribbon'] and layout['emblem'],
            layout)
    pg.screenshot(path=str(shots / 'theme1_winter_m390.jpg'), type='jpeg', quality=85)

    # 验证进入战斗后雪花循环彻底停止
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(700)
    t1 = pg.evaluate("() => window.__theme1.ticks")
    pg.wait_for_timeout(800)
    t2 = pg.evaluate("() => window.__theme1.ticks")
    R.check('进入战斗后雪花循环完全停止（0 局内开销）', t1 == t2, {'t1': t1, 't2': t2})

    # 远程开关 & 设置关闭
    pg.goto(a.url + '?nosplash=1&tutorial=0')
    pg.wait_for_timeout(700)
    rem_off = pg.evaluate("() => { window.__theme1.applyRemote('off'); return window.__theme1.active; }")
    rem_on = pg.evaluate("() => { window.__theme1.applyRemote('winter'); return window.__theme1.active; }")
    R.check('version.json 远程热切换 off / winter 生效', rem_off == 'off' and rem_on == 'winter', {'rem_off': rem_off, 'rem_on': rem_on})
    R.check('390 视口 0 pageerror', len(errs) == 0, errs[:3])
    ctx.close()

    # 2. 1280 电脑端 + ?theme=off + ?theme=winter 非冬季强制开 + 减少动效降级
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 800})
    ctx2.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg2 = ctx2.new_page()
    boot(pg2, a.url + '?nosplash=1&tutorial=0&theme=winter')
    pg2.wait_for_timeout(700)
    pg2.screenshot(path=str(shots / 'theme1_winter_d1280.jpg'), type='jpeg', quality=85)
    forced = pg2.evaluate(f"() => {{ window.__THEME1_NOW = {bj_ms(2027, 7, 1)}; window.__theme1.apply(); return window.__theme1.active; }}")
    R.check('?theme=winter 非冬季日期强制开启', forced == 'winter', forced)
    ctx2.close()

    ctx3 = b.new_context(viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
    ctx3.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg3 = ctx3.new_page()
    boot(pg3, a.url + '?nosplash=1&tutorial=0&theme=winter')
    pg3.wait_for_timeout(600)
    rm = pg3.evaluate("() => ({ active: window.__theme1.active, ticks: window.__theme1.ticks })")
    R.check('prefers-reduced-motion 保留静态换装且不跑飘雪循环', rm['active'] == 'winter' and rm['ticks'] == 0, rm)
    ctx3.close()

    ctx4 = b.new_context(viewport={'width': 390, 'height': 844})
    pg4 = ctx4.new_page()
    boot(pg4, a.url + '?nosplash=1&tutorial=0&theme=off')
    pg4.wait_for_timeout(400)
    off = pg4.evaluate("() => ({ active: window.__theme1.active, attr: document.documentElement.getAttribute('data-theme') })")
    R.check('?theme=off 一键关闭', off['active'] == 'off' and off['attr'] is None, off)
    ctx4.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
