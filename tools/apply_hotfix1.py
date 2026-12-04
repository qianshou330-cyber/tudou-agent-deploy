#!/usr/bin/env python3
"""[HOTFIX1] P0 兼容热修：老内核 ctx.roundRect 兜底（Canvas2D + OffscreenCanvas）+ 主循环渲染异常兜底。

输入：release_bugfix1 或 release_m6（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_hotfix1），拷贝全部静态资源并补丁 index.html。
开关：?compat1=0 一键关闭（不挂载 polyfill、不做 render try/catch）。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [HOTFIX1] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASES = {
    '6faa2bd2bcd12c646c6485d6816299a2': 'release_bugfix1（M1 线上基线）',
    'fe2415186522b68a8b1df5bed60e32e0': 'release_m6（M1-M6 累积候选）',
}
MARK = '[HOTFIX1]'

POLYFILL = r"""/* [HOTFIX1] P0 老内核兼容：Canvas2D/OffscreenCanvas roundRect polyfill + 主循环渲染异常兜底；?compat1=0 一键关 */
(function () {
  var on = !/(?:^|[?&])compat1=0(?:&|$)/.test(location.search || '');
  var C = window.__COMPAT1 = { on: on, polyfilled: false, renderErrs: 0, consecErrs: 0, lastErr: '', prompted: false, sentBeacon: false };
  if (!on) return;
  function makeRoundRect() {
    return function roundRect(x, y, w, h, radii) {
      var r = [0, 0, 0, 0];
      if (typeof radii === 'number') {
        r = [radii, radii, radii, radii];
      } else if (Array.isArray(radii) && radii.length > 0) {
        var norm = function (v) { return typeof v === 'number' ? v : (v && typeof v.x === 'number' ? v.x : 0); };
        if (radii.length === 1) { var a = norm(radii[0]); r = [a, a, a, a]; }
        else if (radii.length === 2) { var a2 = norm(radii[0]), b2 = norm(radii[1]); r = [a2, b2, a2, b2]; }
        else if (radii.length === 3) { var a3 = norm(radii[0]), b3 = norm(radii[1]), c3 = norm(radii[2]); r = [a3, b3, c3, b3]; }
        else { r = [norm(radii[0]), norm(radii[1]), norm(radii[2]), norm(radii[3])]; }
      } else if (radii && typeof radii === 'object' && typeof radii.x === 'number') {
        r = [radii.x, radii.x, radii.x, radii.x];
      }
      for (var i = 0; i < 4; i++) { if (!(r[i] > 0) || !isFinite(r[i])) r[i] = 0; }
      if (w < 0) { x += w; w = -w; var t1 = r[0]; r[0] = r[1]; r[1] = t1; var t2 = r[3]; r[3] = r[2]; r[2] = t2; }
      if (h < 0) { y += h; h = -h; var t3 = r[0]; r[0] = r[3]; r[3] = t3; var t4 = r[1]; r[1] = r[2]; r[2] = t4; }
      var scale = Math.min(1,
        (r[0] + r[1] > 0 ? w / (r[0] + r[1]) : 1),
        (r[2] + r[3] > 0 ? w / (r[2] + r[3]) : 1),
        (r[0] + r[3] > 0 ? h / (r[0] + r[3]) : 1),
        (r[1] + r[2] > 0 ? h / (r[1] + r[2]) : 1));
      if (scale < 1) { for (var j = 0; j < 4; j++) r[j] *= scale; }
      this.moveTo(x + r[0], y);
      this.lineTo(x + w - r[1], y);
      if (r[1] > 0) this.arcTo(x + w, y, x + w, y + r[1], r[1]); else this.lineTo(x + w, y);
      this.lineTo(x + w, y + h - r[2]);
      if (r[2] > 0) this.arcTo(x + w, y + h, x + w - r[2], y + h, r[2]); else this.lineTo(x + w, y + h);
      this.lineTo(x + r[3], y + h);
      if (r[3] > 0) this.arcTo(x, y + h, x, y + h - r[3], r[3]); else this.lineTo(x, y + h);
      this.lineTo(x, y + r[0]);
      if (r[0] > 0) this.arcTo(x, y, x + r[0], y, r[0]); else this.lineTo(x, y);
      this.closePath();
    };
  }
  var fn = makeRoundRect();
  try {
    if (typeof CanvasRenderingContext2D !== 'undefined' && !CanvasRenderingContext2D.prototype.roundRect) {
      CanvasRenderingContext2D.prototype.roundRect = fn;
      C.polyfilled = true;
    }
  } catch (e) {}
  try {
    if (typeof OffscreenCanvasRenderingContext2D !== 'undefined' && !OffscreenCanvasRenderingContext2D.prototype.roundRect) {
      OffscreenCanvasRenderingContext2D.prototype.roundRect = fn;
      C.polyfilled = true;
    }
  } catch (e) {}
  C.runRender = function (renderFn) {
    try {
      renderFn();
      C.consecErrs = 0;
    } catch (err) {
      C.renderErrs++;
      C.consecErrs++;
      C.lastErr = String(err && (err.message || err) || 'unknown').slice(0, 160);
      if (C.renderErrs <= 5) { try { console.error('[HOTFIX1] render err', err); } catch (e2) {} }
      if (!C.sentBeacon) {
        C.sentBeacon = true;
        try {
          var q = '/__perf?v=compat_err&m=' + encodeURIComponent(C.lastErr.slice(0, 80));
          if (navigator.sendBeacon) navigator.sendBeacon(q); else fetch(q, { keepalive: true }).catch(function () {});
        } catch (e3) {}
      }
      if (C.consecErrs >= 30 && !C.prompted && document.body) {
        C.prompted = true;
        try {
          var bar = document.createElement('div');
          bar.id = 'compat1ErrBar';
          bar.style.cssText = 'position:fixed;left:12px;right:12px;bottom:14px;z-index:99999;background:#261a14;color:#fff7e6;border:3px solid #0e0b0a;border-radius:14px;padding:10px 14px;display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:13px;font-weight:800;box-shadow:0 6px 20px rgba(0,0,0,.6)';
          bar.innerHTML = '<span>画面渲染遇到异常，点击刷新可恢复</span><button type="button" style="background:#4ade80;color:#052e16;border:2px solid #0e0b0a;border-radius:9px;padding:6px 12px;font-weight:900;cursor:pointer">立即刷新</button>';
          bar.querySelector('button').onclick = function () { location.reload(); };
          document.body.appendChild(bar);
        } catch (e4) {}
      }
    }
  };
})();
"""

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_bugfix1 或 release_m6）')
ap.add_argument('--out', default='release_hotfix1', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [HOTFIX1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

is_m6 = (md5 == 'fe2415186522b68a8b1df5bed60e32e0')

anchors = [
    ('HF1-01 首段 script 注入 roundRect polyfill 与渲染兜底',
     '<script>\n/* [RELEASE_MERGE] 存档键更名：',
     '<script>\n' + POLYFILL + '/* [RELEASE_MERGE] 存档键更名：'),
]

if is_m6:
    anchors.append((
        'HF1-02 m6 主循环 render() 接入 __COMPAT1.runRender',
        '    try { updateTouchHint(dt); if (!PERF2.on) layoutTopBanners(); } catch (e) {} // [PERF2] 移出 60fps 主循环\n    render();\n',
        '    try { updateTouchHint(dt); if (!PERF2.on) layoutTopBanners(); } catch (e) {} // [PERF2] 移出 60fps 主循环\n    if (window.__COMPAT1 && window.__COMPAT1.on) window.__COMPAT1.runRender(render); else render(); /* [HOTFIX1] */\n',
    ))
else:
    anchors.append((
        'HF1-02 bugfix1 主循环 render() 接入 __COMPAT1.runRender',
        '    try { updateTouchHint(dt); layoutTopBanners(); } catch (e) {}\n    render();\n',
        '    try { updateTouchHint(dt); layoutTopBanners(); } catch (e) {}\n    if (window.__COMPAT1 && window.__COMPAT1.on) window.__COMPAT1.runRender(render); else render(); /* [HOTFIX1] */\n',
    ))
    anchors.append((
        'HF1-03 bugfix1 更新联机版本戳 BV → hotfix1-20261204',
        "      BV: 'bf1-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500,\n",
        "      BV: 'hotfix1-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, /* [HOTFIX1] */\n",
    ))

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
out_bytes = (out / 'index.html').read_bytes()
out_md5 = hashlib.md5(out_bytes).hexdigest()
print(f'[apply_hotfix1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 增量 {len(out_bytes) - len(raw):+d} B')
