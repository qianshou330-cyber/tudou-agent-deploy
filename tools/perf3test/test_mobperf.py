#!/usr/bin/env python3
"""
[MOBPERF] 手机端流畅度深度优化专项验收（7 项硬指标 + 390x844 修前/修后实机清晰度对照图）。
用法：
  python3 tools/perf3test/test_mobperf.py --url http://127.0.0.1:8214/ --out docs/v202_m_build
"""
import argparse
import io
import json
import pathlib
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot, start_single, god

MOBILE_UA_IOS = (
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) '
    'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1'
)
MOBILE_UA_WX = (
    'Mozilla/5.0 (Linux; Android 13; 2210132C) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36 MicroMessenger/8.0.48'
)


def launch_gl(pw):
    return pw.chromium.launch(
        executable_path='/usr/bin/google-chrome',
        headless=True,
        args=[
            '--no-sandbox', '--disable-dev-shm-usage',
            '--use-gl=angle', '--use-angle=swiftshader',
            '--enable-webgl', '--ignore-gpu-blocklist',
            '--disable-background-timer-throttling',
            '--disable-renderer-backgrounding',
            '--disable-backgrounding-occluded-windows',
        ],
    )


def get_font(sz=16):
    for p in (
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    ):
        if pathlib.Path(p).exists():
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def make_compare_jpg(before_bytes: bytes, after_bytes: bytes, out_jpg: pathlib.Path, title_l: str, title_r: str):
    im_l = Image.open(io.BytesIO(before_bytes)).convert('RGB')
    im_r = Image.open(io.BytesIO(after_bytes)).convert('RGB')
    w, h = im_l.size
    if im_r.size != (w, h):
        im_r = im_r.resize((w, h), Image.Resampling.LANCZOS)
    hdr = 48
    gap = 12
    canvas = Image.new('RGB', (w * 2 + gap, h + hdr), (16, 18, 26))
    draw = ImageDraw.Draw(canvas)
    fnt = get_font(20)
    draw.rectangle([0, 0, w, hdr], fill=(120, 28, 52))
    draw.rectangle([w + gap, 0, w * 2 + gap, hdr], fill=(18, 92, 62))
    draw.text((14, 12), title_l, fill=(255, 255, 255), font=fnt)
    draw.text((w + gap + 14, 12), title_r, fill=(255, 255, 255), font=fnt)
    canvas.paste(im_l, (0, hdr))
    canvas.paste(im_r, (w + gap, hdr))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, format='JPEG', quality=88)
    return out_jpg


