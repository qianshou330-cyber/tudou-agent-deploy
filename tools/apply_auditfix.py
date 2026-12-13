#!/usr/bin/env python3
"""
[AUDITFIX] v2.0.3 全栈深度审计可复现补丁生成器（覆盖全部 83 项前端缺陷，配合后端 3 项共 86 项）。
基线白名单：release_v202_m (e713c6cbe28e761a774e56e6e4ca3398)。
产出全新目录（如 release_v203），绝不原地修改已冻结目录；支持 ?auditfix=0 一键回退。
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
    'e713c6cbe28e761a774e56e6e4ca3398': 'v203',  # release_v202_m
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(txt: str, old: str, new: str, tag: str) -> str:
    cnt = txt.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_auditfix] 锚点 {tag} 命中 {cnt} 次（要求恰好 1 次）')
    return txt.replace(old, new, 1)


# ==============================================================================
# 一、8 个外置业务 JS 修补
# ==============================================================================
def patch_mobperf_js(txt: str) -> str:
    # [PHYS-06][HPERF-01] 网格扩展至 96px 覆盖大 Boss + dt 指数阻尼 + 跳过 dead + 边界回夹
    txt = replace_once(
        txt,
        '  var GRID_CELL = 64;\n'
        '  var GRID_HALF = 704; // 覆盖 [-704, +704] > HALF_ARENA(680)\n'
        '  var GRID_COLS = 22;  // 1408 / 64\n'
        '  var GRID_SIZE = GRID_COLS * GRID_COLS; // 484',
        '  var GRID_CELL = 96; // [AUDITFIX] 覆盖半径 <=50px 的 Boss\n'
        '  var GRID_HALF = 768; // 覆盖 [-768, +768] > HALF_ARENA(680)\n'
        '  var GRID_COLS = 16;  // 1536 / 96\n'
        '  var GRID_SIZE = GRID_COLS * GRID_COLS; // 256',
        'mobperf_grid_cell96',
    )
    txt = replace_once(
        txt,
        '  function separateEnemies(enemies, pushK) {\n'
        '    var n = enemies ? enemies.length : 0;\n'
        '    if (!on || n < 24) return false;',
        '  function separateEnemies(enemies, pushK, dt, halfArena) {\n'
        '    var n = enemies ? enemies.length : 0;\n'
        '    if (!on || n < 24) return false;\n'
        '    if (typeof G.AUDITFIX !== \'undefined\' && G.AUDITFIX.on) {\n'
        '      var ok = G.AUDITFIX.separateEnemies(enemies, pushK, dt, halfArena || 680);\n'
        '      if (ok) st.gridSepFrames++;\n'
        '      return ok;\n'
        '    }',
        'mobperf_sep_delegate',
    )
    # [FLOW-07] 修正 CRIT_SFX 为真实音频事件 ID，避免移动端吞升级/开箱/冲刺/Boss 击杀音
    txt = replace_once(
        txt,
        '  var CRIT_SFX = {\n'
        '    hurt: 1, levelup: 1, crate: 1, chest: 1, boss: 1, victory: 1, gameover: 1,\n'
        '    wave_clear: 1, buy: 1, unlock: 1, ui_click: 1, coin: 1\n'
        '  };',
        '  var CRIT_SFX = { // [AUDITFIX] 对齐真实 PotatoAudio 事件名\n'
        '    hurt: 1, level_up: 1, levelup: 1, chest_open: 1, chest_drop: 1, crate: 1, chest: 1,\n'
        '    boss_death: 1, elite_death: 1, boss: 1, merge: 1, dash: 1, pickup_heal: 1,\n'
        '    altar_slot: 1, altar_charge: 1, wrath: 1, tick: 1, victory: 1, gameover: 1,\n'
        '    wave_clear: 1, buy: 1, unlock: 1, ui_click: 1, coin: 1\n'
        '  };',
        'mobperf_crit_sfx',
    )
    return txt


def patch_potato_game_rig_js(txt: str) -> str:
    # [PERF-13] drawGear 缓存 owned Set 与静态轨道池
    txt = replace_once(
        txt,
        '  function drawGear(ctx, rig, base, st, facing) {\n'
        '    const items = st.items;\n'
        '    if (!items || !items.length) return;\n'
        '    const owned = items instanceof Set ? items : new Set(items);',
        '  const ORBIT_ITEM_IDS = [\'core\', \'medkit\', \'magnet\', \'dumbbell\', \'lemon\', \'coffee\'];\n'
        '  function drawGear(ctx, rig, base, st, facing) {\n'
        '    const items = st.items;\n'
        '    if (!items || !items.length) return;\n'
        '    let owned;\n'
        '    if (items instanceof Set) owned = items;\n'
        '    else {\n'
        '      const _rk = items.length + \'|\' + items[items.length - 1] + \'|\' + (items._ver || 0);\n'
        '      if (items._rigSet && items._rigSetKey === _rk) owned = items._rigSet;\n'
        '      else { owned = new Set(items); try { items._rigSet = owned; items._rigSetKey = _rk; } catch (e) {} }\n'
        '    }',
        'rig_gear_set_cache',
    )
    txt = replace_once(
        txt,
        '    const orbitPool = [\'core\', \'medkit\', \'magnet\', \'dumbbell\', \'lemon\', \'coffee\'].filter(id => owned.has(id));',
        '    const orbitPool = []; for (let oi = 0; oi < ORBIT_ITEM_IDS.length; oi++) if (owned.has(ORBIT_ITEM_IDS[oi])) orbitPool.push(ORBIT_ITEM_IDS[oi]); // [AUDITFIX]',
        'rig_gear_orbit_pool',
    )
    # [REND-02] 朝左（facing === -1）时反镜像轨道与右手坐标系，修复 180° 瞄准反转；[REND-11] 透传 tier
    txt = replace_once(
        txt,
        '      ctx.save();\n'
        '      ctx.translate(cx + Math.cos(orbitAng) * radius, cy + Math.sin(orbitAng) * radius);\n'
        '      ctx.scale(size / 66, size / 66);\n'
        '      ctx.rotate(angle);',
        '      const fSign = (facing || 1) < 0 ? -1 : 1; // [AUDITFIX] REND-02 抵消外层 X 镜像恢复世界朝向\n'
        '      ctx.save();\n'
        '      ctx.translate(cx + Math.cos(orbitAng) * radius * fSign, cy + Math.sin(orbitAng) * radius);\n'
        '      if (fSign < 0) ctx.scale(-1, 1);\n'
        '      ctx.scale(size / 66, size / 66);\n'
        '      ctx.rotate(angle);',
        'rig_weapons_facing_fix',
    )
    txt = replace_once(
        txt,
        '      if (typeof st.drawWeaponSprite === \'function\') st.drawWeaponSprite(ctx, id, 46);',
        '      if (typeof st.drawWeaponSprite === \'function\') st.drawWeaponSprite(ctx, id, 46, tier); // [AUDITFIX] REND-11',
        'rig_weapons_pass_tier',
    )
    # [PERF-13] drawClean 已 solve 过，跳过 rig.draw 内重复 solve()
    txt = replace_once(
        txt,
        '      c.globalAlpha = prev * aMul;\n'
        '      rig.draw(c, b);',
        '      c.globalAlpha = prev * aMul;\n'
        '      rig.draw(c, b, true); // [AUDITFIX] PERF-13 复用已解算骨骼矩阵',
        'rig_draw_skip_solve',
    )
    return txt


def patch_potato_rig_js(txt: str) -> str:
    txt = replace_once(
        txt,
        '    draw(ctx, base) { // base: DOMMatrix mapping rig space -> canvas\n'
        '      this.solve();',
        '    draw(ctx, base, skipSolve) { // base: DOMMatrix mapping rig space -> canvas [AUDITFIX]\n'
        '      if (!skipSolve) this.solve();',
        'potatorig_skip_solve',
    )
    return txt


def patch_sfx_extra_js(txt: str) -> str:
    # [PERF-06][FLOW-12b] 最多重试 3 次后放弃 + 解绑文档级手势监听 + 挂起上下文立即停音断开
    txt = replace_once(
        txt,
        '  var bufs = {}, loading = {}, last = {}, voices = {}, loops = {}, lastVar = {};',
        '  var bufs = {}, loading = {}, fails = {}, failed = {}, last = {}, voices = {}, loops = {}, lastVar = {}; // [AUDITFIX]',
        'sfxextra_fail_track',
    )
    txt = replace_once(
        txt,
        '  function load(b) {\n'
        '    if (bufs[b] || loading[b] || !ready()) return;\n'
        '    var a = PA(), sp = BANKS[b].sprite;\n'
        '    var order = (a.format === \'mp3\') ? [\'mp3\', \'ogg\'] : [\'ogg\', \'mp3\'], i = 0;\n'
        '    loading[b] = true;\n'
        '    (function next() {\n'
        '      var f = order[i++]; if (!f) { loading[b] = false; return; }\n'
        '      fetch((a.base || \'audio/\') + sp[f]).then(function (r) { if (!r.ok) throw new Error(\'HTTP \' + r.status); return r.arrayBuffer(); })\n'
        '        .then(function (ab) { return new Promise(function (res, rej) { var p = a.ctx.decodeAudioData(ab, res, rej); if (p && p.then) p.then(res, rej); }); })\n'
        '        .then(function (buf) { var extra = buf.duration - sp.duration; bufs[b] = { buf: buf, fix: extra > 0.005 ? Math.min(extra, 0.04) : 0 }; loading[b] = false; }, function () { next(); });\n'
        '    })();\n'
        '  }',
        '  var _cleanupPreload = null;\n'
        '  function allSettled() {\n'
        '    var ks = Object.keys(BANKS);\n'
        '    for (var i = 0; i < ks.length; i++) if (!bufs[ks[i]] && !failed[ks[i]]) return false;\n'
        '    return true;\n'
        '  }\n'
        '  function load(b) {\n'
        '    if (bufs[b] || loading[b] || failed[b] || !ready()) return;\n'
        '    var a = PA(), sp = BANKS[b].sprite;\n'
        '    var order = (a.format === \'mp3\') ? [\'mp3\', \'ogg\'] : [\'ogg\', \'mp3\'], i = 0;\n'
        '    loading[b] = true;\n'
        '    (function next() {\n'
        '      var f = order[i++];\n'
        '      if (!f) {\n'
        '        loading[b] = false;\n'
        '        fails[b] = (fails[b] || 0) + 1;\n'
        '        if (fails[b] >= 3) failed[b] = true; // [AUDITFIX] PERF-06 最多重试 3 次\n'
        '        if (allSettled() && _cleanupPreload) _cleanupPreload();\n'
        '        return;\n'
        '      }\n'
        '      fetch((a.base || \'audio/\') + sp[f]).then(function (r) { if (!r.ok) throw new Error(\'HTTP \' + r.status); return r.arrayBuffer(); })\n'
        '        .then(function (ab) { return new Promise(function (res, rej) { var p = a.ctx.decodeAudioData(ab, res, rej); if (p && p.then) p.then(res, rej); }); })\n'
        '        .then(function (buf) {\n'
        '          var extra = buf.duration - sp.duration;\n'
        '          bufs[b] = { buf: buf, fix: extra > 0.005 ? Math.min(extra, 0.04) : 0 };\n'
        '          loading[b] = false;\n'
        '          if (allSettled() && _cleanupPreload) _cleanupPreload();\n'
        '        }, function () { next(); });\n'
        '    })();\n'
        '  }',
        'sfxextra_load_cap',
    )
    txt = replace_once(
        txt,
        '    stop: function (key, fadeMs) {\n'
        '      var n = loops[key]; if (!n) return; delete loops[key];\n'
        '      try { var c = PA().ctx, ct = c.currentTime, f = (fadeMs == null ? 60 : fadeMs) / 1000; n.g.gain.cancelScheduledValues(ct); n.g.gain.setValueAtTime(n.g.gain.value, ct); n.g.gain.linearRampToValueAtTime(0, ct + f); n.s.stop(ct + f + 0.02); } catch (e) {}\n'
        '    },\n'
        '    stopAll: function () { Object.keys(loops).forEach(function (k) { X.stop(k, 60); }); }',
        '    stop: function (key, fadeMs) {\n'
        '      var n = loops[key]; if (!n) return; delete loops[key];\n'
        '      try {\n'
        '        var c = PA().ctx;\n'
        '        if (!c || c.state !== \'running\' || fadeMs === 0 || (typeof document !== \'undefined\' && document.hidden)) { // [AUDITFIX] FLOW-12b 挂起/后台/0ms 立即硬停断连防残音\n'
        '          try { n.g.gain.cancelScheduledValues(0); n.g.gain.value = 0; } catch (e1) {}\n'
        '          try { n.s.stop(0); } catch (e2) {}\n'
        '          try { n.s.disconnect(); n.g.disconnect(); } catch (e3) {}\n'
        '          return;\n'
        '        }\n'
        '        var ct = c.currentTime, f = (fadeMs == null ? 60 : fadeMs) / 1000;\n'
        '        n.g.gain.cancelScheduledValues(ct); n.g.gain.setValueAtTime(n.g.gain.value, ct); n.g.gain.linearRampToValueAtTime(0, ct + f); n.s.stop(ct + f + 0.02);\n'
        '      } catch (e) {}\n'
        '    },\n'
        '    stopAll: function (fadeMs) { var ms = (fadeMs == null ? 60 : fadeMs); Object.keys(loops).forEach(function (k) { X.stop(k, ms); }); }',
        'sfxextra_stop_suspended',
    )
    txt = replace_once(
        txt,
        '  if (typeof document !== \'undefined\') {\n'
        '    [\'pointerdown\', \'touchend\', \'keydown\'].forEach(function (e) { document.addEventListener(e, function () { setTimeout(preload, 50); }, { passive: true, capture: true }); });\n'
        '    document.addEventListener(\'visibilitychange\', function () { if (document.hidden) X.stopAll(); });\n'
        '    // 音频解锁后尽快预载（不依赖再一次点击），全部加载完就停\n'
        '    var pv = setInterval(function () { if (bufs.revive && bufs.vamp) { clearInterval(pv); return; } preload(); }, 1000);\n'
        '  }',
        '  if (typeof document !== \'undefined\') {\n'
        '    var _gestEvs = [\'pointerdown\', \'touchend\', \'keydown\'];\n'
        '    var _onGest = function () { if (allSettled()) { if (_cleanupPreload) _cleanupPreload(); return; } setTimeout(preload, 50); };\n'
        '    _gestEvs.forEach(function (e) { document.addEventListener(e, _onGest, { passive: true, capture: true }); });\n'
        '    document.addEventListener(\'visibilitychange\', function () { if (document.hidden) X.stopAll(0); });\n'
        '    var pv = setInterval(function () { if (allSettled()) { if (_cleanupPreload) _cleanupPreload(); return; } preload(); }, 1000);\n'
        '    _cleanupPreload = function () { // [AUDITFIX] PERF-06 完成后自动解绑\n'
        '      if (pv) { clearInterval(pv); pv = 0; }\n'
        '      _gestEvs.forEach(function (e) { document.removeEventListener(e, _onGest, { capture: true }); });\n'
        '    };\n'
        '  }',
        'sfxextra_unbind_listeners',
    )
    return txt


def patch_revive_js(txt: str) -> str:
    # [FLOW-04] 追踪全部 setTimeout 并在 reset() 彻底清理与停音
    txt = replace_once(
        txt,
        '      if (type === T.DEATH) {\n'
        '        A.death = { t0: S.clock, x, y, charId: a ? a.charId : \'balanced\', facing: a ? a.facing : 1, items: a ? a.items : [] };\n'
        '        A.revive = null; A.shatter = null;\n'
        '        tone(720, 140, 0.32, \'square\', 0.08); setTimeout(() => tone(180, 70, 0.18, \'sine\', 0.12), 330);\n'
        '        setTimeout(() => xs(\'revive_chip_drop\'), 200);\n'
        '        api.addFloatText(x, y - 40, \'啊——我挂了！\', \'#f87171\', 16);\n'
        '        api.shake(6);\n'
        '      } else if (type === T.REVIVE) {\n'
        '        A.revive = { t0: S.clock, x, y }; A.death = null; A.shatter = null;\n'
        '        S.beam = S.clock;\n'
        '        if (!xs(\'revive_pillar\')) tone(1400, 180, 0.55, \'sawtooth\', 0.06);\n'
        '        setTimeout(() => {\n'
        '          if (!xs(\'revive_land_plop\')) tone(110, 45, 0.22, \'square\', 0.14); api.shake(10);\n'
        '          api.addFloatText(x, y - 30, \'噗！\', \'#fde68a\', 22);\n'
        '          for (let i = 0; i < 6; i++) { const an = rand(Math.PI, Math.PI * 2), sp = rand(60, 140); api.pushFx(\'debris\', { x, y: y + 12, vx: Math.cos(an) * sp, vy: Math.sin(an) * sp * 0.4, z: 6, vz: rand(120, 210), r: rand(3, 5), color: \'#5c4b40\', life: 0.9, maxLife: 0.9 }); }\n'
        '        }, 420);\n'
        '        setTimeout(() => api.addFloatText(x, y - 60, \'拔……拔不出来！\', \'#fde047\', 15), 700);\n'
        '        setTimeout(() => { if (!xs(\'revive_bounce\')) tone(300, 900, 0.18, \'triangle\', 0.09); }, 1250);\n'
        '        setTimeout(() => xs(\'revive_gold_on\'), Math.round(CFG.REVIVE_ANIM * 1000));\n'
        '        api.addFloatText(CFG.LOGO_X, CFG.LOGO_Y - 120, \'土豆显灵！\', \'#fde047\', 24);\n'
        '      } else if (type === T.GOLD_END) {\n'
        '        A.shatter = { t0: S.clock };\n'
        '        for (let i = 0; i < 9; i++) {\n'
        '          const ang = rand(0, Math.PI * 2), sp = rand(70, 170);\n'
        '          api.pushFx(\'debris\', { x: x + rand(-12, 12), y: y + rand(-24, 10), vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp, z: 14, vz: rand(110, 200), r: rand(3, 5.5), color: i % 3 ? \'#fbbf24\' : \'#fff7c2\', life: 1.1, maxLife: 1.1 });\n'
        '        }\n'
        '        api.addFloatText(x, y - 52, \'咔嚓！金身到期～\', \'#fde047\', 15);\n'
        '        if (!xs(\'revive_gold_peel\')) { tone(2400, 900, 0.09, \'square\', 0.06); setTimeout(() => tone(1800, 600, 0.12, \'triangle\', 0.06), 70); }',
        '      if (type === T.DEATH) {\n'
        '        A.death = { t0: S.clock, x, y, charId: a ? a.charId : \'balanced\', facing: a ? a.facing : 1, items: a ? a.items : [] };\n'
        '        A.revive = null; A.shatter = null;\n'
        '        tone(720, 140, 0.32, \'square\', 0.08); later(() => tone(180, 70, 0.18, \'sine\', 0.12), 330);\n'
        '        later(() => xs(\'revive_chip_drop\'), 200);\n'
        '        api.addFloatText(x, y - 40, \'啊——我挂了！\', \'#f87171\', 16);\n'
        '        api.shake(6);\n'
        '      } else if (type === T.REVIVE) {\n'
        '        A.revive = { t0: S.clock, x, y }; A.death = null; A.shatter = null;\n'
        '        S.beam = S.clock;\n'
        '        if (!xs(\'revive_pillar\')) tone(1400, 180, 0.55, \'sawtooth\', 0.06);\n'
        '        later(() => {\n'
        '          if (!xs(\'revive_land_plop\')) tone(110, 45, 0.22, \'square\', 0.14); api.shake(10);\n'
        '          api.addFloatText(x, y - 30, \'噗！\', \'#fde68a\', 22);\n'
        '          for (let i = 0; i < 6; i++) { const an = rand(Math.PI, Math.PI * 2), sp = rand(60, 140); api.pushFx(\'debris\', { x, y: y + 12, vx: Math.cos(an) * sp, vy: Math.sin(an) * sp * 0.4, z: 6, vz: rand(120, 210), r: rand(3, 5), color: \'#5c4b40\', life: 0.9, maxLife: 0.9 }); }\n'
        '        }, 420);\n'
        '        later(() => api.addFloatText(x, y - 60, \'拔……拔不出来！\', \'#fde047\', 15), 700);\n'
        '        later(() => { if (!xs(\'revive_bounce\')) tone(300, 900, 0.18, \'triangle\', 0.09); }, 1250);\n'
        '        later(() => xs(\'revive_gold_on\'), Math.round(CFG.REVIVE_ANIM * 1000));\n'
        '        api.addFloatText(CFG.LOGO_X, CFG.LOGO_Y - 120, \'土豆显灵！\', \'#fde047\', 24);\n'
        '      } else if (type === T.GOLD_END) {\n'
        '        A.shatter = { t0: S.clock };\n'
        '        for (let i = 0; i < 9; i++) {\n'
        '          const ang = rand(0, Math.PI * 2), sp = rand(70, 170);\n'
        '          api.pushFx(\'debris\', { x: x + rand(-12, 12), y: y + rand(-24, 10), vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp, z: 14, vz: rand(110, 200), r: rand(3, 5.5), color: i % 3 ? \'#fbbf24\' : \'#fff7c2\', life: 1.1, maxLife: 1.1 });\n'
        '        }\n'
        '        api.addFloatText(x, y - 52, \'咔嚓！金身到期～\', \'#fde047\', 15);\n'
        '        if (!xs(\'revive_gold_peel\')) { tone(2400, 900, 0.09, \'square\', 0.06); later(() => tone(1800, 600, 0.12, \'triangle\', 0.06), 70); }',
        'revive_tracked_timers',
    )
    # 注入 timers + later 工具到 emit/playEvent 附近
    txt = replace_once(
        txt,
        '      const [, type, s, x, y] = e;',
        '      if (!S._timers) S._timers = new Set();\n'
        '      const later = (fn, ms) => { const h = setTimeout(() => { S._timers.delete(h); try { fn(); } catch (err) {} }, ms); S._timers.add(h); return h; };\n'
        '      const [, type, s, x, y] = e;',
        'revive_later_helper',
    )
    # [PHYS-17] 携带芯片掉落夹紧边界
    txt = replace_once(
        txt,
        '      for (const c of S.chips) if (c.carrier === s) { c.carrier = -1; c.x = x + rand(-20, 20); c.y = y + rand(-10, 20); c.born = S.clock; emit(T.DROP, s, c.x, c.y); }',
        '      for (const c of S.chips) if (c.carrier === s) { c.carrier = -1; c.x = clamp(x + rand(-20, 20), -api.HALF_ARENA + 30, api.HALF_ARENA - 30); c.y = clamp(y + rand(-10, 20), -api.HALF_ARENA + 30, api.HALF_ARENA - 30); c.born = S.clock; emit(T.DROP, s, c.x, c.y); } // [AUDITFIX] PHYS-17',
        'revive_chip_clamp',
    )
    # [PHYS-14] 祈祷圈归一化椭圆判定对齐视觉椭圆（revive.js:505 中心 LOGO_Y+10，半轴 ratio 0.72）
    txt = replace_once(
        txt,
        '        const inZone = Math.hypot(a.x - CFG.LOGO_X, a.y - CFG.LOGO_Y) < CFG.PRAY_R;',
        '        const _pdx = (a.x - CFG.LOGO_X) / CFG.PRAY_R, _pdy = (a.y - (CFG.LOGO_Y + 10)) / (CFG.PRAY_R * 0.72);\n'
        '        const inZone = (_pdx * _pdx + _pdy * _pdy) <= 1; // [AUDITFIX] PHYS-14 椭圆祈祷圈精准对齐视觉',
        'revive_pray_ellipse',
    )
    # [COMBAT-02][FLOW-04] onWaveStart 彻底复位金身/冷却/大祭司；reset() 清 timers/seq/SX/停音；!coop() 停音
    txt = replace_once(
        txt,
        '    function onWaveStart() {\n'
        '      // 新一波：沿用原有「波开始队友半血复活」，清空芯片和倒地状态\n'
        '      S.chips = [];\n'
        '      for (const k of Object.keys(S.slots)) { const st = S.slots[k]; st.down = 0; st.pray = 0; st.pr = 0; st.rev = 0; }\n'
        '      for (const k of Object.keys(S.anims)) { S.anims[k].death = null; }\n'
        '    }\n'
        '\n'
        '    function reset() {\n'
        '      S.slots = {}; S.chips = []; S.anims = {}; S.events = []; S.lastSeen = -1; S.beam = -99; S.chantShown = {};\n'
        '      S.priest = { on: 0, ch: 0, chantAcc: 0, onAt: -99, offAt: -99 };\n'
        '    }',
        '    function clearTimers() {\n'
        '      if (S._timers) { S._timers.forEach(h => clearTimeout(h)); S._timers.clear(); }\n'
        '    }\n'
        '    function stopAudioNow() {\n'
        '      SX.on = 0; SX.chantDelay = 0; SX.kow = 0.55;\n'
        '      try { if (G.PotatoSfxExtra) G.PotatoSfxExtra.stop(\'rv_chant\', 60); } catch (e) {}\n'
        '    }\n'
        '    function onWaveStart() { // [AUDITFIX] COMBAT-02/FLOW-04 清全量倒地/金身/冷却/大祭司（onAt/offAt=-99 防单人 clock=0 永久 morph=1）\n'
        '      clearTimers();\n'
        '      S.chips = [];\n'
        '      for (const k of Object.keys(S.slots)) {\n'
        '        const st = S.slots[k];\n'
        '        st.down = 0; st.pray = 0; st.pr = 0; st.rev = 0; st.gold = 0; st.cool = 0; st.lastHp = null;\n'
        '      }\n'
        '      for (const k of Object.keys(S.anims)) { S.anims[k].death = null; S.anims[k].revive = null; S.anims[k].shatter = null; }\n'
        '      S.priest.on = 0; S.priest.onAt = -99; S.priest.offAt = -99;\n'
        '      stopAudioNow();\n'
        '    }\n'
        '\n'
        '    function reset() { // [AUDITFIX] FLOW-04 清计时器/seq/音频彻底复位\n'
        '      clearTimers();\n'
        '      S.slots = {}; S.chips = []; S.anims = {}; S.events = []; S.seq = 0; S.lastSeen = -1; S.beam = -99; S.chantShown = {};\n'
        '      S.priest = { on: 0, ch: 0, chantAcc: 0, onAt: -99, offAt: -99 };\n'
        '      stopAudioNow();\n'
        '    }',
        'revive_wave_and_reset',
    )
    txt = replace_once(
        txt,
        '    function update(dt) {\n'
        '      if (!coop()) return;',
        '    function update(dt) {\n'
        '      if (!coop()) { if (SX.on) stopAudioNow(); return; } // [AUDITFIX] FLOW-04 兜底停音',
        'revive_update_noncoop_stop',
    )
    # [COOP-06] snap 事件仅保近 1.5s 减少冗余载荷
    txt = replace_once(
        txt,
        '        e: S.events.slice(),',
        '        e: S.events.slice(-6), // [AUDITFIX] COOP-06 限宽省流量',
        'revive_snap_events_trim',
    )
    # [FLOW-04] mumble 定时器纳入追踪
    txt = replace_once(
        txt,
        '      for (let i = 0; i < 4; i++) setTimeout(() => tone(rand(260, 520), rand(200, 480), 0.07, \'square\', 0.035), i * 85);',
        '      if (!S._timers) S._timers = new Set();\n'
        '      for (let i = 0; i < 4; i++) { const h = setTimeout(() => { S._timers.delete(h); if (coop() && api.getState() === \'playing\') tone(rand(260, 520), rand(200, 480), 0.07, \'square\', 0.035); }, i * 85); S._timers.add(h); } // [AUDITFIX]',
        'revive_mumble_tracked',
    )
    # [REND-06] drawScreen 乘以 CAM1.zoom()
    txt = replace_once(
        txt,
        '      const toScreen = (x, y) => [w / 2 + x - cam.x, h / 2 + y - cam.y];',
        '      const _z = (G.__pixi1 && G.__pixi1.CAM1 && typeof G.__pixi1.CAM1.zoom === \'function\') ? G.__pixi1.CAM1.zoom() : 1;\n'
        '      const toScreen = (x, y) => [w / 2 + (x - cam.x) * _z, h / 2 + (y - cam.y) * _z]; // [AUDITFIX] REND-06',
        'revive_drawscreen_zoom',
    )
    # [COOP-01] 导出 checkAllDown 与 dropChipsOf(slot) 供掉线清理调用
    txt = replace_once(
        txt,
        '      onDown, onHostDown, isDown, frozen, enemyTarget, botGoal,',
        '      onDown, onHostDown, checkAllDown, isDown, frozen, enemyTarget, botGoal,',
        'revive_export_checkalldown',
    )
    return txt


def patch_anim_upgrade_js(txt: str) -> str:
    # [FLOW-10] 暴露 reset() 清零跨局状态
    txt = replace_once(
        txt,
        '    bind: function (ctx) {',
        '    reset: function () { // [AUDITFIX] FLOW-10 跨局/开波彻底复位\n'
        '      this._shakeMag = 0; this._shakeTime = 0; this._shakeDur = 0; this._shakeAng = 0;\n'
        '      this._slSeen = 0; this._clientSlSeen = 0; this._prevBulletSig = \'\';\n'
        '      this._levelBurstT = 0; this._crateBurstT = 0;\n'
        '    },\n'
        '    bind: function (ctx) {',
        'animupgrade_reset',
    )
    # [REND-12] S3 新增 6 角色结算画面兜底立绘绘制
    txt = replace_once(
        txt,
        '      if (window.PotatoGameRig && PotatoGameRig.draw) {\n'
        '        try { PotatoGameRig.draw(ctx, charId, 0, 0, st, { size: 92 }); } catch (e) {}\n'
        '      }',
        '      var _drewRig = false;\n'
        '      if (window.PotatoGameRig && PotatoGameRig.draw) {\n'
        '        try { _drewRig = !!PotatoGameRig.draw(ctx, charId, 0, 0, st, { size: 92 }); } catch (e) {}\n'
        '      }\n'
        '      if (!_drewRig) { // [AUDITFIX] REND-12 S3 新增角色结算立绘兜底\n'
        '        var _hImgs = window.__handDrawnImgs;\n'
        '        var _im = _hImgs && (_hImgs[\'hero_\' + charId] || _hImgs.hero_balanced);\n'
        '        if (_im && _im.complete && _im.naturalWidth > 0) {\n'
        '          ctx.drawImage(_im, -46, -46, 92, 92);\n'
        '        }\n'
        '      }',
        'animupgrade_end_portrait_fallback',
    )
    return txt


def patch_skills_fx_js(txt: str) -> str:
    # [REND-14] drawWorld save/restore 状态隔离；[COMBAT-06] 刀光弧度对齐 ±1.12rad 扇区
    txt = replace_once(
        txt,
        '        if (ev.which === 0) { ev.a0 = ev.angle - 1.0; ev.sweep = 2.0; }',
        '        if (ev.which === 0) { ev.a0 = ev.angle - 1.12; ev.sweep = 2.24; } // [AUDITFIX] 对齐近战扇区 ±1.12rad',
        'skillsfx_slash_arc_align',
    )
    txt = replace_once(
        txt,
        '    drawWorld(ctx, game) {\n'
        '      if (!game) return;\n'
        '      const evs = this.events;',
        '    drawWorld(ctx, game) {\n'
        '      if (!game) return;\n'
        '      ctx.save();\n'
        '      try {\n'
        '      const evs = this.events;',
        'skillsfx_save_start',
    )
    txt = replace_once(
        txt,
        '      if (p && (p.chargeP || 0) > 0.05) this.drawChargeGlow(ctx, p);\n'
        '    },',
        '      if (p && (p.chargeP || 0) > 0.05) this.drawChargeGlow(ctx, p);\n'
        '      } finally { ctx.restore(); } // [AUDITFIX] REND-14\n'
        '    },',
        'skillsfx_restore_end',
    )
    return txt


def patch_potato_npc_js(txt: str) -> str:
    # [PHYS-07] 粒子阻尼帧率无关
    txt = replace_once(
        txt,
        '      if (f.kind === \'puff\') { f.vx *= 0.92; f.vy *= 0.92; }',
        '      if (f.kind === \'puff\') { const _dp = Math.pow(0.92, dt * 60); f.vx *= _dp; f.vy *= _dp; } // [AUDITFIX] PHYS-07',
        'npc_puff_damp',
    )
    return txt


# ==============================================================================
# 二、index.html 全量最小侵入精确单次锚点修补
# ==============================================================================
def patch_index_html(txt: str, notes_data: dict) -> str:
    # 1. 加载 auditfix/auditfix-core.js
    txt = replace_once(
        txt,
        '<script src="mobperf/mobperf-core.js?v=mb1"></script><!-- [MOBPERF] -->',
        '<script src="mobperf/mobperf-core.js?v=mb1"></script><!-- [MOBPERF] -->\n'
        '<script src="auditfix/auditfix-core.js?v=af1"></script><!-- [AUDITFIX] -->',
        'script_auditfix_core',
    )

    # 2. [REND-07] 横屏吸血按钮避开疾冲键
    txt = replace_once(
        txt,
        '  @media (min-width: 640px) and (max-height: 520px) {   /* 手机横屏：武器栏居中、按钮在右下角，避开左右刘海 */\n'
        '    #combatWeaponBar { bottom: max(10px, calc(var(--sab) + 4px)); }\n'
        '    #dashBtn, #dashBtn.coop-lift { width: 66px; height: 66px; right: max(18px, calc(var(--sar) + 12px)); bottom: max(14px, calc(var(--sab) + 8px)); }\n'
        '  }',
        '  @media (min-width: 640px) and (max-height: 520px) {   /* 手机横屏：武器栏居中、按钮在右下角，避开左右刘海 [AUDITFIX] REND-07 */\n'
        '    #combatWeaponBar { bottom: max(10px, calc(var(--sab) + 4px)); }\n'
        '    #dashBtn, #dashBtn.coop-lift { width: 66px; height: 66px; right: max(18px, calc(var(--sar) + 12px)); bottom: max(14px, calc(var(--sab) + 8px)); }\n'
        '    body #vampDrainBtn { right: calc(max(18px, calc(var(--sar) + 12px)) + 78px); bottom: max(14px, calc(var(--sab) + 8px)); }\n'
        '  }',
        'css_landscape_vamp_btn',
    )

    # 3. [REND-01] 手机横屏商店（640x360 / 844x390）允许纵向滚动、为顶部徽章保留 19px padding-top 防压字、footer 常驻 sticky
    txt = replace_once(
        txt,
        '@media (min-width: 1100px) and (min-height: 700px) {\n'
        '  html.shop2 #shopOverlay .screen-card { max-width: 880px; }\n'
        '}\n'
        '\n'
        '</style>',
        '@media (min-width: 1100px) and (min-height: 700px) {\n'
        '  html.shop2 #shopOverlay .screen-card { max-width: 880px; }\n'
        '}\n'
        '@media (max-height: 500px) and (min-width: 560px) { /* [AUDITFIX] REND-01 手机横屏商店可滚且顶部徽章零压字、底部按钮常驻可点 */\n'
        '  html.shop2 #shopOverlay .screen-card { max-height: 94dvh !important; overflow-y: auto !important; -webkit-overflow-scrolling: touch; padding: 8px 10px 6px !important; }\n'
        '  html.shop2 #shopOverlay .shop-grid { grid-template-columns: repeat(4, 1fr) !important; gap: 6px !important; margin-bottom: 6px !important; overflow: visible !important; }\n'
        '  html.shop2 #shopGrid .shop-item { min-height: 124px !important; padding: 19px 6px 6px !important; gap: 3px !important; }\n'
        '  html.shop2 #shopGrid .shop-desc { font-size: 10px !important; line-height: 1.25 !important; -webkit-line-clamp: 2 !important; }\n'
        '  html.shop2 #shopOverlay .shop-footer { position: sticky !important; bottom: 0 !important; z-index: 5 !important; background: rgba(24, 18, 14, 0.96); padding: 6px 0 4px !important; margin-top: 4px !important; }\n'
        '}\n'
        '\n'
        '</style>',
        'css_landscape_shop_scroll',
    )

    # 4. [REND-07] 加速胶囊与辅助徽章避让顶部 HUD，零重叠
    txt = replace_once(
        txt,
        '#m7aSpdPill {\n'
        '  position: fixed; right: 12px; top: 56px; z-index: 15; display: none;',
        '#m7aSpdPill {\n'
        '  position: fixed; right: 12px; top: calc(env(safe-area-inset-top, 0px) + 82px); z-index: 15; display: none; /* [AUDITFIX] REND-07 */',
        'css_spd_pill_pos',
    )
    txt = replace_once(
        txt,
        '#m8AssistBadge {\n'
        '  position: fixed; left: 50%; top: 44px; transform: translateX(-50%); z-index: 16;',
        '#m8AssistBadge {\n'
        '  position: fixed; left: 50%; top: calc(env(safe-area-inset-top, 0px) + 66px); transform: translateX(-50%); z-index: 16; /* [AUDITFIX] REND-07 */',
        'css_assist_badge_pos',
    )

    # 5. [PERF-02] TITLEFX waitClear 1.2s 超时兜底 + removeNow 释画布与图集引用
    txt = replace_once(
        txt,
        '    function removeNow() {\n'
        '      document.removeEventListener(\'pointerup\', trackUp, true);\n'
        '      document.removeEventListener(\'pointercancel\', trackUp, true);\n'
        '      kinds.forEach(function (k) { document.removeEventListener(k, swallow, true); });\n'
        '      cancelAnimationFrame(raf); window.removeEventListener(\'resize\', size);\n'
        '      if (root.parentNode) root.parentNode.removeChild(root);\n'
        '      I.state = \'done\'; mark(\'introEnd\');\n'
        '      try { window.dispatchEvent(new Event(\'tfxintrodone\')); } catch (e) {}\n'
        '    }\n'
        '    setTimeout(function waitClear() {\n'
        '      if (fingers > 0) { setTimeout(waitClear, 40); return; }\n'
        '      setTimeout(removeNow, 50);\n'
        '    }, fade * 1000 + 30);',
        '    function removeNow() {\n'
        '      document.removeEventListener(\'pointerup\', trackUp, true);\n'
        '      document.removeEventListener(\'pointercancel\', trackUp, true);\n'
        '      kinds.forEach(function (k) { document.removeEventListener(k, swallow, true); });\n'
        '      cancelAnimationFrame(raf); window.removeEventListener(\'resize\', size);\n'
        '      try { if (cv) { cv.width = 0; cv.height = 0; } if (I._oc) { I._oc.width = 0; I._oc.height = 0; I._oc = null; } for (var ik in IMG) delete IMG[ik]; } catch (e) {} // [AUDITFIX] PERF-02 释显存\n'
        '      if (root.parentNode) root.parentNode.removeChild(root);\n'
        '      I.state = \'done\'; mark(\'introEnd\');\n'
        '      try { window.dispatchEvent(new Event(\'tfxintrodone\')); } catch (e) {}\n'
        '    }\n'
        '    var deadline = now() + fade * 1000 + 1200; // [AUDITFIX] PERF-02 丢 pointerup 1.2s 超时强制解除\n'
        '    setTimeout(function waitClear() {\n'
        '      if (fingers > 0 && now() < deadline) { setTimeout(waitClear, 40); return; }\n'
        '      fingers = 0;\n'
        '      setTimeout(removeNow, 50);\n'
        '    }, fade * 1000 + 30);',
        'titlefx_deadline_free',
    )

    # 6. [PERF-09] PERF3.allocFloat 重置全字段 + 递增 _poolGen 防止复用飘字跨怪串字
    txt = replace_once(
        txt,
        '    function allocFloat(x, y, text, color, size, icon) {\n'
        '      let o = (on && POOLS.floatTexts.length) ? POOLS.floatTexts.pop() : null;\n'
        '      if (o) { st.poolReused++; } else { o = {}; st.poolAlloc++; }\n'
        '      o.x = x; o.y = y; o.text = text; o.color = color; o.size = size; o.icon = icon;\n'
        '      o.life = 0.65; o.maxLife = 0.65; o.vy = -48; o._v2g = 0; o._v2h = null; o._f1s = 0;\n'
        '      return o;\n'
        '    }',
        '    let _floatGen = 0;\n'
        '    function allocFloat(x, y, text, color, size, icon) { // [AUDITFIX] PERF-09 重置全字段 + _poolGen\n'
        '      let o = (on && POOLS.floatTexts.length) ? POOLS.floatTexts.pop() : null;\n'
        '      if (o) { st.poolReused++; } else { o = {}; st.poolAlloc++; }\n'
        '      o.x = x; o.y = y; o.text = text; o.color = color; o.size = size; o.icon = icon;\n'
        '      o.life = 0.65; o.maxLife = 0.65; o.vx = 0; o.vy = -48; o.g = 0;\n'
        '      o.feel = 0; o.tilt = 0; o._auInit = false; o._auPop = 0; o._v2g = 0; o._v2h = null; o._f1s = 0;\n'
        '      o._poolGen = ++_floatGen;\n'
        '      return o;\n'
        '    }',
        'perf3_alloc_float_reset',
    )
    # [PERF-14] PERF3 缓存 prefers-reduced-motion 并导出 isReduceMotionCached，同步接入 PERF1
    txt = replace_once(
        txt,
        '    function isReduceMotionCached() {\n'
        '      if (rmCache === null) {\n'
        '        try { rmCache = localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\'; } catch (e) { rmCache = false; }\n'
        '      }\n'
        '      return rmCache;\n'
        '    }',
        '    let _rmMql = null;\n'
        '    function isReduceMotionCached() { // [AUDITFIX] PERF-14 同时缓存 localStorage 与 matchMedia\n'
        '      if (rmCache === null) {\n'
        '        let v = false;\n'
        '        try { v = localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\'; } catch (e) {}\n'
        '        if (!v && typeof window !== \'undefined\' && window.matchMedia) {\n'
        '          try {\n'
        '            if (!_rmMql) {\n'
        '              _rmMql = window.matchMedia(\'(prefers-reduced-motion: reduce)\');\n'
        '              if (_rmMql && _rmMql.addEventListener) _rmMql.addEventListener(\'change\', () => { rmCache = null; });\n'
        '            }\n'
        '            if (_rmMql && _rmMql.matches) v = true;\n'
        '          } catch (e) {}\n'
        '        }\n'
        '        rmCache = v;\n'
        '      }\n'
        '      return rmCache;\n'
        '    }',
        'perf3_rm_cache_mql',
    )
    txt = replace_once(
        txt,
        '      toggleFpsHud, toggleFpsCap, syncUi, bindUi, invalidateRmCache',
        '      toggleFpsHud, toggleFpsCap, syncUi, bindUi, invalidateRmCache, isReduceMotionCached',
        'perf3_export_rm_cached',
    )
    txt = replace_once(
        txt,
        '    function isLowQuality() {\n'
        '      try { return (g(\'vfxq\') || localStorage.getItem(\'tudou_vfx_quality_v1\')) === \'low\'; } catch (e) { return false; }\n'
        '    }\n'
        '    function isReduceMotion() {\n'
        '      try {\n'
        '        if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true;\n'
        '        if (window.matchMedia && window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches) return true;\n'
        '      } catch (e) {}\n'
        '      return false;\n'
        '    }',
        '    function isLowQuality() {\n'
        '      try { return (g(\'vfxq\') || localStorage.getItem(\'tudou_vfx_quality_v1\')) === \'low\'; } catch (e) { return false; }\n'
        '    }\n'
        '    function isReduceMotion() { // [AUDITFIX] PERF-14 复用 PERF3 缓存\n'
        '      if (typeof PERF3 !== \'undefined\' && PERF3.isReduceMotionCached) return PERF3.isReduceMotionCached();\n'
        '      try {\n'
        '        if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true;\n'
        '        if (window.matchMedia && window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches) return true;\n'
        '      } catch (e) {}\n'
        '      return false;\n'
        '    }',
        'perf1_rm_use_perf3',
    )

    # 7. [REND-04] PERF1.resyncDpr() + 修正 idx < 0 升档死锁
    txt = replace_once(
        txt,
        '      setDpr(val) {\n'
        '        const v = Math.max(0.75, Math.min(2, Math.round(val * 100) / 100));\n'
        '        if (Math.abs(v - curDpr) < 0.01) return false;\n'
        '        curDpr = v; P.st.dpr = v;\n'
        '        if (onDprCb) try { onDprCb(v); } catch (e) {}\n'
        '        return true;\n'
        '      },',
        '      setDpr(val) {\n'
        '        const v = Math.max(0.75, Math.min(2, Math.round(val * 100) / 100));\n'
        '        if (Math.abs(v - curDpr) < 0.01) return false;\n'
        '        curDpr = v; P.st.dpr = v;\n'
        '        if (onDprCb) try { onDprCb(v); } catch (e) {}\n'
        '        return true;\n'
        '      },\n'
        '      resyncDpr() { // [AUDITFIX] REND-04 切换 WebGL/2D 或转屏时按当前预算重算 DPR\n'
        '        if (!P.on || P.dprLocked) return false;\n'
        '        const cap = nativeCap();\n'
        '        if (Math.abs(cap - curDpr) < 0.02) return false;\n'
        '        curDpr = cap; P.st.dpr = cap;\n'
        '        if (onDprCb) try { onDprCb(cap); } catch (e) {}\n'
        '        return true;\n'
        '      },',
        'perf1_resync_dpr',
    )
    txt = replace_once(
        txt,
        '              let idx = steps.findIndex(s => Math.abs(s - curDpr) < 0.03);\n'
        '              if (idx < 0) idx = 0;',
        '              let idx = steps.findIndex(s => Math.abs(s - curDpr) < 0.03);\n'
        '              if (idx < 0) { // [AUDITFIX] REND-04 低于最低步进时落位末尾允许升档\n'
        '                idx = steps.findIndex(s => s <= curDpr);\n'
        '                if (idx < 0) idx = steps.length - 1;\n'
        '              }',
        'perf1_dpr_idx_fix',
    )

    # 8. [PERF-03][REND-04] PIXI1.fallback 完整销毁释放显存 + resyncDpr；bootGl 就绪后 resyncDpr
    txt = replace_once(
        txt,
        '    function fallback(reason, toastIt) {\n'
        '      if (glFellBack) return;\n'
        '      glReady = false;\n'
        '      glFellBack = true;\n'
        '      st.glReady = false;\n'
        '      st.fellBack = true;\n'
        '      st.fallbackReason = String(reason || \'unknown\');\n'
        '      applyCanvasMode(false);\n'
        '      if (toastIt) {\n'
        '        try { showToast(\'图形加速已切换为兼容模式\'); } catch (e) {}\n'
        '      }\n'
        '    }',
        '    function fallback(reason, toastIt) {\n'
        '      if (glFellBack) return;\n'
        '      glReady = false;\n'
        '      glFellBack = true;\n'
        '      st.glReady = false;\n'
        '      st.fellBack = true;\n'
        '      st.fallbackReason = String(reason || \'unknown\');\n'
        '      applyCanvasMode(false);\n'
        '      // [AUDITFIX] PERF-03 完整释放 WebGL 上下文与全部纹理显存（含 addPool 与 ENEMYANIM 序列帧纹理）\n'
        '      try {\n'
        '        try { if (typeof GFXM4 !== \'undefined\' && GFXM4.ENEMYANIM && GFXM4.ENEMYANIM.clearPixi) GFXM4.ENEMYANIM.clearPixi(); } catch (e) {}\n'
        '        if (arenaBaseTex && arenaBaseTex.destroy) arenaBaseTex.destroy(true);\n'
        '        arenaBaseTex = null; arenaSrcRef = null; arenaDecTag = -1;\n'
        '        for (const k in dynTexCache) { try { if (dynTexCache[k] && dynTexCache[k].destroy) dynTexCache[k].destroy(true); } catch (e) {} delete dynTexCache[k]; }\n'
        '        if (atlasTextures) { for (const k in atlasTextures) { try { if (atlasTextures[k] && atlasTextures[k].destroy) atlasTextures[k].destroy(true); } catch (e) {} } atlasTextures = null; }\n'
        '        if (pool) pool.length = 0; poolUsed = 0;\n'
        '        if (typeof addPool !== \'undefined\' && addPool) addPool.length = 0;\n'
        '        if (typeof addUsed !== \'undefined\') addUsed = 0;\n'
        '        if (app) {\n'
        '          try { const gl = app.renderer && app.renderer.gl; const lc = gl && gl.getExtension(\'WEBGL_lose_context\'); if (lc) lc.loseContext(); } catch (e) {}\n'
        '          try { app.destroy(false, { children: true, texture: true, textureSource: true }); } catch (e) {}\n'
        '          app = null;\n'
        '        }\n'
        '        if (glCanvas) { glCanvas.width = 0; glCanvas.height = 0; if (glCanvas.parentNode) glCanvas.parentNode.removeChild(glCanvas); glCanvas = null; }\n'
        '      } catch (e) {}\n'
        '      try { if (typeof PERF1 !== \'undefined\' && PERF1.resyncDpr) PERF1.resyncDpr(); resizeCanvas(); } catch (e) {} // [AUDITFIX] REND-04\n'
        '      if (toastIt) {\n'
        '        try { showToast(\'图形加速已切换为兼容模式\'); } catch (e) {}\n'
        '      }\n'
        '    }',
        'pixi1_fallback_destroy',
    )
    txt = replace_once(
        txt,
        '        if (!glFellBack) {\n'
        '          glReady = true;\n'
        '          st.glReady = true;\n'
        '          applyCanvasMode(true);\n'
        '          try { resizeCanvas(); } catch (e) {}\n'
        '        }',
        '        if (!glFellBack) {\n'
        '          glReady = true;\n'
        '          st.glReady = true;\n'
        '          applyCanvasMode(true);\n'
        '          try { if (typeof PERF1 !== \'undefined\' && PERF1.resyncDpr) PERF1.resyncDpr(); resizeCanvas(); } catch (e) {} // [AUDITFIX] REND-04\n'
        '        }',
        'pixi1_bootgl_resync_dpr',
    )

    # 9. [REND-08] WebGL 怪物序列帧 1.28 补偿与 2D 同尺寸；[REND-09] 爆炸留 2D 顶层不被 Boss 盖住
    txt = replace_once(
        txt,
        '            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;\n'
        '            if (!tx) tx = getTex(flashWhite ? (\'en_\' + en.kind + \'__w\') : (\'en_\' + en.kind), imgs) || getTex(\'en_\' + en.kind, imgs);\n'
        '            const tint = fuseFlash ? 0xffe678 : ((_hp && _hp.flash && _hp.crit) ? 0xfff3b0 : 0xffffff);\n'
        '            const _hx = _hp ? _hp.ox : 0, _hy = _hp ? _hp.oy : 0, _hrot = _hp ? _hp.rot : 0;\n'
        '            putSprite(tx, en.x + _hx, en.y - hop + spY + _hy, sz * sqX, sz * sqY, Math.sin(phase) * 0.09 + _hrot, 1, tint, faceLeft);',
        '            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;\n'
        '            const _isSeqTex = !!tx; // [AUDITFIX] REND-08 序列帧带留白，乘 1.28 与 2D 等大\n'
        '            if (!tx) tx = getTex(flashWhite ? (\'en_\' + en.kind + \'__w\') : (\'en_\' + en.kind), imgs) || getTex(\'en_\' + en.kind, imgs);\n'
        '            const tint = fuseFlash ? 0xffe678 : ((_hp && _hp.flash && _hp.crit) ? 0xfff3b0 : 0xffffff);\n'
        '            const _hx = _hp ? _hp.ox : 0, _hy = _hp ? _hp.oy : 0, _hrot = _hp ? _hp.rot : 0;\n'
        '            const _szOut = _isSeqTex ? sz * 1.28 : sz;\n'
        '            putSprite(tx, en.x + _hx, en.y - hop + spY + _hy, _szOut * sqX, _szOut * sqY, Math.sin(phase) * 0.09 + _hrot, 1, tint, faceLeft);',
        'pixi1_enemy_seq_scale',
    )
    txt = replace_once(
        txt,
        '        const exps = gObj.explosions || [];\n'
        '        for (let i = 0; i < exps.length; i++) {',
        '        const exps = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? [] : (gObj.explosions || []); // [AUDITFIX] REND-09 爆炸留在 2D 顶层不被 Boss 遮挡\n'
        '        for (let i = 0; i < exps.length; i++) {',
        'pixi1_skip_gl_explosions',
    )

    # 10. [REND-09] EBTOP.drawClient 优先用插值坐标
    txt = replace_once(
        txt,
        '      for (let i = 0; i < ps.length; i++) {\n'
        '        const pl = ps[i];\n'
        '        if (!pl) continue;\n'
        '        setBuf(pBuf, pLen++, pl[2], pl[3], PLAYER_R2);\n'
        '      }\n'
        '\n'
        '      let eLen = 0;\n'
        '      const es = sn.e || [];\n'
        '      if (pixiObj && pixiObj.isTopEnemyKind) {\n'
        '        for (let i = 0; i < es.length; i++) {\n'
        '          const en = es[i];\n'
        '          if (!en || !pixiObj.isTopEnemyKind(en[1])) continue;\n'
        '          const rad = (en[4] || 32) + 28;\n'
        '          setBuf(eBuf, eLen++, en[2], en[3], rad * rad);\n'
        '        }\n'
        '      }',
        '      const _ipMap = (typeof net !== \'undefined\' && net && net.interpPlayers) ? net.interpPlayers : null;\n'
        '      for (let i = 0; i < ps.length; i++) {\n'
        '        const pl = ps[i];\n'
        '        if (!pl) continue;\n'
        '        const ip = _ipMap && _ipMap[pl[0]];\n'
        '        setBuf(pBuf, pLen++, ip ? ip.rx : pl[2], ip ? ip.ry : pl[3], PLAYER_R2); // [AUDITFIX] REND-09\n'
        '      }\n'
        '\n'
        '      let eLen = 0;\n'
        '      const es = sn.e || [];\n'
        '      const _ieMap = (typeof net !== \'undefined\' && net && net.interpEnemies) ? net.interpEnemies : null;\n'
        '      if (pixiObj && pixiObj.isTopEnemyKind) {\n'
        '        for (let i = 0; i < es.length; i++) {\n'
        '          const en = es[i];\n'
        '          if (!en || !pixiObj.isTopEnemyKind(en[1])) continue;\n'
        '          const ie = _ieMap && _ieMap[en[0]];\n'
        '          const rad = (en[4] || 32) + 28;\n'
        '          setBuf(eBuf, eLen++, ie ? ie.rx : en[2], ie ? ie.ry : en[3], rad * rad); // [AUDITFIX] REND-09\n'
        '        }\n'
        '      }',
        'ebtop_client_interp_coords',
    )

    # 11. [PERF-14][FLOW-10] GFXM4：提 buildPixiGrid 到顶层、ENEMYANIM/FEEL2 reset()、isReduceMotion 与 HITFX.calm 走缓存
    txt = replace_once(
        txt,
        '    const VIB_KEY = \'tudou_vib_v1\';\n'
        '\n'
        '    function isReduceMotion() {\n'
        '      try {\n'
        '        if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true;\n'
        '        if (window.matchMedia && window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches) return true;\n'
        '      } catch (e) {}\n'
        '      return false;\n'
        '    }',
        '    const VIB_KEY = \'tudou_vib_v1\';\n'
        '\n'
        '    function isReduceMotion() { // [AUDITFIX] PERF-14 复用 PERF3 缓存\n'
        '      if (typeof PERF3 !== \'undefined\' && PERF3.isReduceMotionCached) return PERF3.isReduceMotionCached();\n'
        '      try {\n'
        '        if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true;\n'
        '        if (window.matchMedia && window.matchMedia(\'(prefers-reduced-motion: reduce)\').matches) return true;\n'
        '      } catch (e) {}\n'
        '      return false;\n'
        '    }',
        'gfxm4_reduce_motion_cache',
    )
    txt = replace_once(
        txt,
        '      try { if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true; } catch (e) {}\n'
        '      try { return !!(window.matchMedia && matchMedia(\'(prefers-reduced-motion: reduce)\').matches); } catch (e) { return false; }',
        '      if (typeof PERF3 !== \'undefined\' && PERF3.isReduceMotionCached) return PERF3.isReduceMotionCached(); // [AUDITFIX] PERF-14\n'
        '      try { if (localStorage.getItem(\'tudou_agent_reduce_motion\') === \'1\') return true; } catch (e) {}\n'
        '      try { return !!(window.matchMedia && matchMedia(\'(prefers-reduced-motion: reduce)\').matches); } catch (e) { return false; }',
        'hitfx_calm_reduce_motion_cache',
    )
    txt = replace_once(
        txt,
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
        '        if (!rec.pixiFrames) rec.pixiFrames = buildGrid(rec.img);',
        '        if (flashWhite) { // [HITPERF][AUDITFIX] PERF-14 避免每帧建闭包\n'
        '          if (!rec.whiteImg) rec.whiteImg = HITPERF.bakeWhiteSheet(rec.img);\n'
        '          if (!rec.whiteImg) return null;\n'
        '          if (!rec.pixiWhiteFrames) rec.pixiWhiteFrames = _buildPixiGrid(rec, rec.whiteImg);\n'
        '          const wtx = rec.pixiWhiteFrames[fi.row + \'_\' + fi.col];\n'
        '          if (wtx) { eSt.drawsGl++; HITPERF.st.whiteGlDraws++; }\n'
        '          return wtx || null;\n'
        '        }\n'
        '        if (!rec.pixiFrames) rec.pixiFrames = _buildPixiGrid(rec, rec.img);',
        'gfxm4_hoist_buildgrid_call',
    )
    txt = replace_once(
        txt,
        '      getPixiTex(en, t, flashWhite) {',
        '      reset() { deathAnims.length = 0; }, // [AUDITFIX] FLOW-10\n'
        '      clearPixi() { // [AUDITFIX] PERF-03 WebGL 回退释放所有序列帧纹理显存\n'
        '        for (const k in sheets) {\n'
        '          const rec = sheets[k]; if (!rec) continue;\n'
        '          for (const gKey of [\'pixiFrames\', \'pixiWhiteFrames\']) {\n'
        '            const grid = rec[gKey];\n'
        '            if (grid) {\n'
        '              let baseDestroyed = false;\n'
        '              for (const fk in grid) {\n'
        '                try {\n'
        '                  const tx = grid[fk];\n'
        '                  if (!baseDestroyed && tx && tx.source && tx.source.destroy) { tx.source.destroy(); baseDestroyed = true; }\n'
        '                  if (tx && tx.destroy) tx.destroy(false);\n'
        '                } catch (e) {}\n'
        '              }\n'
        '              rec[gKey] = null;\n'
        '            }\n'
        '          }\n'
        '        }\n'
        '      },\n'
        '      getPixiTex(en, t, flashWhite) {',
        'gfxm4_enemyanim_reset',
    )
    txt = replace_once(
        txt,
        '    const FEEL2 = {\n'
        '      on: feelOn,',
        '    function _buildPixiGrid(rec, srcImg) {\n'
        '      const base = window.PIXI.Texture.from(srcImg), grid = {}, rows = manifest.rows;\n'
        '      for (const act of Object.keys(rows)) {\n'
        '        const rd = rows[act];\n'
        '        for (let c = 0; c < rd.n; c++) {\n'
        '          const rect = new window.PIXI.Rectangle(c * rec.fw, rd.row * rec.fh, rec.fw, rec.fh);\n'
        '          grid[rd.row + \'_\' + c] = new window.PIXI.Texture({ source: base.source, frame: rect, defaultAnchor: { x: 0.5, y: 0.56 } });\n'
        '        }\n'
        '      }\n'
        '      return grid;\n'
        '    }\n'
        '    const FEEL2 = {\n'
        '      on: feelOn,\n'
        '      reset() { shards.length = 0; slowTimer = 0; }, // [AUDITFIX] FLOW-10',
        'gfxm4_feel2_reset_and_grid',
    )

    # 12. [S2] 修复 drone_wrench !t.own、编队/Boss 安全刷新、网格查询、阻尼、漩涡持续画+牵引队友、无尽词条防重入软锁
    txt = replace_once(
        txt,
        '          if (!t.owner) { t.s2Drone = true; t.s2OrbitIdx = idx; }',
        '          if (!t.own && !t.owner) { t.s2Drone = true; t.s2OrbitIdx = idx; } // [AUDITFIX] COMBAT-05',
        's2_drone_own_fix',
    )
    txt = replace_once(
        txt,
        '        for (let i = 0; i < n; i++) {\n'
        '          const a = (Math.PI * 2 * i) / n;\n'
        '          const sx = clampArena(p.x + Math.cos(a) * rad), sy = clampArena(p.y + Math.sin(a) * rad);\n'
        '          game.spawns.push({ x: sx, y: sy, kind: i % 3 === 0 ? \'swarmer\' : \'chaser\', timer: 1.2, maxTimer: 1.2 });\n'
        '        }\n'
        '      } else if (kind === \'line\') {\n'
        '        const n = Math.min(room, 6);\n'
        '        const side = Math.random() < 0.5 ? -1 : 1;\n'
        '        const sx = clampArena(p.x + side * 360);\n'
        '        game.s2Telegraphs.push({ type: \'line\', x: sx, y: p.y, side, color: \'#fb923c\', label: \'冲锋纵队!\', life: 1.0, maxLife: 1.0 });\n'
        '        for (let i = 0; i < n; i++) {\n'
        '          const sy = clampArena(p.y + (i - (n - 1) / 2) * 58);\n'
        '          game.spawns.push({ x: sx, y: sy, kind: \'charger\', timer: 1.0, maxTimer: 1.0 });\n'
        '        }\n'
        '      } else if (kind === \'sniper_tri\') {\n'
        '        const n = Math.min(room, game.wave >= 12 ? 4 : 3);\n'
        '        const rad = 340;\n'
        '        const pts = [];\n'
        '        for (let i = 0; i < n; i++) {\n'
        '          const a = (Math.PI * 2 * i) / n + 0.4;\n'
        '          const sx = clampArena(p.x + Math.cos(a) * rad), sy = clampArena(p.y + Math.sin(a) * rad);\n'
        '          pts.push([sx, sy]);\n'
        '          game.spawns.push({ x: sx, y: sy, kind: \'sniper\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '        game.s2Telegraphs.push({ type: \'tri\', pts, color: \'#c084fc\', label: \'狙击三角网!\', life: 1.1, maxLife: 1.1 });\n'
        '      } else if (kind === \'phalanx\') {\n'
        '        const ang = rand(0, Math.PI * 2);\n'
        '        const cx = clampArena(p.x + Math.cos(ang) * 300), cy = clampArena(p.y + Math.sin(ang) * 300);\n'
        '        const perp = ang + Math.PI / 2;\n'
        '        game.s2Telegraphs.push({ type: \'ring\', x: cx, y: cy, r: 90, color: \'#60a5fa\', label: \'盾墙方阵!\', life: 1.1, maxLife: 1.1 });\n'
        '        const shN = Math.min(4, Math.max(2, room - 2));\n'
        '        for (let i = 0; i < shN; i++) {\n'
        '          const off = (i - (shN - 1) / 2) * 44;\n'
        '          game.spawns.push({ x: clampArena(cx + Math.cos(perp) * off), y: clampArena(cy + Math.sin(perp) * off), kind: \'shielder\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '        for (let i = 0; i < Math.min(2, room - shN); i++) {\n'
        '          const off = (i - 0.5) * 48;\n'
        '          game.spawns.push({ x: clampArena(cx + Math.cos(ang) * 52 + Math.cos(perp) * off), y: clampArena(cy + Math.sin(ang) * 52 + Math.sin(perp) * off), kind: \'healer\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '      } else if (kind === \'escort\') {\n'
        '        const ang = rand(0, Math.PI * 2);\n'
        '        const cx = clampArena(p.x + Math.cos(ang) * 310), cy = clampArena(p.y + Math.sin(ang) * 310);\n'
        '        game.s2Telegraphs.push({ type: \'ring\', x: cx, y: cy, r: 100, color: \'#fbbf24\', label: \'精英护卫队!\', life: 1.1, maxLife: 1.1 });\n'
        '        game.spawns.push({ x: cx, y: cy, kind: game.wave >= 13 ? \'inferno\' : \'bruiser\', timer: 1.1, maxTimer: 1.1 });\n'
        '        const gn = Math.min(6, room - 1);\n'
        '        for (let i = 0; i < gn; i++) {\n'
        '          const ga = (Math.PI * 2 * i) / gn;\n'
        '          game.spawns.push({ x: clampArena(cx + Math.cos(ga) * 65), y: clampArena(cy + Math.sin(ga) * 65), kind: \'swarmer\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '      }',
        '        const _safeP = (x, y) => (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, x, y, 185, gRnd) : { x: clampArena(x), y: clampArena(y) }; // [AUDITFIX] COMBAT-03\n'
        '        for (let i = 0; i < n; i++) {\n'
        '          const a = (Math.PI * 2 * i) / n;\n'
        '          const sp = _safeP(p.x + Math.cos(a) * rad, p.y + Math.sin(a) * rad);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: i % 3 === 0 ? \'swarmer\' : \'chaser\', timer: 1.2, maxTimer: 1.2 });\n'
        '        }\n'
        '      } else if (kind === \'line\') {\n'
        '        const _safeP = (x, y) => (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, x, y, 185, gRnd) : { x: clampArena(x), y: clampArena(y) };\n'
        '        const n = Math.min(room, 6);\n'
        '        let side = Math.random() < 0.5 ? -1 : 1;\n'
        '        if (Math.abs(p.x + side * 360) > HALF_ARENA - 80) side = -side;\n'
        '        const sx = clampArena(p.x + side * 360);\n'
        '        game.s2Telegraphs.push({ type: \'line\', x: sx, y: p.y, side, color: \'#fb923c\', label: \'冲锋纵队!\', life: 1.0, maxLife: 1.0 });\n'
        '        for (let i = 0; i < n; i++) {\n'
        '          const sp = _safeP(sx, p.y + (i - (n - 1) / 2) * 58);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: \'charger\', timer: 1.0, maxTimer: 1.0 });\n'
        '        }\n'
        '      } else if (kind === \'sniper_tri\') {\n'
        '        const _safeP = (x, y) => (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, x, y, 185, gRnd) : { x: clampArena(x), y: clampArena(y) };\n'
        '        const n = Math.min(room, game.wave >= 12 ? 4 : 3);\n'
        '        const rad = 340;\n'
        '        const pts = [];\n'
        '        for (let i = 0; i < n; i++) {\n'
        '          const a = (Math.PI * 2 * i) / n + 0.4;\n'
        '          const sp = _safeP(p.x + Math.cos(a) * rad, p.y + Math.sin(a) * rad);\n'
        '          pts.push([sp.x, sp.y]);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: \'sniper\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '        game.s2Telegraphs.push({ type: \'tri\', pts, color: \'#c084fc\', label: \'狙击三角网!\', life: 1.1, maxLife: 1.1 });\n'
        '      } else if (kind === \'phalanx\') {\n'
        '        const _safeP = (x, y) => (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, x, y, 185, gRnd) : { x: clampArena(x), y: clampArena(y) };\n'
        '        const ang = rand(0, Math.PI * 2);\n'
        '        const c0 = _safeP(p.x + Math.cos(ang) * 300, p.y + Math.sin(ang) * 300);\n'
        '        const cx = c0.x, cy = c0.y, perp = ang + Math.PI / 2;\n'
        '        game.s2Telegraphs.push({ type: \'ring\', x: cx, y: cy, r: 90, color: \'#60a5fa\', label: \'盾墙方阵!\', life: 1.1, maxLife: 1.1 });\n'
        '        const shN = Math.min(4, Math.max(2, room - 2));\n'
        '        for (let i = 0; i < shN; i++) {\n'
        '          const off = (i - (shN - 1) / 2) * 44;\n'
        '          const sp = _safeP(cx + Math.cos(perp) * off, cy + Math.sin(perp) * off);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: \'shielder\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '        for (let i = 0; i < Math.min(2, room - shN); i++) {\n'
        '          const off = (i - 0.5) * 48;\n'
        '          const sp = _safeP(cx + Math.cos(ang) * 52 + Math.cos(perp) * off, cy + Math.sin(ang) * 52 + Math.sin(perp) * off);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: \'healer\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '      } else if (kind === \'escort\') {\n'
        '        const _safeP = (x, y) => (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, x, y, 185, gRnd) : { x: clampArena(x), y: clampArena(y) };\n'
        '        const ang = rand(0, Math.PI * 2);\n'
        '        const c0 = _safeP(p.x + Math.cos(ang) * 310, p.y + Math.sin(ang) * 310);\n'
        '        const cx = c0.x, cy = c0.y;\n'
        '        game.s2Telegraphs.push({ type: \'ring\', x: cx, y: cy, r: 100, color: \'#fbbf24\', label: \'精英护卫队!\', life: 1.1, maxLife: 1.1 });\n'
        '        game.spawns.push({ x: cx, y: cy, kind: game.wave >= 13 ? \'inferno\' : \'bruiser\', timer: 1.1, maxTimer: 1.1 });\n'
        '        const gn = Math.min(6, room - 1);\n'
        '        for (let i = 0; i < gn; i++) {\n'
        '          const ga = (Math.PI * 2 * i) / gn;\n'
        '          const sp = _safeP(cx + Math.cos(ga) * 65, cy + Math.sin(ga) * 65);\n'
        '          game.spawns.push({ x: sp.x, y: sp.y, kind: \'swarmer\', timer: 1.1, maxTimer: 1.1 });\n'
        '        }\n'
        '      }',
        's2_formations_safe_spawn',
    )
    txt = replace_once(
        txt,
        '      for (let k = 0; k < escortN; k++) {\n'
        '        const a = (Math.PI * 2 * k) / escortN;\n'
        '        game.spawns.push({ x: clampArena(en.x + Math.cos(a) * 110), y: clampArena(en.y + Math.sin(a) * 110), kind: nextPhase === 3 ? \'ghost\' : \'swarmer\', timer: 0.85, maxTimer: 0.85 });\n'
        '      }',
        '      for (let k = 0; k < escortN; k++) {\n'
        '        const a = (Math.PI * 2 * k) / escortN;\n'
        '        const sp = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, en.x + Math.cos(a) * 110, en.y + Math.sin(a) * 110, 145, gRnd) : { x: clampArena(en.x + Math.cos(a) * 110), y: clampArena(en.y + Math.sin(a) * 110) };\n'
        '        game.spawns.push({ x: sp.x, y: sp.y, kind: nextPhase === 3 ? \'ghost\' : \'swarmer\', timer: 0.85, maxTimer: 0.85 }); // [AUDITFIX] COMBAT-03\n'
        '      }',
        's2_boss_escort_safe_spawn',
    )
    # S2.tickEnemy 眩晕/冰冻/破土跳过词缀技能；S2.preDamage 隔离队友 lucky_coin；S2.onKill 队友死神镰 + split spawnAnim；pickWaveEvent 走 gRnd
    txt = replace_once(
        txt,
        '      if (Math.random() >= (waveNum >= 11 ? 0.58 : 0.45)) return null;\n'
        '      return WAVE_EVENTS[randInt(0, WAVE_EVENTS.length - 1)];',
        '      const _rf = (typeof gRnd === \'function\') ? gRnd : Math.random; // [AUDITFIX] 每日挑战确定性\n'
        '      if (_rf() >= (waveNum >= 11 ? 0.58 : 0.45)) return null;\n'
        '      return WAVE_EVENTS[Math.floor(_rf() * WAVE_EVENTS.length)];',
        's2_pick_wave_event_grnd',
    )
    txt = replace_once(
        txt,
        '      // B2 词缀持续行为\n'
        '      if (!en.s2Aff || !en.s2Aff.length) return;',
        '      // B2 词缀持续行为 [AUDITFIX] COMBAT-04/10 冰冻/眩晕/破土期间跳过漩涡与吸血\n'
        '      if (!en.s2Aff || !en.s2Aff.length) return;\n'
        '      if ((en.s2Freeze || 0) > 0 || (en.m7bStun || 0) > 0 || (en.spawnAnim || 0) > 0) return;',
        's2_tick_enemy_stun_guard',
    )
    txt = replace_once(
        txt,
        '      // 幸运硬币：暴击额外掉材料\n'
        '      const coinCnt = itemCnt(game.items, \'lucky_coin\');\n'
        '      if (isCrit && coinCnt > 0 && Math.random() < coinCnt * 0.05) {',
        '      // 幸运硬币：暴击额外掉材料 [AUDITFIX] COMBAT-08 按攻击者隔离\n'
        '      const _atkCoin = (typeof CB1_ATK !== \'undefined\' && CB1_ATK) ? CB1_ATK : null;\n'
        '      const coinCnt = itemCnt(_atkCoin ? (_atkCoin.items || []) : game.items, \'lucky_coin\');\n'
        '      if (isCrit && coinCnt > 0 && Math.random() < coinCnt * 0.05) {',
        's2_lucky_coin_isolate',
    )
    txt = replace_once(
        txt,
        '      // 死神镰计数\n'
        '      for (const w of (game.weapons || [])) {\n'
        '        if (w.evolved === \'reaper_scythe\') {\n'
        '          w._s2ReaperKills = (w._s2ReaperKills || 0) + 1;\n'
        '          if (w._s2ReaperKills >= 10) {\n'
        '            w._s2ReaperKills = 0;\n'
        '            w._s2ReaperReady = true;\n'
        '            addFloatText(game.player.x, game.player.y - 34, \'死神镰充能!\', \'#f43f5e\', 14);\n'
        '          }\n'
        '        }\n'
        '      }',
        '      // 死神镰计数 [AUDITFIX] COMBAT-07 同步支持联机队友 T4 死神镰\n'
        '      const _atkKill = (typeof CB1_ATK !== \'undefined\' && CB1_ATK) ? CB1_ATK : null;\n'
        '      const _kWpns = _atkKill ? (_atkKill.weapons || []) : (game.weapons || []);\n'
        '      const _kActor = _atkKill || game.player;\n'
        '      for (const w of _kWpns) {\n'
        '        if (w.evolved === \'reaper_scythe\') {\n'
        '          w._s2ReaperKills = (w._s2ReaperKills || 0) + 1;\n'
        '          if (w._s2ReaperKills >= 10) {\n'
        '            w._s2ReaperKills = 0;\n'
        '            w._s2ReaperReady = true;\n'
        '            if (_kActor) addFloatText(_kActor.x, _kActor.y - 34, \'死神镰充能!\', \'#f43f5e\', 14);\n'
        '          }\n'
        '        }\n'
        '      }',
        's2_reaper_ally_support',
    )
    txt = replace_once(
        txt,
        '            color: \'#2dd4bf\', mat: 1, xp: 2, elite: false, boss: false,\n'
        '            hitFlash: 0.1, aiTimer: 1, aiState: \'move\', chargeVx: 0, chargeVy: 0',
        '            color: \'#2dd4bf\', mat: 1, xp: 2, elite: false, boss: false,\n'
        '            hitFlash: 0.1, spawnAnim: 0.26, aiTimer: 1, aiState: \'move\', chargeVx: 0, chargeVy: 0 // [AUDITFIX] COMBAT-04',
        's2_split_spawnanim',
    )
    # S2.doEvolve 尊重 sdShopLocked
    txt = replace_once(
        txt,
        '    function doEvolve(slotIdx) {\n'
        '      if (!on || !game || !game.weapons[slotIdx]) return false;',
        '    function doEvolve(slotIdx) {\n'
        '      if (!on || !game || !game.weapons[slotIdx]) return false;\n'
        '      if (typeof sdShopLocked === \'function\' && sdShopLocked()) return false; // [AUDITFIX] COOP-05',
        's2_evolve_lock_guard',
    )
    # S2.onBulletHit：棱镜激光与弹射弹簧走独立 S2_BUF（避免重入覆写外层 QUERY_BUF）+ 零 GC 子弹池
    txt = replace_once(
        txt,
        '      // 棱镜激光：折射至附近 2 名敌人\n'
        '      if (b.s2Evo === \'prism_laser\' && !b._s2Refracted) {\n'
        '        b._s2Refracted = true;\n'
        '        const cands = game.enemies.filter(o => !o.dead && o !== en && Math.hypot(o.x - en.x, o.y - en.y) < 250)\n'
        '          .sort((a, c) => Math.hypot(a.x - en.x, a.y - en.y) - Math.hypot(c.x - en.x, c.y - en.y)).slice(0, 2);\n'
        '        for (const o of cands) {\n'
        '          st.evoProcs.prism_laser++;\n'
        '          damageEnemy(o, Math.max(2, Math.round(b.dmg * 0.65)), b.crit, b.critMult, 25, en.x, en.y);\n'
        '          game.rings.push({ x: o.x, y: o.y, r: 6, maxR: 28, color: \'#38bdf8\', life: 0.2, maxLife: 0.2 });\n'
        '        }\n'
        '      }',
        '      // 棱镜激光：折射至附近 2 名敌人 [AUDITFIX] HPERF-01 独立 S2_BUF 防重入覆写外层 QUERY_BUF\n'
        '      if (b.s2Evo === \'prism_laser\' && !b._s2Refracted) {\n'
        '        b._s2Refracted = true;\n'
        '        let b1 = null, d1 = 62500, b2 = null, d2 = 62500;\n'
        '        const _af = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '        const _cnt = _af ? _af.queryEnemies(game.enemies, en.x, en.y, 250, _af.S2_BUF) : game.enemies.length;\n'
        '        for (let qi = 0; qi < _cnt; qi++) {\n'
        '          const o = _af ? game.enemies[_af.S2_BUF[qi]] : game.enemies[qi];\n'
        '          if (!o || o.dead || o === en) continue;\n'
        '          const dx = o.x - en.x, dy = o.y - en.y, dd = dx * dx + dy * dy;\n'
        '          if (dd < d1) { b2 = b1; d2 = d1; b1 = o; d1 = dd; } else if (dd < d2) { b2 = o; d2 = dd; }\n'
        '        }\n'
        '        if (b1) { st.evoProcs.prism_laser++; damageEnemy(b1, Math.max(2, Math.round(b.dmg * 0.65)), b.crit, b.critMult, 25, en.x, en.y); game.rings.push({ x: b1.x, y: b1.y, r: 6, maxR: 28, color: \'#38bdf8\', life: 0.2, maxLife: 0.2 }); }\n'
        '        if (b2) { st.evoProcs.prism_laser++; damageEnemy(b2, Math.max(2, Math.round(b.dmg * 0.65)), b.crit, b.critMult, 25, en.x, en.y); game.rings.push({ x: b2.x, y: b2.y, r: 6, maxR: 28, color: \'#38bdf8\', life: 0.2, maxLife: 0.2 }); }\n'
        '      }',
        's2_prism_grid',
    )
    txt = replace_once(
        txt,
        '      // 弹射弹簧：向附近另一敌人弹射 1 次\n'
        '      if ((b.s2Bounce || 0) > 0) {\n'
        '        let best = null, bestD = 260;\n'
        '        for (const o of game.enemies) {\n'
        '          if (o.dead || o === en || (b.hitSet && b.hitSet.has(o))) continue;\n'
        '          const d = Math.hypot(o.x - b.x, o.y - b.y);\n'
        '          if (d < bestD) { bestD = d; best = o; }\n'
        '        }\n'
        '        if (best) {\n'
        '          b.s2Bounce--;\n'
        '          b.s2Bounced = true;\n'
        '          st.itemProcs.ricochet++;\n'
        '          const spd = Math.hypot(b.vx, b.vy) || 640;\n'
        '          const ang = Math.atan2(best.y - b.y, best.x - b.x);\n'
        '          game.bullets.push({\n'
        '            x: b.x, y: b.y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd,\n'
        '            dmg: Math.max(1, Math.round(b.dmg * 0.75)), crit: b.crit, critMult: b.critMult,\n'
        '            pierce: 0, own: b.own, life: 0.55, radius: b.radius, color: \'#38bdf8\',\n'
        '            wid: b.wid, tier: b.tier, s2Bounced: true, hitSet: new Set([en])\n'
        '          });\n'
        '        }\n'
        '      }',
        '      // 弹射弹簧：向附近另一敌人弹射 1 次 [AUDITFIX] HPERF-01/05 独立 S2_BUF 防重入覆写\n'
        '      if ((b.s2Bounce || 0) > 0) {\n'
        '        let best = null, bestD2 = 67600;\n'
        '        const _af = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '        const _cnt = _af ? _af.queryEnemies(game.enemies, b.x, b.y, 260, _af.S2_BUF) : game.enemies.length;\n'
        '        for (let qi = 0; qi < _cnt; qi++) {\n'
        '          const o = _af ? game.enemies[_af.S2_BUF[qi]] : game.enemies[qi];\n'
        '          if (!o || o.dead || o === en || (_af ? _af.bulletHasHit(b, o) : (b.hitSet && b.hitSet.has(o)))) continue;\n'
        '          const dx = o.x - b.x, dy = o.y - b.y, dd = dx * dx + dy * dy;\n'
        '          if (dd < bestD2) { bestD2 = dd; best = o; }\n'
        '        }\n'
        '        if (best) {\n'
        '          b.s2Bounce--;\n'
        '          b.s2Bounced = true;\n'
        '          st.itemProcs.ricochet++;\n'
        '          const spd = Math.hypot(b.vx, b.vy) || 640;\n'
        '          const ang = Math.atan2(best.y - b.y, best.x - b.x);\n'
        '          const nb = _af ? _af.allocBullet({ x: b.x, y: b.y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd, dmg: Math.max(1, Math.round(b.dmg * 0.75)), crit: b.crit, critMult: b.critMult, pierce: 0, own: b.own, life: 0.55, radius: b.radius, color: \'#38bdf8\', wid: b.wid, tier: b.tier, s2Bounced: true, _hit1: en }) : {\n'
        '            x: b.x, y: b.y, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd,\n'
        '            dmg: Math.max(1, Math.round(b.dmg * 0.75)), crit: b.crit, critMult: b.critMult,\n'
        '            pierce: 0, own: b.own, life: 0.55, radius: b.radius, color: \'#38bdf8\',\n'
        '            wid: b.wid, tier: b.tier, s2Bounced: true, hitSet: new Set([en])\n'
        '          };\n'
        '          game.bullets.push(nb);\n'
        '        }\n'
        '      }',
        's2_ricochet_grid',
    )
    # S2.onDash: flame_boots 上限 28 + 影刃飞刀兼容队友属性/边界/对象池
    txt = replace_once(
        txt,
        '        for (let k = 0; k < 2; k++) {\n'
        '          game.s2BurnZones.push({\n'
        '            x: actor.x - dx * k * 34, y: actor.y - dy * k * 34,\n'
        '            r: 42, dmg: Math.max(4, Math.round(6 + game.wave * 2.2)), life: 2.0, maxLife: 2.0, tick: 0.1\n'
        '          });\n'
        '        }',
        '        for (let k = 0; k < 2; k++) {\n'
        '          if (game.s2BurnZones.length >= 28) game.s2BurnZones.shift(); // [AUDITFIX] HPERF-05 上限 28\n'
        '          game.s2BurnZones.push({\n'
        '            x: clampArena(actor.x - dx * k * 34, 24), y: clampArena(actor.y - dy * k * 34, 24),\n'
        '            r: 42, dmg: Math.max(4, Math.round(6 + game.wave * 2.2)), life: 2.0, maxLife: 2.0, tick: 0.1\n'
        '          });\n'
        '        }',
        's2_flame_boots_cap',
    )
    txt = replace_once(
        txt,
        '        const baseA = Math.atan2(dy || 0, dx || 1);\n'
        '        const ws = getWeaponStats(sb);\n'
        '        for (const off of [-0.32, 0, 0.32]) {\n'
        '          const a = baseA + off;\n'
        '          game.bullets.push({\n'
        '            x: actor.x, y: actor.y, vx: Math.cos(a) * 760, vy: Math.sin(a) * 760,\n'
        '            dmg: Math.max(6, Math.round(ws.dmg * 0.85)), crit: ws.crit, critMult: ws.critMult,\n'
        '            pierce: 1, own: isP ? null : actor, life: 0.55, radius: 5.5, color: \'#e2e8f0\',\n'
        '            wid: \'pistol\', tier: 4, hitSet: new Set()\n'
        '          });\n'
        '        }',
        '        const baseA = Math.atan2(dy || 0, dx || 1);\n'
        '        const ws = isP ? getWeaponStats(sb) : M8.adjustWeaponStats(adjustWeaponStats(sb, cb1WeaponStats(sb, actor.stats || {}, actor), actor), sb, actor.charId); // [AUDITFIX] COMBAT-07\n'
        '        const _afD = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '        const _bx = clamp(actor.x, -HALF_ARENA + 4, HALF_ARENA - 4), _by = clamp(actor.y, -HALF_ARENA + 4, HALF_ARENA - 4);\n'
        '        for (const off of [-0.32, 0, 0.32]) {\n'
        '          const a = baseA + off;\n'
        '          const cfg = { x: _bx, y: _by, vx: Math.cos(a) * 760, vy: Math.sin(a) * 760, dmg: Math.max(6, Math.round(ws.dmg * 0.85)), crit: ws.crit, critMult: ws.critMult, pierce: 1, own: isP ? null : actor, life: 0.55, radius: 5.5, color: \'#e2e8f0\', wid: \'pistol\', tier: 4 };\n'
        '          game.bullets.push(_afD ? _afD.allocBullet(cfg) : Object.assign(cfg, { hitSet: new Set() }));\n'
        '        }',
        's2_shadow_blade_ally_pool',
    )
    # S2.onPlayerHurt / onPickupMat / hostTick 统一 getEffectiveStats + 加特林队友退温 + 炮台回夹 + 阻尼帧率无关 + 漩涡不拖跪拜者并牵引队友
    txt = replace_once(
        txt,
        '        const dmg = Math.max(8, Math.round((12 + game.wave * 3) * (1 + (game.stats.dmgPct || 0) / 100)));\n'
        '        for (let k = 0; k < 8; k++) {\n'
        '          const a = (Math.PI * 2 * k) / 8;\n'
        '          game.bullets.push({\n'
        '            x: p.x, y: p.y, vx: Math.cos(a) * 580, vy: Math.sin(a) * 580,\n'
        '            dmg, crit: game.stats.crit || 5, critMult: 1.6, pierce: 1, own: null,\n'
        '            life: 0.65, radius: 5.5, color: \'#f43f5e\', wid: \'smg\', tier: 3, hitSet: new Set()\n'
        '          });\n'
        '        }',
        '        const _eff = getEffectiveStats(); // [AUDITFIX] PHYS-19\n'
        '        const dmg = Math.max(8, Math.round((12 + game.wave * 3) * (1 + (_eff.dmgPct || 0) / 100)));\n'
        '        const _afR = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '        const _rx = clamp(p.x, -HALF_ARENA + 4, HALF_ARENA - 4), _ry = clamp(p.y, -HALF_ARENA + 4, HALF_ARENA - 4);\n'
        '        for (let k = 0; k < 8; k++) {\n'
        '          const a = (Math.PI * 2 * k) / 8;\n'
        '          const cfg = { x: _rx, y: _ry, vx: Math.cos(a) * 580, vy: Math.sin(a) * 580, dmg, crit: _eff.crit || 5, critMult: 1.6, pierce: 1, own: null, life: 0.65, radius: 5.5, color: \'#f43f5e\', wid: \'smg\', tier: 3 };\n'
        '          game.bullets.push(_afR ? _afR.allocBullet(cfg) : Object.assign(cfg, { hitSet: new Set() }));\n'
        '        }',
        's2_revenge_effstats',
    )
    txt = replace_once(
        txt,
        '        const dmg = Math.max(10, Math.round((16 + game.wave * 4) * (1 + (game.stats.dmgPct || 0) / 100)));\n'
        '        game.rings.push({ x: p.x, y: p.y, r: 18, maxR: 185, color: \'#38bdf8\', life: 0.36, maxLife: 0.36 });\n'
        '        addFloatText(p.x, p.y - 32, \'磁暴震荡!\', \'#38bdf8\', 15);\n'
        '        for (const en of game.enemies) {\n'
        '          if (!en.dead && Math.hypot(en.x - p.x, en.y - p.y) <= 185 + en.radius) {\n'
        '            damageEnemy(en, dmg, game.stats.crit || 5, 1.5, 95, p.x, p.y);\n'
        '          }\n'
        '        }',
        '        const _effM = getEffectiveStats(); // [AUDITFIX] PHYS-19\n'
        '        const dmg = Math.max(10, Math.round((16 + game.wave * 4) * (1 + (_effM.dmgPct || 0) / 100)));\n'
        '        game.rings.push({ x: p.x, y: p.y, r: 18, maxR: 185, color: \'#38bdf8\', life: 0.36, maxLife: 0.36 });\n'
        '        addFloatText(p.x, p.y - 32, \'磁暴震荡!\', \'#38bdf8\', 15);\n'
        '        for (const en of game.enemies) {\n'
        '          if (!en.dead && Math.hypot(en.x - p.x, en.y - p.y) <= 185 + en.radius) {\n'
        '            damageEnemy(en, dmg, _effM.crit || 5, 1.5, 95, p.x, p.y);\n'
        '          }\n'
        '        }',
        's2_magcoil_effstats',
    )
    txt = replace_once(
        txt,
        '      // 2. 加特林预热衰减\n'
        '      for (const w of (game.weapons || [])) {\n'
        '        if (w.evolved === \'gatling\' && (w._s2Spin || 0) > 0) {\n'
        '          w._s2SpinIdle = (w._s2SpinIdle || 0) - dt;\n'
        '          if (w._s2SpinIdle <= 0) w._s2Spin = Math.max(0, w._s2Spin - dt * 1.4);\n'
        '        }\n'
        '      }',
        '      // 2. 加特林预热衰减 [AUDITFIX] COMBAT-07 同步覆盖联机队友\n'
        '      const _decayGatling = (ws) => {\n'
        '        for (const w of (ws || [])) {\n'
        '          if (w.evolved === \'gatling\' && (w._s2Spin || 0) > 0) {\n'
        '            w._s2SpinIdle = (w._s2SpinIdle || 0) - dt;\n'
        '            if (w._s2SpinIdle <= 0) w._s2Spin = Math.max(0, w._s2Spin - dt * 1.4);\n'
        '          }\n'
        '        }\n'
        '      };\n'
        '      _decayGatling(game.weapons);\n'
        '      for (const al of (game.allies || [])) _decayGatling(al && al.weapons);',
        's2_gatling_ally_cooldown',
    )
    txt = replace_once(
        txt,
        '          tr.x += (tx - tr.x) * Math.min(1, dt * 8);\n'
        '          tr.y += (ty - tr.y) * Math.min(1, dt * 8);',
        '          tr.x = clamp(tr.x + (tx - tr.x) * Math.min(1, dt * 8), -HALF_ARENA + 28, HALF_ARENA - 28);\n'
        '          tr.y = clamp(tr.y + (ty - tr.y) * Math.min(1, dt * 8), -HALF_ARENA + 28, HALF_ARENA - 28); // [AUDITFIX] COMBAT-05',
        's2_drone_clamp',
    )
    txt = replace_once(
        txt,
        '        const dmg = Math.max(6, Math.round((9 + game.wave * 2.5) * (1 + (game.stats.dmgPct || 0) / 100)));\n'
        '        const now = game.animTime || 0;\n'
        '        for (let k = 0; k < orbs; k++) {\n'
        '          const a = game.s2OrbitAng + (Math.PI * 2 * k) / orbs;\n'
        '          const ox = game.player.x + Math.cos(a) * 86;\n'
        '          const oy = game.player.y + Math.sin(a) * 86;\n'
        '          for (const en of game.enemies) {\n'
        '            if (en.dead) continue;\n'
        '            if (Math.hypot(en.x - ox, en.y - oy) < en.radius + 14) {\n'
        '              const last = game.s2OrbitHitCd.get(en.eid) || -9;\n'
        '              if (now - last >= 0.42) {\n'
        '                game.s2OrbitHitCd.set(en.eid, now);\n'
        '                st.itemProcs.orbit_sat++;\n'
        '                damageEnemy(en, dmg, game.stats.crit || 5, 1.5, 45, ox, oy);\n'
        '              }\n'
        '            }\n'
        '          }\n'
        '        }',
        '        const _effSat = getEffectiveStats(); // [AUDITFIX] PHYS-19\n'
        '        const dmg = Math.max(6, Math.round((9 + game.wave * 2.5) * (1 + (_effSat.dmgPct || 0) / 100)));\n'
        '        const now = game.animTime || 0;\n'
        '        for (let k = 0; k < orbs; k++) {\n'
        '          const a = game.s2OrbitAng + (Math.PI * 2 * k) / orbs;\n'
        '          const ox = game.player.x + Math.cos(a) * 86;\n'
        '          const oy = game.player.y + Math.sin(a) * 86;\n'
        '          for (const en of game.enemies) {\n'
        '            if (en.dead) continue;\n'
        '            if (Math.hypot(en.x - ox, en.y - oy) < en.radius + 14) {\n'
        '              const last = game.s2OrbitHitCd.get(en.eid) || -9;\n'
        '              if (now - last >= 0.42) {\n'
        '                game.s2OrbitHitCd.set(en.eid, now);\n'
        '                st.itemProcs.orbit_sat++;\n'
        '                damageEnemy(en, dmg, _effSat.crit || 5, 1.5, 45, ox, oy);\n'
        '              }\n'
        '            }\n'
        '          }\n'
        '        }',
        's2_orbitsat_effstats',
    )
    txt = replace_once(
        txt,
        '        bm.vx *= 0.92; bm.vy *= 0.92;',
        '        const _bd = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.dampFactor(0.92, dt) : 0.92;\n'
        '        bm.vx *= _bd; bm.vy *= _bd; // [AUDITFIX] PHYS-07',
        's2_bomblet_damp',
    )
    txt = replace_once(
        txt,
        '      // 7. 引力漩涡牵引\n'
        '      for (let i = (game.s2Vortexes || []).length - 1; i >= 0; i--) {\n'
        '        const vx = game.s2Vortexes[i];\n'
        '        vx.life -= dt;\n'
        '        const p = game.player;\n'
        '        if (p) {\n'
        '          const dx = vx.x - p.x, dy = vx.y - p.y, d = Math.hypot(dx, dy);\n'
        '          if (d > 24 && d < vx.r) {\n'
        '            p.x = clampArena(p.x + (dx / d) * 85 * dt, 24);\n'
        '            p.y = clampArena(p.y + (dy / d) * 85 * dt, 24);\n'
        '          }\n'
        '        }\n'
        '        if (vx.life <= 0) game.s2Vortexes.splice(i, 1);\n'
        '      }',
        '      // 7. 引力漩涡牵引 [AUDITFIX] PHYS-18/COMBAT-11 不拖跪拜/倒地者并同步牵引存活队友\n'
        '      for (let i = (game.s2Vortexes || []).length - 1; i >= 0; i--) {\n'
        '        const vx = game.s2Vortexes[i];\n'
        '        vx.life -= dt;\n'
        '        const p = game.player;\n'
        '        if (p && !(REV && REV.frozen(0))) {\n'
        '          const dx = vx.x - p.x, dy = vx.y - p.y, d = Math.hypot(dx, dy);\n'
        '          if (d > 24 && d < vx.r) {\n'
        '            p.x = clampArena(p.x + (dx / d) * 85 * dt, 24);\n'
        '            p.y = clampArena(p.y + (dy / d) * 85 * dt, 24);\n'
        '          }\n'
        '        }\n'
        '        for (const al of (game.allies || [])) {\n'
        '          if (!al || al.dead || (REV && REV.frozen(al.slot))) continue;\n'
        '          const dx = vx.x - al.x, dy = vx.y - al.y, d = Math.hypot(dx, dy);\n'
        '          if (d > 24 && d < vx.r) {\n'
        '            al.x = clampArena(al.x + (dx / d) * 85 * dt, 24);\n'
        '            al.y = clampArena(al.y + (dy / d) * 85 * dt, 24);\n'
        '          }\n'
        '        }\n'
        '        if (vx.life <= 0) game.s2Vortexes.splice(i, 1);\n'
        '      }',
        's2_vortex_allies_frozen',
    )
    txt = replace_once(
        txt,
        '      // 燃烧地面区\n'
        '      for (const z of (game.s2BurnZones || [])) {',
        '      // [AUDITFIX] PHYS-18 持续绘制引力漩涡外边界（对齐真实判定半径 vx.r）+ 内收缩吸入环\n'
        '      for (const vx of (game.s2Vortexes || [])) {\n'
        '        const a = Math.min(1, vx.life / Math.max(0.1, vx.maxLife || 1));\n'
        '        c.save(); c.globalAlpha = a * 0.42;\n'
        '        c.strokeStyle = \'#a855f7\'; c.lineWidth = 2.5; c.setLineDash([10, 8]); c.lineDashOffset = (t || 0) * 60;\n'
        '        c.beginPath(); c.arc(vx.x, vx.y, vx.r, 0, Math.PI * 2); c.stroke();\n'
        '        c.setLineDash([]); c.fillStyle = \'rgba(168,85,247,0.10)\'; c.fill();\n'
        '        c.globalAlpha = a * 0.55; c.lineWidth = 2;\n'
        '        c.beginPath(); c.arc(vx.x, vx.y, vx.r * (0.25 + 0.75 * a), 0, Math.PI * 2); c.stroke();\n'
        '        c.restore();\n'
        '      }\n'
        '      // 燃烧地面区\n'
        '      for (const z of (game.s2BurnZones || [])) {',
        's2_draw_vortex',
    )
    # [PHYS-01][FLOW-10] 无尽每 5 波词条弹窗防 60fps 软锁 + 关 ShopNPC + 暴露 resetMutModal 跨局清零
    txt = replace_once(
        txt,
        '    function maybePromptMutation(nextWave, onDone) {\n'
        '      if (!on || !endlessMode || nextWave < 21 || ((nextWave - 21) % 5 !== 0) || net.mode === \'client\') {\n'
        '        onDone();\n'
        '        return;\n'
        '      }',
        '    let _mutOpen = false;\n'
        '    function isMutOpen() { return _mutOpen; }\n'
        '    function resetMutModal() { // [AUDITFIX] FLOW-10 跨局/回大厅清词条锁与残留弹窗\n'
        '      _mutOpen = false;\n'
        '      const ov = document.getElementById(\'s2MutOverlay\');\n'
        '      if (ov) ov.style.display = \'none\';\n'
        '    }\n'
        '    function maybePromptMutation(nextWave, onDone) {\n'
        '      if (!on || !endlessMode || nextWave < 21 || ((nextWave - 21) % 5 !== 0) || net.mode === \'client\') {\n'
        '        onDone();\n'
        '        return;\n'
        '      }\n'
        '      if (_mutOpen) return; // [AUDITFIX] PHYS-01 防 60fps 重入软锁\n'
        '      _mutOpen = true;\n'
        '      try { if (typeof ShopNPC !== \'undefined\' && ShopNPC.active) { if (ShopNPC.resolvePending) ShopNPC.resolvePending(); ShopNPC.end(true); } } catch (e) {}',
        's2_mut_reentry_guard',
    )
    txt = replace_once(
        txt,
        '          ov.style.display = \'none\';\n'
        '          onDone();',
        '          _mutOpen = false;\n'
        '          ov.style.display = \'none\';\n'
        '          onDone();',
        's2_mut_release_guard',
    )
    txt = replace_once(
        txt,
        '      maybePromptMutation,\n'
        '      priceMult,',
        '      maybePromptMutation,\n'
        '      isMutOpen,\n'
        '      resetMutModal,\n'
        '      priceMult,',
        's2_export_reset_mut',
    )
    txt = replace_once(
        txt,
        '  function update(dt) {\n'
        '    game.animTime = (game.animTime || 0) + dt;\n'
        '    if (state !== \'playing\') return;',
        '  function update(dt) {\n'
        '    game.animTime = (game.animTime || 0) + dt;\n'
        '    if (state !== \'playing\') return;\n'
        '    if (typeof S2 !== \'undefined\' && S2.isMutOpen && S2.isMutOpen()) return; // [AUDITFIX] PHYS-01 词条弹窗期暂停主循环防重复 finishWave',
        'update_pause_on_mut_open',
    )
    txt = replace_once(
        txt,
        '      if (waveNum === 1) {\n'
        '        game.s2EvoCount = 0;\n'
        '        game.s2Muts = [];\n'
        '        game.s2MutMult = 1.0;\n'
        '        game.s2MatAcc = 0;\n'
        '      }',
        '      if (waveNum === 1) {\n'
        '        resetMutModal(); // [AUDITFIX] FLOW-10\n'
        '        game.s2EvoCount = 0;\n'
        '        game.s2Muts = [];\n'
        '        game.s2MutMult = 1.0;\n'
        '        game.s2MatAcc = 0;\n'
        '      }',
        's2_w1_reset_mut',
    )

    # 13. [M6] 每日挑战备份/恢复 selectedDiff + 辅助模式禁交日榜 + activePings 清空 + #m6PingBtn 避让 + 单人禁画布右键菜单
    txt = replace_once(
        txt,
        '      endlessMode = false;\n'
        '      selectedDiff = spec.diff;',
        '      endlessMode = false;\n'
        '      if (M6._prevDiff == null) M6._prevDiff = selectedDiff; // [AUDITFIX] FLOW-09 备份每日挑战前难度\n'
        '      selectedDiff = spec.diff;',
        'm6_backup_diff',
    )
    txt = replace_once(
        txt,
        '    async function submitDailyRun(victory) {\n'
        '      if (!dailyRunActive || !game) return null;',
        '    async function submitDailyRun(victory) {\n'
        '      if (!dailyRunActive || !game) return null;\n'
        '      if (typeof M8 !== \'undefined\' && M8.isAssistMode && M8.isAssistMode()) { dailyRunActive = false; RNG6.disable(); return { accepted: false, reason: \'assist_mode\' }; } // [AUDITFIX] PHYS-10',
        'm6_daily_assist_block',
    )
    txt = replace_once(
        txt,
        '      const want = !!(on && state === \'playing\' && isCoopMode());',
        '      const _menuOn = (typeof BF1 !== \'undefined\' && BF1.menuOpen && BF1.menuOpen());\n'
        '      const want = !!(on && state === \'playing\' && isCoopMode() && !_menuOn); // [AUDITFIX] REND-07',
        'm6_ping_hide_on_menu',
    )
    txt = replace_once(
        txt,
        '    function onWaveStart(waveNum) {\n'
        '      if (!on || !game) return;\n'
        '      waveHurt = false;',
        '    function onWaveStart(waveNum) {\n'
        '      if (!on || !game) return;\n'
        '      if (waveNum === 1) activePings.length = 0; // [AUDITFIX] FLOW-09\n'
        '      waveHurt = false;',
        'm6_clear_pings_w1',
    )
    txt = replace_once(
        txt,
        '    function onQuitToTitle() {\n'
        '      const pb = document.getElementById(\'m6PingBtn\');\n'
        '      if (pb) { _lastPingVis = false; pb.style.display = \'none\'; }\n'
        '      dailyRunActive = false;\n'
        '      RNG6.disable();\n'
        '    }',
        '    function onQuitToTitle() { // [AUDITFIX] FLOW-09 恢复难度与清标记\n'
        '      const pb = document.getElementById(\'m6PingBtn\');\n'
        '      if (pb) { _lastPingVis = false; pb.style.display = \'none\'; }\n'
        '      activePings.length = 0;\n'
        '      if (M6._prevDiff != null) {\n'
        '        selectedDiff = M6._prevDiff; M6._prevDiff = null;\n'
        '        try { document.querySelectorAll(\'.diff-btn\').forEach(b => b.classList.toggle(\'active\', Number(b.getAttribute(\'data-diff\')) === selectedDiff)); } catch (e) {}\n'
        '      }\n'
        '      dailyRunActive = false;\n'
        '      RNG6.disable();\n'
        '    }',
        'm6_quit_restore_diff',
    )
    txt = replace_once(
        txt,
        '        pb.style.cssText = \'position:fixed;right:14px;bottom:148px;z-index:25;display:none;align-items:center;justify-content:center;padding:8px 12px;border-radius:999px;border:2px solid #38bdf8;background:rgba(15,23,42,0.86);color:#e0f2fe;font-weight:900;font-size:12px;cursor:pointer;\';',
        '        pb.style.cssText = \'position:fixed;left:14px;bottom:calc(max(12px, env(safe-area-inset-bottom, 0px)) + 88px);z-index:14;display:none;align-items:center;justify-content:center;padding:8px 12px;border-radius:999px;border:2px solid #38bdf8;background:rgba(15,23,42,0.86);color:#e0f2fe;font-weight:900;font-size:12px;cursor:pointer;\'; // [AUDITFIX] REND-07',
        'm6_ping_btn_pos',
    )
    txt = replace_once(
        txt,
        '        gc.addEventListener(\'contextmenu\', ev => {\n'
        '          if (!on || !isCoopMode() || state !== \'playing\') return;\n'
        '          ev.preventDefault();',
        '        gc.addEventListener(\'contextmenu\', ev => {\n'
        '          if (state === \'playing\') ev.preventDefault(); // [AUDITFIX] FLOW-05 单人战斗也禁止画布右键菜单\n'
        '          if (!on || !isCoopMode() || state !== \'playing\') return;',
        'm6_contextmenu_solo_block',
    )

    # 14. [PERF-10] THEME1 resize 仅在可见动画态重建雪花
    txt = replace_once(
        txt,
        '      window.addEventListener(\'resize\', () => { if (current === \'winter\') seedFlakes(); });',
        '      window.addEventListener(\'resize\', () => { if (current === \'winter\' && shouldAnimate()) seedFlakes(); }); // [AUDITFIX] PERF-10',
        'theme1_resize_guard',
    )

    # 15. [PHYS-09] ShopNPC 购物期强制 1x 速度
    txt = replace_once(
        txt,
        '    function effectiveSpeed() {\n'
        '      if (!paceOn) return 1;\n'
        '      try { if (typeof isCoopMode === \'function\' && isCoopMode()) return 1; } catch (e) {}\n'
        '      return speed === 2 ? 2 : 1;\n'
        '    }',
        '    function effectiveSpeed() {\n'
        '      if (!paceOn) return 1;\n'
        '      try { if (typeof isCoopMode === \'function\' && isCoopMode()) return 1; } catch (e) {}\n'
        '      try { if (typeof ShopNPC !== \'undefined\' && ShopNPC.active) return 1; } catch (e) {} // [AUDITFIX] PHYS-09\n'
        '      return speed === 2 ? 2 : 1;\n'
        '    }',
        'm7a_shopnpc_1x',
    )

    # 15b. [FLOW-06] PN1 公告与 paSettingsOverlay 音频设置 Esc 拦截，防双弹窗穿透
    txt = replace_once(
        txt,
        '      document.addEventListener(\'keydown\', ev => {\n'
        '        if (ev.key === \'Escape\' && document.getElementById(\'pnOverlay\')) {\n'
        '          markSeen(CUR.ver); closeModal();\n'
        '        }\n'
        '      });',
        '      document.addEventListener(\'keydown\', ev => {\n'
        '        if (ev.key === \'Escape\' && document.getElementById(\'pnOverlay\')) {\n'
        '          ev.preventDefault(); ev.stopImmediatePropagation(); // [AUDITFIX] FLOW-06 防 Esc 穿透下层弹窗\n'
        '          markSeen(CUR.ver); closeModal();\n'
        '        }\n'
        '      });',
        'pn1_esc_stop_prop',
    )
    txt = replace_once(
        txt,
        '          document.addEventListener(\'keydown\', (e) => { if (e.key === \'Escape\' && ov && ov.classList.contains(\'active\')) close(); });',
        '          document.addEventListener(\'keydown\', (e) => { if (e.key === \'Escape\' && !document.getElementById(\'pnOverlay\') && ov && ov.classList.contains(\'active\')) { e.preventDefault(); e.stopImmediatePropagation(); close(); } }); // [AUDITFIX] FLOW-06',
        'pasettings_esc_stop_prop',
    )

    # 16. [COMBAT-06][COMBAT-08][COMBAT-05] M7B 联机归属隔离（含 onWeaponFire/tagNewBullet）+ 连锁闪电防误伤果树 + 无人机边界回夹
    txt = replace_once(
        txt,
        '    function onWeaponFire(wInst, ws, wx, wy, target) {\n'
        '      let forceCrit = false;\n'
        '      if (hasSyn6(\'速射\')) {\n'
        '        st.rapidCnt++;\n'
        '        if (st.rapidCnt % 10 === 0) forceCrit = true;\n'
        '      }\n'
        '      const vc = itemCnt(\'volt_capacitor\');\n'
        '      if (vc > 0) {\n'
        '        st.voltCnt++;\n'
        '        if (st.voltCnt % 6 === 0 && game.enemies.length > 0) {\n'
        '          triggerChainLightning(wx, wy, target, vc);\n'
        '        }\n'
        '      }\n'
        '      return { forceCrit };\n'
        '    }\n'
        '    function triggerChainLightning(sx, sy, firstTarget, stacks) {\n'
        '      const dmg = Math.round((16 + (game.wave || 1) * 5) * (1 + (stacks - 1) * 0.6));\n'
        '      const hit = new Set();\n'
        '      let curX = sx, curY = sy;\n'
        '      let next = firstTarget && !firstTarget.dead ? firstTarget : null;',
        '    function onWeaponFire(wInst, ws, wx, wy, target) {\n'
        '      if (typeof CB1_ATK !== \'undefined\' && CB1_ATK) return { forceCrit: false }; // [AUDITFIX] COMBAT-08 隔离队友不触发房主特效\n'
        '      let forceCrit = false;\n'
        '      if (hasSyn6(\'速射\')) {\n'
        '        st.rapidCnt++;\n'
        '        if (st.rapidCnt % 10 === 0) forceCrit = true;\n'
        '      }\n'
        '      const vc = itemCnt(\'volt_capacitor\');\n'
        '      if (vc > 0) {\n'
        '        st.voltCnt++;\n'
        '        if (st.voltCnt % 6 === 0 && game.enemies.length > 0) {\n'
        '          triggerChainLightning(wx, wy, target, vc);\n'
        '        }\n'
        '      }\n'
        '      return { forceCrit };\n'
        '    }\n'
        '    function triggerChainLightning(sx, sy, firstTarget, stacks) {\n'
        '      const dmg = Math.round((16 + (game.wave || 1) * 5) * (1 + (stacks - 1) * 0.6));\n'
        '      const hit = new Set();\n'
        '      let curX = sx, curY = sy;\n'
        '      // [AUDITFIX] COMBAT-06 严格校验首目标为存活敌人（绝不把果树传给 damageEnemy）\n'
        '      let next = (firstTarget && !firstTarget.dead && firstTarget.eid != null && game.enemies.includes(firstTarget)) ? firstTarget : null;',
        'm7b_fire_chain_guards',
    )
    txt = replace_once(
        txt,
        '    function tagNewBullet(b, forceCrit) {\n'
        '      if (!b) return;\n'
        '      if (hasSyn6(\'枪械\')) b.pierce = (b.pierce || 0) + 1;\n'
        '      if (forceCrit) b.crit = 100;\n'
        '    }',
        '    function tagNewBullet(b, forceCrit) {\n'
        '      if (!b) return;\n'
        '      if (typeof CB1_ATK !== \'undefined\' && CB1_ATK) return; // [AUDITFIX] COMBAT-08 隔离队友子弹\n'
        '      if (hasSyn6(\'枪械\')) b.pierce = (b.pierce || 0) + 1;\n'
        '      if (forceCrit) b.crit = 100;\n'
        '    }',
        'm7b_tag_bullet_isolate',
    )
    txt = replace_once(
        txt,
        '    function onDamageApplied(enemy, finalDmg, isCrit, killed, isMelee) {\n'
        '      if (!enemy) return;\n'
        '      // 重型 6 件：10% 眩晕 0.6s\n'
        '      if (hasSyn6(\'重型\') && !enemy.boss && Math.random() < 0.10) {\n'
        '        enemy.m7bStun = Math.max(enemy.m7bStun || 0, 0.6);\n'
        '      }\n'
        '      // 利刃 6 件：每 5 次近战命中回 1 血\n'
        '      if (isMelee && hasSyn6(\'利刃\')) {\n'
        '        st.bladeHits++;\n'
        '        if (st.bladeHits % 5 === 0) cb1Heal(game.player, 1);\n'
        '      }\n'
        '      // 寒霜药瓶：暴击减速 2 秒\n'
        '      if (isCrit && itemCnt(\'frost_flask\') > 0) {\n'
        '        enemy.slowTimer = Math.max(enemy.slowTimer || 0, 2.0);\n'
        '      }\n'
        '      // 精准 6 件：暴击击杀溅射\n'
        '      if (killed && isCrit && !_inSplash && hasSyn6(\'精准\')) {',
        '    function onDamageApplied(enemy, finalDmg, isCrit, killed, isMelee) {\n'
        '      if (!enemy) return;\n'
        '      const _isHostAtk = !(typeof CB1_ATK !== \'undefined\' && CB1_ATK); // [AUDITFIX] COMBAT-08 联机队友不误触发房主专属特效\n'
        '      if (!_isHostAtk) return;\n'
        '      // 重型 6 件：10% 眩晕 0.6s\n'
        '      if (hasSyn6(\'重型\') && !enemy.boss && Math.random() < 0.10) {\n'
        '        enemy.m7bStun = Math.max(enemy.m7bStun || 0, 0.6);\n'
        '      }\n'
        '      // 利刃 6 件：每 5 次近战命中回 1 血\n'
        '      if (isMelee && hasSyn6(\'利刃\')) {\n'
        '        st.bladeHits++;\n'
        '        if (st.bladeHits % 5 === 0) cb1Heal(game.player, 1);\n'
        '      }\n'
        '      // 寒霜药瓶：暴击减速 2 秒\n'
        '      if (isCrit && itemCnt(\'frost_flask\') > 0) {\n'
        '        enemy.slowTimer = Math.max(enemy.slowTimer || 0, 2.0);\n'
        '      }\n'
        '      // 精准 6 件：暴击击杀溅射\n'
        '      if (killed && isCrit && !_inSplash && hasSyn6(\'精准\')) {',
        'm7b_coop_atk_isolate',
    )
    txt = replace_once(
        txt,
        '          t.x += (tx - t.x) * Math.min(1, dt * 8);\n'
        '          t.y += (ty - t.y) * Math.min(1, dt * 8);',
        '          t.x = clamp(t.x + (tx - t.x) * Math.min(1, dt * 8), -HALF_ARENA + 28, HALF_ARENA - 28);\n'
        '          t.y = clamp(t.y + (ty - t.y) * Math.min(1, dt * 8), -HALF_ARENA + 28, HALF_ARENA - 28); // [AUDITFIX] COMBAT-05',
        'm7b_drone_clamp',
    )

    # 17. [M8] 和平土豆放生快照(含队友) + 铁头队友冲撞 + 站桩/无武器队友判断 + 爆破范围归属 + 每日挑战禁辅助 + 第 1 波清冷却
    txt = replace_once(
        txt,
        '    function canFireWeapons() {\n'
        '      if (!charRuleOn || !game || !game.player) return true;\n'
        '      const cid = curCharId();\n'
        '      if (cid === \'ironhead\' || cid === \'pacifist\') return false;\n'
        '      if (cid === \'turretbro\') {\n'
        '        const spd = Math.hypot(game.player.vx || 0, game.player.vy || 0);\n'
        '        if (spd > 16) return false;\n'
        '      }\n'
        '      return true;\n'
        '    }',
        '    function canFireWeapons(actor) { // [AUDITFIX] PHYS-13 支持联机队友判断 noWeapons/turretbro\n'
        '      if (!charRuleOn || !game) return true;\n'
        '      const a = actor || game.player;\n'
        '      if (!a) return true;\n'
        '      const cid = actor ? actor.charId : curCharId();\n'
        '      if (cid === \'ironhead\' || cid === \'pacifist\') return false;\n'
        '      if (cid === \'turretbro\') {\n'
        '        const spd = Math.hypot(a.vx || 0, a.vy || 0);\n'
        '        if (spd > 16) return false;\n'
        '      }\n'
        '      return true;\n'
        '    }',
        'm8_can_fire_actor',
    )
    txt = replace_once(
        txt,
        '    function adjustWeaponStats(ws, wInst) {\n'
        '      if (!charRuleOn || !ws || !ws.def) return ws;\n'
        '      const cid = curCharId();',
        '    function adjustWeaponStats(ws, wInst, ownerCid) {\n'
        '      if (!charRuleOn || !ws || !ws.def) return ws;\n'
        '      const cid = ownerCid || curCharId(); // [AUDITFIX] COMBAT-07 支持队友角色修正',
        'm8_weapon_stats_owner',
    )
    txt = replace_once(
        txt,
        '    function adjustSplashRadius(r) {\n'
        '      if (!charRuleOn || !r) return r;\n'
        '      if (curCharId() === \'demoman\') return Math.round(r * 1.40);\n'
        '      return r;\n'
        '    }',
        '    function adjustSplashRadius(r, ownerCid) { // [AUDITFIX] COMBAT-08 按开火者角色算爆破范围\n'
        '      if (!charRuleOn || !r) return r;\n'
        '      const cid = ownerCid || curCharId();\n'
        '      if (cid === \'demoman\') return Math.round(r * 1.40);\n'
        '      return r;\n'
        '    }',
        'm8_splash_owner',
    )
    txt = replace_once(
        txt,
        '    function onExplosion(x, y, radius, dmg) {\n'
        '      if (!charRuleOn || curCharId() !== \'demoman\' || !game || !game.player) return;',
        '    function onExplosion(x, y, radius, dmg) {\n'
        '      if (!charRuleOn || curCharId() !== \'demoman\' || !game || !game.player || (typeof CB1_ATK !== \'undefined\' && CB1_ATK)) return; // [AUDITFIX] COMBAT-08',
        'm8_explosion_isolate',
    )
    txt = replace_once(
        txt,
        '    function onEnemyDamaged(enemy, isCrit, killed) {\n'
        '      if (!charRuleOn || !enemy) return;\n'
        '      if (isCrit && curCharId() === \'detective\' && _detDropCd <= 0) {',
        '    function onEnemyDamaged(enemy, isCrit, killed) {\n'
        '      if (!charRuleOn || !enemy || (typeof CB1_ATK !== \'undefined\' && CB1_ATK)) return; // [AUDITFIX] COMBAT-08\n'
        '      if (isCrit && curCharId() === \'detective\' && _detDropCd <= 0) {',
        'm8_detective_isolate',
    )
    txt = replace_once(
        txt,
        '      } else if (p._m8Hit) {\n'
        '        p._m8Hit = null;\n'
        '      }\n'
        '    }',
        '      } else if (p._m8Hit) {\n'
        '        p._m8Hit = null;\n'
        '      }\n'
        '      // [AUDITFIX] PHYS-13 联机铁头队友冲刺冲撞巨伤\n'
        '      if (charRuleOn && Array.isArray(game.allies)) {\n'
        '        for (const al of game.allies) {\n'
        '          if (!al || al.dead || al.charId !== \'ironhead\') continue;\n'
        '          if ((al.dashTime || 0) > 0) {\n'
        '            if (!al._m8Hit) al._m8Hit = new Set();\n'
        '            const dmg = al._m8IronDmg || (40 + (game.wave || 1) * 14);\n'
        '            const prevAtk = CB1_ATK; CB1_ATK = al;\n'
        '            for (const en of [...game.enemies]) {\n'
        '              if (en.dead || al._m8Hit.has(en.eid)) continue;\n'
        '              if (Math.hypot(en.x - al.x, en.y - al.y) < (al.radius || 22) + en.radius + 26) {\n'
        '                al._m8Hit.add(en.eid);\n'
        '                damageEnemy(en, dmg, 20, 1.6, 150, al.x, al.y);\n'
        '                game.rings.push({ x: en.x, y: en.y, r: 10, maxR: 54, color: \'#cbd5e1\', life: 0.2, maxLife: 0.2 });\n'
        '              }\n'
        '            }\n'
        '            CB1_ATK = prevAtk;\n'
        '          } else if (al._m8Hit) {\n'
        '            al._m8Hit = null;\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '    }',
        'm8_ironhead_allies',
    )
    txt = replace_once(
        txt,
        '    function onWaveStart(waveNum) {\n'
        '      _stillSec = 0;\n'
        '      _waveKillsStart = (game && game.kills) || 0;',
        '    function onWaveStart(waveNum) {\n'
        '      _stillSec = 0;\n'
        '      if (waveNum === 1) { _selfBoomCd = 0; _detDropCd = 0; } // [AUDITFIX] FLOW-10\n'
        '      _waveKillsStart = (game && game.kills) || 0;',
        'm8_reset_cds_w1',
    )
    txt = replace_once(
        txt,
        '      if (charRuleOn && cid === \'pacifist\') {\n'
        '        const alive = (game.enemies || []).filter(e => !e.dead).length;\n'
        '        if (alive > 0) {\n'
        '          const matGain = alive * 2;\n'
        '          const xpGain = alive * 3;\n'
        '          game.materials += matGain;\n'
        '          gainXp(xpGain);\n'
        '          showToast(`和平结账：放生 ${alive} 只怪，获得 +${matGain} 材料`);\n'
        '        }\n'
        '      }',
        '      const _aliveSnap = (typeof game._m8AliveAtWaveEnd === \'number\') ? game._m8AliveAtWaveEnd : (game.enemies || []).filter(e => !e.dead).length;\n'
        '      game._m8AliveAtWaveEnd = undefined; // [AUDITFIX] PHYS-02/COMBAT-07 使用波尾清空前快照并同步给和平队友\n'
        '      if (charRuleOn && cid === \'pacifist\' && _aliveSnap > 0) {\n'
        '        const matGain = _aliveSnap * 2, xpGain = _aliveSnap * 3;\n'
        '        game.materials += matGain;\n'
        '        gainXp(xpGain);\n'
        '        showToast(`和平结账：放生 ${_aliveSnap} 只怪，获得 +${matGain} 材料`);\n'
        '      }\n'
        '      if (charRuleOn && _aliveSnap > 0 && Array.isArray(game.allies)) {\n'
        '        for (const al of game.allies) {\n'
        '          if (!al || al.charId !== \'pacifist\') continue;\n'
        '          al.materials = (al.materials || 0) + _aliveSnap * 2;\n'
        '          al.xp = (al.xp || 0) + _aliveSnap * 3;\n'
        '          while (al.xpNeeded > 0 && al.xp >= al.xpNeeded) { al.xp -= al.xpNeeded; cb1AllyLevelUp(al); }\n'
        '        }\n'
        '      }',
        'm8_pacifist_snapshot',
    )
    txt = replace_once(
        txt,
        '    function enemyHpFactor() { return dangerOn ? (assist.hp / 100) : 1; }\n'
        '    function enemyDmgFactor(dCfg) {\n'
        '      const dm = (dangerOn && dCfg && dCfg.dmgMult) ? dCfg.dmgMult : 1.0;\n'
        '      return dm * (dangerOn ? (assist.dmg / 100) : 1.0);\n'
        '    }',
        '    function enemyHpFactor() { if (game && game._m6Daily) return 1; return dangerOn ? (assist.hp / 100) : 1; } // [AUDITFIX] PHYS-10 每日挑战禁辅助\n'
        '    function enemyDmgFactor(dCfg) {\n'
        '      const dm = (dangerOn && dCfg && dCfg.dmgMult) ? dCfg.dmgMult : 1.0;\n'
        '      if (game && game._m6Daily) return dm;\n'
        '      return dm * (dangerOn ? (assist.dmg / 100) : 1.0);\n'
        '    }',
        'm8_daily_no_assist',
    )

    # 18. [FLOW-10] SFX.resetRun()
    txt = replace_once(
        txt,
        '      init() { A.unlock(); S.startBgm(); },',
        '      init() { A.unlock(); S.startBgm(); },\n'
        '      resetRun() { bossSeenAt = -1e9; wrathUntil = 0; heavyUntil = 0; lastBoom = 0; }, // [AUDITFIX] FLOW-10',
        'sfx_reset_run',
    )

    # 19. [PHYS-05][PERF-14] getEffectiveStats 夹紧 maxHp >= 1 + 完整依赖签名帧级缓存
    txt = replace_once(
        txt,
        '  function getEffectiveStats() {\n'
        '    const eff = { ...game.stats };\n'
        '    for (const syn of getActiveSynergies()) {\n'
        '      if (syn.lv > 0 && syn.def) syn.def.apply(eff, syn.lv);\n'
        '    }\n'
        '    if (game && game.player && game.player.rangerBuffTimer > 0) {\n'
        '      eff.attackSpeed = (eff.attackSpeed || 0) + 40;\n'
        '    }\n'
        '    if (game && game.player && game.player._mega) { eff.attackSpeed = (eff.attackSpeed || 0) + 12; eff.speedPct = (eff.speedPct || 0) + 6; } // [SHOP_DEPTH] 应援喇叭（房主本机）\n'
        '    cb1StaticMods(eff, game.char ? game.char.id : \'balanced\', game.cb1Talent || null, game.weapons); // [CHARS_B1] 角色规则常驻加成/代价\n'
        '    if (game.player) eff.speedPct = (eff.speedPct || 0) + cb1DynSpd(game.player);\n'
        '    M7B.applyDynamicStats(eff); /* [TAG_SET][ITEM_TRADE] */\n'
        '    M8.applyStaticMods(eff, game.char ? game.char.id : \'balanced\'); /* [CHAR_RULE] */\n'
        '    return eff;\n'
        '  }',
        '  let _effCache = null, _effSig = \'\';\n'
        '  function getEffectiveStats() { // [AUDITFIX] PHYS-05 maxHp>=1 + PERF-14 同帧完整签名缓存\n'
        '    const _inPlay = (typeof state !== \'undefined\' && state === \'playing\' && game && game.player);\n'
        '    if (_inPlay && typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) {\n'
        '      const p = game.player, gs = game.stats || {};\n'
        '      let wSig = 0; if (game.weapons) for (let wi = 0; wi < game.weapons.length; wi++) wSig = wSig * 31 + (game.weapons[wi].tier || 1) + (game.weapons[wi].evolved ? 7 : 0);\n'
        '      const sig = (game.animTime || 0) + \'|\' + (game.char ? game.char.id : \'\') + \'|\' + (game.weapons ? game.weapons.length : 0) + \':\' + wSig + \'|\' + (game.items ? game.items.length : 0) + \'|\' + Math.floor(p.hp || 0) + \'|\' + (game.materials || 0) + \'|\' + (gs.maxHp || 0) + \'|\' + (gs.armor || 0) + \'|\' + (gs.speedPct || 0) + \'|\' + (gs.dmgPct || 0) + \'|\' + (gs.crit || 0) + \'|\' + (gs.attackSpeed || 0) + \'|\' + (p.rangerBuffTimer > 0 ? 1 : 0) + \'|\' + (p._mega ? 1 : 0) + \'|\' + (Math.hypot(p.vx || 0, p.vy || 0) > 16 ? 1 : 0) + \'|\' + ((p.shield || 0) > 0 ? 1 : 0) + \'|\' + ((typeof M7B !== \'undefined\' && M7B.st && M7B.st.sodaTimer > 0) ? 1 : 0);\n'
        '      if (_effCache && _effSig === sig) { AUDITFIX.st.effCacheHits++; return _effCache; }\n'
        '      AUDITFIX.st.effCacheMiss++;\n'
        '      _effSig = sig;\n'
        '    }\n'
        '    const eff = { ...game.stats };\n'
        '    for (const syn of getActiveSynergies()) {\n'
        '      if (syn.lv > 0 && syn.def) syn.def.apply(eff, syn.lv);\n'
        '    }\n'
        '    if (game && game.player && game.player.rangerBuffTimer > 0) {\n'
        '      eff.attackSpeed = (eff.attackSpeed || 0) + 40;\n'
        '    }\n'
        '    if (game && game.player && game.player._mega) { eff.attackSpeed = (eff.attackSpeed || 0) + 12; eff.speedPct = (eff.speedPct || 0) + 6; }\n'
        '    cb1StaticMods(eff, game.char ? game.char.id : \'balanced\', game.cb1Talent || null, game.weapons);\n'
        '    if (game.player) eff.speedPct = (eff.speedPct || 0) + cb1DynSpd(game.player);\n'
        '    M7B.applyDynamicStats(eff);\n'
        '    M8.applyStaticMods(eff, game.char ? game.char.id : \'balanced\');\n'
        '    eff.maxHp = Math.max(1, Math.round(eff.maxHp || 1)); // [AUDITFIX] PHYS-05 豆苗防 maxHp <= 0\n'
        '    if (_inPlay && typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) _effCache = eff;\n'
        '    return eff;\n'
        '  }',
        'effective_stats_clamp_cache',
    )

    # 20. [PHYS-13][COMBAT-08][COMBAT-05][PHYS-19][ECON-12] cb1AllyInit 尊 noWeapons + CB1 倒地不回血 + 炮台读 eff/夹紧/对象池 + 队友再生受枯萎荒原减半 + sdUndo/sdOnDashEnd
    txt = replace_once(
        txt,
        '    al.weapons = [createWeaponInstance(wid, 1)];',
        '    al.weapons = ch.noWeapons ? [] : [createWeaponInstance(wid, 1)]; // [AUDITFIX] PHYS-13 防止覆盖无武器特工(ironhead/pacifist)',
        'cb1_ally_init_noweapons',
    )
    txt = replace_once(
        txt,
        '  function cb1Heal(o, n) {\n'
        '    o = o || game.player;\n'
        '    const mx = cb1MaxHp(o);',
        '  function cb1Heal(o, n) {\n'
        '    o = o || game.player;\n'
        '    if (!o || o.dead || (cb1IsP(o) && typeof REV !== \'undefined\' && REV && REV.isDown && REV.isDown(0))) return; // [AUDITFIX] COMBAT-08 倒地不回血\n'
        '    const mx = cb1MaxHp(o);',
        'cb1_heal_down_guard',
    )
    txt = replace_once(
        txt,
        '      const hv = cb1IsP(o) ? (game.stats.harvesting || 0) : ((o.stats && o.stats.harvesting) || 0);',
        '      const hv = cb1IsP(o) ? (getEffectiveStats().harvesting || 0) : ((o.stats && o.stats.harvesting) || 0); // [AUDITFIX] PHYS-19',
        'cb1_turret_dmg_eff',
    )
    txt = replace_once(
        txt,
        '          for (const spread of [-0.14, 0, 0.14]) {\n'
        '            game.bullets.push({ x: t.x + Math.cos(ang) * 14, y: t.y + Math.sin(ang) * 14, vx: Math.cos(ang + spread) * 680, vy: Math.sin(ang + spread) * 680,\n'
        '              dmg: cb1TurretDmg(t), crit, critMult: 1.5, pierce: 0, life: 0.72, radius: 5, color: \'#22d3ee\', hitSet: new Set(), own: t.own || null, cb1Turret: true });\n'
        '          }',
        '          const _afCb = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '          const _cbx = clamp(t.x + Math.cos(ang) * 14, -HALF_ARENA + 4, HALF_ARENA - 4), _cby = clamp(t.y + Math.sin(ang) * 14, -HALF_ARENA + 4, HALF_ARENA - 4);\n'
        '          for (const spread of [-0.14, 0, 0.14]) {\n'
        '            const cfg = { x: _cbx, y: _cby, vx: Math.cos(ang + spread) * 680, vy: Math.sin(ang + spread) * 680, dmg: cb1TurretDmg(t), crit, critMult: 1.5, pierce: 0, life: 0.72, radius: 5, color: \'#22d3ee\', own: t.own || null, cb1Turret: true };\n'
        '            game.bullets.push(_afCb ? _afCb.allocBullet(cfg) : Object.assign(cfg, { hitSet: new Set() })); // [AUDITFIX] COMBAT-05/HPERF-05\n'
        '          }',
        'cb1_dash_turret_pool_clamp',
    )
    txt = replace_once(
        txt,
        '      if (d > 2) { t.x += dx / d * Math.min(sp, d); t.y += dy / d * Math.min(sp, d); }',
        '      if (d > 2) { t.x = clamp(t.x + dx / d * Math.min(sp, d), -HALF_ARENA + 28, HALF_ARENA - 28); t.y = clamp(t.y + dy / d * Math.min(sp, d), -HALF_ARENA + 28, HALF_ARENA - 28); } // [AUDITFIX] COMBAT-05',
        'cb1_turret_clamp',
    )
    txt = replace_once(
        txt,
        '    al.regenAcc = (al.regenAcc || 0) + r * 0.32 * dt;',
        '    al.regenAcc = (al.regenAcc || 0) + r * 0.32 * S2.healMult() * dt; // [AUDITFIX] ECON-12 枯萎荒原减半',
        'cb1_ally_regen_wither',
    )
    txt = replace_once(
        txt,
        '      else { const i = game.items.lastIndexOf(u.itemId); if (i >= 0) game.items.splice(i, 1); sdApplyItemEffects(sdItemDef(u.itemId), -1); }',
        '      else { const i = game.items.lastIndexOf(u.itemId); if (i >= 0) { game.items.splice(i, 1); game.items._ver = (game.items._ver || 0) + 1; delete game.items._uCache; delete game.items._rigSet; } sdApplyItemEffects(sdItemDef(u.itemId), -1); } // [AUDITFIX] COOP-06 撤销刷新道具缓存',
        'sd_undo_invalidate_item_cache',
    )
    txt = replace_once(
        txt,
        '      game.turrets.push({ x: o.x, y: o.y, cd: 0.2, angle: 0, dmg: (10 + (game.wave || 1) * 2.5) * SD.drop.dmgRatio, sdTemp: true, sdOwner: slot, life, maxLife: life });',
        '      game.turrets.push({ x: clamp(o.x, -HALF_ARENA + 28, HALF_ARENA - 28), y: clamp(o.y, -HALF_ARENA + 28, HALF_ARENA - 28), cd: 0.2, angle: 0, dmg: (10 + (game.wave || 1) * 2.5) * SD.drop.dmgRatio, sdTemp: true, sdOwner: slot, life, maxLife: life }); // [AUDITFIX] COMBAT-05',
        'sd_temp_turret_clamp',
    )

    # 21. [PERF-11] RA.raMats 按需克隆 + RA.fx 空时跳过 filter + raLedgerUi 缓存脏检查
    txt = replace_once(
        txt,
        '    // 收账：掌柜冲刺（速度 > 450）路过时消失的材料 → 拖尾飞向掌柜（coin_trail_0/1/2 随机，按速度方向旋转）\n'
        '    const ents = raEnts(), mats = raMats(), cr = (CB1.RULE.shopkeeper && CB1.RULE.shopkeeper.collect_r) || 72;\n'
        '    if (RA.prevMats && dt > 0) {\n'
        '      for (const e of ents) {\n'
        '        const pv = RA.prevPos[e.k]; if (!pv || e.cid !== \'shopkeeper\') continue;\n'
        '        const sp = Math.hypot(e.x - pv.x, e.y - pv.y) / dt; if (sp < 450) continue;\n'
        '        let n = 0;\n'
        '        for (const m of RA.prevMats) {\n'
        '          if (n >= 10) break;\n'
        '          if (Math.min(Math.hypot(m[0] - e.x, m[1] - e.y), Math.hypot(m[0] - pv.x, m[1] - pv.y)) > cr + 24) continue;\n'
        '          if (mats.some(c => Math.abs(c[0] - m[0]) < 14 && Math.abs(c[1] - m[1]) < 14)) continue;\n'
        '          n++; RA.stats.coin++; RA.fx.push({ k: \'coin\', img: \'ra_coin_trail_\' + ((Math.random() * 3) | 0), x0: m[0], y0: m[1], ek: e.k, life: 0.3, max: 0.3 });\n'
        '        }\n'
        '      }\n'
        '    }\n'
        '    RA.prevMats = mats; RA.prevPos = {}; for (const e of ents) RA.prevPos[e.k] = { x: e.x, y: e.y };\n'
        '    if (RA.fx.length > 60) RA.fx.splice(0, RA.fx.length - 60);\n'
        '    for (const f of RA.fx) f.life -= dt;\n'
        '    RA.fx = RA.fx.filter(f => f.life > 0);',
        '    // 收账：仅场上存在掌柜时采集材料快照 [AUDITFIX] PERF-11\n'
        '    const ents = raEnts();\n'
        '    const hasSk = ents.some(e => e.cid === \'shopkeeper\');\n'
        '    if (hasSk) {\n'
        '      const mats = raMats(), cr = (CB1.RULE.shopkeeper && CB1.RULE.shopkeeper.collect_r) || 72;\n'
        '      if (RA.prevMats && dt > 0) {\n'
        '        for (const e of ents) {\n'
        '          const pv = RA.prevPos[e.k]; if (!pv || e.cid !== \'shopkeeper\') continue;\n'
        '          const sp = Math.hypot(e.x - pv.x, e.y - pv.y) / dt; if (sp < 450) continue;\n'
        '          let n = 0;\n'
        '          for (const m of RA.prevMats) {\n'
        '            if (n >= 10) break;\n'
        '            if (Math.min(Math.hypot(m[0] - e.x, m[1] - e.y), Math.hypot(m[0] - pv.x, m[1] - pv.y)) > cr + 24) continue;\n'
        '            if (mats.some(c => Math.abs(c[0] - m[0]) < 14 && Math.abs(c[1] - m[1]) < 14)) continue;\n'
        '            n++; RA.stats.coin++; RA.fx.push({ k: \'coin\', img: \'ra_coin_trail_\' + ((Math.random() * 3) | 0), x0: m[0], y0: m[1], ek: e.k, life: 0.3, max: 0.3 });\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '      RA.prevMats = mats; RA.prevPos = {}; for (const e of ents) RA.prevPos[e.k] = { x: e.x, y: e.y };\n'
        '    } else { RA.prevMats = null; }\n'
        '    if (RA.fx.length) {\n'
        '      if (RA.fx.length > 60) RA.fx.splice(0, RA.fx.length - 60);\n'
        '      for (let i = RA.fx.length - 1; i >= 0; i--) { RA.fx[i].life -= dt; if (RA.fx[i].life <= 0) RA.fx.splice(i, 1); }\n'
        '    }',
        'ra_skip_non_shopkeeper',
    )
    txt = replace_once(
        txt,
        '  function raLedgerUi() {\n'
        '    const d = typeof cb1InDebt === \'function\' && cb1InDebt();\n'
        '    let h = document.getElementById(\'raHudLedger\');\n'
        '    const mt = document.getElementById(\'matText\');\n'
        '    if (!h && mt) { h = document.createElement(\'img\'); h.id = \'raHudLedger\'; h.className = \'ra-ledger\'; h.alt = \'\'; h.src = RA_ART + \'ui/ledger%402x.webp\'; mt.parentNode.insertBefore(h, mt.nextSibling); }\n'
        '    if (h) h.style.display = d ? \'\' : \'none\';\n'
        '  }',
        '  let _raLedgerEl = null, _raLedgerVis = null;\n'
        '  function raLedgerUi() { // [AUDITFIX] PERF-11 脏检查\n'
        '    const d = typeof cb1InDebt === \'function\' && cb1InDebt();\n'
        '    if (_raLedgerEl && _raLedgerEl.isConnected && _raLedgerVis === d) return;\n'
        '    if (!_raLedgerEl || !_raLedgerEl.isConnected) {\n'
        '      _raLedgerEl = document.getElementById(\'raHudLedger\');\n'
        '      const mt = document.getElementById(\'matText\');\n'
        '      if (!_raLedgerEl && mt) { _raLedgerEl = document.createElement(\'img\'); _raLedgerEl.id = \'raHudLedger\'; _raLedgerEl.className = \'ra-ledger\'; _raLedgerEl.alt = \'\'; _raLedgerEl.src = RA_ART + \'ui/ledger%402x.webp\'; mt.parentNode.insertBefore(_raLedgerEl, mt.nextSibling); }\n'
        '    }\n'
        '    if (_raLedgerEl) { _raLedgerEl.style.display = d ? \'\' : \'none\'; _raLedgerVis = d; }\n'
        '  }',
        'ra_ledger_dirty_check',
    )

    # 22. [PHYS-03][PHYS-04][COOP-05][ECON-13][REND-03][REND-05] SHOP_DEPTH 全部修复
    txt = replace_once(
        txt,
        '    recycle: { rate: { 1: 0.40, 2: 0.45, 3: 0.50 }, min: 3, undoMs: 4000 },\n'
        '    melt: { layers: { 1: 1, 2: 2, 3: 3 }, maxQ: 3, dmgPerQ: 0.10, svTransfer: 0.5 },',
        '    recycle: { rate: { 1: 0.40, 2: 0.45, 3: 0.50, 4: 0.55 }, min: 3, undoMs: 4000 }, // [AUDITFIX] PHYS-04\n'
        '    melt: { layers: { 1: 1, 2: 2, 3: 3, 4: 3 }, maxQ: 3, dmgPerQ: 0.10, svTransfer: 0.5 },',
        'sd_t4_recycle_melt',
    )
    txt = replace_once(
        txt,
        '    if (ws.length >= M8.maxWeaponSlots() && !canMergeWeapon(id, t)) return 0;',
        '    const _maxW = M8.maxWeaponSlots();\n'
        '    if (_maxW <= 0) return 0;\n'
        '    if (_maxW > 1 && ws.length >= _maxW && !canMergeWeapon(id, t)) return 0; // [AUDITFIX] PHYS-03 独臂 1 槽放开武器刷新',
        'sd_famweight_onearm',
    )
    txt = replace_once(
        txt,
        '    return Math.max(SD.recycle.min, Math.floor(SD.recycle.rate[inst.tier || 1] * sv * Math.sqrt(sdPI(game.wave || 1))));',
        '    const _rr = SD.recycle.rate[inst.tier || 1] || 0.50; // [AUDITFIX] PHYS-04 兜底防 NaN\n'
        '    return Math.max(SD.recycle.min, Math.floor(_rr * sv * Math.sqrt(sdPI(game.wave || 1))));',
        'sd_sell_value_fallback',
    )
    txt = replace_once(
        txt,
        '  function sdShopLocked() { return net.mode === \'client\' && ShopNPC.active && ShopNPC.timeLeft <= 0; }',
        '  function sdShopLocked() { return net.mode === \'client\' && (net.clientReady || (ShopNPC.active && ShopNPC.timeLeft <= 0)); } // [AUDITFIX] COOP-05 客机 Ready 锁交易防零元购刷钱',
        'sd_shop_locked_ready',
    )
    txt = replace_once(
        txt,
        '    game.weapons.forEach((w, j) => {\n'
        '      if (j === idx || w.id !== src.id) return;\n'
        '      if (!best || (w.q || 0) < (best.q || 0) || ((w.q || 0) === (best.q || 0) && w.tier > best.tier)) best = w;\n'
        '    });',
        '    game.weapons.forEach((w, j) => {\n'
        '      if (j === idx || w.id !== src.id || (w.q || 0) >= SD.melt.maxQ) return; // [AUDITFIX] ECON-13 过滤已满淬火\n'
        '      if (!best || (w.q || 0) < (best.q || 0) || ((w.q || 0) === (best.q || 0) && w.tier > best.tier)) best = w;\n'
        '    });',
        'sd_melt_filter_full',
    )
    txt = replace_once(
        txt,
        '    target.q = Math.min(SD.melt.maxQ, (target.q || 0) + SD.melt.layers[src.tier || 1]);',
        '    target.q = Math.min(SD.melt.maxQ, (target.q || 0) + (SD.melt.layers[src.tier || 1] || 3)); // [AUDITFIX] PHYS-04',
        'sd_melt_layers_fallback',
    )
    txt = replace_once(
        txt,
        '    ctx.save();\n'
        '    let _rgA = 1;',
        '    ctx.save();\n'
        '    try { // [AUDITFIX] REND-03 防损坏图片异常跳过 restore\n'
        '    let _rgA = 1;',
        'sd_drawmega_try',
    )
    txt = replace_once(
        txt,
        '      if (_icM && HAND_DRAWN_IMGS.item_megaphone && HAND_DRAWN_IMGS.item_megaphone.complete) {\n'
        '        const tw = ctx.measureText(txt).width;\n'
        '        ctx.drawImage(HAND_DRAWN_IMGS.item_megaphone, p.x + 9 - tw / 2 - 20, p.y + 37, 17, 17);\n'
        '      } /* [ICON1] */\n'
        '    }\n'
        '    ctx.restore();',
        '      if (_icM && HAND_DRAWN_IMGS.item_megaphone && HAND_DRAWN_IMGS.item_megaphone.complete && HAND_DRAWN_IMGS.item_megaphone.naturalWidth > 0) {\n'
        '        const tw = ctx.measureText(txt).width;\n'
        '        ctx.drawImage(HAND_DRAWN_IMGS.item_megaphone, p.x + 9 - tw / 2 - 20, p.y + 37, 17, 17);\n'
        '      } /* [ICON1][AUDITFIX] */\n'
        '    }\n'
        '    } finally { ctx.restore(); }',
        'sd_drawmega_finally',
    )
    txt = replace_once(
        txt,
        '    return { rect, fit, maxLocalW, wrap, invalidate() { cache = null; } };',
        '    return { rect, fit, maxLocalW, wrap, invalidate() { cache = null; cvRect = null; at = 0; cvAt = 0; } }; // [AUDITFIX] REND-05',
        'bubblesafe_invalidate',
    )

    # 23. [COMBAT-07] createWeaponInstance 允许保留 T4（联机客机 T4 不降 T3）
    txt = replace_once(
        txt,
        '      tier: Math.min(tier, MAX_WEAPON_TIER),',
        '      tier: Math.max(1, Math.min(tier || 1, 4)), // [AUDITFIX] COMBAT-07 允许保留 T4 进化阶级',
        'weapon_inst_allow_t4',
    )

    # 24. [FLOW-01][FLOW-05][FLOW-06] 统一 clearAllInput() + Esc/Space 优先级 + 非左键忽略 + lostpointercapture
    txt = replace_once(
        txt,
        '  window.addEventListener(\'keydown\', e => {\n'
        '    keys[e.code] = true;\n'
        '    if (e.code === \'Escape\' && (state === \'playing\' || state === \'paused\')) {\n'
        '      togglePause();\n'
        '    }\n'
        '    if (e.code === \'Space\' && state === \'playing\') {\n'
        '      e.preventDefault();\n'
        '      triggerDash();\n'
        '    }\n'
        '  });',
        '  function clearAllInput() { // [AUDITFIX] FLOW-05 统一清空键鼠/触控/吸血按住态\n'
        '    Object.keys(keys).forEach(k => { keys[k] = false; });\n'
        '    endJoystick({});\n'
        '    try { if (typeof vdState !== \'undefined\') vdState.btnHold = false; } catch (e) {}\n'
        '  }\n'
        '  window.addEventListener(\'keydown\', e => {\n'
        '    keys[e.code] = true;\n'
        '    if (e.code === \'Escape\') { // [AUDITFIX] FLOW-01/06 多层弹窗 Esc 优先级防穿透\n'
        '      const _m6c = document.getElementById(\'m6CodexOverlay\');\n'
        '      if (_m6c && _m6c.style.display === \'flex\') { e.preventDefault(); e.stopImmediatePropagation(); _m6c.style.display = \'none\'; return; }\n'
        '      const _m6d = document.getElementById(\'m6DailyOverlay\');\n'
        '      if (_m6d && _m6d.style.display === \'flex\') { e.preventDefault(); e.stopImmediatePropagation(); _m6d.style.display = \'none\'; return; }\n'
        '      if (document.getElementById(\'pnOverlay\')) return;\n'
        '      const _blk = [[\'paSettingsOverlay\', \'active\'], [\'cb1TaskOv\', \'on\'], [\'lbOverlay\', \'on\'], [\'saveImgLayer\', \'on\'], [\'lfConfirm\', \'on\']];\n'
        '      if (_blk.some(([id, cls]) => { const el = document.getElementById(id); return el && el.classList.contains(cls); })) return;\n'
        '      if (typeof ShopNPC !== \'undefined\' && ShopNPC.active && ShopNPC.S && ShopNPC.S.uiOpen) return;\n'
        '      if (state === \'playing\' || state === \'paused\') togglePause();\n'
        '    }\n'
        '    if (e.code === \'Space\' && state === \'playing\') {\n'
        '      if (typeof ShopNPC !== \'undefined\' && ShopNPC.active && ShopNPC.S && ShopNPC.S.uiOpen) return; // [AUDITFIX] FLOW-01 开店期按 Space 不冲刺\n'
        '      e.preventDefault();\n'
        '      triggerDash();\n'
        '    }\n'
        '  });',
        'keydown_esc_space_fix',
    )
    txt = replace_once(
        txt,
        '  canvas.addEventListener(\'pointerdown\', e => {\n'
        '    SFX.init();\n'
        '    if (state !== \'playing\') return;',
        '  canvas.addEventListener(\'pointerdown\', e => {\n'
        '    if (e.pointerType === \'mouse\' && e.button !== 0) return; // [AUDITFIX] FLOW-05 忽略非左键防卡摇杆\n'
        '    SFX.init();\n'
        '    if (state !== \'playing\') return;',
        'canvas_ignore_nonleft_btn',
    )
    txt = replace_once(
        txt,
        '  canvas.addEventListener(\'pointerup\', endJoystick);\n'
        '  canvas.addEventListener(\'pointercancel\', endJoystick);\n'
        '  window.addEventListener(\'blur\', () => {\n'
        '    Object.keys(keys).forEach(k => keys[k] = false);\n'
        '    endJoystick({});\n'
        '  });\n'
        '  document.addEventListener(\'visibilitychange\', () => {\n'
        '    if (document.hidden && state === \'playing\' && !(BF1.coop && isCoopMode())) togglePause(); // [BUGFIX1] F2 联机切后台不暂停\n'
        '  });',
        '  canvas.addEventListener(\'pointerup\', endJoystick);\n'
        '  canvas.addEventListener(\'pointercancel\', endJoystick);\n'
        '  canvas.addEventListener(\'lostpointercapture\', endJoystick); // [AUDITFIX] FLOW-05\n'
        '  window.addEventListener(\'blur\', clearAllInput);\n'
        '  document.addEventListener(\'visibilitychange\', () => {\n'
        '    if (document.hidden) {\n'
        '      clearAllInput();\n'
        '      try { if (typeof ShopVoice !== \'undefined\') ShopVoice.stop(\'hidden\'); } catch (e) {} // [AUDITFIX] FLOW-12a\n'
        '      if (state === \'playing\' && !(BF1.coop && isCoopMode())) togglePause(); // [BUGFIX1] F2 联机切后台不暂停\n'
        '    }\n'
        '  });',
        'canvas_lostcapture_vis',
    )

    # 25. [PERF-09][HPERF-10] VFX2.dmgFloat 校验 _poolGen 防串字；onSnap 复用 Map
    txt = replace_once(
        txt,
        '        const f = enemy && enemy._v2f;\n'
        '        if (f && now - enemy._v2ft <= CAP.mergeWin && f.life > f.maxLife * 0.35 && /^\\d+$/.test(String(f.text))) {',
        '        const f = enemy && enemy._v2f;\n'
        '        if (f && f._poolGen === enemy._v2fg && now - enemy._v2ft <= CAP.mergeWin && f.life > f.maxLife * 0.35 && /^\\d+$/.test(String(f.text))) { // [AUDITFIX] PERF-09',
        'vfx2_poolgen_check',
    )
    txt = replace_once(
        txt,
        '        if (enemy && L.length) { enemy._v2f = nf; enemy._v2ft = now; }',
        '        if (enemy && L.length) { enemy._v2f = nf; enemy._v2ft = now; enemy._v2fg = nf ? nf._poolGen : 0; } // [AUDITFIX] PERF-09',
        'vfx2_poolgen_save',
    )
    txt = replace_once(
        txt,
        '        const D = data.d || [], prev = dropPrev, next = new Map(), fresh = [];',
        '        const D = data.d || [], prev = dropPrev; // [AUDITFIX] HPERF-10 复用双缓冲 Map\n'
        '        const next = VFX2._nextMap || (VFX2._nextMap = new Map()); next.clear();\n'
        '        const fresh = VFX2._freshArr || (VFX2._freshArr = []); fresh.length = 0;',
        'vfx2_onsnap_reuse_map',
    )
    txt = replace_once(
        txt,
        '        dropPrev = next; prevLen = D.length;',
        '        VFX2._nextMap = prev; dropPrev = next; prevLen = D.length; // [AUDITFIX] HPERF-10',
        'vfx2_onsnap_swap_map',
    )

    # 26. [REND-06][PHYS-18] FEEL1 视口裁剪对齐 CAM1.zoom() + 近战刀光角度对齐判定扇区
    txt = replace_once(
        txt,
        '          if (Math.abs(enemy.x - game.camera.x) > viewW / 2 + 30 || Math.abs(enemy.y - game.camera.y) > viewH / 2 + 30) return;',
        '          const _fz = (typeof PIXI1 !== \'undefined\' && PIXI1.CAM1) ? PIXI1.CAM1.zoom() : 1;\n'
        '          if (Math.abs(enemy.x - game.camera.x) > (viewW / _fz) / 2 + 30 || Math.abs(enemy.y - game.camera.y) > (viewH / _fz) / 2 + 30) return; // [AUDITFIX] REND-06',
        'feel1_onhit_zoom',
    )
    txt = replace_once(
        txt,
        '            const onScreen = list.some(ie => ie._wf > 0 && Math.abs(ie.rx - cx) < viewW / 2 + 30 && Math.abs(ie.ry - cy) < viewH / 2 + 30);',
        '            const _fz2 = (typeof PIXI1 !== \'undefined\' && PIXI1.CAM1) ? PIXI1.CAM1.zoom() : 1;\n'
        '            const onScreen = list.some(ie => ie._wf > 0 && Math.abs(ie.rx - cx) < (viewW / _fz2) / 2 + 30 && Math.abs(ie.ry - cy) < (viewH / _fz2) / 2 + 30); // [AUDITFIX] REND-06',
        'feel1_clienthits_zoom',
    )
    txt = replace_once(
        txt,
        '          ctx.beginPath(); ctx.arc(0, 0, sl.range * 0.86, -0.85, 0.85); ctx.stroke();',
        '          ctx.beginPath(); ctx.arc(0, 0, sl.range * 0.92, -1.12, 1.12); ctx.stroke(); // [AUDITFIX] PHYS-18 对齐 ±1.15 扇区',
        'feel1_slash_arc_align',
    )

    # 27. [PERF-10][FLOW-10] GFX1 / HITFX 切片释大图、切档清 Canvas、gradeTex 释背板、reset() 复位 lastStop 与 sceneIdx
    txt = replace_once(
        txt,
        '      const ok = () => { e.img = im; if (O.split) { try { e.fr = slice(im, e.r === \'2x\' ? 2 : 1); } catch (er) { e.fr = null; } } e.ok = true; st.loaded++; };',
        '      const ok = () => { e.img = im; if (O.split) { try { e.fr = slice(im, e.r === \'2x\' ? 2 : 1); if (e.fr) e.img = null; } catch (er) { e.fr = null; } } e.ok = true; st.loaded++; }; // [AUDITFIX] PERF-10 切片后释原大图',
        'gfx1_free_src_img',
    )
    txt = replace_once(
        txt,
        '          const fin = () => { e.img = im; try { if (cb) cb(e, im); } catch (er) {} e.ok = true; st.loaded++; };',
        '          const fin = () => { e.img = im; try { if (cb) cb(e, im); if (e.fr) e.img = null; } catch (er) {} e.ok = true; st.loaded++; }; // [AUDITFIX] PERF-10 切片后释原大图',
        'hitfx_free_src_img',
    )
    txt = replace_once(
        txt,
        '      if (k !== resCur) { resCur = k; for (const key in A) delete A[key]; }',
        '      if (k !== resCur) { // [AUDITFIX] PERF-10 切档清理旧 Canvas 背板\n'
        '        resCur = k;\n'
        '        const _freeFr = fr => { if (!Array.isArray(fr)) return; for (const x of fr) { if (Array.isArray(x)) _freeFr(x); else if (x && x.cv) { x.cv.width = 0; x.cv.height = 0; } } };\n'
        '        for (const key in A) { if (A[key] && A[key].fr) _freeFr(A[key].fr); delete A[key]; }\n'
        '        for (const ik in IMG) { if (ik.endsWith(\'@\' + (k === 2 ? 1 : 2))) { if (IMG[ik] && IMG[ik].fr) _freeFr(IMG[ik].fr); delete IMG[ik]; } }\n'
        '      }',
        'hitfx_free_old_res',
    )
    txt = replace_once(
        txt,
        '      for (const k in graded) if (+k !== i && +k !== scenePrev) delete graded[k];',
        '      for (const k in graded) if (+k !== i && +k !== scenePrev) { if (graded[k] && graded[k].cv) { graded[k].cv.width = 0; graded[k].cv.height = 0; } delete graded[k]; } // [AUDITFIX] PERF-10',
        'hitfx_free_graded',
    )
    txt = replace_once(
        txt,
        '      reset() { poolN = 0; OPEN.length = 0; crates.clear(); flashT = 0; lastWave = 0; scenePrev = -1; sceneT0 = -9; }',
        '      reset() { poolN = 0; OPEN.length = 0; crates.clear(); flashT = 0; lastStop = -9; lastWave = 0; scenePrev = -1; sceneT0 = -9; if (typeof game !== \'undefined\' && game && (game.wave || 1) <= 1) sceneIdx = 0; } // [AUDITFIX] FLOW-10',
        'hitfx_reset_full',
    )

    # 28. [HPERF-05] updateFx 改用 swapPop / 对象池
    txt = replace_once(
        txt,
        '  function updateFx(dt) {\n'
        '    for (let i = (game.particles || []).length - 1; i >= 0; i--) {\n'
        '      const pt = game.particles[i];\n'
        '      pt.x += pt.vx * dt; pt.y += pt.vy * dt; pt.life -= dt;\n'
        '      if (pt.life <= 0) game.particles.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.rings || []).length - 1; i >= 0; i--) {\n'
        '      game.rings[i].life -= dt;\n'
        '      if (game.rings[i].life <= 0) game.rings.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.muzzleFlashes || []).length - 1; i >= 0; i--) {\n'
        '      game.muzzleFlashes[i].life -= dt;\n'
        '      if (game.muzzleFlashes[i].life <= 0) game.muzzleFlashes.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.splats || []).length - 1; i >= 0; i--) {\n'
        '      game.splats[i].life -= dt;\n'
        '      if (game.splats[i].life <= 0) game.splats.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.shells || []).length - 1; i >= 0; i--) {\n'
        '      const sh = game.shells[i];\n'
        '      sh.life -= dt;\n'
        '      if (sh.life <= 0) { game.shells.splice(i, 1); continue; }\n'
        '      if (sh.vx != null) {\n'
        '        sh.x += (sh.vx || 0) * dt; sh.y += (sh.vy || 0) * dt;\n'
        '        if (sh.z != null) { sh.z += (sh.vz || 0) * dt; sh.vz = (sh.vz || 0) - 420 * dt; if (sh.z < 0) sh.z = 0; }\n'
        '        if (sh.rot != null && sh.spin != null) sh.rot += sh.spin * dt;\n'
        '      }\n'
        '    }\n'
        '    for (let i = (game.popAnims || []).length - 1; i >= 0; i--) {\n'
        '      game.popAnims[i].life -= dt;\n'
        '      if (game.popAnims[i].life <= 0) game.popAnims.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.dashGhosts || []).length - 1; i >= 0; i--) {\n'
        '      game.dashGhosts[i].life -= dt;\n'
        '      if (game.dashGhosts[i].life <= 0) game.dashGhosts.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.explosions || []).length - 1; i >= 0; i--) {\n'
        '      game.explosions[i].life -= dt;\n'
        '      if (game.explosions[i].life <= 0) game.explosions.splice(i, 1);\n'
        '    }\n'
        '    for (let i = (game.debris || []).length - 1; i >= 0; i--) {\n'
        '      const db = game.debris[i];\n'
        '      db.life -= dt;\n'
        '      if (db.life <= 0) { game.debris.splice(i, 1); continue; }\n'
        '      db.x += db.vx * dt; db.y += db.vy * dt;\n'
        '      db.z += db.vz * dt; db.vz -= 420 * dt;\n'
        '      if (db.z < 0) { db.z = 0; db.vz = Math.abs(db.vz) * 0.28; db.vx *= 0.45; db.vy *= 0.45; }\n'
        '    }\n'
        '    for (let i = (game.floatTexts || []).length - 1; i >= 0; i--) {\n'
        '      const ft = game.floatTexts[i];\n'
        '      ft.y += ft.vy * dt; ft.life -= dt;\n'
        '      if (ft.life <= 0) game.floatTexts.splice(i, 1);\n'
        '    }\n'
        '    enforceFxCaps();\n'
        '  }',
        '  function updateFx(dt) { // [AUDITFIX] HPERF-05 swapPop + 对象池零 splice 搬移\n'
        '    for (let i = (game.particles || []).length - 1; i >= 0; i--) {\n'
        '      const pt = game.particles[i];\n'
        '      pt.x += pt.vx * dt; pt.y += pt.vy * dt; pt.life -= dt;\n'
        '      if (pt.life <= 0) PERF3.swapPop(game.particles, i, \'particles\');\n'
        '    }\n'
        '    for (let i = (game.rings || []).length - 1; i >= 0; i--) {\n'
        '      game.rings[i].life -= dt;\n'
        '      if (game.rings[i].life <= 0) PERF3.swapPop(game.rings, i);\n'
        '    }\n'
        '    for (let i = (game.muzzleFlashes || []).length - 1; i >= 0; i--) {\n'
        '      game.muzzleFlashes[i].life -= dt;\n'
        '      if (game.muzzleFlashes[i].life <= 0) PERF3.swapPop(game.muzzleFlashes, i);\n'
        '    }\n'
        '    for (let i = (game.splats || []).length - 1; i >= 0; i--) {\n'
        '      game.splats[i].life -= dt;\n'
        '      if (game.splats[i].life <= 0) PERF3.swapPop(game.splats, i);\n'
        '    }\n'
        '    for (let i = (game.shells || []).length - 1; i >= 0; i--) {\n'
        '      const sh = game.shells[i];\n'
        '      sh.life -= dt;\n'
        '      if (sh.life <= 0) { PERF3.swapPop(game.shells, i); continue; }\n'
        '      if (sh.vx != null) {\n'
        '        sh.x += (sh.vx || 0) * dt; sh.y += (sh.vy || 0) * dt;\n'
        '        if (sh.z != null) { sh.z += (sh.vz || 0) * dt; sh.vz = (sh.vz || 0) - 420 * dt; if (sh.z < 0) sh.z = 0; }\n'
        '        if (sh.rot != null && sh.spin != null) sh.rot += sh.spin * dt;\n'
        '      }\n'
        '    }\n'
        '    for (let i = (game.popAnims || []).length - 1; i >= 0; i--) {\n'
        '      game.popAnims[i].life -= dt;\n'
        '      if (game.popAnims[i].life <= 0) PERF3.swapPop(game.popAnims, i);\n'
        '    }\n'
        '    for (let i = (game.dashGhosts || []).length - 1; i >= 0; i--) {\n'
        '      game.dashGhosts[i].life -= dt;\n'
        '      if (game.dashGhosts[i].life <= 0) PERF3.swapPop(game.dashGhosts, i);\n'
        '    }\n'
        '    for (let i = (game.explosions || []).length - 1; i >= 0; i--) {\n'
        '      game.explosions[i].life -= dt;\n'
        '      if (game.explosions[i].life <= 0) PERF3.swapPop(game.explosions, i);\n'
        '    }\n'
        '    for (let i = (game.debris || []).length - 1; i >= 0; i--) {\n'
        '      const db = game.debris[i];\n'
        '      db.life -= dt;\n'
        '      if (db.life <= 0) { PERF3.swapPop(game.debris, i); continue; }\n'
        '      db.x += db.vx * dt; db.y += db.vy * dt;\n'
        '      db.z += db.vz * dt; db.vz -= 420 * dt;\n'
        '      if (db.z < 0) { db.z = 0; db.vz = Math.abs(db.vz) * 0.28; db.vx *= 0.45; db.vy *= 0.45; }\n'
        '    }\n'
        '    for (let i = (game.floatTexts || []).length - 1; i >= 0; i--) {\n'
        '      const ft = game.floatTexts[i];\n'
        '      ft.y += ft.vy * dt; ft.life -= dt;\n'
        '      if (ft.life <= 0) PERF3.swapPop(game.floatTexts, i, \'floatTexts\');\n'
        '    }\n'
        '    enforceFxCaps();\n'
        '  }',
        'updatefx_swappop',
    )

    # 29. [FLOW-12a] ShopVoice 异步解码内二次校验 state === 'playing' + 后台/挂起态立即硬停断连防切回残音
    txt = replace_once(
        txt,
        '          if (round !== roundKey || !ShopNPC.active || ShopNPC.timeLeft <= MIN_LEFT * 0.5) return;',
        '          if (round !== roundKey || !ShopNPC.active || state !== \'playing\' || document.hidden || ShopNPC.timeLeft <= MIN_LEFT * 0.5) return; // [AUDITFIX] FLOW-12a',
        'shopvoice_state_guard',
    )
    txt = replace_once(
        txt,
        '        if (c.kind === \'wa\') {\n'
        '          const ctx = PA().ctx, t = ctx.currentTime, g = c.g.gain;\n'
        '          g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0, t + FADE);\n'
        '          c.src.stop(t + FADE + 0.05);\n'
        '        } else {\n'
        '          const el = c.el, v0 = el.volume, t0 = performance.now();\n'
        '          const iv = setInterval(() => { const k = (performance.now() - t0) / (FADE * 1000); if (k >= 1) { clearInterval(iv); el.pause(); } else el.volume = v0 * (1 - k); }, 40);\n'
        '        }',
        '        const _hardStop = (why === \'hidden\' || why === \'pagehide\' || (typeof document !== \'undefined\' && document.hidden));\n'
        '        if (c.kind === \'wa\') {\n'
        '          const ctx = PA() && PA().ctx;\n'
        '          if (_hardStop || !ctx || ctx.state !== \'running\') { // [AUDITFIX] FLOW-12a 后台/挂起立即硬停断连\n'
        '            try { c.g.gain.cancelScheduledValues(0); c.g.gain.value = 0; } catch (e1) {}\n'
        '            try { c.src.stop(0); } catch (e2) {}\n'
        '            try { c.src.disconnect(); c.g.disconnect(); } catch (e3) {}\n'
        '          } else {\n'
        '            const t = ctx.currentTime, g = c.g.gain;\n'
        '            g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0, t + FADE);\n'
        '            c.src.stop(t + FADE + 0.05);\n'
        '          }\n'
        '        } else {\n'
        '          const el = c.el;\n'
        '          if (_hardStop) { el.volume = 0; el.pause(); }\n'
        '          else {\n'
        '            const v0 = el.volume, t0 = performance.now();\n'
        '            const iv = setInterval(() => { const k = (performance.now() - t0) / (FADE * 1000); if (k >= 1) { clearInterval(iv); el.pause(); } else el.volume = v0 * (1 - k); }, 40);\n'
        '          }\n'
        '        }',
        'shopvoice_stop_hard',
    )

    # 30. [ShopNPC] 椭圆互动圈(0.50对齐drawRing) + begin记_lastWave + end(silent)无条件清理与复位_barSig + 移速下限 + 同波幂等
    txt = replace_once(
        txt,
        '    function distToMerchant() { const p = localPos(); return Math.hypot(p.x - CFG.x, p.y - CFG.y); }',
        '    function distToMerchant() { const p = localPos(); return Math.hypot(p.x - CFG.x, (p.y - CFG.y) / 0.50); } // [AUDITFIX] PHYS-14 椭圆互动圈精准对齐 potato-npc drawRing 0.5',
        'shopnpc_ellipse_dist',
    )
    txt = replace_once(
        txt,
        '      S.active = true; S.timeLeft = CFG.duration; S.lastSec = 99; S.hurried = false;',
        '      S.active = true; S._lastWave = game.wave || 0; S.timeLeft = CFG.duration; S.lastSec = 99; S.hurried = false; // [AUDITFIX] FLOW-03',
        'shopnpc_begin_lastwave',
    )
    txt = replace_once(
        txt,
        '    function end() {\n'
        '      if (!S.active) return;\n'
        '      sdCommitUndo(); // [SHOP_DEPTH] 撤销窗口开着时到点：操作直接生效\n'
        '      autoResolvePending();\n'
        '      S.active = false; S.uiOpen = false; S.autoWalk = false;\n'
        '      try { ShopVoice.stop(\'phase_end\'); } catch (e) {} // [FEEL1-8]\n'
        '      clearVKeys();\n'
        '      document.body.classList.remove(\'snp-active\');\n'
        '      [\'waveTimer\', \'coopWaveTimer\'].forEach(id => { const el = $(id); if (el) el.style.visibility = \'\'; });\n'
        '      const bar = $(\'snpBar\'); if (bar) bar.style.display = \'none\';\n'
        '      if (npc && !S.priest) {\n'
        '        npc.play(\'idle\');\n'
        '        npc._fx({ kind: \'text\', text: \'下波见！\', x: 0, y: -npc.height - 10, vy: -40, life: 0.9, max: 0.9, c: \'#fde047\' });\n'
        '      }\n'
        '    }',
        '    function end(silent) { // [AUDITFIX] FLOW-03/ECON-14 silent 无条件彻底清零并复位 _barSig\n'
        '      if (!S.active && !S.priest && !silent) return;\n'
        '      if (S.active) {\n'
        '        sdCommitUndo();\n'
        '        if (!silent) autoResolvePending();\n'
        '      }\n'
        '      S.active = false; S.uiOpen = false; S.autoWalk = false; S.inRange = false;\n'
        '      if (silent) { S.priest = null; S.npcVisible = false; S._lastWave = -1; }\n'
        '      _barSig = \'off\';\n'
        '      try { ShopVoice.stop(\'phase_end\'); } catch (e) {}\n'
        '      clearVKeys();\n'
        '      document.body.classList.remove(\'snp-active\');\n'
        '      [\'waveTimer\', \'coopWaveTimer\'].forEach(id => { const el = $(id); if (el) el.style.visibility = \'\'; });\n'
        '      const bar = $(\'snpBar\'); if (bar) bar.style.display = \'none\';\n'
        '      document.querySelectorAll(\'.snp-strip\').forEach(el => { el.style.display = \'none\'; });\n'
        '      if (!silent && npc && !S.priest) {\n'
        '        npc.play(\'idle\');\n'
        '        npc._fx({ kind: \'text\', text: \'下波见！\', x: 0, y: -npc.height - 10, vy: -40, life: 0.9, max: 0.9, c: \'#fde047\' });\n'
        '      }\n'
        '    }',
        'shopnpc_end_silent',
    )
    txt = replace_once(
        txt,
        '      const spd = 235 * (1 + getEffectiveStats().speedPct / 100);',
        '      const spd = 235 * ((typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.speedMult(getEffectiveStats().speedPct) : Math.max(0.3, 1 + getEffectiveStats().speedPct / 100)); // [AUDITFIX] ECON-02',
        'shopnpc_speed_clamp',
    )
    txt = replace_once(
        txt,
        '    function onSnapshot(data) {\n'
        '      if (!CFG.enabled || net.mode !== \'client\') return;\n'
        '      const sp = typeof data.sp === \'number\' ? data.sp : -1;\n'
        '      if (sp >= 0) {\n'
        '        if (!S.active) begin();\n'
        '        if (Math.abs(S.timeLeft - sp) > 0.25) S.timeLeft = sp;\n'
        '      }',
        '    function onSnapshot(data) {\n'
        '      if (!CFG.enabled || net.mode !== \'client\') return;\n'
        '      const sp = typeof data.sp === \'number\' ? data.sp : -1;\n'
        '      if (sp >= 0) {\n'
        '        const sw = data.w || game.wave || 0;\n'
        '        if (!S.active && S._lastWave !== sw) { S._lastWave = sw; begin(); } // [AUDITFIX] ECON-14 同波幂等锁\n'
        '        if (S.active && Math.abs(S.timeLeft - sp) > 0.25) S.timeLeft = sp;\n'
        '      }',
        'shopnpc_onsnap_idempotent',
    )
    txt = replace_once(
        txt,
        '    // ---------- 顶部倒计时条（DOM） ----------\n'
        '    function renderBar() {\n'
        '      const bar = $(\'snpBar\'); if (!bar) return;\n'
        '      const strips = document.querySelectorAll(\'.snp-strip\');\n'
        '      if (!S.active) { bar.style.display = \'none\'; strips.forEach(el => { el.style.display = \'none\'; }); return; }\n'
        '      bar.style.display = S.uiOpen ? \'none\' : \'flex\';\n'
        '      const sec = Math.max(0, Math.ceil(S.timeLeft));\n'
        '      const urgent = sec <= CFG.urgent;\n'
        '      const num = $(\'snpNum\');\n'
        '      if (num.textContent !== String(sec)) {\n'
        '        num.textContent = sec;\n'
        '        if (urgent) { num.classList.remove(\'snp-beat\'); void num.offsetWidth; num.classList.add(\'snp-beat\'); }\n'
        '      }\n'
        '      bar.classList.toggle(\'urgent\', urgent);\n'
        '      bar.classList.toggle(\'ui\', S.uiOpen);\n'
        '      const ri = readyInfo();\n'
        '      const tip = $(\'snpTip\');\n'
        '      let t;\n'
        '      if (net.mode === \'client\' && S.timeLeft <= 0) t = \'等待房主开波…\';\n'
        '      else if (S.uiOpen) t = \'购物中 · 走开或点「离开」关闭\';\n'
        '      else if (S.inRange) t = \'在商人旁边\';\n'
        '      else t = \'去 logo 旁找商人 薯老爹\';\n'
        '      if (tip.textContent !== t) tip.textContent = t;\n'
        '      const go = $(\'snpGo\'), open = $(\'snpOpen\'), leave = $(\'snpLeave\'), ready = $(\'snpReady\');\n'
        '      go.style.display = (!S.inRange && !S.uiOpen) ? \'\' : \'none\';\n'
        '      go.classList.toggle(\'on\', S.autoWalk);\n'
        '      open.style.display = (S.inRange && !S.uiOpen) ? \'\' : \'none\';\n'
        '      leave.style.display = S.uiOpen ? \'\' : \'none\';\n'
        '      const rl = ri.tot > 1 ? (ri.me ? `已准备 ${ri.n}/${ri.tot}` : `准备好 ${ri.n}/${ri.tot}`) : \'准备好，开波\';\n'
        '      if (ready.textContent !== rl) ready.textContent = rl;\n'
        '      ready.disabled = !!ri.me;\n'
        '      // 商店/升级/宝箱界面顶部的小倒计时条\n'
        '      strips.forEach(el => {\n'
        '        el.style.display = S.uiOpen ? \'flex\' : \'none\';\n'
        '        el.classList.toggle(\'urgent\', urgent);\n'
        '        const n = el.querySelector(\'.snp-s-num\');\n'
        '        if (n.textContent !== String(sec)) { n.textContent = sec; if (urgent) { n.classList.remove(\'snp-beat\'); void n.offsetWidth; n.classList.add(\'snp-beat\'); } }\n'
        '        const rt = el.querySelector(\'.snp-s-ready\');\n'
        '        const txt = ri.tot > 1 ? `准备 ${ri.n}/${ri.tot}` : \'\';\n'
        '        if (rt.textContent !== txt) rt.textContent = txt;\n'
        '      });\n'
        '    }',
        '    // ---------- 顶部倒计时条（DOM）[AUDITFIX] PERF-14 脏检查缓存 + COOP-05 取消准备 + COOP-10 0s 文案 ----------\n'
        '    let _barSig = \'\', _stripsCache = null;\n'
        '    function renderBar() {\n'
        '      const bar = $(\'snpBar\'); if (!bar) return;\n'
        '      if (!_stripsCache || !_stripsCache.length) _stripsCache = document.querySelectorAll(\'.snp-strip\');\n'
        '      const strips = _stripsCache;\n'
        '      if (!S.active) {\n'
        '        if (_barSig === \'off\') return;\n'
        '        _barSig = \'off\';\n'
        '        bar.style.display = \'none\'; strips.forEach(el => { el.style.display = \'none\'; }); return;\n'
        '      }\n'
        '      const sec = Math.max(0, Math.ceil(S.timeLeft));\n'
        '      const ri = readyInfo();\n'
        '      const _canUnready = (net.mode === \'client\' && ri.me && S.timeLeft > 0.5);\n'
        '      const sig = `${sec}|${S.uiOpen?1:0}|${S.inRange?1:0}|${S.autoWalk?1:0}|${ri.n}/${ri.tot}|${ri.me?1:0}|${_canUnready?1:0}|${S.timeLeft<=0?1:0}|${net.mode}`;\n'
        '      if (sig === _barSig) return;\n'
        '      _barSig = sig;\n'
        '      bar.style.display = S.uiOpen ? \'none\' : \'flex\';\n'
        '      const urgent = sec <= CFG.urgent;\n'
        '      const num = $(\'snpNum\');\n'
        '      if (num.textContent !== String(sec)) {\n'
        '        num.textContent = sec;\n'
        '        if (urgent) { num.classList.remove(\'snp-beat\'); void num.offsetWidth; num.classList.add(\'snp-beat\'); }\n'
        '      }\n'
        '      bar.classList.toggle(\'urgent\', urgent);\n'
        '      bar.classList.toggle(\'ui\', S.uiOpen);\n'
        '      const tip = $(\'snpTip\');\n'
        '      let t;\n'
        '      if (net.mode === \'client\' && S.timeLeft <= 0) t = \'等待房主开波…\';\n'
        '      else if (S.timeLeft <= 0) t = \'马上开波…\';\n'
        '      else if (S.uiOpen) t = \'购物中 · 走开或点「离开」关闭\';\n'
        '      else if (S.inRange) t = \'在商人旁边\';\n'
        '      else t = \'去 logo 旁找商人 薯老爹\';\n'
        '      if (tip.textContent !== t) tip.textContent = t;\n'
        '      const go = $(\'snpGo\'), open = $(\'snpOpen\'), leave = $(\'snpLeave\'), ready = $(\'snpReady\');\n'
        '      go.style.display = (!S.inRange && !S.uiOpen) ? \'\' : \'none\';\n'
        '      go.classList.toggle(\'on\', S.autoWalk);\n'
        '      open.style.display = (S.inRange && !S.uiOpen) ? \'\' : \'none\';\n'
        '      leave.style.display = S.uiOpen ? \'\' : \'none\';\n'
        '      const rl = ri.tot > 1 ? (ri.me ? (_canUnready ? `取消准备 ${ri.n}/${ri.tot}` : `已准备 ${ri.n}/${ri.tot}`) : `准备好 ${ri.n}/${ri.tot}`) : \'准备好，开波\';\n'
        '      if (ready.textContent !== rl) ready.textContent = rl;\n'
        '      ready.disabled = !!ri.me && !_canUnready;\n'
        '      strips.forEach(el => {\n'
        '        el.style.display = S.uiOpen ? \'flex\' : \'none\';\n'
        '        el.classList.toggle(\'urgent\', urgent);\n'
        '        const n = el.querySelector(\'.snp-s-num\');\n'
        '        if (n.textContent !== String(sec)) { n.textContent = sec; if (urgent) { n.classList.remove(\'snp-beat\'); void n.offsetWidth; n.classList.add(\'snp-beat\'); } }\n'
        '        const rt = el.querySelector(\'.snp-s-ready\');\n'
        '        const txt = ri.tot > 1 ? `准备 ${ri.n}/${ri.tot}` : \'\';\n'
        '        if (rt.textContent !== txt) rt.textContent = txt;\n'
        '      });\n'
        '    }',
        'shopnpc_ready_toggle',
    )
    txt = replace_once(
        txt,
        '      begin, end, tick, hostUpdate, keepPlaying, onBuy, openUI, closeUI,',
        '      begin, end, resolvePending: autoResolvePending, tick, hostUpdate, keepPlaying, onBuy, openUI, closeUI, // [AUDITFIX] COOP-05',
        'shopnpc_export_resolve',
    )

    # 31. [startWave / queueSpawn / killEnemy / hurtPlayer]
    txt = replace_once(
        txt,
        '    try { sdCommitUndo(); } catch (e) {} // [SHOP_DEPTH]\n'
        '    if (ShopNPC.active) ShopNPC.end();',
        '    try { sdCommitUndo(); } catch (e) {} // [SHOP_DEPTH]\n'
        '    if (ShopNPC.active) ShopNPC.end(waveNum === 1); // [AUDITFIX] FLOW-03/ECON-14 开下一波自动结算未领升级宝箱，仅第1波静音清零\n'
        '    clearAllInput();\n'
        '    try { if (typeof GFXM4 !== \'undefined\') { GFXM4.FEEL2.reset(); GFXM4.ENEMYANIM.reset(); } } catch (e) {} // [AUDITFIX] FLOW-10\n'
        '    try { if (window.AnimUpgrade && AnimUpgrade.reset) AnimUpgrade.reset(); } catch (e) {}\n'
        '    try { if (waveNum === 1 && SFX.resetRun) SFX.resetRun(); } catch (e) {}\n'
        '    if (waveNum === 1 && typeof AUDITFIX !== \'undefined\') AUDITFIX.resetCoopHudCache();',
        'startwave_full_reset',
    )
    txt = replace_once(
        txt,
        '        if (al.dead) { al.dead = false; al.hp = Math.ceil(al.maxHp * 0.5); }\n'
        '        else { al.hp = al.maxHp; }',
        '        al.invuln = 0.6; al.hitFlash = 0; // [AUDITFIX] COMBAT-02 杜绝开波白嫖 22s 无敌与保留波末倒地半血标记\n'
        '        if (al.dead || al._revivedHalf) { al.dead = false; al._revivedHalf = false; al.hp = Math.ceil(al.maxHp * 0.5); }\n'
        '        else { al.hp = al.maxHp; }',
        'startwave_ally_invuln',
    )
    txt = replace_once(
        txt,
        '  function queueSpawn(kind, fx, fy) {\n'
        '    let x = fx, y = fy;\n'
        '    if (x === undefined || y === undefined) {\n'
        '      for (let tries = 0; tries < 10; tries++) {\n'
        '        x = gRand(-HALF_ARENA + 70, HALF_ARENA - 70); /* [M7_AUDIT] */\n'
        '        y = gRand(-HALF_ARENA + 70, HALF_ARENA - 70);\n'
        '        if (Math.hypot(x - game.player.x, y - game.player.y) > 210) break;\n'
        '      }\n'
        '    }\n'
        '    game.spawns.push({ x, y, kind, timer: 0.85, maxTimer: 0.85 });\n'
        '  }',
        '  function queueSpawn(kind, fx, fy) { // [AUDITFIX] COMBAT-03 全队安全距离校验（保持 gRnd 确定性）\n'
        '    const _sp = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on)\n'
        '      ? AUDITFIX.safeSpawnPos(game, HALF_ARENA, fx, fy, 210, gRnd)\n'
        '      : { x: fx !== undefined ? fx : gRand(-HALF_ARENA + 70, HALF_ARENA - 70), y: fy !== undefined ? fy : gRand(-HALF_ARENA + 70, HALF_ARENA - 70) };\n'
        '    game.spawns.push({ x: _sp.x, y: _sp.y, kind, timer: 0.85, maxTimer: 0.85 });\n'
        '  }',
        'queuespawn_safe_pos',
    )
    txt = replace_once(
        txt,
        '      if (shouldDropCrate) {\n'
        '        game.waveCratesSpawned = (game.waveCratesSpawned || 0) + 1;\n'
        '        game.drops.push({ cid: uidCounter++, x: enemy.x, y: enemy.y, kind: \'crate\', val: 1, magnet: false });\n'
        '        addFloatText(enemy.x, enemy.y - 34, \'稀有宝箱! 快点抢!\', \'#fbbf24\', 17); try { SFX.play(\'chest_drop\'); } catch (e) {}',
        '      if (shouldDropCrate) {\n'
        '        const _cCnt = (enemy.boss && enemy.doubleCrate) ? 2 : 1; // [AUDITFIX] PHYS-15 Boss 双宝箱落实\n'
        '        game.waveCratesSpawned = (game.waveCratesSpawned || 0) + _cCnt;\n'
        '        for (let ci = 0; ci < _cCnt; ci++) {\n'
        '          const ox = _cCnt > 1 ? (ci === 0 ? -24 : 24) : 0;\n'
        '          game.drops.push({ cid: uidCounter++, x: clamp(enemy.x + ox, -HALF_ARENA + 40, HALF_ARENA - 40), y: enemy.y, kind: \'crate\', val: 1, magnet: false });\n'
        '        }\n'
        '        addFloatText(enemy.x, enemy.y - 34, _cCnt > 1 ? \'双稀有宝箱! 快点抢!\' : \'稀有宝箱! 快点抢!\', \'#fbbf24\', 17); try { SFX.play(\'chest_drop\'); } catch (e) {}',
        'kill_boss_double_crate',
    )
    txt = replace_once(
        txt,
        '    if (enemy.kind === \'bomber\' && !enemy.selfDetonated) {',
        '    if (enemy.boss && game.wave === 20 && !endlessMode) { // [AUDITFIX] PHYS-15 W20 击杀全部 Boss 提前通关\n'
        '      const anyBossLeft = game.enemies.some(e => e && !e.dead && e.boss) || game.spawns.some(s => s && (s.kind === \'boss\' || s.kind === \'boss_mid\' || s.kind === \'boss_final\'));\n'
        '      if (!anyBossLeft && game.waveTime > 0.35) game.waveTime = 0.35;\n'
        '    }\n'
        '    if (enemy.kind === \'bomber\' && !enemy.selfDetonated) {',
        'kill_w20_boss_early_clear',
    )
    txt = replace_once(
        txt,
        '          hitFlash: 0.12, aiTimer: 1, aiState: \'move\', chargeVx: 0, chargeVy: 0\n'
        '        });',
        '          hitFlash: 0.12, aiTimer: 1, aiState: \'move\', chargeVx: 0, chargeVy: 0, spawnAnim: 0.26 // [AUDITFIX] COMBAT-04\n'
        '        });',
        'splitter_child_spawnanim',
    )
    txt = replace_once(
        txt,
        '    for (let i = 0; i < count; i++) {\n'
        '      game.drops.push({\n'
        '        x: enemy.x + rand(-16, 16),\n'
        '        y: enemy.y + rand(-16, 16),\n'
        '        kind: \'mat\',\n'
        '        val: valPerDrop,\n'
        '        xp: Math.max(1, Math.round(enemy.xp / count)),\n'
        '        magnet: false\n'
        '      });\n'
        '    }',
        '    for (let i = 0; i < count; i++) {\n'
        '      const _dr = {\n'
        '        x: clamp(enemy.x + rand(-16, 16), -HALF_ARENA + 18, HALF_ARENA - 18),\n'
        '        y: clamp(enemy.y + rand(-16, 16), -HALF_ARENA + 18, HALF_ARENA - 18),\n'
        '        kind: \'mat\', val: valPerDrop, xp: Math.max(1, Math.round(enemy.xp / count)), magnet: false\n'
        '      };\n'
        '      if (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) AUDITFIX.pushDrop(game.drops, _dr, 180); else game.drops.push(_dr); // [AUDITFIX] PERF-08\n'
        '    }',
        'kill_drops_softcap',
    )
    txt = replace_once(
        txt,
        '        val: Math.max(3, Math.round(game.stats.maxHp * 0.16)),',
        '        val: Math.max(3, Math.round(getEffectiveStats().maxHp * 0.16)), // [AUDITFIX] PHYS-19',
        'kill_fruit_eff_maxhp',
    )
    txt = replace_once(
        txt,
        '    // Dodge check\n'
        '    const dodgeCap = Math.min(60, game.stats.dodge);\n'
        '    if (Math.random() * 100 < dodgeCap) {\n'
        '      p.invuln = 0.25;\n'
        '      addFloatText(p.x, p.y - 28, \'闪避!\', \'#60a5fa\', 15);\n'
        '      return;\n'
        '    }\n'
        '\n'
        '    // Armor mitigation\n'
        '    const armor = game.stats.armor;\n'
        '    const mult = armor >= 0 ? 15 / (15 + armor) : 1 + Math.abs(armor) * 0.06;\n'
        '    const dmg = cb1Absorb(p, Math.max(1, Math.round(rawDmg * mult))); // [CHARS_B1] 血盾先扣\n'
        '    if (dmg <= 0) { p.invuln = 0.4; addFloatText(p.x, p.y - 28, \'护盾\', \'#fecdd3\', 14); return; }',
        '    const _effH = getEffectiveStats(); // [AUDITFIX] PHYS-05 闪避/护甲走 getEffectiveStats\n'
        '    const dodgeCap = Math.min(60, _effH.dodge || 0);\n'
        '    if (Math.random() * 100 < dodgeCap) {\n'
        '      p.invuln = 0.25;\n'
        '      addFloatText(p.x, p.y - 28, \'闪避!\', \'#60a5fa\', 15);\n'
        '      cb1HxPush({ slot: 0 }, 1, 0); // [AUDITFIX] COOP-12 同步 P1 闪避\n'
        '      return;\n'
        '    }\n'
        '    const armor = _effH.armor || 0;\n'
        '    const mult = armor >= 0 ? 15 / (15 + armor) : 1 + Math.abs(armor) * 0.06;\n'
        '    const dmg = cb1Absorb(p, Math.max(1, Math.round(rawDmg * mult))); // [CHARS_B1] 血盾先扣\n'
        '    if (dmg <= 0) { p.invuln = 0.4; addFloatText(p.x, p.y - 28, \'护盾\', \'#fecdd3\', 14); cb1HxPush({ slot: 0 }, 2, 0); return; }\n'
        '    cb1HxPush({ slot: 0 }, 0, dmg);',
        'hurtplayer_eff_and_hx',
    )

    # 32. [update(dt)] 客机输入隔离/大位移瞬移/本地 facing + sweeping 动态吸金与联机广播 + 和平快照 + 移速下限 + 网格构建 + CCD + 阻尼 + 冰冻眩晕/破土保护 + 软分离 + 吃果上限
    txt = replace_once(
        txt,
        '      if ((REV && REV.frozen(net.mySlot)) || BF1.menuOpen()) { mx = 0; my = 0; } // [BUGFIX1] F2 菜单开着不移动',
        '      if ((REV && REV.frozen(net.mySlot)) || BF1.menuOpen() || (ShopNPC.active && ShopNPC.S && ShopNPC.S.uiOpen)) { mx = 0; my = 0; } // [BUGFIX1][AUDITFIX] COOP-09 开店禁移动',
        'client_shop_block_move',
    )
    txt = replace_once(
        txt,
        '      Object.entries(net.interpPlayers).forEach(([slotKey, ip]) => {\n'
        '        if (Number(slotKey) === net.mySlot) {\n'
        '          const predSpd = 230 * (1 + (getEffectiveStats().speedPct || 0) / 100);\n'
        '          ip.rx = clamp(ip.rx + mx * predSpd * dt, -HALF_ARENA + 24, HALF_ARENA - 24);\n'
        '          ip.ry = clamp(ip.ry + my * predSpd * dt, -HALF_ARENA + 24, HALF_ARENA - 24);\n'
        '          ip.rx += (ip.tx - ip.rx) * lerpSelf;\n'
        '          ip.ry += (ip.ty - ip.ry) * lerpSelf;\n'
        '        } else {\n'
        '          ip.rx += (ip.tx - ip.rx) * lerpOther;\n'
        '          ip.ry += (ip.ty - ip.ry) * lerpOther;\n'
        '        }\n'
        '      });\n'
        '      Object.values(net.interpEnemies).forEach(ie => {\n'
        '        ie.rx += (ie.tx - ie.rx) * lerpOther;\n'
        '        ie.ry += (ie.ty - ie.ry) * lerpOther;\n'
        '      });',
        '      Object.entries(net.interpPlayers).forEach(([slotKey, ip]) => { // [AUDITFIX] ECON-02/COOP-09 下限+本地朝向+大位移瞬移\n'
        '        if (Number(slotKey) === net.mySlot) {\n'
        '          const predSpd = 230 * ((typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.speedMult(getEffectiveStats().speedPct) : Math.max(0.3, 1 + (getEffectiveStats().speedPct || 0) / 100));\n'
        '          if (Math.abs(mx) > 0.08 && game && game.player) game.player.facing = mx >= 0 ? 1 : -1;\n'
        '          ip.rx = clamp(ip.rx + mx * predSpd * dt, -HALF_ARENA + 24, HALF_ARENA - 24);\n'
        '          ip.ry = clamp(ip.ry + my * predSpd * dt, -HALF_ARENA + 24, HALF_ARENA - 24);\n'
        '          if (Math.hypot(ip.tx - ip.rx, ip.ty - ip.ry) > 180) { ip.rx = ip.tx; ip.ry = ip.ty; }\n'
        '          else { ip.rx += (ip.tx - ip.rx) * lerpSelf; ip.ry += (ip.ty - ip.ry) * lerpSelf; }\n'
        '        } else {\n'
        '          if (Math.hypot(ip.tx - ip.rx, ip.ty - ip.ry) > 180) { ip.rx = ip.tx; ip.ry = ip.ty; }\n'
        '          else { ip.rx += (ip.tx - ip.rx) * lerpOther; ip.ry += (ip.ty - ip.ry) * lerpOther; }\n'
        '        }\n'
        '      });\n'
        '      Object.values(net.interpEnemies).forEach(ie => {\n'
        '        if (Math.hypot(ie.tx - ie.rx, ie.ty - ie.ry) > 110) { ie.rx = ie.tx; ie.ry = ie.ty; }\n'
        '        else { ie.rx += (ie.tx - ie.rx) * lerpOther; ie.ry += (ie.ty - ie.ry) * lerpOther; }\n'
        '      });',
        'client_interp_snap_threshold',
    )
    txt = replace_once(
        txt,
        '        if (dist > 1) {\n'
        '          const pullSpeed = 1050;\n'
        '          d.x += (dx / dist) * pullSpeed * dt;\n'
        '          d.y += (dy / dist) * pullSpeed * dt;\n'
        '        }\n'
        '        if (dist < p.radius + 22) {\n'
        '          if (d.kind === \'mat\') {\n'
        '            let gain = d.val;\n'
        '            if (game.bag > 0) {\n'
        '              const bonus = Math.min(game.bag, d.val);\n'
        '              game.bag -= bonus;\n'
        '              gain += bonus;\n'
        '            }\n'
        '            game.materials += gain;\n'
        '            gainXp(d.xp);\n'
        '            SFX.pickup(1.0 + Math.min(0.65, (1.1 - game.sweepTimer) * 0.55));\n'
        '          } else if (d.kind === \'crate\') {\n'
        '            game.pendingCrates++;\n'
        '            SFX.merge();\n'
        '            addFloatText(p.x, p.y - 28, \'+1 战利品宝箱!\', \'#fbbf24\', 16);\n'
        '            try { M6.onCratePickup(); } catch (e) {} // [M6]\n'
        '          } else if (d.kind === \'fruit\') {\n'
        '            p.hp = Math.min(getEffectiveStats().maxHp, p.hp + d.val);\n'
        '            SFX.heal();\n'
        '          }\n'
        '          game.drops.splice(i, 1);\n'
        '        }',
        '        if (dist > 1) {\n'
        '          const pullSpeed = Math.max(1050, dist / Math.max(0.08, game.sweepTimer)); // [AUDITFIX] ECON-03 动态加速确保全图必达\n'
        '          d.x += (dx / dist) * pullSpeed * dt;\n'
        '          d.y += (dy / dist) * pullSpeed * dt;\n'
        '        }\n'
        '        if (dist < p.radius + 28) {\n'
        '          if (d.kind === \'mat\') {\n'
        '            let gain = d.val;\n'
        '            if (game.bag > 0) {\n'
        '              const bonus = Math.min(game.bag, d.val);\n'
        '              game.bag -= bonus;\n'
        '              gain += bonus;\n'
        '            }\n'
        '            game.materials += gain;\n'
        '            try { S2.onPickupMat(gain); } catch (e) {} // [AUDITFIX] PHYS-19\n'
        '            gainXp(d.xp);\n'
        '            if (net.mode === \'host\' && game.allies && game.allies.length) { // [AUDITFIX] COOP-09 联机吸金分摊队友\n'
        '              const shareMat = Math.max(1, Math.round(d.val * 0.6));\n'
        '              for (const al of game.allies) { if (!al.isBot) { al.materials = (al.materials || 0) + shareMat; cb1AllyXp(al, d.xp); } }\n'
        '            }\n'
        '            SFX.pickup(1.0 + Math.min(0.65, (1.1 - game.sweepTimer) * 0.55));\n'
        '          } else if (d.kind === \'crate\') {\n'
        '            game.pendingCrates++;\n'
        '            SFX.merge();\n'
        '            addFloatText(p.x, p.y - 28, \'+1 战利品宝箱!\', \'#fbbf24\', 16);\n'
        '            try { M6.onCratePickup(); } catch (e) {}\n'
        '          } else if (d.kind === \'fruit\') {\n'
        '            p.hp = Math.min(getEffectiveStats().maxHp, p.hp + Math.max(1, Math.round(d.val * S2.healMult())));\n'
        '            cb1OnFruit(p); // [AUDITFIX] ECON-03\n'
        '            SFX.heal();\n'
        '          }\n'
        '          PERF3.swapPop(game.drops, i);\n'
        '        }',
        'sweeping_dynamic_pull_coop',
    )
    txt = replace_once(
        txt,
        '      updateHUD();\n'
        '      if (game.drops.length === 0 || game.sweepTimer <= 0) {',
        '      if (net.mode === \'host\') { // [AUDITFIX] COOP-09 吸金期保持广播快照防客机冻屏\n'
        '        net.syncTimer += dt;\n'
        '        if (net.syncTimer >= 0.04) { net.syncTimer = 0; broadcastGameSnapshot(); }\n'
        '        renderCoopHud();\n'
        '      } else { updateHUD(); }\n'
        '      if (game.drops.length === 0 || game.sweepTimer <= 0) {',
        'sweeping_host_broadcast',
    )
    txt = replace_once(
        txt,
        '      for (const en of game.enemies) {\n'
        '        addParticles(en.x, en.y, en.color, 6, 150);\n'
        '      }\n'
        '      game.enemies = [];',
        '      game._m8AliveAtWaveEnd = game.enemies.filter(e => !e.dead).length; // [AUDITFIX] PHYS-02 和平土豆放生快照\n'
        '      for (const en of game.enemies) {\n'
        '        addParticles(en.x, en.y, en.color, 6, 150);\n'
        '      }\n'
        '      game.enemies = [];',
        'wave_end_pacifist_snap',
    )
    txt = replace_once(
        txt,
        '    const moveSpeed = 235 * (1 + getEffectiveStats().speedPct / 100);',
        '    const moveSpeed = 235 * ((typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.speedMult(getEffectiveStats().speedPct) : Math.max(0.3, 1 + getEffectiveStats().speedPct / 100)); // [AUDITFIX] ECON-02',
        'player_speed_clamp',
    )
    txt = replace_once(
        txt,
        '      p.regenAcc += (effR.hpRegen * 0.32) * dt;',
        '      p.regenAcc += (effR.hpRegen * 0.32 * S2.healMult()) * dt; // [AUDITFIX] ECON-12 枯萎荒原减半再生',
        'player_regen_wither',
    )
    # 武器与炮台索敌：构建本帧空间网格 + 拔刀鞘预览 + 含敌半径补偿 COMBAT-09 + 炮台子弹回夹与对象池
    txt = replace_once(
        txt,
        '    // Weapons orbit & auto-attack\n'
        '    const wCount = (_hostDown || !M8.canFireWeapons()) ? 0 : game.weapons.length; /* [CHAR_RULE] */\n'
        '    for (let i = 0; i < wCount; i++) {\n'
        '      const wInst = game.weapons[i];\n'
        '      const orbitAng = (Math.PI * 2 * i) / Math.max(1, wCount) - Math.PI / 2;\n'
        '      const wx = p.x + Math.cos(orbitAng) * 34;\n'
        '      const wy = p.y + Math.sin(orbitAng) * 34;\n'
        '\n'
        '      if (wInst.cd > 0) wInst.cd -= dt;\n'
        '      if (wInst.recoil > 0) wInst.recoil = Math.max(0, wInst.recoil - dt * 5);\n'
        '      if (wInst.swingAnim > 0) wInst.swingAnim = Math.max(0, wInst.swingAnim - dt * 5);\n'
        '\n'
        '      const ws = getWeaponStats(wInst);\n'
        '      let nearest = null, bestDist = ws.range;\n'
        '      for (let j = 0; j < game.enemies.length; j++) {\n'
        '        const en = game.enemies[j];\n'
        '        if (en.dead) continue;\n'
        '        const d = Math.hypot(en.x - wx, en.y - wy);\n'
        '        if (d < bestDist) { bestDist = d; nearest = en; }\n'
        '      }',
        '    const _afG = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '    if (_afG) _afG.buildEnemyGrid(game.enemies); // [AUDITFIX] HPERF-01/02 每帧建一次 96px 空间网格\n'
        '    // Weapons orbit & auto-attack\n'
        '    const _hostFrozen = !!(REV && REV.frozen(0)); // [AUDITFIX] COMBAT-11 复活下落/跪拜停火\n'
        '    const wCount = (_hostDown || _hostFrozen || !M8.canFireWeapons()) ? 0 : game.weapons.length; /* [CHAR_RULE] */\n'
        '    for (let i = 0; i < wCount; i++) {\n'
        '      const wInst = game.weapons[i];\n'
        '      const orbitAng = (Math.PI * 2 * i) / Math.max(1, wCount) - Math.PI / 2;\n'
        '      const wx = p.x + Math.cos(orbitAng) * 34;\n'
        '      const wy = p.y + Math.sin(orbitAng) * 34;\n'
        '\n'
        '      if (wInst.cd > 0) wInst.cd -= dt;\n'
        '      if (wInst.recoil > 0) wInst.recoil = Math.max(0, wInst.recoil - dt * 5);\n'
        '      if (wInst.swingAnim > 0) wInst.swingAnim = Math.max(0, wInst.swingAnim - dt * 5);\n'
        '\n'
        '      const ws = getWeaponStats(wInst);\n'
        '      const _sheathPreview = (p._sheathT > 0 && ws.def.type === \'melee\' && sdItemCount(game.items, \'sheath\') > 0 && !(p._sheathUsed && p._sheathUsed.has(wInst.uid))) ? SD.sheath.range : 1;\n'
        '      const _aimR = ws.range * _sheathPreview; // [AUDITFIX] COMBAT-09 拔刀鞘射程预览 + 计敌半径\n'
        '      let nearest = null;\n'
        '      if (_afG) {\n'
        '        nearest = _afG.findNearestEnemy(game.enemies, wx, wy, _aimR, true);\n'
        '      } else {\n'
        '        let bestDist = _aimR;\n'
        '        for (let j = 0; j < game.enemies.length; j++) {\n'
        '          const en = game.enemies[j]; if (en.dead) continue;\n'
        '          const d = Math.hypot(en.x - wx, en.y - wy) - (en.radius || 0);\n'
        '          if (d < bestDist) { bestDist = d; nearest = en; }\n'
        '        }\n'
        '      }\n'
        '      if (!nearest && ws.def.type === \'melee\' && game.trees && game.trees.length) { // [AUDITFIX] COMBAT-06 无怪时近战自动砍射程内成熟果树\n'
        '        let bt = _aimR;\n'
        '        for (let tj = 0; tj < game.trees.length; tj++) {\n'
        '          const tr = game.trees[tj]; if (!tr || tr.cb1Grow > 0) continue;\n'
        '          const td = Math.hypot(tr.x - wx, tr.y - wy) - (tr.radius || 22);\n'
        '          if (td < bt) { bt = td; nearest = tr; }\n'
        '        }\n'
        '      }',
        'weapon_grid_aim_and_frozen',
    )
    txt = replace_once(
        txt,
        '      let target = null, bestD = 360;\n'
        '      for (const en of game.enemies) {\n'
        '        if (en.dead) continue;\n'
        '        const d = Math.hypot(en.x - t.x, en.y - t.y);\n'
        '        if (d < bestD) { bestD = d; target = en; }\n'
        '      }\n'
        '      if (target) {\n'
        '        t.angle = Math.atan2(target.y - t.y, target.x - t.x);\n'
        '        if (t.cd <= 0) {\n'
        '          t.cd = cb1TurretCd(t);\n'
        '          const _tOwn = cb1TurretOwner(t);\n'
        '          const _tInf = sfxOwnerInfo(_tOwn);\n'
        '          SFX.shoot(\'turret\', \'turret\', { far: _tInf.far });\n'
        '          sfxQueue(_tOwn, \'turret\');\n'
        '          game.bullets.push({\n'
        '            x: t.x + Math.cos(t.angle) * 14,\n'
        '            y: t.y + Math.sin(t.angle) * 14,\n'
        '            vx: Math.cos(t.angle) * 650,\n'
        '            vy: Math.sin(t.angle) * 650,\n'
        '            dmg: cb1TurretDmg(t),\n'
        '            crit: cb1TurretOwner(t) ? ((cb1TurretOwner(t).stats && cb1TurretOwner(t).stats.crit) || 3) : game.stats.crit,\n'
        '            own: cb1TurretOwner(t), cb1Turret: true,\n'
        '            critMult: 1.5,\n'
        '            pierce: 0,\n'
        '            life: 0.7,\n'
        '            radius: 5,\n'
        '            color: \'#34d399\',\n'
        '            hitSet: new Set()\n'
        '          });\n'
        '        }\n'
        '      }',
        '      let target = _afG ? _afG.findNearestEnemy(game.enemies, t.x, t.y, 360, true) : null; // [AUDITFIX] HPERF-02\n'
        '      if (!_afG) {\n'
        '        let bestD = 360;\n'
        '        for (const en of game.enemies) { if (en.dead) continue; const d = Math.hypot(en.x - t.x, en.y - t.y) - (en.radius || 0); if (d < bestD) { bestD = d; target = en; } }\n'
        '      }\n'
        '      if (target) {\n'
        '        t.angle = Math.atan2(target.y - t.y, target.x - t.x);\n'
        '        if (t.cd <= 0) {\n'
        '          t.cd = cb1TurretCd(t);\n'
        '          const _tOwn = cb1TurretOwner(t);\n'
        '          const _tInf = sfxOwnerInfo(_tOwn);\n'
        '          SFX.shoot(\'turret\', \'turret\', { far: _tInf.far });\n'
        '          sfxQueue(_tOwn, \'turret\');\n'
        '          const _tbx = clamp(t.x + Math.cos(t.angle) * 14, -HALF_ARENA + 4, HALF_ARENA - 4); // [AUDITFIX] COMBAT-05\n'
        '          const _tby = clamp(t.y + Math.sin(t.angle) * 14, -HALF_ARENA + 4, HALF_ARENA - 4);\n'
        '          const _tCrit = _tOwn ? ((_tOwn.stats && _tOwn.stats.crit) || 3) : getEffectiveStats().crit; // [AUDITFIX] PHYS-19\n'
        '          const _tbCfg = { x: _tbx, y: _tby, vx: Math.cos(t.angle) * 650, vy: Math.sin(t.angle) * 650, dmg: cb1TurretDmg(t), crit: _tCrit, own: _tOwn, cb1Turret: true, critMult: 1.5, pierce: 0, life: 0.7, radius: 5, color: \'#34d399\' };\n'
        '          game.bullets.push(_afG ? _afG.allocBullet(_tbCfg) : Object.assign(_tbCfg, { hitSet: new Set() }));\n'
        '        }\n'
        '      }',
        'turret_grid_clamp_pool',
    )

    # 玩家子弹循环：点-线段 CCD (PHYS-08) + 空间网格查询 (HPERF-01) + 无 Set 穿透与对象池回收 (HPERF-05)
    txt = replace_once(
        txt,
        '    // Player bullets\n'
        '    for (let i = game.bullets.length - 1; i >= 0; i--) {\n'
        '      const b = game.bullets[i];\n'
        '      CB1_ATK = b.own || null; game.cb1Bullet = b; // [CHARS_B1] 伤害/吸血/击杀归属\n'
        '      b.x += b.vx * dt;\n'
        '      b.y += b.vy * dt;\n'
        '      b.life -= dt;\n'
        '      if (b.life <= 0 || Math.abs(b.x) > HALF_ARENA || Math.abs(b.y) > HALF_ARENA) {\n'
        '        PERF3.swapPop(game.bullets, i); // [PERF3]\n'
        '        continue;\n'
        '      }\n'
        '      let hitTree = false;\n'
        '      for (let ti = game.trees.length - 1; ti >= 0; ti--) {\n'
        '        const tr = game.trees[ti];\n'
        '        if (b.hitSet.has(tr) || tr.cb1Grow > 0) continue; // [CHARS_B1] 树苗长成前打不到\n'
        '        if (Math.hypot(tr.x - b.x, tr.y - b.y) < tr.radius + b.radius) {\n'
        '          b.hitSet.add(tr);\n'
        '          tr.hp -= b.dmg;\n'
        '          tr.hitFlash = 0.12;\n'
        '          SFX.hit(false);\n'
        '          addParticles(tr.x, tr.y - 6, \'#4ade80\', 4, 110);\n'
        '          if (tr.hp <= 0) {\n'
        '            addParticles(tr.x, tr.y, \'#4ade80\', 12, 160);\n'
        '            game.rings.push({ x: tr.x, y: tr.y, r: 10, maxR: 48, color: \'#4ade80\', life: 0.25, maxLife: 0.25 });\n'
        '            game.drops.push({ x: tr.x + rand(-8, 8), y: tr.y + rand(-8, 8), kind: \'fruit\', val: Math.max(4, Math.round(game.stats.maxHp * 0.18)), magnet: false });\n'
        '            for (let m = 0; m < 3; m++) {\n'
        '              game.drops.push({ x: tr.x + rand(-14, 14), y: tr.y + rand(-14, 14), kind: \'mat\', val: 1, xp: 2, magnet: false });\n'
        '            }\n'
        '            cb1OnTreeDown(tr, b);\n'
        '            game.trees.splice(ti, 1);\n'
        '          }\n'
        '          if (b.pierce > 0) b.pierce--;\n'
        '          else { PERF3.swapPop(game.bullets, i); hitTree = true; break; } // [PERF3]\n'
        '        }\n'
        '      }\n'
        '      if (hitTree) continue;\n'
        '      for (const en of game.enemies) {\n'
        '        if (en.dead || b.hitSet.has(en)) continue;\n'
        '        if (Math.hypot(en.x - b.x, en.y - b.y) < en.radius + b.radius) {\n'
        '          b.hitSet.add(en);\n'
        '          CB1_EXP = b.splashRadius > 0 ? { dmg: b.dmg, depth: 0 } : null; // [CHARS_B1] 火箭直击/溅射击杀可触发连锁\n'
        '          HITFX.setBullet(b); // [HITFX]\n'
        '          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n'
        '          try { S2.onBulletHit(b, en); } catch (e) {} // [S2]\n'
        '          HITFX.setSrc(b.splashRadius > 0 ? \'blast\' : null); // [HITFX] 溅射算爆炸\n'
        '          if (b.slowDur > 0 && !en.dead) {\n'
        '            const wasSlow = (en.slowTimer || 0) > 0;\n'
        '            en.slowTimer = Math.max(en.slowTimer || 0, b.slowDur);\n'
        '            if (!wasSlow) addFloatText(en.x, en.y - en.radius - 16, \'麻醉减速!\', \'#38bdf8\', 13);\n'
        '          }\n'
        '          if (b.splashRadius > 0) {\n'
        '            game.shake = Math.max(game.shake, 0.7);\n'
        '            game.rings.push({ x: b.x, y: b.y, r: 10, maxR: b.splashRadius, color: \'#fb923c\', life: 0.26, maxLife: 0.26 });\n'
        '            spawnExplosion(b.x, b.y, b.splashRadius);\n'
        '            try { M8.onExplosion(b.x, b.y, b.splashRadius, b.dmg); } catch (e) {} /* [CHAR_RULE] */\n'
        '            if (BF1.fx) cb1NetFx(b.x, b.y, b.splashRadius, 3); // [BUGFIX1] F3 客机看到火箭溅射\n'
        '            addParticles(b.x, b.y, \'#fb923c\', 12, 190);\n'
        '            for (const oen of game.enemies) {\n'
        '              if (!oen.dead && oen !== en && Math.hypot(oen.x - b.x, oen.y - b.y) < b.splashRadius + oen.radius) {\n'
        '                damageEnemy(oen, Math.round(b.dmg * 0.72), b.crit, b.critMult, 120, b.x, b.y);\n'
        '              }\n'
        '            }\n'
        '          }\n'
        '          CB1_EXP = null;\n'
        '          HITFX.clr(); // [HITFX]\n'
        '          if (b.pierce > 0) {\n'
        '            b.pierce--;\n'
        '          } else {\n'
        '            PERF3.swapPop(game.bullets, i); // [PERF3]\n'
        '            break;\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '    }',
        '    // Player bullets [AUDITFIX] PHYS-08 CCD + HPERF-01 空间网格 + HPERF-05 零 GC 对象池\n'
        '    for (let i = game.bullets.length - 1; i >= 0; i--) {\n'
        '      const b = game.bullets[i];\n'
        '      CB1_ATK = b.own || null; game.cb1Bullet = b;\n'
        '      const px0 = b.x, py0 = b.y;\n'
        '      b.x += b.vx * dt;\n'
        '      b.y += b.vy * dt;\n'
        '      b.life -= dt;\n'
        '      let hitTree = false, bulletGone = false;\n'
        '      for (let ti = game.trees.length - 1; ti >= 0; ti--) {\n'
        '        const tr = game.trees[ti];\n'
        '        if ((_afG ? _afG.bulletHasHit(b, tr) : (b.hitSet && b.hitSet.has(tr))) || tr.cb1Grow > 0) continue;\n'
        '        const _trHit = _afG ? _afG.segCircleHit(px0, py0, b.x, b.y, tr.x, tr.y, tr.radius + b.radius) : (Math.hypot(tr.x - b.x, tr.y - b.y) < tr.radius + b.radius);\n'
        '        if (_trHit) {\n'
        '          if (_afG) _afG.bulletMarkHit(b, tr); else if (b.hitSet) b.hitSet.add(tr);\n'
        '          tr.hp -= b.dmg;\n'
        '          tr.hitFlash = 0.12;\n'
        '          SFX.hit(false);\n'
        '          addParticles(tr.x, tr.y - 6, \'#4ade80\', 4, 110);\n'
        '          if (tr.hp <= 0) {\n'
        '            addParticles(tr.x, tr.y, \'#4ade80\', 12, 160);\n'
        '            game.rings.push({ x: tr.x, y: tr.y, r: 10, maxR: 48, color: \'#4ade80\', life: 0.25, maxLife: 0.25 });\n'
        '            game.drops.push({ x: tr.x + rand(-8, 8), y: tr.y + rand(-8, 8), kind: \'fruit\', val: Math.max(4, Math.round(getEffectiveStats().maxHp * 0.18)), magnet: false });\n'
        '            for (let m = 0; m < 3; m++) {\n'
        '              const _md = { x: tr.x + rand(-14, 14), y: tr.y + rand(-14, 14), kind: \'mat\', val: 1, xp: 2, magnet: false };\n'
        '              if (_afG) _afG.pushDrop(game.drops, _md, 180); else game.drops.push(_md);\n'
        '            }\n'
        '            cb1OnTreeDown(tr, b);\n'
        '            game.trees.splice(ti, 1);\n'
        '          }\n'
        '          if (b.pierce > 0) b.pierce--;\n'
        '          else { if (_afG) _afG.swapPopPool(game.bullets, i, \'bullets\'); else PERF3.swapPop(game.bullets, i); hitTree = true; bulletGone = true; break; }\n'
        '        }\n'
        '      }\n'
        '      if (hitTree) continue;\n'
        '      const _qRad = _afG ? (b.radius + Math.max(Math.abs(b.x - px0), Math.abs(b.y - py0)) * 0.5 + 8) : 0;\n'
        '      const _qCnt = _afG ? _afG.queryEnemies(game.enemies, (px0 + b.x) * 0.5, (py0 + b.y) * 0.5, _qRad) : game.enemies.length;\n'
        '      for (let qi = 0; qi < _qCnt; qi++) {\n'
        '        const en = _afG ? game.enemies[_afG.QUERY_BUF[qi]] : game.enemies[qi];\n'
        '        if (!en || en.dead || (_afG ? _afG.bulletHasHit(b, en) : (b.hitSet && b.hitSet.has(en)))) continue;\n'
        '        const _enHit = _afG ? _afG.segCircleHit(px0, py0, b.x, b.y, en.x, en.y, en.radius + b.radius) : (Math.hypot(en.x - b.x, en.y - b.y) < en.radius + b.radius);\n'
        '        if (_enHit) {\n'
        '          if (_afG) _afG.bulletMarkHit(b, en); else if (b.hitSet) b.hitSet.add(en);\n'
        '          CB1_EXP = b.splashRadius > 0 ? { dmg: b.dmg, depth: 0 } : null;\n'
        '          HITFX.setBullet(b);\n'
        '          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n'
        '          try { S2.onBulletHit(b, en); } catch (e) {}\n'
        '          HITFX.setSrc(b.splashRadius > 0 ? \'blast\' : null);\n'
        '          if (b.slowDur > 0 && !en.dead) {\n'
        '            const wasSlow = (en.slowTimer || 0) > 0;\n'
        '            en.slowTimer = Math.max(en.slowTimer || 0, b.slowDur);\n'
        '            if (!wasSlow) addFloatText(en.x, en.y - en.radius - 16, \'麻醉减速!\', \'#38bdf8\', 13);\n'
        '          }\n'
        '          if (b.splashRadius > 0) {\n'
        '            game.shake = Math.max(game.shake, 0.7);\n'
        '            game.rings.push({ x: b.x, y: b.y, r: 10, maxR: b.splashRadius, color: \'#fb923c\', life: 0.26, maxLife: 0.26 });\n'
        '            spawnExplosion(b.x, b.y, b.splashRadius);\n'
        '            try { M8.onExplosion(b.x, b.y, b.splashRadius, b.dmg); } catch (e) {}\n'
        '            if (BF1.fx) cb1NetFx(b.x, b.y, b.splashRadius, 3);\n'
        '            addParticles(b.x, b.y, \'#fb923c\', 12, 190);\n'
        '            const _spCnt = _afG ? _afG.queryEnemies(game.enemies, b.x, b.y, b.splashRadius, _afG.SPLASH_BUF) : game.enemies.length;\n'
        '            for (let si = 0; si < _spCnt; si++) {\n'
        '              const oen = _afG ? game.enemies[_afG.SPLASH_BUF[si]] : game.enemies[si];\n'
        '              if (oen && !oen.dead && oen !== en) {\n'
        '                const sdx = oen.x - b.x, sdy = oen.y - b.y, sLim = b.splashRadius + oen.radius;\n'
        '                if (sdx * sdx + sdy * sdy < sLim * sLim) damageEnemy(oen, Math.round(b.dmg * 0.72), b.crit, b.critMult, 120, b.x, b.y);\n'
        '              }\n'
        '            }\n'
        '          }\n'
        '          CB1_EXP = null;\n'
        '          HITFX.clr();\n'
        '          if (b.pierce > 0) {\n'
        '            b.pierce--;\n'
        '          } else {\n'
        '            if (_afG) _afG.swapPopPool(game.bullets, i, \'bullets\'); else PERF3.swapPop(game.bullets, i);\n'
        '            bulletGone = true;\n'
        '            break;\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '      if (!bulletGone && (b.life <= 0 || Math.abs(b.x) > HALF_ARENA || Math.abs(b.y) > HALF_ARENA)) {\n'
        '        if (_afG) _afG.swapPopPool(game.bullets, i, \'bullets\'); else PERF3.swapPop(game.bullets, i);\n'
        '      }\n'
        '    }',
        'bullets_ccd_grid_pool',
    )

    # 敌人循环：swapPop 删死怪 + 破土/冰冻/眩晕保护帧 + 帧率无关阻尼 + 自爆虫判队友 + 软分离防穿墙
    txt = replace_once(
        txt,
        '      if (en.dead) {\n'
        '        game.enemies.splice(i, 1);\n'
        '        continue;\n'
        '      }\n'
        '      if (en.hitFlash > 0) en.hitFlash -= dt;\n'
        '      if (en.spawnAnim > 0) en.spawnAnim = Math.max(0, en.spawnAnim - dt);\n'
        '      if (en.slowTimer > 0) en.slowTimer = Math.max(0, en.slowTimer - dt);\n'
        '\n'
        '      S2.tickEnemy(en, dt); // [S2]\n'
        '      const _tg = S2.enemyMoveTarget(en, cb1AimTarget(p, en, dt)); // [CHARS_B1][S2]\n'
        '      const dx = _tg.x - en.x;\n'
        '      const dy = _tg.y - en.y;\n'
        '      const dist = Math.hypot(dx, dy) || 1;\n'
        '\n'
        '      if (en.kind === \'charger\') {',
        '      if (en.dead) {\n'
        '        PERF3.swapPop(game.enemies, i); // [AUDITFIX] HPERF-05\n'
        '        continue;\n'
        '      }\n'
        '      if (en.hitFlash > 0) en.hitFlash -= dt;\n'
        '      if (en.spawnAnim > 0) en.spawnAnim = Math.max(0, en.spawnAnim - dt);\n'
        '      if (en.slowTimer > 0) en.slowTimer = Math.max(0, en.slowTimer - dt);\n'
        '\n'
        '      S2.tickEnemy(en, dt); // [S2]\n'
        '      const _tg = S2.enemyMoveTarget(en, cb1AimTarget(p, en, dt)); // [CHARS_B1][S2]\n'
        '      const dx = _tg.x - en.x;\n'
        '      const dy = _tg.y - en.y;\n'
        '      const dist = Math.hypot(dx, dy) || 1;\n'
        '      const _enStunned = ((en.s2Freeze || 0) > 0 || (en.m7bStun || 0) > 0 || (en.spawnAnim || 0) > 0); // [AUDITFIX] COMBAT-04/10\n'
        '\n'
        '      if (_enStunned) { en.vx = 0; en.vy = 0; }\n'
        '      else if (en.kind === \'charger\') {',
        'enemy_stun_spawn_guard',
    )
    txt = replace_once(
        txt,
        '        } else {\n'
        '          en.vx *= 0.9; en.vy *= 0.9;\n'
        '        }\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0 && dist < 440) {',
        '        } else {\n'
        '          const _d9 = _afG ? _afG.dampFactor(0.9, dt) : 0.9; en.vx *= _d9; en.vy *= _d9; // [AUDITFIX] PHYS-07\n'
        '        }\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0 && dist < 440) {',
        'enemy_spitter_damp',
    )
    txt = replace_once(
        txt,
        '        else { en.vx *= 0.85; en.vy *= 0.85; }\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0 && dist < 560) {',
        '        else { const _d85 = _afG ? _afG.dampFactor(0.85, dt) : 0.85; en.vx *= _d85; en.vy *= _d85; } // [AUDITFIX] PHYS-07\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0 && dist < 560) {',
        'enemy_sniper_damp',
    )
    txt = replace_once(
        txt,
        '        else { en.vx *= 0.9; en.vy *= 0.9; }\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0) {',
        '        else { const _dh9 = _afG ? _afG.dampFactor(0.9, dt) : 0.9; en.vx *= _dh9; en.vy *= _dh9; } // [AUDITFIX] PHYS-07\n'
        '        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '        if (en.aiTimer <= 0) {',
        'enemy_healer_damp',
    )
    txt = replace_once(
        txt,
        '        if (en.aiState === \'fuse\') {\n'
        '          en.vx *= 0.85; en.vy *= 0.85;\n'
        '          en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '          if (en.aiTimer <= 0) {\n'
        '            en.selfDetonated = true;\n'
        '            game.shake = Math.max(game.shake, 1.1);\n'
        '            game.rings.push({ x: en.x, y: en.y, r: 10, maxR: 112, color: \'#ef4444\', life: 0.3, maxLife: 0.3 });\n'
        '            spawnExplosion(en.x, en.y, 112);\n'
        '            if (BF1.fx) cb1NetFx(en.x, en.y, 112, 4); // [BUGFIX1] F3 客机看到自爆\n'
        '            addParticles(en.x, en.y, \'#fb923c\', 18, 220);\n'
        '            if (Math.hypot(p.x - en.x, p.y - en.y) < 105) hurtPlayer(en.dmg);\n'
        '            killEnemy(en);\n'
        '            continue;\n'
        '          }',
        '        if (en.aiState === \'fuse\') {\n'
        '          const _db85 = _afG ? _afG.dampFactor(0.85, dt) : 0.85; en.vx *= _db85; en.vy *= _db85; // [AUDITFIX] PHYS-07\n'
        '          en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n'
        '          if (en.aiTimer <= 0) {\n'
        '            en.selfDetonated = true;\n'
        '            game.shake = Math.max(game.shake, 1.1);\n'
        '            game.rings.push({ x: en.x, y: en.y, r: 10, maxR: 112, color: \'#ef4444\', life: 0.3, maxLife: 0.3 });\n'
        '            spawnExplosion(en.x, en.y, 112);\n'
        '            if (BF1.fx) cb1NetFx(en.x, en.y, 112, 4); // [BUGFIX1] F3 客机看到自爆\n'
        '            addParticles(en.x, en.y, \'#fb923c\', 18, 220);\n'
        '            if (!_hostDown && Math.hypot(p.x - en.x, p.y - en.y) < 105) hurtPlayer(en.dmg);\n'
        '            for (const al of (game.allies || [])) { if (!al.dead && Math.hypot(al.x - en.x, al.y - en.y) < 105) cb1HurtAlly(al, en.dmg); } // [AUDITFIX] PHYS-13 自爆虫同步判定队友\n'
        '            killEnemy(en);\n'
        '            continue;\n'
        '          }',
        'enemy_bomber_damp_allies',
    )
    txt = replace_once(
        txt,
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
        '      // Soft separation（[AUDITFIX] PHYS-06 跳过 dead + dt 指数阻尼 + 回夹边界）\n'
        '      if (!(typeof MOBPERF !== \'undefined\' && MOBPERF.on && game.enemies.length >= 24)) {\n'
        '        const _pk = 1 - Math.pow(1 - Math.min(0.45, S2.on ? 0.58 : 0.35), dt * 60);\n'
        '        for (let j = i - 1; j >= 0; j--) {\n'
        '          const o = game.enemies[j];\n'
        '          if (!o || o.dead) continue;\n'
        '          const sx = en.x - o.x, sy = en.y - o.y;\n'
        '          const minD = en.radius + o.radius;\n'
        '          const d2 = sx * sx + sy * sy;\n'
        '          if (d2 > 0.01 && d2 < minD * minD) {\n'
        '            const d = Math.sqrt(d2);\n'
        '            const push = (minD - d) * _pk;\n'
        '            const nx = sx / d, ny = sy / d;\n'
        '            en.x = clamp(en.x + nx * push, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n'
        '            en.y = clamp(en.y + ny * push, -HALF_ARENA + en.radius, HALF_ARENA - en.radius);\n'
        '            o.x = clamp(o.x - nx * push, -HALF_ARENA + o.radius, HALF_ARENA - o.radius);\n'
        '            o.y = clamp(o.y - ny * push, -HALF_ARENA + o.radius, HALF_ARENA - o.radius);\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '\n'
        '      // Player contact damage（[AUDITFIX] COMBAT-04 破土保护帧不造成接触伤害）\n'
        '      if (!_hostDown && !(en.spawnAnim > 0) && Math.hypot(p.x - en.x, p.y - en.y) < p.radius + en.radius - 4) {\n'
        '        hurtPlayer(en.dmg);\n'
        '      }\n'
        '    }\n'
        '    if (typeof MOBPERF !== \'undefined\' && MOBPERF.on && game.enemies.length >= 24) MOBPERF.separateEnemies(game.enemies, S2.on ? 0.58 : 0.35, dt, HALF_ARENA); // [MOBPERF][AUDITFIX] O(N) 空间哈希软分离+回夹',
        'enemy_softsep_and_contact',
    )

    # 敌弹跳过倒地房主 + swapPop；掉落物拾取走 getEffectiveStats + swapPop；粒子阻尼改 dampFactor
    txt = replace_once(
        txt,
        '      if (eb.life <= 0 || Math.abs(eb.x) > HALF_ARENA || Math.abs(eb.y) > HALF_ARENA) {\n'
        '        game.enemyBullets.splice(i, 1);\n'
        '        continue;\n'
        '      }\n'
        '      if (Math.hypot(eb.x - p.x, eb.y - p.y) < eb.radius + p.radius - 3) {\n'
        '        game.enemyBullets.splice(i, 1);\n'
        '        hurtPlayer(eb.dmg);\n'
        '        continue;\n'
        '      }\n'
        '      if (cb1BulletHitsAlly(eb)) game.enemyBullets.splice(i, 1); // [CHARS_B1 · B9] 队友也会被敌人子弹打中（同 hurtPlayer 公式）',
        '      if (eb.life <= 0 || Math.abs(eb.x) > HALF_ARENA || Math.abs(eb.y) > HALF_ARENA) {\n'
        '        PERF3.swapPop(game.enemyBullets, i); // [AUDITFIX] HPERF-05\n'
        '        continue;\n'
        '      }\n'
        '      if (!_hostDown && Math.hypot(eb.x - p.x, eb.y - p.y) < eb.radius + p.radius - 3) { // [AUDITFIX] PHYS-17 倒地房主不吞弹\n'
        '        PERF3.swapPop(game.enemyBullets, i);\n'
        '        hurtPlayer(eb.dmg);\n'
        '        continue;\n'
        '      }\n'
        '      if (cb1BulletHitsAlly(eb)) PERF3.swapPop(game.enemyBullets, i);',
        'enemy_bullets_down_and_swappop',
    )
    txt = replace_once(
        txt,
        '      const pullR = d.kind === \'fruit\' ? 68 : game.stats.pickupRange;',
        '      const pullR = d.kind === \'fruit\' ? 68 : (getEffectiveStats().pickupRange || 110); // [AUDITFIX] PHYS-19',
        'drops_pickup_range_eff',
    )
    txt = replace_once(
        txt,
        '          const prev = p.hp;\n'
        '          p.hp = Math.min(game.stats.maxHp, p.hp + Math.max(1, Math.round(d.val * S2.healMult()))); // [S2]\n'
        '          cb1OnFruit(p); // [CHARS_B1]\n'
        '          const healed = Math.round(p.hp - prev);',
        '          const prev = p.hp;\n'
        '          const _effMaxF = getEffectiveStats().maxHp; // [AUDITFIX] PHYS-05 吃果不反扣血\n'
        '          p.hp = Math.min(_effMaxF, p.hp + Math.max(1, Math.round(d.val * S2.healMult())));\n'
        '          cb1OnFruit(p);\n'
        '          const healed = Math.max(0, Math.round(p.hp - prev));',
        'drops_fruit_eff_maxhp',
    )
    txt = replace_once(
        txt,
        '        game.drops.splice(i, 1);\n'
        '      }\n'
        '    }\n'
        '\n'
        '    // Particles, slashes, floating texts [PERF3] swap-and-pop + 对象池回收\n'
        '    for (let i = game.particles.length - 1; i >= 0; i--) {\n'
        '      const pt = game.particles[i];\n'
        '      pt.x += pt.vx * dt;\n'
        '      pt.y += pt.vy * dt;\n'
        '      pt.vx *= 0.92; pt.vy *= 0.92;',
        '        PERF3.swapPop(game.drops, i); // [AUDITFIX] HPERF-05\n'
        '      }\n'
        '    }\n'
        '\n'
        '    // Particles, slashes, floating texts [PERF3] swap-and-pop + 对象池回收\n'
        '    const _ptDamp = _afG ? _afG.dampFactor(0.92, dt) : 0.92; // [AUDITFIX] PHYS-07\n'
        '    for (let i = game.particles.length - 1; i >= 0; i--) {\n'
        '      const pt = game.particles[i];\n'
        '      pt.x += pt.vx * dt;\n'
        '      pt.y += pt.vy * dt;\n'
        '      pt.vx *= _ptDamp; pt.vy *= _ptDamp;',
        'drops_swappop_and_particle_damp',
    )

    # 33. [fireWeapon / gainXp / finishWave]
    # fireWeapon: 贴墙子弹夹紧 + allocBullet；近战砍果树 + 查空间网格
    txt = replace_once(
        txt,
        '        game.bullets.push({\n'
        '          x: wx + Math.cos(a) * 16,\n'
        '          y: wy + Math.sin(a) * 16,\n'
        '          vx: Math.cos(a) * def.speed,\n'
        '          vy: Math.sin(a) * def.speed,\n'
        '          dmg: ws.dmg,\n'
        '          crit: ws.crit,\n'
        '          critMult: ws.critMult,\n'
        '          pierce: def.pierce + (wInst.tier >= 3 ? 1 : 0) + (ws.cb1Pierce || 0),\n'
        '          own: CB1_ATK,\n'
        '          life: (ws.range + 60) / def.speed,\n'
        '          radius: def.id === \'laser\' ? 6 : 4.5,\n'
        '          color: def.id === \'laser\' ? weaponTierColor(wInst.tier) : def.color,\n'
        '          isLaser: def.id === \'laser\', wid: def.id, // [BULLETART] 选图用\n'
        '          splashRadius: def.splashRadius ? M8.adjustSplashRadius(def.splashRadius + (wInst.tier - 1) * 14) : 0, /* [CHAR_RULE] */\n'
        '          slowDur: def.slowDur ? def.slowDur + (wInst.tier - 1) * 0.45 : 0,\n'
        '          tier: wInst.tier,\n'
        '          hitSet: new Set()\n'
        '        });',
        '        const _bx0 = clamp(wx + Math.cos(a) * 16, -HALF_ARENA + 4, HALF_ARENA - 4); // [AUDITFIX] COMBAT-05 防贴墙首帧越界秒删\n'
        '        const _by0 = clamp(wy + Math.sin(a) * 16, -HALF_ARENA + 4, HALF_ARENA - 4);\n'
        '        const _bCfg = {\n'
        '          x: _bx0, y: _by0, vx: Math.cos(a) * def.speed, vy: Math.sin(a) * def.speed,\n'
        '          dmg: ws.dmg, crit: ws.crit, critMult: ws.critMult,\n'
        '          pierce: def.pierce + (wInst.tier >= 3 ? 1 : 0) + (ws.cb1Pierce || 0),\n'
        '          own: CB1_ATK, life: (ws.range + 60) / def.speed,\n'
        '          radius: def.id === \'laser\' ? 6 : 4.5,\n'
        '          color: def.id === \'laser\' ? weaponTierColor(wInst.tier) : def.color,\n'
        '          isLaser: def.id === \'laser\', wid: def.id,\n'
        '          splashRadius: def.splashRadius ? M8.adjustSplashRadius(def.splashRadius + (wInst.tier - 1) * 14, CB1_ATK ? CB1_ATK.charId : null) : 0,\n'
        '          slowDur: def.slowDur ? def.slowDur + (wInst.tier - 1) * 0.45 : 0,\n'
        '          tier: wInst.tier\n'
        '        };\n'
        '        game.bullets.push((typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.allocBullet(_bCfg) : Object.assign(_bCfg, { hitSet: new Set() }));',
        'fireweapon_clamp_and_pool',
    )
    txt = replace_once(
        txt,
        '    if (net.mode === \'host\') {\n'
        '      updateCoopAllies(dt);',
        '    if (net.mode === \'host\') {\n'
        '      if (_afG && game.allies && game.allies.length) _afG.buildEnemyGrid(game.enemies); // [AUDITFIX] HPERF-01 刷新敌群网格供队友索敌与避险\n'
        '      updateCoopAllies(dt);',
        'update_grid_before_allies',
    )
    txt = replace_once(
        txt,
        '      const hitArc = def.swingStyle === \'sweep\' ? 1.15 : 0.42;\n'
        '      for (const en of game.enemies) {',
        '      const hitArc = def.swingStyle === \'sweep\' ? 1.15 : 0.42;\n'
        '      // [AUDITFIX] COMBAT-06 近战挥砍/刺击可砍倒成熟果树\n'
        '      for (let ti = (game.trees || []).length - 1; ti >= 0; ti--) {\n'
        '        const tr = game.trees[ti];\n'
        '        if (!tr || tr.cb1Grow > 0) continue;\n'
        '        const tdx = tr.x - wx, tdy = tr.y - wy, tdist = Math.hypot(tdx, tdy);\n'
        '        if (tdist <= ws.range + tr.radius) {\n'
        '          let tdiff = Math.atan2(tdy, tdx) - ang;\n'
        '          while (tdiff > Math.PI) tdiff -= Math.PI * 2; while (tdiff < -Math.PI) tdiff += Math.PI * 2;\n'
        '          if (Math.abs(tdiff) <= hitArc || tdist < 38) {\n'
        '            tr.hp -= ws.dmg; tr.hitFlash = 0.12; SFX.hit(false);\n'
        '            addParticles(tr.x, tr.y - 6, \'#4ade80\', 4, 110);\n'
        '            if (tr.hp <= 0) {\n'
        '              addParticles(tr.x, tr.y, \'#4ade80\', 12, 160);\n'
        '              game.rings.push({ x: tr.x, y: tr.y, r: 10, maxR: 48, color: \'#4ade80\', life: 0.25, maxLife: 0.25 });\n'
        '              game.drops.push({ x: tr.x + rand(-8, 8), y: tr.y + rand(-8, 8), kind: \'fruit\', val: Math.max(4, Math.round(getEffectiveStats().maxHp * 0.18)), magnet: false });\n'
        '              for (let m = 0; m < 3; m++) game.drops.push({ x: tr.x + rand(-14, 14), y: tr.y + rand(-14, 14), kind: \'mat\', val: 1, xp: 2, magnet: false });\n'
        '              cb1OnTreeDown(tr, { own: CB1_ATK });\n'
        '              game.trees.splice(ti, 1);\n'
        '            }\n'
        '          }\n'
        '        }\n'
        '      }\n'
        '      for (const en of game.enemies) {',
        'fireweapon_melee_hit_trees',
    )
    txt = replace_once(
        txt,
        '      game.stats.maxHp += 1;\n'
        '      game.player.hp = Math.min(game.stats.maxHp, game.player.hp + 1);',
        '      game.stats.maxHp += 1;\n'
        '      game.player.hp = Math.min(getEffectiveStats().maxHp, game.player.hp + 1); // [AUDITFIX] PHYS-05',
        'gainxp_eff_maxhp',
    )
    txt = replace_once(
        txt,
        '    // Sweep uncollected materials into Bag for next wave 2x\n'
        '    let leftover = 0;\n'
        '    for (const d of game.drops) {\n'
        '      if (d.kind === \'mat\') leftover += d.val;\n'
        '    }\n'
        '    game.bag += leftover;\n'
        '\n'
        '    // Harvesting bonus\n'
        '    if (game.stats.harvesting > 0) {\n'
        '      const _cb1Hv = cb1HarvestMult(game.player, game.stats.harvesting); // [CHARS_B1] 嫌犯逃走 −20%\n'
        '      game.materials += _cb1Hv;\n'
        '      gainXp(Math.round(_cb1Hv * 0.8));\n'
        '      game.stats.harvesting = Math.round(game.stats.harvesting * 1.05);\n'
        '    }',
        '    // Sweep uncollected drops: [AUDITFIX] ECON-03 残留宝箱兜底入账 + 残留材料补发经验\n'
        '    let leftover = 0, leftXp = 0;\n'
        '    for (const d of game.drops) {\n'
        '      if (d.kind === \'mat\') { leftover += d.val || 0; leftXp += d.xp || 0; }\n'
        '      else if (d.kind === \'crate\') { game.pendingCrates++; try { M6.onCratePickup(); } catch (e) {} }\n'
        '      else if (d.kind === \'fruit\' && game.player && game.player.hp > 0) { game.player.hp = Math.min(getEffectiveStats().maxHp, game.player.hp + Math.max(1, Math.round((d.val || 3) * S2.healMult()))); cb1OnFruit(game.player); }\n'
        '    }\n'
        '    game.drops = [];\n'
        '    game.bag += leftover;\n'
        '    if (leftXp > 0) gainXp(leftXp);\n'
        '\n'
        '    // Harvesting bonus [AUDITFIX] PHYS-19 读 getEffectiveStats().harvesting\n'
        '    const _effHv = getEffectiveStats().harvesting || 0;\n'
        '    if (_effHv > 0) {\n'
        '      const _cb1Hv = cb1HarvestMult(game.player, Math.round(_effHv));\n'
        '      game.materials += _cb1Hv;\n'
        '      gainXp(Math.round(_cb1Hv * 0.8));\n'
        '      if (game.stats.harvesting > 0) game.stats.harvesting = Math.round(game.stats.harvesting * 1.05);\n'
        '    }',
        'finishwave_leftover_and_harvest',
    )
    txt = replace_once(
        txt,
        '    if (ShopNPC.enabled && ShopNPC.begin()) return;',
        '    // [AUDITFIX] COMBAT-02 进 ShopNPC 前先复活倒地房主/队友并打 _revivedHalf 标记，下波严格半血\n'
        '    if (typeof REV !== \'undefined\' && REV) {\n'
        '      const _effMx = getEffectiveStats().maxHp;\n'
        '      if (REV.isDown(0) || game.player.hp <= 0) game.player.hp = Math.max(1, Math.ceil(_effMx * 0.5));\n'
        '      (game.allies || []).forEach(al => { if (al.dead || al.hp <= 0) { al.dead = false; al._revivedHalf = true; al.hp = Math.max(1, Math.ceil((al.maxHp || 20) * 0.5)); } });\n'
        '      REV.onWaveStart();\n'
        '    }\n'
        '    if (ShopNPC.enabled && ShopNPC.begin()) return;',
        'finishwave_revive_before_shopnpc',
    )

    # 34. [ECON-05][PHYS-03][COOP-05][COOP-12] 升级/宝箱/商店全按钮防重入与锁定置灰 + 独臂土豆 1 槽升阶/替换折抵 + 客机 Ready/Unready 按钮
    txt = replace_once(
        txt,
        '      card.addEventListener(\'click\', () => {\n'
        '        SFX.buy();\n'
        '        game.stats[ch.stat] += ch.val;\n'
        '        if (ch.stat === \'maxHp\') game.player.hp += ch.val;\n'
        '        game.pendingLevelUps--;',
        '      card.addEventListener(\'click\', () => {\n'
        '        if (game._lvPickLock || game.pendingLevelUps <= 0 || sdShopLocked()) return; // [AUDITFIX] ECON-05 防 200ms 退场连点/双指重复领\n'
        '        game._lvPickLock = true;\n'
        '        try { card.blur(); } catch (e) {}\n'
        '        SFX.buy();\n'
        '        game.stats[ch.stat] += ch.val;\n'
        '        if (ch.stat === \'maxHp\') game.player.hp += ch.val;\n'
        '        game.pendingLevelUps = Math.max(0, game.pendingLevelUps - 1);\n'
        '        setTimeout(() => { if (game) game._lvPickLock = false; }, 200);',
        'levelup_reentry_lock',
    )
    txt = replace_once(
        txt,
        '    rerollBtn.disabled = game.materials < game.levelRerollCost;',
        '    rerollBtn.disabled = game.materials < game.levelRerollCost || sdShopLocked(); // [AUDITFIX] COOP-05',
        'levelup_reroll_disabled',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'levelRerollBtn\').addEventListener(\'click\', () => {\n'
        '    if (game.materials < game.levelRerollCost) return;',
        '  document.getElementById(\'levelRerollBtn\').addEventListener(\'click\', () => {\n'
        '    if (game.materials < game.levelRerollCost || sdShopLocked()) return; // [AUDITFIX] COOP-05',
        'levelup_reroll_lock_guard',
    )
    txt = replace_once(
        txt,
        '    rerollBtn.disabled = !cb1CanPay(game.shopRerollCost);',
        '    rerollBtn.disabled = !cb1CanPay(game.shopRerollCost) || sdShopLocked(); // [AUDITFIX] COOP-05',
        'shop_reroll_disabled',
    )
    txt = replace_once(
        txt,
        '          <button class="lock-btn ${offer.locked ? \'locked\' : \'\'}" type="button" aria-label="锁定">',
        '          <button class="lock-btn ${offer.locked ? \'locked\' : \'\'}" type="button" aria-label="锁定" ${sdShopLocked() ? \'disabled\' : \'\'}>',
        'shop_lockbtn_disabled',
    )
    txt = replace_once(
        txt,
        '          ${_s2Evo ? `<button id="doEvolveBtn" class="btn-merge" type="button" style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;">${(typeof ICON1_ON === \'undefined\' || ICON1_ON) ? UI_ICONS.bolt(14) : \'⚡\'} 进化→${_s2Evo.name} (${_s2Evo.cost})</button>` : \'\'}\n'
        '          ${mergeIdxs.length >= MERGE_NEED ? `<button id="doMergeBtn" class="btn-merge" type="button">${UI_ICONS.merge(13)} 三合一进阶</button>` : \'\'}',
        '          ${_s2Evo ? `<button id="doEvolveBtn" class="btn-merge" type="button" ${sdShopLocked() ? \'disabled\' : \'\'} style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;">${(typeof ICON1_ON === \'undefined\' || ICON1_ON) ? UI_ICONS.bolt(14) : \'⚡\'} 进化→${_s2Evo.name} (${_s2Evo.cost})</button>` : \'\'}\n'
        '          ${mergeIdxs.length >= MERGE_NEED ? `<button id="doMergeBtn" class="btn-merge" type="button" ${sdShopLocked() ? \'disabled\' : \'\'}>${UI_ICONS.merge(13)} 三合一进阶</button>` : \'\'}',
        'shop_evo_merge_disabled',
    )
    txt = replace_once(
        txt,
        '  function canMergeWeapon(id, tier) {\n'
        '    if (tier >= MAX_WEAPON_TIER) return false;\n'
        '    return countWeaponsOf(id, tier) >= (MERGE_NEED - 1);\n'
        '  }',
        '  function canMergeWeapon(id, tier) {\n'
        '    if (tier >= MAX_WEAPON_TIER) return false;\n'
        '    if (typeof M8 !== \'undefined\' && M8.maxWeaponSlots() === 1) return countWeaponsOf(id, tier) >= 1; // [AUDITFIX] PHYS-03 独臂 1 槽同款同阶直接升阶\n'
        '    return countWeaponsOf(id, tier) >= (MERGE_NEED - 1);\n'
        '  }',
        'canmerge_onearm',
    )
    txt = replace_once(
        txt,
        '    if (net.mode === \'client\') {\n'
        '      nBtn.disabled = net.clientReady;\n'
        '      const ri = net.remoteReadyInfo;\n'
        '      if (net.clientReady) {\n'
        '        nBtn.innerHTML = (ri && ri.countdown > 0)\n'
        '          ? `已就绪 · ${ri.countdown}s 后开战`\n'
        '          : `已就绪 · 等待开波`;\n'
        '        nBtn.title = \'已同步装备并准备就绪，等待队友/房主开启下一波\';',
        '    if (net.mode === \'client\') {\n'
        '      const _canUnr = !!(net.clientReady && (!ShopNPC.active || ShopNPC.timeLeft > 0.5));\n'
        '      nBtn.disabled = !!(net.clientReady && !_canUnr); // [AUDITFIX] COOP-05 Q3-A 允许再次点击取消准备\n'
        '      const ri = net.remoteReadyInfo;\n'
        '      if (net.clientReady) {\n'
        '        nBtn.innerHTML = (ri && ri.countdown > 0)\n'
        '          ? `已就绪(${ri.countdown}s) · 点此取消`\n'
        '          : `已就绪 · 点此取消准备`;\n'
        '        nBtn.title = \'已同步装备并锁定交易，再次点击可取消准备继续购物\';',
        'rendershop_client_unready_btn',
    )
    txt = replace_once(
        txt,
        '      if (net.hostReady && readyCnt < totalFriends) {\n'
        '        nBtn.disabled = true;\n'
        '        nBtn.innerHTML = `等待队友 ${readyCnt}/${totalFriends} · ${net.countdownSec}s`;',
        '      if (net.hostReady && readyCnt < totalFriends) {\n'
        '        nBtn.disabled = true;\n'
        '        nBtn.innerHTML = net.countdownSec > 0 ? `等待队友 ${readyCnt}/${totalFriends} · ${net.countdownSec}s` : `等待队友 ${readyCnt}/${totalFriends}`; // [AUDITFIX] COOP-12 消除 0s',
        'rendershop_host_no_0s',
    )
    txt = replace_once(
        txt,
        '      const _m8MaxW = M8.maxWeaponSlots();\n'
        '      const fullAndNoMerge = offer.kind === \'weapon\' && (_m8MaxW <= 0 || (game.weapons.length >= _m8MaxW && !canMergeWeapon(offer.id, offer.tier))); /* [CHAR_RULE] */\n'
        '      const _sdIt = offer.kind === \'item\' ? sdItemDef(offer.id) : null;\n'
        '      const _sdMaxed = !!(_sdIt && !offer.sold && _sdIt.maxStack && sdItemCount(game.items, _sdIt.id) >= _sdIt.maxStack);\n'
        '      const canAfford = cb1CanPay(offer.price) && !offer.sold && !fullAndNoMerge && !_sdMaxed && !sdShopLocked();\n'
        '      const willMerge = offer.kind === \'weapon\' && game.weapons.length >= 6 && canMergeWeapon(offer.id, offer.tier);',
        '      const _m8MaxW = M8.maxWeaponSlots();\n'
        '      const _oneArmSwap = (offer.kind === \'weapon\' && _m8MaxW === 1 && game.weapons.length >= 1 && !canMergeWeapon(offer.id, offer.tier)); // [AUDITFIX] PHYS-03 Q2-A\n'
        '      const _oneArmRefund = _oneArmSwap ? sdSellValue(game.weapons[0]) : 0;\n'
        '      const _effPrice = _oneArmSwap ? Math.max(0, offer.price - _oneArmRefund) : offer.price;\n'
        '      const fullAndNoMerge = offer.kind === \'weapon\' && (_m8MaxW <= 0 || (_m8MaxW > 1 && game.weapons.length >= _m8MaxW && !canMergeWeapon(offer.id, offer.tier)));\n'
        '      const _sdIt = offer.kind === \'item\' ? sdItemDef(offer.id) : null;\n'
        '      const _sdMaxed = !!(_sdIt && !offer.sold && _sdIt.maxStack && sdItemCount(game.items, _sdIt.id) >= _sdIt.maxStack);\n'
        '      const canAfford = cb1CanPay(_effPrice) && !offer.sold && !fullAndNoMerge && !_sdMaxed && !sdShopLocked();\n'
        '      const willMerge = offer.kind === \'weapon\' && game.weapons.length >= _m8MaxW && _m8MaxW > 0 && canMergeWeapon(offer.id, offer.tier);',
        'rendershop_onearm_pricing',
    )
    txt = replace_once(
        txt,
        '            ${offer.sold ? \'已购\' : fullAndNoMerge ? \'槽位已满\' : _sdMaxed ? \'已达上限\' : (willMerge ? UI_ICONS.merge(14) + \' 合成 \' : UI_ICONS.crystal(13) + \' \') + offer.price}',
        '            ${offer.sold ? \'已购\' : fullAndNoMerge ? \'槽位已满\' : _sdMaxed ? \'已达上限\' : (_oneArmSwap ? \'换武 \' + UI_ICONS.crystal(13) + \' \' + _effPrice : (willMerge ? UI_ICONS.merge(14) + \' 升阶 \' : UI_ICONS.crystal(13) + \' \') + offer.price)}',
        'rendershop_onearm_btn_txt',
    )
    txt = replace_once(
        txt,
        '      if (mergeBtn) {\n'
        '        mergeBtn.addEventListener(\'click\', () => {\n'
        '          sdCommitUndo();',
        '      if (mergeBtn) {\n'
        '        mergeBtn.addEventListener(\'click\', () => {\n'
        '          if (sdShopLocked()) return; // [AUDITFIX] COOP-05\n'
        '          sdCommitUndo();',
        'rendershop_merge_lock_guard',
    )
    txt = replace_once(
        txt,
        '  function buyOffer(idx) {\n'
        '    const offer = game.shopOffers[idx];\n'
        '    if (!offer || offer.sold || !cb1CanPay(offer.price) || sdShopLocked()) return;\n'
        '    const it = offer.kind === \'item\' ? ITEMS.find(x => x.id === offer.id) : null;\n'
        '    if (offer.kind === \'item\' && (!it || (it.maxStack && sdItemCount(game.items, it.id) >= it.maxStack))) return;\n'
        '\n'
        '    const gridEl = document.getElementById(\'shopGrid\');\n'
        '    const buyBtn = gridEl && gridEl.children[idx] && gridEl.children[idx].querySelector(\'.buy-btn\');\n'
        '    const matEl = document.querySelector(\'#shopOverlay .shop-mat\') || document.getElementById(\'shopMatText\');\n'
        '    const preSlotIdx = game.weapons.length;\n'
        '    const preSlotEl = document.querySelectorAll(\'#weaponSlots .weapon-slot\')[Math.min(preSlotIdx, 5)];\n'
        '\n'
        '    const _m7aSyn0 = M7A.snapshotSynergies(); /* [SHOP_READ] */\n'
        '    let undo = null, label = \'\', canUndo = false;\n'
        '    if (offer.kind === \'weapon\') {\n'
        '      const canAdd = game.weapons.length < M8.maxWeaponSlots(); /* [CHAR_RULE] */\n'
        '      const canCompleteMerge = offer.tier < MAX_WEAPON_TIER && countWeaponsOf(offer.id, offer.tier) >= (MERGE_NEED - 1);\n'
        '      if (!canAdd && !canCompleteMerge) return;\n'
        '      sdCommitUndo();\n'
        '      const mat0 = game.materials, wasLocked = offer.locked, stamp0 = game.stampUsed || 0;\n'
        '      const rebate = sdStampRebate(offer.price);\n'
        '      game.materials -= offer.price - rebate; cb1OnSpend(offer.price - rebate, 1);\n'
        '      if (rebate) game.stampUsed = stamp0 + 1;\n'
        '      offer.sold = true;\n'
        '      offer.locked = false;\n'
        '      const inst = sdInitInst(createWeaponInstance(offer.id, offer.tier), offer.price - rebate);\n'
        '      game.weapons.push(inst);\n'
        '      const merged = maybeAutoMerge(offer.id, offer.tier);\n'
        '      if (!merged) {\n'
        '        game._justBoughtUid = inst.uid;\n'
        '        setTimeout(() => { if (game._justBoughtUid === inst.uid) game._justBoughtUid = null; }, 400);\n'
        '        undo = { type: \'buy\', kind: \'weapon\', offer, wasLocked, mat0, inst, stamp0 };\n'
        '        canUndo = true;\n'
        '        label = `已购 ${WEAPONS[offer.id].name}`;\n'
        '        SFX.buy();\n'
        '      } else {\n'
        '        label = `自动合成：${WEAPONS[offer.id].name} 升至 ${weaponTierName(merged.tier)}！`;\n'
        '      }\n'
        '      if (rebate) label += ` · 早鸟返还 +${rebate}`;',
        '  function buyOffer(idx) {\n'
        '    const offer = game.shopOffers[idx];\n'
        '    if (!offer || offer.sold || sdShopLocked()) return;\n'
        '    const _maxW = M8.maxWeaponSlots();\n'
        '    const _isOneArmUpgrade = (offer.kind === \'weapon\' && _maxW === 1 && game.weapons.length === 1 && offer.tier < MAX_WEAPON_TIER && game.weapons[0].id === offer.id && game.weapons[0].tier === offer.tier);\n'
        '    const _isOneArmSwap = (offer.kind === \'weapon\' && _maxW === 1 && game.weapons.length === 1 && !_isOneArmUpgrade);\n'
        '    const _swapCredit = _isOneArmSwap ? sdSellValue(game.weapons[0]) : 0;\n'
        '    const _payPrice = _isOneArmSwap ? Math.max(0, offer.price - _swapCredit) : offer.price;\n'
        '    if (!cb1CanPay(_payPrice)) return;\n'
        '    const it = offer.kind === \'item\' ? ITEMS.find(x => x.id === offer.id) : null;\n'
        '    if (offer.kind === \'item\' && (!it || (it.maxStack && sdItemCount(game.items, it.id) >= it.maxStack))) return;\n'
        '\n'
        '    const gridEl = document.getElementById(\'shopGrid\');\n'
        '    const buyBtn = gridEl && gridEl.children[idx] && gridEl.children[idx].querySelector(\'.buy-btn\');\n'
        '    const matEl = document.querySelector(\'#shopOverlay .shop-mat\') || document.getElementById(\'shopMatText\');\n'
        '    const preSlotIdx = game.weapons.length;\n'
        '    const preSlotEl = document.querySelectorAll(\'#weaponSlots .weapon-slot\')[Math.min(preSlotIdx, 5)];\n'
        '\n'
        '    const _m7aSyn0 = M7A.snapshotSynergies(); /* [SHOP_READ] */\n'
        '    let undo = null, label = \'\', canUndo = false;\n'
        '    if (offer.kind === \'weapon\') {\n'
        '      if (_maxW <= 0) return;\n'
        '      const canAdd = game.weapons.length < _maxW;\n'
        '      const canCompleteMerge = offer.tier < MAX_WEAPON_TIER && countWeaponsOf(offer.id, offer.tier) >= (MERGE_NEED - 1);\n'
        '      if (!canAdd && !canCompleteMerge && !_isOneArmUpgrade && !_isOneArmSwap) return;\n'
        '      sdCommitUndo();\n'
        '      const mat0 = game.materials, wasLocked = offer.locked, stamp0 = game.stampUsed || 0;\n'
        '      const rebate = sdStampRebate(_payPrice);\n'
        '      game.materials -= (_payPrice - rebate); cb1OnSpend(_payPrice - rebate, 1);\n'
        '      if (rebate) game.stampUsed = stamp0 + 1;\n'
        '      offer.sold = true;\n'
        '      offer.locked = false;\n'
        '      if (_isOneArmUpgrade) { // [AUDITFIX] PHYS-03 Q2-A 独臂原地升阶 T1->T2->T3\n'
        '        const w0 = game.weapons[0];\n'
        '        w0.tier++; w0.sv = (w0.sv || WEAPONS[w0.id].price) + (offer.price - rebate) / Math.sqrt(sdPI(game.wave || 1)); w0.mergedFrom = true;\n'
        '        game.justMergedUid = w0.uid;\n'
        '        try { playMergeAnimation({ id: w0.id, fromTier: w0.tier - 1, toTier: w0.tier, rects: measureWeaponRects([0]) }); SFX.merge(); } catch (e) {}\n'
        '        label = `独臂升阶：${WEAPONS[w0.id].name} 升至 ${weaponTierName(w0.tier)}！`;\n'
        '      } else if (_isOneArmSwap) { // [AUDITFIX] PHYS-03 Q2-A 独臂换武折抵旧武器价\n'
        '        const inst = sdInitInst(createWeaponInstance(offer.id, offer.tier), offer.price - rebate);\n'
        '        game.weapons[0] = inst;\n'
        '        game._justBoughtUid = inst.uid;\n'
        '        setTimeout(() => { if (game._justBoughtUid === inst.uid) game._justBoughtUid = null; }, 400);\n'
        '        label = `换装 ${WEAPONS[offer.id].name}（旧武折抵 +${_swapCredit}）`;\n'
        '        SFX.buy();\n'
        '      } else {\n'
        '        const inst = sdInitInst(createWeaponInstance(offer.id, offer.tier), offer.price - rebate);\n'
        '        game.weapons.push(inst);\n'
        '        const merged = maybeAutoMerge(offer.id, offer.tier);\n'
        '        if (!merged) {\n'
        '          game._justBoughtUid = inst.uid;\n'
        '          setTimeout(() => { if (game._justBoughtUid === inst.uid) game._justBoughtUid = null; }, 400);\n'
        '          undo = { type: \'buy\', kind: \'weapon\', offer, wasLocked, mat0, inst, stamp0 };\n'
        '          canUndo = true;\n'
        '          label = `已购 ${WEAPONS[offer.id].name}`;\n'
        '          SFX.buy();\n'
        '        } else {\n'
        '          label = `自动合成：${WEAPONS[offer.id].name} 升至 ${weaponTierName(merged.tier)}！`;\n'
        '        }\n'
        '      }\n'
        '      if (rebate) label += ` · 早鸟返还 +${rebate}`;',
        'buyoffer_onearm_upgrade_swap',
    )

    # 35. [PERF-12][FLOW-09][FLOW-01][FLOW-03][FLOW-04][FLOW-08][PHYS-16b][COOP-10] DashSkin / setOverlay / togglePause / triggerGameOver
    txt = replace_once(
        txt,
        '      const k = cd > 0 ? (cd >= 10 ? cd.toFixed(0) : cd.toFixed(1)) + \'|\' + Math.round(cd / maxCd * 90) : \'r|\' + label;',
        '      const k = cd > 0 ? (cd >= 10 ? cd.toFixed(0) : cd.toFixed(1)) + \'|\' + Math.round(cd / maxCd * 24) : \'r|\' + label; // [AUDITFIX] PERF-12 降至 24 档减少 SVG 重建',
        'dashskin_24_steps',
    )
    txt = replace_once(
        txt,
        '  function setOverlay(id) {\n'
        '    try { M7A.syncSpeedUI(); M7A.hideTip(); } catch (e) {} /* [PACE][SHOP_READ] */',
        '  function setOverlay(id) {\n'
        '    try { M7A.syncSpeedUI(); M7A.hideTip(); if (typeof M8 !== \'undefined\' && M8.syncAssistUI) M8.syncAssistUI(); } catch (e) {} /* [PACE][SHOP_READ][AUDITFIX] FLOW-09 */',
        'setoverlay_sync_assist',
    )
    txt = replace_once(
        txt,
        '    if (state === \'playing\') {\n'
        '      state = \'paused\';\n'
        '      PERF3.flushSaves(); // [PERF3]\n'
        '      joy.active = false;\n'
        '      joy.dx = 0; joy.dy = 0;\n'
        '      cb1RefreshPause();\n'
        '      setOverlay(\'pauseOverlay\');',
        '    if (state === \'playing\') {\n'
        '      state = \'paused\';\n'
        '      PERF3.flushSaves(); // [PERF3]\n'
        '      clearAllInput(); // [AUDITFIX] FLOW-05\n'
        '      if (typeof ShopNPC !== \'undefined\' && ShopNPC.active && ShopNPC.S && ShopNPC.S.uiOpen) { ShopNPC.S.uiOpen = false; ShopNPC.renderBar(); } // [AUDITFIX] FLOW-01\n'
        '      try { if (typeof ShopVoice !== \'undefined\') ShopVoice.stop(\'pause\'); } catch (e) {}\n'
        '      cb1RefreshPause();\n'
        '      setOverlay(\'pauseOverlay\');',
        'togglepause_clear_input_shop',
    )
    txt = replace_once(
        txt,
        '    state = victory ? \'victory\' : \'gameover\';\n'
        '    joy.active = false;',
        '    state = victory ? \'victory\' : \'gameover\';\n'
        '    clearAllInput(); // [AUDITFIX] FLOW-03/04/05/08/10 结算彻底清商人/复活/吸血音/无尽词条锁与输入\n'
        '    try { if (typeof ShopNPC !== \'undefined\') ShopNPC.end(true); } catch (e) {}\n'
        '    try { if (typeof REV !== \'undefined\' && REV) REV.reset(); } catch (e) {}\n'
        '    try { if (typeof vdResetAll === \'function\') vdResetAll(); } catch (e) {}\n'
        '    try { if (typeof S2 !== \'undefined\' && S2.resetMutModal) S2.resetMutModal(); } catch (e) {}',
        'gameover_cleanup_subsystems',
    )
    txt = replace_once(
        txt,
        '    document.getElementById(\'endlessBtn\').style.display = victory ? \'block\' : \'none\';',
        '    document.getElementById(\'endlessBtn\').style.display = (victory && !(game && game._m6Daily) && net.mode !== \'client\') ? \'block\' : \'none\'; // [AUDITFIX] PHYS-16b/COOP-10',
        'gameover_endless_btn_guard',
    )

    # 36. [PERF-14][COMBAT-03][REND-08][REND-09][COOP-07][REND-11][REND-12] 渲染与立绘修复
    txt = replace_once(
        txt,
        '        const _pItems = (pl[0] === net.mySlot && game.items && game.items.length > 0) ? game.items : (pl[13] || []);',
        '        const _pItems = (pl[0] === net.mySlot && game.items && game.items.length > 0) ? game.items : (pl[13] || (net.clientItemsCache && net.clientItemsCache[pl[0]]) || []); // [AUDITFIX] COOP-06 客机按槽缓存道具防闪烁',
        'render_client_items_cache',
    )
    txt = replace_once(
        txt,
        '  function render() {\n'
        '    enforceFxCaps();',
        '  const STATIC_MAP_DECALS = [ // [AUDITFIX] PERF-14 提升常量避免每帧分配\n'
        '    [\'prop_crater\', -340, -240, 82, 0.88], [\'prop_crater\', 390, 220, 90, 0.88],\n'
        '    [\'prop_scrap\',  260, -320, 68, 0.92],  [\'prop_scrap\', -410, 310, 64, 0.92],\n'
        '    [\'prop_skull\', -170,  260, 52, 0.94],  [\'prop_skull\',  460, -110, 48, 0.94],\n'
        '    [\'prop_mush\',  -480,  -40, 56, 0.96],  [\'prop_mush\',   130, -430, 54, 0.96],\n'
        '    [\'prop_mush\',   180,  420, 52, 0.96],  [\'ground_rock\', -440, -390, 52, 0.95],\n'
        '    [\'ground_rock\', 470,  360, 54, 0.95],  [\'ground_rock\', -120, -470, 44, 0.95]\n'
        '  ];\n'
        '  try { window.__handDrawnImgs = HAND_DRAWN_IMGS; } catch (e) {} // [AUDITFIX] REND-12\n'
        '  function render() {\n'
        '    enforceFxCaps();',
        'render_hoist_decals_and_imgs',
    )
    txt = replace_once(
        txt,
        '    // 1.3 手绘多生态异星地貌装饰（陨石坑、飞船残骸、异星骸骨、荧光蘑菇、苔藓岩石）\n'
        '    const mapDecals = [\n'
        '      [\'prop_crater\', -340, -240, 82, 0.88], [\'prop_crater\', 390, 220, 90, 0.88],\n'
        '      [\'prop_scrap\',  260, -320, 68, 0.92],  [\'prop_scrap\', -410, 310, 64, 0.92],\n'
        '      [\'prop_skull\', -170,  260, 52, 0.94],  [\'prop_skull\',  460, -110, 48, 0.94],\n'
        '      [\'prop_mush\',  -480,  -40, 56, 0.96],  [\'prop_mush\',   130, -430, 54, 0.96],\n'
        '      [\'prop_mush\',   180,  420, 52, 0.96],  [\'ground_rock\', -440, -390, 52, 0.95],\n'
        '      [\'ground_rock\', 470,  360, 54, 0.95],  [\'ground_rock\', -120, -470, 44, 0.95]\n'
        '    ];\n'
        '    if (!_glOn && !PERF1.decalsDone) { // [PERF1][PIXI1]\n'
        '    for (const [dKey, dx, dy, dsz, dAlpha] of mapDecals) {',
        '    // 1.3 手绘多生态异星地貌装饰\n'
        '    if (!_glOn && !PERF1.decalsDone) { // [PERF1][PIXI1][AUDITFIX]\n'
        '    for (const [dKey, dx, dy, dsz, dAlpha] of STATIC_MAP_DECALS) {',
        'render_use_static_decals',
    )
    # 客机渲染刷怪红叉 sn.spn (COMBAT-03) + 客机飘字置顶移到子弹/能量石后 (REND-09)
    txt = replace_once(
        txt,
        '    if (net.mode === \'client\' && net.remoteSnap) {\n'
        '      const sn = net.remoteSnap;',
        '    if (net.mode === \'client\' && net.remoteSnap) {\n'
        '      const sn = net.remoteSnap;\n'
        '      // [AUDITFIX] COMBAT-03 客机绘制房主同步来的刷怪红叉预警\n'
        '      for (const sp of (sn.spn || [])) {\n'
        '        if (!PERF1.vis(sp[0], sp[1], 50)) continue;\n'
        '        const mt = Math.max(0.1, (sp[3] || 8.5) / 10), rt = Math.max(0, (sp[2] || 0) / 10);\n'
        '        const pulse = clamp(1 - rt / mt, 0, 1), sc = 0.72 + Math.sin(pulse * Math.PI) * 0.46;\n'
        '        ctx.save(); ctx.translate(sp[0], sp[1]); ctx.scale(sc, sc); ctx.globalAlpha = 0.55 + pulse * 0.45;\n'
        '        if (!drawHandSprite(\'ui_spawn_x\', 38)) { ctx.strokeStyle = \'#f87171\'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-12,-12); ctx.lineTo(12,12); ctx.moveTo(12,-12); ctx.lineTo(-12,12); ctx.stroke(); }\n'
        '        ctx.restore();\n'
        '      }',
        'render_client_spawns',
    )
    txt = replace_once(
        txt,
        '      // 客户端同步渲染暴击与伤害飘字\n'
        '      ctx.textAlign = \'center\';\n'
        '      for (const ft of net.clientFloats) {\n'
        '        drawFloatTextItem(ft);\n'
        '      }\n'
        '      ctx.globalAlpha = 1;\n'
        '      BULLETART.prep(sn);',
        '      BULLETART.prep(sn); // [AUDITFIX] REND-09 客机飘字移至子弹与能量石之后置顶',
        'render_client_floats_remove_early',
    )
    txt = replace_once(
        txt,
        '        drawHandSprite(isSuper ? \'energy_stone_charged\' : \'energy_stone\', isSuper ? 44 : 36);\n'
        '        ctx.restore();\n'
        '      }\n'
        '    } else {',
        '        drawHandSprite(isSuper ? \'energy_stone_charged\' : \'energy_stone\', isSuper ? 44 : 36);\n'
        '        ctx.restore();\n'
        '      }\n'
        '      // [AUDITFIX] REND-09 客机伤害飘字置顶渲染\n'
        '      ctx.textAlign = \'center\';\n'
        '      for (const ft of net.clientFloats) drawFloatTextItem(ft);\n'
        '      ctx.globalAlpha = 1;\n'
        '    } else {',
        'render_client_floats_top',
    )
    # 爆炸留 2D 顶层不被 GL 下层 Boss 遮挡 (REND-09)
    txt = replace_once(
        txt,
        '    // 11.8 Krita 12帧手绘漫画爆炸逐帧序列动画（点火星芒 -> 尖刺闪光 -> 烈焰火球 -> 烟火冲击 -> 浓烟环 -> 余烟飘散）\n'
        '    for (const ex of (_glOn ? [] : (game.explosions || []))) { // [PIXI1]',
        '    // 11.8 Krita 12帧手绘漫画爆炸逐帧序列动画 [AUDITFIX] REND-09 始终绘于 2D 顶层防 Boss 盖住\n'
        '    for (const ex of ((_glOn && !(typeof AUDITFIX !== \'undefined\' && AUDITFIX.on)) ? [] : (game.explosions || []))) {',
        'render_explosions_2d_top',
    )
    # 客机 Boss 顶部血条 (COOP-07)
    txt = replace_once(
        txt,
        '    // Boss 顶部血条\n'
        '    if (activeBoss && state === \'playing\') {',
        '    // Boss 顶部血条 [AUDITFIX] COOP-07 客机经快照 bh 补齐 Boss 血条\n'
        '    if (!activeBoss && net.mode === \'client\' && net.remoteSnap && Array.isArray(net.remoteSnap.bh)) {\n'
        '      const bh = net.remoteSnap.bh;\n'
        '      activeBoss = { kind: bh[0], hp: bh[1], maxHp: bh[2], bossName: bh[3], s2Phase: bh[4] || 1 };\n'
        '    }\n'
        '    if (activeBoss && state === \'playing\') {',
        'render_client_boss_bar',
    )
    # [REND-08] BOSSANIM.SIZE.inferno = 74 + 2D handSizeMap 补齐 6 新怪
    txt = replace_once(
        txt,
        '    const SIZE = { boss_mid: 134, inferno: 54 };',
        '    const SIZE = { boss_mid: 134, inferno: 74 }; // [AUDITFIX] REND-08',
        'bossanim_inferno_size',
    )
    txt = replace_once(
        txt,
        '    const handSizeMap = { chaser: 50, charger: 62, spitter: 56, bomber: 54, splitter: 66, bruiser: 84, boss: 126, boss_mid: 134, boss_final: 152 };',
        '    const handSizeMap = { chaser: 50, charger: 62, spitter: 56, bomber: 54, splitter: 66, bruiser: 84, boss: 126, boss_mid: 134, boss_final: 152, swarmer: 44, sniper: 56, healer: 56, shielder: 62, ghost: 56, inferno: 74 }; // [AUDITFIX] REND-08',
        'drawenemy_handsizemap_full',
    )
    # [REND-11] rigDrawHero drawWeaponSprite 优先使用透传的 slotTier
    txt = replace_once(
        txt,
        '    st.drawWeaponSprite = function (c, wid, sz) {\n'
        '      let tier = 1;\n'
        '      if (st.weapons) {\n'
        '        const found = st.weapons.find(w => w && w.id === wid);\n'
        '        if (found) tier = found.tier || 1;\n'
        '      }',
        '    st.drawWeaponSprite = function (c, wid, sz, slotTier) { // [AUDITFIX] REND-11\n'
        '      let tier = slotTier || 1;\n'
        '      if (!slotTier && st.weapons) {\n'
        '        const found = st.weapons.find(w => w && w.id === wid);\n'
        '        if (found) tier = found.tier || 1;\n'
        '      }',
        'rigdrawhero_weapon_tier',
    )

    # 37. [quitBtn / crateTakeBtn / crateRecycleBtn / nextWaveBtn / endlessBtn / restartBtn / generateShareCard / backTitleBtn]
    txt = replace_once(
        txt,
        '  document.getElementById(\'quitBtn\').addEventListener(\'click\', () => {\n'
        '    PERF3.flushSaves(); // [PERF3]\n'
        '    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n'
        '    try { M6.onQuitToTitle(); } catch (e) {} // [M6]\n'
        '    state = \'title\';',
        '  document.getElementById(\'quitBtn\').addEventListener(\'click\', () => {\n'
        '    PERF3.flushSaves(); // [PERF3]\n'
        '    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n'
        '    clearAllInput(); // [AUDITFIX] FLOW-02/03/04/08/10\n'
        '    try { if (typeof ShopNPC !== \'undefined\') ShopNPC.end(true); } catch (e) {}\n'
        '    try { if (typeof tutTeardown === \'function\') tutTeardown(false); } catch (e) {}\n'
        '    try { if (typeof vdResetAll === \'function\') vdResetAll(); } catch (e) {}\n'
        '    try { if (typeof S2 !== \'undefined\' && S2.resetMutModal) S2.resetMutModal(); } catch (e) {}\n'
        '    try { M6.onQuitToTitle(); } catch (e) {} // [M6]\n'
        '    state = \'title\';',
        'quitbtn_cleanup',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'crateTakeBtn\').addEventListener(\'click\', () => {\n'
        '    if (!game.currentCrateItem) return;\n'
        '    const it = game.currentCrateItem.item;\n'
        '    game.items.push(it.id);\n'
        '    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]\n'
        '    const _m8Mb = M8.itemEffectMult(); Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * _m8Mb; }); try { M8.onItemAcquire(); } catch (e) {} /* [CHAR_RULE] */\n'
        '    SFX.merge();\n'
        '    showToast(`装备战利品：${it.name}`);\n'
        '    game.pendingCrates--;\n'
        '    if (game.pendingCrates > 0) openCrateModal();\n'
        '    else openShopModal();\n'
        '  });\n'
        '\n'
        '  document.getElementById(\'crateRecycleBtn\').addEventListener(\'click\', () => {\n'
        '    if (!game.currentCrateItem) return;\n'
        '    game.materials += game.currentCrateItem.recycleVal;\n'
        '    SFX.buy();\n'
        '    showToast(`宝箱折现 +${game.currentCrateItem.recycleVal}`);\n'
        '    game.pendingCrates--;\n'
        '    if (game.pendingCrates > 0) openCrateModal();\n'
        '    else openShopModal();\n'
        '  });',
        '  document.getElementById(\'crateTakeBtn\').addEventListener(\'click\', () => { // [AUDITFIX] ECON-05 防 180ms 连点/多箱误触/负计数\n'
        '    if (game._cratePickLock || !game.currentCrateItem || game.pendingCrates <= 0 || sdShopLocked()) return;\n'
        '    game._cratePickLock = true;\n'
        '    setTimeout(() => { if (game) game._cratePickLock = false; }, 180);\n'
        '    const cur = game.currentCrateItem;\n'
        '    game.currentCrateItem = null;\n'
        '    try { document.getElementById(\'crateTakeBtn\').blur(); } catch (e) {}\n'
        '    const it = cur.item;\n'
        '    game.items.push(it.id);\n'
        '    try { M6.onAcquireItem(it.id); } catch (e) {}\n'
        '    const _m8Mb = M8.itemEffectMult(); Object.entries(it.effects).forEach(([k, v]) => { game.stats[k] = (game.stats[k] || 0) + v * _m8Mb; }); try { M8.onItemAcquire(); } catch (e) {}\n'
        '    SFX.merge();\n'
        '    showToast(`装备战利品：${it.name}`);\n'
        '    game.pendingCrates = Math.max(0, game.pendingCrates - 1);\n'
        '    if (game.pendingCrates > 0) openCrateModal();\n'
        '    else openShopModal();\n'
        '  });\n'
        '\n'
        '  document.getElementById(\'crateRecycleBtn\').addEventListener(\'click\', () => { // [AUDITFIX] ECON-05\n'
        '    if (game._cratePickLock || !game.currentCrateItem || game.pendingCrates <= 0 || sdShopLocked()) return;\n'
        '    game._cratePickLock = true;\n'
        '    setTimeout(() => { if (game) game._cratePickLock = false; }, 180);\n'
        '    const rv = game.currentCrateItem.recycleVal;\n'
        '    game.currentCrateItem = null;\n'
        '    try { document.getElementById(\'crateRecycleBtn\').blur(); } catch (e) {}\n'
        '    game.materials += rv;\n'
        '    SFX.buy();\n'
        '    showToast(`宝箱折现 +${rv}`);\n'
        '    game.pendingCrates = Math.max(0, game.pendingCrates - 1);\n'
        '    if (game.pendingCrates > 0) openCrateModal();\n'
        '    else openShopModal();\n'
        '  });',
        'crate_reentry_lock',
    )
    # [COOP-05] Q3-A nextWaveBtn：客机自动结算待选/待撤回、带进化字段发 ready、再次点击发 unready 解锁
    txt = replace_once(
        txt,
        '    if (net.mode === \'client\') {\n'
        '      if (net.clientReady) return;\n'
        '      net.clientReady = true;\n'
        '      if (net.hostConn && net.hostConn.open) {\n'
        '        net.hostConn.send({\n'
        '          type: \'ready\',\n'
        '          weapons: game.weapons.map(w => [w.id, w.tier, w.q || 0]),\n'
        '          stats: getEffectiveStats(),\n'
        '          items: (game.items || []).slice(0, 64),\n'
        '          itemCounts: sdCountMap(game.items),\n'
        '          materials: game.materials\n'
        '        });\n'
        '      }\n'
        '      SFX.merge();\n'
        '      showToast(\'已同步装备并准备就绪，等待房主开启下一波\');\n'
        '      renderShop();\n'
        '      return;\n'
        '    }',
        '    if (net.mode === \'client\') {\n'
        '      if (net.clientReady) { // [AUDITFIX] COOP-05 Q3-A 再次点击取消准备并解锁购物\n'
        '        if (ShopNPC.active && ShopNPC.timeLeft <= 0.5) return;\n'
        '        net.clientReady = false;\n'
        '        if (net.hostConn && net.hostConn.open) { try { net.hostConn.send({ type: \'unready\' }); } catch (e) {} }\n'
        '        showToast(\'已取消准备，可继续调整装备\');\n'
        '        renderShop();\n'
        '        if (ShopNPC.active) ShopNPC.renderBar();\n'
        '        return;\n'
        '      }\n'
        '      sdCommitUndo();\n'
        '      try { if (typeof ShopNPC !== \'undefined\' && ShopNPC.resolvePending) ShopNPC.resolvePending(); } catch (e) {}\n'
        '      net.clientReady = true;\n'
        '      if (net.hostConn && net.hostConn.open) {\n'
        '        net.hostConn.send({\n'
        '          type: \'ready\',\n'
        '          weapons: game.weapons.map(w => w.evolved ? [w.id, w.tier, w.q || 0, w.evolved, w.evoName || \'\'] : [w.id, w.tier, w.q || 0]),\n'
        '          stats: getEffectiveStats(),\n'
        '          items: (game.items || []).slice(0, 64),\n'
        '          itemCounts: sdCountMap(game.items),\n'
        '          materials: game.materials\n'
        '        });\n'
        '      }\n'
        '      SFX.merge();\n'
        '      showToast(\'已同步装备并准备就绪（再次点击可取消准备）\');\n'
        '      renderShop();\n'
        '      if (ShopNPC.active) ShopNPC.renderBar();\n'
        '      return;\n'
        '    }',
        'nextwave_client_ready_unready',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'endlessBtn\').addEventListener(\'click\', () => {\n'
        '    SFX.init();\n'
        '    endlessMode = true;\n'
        '    openShopModal();\n'
        '  });\n'
        '\n'
        '  document.getElementById(\'restartBtn\').addEventListener(\'click\', () => {\n'
        '    SFX.init();\n'
        '    endlessMode = false;\n'
        '    game = createFreshGame(selectedCharId);\n'
        '    startWave(1);\n'
        '  });',
        '  document.getElementById(\'endlessBtn\').addEventListener(\'click\', () => { // [AUDITFIX] COOP-10/ECON-10 复位准备态并同步 W20 结余\n'
        '    if (net.mode === \'client\') return;\n'
        '    SFX.init();\n'
        '    endlessMode = true;\n'
        '    roomcapResetAfter();\n'
        '    net.hostReady = false; net.readyPeers = new Set(); net.clientReady = false; net.remoteReadyInfo = null;\n'
        '    if (net.mode === \'host\') {\n'
        '      Object.entries(net.conns).forEach(([pid, c]) => {\n'
        '        const al = (game.allies || []).find(a => a.peerId === pid);\n'
        '        const wonCrates = al ? (al.pendingCrates || 0) : 0; if (al) al.pendingCrates = 0;\n'
        '        try { c.conn.send({ type: \'endless_start\', wave: game.wave, materials: al ? al.materials : undefined, level: al ? al.level : undefined, xp: al ? al.xp : undefined, xpNeeded: al ? al.xpNeeded : undefined, pendingCrates: wonCrates }); } catch (e) {}\n'
        '      });\n'
        '    }\n'
        '    if (game.pendingLevelUps > 0) openLevelUpModal();\n'
        '    else if (game.pendingCrates > 0) openCrateModal();\n'
        '    else openShopModal();\n'
        '  });\n'
        '\n'
        '  document.getElementById(\'restartBtn\').addEventListener(\'click\', () => { // [AUDITFIX] FLOW-09/10 重开清每日、词条与联机状态\n'
        '    SFX.init();\n'
        '    try { if (typeof S2 !== \'undefined\' && S2.resetMutModal) S2.resetMutModal(); } catch (e) {}\n'
        '    try { M6.onQuitToTitle(); } catch (e) {}\n'
        '    resetNet();\n'
        '    endlessMode = false;\n'
        '    game = createFreshGame(selectedCharId);\n'
        '    startWave(1);\n'
        '  });',
        'endless_and_restart_fix',
    )
    txt = replace_once(
        txt,
        '    if (game.char.id === \'detective\' && HAND_DRAWN_IMGS.detective_board && HAND_DRAWN_IMGS.detective_board.complete) {',
        '    if (game.char.id === \'detective\' && HAND_DRAWN_IMGS.detective_board && HAND_DRAWN_IMGS.detective_board.complete && HAND_DRAWN_IMGS.detective_board.naturalWidth > 0) { // [AUDITFIX] REND-03',
        'sharecard_naturalwidth',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'backTitleBtn\').addEventListener(\'click\', () => {\n'
        '    if (isCoopMode()) roomcapLeaveRoom(); // [ROOMCAP] 联机结算页点这里 = 离开房间\n'
        '    state = \'title\';',
        '  document.getElementById(\'backTitleBtn\').addEventListener(\'click\', () => {\n'
        '    try { if (typeof ShopNPC !== \'undefined\') ShopNPC.end(true); } catch (e) {} // [AUDITFIX] FLOW-03\n'
        '    try { M6.onQuitToTitle(); } catch (e) {}\n'
        '    if (isCoopMode()) roomcapLeaveRoom();\n'
        '    state = \'title\';',
        'backtitle_cleanup',
    )

    # 38. [COOP-01..12][FLOW-04][FLOW-08][HPERF-01,02,05,10] 联机全链路核心加固
    txt = replace_once(
        txt,
        '  function roomcapBackToRoom() {',
        '  function resetClientSimState() { // [AUDITFIX] COOP-02 迁移/同房重开彻底复位客机模拟与序号\n'
        '    net.lastSnapSeq = 0; net.remoteSnap = null; net.interpPlayers = {}; net.interpEnemies = {};\n'
        '    net.clientItemsCache = {}; net.clientFloats = []; net.clientSlashes = []; net.cb1Hf = {};\n'
        '    try { VFX1.reset(); VFX2.reset(); HITFX.reset(); } catch (e) {}\n'
        '    try { if (typeof HITPERF !== \'undefined\') HITPERF.reset(); } catch (e) {}\n'
        '    try { if (typeof REV !== \'undefined\' && REV) REV.reset(); } catch (e) {}\n'
        '    try { if (typeof vdResetAll === \'function\') vdResetAll(); } catch (e) {}\n'
        '    try { if (typeof AUDITFIX !== \'undefined\') AUDITFIX.resetCoopHudCache(); } catch (e) {}\n'
        '  }\n'
        '  function allocFreeSlot() { // [AUDITFIX] COOP-01 从 [1,2,3] 分配最小空闲槽位\n'
        '    const used = new Set((net.roster || []).map(r => r.slot));\n'
        '    for (let s = 1; s <= 3; s++) if (!used.has(s)) return s;\n'
        '    return net.roster.length;\n'
        '  }\n'
        '  function handleHostWsLost() { // [AUDITFIX] COOP-03 房主/晋升房主 WS 断线统一真正转单机或洁净退场（含清 AI Bot 队友）\n'
        '    if (net.hbTimer) { clearInterval(net.hbTimer); net.hbTimer = null; }\n'
        '    net.ws = null; net.peerReady = false;\n'
        '    Object.keys(net.conns).forEach(pid => handleHostPeerLeave(pid));\n'
        '    if (game && Array.isArray(game.allies) && game.allies.length) {\n'
        '      for (const al of game.allies) {\n'
        '        for (const st of (game.energyStones || [])) if (st.carrier === al) { st.state = \'ground\'; st.carrier = null; }\n'
        '        if (Array.isArray(game.turrets)) game.turrets = game.turrets.filter(t => t.own !== al);\n'
        '      }\n'
        '      game.allies = [];\n'
        '      if (typeof REV !== \'undefined\' && REV && REV.checkAllDown) REV.checkAllDown();\n'
        '    }\n'
        '    const _inMatch = (state === \'playing\' || state === \'shop\' || state === \'levelup\' || state === \'crate\' || state === \'paused\');\n'
        '    document.getElementById(\'netStatusText\').textContent = \'与房间服务器的连接已断开，请重新开房\';\n'
        '    if (_inMatch) {\n'
        '      stopCoopCountdown(); roomcapResetAfter();\n'
        '      net.mode = \'solo\'; net.roomCode = \'\'; net.roster = []; net.hostReady = false; net.readyPeers = new Set(); net.remoteReadyInfo = null;\n'
        '      if (typeof REV !== \'undefined\' && REV) REV.reset();\n'
        '      showToast(\'中继连接断开，已自动转为单机继续当前对局\');\n'
        '      if (state === \'playing\') {\n'
        '        const _ch = document.getElementById(\'coopHud\'); if (_ch) _ch.style.display = \'none\';\n'
        '        const _hd = document.getElementById(\'hud\'); if (_hd) _hd.style.display = \'block\';\n'
        '        const _cb = document.getElementById(\'combatWeaponBar\'); if (_cb) _cb.style.display = \'flex\';\n'
        '        try { updateHUD(); renderCombatWeaponBar(); } catch (e) {}\n'
        '      }\n'
        '      if (state === \'shop\') { try { renderShop(); } catch (e) {} }\n'
        '      if (typeof ShopNPC !== \'undefined\' && ShopNPC.active) { try { ShopNPC.renderBar(); } catch (e) {} }\n'
        '    } else if (state === \'gameover\' || state === \'victory\') {\n'
        '      resetNet();\n'
        '      try { roomcapMarkGameEnd(); } catch (e) {}\n'
        '      showToast(\'与房间服务器的连接已断开，可直接点击「再来一局」\');\n'
        '    } else {\n'
        '      resetNet();\n'
        '      const ev = document.getElementById(\'lobbyEntryView\'); if (ev) ev.style.display = \'block\';\n'
        '      const rv = document.getElementById(\'lobbyRoomView\'); if (rv) rv.style.display = \'none\';\n'
        '      showToast(\'与房间服务器的连接已断开，请重新开房\');\n'
        '    }\n'
        '  }\n'
        '  function roomcapBackToRoom() {',
        'coop_helper_reset_and_slot',
    )
    txt = replace_once(
        txt,
        '    endlessMode = false;\n'
        '    stopCoopCountdown();\n'
        '    net.hostReady = false;',
        '    endlessMode = false;\n'
        '    stopCoopCountdown();\n'
        '    resetClientSimState(); // [AUDITFIX] COOP-02/FLOW-04\n'
        '    net.hostReady = false;',
        'roomcap_back_reset_sim',
    )
    txt = replace_once(
        txt,
        '  function startWsHeartbeat() {\n'
        '    roomcapWatchWs(net.ws); // [ROOMCAP]\n'
        '    if (net.hbTimer) clearInterval(net.hbTimer);\n'
        '    net.hbTimer = setInterval(() => {\n'
        '      if (net.ws && net.ws.readyState === 1) {\n'
        '        try { net.ws.send(JSON.stringify({ type: \'_ping\', t: performance.now() })); } catch (e) {}\n'
        '      }\n'
        '    }, 20000);\n'
        '  }',
        '  function startWsHeartbeat() { // [AUDITFIX] COOP-03 45s 无 _pong 主动断开\n'
        '    roomcapWatchWs(net.ws);\n'
        '    net.lastPongAt = performance.now();\n'
        '    if (net.hbTimer) clearInterval(net.hbTimer);\n'
        '    net.hbTimer = setInterval(() => {\n'
        '      if (net.ws && net.ws.readyState === 1) {\n'
        '        if (performance.now() - (net.lastPongAt || 0) > 45000) {\n'
        '          try { net.ws.close(4008, \'hb_timeout\'); } catch (e) {}\n'
        '          return;\n'
        '        }\n'
        '        try { net.ws.send(JSON.stringify({ type: \'_ping\', t: performance.now() })); } catch (e) {}\n'
        '      }\n'
        '    }, 20000);\n'
        '  }',
        'ws_heartbeat_timeout',
    )
    # handleHostPeerData: unready + 武器进化第 4/5 元 + 空武器数组 + 迟到 sync_loadout 不刷满半血复活
    txt = replace_once(
        txt,
        '    } else if (data.type === \'ready\') {\n'
        '      net.readyPeers.add(peerId);\n'
        '      const al = (game.allies || []).find(a => a.peerId === peerId);\n'
        '      if (al) {\n'
        '        if (Array.isArray(data.weapons) && data.weapons.length > 0) {\n'
        '          al.weapons = data.weapons.slice(0, 6).map(([wid, tier, q]) => { const w = createWeaponInstance(wid, tier || 1); w.q = Math.min(SD.melt.maxQ, Math.max(0, q | 0)); return w; });\n'
        '        }\n'
        '        if (data.stats) {\n'
        '          al.stats = { ...al.stats, ...data.stats };\n'
        '          if (data.stats.maxHp) { al.maxHp = data.stats.maxHp; al.hp = al.maxHp; }\n'
        '        }\n'
        '        if (Array.isArray(data.items) || data.itemCounts) al.items = sdItemsFromMsg(data);\n'
        '        if (typeof data.materials === \'number\') al.materials = data.materials;\n'
        '      }\n'
        '      showToast(`${al ? al.name : \'好友\'} 已选完技能并准备就绪！`);\n'
        '      checkCoopAllReady();\n'
        '      try { const so = document.getElementById(\'shopOverlay\'); if (so && so.classList.contains(\'active\') && net.mode === \'host\') renderShop(); } catch (e) {} // [FIX2]\n'
        '    } else if (data.type === \'sync_loadout\') {\n'
        '      const al = (game.allies || []).find(a => a.peerId === peerId);\n'
        '      if (al) {\n'
        '        if (Array.isArray(data.weapons) && data.weapons.length > 0) {\n'
        '          al.weapons = data.weapons.slice(0, 6).map(([wid, tier, q]) => { const w = createWeaponInstance(wid, tier || 1); w.q = Math.min(SD.melt.maxQ, Math.max(0, q | 0)); return w; });\n'
        '        }\n'
        '        if (data.stats) {\n'
        '          al.stats = { ...al.stats, ...data.stats };\n'
        '          if (data.stats.maxHp) { al.maxHp = data.stats.maxHp; al.hp = al.maxHp; }\n'
        '        }\n'
        '        if (Array.isArray(data.items) || data.itemCounts) al.items = sdItemsFromMsg(data);\n'
        '        if (typeof data.materials === \'number\') al.materials = data.materials;\n'
        '      }\n'
        '    }',
        '    } else if (data.type === \'unready\') { // [AUDITFIX] COOP-05 Q3-A 客机取消准备\n'
        '      if (net.readyPeers) net.readyPeers.delete(peerId);\n'
        '      broadcastReadyStatus();\n'
        '      try { const so = document.getElementById(\'shopOverlay\'); if (so && so.classList.contains(\'active\')) renderShop(); if (ShopNPC.active) ShopNPC.renderBar(); } catch (e) {}\n'
        '    } else if (data.type === \'ready\' || data.type === \'sync_loadout\') {\n'
        '      const _isReadyMsg = data.type === \'ready\';\n'
        '      if (_isReadyMsg) net.readyPeers.add(peerId);\n'
        '      const al = (game.allies || []).find(a => a.peerId === peerId);\n'
        '      if (al) {\n'
        '        const _noW = M8.maxWeaponSlots(al.charId) <= 0;\n'
        '        if (Array.isArray(data.weapons) && (data.weapons.length > 0 || _noW)) { // [AUDITFIX] PHYS-13/COOP-05 同步空武器与 T4 进化\n'
        '          al.weapons = data.weapons.slice(0, 6).map(([wid, tier, q, evo, evoName]) => {\n'
        '            const w = createWeaponInstance(wid, tier || 1);\n'
        '            w.q = Math.min(SD.melt.maxQ, Math.max(0, q | 0));\n'
        '            if (evo) { w.evolved = evo; if (evoName) w.evoName = evoName; }\n'
        '            return w;\n'
        '          });\n'
        '        }\n'
        '        if (data.stats) {\n'
        '          al.stats = { ...al.stats, ...data.stats };\n'
        '          if (data.stats.maxHp) {\n'
        '            const oldMax = al.maxHp || data.stats.maxHp;\n'
        '            al.maxHp = Math.max(1, Math.round(data.stats.maxHp));\n'
        '            if (_isReadyMsg || ShopNPC.active || state !== \'playing\') al.hp = al.maxHp;\n'
        '            else al.hp = Math.min(al.maxHp, al.hp + Math.max(0, al.maxHp - oldMax)); // [AUDITFIX] COOP-08 迟到包不覆写半血复活\n'
        '          }\n'
        '        }\n'
        '        if (Array.isArray(data.items) || data.itemCounts) { al.items = sdItemsFromMsg(data); al.items._ver = (al.items._ver || 0) + 1; }\n'
        '        if (typeof data.materials === \'number\') al.materials = data.materials;\n'
        '      }\n'
        '      if (_isReadyMsg) {\n'
        '        showToast(`${al ? al.name : \'好友\'} 已选完技能并准备就绪！`);\n'
        '        checkCoopAllReady();\n'
        '        try { const so = document.getElementById(\'shopOverlay\'); if (so && so.classList.contains(\'active\') && net.mode === \'host\') renderShop(); if (ShopNPC.active) ShopNPC.renderBar(); } catch (e) {}\n'
        '      }\n'
        '    }',
        'host_peer_ready_unready_evo',
    )
    # handleHostPeerJoin 空闲槽位复用 + 按 slot 排序 + syncCoopAlliesFromRoster 按 m.slot 与偏移 offsets[sId]
    txt = replace_once(
        txt,
        '    const slotIdx = net.roster.length;\n'
        '    const conn = makeRelayConn(peerId);\n'
        '    net.conns[peerId] = { conn, fastConn: null, slotIdx };\n'
        '    net.roster.push({ slot: slotIdx, name: `P${slotIdx + 1} 好友`, charId: CHARACTERS[slotIdx % CHARACTERS.length].id, isBot: false, peerId });',
        '    const slotIdx = allocFreeSlot(); // [AUDITFIX] COOP-01 复用空闲槽位并按真实 slot 排序\n'
        '    const conn = makeRelayConn(peerId);\n'
        '    net.conns[peerId] = { conn, fastConn: null, slotIdx };\n'
        '    net.roster.push({ slot: slotIdx, name: `P${slotIdx + 1} 好友`, charId: CHARACTERS[slotIdx % CHARACTERS.length].id, isBot: false, peerId });\n'
        '    net.roster.sort((a, b) => (a.slot ?? 9) - (b.slot ?? 9));',
        'peer_join_free_slot',
    )
    txt = replace_once(
        txt,
        '    net.roster.forEach((m, idx) => {\n'
        '      if (idx === 0) return;\n'
        '      if (game.allies.some(a => a.slot === idx || (m.peerId && a.peerId === m.peerId))) return;\n'
        '      const ch = CHARACTERS.find(c => c.id === m.charId) || CHARACTERS[idx % CHARACTERS.length];\n'
        '      const maxHp = (ch.bonuses && ch.bonuses.maxHp) || 20;\n'
        '      game.allies.push({\n'
        '        slot: idx,\n'
        '        name: m.name,\n'
        '        charId: ch.id,\n'
        '        isBot: m.isBot,\n'
        '        peerId: m.peerId || null,\n'
        '        x: (offsets[idx] && offsets[idx][0]) || 80,\n'
        '        y: (offsets[idx] && offsets[idx][1]) || 0,',
        '    net.roster.forEach((m, idx) => {\n'
        '      const sId = m.slot != null ? m.slot : idx;\n'
        '      if (sId === 0) return;\n'
        '      if (game.allies.some(a => a.slot === sId || (m.peerId && a.peerId === m.peerId))) return;\n'
        '      const ch = CHARACTERS.find(c => c.id === m.charId) || CHARACTERS[sId % CHARACTERS.length];\n'
        '      const maxHp = (ch.bonuses && ch.bonuses.maxHp) || 20;\n'
        '      const _off = offsets[sId] || offsets[idx] || [80, 0];\n'
        '      game.allies.push({\n'
        '        slot: sId, // [AUDITFIX] COOP-01 按真实 slot 建档与定位\n'
        '        name: m.name,\n'
        '        charId: ch.id,\n'
        '        isBot: m.isBot,\n'
        '        peerId: m.peerId || null,\n'
        '        x: _off[0],\n'
        '        y: _off[1],',
        'sync_allies_by_slot',
    )
    txt = replace_once(
        txt,
        '        invuln: 0.6,\n'
        '        hitFlash: 0,\n'
        '        dashTime: 0,\n'
        '        dashVx: 0,\n'
        '        dashVy: 0,\n'
        '        dead: false,\n'
        '        input: { dx: 0, dy: 0 },\n'
        '        stats: { dmgPct: 0, meleeDmg: 0, rangedDmg: 0, attackSpeed: 0, crit: 3, range: 0, speedPct: 0, maxHp },\n'
        '        weapons: [createWeaponInstance(ch.weapon, 1)],\n'
        '        items: []\n'
        '      });\n'
        '      cb1AllyInit(game.allies[game.allies.length - 1], ch, m.ld); // [CHARS_B1] B2：与客机本机第 1 波 getEffectiveStats 同式\n'
        '    });\n'
        '  }',
        '        invuln: 0.6,\n'
        '        hitFlash: 0,\n'
        '        dashTime: 0,\n'
        '        dashVx: 0,\n'
        '        dashVy: 0,\n'
        '        dead: false,\n'
        '        input: { dx: 0, dy: 0 },\n'
        '        stats: { dmgPct: 0, meleeDmg: 0, rangedDmg: 0, attackSpeed: 0, crit: 3, range: 0, speedPct: 0, maxHp },\n'
        '        weapons: ch.noWeapons ? [] : [createWeaponInstance(ch.weapon, 1)], // [AUDITFIX] PHYS-13\n'
        '        items: []\n'
        '      });\n'
        '      cb1AllyInit(game.allies[game.allies.length - 1], ch, m.ld);\n'
        '    });\n'
        '  }',
        'sync_allies_noweapons',
    )
    txt = replace_once(
        txt,
        '    net.roster.forEach((m, idx) => {\n'
        '      if (idx === 0) return; // slot 0 is host (game.player)\n'
        '      const ch = CHARACTERS.find(c => c.id === m.charId) || CHARACTERS[idx % CHARACTERS.length];\n'
        '      const maxHp = (ch.bonuses && ch.bonuses.maxHp) || 20;\n'
        '      game.allies.push({\n'
        '        slot: idx,\n'
        '        name: m.name,\n'
        '        charId: ch.id,\n'
        '        isBot: m.isBot,\n'
        '        peerId: m.peerId || null,\n'
        '        x: offsets[idx][0],\n'
        '        y: offsets[idx][1],',
        '    net.roster.forEach((m, idx) => {\n'
        '      const sId = m.slot != null ? m.slot : idx;\n'
        '      if (sId === 0) return; // slot 0 is host (game.player)\n'
        '      const ch = CHARACTERS.find(c => c.id === m.charId) || CHARACTERS[sId % CHARACTERS.length];\n'
        '      const maxHp = (ch.bonuses && ch.bonuses.maxHp) || 20;\n'
        '      const off = offsets[sId] || offsets[idx] || [80, 0];\n'
        '      game.allies.push({\n'
        '        slot: sId, // [AUDITFIX] COOP-01 按真实 slot 建档\n'
        '        name: m.name,\n'
        '        charId: ch.id,\n'
        '        isBot: m.isBot,\n'
        '        peerId: m.peerId || null,\n'
        '        x: off[0],\n'
        '        y: off[1],',
        'create_teammates_by_slot',
    )
    txt = replace_once(
        txt,
        '        invuln: 0,\n'
        '        hitFlash: 0,\n'
        '        dashTime: 0,\n'
        '        dashVx: 0,\n'
        '        dashVy: 0,\n'
        '        dead: false,\n'
        '        input: { dx: 0, dy: 0 },\n'
        '        stats: { dmgPct: 0, meleeDmg: 0, rangedDmg: 0, attackSpeed: 0, crit: 3, range: 0, speedPct: 0, maxHp },\n'
        '        weapons: [createWeaponInstance(ch.weapon, 1)],\n'
        '        items: []\n'
        '      });\n'
        '      cb1AllyInit(game.allies[game.allies.length - 1], ch, m.ld); // [CHARS_B1] B2：与客机本机第 1 波 getEffectiveStats 同式\n'
        '    });\n'
        '  }',
        '        invuln: 0.6, // [AUDITFIX] 开波保护帧对齐\n'
        '        hitFlash: 0,\n'
        '        dashTime: 0,\n'
        '        dashVx: 0,\n'
        '        dashVy: 0,\n'
        '        dead: false,\n'
        '        input: { dx: 0, dy: 0 },\n'
        '        stats: { dmgPct: 0, meleeDmg: 0, rangedDmg: 0, attackSpeed: 0, crit: 3, range: 0, speedPct: 0, maxHp },\n'
        '        weapons: ch.noWeapons ? [] : [createWeaponInstance(ch.weapon, 1)], // [AUDITFIX] PHYS-13\n'
        '        items: []\n'
        '      });\n'
        '      cb1AllyInit(game.allies[game.allies.length - 1], ch, m.ld);\n'
        '    });\n'
        '  }',
        'create_teammates_noweapons',
    )
    # returnToCoopLobby / becomeHostFromGuest / onHostMigrated / handleHostPeerLeave
    txt = replace_once(
        txt,
        '  function returnToCoopLobby(statusText, toastText) {\n'
        '    state = \'title\';',
        '  function returnToCoopLobby(statusText, toastText) {\n'
        '    try { if (typeof ShopNPC !== \'undefined\') ShopNPC.end(true); } catch (e) {} // [AUDITFIX] COOP-02/FLOW-03/10\n'
        '    stopCoopCountdown(); clearAllInput();\n'
        '    try { if (typeof REV !== \'undefined\' && REV) REV.reset(); } catch (e) {}\n'
        '    try { if (typeof S2 !== \'undefined\' && S2.resetMutModal) S2.resetMutModal(); } catch (e) {}\n'
        '    state = \'title\';',
        'return_lobby_cleanup',
    )
    txt = replace_once(
        txt,
        '  function becomeHostFromGuest() {\n'
        '    const oldRoster = (net.roster || []).slice();\n'
        '    const me = oldRoster.find(r => r.peerId === net.myPeerId || r.slot === net.mySlot) || { charId: selectedCharId, name: \'P1 房主\' };\n'
        '    const others = oldRoster.filter(r => r !== me && !r.isBot && r.peerId && r.peerId !== net.myPeerId);\n'
        '    net.mode = \'host\';\n'
        '    net.mySlot = 0;\n'
        '    net.conns = {};\n'
        '    net.hostConn = null;\n'
        '    net.hostFastConn = null;\n'
        '    net.waitNextWave = false;\n'
        '    net.hostReady = false;\n'
        '    net.clientReady = false;\n'
        '    net.readyPeers = new Set();\n'
        '    net.remoteReadyInfo = null;\n'
        '    net.peerReady = true;\n'
        '    roomcapResetAfter(); // [ROOMCAP]\n'
        '    net.roster = [{ slot: 0, name: \'P1 房主\', charId: selectedCharId || me.charId, isBot: false, peerId: net.myPeerId || null }];\n'
        '    others.forEach((m, i) => {\n'
        '      const slot = i + 1;\n'
        '      const conn = makeRelayConn(m.peerId);\n'
        '      net.conns[m.peerId] = { conn, fastConn: null, slotIdx: slot };\n'
        '      net.roster.push({ slot, name: `P${slot + 1} 好友`, charId: m.charId, isBot: false, peerId: m.peerId });\n'
        '    });',
        '  function becomeHostFromGuest(livePeers) { // [AUDITFIX] COOP-02 清洗旧房主、透传 ld/ttl、按存活 peers 建档并清 snapSeq\n'
        '    resetClientSimState();\n'
        '    const oldRoster = (net.roster || []).slice();\n'
        '    const me = oldRoster.find(r => (net.myPeerId && r.peerId === net.myPeerId) || r.slot === net.mySlot) || { charId: selectedCharId, name: \'P1 房主\' };\n'
        '    const liveSet = Array.isArray(livePeers) ? new Set(livePeers) : null;\n'
        '    const others = oldRoster.filter(r => r !== me && r.slot !== 0 && !r.isBot && r.peerId && r.peerId !== net.myPeerId && (!liveSet || liveSet.has(r.peerId)));\n'
        '    if (liveSet) {\n'
        '      liveSet.forEach(pid => { if (pid && pid !== net.myPeerId && !others.some(o => o.peerId === pid)) others.push({ charId: CHARACTERS[0].id, peerId: pid }); });\n'
        '    }\n'
        '    net.mode = \'host\';\n'
        '    net.mySlot = 0;\n'
        '    net.snapSeq = 0;\n'
        '    net.conns = {};\n'
        '    net.hostConn = null;\n'
        '    net.hostFastConn = null;\n'
        '    net.waitNextWave = false;\n'
        '    net.hostReady = false;\n'
        '    net.clientReady = false;\n'
        '    net.readyPeers = new Set();\n'
        '    net.remoteReadyInfo = null;\n'
        '    net.peerReady = true;\n'
        '    roomcapResetAfter();\n'
        '    net.roster = [{ slot: 0, name: \'P1 房主\', charId: selectedCharId || me.charId, isBot: false, peerId: null }];\n'
        '    others.forEach((m, i) => {\n'
        '      const slot = i + 1;\n'
        '      const conn = makeRelayConn(m.peerId);\n'
        '      net.conns[m.peerId] = { conn, fastConn: null, slotIdx: slot };\n'
        '      net.roster.push({ slot, name: `P${slot + 1} 好友`, charId: m.charId || CHARACTERS[slot % CHARACTERS.length].id, isBot: false, peerId: m.peerId, ...(m.ld ? { ld: m.ld } : {}), ...(m.ttl ? { ttl: m.ttl } : {}) });\n'
        '    });',
        'become_host_live_peers',
    )
    txt = replace_once(
        txt,
        '  function onHostMigrated() {\n'
        '    roomcapResetAfter(); // [ROOMCAP]',
        '  function onHostMigrated() {\n'
        '    resetClientSimState(); // [AUDITFIX] COOP-02 清零 lastSnapSeq 防冻结 3 分钟\n'
        '    roomcapResetAfter(); // [ROOMCAP]',
        'onhostmigrated_reset_sim',
    )
    txt = replace_once(
        txt,
        '  function handleHostPeerLeave(peerId) {\n'
        '    if (net.conns[peerId] && net.conns[peerId].conn) net.conns[peerId].conn.open = false;\n'
        '    delete net.conns[peerId];\n'
        '    if (net.readyPeers) net.readyPeers.delete(peerId);\n'
        '    net.roster = net.roster.filter(r => r.peerId !== peerId);\n'
        '    broadcastLobby();\n'
        '    renderLobbySlots();\n'
        '    if (state === \'shop\' || state === \'levelup\') checkCoopAllReady();\n'
        '    if (net.rcAfter) { roomcapBroadcastState(); if (state === \'title\' && net.rcHostBack) { const t = roomcapLobbyText(); if (t) document.getElementById(\'netStatusText\').textContent = t; } } // [ROOMCAP]\n'
        '  }',
        '  function handleHostPeerLeave(peerId) { // [AUDITFIX] COOP-01/08 掉线清幽灵队友/归还能量石/清炮台与复活槽动画/复检全灭与准备\n'
        '    if (net.conns[peerId] && net.conns[peerId].conn) net.conns[peerId].conn.open = false;\n'
        '    delete net.conns[peerId];\n'
        '    if (net.readyPeers) net.readyPeers.delete(peerId);\n'
        '    net.roster = net.roster.filter(r => r.peerId !== peerId);\n'
        '    if (game && Array.isArray(game.allies)) {\n'
        '      const gone = game.allies.filter(a => a.peerId === peerId);\n'
        '      if (gone.length) {\n'
        '        for (const al of gone) {\n'
        '          for (const st of (game.energyStones || [])) if (st.carrier === al) { st.state = \'ground\'; st.carrier = null; }\n'
        '          if (Array.isArray(game.turrets)) game.turrets = game.turrets.filter(t => t.own !== al);\n'
        '          if (typeof REV !== \'undefined\' && REV && REV.S && REV.S.chips) {\n'
        '            for (const c of REV.S.chips) if (c.carrier === al.slot) { c.carrier = -1; c.x = clamp(al.x, -HALF_ARENA + 30, HALF_ARENA - 30); c.y = clamp(al.y, -HALF_ARENA + 30, HALF_ARENA - 30); }\n'
        '            REV.S.chips = REV.S.chips.filter(c => c.owner !== al.slot);\n'
        '            if (REV.S.slots) delete REV.S.slots[al.slot];\n'
        '            if (REV.S.anims) delete REV.S.anims[al.slot];\n'
        '          }\n'
        '        }\n'
        '        game.allies = game.allies.filter(a => a.peerId !== peerId);\n'
        '        if (typeof REV !== \'undefined\' && REV && REV.checkAllDown) REV.checkAllDown();\n'
        '      }\n'
        '    }\n'
        '    if (state === \'title\') {\n'
        '      net.roster.forEach((m, i) => { m.slot = i; if (m.peerId && net.conns[m.peerId]) net.conns[m.peerId].slotIdx = i; });\n'
        '    }\n'
        '    broadcastLobby();\n'
        '    renderLobbySlots();\n'
        '    if (state === \'shop\' || state === \'levelup\' || state === \'crate\' || (typeof ShopNPC !== \'undefined\' && ShopNPC.active)) checkCoopAllReady();\n'
        '    if (net.rcAfter) { roomcapBroadcastState(); if (state === \'title\' && net.rcHostBack) { const t = roomcapLobbyText(); if (t) document.getElementById(\'netStatusText\').textContent = t; } }\n'
        '  }',
        'host_peer_leave_ghost_clean',
    )
    # handleClientSnapshot: BF1.onSnap 移到过期帧后 + 混玩 sp>=0 保护 + 清理离房 interpPlayers + 按槽缓存 pl[13]
    txt = replace_once(
        txt,
        '  function handleClientSnapshot(data) {\n'
        '    if (!data) return;\n'
        '    BF1.onSnap(); // [BUGFIX1] F2 记录最近一次快照时间（等待横幅用）\n'
        '    if (data.q && data.q < net.lastSnapSeq) return;\n'
        '    if (data.q) net.lastSnapSeq = data.q;\n'
        '    net.remoteSnap = data;\n'
        '    vdOnSnap(data); // [VAMP_DRAIN]\n'
        '    cb1ClientSnap(data); // [CHARS_B1]\n'
        '    if (data.st === 1 && state !== \'playing\') {\n'
        '      if (net.waitNextWave) return;\n'
        '      setOverlay(null);\n'
        '      state = \'playing\';\n'
        '      document.getElementById(\'hud\').style.display = \'none\';\n'
        '      document.getElementById(\'coopHud\').style.display = \'block\';\n'
        '    }\n'
        '    for (const p of (data.p || [])) {\n'
        '      const slot = p[0];\n'
        '      if (!net.interpPlayers[slot]) net.interpPlayers[slot] = { rx: p[2], ry: p[3], tx: p[2], ty: p[3] };\n'
        '      else { net.interpPlayers[slot].tx = p[2]; net.interpPlayers[slot].ty = p[3]; }\n'
        '    }',
        '  function handleClientSnapshot(data) {\n'
        '    if (!data) return;\n'
        '    if (data.q && data.q < net.lastSnapSeq) return;\n'
        '    BF1.onSnap(); // [BUGFIX1][AUDITFIX] COOP-02 仅有效快照刷新心跳时间\n'
        '    if (data.q) net.lastSnapSeq = data.q;\n'
        '    net.remoteSnap = data;\n'
        '    vdOnSnap(data);\n'
        '    cb1ClientSnap(data);\n'
        '    const _inOldShop = !ShopNPC.enabled && (state === \'shop\' || state === \'levelup\' || state === \'crate\') && (typeof data.sp === \'number\' && data.sp >= 0); // [AUDITFIX] COOP-08 混玩不秒关旧商店\n'
        '    if (data.st === 1 && state !== \'playing\' && !_inOldShop) {\n'
        '      if (net.waitNextWave) return;\n'
        '      setOverlay(null);\n'
        '      state = \'playing\';\n'
        '      document.getElementById(\'hud\').style.display = \'none\';\n'
        '      document.getElementById(\'coopHud\').style.display = \'block\';\n'
        '    }\n'
        '    if (!net.clientItemsCache) net.clientItemsCache = {};\n'
        '    const _seenSlots = new Set();\n'
        '    for (const p of (data.p || [])) {\n'
        '      const slot = p[0]; _seenSlots.add(slot);\n'
        '      if (Array.isArray(p[13])) net.clientItemsCache[slot] = p[13];\n'
        '      else if (net.clientItemsCache[slot]) p[13] = net.clientItemsCache[slot];\n'
        '      if (!net.interpPlayers[slot]) net.interpPlayers[slot] = { rx: p[2], ry: p[3], tx: p[2], ty: p[3] };\n'
        '      else { net.interpPlayers[slot].tx = p[2]; net.interpPlayers[slot].ty = p[3]; }\n'
        '    }\n'
        '    for (const k of Object.keys(net.interpPlayers)) if (!_seenSlots.has(Number(k))) { delete net.interpPlayers[k]; delete net.clientItemsCache[k]; } // [AUDITFIX] COOP-12/06',
        'client_snap_seq_and_slots',
    )
    # handleGuestHostData: lobby 更新 mySlot + start_wave 结算宝箱与补发终态 sync_loadout + start 调 resetClientSimState + endless_start + wave_end 遵循 skipLevelPicks
    txt = replace_once(
        txt,
        '    } else if (data.type === \'lobby\') {\n'
        '      BF1.checkBv(data.bv, \'host\'); // [BUGFIX1] F5\n'
        '      net.roster = data.roster || [];\n'
        '      renderLobbySlots();',
        '    } else if (data.type === \'lobby\') {\n'
        '      BF1.checkBv(data.bv, \'host\'); // [BUGFIX1] F5\n'
        '      net.roster = data.roster || [];\n'
        '      if (net.myPeerId) { const _me = net.roster.find(r => r.peerId === net.myPeerId); if (_me && _me.slot != null) net.mySlot = _me.slot; } // [AUDITFIX] COOP-02 迁移后同步 mySlot\n'
        '      renderLobbySlots();',
        'guest_lobby_sync_myslot',
    )
    txt = replace_once(
        txt,
        '      if (data.type === \'start_wave\') {\n'
        '        let autoPicked = 0;\n'
        '        while (game.pendingLevelUps > 0) {\n'
        '          const picks = rollUpgrades();\n'
        '          const u = picks[0];\n'
        '          if (u) {\n'
        '            game.stats[u.stat] = (game.stats[u.stat] || 0) + u.val;\n'
        '            if (u.stat === \'maxHp\') game.player.hp += u.val;\n'
        '            autoPicked++;\n'
        '          }\n'
        '          game.pendingLevelUps--;\n'
        '        }\n'
        '        if (autoPicked > 0) showToast(`倒计时结束，已自动随机为你领取 ${autoPicked} 项升级技能！`);\n'
        '        if (!net.clientReady && net.hostConn && net.hostConn.open) {\n'
        '          try {\n'
        '            net.hostConn.send({\n'
        '              type: \'sync_loadout\',\n'
        '              weapons: game.weapons.map(w => [w.id, w.tier, w.q || 0]),\n'
        '              stats: getEffectiveStats(),\n'
        '              items: (game.items || []).slice(0, 64),\n'
        '          itemCounts: sdCountMap(game.items),\n'
        '              materials: game.materials\n'
        '            });\n'
        '          } catch (e) {}\n'
        '        }\n'
        '      }\n'
        '      net.clientReady = false;\n'
        '      if (data.type === \'start\') {\n'
        '        PERF1.onRunStart(); // [PERF1] B4\n'
        '        roomcapResetAfter(); // [ROOMCAP]\n'
        '        game = createFreshGame(selectedCharId);\n'
        '      }',
        '      if (data.type === \'start_wave\') {\n'
        '        sdCommitUndo(); // [AUDITFIX] COOP-05/08 结算待选升级/宝箱与待撤回并兜底同步终态\n'
        '        try { if (typeof ShopNPC !== \'undefined\' && ShopNPC.resolvePending) ShopNPC.resolvePending(); } catch (e) {}\n'
        '        if (net.hostConn && net.hostConn.open) {\n'
        '          try {\n'
        '            net.hostConn.send({\n'
        '              type: \'sync_loadout\',\n'
        '              weapons: game.weapons.map(w => w.evolved ? [w.id, w.tier, w.q || 0, w.evolved, w.evoName || \'\'] : [w.id, w.tier, w.q || 0]),\n'
        '              stats: getEffectiveStats(),\n'
        '              items: (game.items || []).slice(0, 64),\n'
        '              itemCounts: sdCountMap(game.items),\n'
        '              materials: game.materials\n'
        '            });\n'
        '          } catch (e) {}\n'
        '        }\n'
        '      }\n'
        '      net.clientReady = false;\n'
        '      if (data.type === \'start\') {\n'
        '        PERF1.onRunStart(); // [PERF1] B4\n'
        '        roomcapResetAfter(); // [ROOMCAP]\n'
        '        resetClientSimState(); // [AUDITFIX] COOP-02/FLOW-04/08\n'
        '        game = createFreshGame(selectedCharId);\n'
        '      }',
        'guest_startwave_and_start_reset',
    )
    txt = replace_once(
        txt,
        '    } else if (data.type === \'game_end\') {',
        '    } else if (data.type === \'endless_start\') { // [AUDITFIX] COOP-10 房主开无尽同步 W20 结余并复位准备态\n'
        '      endlessMode = true;\n'
        '      roomcapResetAfter(); net.clientReady = false; net.remoteReadyInfo = null;\n'
        '      if (typeof data.materials === \'number\') game.materials = data.materials;\n'
        '      if (typeof data.level === \'number\') {\n'
        '        const prevLv = game.level || 1; game.level = data.level;\n'
        '        const gl = Math.max(0, game.level - prevLv); if (gl > 0) { game.stats.maxHp += gl; game.player.hp += gl; } if (!M8.skipLevelPicks()) game.pendingLevelUps += gl;\n'
        '      }\n'
        '      if (typeof data.xp === \'number\') game.xp = data.xp;\n'
        '      if (typeof data.xpNeeded === \'number\') game.xpNeeded = data.xpNeeded;\n'
        '      if (data.pendingCrates > 0) game.pendingCrates += data.pendingCrates;\n'
        '      if (game.pendingLevelUps > 0) openLevelUpModal();\n'
        '      else if (game.pendingCrates > 0) openCrateModal();\n'
        '      else openShopModal();\n'
        '    } else if (data.type === \'game_end\') {',
        'guest_endless_start',
    )
    txt = replace_once(
        txt,
        '      const gainedLv = Math.max(0, game.level - prevLv);\n'
        '      game.pendingLevelUps += gainedLv;',
        '      const gainedLv = Math.max(0, game.level - prevLv);\n'
        '      if (!M8.skipLevelPicks()) game.pendingLevelUps += gainedLv; // [AUDITFIX] PHYS-13 豆苗客机不弹升级',
        'guest_waveend_skip_level_picks',
    )
    # resetNet 调 ShopNPC.end(true) & vdResetAll() & 清 clientItemsCache
    txt = replace_once(
        txt,
        '    if (REV) REV.reset();\n'
        '  }',
        '    if (REV) REV.reset();\n'
        '    net.clientItemsCache = {};\n'
        '    try { if (typeof ShopNPC !== \'undefined\') ShopNPC.end(true); } catch (e) {} // [AUDITFIX] FLOW-03/08\n'
        '    try { if (typeof vdResetAll === \'function\') vdResetAll(); } catch (e) {}\n'
        '  }',
        'resetnet_cleanup_shop_vd',
    )

    # [VAMP_DRAIN] FLOW-08 可取消 120ms 定时 + vdResetAll() + HPERF-05 无吸血鬼早退
    txt = replace_once(
        txt,
        '  const vdState = { gameRef: null, bySlot: {}, localHold: false, btnHold: false, sentHold: false, sendTimer: 0, dropTimer: 0, uiTimer: 0, lastSnapVd: null, myPrevTgt: -1, lastTick: 0 };',
        '  const vdState = { gameRef: null, bySlot: {}, sfxTimers: {}, localHold: false, btnHold: false, sentHold: false, sendTimer: 0, dropTimer: 0, uiTimer: 0, lastSnapVd: null, myPrevTgt: -1, prevMineRow: null, prevOnMe: null, lastTick: 0 }; // [AUDITFIX] FLOW-08',
        'vd_state_sfxtimers',
    )
    txt = replace_once(
        txt,
        '  function vdSfxStart(vSlot, gain) {\n'
        '    const X = vdX(); if (!X) { try { SFX.pickup(0.7); } catch (e) {} return; }\n'
        '    X.play(\'vamp_drain_start\', { gain });\n'
        '    setTimeout(() => X.loop(\'vd_\' + vSlot, \'vamp_slurp_loop\', { gain, maxSec: VAMP_DRAIN.MAX_TIME + 0.25 }), 120);\n'
        '  }\n'
        '  // kind: \'end\'（吸满/自然结束）或 \'cut\'（被打断）；burp=吸到满血时打嗝（end_2），否则「啊~」（end_1）\n'
        '  function vdSfxEnd(vSlot, kind, burp, gain) {\n'
        '    const X = vdX(); if (!X) { if (kind === \'end\') { try { SFX.heal(); } catch (e) {} } return; }\n'
        '    X.stop(\'vd_\' + vSlot, 60);\n'
        '    if (kind === \'end\') X.play(\'vamp_drain_end\', { variant: burp ? 2 : 1, gain }); else if (kind === \'cut\') X.play(\'vamp_drain_cut\', { gain });\n'
        '  }',
        '  function vdSfxStart(vSlot, gain) { // [AUDITFIX] FLOW-08 120ms 句柄可取消\n'
        '    const X = vdX(); if (!X) { try { SFX.pickup(0.7); } catch (e) {} return; }\n'
        '    if (vdState.sfxTimers[vSlot]) { clearTimeout(vdState.sfxTimers[vSlot]); delete vdState.sfxTimers[vSlot]; }\n'
        '    X.play(\'vamp_drain_start\', { gain });\n'
        '    vdState.sfxTimers[vSlot] = setTimeout(() => { delete vdState.sfxTimers[vSlot]; if (state === \'playing\' && isCoopMode()) X.loop(\'vd_\' + vSlot, \'vamp_slurp_loop\', { gain, maxSec: VAMP_DRAIN.MAX_TIME + 0.25 }); }, 120);\n'
        '  }\n'
        '  function vdSfxEnd(vSlot, kind, burp, gain) {\n'
        '    if (vdState.sfxTimers[vSlot]) { clearTimeout(vdState.sfxTimers[vSlot]); delete vdState.sfxTimers[vSlot]; }\n'
        '    const X = vdX(); if (!X) { if (kind === \'end\') { try { SFX.heal(); } catch (e) {} } return; }\n'
        '    X.stop(\'vd_\' + vSlot, 60);\n'
        '    if (kind === \'end\') X.play(\'vamp_drain_end\', { variant: burp ? 2 : 1, gain }); else if (kind === \'cut\') X.play(\'vamp_drain_cut\', { gain });\n'
        '  }\n'
        '  function vdResetAll() { // [AUDITFIX] FLOW-08 退房/结算/重开清全部吸血状态与音效\n'
        '    for (const k of Object.keys(vdState.sfxTimers || {})) { clearTimeout(vdState.sfxTimers[k]); delete vdState.sfxTimers[k]; }\n'
        '    const X = vdX(); if (X) { for (let s = 0; s < 4; s++) X.stop(\'vd_\' + s, 40); }\n'
        '    vdState.bySlot = {}; vdState.btnHold = false; vdState.localHold = false; vdState.sentHold = false;\n'
        '    vdState.lastSnapVd = null; vdState.myPrevTgt = -1; vdState.prevMineRow = null; vdState.prevOnMe = null; vdState.lastTick = 0;\n'
        '  }',
        'vd_sfx_cancellable_and_reset',
    )
    txt = replace_once(
        txt,
        '  function vdFrame(dt) {\n'
        '    const btn = document.getElementById(\'vampDrainBtn\');\n'
        '    if (!btn) return;\n'
        '    const playing = state === \'playing\' && net.mode !== \'solo\';',
        '  function vdFrame(dt) {\n'
        '    const btn = document.getElementById(\'vampDrainBtn\');\n'
        '    if (!btn) return;\n'
        '    const playing = state === \'playing\' && net.mode !== \'solo\';\n'
        '    if (playing && net.mode === \'host\' && game && game.char && game.char.id !== \'vampire\' && !(game.allies || []).some(a => a.charId === \'vampire\')) {\n'
        '      if (btn.style.display !== \'none\') btn.style.display = \'none\';\n'
        '      return; // [AUDITFIX] HPERF-05 无吸血鬼 O(4) 早退\n'
        '    }',
        'vd_frame_early_return',
    )

    # [updateCoopAllies] Bot 威胁查网格 + 移速下限 + 队友武器走网格/S2/M8/复活禁开火/近战砍树 + 宝箱归 al.pendingCrates + 接触伤害跳过 en.dead
    txt = replace_once(
        txt,
        '        // Smart AI Teammate: kite enemies, pick up nearby materials, stay near squad!\n'
        '        let threatX = 0, threatY = 0;\n'
        '        for (const en of game.enemies) {\n'
        '          const dx = al.x - en.x, dy = al.y - en.y;\n'
        '          const d = Math.hypot(dx, dy);\n'
        '          if (d > 1 && d < 150) {\n'
        '            const w = (150 - d) / 150;\n'
        '            threatX += (dx / d) * w * 2.2;\n'
        '            threatY += (dy / d) * w * 2.2;\n'
        '          }\n'
        '        }',
        '        // Smart AI Teammate [AUDITFIX] HPERF-02 网格查询周边威胁（替代全量扫描）\n'
        '        let threatX = 0, threatY = 0;\n'
        '        const _afB = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '        if (_afB) {\n'
        '          const _bn = _afB.queryEnemies(game.enemies, al.x, al.y, 175, _afB.S2_BUF);\n'
        '          for (let _bi = 0; _bi < _bn; _bi++) {\n'
        '            const en = game.enemies[_afB.S2_BUF[_bi]]; if (!en || en.dead) continue;\n'
        '            const dx = al.x - en.x, dy = al.y - en.y;\n'
        '            const d = Math.hypot(dx, dy);\n'
        '            if (d > 1 && d < 150) { const w = (150 - d) / 150; threatX += (dx / d) * w * 2.2; threatY += (dy / d) * w * 2.2; }\n'
        '          }\n'
        '        } else {\n'
        '          for (const en of game.enemies) {\n'
        '            const dx = al.x - en.x, dy = al.y - en.y;\n'
        '            const d = Math.hypot(dx, dy);\n'
        '            if (d > 1 && d < 150) { const w = (150 - d) / 150; threatX += (dx / d) * w * 2.2; threatY += (dy / d) * w * 2.2; }\n'
        '          }\n'
        '        }',
        'ally_bot_threat_grid',
    )
    txt = replace_once(
        txt,
        '      if (REV && REV.frozen(al.slot)) { mx = 0; my = 0; }\n'
        '      const spd = 230 * (1 + (((al.stats && al.stats.speedPct) || 0) + (al._mega ? SD.mega.spd : 0) + cb1DynSpd(al)) / 100);',
        '      const _alFrozen = !!(REV && REV.frozen(al.slot));\n'
        '      if (_alFrozen) { mx = 0; my = 0; }\n'
        '      const _alSpdPct = ((al.stats && al.stats.speedPct) || 0) + (al._mega ? SD.mega.spd : 0) + cb1DynSpd(al);\n'
        '      const spd = 230 * ((typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX.speedMult(_alSpdPct) : Math.max(0.3, 1 + _alSpdPct / 100)); // [AUDITFIX] ECON-02',
        'ally_speed_clamp_and_frozen',
    )
    txt = replace_once(
        txt,
        '      // Ally auto-aim weapons\n'
        '      const wc = al.weapons.length;\n'
        '      for (let i = 0; i < wc; i++) {\n'
        '        const wInst = al.weapons[i];\n'
        '        const oAng = (Math.PI * 2 * i) / Math.max(1, wc) - Math.PI / 2;\n'
        '        const wx = al.x + Math.cos(oAng) * 34;\n'
        '        const wy = al.y + Math.sin(oAng) * 34;\n'
        '        if (wInst.cd > 0) wInst.cd -= dt;\n'
        '        if (wInst.recoil > 0) wInst.recoil = Math.max(0, wInst.recoil - dt * 5);\n'
        '        if (wInst.swingAnim > 0) wInst.swingAnim = Math.max(0, wInst.swingAnim - dt * 5);\n'
        '        const def = WEAPONS[wInst.id];\n'
        '        const ws0 = cb1WeaponStats(wInst, al.stats || {}, al); // [CHARS_B1] B2/B6：与房主同式（含近战射程 ×0.35、阶级暴击、翻滚攻速）\n'
        '        let nearest = null, bestD = ws0.range;\n'
        '        for (const en of game.enemies) {\n'
        '          if (en.dead) continue;\n'
        '          const d = Math.hypot(en.x - wx, en.y - wy);\n'
        '          if (d < bestD) { bestD = d; nearest = en; }\n'
        '        }',
        '      // Ally auto-aim weapons [AUDITFIX] HPERF-02/COMBAT-06/07/09/11 网格索敌 + S2/M8 修正 + 队友禁枪/复活停火 + 近战砍树兜底\n'
        '      const _afA = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '      const wc = (_alFrozen || !M8.canFireWeapons(al)) ? 0 : al.weapons.length;\n'
        '      for (let i = 0; i < wc; i++) {\n'
        '        const wInst = al.weapons[i];\n'
        '        const oAng = (Math.PI * 2 * i) / Math.max(1, wc) - Math.PI / 2;\n'
        '        const wx = al.x + Math.cos(oAng) * 34;\n'
        '        const wy = al.y + Math.sin(oAng) * 34;\n'
        '        if (wInst.cd > 0) wInst.cd -= dt;\n'
        '        if (wInst.recoil > 0) wInst.recoil = Math.max(0, wInst.recoil - dt * 5);\n'
        '        if (wInst.swingAnim > 0) wInst.swingAnim = Math.max(0, wInst.swingAnim - dt * 5);\n'
        '        const def = WEAPONS[wInst.id];\n'
        '        const ws0 = M8.adjustWeaponStats(S2.adjustWeaponStats(wInst, cb1WeaponStats(wInst, al.stats || {}, al), al), wInst, al.charId);\n'
        '        const _alSheath = (al._sheathT > 0 && def && def.type === \'melee\' && sdItemCount(al.items || [], \'sheath\') > 0 && !(al._sheathUsed && al._sheathUsed.has(wInst.uid))) ? SD.sheath.range : 1;\n'
        '        const _alAimR = ws0.range * _alSheath;\n'
        '        let nearest = _afA ? _afA.findNearestEnemy(game.enemies, wx, wy, _alAimR, true) : null;\n'
        '        if (!_afA) {\n'
        '          let bestD = _alAimR;\n'
        '          for (const en of game.enemies) { if (en.dead) continue; const d = Math.hypot(en.x - wx, en.y - wy) - (en.radius || 0); if (d < bestD) { bestD = d; nearest = en; } }\n'
        '        }\n'
        '        if (!nearest && def && def.type === \'melee\' && game.trees && game.trees.length) {\n'
        '          let bt = _alAimR;\n'
        '          for (let tj = 0; tj < game.trees.length; tj++) {\n'
        '            const tr = game.trees[tj]; if (!tr || tr.cb1Grow > 0) continue;\n'
        '            const td = Math.hypot(tr.x - wx, tr.y - wy) - (tr.radius || 22);\n'
        '            if (td < bt) { bt = td; nearest = tr; }\n'
        '          }\n'
        '        }',
        'ally_weapons_grid_s2_m8',
    )
    txt = replace_once(
        txt,
        '          } else if (d.kind === \'crate\') {\n'
        '            game.pendingCrates++;\n'
        '          }\n'
        '          game.drops.splice(i, 1);\n'
        '        }\n'
        '      }\n'
        '\n'
        '      // Enemy contact damage on ally\n'
        '      if (al.invuln <= 0) {\n'
        '        for (const en of game.enemies) {\n'
        '          if (Math.hypot(al.x - en.x, al.y - en.y) < 18 + en.radius) {',
        '          } else if (d.kind === \'crate\') {\n'
        '            if (al.isBot) game.pendingCrates++; else al.pendingCrates = (al.pendingCrates || 0) + 1; // [AUDITFIX] PHYS-13 队友宝箱归队友\n'
        '          }\n'
        '          PERF3.swapPop(game.drops, i);\n'
        '        }\n'
        '      }\n'
        '\n'
        '      // Enemy contact damage on ally [AUDITFIX] PHYS-13/COMBAT-04 跳过已死和破土期怪\n'
        '      if (al.invuln <= 0) {\n'
        '        for (const en of game.enemies) {\n'
        '          if (en.dead || (en.spawnAnim || 0) > 0) continue;\n'
        '          if (Math.hypot(al.x - en.x, al.y - en.y) < 18 + en.radius) {',
        'ally_crate_and_dead_contact',
    )

    # [renderCoopHud / renderLobbySlots / launchCoopNextWave] 固定 DOM 脏检查 + 真实 slot 映射 + 联机无尽变异
    txt = replace_once(
        txt,
        '    const hudRoot = document.getElementById(\'coopHud\');\n'
        '    if (hudRoot) {\n'
        '      hudRoot.classList.remove(\'coop-n1\', \'coop-n2\', \'coop-n3\', \'coop-n4\');\n'
        '      const n = Math.max(1, Math.min(4, list.length));\n'
        '      hudRoot.classList.add(\'coop-n\' + n);\n'
        '    }\n'
        '    for (let i = 0; i < 4; i++) {\n'
        '      const box = document.getElementById(\'coopP\' + (i + 1));\n'
        '      const pl = list[i];\n'
        '      if (!pl) { box.classList.remove(\'active\', \'is-dead\'); continue; }\n'
        '      box.classList.add(\'active\');\n'
        '      box.classList.toggle(\'is-dead\', !!pl.dead);\n'
        '      const hpPct = clamp((pl.hp / Math.max(1, pl.maxHp)) * 100, 0, 100);\n'
        '      const xpPct = clamp(((pl.xp || 0) / Math.max(1, pl.xpNeeded || 16)) * 100, 0, 100);\n'
        '      const shortName = \'P\' + (i + 1);\n'
        '      const hpText = `${Math.ceil(pl.hp)}/${pl.maxHp}${cb1ShieldTag(pl.slot)}`;\n'
        '      box.innerHTML = `\n'
        '        <div class="coop-head">\n'
        '          <span class="coop-name" style="color:${COOP_COLORS[i]};">\n'
        '            <span class="coop-pname">${shortName}</span>\n'
        '            <span class="coop-fullname">${pl.name}</span>\n'
        '            <span class="coop-dead-tag">${pl.dead ? \'阵亡\' : \'\'}</span>\n'
        '          </span>\n'
        '          <span class="coop-hp-num">${hpText}</span>\n'
        '          <span class="coop-mat" style="color:${COOP_COLORS[i]};">${UI_ICONS.crystal(12)} ${pl.materials || 0}</span>\n'
        '        </div>\n'
        '        <div class="coop-bars">\n'
        '          <div class="bar-wrap coop-hp" style="height:15px;margin-bottom:4px;">\n'
        '            <div class="bar-fill hp-fill" style="width:${hpPct}%;"></div>\n'
        '            <div class="bar-label" style="font-size:10px;">${Math.ceil(pl.hp)} / ${pl.maxHp}</div>\n'
        '          </div>\n'
        '          <div class="bar-wrap coop-xp" style="height:12px;">\n'
        '            <div class="bar-fill xp-fill" style="width:${xpPct}%;"></div>\n'
        '            <div class="bar-label" style="font-size:9px;">LV.${pl.level || 1}</div>\n'
        '          </div>\n'
        '        </div>\n'
        '      `;\n'
        '    }',
        '    if (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) { // [AUDITFIX] HPERF-10 固定 DOM 脏检查\n'
        '      AUDITFIX.renderCoopHudFast(list, COOP_COLORS, `第 ${waveNum} 波${pingTag}`, waveSec, cb1ShieldTag, UI_ICONS.crystal(12));\n'
        '      return;\n'
        '    }\n'
        '    const hudRoot = document.getElementById(\'coopHud\');\n'
        '    if (hudRoot) {\n'
        '      hudRoot.classList.remove(\'coop-n1\', \'coop-n2\', \'coop-n3\', \'coop-n4\');\n'
        '      const n = Math.max(1, Math.min(4, list.length));\n'
        '      hudRoot.classList.add(\'coop-n\' + n);\n'
        '    }\n'
        '    for (let i = 0; i < 4; i++) {\n'
        '      const box = document.getElementById(\'coopP\' + (i + 1));\n'
        '      const pl = list[i];\n'
        '      if (!pl) { box.classList.remove(\'active\', \'is-dead\'); continue; }\n'
        '      box.classList.add(\'active\');\n'
        '      box.classList.toggle(\'is-dead\', !!pl.dead);\n'
        '      const sIdx = (pl.slot != null && pl.slot >= 0 && pl.slot < COOP_COLORS.length) ? pl.slot : i;\n'
        '      const hpPct = clamp((pl.hp / Math.max(1, pl.maxHp)) * 100, 0, 100);\n'
        '      const xpPct = clamp(((pl.xp || 0) / Math.max(1, pl.xpNeeded || 16)) * 100, 0, 100);\n'
        '      const shortName = \'P\' + (sIdx + 1);\n'
        '      const hpText = `${Math.ceil(pl.hp)}/${pl.maxHp}${cb1ShieldTag(pl.slot)}`;\n'
        '      box.innerHTML = `<div class="coop-head"><span class="coop-name" style="color:${COOP_COLORS[sIdx]};"><span class="coop-pname">${shortName}</span><span class="coop-fullname">${pl.name}</span><span class="coop-dead-tag">${pl.dead ? \'阵亡\' : \'\'}</span></span><span class="coop-hp-num">${hpText}</span><span class="coop-mat" style="color:${COOP_COLORS[sIdx]};">${UI_ICONS.crystal(12)} ${pl.materials || 0}</span></div><div class="coop-bars"><div class="bar-wrap coop-hp" style="height:15px;margin-bottom:4px;"><div class="bar-fill hp-fill" style="width:${hpPct}%;"></div><div class="bar-label" style="font-size:10px;">${Math.ceil(pl.hp)} / ${pl.maxHp}</div></div><div class="bar-wrap coop-xp" style="height:12px;"><div class="bar-fill xp-fill" style="width:${xpPct}%;"></div><div class="bar-label" style="font-size:9px;">LV.${pl.level || 1}</div></div></div>`;\n'
        '    }',
        'coop_hud_fixed_dom',
    )
    txt = replace_once(
        txt,
        '    for (let i = 0; i < 4; i++) {\n'
        '      const m = net.roster[i];\n'
        '      const div = document.createElement(\'div\');',
        '    for (let i = 0; i < 4; i++) {\n'
        '      const m = (net.roster || []).find(r => r && r.slot === i); // [AUDITFIX] COOP-01 按真实 slot 渲染大厅槽位\n'
        '      const div = document.createElement(\'div\');',
        'render_lobby_slots_by_slot',
    )
    txt = replace_once(
        txt,
        '  function launchCoopNextWave() {\n'
        '    stopCoopCountdown();\n'
        '    net.hostReady = false;\n'
        '    net.readyPeers = new Set();\n'
        '    net.remoteReadyInfo = null;\n'
        '    updateCoopCountdownBanners();\n'
        '    Object.values(net.conns).forEach(c => { try { c.conn.send({ type: \'start_wave\', wave: game.wave + 1 }); } catch (e) {} });\n'
        '    startWave(game.wave + 1);\n'
        '  }',
        '  function launchCoopNextWave() {\n'
        '    stopCoopCountdown();\n'
        '    net.hostReady = false;\n'
        '    net.readyPeers = new Set();\n'
        '    net.remoteReadyInfo = null;\n'
        '    updateCoopCountdownBanners();\n'
        '    const _nextW = game.wave + 1;\n'
        '    S2.maybePromptMutation(_nextW, () => { // [AUDITFIX] COOP-09 联机无尽模式 W21+/每5波词条三选一\n'
        '      Object.values(net.conns).forEach(c => { try { c.conn.send({ type: \'start_wave\', wave: _nextW }); } catch (e) {} });\n'
        '      startWave(_nextW);\n'
        '    });\n'
        '  }',
        'launch_coop_next_wave_mut',
    )

    # [broadcastGameSnapshot] 单包广播 + 背压降频 + 精选 Boss/精英/宝箱/近敌 + 补 spn/bh + 道具缓存含 _ver 键
    txt = replace_once(
        txt,
        '  function broadcastGameSnapshot() {\n'
        '    if (net.mode !== \'host\' || Object.keys(net.conns).length === 0) return;\n'
        '    const effMax = getEffectiveStats().maxHp;\n'
        '    // 极致压缩联机快照：短字段 + 整数坐标，单包体积 <1KB，适配跨国/4G低带宽\n'
        '    const snap = {\n'
        '      type: \'s\',\n'
        '      q: ++net.snapSeq,\n'
        '      w: game.wave,\n'
        '      t: Math.round(game.waveTime * 10) / 10,\n'
        '      st: state === \'playing\' ? 1 : 0,\n'
        '      p: [\n'
        '        [0, game.char.id, Math.round(game.player.x), Math.round(game.player.y), game.player.facing, Math.ceil(game.player.hp), effMax, game.level, game.xp, game.xpNeeded, game.materials, game.player.hp <= 0 ? 1 : 0, game.weapons.map(w => [w.id, w.tier, Math.round(w.angle * 100) / 100]), [...new Set(game.items || [])]],\n'
        '        ...(game.allies || []).map(a => [a.slot, a.charId, Math.round(a.x), Math.round(a.y), a.facing, Math.ceil(a.hp), a.maxHp, a.level, a.xp, a.xpNeeded, a.materials, a.dead ? 1 : 0, a.weapons.map(w => [w.id, w.tier, Math.round(w.angle * 100) / 100]), [...new Set(a.items || [])]])\n'
        '      ],\n'
        '      sl: net.pendingSlashes,\n'
        '      sh: net.pendingShots,  // sfx2：可选字段，旧客机忽略\n'
        '      ft: net.pendingFloats,\n'
        '      e: game.enemies.slice(0, 55).map(e => S2.netEnemyEntry(e, [e.eid || 0, e.kind, Math.round(e.x), Math.round(e.y), e.radius, e.boss ? 2 : (e.elite ? 1 : 0)])), // [S2]\n'
        '      b: game.bullets.slice(0, 48).map(BULLETART.netB), // [BULLETART] [x,y,color,r,tier, wid, ang]：前 5 项不变，旧客机忽略后两项\n'
        '      eb: game.enemyBullets.slice(0, 36).map(BULLETART.netEb), // [BULLETART] [x,y,r, ek(, ang)]：前 3 项不变\n'
        '      d: VFX2.netDrops(game.drops, game.drops.slice(0, 65).map(d => [d.kind === \'crate\' ? 2 : (d.kind === \'fruit\' ? 1 : 0), Math.round(d.x), Math.round(d.y), d.cid || 0])), // [VFX2FIX] 可选 d[4..5]\n'
        '      vx: VFX2.netVer(), // [VFX2FIX] 可选：房主发了 ft[5..6] / d[4..5]，旧客机忽略\n'
        '      hf: HITFX.netHf(net.pendingFloats), // [HITFX] 可选：每条 ft 的武器码（\'0\'..\'8\'/\'-\'），没有就不发；旧客机忽略\n'
        '      tr: game.trees.map(t => t.cb1Grow > 0 ? [Math.round(t.x), Math.round(t.y), 1, raSapStage(t)] : [Math.round(t.x), Math.round(t.y)]),\n'
        '      es: (game.energyStones || []).map(st => [Math.round(st.x), Math.round(st.y), st.state === \'altar\' ? 1 : 0]),\n'
        '      ac: game.altarCount || 0,\n'
        '      ag: Math.round((game.altarCharge || 0) * 10) / 10,\n'
        '      ...ShopNPC.netField(),\n'
        '      wt: Math.round((game.wrathVfxTimer || 0) * 100) / 100,\n'
        '      vd: vdSnapField(), // [VAMP_DRAIN]\n'
        '      rv: REV ? REV.snap() : undefined,\n'
        '      mg: (game._megaHolders && game._megaHolders.length) ? game._megaHolders : undefined, // [SHOP_DEPTH] 应援喇叭\n'
        '      mb: (game._megaBuffed && game._megaBuffed.length) ? game._megaBuffed : undefined,\n'
        '      tu: game.turrets.some(t => t.sdTemp) ? game.turrets.filter(t => t.sdTemp).map(t => [Math.round(t.x), Math.round(t.y), Math.round(t.angle * 100) / 100, Math.round(t.life * 10) / 10]) : undefined,\n'
        '      ...cb1SnapFields() // [CHARS_B1] 可选：tp 炮台 / dc 客机冲刺冷却 / su 嫌犯 / cr 护盾+瞄准 / cx 连锁爆炸特效\n'
        '    };\n'
        '    try { if (typeof T !== \'undefined\' && T) snap.tt = [T.on ? 1 : 0, T.phase || \'\', (typeof tutHostAnyoneNeeds===\'function\' && tutHostAnyoneNeeds()) ? 1 : 0]; } catch (e) {} // [LBSRV] 可选，老客机忽略\n'
        '    Object.values(net.conns).forEach(c => { try { const ch = (c.fastConn && c.fastConn.open) ? c.fastConn : c.conn; ch.send(snap); } catch (e) {} });',
        '  function broadcastGameSnapshot() { // [AUDITFIX] COOP-06/07/COMBAT-03 单包广播 + 背压降频 + 精选 Boss/精英/宝箱 + 红叉/Boss血条\n'
        '    if (net.mode !== \'host\' || Object.keys(net.conns).length === 0) return;\n'
        '    const _afS = (typeof AUDITFIX !== \'undefined\' && AUDITFIX.on) ? AUDITFIX : null;\n'
        '    if (_afS && net.ws && net.ws.readyState === 1) {\n'
        '      const ba = net.ws.bufferedAmount || 0;\n'
        '      if (ba > 65536) { _afS.st.snapDropped++; return; }\n'
        '      if (ba > 16384 && ((net.snapSeq || 0) & 1) === 1) { _afS.st.snapThrottled++; return; }\n'
        '    }\n'
        '    const effMax = getEffectiveStats().maxHp;\n'
        '    const _q = ++net.snapSeq;\n'
        '    const _uniqItems = (arr) => { if (!arr || !arr.length) return []; const _uk = arr.length + \'|\' + arr[arr.length - 1] + \'|\' + (arr._ver || 0); if (arr._uCache && arr._uKey === _uk) return arr._uCache; const u = [...new Set(arr)]; try { arr._uCache = u; arr._uKey = _uk; } catch (e) {} return u; };\n'
        '    const _liveP = [game.player, ...(game.allies || []).filter(a => a && !a.dead)];\n'
        '    const _selE = _afS ? _afS.selectSnapEnemies(game.enemies, _liveP, 55) : game.enemies.slice(0, 55);\n'
        '    const _selEb = _afS ? _afS.selectSnapEnemyBullets(game.enemyBullets, _liveP, 36) : game.enemyBullets.slice(0, 36);\n'
        '    const _selD = _afS ? _afS.selectSnapDrops(game.drops, 65) : game.drops.slice(0, 65);\n'
        '    const snap = {\n'
        '      type: \'s\',\n'
        '      q: _q,\n'
        '      w: game.wave,\n'
        '      t: Math.round(game.waveTime * 10) / 10,\n'
        '      st: state === \'playing\' ? 1 : 0,\n'
        '      p: [\n'
        '        [0, game.char.id, Math.round(game.player.x), Math.round(game.player.y), game.player.facing, Math.ceil(game.player.hp), effMax, game.level, game.xp, game.xpNeeded, game.materials, game.player.hp <= 0 ? 1 : 0, game.weapons.map(w => [w.id, w.tier, Math.round(w.angle * 100) / 100]), _uniqItems(game.items)],\n'
        '        ...(game.allies || []).map(a => [a.slot, a.charId, Math.round(a.x), Math.round(a.y), a.facing, Math.ceil(a.hp), a.maxHp, a.level, a.xp, a.xpNeeded, a.materials, a.dead ? 1 : 0, a.weapons.map(w => [w.id, w.tier, Math.round(w.angle * 100) / 100]), _uniqItems(a.items)])\n'
        '      ],\n'
        '      sl: net.pendingSlashes,\n'
        '      sh: net.pendingShots,\n'
        '      ft: net.pendingFloats,\n'
        '      e: _selE.map(e => S2.netEnemyEntry(e, [e.eid || 0, e.kind, Math.round(e.x), Math.round(e.y), e.radius, e.boss ? 2 : (e.elite ? 1 : 0)])),\n'
        '      b: game.bullets.slice(0, 48).map(BULLETART.netB),\n'
        '      eb: _selEb.map(BULLETART.netEb),\n'
        '      d: VFX2.netDrops(_selD, _selD.map(d => [d.kind === \'crate\' ? 2 : (d.kind === \'fruit\' ? 1 : 0), Math.round(d.x), Math.round(d.y), d.cid || 0])),\n'
        '      vx: VFX2.netVer(),\n'
        '      hf: HITFX.netHf(net.pendingFloats),\n'
        '      tr: game.trees.map(t => t.cb1Grow > 0 ? [Math.round(t.x), Math.round(t.y), 1, raSapStage(t)] : [Math.round(t.x), Math.round(t.y)]),\n'
        '      es: (game.energyStones || []).map(st => [Math.round(st.x), Math.round(st.y), st.state === \'altar\' ? 1 : 0]),\n'
        '      ac: game.altarCount || 0,\n'
        '      ag: Math.round((game.altarCharge || 0) * 10) / 10,\n'
        '      ...ShopNPC.netField(),\n'
        '      wt: Math.round((game.wrathVfxTimer || 0) * 100) / 100,\n'
        '      vd: vdSnapField(),\n'
        '      rv: REV ? REV.snap() : undefined,\n'
        '      spn: _afS ? _afS.buildSpawnsSnap(game.spawns) : undefined,\n'
        '      bh: _afS ? _afS.buildBossBarSnap(game.enemies) : undefined,\n'
        '      mg: (game._megaHolders && game._megaHolders.length) ? game._megaHolders : undefined,\n'
        '      mb: (game._megaBuffed && game._megaBuffed.length) ? game._megaBuffed : undefined,\n'
        '      tu: game.turrets.some(t => t.sdTemp) ? game.turrets.filter(t => t.sdTemp).map(t => [Math.round(t.x), Math.round(t.y), Math.round(t.angle * 100) / 100, Math.round(t.life * 10) / 10]) : undefined,\n'
        '      ...cb1SnapFields()\n'
        '    };\n'
        '    try { if (typeof T !== \'undefined\' && T) snap.tt = [T.on ? 1 : 0, T.phase || \'\', (typeof tutHostAnyoneNeeds===\'function\' && tutHostAnyoneNeeds()) ? 1 : 0]; } catch (e) {}\n'
        '    if (_afS && net.ws && net.ws.readyState === 1) {\n'
        '      try { net.ws.send(JSON.stringify({ data: snap })); _afS.st.snapBroadcasts++; } catch (e) {}\n'
        '    } else {\n'
        '      Object.values(net.conns).forEach(c => { try { const ch = (c.fastConn && c.fastConn.open) ? c.fastConn : c.conn; ch.send(snap); } catch (e) {} });\n'
        '    }',
        'broadcast_snap_optimized',
    )
    # _pong 刷新 lastPongAt；房主/晋升房主/客机 ws.close 异常断线完整退场；promoted 透传 msg.peers；leaveRoomBtn 走 _resign；addBotBtn 空闲槽并排序；startCoopBtn 调 REV.reset()
    txt = replace_once(
        txt,
        '        if (msg && msg.type === \'_pong\') {\n'
        '          net.pingMs = Math.max(1, Math.round(performance.now() - (msg.t || 0)));\n'
        '          updateRegionBadge();\n'
        '          return;\n'
        '        }\n'
        '        if (msg && msg.type === \'_sys\' && msg.event === \'queued\')',
        '        if (msg && msg.type === \'_pong\') {\n'
        '          net.lastPongAt = performance.now(); // [AUDITFIX] COOP-03\n'
        '          net.pingMs = Math.max(1, Math.round(performance.now() - (msg.t || 0)));\n'
        '          updateRegionBadge();\n'
        '          return;\n'
        '        }\n'
        '        if (msg && msg.type === \'_sys\' && msg.event === \'queued\')',
        'host_pong_timestamp',
    )
    txt = replace_once(
        txt,
        '        if (net.ws !== ws) return;\n'
        '        if (net._closing) return;\n'
        '        net.peerReady = false;\n'
        '        document.getElementById(\'netStatusText\').textContent = \'与房间服务器的连接已断开，请重新开房\';\n'
        '      });',
        '        if (net.ws !== ws) return;\n'
        '        if (net._closing) return;\n'
        '        handleHostWsLost(); // [AUDITFIX] COOP-03 房主 WS 断线真正转单机或洁净退场\n'
        '      });',
        'host_ws_close_cleanup',
    )
    txt = replace_once(
        txt,
        '        if (msg && msg.type === \'_pong\') {\n'
        '          net.pingMs = Math.max(1, Math.round(performance.now() - (msg.t || 0)));\n'
        '          updateRegionBadge();\n'
        '          return;\n'
        '        }\n'
        '        if (msg && msg.type === \'_sys\' && msg.event === \'joined\')',
        '        if (msg && msg.type === \'_pong\') {\n'
        '          net.lastPongAt = performance.now(); // [AUDITFIX] COOP-03\n'
        '          net.pingMs = Math.max(1, Math.round(performance.now() - (msg.t || 0)));\n'
        '          updateRegionBadge();\n'
        '          return;\n'
        '        }\n'
        '        if (msg && msg.type === \'_sys\' && msg.event === \'joined\')',
        'guest_pong_timestamp',
    )
    txt = replace_once(
        txt,
        '        if (msg && msg.type === \'_sys\' && msg.event === \'promoted\') {\n'
        '          becomeHostFromGuest();\n'
        '          return;\n'
        '        }',
        '        if (msg && msg.type === \'_sys\' && msg.event === \'promoted\') {\n'
        '          becomeHostFromGuest(msg.peers); // [AUDITFIX] COOP-02 透传服务端真实存活客机列表\n'
        '          return;\n'
        '        }',
        'guest_promoted_peers',
    )
    txt = replace_once(
        txt,
        '        if (closeCode === 4004 || reason === \'host_left\') {\n'
        '          document.getElementById(\'netStatusText\').textContent = \'房主已离开，房间已解散。请重新开房或加入其他房间\';\n'
        '          showToast(\'房主已离开，房间已解散。请重新开房或加入其他房间\');\n'
        '          document.getElementById(\'hud\').style.display = \'none\';\n'
        '          document.getElementById(\'coopHud\').style.display = \'none\';\n'
        '          const db = document.getElementById(\'dashBtn\'); if (db) db.style.display = \'none\';\n'
        '          document.getElementById(\'lobbyEntryView\').style.display = \'block\';\n'
        '          document.getElementById(\'lobbyRoomView\').style.display = \'none\';\n'
        '          setOverlay(\'lobbyOverlay\');\n'
        '        } else {\n'
        '          document.getElementById(\'netStatusText\').textContent = \'连接已断开，请重新加入房间\';\n'
        '        }',
        '        if (net.mode === \'host\') { handleHostWsLost(); return; } // [AUDITFIX] COOP-03 晋升房主断线走房主分支\n'
        '        if (net.hbTimer) { clearInterval(net.hbTimer); net.hbTimer = null; }\n'
        '        net.ws = null;\n'
        '        const _leftMsg = (closeCode === 4004 || reason === \'host_left\') ? \'房主已离开，房间已解散。请重新开房或加入其他房间\' : \'与房间连接已断开，请重新加入房间\';\n'
        '        document.getElementById(\'netStatusText\').textContent = _leftMsg;\n'
        '        showToast(_leftMsg);\n'
        '        resetNet();\n'
        '        if (state === \'gameover\' || state === \'victory\') {\n'
        '          try { roomcapMarkGameEnd(); } catch (e) {}\n'
        '        } else {\n'
        '          state = \'title\';\n'
        '          document.getElementById(\'hud\').style.display = \'none\';\n'
        '          document.getElementById(\'coopHud\').style.display = \'none\';\n'
        '          const db = document.getElementById(\'dashBtn\'); if (db) db.style.display = \'none\';\n'
        '          document.getElementById(\'lobbyEntryView\').style.display = \'block\';\n'
        '          document.getElementById(\'lobbyRoomView\').style.display = \'none\';\n'
        '          setOverlay(\'lobbyOverlay\');\n'
        '        }',
        'guest_ws_close_exit',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'leaveRoomBtn\').addEventListener(\'click\', () => {\n'
        '    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n'
        '    if (net.rcAfter || net.rcQueued) roomcapLeaveRoom(); // [ROOMCAP]\n'
        '    resetNet();',
        '  document.getElementById(\'leaveRoomBtn\').addEventListener(\'click\', () => {\n'
        '    PERF1.onRunExit(game && game.wave); // [PERF1] B4\n'
        '    if (net.rcAfter || net.rcQueued || (net.mode === \'host\' && Object.keys(net.conns).length > 0)) roomcapLeaveRoom(); // [AUDITFIX] COOP-12 大厅走 _resign 移交\n'
        '    resetNet();',
        'leaveroom_resign_host',
    )
    txt = replace_once(
        txt,
        '  document.getElementById(\'addBotBtn\').addEventListener(\'click\', () => {\n'
        '    if (net.mode !== \'host\' || net.roster.length >= 4) return;\n'
        '    const idx = net.roster.length;\n'
        '    net.roster.push({ slot: idx, name: `P${idx + 1} 队友`, charId: CHARACTERS[idx % 4].id, isBot: true });',
        '  document.getElementById(\'addBotBtn\').addEventListener(\'click\', () => {\n'
        '    if (net.mode !== \'host\' || net.roster.length >= 4) return;\n'
        '    const idx = allocFreeSlot(); // [AUDITFIX] COOP-01 空闲槽位复用并按 slot 升序排列\n'
        '    net.roster.push({ slot: idx, name: `P${idx + 1} 队友`, charId: CHARACTERS[idx % 4].id, isBot: true });\n'
        '    net.roster.sort((a, b) => (a.slot ?? 9) - (b.slot ?? 9));',
        'addbot_free_slot',
    )
    txt = replace_once(
        txt,
        '    endlessMode = false;\n'
        '    game = createFreshGame(selectedCharId);\n'
        '    createCoopTeammates();',
        '    endlessMode = false;\n'
        '    if (typeof REV !== \'undefined\' && REV) REV.reset(); // [AUDITFIX] FLOW-04/08 同房开新局先清复活与吸血态\n'
        '    try { if (typeof vdResetAll === \'function\') vdResetAll(); } catch (e) {}\n'
        '    game = createFreshGame(selectedCharId);\n'
        '    createCoopTeammates();',
        'startcoop_reset_rev_vd',
    )

    # 39. [REND-05] orientationchange + visualViewport.resize 同步 resizeCanvas / DashSkin / BubbleSafe / coop-lift
    txt = replace_once(
        txt,
        '  window.addEventListener(\'resize\', resizeCanvas);',
        '  function _syncViewportAll() { // [AUDITFIX] REND-05 转屏与动态地址栏同步\n'
        '    try { resizeCanvas(); } catch (e) {}\n'
        '    try { if (typeof DashSkin !== \'undefined\' && DashSkin.fitBar) DashSkin.fitBar(); } catch (e) {}\n'
        '    try { if (typeof BubbleSafe !== \'undefined\' && BubbleSafe.invalidate) BubbleSafe.invalidate(); } catch (e) {}\n'
        '    try { const db = document.getElementById(\'dashBtn\'); if (db) db.classList.toggle(\'coop-lift\', isCoopMode() && window.innerWidth > 560); } catch (e) {}\n'
        '  }\n'
        '  window.addEventListener(\'resize\', _syncViewportAll);\n'
        '  window.addEventListener(\'orientationchange\', () => { setTimeout(_syncViewportAll, 120); setTimeout(_syncViewportAll, 350); });\n'
        '  if (window.visualViewport) window.visualViewport.addEventListener(\'resize\', _syncViewportAll);',
        'viewport_orient_sync',
    )

    # 40. [FLOW-02][REND-06][FLOW-11][PERF-07][PHYS-11][PERF-01][FLOW-06] 教学、城市榜、隐私存储与 LOBBYFLOW
    txt = replace_once(
        txt,
        '  const TUT_SHOP = { merchant: 1, upgrade: 1, buy: 1, sell: 1, next: 1, coop_ready: 1 };',
        '  const TUT_SHOP = { upgrade: 1, buy: 1, sell: 1, next: 1, coop_ready: 1 }; // [AUDITFIX] FLOW-02 merchant 阶段不加 .is-shop',
        'tut_shop_no_merchant',
    )
    txt = replace_once(
        txt,
        '  function tutWorldToScreen(x, y) {\n'
        '    return { x: (viewW / 2 - (game.camera ? game.camera.x : 0) + x) * (tutCss().sx), y: (viewH / 2 - (game.camera ? game.camera.y : 0) + y) * (tutCss().sy) };\n'
        '  }',
        '  function tutWorldToScreen(x, y) { // [AUDITFIX] REND-06 乘以 CAM1.zoom()\n'
        '    const z = (typeof PIXI1 !== \'undefined\' && PIXI1.CAM1) ? PIXI1.CAM1.zoom() : 1;\n'
        '    const css = tutCss();\n'
        '    return { x: (viewW / 2 + (x - (game.camera ? game.camera.x : 0)) * z) * css.sx, y: (viewH / 2 + (y - (game.camera ? game.camera.y : 0)) * z) * css.sy };\n'
        '  }',
        'tut_world_to_screen_zoom',
    )
    txt = replace_once(
        txt,
        '    el.style.top = port ? \'110px\' : \'86px\';',
        '    el.style.top = (port && T.phase === \'coop_ready\') ? \'236px\' : (port ? \'110px\' : \'86px\'); // [AUDITFIX] 联机就绪气泡避开顶部商人条',
        'tut_bubble_coop_avoid_snp',
    )
    txt = replace_once(
        txt,
        '  function tutElBox(el) {\n'
        '    if (!el) return null;\n'
        '    const r = el.getBoundingClientRect(), css = tutCss();\n'
        '    return { x: r.left + r.width / 2 - css.left, y: r.top + r.height / 2 - css.top, w: r.width, h: r.height, ui: true };\n'
        '  }',
        '  function tutElBox(el) {\n'
        '    if (!el) return null;\n'
        '    const r = el.getBoundingClientRect();\n'
        '    if (r.width < 2 || r.height < 2) return null; // [AUDITFIX] 隐藏元素不画左上角幽灵光圈\n'
        '    const css = tutCss();\n'
        '    return { x: r.left + r.width / 2 - css.left, y: r.top + r.height / 2 - css.top, w: r.width, h: r.height, ui: true };\n'
        '  }',
        'tut_elbox_skip_hidden',
    )
    txt = replace_once(
        txt,
        '          if (isCoopMode() && !tutStore().coop && !tutHasStars()) {',
        '          if (isCoopMode() && tutQuery() !== \'off\' && !tutStore().coop && !tutHasStars()) { // [AUDITFIX] 尊重 ?tutorial=0',
        'tut_coop_respect_query_off',
    )
    txt = replace_once(
        txt,
        '  function tutSetPhase(ph, opts) {\n'
        '    T.phase = ph; T.t0 = tutNow(); T.nudgeText = null; T.nudgePulse = false; T.askSkip = false;',
        '  function tutSetPhase(ph, opts) {\n'
        '    T.phase = ph; T.t0 = tutNow(); T.elapsed = 0; T.nudgeText = null; T.nudgePulse = false; T.askSkip = false; // [AUDITFIX] FLOW-11',
        'tut_setphase_elapsed',
    )
    txt = replace_once(
        txt,
        '  function tutTeardown(keepShop) {\n'
        '    T.on = keepShop ? T.on : false;\n'
        '    if (!keepShop) {\n'
        '      T.phase = null; T.shopPause = false; T.frozenTime = false;\n'
        '      const layer = document.getElementById(\'tutLayer\'); if (layer) layer.hidden = true;\n'
        '      if (T.pickupOld != null && game) { game.stats.pickupRange = T.pickupOld; T.pickupOld = null; }\n'
        '    }\n'
        '  }',
        '  function tutTeardown(keepShop) { // [AUDITFIX] FLOW-02 清 .is-shop / 内联 pointerEvents / #waveTimer\n'
        '    T.on = keepShop ? T.on : false;\n'
        '    if (!keepShop) {\n'
        '      T.phase = null; T.shopPause = false; T.frozenTime = false;\n'
        '      const layer = document.getElementById(\'tutLayer\');\n'
        '      if (layer) { layer.hidden = true; layer.classList.remove(\'is-shop\'); }\n'
        '      const cv = document.getElementById(\'tutSpotlight\');\n'
        '      if (cv) cv.style.pointerEvents = \'\';\n'
        '      const wt = document.getElementById(\'waveTimer\'); if (wt) wt.style.visibility = \'\';\n'
        '      if (T.pickupOld != null && game) { game.stats.pickupRange = T.pickupOld; T.pickupOld = null; }\n'
        '    }\n'
        '  }',
        'tut_teardown_clean',
    )
    txt = replace_once(
        txt,
        '    if (ph === \'coop_ready\') { tutFinish(\'coop\', true); T.phase = null; document.getElementById(\'tutLayer\').hidden = true; return; }\n'
        '    if (!inShop) {\n'
        '      // 战斗中途跳过：清训练怪、吸金、保底，进正常购物期\n'
        '      try { (game.enemies || []).slice().forEach(e => { if (e._tut) e.hp = 0; }); } catch (e) {}\n'
        '      game.enemies = (game.enemies || []).filter(e => e.hp > 0 && !e._tut);\n'
        '      tutGuarantee();\n'
        '      T.on = false; T.phase = null; T.frozenTime = false; T.shopPause = false;\n'
        '      tutFinish(\'combat\', true);\n'
        '      const p = tutStore(); p.combat = true; tutSave(p);\n'
        '      try { finishWave(); } catch (e) {}\n'
        '      try { if (ShopNPC && ShopNPC.S) { ShopNPC.S.timeLeft = 20; } } catch (e) {}\n'
        '      const layer = document.getElementById(\'tutLayer\'); if (layer) layer.hidden = true;\n'
        '    } else {\n'
        '      tutFinish(\'shop\', true);\n'
        '      T.on = false; T.phase = null; T.shopPause = false;\n'
        '      try { if (ShopNPC && ShopNPC.S) ShopNPC.S.timeLeft = Math.max(ShopNPC.S.timeLeft, 8); } catch (e) {}\n'
        '      const layer = document.getElementById(\'tutLayer\'); if (layer) layer.hidden = true;\n'
        '    }',
        '    if (ph === \'coop_ready\') { tutFinish(\'coop\', true); tutTeardown(false); return; } // [AUDITFIX] FLOW-02 统一走 tutTeardown\n'
        '    if (!inShop) {\n'
        '      // 战斗中途跳过：清训练怪、吸金、保底，进正常购物期\n'
        '      try { (game.enemies || []).slice().forEach(e => { if (e._tut) e.hp = 0; }); } catch (e) {}\n'
        '      game.enemies = (game.enemies || []).filter(e => e.hp > 0 && !e._tut);\n'
        '      tutGuarantee();\n'
        '      T.on = false; T.phase = null; T.frozenTime = false; T.shopPause = false;\n'
        '      tutFinish(\'combat\', true);\n'
        '      const p = tutStore(); p.combat = true; tutSave(p);\n'
        '      try { finishWave(); } catch (e) {}\n'
        '      try { if (ShopNPC && ShopNPC.S) { ShopNPC.S.timeLeft = 20; } } catch (e) {}\n'
        '      tutTeardown(false);\n'
        '    } else {\n'
        '      tutFinish(\'shop\', true);\n'
        '      try { if (ShopNPC && ShopNPC.S) ShopNPC.S.timeLeft = Math.max(ShopNPC.S.timeLeft, 8); } catch (e) {}\n'
        '      tutTeardown(false);\n'
        '    }',
        'tut_skipnow_teardown',
    )
    txt = replace_once(
        txt,
        '    if (ph === \'coop_ready\' && (net.clientReady || net.hostReady)) { tutFinish(\'coop\'); T.phase = null; document.getElementById(\'tutLayer\').hidden = true; return; }',
        '    if (ph === \'coop_ready\' && (net.clientReady || net.hostReady)) { tutFinish(\'coop\'); tutTeardown(false); return; } // [AUDITFIX] FLOW-02',
        'tut_tick_coop_ready_teardown',
    )
    txt = replace_once(
        txt,
        '      else if (T.on && waveNum >= 2) { tutFinish(\'shop\'); T.on = false; T.phase = null; const layer = document.getElementById(\'tutLayer\'); if (layer) layer.hidden = true; }',
        '      else if (T.on && waveNum >= 2) { tutFinish(\'shop\'); tutTeardown(false); } // [AUDITFIX] FLOW-02',
        'tut_wave2_teardown',
    )
    txt = replace_once(
        txt,
        '      try { if (T.on) { T.on = false; T.phase = null; const layer = document.getElementById(\'tutLayer\'); if (layer) layer.hidden = true; } } catch (e) {}',
        '      try { if (T.on) tutTeardown(false); } catch (e) {} // [AUDITFIX] FLOW-02',
        'tut_gameover_teardown',
    )
    txt = replace_once(
        txt,
        '  function tutTick(dt) {\n'
        '    if (!T.on || !T.phase) return;\n'
        '    if (state === \'paused\') { T.paused += dt; return; }\n'
        '    const elapsed = (tutNow() - T.t0) / 1000;',
        '  function tutTick(dt) {\n'
        '    if (!T.on || !T.phase) return;\n'
        '    if (state === \'paused\') { T.paused += dt; return; }\n'
        '    T.elapsed = (T.elapsed || 0) + dt;\n'
        '    const elapsed = T.elapsed; // [AUDITFIX] FLOW-11 逻辑 dt 累加，暂停/切后台不自动跳过',
        'tut_tick_dt_elapsed',
    )
    txt = replace_once(
        txt,
        '      offers.forEach((o, i) => {\n'
        '        if (o && o.kind === \'weapon\' && (o.tier || 1) === 1 && !o.sold && o.price < price) { price = o.price; best = i; }\n'
        '      });\n'
        '      document.querySelectorAll(\'.tut-featured\').forEach(e => e.classList.remove(\'tut-featured\'));\n'
        '      if (best >= 0) {\n'
        '        T.featured = offers[best];\n'
        '        const cards = document.querySelectorAll(\'#shopGrid .shop-card, #shopOffers .shop-card, .shop-offer, #shelfGrid > *\');\n'
        '        const el = cards[best] || document.querySelectorAll(\'#shopOverlay .shop-card\')[best];\n'
        '        if (el) el.classList.add(\'tut-featured\');\n'
        '      }',
        '      offers.forEach((o, i) => {\n'
        '        if (o && o.kind === \'weapon\' && (o.tier || 1) === 1 && !o.sold && o.price < price) { price = o.price; best = i; }\n'
        '      });\n'
        '      if (best < 0) offers.forEach((o, i) => { if (o && !o.sold && o.price < price) { price = o.price; best = i; } });\n'
        '      document.querySelectorAll(\'.tut-featured\').forEach(e => e.classList.remove(\'tut-featured\'));\n'
        '      if (best >= 0) {\n'
        '        T.featured = offers[best];\n'
        '        const cards = document.querySelectorAll(\'#shopGrid .shop-item, #shopGrid .shop-card, #shopOffers .shop-card, .shop-offer, #shelfGrid > *\');\n'
        '        const el = cards[best] || document.querySelectorAll(\'#shopOverlay .shop-item, #shopOverlay .shop-card\')[best];\n'
        '        if (el) el.classList.add(\'tut-featured\'); // [AUDITFIX] FLOW-02 匹配 .shop-item 确保商店教学正常挖空可买卡\n'
        '      }',
        'tut_mark_featured_shop_item',
    )
    txt = replace_once(
        txt,
        '    ov.classList.add(\'on\'); card.innerHTML = \'\'; card.dataset.view = view;\n'
        '    const go = v => { lbOpen(v, data); };\n'
        '    const back = () => { ov.classList.remove(\'on\'); lbPaintEntry(); };',
        '    if (T._lbCd) { clearInterval(T._lbCd); T._lbCd = 0; } // [AUDITFIX] PERF-07\n'
        '    ov.classList.add(\'on\'); card.innerHTML = \'\'; card.dataset.view = view;\n'
        '    const go = v => { lbOpen(v, data); };\n'
        '    const back = () => { if (T._lbCd) { clearInterval(T._lbCd); T._lbCd = 0; } ov.classList.remove(\'on\'); lbPaintEntry(); };',
        'lb_open_clear_cd',
    )
    txt = replace_once(
        txt,
        '    const tick = () => {\n'
        '      const ms = Math.max(0, endsAt - Date.now());',
        '    const tick = () => {\n'
        '      if (!el.isConnected) { if (T._lbCd) { clearInterval(T._lbCd); T._lbCd = 0; } return; } // [AUDITFIX] PERF-07\n'
        '      const ms = Math.max(0, endsAt - Date.now());',
        'lb_tick_connected_guard',
    )
    txt = replace_once(
        txt,
        '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()',
        '        cleared20: !!(victory || wave > 20), endedAt: Date.now() // [AUDITFIX] PHYS-11 W20 战败不误报通关',
        'lb_cleared20_fix',
    )
    txt = replace_once(
        txt,
        '    if (ph === \'buy\') setTimeout(tutMarkFeatured, 50);',
        '    if (ph === \'buy\') { tutMarkFeatured(); setTimeout(tutMarkFeatured, 50); } // [AUDITFIX] FLOW-02 立即高亮避免首帧洞位跳变',
        'tut_buy_mark_featured_sync',
    )
    txt = replace_once(
        txt,
        '      const hit = (T._holes || []).some(h => {\n'
        '        const dx = (x - h.x) / (h.rx + 8), dy = (y - h.y) / (h.ry + 8); return dx * dx + dy * dy <= 1;\n'
        '      });\n'
        '      if (hit) {\n'
        '        cv.style.pointerEvents = \'none\';\n'
        '        const el = document.elementFromPoint(ev.clientX, ev.clientY);\n'
        '        cv.style.pointerEvents = \'auto\';\n'
        '        if (el && el !== cv) el.dispatchEvent(new PointerEvent(\'pointerdown\', ev));\n'
        '      } else ev.preventDefault();',
        '      const _hitTest = h => { const dx = (x - h.x) / (h.rx + 8), dy = (y - h.y) / (h.ry + 8); return dx * dx + dy * dy <= 1; };\n'
        '      const hit = (T._holes || []).some(_hitTest) || tutTargets().map(tutHoleGeom).some(_hitTest);\n'
        '      if (hit) { // [AUDITFIX] FLOW-02 单次穿透点击，飞行动画期间亦不吞点击，立刻恢复 CSS 控制绝不双发 click 或滞留 pointerEvents\n'
        '        ev.preventDefault();\n'
        '        cv.style.pointerEvents = \'none\';\n'
        '        const el = document.elementFromPoint(ev.clientX, ev.clientY);\n'
        '        cv.style.pointerEvents = \'\';\n'
        '        if (el && el !== cv) {\n'
        '          const tgt = el.closest ? (el.closest(\'button,a,[role="button"],.shop-item,.upgrade-card\') || el) : el;\n'
        '          if (typeof tgt.click === \'function\') tgt.click();\n'
        '          else tgt.dispatchEvent(new MouseEvent(\'click\', { bubbles: true, cancelable: true }));\n'
        '        }\n'
        '      } else ev.preventDefault();',
        'tut_spotlight_click_passthrough',
    )
    txt = replace_once(
        txt,
        '    const rb = document.getElementById(\'pauseReduceBtn\');\n'
        '    const syncRb = () => { if (rb) rb.textContent = \'减少动态：\' + (localStorage.getItem(MOTION_KEY) === \'1\' ? \'已开启\' : \'已关闭\'); };\n'
        '    if (rb) { syncRb(); rb.addEventListener(\'click\', () => { const on = localStorage.getItem(MOTION_KEY) === \'1\'; try { localStorage.setItem(MOTION_KEY, on ? \'0\' : \'1\'); } catch (e) {} syncRb(); }); }',
        '    const rb = document.getElementById(\'pauseReduceBtn\');\n'
        '    const getRm = () => { try { return localStorage.getItem(MOTION_KEY) === \'1\'; } catch (e) { return false; } }; // [AUDITFIX] PERF-01 隐私禁存储不崩\n'
        '    const syncRb = () => { if (rb) rb.textContent = \'减少动态：\' + (getRm() ? \'已开启\' : \'已关闭\'); };\n'
        '    if (rb) { syncRb(); rb.addEventListener(\'click\', () => { const on = getRm(); try { localStorage.setItem(MOTION_KEY, on ? \'0\' : \'1\'); } catch (e) {} syncRb(); }); }',
        'tutlb_safe_storage',
    )
    txt = replace_once(
        txt,
        '      function topLayer() {\n'
        '        if (isOn(\'lfConfirm\', \'on\')) return \'confirm\';\n'
        '        if (isOn(\'saveImgLayer\', \'on\')) return \'saveimg\';\n'
        '        if (isOn(\'paSettingsOverlay\', \'active\')) return \'sound\';\n'
        '        if (isOn(\'lbOverlay\', \'on\')) return \'lb\';\n'
        '        if (isOn(\'cb1TaskOv\', \'on\')) return \'tasks\';\n'
        '        return \'\';\n'
        '      }',
        '      function topLayer() { // [AUDITFIX] FLOW-06 纳管公告/图鉴/每日弹窗（#pnOverlay 按节点存在判定）\n'
        '        if (isOn(\'lfConfirm\', \'on\')) return \'confirm\';\n'
        '        if (isOn(\'saveImgLayer\', \'on\')) return \'saveimg\';\n'
        '        const m6c = $(\'m6CodexOverlay\'); if (m6c && m6c.style.display === \'flex\') return \'m6codex\';\n'
        '        const m6d = $(\'m6DailyOverlay\'); if (m6d && m6d.style.display === \'flex\') return \'m6daily\';\n'
        '        if ($(\'pnOverlay\')) return \'pn\';\n'
        '        if (isOn(\'paSettingsOverlay\', \'active\')) return \'sound\';\n'
        '        if (isOn(\'lbOverlay\', \'on\')) return \'lb\';\n'
        '        if (isOn(\'cb1TaskOv\', \'on\')) return \'tasks\';\n'
        '        return \'\';\n'
        '      }',
        'lobbyflow_toplayer_all',
    )
    txt = replace_once(
        txt,
        '        if (L === \'saveimg\') { const c = document.querySelector(\'#saveImgLayer .sil-close\'); if (c) c.click(); return \'saveimg\'; }',
        '        if (L === \'saveimg\') { const c = document.querySelector(\'#saveImgLayer .sil-close\'); if (c) c.click(); return \'saveimg\'; }\n'
        '        if (L === \'m6codex\') { const el = $(\'m6CodexOverlay\'); if (el) el.style.display = \'none\'; return \'m6codex\'; } // [AUDITFIX] FLOW-06\n'
        '        if (L === \'m6daily\') { const el = $(\'m6DailyOverlay\'); if (el) el.style.display = \'none\'; return \'m6daily\'; }\n'
        '        if (L === \'pn\') { const c = document.querySelector(\'#pnOverlay .pn-close\'); if (c) c.click(); else { const el = $(\'pnOverlay\'); if (el) el.remove(); } return \'pn\'; }',
        'lobbyflow_backone_all',
    )

    # 41. 更新 PN1 内置公告 DATA（过滤掉 2.1.0，使 v2.0.3 为热修线最新版本，紧邻往期为 v2.0.2）
    pn_marker = '    const DATA = {"theme": '
    idx_s = txt.find(pn_marker)
    if idx_s < 0:
        raise RuntimeError('[apply_auditfix] 未找到 PN1 DATA 起点')
    idx_e = txt.find(';\n', idx_s)
    if idx_e < 0:
        raise RuntimeError('[apply_auditfix] 未找到 PN1 DATA 终点')
    old_pn_line = txt[idx_s:idx_e + 1]
    hotfix_notes = {
        'theme': 'winter',
        'glRollout': notes_data.get('glRollout', 0.1),
        'versions': [v for v in notes_data['versions'] if v.get('ver') != '2.1.0'],
    }
    new_pn_line = '    const DATA = ' + json.dumps(hotfix_notes, ensure_ascii=False) + ';'
    txt = replace_once(txt, old_pn_line, new_pn_line, 'pn1_update_v203')
    return txt


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_auditfix] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_auditfix] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_auditfix] 基线 md5 不在白名单：{h}')

    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))

    shutil.copytree(src_dir, out_dir)

    # 复制外置 auditfix/auditfix-core.js
    af_dir = out_dir / 'auditfix'
    af_dir.mkdir(parents=True, exist_ok=True)
    af_src = ROOT / 'tools' / 'auditfix_src' / 'auditfix-core.js'
    af_dst = af_dir / 'auditfix-core.js'
    shutil.copy2(af_src, af_dst)

    # 修补 8 个外置 JS
    ext_patches = [
        (out_dir / 'mobperf' / 'mobperf-core.js', patch_mobperf_js),
        (out_dir / 'rig' / 'potato-game-rig.js', patch_potato_game_rig_js),
        (out_dir / 'rig' / 'potato-rig.js', patch_potato_rig_js),
        (out_dir / 'rig' / 'sfx-extra.js', patch_sfx_extra_js),
        (out_dir / 'rig' / 'revive.js', patch_revive_js),
        (out_dir / 'anim_upgrade' / 'anim-upgrade.js', patch_anim_upgrade_js),
        (out_dir / 'anim_upgrade' / 'skills-fx-ingame.js', patch_skills_fx_js),
        (out_dir / 'npc' / 'potato-npc.js', patch_potato_npc_js),
    ]
    for p, fn in ext_patches:
        p.write_text(fn(p.read_text(encoding='utf-8')), encoding='utf-8')

    # 修补 index.html
    out_idx = out_dir / 'index.html'
    out_idx.write_text(patch_index_html(out_idx.read_text(encoding='utf-8'), notes_data), encoding='utf-8')

    # 生成 version.json 并校验公告
    v203 = next(v for v in notes_data['versions'] if v['ver'] == '2.0.3')
    vj = {
        'ver': v203['ver'],
        'date': v203['date'],
        'minVer': v203.get('minVer'),
        'theme': 'winter',
        'headline': v203['headline'],
        'glRollout': notes_data.get('glRollout', 0.1),
    }
    (out_dir / 'version.json').write_text(json.dumps(vj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    subprocess.run(
        [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', '/tmp/_af_chk_vj.json'],
        check=True, cwd=str(ROOT),
    )
    pathlib.Path('/tmp/_af_chk_vj.json').unlink(missing_ok=True)

    # 全量语法校验
    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True, cwd=str(ROOT))
    check_js = [str(af_dst)] + [str(p) for p, _ in ext_patches]
    subprocess.run(['node', '--check'] + check_js, check=True, cwd=str(ROOT))

    gz_kb = len(gzip.compress(out_idx.read_bytes(), compresslevel=6)) / 1024
    new_md5 = md5_of(out_idx)
    print(f'[apply_auditfix] OK (v2.0.3): {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5}) | gzip={gz_kb:.1f} KB')
    if gz_kb > 600:
        raise RuntimeError(f'[apply_auditfix] index.html gzip 超出 600 KB 红线：{gz_kb:.1f} KB')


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
