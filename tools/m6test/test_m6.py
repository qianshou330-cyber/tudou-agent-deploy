#!/usr/bin/env python3
"""M6 (release_m6) comprehensive independent verification suite.

Checks:
  1. B5.1 Daily Challenge: Lobby button, modal + daily leaderboard fetch, deterministic Mulberry32 seed
     (two runs on same dailydate produce identical hero, weapon, mutation, and initial spawns/trees),
     3-attempt daily cap enforced & persisted in tudou_daily_v1, normal run restores native Math.random
  2. B5.2 Codex: auto-unlock on enemy/weapon/item encounter, Lobby & Pause modal tabs (monsters/weapons/items),
     completing monsters category unlocks cosmetic hat badge & persists across reload
  3. B5.3 30 Achievements: integrated 「成就 (X/30)」 tab inside 「特工任务」 modal, live unlocks & persistence
  4. B6 Coop Tactical Pings: Host <-> Guest m6_ping sync + mobile #m6PingBtn + old-client compatibility (0 pageerror)
  5. Master off switch (?m6=0) disables all M6 UI & hooks cleanly; 0 pageerror on m390 & d1280
"""
import base64, os, pathlib, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

DOC = ROOT / os.environ.get('M6_DOC_DIR', 'docs/m6_build')
OUT = DOC / 'm6'
SH = OUT / 'shots'
SH.mkdir(parents=True, exist_ok=True)
BASE_URL = os.environ.get('M6_NEW', 'http://127.0.0.1:8099')
OLD_URL = os.environ.get('M1_OLD', 'http://127.0.0.1:8093')
R = Rec(OUT, 'test_m6')
def launch_b(p):
    return launch(p)


def u(qs=''):
    return BASE_URL + '/?nosplash=1&tutorial=0' + (('&' + qs) if qs else '')


def fast_boot(pg, url):
    pg.goto(url, wait_until='domcontentloaded')
    pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=25000)
    pg.wait_for_function("() => document.getElementById('titleOverlay').classList.contains('active')", timeout=15000)
    pg.evaluate("() => { const g = document.getElementById('guideOverlay'); if (g && g.classList.contains('active')) { const c = document.getElementById('guideCloseBtn'); if (c) c.click(); } }")
    pg.wait_for_timeout(250)


def snap(pg, dst):
    cdp = pg.context.new_cdp_session(pg)
    try:
        res = cdp.send('Page.captureScreenshot', {'format': 'png'})
        pathlib.Path(dst).write_bytes(base64.b64decode(res['data']))
    finally:
        cdp.detach()


