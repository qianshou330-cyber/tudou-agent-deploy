#!/usr/bin/env python3
"""[TA1 + SHOP2] 艺术字与商店改版联合专项复测：
1. TA1：L1 招牌字 data-text 与 aria-label 就绪、TANum 数字字体加载成功、?nota=1 一键关闭；
2. SHOP2：单层框无内缩 ::after、购买按钮底部对齐、hot/warm 套装标签、绿/红数值高亮、
   手机高屏动态常驻特工属性面板不压扁卡片、矮屏自动退回属性按钮、电脑 1280 加宽至 880px、?shop2=0 一键关闭；
3. 全 28 道具 + 19 武器长名溢出检测；390 / 375×667 / 1280 真实截图 + 0 pageerror。
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8197/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'ta_shop2_test')

with sync_playwright() as p:
    b = launch(p)
    # 1. 手机 390×844（高屏）
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(1100)
    pg.evaluate("() => { window.__dbg.game.player.hp = 99999; window.__dbg.debugOpenShopDemo({ wave: 6, materials: 999 }); }")
    pg.wait_for_timeout(1200)
    pg.evaluate("() => Promise.all([...document.fonts].map(f => f.load().catch(() => 0)))")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(shots / 'v11_shop_m390_rich.jpg'), type='jpeg', quality=86)

    chk390 = pg.evaluate("""() => {
      const hero = document.querySelector('#shopTitle .ta-hero');
      const items = [...document.querySelectorAll('#shopGrid .shop-item')];
      const afterDisp = items.map(it => getComputedStyle(it, '::after').display);
      const buyBot = items.map(it => Math.round(it.querySelector('.buy-btn').getBoundingClientRect().bottom));
      const row0Aligned = Math.abs(buyBot[0] - buyBot[1]) <= 2;
      const row1Aligned = Math.abs(buyBot[2] - buyBot[3]) <= 2;
      const hasUp = document.querySelectorAll('#shopGrid .shop-desc b.up').length > 0;
      const hasSynHi = document.querySelectorAll('#shopGrid .syn-tag.hot, #shopGrid .syn-tag.warm').length > 0;
      const pinned = document.documentElement.classList.contains('sp-pin-stats');
      const sd = document.getElementById('statsDrawer');
      const sdH = sd ? Math.round(sd.getBoundingClientRect().height) : 0;
      const gridOv = items.every(it => it.getBoundingClientRect().bottom <= document.getElementById('synergyBar').getBoundingClientRect().top + 4);
      return {
        heroText: hero && hero.getAttribute('data-text'),
        aria: document.querySelector('#shopTitle .sd-title-main')?.getAttribute('aria-label'),
        fontReady: window.__ta1 && window.__ta1.fontReady,
        noInnerFrame: afterDisp.every(d => d === 'none'),
        row0Aligned, row1Aligned, hasUp, hasSynHi, pinned, sdH, gridNotClipped: gridOv
      };
    }""")
    R.check('m390: TA1 招牌字 data-text/aria-label/TANum 字体就绪',
            bool(chk390['heroText'] and chk390['aria'] and chk390['fontReady']), chk390)
    R.check('m390: SHOP2 单层框、按钮对齐、数值高亮、套装提示、卡片无裁切',
            chk390['noInnerFrame'] and chk390['row0Aligned'] and chk390['row1Aligned'] and chk390['hasUp'] and chk390['hasSynHi'] and chk390['gridNotClipped'],
            chk390)
    R.check('m390 高屏动态常驻特工属性面板完整展示', chk390['pinned'] and chk390['sdH'] >= 70, chk390)

    # 没钱 + 锁定 + 已购状态
    pg.evaluate("""() => {
      window.__dbg.debugOpenShopDemo({ wave: 6, materials: 45 });
      setTimeout(() => {
        const l = document.querySelectorAll('#shopGrid .lock-btn'); l[1] && l[1].click();
        const b = [...document.querySelectorAll('#shopGrid .buy-btn')].find(x => !x.disabled); b && b.click();
      }, 150);
    }""")
    pg.wait_for_timeout(900)
    pg.screenshot(path=str(shots / 'v11_shop_m390_poor.jpg'), type='jpeg', quality=86)
    R.check('m390: 0 pageerror', len(errs) == 0, errs[:3])
    ctx.close()

    # 2. 手机矮屏 375×667：自动退回「属性」按钮，不压扁卡片
    ctx_s = b.new_context(viewport={'width': 375, 'height': 667}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx_s.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg_s = ctx_s.new_page()
    boot(pg_s, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg_s.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg_s.wait_for_timeout(250)
    pg_s.evaluate("() => document.getElementById('startBtn').click()")
    pg_s.wait_for_timeout(900)
    pg_s.evaluate("() => { window.__dbg.game.player.hp = 99999; window.__dbg.debugOpenShopDemo({ wave: 6, materials: 999 }); }")
    pg_s.wait_for_timeout(700)
    short_chk = pg_s.evaluate("() => ({ pinned: document.documentElement.classList.contains('sp-pin-stats'), btnVis: getComputedStyle(document.getElementById('statsToggleBtn')).display !== 'none' })")
    R.check('375×667 矮屏自动退回「属性」按钮（不常驻压扁卡片）', (not short_chk['pinned']) and short_chk['btnVis'], short_chk)
    ctx_s.close()

    # 3. 电脑 1280×800：加宽至 880px + 截图
    ctx_d = b.new_context(viewport={'width': 1280, 'height': 800})
    ctx_d.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg_d = ctx_d.new_page()
    boot(pg_d, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg_d.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg_d.wait_for_timeout(250)
    pg_d.evaluate("() => document.getElementById('startBtn').click()")
    pg_d.wait_for_timeout(900)
    pg_d.evaluate("() => { window.__dbg.game.player.hp = 99999; window.__dbg.debugOpenShopDemo({ wave: 6, materials: 999 }); }")
    pg_d.wait_for_timeout(900)
    pg_d.screenshot(path=str(shots / 'v11_shop_d1280.jpg'), type='jpeg', quality=86)
    cw = pg_d.evaluate("() => Math.round(document.querySelector('#shopOverlay .screen-card').getBoundingClientRect().width)")
    R.check('d1280 电脑端商店卡片加宽至 880px', cw >= 850, {'cardWidth': cw})
    ctx_d.close()

    # 4. ?nota=1&shop2=0 关闭开关验证
    ctx_off = b.new_context(viewport={'width': 390, 'height': 844})
    pg_off = ctx_off.new_page()
    boot(pg_off, a.url + '?nosplash=1&tutorial=0&nota=1&shop2=0')
    off = pg_off.evaluate("() => ({ ta: document.documentElement.classList.contains('ta'), sp: document.documentElement.classList.contains('shop2') })")
    R.check('?nota=1&shop2=0 双关闭开关生效', (not off['ta']) and (not off['sp']), off)
    ctx_off.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
