/* ===== [HITPERF] PC 地图中央 60+ FPS 专项优化 + 统一 2D/WebGL 怪物受击弹性动画与锐利火花 ===== */
(function (G) {
  'use strict';
  var qs = null;
  try { qs = new URLSearchParams(G.location && G.location.search || ''); } catch (e) {}
  function qGet(k) { try { return qs ? qs.get(k) : null; } catch (e) { return null; } }

  var on = qGet('hitperf') !== '0';
  var GL_PREF_KEY = 'tudou_gl_pref_v1';
  var VALID_PREFS = { auto: 1, on: 1, off: 1 };

  var st = {
    on: on,
    hits: 0,
    crits: 0,
    killStops: 0,
    killStopsSkipped: 0,
    whiteBaked: 0,
    white2dDraws: 0,
    whiteGlDraws: 0,
    tintedFallbacks: 0,
    glShellSkipped: 0,
    sparksDrawn: 0,
    pcGlForced: false,
    glPref: 'auto'
  };

  function isMobileUa() {
    var ua = (G.navigator && G.navigator.userAgent) || '';
    return /Android|iPhone|iPad|iPod|Mobile|MicroMessenger|HarmonyOS/i.test(ua);
  }

  function isDesktopPc() {
    if (isMobileUa()) return false;
    var w = G.innerWidth || 0, h = G.innerHeight || 0;
    return Math.max(w, h) >= 1000 && Math.min(w, h) >= 540;
  }

  function readGlPref() {
    try {
      var v = G.localStorage && G.localStorage.getItem(GL_PREF_KEY);
      if (v && VALID_PREFS[v]) return v;
    } catch (e) {}
    return 'auto';
  }

  var curGlPref = readGlPref();
  st.glPref = curGlPref;

  function glPrefLabel(p) {
    if (p === 'on') return '高速渲染：开启';
    if (p === 'off') return '高速渲染：关闭';
    return '高速渲染：自动';
  }

  function syncGlBtn() {
    var txt = glPrefLabel(curGlPref);
    var ids = ['paTGlBtn', 'pauseGlBtn'];
    for (var i = 0; i < ids.length; i++) {
      var b = G.document && G.document.getElementById(ids[i]);
      if (b) b.textContent = txt;
    }
  }

  function cycleGlPref(pixiObj) {
    var next = curGlPref === 'auto' ? 'on' : (curGlPref === 'on' ? 'off' : 'auto');
    curGlPref = next;
    st.glPref = next;
    try { if (G.localStorage) G.localStorage.setItem(GL_PREF_KEY, next); } catch (e) {}
    syncGlBtn();
    var isActive = !!(pixiObj && pixiObj.glActive && pixiObj.glActive());
    var msg = '';
    if (next === 'off') {
      if (isActive && pixiObj.fallback) {
        pixiObj.fallback('user_off', false);
        msg = '高速渲染：已关闭（已切换 2D 模式）';
      } else {
        msg = '高速渲染：已关闭（当前为 2D 模式）';
      }
    } else if (next === 'on') {
      msg = isActive ? '高速渲染：已开启（生效中）' : '高速渲染：已开启（刷新页面后生效）';
    } else {
      msg = isActive ? '高速渲染：自动（生效中）' : '高速渲染：自动（刷新页面后生效）';
    }
    try { if (typeof G.showToast === 'function') G.showToast(msg); } catch (e) {}
    return next;
  }

  // ---------- 1. 精英 / Boss 击杀极短轻顿帧（24ms，全局冷却 >= 0.8s） ----------
  var lastKillStop = -9;
  function triggerKillHitStop(game, isEliteOrBoss) {
    if (!on || !isEliteOrBoss || !game) return false;
    var animT = game.animTime || 0;
    if (animT - lastKillStop < 0.8) {
      st.killStopsSkipped++;
      return false;
    }
    var isCoop = false;
    try { isCoop = !!(G.net && G.net.mode !== 'solo'); } catch (e) {}
    var reduceMotion = false;
    try { reduceMotion = G.localStorage && G.localStorage.getItem('tudou_agent_reduce_motion') === '1'; } catch (e) {}
    if (isCoop || reduceMotion) return false;
    lastKillStop = animT;
    game.hitStop = Math.max(game.hitStop || 0, 0.024);
    st.killStops++;
    return true;
  }

  // ---------- 2. 预烘焙怪物纯白剪影图集（每种怪仅烘焙 1 次，0 运行时离屏重绘） ----------
  function bakeWhiteSheet(img) {
    if (!img) return null;
    var w = img.naturalWidth || img.width || 0;
    var h = img.naturalHeight || img.height || 0;
    if (!(w > 0 && h > 0)) return null;
    try {
      var cv = G.document.createElement('canvas');
      cv.width = w;
      cv.height = h;
      var c = cv.getContext('2d');
      c.drawImage(img, 0, 0, w, h);
      c.globalCompositeOperation = 'source-atop';
      c.fillStyle = '#ffffff';
      c.fillRect(0, 0, w, h);
      c.globalCompositeOperation = 'source-over';
      st.whiteBaked++;
      return cv;
    } catch (e) {
      return null;
    }
  }

  // ---------- 3. 时间无关方向受击弹性姿态 + 接触点锐利火花 / 暴击星芒池 ----------
  var MAX_SPARKS = 64;
  var sparks = new Array(MAX_SPARKS);
  for (var si = 0; si < MAX_SPARKS; si++) {
    sparks[si] = { t: 0, max: 0.1, x: 0, y: 0, dx: 1, dy: 0, crit: 0, col: '#fde047', seed: 0 };
  }
  var sparkN = 0;
  var sparkSeed = 1;

  function spawnSpark(ex, ey, er, dx, dy, isCrit, color) {
    if (!on) return;
    var idx = sparkN < MAX_SPARKS ? sparkN++ : (sparkSeed % MAX_SPARKS);
    var sp = sparks[idx];
    var r = (er || 16) * 0.62;
    sp.x = ex - dx * r;
    sp.y = ey - dy * r - 2;
    sp.dx = dx;
    sp.dy = dy;
    sp.crit = isCrit ? 1 : 0;
    sp.max = isCrit ? 0.12 : 0.085;
    sp.t = sp.max;
    sp.col = isCrit ? '#fbbf24' : (color || '#fde68a');
    sparkSeed = (sparkSeed * 1664525 + 1013904223) >>> 0;
    sp.seed = sparkSeed;
  }

  function onHit(en, srcX, srcY, isCrit, isHeavy) {
    if (!on || !en) return;
    st.hits++;
    if (isCrit) st.crits++;
    var dx = en.x - (srcX || 0);
    var dy = en.y - (srcY || 0);
    var len = Math.hypot(dx, dy);
    if (len > 1e-3) {
      dx /= len;
      dy /= len;
    } else {
      dx = 1;
      dy = 0;
    }
    var basePow = isCrit ? 1.42 : (isHeavy ? 1.24 : 1.0);
    // 高速连射时温和叠加并硬封顶，表现高频硬直震颤而不失真
    var prevPow = (en._hpHitT > 0 && en._hpPow) ? en._hpPow : 0;
    var pow = Math.min(1.52, Math.max(basePow, prevPow * 0.85 + 0.18));

    en._hpDx = dx;
    en._hpDy = dy;
    en._hpPow = pow;
    en._hpHitMax = isCrit ? 0.145 : 0.125;
    en._hpHitT = en._hpHitMax;
    en._hpFlashMax = isCrit ? 0.072 : 0.056;
    en._hpFlashT = en._hpFlashMax;
    en._hpCrit = isCrit ? 1 : 0;
    en._hpTilt = (dx >= 0 ? 1 : -1) * (isCrit ? 0.20 : 0.13);

    spawnSpark(en.x, en.y, en.radius, dx, dy, isCrit, en.color);
  }

  function tick(dt, enemies) {
    if (!on) return;
    if (enemies) {
      for (var i = 0; i < enemies.length; i++) {
        var en = enemies[i];
        if (!en) continue;
        if (en._hpHitT > 0) en._hpHitT = Math.max(0, en._hpHitT - dt);
        if (en._hpFlashT > 0) en._hpFlashT = Math.max(0, en._hpFlashT - dt);
      }
    }
    for (var j = sparkN - 1; j >= 0; j--) {
      var sp = sparks[j];
      sp.t -= dt;
      if (sp.t <= 0) {
        sparkN--;
        if (j < sparkN) {
          var tmp = sparks[j];
          sparks[j] = sparks[sparkN];
          sparks[sparkN] = tmp;
        }
      }
    }
  }

  // 零分配复用对象：2D drawEnemy 与 WebGL PIXI1 共享完全一致的受击弹性形变曲线
  var _pose = { sx: 1, sy: 1, ox: 0, oy: 0, rot: 0, flash: false, flashA: 0, crit: false };
  function enemyHitPose(en) {
    if (!on || !en) return null;
    var ht = en._hpHitT || 0;
    var ft = en._hpFlashT || 0;
    if (!(ht > 0 || ft > 0)) return null;
    var u = ht > 0 ? (1 - ht / (en._hpHitMax || 0.13)) : 1;
    var pow = en._hpPow || 1;
    var dx = en._hpDx || 0;
    var dy = en._hpDy || 0;
    var shift = Math.min(8.5, 5.2 * pow);
    var sq = 0, ox = 0, oy = 0, rot = 0;

    if (u < 0.28) {
      // 冲击压缩段（0~36ms）：急速压扁 + 沿受击方向弹退 + 瞬间微歪头
      var k = Math.sin((u / 0.28) * Math.PI * 0.5);
      sq = Math.min(0.35, 0.24 * pow * k);
      ox = dx * shift * k;
      oy = dy * shift * k;
      rot = (en._hpTilt || 0) * k;
    } else if (u < 1) {
      // 阻尼过冲回弹段（36~140ms）：带轻微反拉弹性回正，Q 弹利落
      var p = (u - 0.28) / 0.72;
      var decay = Math.pow(1 - p, 1.65);
      var wave = Math.cos(p * Math.PI * 1.35);
      sq = Math.max(-0.10, Math.min(0.35, 0.24 * pow * decay * wave));
      var dShift = (1 - p) * (1 - p);
      ox = dx * shift * dShift;
      oy = dy * shift * dShift;
      rot = (en._hpTilt || 0) * decay * wave;
    }

    var sx = 1 + sq;
    var sy = 1 / sx; // 面积守恒果冻形变
    _pose.sx = sx;
    _pose.sy = sy;
    _pose.ox = ox;
    _pose.oy = oy;
    _pose.rot = rot;
    _pose.flash = ft > 0;
    _pose.flashA = ft > 0 ? Math.min(1, ft / (en._hpFlashMax || 0.06)) : 0;
    _pose.crit = !!en._hpCrit;
    return _pose;
  }

  function drawSparks(c, perf1) {
    if (!on || !sparkN || !c) return;
    var a0 = c.globalAlpha;
    var lc0 = c.lineCap;
    c.lineCap = 'round';
    for (var i = 0; i < sparkN; i++) {
      var sp = sparks[i];
      if (perf1 && perf1.vis && !perf1.vis(sp.x, sp.y, 44)) continue;
      var p = 1 - sp.t / sp.max; // 0 -> 1
      var inv = 1 - p;
      var baseA = Math.atan2(sp.dy, sp.dx);
      if (sp.crit) {
        // 暴击：接触点薄金环 + 4 角锐利金白交叉星芒（前 25% 瞬展，后 75% 收尖，不糊怪）
        var ringR = 7 + p * 21;
        c.globalAlpha = inv * 0.72;
        c.strokeStyle = '#fbbf24';
        c.lineWidth = 2.6 * inv + 0.8;
        c.beginPath();
        c.arc(sp.x, sp.y, ringR, 0, Math.PI * 2);
        c.stroke();

        var starScale = p < 0.25 ? (0.45 + (p / 0.25) * 0.55) : (1 - ((p - 0.25) / 0.75) * 0.55);
        var rLong = 24 * starScale;
        var rShort = 15 * starScale;
        var rot0 = baseA + 0.35;
        c.globalAlpha = inv * 0.95;
        c.strokeStyle = '#fbbf24';
        c.lineWidth = 4.4 * inv + 1.0;
        c.beginPath();
        for (var k = 0; k < 4; k++) {
          var ag = rot0 + k * (Math.PI * 0.5);
          var len = (k & 1) ? rShort : rLong;
          c.moveTo(sp.x - Math.cos(ag) * len * 0.35, sp.y - Math.sin(ag) * len * 0.35);
          c.lineTo(sp.x + Math.cos(ag) * len, sp.y + Math.sin(ag) * len);
        }
        c.stroke();

        c.strokeStyle = '#fffbeb';
        c.lineWidth = 2.0 * inv + 0.7;
        c.beginPath();
        for (var k2 = 0; k2 < 4; k2++) {
          var ag2 = rot0 + k2 * (Math.PI * 0.5);
          var len2 = ((k2 & 1) ? rShort : rLong) * 0.78;
          c.moveTo(sp.x - Math.cos(ag2) * len2 * 0.25, sp.y - Math.sin(ag2) * len2 * 0.25);
          c.lineTo(sp.x + Math.cos(ag2) * len2, sp.y + Math.sin(ag2) * len2);
        }
        c.stroke();
      } else {
        // 普通命中：3 条从接触点朝受击/侧向飞溅的锐利短尖刺（极轻快、不挡脸）
        var travel = 4 + p * 11;
        var seg = (12 * inv) + 3;
        var jitter = ((sp.seed & 255) / 255 - 0.5) * 0.35;
        c.globalAlpha = inv * 0.9;
        c.strokeStyle = sp.col;
        c.lineWidth = 2.6 * inv + 0.8;
        c.beginPath();
        for (var m = -1; m <= 1; m++) {
          var a = baseA + m * 0.52 + jitter;
          var cs = Math.cos(a), sn = Math.sin(a);
          c.moveTo(sp.x + cs * travel, sp.y + sn * travel);
          c.lineTo(sp.x + cs * (travel + seg), sp.y + sn * (travel + seg));
        }
        c.stroke();

        c.strokeStyle = '#ffffff';
        c.lineWidth = 1.4 * inv + 0.5;
        c.beginPath();
        for (var m2 = -1; m2 <= 1; m2++) {
          var a2 = baseA + m2 * 0.52 + jitter;
          var cs2 = Math.cos(a2), sn2 = Math.sin(a2);
          c.moveTo(sp.x + cs2 * travel, sp.y + sn2 * travel);
          c.lineTo(sp.x + cs2 * (travel + seg * 0.65), sp.y + sn2 * (travel + seg * 0.65));
        }
        c.stroke();
      }
      st.sparksDrawn++;
    }
    c.lineCap = lc0;
    c.globalAlpha = a0;
  }

  function reset() {
    sparkN = 0;
    lastKillStop = -9;
  }

  // 检查 WebGL 下非顶层怪是否可以彻底跳过 2D drawEnemy 壳子调用
  function canSkipGl2dShell(en, t, read1, animUp) {
    if (!on || !en) return false;
    if (en.kind === 'bomber' && en.aiState === 'fuse') return false;
    if (en.kind === 'charger' && en.aiState === 'windup') return false;
    if ((en.slowTimer || 0) > 0) return false;
    if ((en.s2Aff && en.s2Aff.length) || en.s2ShieldMax || (en.s2Freeze || 0) > 0 || (en.s2Invuln || 0) > 0) return false;
    if (read1 && read1.showHpBar) {
      // 只读预览是否需要画血条（避免重复增加计数器，直接按同条件判断）
      if (en.hp < en.maxHp) return false;
    }
    if (animUp && animUp.enabled && animUp.telegraphWindow && animUp.telegraphWindow(en) > 0) return false;
    st.glShellSkipped++;
    return true;
  }

  var api = {
    VER: 'hp1-20261205',
    on: on,
    st: st,
    PC_2D_MAX_PX: 1.35e6,
    isMobileUa: isMobileUa,
    isDesktopPc: isDesktopPc,
    glPref: function () { return curGlPref; },
    syncGlBtn: syncGlBtn,
    cycleGlPref: cycleGlPref,
    triggerKillHitStop: triggerKillHitStop,
    bakeWhiteSheet: bakeWhiteSheet,
    onHit: onHit,
    tick: tick,
    enemyHitPose: enemyHitPose,
    drawSparks: drawSparks,
    canSkipGl2dShell: canSkipGl2dShell,
    reset: reset
  };

  G.HITPERF = api;
  G.__hitperf = api;
})(window);
