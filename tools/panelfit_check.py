#!/usr/bin/env python3
"""[PANELFIT] 手机弹窗横向溢出自动检查 + 截图。
每种尺寸、每个弹窗：弹窗内所有可见元素 getBoundingClientRect 左右都在视口内（±1px），
document 无横向滚动，弹窗卡片自身不出现横向滚动（scrollWidth ≤ clientWidth+1），卡片上下边在视口内。
只查横向；卡片内部纵向滚动是原设计（screen-card max-height:100% + overflow-y:auto），不算违规。
有意做成横向滑动的容器（overflow-x:auto/scroll 且 overflow-y 为 hidden/clip）本身要在视口内、不能撑大父级，其子元素可滑出可视区，不逐个查。
判定「被裁切」：元素超出最近一个 overflow-x 非 visible 的祖先内框（会被裁掉或要横向滚动才看得到）；伪元素（如开箱闪光 ::after）不算。

用法：python3 tools/panelfit_check.py <站点子目录> <输出 json> [截图目录] [desktop | 宽x高,宽x高...]
  环境变量 PF_ONLY_LOBBY=1：只查到联机房间为止（线上版 release_shop_fix2_final、release_feel1 用）。
  不给第 4 个参数＝五种手机尺寸；desktop＝1280x720 和 1920x1080（记录元素位置，供修前修后比对）。
前提：中继 127.0.0.1:4264 + 静态 127.0.0.1:4265（node tools/roomcap_devserver.mjs /workspace/share/uploaded_game 4265 4264）。
浏览器要用 flock /tmp/potato_browser.lock 包起来跑。"""
import sys, json, pathlib, os
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from roomcap_common import launch, sync_playwright
REL, OUTJ = sys.argv[1], pathlib.Path(sys.argv[2])
SHOTS = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
SIZES = [(320, 568), (360, 640), (375, 667), (390, 844), (412, 915)]
if len(sys.argv) > 4 and sys.argv[4] == 'desktop': SIZES = [(1280, 720), (1920, 1080)]
elif len(sys.argv) > 4: SIZES = [tuple(map(int, s.split('x'))) for s in sys.argv[4].split(',')]
BASE = f'http://127.0.0.1:4265/{REL}/?rctest=1' + os.environ.get('PF_EXTRA_Q', '')  # 例：PF_EXTRA_Q='&cb1unlock=1' 让 chars_b1 的 9 个角色头像都显示
import os
ONLY_LOBBY = os.environ.get('PF_ONLY_LOBBY') == '1'  # 只查首页/说明/设置/联机大厅/联机房间（给没有排队、没有 rctest 钩子的旧版本用）

JS_CHECK = r"""([oid, wantRects]) => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const ov = document.getElementById(oid);
  const out = { vw, vh, docScrollW: document.documentElement.scrollWidth, bodyScrollW: document.body.scrollWidth, bad: [], scrollers: [], nVisible: 0 };
  const path = (e) => { const p = []; for (let x = e; x && x !== ov && p.length < 4; x = x.parentElement) p.unshift(x.id ? '#' + x.id : (x.tagName.toLowerCase() + (x.classList[0] ? '.' + x.classList[0] : ''))); return p.join(' > '); };
  const intended = (e) => { const cs = getComputedStyle(e); return /auto|scroll/.test(cs.overflowX) && /hidden|clip/.test(cs.overflowY); };
  if (out.docScrollW > vw + 1) out.bad.push({ el: 'document', why: 'document 横向滚动', scrollW: out.docScrollW, vw });
  if (!ov || !ov.classList.contains('active')) { out.bad.push({ el: oid, why: '弹窗没打开' }); return out; }
  // clip：最近一个 overflow-x 不是 visible 的祖先的内框（元素超出它就会被裁切或需要横向滚动）
  const walk = (e, inScroller, clip) => {
    for (const c of e.children) {
      const cs = getComputedStyle(c);
      if (cs.display === 'none') continue;
      const r = c.getBoundingClientRect();
      const vis = r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && +cs.opacity !== 0;
      if (vis && !inScroller) {
        out.nVisible++;
        if (wantRects) (out.rects = out.rects || []).push([path(c), Math.round(r.left * 2) / 2, Math.round(r.top * 2) / 2, Math.round(r.width * 2) / 2, Math.round(r.height * 2) / 2, cs.fontSize]);
        if (r.left < -1 || r.right > vw + 1) out.bad.push({ el: path(c), why: '超出视口', left: Math.round(r.left), right: Math.round(r.right), vw, text: (c.innerText || c.alt || '').trim().slice(0, 24) });
        else if (clip && (r.left < clip.l - 1 || r.right > clip.r + 1)) out.bad.push({ el: path(c), why: '被所在容器横向裁切（容器 ' + clip.name + ' 需要横向滚动才能看全）', left: Math.round(r.left), right: Math.round(r.right), clipL: Math.round(clip.l), clipR: Math.round(clip.r), text: (c.innerText || c.alt || '').trim().slice(0, 24) });
      }
      let nclip = clip;
      if (vis && cs.overflowX !== 'visible') {
        const L = r.left + c.clientLeft;
        nclip = { l: L, r: L + c.clientWidth, name: path(c) };
      }
      const isScroller = /auto|scroll/.test(cs.overflowX) && c.scrollWidth > c.clientWidth + 1;
      if (isScroller && vis && intended(c)) out.scrollers.push({ el: path(c), scrollW: c.scrollWidth, clientW: c.clientWidth, kind: '有意横滑' });
      walk(c, inScroller || (isScroller && intended(c)), nclip);
    }
  };
  walk(ov, false, null);
  const card = ov.querySelector('.screen-card');
  if (card) { const r = card.getBoundingClientRect(); out.card = { left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top), bottom: Math.round(r.bottom), w: Math.round(r.width) };
    if (r.top < -1 || r.bottom > vh + 1) out.bad.push({ el: 'screen-card', why: '卡片上下超出视口', top: Math.round(r.top), bottom: Math.round(r.bottom), vh }); }
  return out;
}"""

