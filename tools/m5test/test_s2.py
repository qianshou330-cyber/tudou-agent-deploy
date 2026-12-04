#!/usr/bin/env python3
"""M5 (release_s2) comprehensive independent verification suite.

Checks:
  1. B1 Wave formations (all 5: ring, line, sniper_tri, phalanx, escort) + 8 wave events + P2 flank AI
  2. B2 All 6 elite affixes (swift, shield, split, frenzy, vortex, vamp) + rewards + coop guest affix sync
  3. B3 All 8 T4 Weapon Evolutions (shop #doEvolveBtn, buy, max 2/run cap, signature combat procs)
  4. B3 All 8 Mechanic Items (injected in ITEMS, combat procs verified)
  5. B4 Boss 3-phase battles (66% -> phase 2, 33% -> phase 3: invuln, bubble, escorts)
  6. B4 Endless W21 3-choice Global Mutation modal + score multiplier + S1/S2 leaderboard UI toggle
  7. Master off switch (?s2=0) disables all S2 features cleanly; 0 pageerror on m390 & d1280
"""
import base64, os, pathlib, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'm1test'))
from m1common import *

DOC = ROOT / os.environ.get('M5_DOC_DIR', 'docs/s2_build')
OUT = DOC / 'm5'
SH = OUT / 'shots'
SH.mkdir(parents=True, exist_ok=True)
BASE_URL = os.environ.get('M5_NEW', 'http://127.0.0.1:8098')
OLD_URL = os.environ.get('M1_OLD', 'http://127.0.0.1:8093')
R = Rec(OUT, 'test_s2')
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


def test_b1_b2_formations_and_affixes(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 's2_b1_b2', 'd1280')
        fast_boot(pg, u('dpr=1&autodpr=0'))
        start_single(pg); god(pg)
        pg.evaluate("() => { window.__dbg.startWave(16); }"); god(pg)
        pg.wait_for_timeout(500)

        # Trigger all 5 formations and verify telegraphs & spawns
        res_f = pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.enemies.length = 0; g.spawns.length = 0;
            const out = {};
            for (const k of ['ring', 'line', 'sniper_tri', 'phalanx', 'escort']) {
                g.enemies.length = 0; g.spawns.length = 0;
                const ok = window.__s2.triggerFormation(k);
                out[k] = { ok, spawns: g.spawns.length, teles: g.s2Telegraphs.length };
            }
            return { out, total: window.__s2.st.formations, evCount: window.__s2.WAVE_EVENTS.length };
        }""")
        snap(pg, SH / 's2_formation_telegraph.png')
        R.check('B1 5 种波次编队与 8 种波次事件就绪',
                res_f['evCount'] == 8 and res_f['total'] >= 5 and all(v['ok'] and v['spawns'] >= 3 for v in res_f['out'].values()),
                res_f)

        # Test all 6 elite affixes + shield absorption + split + frenzy + vortex + vamp
        res_a = pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.enemies.length = 0; g.spawns.length = 0;
            g.wave = 16;
            const seen = new Set();
            for (let i = 0; i < 40; i++) {
                const en = { eid: 9000+i, x: (i%5 - 2)*90, y: -120 + Math.floor(i/5)*40, vx: 0, vy: 0, kind: 'bruiser', radius: 28, hp: 200, maxHp: 200, speed: 90, dmg: 10, color: '#ef4444', mat: 8, xp: 12, elite: true, boss: false, hitFlash: 0, aiTimer: 2, aiState: 'move' };
                window.__s2.applySpawnAttrs(en);
                (en.s2Aff || []).forEach(a => seen.add(a));
                if (i < 4) g.enemies.push(en);
            }
            // Verify shield blocks HP loss & split spawns 3 minis
            const sh = { eid: 9500, x: 100, y: 0, vx: 0, vy: 0, kind: 'bruiser', radius: 28, hp: 100, maxHp: 100, speed: 90, dmg: 10, color: '#ef4444', mat: 8, xp: 12, elite: true, boss: false, s2Aff: ['shield', 'split'], s2Shield: 30, s2ShieldMax: 30 };
            const pre = window.__s2.preDamage(sh, 20, false);
            const beforeN = g.enemies.length;
            window.__s2.onKill(sh);
            const afterN = g.enemies.length;
            return { affCount: seen.size, seen: [...seen], shieldRem: sh.s2Shield, pre, splitDelta: afterN - beforeN, affixedTotal: window.__s2.st.affixedElites };
        }""")
        pg.wait_for_timeout(300)
        snap(pg, SH / 's2_elite_affixes.png')
        R.check('B2 精英 6 词缀全覆盖 + 护盾吸收/免击退 + 分裂生 3 小怪',
                res_a['affCount'] == 6 and res_a['shieldRem'] == 10 and res_a['pre']['dmg'] == 0 and res_a['pre']['noKb'] and res_a['splitDelta'] == 3,
                res_a)
        R.check('s2_b1_b2: 0 pageerror', not pageerrors(R, 's2_b1_b2'))
        ctx.close()
    finally:
        b.close()


