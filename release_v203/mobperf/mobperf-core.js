/* ===== [MOBPERF] 手机端流畅度深度优化核心模块（零依赖外置 JS，?mobperf=0 一键回退） ===== */
(function (G) {
  'use strict';
  var qs = null;
  try { qs = new URLSearchParams(G.location && G.location.search || ''); } catch (e) {}
  function qGet(k) { try { return qs ? qs.get(k) : null; } catch (e) { return null; } }

  var on = qGet('mobperf') !== '0';
  var mobForce = qGet('mob'); // '1' | '0' | null

  function detectMobile() {
    if (mobForce === '1') return true;
    if (mobForce === '0') return false;
    var ua = (G.navigator && G.navigator.userAgent) || '';
    if (/Android|iPhone|iPad|iPod|Mobile|MicroMessenger|HarmonyOS|OpenHarmony/i.test(ua)) return true;
    if (/Macintosh/i.test(ua) && (G.navigator && (G.navigator.maxTouchPoints || 0) > 1)) return true;
    return false;
  }

  var isMob = detectMobile();

  // 移动端物理像素预算（方案 A 推荐值：清晰度肉眼几乎无损，像素量直降 44%~51%）
  var MOBILE_2D_MAX_PX = 7.5e5; // 390x844 -> DPR 1.50 (74万px), 412x915 -> DPR 1.41 (69万px)
  var MOBILE_GL_MAX_PX = 1.0e6; // 390x844 -> DPR 1.74, 412x915 -> DPR 1.63（双层画布省 44% 带宽）

  var st = {
    on: on,
    mobile: isMob,
    mobGlAuto: false,
    dprCap: 0,
    dprUpBlocked: 0,
    lightSkipped: 0,
    atmoSkipped: 0,
    prebakeCount: 0,
    predecodeBatches: 0,
    whiteLazyBaked: 0,
    gridSepFrames: 0,
    snowFreed: 0,
    vibThrottled: 0,
    audioThrottled: 0,
    particleStrokeSkipped: 0,
    rectCacheHits: 0
  };

  function active() { return on && isMob; }

  // ---------- 1. 手机端物理像素预算 & 防乒乓自动 DPR ----------
  function budgetCap(area, rawDpr, glActive) {
    if (!active()) return rawDpr;
    var pxBudget = glActive ? MOBILE_GL_MAX_PX : MOBILE_2D_MAX_PX;
    var b = Math.max(0.9, Math.min(2, Math.sqrt(pxBudget / Math.max(1, area))));
    var cap = Math.min(rawDpr, Math.round(b * 100) / 100);
    st.dprCap = cap;
    return cap;
  }

  function dprSteps(cap) {
    var base = [1.75, 1.5, 1.35, 1.15, 1, 0.9];
    var out = [];
    if (cap > 0.92 && !base.some(function (s) { return Math.abs(s - cap) < 0.03; })) {
      out.push(Math.round(cap * 100) / 100);
    }
    for (var i = 0; i < base.length; i++) {
      if (base[i] <= cap + 0.02) out.push(base[i]);
    }
    if (!out.length) out.push(1);
    return out;
  }

  // 防波间商店误回弹：仅在真实战斗中且敌人数 >= 10 才允许 DPR 回升计时
  function allowDprUp(gObj) {
    if (!active()) return true;
    try {
      if (G.ShopNPC && G.ShopNPC.active) { st.dprUpBlocked++; return false; }
      var n = (gObj && gObj.enemies) ? gObj.enemies.length : 0;
      if (n < 10) { st.dprUpBlocked++; return false; }
    } catch (e) {}
    return true;
  }

  // ---------- 2. 手机端 2D 光照 / 氛围智能节流 ----------
  function skip2dLighting(gObj, qTier) {
    if (!active()) return false;
    if (qTier !== 'high') { st.lightSkipped++; return true; }
    var n = (gObj && gObj.enemies) ? gObj.enemies.length : 0;
    if (n >= 18) { st.lightSkipped++; return true; }
    return false;
  }

  function skip2dAtmo() {
    if (!active()) return false;
    st.atmoSkipped++;
    return true;
  }

  // ---------- 3. 分批限流异步预解码（防开局 234 图同时爆内存/掉帧） ----------
  function predecodeBatched(imgsObj, perf3St) {
    if (!imgsObj) return false;
    if (!active()) return false;
    var keys = Object.keys(imgsObj);
    var todo = [];
    // 高优前缀排在最前（主角/怪物/子弹/掉落/UI 优先，大背景/结算次之）
    var prio = [];
    var rest = [];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      var im = imgsObj[k];
      if (!im || im._p3Dec || !im.src || typeof im.decode !== 'function') continue;
      if (/^(hero_|en_|drop_|bullet_|muzzle_|wpn_)/.test(k)) prio.push(im);
      else rest.push(im);
    }
    todo = prio.concat(rest);
    if (!todo.length) return true;
    var idx = 0;
    var BATCH = 6;
    function pump() {
      var end = Math.min(todo.length, idx + BATCH);
      if (idx >= end) return;
      st.predecodeBatches++;
      var left = end - idx;
      function oneDone() {
        left--;
        if (left <= 0 && idx < todo.length) {
          setTimeout(pump, 36);
        }
      }
      for (; idx < end; idx++) {
        var img = todo[idx];
        img._p3Dec = 1;
        try {
          img.decode().then(function () {
            if (perf3St) perf3St.predecoded++;
            oneDone();
          }, oneDone);
        } catch (e) {
          oneDone();
        }
      }
    }
    pump();
    return true;
  }

  // ---------- 4. 错峰懒烘焙怪物纯白剪影（消除多张同时烘焙单帧尖刺） ----------
  var whiteQueue = [];
  var whiteTimer = 0;
  function enqueueWhiteBake(rec, bakeFn) {
    if (!rec || !rec.img || typeof bakeFn !== 'function') return;
    if (!active()) {
      rec.whiteImg = bakeFn(rec.img);
      return;
    }
    if (rec._mbQueued || rec.whiteImg) return;
    rec._mbQueued = 1;
    whiteQueue.push([rec, bakeFn]);
    if (!whiteTimer) {
      whiteTimer = setTimeout(drainWhiteQueue, 80);
    }
  }
  function drainWhiteQueue() {
    whiteTimer = 0;
    if (!whiteQueue.length) return;
    var pair = whiteQueue.shift();
    var rec = pair[0], bakeFn = pair[1];
    if (rec && rec.img && !rec.whiteImg) {
      rec.whiteImg = bakeFn(rec.img);
      st.whiteLazyBaked++;
    }
    if (whiteQueue.length) {
      whiteTimer = setTimeout(drainWhiteQueue, 48);
    }
  }
  function ensureWhiteNow(rec, bakeFn) {
    if (!rec || !rec.img) return null;
    if (!rec.whiteImg && typeof bakeFn === 'function') {
      rec.whiteImg = bakeFn(rec.img);
      st.whiteLazyBaked++;
    }
    return rec.whiteImg;
  }

  // ---------- 5. 波间空闲预烘焙下一阶段场景地表 ----------
  function scheduleIdle(fn, delayMs) {
    if (!on || typeof fn !== 'function') return;
    var run = function () {
      try { fn(); st.prebakeCount++; } catch (e) {}
    };
    if (typeof G.requestIdleCallback === 'function') {
      try { G.requestIdleCallback(run, { timeout: (delayMs || 300) + 400 }); return; } catch (e) {}
    }
    setTimeout(run, delayMs || 220);
  }

  // ---------- 6. 零分配 O(N) 空间哈希网格软分离（不消耗 RNG，完全等价邻域推力） ----------
  var GRID_CELL = 96; // [AUDITFIX] 覆盖半径 <=50px 的 Boss
  var GRID_HALF = 768; // 覆盖 [-768, +768] > HALF_ARENA(680)
  var GRID_COLS = 16;  // 1536 / 96
  var GRID_SIZE = GRID_COLS * GRID_COLS; // 256
  var gridHead = new Int32Array(GRID_SIZE);
  var gridNext = new Int32Array(512);
  var gridCellX = new Int16Array(512);
  var gridCellY = new Int16Array(512);

  function separateEnemies(enemies, pushK, dt, halfArena) {
    var n = enemies ? enemies.length : 0;
    if (!on || n < 24) return false;
    if (typeof G.AUDITFIX !== 'undefined' && G.AUDITFIX.on) {
      var ok = G.AUDITFIX.separateEnemies(enemies, pushK, dt, halfArena || 680);
      if (ok) st.gridSepFrames++;
      return ok;
    }
    if (n > gridNext.length) {
      var cap = Math.max(n + 64, gridNext.length * 2);
      gridNext = new Int32Array(cap);
      gridCellX = new Int16Array(cap);
      gridCellY = new Int16Array(cap);
    }
    gridHead.fill(-1);
    for (var i = 0; i < n; i++) {
      var e = enemies[i];
      var cx = Math.floor((e.x + GRID_HALF) / GRID_CELL);
      var cy = Math.floor((e.y + GRID_HALF) / GRID_CELL);
      if (cx < 0) cx = 0; else if (cx >= GRID_COLS) cx = GRID_COLS - 1;
      if (cy < 0) cy = 0; else if (cy >= GRID_COLS) cy = GRID_COLS - 1;
      gridCellX[i] = cx;
      gridCellY[i] = cy;
      var h = cy * GRID_COLS + cx;
      gridNext[i] = gridHead[h];
      gridHead[h] = i;
    }
    for (var idx = 0; idx < n; idx++) {
      var en = enemies[idx];
      var gx = gridCellX[idx], gy = gridCellY[idx];
      var x0 = gx > 0 ? gx - 1 : 0, x1 = gx < GRID_COLS - 1 ? gx + 1 : GRID_COLS - 1;
      var y0 = gy > 0 ? gy - 1 : 0, y1 = gy < GRID_COLS - 1 ? gy + 1 : GRID_COLS - 1;
      for (var ny = y0; ny <= y1; ny++) {
        var row = ny * GRID_COLS;
        for (var nx = x0; nx <= x1; nx++) {
          var j = gridHead[row + nx];
          while (j !== -1) {
            if (j < idx) {
              var o = enemies[j];
              var sx = en.x - o.x, sy = en.y - o.y;
              var minD = en.radius + o.radius;
              var d2 = sx * sx + sy * sy;
              if (d2 > 0.01 && d2 < minD * minD) {
                var d = Math.sqrt(d2);
                var push = (minD - d) * pushK;
                var ux = sx / d, uy = sy / d;
                en.x += ux * push; en.y += uy * push;
                o.x -= ux * push; o.y -= uy * push;
              }
            }
            j = gridNext[j];
          }
        }
      }
    }
    st.gridSepFrames++;
    return true;
  }

  // ---------- 7. 震动 120ms 节流 + 手机音频全局 12 声道并发上限 ----------
  var lastVibAt = 0;
  function canVibrate() {
    if (!active()) return true;
    var now = G.performance ? G.performance.now() : Date.now();
    if (now - lastVibAt < 120) {
      st.vibThrottled++;
      return false;
    }
    lastVibAt = now;
    return true;
  }

  var CRIT_SFX = { // [AUDITFIX] 对齐真实 PotatoAudio 事件名
    hurt: 1, level_up: 1, levelup: 1, chest_open: 1, chest_drop: 1, crate: 1, chest: 1,
    boss_death: 1, elite_death: 1, boss: 1, merge: 1, dash: 1, pickup_heal: 1,
    altar_slot: 1, altar_charge: 1, wrath: 1, tick: 1, victory: 1, gameover: 1,
    wave_clear: 1, buy: 1, unlock: 1, ui_click: 1, coin: 1
  };
  var MAX_MOBILE_VOICES = 12;
  function audioCanPlay(id, voicesMap, currentTime, force) {
    if (!active() || force || CRIT_SFX[id] || !voicesMap) return true;
    var total = 0;
    for (var k in voicesMap) {
      var arr = voicesMap[k];
      if (!arr) continue;
      for (var i = arr.length - 1; i >= 0; i--) {
        if (arr[i].end > currentTime) total++;
      }
    }
    if (total >= MAX_MOBILE_VOICES) {
      st.audioThrottled++;
      return false;
    }
    return true;
  }

  // ---------- 8. 缓存 Canvas BoundingRect（零 pointerdown 强制同步重排） ----------
  var cachedRect = null;
  var cachedRectAt = 0;
  function getCanvasRect(cv) {
    if (!cv) return { left: 0, top: 0, width: G.innerWidth || 390, height: G.innerHeight || 844 };
    var now = G.performance ? G.performance.now() : Date.now();
    if (on && cachedRect && (now - cachedRectAt) < 1500) {
      st.rectCacheHits++;
      return cachedRect;
    }
    cachedRect = cv.getBoundingClientRect();
    cachedRectAt = now;
    return cachedRect;
  }
  function invalidateRect() { cachedRect = null; cachedRectAt = 0; }
  try {
    G.addEventListener('resize', invalidateRect, { passive: true });
    G.addEventListener('orientationchange', invalidateRect, { passive: true });
  } catch (e) {}

  // ---------- 9. 战斗中释放大厅冬季雪花画布显存 ----------
  function freeSnowCanvas(cv) {
    if (!active() || !cv) return;
    if (cv.width > 0 || cv.height > 0) {
      cv.width = 0;
      cv.height = 0;
      st.snowFreed++;
    }
  }

  var api = {
    VER: 'mobperf-20261205',
    on: on,
    st: st,
    MOBILE_2D_MAX_PX: MOBILE_2D_MAX_PX,
    MOBILE_GL_MAX_PX: MOBILE_GL_MAX_PX,
    isMobile: function () { return isMob; },
    active: active,
    budgetCap: budgetCap,
    dprSteps: dprSteps,
    allowDprUp: allowDprUp,
    skip2dLighting: skip2dLighting,
    skip2dAtmo: skip2dAtmo,
    predecodeBatched: predecodeBatched,
    enqueueWhiteBake: enqueueWhiteBake,
    ensureWhiteNow: ensureWhiteNow,
    scheduleIdle: scheduleIdle,
    separateEnemies: separateEnemies,
    canVibrate: canVibrate,
    audioCanPlay: audioCanPlay,
    getCanvasRect: getCanvasRect,
    invalidateRect: invalidateRect,
    freeSnowCanvas: freeSnowCanvas
  };

  G.MOBPERF = api;
  try { G.__mobperf = api; } catch (e) {}
})(window);
