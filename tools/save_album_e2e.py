#!/usr/bin/env python3
"""[SAVE_ALBUM] 「保存到相册」自动测试 + 390x844 录屏。沿用 feel1_build/tools/save_demo.py 的思路（stub canShare/share、微信 UA、桌面），
补了断言、用户激活检查、PNG 文件头检查、连点防重、iPad 桌面 UA、微信点空白关闭等。
用法：python3 tools/save_album_e2e.py --base http://127.0.0.1:4266/<dir>/ --out <目录> [--video]
必须用 flock /tmp/potato_browser.lock 包起来运行。"""
import argparse, json, pathlib, sys
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser(); ap.add_argument('--base', required=True); ap.add_argument('--out', required=True); ap.add_argument('--video', action='store_true')
A = ap.parse_args(); OUT = pathlib.Path(A.out); OUT.mkdir(parents=True, exist_ok=True)
URL = A.base.rstrip('/') + '/?nosplash=1'
UA_IOS = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1'
UA_IPAD = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15'
UA_WX = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.47(0x18002f2c) NetType/WIFI Language/zh_CN'
UA_AND = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
UA_PC = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
# 假的 Web Share：记录参数（文件名/类型/大小/PNG 文件头/调用时是否仍在用户激活内/点击到调用的毫秒数），页面内画一个「模拟系统面板」
STUB = r"""(mode) => { window.__shareCalls = []; window.__clickT = 0;
  document.addEventListener('click', e => { if (e.target && e.target.id === 'downloadCardBtn') window.__clickT = performance.now(); }, true);
  const can = mode === 'nofs' ? (() => false) : (d => !!(d && d.files && d.files.length && d.files.every(f => f instanceof File && f.type === 'image/png')));
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: can });
  Object.defineProperty(navigator, 'share', { configurable: true, value: d => {
    const f = d.files[0]; const rec = { keys: Object.keys(d), name: f.name, type: f.type, size: f.size, isFile: f instanceof File, mode,
      activation: navigator.userActivation ? navigator.userActivation.isActive : null, msFromClick: Math.round(performance.now() - window.__clickT) };
    window.__shareCalls.push(rec);
    f.slice(0, 8).arrayBuffer().then(b => { rec.sig = Array.from(new Uint8Array(b)).map(x => x.toString(16).padStart(2, '0')).join(''); });
    const sim = document.createElement('div'); sim.id = 'simSheet';
    sim.style.cssText = 'position:fixed;left:8px;right:8px;bottom:8px;z-index:99999;background:#f2f2f7;color:#111;border-radius:16px;padding:14px;font:600 14px/1.5 sans-serif;box-shadow:0 -4px 24px rgba(0,0,0,.5)';
    sim.innerHTML = '【模拟】系统分享面板（测试注入的假 navigator.share，真机是 iOS/安卓原生面板）<br>navigator.share 收到：files[0]<br>文件名：' + f.name + '<br>type：<b>' + f.type + '</b>　大小：' + f.size + ' 字节<br>调用时用户激活：' + rec.activation + '（点击后 ' + rec.msFromClick + ' ms）<br>' + (mode === 'ok' ? '→ 用户点「存储图像」' : mode === 'cancel' ? '→ 用户点「取消」' : '→ 分享报错 NotAllowedError');
    document.body.appendChild(sim);
    return new Promise((res, rej) => setTimeout(() => { sim.remove(); if (mode === 'ok') res(); else if (mode === 'cancel') rej(new DOMException('Share canceled', 'AbortError')); else rej(new DOMException('denied', 'NotAllowedError')); }, 2600)); } }); }"""
CAP = """(t) => { let d = document.getElementById('demoCap'); if (!d) { d = document.createElement('div'); d.id = 'demoCap'; document.body.appendChild(d); }
  d.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:100000;background:rgba(15,12,18,.9);color:#fde047;font:900 14px/1.4 sans-serif;padding:8px 10px;text-align:center;pointer-events:none';
  d.textContent = t; }"""
