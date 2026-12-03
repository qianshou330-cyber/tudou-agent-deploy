"""自有服务器复查（只读、无调试加速）：开屏→单人真实时间打到第 3 波；2 人联机一次。只读取 __dbg 状态做判断，不修改游戏。"""
import sys, json, time, pathlib, hashlib, urllib.request
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://potatobro-allin.pages.dev'
OUT = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else '/workspace/share/uploaded_game/server_deploy/shots'); OUT.mkdir(parents=True, exist_ok=True)
R = {'base': BASE, 'errors': {}, 'bad_responses': {}, 'steps': []}
T0 = time.time()
TARGET = int(sys.argv[3]) if len(sys.argv) > 3 else 2
def log(k, v=None):
    R['steps'].append({'t': round(time.time() - T0, 1), 'step': k, 'data': v}); print(round(time.time() - T0, 1), k, json.dumps(v, ensure_ascii=False) if v is not None else '', flush=True)
html = urllib.request.urlopen(urllib.request.Request(BASE + '/?nocache=' + str(int(time.time())), headers={'User-Agent': 'Mozilla/5.0'})).read()
R['live_md5'] = hashlib.md5(html).hexdigest(); log('live_md5', R['live_md5'])
ST = "() => { const d = window.__dbg; if (!d || !d.game) return null; const g = d.game; return { state: d.state, wave: g.wave, waveTime: Math.round((g.waveTime || 0) * 10) / 10, hp: g.player && Math.round(g.player.hp), mat: g.materials, shop: !!(window.__shopNpc && window.__shopNpc.active), mode: d.net && d.net.mode }; }"

def mk(b, name, video=None):
    kw = dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    if video: kw.update(record_video_dir=str(video), record_video_size={'width': 390, 'height': 844})
    ctx = b.new_context(**kw); pg = ctx.new_page()
    R['errors'][name] = []; R['bad_responses'][name] = []
    pg.on('pageerror', lambda e: R['errors'][name].append('pageerror: ' + str(e)))
    pg.on('console', lambda m: R['errors'][name].append('console.error: ' + m.text) if m.type == 'error' else None)
    pg.on('response', lambda r: R['bad_responses'][name].append(f'{r.status} {r.url}') if r.status >= 400 else None)
    return ctx, pg

def boot(pg, name, url):
    pg.goto(url, wait_until='load')
    pg.wait_for_timeout(2500)
    for _ in range(40):  # 开屏：load 后可点击跳过；最长 9 秒自动关闭
        if pg.evaluate("() => !document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done)"): break
        try: pg.mouse.click(195, 600)
        except Exception: pass
        pg.wait_for_timeout(400)
    pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=30000)
    pg.wait_for_timeout(600)

def close_guide(pg):
    if pg.evaluate("() => document.getElementById('guideOverlay').classList.contains('active')"):
        pg.locator('#guideCloseBtn').click(); pg.wait_for_timeout(500); return True
    return False

