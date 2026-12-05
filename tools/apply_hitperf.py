#!/usr/bin/env python3
"""[HITPERF] PC 网页版地图中央 60+ FPS 专项优化 + 怪物命中动画重塑补丁生成器。

严格遵循 AGENTS.md §3 补丁规范（?hitperf=0 一键回退对比，绝不原地修改已冻结目录）：
  1. 顿帧收敛：取消普通暴击 50ms 与普通暴击击杀 22ms 全屏硬冻结；仅精英/Boss 击杀保留极短 24ms 轻顿帧（冷却 >= 0.8s）；
     精英慢动作收敛至轻快 45ms×0.72（Boss 80ms×0.60），消除 23.5% 交火冻结帧；
  2. PC 真显卡默认 WebGL + 设置开关：桌面非软渲染设备默认自动启用 WebGL（保留 3 秒自检回退与远程 glRollout=0 熔断），
     修复自动 GL 时 #gameCanvas 缺失 alpha 通道的隐藏黑屏风险，并在大厅设置与暂停菜单新增「高速渲染：自动 / 开启 / 关闭」；
  3. 怪物受击闪白预烘焙（2D & WebGL 双赢）：ENEMYANIM 加载图集时一次性预烘焙纯白剪影图，0 运行时离屏 source-atop 重绘；
     WebGL 同步使用纯白序列帧纹理，彻底告别受击闪回旧静态单图；
  4. 统一 2D/WebGL 怪物受击弹性动画：时间无关 56–72ms 纯白/金白轮廓闪光 + 沿子弹入射方向弹性挤压/弹退/歪头阻尼回正 +
     接触点 3 尖刺火花 / 暴击 4 角金白锐利星芒（取消重复叠画糊怪）；
  5. 地图中央双路减负：WebGL 顶层 2D 跳过大面积云影/光柱/烟与无叠加怪外壳；PC 2D 像素预算 1.55e6、跳过全屏 2D 光照
     fillRect 与云影/光柱、局部光源封顶 8 个、祭坛视口裁剪、碎片取消冗余描边。

用法：
  python3 tools/apply_hitperf.py --src release_v202 --out release_v202_hp
"""
import argparse, gzip, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    'f3034b27aa759b59a38ec1a01b972446': 'v202',  # release_v202 -> release_v202_hp (v2.0.2 热修完整版)
    '854af5111e66b64fd448b39d6af0fb54': 'v210',  # release_v210 -> 未来合入 v2.1.0
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_hitperf] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


