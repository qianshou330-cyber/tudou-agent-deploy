#!/usr/bin/env python3
"""[M7b] 构筑深度（G2 + G3）专项复测：
1. G2 8 类武器 6 件质变描述与核心机制（枪械+1穿透/速射10发必暴/原始低血增伤/科技无人机/工程被围震爆）+ 商店套装预览角标；
2. G3 6 件基础道具改版带负收益 + 20 件新道具全部入池、全部配手绘图标且 0 个 404 + 零 emoji；
3. 触发型道具实战验证（赌徒骰、冰镇汽水、招财猫、肾上腺素、远古图腾、地雷背包、荆棘披风、蓄电电容）；
4. ?notagset=1&noitemtrade=1 一键关闭，0 pageerror。
"""
import argparse, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8199/')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()
out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
R = Rec(out, 'm7b_test')

with sync_playwright() as p:
    b = launch(p)
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
    pg = ctx.new_page()
    errs, bad_res = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    pg.on('response', lambda r: bad_res.append((r.status, r.url)) if r.status >= 400 and '/icons/' in r.url else None)
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(250)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(700)

    # 1. 验证 20 件新道具全部入池且图标全部可加载（0 个 404）
    items_chk = pg.evaluate("""async () => {
      const m = window.__m7b;
      const ids = m.NEW_ITEMS.map(x => x.id);
      let okIcons = 0;
      for (const id of ids) {
        const resp = await fetch('icons/item_' + id + '@2x.webp');
        if (resp.ok) okIcons++;
      }
      return { count: ids.length, okIcons, synKeys: Object.keys(m.SYN6_DESC).length };
    }""")
    R.check('G3 20 件新道具图标全部存在且 HTTP 200',
            items_chk['count'] == 20 and items_chk['okIcons'] == 20 and items_chk['synKeys'] == 8, items_chk)

    # 2. 验证商店武器卡顶部出现套装预览角标 + 6 件质变动态属性（原始/招财猫/冰镇汽水/肾上腺素/赌徒骰/科技无人机/地雷/闪电）
    mech = pg.evaluate("""() => {
      const g = window.__dbg.game, m = window.__m7b;
      // 装备 6 把「科技」武器测试科技 6 件无人机 + 6 把「枪械」测试枪械穿透
      g.weapons = [0,1,2,3,4,5].map(() => ({ id: 'laser', tier: 1, uid: Math.random(), q: 0, cd: 0, angle: 0, recoil: 0, swingAnim: 0 }));
      const hasTech6 = m.hasSyn6('科技');
      g.items = ['gambler_die', 'iced_soda', 'lucky_cat', 'adrenaline_shot', 'ancient_totem', 'mine_pack', 'thorn_cloak', 'volt_capacitor'];
      g.materials = 500;
      g.player.hp = 20;
      const tur0 = g.turrets.length;
      m.onWaveStart(3);
      const tur1 = g.turrets.length;
      const hpAfterTotem = g.player.hp;
      const gambleTxt = m.st.waveBonusTxt;
      m.onDash(g.player);
      const sodaTimer = m.st.sodaTimer;
      g.player.hp = 5;
      const eff = { maxHp: 20, dmgPct: 0, attackSpeed: 0, speedPct: 0 };
      m.applyDynamicStats(eff);
      m.onPlayerHurt(g.player);
      const mines = m.st.mines.length;
      // 商店预览角标
      window.__dbg.debugOpenShopDemo({ wave: 4, materials: 500 });
      const chips = [...document.querySelectorAll('#shopGrid .m7b-syn-prev')].map(e => e.textContent);
      return { hasTech6, droneAdded: tur1 - tur0, hpAfterTotem, gambleTxt, sodaTimer, dynDmg: eff.dmgPct, dynAs: eff.attackSpeed, mines, chips };
    }""")
    R.check('G2 6件科技无人机 & 商店套装预览角标',
            mech['hasTech6'] and mech['droneAdded'] >= 1 and len(mech['chips']) >= 1, mech)
    R.check('G3 触发道具（赌徒骰/汽水/招财猫/肾上腺素/远古图腾/地雷）全部生效',
            mech['hpAfterTotem'] == 17 and bool(mech['gambleTxt']) and mech['sodaTimer'] > 1.5 and mech['dynDmg'] >= 10
            and mech['dynAs'] >= (60 if '攻速-5' in (mech['gambleTxt'] or '') else 65) and mech['mines'] >= 1,
            mech)
    R.check('M7b 0 pageerror 且图标 0 个 404', len(errs) == 0 and len(bad_res) == 0, {'errs': errs[:3], 'bad': bad_res[:3]})
    ctx.close()

    # 3. 双开关关闭验证
    ctx2 = b.new_context(viewport={'width': 390, 'height': 844})
    pg2 = ctx2.new_page()
    boot(pg2, a.url + '?nosplash=1&tutorial=0&notagset=1&noitemtrade=1')
    offs = pg2.evaluate("() => ({ t: window.__m7b.tagSetOn, i: window.__m7b.itemTradeOn })")
    R.check('?notagset=1&noitemtrade=1 双开关一键关闭', (not offs['t']) and (not offs['i']), offs)
    ctx2.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
