"""[M1] 性能对照：bugfix1 不应带来性能回退。

① 第 15 波压力（无敌 + 绕圈），手机 390 视口，before vs new 各采 240 帧帧间隔（rAF 间隔，不是被 0.05 封顶的 dt）。
② slow15 弱网（150ms / 187.5KB/s）冷启动：到标题页可点的时间，before vs new。
本机 SwiftShader 软件渲染，绝对值只看比例。
用法：python3 tools/m1test/perf_bench.py
输出：docs/bugfix1_build/perf/perf_bench.json
"""
import sys, json, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from m1common import *

OUT = ROOT / 'docs' / 'bugfix1_build' / 'perf'
R = Rec(OUT, 'perf_bench')


def frames(pg, n=240):
    return pg.evaluate(f"""() => new Promise(res => {{ const a = []; let last = 0; const f = (t) => {{ if (last) a.push(t - last); last = t; if (a.length >= {n}) res(a); else requestAnimationFrame(f); }}; requestAnimationFrame(f); }})""")


def summ(a):
    a = sorted(a); n = len(a)
    return {'n': n, 'avg': round(sum(a) / n, 2), 'p50': round(a[n // 2], 2), 'p95': round(a[int(n * 0.95)], 2), 'max': round(a[-1], 2)}


def kite(pg, sec):
    end = time.time() + sec; i = 0
    while time.time() < end:
        k = ('KeyD', 'KeyS', 'KeyA', 'KeyW')[i % 4]; pg.keyboard.down(k); pg.wait_for_timeout(450); pg.keyboard.up(k); i += 1
        god(pg)


with sync_playwright() as pw:
    b = launch(pw)
    res = {}
    for rnd in range(2):
        for site in ('before', 'new'):
            tag = f'w15_{site}_{rnd}'
            ctx, pg = mk(b, R, tag, 'm390')
            try:
                boot(pg, url(site)); start_single(pg); god(pg)
                pg.evaluate("() => { const d = window.__dbg; d.startWave(15); }"); pg.wait_for_timeout(400); god(pg)
                kite(pg, 12)
                n_en = pg.evaluate("() => window.__dbg.game.enemies.length")
                s = summ(frames(pg)); s['enemies'] = n_en
                res.setdefault(site, []).append(s); R.note(tag, s)
            except Exception as e:
                R.check(f'{tag}: 异常', False, repr(e)[:300])
            ctx.close()
    if res.get('before') and res.get('new'):
        bavg = sum(x['avg'] for x in res['before']) / len(res['before']); navg = sum(x['avg'] for x in res['new']) / len(res['new'])
        R.check('第 15 波平均帧间隔：new 不比 before 慢 10% 以上（两轮平均）', navg <= bavg * 1.10, {'before_avg': round(bavg, 2), 'new_avg': round(navg, 2)})
    # slow15 冷启动
    for site in ('before', 'new'):
        tag = f'slow15_{site}'
        ctx, pg = mk(b, R, tag, 'm390')
        try:
            cdp = ctx.new_cdp_session(pg)
            cdp.send('Network.enable'); cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
            cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 150, 'downloadThroughput': 187500, 'uploadThroughput': 93750})
            t0 = time.time()
            pg.goto(SITES[site] + '/?tutorial=0', wait_until='commit', timeout=180000)
            pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn') && (!document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done))", timeout=180000, polling=200)
            t_ready = round(time.time() - t0, 1)
            R.note(tag, {'title_ready_s': t_ready})
            res[tag] = t_ready
        except Exception as e:
            R.check(f'{tag}: 异常', False, repr(e)[:300])
        ctx.close()
    if 'slow15_before' in res and 'slow15_new' in res:
        R.check('slow15 冷启动到标题页：new 不比 before 慢 10% 以上', res['slow15_new'] <= res['slow15_before'] * 1.10 + 1, {'before': res['slow15_before'], 'new': res['slow15_new']})
    for t in R.errors:
        pe = pageerrors(R, t)
        if pe: R.check(f'{t}: 0 pageerror', False, pe[:3])
    b.close()
R.save()
