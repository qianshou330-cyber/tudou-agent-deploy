"""[ROOMCAP] 浏览器端到端：上限 30 + 31 个以上房间排队演示（390×844 录屏）。
前提：中继 127.0.0.1:4262（MAX_ROOMS=30），静态+转发 127.0.0.1:4261（tools/roomcap_devserver.mjs release_roomcap 4261 4262）。"""
import sys, json, time, subprocess, pathlib, shutil, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import *
G = pathlib.Path('/workspace/share/uploaded_game'); import os
OUT = pathlib.Path(os.environ.get('RC_OUT', str(G / 'gaps/roomcap'))); SH = OUT / 'shots'; (OUT / 'logs').mkdir(parents=True, exist_ok=True); SH.mkdir(parents=True, exist_ok=True)
VID = OUT / '_vid_queue'; shutil.rmtree(VID, ignore_errors=True)
BASE = os.environ.get('RC_BASE', 'http://127.0.0.1:4261')
R = []; T0 = time.time()
def stats(): return json.loads(urllib.request.urlopen(BASE + '/stats').read())
def check(name, cond, info=None):
    R.append({'name': name, 'pass': bool(cond), 'info': info}); print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '', flush=True)
fill = subprocess.Popen(['node', str(G / 'tools/roomcap_filler.mjs'), '4262', '5000'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def fcmd(c): fill.stdin.write(c + '\n'); fill.stdin.flush()
def fwait(pred, n=1, timeout=10):
    got = []; end = time.time() + timeout
    while time.time() < end and len(got) < n:
        line = fill.stdout.readline()
        if not line: break
        o = json.loads(line)
        if pred(o): got.append(o)
    return got
fwait(lambda o: o['ev'] == 'ready')
base0 = stats()
fcmd('open 30'); fwait(lambda o: o['ev'] == 'created', 30)
fcmd('open 2'); q = fwait(lambda o: o['ev'] == 'queued', 2)
s = stats(); check('本地模拟：30 间房占满 + 2 个排队', s['active'] == 30 and s['queued'] == 2, {'active': s['active'], 'queued': s['queued'], 'cap': s['cap']})
def shot(pg, name): pg.screenshot(path=str(SH / name))
with sync_playwright() as pw:
    b = launch(pw); ctx, pg = mk(b, 'queue', VID)
    try:
        boot(pg, BASE + '/?rctest=1')
        tap(pg, '#openLobbyBtn'); pg.wait_for_timeout(1200)
        tap(pg, '#createRoomBtn')
        wait_text(pg, '#roomQueueText', '前面还有 2 人'); pg.wait_for_timeout(1800)
        check('开第 33 个房：提示「房间繁忙，排队等待中，前面还有 2 人」', txt(pg, '#roomQueueText') == '房间繁忙，排队等待中，前面还有 2 人' and visible(pg, '#roomQueueCancelBtn'), txt(pg, '#roomQueueText'))
        check('排队提示只出现一次：状态行隐藏，页面上「房间繁忙」只在橙色面板', not visible(pg, '#netStatusText') and pg.evaluate("() => [...document.querySelectorAll('#lobbyRoomView *')].filter(e => e.children.length === 0 && e.textContent.includes('房间繁忙') && e.getBoundingClientRect().height > 0).length") == 1)
        check('排队时隐藏「全员出击 / 加 AI / 复制房号」', not visible(pg, '#startCoopBtn') and not visible(pg, '#addBotBtn') and not visible(pg, '#copyRoomBtn'))
        shot(pg, 'q01_queued_ahead2.png')
        fcmd('release'); wait_text(pg, '#roomQueueText', '前面还有 1 人'); pg.wait_for_timeout(1800)
        check('有一间房结束 → 名次实时变成「前面还有 1 人」', '前面还有 1 人' in txt(pg, '#roomQueueText')); shot(pg, 'q02_queued_ahead1.png')
        fcmd('release'); wait_text(pg, '#roomQueueText', '前面还有 0 人'); pg.wait_for_timeout(1800)
        check('再结束一间 → 「前面还有 0 人」', '前面还有 0 人' in txt(pg, '#roomQueueText')); shot(pg, 'q03_queued_ahead0.png')
        fcmd('release'); wait_text(pg, '#netStatusText', '已开启'); pg.wait_for_timeout(2000)
        code = txt(pg, '#roomCodeDisplay'); s = stats()
        check('有空位 → 自动开房进入房间（显示房号，排队框消失）', code.isdigit() and not visible(pg, '#roomQueueBox') and visible(pg, '#startCoopBtn'), {'code': code, 'status': txt(pg, '#netStatusText')})
        check('此时仍是 30 间（上限不超）', s['active'] == 30 and s['queued'] == 0, {'active': s['active'], 'queued': s['queued']})
        shot(pg, 'q04_auto_entered.png')
        # 取消排队
        tap(pg, '#leaveRoomBtn'); pg.wait_for_timeout(600)
        fcmd('open 1'); fwait(lambda o: o['ev'] == 'created' and o['code'] == '5032', 1); time.sleep(0.2)
        check('退出房间释放 1 间，再被模拟房补满', stats()['active'] == 30)
        tap(pg, '#createRoomBtn'); wait_text(pg, '#roomQueueText', '前面还有 0 人'); pg.wait_for_timeout(1800)
        shot(pg, 'q05_queued_again.png')
        check('再次开房 → 排队（stats queued=1）', stats()['queued'] == 1)
        tap(pg, '#roomQueueCancelBtn'); pg.wait_for_timeout(500)
        shot(pg, 'q06_cancelled.png')
        pg.wait_for_timeout(1200)
        s = stats()
        check('点「取消排队」→ 回到开房/加入界面，中继队列清空', visible(pg, '#createRoomBtn') and s['queued'] == 0 and s['cancelled'] >= 1, {'queued': s['queued'], 'cancelled': s['cancelled']})
        # 满员时单人不受限
        tap(pg, '#lobbyBackBtn'); pg.wait_for_timeout(800)
        before = stats()
        tap(pg, '#startBtn'); pg.wait_for_function("() => window.__dbg.state === 'playing'", timeout=15000); pg.wait_for_timeout(2500)
        after = stats(); mode = pg.evaluate("() => window.__dbg.net.mode")
        check('房间满 30 时单人游戏照常开始，不连中继、不占名额', mode == 'solo' and after['active'] == before['active'] == 30 and after['opened'] == before['opened'], {'mode': mode, 'active': after['active']})
        shot(pg, 'q07_solo_unlimited.png')
    finally:
        ctx.close(); b.close()
fcmd('quit'); time.sleep(0.6); fill.kill()
check('页面 0 个 JS 报错', not ERR['queue'], ERR['queue'][:5])
vids = list(VID.glob('*.webm'))
if vids:
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vids[0]), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '28', '-preset', 'veryfast', '-vf', 'scale=390:844', str(OUT / 'demo_queue_390x844.mp4')], check=True)
    shutil.rmtree(VID, ignore_errors=True)
ok = sum(r['pass'] for r in R)
print(f'SUMMARY {ok}/{len(R)} passed'); (OUT / 'logs/e2e_queue.json').write_text(json.dumps(R, ensure_ascii=False, indent=1))
sys.exit(0 if ok == len(R) else 1)
