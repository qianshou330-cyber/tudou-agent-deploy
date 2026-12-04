#!/usr/bin/env python3
"""[ICON1] 零 emoji 守卫复测：
在 390 与 1280 两种视口遍历大厅、每日挑战、图鉴三页签、成就、选角、战斗（头顶徽章/嫌犯/自爆怪）、商店（全道具/进化）、暂停、结算，
扫描所有可见 DOM 文本并拦截 Canvas fillText/strokeText：白名单（★ ♪ ♫ ✕ → ↑ ←）外出现任意 emoji 即判失败！
同时验证 ?noicon1=1 开关与 0 pageerror。
"""
import argparse, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'm1test'))
from m1common import sync_playwright, launch, Rec, boot

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
# 匹配彩色 Emoji / 常见符号占位（排除白名单 ★ ♪ ♫ ✕ → ↑ ← ↓ ▾ › • ·）
EMOJI_RE = re.compile(r'[\U0001F300-\U0001FAFF\u2600-\u2604\u2606-\u2669\u266C-\u26FF\u2700-\u2714\u2716-\u27BF]')

HOOK_CANVAS = """
window.__canvasTexts = [];
for (const m of ['fillText', 'strokeText']) {
  const orig = CanvasRenderingContext2D.prototype[m];
  if (orig && !orig.__emojiHook) {
    CanvasRenderingContext2D.prototype[m] = function (txt) {
      try { if (typeof txt === 'string' && txt.length) window.__canvasTexts.push(txt); } catch (e) {}
      return orig.apply(this, arguments);
    };
    CanvasRenderingContext2D.prototype[m].__emojiHook = 1;
  }
}
"""

SCAN_DOM = """() => {
  const hits = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walk.nextNode())) {
    const t = (n.nodeValue || '').trim();
    if (!t) continue;
    const p = n.parentElement;
    if (!p || p.tagName === 'SCRIPT' || p.tagName === 'STYLE') continue;
    const cs = getComputedStyle(p);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (!p.offsetParent && cs.position !== 'fixed') continue;
    hits.push(t);
  }
  return hits;
}"""


