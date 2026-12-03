#!/usr/bin/env python3
"""[PERF2] M2 桌面 60fps 专项优化补丁，叠在 release_perf1 上。

输入：release_perf1（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_perf2），index.html 打补丁，其余文件原样复制。
源码：tools/perf2_src/perf2_core.js（md5 必须是 SRC_MD5），插在 PERF1 模块之前。
开关：?perf2=0 一键退回 release_perf1 行为（?perf1=0 同时关闭 perf1 与 perf2）。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [PERF2] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'perf2_src' / 'perf2_core.js'
SRC_MD5 = '62043075d3bc1eaf9f87d34789c1fa20'
BASES = {'6756fb104887d099033db51abeeb20a6': 'release_perf1（M2 候选）'}
MARK = '[PERF2]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_perf1，md5 6756fb10…）')
ap.add_argument('--out', default='release_perf2', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes(); md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES: sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html: sys.exit('拒绝：基线里已有 [PERF2]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5: sys.exit(f'拒绝：perf2_core.js md5 {src_md5} ≠ {SRC_MD5}（改过源码请同步更新 SRC_MD5）')
core = SRC.read_text(encoding='utf-8')

PERF1_HEAD = '  // ===== [PERF1] M2 性能框架'

A = [
    # ---------- 公共模块与版本戳 ----------
    ('Q0 在 PERF1 之前插入 PERF2 公共模块', PERF1_HEAD, core + PERF1_HEAD),
    ('Q1a 更新联机版本戳 BV → pf2-20261203',
     "      BV: 'pf1-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PERF1] 新版本戳\n",
     "      BV: 'pf2-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PERF2] 新版本戳\n"),
    ('Q1b 更新 PERF1.VER → pf2-20261203',
     "      VER: 'pf1-20261203',\n",
     "      VER: 'pf2-20261203', // [PERF2]\n"),

    # ---------- 改动 3：像素面积预算封顶初始 DPR + 大屏最低 0.85 档 ----------
    ('Q2a PERF1 nativeCap 接入 220 万像素预算封顶',
     '    function nativeCap() { return Math.min(window.devicePixelRatio || 1, 2); }\n',
     '    function nativeCap() { return PERF2.budgetCap(Math.min(window.devicePixelRatio || 1, 2)); } // [PERF2] 像素预算封顶\n'),
    ('Q2b PERF1 availSteps 大屏掉帧允许降到 0.85',
     '      if (!out.length || out[out.length - 1] > 1.01) out.push(1);\n      return out;\n',
     '      if (!out.length || out[out.length - 1] > 1.01) out.push(1);\n'
     '      if (PERF2.allowLowStep() && out[out.length - 1] > 0.86) out.push(0.85); // [PERF2] 大屏掉帧兜底档\n'
     '      return out;\n'),

    # ---------- 改动 4a：主画布 { alpha: false } ----------
    ('Q3 主画布 2D 模式下禁用 alpha 通道（跳过全屏合成混合）',
     "  const ctx = canvas.getContext('2d');\n",
     "  const ctx = canvas.getContext('2d', { alpha: PERF2.wantAlpha }) || canvas.getContext('2d'); // [PERF2]\n"),

    # ---------- 改动 1：HITFX.backdrop 外框精确裁剪 + render 跳过多余黑底 ----------
    ('Q4a HITFX.backdrop 只对露出场外的 4 条窄边平铺（减少 90%–98.5% 填充）',
     '          c.save(); c.fillStyle = far.pat;\n'
     '          const ox = -((cam.x * P.parFar) % 512) - 512, oy = -((cam.y * P.parFar) % 512) - 512;\n'
     '          c.translate(ox, oy); c.fillRect(0, 0, viewW + 1024, viewH + 1024); c.restore();\n'
     '          if (mid && mid.ok && !trim && !low()) {\n'
     '            if (!mid.pat) mid.pat = c.createPattern(mid.img, \'repeat\');\n'
     '            c.save(); c.fillStyle = mid.pat;\n'
     '            const mx = -((cam.x * P.parMid + now * 6) % 512) - 512, my = -((cam.y * P.parMid) % 512) - 512;\n'
     '            c.translate(mx, my); c.fillRect(0, 0, viewW + 1024, viewH + 1024); c.restore();\n'
     '          }\n',
     '          const ox = -((cam.x * P.parFar) % 512) - 512, oy = -((cam.y * P.parFar) % 512) - 512;\n'
     '          PERF2.fillPatternOuter(c, far.pat, ox, oy, viewW, viewH, cam.x, cam.y, HALF_ARENA); // [PERF2]\n'
     '          if (mid && mid.ok && !trim && !low()) {\n'
     "            if (!mid.pat) mid.pat = c.createPattern(mid.img, 'repeat');\n"
     '            const mx = -((cam.x * P.parMid + now * 6) % 512) - 512, my = -((cam.y * P.parMid) % 512) - 512;\n'
     '            PERF2.fillPatternOuter(c, mid.pat, mx, my, viewW, viewH, cam.x, cam.y, HALF_ARENA); // [PERF2]\n'
     '          }\n'),
    ('Q4b render() 开头：屏幕全在地表内时跳过清黑底，否则只清外框',
     "    ctx.fillStyle = '#0c0a0f';\n    ctx.fillRect(0, 0, viewW, viewH);\n",
     '    PERF2.clearOuter(ctx, viewW, viewH, game.camera.x, game.camera.y, HALF_ARENA); // [PERF2]\n'),

    # ---------- 改动 4b：HITFX 大屏敏锐轻档 ----------
    ('Q5 HITFX trimTick 大屏 >19ms 快速收起大云影与旋转光柱保 60fps',
     '      if (ftEma > P.trimMs) { trimHi += 1; trimLo = 0; if (trim < 2 && trimHi > 120) { trim++; trimHi = 0; st.trims++; } }\n'
     '      else if (ftEma < P.untrimMs) { trimLo += 1; trimHi = 0; if (trim && trimLo > 240) { trim--; trimLo = 0; } }\n',
     '      const _p2Big = PERF2.allowLowStep(), _tMs = _p2Big ? Math.min(P.trimMs, 19) : P.trimMs, _uMs = _p2Big ? Math.min(P.untrimMs, 16.2) : P.untrimMs, _tN = _p2Big ? 60 : 120; // [PERF2]\n'
     '      if (ftEma > _tMs) { trimHi += 1; trimLo = 0; if (trim < 2 && trimHi > _tN) { trim++; trimHi = 0; st.trims++; } }\n'
     '      else if (ftEma < _uMs) { trimLo += 1; trimHi = 0; if (trim && trimLo > 240) { trim--; trimLo = 0; } }\n'),

    # ---------- 改动 2：消灭每帧 120 次强制同步重排 ----------
    ('Q6a layoutTopBanners 写 style.top 前脏检查',
     "    toast.style.top = topPx + 'px';\n    hint.style.top = topPx + 'px';\n    hint.style.bottom = 'auto';\n",
     '    PERF2.applyTopBanner(toast, hint, topPx); // [PERF2]\n'),
    ('Q6b updateTouchHint 脏检查 opacity，仅显露瞬间重排顶部横幅',
     "    if (state === 'playing' && !overlayOn && game && game.touchHintTimer > 0) {\n"
     "      game.touchHintTimer -= dt;\n"
     "      hintEl.style.opacity = (!toastOn && game.touchHintTimer > 0.4) ? '1' : '0';\n"
     "    } else {\n"
     "      hintEl.style.opacity = '0';\n"
     "    }\n",
     "    let _op = '0';\n"
     "    if (state === 'playing' && !overlayOn && game && game.touchHintTimer > 0) {\n"
     "      game.touchHintTimer -= dt;\n"
     "      _op = (!toastOn && game.touchHintTimer > 0.4) ? '1' : '0';\n"
     "    }\n"
     "    if (PERF2.setHintOpacity(hintEl, _op)) { try { layoutTopBanners(); } catch (e) {} } // [PERF2]\n"),
    ('Q6c loop() 移除每帧无条件 layoutTopBanners()（消除强制重排）',
     '    try { updateTouchHint(dt); layoutTopBanners(); } catch (e) {}\n',
     '    try { updateTouchHint(dt); if (!PERF2.on) layoutTopBanners(); } catch (e) {} // [PERF2] 移出 60fps 主循环\n'),
    ('Q6d startWave 切入战斗时同步一次顶部横幅位置',
     '    if (waveNum === 1 || !PERF1.active) PERF1.onRunStart(); // [PERF1] B4\n',
     '    if (waveNum === 1 || !PERF1.active) PERF1.onRunStart(); // [PERF1] B4\n'
     '    if (PERF2.on) { PERF2.resetLayoutCache(); try { requestAnimationFrame(layoutTopBanners); } catch (e) {} } // [PERF2]\n'),
    ('Q6e draw2() 复用 viewW / viewH / dpr，消除每帧 canvas.clientWidth 重排读取',
     '      const vw = canvas.clientWidth || window.innerWidth, vh = canvas.clientHeight || window.innerHeight, k = canvas.width / vw;\n',
     '      const vw = PERF2.on ? (viewW || window.innerWidth) : (canvas.clientWidth || window.innerWidth), vh = PERF2.on ? (viewH || window.innerHeight) : (canvas.clientHeight || window.innerHeight), k = PERF2.on ? (dpr || canvas.width / vw) : (canvas.width / vw); // [PERF2]\n'),
    ('Q6f updateHUD() 脏检查与 DOM 引用缓存',
     "    const hpPct = clamp((p.hp / effH.maxHp) * 100, 0, 100);\n"
     "    document.getElementById('hpFill').style.width = hpPct + '%';\n"
     "    document.getElementById('hpText').textContent = `${Math.ceil(p.hp)} / ${effH.maxHp}${cb1ShieldTag(0)}`;\n"
     "\n"
     "    const xpPct = clamp((game.xp / game.xpNeeded) * 100, 0, 100);\n"
     "    document.getElementById('xpFill').style.width = xpPct + '%';\n"
     "    document.getElementById('xpText').textContent = `LV.${game.level}`;\n"
     "\n"
     "    document.getElementById('waveTitle').textContent = `第 ${game.wave} 波`;\n"
     "    const timerEl = document.getElementById('waveTimer');\n"
     "    const sec = Math.max(0, Math.ceil(game.waveTime));\n"
     "    timerEl.textContent = sec;\n"
     "    timerEl.classList.toggle('urgent', sec <= 5);\n"
     "\n"
     "    document.getElementById('matText').textContent = game.materials;\n"
     "    const bagPill = document.getElementById('bagPill');\n"
     "    if (game.bag > 0) {\n"
     "      bagPill.style.display = 'inline-block';\n"
     "      bagPill.textContent = `存${game.bag}`;\n"
     "    } else {\n"
     "      bagPill.style.display = 'none';\n"
     "    }\n",
     "    const hpPct = clamp((p.hp / effH.maxHp) * 100, 0, 100);\n"
     "    const xpPct = clamp((game.xp / game.xpNeeded) * 100, 0, 100);\n"
     "    const sec = Math.max(0, Math.ceil(game.waveTime));\n"
     "    if (PERF2.on) { // [PERF2] 脏检查 + 缓存节点，无变化 0 次 DOM 写入\n"
     "      PERF2.updateHudFast(hpPct, `${Math.ceil(p.hp)} / ${effH.maxHp}${cb1ShieldTag(0)}`, xpPct, `LV.${game.level}`, `第 ${game.wave} 波`, String(sec), sec <= 5, String(game.materials), game.bag);\n"
     "    } else {\n"
     "      document.getElementById('hpFill').style.width = hpPct + '%';\n"
     "      document.getElementById('hpText').textContent = `${Math.ceil(p.hp)} / ${effH.maxHp}${cb1ShieldTag(0)}`;\n"
     "      document.getElementById('xpFill').style.width = xpPct + '%';\n"
     "      document.getElementById('xpText').textContent = `LV.${game.level}`;\n"
     "      document.getElementById('waveTitle').textContent = `第 ${game.wave} 波`;\n"
     "      const timerEl = document.getElementById('waveTimer');\n"
     "      timerEl.textContent = sec;\n"
     "      timerEl.classList.toggle('urgent', sec <= 5);\n"
     "      document.getElementById('matText').textContent = game.materials;\n"
     "      const bagPill = document.getElementById('bagPill');\n"
     "      if (game.bag > 0) { bagPill.style.display = 'inline-block'; bagPill.textContent = `存${game.bag}`; } else { bagPill.style.display = 'none'; }\n"
     "    }\n"),
    ('Q6g updateDashBtnUI() 脏检查',
     "    const btn = document.getElementById('dashBtn');\n"
     "    const arc = document.getElementById('dashCdArc');\n"
     "    const lbl = document.getElementById('dashLabel');\n"
     "    if (!btn || !arc || !lbl) return;\n"
     "    const cd = game.player ? (game.player.dashCd || 0) : 0;\n"
     "    const maxCd = (game.player && game.player.dashMaxCd) ? game.player.dashMaxCd : 3.5;\n"
     "    const ratio = clamp(cd / maxCd, 0, 1);\n"
     "    arc.style.strokeDashoffset = (207.3 * ratio).toFixed(1);\n"
     "    btn.classList.toggle('cooling', cd > 0);\n"
     "    const dashLabels = { balanced: '磁冲', brawler: '冲撞', ranger: '翻滚', engineer: '齐射', demoman: '跳雷', vampire: '血影', detective: '滑板', ...CB1.DASH_LABEL };\n"
     "    const cid = game.char ? game.char.id : 'balanced';\n"
     "    lbl.textContent = cd > 0 ? cd.toFixed(1) : (dashLabels[cid] || '冲刺');\n",
     "    const cd = game.player ? (game.player.dashCd || 0) : 0;\n"
     "    const maxCd = (game.player && game.player.dashMaxCd) ? game.player.dashMaxCd : 3.5;\n"
     "    const ratio = clamp(cd / maxCd, 0, 1);\n"
     "    const dashLabels = { balanced: '磁冲', brawler: '冲撞', ranger: '翻滚', engineer: '齐射', demoman: '跳雷', vampire: '血影', detective: '滑板', ...CB1.DASH_LABEL };\n"
     "    const cid = game.char ? game.char.id : 'balanced';\n"
     "    const arcOff = (207.3 * ratio).toFixed(1), lblTxt = cd > 0 ? cd.toFixed(1) : (dashLabels[cid] || '冲刺');\n"
     "    if (PERF2.on) { // [PERF2] 脏检查\n"
     "      if (!PERF2.updateDashFast(arcOff, cd > 0, lblTxt)) return;\n"
     "    } else {\n"
     "      const btn = document.getElementById('dashBtn'), arc = document.getElementById('dashCdArc'), lbl = document.getElementById('dashLabel');\n"
     "      if (!btn || !arc || !lbl) return;\n"
     "      arc.style.strokeDashoffset = arcOff;\n"
     "      btn.classList.toggle('cooling', cd > 0);\n"
     "      lbl.textContent = lblTxt;\n"
     "    }\n"),
    ('Q6h renderCoopHud() 联机 HUD 100ms 节流（减少每帧 classList 抖动）',
     '  function renderCoopHud() {\n    if (!isCoopMode()) return;\n',
     '  function renderCoopHud(force) {\n    if (!isCoopMode() || PERF2.coopHudShouldSkip(force)) return; // [PERF2]\n'),
]

for name, old, new in A:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败 [{name}]：命中 {c} 次（期望 1 次）\n  {old[:160]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)
out_idx = out / 'index.html'
out_idx.write_text(html, encoding='utf-8')
new_md5 = hashlib.md5(out_idx.read_bytes()).hexdigest()
print(f'OK: {base.name} ({md5[:8]}) -> {out.name} ({new_md5})')
print(f'    anchors={len(A)}, markers={html.count(MARK)}, delta={len(html.encode()) - len(raw):+d} B')