R, fails = {}, []
def check(key, cond, msg):
    R[key].setdefault('checks', []).append(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(f'{key}: {msg}')
def run(b, key, ua, touch, mode, cap):
    kw = dict(viewport={'width': 390, 'height': 844}, device_scale_factor=1, is_mobile=touch, has_touch=touch, user_agent=ua, accept_downloads=True)
    if A.video: kw.update(record_video_dir=str(OUT / '_vid' / key), record_video_size={'width': 390, 'height': 844})
    ctx = b.new_context(**kw); ctx.add_init_script("try{localStorage.setItem('potato_bro_guide_seen_v1','1')}catch(e){}")
    pg = ctx.new_page(); errs = []; cons = []; R[key] = {'ua': ua, 'touch': touch, 'mode': mode}
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: cons.append(m.text) if m.type == 'error' else None)
    pg.goto(URL, wait_until='load'); pg.wait_for_function("() => window.__dbg && document.getElementById('startBtn')", timeout=30000); pg.wait_for_timeout(600)
    if mode: pg.evaluate(STUB, mode)
    pg.evaluate(CAP, cap)
    pg.evaluate("() => document.getElementById('startBtn').click()"); pg.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000)
    pg.wait_for_timeout(700)
    # 让玩家阵亡：血量压到 1，把怪拉到玩家身上（__dbg 没暴露 triggerGameOver，走正常受伤 → 结算流程）
    pg.evaluate("""() => { const t = setInterval(() => { const d = window.__dbg; if (d.state !== 'playing') { clearInterval(t); return; }
      const p = d.game.player; p.hp = Math.min(p.hp, 1); p.invuln = 0; (d.game.enemies || []).forEach(e => { e.x = p.x; e.y = p.y; }); }, 50); }""")
    pg.wait_for_function("() => window.__dbg.state === 'gameover'", timeout=40000); pg.wait_for_timeout(800)
    pg.locator('#genCardBtn').scroll_into_view_if_needed(); pg.locator('#genCardBtn').click(); pg.wait_for_timeout(900)
    btn = pg.locator('#downloadCardBtn'); btn.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    r = R[key]; r['btnText'] = btn.inner_text(); r['detect'] = pg.evaluate("() => ({ wechat: window.__saveImg.isWeChat, desktop: window.__saveImg.isDesktop })")
    check(key, r['btnText'] == '保存到相册', f"按钮文案 = {r['btnText']!r}")
    pg.screenshot(path=str(OUT / f'{key}_1_button.png'))
    if key.startswith('desktop'):
        with pg.expect_download() as dl: btn.click()
        d = dl.value; p = OUT / f'_{key}_dl.png'; d.save_as(str(p)); data = p.read_bytes(); p.unlink()
        r['download'] = {'suggested': d.suggested_filename, 'bytes': len(data), 'sig': data[:8].hex()}
        pg.evaluate(CAP, f'{cap}｜已下载 {d.suggested_filename}（{len(data)} 字节）')
        pg.wait_for_timeout(500); pg.screenshot(path=str(OUT / f'{key}_2_downloaded.png')); pg.wait_for_timeout(1200)
        check(key, d.suggested_filename.endswith('.png') and '战绩' in d.suggested_filename, f"下载文件名 {d.suggested_filename}")
        check(key, data[:8].hex() == '89504e470d0a1a0a' and len(data) > 10000, f"下载内容是 PNG（{len(data)} 字节）")
    else:
        btn.click()
        if mode == 'ok':  # 面板还开着时连点一次：不应重复调用 share
            pg.wait_for_timeout(300); pg.evaluate("() => document.getElementById('downloadCardBtn').click()")
        pg.wait_for_timeout(900); pg.screenshot(path=str(OUT / f'{key}_2_after_click.png'))
        pg.wait_for_timeout(2600)
        r['layerShown'] = pg.evaluate("() => { const l = document.getElementById('saveImgLayer'); return !!(l && l.classList.contains('on')); }")
        if r['layerShown']:
            r['imgSrcKind'] = pg.evaluate("() => document.querySelector('#saveImgLayer img').src.slice(0, 22)")
            r['imgNatural'] = pg.evaluate("() => { const i = document.querySelector('#saveImgLayer img'); return [i.naturalWidth, i.naturalHeight]; }")
            r['imgCallout'] = pg.evaluate("() => getComputedStyle(document.querySelector('#saveImgLayer img')).webkitTouchCallout || null")
            r['tip'] = pg.evaluate("() => document.querySelector('#saveImgLayer .sil-tip').textContent")
            r['closeBox'] = pg.evaluate("() => { const b = document.querySelector('#saveImgLayer .sil-close').getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height), Math.round(b.bottom)]; }")
            pg.screenshot(path=str(OUT / f'{key}_3_preview.png')); pg.wait_for_timeout(1200)
            if key == 'wechat':   # 点图片不关，点空白处关
                pg.locator('#saveImgLayer img').click(); pg.wait_for_timeout(300)
                r['openAfterImgTap'] = pg.evaluate("() => document.getElementById('saveImgLayer').classList.contains('on')")
                pg.mouse.click(195, 20) if not touch else pg.touchscreen.tap(195, 20)
            else:
                pg.locator('#saveImgLayer .sil-close').click()
            pg.wait_for_timeout(700)
            r['layerAfterClose'] = pg.evaluate("() => document.getElementById('saveImgLayer').classList.contains('on')")
            pg.screenshot(path=str(OUT / f'{key}_4_closed.png'))
        else:
            pg.screenshot(path=str(OUT / f'{key}_3_after_share.png')); pg.wait_for_timeout(1000)
    r['shareCalls'] = pg.evaluate("() => window.__shareCalls || []"); r['log'] = pg.evaluate("() => window.__saveImgLog")
    r['toast'] = pg.evaluate("() => { const t = document.getElementById('toast'); return t ? t.textContent : null; }")
    evs = [x['ev'] for x in r['log']]; sc = r['shareCalls']
    SHARE_KEYS = ('share', 'share_cancel', 'share_fail', 'ipad_desktop_ua')
    if key in SHARE_KEYS:
        check(key, len(sc) == 1, f"navigator.share 调用 {len(sc)} 次（期望 1，含连点防重）")
        if sc:
            c = sc[0]
            check(key, c['keys'] == ['files'] and c['isFile'] and c['type'] == 'image/png' and c['name'].endswith('.png'), f"share 参数 keys={c['keys']} File={c['isFile']} type={c['type']} name={c['name']}")
            check(key, c.get('sig') == '89504e470d0a1a0a', f"文件头 {c.get('sig')}（PNG = 89504e470d0a1a0a）")
            check(key, c['activation'] is True, f"调用 share 时仍在用户激活内 activation={c['activation']}，点击后 {c['msFromClick']} ms")
        check(key, 'prepare' in evs and evs.index('prepare') < evs.index('share'), "PNG 文件在生成晒图卡时已预备（prepare 在 share 之前）")
    if key in ('share', 'ipad_desktop_ua'):
        check(key, not r['layerShown'] and 'share_done' in evs and '分享' in (r['toast'] or ''), f"分享成功：不弹预览，提示 {r['toast']!r}")
    if mode == 'cancel':
        check(key, not r['layerShown'] and 'share_cancel' in evs and 'preview' not in evs, "取消：静默（不弹预览）")
        check(key, '分享' not in (r['toast'] or '') and '已保存' not in (r['toast'] or ''), f"取消：没有成功提示（toast={r['toast']!r}）")
    if mode == 'fail' or key in ('wechat', 'nofileshare'):
        check(key, r['layerShown'], "弹出全屏长按预览")
        check(key, (r.get('imgSrcKind') or '').startswith('data:image/png;base64'), f"预览 img 用 dataURL（{r.get('imgSrcKind')}）")
        check(key, r.get('tip') == '长按图片保存到相册', f"提示文字 {r.get('tip')!r}")
        check(key, r.get('imgNatural') == [1080, 1440], f"预览图原尺寸 {r.get('imgNatural')}")
        check(key, r.get('closeBox') and r['closeBox'][1] >= 44 and r['closeBox'][2] <= 844, f"关闭按钮 {r.get('closeBox')}（高≥44，在屏内）")
        check(key, r.get('layerAfterClose') is False, "可以关闭")
    if mode == 'fail': check(key, 'share_fail' in evs, "分享报错 → 退到预览")
    if key == 'wechat':
        check(key, len(sc) == 0, "微信：即使有 canShare 也不调用 share")
        check(key, r.get('openAfterImgTap') is True, "点图片本身不会关掉预览（长按不误关）")
    if key.startswith('desktop'): check(key, len(sc) == 0 and 'download' in evs, "桌面：即使有 canShare 也直接下载")
    if key == 'ipad_desktop_ua': check(key, r['detect']['desktop'] is False, f"iPad 桌面版 UA + 触屏 判为手机 {r['detect']}")
    r['pageerrors'] = errs; r['consoleErrors'] = cons
    check(key, not errs, f"页面 JS 报错 {len(errs)} 个")
    ctx.close()
    if A.video: r['video'] = str(next((OUT / '_vid' / key).glob('*.webm')))
    print(key, '\n  '.join([''] + r['checks']), flush=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True, args=['--no-sandbox', '--disable-dev-shm-usage', '--use-gl=swiftshader', '--mute-audio'])
    run(b, 'share', UA_IOS, True, 'ok', '路径1（模拟 Web Share）iPhone Safari：PNG 文件 → 系统分享面板')
    run(b, 'share_cancel', UA_IOS, True, 'cancel', '路径1b 分享面板里点取消 → 静默')
    run(b, 'share_fail', UA_IOS, True, 'fail', '路径1c 分享报错（非取消）→ 退到长按预览')
    run(b, 'wechat', UA_WX, True, 'ok', '路径2 微信内置浏览器 → 全屏预览，长按保存')
    run(b, 'nofileshare', UA_AND, True, 'nofs', '路径2b 不支持文件分享的手机浏览器 → 长按预览')
    run(b, 'ipad_desktop_ua', UA_IPAD, True, 'ok', '补充 iPad（桌面版 UA + 触屏）→ 走分享')
    run(b, 'desktop', UA_PC, False, 'ok', '路径3 桌面浏览器 → 直接下载 PNG')
    b.close()
R['_fails'] = fails
json.dump(R, open(OUT / 'result.json', 'w'), ensure_ascii=False, indent=1)
n = sum(len(v['checks']) for k, v in R.items() if not k.startswith('_'))
print(f'TOTAL {n - len(fails)}/{n} PASS', 'FAILS:' if fails else '', *fails, sep='\n')
sys.exit(1 if fails else 0)
