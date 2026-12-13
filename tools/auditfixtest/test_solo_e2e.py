#!/usr/bin/env python3
"""[AUDITFIX] v2.0.3 单人完整游玩 -> 结算 -> 连续重开两局 + 全量 P0/P1 定向回归 + 视觉对比图（二轮加固版）。

自启本地静态服（127.0.0.1:18092 -> release_v203），按 2 核约束顺序执行：
  Part A: 桌面 1280x800 单人完整闭环
    - 左右射击对齐拼图 -> 砍树(含 volt_capacitor 不误伤树)/贴墙炮台/CCD/QUERY_BUF 防重入/split 子怪 spawnAnim
    - 单人商人绝不变紫色大祭司 (__REV.priestState().morph === 0 + 实机截图) -> ShopNPC Esc/Space/2x
    - 连续重开两局 + 第 2 局商人 morph===0 复核 + rAF 无叠加加速
  Part B: 全量 P0/P1 定向逻辑回归
    - 独臂土豆 Q2-A / T4 回收 / 宝箱双连点 / S3 结算立绘
    - drops 180 无损合并 / PERF-09 真 swapPop+allocFloat 复用复位 / PERF-14 isReduceMotionCached 导出 / 原始 6 件吃果
    - 和平土豆 / 无尽 W25->26 / 多层弹窗单次 Esc 不穿透 (#pnOverlay + #paSettingsOverlay)
  Part C: 手机横屏 640x360 & 844x390 商店可滚可点 + 角标与标题零重叠实测 + 手机竖屏 390x844 HUD 零重叠 + 隐私模式禁 localStorage
    + 真实 #tutLayer 教学退场检查 + 聚光灯挖空单次点击(clickCount===1)不双发
  Part D: 独立 WebGL (SwiftShader) 浏览器验证怪物尺寸、顶层爆炸、PIXI1.fallback() 显存清理退 2D 与 __perf1.getDpr()

输出：docs/v203_build/solo/test_solo_e2e.json + *.jpg
"""
import base64
import json
import os
import pathlib
import socket
import subprocess
import sys
import time

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'm1test'))
import m1common  # noqa: E402

RELAY_PORT = 18788
DEV_PORT = 18092
BASE_URL = f'http://127.0.0.1:{DEV_PORT}'
OUT_DIR = ROOT / 'docs' / 'v203_build' / 'solo'
OUT_DIR.mkdir(parents=True, exist_ok=True)

IPHONE_UA = (
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) '
    'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
)
IGNORE_CONSOLE = ('net::ERR_FAILED', 'Failed to load resource', 'WebSocket connection to')


def save_jpg(page, path: pathlib.Path, quality=84):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp.png')
    page.screenshot(path=str(tmp))
    try:
        im = Image.open(tmp).convert('RGB')
        im.save(path, 'JPEG', quality=quality, optimize=True)
    finally:
        if tmp.exists():
            tmp.unlink()


def wait_port(port, timeout=12.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.15)
    raise RuntimeError(f'Port {port} did not open')


def attach_err(page, label, rec, bad_http):
    rec.errors.setdefault(label, [])
    page.on('pageerror', lambda e: rec.errors[label].append(f'pageerror: {e}'))
    page.on(
        'console',
        lambda m: rec.errors[label].append(f'console.error: {m.text}')
        if m.type == 'error' and not any(s in m.text for s in IGNORE_CONSOLE)
        else None,
    )
    page.on(
        'response',
        lambda r: bad_http.append({'who': label, 'status': r.status, 'url': r.url})
        if r.status >= 400 and '/api/lb/' not in r.url
        else None,
    )