def mkctx(b, W, H):
    desk = W >= 800  # 桌面：非手机、无触控、1 倍像素；同时记录每个可见元素的位置尺寸，用来比对修前修后桌面版是否一模一样
    c = b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=1 if desk else 2, is_mobile=not desk, has_touch=not desk)
    c.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
    # 固定随机数种子，让升级/宝箱/商店的随机内容修前修后一致，桌面比对不被内容差异干扰
    c.add_init_script("(()=>{let a=20261201;Math.random=function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};})()")
    if desk: c.add_init_script("addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent='*,*::before,*::after{animation-duration:0s!important;animation-delay:0s!important;transition:none!important}';document.head.appendChild(s);})")  # 桌面比对时关掉动画，避免拍到入场动画中间帧
    p = c.new_page(); p.errs = []; p.desk = desk
    p.on('pageerror', lambda e: p.errs.append(str(e)))
    return c, p

def boot(p, W, H):
    p.goto(BASE, wait_until='load'); p.wait_for_timeout(1200)
    for _ in range(40):
        if p.evaluate("() => !document.getElementById('splash') || (window.__SPLASH && window.__SPLASH.done)"): break
        p.mouse.click(W // 2, H * 2 // 3); p.wait_for_timeout(300)
    p.wait_for_function("() => window.__dbg && document.getElementById('titleOverlay').classList.contains('active')", timeout=30000)
    p.wait_for_timeout(500)

def js_click(p, sel): p.evaluate(f"() => document.querySelector('{sel}').click()")  # 不用 Playwright click，避免它自动 scrollIntoView 改变滚动位置
def wait_active(p, oid, t=15000): p.wait_for_function(f"() => document.getElementById('{oid}').classList.contains('active')", timeout=t); p.wait_for_timeout(450)

# 桌面「开关对比」：同一页面、同一时刻，先拍所有元素的位置+全部计算样式，再把 [PANELFIT] 加的两条 CSS 规则从 CSSOM 里删掉再拍一次，
# 两次必须完全一致（再把规则插回去）。这样不受随机内容、动画时机影响，直接证明补丁对桌面零影响。
JS_SNAP = r"""(oid) => {
  const ov = document.getElementById(oid); const res = [];
  const all = [ov, ...ov.querySelectorAll('*')];
  for (const e of all) { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); let st = '';
    for (let i = 0; i < cs.length; i++) st += cs[i] + ':' + cs.getPropertyValue(cs[i]) + ';';
    res.push([e.tagName + '#' + e.id + '.' + e.className, r.left, r.top, r.width, r.height, st]); }
  return res;
}"""
JS_TOGGLE = r"""(on) => {
  window.__pfRemoved = window.__pfRemoved || [];
  if (!on) { let n = 0;
    for (const sh of document.styleSheets) { let rules; try { rules = sh.cssRules; } catch (e) { continue; }
      for (let i = rules.length - 1; i >= 0; i--) { const t = rules[i].cssText;
        if ((rules[i].selectorText === '.overlay' && t.includes('safe-area-inset-left')) || (t.startsWith('@media') && t.includes('#lobbyOverlay > .screen-card'))) { window.__pfRemoved.push([sh, i, t]); sh.deleteRule(i); n++; } } }
    return n; }
  let n = 0; for (const [sh, i, t] of window.__pfRemoved.reverse()) { sh.insertRule(t, i); n++; } window.__pfRemoved = []; return n;
}"""
RES = []
def check(p, W, H, name, oid, shot=None):
    r = p.evaluate(JS_CHECK, [oid, p.desk]); r.update(size=f'{W}x{H}', scene=name, overlay=oid, ok=not r['bad'])
    if p.desk and 'panelfit' in REL:
        a = p.evaluate(JS_SNAP, oid); n = p.evaluate(JS_TOGGLE, False); b2 = p.evaluate(JS_SNAP, oid); p.evaluate(JS_TOGGLE, True)
        diff = [x[0] for x, y in zip(a, b2) if x != y] + (['元素数不同'] if len(a) != len(b2) else [])
        r['desk_toggle'] = {'rules_removed': n, 'elements': len(a), 'diff': len(diff), 'diff_examples': diff[:5]}
        if n != 2: r['bad'].append({'el': 'CSSOM', 'why': f'没找到 2 条 [PANELFIT] 规则（找到 {n}）'})
        if diff: r['bad'].append({'el': 'desktop', 'why': '去掉 [PANELFIT] 规则后桌面元素位置/样式有变化', 'n': len(diff), 'ex': diff[:5]})
        r['ok'] = not r['bad']
    RES.append(r)
    print(f"{'PASS' if r['ok'] else 'FAIL'} {W}x{H} {name}: 可见元素 {r['nVisible']}，违规 {len(r['bad'])}" + (f"，桌面开关对比：删 {r['desk_toggle']['rules_removed']} 条规则，{r['desk_toggle']['elements']} 个元素，差异 {r['desk_toggle']['diff']}" if 'desk_toggle' in r else '') + (f"，例：{json.dumps(r['bad'][0], ensure_ascii=False)}" if r['bad'] else ''), flush=True)
    if SHOTS and shot: p.screenshot(path=str(SHOTS / f'{W}x{H}_{shot}.png'))

with sync_playwright() as pw:
    b = launch(pw)
    for W, H in SIZES:
        hc, h = mkctx(b, W, H); gc, g = mkctx(b, W, H)
        boot(h, W, H); boot(g, W, H)
        check(h, W, H, '单人选角（首页）', 'titleOverlay', 'title')
        js_click(h, '#guideBtn'); wait_active(h, 'guideOverlay'); check(h, W, H, '玩法说明', 'guideOverlay', 'guide'); js_click(h, '#guideCloseBtn'); h.wait_for_timeout(500)
        if h.evaluate("() => !document.getElementById('titleOverlay').classList.contains('active')"): h.evaluate("() => window.__dbg.setOverlay('titleOverlay')"); h.wait_for_timeout(400)
        js_click(h, '#paTitleSoundBtn'); wait_active(h, 'paSettingsOverlay'); check(h, W, H, '声音设置', 'paSettingsOverlay', 'settings'); js_click(h, '#paTCloseBtn'); h.wait_for_timeout(500)
        js_click(h, '#openLobbyBtn'); wait_active(h, 'lobbyOverlay'); check(h, W, H, '联机大厅（输房号）', 'lobbyOverlay', 'lobby_entry')
        js_click(h, '#createRoomBtn')
        h.wait_for_function("() => /^\\d{4}$/.test(document.getElementById('roomCodeDisplay').textContent.trim())", timeout=20000)
        code = h.evaluate("() => document.getElementById('roomCodeDisplay').textContent.trim()")
        js_click(g, '#openLobbyBtn'); wait_active(g, 'lobbyOverlay')
        g.evaluate("(c) => { document.getElementById('joinCodeInput').value = c; }", code); js_click(g, '#joinRoomBtn')
        g.wait_for_function("() => document.getElementById('netStatusText').textContent.includes('已加入')", timeout=20000)
        g.wait_for_timeout(1500); h.wait_for_timeout(300)
        check(g, W, H, '联机房间 2 人（好友视角，同牵手截图）', 'lobbyOverlay', 'room_guest')
        check(h, W, H, '联机房间 2 人（房主视角）', 'lobbyOverlay', 'room_host')
        if SHOTS:  # 卡片纵向滚到底再拍一张（矮屏上「退出房间」木牌在下面），只截图不另计检查项
            g.evaluate("() => { const c = document.querySelector('#lobbyOverlay .screen-card'); c.scrollTop = 99999; }"); g.wait_for_timeout(250)
            g.screenshot(path=str(SHOTS / f'{W}x{H}_room_guest_bottom.png'))
            g.evaluate("() => { const c = document.querySelector('#lobbyOverlay .screen-card'); c.scrollTop = 0; }")
        # 模拟用户在卡片上横向拖过 / 点击触发了滚动：把卡片横向滚到最右，再查一次（修前就是牵手截图里左边被切的样子）
        g.evaluate("() => { const c = document.querySelector('#lobbyOverlay .screen-card'); c.scrollLeft = 9999; }"); g.wait_for_timeout(200)
        check(g, W, H, '联机房间 2 人（卡片横向滚到底，复现牵手截图）', 'lobbyOverlay', 'room_guest_scrolled')
        g.evaluate("() => { const c = document.querySelector('#lobbyOverlay .screen-card'); c.scrollLeft = 0; }")
        # 排队面板（只在房主端注入显示，界面状态与真实排队一致：rc-queued + 橙色面板）
        if h.evaluate("() => !!document.getElementById('roomQueueBox')"):  # 没有 [ROOMCAP] 的旧版本没有排队面板，跳过
            h.evaluate("() => { const v = document.getElementById('lobbyRoomView'); v.classList.add('rc-queued'); document.getElementById('roomQueueBox').style.display = ''; document.getElementById('roomQueueText').textContent = '房间繁忙，排队等待中，前面还有 12 人'; }")
            h.wait_for_timeout(200); check(h, W, H, '联机房间排队面板（注入显示）', 'lobbyOverlay', 'room_queue')
            h.evaluate("() => { const v = document.getElementById('lobbyRoomView'); v.classList.remove('rc-queued'); document.getElementById('roomQueueBox').style.display = 'none'; }")
        if ONLY_LOBBY:  # 线上版/feel1 没有 ?rctest 钩子，只查到联机房间为止
            hc.close(); gc.close(); continue
        # 联机结算
        js_click(h, '#startCoopBtn')
        h.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000); g.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000)
        h.wait_for_timeout(2000); h.evaluate("() => window.__rctest.gameOver(false)")
        wait_active(h, 'endOverlay'); wait_active(g, 'endOverlay'); h.wait_for_timeout(1200)
        check(h, W, H, '联机结算（房主）', 'endOverlay', 'end_coop_host'); check(g, W, H, '联机结算（好友）', 'endOverlay', 'end_coop_guest')
        hc.close(); gc.close()
        # 单人：暂停 / 升级 / 宝箱 / 商店 / 结算
        sc, s = mkctx(b, W, H); boot(s, W, H)
        js_click(s, '#startBtn'); s.wait_for_function("() => window.__dbg.state === 'playing'", timeout=20000); s.wait_for_timeout(1500)
        js_click(s, '#pauseBtn'); wait_active(s, 'pauseOverlay'); check(s, W, H, '暂停', 'pauseOverlay', 'pause'); js_click(s, '#resumeBtn'); s.wait_for_timeout(600)
        s.evaluate("() => { const d = window.__dbg; try { window.__shopNpc.CFG.enabled = false; } catch (e) {} d.game.pendingLevelUps = 1; d.game.pendingCrates = 1; d.game.player.invuln = 99; d.game.waveTime = 0.01; }")
        wait_active(s, 'levelUpOverlay', 20000); check(s, W, H, '升级三选一', 'levelUpOverlay', 'levelup')
        js_click(s, '#levelUpOverlay .upgrade-card'); wait_active(s, 'crateOverlay'); check(s, W, H, '宝箱', 'crateOverlay', 'crate')
        js_click(s, '#crateTakeBtn'); wait_active(s, 'shopOverlay'); s.wait_for_timeout(500); check(s, W, H, '商店', 'shopOverlay', 'shop')
        s.evaluate("() => window.__rctest.gameOver(false)"); wait_active(s, 'endOverlay'); s.wait_for_timeout(1200); check(s, W, H, '单人结算（失败）', 'endOverlay', 'end_solo')
        errs = h.errs + g.errs + s.errs
        if errs: print('页面报错：', errs[:5])
        sc.close()
    b.close()
n_bad = sum(1 for r in RES if not r['ok'])
OUTJ.write_text(json.dumps({'rel': REL, 'total': len(RES), 'fail': n_bad, 'results': RES}, ensure_ascii=False, indent=1))
print(f'合计 {len(RES)} 项，失败 {n_bad} 项')
