"""[M1] 回归（release_bugfix1 为主；--site before 可对照合并候选）。手机 390 与电脑 1280 两种视口。

覆盖：启动 0 pageerror；大厅首页；单人开局 / 移动 / 暂停继续（单人照旧真暂停）/ 切后台自动暂停（单人照旧）；
      波次结束 → 升级 / 商店 → 下一波；暂停「返回选角界面」；结算（rctest）→「更换土豆特工」回选角；
      选角记忆 lastsel（换角色 + 难度 → 刷新后恢复）；结算待领取文案「回到大厅」；
      建房 → 房号 4 位 → 「详细选角」（edit）→ 回房间 → 退出房间；邀请链接 ?room=；错误房号提示；
      城市榜 / 特工任务面板开关；?bugfix1=0 总开关；__bugfix1 状态。
用法：python3 tools/m1test/regress_m1.py [--site new|before]
输出：docs/bugfix1_build/regress/regress_<site>.json + shots/
"""
import sys, json, pathlib, argparse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from m1common import *

ap = argparse.ArgumentParser(); ap.add_argument('--site', default='new'); a = ap.parse_args()
SITE = a.site
OUT = ROOT / 'docs' / 'bugfix1_build' / 'regress'; SH = OUT / 'shots'
R = Rec(OUT, f'regress_{SITE}')


def close_guide(pg):
    pg.evaluate("() => { const g = document.getElementById('guideOverlay'); if (g && g.classList.contains('active')) { const c = document.getElementById('guideCloseBtn'); if (c) c.click(); } }")


def pass_intermission(pg, max_steps=12):
    """升级 / 宝箱 / 商店一路点过去，直到下一波开打。"""
    for _ in range(max_steps):
        s = st(pg)
        if s == 'playing': return True
        if s == 'levelup':
            pg.evaluate("() => { const b = document.querySelector('#levelUpOverlay .upgrade-option, #levelUpOverlay button.card, #levelUpOverlay .lvl-opt, #levelUpOverlay [data-idx], #levelUpOverlay .choice'); if (b) b.click(); else { const any = [...document.querySelectorAll('#levelUpOverlay button')].find(x => x.offsetParent && x.id !== 'levelRerollBtn'); if (any) any.click(); } }")
        elif s == 'crate':
            click(pg, '#crateTakeBtn')
        elif s == 'shop':
            click(pg, '#nextWaveBtn')
        pg.wait_for_timeout(700)
    return st(pg) == 'playing'


