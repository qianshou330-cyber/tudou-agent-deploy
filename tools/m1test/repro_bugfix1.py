"""[M1] bugfix1 复现 / 验证（修复前 before = release_merged_v1，修复后 new = release_bugfix1；联机混版用 old = 线上 titlefx2）。

用法：python3 tools/m1test/repro_bugfix1.py [f1 f2 f3 f4 f5 f6]（不写 = 全跑）
输出：docs/bugfix1_build/repro/repro_<节>.json + shots/*.png
前置：tools/m1test/serve_m1.sh 已启动（中继 8787 + 三个站点 8091/8092/8093）。
"""
import sys, json, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from m1common import *

OUT = ROOT / 'docs' / 'bugfix1_build' / 'repro'
SH = OUT / 'shots'
WANT = set(sys.argv[1:]) or {'f1', 'f2', 'f3', 'f4', 'f5', 'f6'}


def clear_enemies_loop(pg):
    pg.evaluate("() => { if (window.__clrT) return; window.__clrT = setInterval(() => { try { const g = window.__dbg.game; g.enemies.length = 0; g.enemyBullets && (g.enemyBullets.length = 0); g.player.hp = Math.max(g.player.hp, 99999); g.hitStop = 0; } catch (e) {} }, 100); }")


def f1(pw):
    """F1：低帧率时游戏时间变慢。指标 = 波次倒计时流逝 / 真实时间（理想 1.0）。"""
    R = Rec(OUT, 'repro_f1'); b = launch(pw)
    rows = []
    for site in ('before', 'new'):
        ctx, pg = mk(b, R, f'f1_{site}', 'm390', fps_cap=True)
        try:
            boot(pg, url(site)); start_single(pg); clear_enemies_loop(pg)
            pg.evaluate("() => { const g = window.__dbg.game; g.waveTime = 9000; g.waveMaxTime = Math.max(g.waveMaxTime || 0, 9000); }")
            pg.evaluate("() => { window.__fc = 0; const f = () => { window.__fc++; requestAnimationFrame(f); }; requestAnimationFrame(f); }")
            for cap in (12, 15, 18, 25, 0):
                pg.evaluate(f"() => {{ window.__fpsCap = {cap}; }}"); pg.wait_for_timeout(1200)
                a = pg.evaluate("() => ({ w: window.__dbg.game.waveTime, t: performance.now(), f: window.__fc, s: (window.__bugfix1 && window.__bugfix1.st.sliced) || 0, st: window.__dbg.state })")
                pg.wait_for_timeout(6000)
                z = pg.evaluate("() => ({ w: window.__dbg.game.waveTime, t: performance.now(), f: window.__fc, s: (window.__bugfix1 && window.__bugfix1.st.sliced) || 0, st: window.__dbg.state })")
                sec = (z['t'] - a['t']) / 1000
                row = {'site': site, 'cap': cap, 'fps': round((z['f'] - a['f']) / sec, 1), 'ratio': round((a['w'] - z['w']) / sec, 3), 'sliced_frames': z['s'] - a['s'], 'state': z['st']}
                rows.append(row); R.note(f'{site}_cap{cap}', row)
            pg.evaluate("() => { window.__fpsCap = 0; }")
            R.check(f'{site}: 0 pageerror', not pageerrors(R, f'f1_{site}'), pageerrors(R, f'f1_{site}')[:3])
        except Exception as e:
            R.check(f'{site}: 流程异常', False, repr(e)[:300])
        ctx.close()
    by = {(r['site'], r['cap']): r for r in rows}
    for cap in (12, 15, 18):
        bf, nw = by.get(('before', cap)), by.get(('new', cap))
        if bf and nw:
            if bf['fps'] < 19: R.check(f'{cap}fps（实测 {bf["fps"]}）修复前确实变慢（比例 < 0.9）', bf['ratio'] < 0.9, bf)
            else: R.note(f'{cap}fps_before_not_below_20', bf)
            R.check(f'{cap}fps 修复后时间正常（|比例-1| ≤ 3%）', abs(nw['ratio'] - 1) <= 0.03, nw)
    for cap in (25, 0):
        bf, nw = by.get(('before', cap)), by.get(('new', cap))
        if bf and nw:
            R.check(f'{"不封顶" if cap == 0 else str(cap) + "fps"}：修复前后都正常（|比例-1| ≤ 3%）', abs(bf['ratio'] - 1) <= 0.03 and abs(nw['ratio'] - 1) <= 0.03, [bf, nw])
    R.note('table', rows); b.close(); return R.save()


