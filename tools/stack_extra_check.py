#!/usr/bin/env python3
"""[STACK] 叠加产物补充检查：①结算页按钮顺序（联机房主/好友、单人）②9 个角色时联机房间截图 + 头像可点击区尺寸。
用法：RC_BASE=http://127.0.0.1:4261 RC_OUT=<目录> flock /tmp/potato_browser.lock python3 tools/stack_extra_check.py
前提：中继 4262 + 静态 4261（node tools/roomcap_devserver.mjs <站点目录> 4261 4262）。"""
import os, sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import launch, sync_playwright
BASE = os.environ.get('RC_BASE', 'http://127.0.0.1:4261') + '/?rctest=1'
OUT = pathlib.Path(os.environ['RC_OUT']); SH = OUT / 'shots'; SH.mkdir(parents=True, exist_ok=True)
R, ERR = [], {}
def check(name, cond, info=None):
    R.append({'name': name, 'pass': bool(cond), 'info': info}); print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '', flush=True)
def mkctx(b, W, H, name):
    c = b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=2, is_mobile=True, has_touch=True)
    c.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    p = c.new_page(); ERR[name] = []
    p.on('pageerror', lambda e: ERR[name].append('pageerror: ' + str(e)))
    p.on('console', lambda m: ERR[name].append('console.error: ' + m.text) if m.type == 'error' else None)
    return c, p