KEYS = [['KeyD'], ['KeyD', 'KeyS'], ['KeyS'], ['KeyS', 'KeyA'], ['KeyA'], ['KeyA', 'KeyW'], ['KeyW'], ['KeyW', 'KeyD']]
def kite(pg, seconds, k0=0):
    end = time.time() + seconds; i = k0
    while time.time() < end:
        ks = KEYS[i % 8]
        for k in ks: pg.keyboard.down(k)
        pg.wait_for_timeout(450)
        for k in ks: pg.keyboard.up(k)
        i += 1
        s = pg.evaluate(ST)
        if not s or s['state'] != 'playing' or s['shop']: break
    return i

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
        args=['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required', '--use-gl=swiftshader'])
    # ---------------- 单人：开屏 → 第 3 波 ----------------
    ctx, pg = mk(b, 'solo', OUT / '_video_solo')
    try:
        boot(pg, 'solo', BASE + '/')
        if pg.evaluate("() => document.getElementById('guideOverlay').classList.contains('active')"):
            pg.screenshot(path=str(OUT / '00_first_visit_guide.png')); close_guide(pg); log('guide_closed_first_visit')
        pg.wait_for_function("() => document.getElementById('titleOverlay').classList.contains('active')", timeout=15000)
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / '01_home.png')); log('home')
        pg.locator('#startBtn').click(); pg.wait_for_timeout(800)
        if close_guide(pg): log('guide_closed')
        pg.wait_for_function("() => window.__dbg.state === 'playing'", timeout=15000)
        log('wave1_start', pg.evaluate(ST))
        pg.wait_for_timeout(1500); pg.screenshot(path=str(OUT / '02_solo_wave1.png'))
        i = 0; shop_shot = False
        deadline = time.time() + 240
        while time.time() < deadline:
            s = pg.evaluate(ST)
            if s and s['wave'] >= TARGET and s['state'] == 'playing' and not s['shop']:
                break
            if s and s['state'] == 'playing' and not s['shop']:
                i = kite(pg, 3, i)
            elif s and s['shop']:
                if not shop_shot:
                    # 正常操作：点「带我去」走到商人 → 打开商店 → 截图 → 离开；倒计时到点自动开下一波
                    pg.wait_for_timeout(800)
                    try:
                        pg.locator('#snpGo').click()
                        t_end = time.time() + 15
                        while time.time() < t_end and not pg.evaluate("() => getComputedStyle(document.getElementById('snpOpen')).display !== 'none'"):
                            d = pg.evaluate("() => { const p = window.__dbg.game.player, c = window.__shopNpc.CFG; return [c.x - p.x, c.y - p.y]; }")
                            ks = (['KeyD'] if d[0] > 20 else ['KeyA'] if d[0] < -20 else []) + (['KeyS'] if d[1] > 20 else ['KeyW'] if d[1] < -20 else [])
                            for k in ks: pg.keyboard.down(k)
                            pg.wait_for_timeout(250)
                            for k in ks: pg.keyboard.up(k)
                        pg.wait_for_function("() => getComputedStyle(document.getElementById('snpOpen')).display !== 'none'", timeout=3000)
                        pg.locator('#snpOpen').click(); pg.wait_for_timeout(900)
                        for _ in range(8):
                            if pg.evaluate("() => document.getElementById('levelUpOverlay').classList.contains('active')"):
                                if not (OUT / '03a_solo_levelup.png').exists(): pg.screenshot(path=str(OUT / '03a_solo_levelup.png'))
                                pg.locator('#upgradeGrid .upgrade-card').first.click(); pg.wait_for_timeout(600)
                            elif pg.evaluate("() => document.getElementById('crateOverlay').classList.contains('active')"):
                                pg.locator('#crateTakeBtn').click(); pg.wait_for_timeout(600)
                            else: break
                        pg.wait_for_timeout(500)
                        pg.screenshot(path=str(OUT / '03_solo_shop_wave1.png'))
                        log('solo_shop', {'title': pg.evaluate("() => (document.getElementById('shopTitle') || {}).textContent"),
                                          'megaphone_on_shelf': pg.evaluate("() => (window.__dbg.game.shopOffers || []).some(o => o.id === 'megaphone')")})
                        try: pg.locator('#shopOverlay .snp-s-leave').click(timeout=3000)
                        except Exception: pg.locator('#snpLeave').click(timeout=3000)
                        pg.wait_for_timeout(300)
                    except Exception as e:
                        log('solo_shop_skip', str(e)[:200])
                    shop_shot = True
                pg.wait_for_timeout(1000)
            elif s and s['state'] in ('gameover', 'end'):
                log('died', s); break
            else:
                pg.wait_for_timeout(800)
        s = pg.evaluate(ST); log('solo_reached', s)
        pg.wait_for_timeout(2000); pg.screenshot(path=str(OUT / ('04_solo_wave%d.png' % TARGET)))
        R['solo'] = {'reached_wave': s['wave'] if s else None, 'state': s}
    finally:
        ctx.close()
    # ---------------- 联机：一开房一加入 ----------------
    hctx, H = mk(b, 'host'); gctx, G = mk(b, 'guest')
    try:
        boot(H, 'host', BASE + '/'); boot(G, 'guest', BASE + '/')
        close_guide(H); close_guide(G); H.wait_for_timeout(500)
        G.locator('.char-card').nth(6).click(); G.wait_for_timeout(200)
        H.locator('#openLobbyBtn').click(); H.wait_for_timeout(500)
        H.locator('#createRoomBtn').click()
        H.wait_for_function("() => /^\\d{4}$/.test(((document.getElementById('roomCodeDisplay')||{}).textContent||'').trim())", timeout=20000)
        code = H.locator('#roomCodeDisplay').inner_text().strip(); log('room', code)
        G.locator('#openLobbyBtn').click(); G.wait_for_timeout(500)
        G.locator('#joinCodeInput').fill(code); G.locator('#joinRoomBtn').click()
        H.wait_for_function("() => window.__dbg.net.roster.length >= 2", timeout=20000)
        H.wait_for_timeout(1000)
        H.screenshot(path=str(OUT / '05_coop_lobby_host.png')); G.screenshot(path=str(OUT / '06_coop_lobby_guest.png'))
        H.locator('#startCoopBtn').click()
        H.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000)
        G.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000)
        close_guide(H); close_guide(G)
        samples = []
        for k in range(6):
            G.keyboard.down('KeyA' if k % 2 else 'KeyD'); H.keyboard.down('KeyW' if k % 2 else 'KeyS')
            H.wait_for_timeout(1500)
            G.keyboard.up('KeyA' if k % 2 else 'KeyD'); H.keyboard.up('KeyW' if k % 2 else 'KeyS')
            hs = H.evaluate("() => { const g = window.__dbg.game, a = g.allies.find(x => !x.isBot); return { wave: g.wave, wt: Math.round(g.waveTime), host: [Math.round(g.player.x), Math.round(g.player.y)], guest: a ? [Math.round(a.x), Math.round(a.y)] : null, enemies: g.enemies.length }; }")
            gs = G.evaluate("() => { const d = window.__dbg, s = d.net.remoteSnap || {}, ip = d.net.interpPlayers || {}; return { wave: d.game.wave, mode: d.net.mode, slot: d.net.mySlot, players: Object.keys(ip).map(k => [k, Math.round(ip[k].rx), Math.round(ip[k].ry)]), snapEnemies: (s.e || s.en || []).length }; }")
            samples.append({'host': hs, 'guest': gs})
        log('coop_samples', samples)
        H.screenshot(path=str(OUT / '07_coop_ingame_host.png')); G.screenshot(path=str(OUT / '08_coop_ingame_guest.png'))
        last = samples[-1]
        gp = {p[0]: p[1:] for p in last['guest']['players']}
        R['coop'] = {'room': code, 'samples': samples, 'wave_match': last['host']['wave'] == last['guest']['wave'],
                     'guest_sees_host_pos': gp.get('0'), 'host_pos': last['host']['host'], 'host_sees_guest_pos': last['host']['guest'], 'guest_sees_self': gp.get(str(last['guest']['slot']))}
    finally:
        hctx.close(); gctx.close()
    b.close()
R['error_counts'] = {k: len(v) for k, v in R['errors'].items()}
R['bad_response_counts'] = {k: len(v) for k, v in R['bad_responses'].items()}
(OUT / 'report.json').write_text(json.dumps(R, ensure_ascii=False, indent=1))
print('ERRORS', R['error_counts'], 'BAD', R['bad_response_counts'], 'SOLO', R.get('solo'), 'COOP', {k: v for k, v in R.get('coop', {}).items() if k != 'samples'})