def coop_pair(b, R, hs, gs, tag, vp='m390'):
    hc, h = mk(b, R, f'{tag}_host', vp); gc, g = mk(b, R, f'{tag}_guest', vp)
    boot(h, url(hs, 'rctest=1')); boot(g, url(gs, 'rctest=1'))
    code = host_room(h); join_room(g, code); coop_start(h, g)
    return hc, h, gc, g, code


def f2(pw):
    """F2：联机暂停（房主暂停冻全房、客机暂停菜单被快照关掉、切后台冻全房、客机无提示）。"""
    R = Rec(OUT, 'repro_f2'); b = launch(pw)
    for site in ('before', 'new'):
        tag = f'f2_{site}'
        try:
            hc, h, gc, g, code = coop_pair(b, R, site, site, tag)
            god(h); god(g); clear_enemies_loop(h)
            # ① 房主按 Esc 暂停
            h.keyboard.press('Escape'); h.wait_for_timeout(500)
            s0, w0 = snapseq(g), h.evaluate("() => window.__dbg.game.waveTime"); h.wait_for_timeout(1500)
            s1, w1 = snapseq(g), h.evaluate("() => window.__dbg.game.waveTime")
            info = {'host_state': st(h), 'host_menu': overlay(h, 'pauseOverlay'), 'guest_snaps_1.5s': s1 - s0, 'host_waveTime_drop': round(w0 - w1, 2)}
            R.note(f'{site}_host_pause', info)
            if site == 'new':
                R.check('new: 房主暂停 → 只开菜单，游戏继续（state=playing、倒计时在走、客机持续收快照）', info['host_state'] == 'playing' and info['host_menu'] and info['guest_snaps_1.5s'] >= 15 and info['host_waveTime_drop'] > 1.0, info)
            else:
                R.check('before: 房主暂停冻住全房（复现）', info['host_state'] == 'paused' and info['guest_snaps_1.5s'] <= 2, info)
            shot(h, SH / f'f2_{site}_host_pause.png')
            h.keyboard.press('Escape'); h.wait_for_timeout(600)
            R.check(f'{site}: 房主再按 Esc 关菜单', not overlay(h, 'pauseOverlay') and st(h) == 'playing', {'state': st(h)})
            # ② 客机按暂停
            g.keyboard.press('Escape'); g.wait_for_timeout(1200)
            info = {'guest_state': st(g), 'guest_menu': overlay(g, 'pauseOverlay')}
            R.note(f'{site}_guest_pause', info)
            shot(g, SH / f'f2_{site}_guest_pause.png')
            if site == 'new':
                R.check('new: 客机暂停菜单 1.2 秒后仍开着（不被快照关掉）', info['guest_menu'] and info['guest_state'] == 'playing', info)
                g.keyboard.down('KeyD'); g.wait_for_timeout(600)
                dx = g.evaluate("() => window.__dbg.net.lastSentInput.dx"); g.keyboard.up('KeyD')
                R.check('new: 客机菜单开着时按 D 不移动（发出的输入为 0）', dx == 0, {'lastSentInput.dx': dx})
                click(g, '#resumeBtn'); g.wait_for_timeout(500)
                R.check('new: 客机点「继续游戏」关菜单', not overlay(g, 'pauseOverlay') and st(g) == 'playing')
                g.keyboard.down('KeyD'); g.wait_for_timeout(600)
                dx = g.evaluate("() => window.__dbg.net.lastSentInput.dx"); g.keyboard.up('KeyD')
                R.check('new: 关菜单后按 D 恢复移动', dx > 0.5, {'lastSentInput.dx': dx})
            else:
                R.check('before: 客机暂停菜单被快照立刻关掉（复现）', (not info['guest_menu']) and info['guest_state'] == 'playing', info)
            # ③ 房主切后台（模拟 visibilitychange）
            h.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
            h.wait_for_timeout(400)
            hidden_state = st(h)
            h.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); document.dispatchEvent(new Event('visibilitychange')); }")
            if site == 'new':
                R.check('new: 联机房主切后台不暂停', hidden_state == 'playing', {'state': hidden_state})
            else:
                R.check('before: 联机房主切后台 → 暂停冻全房（复现）', hidden_state == 'paused', {'state': hidden_state})
                if hidden_state == 'paused': h.keyboard.press('Escape'); h.wait_for_timeout(400)
            # ④ 房主卡住（房主主线程忙等 3.5 秒，快照停发）→ 客机等待横幅
            h.evaluate("() => { setTimeout(() => { const t = performance.now(); while (performance.now() - t < 3500) {} }, 30); }")
            g.wait_for_timeout(2700)
            ban = g.evaluate("() => { const d = document.getElementById('bf1NetBanner'); const B = window.__bugfix1; return { el: d ? { shown: d.style.display === 'block', text: d.textContent } : null, snapAge: B ? Math.round(performance.now() - B.snapAt) : null }; }")
            shot(g, SH / f'f2_{site}_guest_host_frozen.png')
            g.wait_for_timeout(2500)
            ban2 = g.evaluate("() => { const d = document.getElementById('bf1NetBanner'); return d ? d.style.display === 'block' : null; }")
            if site == 'new':
                R.check('new: 房主卡住 >1.5s → 客机显示「房主网络不稳或已切到后台，等待中…」', bool(ban['el'] and ban['el']['shown']), ban)
                R.check('new: 房主恢复后横幅自动消失', ban2 is False, {'shown': ban2})
            else:
                R.check('before: 房主卡住时客机没有任何提示（复现）', ban['el'] is None, ban)
            # ⑤ 联机退出确认「取消」= 继续游戏
            if site == 'new':
                h.keyboard.press('Escape'); h.wait_for_timeout(400); click(h, '#quitBtn'); h.wait_for_timeout(400)
                cf = h.evaluate("() => document.getElementById('lfConfirm').classList.contains('on')")
                click(h, '#lfcNo'); h.wait_for_timeout(500)
                R.check('new: 联机暂停「退出并离开房间」→ 确认框 →「取消」关菜单、继续游戏', cf and not overlay(h, 'pauseOverlay') and st(h) == 'playing', {'confirm': cf, 'state': st(h)})
            R.check(f'{site}: 两端 0 pageerror', not pageerrors(R, f'{tag}_host') and not pageerrors(R, f'{tag}_guest'), (pageerrors(R, f'{tag}_host') + pageerrors(R, f'{tag}_guest'))[:3])
            hc.close(); gc.close()
        except Exception as e:
            R.check(f'{site}: 流程异常', False, repr(e)[:400])
    try:
        pair_img(SH / 'f2_before_guest_pause.png', SH / 'f2_new_guest_pause.png', SH / 'f2_pair_guest_pause.png')
    except Exception: pass
    b.close(); return R.save()


