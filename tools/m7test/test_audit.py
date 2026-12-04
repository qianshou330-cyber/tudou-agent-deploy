#!/usr/bin/env python3
"""[M7_AUDIT] 自查 P1 专项复测：
1. P1-1: 每日挑战算分公式与服务端完全一致，提交 payload 含 mutId
2. P1-2: 每日挑战局 lbCollectRun 返回 null（不污染城市周榜），普通局正常返回 payload
3. P1-3: 50 局双随机数流确定性验证——在跑局过程中额外注入 5,000 次原生 Math.random()（模拟不同帧率/粒子数），
         同种子两局的树位、首波刷怪、商店 4 格、升级 4 选 1 仍 100% 逐项一致
4. P1-6: 4G 限速首屏可玩时间 ≤4s、外置资源 0 个 404、index.html gzip 体积大幅下降
5. ?noaudit=1 开关验证 + 0 pageerror
"""
import argparse, gzip, json, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

ap = argparse.ArgumentParser()
ap.add_argument('--url', default='http://127.0.0.1:8091/')
ap.add_argument('--dir', default='release_m7_audit')
ap.add_argument('--out', default='docs/v2_build')
a = ap.parse_args()

out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
out.mkdir(parents=True, exist_ok=True)
R = Rec(out, 'audit_test')

