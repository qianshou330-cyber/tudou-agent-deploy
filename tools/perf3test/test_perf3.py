#!/usr/bin/env python3
"""[PERF3] v2.0.1 流畅版专项独立复测（14 项检查 + 真机报告工具单测 + 手机/电脑截图）。"""
import argparse, json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god

def goto_wave(pg, w):
    pg.evaluate(f"() => {{ window.__dbg.startWave({w}); }}")
    pg.wait_for_timeout(350)
    god(pg)

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def launch_gl(pw):
    return pw.chromium.launch(
        executable_path='/usr/bin/google-chrome',
        headless=True,
        args=[
            '--no-sandbox', '--disable-dev-shm-usage', '--use-gl=angle',
            '--use-angle=swiftshader-webgl', '--enable-webgl',
            '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required',
        ],
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8199/')
    ap.add_argument('--out', default='docs/perf3_build')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'; shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'perf3_test')

    with sync_playwright() as p:
        # ---- Part A: 普通 2D 浏览器（软件渲染保护、UI 开关、零 GC 池、延迟落盘、低血缓存、遥测、?perf3=0）----
        b = launch(p)
        try:
            # 1. 默认环境（软渲染自动跳过 GL）+ 手机 390 完整流程
            ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            errs, gl_reqs, perf_reqs, bad_reqs = [], [], [], []
            pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
            pg.on('request', lambda r: (
                gl_reqs.append(r.url) if ('vendor/pixi' in r.url or 'atlas/m3_world' in r.url) else None,
                perf_reqs.append(r.url) if '/__perf?' in r.url else None,
            ))
            pg.on('response', lambda r: bad_reqs.append((r.status, r.url)) if r.status >= 400 and '/api/lb/' not in r.url and '/region' not in r.url else None)
            boot(pg, a.url + '?nosplash=1&tutorial=0&glrollout=1&glbucket=0')
            pg.wait_for_timeout(800)

            probe = pg.evaluate("() => ({ on: window.__perf3.on, probe: window.__perf3.glProbeInfo, glState: window.__pixi1.glState() })")
            R.check('P1 软渲染设备自动跳过 GL（0 pixi/atlas 请求）',
                    probe['on'] and (not probe['probe']['eligible']) and probe['glState'] == 0 and len(gl_reqs) == 0,
                    {'probe': probe, 'gl_reqs': gl_reqs})

            # 大厅设置弹窗：显示帧率 + 帧率上限按钮存在且可切换
            pg.click('#lfSettingsBtn')
            pg.wait_for_timeout(200)
            pg.click('#paTitleSoundBtn')
            pg.wait_for_timeout(250)
            pg.click('#paTFpsBtn')
            pg.click('#paTFpsCapBtn')
            pg.wait_for_timeout(150)
            pg.screenshot(path=str(shots / 'perf3_settings_m390.jpg'), type='jpeg', quality=86)
            set_st = pg.evaluate("""() => ({
                fpsBtn: document.getElementById('paTFpsBtn')?.textContent,
                capBtn: document.getElementById('paTFpsCapBtn')?.textContent,
                lsHud: localStorage.getItem('tudou_perf3_fps_hud_v1'),
                lsCap: localStorage.getItem('tudou_perf3_fpscap_v1')
            })""")
            R.check('P0/P4 大厅设置「显示帧率」「帧率上限」开关生效并持久化',
                    '已开启' in (set_st['fpsBtn'] or '') and '锁定 60' in (set_st['capBtn'] or '')
                    and set_st['lsHud'] == '1' and set_st['lsCap'] == '60', set_st)
            pg.click('#paTCloseBtn')
            pg.wait_for_timeout(150)

            # 恢复帧率上限为「跟随屏幕」再开战，验证默认 D39
            pg.evaluate("() => { if (window.__perf3.fpsCapMode !== 'auto') window.__perf3.toggleFpsCap(); }")

            # 开战 + 注入 localStorage.setItem 间谍监控战斗内写盘
            start_single(pg); god(pg)
            pg.wait_for_timeout(800)
            pg.evaluate("""() => {
                window.__combatSetItems = [];
                const orig = Storage.prototype.setItem;
                window.__origSetItem = orig;
                Storage.prototype.setItem = function(k, v) {
                    if (window.__dbg && window.__dbg.state === 'playing' && (k === 'tudou_codex_v1' || k === 'tudou_ach_v1' || k === 'tudou_agent_cb1_v1')) {
                        window.__combatSetItems.push(k);
                    }
                    return orig.call(this, k, v);
                };
            }""")

            # 切到第 15 波，制造大量粒子、子弹、伤害飘字、击杀（触发 codex/cb1 save），并降血测低血红晕缓存
            goto_wave(pg, 15)
            pg.evaluate("""() => {
                const g = window.__dbg.game;
                if (g && g.player) g.player.hp = Math.max(1, Math.floor(g.stats.maxHp * 0.2));
                if (window.__m6 && window.__m6.recordEnemyKill) {
                    for (let i = 0; i < 6; i++) window.__m6.recordEnemyKill('chaser');
                }
                if (window.__cb1 && window.__cb1.save) window.__cb1.save();
            }""")
            pg.wait_for_timeout(2400)

            pill_txt = pg.evaluate("() => { const el = document.getElementById('perf3FpsPill'); return el ? { vis: el.style.display, txt: el.textContent } : null; }")
            R.check('P0 战斗中实时帧率胶囊正常显示（无 emoji）',
                    bool(pill_txt and pill_txt['vis'] == 'block' and 'FPS' in pill_txt['txt']), pill_txt)
            pg.screenshot(path=str(shots / 'perf3_w15_pill_m390.jpg'), type='jpeg', quality=86)

            combat_st = pg.evaluate("""() => {
                const s = window.__perf3.st;
                return {
                    predecoded: s.predecoded,
                    swapPops: s.swapPops,
                    poolRecycled: s.poolRecycled,
                    poolReused: s.poolReused,
                    glyphBuilt: s.glyphBuilt,
                    glyphHit: s.glyphHit,
                    vigBaked: s.vigBaked,
                    deferredSaves: s.deferredSaves,
                    flushedBeforePause: s.flushedSaves,
                    combatSetItems: window.__combatSetItems || []
                };
            }""")
            R.check('P2 开战前异步预解码贴图生效', combat_st['predecoded'] > 0, combat_st)
            R.check('P3 热路径 swap-and-pop 与对象池复用生效',
                    combat_st['swapPops'] > 0 and combat_st['poolRecycled'] > 0 and combat_st['poolReused'] > 0, combat_st)
            R.check('P3 TANum 13 字形位图条生效（零 192 缓存整清抖动）',
                    combat_st['glyphBuilt'] > 0, combat_st)
            R.check('P3 低血红晕仅离屏预烘焙 1 次（非每帧 createRadialGradient）',
                    combat_st['vigBaked'] == 1, combat_st)
            R.check('P3 战斗中核心存档 0 次同步落盘（全部进入延迟队列）',
                    len(combat_st['combatSetItems']) == 0 and combat_st['deferredSaves'] > 0, combat_st)

            # 打开暂停菜单：自动 flush 延迟存档 + 截图
            pg.click('#pauseBtn')
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(shots / 'perf3_pause_m390.jpg'), type='jpeg', quality=86)
            flush_st = pg.evaluate("() => ({ flushed: window.__perf3.st.flushedSaves, pauseFps: document.getElementById('pauseFpsBtn')?.textContent, pauseCap: document.getElementById('pauseFpsCapBtn')?.textContent })")
            R.check('P3 暂停时立即批量落盘延迟存档，且暂停菜单双开关同步',
                    flush_st['flushed'] > 0 and '已开启' in (flush_st['pauseFps'] or '') and '跟随屏幕' in (flush_st['pauseCap'] or ''),
                    flush_st)

            # 退出触发 /__perf 上报并检查扩展字段
            pg.click('#quitBtn')
            pg.wait_for_timeout(500)
            beacon = pg.evaluate("() => { const bs = window.__perf1.st.beacons; return bs.length ? bs[bs.length - 1] : null; }")
            bp = (beacon or {}).get('params', {})
            R.check('P0 /__perf 上报含 v2.0.1-perf3 及扩展字段(f9/lf/hz/qt/ch/gr/fc)',
                    bp.get('v') == 'v2.0.1-perf3' and all(k in bp for k in ('f9', 'lf', 'hz', 'qt', 'ch', 'gr', 'fc'))
                    and bp.get('hz', 0) >= 60 and bp.get('ch') == 'balanced',
                    {'beacon': bp, 'reqs': len(perf_reqs)})
            R.check('手机 390 全程 0 pageerror 且 0 个 4xx/5xx 资源失败',
                    len(errs) == 0 and len(bad_reqs) == 0, {'errs': errs, 'bad': bad_reqs})
            ctx.close()

            # 2. 电脑 1280 视口 + 刷新持久化 + ?perf3=0 一键关闭
            ctx = b.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9'); localStorage.setItem('tudou_perf3_fps_hud_v1','1');")
            pg = ctx.new_page()
            errs_d = []
            pg.on('pageerror', lambda e: errs_d.append(str(e)[:180]))
            boot(pg, a.url + '?nosplash=1&tutorial=0')
            start_single(pg); god(pg); goto_wave(pg, 15)
            pg.wait_for_timeout(1200)
            pg.screenshot(path=str(shots / 'perf3_w15_d1280.jpg'), type='jpeg', quality=86)
            R.check('电脑 1280 第 15 波 0 pageerror', len(errs_d) == 0, errs_d)
            # ?perf3=0 开关
            boot(pg, a.url + '?nosplash=1&tutorial=0&perf3=0')
            p3off = pg.evaluate("() => ({ on: window.__perf3.on, glState: window.__pixi1.glState() })")
            R.check('?perf3=0 一键回退关闭且 0 pageerror', (not p3off['on']) and p3off['glState'] == 0 and len(errs_d) == 0, p3off)
            ctx.close()
        finally:
            b.close()

        # ---- Part B: ANGLE WebGL 浏览器测试自动 GL 灰度分桶 + 远程一键关闭熔断 ----
        bgl = launch_gl(p)
        try:
            # 3. 桶外设备（glrollout=0.1, glbucket=50）保持 2D
            ctx = bgl.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            boot(pg, a.url + '?nosplash=1&tutorial=0&glrollout=0.1&glsoft=1&glbucket=50')
            pg.wait_for_timeout(600)
            bout = pg.evaluate("() => ({ mode: window.__perf3.glProbeInfo.mode, glState: window.__pixi1.glState() })")
            R.check('P1 灰度桶外设备(bucket=50, rollout=10%)保持 2D',
                    bout['mode'] == 'bucket_out' and bout['glState'] == 0, bout)
            ctx.close()

            # 4. 桶内设备（glrollout=0.1, glbucket=5, glsoft=1）自动开启 GL + 远程 glRollout=0 立即回退 2D
            ctx = bgl.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=1)
            ctx.add_init_script("localStorage.setItem('tudou_pn_seen','9.9.9');")
            pg = ctx.new_page()
            errs_gl = []
            pg.on('pageerror', lambda e: errs_gl.append(str(e)[:180]))
            boot(pg, a.url + '?nosplash=1&tutorial=0&glrollout=0.1&glsoft=1&glbucket=5&glforce=1')
            pg.wait_for_function("() => window.__pixi1 && window.__pixi1.glActive()", timeout=20000)
            gl_on = pg.evaluate("() => ({ mode: window.__perf3.glProbeInfo.mode, active: window.__pixi1.glActive(), state: window.__pixi1.glState() })")
            # 触发远程 glRollout=0 紧急关闭
            pg.evaluate("() => window.__perf3.applyRemoteGl(0)")
            gl_off = pg.evaluate("() => ({ active: window.__pixi1.glActive(), state: window.__pixi1.glState(), reason: window.__pixi1.st.fallbackReason })")
            R.check('P1 灰度桶内自动启用 GL，且远程 glRollout=0 立即熔断回退 2D',
                    gl_on['mode'] == 'auto' and gl_on['active'] and gl_on['state'] == 1
                    and (not gl_off['active']) and gl_off['state'] == 2 and gl_off['reason'] == 'remote_off' and len(errs_gl) == 0,
                    {'on': gl_on, 'off': gl_off, 'errs': errs_gl})
            ctx.close()
        finally:
            bgl.close()

    # ---- Part C: perf_report.py 兼容性与 D27 灰度放量判定单测 ----
    sample_log = '\n'.join([
        '2026-12-04T10:37:42+00:00 v=fixcheck&w=0&fa=0',
        '2026-12-04T11:00:01+00:00 v=v2-s3-20261204&w=15&fa=42&f5=28&d=1.5&ne=76&c=4&m=4&sw=s&ua=wechat&gl=0',
        '2026-12-04T11:05:01+00:00 v=v2.0.1-perf3&w=15&fa=59&f5=18&d=1.5&ne=76&c=4&m=4&sw=s&ua=wechat&gl=1&f9=22&lf=1&hz=120&qt=h&ch=balanced&gr=&fc=0',
    ] + [
        f'2026-12-04T11:10:{i:02d}+00:00 v=v2.0.1-perf3&w=15&fa=60&f5=17&d=1.5&ne=76&c=8&m=8&sw=s&ua=android&gl=1&f9=20&lf=0&hz=120&qt=h&ch=onearm&gr=&fc=0'
        for i in range(10)
    ])
    with tempfile.NamedTemporaryFile('w', suffix='.log', delete=False, encoding='utf-8') as tf:
        tf.write(sample_log + '\n')
        tf_path = tf.name
    res = subprocess.run([sys.executable, str(ROOT / 'tools' / 'perf_report.py'), '--file', tf_path, '--days', '0'], capture_output=True, text=True)
    pathlib.Path(tf_path).unlink(missing_ok=True)
    R.check('P0 perf_report.py 兼容旧/新字段、忽略 fixcheck、输出 D27 放量建议',
            res.returncode == 0 and '验证探针 1 条' in res.stdout and '可升一档' in res.stdout and 'onearm' in res.stdout,
            {'rc': res.returncode, 'tail': res.stdout[-240:]})

    sys.exit(0 if R.save() else 1)


if __name__ == '__main__':
    main()