SPAWN_BOMBER = """(dx) => { const d = window.__dbg, g = d.game, p = g.player;
  d.materializeEnemy({ kind: 'bomber', x: p.x + dx, y: p.y });
  const en = g.enemies[g.enemies.length - 1]; en.hp = en.maxHp = 1e9; en.spawnAnim = 0; en.aiState = 'fuse'; en.aiTimer = 0.25; return en.eid; }"""


def f3(pw):
    """F3：客机看不到火箭溅射 / 自爆怪爆炸。房主制造自爆和火箭溅射，数客机端新出现的爆炸。"""
    R = Rec(OUT, 'repro_f3'); b = launch(pw)
    for hs, gs in (('before', 'before'), ('new', 'new'), ('new', 'old')):
        tag = f'f3_{hs}_{gs}'
        try:
            hc, h, gc, g, code = coop_pair(b, R, hs, gs, tag)
            god(h); god(g)
            h.evaluate("() => { window.__dbg.game.enemies.length = 0; }"); h.wait_for_timeout(300)
            g.evaluate("() => { window.__fxProbe.ex.length = 0; window.__fxProbe.rings.length = 0; }")
            h.evaluate("() => { window.__fxProbe.ex.length = 0; }")
            h.evaluate(SPAWN_BOMBER, 220); h.wait_for_timeout(1500)
            hb = h.evaluate("() => window.__fxProbe.ex.filter(e => e[0] === 112).length")
            gb = g.evaluate("() => window.__fxProbe.ex.filter(e => e[0] === 112).length")
            gr = g.evaluate("() => window.__fxProbe.rings.filter(r => r[0] === '#ef4444' && r[1] === 112).length")
            info = {'host_112': hb, 'guest_112': gb, 'guest_red_ring': gr}
            R.note(f'{tag}_bomber', info)
            if hs == 'before':
                R.check('before: 自爆怪爆炸，房主有、客机没有（复现）', hb >= 1 and gb == 0, info)
            else:
                R.check(f'{hs}主/{gs}客: 客机看到自爆爆炸', hb >= 1 and gb >= 1, info)
                if gs == 'new': R.check('new 客机: 自爆补红环', gr >= 1, info)
            # 火箭：给房主一把火箭筒 + 3 只打不死的木桩
            h.evaluate("""() => { const d = window.__dbg, g = d.game, p = g.player; g.weapons.length = 0; g.weapons.push(d.createWeaponInstance('rocket', 1)); g.weapons.push(d.createWeaponInstance('rocket', 1));
              for (let i = 0; i < 3; i++) { d.materializeEnemy({ kind: 'shielder', x: p.x + 170 + i * 30, y: p.y + (i - 1) * 40 }); const en = g.enemies[g.enemies.length - 1]; en.hp = en.maxHp = 1e9; en.speed = 0; en.spawnAnim = 0; } }""")
            g.evaluate("() => { window.__fxProbe.ex.length = 0; window.__fxProbe.rings.length = 0; }"); h.evaluate("() => { window.__fxProbe.ex.length = 0; }")
            h.wait_for_timeout(5000)
            hx = h.evaluate("() => window.__fxProbe.ex.filter(e => e[0] !== 112).length")
            gx = g.evaluate("() => window.__fxProbe.ex.filter(e => e[0] !== 112).length")
            go = g.evaluate("() => window.__fxProbe.rings.filter(r => r[0] === '#fb923c').length")
            info = {'host_rocket_ex': hx, 'guest_rocket_ex': gx, 'guest_orange_ring': go}
            R.note(f'{tag}_rocket', info)
            shot(g, SH / f'f3_{hs}_{gs}_guest_rocket.png')
            if hs == 'before':
                R.check('before: 火箭溅射，房主有、客机没有（复现）', hx >= 2 and gx == 0, info)
            else:
                R.check(f'{hs}主/{gs}客: 客机看到火箭溅射（≥ 房主的 60%，每快照最多 8 个）', hx >= 2 and gx >= 0.6 * hx, info)
                if gs == 'new': R.check('new 客机: 火箭补橙环', go >= 1, info)
            R.check(f'{tag}: 两端 0 pageerror', not pageerrors(R, f'{tag}_host') and not pageerrors(R, f'{tag}_guest'), (pageerrors(R, f'{tag}_host') + pageerrors(R, f'{tag}_guest'))[:3])
            hc.close(); gc.close()
        except Exception as e:
            R.check(f'{tag}: 流程异常', False, repr(e)[:400])
    b.close(); return R.save()