MEASURE_JS = r"""async ({ frames }) => {
  const g = window.__dbg.game;
  const kinds = ['chaser','spitter','sniper','bruiser','charger','swarmer','healer','bomber','ghost','shielder'];
  g.wave = 15; g.waveTimer = 55;
  g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0;
  g.player.hp = 99999; g.player.maxHp = 99999;
  g.enemies = []; g.drops = []; g.trees = []; g.bullets = []; g.enemyBullets = []; g.particles = []; g.floatTexts = [];
  for (let i = 0; i < 75; i++) {
    const a = i * 2.39996, r = 55 + Math.sqrt(i / 75) * 340;
    g.enemies.push({
      eid: 80000 + i, id: 80000 + i, kind: kinds[i % kinds.length],
      x: Math.max(-620, Math.min(620, Math.cos(a) * r)),
      y: Math.max(-620, Math.min(620, Math.sin(a) * r)),
      vx: 0, vy: 0, radius: 16, hp: 99999, maxHp: 99999,
      dmg: 1, speed: 0, color: '#f472b6', hitFlash: 0, _wf: 0,
      spawnAnim: 0, aiState: 'move', aiTimer: 99, dead: false, s2Freeze: 0,
      elite: (i % 15 === 0), boss: false
    });
  }
  for (let i = 0; i < 10; i++) {
    const a = (Math.PI * 2 * i) / 10;
    g.trees.push({ x: Math.cos(a) * 240, y: Math.sin(a) * 240, hp: 100, maxHp: 100, hitFlash: 0, radius: 22 });
  }
  for (let i = 0; i < 45; i++) {
    const a = i * 1.9, r = 45 + (i / 45) * 340;
    g.drops.push({ x: Math.cos(a) * r, y: Math.sin(a) * r, kind: i % 8 === 0 ? 'fruit' : 'mat', val: 2, xp: 2, magnet: false });
  }
  for (let i = 0; i < 30; i++) {
    const a = (Math.PI * 2 * i) / 30;
    g.bullets.push({ x: Math.cos(a) * 120, y: Math.sin(a) * 120, vx: 0, vy: 0, dmg: 1, radius: 5, life: 99, color: '#fde047', tier: 2, hitSet: new Set() });
  }
  for (let i = 0; i < 16; i++) {
    const a = (Math.PI * 2 * i) / 16;
    g.enemyBullets.push({ x: Math.cos(a) * 160, y: Math.sin(a) * 160, vx: 0, vy: 0, dmg: 1, radius: 6, life: 99, color: '#f43f5e', ek: 'spitter' });
  }
  for (let i = 0; i < 50; i++) {
    g.particles.push({ x: (Math.random() - 0.5) * 300, y: (Math.random() - 0.5) * 500, vx: 0, vy: 0, r: 4, life: 99, maxLife: 99, color: '#fbbf24' });
  }
  for (let i = 0; i < 24; i++) {
    g.floatTexts.push({ x: (Math.random() - 0.5) * 280, y: (Math.random() - 0.5) * 420, text: String(24 + i * 7), color: i % 3 === 0 ? '#fde047' : '#ffffff', size: i % 3 === 0 ? 22 : 16, crit: i % 3 === 0, life: 99, maxLife: 99, vy: 0 });
  }
  for (const w of (g.weapons || [])) w.cd = 999;

  const dts = [];
  let last = performance.now();
  const WARM = 16;
  for (let f = 0; f < frames + WARM; f++) {
    g.player.x = 0; g.player.y = 0; g.camera.x = 0; g.camera.y = 0; g.waveTimer = 55;
    let c = 0;
    for (const en of g.enemies) {
      if (Math.abs(en.x) < 260 && Math.abs(en.y) < 480) {
        en.hitFlash = 0.11; en._wf = 2; en._wfCrit = (c % 3 === 0);
        if (window.HITPERF && window.HITPERF.on && f % 3 === 0) {
          window.HITPERF.onHit(en, 0, 0, c % 3 === 0, false);
        }
        if (++c >= 20) break;
      }
    }
    await new Promise(r => requestAnimationFrame(r));
    const now = performance.now();
    if (f >= WARM) dts.push(now - last);
    last = now;
  }
  dts.sort((a, b) => a - b);
  const avg = dts.reduce((s, x) => s + x, 0) / dts.length;
  const cv = document.getElementById('gameCanvas');
  const snow = document.getElementById('theme1Snow');
  const res = performance.getEntriesByType('resource');
  const monSheets = res.filter(r => /art\/monsters\//.test(r.name) && /\.(webp|png)/.test(r.name)).map(r => r.name.replace(/^.*art\/monsters\//, ''));
  return {
    avg: +avg.toFixed(2),
    p50: +dts[Math.floor(dts.length * 0.5)].toFixed(1),
    p95: +dts[Math.min(dts.length - 1, Math.floor(dts.length * 0.95))].toFixed(1),
    fps: +(1000 / avg).toFixed(1),
    cv: cv ? `${cv.width}x${cv.height}` : '',
    dpr: window.__perf1 && window.__perf1.st ? window.__perf1.st.dpr : null,
    snowSize: snow ? [snow.width, snow.height] : null,
    monSheets,
    mbSt: window.__mobperf ? Object.assign({}, window.__mobperf.st) : null,
    hpSt: window.__hitperf ? Object.assign({}, window.__hitperf.st) : null,
    p3St: window.__perf3 ? Object.assign({}, window.__perf3.st) : null,
  };
}"""


