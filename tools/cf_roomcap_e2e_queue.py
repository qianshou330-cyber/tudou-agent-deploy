"""[CF_ROOMCAP] 浏览器端到端：本地 CF 中继（wrangler dev --local）上限 30 + 排队演示（390×844 录屏）。
由 tools/roomcap_e2e_queue.py 改写。前提：中继 127.0.0.1:4262（wrangler dev，--var ROOMCAP_STATS:1），
静态+转发 127.0.0.1:4261（node tools/roomcap_devserver.mjs <站点副本> 4261 4262）。由 tools/cf_roomcap_e2e.sh 起停。"""
import sys, json, time, subprocess, pathlib, shutil, urllib.request, os
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import *
G = pathlib.Path('/workspace/share/uploaded_game')
OUT = pathlib.Path(os.environ.get('RC_OUT', str(G / 'gaps/cf_roomcap'))); SH = OUT / 'shots'; (OUT / 'logs').mkdir(parents=True, exist_ok=True); SH.mkdir(parents=True, exist_ok=True); (OUT / 'video').mkdir(parents=True, exist_ok=True)
VID = pathlib.Path('/tmp/cf_roomcap_vid'); shutil.rmtree(VID, ignore_errors=True)
BASE = os.environ.get('RC_BASE', 'http://127.0.0.1:4261')
RELAY_PORT = os.environ.get('RC_RELAY_PORT', '4262')
R = []
def stats(): return json.loads(urllib.request.urlopen(BASE + '/stats').read())
def check(name, cond, info=None):
    R.append({'name': name, 'pass': bool(cond), 'info': info}); print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '', flush=True)
