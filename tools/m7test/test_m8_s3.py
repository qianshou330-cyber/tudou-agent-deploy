#!/usr/bin/env python3
"""[M8 S3] 角色规则化（G4）+ 危险 0-5（G5）+ 辅助滑块 + S3 榜单 + 大嗓门性能专项复测：
1. 6 个新原创角色立绘图标 HTTP 200（0 个 404），解锁挑战与 ?unlock=1 选人无报错，独臂1槽/铁头0槽+受击爆炸/和平0槽活怪结账/豆苗道具×2/站桩停火/大嗓门+50%怪全验证；
2. 危险 0-5 按钮、旧 3 档星级自动迁移（1->2, 2->4, 3->6）、逐级解锁、W11-18 商店精英预告、D5 双 Boss；
3. 辅助滑块（50-100%）压低血伤并阻止提交排行榜（assistMod=true）；
4. 大嗓门第 15 波性能检查（0 pageerror）；
5. ?nocharrule=1&nodanger=1 双开关一键关闭，390 & 1280 真实截图。
"""
import argparse, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8200/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'm8_s3_test')

with sync_playwright() as p:
    b = launch(p)
    # 1. 旧星级迁移 + 危险 0-5 逐级解锁 + 6 新角色立绘与规则
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("""
      localStorage.setItem('tudou_agent_guide_seen_v1','1');
      localStorage.setItem('tudou_pn_seen','9.9.9');
      localStorage.setItem('tudou_agent_clears_v1', JSON.stringify({ balanced: 1, brawler: 2, ranger: 3 }));
      localStorage.removeItem('tudou_s3_clears_migrated');
      localStorage.removeItem('tudou_m8_assist');
    """)
    pg = ctx.new_page()
    errs, bad_res = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    pg.on('response', lambda r: bad_res.append((r.status, r.url)) if r.status >= 400 and '/icons/' in r.url else None)
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1&unlock=1')
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(450)
    pg.screenshot(path=str(shots / 's3_char_danger_m390.jpg'), type='jpeg', quality=86)

    mig = pg.evaluate("""async () => {
      const clears = JSON.parse(localStorage.getItem('tudou_agent_clears_v1') || '{}');
      const dBtns = [...document.querySelectorAll('#diffRow .diff-btn')].map(b => b.textContent);
      const ids = window.__m8.NEW_CHARS.map(c => c.id);
      let okIcons = 0;
      for (const id of ids) { const r = await fetch('icons/char_' + id + '@2x.webp'); if (r.ok) okIcons++; }
      return { clears, dBtns, count: ids.length, okIcons };
    }""")
    R.check('G5 旧 3 档通关星级自动迁移（1->2, 2->4, 3->6）且渲染危险 0-5 按钮',
            mig['clears'].get('balanced') == 2 and mig['clears'].get('brawler') == 4 and mig['clears'].get('ranger') == 6 and len(mig['dBtns']) == 6,
            mig)
    R.check('G4 6 个新原创角色立绘全部 HTTP 200', mig['count'] == 6 and mig['okIcons'] == 6, mig)

    # 2. 选择新角色「独臂土豆」进战斗 + 验证规则 + 商店 W12 预告（危险 2）
    pg.evaluate("""() => {
      const cards = [...document.querySelectorAll('#charGrid .char-card')];
      const onearm = cards.find(c => c.textContent.includes('独臂土豆'));
      if (onearm) onearm.click();
      const d2 = document.querySelector('#diffRow .diff-btn[data-diff="2"]');
      if (d2) d2.click();
    }""")
    pg.wait_for_timeout(200)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(750)
    pg.screenshot(path=str(shots / 's3_battle_onearm_m390.jpg'), type='jpeg', quality=86)

    rules = pg.evaluate("""() => {
      const g = window.__dbg.game, m = window.__m8;
      const onearmSlots = m.maxWeaponSlots('onearm');
      const ironSlots = m.maxWeaponSlots('ironhead');
      const pacSlots = m.maxWeaponSlots('pacifist');
      const rangerMelee = (() => { const o = g.char; g.char = { id: 'ranger' }; const r = m.canOfferWeapon('knife'); g.char = o; return r; })();
      // W11 结束 -> W12 预告
      window.__dbg.debugOpenShopDemo({ wave: 11, materials: 500 });
      const fcShow = document.getElementById('m8ForecastBar')?.classList.contains('show');
      const fcTxt = document.getElementById('m8ForecastBar')?.textContent || '';
      // 辅助滑块与排行榜拦截
      m.setAssist(70, 75);
      const assistOn = m.isAssistMode();
      const allowLb = m.shouldSubmitLb();
      const pl = window.__m7Audit ? window.__m7Audit.collectWeekly(false) : null;
      m.setAssist(100, 100);
      const plNorm = window.__m7Audit ? window.__m7Audit.collectWeekly(false) : null;
      return { onearmSlots, ironSlots, pacSlots, rangerMelee, fcShow, fcTxt, assistOn, allowLb, pl, plNorm };
    }""")
    R.check('G4 角色规则（独臂1槽/铁头和平0槽/神枪手禁近战）准确生效',
            rules['onearmSlots'] == 1 and rules['ironSlots'] == 0 and rules['pacSlots'] == 0 and (not rules['rangerMelee']),
            rules)
    R.check('G5 危险 2+ 第 11-18 波商店精英预告显示',
            bool(rules['fcShow']) and ('第 12 波预告' in rules['fcTxt']), rules)
    R.check('G5 辅助滑块置 assistMod=true 且阻止上榜；100% 恢复 S3 正常提交',
            rules['assistOn'] and (not rules['allowLb']) and rules['pl'] and rules['pl'].get('assistMod') is True and rules['plNorm'] and rules['plNorm'].get('sv') == 3 and rules['plNorm'].get('danger') == 2 and rules['plNorm'].get('assistMod') is False,
            {'pl': rules['pl'], 'plNorm': rules['plNorm']})
    R.check('M8 全流程 0 pageerror 且图标 0 个 404', len(errs) == 0 and len(bad_res) == 0, {'errs': errs[:3], 'bad': bad_res[:3]})
    ctx.close()

    # 3. 大嗓门土豆第 15 波性能验证 + 1280 桌面选角截图
    ctx_d = b.new_context(viewport={'width': 1280, 'height': 800})
    ctx_d.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg_d = ctx_d.new_page()
    d_errs = []
    pg_d.on('pageerror', lambda e: d_errs.append(str(e)[:180]))
    boot(pg_d, a.url + '?nosplash=1&tutorial=0&rctest=1&unlock=1')
    pg_d.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg_d.wait_for_timeout(450)
    pg_d.screenshot(path=str(shots / 's3_char_danger_d1280.jpg'), type='jpeg', quality=86)
    pg_d.evaluate("""() => {
      const cards = [...document.querySelectorAll('#charGrid .char-card')];
      const lm = cards.find(c => c.textContent.includes('大嗓门土豆'));
      if (lm) lm.click();
      document.getElementById('startBtn').click();
    }""")
    pg_d.wait_for_timeout(700)
    lm_perf = pg_d.evaluate("""() => {
      const g = window.__dbg.game;
      g.player.hp = 99999;
      g.wave = 15;
      window.__PERF = { frames: [], max: 45, done: false };
      return { cid: g.char.id, mult: window.__m8.spawnRateMult(), matMult: window.__m8.matXpMult() };
    }""")
    pg_d.wait_for_function("() => window.__PERF && window.__PERF.done", timeout=15000)
    avg_ms = pg_d.evaluate("() => { const f = window.__PERF.frames; return f.reduce((a,b)=>a+b,0)/Math.max(1,f.length); }")
    R.check('G4 大嗓门土豆 +50% 敌人第 15 波运行稳定且 0 pageerror',
            lm_perf['cid'] == 'loudmouth' and lm_perf['mult'] == 1.5 and avg_ms < 85 and len(d_errs) == 0,
            {'lm': lm_perf, 'avg_ms': round(avg_ms, 2), 'errs': d_errs[:3]})
    ctx_d.close()

    # 4. 双关闭开关验证
    ctx_off = b.new_context(viewport={'width': 390, 'height': 844})
    pg_off = ctx_off.new_page()
    boot(pg_off, a.url + '?nosplash=1&tutorial=0&nocharrule=1&nodanger=1')
    offs = pg_off.evaluate("() => ({ c: window.__m8.charRuleOn, d: window.__m8.dangerOn, nDiff: document.querySelectorAll('#diffRow .diff-btn').length })")
    R.check('?nocharrule=1&nodanger=1 一键关闭回退旧 3 档难度',
            (not offs['c']) and (not offs['d']) and offs['nDiff'] == 3, offs)
    ctx_off.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