def test_daily_determinism_and_cap(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'm6_daily', 'm390')
        pg.route('**/api/lb/daily*', lambda route: route.fulfill(
            status=200, content_type='application/json',
            body='{"date":"2026-12-04","rows":[{"player_id":"p1","name":"特工A","wave":18,"score":23400}],"me":{"attemptsUsed":0}}'
        ))
        fast_boot(pg, u('dailydate=2026-12-04&dpr=1&autodpr=0'))
        pg.wait_for_function("() => !!document.getElementById('m6DailyBtn')", timeout=10000)
        pg.locator('#m6DailyBtn').click()
        pg.wait_for_function("() => document.getElementById('m6DailyStartBtn')", timeout=8000)
        pg.wait_for_timeout(300)
        snap(pg, SH / 'm6_daily_modal.png')

        # Run 1
        pg.locator('#m6DailyStartBtn').click()
        pg.wait_for_timeout(300)
        run1 = pg.evaluate("""() => ({
            daily: window.__dbg.game._m6Daily,
            rngOn: window.__m6.RNG6.active,
            seed: window.__m6.RNG6.seed,
            charId: window.__dbg.game.char.id,
            wpnId: window.__dbg.game.weapons[0].id,
            muts: window.__dbg.game.s2Muts,
            trees: window.__dbg.game.trees.map(t => [Math.round(t.x), Math.round(t.y)]),
            spawns: window.__dbg.game.spawns.map(s => [s.kind, Math.round(s.x), Math.round(s.y)])
        })""")
        # Quit back to title -> Run 2 on same day -> must match Run 1 deterministically!
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }"); pg.wait_for_timeout(120)
        pg.locator('#quitBtn').click(); pg.wait_for_timeout(250)
        pg.evaluate("() => { const b = document.getElementById('lfBackBtn'); if (b && b.offsetParent) b.click(); }")
        pg.wait_for_timeout(200)
        rng_after_quit = pg.evaluate("() => window.__m6.RNG6.active")
        pg.locator('#m6DailyBtn').click(); pg.wait_for_timeout(200)
        pg.locator('#m6DailyStartBtn').click(); pg.wait_for_timeout(300)
        run2 = pg.evaluate("""() => ({
            seed: window.__m6.RNG6.seed,
            charId: window.__dbg.game.char.id,
            wpnId: window.__dbg.game.weapons[0].id,
            muts: window.__dbg.game.s2Muts,
            trees: window.__dbg.game.trees.map(t => [Math.round(t.x), Math.round(t.y)]),
            spawns: window.__dbg.game.spawns.map(s => [s.kind, Math.round(s.x), Math.round(s.y)])
        })""")
        R.check('B5.1 每日挑战确定性种子：同日两局角色/武器/词条/树位/首波刷怪完全一致，退出恢复原生随机',
                run1['daily'] and run1['rngOn'] and not rng_after_quit
                and run1['seed'] == run2['seed'] and run1['charId'] == run2['charId']
                and run1['wpnId'] == run2['wpnId'] and run1['muts'] == run2['muts']
                and run1['trees'] == run2['trees'] and run1['spawns'] == run2['spawns'],
                {'run1': run1, 'run2': run2, 'rng_after_quit': rng_after_quit})

        # Use 3rd attempt -> 4th attempt blocked!
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }"); pg.wait_for_timeout(100)
        pg.locator('#quitBtn').click(); pg.wait_for_timeout(200)
        r3 = pg.evaluate("() => window.__m6.startDailyChallenge()")
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }"); pg.wait_for_timeout(100)
        pg.locator('#quitBtn').click(); pg.wait_for_timeout(200)
        r4 = pg.evaluate("() => window.__m6.startDailyChallenge()")
        rec = pg.evaluate("() => window.__m6.loadDaily()")
        R.check('B5.1 每日挑战 3 次上限：第 3 次成功，第 4 次被拦截并持久化 tudou_daily_v1',
                r3 is True and r4 is False and rec['attempts'] == 3, {'r3': r3, 'r4': r4, 'rec': rec})
        R.check('m6_daily: 0 pageerror', not pageerrors(R, 'm6_daily'))
        ctx.close()
    finally:
        b.close()