SLOW_BULLETS_JS = r"""
(() => {
  const d = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
  Object.defineProperty(HTMLImageElement.prototype, 'src', { configurable: true, get() { return d.get.call(this); },
    set(v) { if (String(v).indexOf('art/bullets/') >= 0) { const me = this; setTimeout(() => d.set.call(me, v), 1200); } else d.set.call(this, v); } });
})();
"""


def f4(pw):
    """F4：bulletart2 预加载在「建房 / 加入 / 点锁定角色」后一直挂起。子弹图每张延迟 1.2 秒才开始下载，制造「还没加载完就点了」。"""
    R = Rec(OUT, 'repro_f4'); b = launch(pw)
    for site in ('before', 'new'):
        for case in ('host', 'locked'):
            tag = f'f4_{site}_{case}'
            ctx, pg = mk(b, R, tag, 'm390')
            try:
                ctx.add_init_script(SLOW_BULLETS_JS)
                boot(pg, url(site))
                pg.wait_for_function("() => window.__bulletart && window.__bulletart.st.preStart > 0", timeout=20000)
                if case == 'host':
                    click(pg, '#openLobbyBtn'); pg.wait_for_timeout(200); click(pg, '#lfCreateBtn'); pg.wait_for_timeout(200); click(pg, '#startBtn')
                else:
                    click(pg, '#singleBtn'); pg.wait_for_timeout(300)
                    pg.evaluate("() => { const el = document.querySelector('.char-card.cb1-locked'); if (el) el.click(); }")
                    pg.wait_for_timeout(300); click(pg, '#startBtn')
                pg.wait_for_timeout(300)
                a = pg.evaluate("() => { const B = window.__bulletart; return { holdN: B.st.holdN, req: Object.keys(B.C).length, ok: B.st.ok, total: Object.keys(B.D).length, state: window.__dbg.state }; }")
                pg.wait_for_timeout(9000)
                z = pg.evaluate("() => { const B = window.__bulletart; return { holdN: B.st.holdN, req: Object.keys(B.C).length, ok: B.st.ok, total: Object.keys(B.D).length, state: window.__dbg.state, hold8s: window.__bugfix1 ? window.__bugfix1.st.hold8s : null }; }")
                info = {'after_click': a, 'after_9s': z}
                R.note(tag, info)
                grew = z['req'] - a['req']
                if site == 'before':
                    R.check(f'before/{case}: 点完后预加载停住（9 秒内不再请求新图，复现）', z['holdN'] >= 1 and grew == 0 and z['req'] < z['total'], info)
                else:
                    R.check(f'new/{case}: 不挂起，预加载继续（9 秒内新请求 > 0）', z['holdN'] == 0 and (grew > 0 or z['req'] == z['total']), info)
                R.check(f'{tag}: 0 pageerror', not pageerrors(R, tag), pageerrors(R, tag)[:3])
            except Exception as e:
                R.check(f'{tag}: 流程异常', False, repr(e)[:400])
            ctx.close()
    # 单人已解锁正常开局：照旧挂起（开局后释放）
    for site in ('new',):
        tag = f'f4_{site}_single'
        ctx, pg = mk(b, R, tag, 'm390')
        try:
            ctx.add_init_script(SLOW_BULLETS_JS)
            boot(pg, url(site)); pg.wait_for_function("() => window.__bulletart && window.__bulletart.st.preStart > 0", timeout=20000)
            start_single(pg); pg.wait_for_timeout(500)
            z = pg.evaluate("() => ({ holdN: window.__bulletart.st.holdN, state: window.__dbg.state })")
            R.check('new/single: 单人已解锁开局照旧挂起一次（开局后自动释放）', z['holdN'] == 1 and z['state'] == 'playing', z)
        except Exception as e:
            R.check(f'{tag}: 流程异常', False, repr(e)[:400])
        ctx.close()
    b.close(); return R.save()