fill = subprocess.Popen(['node', str(G / 'tools/cf_roomcap_filler.mjs'), RELAY_PORT, '5000'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
print('filler pid', fill.pid, flush=True)
def fcmd(c): fill.stdin.write(c + '\n'); fill.stdin.flush()
def fwait(pred, n=1, timeout=15):
    got = []; end = time.time() + timeout
    while time.time() < end and len(got) < n:
        line = fill.stdout.readline()
        if not line: break
        o = json.loads(line)
        if pred(o): got.append(o)
    return got
fwait(lambda o: o['ev'] == 'ready')
fcmd('open 30'); fwait(lambda o: o['ev'] == 'created', 30)
s = stats(); check('服务端先占满：本地 CF 中继 30 间房（模拟房主）', s['active'] == 30 and s['queued'] == 0 and s['cap'] == 30, {'active': s['active'], 'queued': s['queued'], 'cap': s['cap']})
def shot(pg, name): pg.screenshot(path=str(SH / name))
def cap(pg, label, ms=1800):
    pg.evaluate("(t) => { let d = document.getElementById('__cflabel'); if (!d) { d = document.createElement('div'); d.id = '__cflabel'; d.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:99999;background:rgba(0,0,0,.72);color:#fff;font:600 13px/1.4 sans-serif;padding:6px 8px;pointer-events:none;text-align:center'; document.body.appendChild(d); } d.textContent = t; }", label)
    pg.wait_for_timeout(ms)
with sync_playwright() as pw:
    b = launch(pw); ctx, pg = mk(b, 'queue', VID)
    try:
        boot(pg, BASE + '/?rctest=1')
        s = stats(); cap(pg, f'[本地 CF 中继·未发布] 服务端已占满 {s["active"]}/{s["cap"]} 间房', 1500)
        tap(pg, '#openLobbyBtn'); pg.wait_for_timeout(1000)
        tap(pg, '#createRoomBtn')
        wait_text(pg, '#roomQueueText', '前面还有 0 人')
        s = stats(); cap(pg, f'第 31 个玩家开房 → 排队（中继 active={s["active"]} queued={s["queued"]}）', 2200)
        check('第 31 个玩家开房：显示「房间繁忙，排队等待中，前面还有 0 人」+「取消排队」', txt(pg, '#roomQueueText') == '房间繁忙，排队等待中，前面还有 0 人' and visible(pg, '#roomQueueCancelBtn') and s['queued'] == 1, {'text': txt(pg, '#roomQueueText'), 'queued': s['queued']})
        check('排队时隐藏「全员出击 / 加 AI / 复制房号」，状态行隐藏', not visible(pg, '#startCoopBtn') and not visible(pg, '#addBotBtn') and not visible(pg, '#copyRoomBtn') and not visible(pg, '#netStatusText'))
        shot(pg, 'cf01_31st_queued_ahead0.png')
        cap(pg, '服务端释放一间房 …', 900)
        fcmd('release'); wait_text(pg, '#netStatusText', '已开启'); pg.wait_for_timeout(300)
        code = txt(pg, '#roomCodeDisplay'); s = stats()
        cap(pg, f'释放一间 → 自动进房 {code}（active={s["active"]} queued={s["queued"]}）', 2400)
        check('释放一间后自动进房（显示房号、排队框消失、出现「全员出击」）', code.isdigit() and not visible(pg, '#roomQueueBox') and visible(pg, '#startCoopBtn'), {'code': code, 'status': txt(pg, '#netStatusText')})
        check('进房后仍是 30 间，队列清空', s['active'] == 30 and s['queued'] == 0, {'active': s['active'], 'queued': s['queued']})
        shot(pg, 'cf02_auto_entered.png')
        # 名次变化：退出 → 模拟房补满并再排 2 个 → 浏览器排第 3
        tap(pg, '#leaveRoomBtn'); pg.wait_for_timeout(600)
        fcmd('open 3'); fwait(lambda o: o['ev'] in ('created', 'queued'), 3); time.sleep(0.4)
        s = stats(); check('退出房间释放 1 间，模拟房补满后再排 2 个', s['active'] == 30 and s['queued'] == 2, {'active': s['active'], 'queued': s['queued']})
        tap(pg, '#createRoomBtn'); wait_text(pg, '#roomQueueText', '前面还有 2 人')
        cap(pg, '再开房：前面还有 2 人', 1800); shot(pg, 'cf03_queued_ahead2.png')
        check('再开房 → 「前面还有 2 人」', '前面还有 2 人' in txt(pg, '#roomQueueText'))
        fcmd('release'); wait_text(pg, '#roomQueueText', '前面还有 1 人'); cap(pg, '释放一间：名次实时变成 1', 1600)
        check('释放一间 → 名次实时变成「前面还有 1 人」', '前面还有 1 人' in txt(pg, '#roomQueueText')); shot(pg, 'cf04_queued_ahead1.png')
        fcmd('release'); wait_text(pg, '#roomQueueText', '前面还有 0 人'); cap(pg, '再释放一间：名次变成 0', 1600)
        check('再释放一间 → 「前面还有 0 人」', '前面还有 0 人' in txt(pg, '#roomQueueText'))
        fcmd('release'); wait_text(pg, '#netStatusText', '已开启'); cap(pg, '轮到了 → 自动进房', 1800)
        check('轮到后自动进房', txt(pg, '#roomCodeDisplay').isdigit() and visible(pg, '#startCoopBtn'))
        shot(pg, 'cf05_auto_entered_again.png')
        # 取消排队
        tap(pg, '#leaveRoomBtn'); pg.wait_for_timeout(600)
        fcmd('open 1'); fwait(lambda o: o['ev'] == 'created', 1); time.sleep(0.3)
        tap(pg, '#createRoomBtn'); wait_text(pg, '#roomQueueText', '前面还有 0 人'); cap(pg, '再排队，然后点「取消排队」', 1500)
        tap(pg, '#roomQueueCancelBtn'); pg.wait_for_timeout(1200)
        s = stats(); cap(pg, f'已取消排队（queued={s["queued"]}）', 1400)
        check('点「取消排队」→ 回到开房/加入界面，中继队列清空', visible(pg, '#createRoomBtn') and s['queued'] == 0 and s['cancelled'] >= 1, {'queued': s['queued'], 'cancelled': s['cancelled']})
        shot(pg, 'cf06_cancelled.png')
        # 满员时单人不受限
        tap(pg, '#lobbyBackBtn'); pg.wait_for_timeout(800)
        before = stats()
        tap(pg, '#startBtn'); pg.wait_for_function("() => window.__dbg.state === 'playing'", timeout=15000)
        cap(pg, f'房间满 {before["active"]}/30 时单人照常开局', 2500)
        after = stats(); mode = pg.evaluate("() => window.__dbg.net.mode")
        check('房间满 30 时单人游戏照常开始，不连中继、不占名额', mode == 'solo' and after['active'] == before['active'] == 30 and after['opened'] == before['opened'], {'mode': mode, 'active': after['active']})
        shot(pg, 'cf07_solo_unlimited.png')
    finally:
        ctx.close(); b.close()
fcmd('quit'); time.sleep(0.6)
try: fill.kill()
except Exception: pass
check('页面 0 个 JS 报错', not ERR['queue'], ERR['queue'][:5])
vids = list(VID.glob('*.webm'))
if vids:
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(vids[0]), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '28', '-preset', 'veryfast', '-vf', 'scale=390:844', str(OUT / 'video/cf_queue_demo_390x844.mp4')], check=True)
    shutil.rmtree(VID, ignore_errors=True)
ok = sum(r['pass'] for r in R)
print(f'SUMMARY {ok}/{len(R)} passed'); (OUT / 'logs/cf_e2e_queue.json').write_text(json.dumps(R, ensure_ascii=False, indent=1))
sys.exit(0 if ok == len(R) else 1)
