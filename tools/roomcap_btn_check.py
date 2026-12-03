"""[ROOMCAP] 检查叠加后对局里疾冲 / 吸血按钮没被 roomcap 的 UI 挡住（房主 + 好友，390×844）。
用法：RC_BASE=http://127.0.0.1:4261 RC_OUT=<目录> python3 tools/roomcap_btn_check.py"""
import os, sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import *
BASE = os.environ.get('RC_BASE', 'http://127.0.0.1:4261'); OUT = pathlib.Path(os.environ['RC_OUT']); (OUT / 'shots').mkdir(parents=True, exist_ok=True)
PROBE = """() => ['dashBtn', 'vampDrainBtn'].map(id => { const e = document.getElementById(id); if (!e) return { id, exists: false };
  const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); const shown = r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
  const pts = [[0.5, 0.5], [0.25, 0.25], [0.75, 0.25], [0.25, 0.75], [0.75, 0.75]].map(([fx, fy]) => { const t = document.elementFromPoint(r.left + r.width * fx, r.top + r.height * fy); return !!t && (t === e || e.contains(t)); });
  const rcIds = ['roomQueueBox', 'backRoomBtn'].map(i => document.getElementById(i)).filter(Boolean).filter(x => { const q = x.getBoundingClientRect(); return q.width > 0 && q.height > 0; }).map(x => x.id);
  return { id, exists: true, shown, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)], hitOk: pts.every(Boolean), hits: pts, visibleRoomcapUi: rcIds }; })"""
R = {}; ok = True
with sync_playwright() as pw:
    b = launch(pw); hc, h = mk(b, 'host'); gc, g = mk(b, 'guest')
    try:
        boot(h, BASE + '/?rctest=1'); boot(g, BASE + '/?rctest=1')
        tap(h, '#openLobbyBtn'); h.wait_for_timeout(500); tap(h, '#createRoomBtn'); wait_text(h, '#netStatusText', '已开启'); code = txt(h, '#roomCodeDisplay')
        tap(g, '#openLobbyBtn'); g.wait_for_timeout(500); g.locator('#joinCodeInput').fill(code); tap(g, '#joinRoomBtn'); wait_text(g, '#netStatusText', '已加入房间'); h.wait_for_timeout(800)
        PICK = "() => { const i = window.__dbg.CHARACTERS.findIndex(c => c.id === 'vampire'); const b = document.querySelectorAll('#lobbyCharPicker button')[i]; if (b) b.click(); return i; }"
        R['vampire_idx'] = [h.evaluate(PICK), g.evaluate(PICK)]; h.wait_for_timeout(800)  # 两人都选吸血鬼，吸血按钮才会出现
        tap(h, '#startCoopBtn'); h.wait_for_function("() => window.__dbg.state === 'playing'"); g.wait_for_function("() => window.__dbg.state === 'playing'"); h.wait_for_timeout(1500)
        for pg in (h, g):
            try: pg.wait_for_function("() => { const e = document.getElementById('vampDrainBtn'); return e && getComputedStyle(e).display !== 'none'; }", timeout=8000)
            except Exception: pass
        for name, pg in (('host', h), ('guest', g)):
            R[name] = pg.evaluate(PROBE); pg.screenshot(path=str(OUT / 'shots' / f'btn_{name}_ingame.png'))
            for x in R[name]:
                if not x.get('exists') or not x.get('shown') or not x['hitOk'] or x['visibleRoomcapUi']: ok = False
    finally:
        hc.close(); gc.close(); b.close()
R['errors'] = ERR; ok = ok and not ERR['host'] and not ERR['guest']
from PIL import Image
a, c = Image.open(OUT / 'shots/btn_host_ingame.png'), Image.open(OUT / 'shots/btn_guest_ingame.png')
o = Image.new('RGB', (a.width + c.width + 20, a.height), (20, 20, 20)); o.paste(a, (0, 0)); o.paste(c, (a.width + 20, 0)); o.save(OUT / 'shots/btn_pair_host_guest.png')
print(json.dumps(R, ensure_ascii=False)); print('BTN_CHECK', 'PASS' if ok else 'FAIL')
(OUT / 'logs').mkdir(exist_ok=True); (OUT / 'logs/btn_check.json').write_text(json.dumps(R, ensure_ascii=False, indent=1))
sys.exit(0 if ok else 1)
