#!/usr/bin/env python3
"""
[MOBPERF] 手机端流畅度深度优化可复现补丁生成器。
基线白名单：release_v202_hp (6a20702c8f9fec4d6669bbcd3668a7a7)。
产出新目录（如 release_v202_m），绝不原地修改已冻结目录；支持 ?mobperf=0 一键回退。
"""
import argparse
import gzip
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

BASELINE_MD5S = {
    '6a20702c8f9fec4d6669bbcd3668a7a7': 'v202',  # release_v202_hp
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(txt: str, old: str, new: str, tag: str) -> str:
    cnt = txt.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_mobperf] 锚点 {tag} 命中 {cnt} 次（要求恰好 1 次）')
    return txt.replace(old, new, 1)


def patch_index_html(txt: str, target: str, notes_data: dict) -> str:
    # 1. 加载外置 mobperf/mobperf-core.js（紧接 hitperf-core.js 之后）
    txt = replace_once(
        txt,
        '<script src="hitperf/hitperf-core.js?v=hp1"></script><!-- [HITPERF] -->',
        '<script src="hitperf/hitperf-core.js?v=hp1"></script><!-- [HITPERF] -->\n'
        '<script src="mobperf/mobperf-core.js?v=mb1"></script><!-- [MOBPERF] -->',
        'script_mobperf_core',
    )

    # 2. #gameCanvas 增加防误选 CSS，确保移动端触控零干扰
    txt = replace_once(
        txt,
        '  #gameCanvas {\n'
        '    display: block;\n'
        '    width: 100%;\n'
        '    height: 100%;\n'
        '    touch-action: none;\n'
        '    background: #171a24;\n'
        '  }',
        '  #gameCanvas {\n'
        '    display: block;\n'
        '    width: 100%;\n'
        '    height: 100%;\n'
        '    touch-action: none;\n'
        '    -webkit-user-select: none;\n'
        '    user-select: none;\n'
        '    background: #171a24;\n'
        '  }',
        'canvas_css_touch',
    )

    # 3. PotatoAudio 手机端全局 12 声道并发上限（高优音效照常放行，防止高射速齐射音频卡顿爆音）
    txt = replace_once(
        txt,
        '      var list = PA._voices[id] || (PA._voices[id] = []);\n'
        '      var ct = PA.ctx.currentTime;',
        '      var list = PA._voices[id] || (PA._voices[id] = []);\n'
        '      var ct = PA.ctx.currentTime;\n'
        '      if (typeof MOBPERF !== \'undefined\' && !MOBPERF.audioCanPlay(id, PA._voices, ct, o.force)) return false; // [MOBPERF]',
        'audio_mobile_voice_cap',
    )

    # 4. PERF2.budgetCap：手机端独立像素预算（2D 75万px ≈ DPR1.5/1.4，GL 100万px ≈ DPR1.75）
    txt = replace_once(
        txt,
        '        const capPx = _hp2d ? HITPERF.PC_2D_MAX_PX : MAX_PX;\n'
        '        const minD = _hp2d ? 0.8 : 1;\n'
        '        const b = Math.max(minD, Math.min(2, Math.sqrt(capPx / area)));\n'
        '        return Math.min(rawDpr, Math.round(b * 100) / 100);',
        '        if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) return MOBPERF.budgetCap(area, rawDpr, _glRun); // [MOBPERF]\n'
        '        const capPx = _hp2d ? HITPERF.PC_2D_MAX_PX : MAX_PX;\n'
        '        const minD = _hp2d ? 0.8 : 1;\n'
        '        const b = Math.max(minD, Math.min(2, Math.sqrt(capPx / area)));\n'
        '        return Math.min(rawDpr, Math.round(b * 100) / 100);',
        'perf2_mobile_budget_cap',
    )

    # 5. PERF3.probeGlDecision：解锁真硬件 GPU 手机默认 WebGL + 修复 iOS Safari 空 renderer 误判 soft_gpu
    txt = replace_once(
        txt,
        '      const _pcAuto = _hpOn && !_hasUrlRollout && (_glPref === \'on\' || HITPERF.isDesktopPc()); // [HITPERF] 真显卡 PC 默认开 WebGL\n'
        '      if (_pcAuto) HITPERF.st.pcGlForced = true;\n'
        '      if (!_pcAuto && bucket >= Math.round(rollout * 100)) { glProbeInfo.eligible = false; glProbeInfo.mode = \'bucket_out\'; glProbeInfo.reason = \'bucket_out\'; return glProbeInfo; }',
        '      const _mobAuto = (typeof MOBPERF !== \'undefined\' && MOBPERF.active() && !_hasUrlRollout); // [MOBPERF] 真显卡手机默认开 WebGL\n'
        '      const _pcAuto = _hpOn && !_hasUrlRollout && (_glPref === \'on\' || HITPERF.isDesktopPc()); // [HITPERF] 真显卡 PC 默认开 WebGL\n'
        '      if (_pcAuto) HITPERF.st.pcGlForced = true;\n'
        '      if (_mobAuto) MOBPERF.st.mobGlAuto = true;\n'
        '      if (!_pcAuto && !_mobAuto && bucket >= Math.round(rollout * 100)) { glProbeInfo.eligible = false; glProbeInfo.mode = \'bucket_out\'; glProbeInfo.reason = \'bucket_out\'; return glProbeInfo; }',
        'perf3_mobile_auto_gl',
    )
    txt = replace_once(
        txt,
        '        let ren = \'\';\n'
        '        try {\n'
        '          const dbg = ctx.getExtension(\'WEBGL_debug_renderer_info\');\n'
        '          if (dbg) ren = String(ctx.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || \'\');\n'
        '        } catch (e) {}\n'
        '        glProbeInfo.renderer = ren.slice(0, 64);\n'
        '        try { const lc = ctx.getExtension(\'WEBGL_lose_context\'); if (lc) lc.loseContext(); } catch (e) {}\n'
        '        if (!allowSoft && (!ren || SOFT_RE.test(ren))) {',
        '        let ren = \'\';\n'
        '        try {\n'
        '          const dbg = ctx.getExtension(\'WEBGL_debug_renderer_info\');\n'
        '          if (dbg) ren = String(ctx.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || \'\');\n'
        '          if (!ren) ren = String(ctx.getParameter(ctx.RENDERER) || \'\'); // [MOBPERF] 兼容 Safari/隐私内核\n'
        '        } catch (e) {}\n'
        '        glProbeInfo.renderer = ren.slice(0, 64);\n'
        '        try { const lc = ctx.getExtension(\'WEBGL_lose_context\'); if (lc) lc.loseContext(); } catch (e) {}\n'
        '        const _mbFix = (typeof MOBPERF !== \'undefined\' && MOBPERF.on);\n'
        '        if (!allowSoft && (_mbFix ? (ren && SOFT_RE.test(ren)) : (!ren || SOFT_RE.test(ren)))) { // [MOBPERF] 仅明确软渲染跳过，不误杀 Safari 真 GPU',
        'perf3_safari_empty_renderer_fix',
    )

    # 6. PERF3.predecodeRun：手机端分批限流异步预解码（每批 6 张 / 36ms，防开局爆内存掉帧）
    txt = replace_once(
        txt,
        '        if (typeof HAND_DRAWN_IMGS !== \'undefined\') {\n'
        '          const keys = Object.keys(HAND_DRAWN_IMGS);',
        '        if (typeof HAND_DRAWN_IMGS !== \'undefined\') {\n'
        '          if (typeof MOBPERF !== \'undefined\' && MOBPERF.predecodeBatched(HAND_DRAWN_IMGS, st)) return; // [MOBPERF]\n'
        '          const keys = Object.keys(HAND_DRAWN_IMGS);',
        'perf3_batched_predecode',
    )

    # 7. PERF1：手机端快速自动 DPR 降档（2s/3s冷却/22ms 触发 + 0.9 千元机兜底 + 防波间商店误回弹）
    txt = replace_once(
        txt,
        '    function availSteps() {\n'
        '      const cap = nativeCap();',
        '    function availSteps() {\n'
        '      const cap = nativeCap();\n'
        '      if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) return MOBPERF.dprSteps(cap); // [MOBPERF]',
        'perf1_mobile_dpr_steps',
    )
    txt = replace_once(
        txt,
        '            if (avg > P.cfg.downMs) { slowSec++; fastSec = 0; }\n'
        '            else if (avg <= P.cfg.upMs) { fastSec++; slowSec = 0; }\n'
        '            else { slowSec = 0; fastSec = 0; }\n'
        '            if (P.autodpr && !P.dprLocked && (now - lastSwitch) >= P.cfg.cooldownMs) {\n'
        '              const steps = availSteps();\n'
        '              let idx = steps.findIndex(s => Math.abs(s - curDpr) < 0.03);\n'
        '              if (idx < 0) idx = 0;\n'
        '              if (slowSec >= P.cfg.downSec && idx < steps.length - 1) {',
        '            const _mbAct = (typeof MOBPERF !== \'undefined\' && MOBPERF.active());\n'
        '            const _dnMs = _mbAct ? 22 : P.cfg.downMs, _dnSec = _mbAct ? 2 : P.cfg.downSec, _cdMs = _mbAct ? 3000 : P.cfg.cooldownMs;\n'
        '            if (avg > _dnMs) { slowSec++; fastSec = 0; }\n'
        '            else if (avg <= P.cfg.upMs) { if (!_mbAct || MOBPERF.allowDprUp(gObj)) fastSec++; slowSec = 0; } // [MOBPERF] 商店期绝不误回升\n'
        '            else { slowSec = 0; fastSec = 0; }\n'
        '            if (P.autodpr && !P.dprLocked && (now - lastSwitch) >= _cdMs) {\n'
        '              const steps = availSteps();\n'
        '              let idx = steps.findIndex(s => Math.abs(s - curDpr) < 0.03);\n'
        '              if (idx < 0) idx = 0;\n'
        '              if (slowSec >= _dnSec && idx < steps.length - 1) {',
        'perf1_mobile_fast_dpr_antipingpong',
    )

    # 8. GFXM4.ENEMYANIM：手机端优先 @1x 序列帧（显存降 75%）+ 错峰懒烘焙纯白剪影（零同帧尖刺）
    txt = replace_once(
        txt,
        '    function wantRes() {\n'
        '      return (Q2.tier === \'high\' && (window.devicePixelRatio || 1) >= 1.5) ? \'2x\' : \'1x\';\n'
        '    }',
        '    function wantRes() {\n'
        '      if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) return \'1x\'; // [MOBPERF] 手机小屏 1x 即达 1:1 清晰度，省 75% 显存\n'
        '      return (Q2.tier === \'high\' && (window.devicePixelRatio || 1) >= 1.5) ? \'2x\' : \'1x\';\n'
        '    }',
        'enemyanim_mobile_1x',
    )
    txt = replace_once(
        txt,
        '            rec.whiteImg = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? HITPERF.bakeWhiteSheet(im) : null; // [HITPERF]',
        '            if (typeof HITPERF !== \'undefined\' && HITPERF.on) { // [HITPERF][MOBPERF] 手机错峰懒烘焙防尖刺\n'
        '              if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) MOBPERF.enqueueWhiteBake(rec, HITPERF.bakeWhiteSheet);\n'
        '              else rec.whiteImg = HITPERF.bakeWhiteSheet(im);\n'
        '            } else rec.whiteImg = null;',
        'enemyanim_mobile_lazy_white_bake',
    )
    txt = replace_once(
        txt,
        '          if (_isW && typeof HITPERF !== \'undefined\' && HITPERF.on && rec.whiteImg) {\n'
        '            c.drawImage(rec.whiteImg, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);\n'
        '            HITPERF.st.white2dDraws++;',
        '          if (_isW && typeof HITPERF !== \'undefined\' && HITPERF.on) {\n'
        '            const _wImg = rec.whiteImg || (typeof MOBPERF !== \'undefined\' && MOBPERF.active() ? MOBPERF.ensureWhiteNow(rec, HITPERF.bakeWhiteSheet) : null); // [MOBPERF]\n'
        '            if (_wImg) {\n'
        '              c.drawImage(_wImg, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);\n'
        '              HITPERF.st.white2dDraws++;\n'
        '            } else {\n'
        '              HITPERF.st.tintedFallbacks++;\n'
        '              drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '            }',
        'enemyanim_draw_ensure_white',
    )
    # 配合上一段保持 else 结构闭合
    txt = replace_once(
        txt,
        '              HITPERF.st.tintedFallbacks++;\n'
        '              drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '            }\n'
        '          } else {\n'
        '            if (typeof HITPERF !== \'undefined\') HITPERF.st.tintedFallbacks++;\n'
        '            drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '          }',
        '              HITPERF.st.tintedFallbacks++;\n'
        '              drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '            }\n'
        '          } else {\n'
        '            if (typeof HITPERF !== \'undefined\') HITPERF.st.tintedFallbacks++;\n'
        '            drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '          }',
        'enemyanim_draw_else_verify',
    )

    # 9. GFXM4.drawLighting：手机 2D 团战或非高档跳过全屏 source-over + 软件 lighter；低压力期最多 2 颗子弹灯
    txt = replace_once(
        txt,
        '      if (typeof HITPERF !== \'undefined\' && HITPERF.on && vw * vh > 1.2e6) return; // [HITPERF] PC 2D 大屏跳过全屏半透明覆盖与软件 lighter 混合',
        '      if (typeof HITPERF !== \'undefined\' && HITPERF.on && vw * vh > 1.2e6) return; // [HITPERF] PC 2D 大屏跳过全屏半透明覆盖与软件 lighter 混合\n'
        '      if (typeof MOBPERF !== \'undefined\' && MOBPERF.skip2dLighting(gObj, Q2.tier)) return; // [MOBPERF] 手机 2D 团战/中档跳过软件 lighter 混合',
        'gfxm4_lighting_mobile_skip',
    )
    txt = replace_once(
        txt,
        '      const bCap = isHigh ? 14 : 6;',
        '      const bCap = (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) ? 2 : (isHigh ? 14 : 6); // [MOBPERF]',
        'gfxm4_lighting_mobile_bcap',
    )

    # 10. GFXM4.FEEL2.vibrate：手机端 120ms 震动节流防安卓马达 IPC 卡主线程
    txt = replace_once(
        txt,
        '      fSt.vibs++;\n'
        '      try { if (navigator && typeof navigator.vibrate === \'function\') navigator.vibrate(ms); } catch (e) {}',
        '      fSt.vibs++;\n'
        '      if (typeof MOBPERF !== \'undefined\' && !MOBPERF.canVibrate()) return; // [MOBPERF] 120ms 震动节流\n'
        '      try { if (navigator && typeof navigator.vibrate === \'function\') navigator.vibrate(ms); } catch (e) {}',
        'feel2_mobile_vibrate_throttle',
    )

    # 11. THEME1：进战时释放 #theme1Snow 透明画布显存，回大厅自动恢复
    txt = replace_once(
        txt,
        '    function stopSnow() {\n'
        '      if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }\n'
        '      if (canvas) canvas.classList.remove(\'active\');\n'
        '    }',
        '    function stopSnow() {\n'
        '      if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }\n'
        '      if (canvas) {\n'
        '        canvas.classList.remove(\'active\');\n'
        '        if (typeof MOBPERF !== \'undefined\') MOBPERF.freeSnowCanvas(canvas); // [MOBPERF] 进战释放雪花画布显存\n'
        '      }\n'
        '    }',
        'theme1_free_snow_mem',
    )
    txt = replace_once(
        txt,
        '      if (shouldAnimate()) {\n'
        '        if (!flakes.length) seedFlakes();\n'
        '        if (canvas) canvas.classList.add(\'active\');',
        '      if (shouldAnimate()) {\n'
        '        if (!flakes.length || (canvas && canvas.width === 0)) seedFlakes(); // [MOBPERF] 回大厅恢复雪花画布\n'
        '        if (canvas) canvas.classList.add(\'active\');',
        'theme1_restore_snow_mem',
    )

    # 12. 触控摇杆 pointerdown 复用缓存 rect + pointermove passive 监听
    txt = replace_once(
        txt,
        '    const _rect = canvas.getBoundingClientRect();',
        '    const _rect = (typeof MOBPERF !== \'undefined\' && MOBPERF.on) ? MOBPERF.getCanvasRect(canvas) : canvas.getBoundingClientRect(); // [MOBPERF] 零同步重排',
        'pointerdown_cached_rect',
    )
    txt = replace_once(
        txt,
        '      joy.dy = 0;\n'
        '    }\n'
        '  });\n'
        '\n'
        '  function endJoystick(e) {',
        '      joy.dy = 0;\n'
        '    }\n'
        '  }, { passive: true }); // [MOBPERF] 消除安卓触控滚动阻塞\n'
        '\n'
        '  function endJoystick(e) {',
        'pointermove_passive',
    )

    # 13. VFX2：手机端精简高档粒子/掉落网格与非暴击飘字合并窗
    txt = replace_once(
        txt,
        '      high: { spark: 24, elite: 6, eliteLite: false, fuse: 16, fusePer: 4, drops: 150, dropCell: 8, mergeWin: 0.10, floatVis: 999,\n'
        '              fx: { particles: 64, debris: 18, rings: 18, splats: 18, floatTexts: 40, explosions: 8 } },',
        '      high: (typeof MOBPERF !== \'undefined\' && MOBPERF.active())\n'
        '        ? { spark: 18, elite: 5, eliteLite: false, fuse: 12, fusePer: 3, drops: 110, dropCell: 12, mergeWin: 0.15, floatVis: 32,\n'
        '            fx: { particles: 36, debris: 14, rings: 14, splats: 14, floatTexts: 28, explosions: 6 } } // [MOBPERF]\n'
        '        : { spark: 24, elite: 6, eliteLite: false, fuse: 16, fusePer: 4, drops: 150, dropCell: 8, mergeWin: 0.10, floatVis: 999,\n'
        '            fx: { particles: 64, debris: 18, rings: 18, splats: 18, floatTexts: 40, explosions: 8 } },',
        'vfx2_mobile_caps',
    )

    # 14. HITFX：手机端 @1x 资源 + 快触发 trimTick(30f) + 手机 2D 跳过二层视差/cliffShade/云影光柱烟雾 + 0.4s 快淡入 + prebakeNext()
    txt = replace_once(
        txt,
        '    function resNow() { return (!low() && (window.devicePixelRatio || 1) >= 1.5) ? 2 : 1; }',
        '    function resNow() { if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) return 1; return (!low() && (window.devicePixelRatio || 1) >= 1.5) ? 2 : 1; } // [MOBPERF]',
        'hitfx_mobile_1x',
    )
    txt = replace_once(
        txt,
        '      const _p2Big = PERF2.allowLowStep(), _hpFast = (typeof HITPERF !== \'undefined\' && HITPERF.on && _p2Big);\n'
        '      const _tMs = _hpFast ? 17.5 : (_p2Big ? Math.min(P.trimMs, 19) : P.trimMs), _uMs = _p2Big ? Math.min(P.untrimMs, 16.2) : P.untrimMs, _tN = _hpFast ? 45 : (_p2Big ? 60 : 120); // [PERF2][HITPERF]',
        '      const _p2Big = PERF2.allowLowStep(), _mbAct = (typeof MOBPERF !== \'undefined\' && MOBPERF.active()), _hpFast = (typeof HITPERF !== \'undefined\' && HITPERF.on && (_p2Big || _mbAct));\n'
        '      const _tMs = _hpFast ? 17.5 : (_p2Big ? Math.min(P.trimMs, 19) : P.trimMs), _uMs = (_p2Big || _mbAct) ? Math.min(P.untrimMs, 16.2) : P.untrimMs, _tN = _mbAct ? 30 : (_hpFast ? 45 : (_p2Big ? 60 : 120)); // [PERF2][HITPERF][MOBPERF]',
        'hitfx_mobile_fast_trim',
    )
    txt = replace_once(
        txt,
        '          if (mid && mid.ok && !trim && !low() && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep())) { // [HITPERF]',
        '          if (mid && mid.ok && !trim && !low() && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep()) && !(typeof MOBPERF !== \'undefined\' && MOBPERF.active())) { // [HITPERF][MOBPERF]',
        'hitfx_backdrop_skip_mid_mobile',
    )
    txt = replace_once(
        txt,
        '        const k = Math.min(1, (now - sceneT0) / P.sceneFade);\n'
        '        if (k < 1 && scenePrev >= 0) { // [PERF1] B3 贴花烘焙进地表 + 视口子矩形',
        '        const _sfDur = (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) ? 0.40 : P.sceneFade; // [MOBPERF] 缩短手机双绘交叉淡入\n'
        '        const k = Math.min(1, (now - sceneT0) / _sfDur);\n'
        '        if (k < 1 && scenePrev >= 0) { // [PERF1] B3 贴花烘焙进地表 + 视口子矩形',
        'hitfx_mobile_short_scene_fade',
    )
    txt = replace_once(
        txt,
        '        const _cz = PIXI1.CAM1.zoom(); if (S.far && !SKIP.cliff && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep()) && (Math.abs(cmC.x) + (viewW / _cz) / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + (viewH / _cz) / 2 > HALF_ARENA - 10)) { // [PIXI1][HITPERF] PC 2D 跳过 84 万像素每帧渐变填充',
        '        const _cz = PIXI1.CAM1.zoom(); if (S.far && !SKIP.cliff && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep()) && !(typeof MOBPERF !== \'undefined\' && MOBPERF.active()) && (Math.abs(cmC.x) + (viewW / _cz) / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + (viewH / _cz) / 2 > HALF_ARENA - 10)) { // [PIXI1][HITPERF][MOBPERF] PC与手机2D跳过84万像素渐变填充',
        'hitfx_arena_skip_cliff_mobile',
    )
    txt = replace_once(
        txt,
        '        const _hpSkipAtmo = (typeof HITPERF !== \'undefined\' && HITPERF.on && (_glNow || PERF2.allowLowStep())); // [HITPERF] GL 顶层与 PC 2D 大屏跳过云影/光柱/烟/摇草/飘尘过绘\n'
        '        if (_hpSkipAtmo) return;',
        '        const _hpSkipAtmo = (typeof HITPERF !== \'undefined\' && HITPERF.on && (_glNow || PERF2.allowLowStep())); // [HITPERF] GL 顶层与 PC 2D 大屏跳过云影/光柱/烟/摇草/飘尘过绘\n'
        '        if (_hpSkipAtmo || (typeof MOBPERF !== \'undefined\' && MOBPERF.skip2dAtmo())) return; // [MOBPERF] 手机 2D 跳过高开销半透明氛围过绘（静态草已烘入地表）',
        'hitfx_ground_skip_atmo_mobile',
    )
    txt = replace_once(
        txt,
        '      reset() { poolN = 0; OPEN.length = 0; crates.clear(); flashT = 0; lastWave = 0; scenePrev = -1; sceneT0 = -9; }',
        '      prebakeNext(base) { // [MOBPERF] 波间空闲预烘焙下一场景地表，根除换波 200ms 尖刺\n'
        '        if (OFF || !base || SKIP.arena) return false;\n'
        '        const nextW = (waveNow() || 1) + 1;\n'
        '        const ni = sceneOf(nextW);\n'
        '        if (ni !== sceneIdx && (!graded[ni] || graded[ni].base !== base)) { gradeTex(base, ni); return true; }\n'
        '        return false;\n'
        '      },\n'
        '      reset() { poolN = 0; OPEN.length = 0; crates.clear(); flashT = 0; lastWave = 0; scenePrev = -1; sceneT0 = -9; }',
        'hitfx_prebake_next',
    )

    # 15. 波间商人进场空闲时预烘焙下一场景地表
    txt = replace_once(
        txt,
        'if (ShopNPC.enabled && ShopNPC.begin()) return;',
        'if (typeof MOBPERF !== \'undefined\' && MOBPERF.on) MOBPERF.scheduleIdle(() => { try { HITFX.prebakeNext(arenaTex); } catch (e) {} }, 260); // [MOBPERF]\n'
        '    if (ShopNPC.enabled && ShopNPC.begin()) return;',
        'shopnpc_idle_prebake',
    )

    # 16. 敌群软分离升级为 O(N) 零分配空间哈希网格（enemies >= 24 启用）
    txt = replace_once(
        txt,
        '      // Soft separation\n'
        '      for (let j = i - 1; j >= 0; j--) {\n'
        '        const o = game.enemies[j];\n'
        '        const sx = en.x - o.x, sy = en.y - o.y;\n'
        '        const minD = en.radius + o.radius;\n'
        '        const d2 = sx * sx + sy * sy;\n'
        '        if (d2 > 0.01 && d2 < minD * minD) {\n'
        '          const d = Math.sqrt(d2);\n'
        '          const push = (minD - d) * (S2.on ? 0.58 : 0.35); // [S2] P2 软分离加强\n'
        '          const nx = sx / d, ny = sy / d;\n'
        '          en.x += nx * push; en.y += ny * push;\n'
        '          o.x -= nx * push; o.y -= ny * push;\n'
        '        }\n'
        '      }\n'
        '\n'
        '      // Player contact damage\n'
        '      if (Math.hypot(p.x - en.x, p.y - en.y) < p.radius + en.radius - 4) {\n'
        '        hurtPlayer(en.dmg);\n'
        '      }\n'
        '    }',
        '      // Soft separation（>=24 怪由循环后 MOBPERF O(N) 空间哈希网格接管）\n'
        '      if (!(typeof MOBPERF !== \'undefined\' && MOBPERF.on && game.enemies.length >= 24)) { // [MOBPERF]\n'
        '        for (let j = i - 1; j >= 0; j--) {\n'
        '          const o = game.enemies[j];\n'
        '          const sx = en.x - o.x, sy = en.y - o.y;\n'
        '          const minD = en.radius + o.radius;\n'
        '          const d2 = sx * sx + sy * sy;\n'
        '          if (d2 > 0.01 && d2 < minD * minD) {\n'
        '            const d = Math.sqrt(d2);\n'
        '            const push = (minD - d) * (S2.on ? 0.58 : 0.35); // [S2] P2 软分离加强\n'
        '            const nx = sx / d, ny = sy / d;\n'
        '            en.x += nx * push; en.y += ny * push;\n'
        '            o.x -= nx * push; o.y -= ny * push;\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '\n'
        '      // Player contact damage\n'
        '      if (Math.hypot(p.x - en.x, p.y - en.y) < p.radius + en.radius - 4) {\n'
        '        hurtPlayer(en.dmg);\n'
        '      }\n'
        '    }\n'
        '    if (typeof MOBPERF !== \'undefined\' && MOBPERF.on && game.enemies.length >= 24) MOBPERF.separateEnemies(game.enemies, S2.on ? 0.58 : 0.35); // [MOBPERF] O(N) 空间哈希软分离',
        'enemy_spatial_hash_separation',
    )

    # 17. 手机 2D 粒子免冗余 ctx.stroke()
    txt = replace_once(
        txt,
        '      } else {\n'
        '        ctx.beginPath(); ctx.arc(pt.x, pt.y, pt.r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();\n'
        '      }',
        '      } else {\n'
        '        ctx.beginPath(); ctx.arc(pt.x, pt.y, pt.r, 0, Math.PI * 2); ctx.fill();\n'
        '        if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) { MOBPERF.st.particleStrokeSkipped++; } else { ctx.stroke(); } // [MOBPERF]\n'
        '      }',
        'particles_mobile_skip_stroke',
    )

    # 18. BOSSANIM 手机端优先 1x 图集（减显存与首帧解码卡顿）
    txt = replace_once(
        txt,
        '      const dpr = window.devicePixelRatio || 1;\n'
        '      return (q === \'low\' || dpr < 1.5) ? \'1x\' : \'2x\';',
        '      if (typeof MOBPERF !== \'undefined\' && MOBPERF.active()) return \'1x\'; // [MOBPERF]\n'
        '      const dpr = window.devicePixelRatio || 1;\n'
        '      return (q === \'low\' || dpr < 1.5) ? \'1x\' : \'2x\';',
        'bossanim_mobile_1x',
    )

    # 19. 更新 PN1 内置公告 DATA
    pn_marker = '    const DATA = {"theme": '
    idx_s = txt.find(pn_marker)
    if idx_s < 0:
        raise RuntimeError('[apply_mobperf] 未找到 PN1 DATA 起点')
    idx_e = txt.find(';\n', idx_s)
    if idx_e < 0:
        raise RuntimeError('[apply_mobperf] 未找到 PN1 DATA 终点')
    old_pn_line = txt[idx_s:idx_e + 1]
    if target == 'v202':
        hotfix_notes = {
            'theme': 'winter',
            'glRollout': notes_data.get('glRollout', 0.1),
            'versions': [v for v in notes_data['versions'] if v.get('ver') != '2.1.0'],
        }
        new_pn_line = '    const DATA = ' + json.dumps(hotfix_notes, ensure_ascii=False) + ';'
    else:
        new_pn_line = '    const DATA = ' + json.dumps(notes_data, ensure_ascii=False) + ';'
    txt = replace_once(txt, old_pn_line, new_pn_line, 'pn1_update_data')
    return txt


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_mobperf] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_mobperf] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_mobperf] 基线 md5 不在白名单：{h}')
    target = BASELINE_MD5S[h]

    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))

    shutil.copytree(src_dir, out_dir)

    mb_dir = out_dir / 'mobperf'
    mb_dir.mkdir(parents=True, exist_ok=True)
    mb_src = ROOT / 'tools' / 'mobperf_src' / 'mobperf-core.js'
    mb_dst = mb_dir / 'mobperf-core.js'
    shutil.copy2(mb_src, mb_dst)

    out_idx = out_dir / 'index.html'
    out_idx.write_text(patch_index_html(out_idx.read_text(encoding='utf-8'), target, notes_data), encoding='utf-8')

    # 更新 version.json 与玩家更新日志
    if target == 'v202':
        v202 = next(v for v in notes_data['versions'] if v['ver'] == '2.0.2')
        vj = {
            'ver': v202['ver'],
            'date': v202['date'],
            'minVer': v202.get('minVer'),
            'theme': 'winter',
            'headline': v202['headline'],
            'glRollout': notes_data.get('glRollout', 0.1),
        }
        (out_dir / 'version.json').write_text(json.dumps(vj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        subprocess.run(
            [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', '/tmp/_mb_chk_vj.json'],
            check=True, cwd=str(ROOT),
        )
        pathlib.Path('/tmp/_mb_chk_vj.json').unlink(missing_ok=True)
    else:
        subprocess.run(
            [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', str(out_dir / 'version.json')],
            check=True, cwd=str(ROOT),
        )

    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True, cwd=str(ROOT))
    subprocess.run(['node', '--check', str(mb_dst)], check=True, cwd=str(ROOT))

    gz_kb = len(gzip.compress(out_idx.read_bytes(), compresslevel=6)) / 1024
    new_md5 = md5_of(out_idx)
    print(f'[apply_mobperf] OK ({target}): {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5}) | gzip={gz_kb:.1f} KB')
    if gz_kb > 600:
        raise RuntimeError(f'[apply_mobperf] index.html gzip 超出 600 KB 红线：{gz_kb:.1f} KB')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    src = pathlib.Path(a.src) if pathlib.Path(a.src).is_absolute() else ROOT / a.src
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    build(src, out)


if __name__ == '__main__':
    main()
