#!/usr/bin/env python3
"""[CNY1] 2027 丁未羊年新春主题 + 新春商店 + 福气铜钱 + 武器外观 + D38 联机/排行榜装饰专项复测。
产出全套实机 JPG 截图至 <out>/shots/（供牵手验收）。
"""
import argparse, datetime, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8206/')
ap.add_argument('--out', default='docs/v21_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
shots = out / 'shots'
shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'cny1_test')


def bj_ms(y, m, d, h=12):
    dt = datetime.datetime(y, m, d, h, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
    return int(dt.timestamp() * 1000)


with sync_playwright() as p:
    b = launch(p)

    # ===== 1. 手机 390 视口：瑞雪迎春 / 红火新春 / 除夕烟花 / 延展 / 结束 / 老玩家补发 / 商店购买试穿 / 战斗与商人 =====
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    # 种入 3 条已解锁老成就测试一次性补发（+60 铜钱）
    ctx.add_init_script("""
      localStorage.setItem('tudou_agent_guide_seen_v1','1');
      localStorage.setItem('tudou_pn_seen','9.9.9');
      if (!localStorage.getItem('_cny_test_seeded')) {
        localStorage.setItem('_cny_test_seeded','1');
        localStorage.setItem('tudou_ach_v1', JSON.stringify({ unlocked: { first_blood: 1, wave5: 1, rich100: 1 } }));
      }
    """)
    pg = ctx.new_page()
    errs, bad_http = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    pg.on('response', lambda r: bad_http.append((r.status, r.url)) if r.status >= 400 and '/api/lb' not in r.url and '/__perf' not in r.url else None)

    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.wait_for_function("() => window.__cny1 && window.__cny1.lobbyAtlasReady", timeout=10000)
    pg.wait_for_timeout(450)

    # T1: 老玩家成就一次性补发 + 瑞雪迎春期（2026-12-10）
    t1 = pg.evaluate(f"""() => {{
      window.__CNY1_NOW = {bj_ms(2026, 12, 10, 12)};
      window.__THEME1_NOW = {bj_ms(2026, 12, 10, 12)};
      window.__theme1.apply();
      const rb = document.getElementById('theme1Ribbon');
      const btn = document.getElementById('cnyShopBtn');
      const sb = document.getElementById('singleBtn');
      const l1 = document.getElementById('cnyLanternL');
      const pc = document.getElementById('cnyPapercut');
      const emb = document.querySelector('#titleOverlay .hero-emblem');
      return {{
        phase: window.__cny1.phase,
        attr: document.documentElement.getAttribute('data-cny'),
        coins: window.__cny1.coins,
        ribbon: rb ? rb.textContent : '',
        lanternOk: !!(l1 && l1.src && l1.src.startsWith('data:image/png')),
        papercutOk: !!(pc && pc.src && pc.src.startsWith('data:image/png')),
        emblemOk: !!(emb && emb.src && emb.src.startsWith('data:image/png')),
        btnBelowSingle: !!(btn && sb && btn.getBoundingClientRect().top >= sb.getBoundingClientRect().bottom - 2),
        themeTicks: window.__theme1.ticks
      }};
    }}""")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(shots / 'cny1_warm_m390.jpg'), type='jpeg', quality=86)
    R.check('瑞雪迎春大厅（12/10）：倒计时丝带/灯笼/窗花/羊角徽标/按钮排位/老玩家+60铜钱补发',
            t1['phase'] == 'warm' and t1['attr'] == 'warm' and t1['coins'] == 60
            and '瑞雪迎春' in t1['ribbon'] and '除夕' in t1['ribbon']
            and t1['lanternOk'] and t1['papercutOk'] and t1['emblemOk'] and t1['btnBelowSingle'], t1)

    # T2: 刷新后成就补发不重复发放
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_function("() => window.__cny1 && window.__cny1.lobbyAtlasReady", timeout=10000)
    pg.wait_for_timeout(350)
    coins_after_reload = pg.evaluate("() => window.__cny1.coins")
    R.check('老玩家成就补发刷新不重复发放（保持 60 铜钱）', coins_after_reload == 60, coins_after_reload)

    # T3: 红火新春期（2027-01-20）与飘落金币/梅花画布循环
    pg.evaluate(f"""() => {{
      window.__CNY1_NOW = {bj_ms(2027, 1, 20, 12)};
      window.__THEME1_NOW = {bj_ms(2027, 1, 20, 12)};
      window.__theme1.apply();
    }}""")
    pg.wait_for_timeout(700)
    t3 = pg.evaluate("""() => {
      const ya = document.getElementById('cnyYearArt');
      const rb = document.getElementById('theme1Ribbon');
      return {
        phase: window.__cny1.phase,
        attr: document.documentElement.getAttribute('data-cny'),
        ticks: window.__cny1.ticks,
        yearArtVis: !!(ya && getComputedStyle(ya).display !== 'none'),
        ribbon: rb ? rb.textContent : ''
      };
    }""")
    pg.screenshot(path=str(shots / 'cny1_red_m390.jpg'), type='jpeg', quality=86)
    R.check('红火新春大厅（1/20）：红漆金边、羊年横幅、金币梅花飘落循环运行',
            t3['phase'] == 'red' and t3['attr'] == 'red' and t3['ticks'] > 0 and t3['yearArtVis'] and '红火新春' in t3['ribbon'], t3)

    # T4: 除夕烟花夜（2027-02-05 21:00）+ 延展期（2/22）+ 结束后（3/1）
    t4 = pg.evaluate(f"""() => {{
      const out = {{}};
      window.__CNY1_NOW = {bj_ms(2027, 2, 5, 21)}; window.__cny1.apply();
      out.eve = {{ phase: window.__cny1.phase, fw: window.__cny1.fireworks, dbl: window.__cny1.doubleCoins, rb: document.getElementById('theme1Ribbon')?.textContent }};
      window.__CNY1_NOW = {bj_ms(2027, 2, 22, 12)}; window.__cny1.apply();
      out.ext = {{ phase: window.__cny1.phase, attr: document.documentElement.getAttribute('data-cny'), shopVis: getComputedStyle(document.getElementById('cnyShopBtn')).display !== 'none' }};
      window.__CNY1_NOW = {bj_ms(2027, 3, 1, 12)}; window.__cny1.apply();
      out.off = {{ phase: window.__cny1.phase, attr: document.documentElement.getAttribute('data-cny'), shopVis: getComputedStyle(document.getElementById('cnyShopBtn')).display !== 'none' }};
      // 切回红火新春继续商店与战斗测试
      window.__CNY1_NOW = {bj_ms(2027, 1, 20, 12)}; window.__THEME1_NOW = {bj_ms(2027, 1, 20, 12)}; window.__theme1.apply();
      return out;
    }}""")
    R.check('节日全周期（除夕烟花夜+双倍 / 延展期退皮肤留商店 / 3/1全收）准确无误',
            t4['eve']['fw'] and t4['eve']['dbl'] and '烟花夜' in (t4['eve']['rb'] or '')
            and t4['ext']['phase'] == 'ext' and t4['ext']['attr'] is None and t4['ext']['shopVis']
            and t4['off']['phase'] == 'off' and not t4['off']['shopVis'], t4)

    # T5: 波次 / 通关 / 每日铜钱结算 + 除夕双倍验证
    t5 = pg.evaluate(f"""() => {{
      const c0 = window.__cny1.coins;
      window.__CNY1_NOW = {bj_ms(2027, 1, 20, 12)};
      window.__cny1.onRunStart();
      const w1 = window.__cny1.onWaveFinish(1, 0); // 本日首局×2 -> (2+0)*2 = 4
      const end1 = window.__cny1.onRunEnd(true, 1, true); // 通关(30+10)*2=80 + 每日50 = 130
      const c1 = window.__cny1.coins;
      // 除夕双倍期再次测试波次（2027-02-05 21:00，非首局×2 = 2*(2+2) = 8）
      window.__CNY1_NOW = {bj_ms(2027, 2, 5, 21)};
      window.__cny1.onRunStart(); // 新的一天首局×2 + 除夕×2 = ×4 -> (2+2)*4 = 16
      const wEve = window.__cny1.onWaveFinish(2, 2);
      window.__CNY1_NOW = {bj_ms(2027, 1, 20, 12)};
      window.__cny1.apply();
      return {{ c0, w1, end1, c1, wEve, delta: c1 - c0 }};
    }}""")
    R.check('波次/通关/每日/除夕双倍福气铜钱计算与落库准确',
            t5['w1'] == 4 and t5['end1'] == 130 and t5['delta'] == 134 and t5['wEve'] == 16, t5)

    # T6: 打开新春商店 + 遍历 8 分页 + 购买吉羊如意套装（赠金色烟花拖尾）+ 金羊肤色 + 头像框/称号 + 红包飞弹外观
    pg.evaluate("() => { window.__cny1.grantCoins(6000, 'test_grant', false); document.getElementById('cnyShopBtn').click(); }")
    pg.wait_for_function("() => window.__cny1.shopOpen", timeout=5000)
    pg.wait_for_timeout(450)
    t6 = pg.evaluate("""() => {
      const tabs = Array.from(document.querySelectorAll('#cnyTabs .cny-tab')).map(b => b.dataset.ctab);
      const tabCounts = {};
      for (const tb of tabs) {
        const b = document.querySelector(`#cnyTabs .cny-tab[data-ctab="${tb}"]`);
        if (b) b.click();
        tabCounts[tb] = document.querySelectorAll('#cnyGrid .cny-card').length;
      }
      // 切回套装并购买吉羊如意套装
      document.querySelector('#cnyTabs .cny-tab[data-ctab="bundle"]').click();
      const b1 = window.__cny1.buy('bundle_sheep');
      const b2 = window.__cny1.buy('cny_skin_gold');
      const b3 = window.__cny1.buy('frame_golden_sheep');
      const b4 = window.__cny1.buy('title_lucky_sheep');
      const b5 = window.__cny1.buy('wpn_redpack');
      // 顺手点击一下套装卡以便截图展示试穿与盖章礼花
      const card = document.querySelector('#cnyGrid .cny-card[data-cny-id="bundle_sheep"]');
      if (card) card.click();
      return {
        tabs,
        tabCounts,
        b1, b2, b3, b4, b5,
        owned: window.__cny1.owned,
        equipped: window.__cny1.equipped
      };
    }""")
    pg.wait_for_timeout(260)
    pg.screenshot(path=str(shots / 'cny1_shop_m390.jpg'), type='jpeg', quality=86)
    R.check('新春商店 8 分页完整、吉羊套装自动赠金色烟花拖尾、金羊肤色/框/称号/红包外观购买装备成功',
            len(t6['tabs']) == 8 and all(v >= 1 for v in t6['tabCounts'].values())
            and t6['b1']['ok'] and t6['b1']['bonus'] == 'cny_gold_trail'
            and 'cny_gold_trail' in t6['owned']
            and t6['equipped']['skinTint'] == 'gold'
            and t6['equipped']['frame'] == 'frame_golden_sheep'
            and t6['equipped']['title'] == 'title_lucky_sheep'
            and t6['equipped']['wpnSkin'] == 'wpn_redpack', t6)

    # 关闭商店，测试 D38 联机房间槽位显示头像框与称号
    pg.evaluate("() => window.__cny1.closeShop()")
    pg.wait_for_timeout(150)

    # T7: 验证武器外观零数值变动 + 战斗中 CNY1 大厅画布彻底停止 + 羊年皮肤/红包子弹/击杀「福」碎屑/新春商人
    pg.evaluate("""() => {
      const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click();
    }""")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(800)

    # 检查战斗中大厅 CNY1 粒子循环停止
    ct1 = pg.evaluate("() => window.__cny1.ticks")
    pg.wait_for_timeout(600)
    ct2 = pg.evaluate("() => window.__cny1.ticks")
    R.check('进入战斗后 CNY1 大厅粒子/烟花循环彻底停止（0 局内大厅开销）', ct1 == ct2, {'ct1': ct1, 'ct2': ct2})

    # 校验武器数值零变动（比较带 wpn_redpack 与卸下 wpn_redpack 后的伤害/冷却/射程）
    stat_cmp = pg.evaluate("""() => {
      const g = window.__dbg.game;
      const w = g.weapons[0];
      const def = (window.__dbg.WEAPONS && window.__dbg.WEAPONS[w.id]) || {};
      const snap = () => ({ id: w.id, tier: w.tier, cd: w.cd, baseDmg: def.damage, baseCd: def.cd, baseRange: def.range, crit: def.crit, stats: g.stats });
      const withSkin = snap();
      window.__cny1.equip('wpn_redpack'); // 卸下
      const withoutSkin = snap();
      window.__cny1.equip('wpn_redpack', true); // 重新装备
      return { withSkin, withoutSkin, eq: JSON.stringify(withSkin) === JSON.stringify(withoutSkin) };
    }""")
    R.check('武器外观（红包飞弹）纯视觉零数值变动', stat_cmp['eq'], stat_cmp)

    # 切优先显示皮肤以便截图同时展示金羊肤色 + 吉羊套装 + 红包飞弹 + 击杀「福」碎屑 + 新春商人
    battle_res = pg.evaluate("""() => {
      localStorage.setItem('tudou_rig2_skin_prio_v1', '1');
      if (window.__rig2 && window.__rig2.syncSkinPrioBtns) window.__rig2.syncSkinPrioBtns();
      const g = window.__dbg.game;
      g.player.invuln = 0;
      g.player.hp = 9999;
      // 注入几颗玩家飞行中的红包飞弹、几只近处怪物和一个「福」浮字，供实机画面验收
      for (let i = 0; i < 5; i++) {
        const a = -0.55 + i * 0.28;
        g.bullets.push({ x: g.player.x + Math.cos(a) * 68, y: g.player.y + Math.sin(a) * 68, vx: Math.cos(a) * 420, vy: Math.sin(a) * 420, radius: 6, tier: 3, color: '#fde047', dmg: 10, life: 1.5, isLaser: false, wid: 'pistol', hitSet: new Set() });
      }
      // 触发击杀「福」碎屑接口（保证可调用无错）
      const floats = [];
      for (let k = 0; k < 40; k++) window.__cny1.onEnemyKill({ x: 40, y: -30 }, (x,y,txt,col,sz) => floats.push(txt));
      return {
        skinTint: window.__rig2.st.lastSlots && window.__rig2.st.lastSlots.skinTint,
        headAcc: window.__rig2.st.lastSlots && window.__rig2.st.lastSlots.head_acc,
        clothes: window.__rig2.st.lastSlots && window.__rig2.st.lastSlots.clothes,
        wpnSkin: window.__cny1.getWeaponSkin(),
        fuCount: floats.filter(t => t === '福').length,
        merchantFestive: window.__cny1.merchantFestive()
      };
    }""")
    pg.wait_for_timeout(120)
    pg.screenshot(path=str(shots / 'cny1_battle_redpack_m390.jpg'), type='jpeg', quality=86)
    R.check('战斗内金羊肤色+吉羊套装+红包飞弹+击杀「福」碎屑+新春商人标记全部生效',
            battle_res['skinTint'] == 'gold' and battle_res['headAcc'] == 'cny_sheep_hat'
            and battle_res['clothes'] == 'cny_tangzhuang' and battle_res['wpnSkin'] == 'wpn_redpack'
            and battle_res['fuCount'] >= 1 and battle_res['merchantFestive'], battle_res)

    # 切出波间商人画面实机截图（验证新春瓜皮帽+红唐装薯老爹与主角同框）
    pg.evaluate("""() => {
      const g = window.__dbg.game;
      g.enemies = []; g.drops = []; g.spawns = []; g.enemyBullets = [];
      g.player.invuln = 0; g.player.hp = 9999;
      g.waveTime = 0.01;
      g.sweepTimer = 0.01;
      if (window.__shopNpc && window.__shopNpc.begin) {
        try { window.__shopNpc.begin(); } catch (e) {}
      }
    }""")
    pg.wait_for_function("() => window.__shopNpc && window.__shopNpc.active", timeout=8000)
    pg.evaluate("""() => {
      const g = window.__dbg.game;
      const npc = window.__shopNpc.npc;
      if (g && npc) {
        g.player.x = npc.x - 115;
        g.player.y = npc.y + 10;
        g.player.invuln = 0;
      }
      if (window.__rig2) window.__rig2.loadPack('merchant');
    }""")
    pg.wait_for_timeout(450)
    pg.screenshot(path=str(shots / 'cny1_merchant_festive_m390.jpg'), type='jpeg', quality=86)
    R.check('波间商人进入新春瓜皮帽+红唐装装扮',
            pg.evaluate("() => !!(window.__shopNpc && window.__shopNpc.active && window.__cny1.merchantFestive() && window.__rig2.st.merchantDraws > 0)"),
            pg.evaluate("() => ({ active: window.__shopNpc && window.__shopNpc.active, festive: window.__cny1.merchantFestive(), mDraws: window.__rig2.st.merchantDraws })"))

    # 校验战中零写盘（确认 tudou_cny_v1 在战斗中不会被刷写）
    save_guard = pg.evaluate("""() => {
      const orig = Storage.prototype.setItem;
      let cnyWrites = 0;
      Storage.prototype.setItem = function(k, v) { if (k === 'tudou_cny_v1') cnyWrites++; return orig.apply(this, arguments); };
      // 推进数帧（此时未波次结束也未结算）
      window.__cny1.drawBulletSkin(document.createElement('canvas').getContext('2d'), 0, 0, 0, 5, 2, 1.0, false);
      window.__cny1.onEnemyKill({ x: 0, y: 0 }, () => {});
      Storage.prototype.setItem = orig;
      return cnyWrites;
    }""")
    R.check('战斗渲染与击杀回调期间零 localStorage 写盘', save_guard == 0, save_guard)

    # T8: D38 联机房间槽位 & 排行榜头像框/称号展示（含 lbCollectRun payload 检查）
    ctx.route('**/api/lb/board*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({
        'week': '2026-W49', 'endsAt': int(bj_ms(2026, 12, 14, 0)),
        'me': {'cityId': 'cn-bj-beijing', 'contrib': 1200, 'city': {'id': 'cn-bj-beijing', 'name': '北京'}},
        'people': [
            {'player_id': 'p_self', 'name': '吉羊特工', 'contrib': 1200, 'frame': 'frame_golden_sheep', 'title': 'title_lucky_sheep'},
            {'player_id': 'p_other', 'name': '醒狮好友', 'contrib': 980, 'frame': 'frame_lion_red', 'title': 'title_lion_king'}
        ],
        'global': [], 'near': [], 'gathering': []
    })))
    ctx.route('**/api/lb/daily*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps({
        'date': '2026-12-04',
        'rows': [
            {'player_id': 'p_self', 'name': '吉羊特工', 'wave': 20, 'score': 28500, 'frame': 'frame_golden_sheep', 'title': 'title_lucky_sheep'}
        ]
    })))
    d38 = pg.evaluate("""() => {
      const payload = window.__m7Audit && window.__m7Audit.collectWeekly ? window.__m7Audit.collectWeekly(false) : null;
      return {
        hasFrameInPayload: !!(payload && payload.frame === 'frame_golden_sheep'),
        hasTitleInPayload: !!(payload && payload.title === 'title_lucky_sheep'),
        titleHtml: window.__cny1.renderTitlePill('title_lucky_sheep'),
        frameCss: window.__cny1.frameCss('frame_golden_sheep')
      };
    }""")
    # 回到大厅打开每日挑战榜 + 联机开房验证真实 DOM 渲染
    pg.goto(a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.wait_for_function("() => window.__cny1 && window.__cny1.lobbyAtlasReady", timeout=10000)
    pg.wait_for_timeout(350)
    pg.evaluate("() => { const m6d = document.getElementById('m6DailyBtn'); if (m6d) m6d.click(); }")
    pg.wait_for_timeout(500)
    daily_dom = pg.evaluate("""() => {
      const bd = document.getElementById('m6DailyBoard');
      return {
        hasFrame: !!(bd && bd.querySelector('.cny-lb-fr')),
        hasTitle: !!(bd && bd.querySelector('.cny-title-pill') && bd.textContent.includes('吉羊纳福'))
      };
    }""")
    pg.evaluate("() => { const c = document.getElementById('m6DailyClose'); if (c) c.click(); }")
    pg.wait_for_timeout(150)
    # 走真实创建房间按钮开联机房，验证槽位头像框与称号渲染
    pg.evaluate("""() => {
      document.getElementById('titleOverlay').classList.remove('active');
      document.getElementById('lobbyOverlay').classList.add('active');
      const b = document.getElementById('createRoomBtn'); if (b) b.click();
    }""")
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(shots / 'cny1_coop_decor_m390.jpg'), type='jpeg', quality=86)
    coop_dom = pg.evaluate("""() => {
      const ls = document.getElementById('lobbySlots');
      const img = ls && ls.querySelector('.lobby-slot img');
      const pill = ls && ls.querySelector('.cny-title-pill');
      return {
        hasFrameStyle: !!(img && img.getAttribute('style') && img.getAttribute('style').includes('fde047')),
        hasTitlePill: !!(pill && pill.textContent.includes('吉羊纳福'))
      };
    }""")
    R.check('D38 头像框/称号：周榜上报字段、每日榜 DOM、联机房槽位 DOM 全部生效',
            d38['hasFrameInPayload'] and d38['hasTitleInPayload']
            and daily_dom['hasFrame'] and daily_dom['hasTitle']
            and coop_dom['hasFrameStyle'] and coop_dom['hasTitlePill'],
            {'d38': d38, 'daily_dom': daily_dom, 'coop_dom': coop_dom})

    # T9: CNY1Audio 音频启停与静音设置遵循
    aud = pg.evaluate("""() => {
      if (!window.CNY1Audio) return { ok: false };
      window.CNY1Audio.startLobbyBgm();
      const onState = window.CNY1Audio.playing;
      window.CNY1Audio.playRedeemFx();
      window.CNY1Audio.playCoinChime();
      window.CNY1Audio.stopLobbyBgm();
      const offState = window.CNY1Audio.playing;
      return { ok: onState === true && offState === false, license: window.CNY1Audio.LICENSE };
    }""")
    R.check('CNY1Audio 原创五声新春 BGM 与兑换音效无错启停', aud['ok'], aud)

    R.check('390 视口全流程 0 pageerror 且 0 静态资源 4xx/5xx', len(errs) == 0 and len(bad_http) == 0, {'errs': errs[:3], 'http': bad_http[:5]})
    ctx.close()

    # ===== 2. 电脑 1280×800 视口：瑞雪迎春 + 红火新春 + 新春商店宽屏截图 =====
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 800})
    ctx2.add_init_script("""
      localStorage.setItem('tudou_agent_guide_seen_v1','1');
      localStorage.setItem('tudou_pn_seen','9.9.9');
    """)
    pg2 = ctx2.new_page()
    errs2, http2 = [], []
    pg2.on('pageerror', lambda e: errs2.append(str(e)[:180]))
    pg2.on('response', lambda r: http2.append((r.status, r.url)) if r.status >= 400 and '/api/lb' not in r.url and '/__perf' not in r.url else None)
    boot(pg2, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg2.wait_for_function("() => window.__cny1 && window.__cny1.lobbyAtlasReady", timeout=10000)
    pg2.evaluate(f"() => {{ window.__CNY1_NOW = {bj_ms(2026, 12, 10, 12)}; window.__THEME1_NOW = {bj_ms(2026, 12, 10, 12)}; window.__theme1.apply(); }}")
    pg2.wait_for_timeout(400)
    # 确认电脑端春联左右可见
    d_warm = pg2.evaluate("""() => ({
      coupletL: getComputedStyle(document.getElementById('cnyCoupletL')).display !== 'none',
      coupletR: getComputedStyle(document.getElementById('cnyCoupletR')).display !== 'none'
    })""")
    pg2.screenshot(path=str(shots / 'cny1_warm_d1280.jpg'), type='jpeg', quality=86)
    pg2.evaluate(f"() => {{ window.__CNY1_NOW = {bj_ms(2027, 1, 20, 12)}; window.__THEME1_NOW = {bj_ms(2027, 1, 20, 12)}; window.__theme1.apply(); }}")
    pg2.wait_for_timeout(500)
    pg2.screenshot(path=str(shots / 'cny1_red_d1280.jpg'), type='jpeg', quality=86)
    pg2.evaluate("() => { window.__cny1.grantCoins(4000, 'test', false); window.__cny1.openShop(); window.__cny1.buy('bundle_sheep'); }")
    pg2.wait_for_timeout(300)
    pg2.screenshot(path=str(shots / 'cny1_shop_d1280.jpg'), type='jpeg', quality=86)
    R.check('1280 电脑端春联展示、红火大厅与宽屏新春商店 0 pageerror / 0 静态 4xx/5xx',
            d_warm['coupletL'] and d_warm['coupletR'] and len(errs2) == 0 and len(http2) == 0,
            {'d_warm': d_warm, 'errs': errs2[:3], 'http': http2[:5]})
    ctx2.close()

    # ===== 3. ?cny1=0 一键关闭开关 =====
    ctx3 = b.new_context(viewport={'width': 390, 'height': 844})
    pg3 = ctx3.new_page()
    boot(pg3, a.url + '?nosplash=1&tutorial=0&cny1=0')
    pg3.wait_for_timeout(400)
    off_res = pg3.evaluate("""() => ({
      on: window.__cny1 && window.__cny1.on,
      attr: document.documentElement.getAttribute('data-cny'),
      shopBtn: !!document.getElementById('cnyShopBtn')
    })""")
    R.check('?cny1=0 一键关闭全部新春模块生效', off_res['on'] is False and off_res['attr'] is None and not off_res['shopBtn'], off_res)
    ctx3.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
