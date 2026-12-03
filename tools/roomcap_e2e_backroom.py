"""[ROOMCAP] 浏览器端到端：2 人联机结算页「返回房间」（390×844，房主/好友各录一段，再拼成并排视频）。
覆盖：好友先回 / 房主后回、房主先回 / 好友还在结算页、回房后再开一局、房主离开转给好友、全走光释放、回房不占新名额。"""
import sys, json, time, subprocess, pathlib, shutil, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import *
G = pathlib.Path('/workspace/share/uploaded_game'); import os
OUT = pathlib.Path(os.environ.get('RC_OUT', str(G / 'gaps/roomcap'))); SH = OUT / 'shots'; (OUT / 'logs').mkdir(parents=True, exist_ok=True); SH.mkdir(parents=True, exist_ok=True)
VH, VG = OUT / '_vid_host', OUT / '_vid_guest'
for d in (VH, VG): shutil.rmtree(d, ignore_errors=True)
BASE = os.environ.get('RC_BASE', 'http://127.0.0.1:4261')
R = []
def stats(): return json.loads(urllib.request.urlopen(BASE + '/stats').read())
def check(name, cond, info=None):
    R.append({'name': name, 'pass': bool(cond), 'info': info}); print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '', flush=True)
def st(pg): return pg.evaluate("() => window.__dbg.state")
def overlay(pg, oid): return pg.evaluate(f"() => document.getElementById('{oid}').classList.contains('active')")
def tags(pg): return pg.evaluate("() => [...document.querySelectorAll('#lobbySlots .lobby-slot:not(.empty)')].map(d => d.innerText.replace(/\\s+/g, ' ').trim())")
def wait_state(pg, s, t=15000): pg.wait_for_function(f"() => window.__dbg.state === '{s}'", timeout=t)
def wait_overlay(pg, oid, t=15000): pg.wait_for_function(f"() => document.getElementById('{oid}').classList.contains('active')", timeout=t)
def pair(a, b, name):
    from PIL import Image
    ia, ib = Image.open(a), Image.open(b); o = Image.new('RGB', (ia.width + ib.width + 20, max(ia.height, ib.height)), (20, 20, 20)); o.paste(ia, (0, 0)); o.paste(ib, (ia.width + 20, 0)); o.save(SH / name)