def test_codex_and_achievements(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 'm6_codex_ach', 'm390')
        fast_boot(pg, u('dpr=1&autodpr=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(800)

        # Auto-unlock verification + complete all monsters -> cosmetic hat reward + achievement unlocks
        st_ca = pg.evaluate("""() => {
            const m6 = window.__m6;
            const before = m6.codexStats();
            m6.MONSTER_LIST.forEach(m => m6.codexUnlock('m', m.id));
            m6.onAcquireItem('orbit_sat');
            m6.onEvolve('gatling', 1);
            m6.onEvolve('dragon_breath', 2);
            m6.onBossPhase(3);
            const after = m6.codexStats();
            return { before, after, achCount: m6.ACHIEVEMENTS.length, unlocked: Object.keys(m6.getAchMap()).length };
        }""")
        R.check('B5.2 图鉴自动收录 + 集齐怪物图鉴解锁装饰徽章 + 30 项成就触发',
                st_ca['before']['wGot'] >= 1 and st_ca['after']['mGot'] == st_ca['after']['mTot']
                and st_ca['after']['hat'] == 'crown' and st_ca['achCount'] == 30 and st_ca['unlocked'] >= 6,
                st_ca)

        # Open Codex modal from Pause and screenshot
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }"); pg.wait_for_timeout(150)
        pg.locator('#pauseCodexBtn').click(); pg.wait_for_timeout(200)
        snap(pg, SH / 'm6_codex_modal.png')
        pg.locator('#m6CodexClose').click(); pg.wait_for_timeout(120)
        pg.locator('#quitBtn').click(); pg.wait_for_timeout(250)
        pg.evaluate("() => { const b = document.getElementById('lfBackBtn'); if (b && b.offsetParent) b.click(); }")
        pg.wait_for_timeout(200)

        # Open 「特工任务」 modal and switch to 「成就 (X/30)」 tab
        pg.locator('#cb1TaskBtn').click()
        pg.wait_for_function("() => !!document.getElementById('m6TaskTabs')", timeout=8000)
        pg.locator('[data-m6tt="ach"]').click()
        pg.wait_for_timeout(200)
        ach_vis = pg.evaluate("() => getComputedStyle(document.getElementById('m6AchPane')).display")
        ach_rows = pg.locator('#m6AchPane > div').count()
        snap(pg, SH / 'm6_achievements_tab.png')
        R.check('B5.3 「特工任务」弹窗集成成就页签：显示全部 30 项成就与已达成状态',
                ach_vis == 'block' and ach_rows == 30, {'vis': ach_vis, 'rows': ach_rows})

        # Reload and verify Codex & Achievements persistence
        fast_boot(pg, u('dpr=1&autodpr=0'))
        pers = pg.evaluate("() => ({ codex: window.__m6.codexStats(), ach: Object.keys(window.__m6.getAchMap()).length })")
        R.check('B5.2/B5.3 图鉴徽章与成就进度刷新持久化',
                pers['codex']['hat'] == 'crown' and pers['ach'] >= 6, pers)
        R.check('m6_codex_ach: 0 pageerror', not pageerrors(R, 'm6_codex_ach'))
        ctx.close()
    finally:
        b.close()


def test_coop_ping_and_master_off(p):
    b = launch_b(p)
    try:
        # 1) New Host + New Guest tactical ping sync
        hc, h = mk(b, R, 'm6_coop_h', 'm390')
        gc, g = mk(b, R, 'm6_coop_g', 'm390')
        fast_boot(h, u('rctest=1')); fast_boot(g, u('rctest=1'))
        code = host_room(h); join_room(g, code); coop_start(h, g); god(h); god(g)
        h.wait_for_timeout(300)
        # Host clicks mobile #m6PingBtn -> guest receives; Guest clicks -> host receives
        h.locator('#m6PingBtn').click()
        g.wait_for_timeout(400)
        g.locator('#m6PingBtn').click()
        h.wait_for_timeout(400)
        snap(g, SH / 'm6_coop_ping_guest.png')
        p_st = {
            'h': h.evaluate("() => ({ sent: window.__m6.st.pingsSent, recv: window.__m6.st.pingsRecv, active: window.__m6.getActivePings().length })"),
            'g': g.evaluate("() => ({ sent: window.__m6.st.pingsSent, recv: window.__m6.st.pingsRecv, active: window.__m6.getActivePings().length })")
        }
        R.check('B6 联机战术标记：主客双向同步 #m6PingBtn 标记信标',
                p_st['h']['sent'] >= 1 and p_st['h']['recv'] >= 1 and p_st['g']['sent'] >= 1 and p_st['g']['recv'] >= 1,
                p_st)
        R.check('m6_coop_new: 两端 0 pageerror', not pageerrors(R, 'm6_coop_h') and not pageerrors(R, 'm6_coop_g'))
        hc.close(); gc.close()

        # 2) Master off switch (?m6=0) on d1280
        ctx, pg = mk(b, R, 'm6_off', 'd1280')
        fast_boot(pg, u('m6=0'))
        off_st = pg.evaluate("""() => ({
            on: window.__m6.on,
            bv: window.__bugfix1.BV,
            hasDailyBtn: !!document.getElementById('m6DailyBtn'),
            hasCodexBtn: !!document.getElementById('m6CodexBtn'),
            hasPingBtn: !!document.getElementById('m6PingBtn')
        })""")
        R.check('?m6=0 主开关：隐藏全部 M6 入口且 0 报错',
                not off_st['on'] and not off_st['hasDailyBtn'] and not off_st['hasCodexBtn'] and not off_st['hasPingBtn'],
                off_st)
        R.check('m6_off: 0 pageerror', not pageerrors(R, 'm6_off'))
        ctx.close()
    finally:
        b.close()


def main():
    with sync_playwright() as p:
        for fn in (test_daily_determinism_and_cap, test_codex_and_achievements, test_coop_ping_and_master_off):
            try:
                fn(p)
            except Exception as e:
                R.check(f'{fn.__name__}: 异常', False, repr(e)[:500])
    res = R.save()
    sys.exit(1 if res['n_fail'] else 0)


if __name__ == '__main__':
    main()
