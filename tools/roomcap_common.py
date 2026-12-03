"""[ROOMCAP] 浏览器测试公共函数（单个 Chrome 进程，多 context）。"""
import time, pathlib
from playwright.sync_api import sync_playwright
ERR = {}
def launch(pw):
    return pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
        args=['--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required', '--use-gl=swiftshader'])
def mk(b, name, video=None):
    kw = dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    if video: kw.update(record_video_dir=str(video), record_video_size={'width': 390, 'height': 844})
    ctx = b.new_context(**kw)
    ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    pg = ctx.new_page(); ERR[name] = []
    pg.on('pageerror', lambda e: ERR[name].append('pageerror: ' + str(e)))
    pg.on('console', lambda m: ERR[name].append('console.error: ' + m.text) if m.type == 'error' else None)
    return ctx, pg
def boot(pg, url):
    pg.goto(url, wait_until='load'); pg.wait_for_timeout(1500)
    for _ in range(40):
        if pg.evaluate("() => !document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done)"): break
        try: pg.mouse.click(195, 600)
        except Exception: pass
        pg.wait_for_timeout(300)
    pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=30000)
    pg.wait_for_function("() => document.getElementById('titleOverlay').classList.contains('active')", timeout=15000)
    pg.wait_for_timeout(400)
def txt(pg, sel):
    return pg.evaluate(f"() => {{ const e = document.querySelector('{sel}'); return e ? e.textContent.trim() : null; }}")
def visible(pg, sel):
    return pg.evaluate(f"() => {{ const e = document.querySelector('{sel}'); if (!e) return false; const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; }}")
def wait_text(pg, sel, needle, timeout=15000):
    pg.wait_for_function(f"() => {{ const e = document.querySelector('{sel}'); return e && e.textContent.includes({needle!r}); }}", timeout=timeout)
def tap(pg, sel):
    pg.locator(sel).click()