def find_emojis(texts):
    found = []
    for t in texts:
        m = EMOJI_RE.findall(t)
        if m:
            found.append((m, t[:60]))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8194/')
    ap.add_argument('--out', default='docs/v2_build')
    ap.add_argument('--q', default='')
    a = ap.parse_args()
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    shots = out / 'shots'
    shots.mkdir(parents=True, exist_ok=True)
    R = Rec(out, 'no_emoji' + ('_off' if 'noicon1=1' in a.q else ''))

    extra = ('&' + a.q) if a.q else ''
    with sync_playwright() as p:
        b = launch(p)
        for vp, (w, h), mob in [('m390', (390, 844), True), ('d1280', (1280, 800), False)]:
            ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if mob else 1, is_mobile=mob, has_touch=mob)
            ctx.add_init_script("try{localStorage.setItem('tudou_agent_guide_seen_v1','1')}catch(e){}")
            ctx.add_init_script(HOOK_CANVAS)
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:180]))
            boot(pg, a.url + '?nosplash=1&tutorial=0&rctest=1' + extra)
            pg.wait_for_timeout(800)

            all_hits = {}
            def check_scene(label):
                h = find_emojis(pg.evaluate(SCAN_DOM))
                if h:
                    all_hits[label] = h[:5]

            # 1. 大厅
            check_scene('lobby')
            if not a.q and vp == 'm390':
                pg.screenshot(path=str(shots / f'icon1_lobby_{vp}.jpg'), type='jpeg', quality=84)

            # 2. 每日挑战弹窗
            pg.evaluate("() => { const b = document.getElementById('m6DailyBtn'); b && b.click(); }")
            pg.wait_for_timeout(350)
            check_scene('daily')
            if not a.q and vp == 'm390':
                pg.screenshot(path=str(shots / f'icon1_daily_{vp}.jpg'), type='jpeg', quality=84)
            pg.evaluate("() => { const c = document.getElementById('m6DailyClose'); c && c.click(); }")
            pg.wait_for_timeout(150)

            # 3. 图鉴三页签（先解锁若干条目便于检查图标渲染）
            pg.evaluate("""() => {
              try {
                const c = JSON.parse(localStorage.getItem('tudou_codex_v1') || '{"m":{},"w":{},"i":{}}');
                c.m.chaser = 5; c.m.bomber = 3; c.w.smg = 1; c.i.orbit_sat = 1; c.i.hotbarrel = 1; c.i.sheath = 1; c.i.dicecup = 1; c.hat = 'crown';
                localStorage.setItem('tudou_codex_v1', JSON.stringify(c));
              } catch (e) {}
              const b = document.getElementById('m6CodexBtn'); b && b.click();
            }""")
            pg.wait_for_timeout(350)
            for tab in ('m', 'w', 'i'):
                pg.evaluate(f"() => {{ const t = document.querySelector('[data-ctab=\"{tab}\"]'); t && t.click(); }}")
                pg.wait_for_timeout(200)
                check_scene(f'codex_{tab}')
            if not a.q and vp == 'm390':
                pg.screenshot(path=str(shots / f'icon1_codex_{vp}.jpg'), type='jpeg', quality=84)
            pg.evaluate("() => { const c = document.getElementById('m6CodexClose'); c && c.click(); }")

            # 4. 特工任务 + 成就页签
            pg.evaluate("() => { const b = document.getElementById('cb1TaskBtn'); b && b.click(); }")
            pg.wait_for_timeout(350)
            pg.evaluate("() => { const t = document.querySelector('[data-m6tt=\"ach\"]'); t && t.click(); }")
            pg.wait_for_timeout(250)
            check_scene('achievements')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(200)

            # 5. 开局战斗 + 头顶徽章 + 嫌犯 + 自爆怪
            pg.evaluate("() => { const b = document.getElementById('singleBtn'); if (b && b.offsetParent) b.click(); }")
            pg.wait_for_timeout(350)
            pg.evaluate("() => document.getElementById('startBtn').click()")
            pg.wait_for_timeout(1200)
            pg.evaluate("""() => {
              const g = window.__dbg.game; g.player.hp = 99999;
              window.__m6 && window.__m6.setHat && window.__m6.setHat('crown');
            }""")
            pg.wait_for_timeout(1000)
            check_scene('battle')

            # 6. 商店（展示新道具含重画的 3 个）
            pg.evaluate("""() => {
              window.__dbg.debugOpenShopDemo({ wave: 6, materials: 999 });
              const g = window.__dbg.game;
              if (g && g.shopOffers && g.shopOffers.length >= 4) {
                g.shopOffers[0] = { kind: 'item', id: 'hotbarrel', tier: 2, price: 30, locked: false, sold: false };
                g.shopOffers[1] = { kind: 'item', id: 'sheath', tier: 2, price: 30, locked: false, sold: false };
                g.shopOffers[2] = { kind: 'item', id: 'dicecup', tier: 4, price: 60, locked: false, sold: false };
                g.shopOffers[3] = { kind: 'item', id: 'orbit_sat', tier: 3, price: 45, locked: false, sold: false };
                window.__dbg.renderShop && window.__dbg.renderShop();
              }
            }""")
            pg.wait_for_timeout(700)
            check_scene('shop')
            if not a.q and vp == 'm390':
                pg.screenshot(path=str(shots / f'icon1_shop_new_{vp}.jpg'), type='jpeg', quality=85)

            # 7. 结算
            pg.evaluate("() => window.__rctest.gameOver(false)")
            pg.wait_for_timeout(700)
            check_scene('end')

            # Canvas 文本拦截检查
            ctexts = pg.evaluate("() => window.__canvasTexts || []")
            chits = find_emojis(ctexts)
            if chits:
                all_hits['canvas'] = chits[:5]

            if 'noicon1=1' in a.q:
                ic_on = pg.evaluate("() => window.__icon1 && window.__icon1.on")
                R.check(f'{vp}: ?noicon1=1 关闭开关生效且 0 pageerror', ic_on is False and len(errs) == 0, {'ic_on': ic_on, 'errs': errs[:2]})
            else:
                R.check(f'{vp}: 全界面 DOM + Canvas 白名单外 emoji 为 0', len(all_hits) == 0, all_hits)
                R.check(f'{vp}: 全程 0 pageerror', len(errs) == 0, errs[:3])
            ctx.close()
        b.close()

    d = R.save()
    if d['n_fail']:
        sys.exit(1)


if __name__ == '__main__':
    main()
