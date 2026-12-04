#!/usr/bin/env python3
"""[PERF3] v2.0.1 流畅版补丁生成器（release_v2_s3 -> release_perf3）。

改动清单（遵循 AGENTS.md §3 补丁规范，URL 开关 ?perf3=0 一键关闭）：
  P0: 匿名帧率统计扩展（p99 / >33ms 长帧数 / 刷新率 / 画质档 / 角色 / GL 退回原因 / 帧率上限模式）
      + 暂停菜单与大厅设置「显示帧率」与「帧率上限（跟随屏幕 / 锁定 60）」开关；
  P1: WebGL 按设备自动开启（WebGL2 + 排除软渲染 + 稳定分桶灰度放量 glRollout + 3s 首检 + version.json 远程一键关闭）；
  P2: 开战前贴图预解码（img.decode）+ 合并多余的 cb1Loop / ANIMFW 心跳 rAF 到主循环；
  P3: 热路径零 GC（视觉特效与弹幕 swap-and-pop + 粒子/飘字对象池 + TANum 13 字形位图条消除 192 缓存抖动
      + 低血红晕离屏预烘焙 + 战斗中 localStorage 延迟到波次结束/暂停/退出落盘）；
  P4: 屏幕刷新率检测 + 60fps+ 自适应画质阶梯（粒子 → 光源 → DPR → 贴花 → 高刷自动稳锁 60fps，D39）；
  + 更新内置 PN1 公告与 version.json（v2.0.1 + glRollout: 0.1）。

用法：
  python3 tools/apply_perf3.py --src release_v2_s3 --out release_perf3
"""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    '3b5fb0ef24cedd15d6485f719fb49f93',  # release_v2_s3
}


def md5_of(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text, old, new, label):
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_perf3] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