def run_vp(b, vp):
    tag = f'{SITE}_{vp}'
    ctx, pg = mk(b, R, tag, vp)
    boot(pg, url(SITE, 'rctest=1'))
    lf = is_lobbyflow(pg)
    R.check(f'{vp}: 启动到大厅首页', overlay(pg, 'titleOverlay') and (visible(pg, '#singleBtn') if lf else visible(pg, '#startBtn')))
    if SITE == 'new':
        bf = pg.evaluate("() => window.__bugfix1 && { on: window.__bugfix1.on, dt: window.__bugfix1.dt, BV: window.__bugfix1.BV }")
        R.check(f'{vp}: __bugfix1 已加载且默认全开', bool(bf and bf['on'] and bf['dt']), bf)
    shot(pg, SH / f'{tag}_01_home.png')
    # —— 单人开局 ——
    start_single(pg); god(pg)
    for k in ('KeyD', 'KeyS', 'KeyA', 'KeyW'):
        pg.keyboard.down(k); pg.wait_for_timeout(450); pg.keyboard.up(k)
    R.check(f'{vp}: 单人开局并移动', st(pg) == 'playing')
    shot(pg, SH / f'{tag}_02_wave1.png')
    # 单人暂停（照旧真暂停）
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    w0 = pg.evaluate("() => window.__dbg.game.waveTime"); pg.wait_for_timeout(800); w1 = pg.evaluate("() => window.__dbg.game.waveTime")
    R.check(f'{vp}: 单人暂停 → state=paused、菜单打开、倒计时停', st(pg) == 'paused' and overlay(pg, 'pauseOverlay') and w0 == w1, {'state': st(pg), 'w': [w0, w1]})
    shot(pg, SH / f'{tag}_03_pause.png')
    q = txt(pg, '#quitBtn')
    R.check(f'{vp}: 单人暂停按钮文案「返回选角界面」', q and '返回选角界面' in q, q)
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    R.check(f'{vp}: 单人继续', st(pg) == 'playing' and not overlay(pg, 'pauseOverlay'))
    # 单人切后台照旧自动暂停
    pg.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
    s_hidden = st(pg)
    pg.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => false }); }")
    R.check(f'{vp}: 单人切后台照旧自动暂停', s_hidden == 'paused', s_hidden)
    if s_hidden == 'paused': click(pg, '#resumeBtn'); pg.wait_for_timeout(300)
    # 波次结束 → 商人营业（走过去购物）→ 准备 → 第 2 波
    pg.evaluate(END_WAVE_JS)
    pg.wait_for_timeout(1800)
    npc = npc_active(pg)
    R.check(f'{vp}: 第 1 波结束 → 商人营业（state 仍 playing）', npc and st(pg) == 'playing', {'npc': npc, 'state': st(pg)})
    shot(pg, SH / f'{tag}_04_merchant.png')
    opened, ov = npc_open_shop(pg)
    R.check(f'{vp}: 走到商人旁 →「打开」→ 升级 / 宝箱 / 商店界面', opened and ov in ('levelUpOverlay', 'crateOverlay', 'shopOverlay'), {'open_btn': opened, 'overlay': ov})
    shot(pg, SH / f'{tag}_05_shop.png')
    ok, path = npc_finish([pg], 2)
    R.check(f'{vp}: 选完 →「准备好，开波」→ 第 2 波', ok and wave(pg) == 2, {'state': st(pg), 'wave': wave(pg), 'path': path[:8]})
    # 暂停 → 返回选角界面
    pg.keyboard.press('Escape'); pg.wait_for_timeout(300); click(pg, '#quitBtn'); pg.wait_for_timeout(800)
    view = pg.evaluate("() => document.getElementById('titleOverlay').dataset.view || ''")
    R.check(f'{vp}: 暂停「返回选角界面」→ 选角页', st(pg) == 'title' and (view == 'select' or not lf), {'state': st(pg), 'view': view})
    # 结算 → 更换土豆特工
    start_single(pg); god(pg); pg.wait_for_timeout(500)
    pg.evaluate("() => window.__rctest.gameOver(false)"); pg.wait_for_timeout(1500)
    R.check(f'{vp}: 结算页出现', overlay(pg, 'endOverlay'))
    shot(pg, SH / f'{tag}_05_end.png')
    bt = txt(pg, '#backTitleBtn')
    R.check(f'{vp}: 单人结算按钮「更换土豆特工」', bt and '更换土豆特工' in bt, bt)
    click(pg, '#backTitleBtn'); pg.wait_for_timeout(800)
    R.check(f'{vp}: 结算「更换土豆特工」→ 选角页', st(pg) == 'title')
    # 文案「回到大厅」（结算待领取提示）
    html_has = pg.evaluate("async () => { const t = await (await fetch(location.pathname, { cache: 'no-store' })).text(); return { lobby: t.includes('回到大厅，在「特工任务」里领取'), old: t.includes('回到选角界面，在「特工任务」里领取') }; }")
    if lf: R.check(f'{vp}: 待领取提示文案为「回到大厅…」（旧文案已无）', html_has['lobby'] and not html_has['old'], html_has)
    # —— 选角记忆 ——
    if lf:
        if not pg.evaluate("() => document.getElementById('titleOverlay').dataset.view === 'select'"):
            click(pg, '#singleBtn'); pg.wait_for_timeout(300)
        pick = pg.evaluate("""() => { const cards = [...document.querySelectorAll('.char-card:not(.cb1-locked)')]; const c = cards.find(x => !x.classList.contains('selected')); if (c) c.click();
            const d = document.querySelector('#diffRow .diff-btn[data-diff="1"]'); if (d && getComputedStyle(document.getElementById('diffRow')).display !== 'none') d.click();
            return { n: cards.length }; }""")
        before = pg.evaluate("() => window.__lastsel")
        click(pg, '#startBtn'); pg.wait_for_timeout(600)
        wait_state(pg, 'playing')
        saved = pg.evaluate("() => window.__lastsel.saved")
        boot(pg, url(SITE, 'rctest=1'))
        after = pg.evaluate("() => window.__lastsel")
        R.check(f'{vp}: 选角记忆：开局时写入，刷新后恢复同一角色和难度', saved and after['boot'] == 'applied' and after['cid'] == saved['cid'] and after['diff'] == saved['diff'] and saved['cid'] == before['cid'], {'before': before, 'saved': saved, 'after': after})
    # —— 建房 / 详细选角 / 退出 ——
    if lf:
        code = host_room(pg)
        R.check(f'{vp}: 建房 → 房号 4 位、房间页', bool(code and len(code) == 4 and code.isdigit()) and overlay(pg, 'lobbyOverlay'), code)
        shot(pg, SH / f'{tag}_06_room.png')
        click(pg, '#lfEditBtn'); pg.wait_for_timeout(500)
        k = pg.evaluate("() => window.__lobbyflow.ui.intent.kind")
        pg.evaluate("() => { const c = [...document.querySelectorAll('.char-card:not(.cb1-locked)')].find(x => !x.classList.contains('selected')); if (c) c.click(); }")
        click(pg, '#startBtn'); pg.wait_for_timeout(800)
        R.check(f'{vp}: 房间「详细选角」→ 选角页 → 确认回房间', k == 'edit' and overlay(pg, 'lobbyOverlay'), {'intent': k})
        click(pg, '#leaveRoomBtn'); pg.wait_for_timeout(800)
        R.check(f'{vp}: 退出房间（无队友不确认）→ 联机半屏', pg.evaluate("() => window.__dbg.net.mode") == 'solo', pg.evaluate("() => ({ mode: window.__dbg.net.mode, sheet: document.getElementById('titleOverlay').dataset.sheet })"))
        # 错误房号
        pg.evaluate("() => { const ji = document.getElementById('lfJoinInput'); if (ji) ji.value = '12'; }")
        if not pg.evaluate("() => document.getElementById('titleOverlay').dataset.sheet === 'mode'"):
            click(pg, '#openLobbyBtn'); pg.wait_for_timeout(300); pg.evaluate("() => { document.getElementById('lfJoinInput').value = '12'; }")
        click(pg, '#lfJoinBtn'); pg.wait_for_timeout(300)
        toast = pg.evaluate("() => { const t = document.getElementById('toast'); return t ? t.textContent : ''; }")
        R.check(f'{vp}: 房号不足 4 位提示', '4 位' in (toast or ''), toast)
        click(pg, '#lfModeCloseBtn'); pg.wait_for_timeout(300)
    # —— 城市榜 / 任务面板 ——
    if has(pg, '#lbEntry'):
        if lf and pg.evaluate("() => document.getElementById('titleOverlay').dataset.view !== 'home'"):
            pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        click(pg, '#lbEntry'); pg.wait_for_timeout(800)
        on = pg.evaluate("() => { const o = document.getElementById('lbOverlay'); return !!(o && (o.classList.contains('on') || o.classList.contains('active'))); }")
        shot(pg, SH / f'{tag}_07_lb.png')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(500)
        off = pg.evaluate("() => { const o = document.getElementById('lbOverlay'); return !(o && (o.classList.contains('on') || o.classList.contains('active'))); }")
        R.check(f'{vp}: 城市榜打开 / Esc 关闭', on and off, {'on': on, 'off': off})
    if has(pg, '#cb1TaskBtn'):
        click(pg, '#cb1TaskBtn'); pg.wait_for_timeout(600)
        on = pg.evaluate("() => { const o = document.getElementById('cb1TaskOv'); return !!(o && o.classList.contains('on')); }")
        pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
        off = pg.evaluate("() => { const o = document.getElementById('cb1TaskOv'); return !(o && o.classList.contains('on')); }")
        R.check(f'{vp}: 特工任务面板打开 / Esc 关闭', on and off, {'on': on, 'off': off})
    pe = pageerrors(R, tag)
    R.check(f'{vp}: 全程 0 pageerror', not pe, pe[:5])
    ce = [e for e in R.errors.get(tag, []) if e.startswith('console.error')]
    R.note(f'{vp}_console_errors', ce[:10])
    ctx.close()