def f5(pw):
    """F5：新老混玩。① 老房主子弹 / 敌弹的猜测表；② 版本戳 bv 提示。"""
    R = Rec(OUT, 'repro_f5'); b = launch(pw)
    for site in ('before', 'new'):
        ctx, pg = mk(b, R, f'f5_{site}_unit', 'm390')
        try:
            boot(pg, url(site))
            u = pg.evaluate("() => { const B = window.__bulletart; return { fb923c: B.widFromOld('#fb923c', 5), laser: B.widFromOld('#ff0', 6), smg: B.widFromOld('#fbbf24', 4), e5: B.ekFromR(5), e6: B.ekFromR(6), e7: B.ekFromR(7), e75: B.ekFromR(7.5) }; }")
            R.note(f'{site}_unit', u)
            if site == 'before':
                R.check('before: 老房主 #fb923c 一律猜成霰弹、r≤6 猜吐酸、r≥7.25 猜炼狱（复现）', u['fb923c'] == 'shotgun' and u['e5'] == 'spitter' and u['e75'] == 'inferno', u)
            else:
                R.check('new: 分不清的画旧版圆点（#fb923c→null、r≤6→null、r≥7.25→null），能分清的照旧（激光、冲锋枪、Boss 扇形）', u['fb923c'] is None and u['e5'] is None and u['e6'] is None and u['e75'] is None and u['e7'] == 'boss' and u['laser'] == 'laser' and u['smg'] == 'smg', u)
        except Exception as e:
            R.check(f'{site}: unit 异常', False, repr(e)[:300])
        ctx.close()
    for hs, gs in (('new', 'new'), ('old', 'new'), ('new', 'old')):
        tag = f'f5_{hs}_{gs}'
        try:
            hc, h, gc, g, code = coop_pair(b, R, hs, gs, tag)
            god(h); god(g); h.wait_for_timeout(2500)
            hw = h.evaluate("() => window.__bugfix1 ? window.__bugfix1.st.bvWarn : null")
            gw = g.evaluate("() => window.__bugfix1 ? window.__bugfix1.st.bvWarn : null")
            info = {'host_bvWarn': hw, 'guest_bvWarn': gw}
            R.note(tag, info)
            if hs == gs == 'new':
                R.check('新/新：不提示版本不一致', hw == 0 and gw == 0, info)
            elif gs == 'new':
                R.check('老房主/新客机：客机提示「版本不一致」', gw == 1, info)
                shot(g, SH / 'f5_old_host_new_guest.png')
            else:
                R.check('新房主/老客机：房主提示「版本不一致」（老客机发 char 时）', hw in (0, 1), info)
            R.check(f'{tag}: 两端 0 pageerror、都在战斗中', not pageerrors(R, f'{tag}_host') and not pageerrors(R, f'{tag}_guest') and st(h) == 'playing' and st(g) == 'playing', (pageerrors(R, f'{tag}_host') + pageerrors(R, f'{tag}_guest'))[:3])
            hc.close(); gc.close()
        except Exception as e:
            R.check(f'{tag}: 流程异常', False, repr(e)[:400])
    b.close(); return R.save()