PERF3_MODULE = r'''  // ===== [PERF3] v2.0.1 稳定 60fps+：自动 WebGL 灰度放量 + 零 GC 对象池/字形条 + 延迟落盘 + 高刷自适应 =====
  // 开关：?perf3=0 全关回退到 v2.0.0；?glrollout=0..1 覆盖放量比例；?glsoft=1 允许软渲染测自动 GL；
  // ?glbucket=0..99 固定设备分桶；?fpscap=auto|60；?fpshud=1|0。
  const PERF3 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('perf3') !== '0';

    const BUCKET_KEY = 'tudou_gl_bucket_v1';
    const ROLLOUT_KEY = 'tudou_gl_rollout_v1';
    const FPSHUD_KEY = 'tudou_perf3_fps_hud_v1';
    const FPSCAP_KEY = 'tudou_perf3_fpscap_v1';
    const DEFAULT_ROLLOUT = 0.10;
    const SOFT_RE = /SwiftShader|llvmpipe|SoftPipe|Software|Basic Render Driver|Mesa OffScreen/i;

    // 1. 持久化用户开关：显示帧率 / 帧率上限
    let fpsHudOn = false;
    try { fpsHudOn = localStorage.getItem(FPSHUD_KEY) === '1'; } catch (e) {}
    if (g('fpshud') === '1') fpsHudOn = true;
    else if (g('fpshud') === '0') fpsHudOn = false;

    let fpsCapMode = 'auto'; // 'auto'（D39：跟随屏幕刷新率）| '60'（手动锁定 60）
    try {
      const sv = localStorage.getItem(FPSCAP_KEY);
      if (sv === 'auto' || sv === '60') fpsCapMode = sv;
    } catch (e) {}
    if (g('fpscap') === '60' || g('fpscap') === 'auto') fpsCapMode = g('fpscap');

    // 2. WebGL 硬件检测 + 稳定分桶灰度放量（D26/D27）
    function getBucket() {
      const bp = g('glbucket');
      if (bp != null && bp !== '') {
        const bv = parseInt(bp, 10);
        if (isFinite(bv) && bv >= 0 && bv <= 99) return bv;
      }
      try {
        const s = localStorage.getItem(BUCKET_KEY);
        if (s != null && s !== '') {
          const v = parseInt(s, 10);
          if (isFinite(v) && v >= 0 && v <= 99) return v;
        }
        const nv = Math.floor(Math.random() * 100);
        localStorage.setItem(BUCKET_KEY, String(nv));
        return nv;
      } catch (e) { return 50; }
    }
    function getRollout() {
      const rp = g('glrollout');
      if (rp != null && rp !== '') {
        const rv = parseFloat(rp);
        if (isFinite(rv) && rv >= 0 && rv <= 1) return rv;
      }
      try {
        const s = localStorage.getItem(ROLLOUT_KEY);
        if (s != null && s !== '') {
          const rv = parseFloat(s);
          if (isFinite(rv) && rv >= 0 && rv <= 1) return rv;
        }
      } catch (e) {}
      return DEFAULT_ROLLOUT;
    }
    const glProbeInfo = { checked: false, eligible: false, reason: '', renderer: '', bucket: -1, rollout: DEFAULT_ROLLOUT, mode: 'off' };
    function probeGlDecision() {
      if (glProbeInfo.checked) return glProbeInfo;
      glProbeInfo.checked = true;
      const glp = g('gl');
      if (glp === '1') { glProbeInfo.eligible = true; glProbeInfo.mode = 'param'; glProbeInfo.reason = 'url_gl_1'; return glProbeInfo; }
      if (glp === '0' || !on) { glProbeInfo.eligible = false; glProbeInfo.mode = 'off'; glProbeInfo.reason = !on ? 'perf3_off' : 'url_gl_0'; return glProbeInfo; }
      const rollout = getRollout();
      const bucket = getBucket();
      glProbeInfo.rollout = rollout;
      glProbeInfo.bucket = bucket;
      if (rollout <= 0) { glProbeInfo.eligible = false; glProbeInfo.mode = 'rollout0'; glProbeInfo.reason = 'rollout_0'; return glProbeInfo; }
      if (bucket >= Math.round(rollout * 100)) { glProbeInfo.eligible = false; glProbeInfo.mode = 'bucket_out'; glProbeInfo.reason = 'bucket_out'; return glProbeInfo; }
      try {
        const c = document.createElement('canvas');
        c.width = 2; c.height = 2;
        const allowSoft = g('glsoft') === '1';
        const ctx = c.getContext('webgl2', allowSoft ? {} : { failIfMajorPerformanceCaveat: true });
        if (!ctx) { glProbeInfo.eligible = false; glProbeInfo.mode = 'no_gl2'; glProbeInfo.reason = 'no_webgl2'; return glProbeInfo; }
        let ren = '';
        try {
          const dbg = ctx.getExtension('WEBGL_debug_renderer_info');
          if (dbg) ren = String(ctx.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || '');
        } catch (e) {}
        glProbeInfo.renderer = ren.slice(0, 64);
        try { const lc = ctx.getExtension('WEBGL_lose_context'); if (lc) lc.loseContext(); } catch (e) {}
        if (!allowSoft && (!ren || SOFT_RE.test(ren))) {
          glProbeInfo.eligible = false; glProbeInfo.mode = 'soft_gpu'; glProbeInfo.reason = 'software_renderer';
          return glProbeInfo;
        }
        glProbeInfo.eligible = true; glProbeInfo.mode = 'auto'; glProbeInfo.reason = 'ok';
      } catch (e) {
        glProbeInfo.eligible = false; glProbeInfo.mode = 'probe_err'; glProbeInfo.reason = 'probe_err';
      }
      return glProbeInfo;
    }

    function applyRemoteGl(val) {
      if (!on || val == null) return;
      const rv = Number(val);
      if (!isFinite(rv) || rv < 0 || rv > 1) return;
      glProbeInfo.rollout = rv;
      try { localStorage.setItem(ROLLOUT_KEY, String(rv)); } catch (e) {}
      // 远程紧急熔断：glRollout=0 且非 URL 强制 ?gl=1 时立即切回 2D
      if (rv === 0 && g('gl') !== '1') {
        try { if (typeof PIXI1 !== 'undefined' && PIXI1.glActive && PIXI1.glActive()) PIXI1.fallback('remote_off', false); } catch (e) {}
      }
    }

    // 3. 屏幕刷新率估算 + 高刷自动稳锁 60fps（D39）
    let hzSamples = [], detectedHz = 60, autoLock60 = false;
    let lastPacedTs = 0, slowHiSec = 0, fastHiSec = 0, hiSum = 0, hiCnt = 0;
    let decStep = 0; // 0=正常, 1=低贴花(decal阶梯)
    let pillEl = null, lastPillAt = 0;
    const pillRing = new Float32Array(60);
    let prIdx = 0, prLen = 0;

    function bucketHz(ms) {
      if (ms < 7.8) return 144;
      if (ms < 9.5) return 120;
      if (ms < 12.8) return 90;
      return 60;
    }
    function sampleHz(rawMs) {
      if (hzSamples.length >= 60 || !(rawMs >= 3 && rawMs <= 30)) return;
      hzSamples.push(rawMs);
      if (hzSamples.length === 24 || hzSamples.length === 60) {
        const s = hzSamples.slice().sort((a, b) => a - b);
        detectedHz = bucketHz(s[Math.floor(s.length * 0.25)]);
        st.hz = detectedHz;
      }
    }
    function shouldSkipFrame(now) {
      if (!on) return false;
      const lock60 = (fpsCapMode === '60') || autoLock60;
      if (!lock60 || detectedHz < 80) { lastPacedTs = now; return false; }
      if (lastPacedTs > 0 && (now - lastPacedTs) < 15.2) { st.pacedSkips++; return true; }
      lastPacedTs = now;
      return false;
    }
    function onFrame(rawMs, now, stName) {
      if (!on) return;
      sampleHz(rawMs);
      if (rawMs > 0 && rawMs < 250) {
        pillRing[prIdx] = rawMs; prIdx = (prIdx + 1) % 60; if (prLen < 60) prLen++;
      }
      // 玩家级精简帧率胶囊（仅在未开调试 ?perfhud=1 时显示）
      if (fpsHudOn && !(typeof PERF1 !== 'undefined' && PERF1.hud) && (now - lastPillAt >= 480 || !pillEl)) {
        lastPillAt = now;
        if (!pillEl) {
          pillEl = document.createElement('div');
          pillEl.id = 'perf3FpsPill';
          pillEl.setAttribute('aria-hidden', 'true');
          pillEl.style.cssText = 'position:fixed;left:10px;bottom:calc(env(safe-area-inset-bottom,0px) + 78px);z-index:38;pointer-events:none;padding:3px 8px;border-radius:999px;background:rgba(10,14,26,.74);color:#e2e8f0;font:700 11px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace;border:1px solid rgba(148,163,184,.34);font-variant-numeric:tabular-nums;';
          document.body.appendChild(pillEl);
        }
        pillEl.style.display = 'block';
        let sum = 0; for (let i = 0; i < prLen; i++) sum += pillRing[i];
        const fps = prLen && sum > 0 ? Math.round(1000 / (sum / prLen)) : 0;
        const gl = (typeof PIXI1 !== 'undefined' && PIXI1.glActive && PIXI1.glActive()) ? 'GL' : '2D';
        const cap = (fpsCapMode === '60' || autoLock60) ? ' 60' : '';
        pillEl.textContent = fps + ' FPS · ' + gl + cap;
        pillEl.style.color = fps >= 55 ? '#86efac' : (fps >= 40 ? '#fde047' : '#fca5a5');
      } else if ((!fpsHudOn || (typeof PERF1 !== 'undefined' && PERF1.hud)) && pillEl) {
        pillEl.style.display = 'none';
      }

      // P4: 60fps+ 自适应画质阶梯（粒子 → 光源 → DPR → 贴花 → 高刷自动稳锁 60fps）
      if (stName !== 'playing' || !(rawMs > 0 && rawMs < 250)) {
        hiSum = 0; hiCnt = 0; slowHiSec = 0; fastHiSec = 0;
        return;
      }
      hiSum += rawMs; hiCnt++;
      if (hiSum >= 1000) {
        const avg = hiSum / hiCnt;
        hiSum = 0; hiCnt = 0;
        const qTier = (typeof GFXM4 !== 'undefined' && GFXM4.Q2) ? GFXM4.Q2.tier : 'high';
        const qAuto = (typeof GFXM4 !== 'undefined' && GFXM4.Q2) ? GFXM4.Q2.mode === 'auto' : true;
        // 阶梯 4：低画质下仍 >20ms 时，减半贴花/碎屑上限
        if (qAuto && qTier === 'low' && avg > 20 && decStep === 0) {
          decStep = 1; st.decalReduced++;
          try { if (typeof FX_CAPS !== 'undefined') { FX_CAPS.splats = Math.min(FX_CAPS.splats, 8); FX_CAPS.debris = Math.min(FX_CAPS.debris, 10); } } catch (e) {}
        }
        // 阶梯 5（D39）：高刷屏在最低档仍稳不住高刷（>11.5ms 连续 3 秒）→ 自动稳锁 60fps
        if (detectedHz >= 80 && fpsCapMode === 'auto' && !autoLock60) {
          if (qTier === 'low' && avg > 11.5) {
            slowHiSec++;
            if (slowHiSec >= 3) {
              autoLock60 = true; slowHiSec = 0; st.autoLock60Cnt++;
              try { showToast('已自动稳锁 60 帧以保持流畅'); } catch (e) {}
            }
          } else { slowHiSec = 0; }
        } else if (autoLock60 && avg <= 16.8) {
          fastHiSec++;
        }
      }
    }

    // 4. P3 零 GC 对象池 + Swap-and-Pop
    const POOLS = { particles: [], floatTexts: [] };
    const POOL_CAP = { particles: 128, floatTexts: 96 };
    function swapPop(arr, i, poolName) {
      if (!arr || i < 0 || i >= arr.length) return;
      const dead = arr[i];
      const last = arr.length - 1;
      if (i !== last) arr[i] = arr[last];
      arr.length = last;
      st.swapPops++;
      if (on && poolName && dead && POOLS[poolName] && POOLS[poolName].length < POOL_CAP[poolName]) {
        POOLS[poolName].push(dead);
        st.poolRecycled++;
      }
    }
    function allocParticle(x, y, vx, vy, r, color, life, maxLife, shape) {
      let o = (on && POOLS.particles.length) ? POOLS.particles.pop() : null;
      if (o) { st.poolReused++; } else { o = {}; st.poolAlloc++; }
      o.x = x; o.y = y; o.vx = vx; o.vy = vy; o.r = r; o.color = color;
      o.life = life; o.maxLife = maxLife; o.shape = shape || undefined; o.isDust = false;
      return o;
    }
    function allocFloat(x, y, text, color, size, icon) {
      let o = (on && POOLS.floatTexts.length) ? POOLS.floatTexts.pop() : null;
      if (o) { st.poolReused++; } else { o = {}; st.poolAlloc++; }
      o.x = x; o.y = y; o.text = text; o.color = color; o.size = size; o.icon = icon;
      o.life = 0.65; o.maxLife = 0.65; o.vy = -48; o._v2g = 0; o._v2h = null; o._f1s = 0;
      return o;
    }

    // 5. P3 TANum 13 字形位图条（替代 192 缓存频繁整清导致的离屏画布 GC）
    const GLYPHS = '0123456789+-!';
    const GLYPH_STRIPS = new Map();
    const NUM_RE = /^[+\-]?\d+!?$/;
    function getNumStrip(color, sz, lw) {
      const szB = Math.max(12, Math.min(48, Math.round(sz / 2) * 2));
      const key = color + '|' + szB + '|' + lw;
      let strip = GLYPH_STRIPS.get(key);
      if (strip) { st.glyphHit++; return strip; }
      const font = '900 ' + szB + 'px "TANum", PotatoSans, "PingFang SC", sans-serif';
      try { if (document.fonts && document.fonts.check && !document.fonts.check('900 ' + szB + 'px "TANum"', '0')) return null; } catch (e) {}
      if (GLYPH_STRIPS.size >= 36) GLYPH_STRIPS.clear();
      const k = Math.max(1, Math.min(2, (typeof dpr === 'number' && dpr) || 1));
      const cw = Math.ceil(szB * 0.92 + lw * 2 + 4);
      const ch = Math.ceil(szB * 1.32 + lw * 2 + 4);
      const asc = Math.ceil(szB * 1.02 + lw);
      const cv = document.createElement('canvas');
      cv.width = Math.ceil(cw * GLYPHS.length * k);
      cv.height = Math.ceil(ch * k);
      const g = cv.getContext('2d');
      g.scale(k, k); g.font = font; g.textAlign = 'center'; g.lineJoin = 'round'; g.miterLimit = 2;
      g.strokeStyle = '#141118'; g.lineWidth = lw; g.fillStyle = color;
      const adv = new Float32Array(GLYPHS.length);
      for (let i = 0; i < GLYPHS.length; i++) {
        const chs = GLYPHS[i];
        const cx = i * cw + cw * 0.5;
        g.strokeText(chs, cx, asc);
        g.fillText(chs, cx, asc);
        adv[i] = Math.max(szB * 0.42, g.measureText(chs).width * 0.94);
      }
      strip = { cv, cw, ch, asc, k, adv, szB };
      GLYPH_STRIPS.set(key, strip);
      st.glyphBuilt++;
      return strip;
    }
    function drawNumText(c, raw, color, sz, lw, x, y) {
      if (!on || !raw || !NUM_RE.test(raw)) return false;
      const sp = getNumStrip(color || '#fff', sz, lw);
      if (!sp) return false;
      let totW = 0;
      const n = raw.length;
      for (let i = 0; i < n; i++) {
        const gi = GLYPHS.indexOf(raw[i]);
        if (gi < 0) return false;
        totW += sp.adv[gi];
      }
      let curX = x - totW * 0.5;
      const dy = y - sp.asc;
      for (let i = 0; i < n; i++) {
        const gi = GLYPHS.indexOf(raw[i]);
        const gw = sp.adv[gi];
        c.drawImage(sp.cv, gi * sp.cw * sp.k, 0, sp.cw * sp.k, sp.ch * sp.k, curX + gw * 0.5 - sp.cw * 0.5, dy, sp.cw, sp.ch);
        curX += gw;
      }
      return true;
    }

    // 6. P3 低血红晕离屏缓存 + 减少动态标志缓存（消除每帧 createRadialGradient + localStorage.getItem）
    let lowVigCv = null, rmCache = null;
    function isReduceMotionCached() {
      if (rmCache === null) {
        try { rmCache = localStorage.getItem('tudou_agent_reduce_motion') === '1'; } catch (e) { rmCache = false; }
      }
      return rmCache;
    }
    function invalidateRmCache() { rmCache = null; }
    function drawLowHpVignette(c, vw, vh, t) {
      const pulse = isReduceMotionCached() ? 0.26 : (0.22 + Math.abs(Math.sin(t * 6.5)) * 0.22);
      if (!lowVigCv) {
        lowVigCv = document.createElement('canvas');
        lowVigCv.width = 256; lowVigCv.height = 256;
        const g = lowVigCv.getContext('2d');
        const gr = g.createRadialGradient(128, 128, 56, 128, 128, 168);
        gr.addColorStop(0, 'rgba(220,38,38,0)');
        gr.addColorStop(1, 'rgba(220,38,38,1)');
        g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
        st.vigBaked++;
      }
      c.save();
      c.globalAlpha = pulse;
      c.drawImage(lowVigCv, 0, 0, vw, vh);
      c.restore();
    }

    // 7. P3 战斗内 localStorage 延迟写入队列（零战中同步磁盘写）
    const pendingSaves = Object.create(null);
    function deferSave(key, fn) {
      if (!on) { fn(); return; }
      const inCombat = (typeof state !== 'undefined' && state === 'playing');
      if (inCombat) {
        pendingSaves[key] = fn;
        st.deferredSaves++;
      } else {
        delete pendingSaves[key];
        fn();
      }
    }
    function flushSaves() {
      const keys = Object.keys(pendingSaves);
      for (let i = 0; i < keys.length; i++) {
        const fn = pendingSaves[keys[i]];
        delete pendingSaves[keys[i]];
        try { fn(); st.flushedSaves++; } catch (e) {}
      }
    }

    // 8. P2 开战前贴图异步预解码
    function predecodeRun(charId) {
      if (!on) return;
      try {
        if (typeof HAND_DRAWN_IMGS !== 'undefined') {
          const keys = Object.keys(HAND_DRAWN_IMGS);
          for (let i = 0; i < keys.length; i++) {
            const im = HAND_DRAWN_IMGS[keys[i]];
            if (im && !im._p3Dec && im.src && typeof im.decode === 'function') {
              im._p3Dec = 1;
              im.decode().then(() => { st.predecoded++; }).catch(() => {});
            }
          }
        }
      } catch (e) {}
    }

    // 9. P2 合并多余 rAF（ANIMFW 心跳与 cb1FrameAny 由主 loop 统一驱动）
    let hbCb = null, cb1Fn = null, lastCb1Now = 0;
    function registerHb(fn) { hbCb = fn; }
    function registerCb1(fn) { cb1Fn = fn; lastCb1Now = performance.now(); }
    function tickUnified(now) {
      if (hbCb) { try { hbCb(); } catch (e) {} }
      if (cb1Fn) {
        const dt = Math.min(0.1, Math.max(0, (now - lastCb1Now) / 1000));
        lastCb1Now = now;
        try { cb1Fn(dt); } catch (e) {}
      }
    }

    // 10. UI 按钮同步（暂停菜单 + 大厅设置）
    function syncUi() {
      const fpsTxt = '显示帧率：' + (fpsHudOn ? '已开启' : '已关闭');
      const capTxt = fpsCapMode === '60' ? '帧率：锁定 60' : '帧率：跟随屏幕';
      for (const id of ['pauseFpsBtn', 'paTFpsBtn']) {
        const b = document.getElementById(id); if (b) b.textContent = fpsTxt;
      }
      for (const id of ['pauseFpsCapBtn', 'paTFpsCapBtn']) {
        const b = document.getElementById(id); if (b) b.textContent = capTxt;
      }
    }
    function toggleFpsHud() {
      fpsHudOn = !fpsHudOn;
      try { localStorage.setItem(FPSHUD_KEY, fpsHudOn ? '1' : '0'); } catch (e) {}
      syncUi();
      if (!fpsHudOn && pillEl) pillEl.style.display = 'none';
      try { showToast(fpsHudOn ? '已开启实时帧率显示' : '已关闭实时帧率显示'); } catch (e) {}
      return fpsHudOn;
    }
    function toggleFpsCap() {
      fpsCapMode = (fpsCapMode === '60') ? 'auto' : '60';
      if (fpsCapMode === 'auto') autoLock60 = false;
      try { localStorage.setItem(FPSCAP_KEY, fpsCapMode); } catch (e) {}
      syncUi();
      try { showToast(fpsCapMode === '60' ? '帧率上限：已锁定 60 帧' : '帧率上限：跟随屏幕刷新率'); } catch (e) {}
      return fpsCapMode;
    }
    function bindUi() {
      for (const id of ['pauseFpsBtn', 'paTFpsBtn']) {
        const b = document.getElementById(id);
        if (b && !b._p3Bound) { b._p3Bound = 1; b.addEventListener('click', toggleFpsHud); }
      }
      for (const id of ['pauseFpsCapBtn', 'paTFpsCapBtn']) {
        const b = document.getElementById(id);
        if (b && !b._p3Bound) { b._p3Bound = 1; b.addEventListener('click', toggleFpsCap); }
      }
      // 监听减少动态开关点击，即时清缓存
      const rb = document.getElementById('pauseReduceBtn');
      if (rb && !rb._p3RmBound) { rb._p3RmBound = 1; rb.addEventListener('click', () => setTimeout(invalidateRmCache, 0)); }
      syncUi();
    }

    const st = {
      on, hz: 60, autoLock60Cnt: 0, pacedSkips: 0, decalReduced: 0,
      swapPops: 0, poolReused: 0, poolRecycled: 0, poolAlloc: 0,
      glyphHit: 0, glyphBuilt: 0, vigBaked: 0,
      deferredSaves: 0, flushedSaves: 0, predecoded: 0
    };

    window.addEventListener('DOMContentLoaded', () => {
      bindUi();
      // 启动后 1.5s 轻量拉一次 version.json 同步最新 glRollout（不阻断首屏）
      if (on) {
        setTimeout(() => {
          fetch('version.json?t=' + Date.now(), { cache: 'no-store' })
            .then(r => r.ok ? r.json() : null)
            .then(vj => { if (vj && vj.glRollout != null) applyRemoteGl(vj.glRollout); })
            .catch(() => {});
        }, 1500);
      }
    });
    window.addEventListener('visibilitychange', () => { if (document.hidden) flushSaves(); });
    window.addEventListener('pagehide', () => { flushSaves(); });

    const api = {
      VER: 'perf3-20261204',
      on, st, glProbeInfo,
      get fpsHudOn() { return fpsHudOn; },
      get fpsCapMode() { return fpsCapMode; },
      get autoLock60() { return autoLock60; },
      get hz() { return detectedHz; },
      fcCode() { return fpsCapMode === '60' ? 2 : (autoLock60 ? 1 : 0); },
      probeGlDecision, applyRemoteGl, shouldSkipFrame, onFrame,
      swapPop, allocParticle, allocFloat, drawNumText, drawLowHpVignette,
      deferSave, flushSaves, predecodeRun, registerHb, registerCb1, tickUnified,
      toggleFpsHud, toggleFpsCap, syncUi, bindUi, invalidateRmCache
    };
    try { window.__perf3 = api; } catch (e) {}
    return api;
  })();
  // ===== end [PERF3] 公共模块 =====

'''


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        sys.exit(f'拒绝覆盖已存在的输出目录：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        sys.exit(f'缺少源 index.html：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        sys.exit(f'基线 index.html md5 {h} 不在白名单 {sorted(BASELINE_MD5S)} 中，中止！')

    # 校验并构建 patch_notes/notes.json
    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))
    subprocess.run([sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py')], check=True)

    shutil.copytree(src_dir, out_dir)
    out_idx = out_dir / 'index.html'
    txt = out_idx.read_text(encoding='utf-8')

    # 1. 注入 PERF3 模块（紧接在 PERF1 之前）
    txt = replace_once(
        txt,
        '  // ===== [PERF1] M2 性能框架：帧率面板 + 动态 DPR + 静态贴花层烘焙 + 视口裁剪 + 匿名帧率上报 =====',
        PERF3_MODULE + '  // ===== [PERF1] M2 性能框架：帧率面板 + 动态 DPR + 静态贴花层烘焙 + 视口裁剪 + 匿名帧率上报 =====',
        'inject_PERF3_module',
    )

    # 2. P0: PERF1 版本戳 + p99/长帧统计 + 新遥测字段（f9/lf/hz/qt/ch/gr/fc）
    txt = replace_once(
        txt,
        "      VER: 'v2-s3-20261204', /* [CHAR_RULE][DANGER] */",
        "      VER: 'v2.0.1-perf3', /* [PERF3] */",
        'perf1_ver',
    )
    txt = replace_once(
        txt,
        '    let segFrames = 0, segSumMs = 0, segMaxE = 0, segSamples = [];\n\n    function resetSeg() { segFrames = 0; segSumMs = 0; segMaxE = 0; segSamples.length = 0; }',
        '    let segFrames = 0, segSumMs = 0, segMaxE = 0, segLongF = 0, segSamples = []; /* [PERF3] */\n\n    function resetSeg() { segFrames = 0; segSumMs = 0; segMaxE = 0; segLongF = 0; segSamples.length = 0; }',
        'perf1_seg_longframes',
    )
    txt = replace_once(
        txt,
        '      return a[Math.min(len - 1, Math.floor(len * 0.95))];\n    }',
        '      return a[Math.min(len - 1, Math.floor(len * 0.95))];\n    }\n    function pct99(arr, len) { /* [PERF3] */\n      if (!len) return 0;\n      const a = new Array(len); for (let i = 0; i < len; i++) a[i] = arr[i];\n      a.sort((x, y) => x - y);\n      return a[Math.min(len - 1, Math.floor(len * 0.99))];\n    }',
        'perf1_pct99',
    )
    txt = replace_once(
        txt,
        '          segFrames++; segSumMs += rawMs;',
        '          segFrames++; segSumMs += rawMs; if (rawMs > 33.3) segLongF++; /* [PERF3] */',
        'perf1_count_longframes',
    )
    txt = replace_once(
        txt,
        '''          gl: (typeof PIXI1 !== 'undefined' ? PIXI1.glState() : 0) // [PIXI1]
        };''',
        '''          gl: (typeof PIXI1 !== 'undefined' ? PIXI1.glState() : 0), // [PIXI1]
          f9: Math.round(pct99(segSamples, segSamples.length)), // [PERF3] p99 ms
          lf: segLongF | 0, // [PERF3] >33.3ms 长帧计数
          hz: (typeof PERF3 !== 'undefined' ? PERF3.hz : 60), // [PERF3] 刷新率估算
          qt: (typeof GFXM4 !== 'undefined' && GFXM4.Q2 ? (GFXM4.Q2.tier || 'h')[0] : 'h'), // [PERF3] 画质档
          ch: (typeof game !== 'undefined' && game && game.char && game.char.id) ? String(game.char.id).slice(0, 20) : '', // [PERF3] 角色
          gr: (typeof PIXI1 !== 'undefined' && PIXI1.st && PIXI1.st.fallbackReason) ? String(PIXI1.st.fallbackReason).slice(0, 28) : '', // [PERF3] GL 回退原因
          fc: (typeof PERF3 !== 'undefined' ? PERF3.fcCode() : 0) // [PERF3] 0跟随/1自动锁60/2手动锁60
        };''',
        'perf1_beacon_fields',
    )

    # 3. P1: PIXI1 自动开启 WebGL（D26/D27 灰度放量）+ 首 3 秒自检
    txt = replace_once(
        txt,
        "    const wantGl = on && g('gl') === '1';",
        "    const _p3Gl = (typeof PERF3 !== 'undefined') ? PERF3.probeGlDecision() : { eligible: g('gl') === '1', mode: 'legacy' }; // [PERF3] D26\n    const wantGl = on && !!_p3Gl.eligible;",
        'pixi1_auto_gl',
    )
    txt = replace_once(
        txt,
        '''        if (avg > 45) {
          slowStreak++;
          if (slowStreak >= 5) fallback('perf_breaker_' + Math.round(avg) + 'ms', true);
        } else {
          slowStreak = 0;
        }''',
        '''        const _p3Lim = (typeof PERF3 !== 'undefined' && PERF3.on && st.framesGl < 260) ? 3 : 5; // [PERF3] 首 3 秒快速自检
        if (avg > 45) {
          slowStreak++;
          if (slowStreak >= _p3Lim) fallback((_p3Lim === 3 ? 'selfcheck_' : 'perf_breaker_') + Math.round(avg) + 'ms', true);
        } else {
          slowStreak = 0;
        }''',
        'pixi1_selfcheck_3s',
    )

    # 4. P4: GFXM4.Q2 目标帧率提档至 60fps（高档→中档阈值从 22ms 收紧到 18.5ms，中档→低档从 30ms 收紧到 24ms）
    txt = replace_once(
        txt,
        '''          if (avg > 30) { overLow++; overMed++; }
          else if (avg > 22) { overMed++; overLow = 0; }''',
        '''          const _tLow = (typeof PERF3 !== 'undefined' && PERF3.on) ? 24 : 30; // [PERF3] P4 60fps 目标
          const _tMed = (typeof PERF3 !== 'undefined' && PERF3.on) ? 18.5 : 22;
          if (avg > _tLow) { overLow++; overMed++; }
          else if (avg > _tMed) { overMed++; overLow = 0; }''',
        'gfxm4_q2_60fps_thresholds',
    )

    # 5. P0/P4 UI: 暂停菜单与大厅设置新增「显示帧率」与「帧率上限」按钮
    txt = replace_once(
        txt,
        '''          <button id="pauseVibBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">震动：已开启</button>
        </div>''',
        '''          <button id="pauseVibBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">震动：已开启</button>
        </div>
        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [PERF3] -->
          <button id="pauseFpsBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">显示帧率：已关闭</button>
          <button id="pauseFpsCapBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">帧率：跟随屏幕</button>
        </div>''',
        'pause_fps_buttons',
    )
    txt = replace_once(
        txt,
        '<button id="paThemeBtn" class="btn-secondary" type="button">节日装扮：开</button><!-- [THEME1] -->',
        '<button id="paThemeBtn" class="btn-secondary" type="button">节日装扮：开</button><!-- [THEME1] -->\n      <button id="paTFpsBtn" class="btn-secondary" type="button">显示帧率：已关闭</button><!-- [PERF3] -->\n      <button id="paTFpsCapBtn" class="btn-secondary" type="button">帧率：跟随屏幕</button><!-- [PERF3] -->',
        'settings_fps_buttons',
    )

    # 6. PN1 同步 version.json 的 glRollout + 嵌入 v2.0.1 公告 DATA
    txt = replace_once(
        txt,
        'try { if (window.__theme1 && window.__theme1.applyRemote) window.__theme1.applyRemote(vj.theme); } catch (e) {}',
        'try { if (window.__theme1 && window.__theme1.applyRemote) window.__theme1.applyRemote(vj.theme); } catch (e) {}\n        try { if (typeof PERF3 !== \'undefined\' && vj.glRollout != null) PERF3.applyRemoteGl(vj.glRollout); } catch (e) {} /* [PERF3] */',
        'pn1_remote_glrollout',
    )
    # 替换 PN1 DATA 行
    old_data_prefix = '    const DATA = {"theme": "winter", "versions": [{"ver": "2.0.0",'
    if txt.count(old_data_prefix) != 1:
        raise RuntimeError('[apply_perf3] 未找到 PN1 DATA 锚点')
    i0 = txt.index(old_data_prefix)
    i1 = txt.index('\n', i0)
    new_data_line = '    const DATA = ' + json.dumps(notes_data, ensure_ascii=False) + ';'
    txt = txt[:i0] + new_data_line + txt[i1:]

    # 7. P3: 战斗内 localStorage 延迟写入（saveCodex / saveAch / cb1Save）+ 关键节点 flush
    txt = replace_once(
        txt,
        '''    function saveCodex() {
      try { localStorage.setItem(CODEX_KEY, JSON.stringify(codex)); } catch (e) {}
    }''',
        '''    function saveCodex() {
      PERF3.deferSave('codex', () => { try { localStorage.setItem(CODEX_KEY, JSON.stringify(codex)); } catch (e) {} }); // [PERF3]
    }''',
        'defer_saveCodex',
    )
    txt = replace_once(
        txt,
        '''    function saveAch() {
      try { localStorage.setItem(ACH_KEY, JSON.stringify(achMap)); } catch (e) {}
    }''',
        '''    function saveAch() {
      PERF3.deferSave('ach', () => { try { localStorage.setItem(ACH_KEY, JSON.stringify(achMap)); } catch (e) {} }); // [PERF3]
    }''',
        'defer_saveAch',
    )
    txt = replace_once(
        txt,
        '''  function cb1Save() {
    if (!CB1P) return;
    CB1P.updatedAt = Date.now();
    if (CB1P.tele.length > 40) CB1P.tele = CB1P.tele.slice(-40);
    try { localStorage.setItem(CB1.SAVE_KEY, JSON.stringify(CB1P)); } catch (e) {}
  }''',
        '''  function cb1Save() {
    if (!CB1P) return;
    CB1P.updatedAt = Date.now();
    if (CB1P.tele.length > 40) CB1P.tele = CB1P.tele.slice(-40);
    PERF3.deferSave('cb1', () => { try { localStorage.setItem(CB1.SAVE_KEY, JSON.stringify(CB1P)); } catch (e) {} }); // [PERF3]
  }''',
        'defer_cb1Save',
    )

    # 8. P3: 对象池接入 addFloatText & addParticles + TANum 位图字形条接入 drawFloatTextItem
    txt = replace_once(
        txt,
        '    game.floatTexts.push(FEEL1.initFloat({ x, y, text: clean, color, size, icon, life: 0.65, maxLife: 0.65, vy: -48 }));',
        '    game.floatTexts.push(FEEL1.initFloat(PERF3.allocFloat(x, y, clean, color, size, icon))); // [PERF3]',
        'pool_addFloatText',
    )
    txt = replace_once(
        txt,
        '''      pushFx('particles', {
        x, y,
        vx: Math.cos(a) * s,
        vy: Math.sin(a) * s,
        r: rand(2.5, 5.5),
        color,
        life: rand(0.22, 0.45),
        maxLife: 0.45
      });''',
        "      pushFx('particles', PERF3.allocParticle(x, y, Math.cos(a) * s, Math.sin(a) * s, rand(2.5, 5.5), color, rand(0.22, 0.45), 0.45)); // [PERF3]",
        'pool_addParticles',
    )
    txt = replace_once(
        txt,
        '    if (VFX2.drawText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [VFX2] 同样的字，预渲染位图 1 次 drawImage',
        '    if (PERF3.drawNumText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [PERF3] TANum 13字形位图条\n    if (VFX2.drawText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [VFX2] 同样的字，预渲染位图 1 次 drawImage',
        'tanum_glyph_strip',
    )

    # 9. P3: 替换主更新循环中的高频 splice(i, 1) 为 swapPop（视觉特效 + 弹幕 + 掉落，零 O(N) 搬移）
    txt = replace_once(
        txt,
        '''      if (b.life <= 0 || Math.abs(b.x) > HALF_ARENA || Math.abs(b.y) > HALF_ARENA) {
        game.bullets.splice(i, 1);
        continue;
      }''',
        '''      if (b.life <= 0 || Math.abs(b.x) > HALF_ARENA || Math.abs(b.y) > HALF_ARENA) {
        PERF3.swapPop(game.bullets, i); // [PERF3]
        continue;
      }''',
        'swappop_bullets_oob',
    )
    txt = replace_once(
        txt,
        '          else { game.bullets.splice(i, 1); hitTree = true; break; }',
        '          else { PERF3.swapPop(game.bullets, i); hitTree = true; break; } // [PERF3]',
        'swappop_bullets_tree',
    )
    txt = replace_once(
        txt,
        '''          } else {
            game.bullets.splice(i, 1);
            break;
          }''',
        '''          } else {
            PERF3.swapPop(game.bullets, i); // [PERF3]
            break;
          }''',
        'swappop_bullets_hit',
    )
    txt = replace_once(
        txt,
        '''    // Particles, slashes, floating texts
    for (let i = game.particles.length - 1; i >= 0; i--) {
      const pt = game.particles[i];
      pt.x += pt.vx * dt;
      pt.y += pt.vy * dt;
      pt.vx *= 0.92; pt.vy *= 0.92;
      pt.life -= dt;
      if (pt.life <= 0) game.particles.splice(i, 1);
    }
    for (let i = game.floatTexts.length - 1; i >= 0; i--) {
      const ft = game.floatTexts[i];
      ft.y += ft.vy * dt;
      ft.life -= dt;
      if (ft.life <= 0) game.floatTexts.splice(i, 1);
    }
    for (let i = game.slashEffects.length - 1; i >= 0; i--) {
      const sl = game.slashEffects[i];
      sl.life -= dt;
      if (sl.life <= 0) game.slashEffects.splice(i, 1);
    }
    for (let i = game.muzzleFlashes.length - 1; i >= 0; i--) {
      game.muzzleFlashes[i].life -= dt;
      if (game.muzzleFlashes[i].life <= 0) game.muzzleFlashes.splice(i, 1);
    }
    for (let i = game.splats.length - 1; i >= 0; i--) {
      game.splats[i].life -= dt;
      if (game.splats[i].life <= 0) game.splats.splice(i, 1);
    }
    for (let i = game.shells.length - 1; i >= 0; i--) {
      const sh = game.shells[i];
      sh.life -= dt;
      if (sh.life <= 0) { game.shells.splice(i, 1); continue; }''',
        '''    // Particles, slashes, floating texts [PERF3] swap-and-pop + 对象池回收
    for (let i = game.particles.length - 1; i >= 0; i--) {
      const pt = game.particles[i];
      pt.x += pt.vx * dt;
      pt.y += pt.vy * dt;
      pt.vx *= 0.92; pt.vy *= 0.92;
      pt.life -= dt;
      if (pt.life <= 0) PERF3.swapPop(game.particles, i, 'particles');
    }
    for (let i = game.floatTexts.length - 1; i >= 0; i--) {
      const ft = game.floatTexts[i];
      ft.y += ft.vy * dt;
      ft.life -= dt;
      if (ft.life <= 0) PERF3.swapPop(game.floatTexts, i, 'floatTexts');
    }
    for (let i = game.slashEffects.length - 1; i >= 0; i--) {
      const sl = game.slashEffects[i];
      sl.life -= dt;
      if (sl.life <= 0) PERF3.swapPop(game.slashEffects, i);
    }
    for (let i = game.muzzleFlashes.length - 1; i >= 0; i--) {
      game.muzzleFlashes[i].life -= dt;
      if (game.muzzleFlashes[i].life <= 0) PERF3.swapPop(game.muzzleFlashes, i);
    }
    for (let i = game.splats.length - 1; i >= 0; i--) {
      game.splats[i].life -= dt;
      if (game.splats[i].life <= 0) PERF3.swapPop(game.splats, i);
    }
    for (let i = game.shells.length - 1; i >= 0; i--) {
      const sh = game.shells[i];
      sh.life -= dt;
      if (sh.life <= 0) { PERF3.swapPop(game.shells, i); continue; }''',
        'swappop_fx_block1',
    )
    txt = replace_once(
        txt,
        '''    for (let i = game.rings.length - 1; i >= 0; i--) {
      const rg = game.rings[i];
      rg.life -= dt;
      if (rg.life <= 0) game.rings.splice(i, 1);
    }
    for (let i = game.popAnims.length - 1; i >= 0; i--) {
      game.popAnims[i].life -= dt;
      if (game.popAnims[i].life <= 0) game.popAnims.splice(i, 1);
    }
    for (let i = game.dashGhosts.length - 1; i >= 0; i--) {
      game.dashGhosts[i].life -= dt;
      if (game.dashGhosts[i].life <= 0) game.dashGhosts.splice(i, 1);
    }
    for (let i = game.explosions.length - 1; i >= 0; i--) {
      game.explosions[i].life -= dt;
      if (game.explosions[i].life <= 0) game.explosions.splice(i, 1);
    }''',
        '''    for (let i = game.rings.length - 1; i >= 0; i--) {
      const rg = game.rings[i];
      rg.life -= dt;
      if (rg.life <= 0) PERF3.swapPop(game.rings, i);
    }
    for (let i = game.popAnims.length - 1; i >= 0; i--) {
      game.popAnims[i].life -= dt;
      if (game.popAnims[i].life <= 0) PERF3.swapPop(game.popAnims, i);
    }
    for (let i = game.dashGhosts.length - 1; i >= 0; i--) {
      game.dashGhosts[i].life -= dt;
      if (game.dashGhosts[i].life <= 0) PERF3.swapPop(game.dashGhosts, i);
    }
    for (let i = game.explosions.length - 1; i >= 0; i--) {
      game.explosions[i].life -= dt;
      if (game.explosions[i].life <= 0) PERF3.swapPop(game.explosions, i);
    }''',
        'swappop_fx_block2',
    )
    txt = replace_once(
        txt,
        '''    for (let i = game.debris.length - 1; i >= 0; i--) {
      const db = game.debris[i];
      db.life -= dt;
      if (db.life <= 0) { game.debris.splice(i, 1); continue; }''',
        '''    for (let i = game.debris.length - 1; i >= 0; i--) {
      const db = game.debris[i];
      db.life -= dt;
      if (db.life <= 0) { PERF3.swapPop(game.debris, i); continue; } // [PERF3]''',
        'swappop_debris',
    )

    # 10. P3: 替换低血红晕每帧 createRadialGradient + localStorage.getItem 为离屏预烘焙缓存
    txt = replace_once(
        txt,
        '''      if (hpRatio < 0.32) {
        const _rmLow = (function(){ try { return localStorage.getItem('tudou_agent_reduce_motion') === '1'; } catch(e){ return false; } })(); // [GFXM4] A4
        const pulse = _rmLow ? 0.26 : (0.22 + Math.abs(Math.sin(t * 6.5)) * 0.22);
        const lv = ctx.createRadialGradient(viewW / 2, viewH / 2, Math.min(viewW, viewH) * 0.28, viewW / 2, viewH / 2, Math.max(viewW, viewH) * 0.72);
        lv.addColorStop(0, 'rgba(220, 38, 38, 0)');
        lv.addColorStop(1, `rgba(220, 38, 38, ${pulse})`);
        ctx.fillStyle = lv;
        ctx.fillRect(0, 0, viewW, viewH);
      }''',
        '''      if (hpRatio < 0.32) {
        if (PERF3.on) { PERF3.drawLowHpVignette(ctx, viewW, viewH, t); } else { // [PERF3]
          const _rmLow = (function(){ try { return localStorage.getItem('tudou_agent_reduce_motion') === '1'; } catch(e){ return false; } })();
          const pulse = _rmLow ? 0.26 : (0.22 + Math.abs(Math.sin(t * 6.5)) * 0.22);
          const lv = ctx.createRadialGradient(viewW / 2, viewH / 2, Math.min(viewW, viewH) * 0.28, viewW / 2, viewH / 2, Math.max(viewW, viewH) * 0.72);
          lv.addColorStop(0, 'rgba(220, 38, 38, 0)');
          lv.addColorStop(1, `rgba(220, 38, 38, ${pulse})`);
          ctx.fillStyle = lv;
          ctx.fillRect(0, 0, viewW, viewH);
        }
      }''',
        'cached_lowhp_vignette',
    )

    # 11. P2: 开战预解码 + 波次结束/暂停/退出时 flush 延迟存档
    txt = replace_once(
        txt,
        '    if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} } // [PERF1][GFXM4]',
        '    if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} try { PERF3.predecodeRun(game && game.char && game.char.id); } catch (e) {} } // [PERF1][GFXM4][PERF3]',
        'startwave_predecode',
    )
    txt = replace_once(
        txt,
        '  function finishWave() {\n    PERF1.onWaveEnd(game.wave); // [PERF1] B4',
        '  function finishWave() {\n    PERF3.flushSaves(); // [PERF3]\n    PERF1.onWaveEnd(game.wave); // [PERF1] B4',
        'finishwave_flush',
    )
    txt = replace_once(
        txt,
        '  function triggerGameOver(victory) {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4',
        '  function triggerGameOver(victory) {\n    PERF3.flushSaves(); // [PERF3]\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4',
        'gameover_flush',
    )
    txt = replace_once(
        txt,
        "    if (state === 'playing') {\n      state = 'paused';",
        "    if (state === 'playing') {\n      state = 'paused';\n      PERF3.flushSaves(); // [PERF3]",
        'pause_flush',
    )
    txt = replace_once(
        txt,
        "  document.getElementById('quitBtn').addEventListener('click', () => {\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4",
        "  document.getElementById('quitBtn').addEventListener('click', () => {\n    PERF3.flushSaves(); // [PERF3]\n    PERF1.onRunExit(game && game.wave); // [PERF1] B4",
        'quit_flush',
    )

    # 12. P2 + P4: 主 loop 合并 rAF + 高刷 60fps 稳锁节拍 + PERF3.onFrame
    txt = replace_once(
        txt,
        '''    function startHb() {                               // [animfw4e] 自己的 rAF 心跳：rAF 停了（切后台 / 主线程卡死）gc 不按墙钟释放；恢复时把所有到期时间顺延停摆的时长
      if (hbOn) return; hbOn = true; beat = nowS();
      const f = () => { const n = nowS(), gap = n - beat; if (gap > 1) { eachRec(R => { for (const k in R.units) R.units[k].keep += gap; }); stats.stallShift = (stats.stallShift || 0) + 1; } beat = n; requestAnimationFrame(f); };
      requestAnimationFrame(f);
    }''',
        '''    function startHb() {                               // [PERF3] 合并进主循环统一驱动，消除多余 rAF
      if (hbOn) return; hbOn = true; beat = nowS();
      const step = () => { const n = nowS(), gap = n - beat; if (gap > 1) { eachRec(R => { for (const k in R.units) R.units[k].keep += gap; }); stats.stallShift = (stats.stallShift || 0) + 1; } beat = n; };
      if (typeof PERF3 !== 'undefined' && PERF3.on) { PERF3.registerHb(step); }
      else { const f = () => { step(); requestAnimationFrame(f); }; requestAnimationFrame(f); }
    }''',
        'merge_animfw_hb',
    )
    txt = replace_once(
        txt,
        '    (function cb1Loop() { const n = performance.now(); try { cb1FrameAny(Math.min(0.1, (n - _cb1Last) / 1000)); } catch (e) {} _cb1Last = n; requestAnimationFrame(cb1Loop); })();',
        '    if (typeof PERF3 !== \'undefined\' && PERF3.on) { PERF3.registerCb1(cb1FrameAny); } else { (function cb1Loop() { const n = performance.now(); try { cb1FrameAny(Math.min(0.1, (n - _cb1Last) / 1000)); } catch (e) {} _cb1Last = n; requestAnimationFrame(cb1Loop); })(); } // [PERF3]',
        'merge_cb1_loop',
    )
    txt = replace_once(
        txt,
        '''  function loop(now) {
    const raw = (now - lastTime) / 1000; // [BUGFIX1] F1 帧间隔切片（≥20fps 与原版逐位一致）''',
        '''  function loop(now) {
    if (PERF3.shouldSkipFrame(now)) { rafId = requestAnimationFrame(loop); return; } // [PERF3] D39 高刷稳锁 60fps 节拍
    PERF3.tickUnified(now); // [PERF3] 统一 rAF 驱动
    const raw = (now - lastTime) / 1000; // [BUGFIX1] F1 帧间隔切片（≥20fps 与原版逐位一致）''',
        'loop_pace_and_unified',
    )
    txt = replace_once(
        txt,
        '    try { GFXM4.Q2.onFrameMs(raw * 1000, state); } catch (e) {} // [GFXM4] D17 自动画质',
        '    try { GFXM4.Q2.onFrameMs(raw * 1000, state); } catch (e) {} // [GFXM4] D17 自动画质\n    try { PERF3.onFrame(raw * 1000, now, state); } catch (e) {} // [PERF3] P4 高刷自适应与帧率胶囊',
        'loop_perf3_onframe',
    )

    out_idx.write_text(txt, encoding='utf-8')

    # 生成 version.json（含 v2.0.1 与 glRollout: 0.1）
    subprocess.run([
        sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'),
        '--out-version', str(out_dir / 'version.json'),
    ], check=True)

    # 语法校验
    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True)

    new_md5 = md5_of(out_idx)
    print(f'[apply_perf3] OK: {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5})')
    print(f'[apply_perf3] version.json: {(out_dir / "version.json").read_text(encoding="utf-8").strip()}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_v2_s3'))
    ap.add_argument('--out', default=str(ROOT / 'release_perf3'))
    a = ap.parse_args()
    build(pathlib.Path(a.src), pathlib.Path(a.out))


if __name__ == '__main__':
    main()
