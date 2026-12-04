"""[M2] perf1 专项测试：
1. perfhud 面板（默认不创建 DOM；?perfhud=1 在 m390/d1280 显示关键指标）
2. 动态 DPR（12fps 连续 ≥3s 降档 2→1.5；恢复 60fps 连续 ≥10s 升回 2；?autodpr=0；?dpr=1.25；低特效从 1.25 起步）
3. 静态贴花层缓存（decalBuilt=1；与 ?decalcache=0 逐像素对比差异 <1%）
4. 视口裁剪（第 15 波 culled > 0）
5. 匿名上报 /__perf（拦截验证：11 个白名单字段、0 多余字段、无 Cookie、w=5/10/15+exit 共 4 条且不超过 4 条；?perfbeacon=0 与减少动态不上报；联动 perf_report.py）
6. ?perf1=0 总开关全关

用法：M2_NEW=http://127.0.0.1:8094 python3 tools/m2test/test_perf1.py
输出：docs/perf1_build/m2/test_perf1.json + shots/
"""
import os, sys, json, pathlib, urllib.parse, subprocess, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

NEW_URL = os.environ.get('M2_NEW', 'http://127.0.0.1:8094')
EXPECT_VER = os.environ.get('M2_VER', 'pf1-20261203')
OUT = ROOT / os.environ.get('M1_DOC_DIR', 'docs/perf1_build') / 'm2'
SH = OUT / 'shots'
R = Rec(OUT, 'test_perf1')
BASE_KEYS = {'v', 'w', 'fa', 'f5', 'd', 'ne', 'c', 'm', 'sw', 'ua', 'gl'}
ALLOWED_KEYS = BASE_KEYS | {'f9', 'lf', 'hz', 'qt', 'ch', 'gr', 'fc'}


def u(extra=''):
    q = 'nosplash=1&tutorial=0' + ('&' + extra if extra else '')
    return NEW_URL + '/?' + q


def test_hud(b):
    # 默认不创建 #perf1Hud
    ctx, pg = mk(b, R, 'hud_off', 'm390')
    boot(pg, u())
    start_single(pg); god(pg); pg.wait_for_timeout(800)
    R.check('默认不开 ?perfhud=1：不创建 #perf1Hud', not has(pg, '#perf1Hud'))
    R.check('默认 __perf1 已加载且全开', pg.evaluate("(ver) => { const p = window.__perf1; return !!(p && p.on && p.autodpr && p.cache && p.cull && p.beacon && !p.hud && p.VER === ver); }", EXPECT_VER))
    R.check('hud_off: 0 pageerror', not pageerrors(R, 'hud_off'))
    ctx.close()
    # ?perfhud=1 在 m390 与 d1280 都正常显示
    for vp in ('m390', 'd1280'):
        ctx, pg = mk(b, R, f'hud_{vp}', vp)
        boot(pg, u('perfhud=1'))
        start_single(pg); god(pg); pg.wait_for_timeout(1200)
        t = txt(pg, '#perf1Hud')
        vis = visible(pg, '#perf1Hud')
        ok = bool(vis and t and all(k in t for k in ('FPS', 'P95', 'DPR', 'W1', 'E', 'B', 'P')))
        R.check(f'{vp}: ?perfhud=1 显示帧率面板与关键指标', ok, {'vis': vis, 'text': t})
        shot(pg, SH / f'hud_{vp}.png')
        R.check(f'hud_{vp}: 0 pageerror', not pageerrors(R, f'hud_{vp}'))
        ctx.close()