def open_mobile_page(b, url, vw, vh, dpr, ua, extra_init=''):
    ctx = b.new_context(
        viewport={'width': vw, 'height': vh},
        device_scale_factor=dpr,
        user_agent=ua,
        is_mobile=True,
        has_touch=True,
    )
    ctx.add_init_script(
        "Object.defineProperty(Navigator.prototype, 'webdriver', { get: () => false });"
        "try { localStorage.setItem('tudou_agent_guide_seen_v1', '1'); localStorage.setItem('tudou_pn_seen', '9.9.9'); } catch (e) {}"
        + extra_init
    )
    pg = ctx.new_page()
    errs, bad_reqs, mon_reqs = [], [], []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('request', lambda req: mon_reqs.append(req.url.split('art/monsters/')[-1]) if 'art/monsters/' in req.url and ('.webp' in req.url or '.png' in req.url) else None)
    pg.on('response', lambda r: bad_reqs.append((r.status, r.url)) if r.status >= 400 and '/__perf' not in r.url and '/api/lb/' not in r.url else None)
    boot(pg, url)
    return ctx, pg, errs, bad_reqs, mon_reqs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8214/')
    ap.add_argument('--out', default='docs/v202_m_build')
    ap.add_argument('--expect-ver', default='2.0.2')
    a = ap.parse_args()

    out = pathlib.Path(a.out)
    shots = out / 'shots'
    shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'mobperf_test')
    all_errs, all_bad = [], []
    bench = {}

    with sync_playwright() as p:
        # ---- Part 1: 手机 390x844 (iPhone DPR=2) & 412x915 (微信安卓 DPR=3) 修前 vs 修后硬对比 ----
        b = launch(p)
        try:
            # 1a. 390x844 DPR=2 修前 (?mobperf=0)
            ctx0, pg0, e0, r0, _m0 = open_mobile_page(b, a.url + '?nosplash=1&tutorial=0&gl=0&q=high&autodpr=0&mobperf=0', 390, 844, 2, MOBILE_UA_IOS)
            start_single(pg0); god(pg0); pg0.wait_for_timeout(1200)
            m390_before = pg0.evaluate(MEASURE_JS, {'frames': 36})
            shot_before = pg0.screenshot(type='png')
            ctx0.close()
            all_errs += e0; all_bad += r0

            # 1b. 390x844 DPR=2 修后 (默认开启 MOBPERF)
            ctx1, pg1, e1, r1, mon_reqs_after = open_mobile_page(b, a.url + '?nosplash=1&tutorial=0&gl=0&q=high&autodpr=0', 390, 844, 2, MOBILE_UA_IOS)
            start_single(pg1); god(pg1); pg1.wait_for_timeout(1400)
            m390_after = pg1.evaluate(MEASURE_JS, {'frames': 36})
            m390_after['monSheets'] = mon_reqs_after
            shot_after = pg1.screenshot(type='png')

            # 同页测波间商店空闲预烘焙 + 防波间商店误回升 + 震动节流 + 空间哈希软分离 + 缓存 rect
            extra_checks = pg1.evaluate("""async () => {
              const mb = window.__mobperf;
              const g = window.__dbg.game;
              // 1) 防波间商店误回升：清怪模拟空场/商店
              const saved = g.enemies.slice();
              g.enemies.length = 0;
              const upBlockedEmpty = !mb.allowDprUp(g);
              g.enemies = saved;
              // 2) 空间哈希软分离：重叠加压两只同位置怪后分离
              const eA = g.enemies[0], eB = g.enemies[1];
              eA.x = 10; eA.y = 10; eB.x = 12; eB.y = 10;
              const sepOk = mb.separateEnemies(g.enemies, 0.58);
              const distAfter = Math.hypot(eA.x - eB.x, eA.y - eB.y);
              // 3) 震动 120ms 节流（先等 150ms 确保此前战斗震动冷却结束）
              await new Promise(r => setTimeout(r, 150));
              const v1 = mb.canVibrate();
              const v2 = mb.canVibrate();
              const v3 = mb.canVibrate();
              // 4) 音频 12 声道保护
              const fakeVoices = { shot_smg: Array.from({length: 14}, () => ({ end: 999 })) };
              const sfxNormalBlocked = !mb.audioCanPlay('shot_smg', fakeVoices, 10, false);
              const sfxCritAllowed = mb.audioCanPlay('hurt', fakeVoices, 10, false);
              // 5) 缓存 canvas rect
              const cv = document.getElementById('gameCanvas');
              mb.getCanvasRect(cv);
              const hitBefore = mb.st.rectCacheHits;
              mb.getCanvasRect(cv);
              const hitAfter = mb.st.rectCacheHits;
              // 6) 波间空闲预烘焙下一场景（第 5 波结束 → 预烘场景 1）
              g.wave = 5;
              const preBefore = mb.st.prebakeCount;
              mb.scheduleIdle(() => { if (window.__hitfx && window.__hitfx.prebakeNext) window.__hitfx.prebakeNext(window.__dbg.arenaTex); }, 10);
              await new Promise(r => setTimeout(r, 700));
              const preAfter = mb.st.prebakeCount;
              return {
                upBlockedEmpty,
                sepOk,
                distAfter: +distAfter.toFixed(2),
                vib: [v1, v2, v3, mb.st.vibThrottled],
                sfxNormalBlocked,
                sfxCritAllowed,
                rectHitDelta: hitAfter - hitBefore,
                prebakeDelta: preAfter - preBefore,
                mbSt: Object.assign({}, mb.st)
              };
            }""")
            ctx1.close()
            all_errs += e1; all_bad += r1

            # 1c. 大屏微信安卓 412x915 DPR=3 修前 vs 修后
            ctx2, pg2, e2, r2, _m2 = open_mobile_page(b, a.url + '?nosplash=1&tutorial=0&gl=0&q=high&autodpr=0&mobperf=0', 412, 915, 3, MOBILE_UA_WX)
            start_single(pg2); god(pg2); pg2.wait_for_timeout(1200)
            m412_before = pg2.evaluate(MEASURE_JS, {'frames': 36})
            ctx2.close()
            all_errs += e2; all_bad += r2

            ctx3, pg3, e3, r3, _m3 = open_mobile_page(b, a.url + '?nosplash=1&tutorial=0&gl=0&q=high&autodpr=0', 412, 915, 3, MOBILE_UA_WX)
            start_single(pg3); god(pg3); pg3.wait_for_timeout(1400)
            m412_after = pg3.evaluate(MEASURE_JS, {'frames': 36})
            ctx3.close()
            all_errs += e3; all_bad += r3

            # 1d. 校验 ?mobperf=0 一键回退 + v2.0.2 公告含手机优化项
            ctx4, pg4, e4, r4, _m4 = open_mobile_page(b, a.url + '?nosplash=1&tutorial=0&gl=0&mobperf=0', 390, 844, 2, MOBILE_UA_IOS)
            off_chk = pg4.evaluate("""async () => {
              const vj = await (await fetch('version.json')).json();
              window.__pn1.open();
              const getTxt = () => (document.getElementById('pnOverlay') || document.body).innerText || '';
              let pnTxt = getTxt();
              const hb = document.getElementById('pnHistBtn');
              if (hb) { hb.click(); pnTxt += '\\n' + getTxt(); }
              window.__pn1.close();
              return {
                on: window.__mobperf && window.__mobperf.on,
                active: window.__mobperf && window.__mobperf.active(),
                dpr: window.__perf1 && window.__perf1.st && window.__perf1.st.dpr,
                vj,
                pnHasMobile: pnTxt.includes('手机深度流畅提速') && pnTxt.includes('大粉色圆盘') && pnTxt.includes('高速渲染'),
              };
            }""")
            ctx4.close()
            all_errs += e4; all_bad += r4
        finally:
            b.close()

        # ---- Part 2: 手机端 WebGL 自动解锁 + Safari 空 WEBGL_debug_renderer_info 防误判 + 防黑屏 ----
        bgl = launch_gl(p)
        try:
            # 2a. 真实手机 UA（不传 ?gl=1，仅 glsoft=1 模拟硬件 GPU）自动开启 WebGL + 像素预算 DPR <= 1.75 + 画面非黑屏
            ctx_g1, pg_g1, eg1, rg1, _mg1 = open_mobile_page(bgl, a.url + '?nosplash=1&tutorial=0&glsoft=1', 390, 844, 2, MOBILE_UA_IOS)
            start_single(pg_g1); god(pg_g1); pg_g1.wait_for_timeout(1600)
            gl_auto = pg_g1.evaluate("""() => ({
              glActive: !!(window.__pixi1 && window.__pixi1.glActive && window.__pixi1.glActive()),
              mobGlAuto: !!(window.__mobperf && window.__mobperf.st && window.__mobperf.st.mobGlAuto),
              dpr: window.__perf1 && window.__perf1.st ? window.__perf1.st.dpr : null,
              probe: window.__perf3 && window.__perf3.glProbeInfo,
            })""")
            cdp = ctx_g1.new_cdp_session(pg_g1)
            raw_gl = cdp.send('Page.captureScreenshot', {'format': 'png'})
            import base64
            im_gl = Image.open(io.BytesIO(base64.b64decode(raw_gl['data']))).convert('RGB')
            w_g, h_g = im_gl.size
            crop = im_gl.crop((w_g // 4, h_g // 4, w_g * 3 // 4, h_g * 3 // 4))
            pxs = list(crop.get_flattened_data() if hasattr(crop, 'get_flattened_data') else crop.getdata())
            gl_luma = round(sum((r + g + b) / 3.0 for r, g, b in pxs) / max(1, len(pxs)), 1)
            ctx_g1.close()
            all_errs += eg1; all_bad += rg1

            # 2b. 模拟 iOS Safari 屏蔽 WEBGL_debug_renderer_info 且 RENDERER 为 'Apple GPU'（不传 glsoft=1！）
            safari_shim = """
            (function(){
              var origGetCtx = HTMLCanvasElement.prototype.getContext;
              HTMLCanvasElement.prototype.getContext = function(type, attrs) {
                var c = origGetCtx.call(this, type, attrs && type === 'webgl2' ? {} : attrs);
                if (c && type === 'webgl2') {
                  var origExt = c.getExtension.bind(c);
                  var origParam = c.getParameter.bind(c);
                  c.getExtension = function(name) {
                    if (name === 'WEBGL_debug_renderer_info') return null;
                    return origExt(name);
                  };
                  c.getParameter = function(p) {
                    if (p === c.RENDERER) return 'Apple GPU';
                    return origParam(p);
                  };
                }
                return c;
              };
            })();
            """
            ctx_g2, pg_g2, eg2, rg2, _mg2 = open_mobile_page(bgl, a.url + '?nosplash=1&tutorial=0', 390, 844, 2, MOBILE_UA_IOS, extra_init=safari_shim)
            pg_g2.wait_for_timeout(1200)
            safari_probe = pg_g2.evaluate("() => window.__perf3 && window.__perf3.glProbeInfo")
            ctx_g2.close()
            all_errs += eg2; all_bad += rg2
        finally:
            bgl.close()

    # 生成 390x844 修前 vs 修后实机清晰度并排对照图
    drop390 = round((1 - m390_after['avg'] / max(0.1, m390_before['avg'])) * 100, 1)
    drop412 = round((1 - m412_after['avg'] / max(0.1, m412_before['avg'])) * 100, 1)
    p95_drop390 = round((1 - m390_after['p95'] / max(0.1, m390_before['p95'])) * 100, 1)
    pair_jpg = shots / 'mobperf_before_after_m390.jpg'
    make_compare_jpg(
        shot_before, shot_after, pair_jpg,
        f"修前(?mobperf=0): DPR={m390_before['dpr']} {m390_before['avg']}ms (p95 {m390_before['p95']}ms)",
        f"修后(默认): DPR={m390_after['dpr']} {m390_after['avg']}ms (-{drop390}%, p95 {m390_after['p95']}ms)",
    )

    bench = {
        'm390_before': m390_before,
        'm390_after': m390_after,
        'm390_drop_pct': drop390,
        'm390_p95_drop_pct': p95_drop390,
        'm412_before': m412_before,
        'm412_after': m412_after,
        'm412_drop_pct': drop412,
        'gl_auto': gl_auto,
        'gl_luma': gl_luma,
        'safari_probe': safari_probe,
    }
    (out / 'mobperf_bench.json').write_text(json.dumps(bench, ensure_ascii=False, indent=2), encoding='utf-8')

    # ---- 7 项硬验收断言 ----
    R.check(
        'MOBPERF-1 手机 390x844 与 412x915 第 15 波 75 怪 2D 帧耗时大幅下降（≥40%）且 p95 明显降低（≥40% 且 ≤65ms）',
        drop390 >= 40.0 and drop412 >= 40.0 and p95_drop390 >= 40.0 and m390_after['p95'] <= 65.0,
        {
            'm390': {'before': m390_before['avg'], 'after': m390_after['avg'], 'drop_pct': drop390,
                     'p95_before': m390_before['p95'], 'p95_after': m390_after['p95'], 'p95_drop_pct': p95_drop390},
            'm412': {'before': m412_before['avg'], 'after': m412_after['avg'], 'drop_pct': drop412,
                     'p95_before': m412_before['p95'], 'p95_after': m412_after['p95']},
        },
    )
    R.check(
        'MOBPERF-2 手机端物理像素预算生效（390→DPR≤1.52, 412→DPR≤1.45）+ 防波间商店误回升生效',
        m390_after['dpr'] <= 1.52 and m412_after['dpr'] <= 1.45 and extra_checks['upBlockedEmpty'],
        {'dpr390': m390_after['dpr'], 'cv390': m390_after['cv'], 'dpr412': m412_after['dpr'], 'cv412': m412_after['cv'], 'upBlockedEmpty': extra_checks['upBlockedEmpty']},
    )
    R.check(
        'MOBPERF-3 手机真硬件 GPU 默认自动开 WebGL（非黑屏）+ 修复 iOS Safari 屏蔽 debug 扩展误判 soft_gpu',
        gl_auto['glActive'] and gl_auto['mobGlAuto'] and gl_luma > 40 and gl_auto['dpr'] <= 1.76
        and safari_probe and safari_probe.get('eligible') is True and safari_probe.get('renderer') == 'Apple GPU',
        {'gl_auto': gl_auto, 'gl_luma': gl_luma, 'safari_probe': safari_probe},
    )
    all_1x = bool(m390_after['monSheets']) and all('@2x' not in s for s in m390_after['monSheets'])
    snow_freed = (m390_after['snowSize'] == [0, 0]) or (m390_after['mbSt'] and m390_after['mbSt']['snowFreed'] >= 1)
    R.check(
        'MOBPERF-4 手机优先 @1x 怪图 + 分批预解码 + 错峰白剪影 + 波间空闲预烘焙 + 进战释放雪花画布显存',
        all_1x
        and m390_after['mbSt']['predecodeBatches'] >= 2
        and m390_after['mbSt']['whiteLazyBaked'] >= 1
        and m390_after['hpSt']['tintedFallbacks'] == 0
        and extra_checks['prebakeDelta'] >= 1
        and snow_freed,
        {
            'monSheets_sample': m390_after['monSheets'][:5], 'all_1x': all_1x,
            'predecodeBatches': m390_after['mbSt']['predecodeBatches'],
            'whiteLazyBaked': m390_after['mbSt']['whiteLazyBaked'],
            'tintedFallbacks': m390_after['hpSt']['tintedFallbacks'],
            'prebakeDelta': extra_checks['prebakeDelta'],
            'snowSize': m390_after['snowSize'], 'snowFreed': m390_after['mbSt']['snowFreed'],
        },
    )
    R.check(
        'MOBPERF-5 O(N) 空间哈希软分离生效（无重叠、0 报错）+ 手机 2D 粒子免描边 + 缓存 Canvas Rect 零重排',
        extra_checks['sepOk'] and extra_checks['distAfter'] > 10.0
        and m390_after['mbSt']['gridSepFrames'] >= 10
        and m390_after['mbSt']['particleStrokeSkipped'] > 0
        and extra_checks['rectHitDelta'] >= 1,
        {
            'sepOk': extra_checks['sepOk'], 'distAfter': extra_checks['distAfter'],
            'gridSepFrames': m390_after['mbSt']['gridSepFrames'],
            'particleStrokeSkipped': m390_after['mbSt']['particleStrokeSkipped'],
            'rectHitDelta': extra_checks['rectHitDelta'],
        },
    )
    R.check(
        'MOBPERF-6 震动 120ms 节流 + 手机音频 12 声道保护 + ?mobperf=0 一键回退 + v2.0.2 公告含手机项 + 0 pageerror',
        extra_checks['vib'][0] is True and extra_checks['vib'][1] is False and extra_checks['vib'][3] >= 2
        and extra_checks['sfxNormalBlocked'] and extra_checks['sfxCritAllowed']
        and off_chk['on'] is False and off_chk['active'] is False and off_chk['dpr'] == 2
        and off_chk['vj'].get('ver') == a.expect_ver and off_chk['pnHasMobile']
        and len(all_errs) == 0 and len(all_bad) == 0,
        {'vib': extra_checks['vib'], 'sfx': [extra_checks['sfxNormalBlocked'], extra_checks['sfxCritAllowed']], 'off': off_chk, 'errs': all_errs, 'bad': all_bad},
    )
    R.check(
        'MOBPERF-7 手机 390x844 修前(DPR=2) vs 修后(DPR=1.5) 第 15 波并排清晰度实机对照图已生成',
        pair_jpg.exists() and pair_jpg.stat().st_size > 20000,
        {'path': str(pair_jpg), 'kb': round(pair_jpg.stat().st_size / 1024, 1)},
    )

    res = R.save()
    sys.exit(0 if res['n_fail'] == 0 else 1)


if __name__ == '__main__':
    main()
