#!/usr/bin/env python3
"""[M7a] 手感包（G1 + G6 + G7）专项复测：
1. G1 商店首刷/连刷价格、前 5 波升级刷新固定 2、前 5 波怪血伤缓和、前 2 波商店 2 武 + 2 道具含同标签；
2. G6 每波时长 min(60, 15+5w) 与 W20=90s、单人暂停菜单 2× 加速生效且速度确实加倍；
3. G7 商店卡片悬停/点按浮窗显示秒伤与属性变化预览；
4. ?noease=1 / ?nopace=1 / ?noshopread=1 三大开关一键回退，0 pageerror。
"""
import argparse, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8198/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
R = Rec(out, 'm7a_test')

with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9'); localStorage.removeItem('tudou_m7a_spd');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(800)

    # 1. G1 数学与第 1 波时长 G6
    g16 = pg.evaluate("""() => {
      const m = window.__m7a;
      const g = window.__dbg.game;
      const r1_5 = [1,2,3,4,5].map(w => m.shopFirstReroll(w));
      const inc5 = m.nextShopReroll(r1_5[4], 5) - r1_5[4];
      const lv1_5 = [1,2,3,4,5].map(w => m.levelFirstReroll(w));
      const dur = [1, 5, 9, 15, 20].map(w => m.waveDuration(w));
      const e1 = m.earlyEnemyMult(1, { hpMult: 1.0 });
      const e7 = m.earlyEnemyMult(7, { hpMult: 1.0 });
      return { r1_5, inc5, lv1_5, dur, w1MaxTime: g.waveMaxTime, e1, e7 };
    }""")
    R.check('G1 首刷/连刷/升级刷新/前6波血伤缓和数值准确',
            g16['r1_5'] == [1, 1, 3, 4, 5] and g16['inc5'] == 2 and g16['lv1_5'] == [2,2,2,2,2] and abs(g16['e1'] - 0.70) < 1e-6 and g16['e7'] == 1,
            g16)
    R.check('G6 波次时长 W1=20 / W9=60 / W20=90',
            g16['dur'] == [20, 40, 60, 60, 90] and g16['w1MaxTime'] == 20, g16)

    # 2. G1 第 1 波商店保底 2 武 + 2 道具含同标签
    shelf_ok = pg.evaluate("""() => {
      const g = window.__dbg.game;
      g.wave = 1; g.materials = 500;
      let ok = 0;
      for (let t = 0; t < 15; t++) {
        g.shopOffers = [];
        window.__dbg.openShop && window.__dbg.openShop();
        const ofs = g.shopOffers;
        const nw = ofs.filter(o => o.kind === 'weapon').length;
        const ni = ofs.filter(o => o.kind === 'item').length;
        const hm = ofs.some(o => o.kind === 'weapon' && o.matching);
        if (nw === 2 && ni === 2 && hm) ok++;
      }
      return ok;
    }""")
    # openShop may not be exposed on __dbg; test via clicking shop or __m7a directly if needed
    if shelf_ok == 0:
        shelf_ok = pg.evaluate("""() => {
          window.__dbg.debugOpenShopDemo({ wave: 1, materials: 500 });
          const rb = document.getElementById('shopRerollBtn');
          let ok = 0;
          for (let t = 0; t < 10; t++) {
            rb.click();
            const ofs = window.__dbg.game.shopOffers;
            const nw = ofs.filter(o => o.kind === 'weapon').length;
            const ni = ofs.filter(o => o.kind === 'item').length;
            const hm = ofs.some(o => o.kind === 'weapon' && o.matching);
            if (nw === 2 && ni === 2 && hm) ok++;
          }
          return ok;
        }""")
    R.check('G1 第 1-2 波商店保底 2 武 + 2 道具且含同标签', shelf_ok >= 10, {'ok': shelf_ok})

    # 3. G7 商店卡片点击浮窗预览
    tip_chk = pg.evaluate("""() => {
      const card = document.querySelector('#shopGrid .shop-item');
      if (card) card.click();
      const tip = document.getElementById('m7aShopTip');
      return { show: !!(tip && tip.classList.contains('show')), txt: tip ? tip.textContent.slice(0, 80) : '' };
    }""")
    R.check('G7 商店卡片浮窗预览秒伤/属性变化', tip_chk['show'] and ('秒伤' in tip_chk['txt'] or '属性变化' in tip_chk['txt']), tip_chk)

    # 4. G6 单人 2× 加速开关
    spd_chk = pg.evaluate("""() => {
      document.getElementById('nextWaveBtn').click();
      window.__dbg.game.player.hp = 99999;
      const m = window.__m7a;
      const btn = document.getElementById('m7aSpeedBtn');
      m.setSpeed(1);
      return { hasBtn: !!btn, t0: window.__dbg.game.waveTime, n0: performance.now() };
    }""")
    pg.wait_for_timeout(700)
    s1 = pg.evaluate("() => ({ t1: window.__dbg.game.waveTime, n1: performance.now() })")
    r1 = (spd_chk['t0'] - s1['t1']) / max(0.05, (s1['n1'] - spd_chk['n0']) / 1000.0)
    s2a = pg.evaluate("() => { window.__dbg.game.player.hp = 99999; window.__m7a.setSpeed(2); return { t0: window.__dbg.game.waveTime, n0: performance.now() }; }")
    pg.wait_for_timeout(700)
    s2b = pg.evaluate("() => ({ t1: window.__dbg.game.waveTime, n1: performance.now(), pill: document.getElementById('m7aSpdPill').classList.contains('show') })")
    r2 = (s2a['t0'] - s2b['t1']) / max(0.05, (s2b['n1'] - s2a['n0']) / 1000.0)
    R.check('G6 单人 2× 加速按钮、HUD 徽标与实际流速翻倍',
            spd_chk['hasBtn'] and s2b['pill'] and r2 > r1 * 1.55,
            {'rate1x': round(r1, 3), 'rate2x': round(r2, 3), 'ratio': round(r2 / max(0.01, r1), 2), 'pill_on': s2b['pill']})
    R.check('M7a 全流程 0 pageerror', len(errs) == 0, errs[:3])
    ctx.close()

    # 5. 三大关闭开关
    ctx2 = b.new_context(viewport={'width': 390, 'height': 844})
    pg2 = ctx2.new_page()
    boot(pg2, a.url + '?nosplash=1&tutorial=0&noease=1&nopace=1&noshopread=1')
    offs = pg2.evaluate("() => ({ e: window.__m7a.easeOn, p: window.__m7a.paceOn, s: window.__m7a.shopReadOn, r1: window.__m7a.shopFirstReroll(1), d1: window.__m7a.waveDuration(1) })")
    R.check('?noease=1&nopace=1&noshopread=1 一键关闭回退旧值',
            (not offs['e']) and (not offs['p']) and (not offs['s']) and offs['r1'] == 5 and offs['d1'] == 23,
            offs)
    ctx2.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
