#!/usr/bin/env python3
"""[RIG2] 9 层部件化角色系统独立专项复测（14 项检查 + 实机截图）。"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8205/')
    ap.add_argument('--out', default='docs/rig2_build')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'rig2_test')

    with sync_playwright() as p:
        b = launch(p)
        try:
            # 1. 电脑 1280 选角页：15 角色全量 RIG2 头像 + 小队标签 + 0 旧 anim/*.png 请求
            ctx_d = b.new_context(viewport={'width': 1280, 'height': 800})
            ctx_d.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg_d = ctx_d.new_page()
            errs_d, bad_d, anim_reqs = [], [], []
            pg_d.on('pageerror', lambda e: errs_d.append(str(e)[:180]))
            pg_d.on('request', lambda r: anim_reqs.append(r.url) if '/anim/' in r.url else None)
            pg_d.on('response', lambda r: bad_d.append((r.status, r.url)) if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url and '/__perf' not in r.url else None)
            boot(pg_d, a.url + '?nosplash=1&tutorial=0&rctest=1&unlock=1')
            pg_d.wait_for_timeout(500)
            pg_d.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
            pg_d.wait_for_timeout(1600)
            sel = pg_d.evaluate("""async () => {
              await window.__rig2.preloadAllChars();
              window.__rig2.decorateCharSelect();
              const cards = [...document.querySelectorAll('#charGrid .char-card')];
              const tags = cards.map(c => c.querySelector('.r2-squad-tag')?.textContent || '');
              const rigImgs = cards.filter(c => (c.querySelector('.char-avatar img')?.src || '').startsWith('data:image/png')).length;
              return {
                on: window.__rig2.on,
                nCards: cards.length,
                rigImgs,
                street: tags.filter(t => t === '街头校园').length,
                iceblue: tags.filter(t => t === '冰蓝机宠').length,
                loaded: window.__rig2.loadedIds().length
              };
            }""")
            pg_d.wait_for_timeout(200)
            pg_d.screenshot(path=str(shots / 'rig2_select_d1280.jpg'), type='jpeg', quality=86)
            R.check('RIG2 选角页 15 名特工全部渲染部件立绘与小队标签（10 街头校园 + 5 冰蓝机宠）',
                    sel['on'] and sel['nCards'] == 15 and sel['rigImgs'] == 15 and sel['street'] == 10 and sel['iceblue'] == 5,
                    sel)
            R.check('RIG2 开启时禁止下载 81MB 旧 anim/ 序列帧资源（0 请求）', len(anim_reqs) == 0, anim_reqs[:5])
            R.check('1280 选角页 0 pageerror、0 静态 4xx/5xx', len(errs_d) == 0 and len(bad_d) == 0, {'errs': errs_d[:3], 'bad': bad_d[:3]})
            ctx_d.close()

            # 2. 手机 390 实机战斗：6 手瞄准 + 16 件道具叠穿 + D34 优先级 + P1 三项 + 商人 + 结算姿势
            ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            ctx.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            errs, bad, anim_m = [], [], []
            pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
            pg.on('request', lambda r: anim_m.append(r.url) if '/anim/' in r.url else None)
            pg.on('response', lambda r: bad.append((r.status, r.url)) if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url and '/__perf' not in r.url else None)
            boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1&unlock=1')
            pg.wait_for_timeout(500)

            # 验证设置弹窗 D34 开关
            pg.click('#lfSettingsBtn')
            pg.wait_for_timeout(150)
            pg.click('#paTitleSoundBtn')
            pg.wait_for_timeout(150)
            pg.click('#paTSkinPrioBtn')
            pg.wait_for_timeout(100)
            prio_on = pg.evaluate("() => ({ prio: window.__rig2.skinPrio, ls: localStorage.getItem('tudou_rig2_skin_prio_v1'), txt: document.getElementById('paTSkinPrioBtn')?.textContent })")
            pg.click('#paTSkinPrioBtn')  # 切回默认优先道具
            pg.click('#paTCloseBtn')
            pg.wait_for_timeout(120)
            R.check('D34 设置开关「外观显示：优先道具/皮肤」可切换并持久化',
                    prio_on['prio'] is True and prio_on['ls'] == '1' and '优先皮肤' in (prio_on['txt'] or ''), prio_on)

            # 开始单人局（balanced），装满 6 把武器 + 多件道具
            start_single(pg); god(pg)
            pg.wait_for_timeout(900)
            combat6 = pg.evaluate("""async () => {
              await window.__rig2.predecodeRun('balanced', []);
              const g = window.__dbg.game;
              const ids = ['smg', 'pistol', 'shotgun', 'knife', 'spear', 'laser'];
              g.weapons = ids.map((id, i) => ({ id, tier: (i % 3) + 1, angle: i * 1.05, cd: 0, recoil: 0, swingAnim: 0 }));
              g.items = ['mine_pack', 'dropturret', 'thorn_cloak', 'vest', 'mash_armor', 'lead_vest', 'flame_boots', 'berserk_mask', 'clover', 'chili_oil', 'frost_flask'];
              return { w: g.weapons.length, items: g.items.length };
            }""")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(shots / 'rig2_battle_6wpn_items_m390.jpg'), type='jpeg', quality=86)
            st6 = pg.evaluate("""() => {
              const r = window.__rig2;
              const s = r.st;
              // 测试 D34 道具 vs 皮肤优先级逻辑
              const cos = { clothes: 'cny_tangzhuang', head_acc: 'cny_sheep_hat', skinTint: 'gold' };
              const vItemFirst = r.buildVisuals('balanced', ['lead_vest', 'clover', 'frost_flask'], cos, false);
              const vSkinFirst = r.buildVisuals('balanced', ['lead_vest', 'clover', 'frost_flask'], cos, true);
              // 测试同部位：高品阶优先、同品阶后捡优先
              const slTie = r.resolveItemSlots(['vest', 'mash_armor']); // 均 t2 -> 后捡 mash_armor 胜
              const slHi = r.resolveItemSlots(['lead_vest', 'vest']);   // t3 vs t2 -> lead_vest 胜
              return {
                draws: s.draws,
                lastCharId: s.lastCharId,
                lastHandCount: s.lastHandCount,
                lastSlots: s.lastSlots,
                ysortCalls: s.ysortCalls,
                itemFirstClothes: vItemFirst.overrides.clothes?.frame,
                skinFirstClothes: vSkinFirst.overrides.clothes?.frame,
                itemFirstTint: vItemFirst.skinTint,
                skinFirstTint: vSkinFirst.skinTint,
                tieClothes: slTie.clothes?.id,
                hiClothes: slHi.clothes?.id
              };
            }""")
            R.check('D33 全能土豆 6 武器渲染 6 只浮动小手球',
                    st6['draws'] > 0 and st6['lastCharId'] == 'balanced' and st6['lastHandCount'] == 6, st6)
            R.check('D34 16 件局内道具按 9 层挂载（高品阶优先 + 同品阶后捡优先）',
                    st6['lastSlots'].get('back') == 'item_turret_mount'
                    and st6['lastSlots'].get('clothes') == 'item_lead_vest'
                    and st6['lastSlots'].get('face_acc') == 'item_berserk_mask'
                    and st6['lastSlots'].get('head_acc') == 'item_clover_clip'
                    and st6['lastSlots'].get('foot_l') == 'item_fire_boot_l'
                    and st6['lastSlots'].get('skinTint') == 'frost'
                    and st6['tieClothes'] == 'mash_armor'
                    and st6['hiClothes'] == 'lead_vest', st6)
            R.check('D34 「优先显示道具」vs「优先显示皮肤」切换准确生效',
                    st6['itemFirstClothes'] == 'item_lead_vest' and st6['skinFirstClothes'] == 'cny_tangzhuang'
                    and st6['itemFirstTint'] == 'frost' and st6['skinFirstTint'] == 'gold', st6)

            # 测试全部 15 个角色战斗渲染 + 独臂 strictly 1 手 + 铁头 0 武器 2 手
            all15 = pg.evaluate("""async () => {
              const r = window.__rig2;
              await r.preloadAllChars();
              const g = window.__dbg.game;
              const results = {};
              const cv = document.createElement('canvas'); cv.width = 128; cv.height = 128;
              const c2 = cv.getContext('2d');
              for (const cid of r.ALL_CHARS) {
                const ws = cid === 'ironhead' || cid === 'pacifist' ? [] : [
                  { id: 'smg', tier: 1, angle: 0.2 }, { id: 'pistol', tier: 1, angle: 1.4 }, { id: 'knife', tier: 1, angle: 2.5 }
                ];
                const ok = r.drawHero(c2, cid, 64, 64, { facing: 1, moving: true, t: 0.4, items: [], weapons: ws }, null, 72, {});
                results[cid] = { ok, hands: r.st.lastHandCount };
              }
              return results;
            }""")
            ok15 = all(v['ok'] for v in all15.values())
            R.check('全部 15 名特工（含 S3 6 新角）均走 RIG2 渲染，独臂严格 1 手、空手角色 2 手',
                    ok15 and all15['onearm']['hands'] == 1 and all15['ironhead']['hands'] == 2 and all15['balanced']['hands'] == 3,
                    {'okCount': sum(1 for v in all15.values() if v['ok']), 'onearm': all15['onearm'], 'ironhead': all15['ironhead'], 'balanced': all15['balanced']})

            # P1-① / P1-② / P1-③ 专项核验
            p1 = pg.evaluate("""() => {
              const r = window.__rig2;
              const pr = window.PotatoRig2;
              // P1-①: foot pivot + 0.12s smooth walk blend (from idle 0 -> walk -> idle)
              const tr = { _r2wb: 0 };
              const w1 = pr.blendWalk(tr, true, 0.04);
              const w2 = pr.blendWalk(tr, true, 0.12);
              const w3 = pr.blendWalk(tr, false, 0.06);
              const w4 = pr.blendWalk(tr, false, 0.12);
              // P1-②: y-sort ascending order
              const arr = [{ y: 300 }, { y: -50 }, { y: 120 }, { y: 120 }, { y: -200 }];
              r.sortByY(arr, arr.length, o => o.y);
              const sorted = arr.map(o => o.y);
              // P1-③: crit pop 80ms 1.5x -> 1.0x
              const scEarly = r.critPopScale({ life: 0.74, maxLife: 0.75 }, true);
              const scMid = r.critPopScale({ life: 0.71, maxLife: 0.75 }, true);
              const scLate = r.critPopScale({ life: 0.60, maxLife: 0.75 }, true);
              const scNorm = r.critPopScale({ life: 0.74, maxLife: 0.75 }, false);
              return {
                pivotY: pr.FOOT_PIVOT_Y,
                w1: +w1.toFixed(2), w2: +w2.toFixed(2), w3: +w3.toFixed(2), w4: +w4.toFixed(2),
                sorted, ysortCalls: r.st.ysortCalls,
                scEarly: +scEarly.toFixed(2), scMid: +scMid.toFixed(2), scLate: +scLate.toFixed(2), scNorm
              };
            }""")
            R.check('P1-① 脚底原点(98) + 待机↔走路 0.12s 平滑过渡',
                    p1['pivotY'] == 98 and 0 < p1['w1'] < 1 and p1['w2'] >= 0.99 and 0 < p1['w3'] < 1 and p1['w4'] == 0, p1)
            R.check('P1-② 敌人零分配 y-sort 插入排序在战斗中持续执行且严格升序',
                    p1['ysortCalls'] > 0 and p1['sorted'] == [-200, -50, 120, 120, 300], p1)
            R.check('P1-③ 暴击飘字前 80ms 执行 1.5x -> 1.0x 弹性缩放，非暴击不变',
                    p1['scEarly'] > 1.35 and 1.05 < p1['scMid'] < 1.35 and p1['scLate'] == 1.0 and p1['scNorm'] == 1.0, p1)

            # 切到独臂土豆实机战斗截图 + 商人绘制 + 结算胜利姿势
            pg.evaluate("""async () => {
              await window.__rig2.predecodeRun('onearm', []);
              const g = window.__dbg.game;
              const ch = window.__dbg.CHARACTERS ? window.__dbg.CHARACTERS.find(c => c.id === 'onearm') : null;
              if (ch) g.char = ch; else g.char = Object.assign({}, g.char, { id: 'onearm', name: '独臂土豆' });
              g.weapons = [{ id: 'smg', tier: 3, angle: 0.15, cd: 0, recoil: 0, swingAnim: 0 }];
              g.items = ['mine_pack', 'glasses'];
            }""")
            pg.wait_for_timeout(450)
            pg.screenshot(path=str(shots / 'rig2_battle_onearm_m390.jpg'), type='jpeg', quality=86)

            # 验证商人绘制 + 结算胜利 RIG2 姿势
            m_end = pg.evaluate("""async () => {
              await window.__rig2.loadPack('merchant');
              const cv = document.createElement('canvas'); cv.width = 200; cv.height = 200;
              const okM = window.__rig2.drawMerchant(cv.getContext('2d'), { x: 0, y: 0, form: 'merchant', name: '薯老爹', facing: 1, showName: true }, 100, 140, 0.5, { showName: true });
              window.__rctest.gameOver(true);
              return { okM, mDraws: window.__rig2.st.merchantDraws };
            }""")
            pg.wait_for_timeout(450)
            end_vis = pg.evaluate("() => ({ r2Pose: document.getElementById('r2EndPose')?.style.display, cls: document.getElementById('endOverlay')?.classList.contains('r2-end-on') })")
            R.check('波间商人 RIG2 渲染 + 结算页 RIG2 动态胜利姿势就绪',
                    m_end['okM'] and m_end['mDraws'] > 0 and end_vis['r2Pose'] == 'block' and end_vis['cls'],
                    {'m': m_end, 'end': end_vis})
            R.check('手机 390 全流程 0 pageerror、0 静态 4xx/5xx、0 旧 anim/ 请求',
                    len(errs) == 0 and len(bad) == 0 and len(anim_m) == 0,
                    {'errs': errs[:3], 'bad': bad[:3], 'anim': anim_m[:3]})
            ctx.close()

            # 3. ?rig2=0 一键回退验证
            ctx_off = b.new_context(viewport={'width': 390, 'height': 844})
            ctx_off.add_init_script("localStorage.setItem('tudou_agent_guide_seen_v1','1'); localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg_off = ctx_off.new_page()
            errs_off = []
            pg_off.on('pageerror', lambda e: errs_off.append(str(e)[:180]))
            boot(pg_off, a.url + '?nosplash=1&tutorial=0&rig2=0')
            pg_off.wait_for_timeout(600)
            off_st = pg_off.evaluate("() => ({ r2On: window.__rig2.on, animfwOn: window.__animfw && window.__animfw.on })")
            R.check('?rig2=0 一键关闭回退旧系统且 0 pageerror',
                    off_st['r2On'] is False and len(errs_off) == 0, {'st': off_st, 'errs': errs_off[:3]})
            ctx_off.close()
        finally:
            b.close()

    d = R.save()
    if d['n_fail']:
        sys.exit(1)


if __name__ == '__main__':
    main()