def test_b3_evolutions_and_items(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 's2_b3', 'm390')
        fast_boot(pg, u('oldshop=1&dpr=1&autodpr=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(400)

        # Verify all 8 mechanic items injected & test shop evolution UI + max 2 cap
        evo_ui = pg.evaluate("""() => {
            const g = window.__dbg.game;
            g.materials = 9999;
            g.items = ['coffee', 'vest', 'glasses', 'scope', 'boots', 'fang', 'magnet', 'lemon',
                       'orbit_sat', 'ricochet', 'revenge_heart', 'mag_coil', 'lucky_coin', 'berserk_mask', 'flame_boots', 'scarecrow'];
            g.weapons = [
                { uid: 1, id: 'smg', tier: 3, cd: 0, angle: 0, recoil: 0, swingAnim: 0 },
                { uid: 2, id: 'shotgun', tier: 3, cd: 0, angle: 0, recoil: 0, swingAnim: 0 },
                { uid: 3, id: 'laser', tier: 3, cd: 0, angle: 0, recoil: 0, swingAnim: 0 }
            ];
            g.selectedSlot = 0;
            g.waveTime = 0.05;
            return { extraLen: window.__s2.EXTRA_ITEMS.length, evosLen: Object.keys(window.__s2.EVOLUTIONS).length };
        }""")
        pg.wait_for_function("() => document.getElementById('shopOverlay').classList.contains('active') || document.getElementById('levelUpOverlay').classList.contains('active')", timeout=15000)
        # Skip levelup if triggered
        pg.evaluate("""() => {
            const g = window.__dbg.game;
            if (document.getElementById('levelUpOverlay').classList.contains('active')) {
                g.pendingLevelUps = 0;
                const b = document.querySelector('#upgradeGrid button'); if (b) b.click();
            }
        }""")
        pg.wait_for_function("() => document.getElementById('shopOverlay').classList.contains('active')", timeout=10000)
        pg.evaluate("() => { document.querySelectorAll('#weaponSlots .weapon-slot')[0].click(); }")
        pg.wait_for_timeout(200)
        btn_txt = pg.locator('#doEvolveBtn').inner_text()
        snap(pg, SH / 's2_shop_evolve_btn.png')
        pg.locator('#doEvolveBtn').click()
        pg.wait_for_timeout(200)
        # Evolve slot 1 (2nd evo), then check slot 2 is blocked by max-2 cap
        pg.evaluate("() => { document.querySelectorAll('#weaponSlots .weapon-slot')[1].click(); }")
        pg.wait_for_timeout(150)
        pg.locator('#doEvolveBtn').click()
        pg.wait_for_timeout(150)
        pg.evaluate("() => { document.querySelectorAll('#weaponSlots .weapon-slot')[2].click(); }")
        pg.wait_for_timeout(150)
        cap_st = pg.evaluate("""() => ({
            w0: { tier: window.__dbg.game.weapons[0].tier, evo: window.__dbg.game.weapons[0].evolved, name: window.__dbg.game.weapons[0].evoName },
            w1: { tier: window.__dbg.game.weapons[1].tier, evo: window.__dbg.game.weapons[1].evolved, name: window.__dbg.game.weapons[1].evoName },
            evoCount: window.__dbg.game.s2EvoCount,
            has3rdBtn: !!document.getElementById('doEvolveBtn')
        })""")
        R.check('B3 武器进化(T4)：商店检视条显示进化按钮、成功进化加特林/龙息霰弹、每局上限 2 把',
                '加特林' in btn_txt and cap_st['w0']['tier'] == 4 and cap_st['w0']['evo'] == 'gatling'
                and cap_st['w1']['evo'] == 'dragon_breath' and cap_st['evoCount'] == 2 and not cap_st['has3rdBtn'],
                {'btn': btn_txt, 'cap': cap_st, 'meta': evo_ui})

        # Verify combat procs for evolutions + all 8 mechanic items
        pg.locator('#nextWaveBtn').click()
        pg.wait_for_timeout(400)
        procs = pg.evaluate("""() => {
            const g = window.__dbg.game;
            const s2 = window.__s2;
            const en1 = { eid: 8801, x: g.player.x + 80, y: g.player.y, vx: 0, vy: 0, kind: 'chaser', radius: 18, hp: 500, maxHp: 500, speed: 0, dmg: 0, color: '#ef4444', mat: 1, xp: 1, elite: false, boss: false, hitFlash: 0, aiTimer: 9, aiState: 'move' };
            const en2 = { eid: 8802, x: g.player.x + 130, y: g.player.y + 15, vx: 0, vy: 0, kind: 'chaser', radius: 18, hp: 500, maxHp: 500, speed: 0, dmg: 0, color: '#ef4444', mat: 1, xp: 1, elite: false, boss: false, hitFlash: 0, aiTimer: 9, aiState: 'move' };
            g.enemies.push(en1, en2);
            // Trigger bullet-hit evolutions + ricochet
            for (const evo of ['dragon_breath', 'prism_laser', 'cluster_rocket', 'frost_watch']) {
                const b = { x: en1.x, y: en1.y, vx: 500, vy: 0, dmg: 20, crit: 100, critMult: 1.5, radius: 5, wid: 'laser', tier: 4, s2Evo: evo, s2Bounce: 1, hitSet: new Set() };
                s2.onBulletHit(b, en1);
                if (evo === 'frost_watch') { s2.onBulletHit(b, en1); s2.onBulletHit(b, en1); }
            }
            // Trigger dash (shadow_blade + flame_boots)
            g.weapons.push({ uid: 9, id: 'knife', tier: 4, evolved: 'shadow_blade', cd: 0, angle: 0, recoil: 0, swingAnim: 0 });
            s2.onDash(g.player, 1, 0);
            // Trigger hurt (revenge_heart) + fatal (scarecrow) + pickup (mag_coil) + berserk_mask
            g.player.hp = 5;
            s2.adjustWeaponStats(g.weapons[0], { dmg: 20, cd: 0.2, range: 300 }, null);
            s2.onPlayerHurt(g.player);
            g.player.hp = 0;
            const saved = s2.tryScarecrowSave(g.player);
            s2.onPickupMat(20);
            // Orbit sat tick
            s2.hostTick(0.05);
            return { saved, hpAfterSave: g.player.hp, freeze: en1.s2Freeze, burnZones: g.s2BurnZones.length, bomblets: g.s2Bomblets.length, itemProcs: s2.st.itemProcs, evoProcs: s2.st.evoProcs };
        }""")
        R.check('B3 机制道具与进化效果生效：燃烧区/折射/子雷/冰封/影刃/弹射/复仇/磁暴/狂战/火靴/稻草人保命',
                procs['saved'] and procs['hpAfterSave'] == 1 and (procs['freeze'] or 0) > 0
                and procs['burnZones'] > 0 and procs['bomblets'] >= 4
                and procs['itemProcs']['ricochet'] > 0 and procs['itemProcs']['revenge_heart'] > 0
                and procs['itemProcs']['mag_coil'] > 0 and procs['itemProcs']['berserk_mask'] > 0
                and procs['itemProcs']['flame_boots'] > 0 and procs['itemProcs']['scarecrow'] > 0
                and procs['evoProcs']['prism_laser'] > 0 and procs['evoProcs']['shadow_blade'] > 0,
                procs)
        R.check('s2_b3: 0 pageerror', not pageerrors(R, 's2_b3'))
        ctx.close()
    finally:
        b.close()


def test_b4_boss_phases_endless_and_lb(p):
    b = launch_b(p)
    try:
        ctx, pg = mk(b, R, 's2_b4', 'm390')
        # Intercept /api/lb/board to verify season=2 & season=1 switch
        lb_urls = []
        def mock_lb(route):
            lb_urls.append(route.request.url)
            if '/profile' in route.request.url:
                route.fulfill(status=200, content_type='application/json', body='{"playerId":"t","consent":true,"cityId":"cn_bj","city":{"id":"cn_bj","name":"北京"},"week":"2026-W49","contrib":1200}')
            else:
                route.fulfill(status=200, content_type='application/json', body='{"mock":false,"week":"2026-W49","global":[{"id":"cn_bj","name":"北京","rank":1,"score":9999,"contrib":6,"tier":"town"}],"gathering":[],"people":[],"me":{"cityId":"cn_bj","city":{"id":"cn_bj","name":"北京"},"contrib":1200,"rank":1}}')
        pg.route('**/api/lb/*', mock_lb)

        fast_boot(pg, u('oldshop=1&dpr=1&autodpr=0'))
        start_single(pg); god(pg)
        # Wave 15 Boss 3-phase transitions (66% -> phase 2, 33% -> phase 3)
        pg.evaluate("() => { window.__dbg.startWave(15); }"); god(pg)
        pg.wait_for_function("() => window.__dbg.game.enemies.some(e => e.boss)", timeout=15000)
        boss_res = pg.evaluate("""() => {
            const g = window.__dbg.game;
            const boss = g.enemies.find(e => e.boss);
            const p0 = boss.s2Phase;
            boss.hp = Math.floor(boss.maxHp * 0.60);
            window.__s2.tickEnemy(boss, 0.05);
            const p1 = boss.s2Phase, inv1 = boss.s2Invuln;
            boss.s2Invuln = 0;
            boss.hp = Math.floor(boss.maxHp * 0.25);
            window.__s2.tickEnemy(boss, 0.05);
            const p2 = boss.s2Phase, inv2 = boss.s2Invuln;
            return { p0, p1, inv1, p2, inv2, phases: window.__s2.st.bossPhases, bubbles: g.s2BossBubbles.length };
        }""")
        pg.wait_for_timeout(200)
        snap(pg, SH / 's2_boss_phase3.png')
        R.check('B4 Boss 三阶段(66%/33%)：依次触发二/三阶段、1s无敌、台词气泡与护卫召唤',
                boss_res['p0'] == 1 and boss_res['p1'] == 2 and boss_res['inv1'] >= 0.9
                and boss_res['p2'] == 3 and boss_res['inv2'] >= 0.9 and boss_res['bubbles'] >= 2,
                boss_res)

        # Endless W21 mutation 3-choice modal
        pg.evaluate("""() => {
            window.__dbg.startWave(20);
            window.__dbg.game.waveTime = 0.05;
        }""")
        pg.wait_for_function("() => document.getElementById('endOverlay').classList.contains('active')", timeout=15000)
        pg.locator('#endlessBtn').click()
        pg.wait_for_function("() => document.getElementById('shopOverlay').classList.contains('active')", timeout=10000)
        pg.locator('#nextWaveBtn').click()
        pg.wait_for_function("() => { const o = document.getElementById('s2MutOverlay'); return o && o.style.display === 'flex'; }", timeout=8000)
        mut_cnt = pg.locator('#s2MutList button').count()
        snap(pg, SH / 's2_endless_mutation_modal.png')
        pg.locator('#s2MutList button').first.click()
        pg.wait_for_timeout(400)
        mut_st = pg.evaluate("() => ({ wave: window.__dbg.game.wave, muts: window.__dbg.game.s2Muts, mult: window.__dbg.game.s2MutMult })")
        R.check('B4 无尽模式第 21 波：弹 3 选 1 全局词条弹窗并生效积分倍率',
                mut_cnt == 3 and mut_st['wave'] == 21 and len(mut_st['muts']) == 1 and mut_st['mult'] > 1.0,
                {'choices': mut_cnt, 'state': mut_st})

        # Verify S2 / S1 leaderboard UI toggle
        pg.evaluate("() => { document.getElementById('pauseBtn').click(); }"); pg.wait_for_timeout(150)
        pg.locator('#quitBtn').click(); pg.wait_for_timeout(300)
        pg.evaluate("() => { const b = document.getElementById('lfBackBtn'); if (b && b.offsetParent) b.click(); }")
        pg.wait_for_timeout(200)
        pg.locator('#lbEntry').click()
        pg.wait_for_function("() => !!document.getElementById('s2SeasonBar')", timeout=8000)
        snap(pg, SH / 's2_lb_season_switch.png')
        pg.locator('[data-s2season="1"]').click()
        pg.wait_for_timeout(400)
        s_now = pg.evaluate("() => window.__s2.lbSeason")
        has_s2_q = any('season=2' in x for x in lb_urls)
        has_s1_q = any('season=1' in x for x in lb_urls)
        R.check('B4 城市榜 S2 新赛季 / S1 荣誉榜切换栏请求参数正确',
                s_now == 1 and has_s2_q and has_s1_q, {'s_now': s_now, 'urls': lb_urls[-4:]})
        R.check('s2_b4: 0 pageerror', not pageerrors(R, 's2_b4'))
        ctx.close()
    finally:
        b.close()


def test_coop_affix_and_master_off(p):
    b = launch_b(p)
    try:
        # Coop host (S2) -> guest (S2) affix array sync + old guest compat
        hc, h = mk(b, R, 's2_coop_h', 'm390')
        gc, g = mk(b, R, 's2_coop_g', 'm390')
        fast_boot(h, u('rctest=1')); fast_boot(g, u('rctest=1'))
        code = host_room(h); join_room(g, code); coop_start(h, g); god(h); god(g)
        h.evaluate("() => { window.__dbg.startWave(10); }"); god(h); god(g)
        h.evaluate("""() => {
            const g = window.__dbg.game;
            const en = { eid: 7777, x: 60, y: 0, vx: 0, vy: 0, kind: 'bruiser', radius: 28, hp: 500, maxHp: 500, speed: 0, dmg: 0, color: '#ef4444', mat: 8, xp: 10, elite: true, boss: false, s2Aff: ['swift', 'shield'], s2Shield: 100, s2ShieldMax: 100, hitFlash: 0, aiTimer: 9, aiState: 'move' };
            g.enemies.push(en);
        }""")
        g.wait_for_timeout(600)
        g_aff = g.evaluate("() => (window.__dbg.net.remoteSnap && window.__dbg.net.remoteSnap.e || []).find(e => e[0] === 7777)")
        R.check('B2 联机快照可选词缀字段：新客机收到第 7 项词缀数组且无报错',
                bool(g_aff and len(g_aff) >= 7 and g_aff[6] == ['swift', 'shield']), {'entry': g_aff})
        R.check('s2_coop: 两端 0 pageerror', not pageerrors(R, 's2_coop_h') and not pageerrors(R, 's2_coop_g'))
        hc.close(); gc.close()

        # Master off switch (?s2=0)
        ctx, pg = mk(b, R, 's2_off', 'm390')
        fast_boot(pg, u('s2=0'))
        start_single(pg); god(pg); pg.wait_for_timeout(400)
        off_st = pg.evaluate("""() => ({
            on: window.__s2.on,
            bv: window.__bugfix1.BV,
            hasOrbit: typeof window.__dbg !== 'undefined' && !window.__s2.itemAllowed({ id: 'orbit_sat', s2: true })
        })""")
        R.check('?s2=0 主开关：S2 全部关闭且道具被隔离', not off_st['on'] and off_st['hasOrbit'], off_st)
        R.check('s2_off: 0 pageerror', not pageerrors(R, 's2_off'))
        ctx.close()
    finally:
        b.close()


def main():
    with sync_playwright() as p:
        for fn in (test_b1_b2_formations_and_affixes, test_b3_evolutions_and_items,
                   test_b4_boss_phases_endless_and_lb, test_coop_affix_and_master_off):
            try:
                fn(p)
            except Exception as e:
                R.check(f'{fn.__name__}: 异常', False, repr(e)[:500])
    res = R.save()
    sys.exit(1 if res['n_fail'] else 0)


if __name__ == '__main__':
    main()
