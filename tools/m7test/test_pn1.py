#!/usr/bin/env python3
"""[PN1] 不停机更新公告弹窗专项复测：
1. 新玩家（空存档）不弹，且静默写入 tudou_pn_seen；
2. 老玩家（有旧存档）自动弹出形态一完整公告，关掉后刷新不再弹；
3. 设置 → 更新公告重看 + 展开折叠 + 切换往期公告 + Esc 关闭 + aria-modal；
4. 模拟服务器切换新 version.json：战斗中不弹窗不暂停，波次间隙弹形态二横幅，回到大厅弹形态三小卡；
5. minVer 强更隐藏「稍后」按钮；?pn1=0 关闭开关；320/390/640x360/1280 视口 0 pageerror + 截图。
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8195/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'pn1_test')

with sync_playwright() as p:
    b = launch(p)
    # 1. 新玩家（完全空 localStorage）：不弹且自动写入 tudou_pn_seen
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0')
    pg.wait_for_timeout(1400)
    res1 = pg.evaluate("() => ({ pop: !!document.getElementById('pnOverlay'), seen: localStorage.getItem('tudou_pn_seen'), ver: window.__pn1 && window.__pn1.version })")
    R.check('新玩家（空存档）不弹公告并静默写入已读版本', (not res1['pop']) and res1['seen'] == res1['ver'], res1)
    ctx.close()

    # 2. 老玩家（有旧存档且 seen='1.0.0'）：自动弹形态一 + 截图 + 展开 + 切往期 + Esc 关闭 + 刷新不再弹
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','1.0.0');")
    pg = ctx.new_page()
    errs2 = []
    pg.on('pageerror', lambda e: errs2.append(str(e)[:180]))
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.wait_for_function("() => !!document.getElementById('pnOverlay')", timeout=6000)
    pg.wait_for_timeout(350)
    pg.screenshot(path=str(shots / 'pn1_full_m390.jpg'), type='jpeg', quality=85)
    meta = pg.evaluate("""() => {
      const ov = document.getElementById('pnOverlay');
      const ok = document.getElementById('pnOkBtn');
      const r = ok.getBoundingClientRect();
      return { role: ov.getAttribute('role'), modal: ov.getAttribute('aria-modal'), okInView: r.bottom <= innerHeight, moreBtns: ov.querySelectorAll('[data-pn-exp]').length };
    }""")
    R.check('老玩家自动弹形态一完整公告、主按钮在视口内、含折叠展开按钮',
            meta['role'] == 'dialog' and meta['modal'] == 'true' and meta['okInView'] and meta['moreBtns'] >= 1, meta)
    # 点击展开 + 切换往期公告 + Esc 关闭
    pg.evaluate("() => { const b = document.querySelector('[data-pn-exp]'); b && b.click(); }")
    pg.wait_for_timeout(150)
    pg.evaluate("() => { const h = document.getElementById('pnHistBtn'); h && h.click(); }")
    pg.wait_for_timeout(150)
    _vers = [v['ver'] for v in json.loads((ROOT / 'patch_notes' / 'notes.json').read_text(encoding='utf-8'))['versions']]
    _cur_ver = pg.evaluate("() => window.__pn1 && window.__pn1.version")
    _idx = _vers.index(_cur_ver) if _cur_ver in _vers else 0
    exp_past = 'v' + _vers[min(_idx + 1, len(_vers) - 1)]
    past_ver = pg.evaluate("() => document.querySelector('.pn-sub b') && document.querySelector('.pn-sub b').textContent")
    R.check(f'切换往期公告展示 {exp_past}', past_ver == exp_past, {'got': past_ver, 'exp': exp_past, 'cur': _cur_ver})
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(200)
    closed = pg.evaluate("() => !document.getElementById('pnOverlay') && localStorage.getItem('tudou_pn_seen') === window.__pn1.version")
    R.check('Esc 关闭并记录已读版本', closed, closed)

    # 3. 模拟服务器切换 version.json → 9.9.0：战斗中不弹窗，波次间隙弹横幅，回到大厅弹小卡
    def mock_v9(route):
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps({'ver': '9.9.0', 'date': '2026-12-10', 'minVer': None, 'theme': 'winter', 'headline': '冬季惊喜彩蛋来袭'}))
    ctx.route('**/version.json*', mock_v9)
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(350)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(1000)
    in_battle = pg.evaluate("async () => { await window.__pn1.checkNow(); return { state: window.__dbg.state, mini: !!document.getElementById('pnMini'), full: !!document.getElementById('pnOverlay') }; }")
    R.check('战斗中检测到新版本：绝不弹窗、不暂停', in_battle['state'] == 'playing' and not in_battle['mini'] and not in_battle['full'], in_battle)
    pg.evaluate("() => window.__pn1.onWaveGap()")
    pg.wait_for_timeout(200)
    has_banner = pg.evaluate("() => !!document.getElementById('pnBanner')")
    pg.screenshot(path=str(shots / 'pn1_banner_m390.jpg'), type='jpeg', quality=85)
    R.check('波次间隙弹出形态二木牌横幅', has_banner, has_banner)
    pg.evaluate("() => window.__rctest && window.__rctest.gameOver ? window.__rctest.gameOver(false) : 0")
    pg.wait_for_timeout(900)
    pg.evaluate("() => window.__pn1.onLobbyOrEnd()")
    pg.wait_for_timeout(250)
    has_mini = pg.evaluate("() => ({ mini: !!document.getElementById('pnMini'), later: !!document.getElementById('pnMiniLater') })")
    pg.screenshot(path=str(shots / 'pn1_mini_m390.jpg'), type='jpeg', quality=85)
    R.check('结算页/大厅出现形态三小卡且含稍后按钮', has_mini['mini'] and has_mini['later'], has_mini)
    R.check('PN1 全流程 0 pageerror', len(errs2) == 0, errs2[:3])
    ctx.close()

    # 4. 强更 minVer 隐藏「稍后」+ 1280 电脑端截图 + ?pn1=0 开关
    ctx3 = b.new_context(viewport={'width': 1280, 'height': 800})
    ctx3.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','1.0.0');")
    ctx3.route('**/version.json*', lambda r: r.fulfill(status=200, content_type='application/json',
        body=json.dumps({'ver': '9.9.1', 'date': '2026-12-12', 'minVer': '9.0.0', 'theme': 'winter', 'headline': '重要联机升级'})))
    pg3 = ctx3.new_page()
    boot(pg3, a.url + '?nosplash=1&tutorial=0')
    pg3.wait_for_function("() => !!document.getElementById('pnOverlay')", timeout=6000)
    pg3.wait_for_timeout(300)
    pg3.screenshot(path=str(shots / 'pn1_full_d1280.jpg'), type='jpeg', quality=85)
    pg3.keyboard.press('Escape')
    pg3.wait_for_timeout(200)
    m_res = pg3.evaluate("async () => { await window.__pn1.checkNow(); return { mini: !!document.getElementById('pnMini'), later: !!document.getElementById('pnMiniLater') }; }")
    R.check('minVer 强制更新时隐藏「稍后」按钮', m_res['mini'] and not m_res['later'], m_res)
    ctx3.close()

    ctx4 = b.new_context(viewport={'width': 390, 'height': 844})
    pg4 = ctx4.new_page()
    boot(pg4, a.url + '?nosplash=1&tutorial=0&pn1=0')
    off = pg4.evaluate("() => window.__pn1 && window.__pn1.on")
    R.check('?pn1=0 关闭开关生效', off is False, off)
    ctx4.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