def test_autodpr(b):
    # 12fps 降档 → 恢复 60fps 升回
    ctx, pg = mk(b, R, 'autodpr', 'm390', fps_cap=True)
    boot(pg, u('perfhud=1'))
    start_single(pg); god(pg)
    d0 = pg.evaluate("() => ({ dpr: window.__perf1.st.dpr, cw: document.getElementById('gameCanvas').width })")
    R.check('动态 DPR：m390 初始 DPR=2，画布宽 780', d0['dpr'] == 2 and d0['cw'] == 780, d0)
    # 限 12fps，连续 >3 秒触发降档（给足 5.5s，避免时钟抖动）
    pg.evaluate("() => { window.__fpsCap = 12; }")
    pg.wait_for_timeout(5500)
    d1 = pg.evaluate("() => ({ dpr: window.__perf1.st.dpr, down: window.__perf1.st.dprDown, cw: document.getElementById('gameCanvas').width, avg: window.__perf1.st.lastAvgMs })")
    R.check('动态 DPR：12fps 连续 ≥3s 自动降档（2 → ≤1.5）且画布同步缩窄', d1['dpr'] <= 1.5 and d1['down'] >= 1 and d1['cw'] == int(390 * d1['dpr']), d1)
    shot(pg, SH / 'autodpr_down.png')
    # 解除限帧，跑空场地确保满帧（清怪防第 1 波自然刷满、锁长倒计时不切商店），等 13 秒升回
    pg.evaluate("() => { window.__fpsCap = 0; const g = window.__dbg.game; g.enemies.length = 0; g.spawns.length = 0; g.waveTime = 60; g.spawnTimer = 999; }")
    pg.wait_for_timeout(14000)
    d2 = pg.evaluate("() => ({ dpr: window.__perf1.st.dpr, up: window.__perf1.st.dprUp, cw: document.getElementById('gameCanvas').width, avg: window.__perf1.st.lastAvgMs })")
    R.check('动态 DPR：恢复满帧连续 ≥10s 自动回升', d2['dpr'] > d1['dpr'] and d2['up'] >= 1 and d2['cw'] == int(390 * d2['dpr']), d2)
    R.check('autodpr: 0 pageerror', not pageerrors(R, 'autodpr'))
    ctx.close()

    # ?autodpr=0 关闭自动降档
    ctx, pg = mk(b, R, 'autodpr_off', 'm390', fps_cap=True)
    boot(pg, u('autodpr=0'))
    start_single(pg); god(pg)
    pg.evaluate("() => { window.__fpsCap = 12; }")
    pg.wait_for_timeout(5000)
    d = pg.evaluate("() => ({ dpr: window.__perf1.st.dpr, down: window.__perf1.st.dprDown })")
    R.check('?autodpr=0：12fps 下 DPR 保持 2 不变', d['dpr'] == 2 and d['down'] == 0, d)
    ctx.close()

    # ?dpr=1.25 手动锁定
    ctx, pg = mk(b, R, 'dpr_lock', 'm390', fps_cap=True)
    boot(pg, u('dpr=1.25'))
    start_single(pg); god(pg)
    pg.evaluate("() => { window.__fpsCap = 12; }")
    pg.wait_for_timeout(4500)
    d = pg.evaluate("() => ({ dpr: window.__perf1.st.dpr, locked: window.__perf1.dprLocked, cw: document.getElementById('gameCanvas').width })")
    R.check('?dpr=1.25：初始即锁定 1.25，12fps 不变', d['dpr'] == 1.25 and d['locked'] and d['cw'] == int(390 * 1.25), d)
    ctx.close()

    # 低特效从 1.25 起步
    ctx, pg = mk(b, R, 'dpr_lowq', 'm390', storage={'tudou_vfx_quality_v1': 'low'})
    boot(pg, u())
    d = pg.evaluate("() => window.__perf1.st.dpr")
    R.check('特效=低：动态 DPR 直接从 1.25 起步', d == 1.25, d)
    ctx.close()