def invite_and_switch(b):
    if SITE != 'new': return
    # 邀请链接 ?room=1234 → 加入意图（不真的连）
    ctx, pg = mk(b, R, 'invite', 'm390')
    boot(pg, url(SITE, 'room=4321'))
    k = pg.evaluate("() => ({ kind: window.__lobbyflow.ui.intent.kind, code: window.__lobbyflow.ui.intent.code, sheet: document.getElementById('titleOverlay').dataset.sheet, input: (document.getElementById('lfJoinInput') || {}).value })")
    R.check('邀请链接 ?room=4321 → 加入意图 / 房号带入', k['kind'] == 'join' or k['input'] == '4321' or k['code'] == '4321', k)
    shot(pg, SH / 'invite_room.png')
    R.check('邀请链接: 0 pageerror', not pageerrors(R, 'invite'))
    ctx.close()
    # ?bugfix1=0 总开关
    ctx, pg = mk(b, R, 'off', 'm390', fps_cap=True)
    boot(pg, url(SITE, 'bugfix1=0'))
    o = pg.evaluate("() => ({ on: window.__bugfix1.on, dt: window.__bugfix1.dt, coop: window.__bugfix1.coop, hold: window.__bugfix1.hold, mix: window.__bugfix1.mix, soul: window.__bugfix1.soul, fb: window.__bulletart.widFromOld('#fb923c', 5) })")
    R.check('?bugfix1=0：全部开关关闭、F5 猜测表回到原样', not any([o['on'], o['dt'], o['coop'], o['hold'], o['mix'], o['soul']]) and o['fb'] == 'shotgun', o)
    start_single(pg); god(pg)
    pg.evaluate("() => { window.__fpsCap = 12; }"); pg.wait_for_timeout(1500)
    s = pg.evaluate("() => window.__bugfix1.st.sliced")
    R.check('?bugfix1=0：12fps 下不切片（F1 关）', s == 0, s)
    R.check('?bugfix1=0: 0 pageerror', not pageerrors(R, 'off'))
    ctx.close()
    ctx, pg = mk(b, R, 'dtoff', 'm390', fps_cap=True)
    boot(pg, url(SITE, 'dtfix=0'))
    o = pg.evaluate("() => ({ on: window.__bugfix1.on, dt: window.__bugfix1.dt })")
    R.check('?dtfix=0：只关 F1，其它照开', o['on'] and not o['dt'], o)
    ctx.close()


with sync_playwright() as pw:
    b = launch(pw)
    for vp in ('m390', 'd1280'):
        try: run_vp(b, vp)
        except Exception as e: R.check(f'{vp}: 流程异常', False, repr(e)[:500])
    try: invite_and_switch(b)
    except Exception as e: R.check('邀请 / 开关: 流程异常', False, repr(e)[:500])
    b.close()
R.save()
