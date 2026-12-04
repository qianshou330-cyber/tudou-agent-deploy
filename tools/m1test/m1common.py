"""[M1] bugfix1 浏览器测试公共函数（单个 Chrome 进程，多 context）。

本机测试站点（tools/m1test/serve_m1.sh 启动，只听 127.0.0.1）：
  new    = release_bugfix1          → 127.0.0.1:8091
  before = release_merged_v1        → 127.0.0.1:8092（合并候选，未打 bugfix1）
  old    = release_animfw4e_titlefx2 → 127.0.0.1:8093（当前线上版）
三个站点共用一个本机中继 127.0.0.1:8787（server_deploy/relay-node），模拟线上 nginx /ws、/region。
"""
import datetime, json, os, pathlib, time
from playwright.sync_api import sync_playwright  # noqa: F401  (re-export)


def bj_now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC_ROOT = ROOT / os.environ.get('M1_DOC_DIR', 'docs/bugfix1_build')
SITES = {
    'new': os.environ.get('M1_NEW', 'http://127.0.0.1:8091'),
    'before': os.environ.get('M1_BEFORE', 'http://127.0.0.1:8092'),
    'old': os.environ.get('M1_OLD', 'http://127.0.0.1:8093'),
}
VP = {
    'm390': dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True),
    'd1280': dict(viewport={'width': 1280, 'height': 800}, device_scale_factor=1),
}
# 按帧率封顶 requestAnimationFrame（window.__fpsCap = N；0 = 不封顶）。用来稳定复现「低帧率」，比 CPU 限速可重复。
FPS_CAP_JS = r"""
(() => {
  if (window.__fpsCapInstalled) return; window.__fpsCapInstalled = 1;
  if (window.__fpsCap == null) window.__fpsCap = 0;
  const _raf = window.requestAnimationFrame.bind(window), _caf = window.cancelAnimationFrame.bind(window);
  let seq = 0; const pend = new Map();
  window.requestAnimationFrame = function (cb) {
    const id = ++seq, cap = window.__fpsCap;
    if (!cap) { pend.set(id, _raf(ts => { pend.delete(id); cb(ts); })); return id; }
    const to = setTimeout(() => { pend.set(id, _raf(ts => { pend.delete(id); cb(ts); })); }, Math.max(0, 1000 / cap - 8));
    pend.set(id, -to); return id;
  };
  window.cancelAnimationFrame = function (id) { const v = pend.get(id); if (v == null) return; if (v < 0) clearTimeout(-v); else _caf(v); pend.delete(id); };
})();
"""
# 客机 / 任意端：统计新出现的爆炸（game.explosions 里的新对象）和环
FX_PROBE_JS = r"""
(() => {
  if (window.__fxProbe) return;
  const seenE = new WeakSet(), seenR = new WeakSet();
  const P = window.__fxProbe = { ex: [], rings: [], t0: performance.now() };
  setInterval(() => {
    try {
      const g = window.__dbg && window.__dbg.game; if (!g) return;
      for (const e of (g.explosions || [])) if (!seenE.has(e)) { seenE.add(e); P.ex.push([Math.round(e.r), Math.round(performance.now() - P.t0)]); }
      for (const r of (g.rings || [])) if (!seenR.has(r)) { seenR.add(r); P.rings.push([r.color, Math.round(r.maxR)]); }
    } catch (e) {}
  }, 30);
})();
"""


class Rec:
    """检查记录：check(name, cond, info) → 打印 PASS/FAIL，最后 save()。"""
    def __init__(self, out, name):
        self.out = pathlib.Path(out); self.out.mkdir(parents=True, exist_ok=True)
        self.name = name; self.items = []; self.errors = {}; self.extra = {}; self.t0 = time.time()

    def check(self, name, cond, info=None):
        self.items.append({'name': name, 'pass': bool(cond), 'info': info})
        print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False, default=str) if info is not None else '', flush=True)
        return bool(cond)

    def note(self, k, v):
        self.extra[k] = v
        print('NOTE', k, json.dumps(v, ensure_ascii=False, default=str), flush=True)

    def save(self):
        fails = [i['name'] for i in self.items if not i['pass']]
        d = {'name': self.name, 'time_bj': bj_now(),
             'n': len(self.items), 'n_fail': len(fails), 'fail': fails, 'items': self.items, 'errors': self.errors, 'extra': self.extra,
             'sec': round(time.time() - self.t0, 1)}
        (self.out / f'{self.name}.json').write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str))
        print(f'== {self.name}: {len(self.items)} 项，失败 {len(fails)}', fails, flush=True)
        return d


def launch(pw):
    return pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
                              args=['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required',
                                    '--use-gl=swiftshader', '--disable-background-timer-throttling',
                                    '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'])