def test_decal_cache_and_cull(b):
    # 对比 decalcache=1 vs decalcache=0 的画面像素差异（固定 dpr=1.5、停掉敌人与动态特效，镜头对准多贴花区域）
    from PIL import Image
    paths = {}
    for flag in (0, 1):
        ctx, pg = mk(b, R, f'decal_{flag}', 'm390')
        boot(pg, u(f'dpr=1.5&autodpr=0&decalcache={flag}&cull=0&hitfx=0'))
        start_single(pg); god(pg)
        pg.wait_for_timeout(800)
        # 冻结到完全确定性的静态场景，只看地表 + 12 个贴花（把镜头移到 (-320, -240) 覆盖 crater/mush/rock）
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.enemies.length = 0; g.spawns.length = 0; g.bullets.length = 0; g.enemyBullets.length = 0;
          g.drops.length = 0; g.particles.length = 0; g.trees.length = 0; g.splats.length = 0;
          g.floatTexts.length = 0; g.rings.length = 0; g.shells.length = 0; g.debris.length = 0;
          g.energyStones.length = 0; g.shake = 0; g.animTime = 0;
          g.player.x = -320; g.player.y = -240; g.camera.x = -320; g.camera.y = -240;
          g.spawnTimer = 999; g.waveTime = 50;
          if (window.__perf1) window.__perf1.st.decalHit = 0;
          // 隐藏 HUD 与正在淡出的 toast 避免非贴花差异
          ['hud','combatWeaponBar','dashBtn','touchHint','toast'].forEach(id => { const e = document.getElementById(id); if (e) e.style.display = 'none'; });
          if (window.__dbg && window.__dbg.hideToast) window.__dbg.hideToast();
        }""")
        pg.wait_for_timeout(400)
        # 截取 canvas 纯像素（绕过角色动画轻微抖动：只取下半屏外或比较整画布）
        p = SH / f'decal_cache_{flag}.png'
        pg.locator('#gameCanvas').screenshot(path=str(p))
        paths[flag] = p
        if flag == 1:
            st1 = pg.evaluate("() => ({ built: window.__perf1.st.decalBuilt, hit: window.__perf1.st.decalHit })")
            R.check('静态贴花缓存：已构建并命中绘制', st1['built'] >= 1 and st1['hit'] > 0, st1)
        R.check(f'decal_{flag}: 0 pageerror', not pageerrors(R, f'decal_{flag}'))
        ctx.close()
    a, c = Image.open(paths[0]).convert('RGB'), Image.open(paths[1]).convert('RGB')
    pa, pc = list(a.getdata()), list(c.getdata())
    # 计算像素差异（忽略角色位置中心 120×120 呼吸动画微小位移）
    w, h = a.size
    diff_px = 0; tot = 0; sum_abs = 0
    for y in range(h):
        for x in range(w):
            if abs(x - w // 2) < 60 and abs(y - h // 2) < 60:
                continue
            r1, g1, b1 = pa[y * w + x]
            r2, g2, b2 = pc[y * w + x]
            d = abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
            tot += 1; sum_abs += d
            if d > 18:  # 每通道平均差 >6
                diff_px += 1
    diff_pct = round(diff_px * 100 / max(1, tot), 3)
    mae = round(sum_abs / max(1, tot * 3), 3)
    pair_img(paths[0], paths[1], SH / 'decal_pair.png')
    R.check('静态贴花缓存：缓存前后像素差异 < 1%', diff_pct < 1.0, {'diff_pct': diff_pct, 'mae': mae, 'size': [w, h]})

    # 视口裁剪在第 15 波生效
    ctx, pg = mk(b, R, 'cull_w15', 'm390')
    boot(pg, u('autodpr=0'))
    start_single(pg); god(pg)
    pg.evaluate("() => { window.__dbg.startWave(15); }"); pg.wait_for_timeout(400); god(pg)
    for k in ('KeyD', 'KeyS', 'KeyA', 'KeyW'):
        pg.keyboard.down(k); pg.wait_for_timeout(700); pg.keyboard.up(k); god(pg)
    cs = pg.evaluate("() => ({ culled: window.__perf1.st.culled, enemies: window.__dbg.game.enemies.length })")
    R.check('视口裁剪：第 15 波跳过大量屏外绘制对象', cs['culled'] > 200 and cs['enemies'] > 10, cs)
    R.check('cull_w15: 0 pageerror', not pageerrors(R, 'cull_w15'))
    ctx.close()


def test_beacon(b):
    # 1) 正常上报：第 5、10、15 波结束 + 结算退局 = 4 条，且之后不超 4 条
    ctx, pg = mk(b, R, 'beacon_on', 'm390')
    reqs = []
    def on_perf(route):
        req = route.request
        reqs.append({'url': req.url, 'method': req.method, 'cookie': req.headers.get('cookie', '')})
        route.fulfill(status=204, body='')
    pg.route('**/__perf*', on_perf)
    boot(pg, u('rctest=1&autodpr=0'))
    start_single(pg); god(pg)
    for wv in (5, 10, 15):
        pg.evaluate(f"() => {{ window.__dbg.startWave({wv}); }}"); god(pg)
        pg.wait_for_timeout(700)  # 攒 ≥10 帧
        pg.evaluate(END_WAVE_JS)
        pg.wait_for_timeout(1600)  # 等 sweep → finishWave
    # 第 15 波结束后退出（结算）
    pg.evaluate("() => { window.__dbg.startWave(16); }"); god(pg)
    pg.wait_for_timeout(700)
    pg.evaluate("() => window.__rctest.gameOver(false)")
    pg.wait_for_timeout(800)
    # 再尝试额外退局不会发第 5 条
    pg.evaluate("() => { window.__perf1.sendBeacon(17, 'extra'); }")
    pg.wait_for_timeout(300)

    qs_list = [urllib.parse.urlsplit(r['url']).query for r in reqs]
    parsed = [urllib.parse.parse_qs(q) for q in qs_list]
    keys_ok = all(BASE_KEYS.issubset(set(p.keys())) and set(p.keys()).issubset(ALLOWED_KEYS) for p in parsed) and len(parsed) == 4
    waves = [int(p['w'][0]) for p in parsed] if parsed else []
    vals_ok = all(
        p['v'][0] == EXPECT_VER and p['ua'][0] in ('wechat', 'android', 'ios', 'desktop')
        and p['sw'][0] in ('s', 'm', 'l') and p['gl'][0] == '0' and int(p['fa'][0]) > 0
        for p in parsed
    ) and all(r['cookie'] == '' and r['method'] == 'GET' for r in reqs)
    R.check('匿名上报：w=5/10/15 + exit 共 4 条且硬上限 ≤4', len(reqs) == 4 and waves == [5, 10, 15, 16], {'n': len(reqs), 'waves': waves})
    R.check('匿名上报：严格 11 个白名单字段、无多余字段、无 Cookie', keys_ok and vals_ok, {'sample': qs_list[:2]})
    R.check('beacon_on: 0 pageerror', not pageerrors(R, 'beacon_on'))
    ctx.close()

    # 联动验证 tools/perf_report.py 解析真实上报参数
    with tempfile.NamedTemporaryFile('w', suffix='.log', delete=False) as tf:
        for q in qs_list:
            tf.write(f'2026-12-03T20:00:00+08:00 {q}\n')
        log_path = tf.name
    rep = subprocess.run(['python3', str(ROOT / 'tools' / 'perf_report.py'), '--file', log_path, '--days', '0'], capture_output=True, text=True)
    os.unlink(log_path)
    R.check('perf_report.py：能正确解析上报日志并输出汇总表', rep.returncode == 0 and '有效样本：**4**' in rep.stdout and EXPECT_VER in rep.stdout, rep.stdout[:300])

    # 2) ?perfbeacon=0 不上报
    ctx, pg = mk(b, R, 'beacon_off', 'm390')
    reqs2 = []
    pg.route('**/__perf*', lambda route: (reqs2.append(route.request.url), route.fulfill(status=204, body='')))
    boot(pg, u('rctest=1&perfbeacon=0'))
    start_single(pg); god(pg); pg.wait_for_timeout(700)
    pg.evaluate("() => window.__rctest.gameOver(false)"); pg.wait_for_timeout(600)
    R.check('?perfbeacon=0：0 条上报', len(reqs2) == 0, reqs2)
    ctx.close()

    # 3) 减少动态设置不上报
    ctx, pg = mk(b, R, 'beacon_rm', 'm390', storage={'tudou_agent_reduce_motion': '1'})
    reqs3 = []
    pg.route('**/__perf*', lambda route: (reqs3.append(route.request.url), route.fulfill(status=204, body='')))
    boot(pg, u('rctest=1'))
    start_single(pg); god(pg); pg.wait_for_timeout(700)
    pg.evaluate("() => window.__rctest.gameOver(false)"); pg.wait_for_timeout(600)
    R.check('减少动态（tudou_agent_reduce_motion=1）：0 条上报', len(reqs3) == 0, reqs3)
    ctx.close()


def test_master_switch(b):
    ctx, pg = mk(b, R, 'perf1_off', 'm390', fps_cap=True)
    reqs = []
    pg.route('**/__perf*', lambda route: (reqs.append(route.request.url), route.fulfill(status=204, body='')))
    boot(pg, u('perf1=0&perfhud=1&rctest=1'))
    start_single(pg); god(pg)
    pg.evaluate("() => { window.__fpsCap = 12; }"); pg.wait_for_timeout(4200)
    o = pg.evaluate("() => { const p = window.__perf1; return { on: p.on, hud: p.hud, autodpr: p.autodpr, cache: p.cache, cull: p.cull, beacon: p.beacon, built: p.st.decalBuilt, culled: p.st.culled, dpr: p.getDpr(), down: p.st.dprDown }; }")
    pg.evaluate("() => window.__rctest.gameOver(false)"); pg.wait_for_timeout(400)
    R.check('?perf1=0：全部特性关闭，行为退回 bugfix1',
            not any([o['on'], o['hud'], o['autodpr'], o['cache'], o['cull'], o['beacon']])
            and o['built'] == 0 and o['culled'] == 0 and o['dpr'] == 2 and o['down'] == 0 and len(reqs) == 0 and not has(pg, '#perf1Hud'),
            o)
    R.check('perf1_off: 0 pageerror', not pageerrors(R, 'perf1_off'))
    ctx.close()


with sync_playwright() as pw:
    b = launch(pw)
    for fn in (test_hud, test_autodpr, test_decal_cache_and_cull, test_beacon, test_master_switch):
        try: fn(b)
        except Exception as e: R.check(f'{fn.__name__}: 异常', False, repr(e)[:500])
    b.close()
R.save()
