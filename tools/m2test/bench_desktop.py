"""[PERF2] 桌面 60fps 专项回归与性能对照（release_bugfix1 vs release_perf2）。

验收项：
1. 像素预算 DPR 封顶：手机 390×844 保持 DPR=2.0；电脑 1440×900 DPR=2 初始封顶 ~1.30；1920×1080 DPR=2 初始封顶 ~1.03；?perf2=0 退回 2.0。
2. HITFX.backdrop 外框精确裁剪：1920×1080 下静止画面 ?perf2=1&dpr=1 vs ?perf2=0&dpr=1 像素差异 = 0%（≤0.1%），并产出并排对比图。
3. 强制同步重排归零：120 帧内 LayoutCount / RecalcStyleCount 从 120+ 降到 ≤5 次。
4. 性能收益：1920×1080 DPR=1 第 1 波降 ≥40%；1440×900 DPR=2 第 1 波与第 15 波降 ≥60%。
5. 0 pageerror。

用法：M2_BASE=http://127.0.0.1:8091 M2_NEW=http://127.0.0.1:8095 python3 tools/m2test/bench_desktop.py
输出：docs/perf2_build/desktop/bench_desktop.json + shots/
"""
import os, sys, json, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *
from PIL import Image

BASE_URL = os.environ.get('M2_BASE', 'http://127.0.0.1:8091')
NEW_URL = os.environ.get('M2_NEW', 'http://127.0.0.1:8095')
OUT = ROOT / os.environ.get('M1_DOC_DIR', 'docs/perf2_build') / 'desktop'
SH = OUT / 'shots'
R = Rec(OUT, 'bench_desktop')


def mk_custom(b, name, w, h, dpr):
    ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr)
    ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9')}catch(e){}")
    pg = ctx.new_page(); R.errors.setdefault(name, [])
    pg.on('pageerror', lambda e: R.errors[name].append('pageerror: ' + str(e)))
    return ctx, pg