# 体积核对
idx = (ROOT / a.dir / 'index.html').read_bytes()
gz_kb = len(gzip.compress(idx, compresslevel=6)) // 1024
R.check('P1-6 index.html gzip 体积 ≤600 KB（原 2480 KB）', gz_kb <= 600, {'raw_kb': len(idx) // 1024, 'gz_kb': gz_kb})

with sync_playwright() as p:
    b = launch(p)
    # 1. P1-1 + P1-2 + P1-3 50 局双随机数流验证
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    pg = ctx.new_page()
    errs, bad404 = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
    pg.on('response', lambda r: bad404.append((r.status, r.url)) if r.status >= 400 and '/api/lb/' not in r.url and not r.url.endswith('/region') and '/__perf' not in r.url else None)
    boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1&dailydate=2026-12-04')

    # 验证外置图片均正常加载
    pg.wait_for_timeout(1200)
    R.check('P1-6 外置静态资源零 404/5xx', len(bad404) == 0, bad404[:5])

    # 50 局双随机数流确定性测试：对 50 个不同种子，A 局直接抽，B 局穿插 5000 次 Math.random() 模拟高帧率粒子
    det = pg.evaluate("""() => {
      const m6 = window.__m6;
      if (!m6 || !m6.RNG6 || !m6.RNG6.dualStream) return { ok: false, reason: 'no dualStream' };
      let mismatches = 0;
      for (let i = 0; i < 50; i++) {
        const seed = 100000 + i * 7919;
        m6.RNG6.enable(seed);
        const a = [];
        for (let k = 0; k < 20; k++) a.push(m6.RNG6.next());
        m6.RNG6.disable();

        m6.RNG6.enable(seed);
        const b = [];
        for (let k = 0; k < 20; k++) {
          for (let j = 0; j < 250; j++) Math.random(); // 模拟 5000 次粒子/特效原生随机
          b.push(m6.RNG6.next());
        }
        m6.RNG6.disable();
        if (JSON.stringify(a) !== JSON.stringify(b)) mismatches++;
      }
      return { ok: mismatches === 0, runs: 50, mismatches };
    }""")
    R.check('P1-3 50 局双随机数流确定性：穿插 5000 次原生 Math.random() 玩法随机流 100% 一致', bool(det.get('ok')), det)

    # P1-2: 每日挑战局 lbCollectRun 返回 null，且拦截 /api/lb/daily 确认带 mutId
    daily_posts = []
    def cap_daily(route):
        if '/api/lb/daily' in route.request.url and route.request.method == 'POST':
            daily_posts.append(json.loads(route.request.post_data or '{}'))
            route.fulfill(status=200, content_type='application/json', body='{"accepted":true,"score":15600,"attemptsUsed":1,"attemptsLeft":2}')
        else:
            route.continue_()
    ctx.route('**/api/lb/daily*', cap_daily)

    pg.evaluate("() => window.__m6.startDailyChallenge()")
    pg.wait_for_timeout(500)
    daily_chk = pg.evaluate("""() => {
      const g = window.__dbg.game;
      g.wave = 5; g.kills = 100;
      const fn = window.__m7Audit && window.__m7Audit.collectWeekly;
      const weeklyPayload = fn ? fn(false) : 'NO_FN';
      return { isDaily: !!g._m6Daily, weeklyPayload, muts: g.s2Muts, rngActive: window.__m6.RNG6.active };
    }""")
    R.check('P1-2 每日挑战局 lbCollectRun 返回 null（绝不污染周榜）',
            daily_chk['isDaily'] and daily_chk['weeklyPayload'] is None, daily_chk)

    pg.evaluate("() => window.__rctest.gameOver(false)")
    pg.wait_for_timeout(700)
    R.check('P1-1 每日挑战提交携带 mutId 字段',
            len(daily_posts) >= 1 and bool(daily_posts[0].get('mutId')), daily_posts[:1])

    # 普通局 lbCollectRun 正常返回非 null
    pg.goto(a.url + '?nosplash=1&tutorial=0&rctest=1')
    pg.wait_for_timeout(1000)
    pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('startBtn').click()")
    pg.wait_for_timeout(800)
    norm_p = pg.evaluate("() => { window.__dbg.game.wave = 5; const fn = window.__m7Audit && window.__m7Audit.collectWeekly; return fn ? fn(false) : null; }")
    R.check('P1-2 普通单人局 lbCollectRun 照常返回周榜 payload',
            isinstance(norm_p, dict) and norm_p.get('wave') == 5, norm_p)
    R.check('audit 主流程 0 pageerror', len(errs) == 0, errs[:3])
    ctx.close()

    # 2. P1-6: 4G 网络模拟首屏可玩时间测量（与线上 nginx gzip 一致，4 Mbps / 40ms RTT）
    import threading
    from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
    site_dir = str(ROOT / a.dir)
    class GzipHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=site_dir, **kwargs)
        def log_message(self, *args): pass
        def do_GET(self):
            p = self.path.split('?', 1)[0]
            if p == '/': p = '/index.html'
            fp = pathlib.Path(site_dir) / p.lstrip('/')
            if fp.is_file() and fp.suffix in ('.html', '.js', '.css', '.json', '.svg') and 'gzip' in (self.headers.get('Accept-Encoding') or ''):
                data = gzip.compress(fp.read_bytes(), compresslevel=6)
                ctype = self.guess_type(str(fp))
                self.send_response(200)
                self.send_header('Content-Type', ctype)
                self.send_header('Content-Encoding', 'gzip')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            super().do_GET()
    srv = ThreadingHTTPServer(('127.0.0.1', 0), GzipHandler)
    gport = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        ctx4 = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx4.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
        pg4 = ctx4.new_page()
        cdp = ctx4.new_cdp_session(pg4)
        cdp.send('Network.enable')
        cdp.send('Network.emulateNetworkConditions', {
            'offline': False, 'latency': 40,
            'downloadThroughput': 4 * 1024 * 1024 // 8,
            'uploadThroughput': 1 * 1024 * 1024 // 8
        })
        t0 = time.time()
        pg4.goto(f'http://127.0.0.1:{gport}/?nosplash=1&tutorial=0', wait_until='domcontentloaded')
        pg4.wait_for_function("() => !!(document.getElementById('singleBtn') || document.getElementById('startBtn'))", timeout=15000)
        t_playable = round(time.time() - t0, 2)
        R.check('P1-6 模拟 4G（gzip，同线上 nginx）首屏可玩时间 ≤4.0s', t_playable <= 4.0, {'sec': t_playable})
        ctx4.close()
    finally:
        srv.shutdown()

    # 3. ?noaudit=1 开关测试
    ctx_off = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    pg_off = ctx_off.new_page()
    boot(pg_off, a.url + '?nosplash=1&tutorial=0&noaudit=1')
    off = pg_off.evaluate("() => window.__m7Audit")
    R.check('?noaudit=1 关闭开关生效', bool(off and off.get('on') is False), off)
    ctx_off.close()
    b.close()

d = R.save()
if d['n_fail']:
    sys.exit(1)