def boot(p, W, H, q=''):
    p.goto(BASE + q, wait_until='load'); p.wait_for_timeout(1200)
    for _ in range(40):
        if p.evaluate("() => !document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done)"): break
        p.mouse.click(W // 2, H * 2 // 3); p.wait_for_timeout(300)
    p.wait_for_function("() => window.__dbg && document.getElementById('titleOverlay').classList.contains('active')", timeout=30000); p.wait_for_timeout(500)
def js_click(p, sel): p.evaluate(f"() => document.querySelector('{sel}').click()")
def wait_active(p, oid, t=20000): p.wait_for_function(f"() => document.getElementById('{oid}').classList.contains('active')", timeout=t); p.wait_for_timeout(1200)
ORDER = """() => [...document.querySelectorAll('#endOverlay .btn-stack > *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).display !== 'none' && getComputedStyle(e).visibility !== 'hidden'; }).map(e => e.id + '｜' + e.textContent.replace(/\\s+/g, ' ').trim())"""
PICKER = """() => { const vw = document.documentElement.clientWidth; const bs = [...document.querySelectorAll('#lobbyCharPicker button')].filter(b => getComputedStyle(b).display !== 'none');
  const rs = bs.map(b => b.getBoundingClientRect()); const rows = [...new Set(rs.map(r => Math.round(r.top)))].length;
  return { n: bs.length, rows, vw, w: rs.map(r => +r.width.toFixed(1)), h: rs.map(r => +r.height.toFixed(1)),
    minW: Math.min(...rs.map(r => r.width)), minH: Math.min(...rs.map(r => r.height)),
    inView: rs.every(r => r.left >= -1 && r.right <= vw + 1), docScrollW: document.documentElement.scrollWidth }; }"""
def room(b, W, H, shot):
    hc, h = mkctx(b, W, H, f'host_{W}'); gc, g = mkctx(b, W, H, f'guest_{W}')
    boot(h, W, H, '&cb1unlock=1'); boot(g, W, H, '&cb1unlock=1')  # ?cb1unlock=1：chars_b1 自带的全解锁开关，让 9 个角色头像都显示
    js_click(h, '#openLobbyBtn'); wait_active(h, 'lobbyOverlay'); js_click(h, '#createRoomBtn')
    h.wait_for_function("() => /^\\d{4}$/.test(document.getElementById('roomCodeDisplay').textContent.trim())", timeout=20000)
    code = h.evaluate("() => document.getElementById('roomCodeDisplay').textContent.trim()")
    js_click(g, '#openLobbyBtn'); wait_active(g, 'lobbyOverlay'); g.evaluate("(c) => { document.getElementById('joinCodeInput').value = c; }", code); js_click(g, '#joinRoomBtn')
    g.wait_for_function("() => document.getElementById('netStatusText').textContent.includes('已加入')", timeout=20000); g.wait_for_timeout(1500)
    m = g.evaluate(PICKER); nchar = g.evaluate("() => window.__dbg.CHARACTERS.length")
    check(f'{W}x{H} 联机房间：{nchar} 个角色头像全部在视口内、无横向滚动', m['n'] == nchar and m['inView'] and m['docScrollW'] <= m['vw'] + 1, {k: m[k] for k in ('n', 'rows', 'minW', 'minH', 'inView', 'docScrollW', 'vw')})
    if shot: g.screenshot(path=str(SH / f'{W}x{H}_room_9chars_guest.png')); h.screenshot(path=str(SH / f'{W}x{H}_room_9chars_host.png'))
    hc.close(); gc.close(); return m
with sync_playwright() as pw:
    b = launch(pw)
    # ① 联机结算按钮顺序
    W, H = 390, 844
    hc, h = mkctx(b, W, H, 'host'); gc, g = mkctx(b, W, H, 'guest'); boot(h, W, H); boot(g, W, H)
    js_click(h, '#openLobbyBtn'); wait_active(h, 'lobbyOverlay'); js_click(h, '#createRoomBtn')
    h.wait_for_function("() => /^\\d{4}$/.test(document.getElementById('roomCodeDisplay').textContent.trim())", timeout=20000)
    code = h.evaluate("() => document.getElementById('roomCodeDisplay').textContent.trim()")
    js_click(g, '#openLobbyBtn'); wait_active(g, 'lobbyOverlay'); g.evaluate("(c) => { document.getElementById('joinCodeInput').value = c; }", code); js_click(g, '#joinRoomBtn')
    g.wait_for_function("() => document.getElementById('netStatusText').textContent.includes('已加入')", timeout=20000); g.wait_for_timeout(1000)
    js_click(h, '#startCoopBtn'); h.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000); g.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000); h.wait_for_timeout(2500)
    h.evaluate("() => window.__rctest.gameOver(false)"); wait_active(h, 'endOverlay'); wait_active(g, 'endOverlay')
    oh, og = h.evaluate(ORDER), g.evaluate(ORDER)
    for who, o, p in (('房主', oh, h), ('好友', og, g)):
        p.evaluate("() => { const c = document.querySelector('#endOverlay .screen-card'); if (c) c.scrollTop = 99999; }"); p.wait_for_timeout(300)
        p.screenshot(path=str(SH / f'endorder_coop_{"host" if who == "房主" else "guest"}.png'))
        check(f'联机结算（{who}）：「返回房间」在第一位，「再来一局」隐藏', bool(o) and o[0].startswith('backRoomBtn') and not any(x.startswith('restartBtn') for x in o), o)
    hc.close(); gc.close()
    # 单人结算
    sc, s = mkctx(b, W, H, 'solo'); boot(s, W, H)
    js_click(s, '#startBtn'); s.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000); s.wait_for_timeout(1500)
    s.evaluate("() => window.__rctest.gameOver(false)"); wait_active(s, 'endOverlay')
    os_ = s.evaluate(ORDER)
    s.evaluate("() => { const c = document.querySelector('#endOverlay .screen-card'); if (c) c.scrollTop = 99999; }"); s.wait_for_timeout(300)
    s.screenshot(path=str(SH / 'endorder_solo.png'))
    check('单人结算：没有「返回房间」，「再来一局」可见，顺序沿用 chars_b1', bool(os_) and not any(x.startswith('backRoomBtn') for x in os_) and any(x.startswith('restartBtn') for x in os_), os_)
    sc.close()
    # ② 9 个角色：房间截图 + 头像可点击区
    M = {}
    for W, H, shot in ((390, 844, True), (320, 568, True), (360, 640, False)):
        M[f'{W}x{H}'] = room(b, W, H, shot)
    b.close()
nerr = sum(len(v) for v in ERR.values())
check('所有页面 0 个 JS 报错（pageerror + console.error）', nerr == 0, {k: v[:3] for k, v in ERR.items() if v})
(OUT / 'logs').mkdir(parents=True, exist_ok=True)
(OUT / 'logs' / 'extra_check.json').write_text(json.dumps({'results': R, 'picker': M, 'errors': ERR}, ensure_ascii=False, indent=1))
print(f"SUMMARY {sum(r['pass'] for r in R)}/{len(R)} passed")
sys.exit(0 if all(r['pass'] for r in R) else 1)