IGNORE_CONSOLE = ('net::ERR_FAILED', 'Failed to load resource')


def mk(b, rec, name, vp='m390', fps_cap=False, webdriver_false=False, guide_seen=True, storage=None):
    ctx = b.new_context(**VP[vp])
    if guide_seen:
        ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9')}catch(e){}")
    if webdriver_false:
        ctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
    if storage:
        ctx.add_init_script('try{' + ''.join(f'localStorage.setItem({json.dumps(k)},{json.dumps(v)});' for k, v in storage.items()) + '}catch(e){}')
    if fps_cap:
        ctx.add_init_script(FPS_CAP_JS)
    ctx.add_init_script(FX_PROBE_JS)
    pg = ctx.new_page(); rec.errors.setdefault(name, [])
    pg.on('pageerror', lambda e: rec.errors[name].append('pageerror: ' + str(e)))
    pg.on('console', lambda m: rec.errors[name].append('console.error: ' + m.text) if m.type == 'error' and not any(s in m.text for s in IGNORE_CONSOLE) else None)
    return ctx, pg


def pageerrors(rec, name):
    return [e for e in rec.errors.get(name, []) if e.startswith('pageerror')]


def boot(pg, url, wait_title=True):
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(800)
    for _ in range(60):
        if pg.evaluate("() => (!document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done)) && !document.getElementById('tfxIntro')"):
            break
        try: pg.mouse.click(5, 5)
        except Exception: pass
        pg.wait_for_timeout(250)
    pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=30000)
    if wait_title:
        pg.wait_for_function("() => document.getElementById('titleOverlay').classList.contains('active')", timeout=15000)
    pg.evaluate("() => { const g = document.getElementById('guideOverlay'); if (g && g.classList.contains('active')) { const c = document.getElementById('guideCloseBtn'); if (c) c.click(); } }")
    pg.wait_for_timeout(300)


def url(site, q=''):
    base = SITES[site]
    return base + '/?nosplash=1&tutorial=0' + (('&' + q) if q else '')


def st(pg):
    return pg.evaluate("() => window.__dbg.state")


def wait_state(pg, s, t=20000):
    pg.wait_for_function(f"() => window.__dbg && window.__dbg.state === '{s}'", timeout=t)


def overlay(pg, oid):
    return pg.evaluate(f"() => {{ const e = document.getElementById('{oid}'); return !!(e && e.classList.contains('active')); }}")


def has(pg, sel):
    return pg.evaluate(f"() => !!document.querySelector({sel!r})")


def visible(pg, sel):
    return pg.evaluate(f"() => {{ const e = document.querySelector({sel!r}); if (!e) return false; const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; }}")


def txt(pg, sel):
    return pg.evaluate(f"() => {{ const e = document.querySelector({sel!r}); return e ? e.textContent.trim() : null; }}")


def click(pg, sel):
    pg.evaluate(f"() => document.querySelector({sel!r}).click()")


def wait_text(pg, sel, needle, timeout=15000):
    pg.wait_for_function(f"() => {{ const e = document.querySelector({sel!r}); return e && e.textContent.includes({needle!r}); }}", timeout=timeout)


def is_lobbyflow(pg):
    return has(pg, '#lfCreateBtn')


def start_single(pg):
    """单人开局：大厅版先点「单人游玩」进选角页，再点开始；老版直接点开始。"""
    if is_lobbyflow(pg) and visible(pg, '#singleBtn'):
        click(pg, '#singleBtn'); pg.wait_for_timeout(400)
    click(pg, '#startBtn')
    pg.wait_for_timeout(500)
    pg.evaluate("() => { const g = document.getElementById('guideOverlay'); if (g && g.classList.contains('active')) { const c = document.getElementById('guideCloseBtn'); if (c) c.click(); } }")
    wait_state(pg, 'playing')


def host_room(pg):
    """建房，返回房号。"""
    if is_lobbyflow(pg):
        click(pg, '#openLobbyBtn'); pg.wait_for_timeout(400); click(pg, '#lfCreateBtn'); pg.wait_for_timeout(400); click(pg, '#startBtn')
    else:
        click(pg, '#openLobbyBtn'); pg.wait_for_timeout(500); click(pg, '#createRoomBtn')
    wait_text(pg, '#netStatusText', '已开启', 20000)
    return txt(pg, '#roomCodeDisplay')