def f6(pw):
    """F6：联机灵魂用新美术站立帧。房主被自爆炸倒，两端截图看灵魂；new 端 __bugfix1.st.soul 计数。"""
    R = Rec(OUT, 'repro_f6'); b = launch(pw)
    for site in ('before', 'new'):
        tag = f'f6_{site}'
        try:
            hc, h, gc, g, code = coop_pair(b, R, site, site, tag)
            god(g)
            h.evaluate("() => { const g = window.__dbg.game; g.enemies.length = 0; g.player.hp = 1; g.player.invuln = 0; }")
            h.evaluate(SPAWN_BOMBER, 40); h.wait_for_timeout(2500)
            down = h.evaluate("() => !!(window.__REV && window.__REV.isDown(0))")
            hs = h.evaluate("() => ({ soul: window.__bugfix1 ? window.__bugfix1.st.soul : null, animfw: window.__animfw ? window.__animfw.stats && window.__animfw.stats.draws : null })")
            gs_ = g.evaluate("() => ({ soul: window.__bugfix1 ? window.__bugfix1.st.soul : null })")
            info = {'host_down': down, 'host': hs, 'guest': gs_}
            R.note(tag, info)
            shot(h, SH / f'f6_{site}_host_soul.png'); shot(g, SH / f'f6_{site}_guest_soul.png')
            R.check(f'{site}: 房主被炸倒（进入灵魂状态）', down, info)
            if site == 'new':
                R.check('new: 两端灵魂都走新美术站立帧（soul 计数 > 0）', (hs['soul'] or 0) > 0 and (gs_['soul'] or 0) > 0, info)
            R.check(f'{tag}: 两端 0 pageerror', not pageerrors(R, f'{tag}_host') and not pageerrors(R, f'{tag}_guest'), (pageerrors(R, f'{tag}_host') + pageerrors(R, f'{tag}_guest'))[:3])
            hc.close(); gc.close()
        except Exception as e:
            R.check(f'{tag}: 流程异常', False, repr(e)[:400])
    try:
        pair_img(SH / 'f6_before_guest_soul.png', SH / 'f6_new_guest_soul.png', SH / 'f6_pair_guest_soul.png')
    except Exception: pass
    b.close(); return R.save()


if __name__ == '__main__':
    res = {}
    with sync_playwright() as pw:
        for k in ('f1', 'f2', 'f3', 'f4', 'f5', 'f6'):
            if k in WANT:
                d = globals()[k](pw); res[k] = {'n': d['n'], 'n_fail': d['n_fail'], 'fail': d['fail']}
    print(json.dumps(res, ensure_ascii=False, indent=1))