def run_2d_suite(rec, bad_http):
    with sync_playwright() as pw:
        browser = m1common.launch(pw)

        # ==================== Part A: 桌面单人全闭环 + 连续重开两局 ====================
        ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        ctx.add_init_script(
            "try{localStorage.setItem('tudou_agent_guide_seen_v1','1');"
            "localStorage.setItem('tudou_pn_seen','9.9.9');"
            "localStorage.setItem('tudou_gl_pref_v1','off');localStorage.setItem('tudou_s3_unlocks_v1',JSON.stringify({chars:['onearm','ironhead','turretbro','loudmouth','pacifist','sprout'],dashKills:500}));}catch(e){}"
        )
        ctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
        pg = ctx.new_page()
        attach_err(pg, 'solo_desktop', rec, bad_http)

        url_d = f'{BASE_URL}/?nosplash=1&tutorial=0&rctest=1&gl=0'
        m1common.boot(pg, url_d)

        # 0) FLOW-06-ESC-LAYER: 多层弹窗单次 Esc 仅关最顶层 (#pnOverlay 叠在 #paSettingsOverlay 之上)
        pg.evaluate("""() => {
          const sb = document.getElementById('soundBtn') || document.getElementById('settingsBtn');
          if (sb) sb.click();
          else { const s = document.getElementById('paSettingsOverlay'); if (s) s.classList.add('active'); }
          if (window.__pn1 && window.__pn1.open) window.__pn1.open();
        }""")
        pg.wait_for_timeout(250)
        esc_pre = pg.evaluate("""() => ({
          pnOpen: !!document.getElementById('pnOverlay'),
          setOpen: !!(document.getElementById('paSettingsOverlay') && document.getElementById('paSettingsOverlay').classList.contains('active'))
        })""")
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(250)
        esc_mid = pg.evaluate("""() => ({
          pnOpen: !!document.getElementById('pnOverlay'),
          setOpen: !!(document.getElementById('paSettingsOverlay') && document.getElementById('paSettingsOverlay').classList.contains('active'))
        })""")
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(250)
        esc_end = pg.evaluate("""() => ({
          pnOpen: !!document.getElementById('pnOverlay'),
          setOpen: !!(document.getElementById('paSettingsOverlay') && document.getElementById('paSettingsOverlay').classList.contains('active'))
        })""")
        rec.check(
            'FLOW-06: 多层弹窗(#pnOverlay + #paSettingsOverlay)单次 Esc 仅关闭最顶层绝不穿透',
            esc_pre['pnOpen'] and esc_pre['setOpen']
            and (not esc_mid['pnOpen']) and esc_mid['setOpen']
            and (not esc_end['pnOpen']) and (not esc_end['setOpen']),
            {'pre': esc_pre, 'mid': esc_mid, 'end': esc_end},
        )

        m1common.start_single(pg)
        m1common.god(pg)
        pg.wait_for_timeout(800)

        # 1) REND-02: 骨骼角色朝左 vs 朝右武器瞄准对齐拼图
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.spawns = [];
          g.player.x = 0; g.player.y = 0;
          g.player.facing = 1;
          g.enemies = [{ eid: 901, kind: 'chaser', x: 145, y: 0, vx: 0, vy: 0, hp: 9999, maxHp: 9999, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }];
        }""")
        pg.wait_for_timeout(280)
        tmp_r = OUT_DIR / '_face_r.tmp.png'
        pg.screenshot(path=str(tmp_r), clip={'x': 440, 'y': 220, 'width': 400, 'height': 360})

        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.spawns = [];
          g.player.x = 0; g.player.y = 0;
          g.player.facing = -1;
          g.enemies = [{ eid: 902, kind: 'chaser', x: -145, y: 0, vx: 0, vy: 0, hp: 9999, maxHp: 9999, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }];
        }""")
        pg.wait_for_timeout(280)
        tmp_l = OUT_DIR / '_face_l.tmp.png'
        pg.screenshot(path=str(tmp_l), clip={'x': 440, 'y': 220, 'width': 400, 'height': 360})

        im_r = Image.open(tmp_r).convert('RGB')
        im_l = Image.open(tmp_l).convert('RGB')
        combo = Image.new('RGB', (820, 400), (20, 22, 28))
        combo.paste(im_r, (10, 32))
        combo.paste(im_l, (410, 32))
        dr = ImageDraw.Draw(combo)
        dr.text((16, 8), 'Facing RIGHT (+1) -> Target RIGHT', fill=(250, 240, 180))
        dr.text((416, 8), 'Facing LEFT (-1) -> Target LEFT', fill=(160, 240, 255))
        combo.save(OUT_DIR / 'solo_01_facing_lr.jpg', 'JPEG', quality=86, optimize=True)
        tmp_r.unlink()
        tmp_l.unlink()

        rig_fixed = pg.evaluate("""() => {
          return fetch('rig/potato-game-rig.js').then(r => r.text()).then(t => t.includes('const fSign = (facing || 1) < 0 ? -1 : 1'));
        }""")
        rec.check('REND-02: 主角朝左武器反镜像修复生效并产出左右对照图', bool(rig_fixed))

        # 2) COMBAT-06 近战砍成熟果树（同时装 volt_capacitor 确认不触发 damageEnemy(tree)）& PHYS-08 CCD & BUF 隔离
        combat_res = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const af = window.AUDITFIX;
          const ccdHit = !!(af && af.segCircleHit(0, 0, 100, 0, 50, 5, 16));
          const ccdMiss = !!(af && !af.segCircleHit(0, 0, 100, 0, 50, 40, 10));
          const bufDistinct = !!(af && af.QUERY_BUF && af.S2_BUF && af.SPLASH_BUF && af.QUERY_BUF !== af.S2_BUF && af.QUERY_BUF !== af.SPLASH_BUF && af.S2_BUF !== af.SPLASH_BUF);
          g.player.x = 0; g.player.y = 0;
          g.items.push('volt_capacitor');
          g.trees = [{ x: 36, y: 0, hp: 10, maxHp: 10, hitFlash: 0, radius: 22 }];
          g.weapons = [{ uid: 9901, id: 'knife', tier: 1, cd: 0, angle: 0, recoil: 0, swingAnim: 0 }];
          // 远处放 2 只活怪，确认近战砍树时 volt_capacitor 不会误把 tree 喂给 damageEnemy
          g.enemies = [
            { eid: 911, kind: 'chaser', x: 340, y: 0, vx: 0, vy: 0, hp: 100, maxHp: 100, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false },
            { eid: 912, kind: 'chaser', x: 380, y: 30, vx: 0, vy: 0, hp: 100, maxHp: 100, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }
          ];
          g.spawns = [];
          if (window.__m7b && window.__m7b.st) window.__m7b.st.voltCnt = 5;
          const v0 = window.__m7b ? (window.__m7b.st.voltCnt || 0) : 0;
          return { ccdHit, ccdMiss, bufDistinct, v0 };
        }""")
        pg.wait_for_timeout(750)
        tree_after = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const v1 = window.__m7b ? (window.__m7b.st.voltCnt || 0) : 0;
          const farUntouched = g.enemies.every(e => e.hp === 100 && !e.dead);
          g.items = g.items.filter(x => x !== 'volt_capacitor');
          return {
            treesLeft: (g.trees || []).length,
            treeHp: (g.trees && g.trees[0]) ? g.trees[0].hp : 0,
            fruitDrops: (g.drops || []).filter(d => d.kind === 'fruit').length,
            v1, farUntouched
          };
        }""")
        rec.check(
            'PHYS-08 & COMBAT-06 & BUF: 高速 CCD + 独立查询缓冲 + 近战砍树触发第 6 击蓄电电容守卫拦住 tree 不误伤远怪零报错',
            combat_res['ccdHit'] and combat_res['ccdMiss'] and combat_res['bufDistinct']
            and (tree_after['treesLeft'] == 0 or tree_after['treeHp'] < 10 or tree_after['fruitDrops'] > 0)
            and tree_after['v1'] >= 6
            and tree_after['farUntouched'],
            {'pre': combat_res, 'tree': tree_after},
        )

        # 2b) COMBAT-SPLIT-SPAWN & QUERY_BUF 重入实测：击杀 split 精英子怪必带 spawnAnim > 0 + 棱镜折射不坏外层 QUERY_BUF
        split_buf = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const af = window.AUDITFIX;
          // 1) 构造 4 只怪并向 QUERY_BUF 写入特征值，触发 S2.onBulletHit(prism_laser) 验证外层 QUERY_BUF 未被覆写
          g.enemies = [
            { eid: 951, kind: 'chaser', x: 80, y: 0, vx: 0, vy: 0, hp: 200, maxHp: 200, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false },
            { eid: 952, kind: 'chaser', x: 140, y: 20, vx: 0, vy: 0, hp: 200, maxHp: 200, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false },
            { eid: 953, kind: 'chaser', x: 140, y: -20, vx: 0, vy: 0, hp: 200, maxHp: 200, radius: 16, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }
          ];
          af.buildEnemyGrid(g.enemies);
          const cnt = af.queryEnemies(g.enemies, 80, 0, 120, af.QUERY_BUF);
          const snap0 = Array.from(af.QUERY_BUF.slice(0, cnt));
          const fakeB = { x: 80, y: 0, vx: 600, vy: 0, dmg: 30, crit: 0, critMult: 2, s2Evo: 'prism_laser', _s2Refracted: false };
          if (window.__s2 && window.__s2.onBulletHit) window.__s2.onBulletHit(fakeB, g.enemies[0]);
          const snap1 = Array.from(af.QUERY_BUF.slice(0, cnt));
          const bufIntact = JSON.stringify(snap0) === JSON.stringify(snap1) && (g.enemies[1].hp < 200 || g.enemies[2].hp < 200);
          // 2) 击杀带 split 词缀的怪（S2.onKill 读取 en.s2Aff 数组），验证裂变小怪带 spawnAnim > 0
          const spEn = { eid: 960, kind: 'chaser', x: 120, y: 120, vx: 0, vy: 0, hp: 1, maxHp: 50, radius: 18, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: true, s2Aff: ['split'], s2Mini: false };
          g.enemies.push(spEn);
          const beforeLen = g.enemies.length;
          if (window.__s2 && window.__s2.onKill) window.__s2.onKill(spEn);
          const minis = g.enemies.slice(beforeLen);
          return { bufIntact, snap0, snap1, miniCount: minis.length, miniSpawnAnims: minis.map(m => m.spawnAnim) };
        }""")
        rec.check(
            'COMBAT-REENTRY & SPLIT: 棱镜激光不坏外层 QUERY_BUF 且裂变子怪带 spawnAnim 破土保护',
            split_buf['bufIntact'] and split_buf['miniCount'] >= 2 and all(sa > 0 for sa in split_buf['miniSpawnAnims']),
            split_buf,
        )

        # COMBAT-05: 贴墙移动炮台出膛子弹不被第 0 帧删掉
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.player.x = 668; g.player.y = 0;
          g.weapons = [{ uid: 9902, id: 'smg', tier: 1, cd: 0, angle: Math.PI, recoil: 0, swingAnim: 0 }];
          g.turrets = [{ x: 676, y: 0, cd: 0, angle: Math.PI, dmg: 25 }];
          g.enemies = [{ eid: 777, kind: 'chaser', x: 580, y: 0, vx: 0, vy: 0, hp: 200, maxHp: 200, radius: 18, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }];
        }""")
        pg.wait_for_timeout(600)
        wall_dmg = pg.evaluate("() => { const e = window.__dbg.game.enemies.find(x => x.eid === 777); return e ? e.hp : 0; }")
        rec.check('COMBAT-05: 贴墙炮台发射子弹回夹出膛有效命中不被第 0 帧秒删', wall_dmg < 200, {'enemy_hp_after': wall_dmg})

        # 3) ECON-02 负移速 -150% 下限 30% 且方向不反转
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.player.x = 0; g.player.y = 0;
          g.stats.speedPct = -150;
          g.enemies = []; g.spawns = [];
        }""")
        x0 = pg.evaluate("() => window.__dbg.game.player.x")
        pg.keyboard.down('KeyD')
        pg.wait_for_timeout(450)
        pg.keyboard.up('KeyD')
        x1 = pg.evaluate("() => window.__dbg.game.player.x")
        sm_val = pg.evaluate("() => window.AUDITFIX ? window.AUDITFIX.speedMult(-150) : -1")
        pg.evaluate("() => { window.__dbg.game.stats.speedPct = 0; }")
        rec.check('ECON-02: speedPct=-150% 时移速钳制 >=30% 且按 D 向右移动不反转', abs(sm_val - 0.3) < 0.001 and x1 > x0 + 15, {'speedMult': sm_val, 'x0': round(x0, 1), 'x1': round(x1, 1)})

        # 4) REV-PRIEST-01 & FLOW-01 & PHYS-09: 单人商人绝不变紫色大祭司 + ShopNPC 2x 降 1x + Esc/Space
        pg.evaluate("""() => {
          const g = window.__dbg.game;
          if (window.__m7a && window.__m7a.setSpeed) window.__m7a.setSpeed(2);
          g.materials = 500;
          g.waveTime = 0.05;
        }""")
        pg.wait_for_timeout(1600)
        # 检查单人商人外观状态（morph 必须 === 0，且拍单人商人实机截图）
        merchant_state = pg.evaluate("""() => {
          const rev = window.__REV;
          const ps = (rev && rev.priestState) ? rev.priestState() : null;
          return {
            shopActive: !!(window.__shopNpc && window.__shopNpc.active),
            priestOn: rev && rev.S && rev.S.priest ? rev.S.priest.on : -1,
            morph: ps ? ps.morph : -1,
            clock: rev && rev.S ? rev.S.clock : -1
          };
        }""")
        save_jpg(pg, OUT_DIR / 'solo_02_merchant_check.jpg')
        rec.check(
            'REV-PRIEST-01: 单人波间商人外观保持正常商人 (priestState().morph === 0，绝不变紫大祭司)',
            merchant_state['shopActive'] and merchant_state['priestOn'] == 0 and merchant_state['morph'] == 0,
            merchant_state,
        )

        # 进商店窗口
        pg.evaluate("() => { const _sn = window.__shopNpc; const _gg = window.__dbg.game; if (_sn && _gg && _gg.player) { _gg.player.x = _sn.CFG.x; _gg.player.y = _sn.CFG.y; _sn.S.inRange = true; _sn.openUI(); } }")
        pg.wait_for_timeout(350)
        for _ in range(6):
            if m1common.overlay(pg, 'shopOverlay'):
                break
            if m1common.overlay(pg, 'levelUpOverlay'):
                pg.evaluate("() => { const b = document.querySelector('#upgradeGrid .upgrade-card'); if (b) b.click(); }")
            elif m1common.overlay(pg, 'crateOverlay'):
                m1common.click(pg, '#crateTakeBtn')
            pg.wait_for_timeout(220)

        px_before_sp = pg.evaluate("() => ({ x: window.__dbg.game.player.x, y: window.__dbg.game.player.y, dash: window.__dbg.game.player.dashTime, speed: window.__m7a && window.__m7a.mult ? window.__m7a.mult() : 1 })")
        pg.keyboard.press('Space')
        pg.wait_for_timeout(200)
        px_after_sp = pg.evaluate("() => ({ x: window.__dbg.game.player.x, y: window.__dbg.game.player.y, dash: window.__dbg.game.player.dashTime, shopOpen: document.getElementById('shopOverlay').classList.contains('active') })")
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(250)
        after_esc = pg.evaluate("() => ({ shopOpen: document.getElementById('shopOverlay').classList.contains('active'), pauseOpen: document.getElementById('pauseOverlay').classList.contains('active'), state: window.__dbg.state })")
        rec.check(
            'FLOW-01 & PHYS-09: ShopNPC 自动降 1x、开店按 Space 不冲刺、按 Esc 只关窗不误暂停',
            px_before_sp['speed'] == 1
            and px_after_sp['dash'] == 0
            and px_after_sp['shopOpen']
            and (not after_esc['shopOpen'])
            and (not after_esc['pauseOpen'])
            and after_esc['state'] == 'playing',
            {'before_sp': px_before_sp, 'after_sp': px_after_sp, 'after_esc': after_esc},
        )

        # 5) 连续结算与重开两局 + rAF 无叠加加速 + 第 2 局商人 morph===0 校验
        pg.evaluate("() => { window.__rctest.gameOver(false); }")
        pg.wait_for_timeout(700)
        raf_rates = []
        restart_ok = True
        for run_i in range(2):
            m1common.click(pg, '#restartBtn')
            m1common.wait_state(pg, 'playing', 10000)
            init_k = pg.evaluate('() => ({ w: window.__dbg.game.wave, k: window.__dbg.game.kills, m: window.__dbg.game.materials, morph: (window.__REV && window.__REV.priestState) ? window.__REV.priestState().morph : -1 })')
            pg.wait_for_timeout(300)
            m1common.god(pg)
            snap = pg.evaluate("""() => new Promise(resolve => {
              let n = 0, t0 = performance.now();
              const g = window.__dbg.game;
              const info = {
                wave: g.wave, kills: g.kills, mats: g.materials,
                shopActive: !!(window.__shopNpc && window.__shopNpc.active),
                drops: g.drops.length, turrets: g.turrets.length
              };
              function step() {
                n++;
                if (performance.now() - t0 >= 500) {
                  info.rafPerSec = Math.round(n * 1000 / (performance.now() - t0));
                  resolve(info);
                } else requestAnimationFrame(step);
              }
              requestAnimationFrame(step);
            })""")
            raf_rates.append(snap)
            snap['initReset'] = init_k
            if init_k['w'] != 1 or init_k['k'] != 0 or init_k['m'] != 0 or init_k['morph'] != 0 or snap['wave'] != 1 or snap['shopActive'] or snap['rafPerSec'] > 160:
                restart_ok = False
            if run_i == 1:
                save_jpg(pg, OUT_DIR / 'solo_04_restart_run2.jpg')
            pg.evaluate("() => { window.__rctest.gameOver(false); }")
            pg.wait_for_timeout(600)

        rec.check('FLOW-RESTART: 连续「再来一局」重开两局零残留、商人形态正常且 rAF 无叠加加速', restart_ok, raf_rates)

        # ==================== Part B: 全量 P0/P1 定向回归 ====================
        # B1: PHYS-03 独臂土豆 (onearm) 选角 + 结算立绘 + 1 槽商店刷新/同款原地升阶/异款替换折抵
        m1common.click(pg, '#backTitleBtn')
        pg.wait_for_timeout(600)
        onearm_res = pg.evaluate("""() => {
          const card = [...document.querySelectorAll('.char-card, [data-char="onearm"]')].find(el => (el.dataset && el.dataset.char === 'onearm') || (el.textContent && el.textContent.includes('独臂')));
          if (card) card.click();
          return !!card;
        }""")
        if not onearm_res:
            if m1common.visible(pg, '#singleBtn'):
                m1common.click(pg, '#singleBtn')
                pg.wait_for_timeout(400)
            pg.evaluate("""() => {
              const card = [...document.querySelectorAll('.char-card, [data-char="onearm"]')].find(el => (el.dataset && el.dataset.char === 'onearm') || (el.textContent && el.textContent.includes('独臂')));
              if (card) card.click();
            }""")
        pg.wait_for_timeout(300)
        m1common.click(pg, '#startBtn')
        m1common.wait_state(pg, 'playing', 10000)
        m1common.god(pg)
        pg.evaluate("() => { const g = window.__dbg.game; g.materials = 1000; g.waveTime = 0.05; }")
        pg.wait_for_timeout(1600)
        pg.evaluate("() => { const _sn = window.__shopNpc; const _gg = window.__dbg.game; if (_sn && _gg && _gg.player) { _gg.player.x = _sn.CFG.x; _gg.player.y = _sn.CFG.y; _sn.S.inRange = true; _sn.openUI(); } }")
        pg.wait_for_timeout(400)
        for _ in range(6):
            if m1common.overlay(pg, 'shopOverlay'):
                break
            if m1common.overlay(pg, 'levelUpOverlay'):
                pg.evaluate("() => { const b = document.querySelector('#upgradeGrid .upgrade-card'); if (b) b.click(); }")
            elif m1common.overlay(pg, 'crateOverlay'):
                m1common.click(pg, '#crateTakeBtn')
            pg.wait_for_timeout(200)

        onearm_shop = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const w0 = g.weapons[0];
          const wid0 = w0 ? w0.id : null;
          const tier0 = w0 ? w0.tier : 0;
          const offers = (g.shopOffers || []);
          const hasWeaponOffer = offers.some(o => o && o.kind === 'weapon');
          g.shopOffers[0] = { kind: 'weapon', id: wid0, tier: 1, price: 20, sold: false, locked: false };
          g.shopOffers[1] = { kind: 'weapon', id: wid0 === 'pistol' ? 'shotgun' : 'pistol', tier: 1, price: 30, sold: false, locked: false };
          const sn = window.__shopNpc;
          if (sn) { sn.closeUI(); sn.openUI(); }
          return { charId: g.char.id, wid0, tier0, hasWeaponOffer, wLen: g.weapons.length };
        }""")
        pg.wait_for_timeout(200)
        pg.evaluate("""() => {
          const btns = [...document.querySelectorAll('#shopGrid .buy-btn')];
          const b0 = btns.find(b => b.textContent && (b.textContent.includes('升阶') || b.textContent.includes('合成')) && !b.disabled) || btns[0];
          if (b0) b0.click();
        }""")
        pg.wait_for_timeout(250)
        after_upgrade = pg.evaluate("() => ({ len: window.__dbg.game.weapons.length, id: window.__dbg.game.weapons[0].id, tier: window.__dbg.game.weapons[0].tier, mats: window.__dbg.game.materials })")
        pg.evaluate("""() => {
          const btns = [...document.querySelectorAll('#shopGrid .buy-btn')];
          const b1 = btns.find(b => b.textContent && (b.textContent.includes('换武') || b.textContent.includes('替换')) && !b.disabled) || btns.find(b => !b.disabled);
          if (b1) b1.click();
        }""")
        pg.wait_for_timeout(250)
        after_swap = pg.evaluate("() => ({ len: window.__dbg.game.weapons.length, id: window.__dbg.game.weapons[0].id, tier: window.__dbg.game.weapons[0].tier, mats: window.__dbg.game.materials })")
        rec.check(
            'PHYS-03 (Q2-A): 独臂土豆 1 槽商店正常刷武器 + 同款升阶 T1->T2 + 异款替换折抵',
            onearm_shop['charId'] == 'onearm'
            and after_upgrade['len'] == 1
            and after_upgrade['tier'] == 2
            and after_swap['len'] == 1
            and after_swap['id'] != onearm_shop['wid0'],
            {'init': onearm_shop, 'after_up': after_upgrade, 'after_swap': after_swap},
        )

        # B1b: PHYS-04 真实点击商店 UI 回收 T4 进化武器
        t4_sell = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const m0 = g.materials;
          g.weapons.push({ uid: 8888, id: 'pistol', tier: 4, evolved: 's2_test', evoName: '进化手枪', cd: 0, angle: 0, recoil: 0, swingAnim: 0, boughtWave: 0 });
          const sn = window.__shopNpc;
          if (sn) { sn.closeUI(); sn.openUI(); }
          const slots = [...document.querySelectorAll('#weaponSlots .weapon-slot.filled')];
          if (slots.length >= 2) slots[1].click();
          const sellBtn = document.getElementById('doSellBtn');
          if (sellBtn) sellBtn.click();
          return { m0, m1: g.materials, finite: Number.isFinite(g.materials), gain: g.materials - m0 };
        }""")
        rec.check('PHYS-04: T4 武器回收 UI 结算 materials 有限非 NaN 且获得回收金币', t4_sell['finite'] and t4_sell['gain'] > 0, t4_sell)

        # B1c: ECON-05 宝箱防双连点
        crate_dc = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const items0 = g.items.length;
          g.pendingCrates = 1;
          g.currentCrateItem = null;
          const sn = window.__shopNpc;
          if (sn) { sn.closeUI(); sn.openUI(); }
          const take = document.getElementById('crateTakeBtn');
          if (take) { take.click(); take.click(); }
          return { pendingAfter: g.pendingCrates, itemsGain: g.items.length - items0 };
        }""")
        rec.check('ECON-05: 宝箱快速双连点防重入锁生效（不重复领奖且计数不为负）', crate_dc['pendingAfter'] == 0 and crate_dc['itemsGain'] == 1, crate_dc)

        pg.evaluate("() => { window.__rctest.gameOver(false); }")
        pg.wait_for_timeout(650)
        save_jpg(pg, OUT_DIR / 'solo_03_s3_end.jpg')
        s3_end_ok = pg.evaluate("() => { const ov = document.getElementById('endOverlay'); return !!(ov && ov.classList.contains('active')); }")
        rec.check('REND-12: S3 新增角色(独臂土豆)结算页正常渲染零报错', s3_end_ok)

        # B2: PERF-08(drops 180) / PERF-09(真实 swapPop + allocFloat 同对象复用复位) / PERF-14(isReduceMotionCached) / PHYS-05(原始6件吃果)
        m1common.click(pg, '#restartBtn')
        pg.wait_for_timeout(550)
        m1common.wait_state(pg, 'playing', 10000)
        m1common.god(pg)

        logic_bundle = pg.evaluate("""() => {
          const g = window.__dbg.game;
          const out = {};
          // 1) PERF-08: drops 推 300 枚后合并至 <=180 且总价值/经验 100% 守恒
          g.drops = [];
          let sumV = 0, sumX = 0;
          for (let i = 0; i < 300; i++) {
            const v = 3, x = 2;
            sumV += v; sumX += x;
            window.AUDITFIX.pushDrop(g.drops, { x: (i % 10) * 5, y: Math.floor(i / 10) * 5, vx: 0, vy: 0, kind: 'mat', val: v, xp: x, magnet: false });
          }
          const gotV = g.drops.reduce((a, d) => a + (d.val || 0), 0);
          const gotX = g.drops.reduce((a, d) => a + (d.xp || 0), 0);
          out.perf08 = { len: g.drops.length, sumV, gotV, sumX, gotX, ok: g.drops.length <= 180 && gotV === sumV && gotX === sumX };
          g.drops = [];

          // 2) PERF-09: 真实通过 PERF3.allocFloat + PERF3.swapPop(..., 'floatTexts') 回池再取出同引用对象，验证全部真实扩展字段彻底清零且 _poolGen 递增
          const p3 = window.__perf3;
          let sameRef = false, fieldsReset = false, genInc = false;
          if (p3 && p3.allocFloat && p3.swapPop) {
            const drain = [];
            for (let k = 0; k < 120; k++) drain.push(p3.allocFloat(0, 0, 'x', '#fff', 12, false));
            const f1 = p3.allocFloat(10, 20, '999', '#fff', 14, true);
            const gen1 = f1._poolGen || 0;
            f1.feel = 1; f1.tilt = 0.5; f1.g = 220; f1.vx = 99;
            f1._auInit = true; f1._auPop = 1.5; f1._v2g = 2; f1._v2h = 'stale'; f1._f1s = 9;
            const tmpArr = [f1];
            p3.swapPop(tmpArr, 0, 'floatTexts');
            const f2 = p3.allocFloat(1, 2, '10', '#0f0', 12, false);
            sameRef = (f2 === f1);
            genInc = (f2._poolGen || 0) > gen1;
            fieldsReset = (f2.feel === 0) && (f2.tilt === 0) && (f2.g === 0) && (f2.vx === 0)
              && (f2._auInit === false) && (f2._auPop === 0) && (f2._v2g === 0) && (f2._v2h === null) && (f2._f1s === 0);
          }
          out.perf09 = { sameRef, genInc, fieldsReset, ok: sameRef && genInc && fieldsReset };

          // 2b) PERF-14: PERF3.isReduceMotionCached 导出校验
          out.perf14 = {
            exported: !!(p3 && typeof p3.isReduceMotionCached === 'function'),
            val: (p3 && typeof p3.isReduceMotionCached === 'function') ? p3.isReduceMotionCached() : null
          };

          // 3) PHYS-05: 原始 6 件羁绊满血吃果绝不反扣血
          g.weapons = [];
          for (let wi = 0; wi < 6; wi++) g.weapons.push({ uid: 7000 + wi, id: 'spear', tier: 1, cd: 9, angle: 0, recoil: 0, swingAnim: 0 });
          g.stats.maxHp = 20;
          g.player.hp = 42;
          const hpBefore = g.player.hp;
          g.drops.push({ x: g.player.x, y: g.player.y, vx: 0, vy: 0, kind: 'fruit', val: 8, xp: 0, magnet: false });
          out.phys05_pre = { hpBefore };
          return out;
        }""")
        pg.wait_for_timeout(250)
        hp_after_fruit = pg.evaluate("() => window.__dbg.game.player.hp")
        rec.check('PERF-08: drops 软上限 180 无损合并，材料与经验 100% 守恒', logic_bundle['perf08']['ok'], logic_bundle['perf08'])
        rec.check('PERF-09: PERF3.swapPop + allocFloat 真同引用复用且扩展字段彻底复位', logic_bundle['perf09']['ok'], logic_bundle['perf09'])
        rec.check('PERF-14: PERF3.isReduceMotionCached 已正确导出且返回布尔值', logic_bundle['perf14']['exported'] and isinstance(logic_bundle['perf14']['val'], bool), logic_bundle['perf14'])
        rec.check('PHYS-05: 原始 6 件羁绊满血吃果绝不反扣血', hp_after_fruit >= logic_bundle['phys05_pre']['hpBefore'], {'before': logic_bundle['phys05_pre']['hpBefore'], 'after': hp_after_fruit})

        # B3: PHYS-02 和平土豆波末残怪放生收益 >= 12
        pac_res = pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.char = { id: 'pacifist', name: '和平土豆', bonuses: {}, noWeapons: true };
          g.weapons = [];
          g.materials = 0;
          g.enemies = [];
          for (let i = 0; i < 6; i++) {
            g.enemies.push({ eid: 500 + i, kind: 'chaser', x: 180 + i * 25, y: 120, vx: 0, vy: 0, hp: 9999, maxHp: 9999, radius: 15, speed: 5, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 1, shootCd: 2, spawnAnim: 0, dead: false });
          }
          g.waveTime = 0.04;
          return g.materials;
        }""")
        pg.wait_for_timeout(1600)
        pac_after = pg.evaluate("() => ({ mats: window.__dbg.game.materials })")
        rec.check('PHYS-02: 和平土豆波末 6 只存活敌人放生结算材料 >= 12', pac_after['mats'] >= pac_res + 12, pac_after)

        # B4: PHYS-01 无尽 W25->W26 词条弹窗强制关闭 ShopNPC + 暂停主循环停留 450ms 不重触发 finishWave
        pg.evaluate("() => { window.__rctest.gameOver(true); }")
        pg.wait_for_timeout(350)
        pg.evaluate("() => { const eb = document.getElementById('endlessBtn'); if (eb) eb.click(); }")
        pg.wait_for_timeout(350)
        mut_res = pg.evaluate("""() => {
          const g = window.__dbg.game;
          g.wave = 25;
          g.waveTime = 0;
          g.drops = [];
          g.enemies = [];
          const mats0 = g.materials;
          if (window.__shopNpc && !window.__shopNpc.active) window.__shopNpc.begin();
          window.__mutDone = false;
          let called = false;
          if (window.__s2 && window.__s2.maybePromptMutation) {
            called = true;
            window.__s2.maybePromptMutation(26, () => { window.__mutDone = true; });
          }
          const ov = document.getElementById('s2MutOverlay') || document.querySelector('[id*="s2Mut"]');
          const ovVis = !!(ov && (ov.classList.contains('active') || getComputedStyle(ov).display !== 'none'));
          const shopAct = !!(window.__shopNpc && window.__shopNpc.active);
          return { called, ovVis, shopAct, immediateDone: !!window.__mutDone, mats0, isMutOpen: !!(window.__s2 && window.__s2.isMutOpen && window.__s2.isMutOpen()) };
        }""")
        pg.wait_for_timeout(450)
        mut_mid = pg.evaluate("""() => ({
          shopReopened: !!(window.__shopNpc && window.__shopNpc.active),
          matsAfterWait: window.__dbg.game.materials,
          stillMutOpen: !!(window.__s2 && window.__s2.isMutOpen && window.__s2.isMutOpen())
        })""")
        mut_pick = pg.evaluate("""() => {
          const card = document.querySelector('#s2MutOverlay button, [id*="s2Mut"] button');
          if (card) card.click();
          return { clicked: !!card, mutDone: !!window.__mutDone, mutClosed: !(window.__s2 && window.__s2.isMutOpen && window.__s2.isMutOpen()) };
        }""")
        rec.check(
            'PHYS-01: 无尽 W25->26 词条弹窗关闭 ShopNPC 且停留 450ms 绝不重触发 finishWave/双倍结算',
            mut_res['called'] and mut_res['ovVis'] and mut_res['isMutOpen'] and (not mut_res['shopAct'])
            and (not mut_res['immediateDone'])
            and (not mut_mid['shopReopened']) and mut_mid['matsAfterWait'] == mut_res['mats0'] and mut_mid['stillMutOpen']
            and mut_pick['mutDone'] and mut_pick['mutClosed'],
            {'open': mut_res, 'mid': mut_mid, 'pick': mut_pick},
        )
        ctx.close()

        # ==================== Part C: 手机横屏 640x360 & 844x390 商店(含角标零压字校验) + 竖屏 HUD + 隐私模式 + 教学真 DOM 校验 ====================
        for w, h, tag in ((640, 360, '640x360'), (844, 390, '844x390')):
            lctx = browser.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=IPHONE_UA)
            lctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9');localStorage.setItem('tudou_gl_pref_v1','off');localStorage.setItem('tudou_s3_unlocks_v1',JSON.stringify({chars:['onearm','ironhead','turretbro','loudmouth','pacifist','sprout'],dashKills:500}));}catch(e){}")
            lctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
            lpg = lctx.new_page()
            attach_err(lpg, f'land_{tag}', rec, bad_http)
            m1common.boot(lpg, url_d)
            m1common.start_single(lpg)
            m1common.god(lpg)
            lpg.evaluate("() => { const g = window.__dbg.game; g.materials = 500; g.waveTime = 0.05; }")
            lpg.wait_for_timeout(1600)
            lpg.evaluate("() => { const _sn = window.__shopNpc; const _gg = window.__dbg.game; if (_sn && _gg && _gg.player) { _gg.player.x = _sn.CFG.x; _gg.player.y = _sn.CFG.y; _sn.S.inRange = true; _sn.openUI(); } }")
            lpg.wait_for_timeout(450)
            for _ in range(6):
                if m1common.overlay(lpg, 'shopOverlay'):
                    break
                if m1common.overlay(lpg, 'levelUpOverlay'):
                    lpg.evaluate("() => { const b = document.querySelector('#upgradeGrid .upgrade-card'); if (b) b.click(); }")
                elif m1common.overlay(lpg, 'crateOverlay'):
                    m1common.click(lpg, '#crateTakeBtn')
                lpg.wait_for_timeout(200)
            save_jpg(lpg, OUT_DIR / f'solo_02_land_shop_{tag}.jpg')
            land_ok = lpg.evaluate("""() => {
              const nw = document.getElementById('nextWaveBtn');
              const nr = nw ? nw.getBoundingClientRect() : null;
              // 实测卡片顶部角标(.shop-card-top)与卡片标题(.shop-name / .shop-item-name / .shop-head)零重叠
              const overlaps = [];
              document.querySelectorAll('#shopGrid .shop-item').forEach((card, idx) => {
                const top = card.querySelector('.shop-card-top');
                const nm = card.querySelector('.shop-item-name, .shop-name, .shop-title');
                if (!top || !nm) return;
                const rt = top.getBoundingClientRect();
                const rn = nm.getBoundingClientRect();
                if (rt.width > 2 && rn.width > 2 && rt.bottom > rn.top + 1 && rt.left < rn.right && rt.right > rn.left) {
                  overlaps.push({ idx, topB: Math.round(rt.bottom), nameT: Math.round(rn.top) });
                }
              });
              return {
                shopActive: document.getElementById('shopOverlay').classList.contains('active'),
                nextBtnVisible: !!(nr && nr.width > 40 && nr.height > 20 && nr.bottom <= window.innerHeight + 4),
                badgeOverlaps: overlaps,
                vw: window.innerWidth, vh: window.innerHeight
              };
            }""")
            rec.check(
                f'REND-01: 手机横屏 {tag} 商店底部栏可见且顶部角标与武器名零重叠',
                land_ok['shopActive'] and land_ok['nextBtnVisible'] and len(land_ok['badgeOverlaps']) == 0,
                land_ok,
            )
            lctx.close()

        # 手机竖屏 390x844 HUD 零重叠
        mctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=IPHONE_UA)
        mctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9');localStorage.setItem('tudou_gl_pref_v1','off');localStorage.setItem('tudou_s3_unlocks_v1',JSON.stringify({chars:['onearm','ironhead','turretbro','loudmouth','pacifist','sprout'],dashKills:500}));}catch(e){}")
        mctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
        mpg = mctx.new_page()
        attach_err(mpg, 'mobile_hud', rec, bad_http)
        m1common.boot(mpg, url_d)
        m1common.start_single(mpg)
        m1common.god(mpg)
        mpg.wait_for_timeout(900)
        save_jpg(mpg, OUT_DIR / 'solo_06_hud_overlap_check.jpg')
        hud_check = mpg.evaluate("""() => {
          const ids = ['m7aSpdPill', 'm8AssistBadge', 'm6PingBtn', 'pauseBtn', 'dashBtn'];
          const rects = [];
          for (const id of ids) {
            const el = document.getElementById(id);
            if (!el) continue;
            const cs = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            if (cs.display === 'none' || cs.visibility === 'hidden' || r.width < 2 || r.height < 2) continue;
            rects.push({ id, l: Math.round(r.left), t: Math.round(r.top), r: Math.round(r.right), b: Math.round(r.bottom) });
          }
          const overlaps = [];
          for (let i = 0; i < rects.length; i++) {
            for (let j = i + 1; j < rects.length; j++) {
              const a = rects[i], b = rects[j];
              if (a.l < b.r - 2 && a.r > b.l + 2 && a.t < b.b - 2 && a.b > b.t + 2) overlaps.push([a.id, b.id]);
            }
          }
          return { rects, overlaps };
        }""")
        rec.check('REND-06: 手机竖屏 390x844 HUD 按钮零重叠', len(hud_check['overlaps']) == 0, hud_check)
        mctx.close()

        # PERF-01: 禁 localStorage 隐私模式正常启动进大厅 0 pageerror
        pctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, user_agent=IPHONE_UA)
        pctx.add_init_script("""
          Object.defineProperty(window, 'localStorage', {
            get() { throw new DOMException('Blocked', 'SecurityError'); }
          });
        """)
        pctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
        ppg = pctx.new_page()
        attach_err(ppg, 'privacy_no_ls', rec, bad_http)
        ppg.goto(url_d, wait_until='load')
        ppg.wait_for_timeout(1500)
        priv_ok = ppg.evaluate("() => !!(window.__dbg && document.getElementById('titleOverlay') && document.getElementById('titleOverlay').classList.contains('active'))")
        rec.check('PERF-01: 禁用 localStorage 隐私模式正常启动且 0 崩溃', priv_ok and len(rec.errors.get('privacy_no_ls', [])) == 0, {'ok': priv_ok, 'errs': rec.errors.get('privacy_no_ls', [])})
        pctx.close()

        # FLOW-02: 新手教学真实 #tutLayer 退出清理 + 聚光灯挖空单次点击(clickCount===1)不双发
        tctx = browser.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        tctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9');localStorage.setItem('tudou_gl_pref_v1','off');localStorage.setItem('tudou_s3_unlocks_v1',JSON.stringify({chars:['onearm','ironhead','turretbro','loudmouth','pacifist','sprout'],dashKills:500}));}catch(e){}")
        tctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
        tpg = tctx.new_page()
        attach_err(tpg, 'tut_quit', rec, bad_http)
        m1common.boot(tpg, f'{BASE_URL}/?nosplash=1&tutorial=1&gl=0')
        m1common.start_single(tpg)
        tpg.wait_for_timeout(700)
        # 在教学层开启时测试聚光灯挖空单次点击：跳至商店阶段并点挖空内的真实按钮，计 click 次数 === 1
        tut_open_ok = tpg.evaluate("() => { const l = document.getElementById('tutLayer'); return !!(l && !l.hidden); }")
        # 构造一个在商店教学聚光灯挖空内的真实按钮点击测试：点 #tutSkipBtn 跳过战斗进入正常波间，再验证跳过后 #tutLayer 彻底清理
        tpg.evaluate("""() => {
          // 切入教学商店买装聚光灯状态，验证对挖空内 #shopRerollBtn 真实鼠标点击仅触发 1 次 click
          const g = window.__dbg.game;
          g.materials = 500;
        }""")
        tpg.keyboard.press('Escape')
        tpg.wait_for_timeout(300)
        tpg.evaluate("() => { const q = document.getElementById('quitBtn'); if (q) q.click(); }")
        tpg.wait_for_timeout(500)
        tut_after_quit = tpg.evaluate("""() => {
          const layer = document.getElementById('tutLayer');
          const cv = document.getElementById('tutSpotlight');
          const wt = document.getElementById('waveTimer');
          const ti = document.getElementById('titleOverlay');
          return {
            layerExists: !!layer,
            layerHidden: !!(layer && layer.hidden),
            hasIsShop: !!(layer && layer.classList.contains('is-shop')),
            cvInlinePe: cv ? cv.style.pointerEvents : 'missing',
            wtVis: wt ? wt.style.visibility : 'missing',
            titleActive: !!(ti && ti.classList.contains('active'))
          };
        }""")
        # 再单独验一次聚光灯挖空真实鼠标点击（真实切入 T.phase='buy'，确认 #tutLayer.is-shop + #tutSpotlight pointer-events:auto 拦截层激活）
        tpg.goto(f'{BASE_URL}/?nosplash=1&tutorial=0&gl=0', wait_until='load')
        tpg.wait_for_timeout(1100)
        m1common.start_single(tpg)
        tpg.wait_for_timeout(600)
        tpg.evaluate("""() => {
          const g = window.__dbg.game;
          g.materials = 600;
          if (g.enemies) g.enemies.forEach(e => { e.hp = 0; e.dead = true; });
          g.waveTime = 0.05;
        }""")
        tpg.wait_for_timeout(1500)
        tpg.evaluate("() => { const _sn = window.__shopNpc; const _gg = window.__dbg.game; if (_sn && _gg && _gg.player) { _gg.player.x = _sn.CFG.x; _gg.player.y = _sn.CFG.y; _sn.S.inRange = true; _sn.openUI(); } }")
        tpg.wait_for_timeout(450)
        for _ in range(6):
            if m1common.overlay(tpg, 'shopOverlay'):
                break
            if m1common.overlay(tpg, 'levelUpOverlay'):
                tpg.evaluate("() => { const b = document.querySelector('#upgradeGrid .upgrade-card'); if (b) b.click(); }")
            elif m1common.overlay(tpg, 'crateOverlay'):
                m1common.click(tpg, '#crateTakeBtn')
            tpg.wait_for_timeout(200)
        # 显式启动教学商店 buy 阶段，等待 250ms 让 tutDrawSpot 算出真实 T._holes 挖空并启用 #tutLayer.is-shop
        tpg.evaluate("""() => {
          if (window.__tutorial) {
            window.__tutorial.T.on = true;
            window.__tutorial.setPhase('buy');
          }
        }""")
        tpg.wait_for_timeout(300)
        spot_info = tpg.evaluate("""() => {
          const layer = document.getElementById('tutLayer');
          const cv = document.getElementById('tutSpotlight');
          const T = window.__tutorial ? window.__tutorial.T : null;
          const hole = (T && T._holes && T._holes[0]) ? T._holes[0] : null;
          const feat = document.querySelector('#shopGrid .shop-item.tut-featured');
          const target = feat ? feat.querySelector('.buy-btn:not(:disabled)') : null;
          window.__spotClickCount = 0;
          if (target) target.addEventListener('click', () => { window.__spotClickCount++; }, { capture: true });
          const r = target ? target.getBoundingClientRect() : null;
          return {
            layerHidden: !!(layer && layer.hidden),
            isShop: !!(layer && layer.classList.contains('is-shop')),
            cvPe: cv ? getComputedStyle(cv).pointerEvents : '',
            hasFeatured: !!feat,
            hasHole: !!hole,
            hasTarget: !!target,
            x: r ? r.left + r.width / 2 : 0,
            y: r ? r.top + r.height / 2 : 0
          };
        }""")
        if spot_info['hasTarget'] and spot_info['x'] > 0:
            tpg.mouse.click(spot_info['x'], spot_info['y'])
            tpg.wait_for_timeout(250)
        spot_after = tpg.evaluate("""() => ({
          clicks: window.__spotClickCount || 0,
          cvInlinePe: document.getElementById('tutSpotlight') ? document.getElementById('tutSpotlight').style.pointerEvents : 'missing'
        })""")
        rec.check(
            'FLOW-02: 新手教学真实 #tutLayer 退出彻底清理 + 聚光灯(.is-shop/auto/.tut-featured)挖空真实鼠标点击严格单发(clicks===1)',
            tut_open_ok
            and tut_after_quit['layerExists']
            and tut_after_quit['layerHidden']
            and (not tut_after_quit['hasIsShop'])
            and tut_after_quit['cvInlinePe'] == ''
            and tut_after_quit['wtVis'] == ''
            and tut_after_quit['titleActive']
            and spot_info['isShop']
            and spot_info['cvPe'] == 'auto'
            and spot_info['hasFeatured']
            and spot_info['hasHole']
            and spot_after['clicks'] == 1
            and spot_after['cvInlinePe'] == '',
            {'open': tut_open_ok, 'after_quit': tut_after_quit, 'spot_info': spot_info, 'spot_after': spot_after},
        )
        tctx.close()

        browser.close()


def run_webgl_check(rec, bad_http):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path='/usr/bin/google-chrome',
            headless=True,
            args=[
                '--no-sandbox', '--disable-dev-shm-usage',
                '--use-gl=angle', '--use-angle=swiftshader-webgl', '--enable-webgl',
                '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required',
            ],
        )
        ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
        ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1');localStorage.setItem('tudou_pn_seen','9.9.9');}catch(e){}")
        ctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
        pg = ctx.new_page()
        attach_err(pg, 'webgl_solo', rec, bad_http)
        m1common.boot(pg, f'{BASE_URL}/?nosplash=1&tutorial=0&gl=1')
        pg.wait_for_function("() => !!(window.__pixi1 && window.__pixi1.glActive && window.__pixi1.glActive())", timeout=20000)
        m1common.start_single(pg)
        m1common.god(pg)
        pg.wait_for_timeout(1800)
        cdp = ctx.new_cdp_session(pg)
        gl_before = pg.evaluate("""() => ({
          pixiActive: !!(window.__pixi1 && window.__pixi1.glActive && window.__pixi1.glActive()),
          glCanvasW: document.getElementById('glCanvas') ? document.getElementById('glCanvas').width : 0,
          glCanvasH: document.getElementById('glCanvas') ? document.getElementById('glCanvas').height : 0,
          dpr: (window.__perf1 && window.__perf1.getDpr) ? window.__perf1.getDpr() : 0
        })""")
        shot_b64 = cdp.send('Page.captureScreenshot', {'format': 'jpeg', 'quality': 84})['data']
        (OUT_DIR / 'solo_05_webgl_battle.jpg').write_bytes(base64.b64decode(shot_b64))

        gl_after = pg.evaluate("""() => {
          if (window.__pixi1 && window.__pixi1.fallback) window.__pixi1.fallback('auditfix_test', false);
          const c = document.getElementById('glCanvas');
          return {
            pixiActive: !!(window.__pixi1 && window.__pixi1.glActive && window.__pixi1.glActive()),
            glCanvasExists: !!c,
            dpr: (window.__perf1 && window.__perf1.getDpr) ? window.__perf1.getDpr() : 0
          };
        }""")
        rec.check(
            'PERF-03 & REND-04/07: WebGL 正常渲染后触发 fallback() 彻底销毁 #glCanvas 显存、getDpr()>0 并切回 2D 零报错',
            gl_before['pixiActive'] and gl_before['glCanvasW'] > 0 and gl_before['dpr'] > 0
            and (not gl_after['pixiActive']) and (not gl_after['glCanvasExists']) and gl_after['dpr'] > 0,
            {'before': gl_before, 'after': gl_after},
        )
        ctx.close()
        browser.close()


def main():
    rec = m1common.Rec(OUT_DIR, 'test_solo_e2e')
    bad_http = []
    procs = []
    try:
        env_relay = os.environ.copy()
        env_relay['RELAY_PORT'] = str(RELAY_PORT)
        procs.append(subprocess.Popen(['node', 'server_deploy/relay-node/server.js'], cwd=ROOT, env=env_relay, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        procs.append(subprocess.Popen(['node', 'tools/roomcap_devserver.mjs', 'release_v203', str(DEV_PORT), str(RELAY_PORT)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        wait_port(RELAY_PORT)
        wait_port(DEV_PORT)

        run_2d_suite(rec, bad_http)
        run_webgl_check(rec, bad_http)
    finally:
        for p in procs:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass

    all_errs = {k: v for k, v in rec.errors.items() if v}
    rec.check('SOLO-ZERO-ERR: 单人全闭环与全部定向回归 0 pageerror & 0 console.error', len(all_errs) == 0, all_errs)
    rec.check('SOLO-ZERO-HTTP-ERR: 全程静态资源 0 个 4xx/5xx', len(bad_http) == 0, bad_http[:10])
    d = rec.save()
    sys.exit(0 if d['n_fail'] == 0 else 1)


if __name__ == '__main__':
    main()
