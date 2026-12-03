"""[M1] 联机混版矩阵：新/新、新房主/老客机、老房主/新客机（老 = 线上 titlefx2）。

每组：建房 → 加入 → 开局 → 两端移动 15 秒（客机持续收快照、看得到怪）→ 房主暂停菜单 3 秒（新房主不冻房）
      → 第 1 波结束 → 两端点过升级 / 商店 → 第 2 波开打 → 结算（rctest）→ 两端都到结算页；全程两端 0 pageerror。
用法：python3 tools/m1test/coop_matrix.py
输出：docs/bugfix1_build/coop/coop_matrix.json + shots/
"""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from m1common import *

OUT = ROOT / 'docs' / 'bugfix1_build' / 'coop'; SH = OUT / 'shots'
R = Rec(OUT, 'coop_matrix')


def step_inter(pg):
    s = st(pg)
    if s == 'levelup':
        pg.evaluate("() => { const any = [...document.querySelectorAll('#levelUpOverlay button')].find(x => x.offsetParent && x.id !== 'levelRerollBtn'); if (any) any.click(); }")
    elif s == 'crate':
        click(pg, '#crateTakeBtn')
    elif s == 'shop':
        if visible(pg, '#nextWaveBtn') and not pg.evaluate("() => document.getElementById('nextWaveBtn').disabled"):
            click(pg, '#nextWaveBtn')
    return s


def pair(b, hs, gs):
    tag = f'{hs}H_{gs}G'
    hc, h = mk(b, R, f'{tag}_host', 'm390'); gc, g = mk(b, R, f'{tag}_guest', 'm390')
    try:
        boot(h, url(hs, 'rctest=1')); boot(g, url(gs, 'rctest=1'))
        code = host_room(h); join_room(g, code)
        R.check(f'{tag}: 建房 + 加入同一房间', True, code)
        coop_start(h, g); god(h); god(g)
        s0 = snapseq(g)
        for i, k in enumerate(('KeyD', 'KeyS', 'KeyA', 'KeyW') * 2):
            (h if i % 2 == 0 else g).keyboard.down(k); h.wait_for_timeout(900); (h if i % 2 == 0 else g).keyboard.up(k)
            god(h); god(g)
        s1 = snapseq(g)
        ne = g.evaluate("() => Object.keys(window.__dbg.net.interpEnemies || {}).length")
        R.check(f'{tag}: 客机 7 秒内持续收快照（≥100 帧）、看得到怪', (s1 - s0) >= 100 and ne > 0, {'snaps': s1 - s0, 'guest_enemies': ne})
        shot(h, SH / f'{tag}_host_play.png'); shot(g, SH / f'{tag}_guest_play.png')
        # 房主暂停 3 秒
        h.keyboard.press('Escape'); h.wait_for_timeout(300)
        a = snapseq(g); h.wait_for_timeout(3000); z = snapseq(g)
        hs_state = st(h)
        if hs == 'new':
            R.check(f'{tag}: 新房主暂停只开菜单，客机照常收快照', hs_state == 'playing' and z - a >= 40, {'host_state': hs_state, 'snaps_3s': z - a})
        else:
            R.note(f'{tag}_old_host_pause', {'host_state': hs_state, 'snaps_3s': z - a})
        h.keyboard.press('Escape'); h.wait_for_timeout(500)
        if st(h) == 'paused': click(h, '#resumeBtn'); h.wait_for_timeout(300)
        # 第 1 波结束 → 商人营业 → 两端准备 → 第 2 波
        h.evaluate(END_WAVE_JS)
        h.wait_for_timeout(1800)
        R.check(f'{tag}: 第 1 波结束 → 两端都进入商人营业', npc_active(h) and npc_active(g), {'host': npc_active(h), 'guest': npc_active(g)})
        shot(g, SH / f'{tag}_guest_merchant.png')
        seen = []
        for _ in range(40):
            if st(h) == 'playing' and st(g) == 'playing' and not npc_active(h) and not npc_active(g) and wave(h) >= 2: break
            seen.append((npc_step(h), npc_step(g)))
            h.wait_for_timeout(600)
        hw, gw = wave(h), wave(g)
        R.check(f'{tag}: 两端点「准备好」→ 第 2 波一起开打', st(h) == 'playing' and st(g) == 'playing' and hw >= 2 and not npc_active(g), {'host': [st(h), hw], 'guest': [st(g), gw, npc_active(g)], 'path': seen[:8]})
        h.wait_for_timeout(2500); shot(g, SH / f'{tag}_guest_wave2.png')
        h.evaluate("() => window.__rctest.gameOver(false)"); h.wait_for_timeout(2000)
        R.check(f'{tag}: 结算两端都出现', overlay(h, 'endOverlay') and overlay(g, 'endOverlay'))
        pe = pageerrors(R, f'{tag}_host') + pageerrors(R, f'{tag}_guest')
        R.check(f'{tag}: 两端 0 pageerror', not pe, pe[:5])
    except Exception as e:
        R.check(f'{tag}: 流程异常', False, repr(e)[:500])
    hc.close(); gc.close()


with sync_playwright() as pw:
    b = launch(pw)
    for hs, gs in (('new', 'new'), ('new', 'old'), ('old', 'new')):
        pair(b, hs, gs)
    b.close()
R.save()
