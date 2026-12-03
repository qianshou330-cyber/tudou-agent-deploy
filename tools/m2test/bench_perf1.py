"""[M2] 性能对照：release_bugfix1 (8091) vs release_perf1 (8094)。

① 第 15 波压力（手机 390 dpr=2，无敌 + 绕圈 16 秒让动态 DPR 自然稳定，再采 240 帧真实 rAF 间隔），各跑 2 轮：
   - bugfix1（基线）
   - perf1（默认全开：动态 DPR + 静态贴花缓存 + 视口裁剪）
   - perf1_fixdpr（?autodpr=0，仅测缓存 + 裁剪的纯收益）
   验收标准：perf1 平均帧间隔比 bugfix1 低 ≥10%（本机 SwiftShader 只看比例）。
② slow15 弱网（150ms / 187.5KB/s）冷启动不回退。

用法：python3 tools/m2test/bench_perf1.py
输出：docs/perf1_build/perf/bench_perf1.json
"""
import os, sys, json, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

URLS = {
    'bugfix1': os.environ.get('M2_BASE', 'http://127.0.0.1:8091'),
    'perf1': os.environ.get('M2_NEW', 'http://127.0.0.1:8094'),
}
OUT = ROOT / os.environ.get('M1_DOC_DIR', 'docs/perf1_build') / 'perf'
R = Rec(OUT, 'bench_perf1')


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
    cases = [
        ('bugfix1', URLS['bugfix1'] + '/?nosplash=1&tutorial=0'),
        ('perf1_fixdpr', URLS['perf1'] + '/?nosplash=1&tutorial=0&autodpr=0'),
        ('perf1', URLS['perf1'] + '/?nosplash=1&tutorial=0'),
    ]
    for rnd in range(2):
        for name, u in cases:
            tag = f'w15_{name}_{rnd}'
            ctx, pg = mk(b, R, tag, 'm390')
            try:
                boot(pg, u); start_single(pg); god(pg)
                pg.evaluate("() => { window.__dbg.startWave(15); }"); pg.wait_for_timeout(400); god(pg)
                kite(pg, 16)
                meta = pg.evaluate("() => ({ enemies: window.__dbg.game.enemies.length, dpr: window.__perf1 ? window.__perf1.st.dpr : (window.devicePixelRatio || 1), culled: window.__perf1 ? window.__perf1.st.culled : 0, decHit: window.__perf1 ? window.__perf1.st.decalHit : 0 })")
                s = summ(frames(pg)); s.update(meta)
                res.setdefault(name, []).append(s); R.note(tag, s)
            except Exception as e:
                R.check(f'{tag}: 异常', False, repr(e)[:300])
            ctx.close()

    if res.get('bugfix1') and res.get('perf1'):
        bavg = sum(x['avg'] for x in res['bugfix1']) / len(res['bugfix1'])
        navg = sum(x['avg'] for x in res['perf1']) / len(res['perf1'])
        favg = sum(x['avg'] for x in res.get('perf1_fixdpr', [])) / max(1, len(res.get('perf1_fixdpr', [])))
        gain = round((bavg - navg) / bavg * 100, 1)
        gain_fix = round((bavg - favg) / bavg * 100, 1) if res.get('perf1_fixdpr') else None
        R.note('summary_w15', {'bugfix1_avg': round(bavg, 2), 'perf1_fixdpr_avg': round(favg, 2), 'perf1_avg': round(navg, 2), 'gain_pct': gain, 'gain_fixdpr_pct': gain_fix})
        R.check('第 15 波平均帧间隔：perf1 比 bugfix1 低 ≥10%（两轮平均）', gain >= 10.0, {'bugfix1': round(bavg, 2), 'perf1': round(navg, 2), 'gain_pct': gain})

    # slow15 冷启动
    for name in ('bugfix1', 'perf1'):
        tag = f'slow15_{name}'
        ctx, pg = mk(b, R, tag, 'm390')
        try:
            cdp = ctx.new_cdp_session(pg)
            cdp.send('Network.enable'); cdp.send('Network.setCacheDisabled', {'cacheDisabled': True})
            cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 150, 'downloadThroughput': 187500, 'uploadThroughput': 93750})
            t0 = time.time()
            pg.goto(URLS[name] + '/?tutorial=0', wait_until='commit', timeout=180000)
            pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn') && (!document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done))", timeout=180000, polling=200)
            t_ready = round(time.time() - t0, 1)
            R.note(tag, {'title_ready_s': t_ready}); res[tag] = t_ready
        except Exception as e:
            R.check(f'{tag}: 异常', False, repr(e)[:300])
        ctx.close()
    if 'slow15_bugfix1' in res and 'slow15_perf1' in res:
        R.check('slow15 冷启动：perf1 不比 bugfix1 慢 10% 以上', res['slow15_perf1'] <= res['slow15_bugfix1'] * 1.10 + 1, {'bugfix1': res['slow15_bugfix1'], 'perf1': res['slow15_perf1']})

    for t in R.errors:
        pe = pageerrors(R, t)
        if pe: R.check(f'{t}: 0 pageerror', False, pe[:3])
    b.close()
R.save()