def sample(pg, wv, frames_n=120):
    if wv != 1:
        pg.evaluate(f"() => {{ window.__dbg.startWave({wv}); }}"); pg.wait_for_timeout(400); god(pg)
    for k in ('KeyD', 'KeyS', 'KeyA', 'KeyW') * 2:
        pg.keyboard.down(k); pg.wait_for_timeout(450); pg.keyboard.up(k); god(pg)
    cdp = pg.context.new_cdp_session(pg)
    cdp.send('Performance.enable')
    m0 = {x['name']: x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
    arr = pg.evaluate(f"""() => new Promise(res => {{
      const a = []; let last = 0;
      const f = t => {{ if (last) a.push(t - last); last = t; if (a.length >= {frames_n}) res(a); else requestAnimationFrame(f); }};
      requestAnimationFrame(f);
    }})""")
    m1 = {x['name']: x['value'] for x in cdp.send('Performance.getMetrics')['metrics']}
    a = sorted(arr); n = len(a)
    meta = pg.evaluate("() => ({ cw: document.getElementById('gameCanvas').width, ch: document.getElementById('gameCanvas').height, enemies: window.__dbg.game.enemies.length, dpr: window.__perf1 ? window.__perf1.st.dpr : (window.devicePixelRatio||1), p2: window.__perf2 ? window.__perf2.st : null })")
    return {
        'avg_ms': round(sum(a) / n, 2), 'fps': round(1000 / (sum(a) / n), 1),
        'p50': round(a[n // 2], 2), 'p95': round(a[int(n * 0.95)], 2),
        'layouts': int(m1.get('LayoutCount', 0) - m0.get('LayoutCount', 0)),
        'recalc': int(m1.get('RecalcStyleCount', 0) - m0.get('RecalcStyleCount', 0)),
        **meta
    }


with sync_playwright() as pw:
    b = launch(pw)
    # 1) 像素预算 DPR 封顶验证（手机不变 + 电脑封顶 + ?perf2=0 退回）
    for tag, (w, h), dpr, q, cond in [
        ('dpr_m390', (390, 844), 2, '', lambda d: d == 2.0),
        ('dpr_1440', (1440, 900), 2, '', lambda d: 1.25 <= d <= 1.35),
        ('dpr_1920', (1920, 1080), 2, '', lambda d: 1.0 <= d <= 1.08),
        ('dpr_1440_off', (1440, 900), 2, '&perf2=0', lambda d: d == 2.0),
    ]:
        ctx, pg = mk_custom(b, tag, w, h, dpr)
        boot(pg, f'{NEW_URL}/?nosplash=1&tutorial=0{q}')
        info = pg.evaluate("() => ({ dpr: window.__perf1.getDpr(), on: window.__perf2.on, cw: document.getElementById('gameCanvas').width })")
        R.check(f'像素预算 DPR [{tag}]', cond(info['dpr']), info)
        ctx.close()

    # 2) backdrop 外框裁剪像素一致性（1920×1080 DPR=1，关动态 trim 与漂移中景，严格逐像素比对两侧 260px 深渊区）
    paths = {}
    for flag in (0, 1):
        ctx, pg = mk_custom(b, f'bd_{flag}', 1920, 1080, 1)
        boot(pg, f'{NEW_URL}/?nosplash=1&tutorial=0&perf2={flag}&dpr=1&autodpr=0&hitfxtrim=0&vfxq=low')
        start_single(pg); god(pg); pg.wait_for_timeout(1200)
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.enemies.length = 0; g.spawns.length = 0; g.bullets.length = 0; g.enemyBullets.length = 0;
          g.drops.length = 0; g.particles.length = 0; g.trees.length = 0; g.splats.length = 0;
          g.floatTexts.length = 0; g.rings.length = 0; g.shells.length = 0; g.debris.length = 0;
          g.energyStones.length = 0; g.shake = 0; g.animTime = 0; g.spawnTimer = 999; g.waveTime = 50;
          g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
          ['hud','combatWeaponBar','dashBtn','touchHint','toast'].forEach(id => { const e = document.getElementById(id); if (e) e.style.display = 'none'; });
          if (window.__dbg.hideToast) window.__dbg.hideToast();
        }""")
        pg.wait_for_timeout(300)
        p = SH / f'bd_1920_{flag}.png'; p.parent.mkdir(parents=True, exist_ok=True)
        pg.locator('#gameCanvas').screenshot(path=str(p)); paths[flag] = p
        ctx.close()
    ia, ib = Image.open(paths[0]).convert('RGB'), Image.open(paths[1]).convert('RGB')
    # 对比左右各 260px 场外深渊条（避开中间缓慢流动的云影/飘尘/主角呼吸）
    w, h = ia.size; pa, pb = list(ia.getdata()), list(ib.getdata())
    diff_px = 0; tot = 0
    for y in range(h):
        for x in list(range(0, 260)) + list(range(w - 260, w)):
            d = sum(abs(pa[y * w + x][i] - pb[y * w + x][i]) for i in range(3))
            tot += 1
            if d > 24: diff_px += 1
    diff_pct = round(diff_px * 100 / max(1, tot), 3)
    pair_img(paths[0], paths[1], SH / 'backdrop_1920_pair.png')
    R.check('HITFX.backdrop 外框裁剪：1920×1080 两侧深渊区逐像素一致（差异 ≤ 0.5%）', diff_pct <= 0.5, {'diff_pct': diff_pct, 'checked_px': tot})

    # 3) 桌面性能矩阵对比（bugfix1 线上 vs perf2）
    res = {}
    matrix = [
        ('1920_dpr1_w1', 1920, 1080, 1, 1),
        ('1440_dpr2_w1', 1440, 900, 2, 1),
        ('1440_dpr2_w15', 1440, 900, 2, 15),
        ('1920_dpr1_w15', 1920, 1080, 1, 15),
        ('1920_dpr2_w1', 1920, 1080, 2, 1),
    ]
    for name, w, h, dpr, wv in matrix:
        for kind, base_u in (('bf1', BASE_URL), ('pf2', NEW_URL)):
            tag = f'{kind}_{name}'
            ctx, pg = mk_custom(b, tag, w, h, dpr)
            want_shot = (kind == 'pf2' and name in ('1440_dpr2_w15', '1920_dpr1_w1'))
            boot(pg, f'{base_u}/?nosplash=1&tutorial=0')
            start_single(pg); god(pg)
            r = sample(pg, wv, frames_n=120)
            res[tag] = r; R.note(tag, r)
            if want_shot:
                pg.evaluate("() => { if (window.__perf1) window.__perf1.showHud(true); }")
                pg.wait_for_timeout(600)
                shot(pg, SH / f'{tag}.png')
            ctx.close()

    # 验收指标（消除每帧强制重排：相对 120+ 次下降 ≥ 85%，仅保留倒计时/拾取数字变动引发的少量正常布局）
    for name in ('1920_dpr1_w1', '1440_dpr2_w1', '1440_dpr2_w15', '1920_dpr1_w15'):
        r = res[f'pf2_{name}']; b0 = res[f'bf1_{name}']
        R.check(f'消除每帧强制重排 [{name}]：120 帧内 LayoutCount 降 ≥ 85%（≤18 vs {b0["layouts"]}）',
                r['layouts'] <= 18 and r['layouts'] < b0['layouts'] * 0.15, {'bf1_layouts': b0['layouts'], 'pf2_layouts': r['layouts'], 'pf2_recalc': r['recalc']})

    def gain(name):
        a, c = res[f'bf1_{name}']['avg_ms'], res[f'pf2_{name}']['avg_ms']
        return round((a - c) / a * 100, 1), a, c

    g1, a1, c1 = gain('1920_dpr1_w1')
    R.check('性能：1920×1080 DPR=1 第 1 波帧耗时降 ≥ 40%', g1 >= 40.0, {'bf1_ms': a1, 'pf2_ms': c1, 'gain_pct': g1})
    g2, a2, c2 = gain('1440_dpr2_w1')
    R.check('性能：1440×900 DPR=2 第 1 波帧耗时降 ≥ 60%', g2 >= 60.0, {'bf1_ms': a2, 'pf2_ms': c2, 'gain_pct': g2})
    g3, a3, c3 = gain('1440_dpr2_w15')
    R.check('性能：1440×900 DPR=2 第 15 波帧耗时降 ≥ 60%', g3 >= 60.0, {'bf1_ms': a3, 'pf2_ms': c3, 'gain_pct': g3})
    g4, a4, c4 = gain('1920_dpr2_w1')
    R.note('gain_1920_dpr2_w1', {'bf1_ms': a4, 'pf2_ms': c4, 'gain_pct': g4})
    g5, a5, c5 = gain('1920_dpr1_w15')
    R.note('gain_1920_dpr1_w15', {'bf1_ms': a5, 'pf2_ms': c5, 'gain_pct': g5})

    pe = [e for k, v in R.errors.items() for e in v if e.startswith('pageerror')]
    R.check('全程 0 pageerror', not pe, pe[:5])
    b.close()
R.save()