def join_room(pg, code):
    if is_lobbyflow(pg):
        click(pg, '#openLobbyBtn'); pg.wait_for_timeout(400)
        pg.locator('#lfJoinInput').fill(code); click(pg, '#lfJoinBtn'); pg.wait_for_timeout(400); click(pg, '#startBtn')
    else:
        click(pg, '#openLobbyBtn'); pg.wait_for_timeout(500)
        pg.locator('#joinCodeInput').fill(code); click(pg, '#joinRoomBtn')
    wait_text(pg, '#netStatusText', '已加入房间', 20000)


def coop_start(h, g):
    h.wait_for_timeout(1200)
    click(h, '#startCoopBtn')
    wait_state(h, 'playing'); wait_state(g, 'playing')
    h.wait_for_timeout(800)


def god(pg):
    pg.evaluate("() => { const g = window.__dbg.game; if (g && g.player) { g.player.hp = 99999; if (g.stats) g.stats.maxHp = 99999; } }")


def snapseq(pg):
    return pg.evaluate("() => window.__dbg.net.lastSnapSeq || 0")


def shot(pg, path):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    pg.screenshot(path=str(path))


def pair_img(a, b, out, gap=16):
    from PIL import Image
    ia, ib = Image.open(a), Image.open(b)
    o = Image.new('RGB', (ia.width + ib.width + gap, max(ia.height, ib.height)), (20, 20, 20))
    o.paste(ia, (0, 0)); o.paste(ib, (ia.width + gap, 0)); o.save(out)


# —— 波间「走到商人处购物」（ShopNPC，线上 titlefx2 起就有；波次结束后 state 仍是 'playing'）——
END_WAVE_JS = "() => { const g = window.__dbg.game; g.enemies.length = 0; g.waveTime = 0.05; }"


def npc_active(pg):
    return pg.evaluate("() => !!(window.__shopNpc && window.__shopNpc.active)")


def wave(pg):
    return pg.evaluate("() => window.__dbg.game.wave")


def npc_step(pg, can_walk=True):
    """商人营业期间推进一步：界面开着就处理（升级选第 1 张、宝箱拿走、商店点准备）；没开就走过去打开或直接准备。返回做了什么。"""
    return pg.evaluate("""(canWalk) => {
      const act = id => { const e = document.getElementById(id); return !!(e && e.classList.contains('active')); };
      const vis = id => { const e = document.getElementById(id); return !!(e && e.offsetParent !== null && getComputedStyle(e).display !== 'none'); };
      const N = window.__shopNpc; if (!N || !N.active) return 'inactive';
      if (act('levelUpOverlay')) { const c = document.querySelector('#upgradeGrid .upgrade-card'); if (c) { c.click(); return 'levelup'; } }
      if (act('crateOverlay')) { const b = document.getElementById('crateTakeBtn'); if (b) { b.click(); return 'crate'; } }
      const r = document.getElementById('snpReady');
      if (act('shopOverlay')) { if (r && !r.disabled) { r.click(); return 'ready(shop)'; } return 'wait(shop)'; }
      if (canWalk && N.S && !N.S.uiOpen && window.__dbg.net.mode !== 'client' && (window.__dbg.game.pendingLevelUps > 0 || window.__dbg.game.pendingCrates > 0)) {
        const p = window.__dbg.game.player; p.x = N.CFG.x; p.y = N.CFG.y + 40;
        if (vis('snpOpen')) { document.getElementById('snpOpen').click(); return 'open'; }
        return 'walk';
      }
      if (r && !r.disabled) { r.click(); return 'ready'; }
      return 'wait';
    }""", can_walk)


def npc_open_shop(pg):
    """房主 / 单人：瞬移到商人旁 → 走进范围会自动打开界面（或点「打开」按钮）。返回 (是否打开, 界面 id)。"""
    pg.evaluate("() => { const N = window.__shopNpc, p = window.__dbg.game.player; p.x = N.CFG.x; p.y = N.CFG.y + 40; }")
    pg.wait_for_timeout(600)
    q = "() => ['levelUpOverlay', 'crateOverlay', 'shopOverlay'].find(id => document.getElementById(id).classList.contains('active')) || ''"
    ov = pg.evaluate(q)
    if not ov and visible(pg, '#snpOpen'):
        click(pg, '#snpOpen'); pg.wait_for_timeout(500); ov = pg.evaluate(q)
    return bool(ov) and pg.evaluate("() => window.__shopNpc.S.uiOpen"), ov


def npc_finish(pages, target_wave, max_steps=40):
    """所有页面一路处理到下一波开打（各端 state=playing、商人收摊、wave ≥ target）。返回 (ok, path)。"""
    path = []
    for _ in range(max_steps):
        done = all(st(p) == 'playing' and not npc_active(p) and wave(p) >= target_wave for p in pages)
        if done: return True, path
        path.append(tuple(npc_step(p) for p in pages))
        pages[0].wait_for_timeout(600)
    return False, path