def patch_index_html(txt: str, target: str, notes_data: dict) -> str:
    # 1. 同步加载外置 hitperf/hitperf-core.js（位于主 <script> 之前）
    txt = replace_once(
        txt,
        '<script src="rig/revive.js"></script>',
        '<script src="rig/revive.js"></script>\n<script src="hitperf/hitperf-core.js?v=hp1"></script><!-- [HITPERF] -->',
        'inject_hitperf_script',
    )

    # 2. 暂停菜单与大厅设置新增「高速渲染：自动 / 开启 / 关闭」按钮（无 emoji）
    txt = replace_once(
        txt,
        '        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [PERF3] -->\n'
        '          <button id="pauseFpsBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">显示帧率：已关闭</button>\n'
        '          <button id="pauseFpsCapBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">帧率：跟随屏幕</button>\n'
        '        </div>',
        '        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [PERF3] -->\n'
        '          <button id="pauseFpsBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">显示帧率：已关闭</button>\n'
        '          <button id="pauseFpsCapBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">帧率：跟随屏幕</button>\n'
        '        </div>\n'
        '        <button id="pauseGlBtn" class="btn-secondary" type="button">高速渲染：自动</button><!-- [HITPERF] -->',
        'pause_gl_btn',
    )
    txt = replace_once(
        txt,
        '      <button id="paTFpsBtn" class="btn-secondary" type="button">显示帧率：已关闭</button><!-- [PERF3] -->\n'
        '      <button id="paTFpsCapBtn" class="btn-secondary" type="button">帧率：跟随屏幕</button><!-- [PERF3] -->',
        '      <button id="paTFpsBtn" class="btn-secondary" type="button">显示帧率：已关闭</button><!-- [PERF3] -->\n'
        '      <button id="paTFpsCapBtn" class="btn-secondary" type="button">帧率：跟随屏幕</button><!-- [PERF3] -->\n'
        '      <button id="paTGlBtn" class="btn-secondary" type="button">高速渲染：自动</button><!-- [HITPERF] -->',
        'title_gl_btn',
    )

    # 3. PERF2.budgetCap：2D PC 大屏采用 1.55e6 像素预算（降 26-30% 填充量）；WebGL 与手机保持原 2.2e6 高清
    txt = replace_once(
        txt,
        '      budgetCap(rawDpr) {\n'
        '        if (!P2.on) return rawDpr;\n'
        '        const area = Math.max(1, (window.innerWidth || 800) * (window.innerHeight || 600));\n'
        '        const b = Math.max(1, Math.min(2, Math.sqrt(MAX_PX / area)));\n'
        '        return Math.min(rawDpr, Math.round(b * 100) / 100);\n'
        '      },',
        '      budgetCap(rawDpr) {\n'
        '        if (!P2.on) return rawDpr;\n'
        '        const area = Math.max(1, (window.innerWidth || 800) * (window.innerHeight || 600));\n'
        '        const _glRun = !!(window.__pixi1 && window.__pixi1.glActive && window.__pixi1.glActive());\n'
        '        const _hp2d = (typeof HITPERF !== \'undefined\' && HITPERF.on && !_glRun && area > 1.2e6 && HITPERF.isDesktopPc()); // [HITPERF]\n'
        '        const capPx = _hp2d ? HITPERF.PC_2D_MAX_PX : MAX_PX;\n'
        '        const minD = _hp2d ? 0.8 : 1;\n'
        '        const b = Math.max(minD, Math.min(2, Math.sqrt(capPx / area)));\n'
        '        return Math.min(rawDpr, Math.round(b * 100) / 100);\n'
        '      },',
        'perf2_budget_cap',
    )

    # 4. PERF3.probeGlDecision：真硬件显卡 PC 默认自动开 WebGL + 用户设置偏好（auto/on/off）+ 保留远程熔断与桶测试兼容
    txt = replace_once(
        txt,
        '      const rollout = getRollout();\n'
        '      const bucket = getBucket();\n'
        '      glProbeInfo.rollout = rollout;\n'
        '      glProbeInfo.bucket = bucket;\n'
        '      if (rollout <= 0) { glProbeInfo.eligible = false; glProbeInfo.mode = \'rollout0\'; glProbeInfo.reason = \'rollout_0\'; return glProbeInfo; }\n'
        '      if (bucket >= Math.round(rollout * 100)) { glProbeInfo.eligible = false; glProbeInfo.mode = \'bucket_out\'; glProbeInfo.reason = \'bucket_out\'; return glProbeInfo; }',
        '      const rollout = getRollout();\n'
        '      const bucket = getBucket();\n'
        '      glProbeInfo.rollout = rollout;\n'
        '      glProbeInfo.bucket = bucket;\n'
        '      const _hpOn = (typeof HITPERF !== \'undefined\' && HITPERF.on);\n'
        '      const _glPref = _hpOn ? HITPERF.glPref() : \'auto\';\n'
        '      if (_glPref === \'off\') { glProbeInfo.eligible = false; glProbeInfo.mode = \'user_off\'; glProbeInfo.reason = \'user_off\'; return glProbeInfo; } // [HITPERF]\n'
        '      if (rollout <= 0) { glProbeInfo.eligible = false; glProbeInfo.mode = \'rollout0\'; glProbeInfo.reason = \'rollout_0\'; return glProbeInfo; }\n'
        '      const _hasUrlRollout = (g(\'glrollout\') != null && g(\'glrollout\') !== \'\');\n'
        '      const _pcAuto = _hpOn && !_hasUrlRollout && (_glPref === \'on\' || HITPERF.isDesktopPc()); // [HITPERF] 真显卡 PC 默认开 WebGL\n'
        '      if (_pcAuto) HITPERF.st.pcGlForced = true;\n'
        '      if (!_pcAuto && bucket >= Math.round(rollout * 100)) { glProbeInfo.eligible = false; glProbeInfo.mode = \'bucket_out\'; glProbeInfo.reason = \'bucket_out\'; return glProbeInfo; }',
        'perf3_pc_gl_decision',
    )

    # 5. PERF3 UI 同步与绑定：挂载 #paTGlBtn / #pauseGlBtn
    txt = replace_once(
        txt,
        '      for (const id of [\'pauseFpsCapBtn\', \'paTFpsCapBtn\']) {\n'
        '        const b = document.getElementById(id); if (b) b.textContent = capTxt;\n'
        '      }\n'
        '    }',
        '      for (const id of [\'pauseFpsCapBtn\', \'paTFpsCapBtn\']) {\n'
        '        const b = document.getElementById(id); if (b) b.textContent = capTxt;\n'
        '      }\n'
        '      try { if (typeof HITPERF !== \'undefined\') HITPERF.syncGlBtn(); } catch (e) {} // [HITPERF]\n'
        '    }',
        'perf3_sync_gl_btn',
    )
    txt = replace_once(
        txt,
        '      for (const id of [\'pauseFpsCapBtn\', \'paTFpsCapBtn\']) {\n'
        '        const b = document.getElementById(id);\n'
        '        if (b && !b._p3Bound) { b._p3Bound = 1; b.addEventListener(\'click\', toggleFpsCap); }\n'
        '      }',
        '      for (const id of [\'pauseFpsCapBtn\', \'paTFpsCapBtn\']) {\n'
        '        const b = document.getElementById(id);\n'
        '        if (b && !b._p3Bound) { b._p3Bound = 1; b.addEventListener(\'click\', toggleFpsCap); }\n'
        '      }\n'
        '      for (const id of [\'pauseGlBtn\', \'paTGlBtn\']) { // [HITPERF]\n'
        '        const b = document.getElementById(id);\n'
        '        if (b && !b._hpBound) { b._hpBound = 1; b.addEventListener(\'click\', () => { if (typeof HITPERF !== \'undefined\') HITPERF.cycleGlPref(window.__pixi1 || null); }); }\n'
        '      }',
        'perf3_bind_gl_btn',
    )

    # 6. 修复自动启用 WebGL（无 ?gl=1）时 #gameCanvas 缺失 alpha 导致黑屏的隐藏 Bug
    txt = replace_once(
        txt,
        '  const ctx = canvas.getContext(\'2d\', { alpha: PERF2.wantAlpha }) || canvas.getContext(\'2d\'); // [PERF2]',
        '  const _hpNeedAlpha = PERF2.wantAlpha || (typeof PIXI1 !== \'undefined\' && PIXI1.st && PIXI1.st.wantGl); // [HITPERF] 自动 GL 必开透明通道\n'
        '  const ctx = canvas.getContext(\'2d\', { alpha: _hpNeedAlpha }) || canvas.getContext(\'2d\'); // [PERF2][HITPERF]',
        'canvas_alpha_auto_gl',
    )

    # 7. PIXI1 敌人渲染接入 HITPERF.enemyHitPose（2D 与 WebGL 统一弹性挤压、方向击退、歪头与时间无关纯白/金白闪）
    old_pixi_en = (
        '            const hitSq = (en.hitFlash > 0 ? 0.14 : 0);\n'
        '            let sqX = 1 + Math.cos(phase * 2) * 0.08 + hitSq;\n'
        '            let sqY = 1 - Math.cos(phase * 2) * 0.08 - hitSq * 0.7;\n'
        '            let spY = 0;\n'
        '            if (en.spawnAnim > 0) {\n'
        '              const p = 1 - en.spawnAnim / 0.26;\n'
        '              if (p < 0.55) { const k = p / 0.55; sqX *= 0.32 + k * 0.86; sqY *= 1.55 - k * 0.7; spY = -Math.sin(k * Math.PI) * 14; }\n'
        '              else { const k = (p - 0.55) / 0.45; sqX *= 1.18 - k * 0.18; sqY *= 0.85 + k * 0.15; }\n'
        '            }\n'
        '            const sz = HAND_SIZE_MAP[en.kind] || 54;\n'
        '            const faceLeft = px < en.x;\n'
        '            const flashWhite = (en._wf > 0) || (en.hitFlash > 0 && !(typeof FEEL1 !== \'undefined\' && FEEL1.on));\n'
        '            if (en._wf > 0) en._wf--;\n'
        '            const fuseFlash = en.kind === \'bomber\' && en.aiState === \'fuse\' && Math.floor(t * 20) % 2 === 0;\n'
        '            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);\n'
        '            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;\n'
        '            if (!tx) tx = getTex(flashWhite ? (\'en_\' + en.kind + \'__w\') : (\'en_\' + en.kind), imgs) || getTex(\'en_\' + en.kind, imgs);\n'
        '            const tint = fuseFlash ? 0xffe678 : 0xffffff;\n'
        '            putSprite(tx, en.x, en.y - hop + spY, sz * sqX, sz * sqY, Math.sin(phase) * 0.09, 1, tint, faceLeft);'
    )
    new_pixi_en = (
        '            const _hp = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? HITPERF.enemyHitPose(en) : null; // [HITPERF]\n'
        '            const hitSq = _hp ? 0 : (en.hitFlash > 0 ? 0.14 : 0);\n'
        '            let sqX = (1 + Math.cos(phase * 2) * 0.08 + hitSq) * (_hp ? _hp.sx : 1);\n'
        '            let sqY = (1 - Math.cos(phase * 2) * 0.08 - hitSq * 0.7) * (_hp ? _hp.sy : 1);\n'
        '            let spY = 0;\n'
        '            if (en.spawnAnim > 0) {\n'
        '              const p = 1 - en.spawnAnim / 0.26;\n'
        '              if (p < 0.55) { const k = p / 0.55; sqX *= 0.32 + k * 0.86; sqY *= 1.55 - k * 0.7; spY = -Math.sin(k * Math.PI) * 14; }\n'
        '              else { const k = (p - 0.55) / 0.45; sqX *= 1.18 - k * 0.18; sqY *= 0.85 + k * 0.15; }\n'
        '            }\n'
        '            const sz = HAND_SIZE_MAP[en.kind] || 54;\n'
        '            const faceLeft = px < en.x;\n'
        '            const flashWhite = _hp ? _hp.flash : ((en._wf > 0) || (en.hitFlash > 0 && !(typeof FEEL1 !== \'undefined\' && FEEL1.on)));\n'
        '            if (en._wf > 0) en._wf--;\n'
        '            const fuseFlash = en.kind === \'bomber\' && en.aiState === \'fuse\' && Math.floor(t * 20) % 2 === 0;\n'
        '            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);\n'
        '            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;\n'
        '            if (!tx) tx = getTex(flashWhite ? (\'en_\' + en.kind + \'__w\') : (\'en_\' + en.kind), imgs) || getTex(\'en_\' + en.kind, imgs);\n'
        '            const tint = fuseFlash ? 0xffe678 : ((_hp && _hp.flash && _hp.crit) ? 0xfff3b0 : 0xffffff);\n'
        '            const _hx = _hp ? _hp.ox : 0, _hy = _hp ? _hp.oy : 0, _hrot = _hp ? _hp.rot : 0;\n'
        '            putSprite(tx, en.x + _hx, en.y - hop + spY + _hy, sz * sqX, sz * sqY, Math.sin(phase) * 0.09 + _hrot, 1, tint, faceLeft);'
    )
    if target == 'v202':
        txt = replace_once(txt, old_pixi_en, new_pixi_en, 'pixi1_enemy_hit_pose')
    else:
        # v210 已把影子单独垫底，锚点不含 putSprite(texShadow...) 行
        old_v210 = old_pixi_en.replace(
            '            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);\n', ''
        )
        new_v210 = new_pixi_en.replace(
            '            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);\n', ''
        )
        txt = replace_once(txt, old_v210, new_v210, 'pixi1_enemy_hit_pose_v210')

    # 8. ENEMYANIM：加载图集时一次性预烘焙纯白剪影图，2D & WebGL 零离屏重绘且 WebGL 不再闪回旧单图
    txt = replace_once(
        txt,
        '          .then(im => {\n'
        '            rec.img = im; rec.st = \'ok\'; rec.pixiFrames = null;\n'
        '            eSt.loaded++;\n'
        '          })',
        '          .then(im => {\n'
        '            rec.img = im; rec.st = \'ok\'; rec.pixiFrames = null; rec.pixiWhiteFrames = null;\n'
        '            rec.whiteImg = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? HITPERF.bakeWhiteSheet(im) : null; // [HITPERF]\n'
        '            eSt.loaded++;\n'
        '          })',
        'enemyanim_bake_white',
    )
    txt = replace_once(
        txt,
        '        if (hitTint) drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '        else c.drawImage(rec.img, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);',
        '        if (hitTint) { // [HITPERF] 纯白受击走一次性预烘焙剪影，零离屏 source-atop 重绘\n'
        '          const _isW = (hitTint === \'#ffffff\' || hitTint === \'rgba(255, 255, 255, 0.78)\' || hitTint === \'#fff7cc\');\n'
        '          if (_isW && typeof HITPERF !== \'undefined\' && HITPERF.on && rec.whiteImg) {\n'
        '            c.drawImage(rec.whiteImg, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);\n'
        '            HITPERF.st.white2dDraws++;\n'
        '          } else {\n'
        '            if (typeof HITPERF !== \'undefined\') HITPERF.st.tintedFallbacks++;\n'
        '            drawTintedFrame(c, rec.img, sx, sy, rec.fw, rec.fh, drawSz, hitTint);\n'
        '          }\n'
        '        } else c.drawImage(rec.img, sx, sy, rec.fw, rec.fh, -drawSz / 2, -drawSz * 0.56, drawSz, drawSz);',
        'enemyanim_draw_prebaked',
    )
    txt = replace_once(
        txt,
        '      getPixiTex(en, t, flashWhite) {\n'
        '        if (!eanimOn || flashWhite || !en || en.boss || !window.PIXI) return null;\n'
        '        const rec = ensureKind(en.kind, true);\n'
        '        if (!rec || !rec.img) return null;\n'
        '        const fi = frameInfo(en, t);\n'
        '        if (!fi) return null;\n'
        '        if (!rec.pixiFrames) {\n'
        '          const base = window.PIXI.Texture.from(rec.img);\n'
        '          const grid = {};\n'
        '          const rows = manifest.rows;\n'
        '          for (const act of Object.keys(rows)) {\n'
        '            const rd = rows[act];\n'
        '            for (let c = 0; c < rd.n; c++) {\n'
        '              const rect = new window.PIXI.Rectangle(c * rec.fw, rd.row * rec.fh, rec.fw, rec.fh);\n'
        '              grid[rd.row + \'_\' + c] = new window.PIXI.Texture({ source: base.source, frame: rect, defaultAnchor: { x: 0.5, y: 0.56 } });\n'
        '            }\n'
        '          }\n'
        '          rec.pixiFrames = grid;\n'
        '        }\n'
        '        const tx = rec.pixiFrames[fi.row + \'_\' + fi.col];\n'
        '        if (tx) eSt.drawsGl++;\n'
        '        return tx || null;\n'
        '      },',
        '      getPixiTex(en, t, flashWhite) {\n'
        '        if (!eanimOn || !en || en.boss || !window.PIXI) return null;\n'
        '        const _hpOn = (typeof HITPERF !== \'undefined\' && HITPERF.on);\n'
        '        if (flashWhite && !_hpOn) return null;\n'
        '        const rec = ensureKind(en.kind, true);\n'
        '        if (!rec || !rec.img) return null;\n'
        '        const fi = frameInfo(en, t);\n'
        '        if (!fi) return null;\n'
        '        const buildGrid = (srcImg) => {\n'
        '          const base = window.PIXI.Texture.from(srcImg);\n'
        '          const grid = {};\n'
        '          const rows = manifest.rows;\n'
        '          for (const act of Object.keys(rows)) {\n'
        '            const rd = rows[act];\n'
        '            for (let c = 0; c < rd.n; c++) {\n'
        '              const rect = new window.PIXI.Rectangle(c * rec.fw, rd.row * rec.fh, rec.fw, rec.fh);\n'
        '              grid[rd.row + \'_\' + c] = new window.PIXI.Texture({ source: base.source, frame: rect, defaultAnchor: { x: 0.5, y: 0.56 } });\n'
        '            }\n'
        '          }\n'
        '          return grid;\n'
        '        };\n'
        '        if (flashWhite) { // [HITPERF] WebGL 受击返回纯白序列帧纹理，不再闪回旧单图！\n'
        '          if (!rec.whiteImg) rec.whiteImg = HITPERF.bakeWhiteSheet(rec.img);\n'
        '          if (!rec.whiteImg) return null;\n'
        '          if (!rec.pixiWhiteFrames) rec.pixiWhiteFrames = buildGrid(rec.whiteImg);\n'
        '          const wtx = rec.pixiWhiteFrames[fi.row + \'_\' + fi.col];\n'
        '          if (wtx) { eSt.drawsGl++; HITPERF.st.whiteGlDraws++; }\n'
        '          return wtx || null;\n'
        '        }\n'
        '        if (!rec.pixiFrames) rec.pixiFrames = buildGrid(rec.img);\n'
        '        const tx = rec.pixiFrames[fi.row + \'_\' + fi.col];\n'
        '        if (tx) eSt.drawsGl++;\n'
        '        return tx || null;\n'
        '      },',
        'enemyanim_pixi_white',
    )

    # 9. GFXM4.drawLighting：PC 2D 大屏（vw*vh > 1.2e6，如 1440x900/1080p）直接跳过软件 lighter 光晕混合（实测 1080p 单此一项立省 ~9.6ms！手机与 1280x800 保留、WebGL 走 GPU ADD Bloom）
    txt = replace_once(
        txt,
        '      if (!lightOn || Q2.tier === \'low\') return;\n'
        '      if (typeof PIXI1 !== \'undefined\' && PIXI1.glActive && PIXI1.glActive()) return;',
        '      if (!lightOn || Q2.tier === \'low\') return;\n'
        '      if (typeof PIXI1 !== \'undefined\' && PIXI1.glActive && PIXI1.glActive()) return;\n'
        '      if (typeof HITPERF !== \'undefined\' && HITPERF.on && vw * vh > 1.2e6) return; // [HITPERF] PC 2D 大屏跳过全屏半透明覆盖与软件 lighter 混合',
        'gfxm4_lighting_pc_trim',
    )

    # 10. GFXM4.FEEL2：收敛精英慢动作（45ms×0.72，Boss 80ms×0.60），碎片上限 36 且免冗余 strokeRect
    txt = replace_once(
        txt,
        '            if (shards.length >= 72) shards.shift();',
        '            const _shCap = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? 36 : 72; // [HITPERF]\n'
        '            if (shards.length >= _shCap) shards.shift();',
        'feel2_shard_cap',
    )
    txt = replace_once(
        txt,
        '        if (en.elite || en.boss) {\n'
        '          if (!isCoopMode() && !isReduceMotion()) { slowTimer = Math.max(slowTimer, 0.12); fSt.slowMos++; }\n'
        '          vibrate(15);\n'
        '        }\n'
        '      },\n'
        '      onHurt() { vibrate(30); },\n'
        '      scaleDt(dt) {\n'
        '        if (!feelOn || !(slowTimer > 0)) return dt;\n'
        '        slowTimer = Math.max(0, slowTimer - dt);\n'
        '        return dt * 0.38;\n'
        '      },',
        '        if (en.elite || en.boss) {\n'
        '          if (!isCoopMode() && !isReduceMotion()) {\n'
        '            const _sd = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? (en.boss ? 0.08 : 0.045) : 0.12; // [HITPERF]\n'
        '            slowTimer = Math.max(slowTimer, _sd); fSt.slowMos++;\n'
        '          }\n'
        '          vibrate(15);\n'
        '        }\n'
        '      },\n'
        '      onHurt() { vibrate(30); },\n'
        '      scaleDt(dt) {\n'
        '        if (!feelOn || !(slowTimer > 0)) return dt;\n'
        '        slowTimer = Math.max(0, slowTimer - dt);\n'
        '        return dt * ((typeof HITPERF !== \'undefined\' && HITPERF.on) ? 0.72 : 0.38); // [HITPERF]\n'
        '      },',
        'feel2_gentle_slowmo',
    )
    txt = replace_once(
        txt,
        '          c.fillStyle = s.col;\n'
        '          c.strokeStyle = \'#141118\';\n'
        '          c.lineWidth = 1.5;\n'
        '          c.fillRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);\n'
        '          c.strokeRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);',
        '          c.fillStyle = s.col;\n'
        '          c.fillRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);\n'
        '          if (!(typeof HITPERF !== \'undefined\' && HITPERF.on)) { // [HITPERF] 省掉每片碎块冗余描边\n'
        '            c.strokeStyle = \'#141118\'; c.lineWidth = 1.5;\n'
        '            c.strokeRect(-s.sz * 0.5, -s.sz * 0.4, s.sz, s.sz * 0.8);\n'
        '          }',
        'feel2_shard_fast',
    )

    # 11. HITFX：普通暴击取消 50ms 硬顿帧 + 命中池收敛 + 去重暴击糊脸大贴图 + PC/GL 地图中央氛围与渐变彻底瘦身
    txt = replace_once(
        txt,
        '      const _p2Big = PERF2.allowLowStep(), _tMs = _p2Big ? Math.min(P.trimMs, 19) : P.trimMs, _uMs = _p2Big ? Math.min(P.untrimMs, 16.2) : P.untrimMs, _tN = _p2Big ? 60 : 120; // [PERF2]',
        '      const _p2Big = PERF2.allowLowStep(), _hpFast = (typeof HITPERF !== \'undefined\' && HITPERF.on && _p2Big);\n'
        '      const _tMs = _hpFast ? 17.5 : (_p2Big ? Math.min(P.trimMs, 19) : P.trimMs), _uMs = _p2Big ? Math.min(P.untrimMs, 16.2) : P.untrimMs, _tN = _hpFast ? 45 : (_p2Big ? 60 : 120); // [PERF2][HITPERF]',
        'hitfx_trim_faster',
    )
    txt = replace_once(
        txt,
        '    function capHits() { return low() ? P.capLow : (trim >= 2 ? P.capTrim : P.capHigh); }',
        '    function capHits() { const _hi = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? 16 : P.capHigh; return low() ? P.capLow : (trim >= 2 ? Math.min(_hi, P.capTrim) : _hi); } // [HITPERF]',
        'hitfx_cap_hits',
    )
    txt = replace_once(
        txt,
        '      if (crit) push(ROW.crit, ex, ey - 4, rnd() * 6.283, SIZE.crit * k * (0.92 + 0.16 * rnd()), LIFE.crit);',
        '      if (crit && !(typeof HITPERF !== \'undefined\' && HITPERF.on)) push(ROW.crit, ex, ey - 4, rnd() * 6.283, SIZE.crit * k * (0.92 + 0.16 * rnd()), LIFE.crit); // [HITPERF] 改由锐利金白星芒承担，告别糊怪',
        'hitfx_no_blur_crit',
    )
    txt = replace_once(
        txt,
        '    function hitStop(crit, killed) {\n'
        '      if (!crit || coop() || calm() || !P.hitstopMs) return;\n'
        '      if (game.animTime - lastStop < P.hitstopCd) return;\n'
        '      lastStop = game.animTime;\n'
        '      const s = (low() ? P.hitstopLowMs : P.hitstopMs) / 1000;\n'
        '      game.hitStop = Math.max(game.hitStop || 0, s); st.stops++;\n'
        '    }',
        '    function hitStop(crit, killed) {\n'
        '      if (typeof HITPERF !== \'undefined\' && HITPERF.on) return; // [HITPERF] 彻底取消普通暴击 50ms 全屏硬冻结\n'
        '      if (!crit || coop() || calm() || !P.hitstopMs) return;\n'
        '      if (game.animTime - lastStop < P.hitstopCd) return;\n'
        '      lastStop = game.animTime;\n'
        '      const s = (low() ? P.hitstopLowMs : P.hitstopMs) / 1000;\n'
        '      game.hitStop = Math.max(game.hitStop || 0, s); st.stops++;\n'
        '    }',
        'hitfx_disable_crit_hitstop',
    )
    # 11b. PC 2D 大屏跳过 backdrop 第二层视差与 84 万像素 cliffShade 线性渐变（改画清晰深色 6px 场地外框）
    txt = replace_once(
        txt,
        '          if (mid && mid.ok && !trim && !low()) {',
        '          if (mid && mid.ok && !trim && !low() && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep())) { // [HITPERF]',
        'hitfx_backdrop_skip_mid_pc',
    )
    txt = replace_once(
        txt,
        '        const _cz = PIXI1.CAM1.zoom(); if (S.far && !SKIP.cliff && (Math.abs(cmC.x) + (viewW / _cz) / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + (viewH / _cz) / 2 > HALF_ARENA - 10)) { // [PIXI1]',
        '        const _cz = PIXI1.CAM1.zoom(); if (S.far && !SKIP.cliff && !(typeof HITPERF !== \'undefined\' && HITPERF.on && PERF2.allowLowStep()) && (Math.abs(cmC.x) + (viewW / _cz) / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + (viewH / _cz) / 2 > HALF_ARENA - 10)) { // [PIXI1][HITPERF] PC 2D 跳过 84 万像素每帧渐变填充',
        'hitfx_arena_skip_cliff_pc',
    )
    txt = replace_once(
        txt,
        '        const k = Math.min(1, (now - sceneT0) / P.sceneFade);\n'
        '        const a0 = c.globalAlpha;\n'
        '        // 云影（高档）\n'
        '        const shd = S1.shadow;\n'
        '        if (!lo && !trim && !SKIP.shadow && shd && shd.ok && S.shadowA) {',
        '        const _glNow = (typeof PIXI1 !== \'undefined\' && PIXI1.glActive && PIXI1.glActive());\n'
        '        const _hpSkipAtmo = (typeof HITPERF !== \'undefined\' && HITPERF.on && (_glNow || PERF2.allowLowStep())); // [HITPERF] GL 顶层与 PC 2D 大屏跳过云影/光柱/烟/摇草/飘尘过绘\n'
        '        if (_hpSkipAtmo) return;\n'
        '        const k = Math.min(1, (now - sceneT0) / P.sceneFade);\n'
        '        const a0 = c.globalAlpha;\n'
        '        // 云影（高档）\n'
        '        const shd = S1.shadow;\n'
        '        if (!lo && !trim && !SKIP.shadow && shd && shd.ok && S.shadowA) {',
        'hitfx_ground_skip_atmo_fast',
    )

    # 12. damageEnemy / killEnemy / update：接入 HITPERF.onHit、收敛顿帧与暴击环去重
    txt = replace_once(
        txt,
        '    GFXM4.FEEL2.onHit(enemy, srcX, srcY); // [GFXM4] A4',
        '    GFXM4.FEEL2.onHit(enemy, srcX, srcY); // [GFXM4] A4\n'
        '    if (typeof HITPERF !== \'undefined\' && HITPERF.on) HITPERF.onHit(enemy, srcX, srcY, isCrit, !!(window._m7bIsMelee || knockback >= 100)); // [HITPERF]',
        'damage_enemy_on_hit',
    )
    txt = replace_once(
        txt,
        '    if (isCrit) {\n'
        '      game.rings.push({ x: enemy.x, y: enemy.y, r: 8, maxR: 38, color: \'#fbbf24\', life: 0.22, maxLife: 0.22 });\n'
        '    }',
        '    if (isCrit && !(typeof HITPERF !== \'undefined\' && HITPERF.on)) { // [HITPERF] 暴击冲击环已合入接触点锐利星芒\n'
        '      game.rings.push({ x: enemy.x, y: enemy.y, r: 8, maxR: 38, color: \'#fbbf24\', life: 0.22, maxLife: 0.22 });\n'
        '    }',
        'damage_enemy_crit_ring_dedup',
    )
    txt = replace_once(
        txt,
        '      if (isCrit) { game.hitStop = Math.max(game.hitStop, 0.022); try { M7A.onCritKill(enemy, finalDmg); } catch (e) {} } /* [SHOP_READ] */',
        '      if (isCrit) { if (!(typeof HITPERF !== \'undefined\' && HITPERF.on)) game.hitStop = Math.max(game.hitStop, 0.022); try { M7A.onCritKill(enemy, finalDmg); } catch (e) {} } /* [SHOP_READ][HITPERF] */',
        'damage_enemy_no_crit_kill_stop',
    )
    txt = replace_once(
        txt,
        '    if (enemy.elite || enemy.boss) {\n'
        '      game.hitStop = Math.max(game.hitStop, 0.038);',
        '    if (enemy.elite || enemy.boss) {\n'
        '      if (typeof HITPERF !== \'undefined\' && HITPERF.on) HITPERF.triggerKillHitStop(game, true); else game.hitStop = Math.max(game.hitStop, 0.038); // [HITPERF] 24ms 轻顿帧 + 0.8s 冷却',
        'kill_enemy_elite_stop',
    )
    txt = replace_once(
        txt,
        '    if (enemy.kind === \'bomber\' && !enemy.selfDetonated) {\n'
        '      game.hitStop = Math.max(game.hitStop, 0.025);',
        '    if (enemy.kind === \'bomber\' && !enemy.selfDetonated) {\n'
        '      if (!(typeof HITPERF !== \'undefined\' && HITPERF.on)) game.hitStop = Math.max(game.hitStop, 0.025); // [HITPERF]',
        'kill_enemy_bomber_stop',
    )
    txt = replace_once(
        txt,
        '    GFXM4.FEEL2.update(dt, game.enemies); // [GFXM4] A4',
        '    GFXM4.FEEL2.update(dt, game.enemies); // [GFXM4] A4\n'
        '    if (typeof HITPERF !== \'undefined\' && HITPERF.on) HITPERF.tick(dt, game.enemies); // [HITPERF]',
        'update_hitperf_tick',
    )
    txt = replace_once(
        txt,
        '    try { HITFX.reset(); } catch (e) {} // [HITFX]',
        '    try { HITFX.reset(); } catch (e) {} // [HITFX]\n'
        '    if (typeof HITPERF !== \'undefined\') HITPERF.reset(); // [HITPERF]',
        'start_wave_hitperf_reset',
    )

    # 13. render()：祭坛视野裁剪 + WebGL 跳过无叠加怪 2D 壳子 + 绘制接触点锐利受击火花
    txt = replace_once(
        txt,
        '    // 1.4 地图正中心 ALLIN 祭坛：8 个能量石槽位 + 3秒蓄力光束与倒计时环\n'
        '    ctx.save();',
        '    // 1.4 地图正中心 ALLIN 祭坛：8 个能量石槽位 + 3秒蓄力光束与倒计时环\n'
        '    if (!(typeof HITPERF !== \'undefined\' && HITPERF.on) || PERF1.vis(0, 0, 210) || game.altarCharge > 0) { // [HITPERF] 视野裁剪\n'
        '    ctx.save();',
        'altar_vis_cull_open',
    )
    txt = replace_once(
        txt,
        '      ctx.fillText(`叶川之怒能量石 ${game.altarCount} / 8`, 0, -168);\n'
        '    }\n'
        '    ctx.restore();\n'
        '\n'
        '    // 1.5 可破坏外星小树',
        '      ctx.fillText(`叶川之怒能量石 ${game.altarCount} / 8`, 0, -168);\n'
        '    }\n'
        '    ctx.restore();\n'
        '    } // end altar vis [HITPERF]\n'
        '\n'
        '    // 1.5 可破坏外星小树',
        'altar_vis_cull_close',
    )
    txt = replace_once(
        txt,
        '      if (!en.boss && !(en.kind === \'charger\' && en.aiState === \'windup\') && !PERF1.vis(en.x, en.y, en.kind === \'bomber\' ? 120 : (en.radius || 16) * 3 + 48)) continue; // [PERF1]\n'
        '      drawEnemy(en, t);',
        '      if (!en.boss && !(en.kind === \'charger\' && en.aiState === \'windup\') && !PERF1.vis(en.x, en.y, en.kind === \'bomber\' ? 120 : (en.radius || 16) * 3 + 48)) continue; // [PERF1]\n'
        '      if (_glOn && !PIXI1.isTopEnemy(en) && typeof HITPERF !== \'undefined\' && HITPERF.canSkipGl2dShell(en, t, PIXI1.READ1, window.AnimUpgrade)) continue; // [HITPERF] GL 下无叠加怪直接免调 2D 外壳\n'
        '      drawEnemy(en, t);',
        'render_gl_skip_enemy_shell',
    )
    txt = replace_once(
        txt,
        '    try { HITFX.draw(ctx); HITFX.drawTop(ctx); } catch (e) {} // [HITFX] 命中/击杀/开箱 + 精英击杀轻闪',
        '    try { HITFX.draw(ctx); HITFX.drawTop(ctx); } catch (e) {} // [HITFX] 命中/击杀/开箱 + 精英击杀轻闪\n'
        '    if (typeof HITPERF !== \'undefined\' && HITPERF.on) HITPERF.drawSparks(ctx, PERF1); // [HITPERF] 接触点锐利火花与暴击金白星芒',
        'render_draw_hitperf_sparks',
    )

    # 14. drawEnemy() 2D 路径接入 HITPERF.enemyHitPose + 去重旧旋转 hit_spark
    txt = replace_once(
        txt,
        '    const hitSquash = (_auMo ? _auMo.hitSquash : (en.hitFlash > 0 ? 0.22 : 0)) * (FEEL1.on ? 0.6 : 1); // [FEEL1] 压扁减轻\n'
        '    const _feelWhite = FEEL1.on && en._wf > 0; // [FEEL1] 按绘制帧计数的纯白闪\n'
        '    if (_feelWhite) en._wf--;\n'
        '    const sx = 1 + Math.cos(phase * 2) * 0.08 + hitSquash;\n'
        '    const sy = 1 - Math.cos(phase * 2) * 0.08 - hitSquash * 0.7;\n'
        '    const tilt = Math.sin(phase) * 0.09;',
        '    const _hp = (typeof HITPERF !== \'undefined\' && HITPERF.on) ? HITPERF.enemyHitPose(en) : null; // [HITPERF]\n'
        '    const hitSquash = _hp ? 0 : ((_auMo ? _auMo.hitSquash : (en.hitFlash > 0 ? 0.22 : 0)) * (FEEL1.on ? 0.6 : 1)); // [FEEL1]\n'
        '    const _feelWhite = FEEL1.on && en._wf > 0;\n'
        '    if (_feelWhite) en._wf--;\n'
        '    const sx = (1 + Math.cos(phase * 2) * 0.08 + hitSquash) * (_hp ? _hp.sx : 1);\n'
        '    const sy = (1 - Math.cos(phase * 2) * 0.08 - hitSquash * 0.7) * (_hp ? _hp.sy : 1);\n'
        '    const tilt = Math.sin(phase) * 0.09 + (_hp ? _hp.rot : 0);',
        'draw_enemy_hit_pose',
    )
    txt = replace_once(
        txt,
        '    const _hk2 = GFXM4.FEEL2.hitOffset(en); if (_hk2) ctx.translate(_hk2.x, _hk2.y); // [GFXM4] A4',
        '    if (_hp) ctx.translate(_hp.ox, _hp.oy); else { const _hk2 = GFXM4.FEEL2.hitOffset(en); if (_hk2) ctx.translate(_hk2.x, _hk2.y); } // [GFXM4][HITPERF]',
        'draw_enemy_hit_offset',
    )
    txt = replace_once(
        txt,
        '    const hitTint = (FEEL1.on ? _feelWhite : en.hitFlash > 0) ? (FEEL1.on ? \'#ffffff\' : \'rgba(255, 255, 255, 0.78)\') : (en.kind === \'bomber\' && en.aiState === \'fuse\' && Math.floor(t * 20) % 2 === 0 ? \'rgba(255, 230, 120, 0.65)\' : null);',
        '    const _hpFlash = _hp ? _hp.flash : (FEEL1.on ? _feelWhite : en.hitFlash > 0);\n'
        '    const hitTint = _hpFlash ? ((_hp && _hp.crit) ? \'#fff7cc\' : (FEEL1.on ? \'#ffffff\' : \'rgba(255, 255, 255, 0.78)\')) : (en.kind === \'bomber\' && en.aiState === \'fuse\' && Math.floor(t * 20) % 2 === 0 ? \'rgba(255, 230, 120, 0.65)\' : null); // [HITPERF]',
        'draw_enemy_hit_tint',
    )
    txt = replace_once(
        txt,
        '    if (en.hitFlash > 0 && (!FEEL1.on || en._wfCrit)) { // [FEEL1] 火花只留给暴击',
        '    if (!(typeof HITPERF !== \'undefined\' && HITPERF.on) && en.hitFlash > 0 && (!FEEL1.on || en._wfCrit)) { // [FEEL1][HITPERF] 已升级为接触点锐利星芒',
        'draw_enemy_dedup_spark',
    )

    # 15. 更新 PN1 内置公告 DATA
    pn_marker = '    const DATA = {"theme": '
    idx_s = txt.find(pn_marker)
    if idx_s < 0:
        raise RuntimeError('[apply_hitperf] 未找到 PN1 DATA 起点')
    idx_e = txt.find(';\n', idx_s)
    if idx_e < 0:
        raise RuntimeError('[apply_hitperf] 未找到 PN1 DATA 终点')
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
        raise SystemExit(f'[apply_hitperf] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_hitperf] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_hitperf] 基线 md5 不在白名单：{h}')
    target = BASELINE_MD5S[h]

    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))

    shutil.copytree(src_dir, out_dir)

    # 拷贝外置 hitperf/hitperf-core.js
    hp_dir = out_dir / 'hitperf'
    hp_dir.mkdir(parents=True, exist_ok=True)
    hp_src = ROOT / 'tools' / 'hitperf_src' / 'hitperf-core.js'
    hp_dst = hp_dir / 'hitperf-core.js'
    shutil.copy2(hp_src, hp_dst)

    out_idx = out_dir / 'index.html'
    out_idx.write_text(patch_index_html(out_idx.read_text(encoding='utf-8'), target, notes_data), encoding='utf-8')

    # 更新 version.json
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
        # 校验 notes.json 并刷新 CHANGELOG_PLAYER.md
        subprocess.run(
            [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', '/tmp/_hp_chk_vj.json'],
            check=True, cwd=str(ROOT),
        )
        pathlib.Path('/tmp/_hp_chk_vj.json').unlink(missing_ok=True)
    else:
        subprocess.run(
            [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', str(out_dir / 'version.json')],
            check=True, cwd=str(ROOT),
        )

    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True, cwd=str(ROOT))
    subprocess.run(['node', '--check', str(hp_dst)], check=True, cwd=str(ROOT))

    gz_kb = len(gzip.compress(out_idx.read_bytes(), compresslevel=6)) / 1024
    new_md5 = md5_of(out_idx)
    print(f'[apply_hitperf] OK ({target}): {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5}) | gzip={gz_kb:.1f} KB')
    if gz_kb > 600:
        raise RuntimeError(f'[apply_hitperf] index.html gzip 超出 600 KB 红线：{gz_kb:.1f} KB')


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