s0 = stats()
with sync_playwright() as pw:
    b = launch(pw)
    hc, h = mk(b, 'host', VH); gc, g = mk(b, 'guest', VG)
    try:
        boot(h, BASE + '/?rctest=1'); boot(g, BASE + '/?rctest=1')
        tap(h, '#openLobbyBtn'); h.wait_for_timeout(600); tap(h, '#createRoomBtn'); wait_text(h, '#netStatusText', '已开启')
        code = txt(h, '#roomCodeDisplay')
        tap(g, '#openLobbyBtn'); g.wait_for_timeout(600); g.locator('#joinCodeInput').fill(code); tap(g, '#joinRoomBtn'); wait_text(g, '#netStatusText', '已加入房间')
        h.wait_for_timeout(1500)
        s1 = stats(); check('2 人进同一房间（中继 1 间房）', s1['active'] == s0['active'] + 1, {'code': code, 'active': s1['active']})
        h.screenshot(path=str(SH / 'b01_host_lobby.png')); g.screenshot(path=str(SH / 'b01_guest_lobby.png'))
        tap(h, '#startCoopBtn'); wait_state(h, 'playing'); wait_state(g, 'playing'); h.wait_for_timeout(3000)
        # —— 第 1 局全员阵亡 ——
        h.evaluate("() => window.__rctest.gameOver(false)")
        wait_overlay(h, 'endOverlay'); wait_overlay(g, 'endOverlay'); h.wait_for_timeout(1500)
        check('联机结算页出现「返回房间」，隐藏「再来一局」（两端）', visible(h, '#backRoomBtn') and visible(g, '#backRoomBtn') and not visible(h, '#restartBtn') and not visible(g, '#restartBtn'))
        h.screenshot(path=str(SH / 'b02_host_result.png')); g.screenshot(path=str(SH / 'b02_guest_result.png'))
        pair(SH / 'b02_host_result.png', SH / 'b02_guest_result.png', 'b02_pair_result.png')
        # 好友先回
        tap(g, '#backRoomBtn'); wait_overlay(g, 'lobbyOverlay'); g.wait_for_timeout(1500)
        check('好友先回：回到同一房间的准备界面，房号不变，提示房主还在结算页', txt(g, '#roomCodeDisplay') == code and '房主还在结算页' in txt(g, '#netStatusText') and overlay(h, 'endOverlay'), {'guest': txt(g, '#netStatusText'), 'tags': tags(g)})
        check('好友端头像：房主「结算中」、自己「已回房间」', any('房主 · 结算中' in t for t in tags(g)) and any('已回房间' in t for t in tags(g)), tags(g))
        g.screenshot(path=str(SH / 'b03_guest_back_first.png')); h.screenshot(path=str(SH / 'b03_host_still_result.png'))
        pair(SH / 'b03_host_still_result.png', SH / 'b03_guest_back_first.png', 'b03_pair_guest_first.png')
        tap(h, '#backRoomBtn'); wait_overlay(h, 'lobbyOverlay'); wait_text(g, '#netStatusText', '房主已回房'); h.wait_for_timeout(1500)
        s2 = stats()
        check('房主后回：同一房号、队友保留，提示队友都在', txt(h, '#roomCodeDisplay') == code and '队友都在' in txt(h, '#netStatusText') and len(tags(h)) == 2, {'host': txt(h, '#netStatusText'), 'tags': tags(h)})
        check('好友端更新为「房主已回房，等待开局」', '房主已回房' in txt(g, '#netStatusText'), txt(g, '#netStatusText'))
        check('回房间不新开房：中继房间数和累计开房数都不变', s2['active'] == s1['active'] and s2['opened'] == s1['opened'], {'active': s2['active'], 'opened': [s1['opened'], s2['opened']]})
        h.screenshot(path=str(SH / 'b04_host_back.png')); g.screenshot(path=str(SH / 'b04_guest_host_back.png'))
        pair(SH / 'b04_host_back.png', SH / 'b04_guest_host_back.png', 'b04_pair_both_back.png')
        # 再开一局
        tap(h, '#startCoopBtn'); wait_state(h, 'playing'); wait_state(g, 'playing'); h.wait_for_timeout(2500)
        check('回房后「全员出击」再开一局，两端都进入战斗', st(h) == 'playing' and st(g) == 'playing')
        h.screenshot(path=str(SH / 'b05_host_round2.png')); g.screenshot(path=str(SH / 'b05_guest_round2.png'))
        # —— 第 2 局：房主先回，好友还在结算页 ——
        h.evaluate("() => window.__rctest.gameOver(false)")
        wait_overlay(h, 'endOverlay'); wait_overlay(g, 'endOverlay'); h.wait_for_timeout(1200)
        tap(h, '#backRoomBtn'); wait_overlay(h, 'lobbyOverlay'); h.wait_for_timeout(1500)
        check('房主先回：提示 P2 还在结算页，头像显示「结算中」', '还在结算页' in txt(h, '#netStatusText') and any('结算中' in t for t in tags(h)), {'host': txt(h, '#netStatusText'), 'tags': tags(h)})
        h.screenshot(path=str(SH / 'b06_host_back_first.png')); g.screenshot(path=str(SH / 'b06_guest_still_result.png'))
        pair(SH / 'b06_host_back_first.png', SH / 'b06_guest_still_result.png', 'b06_pair_host_first.png')
        # 房主离开 → 好友接任房主（被带回房间）
        tap(h, '#leaveRoomBtn'); h.wait_for_timeout(300)
        wait_text(g, '#netStatusText', '你已成为房主'); g.wait_for_timeout(1500)
        s3 = stats()
        check('房主离开 → 房主交给好友，好友回到同一房间当房主，房间仍占 1 间', g.evaluate("() => window.__dbg.net.mode") == 'host' and txt(g, '#roomCodeDisplay') == code and s3['active'] == s1['active'], {'guest': txt(g, '#netStatusText'), 'active': s3['active']})
        g.screenshot(path=str(SH / 'b07_guest_promoted.png'))
        # 全走光 → 释放
        rel0 = s3['released']['ended']
        tap(g, '#leaveRoomBtn'); g.wait_for_timeout(1000)
        s4 = stats()
        check('最后一人离开 → 房间按「房间结束」释放名额', s4['active'] == s0['active'] and s4['released']['ended'] == rel0 + 1, {'active': s4['active'], 'released': s4['released']})
        g.wait_for_timeout(800)
        # —— 第 3 段：好友在结算页直接离开（点「更换土豆特工」），房主再回房 ——
        tap(h, '#backTitleBtn') if overlay(h, 'endOverlay') else None
        h.evaluate("() => { document.getElementById('lobbyEntryView').style.display = 'block'; document.getElementById('lobbyRoomView').style.display = 'none'; }")
        h.evaluate("() => window.__dbg.setOverlay('titleOverlay')"); h.wait_for_timeout(400)
        g.evaluate("() => window.__dbg.setOverlay('titleOverlay')"); g.wait_for_timeout(400)
        tap(h, '#openLobbyBtn'); h.wait_for_timeout(600); tap(h, '#createRoomBtn'); wait_text(h, '#netStatusText', '已开启')
        code3 = txt(h, '#roomCodeDisplay')
        tap(g, '#openLobbyBtn'); g.wait_for_timeout(600); g.locator('#joinCodeInput').fill(code3); tap(g, '#joinRoomBtn'); wait_text(g, '#netStatusText', '已加入房间'); h.wait_for_timeout(1200)
        tap(h, '#startCoopBtn'); wait_state(h, 'playing'); wait_state(g, 'playing'); h.wait_for_timeout(2000)
        h.evaluate("() => window.__rctest.gameOver(false)"); wait_overlay(h, 'endOverlay'); wait_overlay(g, 'endOverlay'); h.wait_for_timeout(1000)
        tap(g, '#backTitleBtn'); g.wait_for_timeout(1500)
        check('好友在结算页点「更换土豆特工」= 离开房间（断开连接）', g.evaluate("() => window.__dbg.net.mode") == 'solo' and overlay(g, 'titleOverlay'))
        tap(h, '#backRoomBtn'); wait_overlay(h, 'lobbyOverlay'); h.wait_for_timeout(1500)
        check('有人已离开：房主回房后只剩自己，提示队友已离开，房号不变', len(tags(h)) == 1 and '队友已离开' in txt(h, '#netStatusText') and txt(h, '#roomCodeDisplay') == code3, {'host': txt(h, '#netStatusText'), 'tags': tags(h)})
        h.screenshot(path=str(SH / 'b08_host_back_guest_left.png'))
        tap(h, '#leaveRoomBtn'); h.wait_for_timeout(800)
        check('房主也离开 → 释放，中继回到 0 间', stats()['active'] == s0['active'])
    finally:
        hc.close(); gc.close(); b.close()
check('两端 0 个 JS 报错', not ERR['host'] and not ERR['guest'], {'host': ERR['host'][:3], 'guest': ERR['guest'][:3]})
vh, vg = list(VH.glob('*.webm')), list(VG.glob('*.webm'))
if vh and vg:
    enc = ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '28', '-preset', 'veryfast']
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vh[0]), *enc, str(OUT / 'demo_backroom_host_390x844.mp4')], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vg[0]), *enc, str(OUT / 'demo_backroom_guest_390x844.mp4')], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vh[0]), '-i', str(vg[0]), '-filter_complex', '[0:v]pad=400:844:0:0:black[a];[a][1:v]hstack=inputs=2,scale=790:844[v]', '-map', '[v]', *enc, str(OUT / 'demo_backroom_2p_side_by_side.mp4')], check=True)
    for d in (VH, VG): shutil.rmtree(d, ignore_errors=True)
ok = sum(r['pass'] for r in R)
print(f'SUMMARY {ok}/{len(R)} passed'); (OUT / 'logs/e2e_backroom.json').write_text(json.dumps(R, ensure_ascii=False, indent=1))
sys.exit(0 if ok == len(R) else 1)
