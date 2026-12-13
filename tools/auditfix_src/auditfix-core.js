/* [AUDITFIX] v2.0.3 全栈审计核心辅助模块（?auditfix=0 一键回退）
 * 提供：O(N) 96px 空间哈希网格查询/索敌/防穿墙软分离、高速子弹点-线段 CCD、
 * 掉落软上限无损合并、高频对象池扩充、联机快照优先级精选与背压节流、
 * 联机 HUD 固定 DOM 脏检查、安全存储读写、通用防 NaN/移速下限工具。
 */
(function (G) {
  'use strict';

  var qs = null;
  try { qs = new URLSearchParams(G.location ? G.location.search : ''); } catch (e) {}
  var on = !(qs && qs.get('auditfix') === '0');

  var st = {
    on: on,
    ver: 'v2.0.3-auditfix',
    gridBuilds: 0,
    gridQueries: 0,
    ccdHits: 0,
    dropsMerged: 0,
    snapBroadcasts: 0,
    snapDropped: 0,
    snapThrottled: 0,
    coopHudSkipped: 0,
    coopHudWrites: 0,
    poolBulletReuse: 0,
    poolBulletAlloc: 0,
    effCacheHits: 0,
    effCacheMiss: 0
  };

  // ---------- 1. 安全存储与极值保护 ----------
  function safeGet(k, defVal) {
    try {
      var v = G.localStorage && G.localStorage.getItem(k);
      return v == null ? defVal : v;
    } catch (e) {
      return defVal;
    }
  }
  function safeSet(k, v) {
    try { if (G.localStorage) G.localStorage.setItem(k, String(v)); } catch (e) {}
  }
  function speedMult(speedPct) {
    var v = 1 + (Number(speedPct) || 0) / 100;
    return v < 0.3 ? 0.3 : v;
  }
  function clampVal(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }
  function dampFactor(base60, dt) {
    return Math.pow(base60, Math.max(0, dt || 0) * 60);
  }
  function freeCanvas(cv) {
    if (!cv) return;
    try { cv.width = 0; cv.height = 0; } catch (e) {}
  }

  // ---------- 2. 96px 空间哈希敌群网格（覆盖半径 <=50px 的 Boss，零 GC 复用缓冲） ----------
  var CELL = 96;
  var HALF = 768;       // 覆盖 [-768, +768] > HALF_ARENA(680)
  var COLS = 16;        // 1536 / 96
  var GSIZE = COLS * COLS; // 256
  var gHead = new Int32Array(GSIZE);
  var gNext = new Int32Array(512);
  var gCx = new Int16Array(512);
  var gCy = new Int16Array(512);
  var gCount = 0;
  var gBuiltRef = null;
  var gBuiltLen = -1;
  var gBuiltStamp = -1;
  var gStamp = 0;
  var QUERY_BUF = new Int32Array(512);
  var S2_BUF = new Int32Array(512);
  var SPLASH_BUF = new Int32Array(512);

  function ensureCap(n) {
    if (n <= gNext.length) return;
    var cap = Math.max(n + 64, gNext.length * 2);
    gNext = new Int32Array(cap);
    gCx = new Int16Array(cap);
    gCy = new Int16Array(cap);
  }

  function buildEnemyGrid(enemies) {
    gStamp++;
    if (!enemies || !enemies.length) {
      gCount = 0;
      gBuiltRef = enemies || null;
      gBuiltLen = 0;
      gBuiltStamp = gStamp;
      return 0;
    }
    var n = enemies.length;
    ensureCap(n);
    gHead.fill(-1);
    for (var i = 0; i < n; i++) {
      var e = enemies[i];
      if (!e || e.dead) { gCx[i] = -1; gCy[i] = -1; gNext[i] = -1; continue; }
      var cx = ((e.x + HALF) / CELL) | 0;
      var cy = ((e.y + HALF) / CELL) | 0;
      if (cx < 0) cx = 0; else if (cx >= COLS) cx = COLS - 1;
      if (cy < 0) cy = 0; else if (cy >= COLS) cy = COLS - 1;
      gCx[i] = cx;
      gCy[i] = cy;
      var h = cy * COLS + cx;
      gNext[i] = gHead[h];
      gHead[h] = i;
    }
    gCount = n;
    gBuiltRef = enemies;
    gBuiltLen = n;
    gBuiltStamp = gStamp;
    st.gridBuilds++;
    return n;
  }

  function ensureGrid(enemies) {
    if (!enemies || !enemies.length) return 0;
    if (gBuiltRef !== enemies || gBuiltLen !== enemies.length) {
      return buildEnemyGrid(enemies);
    }
    return gCount;
  }

  // 查询以 (x,y) 为中心、半宽 radius + 54(最大 Boss 半径余量) 的所有存活敌人下标，写入 outBuf
  function queryEnemies(enemies, x, y, radius, outBuf) {
    var buf = outBuf || QUERY_BUF;
    var n = ensureGrid(enemies);
    if (!n) return 0;
    st.gridQueries++;
    var pad = (radius || 0) + 56;
    var x0 = (((x - pad) + HALF) / CELL) | 0;
    var x1 = (((x + pad) + HALF) / CELL) | 0;
    var y0 = (((y - pad) + HALF) / CELL) | 0;
    var y1 = (((y + pad) + HALF) / CELL) | 0;
    if (x0 < 0) x0 = 0; else if (x0 >= COLS) x0 = COLS - 1;
    if (x1 < 0) x1 = 0; else if (x1 >= COLS) x1 = COLS - 1;
    if (y0 < 0) y0 = 0; else if (y0 >= COLS) y0 = COLS - 1;
    if (y1 < 0) y1 = 0; else if (y1 >= COLS) y1 = COLS - 1;
    var cnt = 0, cap = buf.length;
    for (var gy = y0; gy <= y1; gy++) {
      var row = gy * COLS;
      for (var gx = x0; gx <= x1; gx++) {
        var idx = gHead[row + gx];
        while (idx !== -1) {
          var en = enemies[idx];
          if (en && !en.dead) {
            if (cnt < cap) buf[cnt++] = idx;
          }
          idx = gNext[idx];
        }
      }
    }
    return cnt;
  }

  // 查询射程内最近敌人（支持含敌方半径补偿 COMBAT-09；采用平方距离）
  function findNearestEnemy(enemies, x, y, maxRange, includeRadius) {
    var n = ensureGrid(enemies);
    if (!n) return null;
    st.gridQueries++;
    var best = null;
    var bestScore2 = maxRange * maxRange;
    var pad = maxRange + (includeRadius ? 56 : 0);
    var x0 = (((x - pad) + HALF) / CELL) | 0;
    var x1 = (((x + pad) + HALF) / CELL) | 0;
    var y0 = (((y - pad) + HALF) / CELL) | 0;
    var y1 = (((y + pad) + HALF) / CELL) | 0;
    if (x0 < 0) x0 = 0; else if (x0 >= COLS) x0 = COLS - 1;
    if (x1 < 0) x1 = 0; else if (x1 >= COLS) x1 = COLS - 1;
    if (y0 < 0) y0 = 0; else if (y0 >= COLS) y0 = COLS - 1;
    if (y1 < 0) y1 = 0; else if (y1 >= COLS) y1 = COLS - 1;
    for (var gy = y0; gy <= y1; gy++) {
      var row = gy * COLS;
      for (var gx = x0; gx <= x1; gx++) {
        var idx = gHead[row + gx];
        while (idx !== -1) {
          var en = enemies[idx];
          if (en && !en.dead) {
            var dx = en.x - x, dy = en.y - y;
            var d2 = dx * dx + dy * dy;
            var lim = includeRadius ? (maxRange + (en.radius || 0)) : maxRange;
            if (d2 <= lim * lim) {
              var score2 = includeRadius ? Math.max(0, Math.sqrt(d2) - (en.radius || 0)) : d2;
              if (includeRadius) score2 = score2 * score2;
              if (score2 < bestScore2 || (best === null && d2 <= lim * lim)) {
                bestScore2 = score2;
                best = en;
              }
            }
          }
          idx = gNext[idx];
        }
      }
    }
    return best;
  }

  // 帧率无关指数软分离 + 边界回夹（PHYS-06）
  function separateEnemies(enemies, pushK, dt, halfArena) {
    var n = enemies ? enemies.length : 0;
    if (n < 2) return false;
    var lim = halfArena || 680;
    var kBase = Math.min(0.45, pushK || 0.35);
    var kDt = 1 - Math.pow(1 - kBase, Math.max(0.004, dt || 0.0167) * 60);
    buildEnemyGrid(enemies);
    for (var i = 0; i < n; i++) {
      var en = enemies[i];
      if (!en || en.dead) continue;
      var gx = gCx[i], gy = gCy[i];
      if (gx < 0) continue;
      var x0 = gx > 0 ? gx - 1 : 0, x1 = gx < COLS - 1 ? gx + 1 : COLS - 1;
      var y0 = gy > 0 ? gy - 1 : 0, y1 = gy < COLS - 1 ? gy + 1 : COLS - 1;
      for (var ny = y0; ny <= y1; ny++) {
        var row = ny * COLS;
        for (var nx = x0; nx <= x1; nx++) {
          var j = gHead[row + nx];
          while (j !== -1) {
            if (j < i) {
              var o = enemies[j];
              if (o && !o.dead) {
                var sx = en.x - o.x, sy = en.y - o.y;
                var minD = (en.radius || 16) + (o.radius || 16);
                var d2 = sx * sx + sy * sy;
                if (d2 > 0.01 && d2 < minD * minD) {
                  var d = Math.sqrt(d2);
                  var push = (minD - d) * kDt;
                  var ux = sx / d, uy = sy / d;
                  en.x += ux * push; en.y += uy * push;
                  o.x -= ux * push; o.y -= uy * push;
                }
              }
            }
            j = gNext[j];
          }
        }
      }
    }
    for (var m = 0; m < n; m++) {
      var e2 = enemies[m];
      if (!e2 || e2.dead) continue;
      var r = e2.radius || 16;
      var bound = lim - r;
      if (e2.x < -bound) e2.x = -bound; else if (e2.x > bound) e2.x = bound;
      if (e2.y < -bound) e2.y = -bound; else if (e2.y > bound) e2.y = bound;
    }
    return true;
  }

  // ---------- 3. 高速子弹点-线段 CCD 碰撞（PHYS-08） ----------
  function segCircleHit(ax, ay, bx, by, cx, cy, r) {
    var abx = bx - ax, aby = by - ay;
    var len2 = abx * abx + aby * aby;
    var r2 = r * r;
    if (len2 <= 1e-4) {
      var dx0 = cx - bx, dy0 = cy - by;
      return dx0 * dx0 + dy0 * dy0 < r2;
    }
    var t = ((cx - ax) * abx + (cy - ay) * aby) / len2;
    if (t < 0) t = 0; else if (t > 1) t = 1;
    var px = ax + abx * t - cx;
    var py = ay + aby * t - cy;
    var hit = (px * px + py * py) < r2;
    if (hit && t < 0.999) st.ccdHits++;
    return hit;
  }

  // 零分配穿透命中判断（pierce<=0 时无需 new Set）
  function bulletHasHit(b, target) {
    if (b.hitSet) return b.hitSet.has(target);
    return b._hit1 === target || b._hit2 === target;
  }
  function bulletMarkHit(b, target) {
    if (b.hitSet) { b.hitSet.add(target); return; }
    if (!b._hit1) { b._hit1 = target; return; }
    if (!b._hit2) { b._hit2 = target; return; }
    b.hitSet = new Set([b._hit1, b._hit2, target]);
  }

  // ---------- 4. 刷怪全队安全距离校验与贴墙翻向（COMBAT-03） ----------
  function safeSpawnPos(gameObj, halfArena, fx, fy, minDist, randFn) {
    var lim = (halfArena || 680) - 70;
    var md = minDist || 210;
    var md2 = md * md;
    var actors = [];
    if (gameObj && gameObj.player && gameObj.player.hp > 0) actors.push(gameObj.player);
    var als = (gameObj && gameObj.allies) || [];
    for (var i = 0; i < als.length; i++) {
      if (als[i] && !als[i].dead && als[i].hp > 0) actors.push(als[i]);
    }
    function okPos(px, py) {
      for (var k = 0; k < actors.length; k++) {
        var dx = px - actors[k].x, dy = py - actors[k].y;
        if (dx * dx + dy * dy < md2) return false;
      }
      return true;
    }
    if (fx !== undefined && fy !== undefined) {
      var sx = clampVal(fx, -lim, lim), sy = clampVal(fy, -lim, lim);
      if (okPos(sx, sy)) return { x: sx, y: sy };
      // 贴墙夹紧导致离玩家过近时，尝试向空旷一侧翻转或按角度偏移到安全距离外
      for (var a = 0; a < 8; a++) {
        var ang = a * (Math.PI / 4);
        var tx = clampVal(sx + Math.cos(ang) * md, -lim, lim);
        var ty = clampVal(sy + Math.sin(ang) * md, -lim, lim);
        if (okPos(tx, ty)) return { x: tx, y: ty };
      }
      var rx = clampVal(-sx, -lim, lim), ry = clampVal(-sy, -lim, lim);
      if (okPos(rx, ry)) return { x: rx, y: ry };
      return { x: sx, y: sy };
    }
    var rnd = randFn || Math.random;
    var bx = 0, by = 0, bestMin2 = -1;
    for (var tries = 0; tries < 12; tries++) {
      var cx = -lim + rnd() * (lim * 2);
      var cy = -lim + rnd() * (lim * 2);
      if (okPos(cx, cy)) return { x: cx, y: cy };
      var curMin2 = 1e12;
      for (var j = 0; j < actors.length; j++) {
        var ddx = cx - actors[j].x, ddy = cy - actors[j].y;
        var dd2 = ddx * ddx + ddy * ddy;
        if (dd2 < curMin2) curMin2 = dd2;
      }
      if (curMin2 > bestMin2) { bestMin2 = curMin2; bx = cx; by = cy; }
    }
    return { x: bx, y: by };
  }

  // ---------- 5. 掉落物软上限 180 无损合并（PERF-08） ----------
  function pushDrop(drops, item, softCap) {
    if (!drops || !item) return;
    var cap = softCap || 180;
    if (on && item.kind === 'mat' && drops.length >= cap) {
      var target = null, bestD2 = 1e12;
      for (var i = 0; i < drops.length; i++) {
        var d = drops[i];
        if (!d || d.kind !== 'mat' || d.magnet || d.cb1Pull) continue;
        var dx = d.x - item.x, dy = d.y - item.y;
        var d2 = dx * dx + dy * dy;
        if (d2 < bestD2) { bestD2 = d2; target = d; if (d2 < 3600) break; }
      }
      if (target) {
        target.val = (target.val || 0) + (item.val || 0);
        target.xp = (target.xp || 0) + (item.xp || 0);
        st.dropsMerged++;
        return;
      }
    }
    drops.push(item);
  }

  // ---------- 6. 高频对象池（子弹，HPERF-05） ----------
  var POOLS = { bullets: [] };
  var CAP = { bullets: 160 };
  function recycle(poolName, obj) {
    if (!on || !obj) return;
    var p = POOLS[poolName];
    if (!p || p.length >= CAP[poolName]) return;
    if (poolName === 'bullets') {
      obj.hitSet = null; obj._hit1 = null; obj._hit2 = null;
      obj.own = null; obj.s2Evo = null; obj._s2Refracted = false; obj._s2Clustered = false;
      obj.s2Bounce = 0; obj.s2Bounced = false; obj.cb1Turret = false; obj.isLaser = false;
      obj.splashRadius = 0; obj.slowDur = 0;
    }
    p.push(obj);
  }
  function swapPopPool(arr, i, poolName) {
    if (!arr || i < 0 || i >= arr.length) return;
    var dead = arr[i];
    var last = arr.length - 1;
    if (i !== last) arr[i] = arr[last];
    arr.length = last;
    if (poolName) recycle(poolName, dead);
  }
  function allocBullet(cfg) {
    var o = (on && POOLS.bullets.length) ? POOLS.bullets.pop() : null;
    if (o) st.poolBulletReuse++; else { o = {}; st.poolBulletAlloc++; }
    o.x = cfg.x; o.y = cfg.y; o.vx = cfg.vx; o.vy = cfg.vy;
    o.dmg = cfg.dmg; o.crit = cfg.crit; o.critMult = cfg.critMult;
    o.pierce = cfg.pierce || 0; o.own = cfg.own || null;
    o.life = cfg.life; o.radius = cfg.radius; o.color = cfg.color;
    o.isLaser = !!cfg.isLaser; o.wid = cfg.wid || '';
    o.splashRadius = cfg.splashRadius || 0; o.slowDur = cfg.slowDur || 0;
    o.tier = cfg.tier || 1; o.cb1Turret = !!cfg.cb1Turret;
    o.s2Evo = null; o._s2Refracted = false; o._s2Clustered = false;
    o.s2Bounce = cfg.s2Bounce || 0; o.s2Bounced = !!cfg.s2Bounced;
    o._hit1 = cfg._hit1 || null; o._hit2 = null;
    o.hitSet = (o.pierce > 0 && !on) ? new Set() : null;
    return o;
  }

  // ---------- 7. 联机快照优先级精选 + 可选红叉/Boss 血条 + 背压控制（COOP-06/07/COMBAT-03） ----------
  function minDist2ToPlayers(x, y, players) {
    var best = 1e12;
    for (var i = 0; i < players.length; i++) {
      var p = players[i];
      var dx = x - p.x, dy = y - p.y;
      var d2 = dx * dx + dy * dy;
      if (d2 < best) best = d2;
    }
    return best;
  }

  function selectSnapEnemies(enemies, players, cap) {
    var n = enemies ? enemies.length : 0;
    var limit = cap || 55;
    if (n <= limit) return enemies || [];
    var pri = [], rest = [];
    for (var i = 0; i < n; i++) {
      var e = enemies[i];
      if (!e || e.dead) continue;
      if (e.boss || e.elite) pri.push(e);
      else rest.push({ e: e, d2: minDist2ToPlayers(e.x, e.y, players) });
    }
    if (pri.length >= limit) return pri.slice(0, limit);
    rest.sort(function (a, b) { return a.d2 - b.d2; });
    var need = limit - pri.length;
    for (var j = 0; j < need && j < rest.length; j++) pri.push(rest[j].e);
    return pri;
  }

  function selectSnapEnemyBullets(ebs, players, cap) {
    var n = ebs ? ebs.length : 0;
    var limit = cap || 36;
    if (n <= limit) return ebs || [];
    var arr = new Array(n);
    for (var i = 0; i < n; i++) arr[i] = { b: ebs[i], d2: minDist2ToPlayers(ebs[i].x, ebs[i].y, players) };
    arr.sort(function (a, b) { return a.d2 - b.d2; });
    var out = new Array(limit);
    for (var j = 0; j < limit; j++) out[j] = arr[j].b;
    return out;
  }

  function selectSnapDrops(drops, cap) {
    var n = drops ? drops.length : 0;
    var limit = cap || 65;
    if (n <= limit) return drops || [];
    var out = [], mats = [];
    for (var i = 0; i < n; i++) {
      var d = drops[i];
      if (!d) continue;
      if (d.kind === 'crate' || d.kind === 'fruit') out.push(d);
      else mats.push(d);
    }
    if (out.length >= limit) return out.slice(0, limit);
    var need = limit - out.length;
    var start = Math.max(0, mats.length - need);
    for (var j = start; j < mats.length; j++) out.push(mats[j]);
    return out;
  }

  function buildBossBarSnap(enemies) {
    if (!enemies) return undefined;
    for (var i = 0; i < enemies.length; i++) {
      var e = enemies[i];
      if (e && !e.dead && e.boss) {
        return [e.kind, Math.max(0, Math.ceil(e.hp)), Math.max(1, Math.ceil(e.maxHp)), e.bossName || '外星母体', e.s2Phase || 1];
      }
    }
    return undefined;
  }

  function buildSpawnsSnap(spawns) {
    if (!spawns || !spawns.length) return undefined;
    var n = Math.min(24, spawns.length);
    var out = new Array(n);
    for (var i = 0; i < n; i++) {
      var s = spawns[i];
      out[i] = [Math.round(s.x), Math.round(s.y), Math.round(Math.max(0, s.timer) * 10), Math.round((s.maxTimer || 0.85) * 10), s.kind || 'chaser'];
    }
    return out;
  }

  // ---------- 8. 联机 HUD 固定 DOM 脏检查（HPERF-10，彻底消除 10Hz innerHTML 重建） ----------
  var coopHudCache = {
    waveTitle: '', waveSec: -1, urgent: false, nCls: '',
    slots: [null, null, null, null]
  };
  function resetCoopHudCache() {
    coopHudCache.waveTitle = ''; coopHudCache.waveSec = -1; coopHudCache.urgent = false; coopHudCache.nCls = '';
    for (var i = 0; i < 4; i++) coopHudCache.slots[i] = null;
  }
  function renderCoopHudFast(list, colors, waveTitle, waveSec, shieldTagFn, crystalHtml) {
    var titleEl = document.getElementById('coopWaveTitle');
    var ct = document.getElementById('coopWaveTimer');
    if (titleEl && coopHudCache.waveTitle !== waveTitle) { titleEl.textContent = waveTitle; coopHudCache.waveTitle = waveTitle; st.coopHudWrites++; }
    if (ct && coopHudCache.waveSec !== waveSec) {
      ct.textContent = waveSec; coopHudCache.waveSec = waveSec;
      var urg = waveSec <= 5;
      if (coopHudCache.urgent !== urg) { ct.classList.toggle('urgent', urg); coopHudCache.urgent = urg; }
      st.coopHudWrites++;
    }
    var hudRoot = document.getElementById('coopHud');
    var nCls = 'coop-n' + Math.max(1, Math.min(4, list.length));
    if (hudRoot && coopHudCache.nCls !== nCls) {
      hudRoot.classList.remove('coop-n1', 'coop-n2', 'coop-n3', 'coop-n4');
      hudRoot.classList.add(nCls);
      coopHudCache.nCls = nCls;
      st.coopHudWrites++;
    }
    for (var i = 0; i < 4; i++) {
      var box = document.getElementById('coopP' + (i + 1));
      if (!box) continue;
      var pl = list[i];
      var c = coopHudCache.slots[i];
      if (!pl) {
        if (!c || c.active) {
          box.classList.remove('active', 'is-dead');
          if (c) c.active = false;
          st.coopHudWrites++;
        } else st.coopHudSkipped++;
        continue;
      }
      var sIdx = (pl.slot != null && pl.slot >= 0 && pl.slot < colors.length) ? pl.slot : i;
      var sCol = colors[sIdx] || colors[i] || '#ffffff';
      var pTag = 'P' + (sIdx + 1);
      if (!c || !c.built || !c.nameEl || !c.nameEl.isConnected) {
        box.innerHTML =
          '<div class="coop-head">' +
            '<span class="coop-name" style="color:' + sCol + ';">' +
              '<span class="coop-pname">' + pTag + '</span>' +
              '<span class="coop-fullname"></span>' +
              '<span class="coop-dead-tag"></span>' +
            '</span>' +
            '<span class="coop-hp-num"></span>' +
            '<span class="coop-mat" style="color:' + sCol + ';">' + crystalHtml + ' <span class="coop-mat-v">0</span></span>' +
          '</div>' +
          '<div class="coop-bars">' +
            '<div class="bar-wrap coop-hp" style="height:15px;margin-bottom:4px;">' +
              '<div class="bar-fill hp-fill" style="width:100%;"></div>' +
              '<div class="bar-label coop-hp-bar-lbl" style="font-size:10px;"></div>' +
            '</div>' +
            '<div class="bar-wrap coop-xp" style="height:12px;">' +
              '<div class="bar-fill xp-fill" style="width:0%;"></div>' +
              '<div class="bar-label coop-xp-bar-lbl" style="font-size:9px;">LV.1</div>' +
            '</div>' +
          '</div>';
        c = coopHudCache.slots[i] = {
          built: true, active: false, dead: false, slotIdx: sIdx,
          fullName: '', hpTxt: '', hpBarTxt: '', matTxt: '', lvTxt: '', hpW: '', xpW: '',
          headNameWrap: box.querySelector('.coop-name'),
          pNameEl: box.querySelector('.coop-pname'),
          matWrapEl: box.querySelector('.coop-mat'),
          nameEl: box.querySelector('.coop-fullname'),
          deadEl: box.querySelector('.coop-dead-tag'),
          hpNumEl: box.querySelector('.coop-hp-num'),
          matValEl: box.querySelector('.coop-mat-v'),
          hpFillEl: box.querySelector('.hp-fill'),
          hpLblEl: box.querySelector('.coop-hp-bar-lbl'),
          xpFillEl: box.querySelector('.xp-fill'),
          xpLblEl: box.querySelector('.coop-xp-bar-lbl')
        };
        st.coopHudWrites++;
      }
      var wrote = false;
      if (!c.active) { box.classList.add('active'); c.active = true; wrote = true; }
      if (c.slotIdx !== sIdx) {
        c.slotIdx = sIdx;
        if (c.headNameWrap) c.headNameWrap.style.color = sCol;
        if (c.matWrapEl) c.matWrapEl.style.color = sCol;
        if (c.pNameEl) c.pNameEl.textContent = pTag;
        wrote = true;
      }
      var dead = !!pl.dead;
      if (c.dead !== dead) { box.classList.toggle('is-dead', dead); c.deadEl.textContent = dead ? '阵亡' : ''; c.dead = dead; wrote = true; }
      var fn = pl.name || pTag;
      if (c.fullName !== fn) { c.nameEl.textContent = fn; c.fullName = fn; wrote = true; }
      var hpCeil = Math.ceil(pl.hp || 0), maxHp = Math.max(1, pl.maxHp || 1);
      var hpPct = clampVal((pl.hp / maxHp) * 100, 0, 100);
      var xpPct = clampVal(((pl.xp || 0) / Math.max(1, pl.xpNeeded || 16)) * 100, 0, 100);
      var hpTxt = hpCeil + '/' + maxHp + (shieldTagFn ? shieldTagFn(pl.slot) : '');
      var hpBarTxt = hpCeil + ' / ' + maxHp;
      var matTxt = String(pl.materials || 0);
      var lvTxt = 'LV.' + (pl.level || 1);
      var hpW = hpPct.toFixed(1) + '%';
      var xpW = xpPct.toFixed(1) + '%';
      if (c.hpTxt !== hpTxt) { c.hpNumEl.textContent = hpTxt; c.hpTxt = hpTxt; wrote = true; }
      if (c.hpBarTxt !== hpBarTxt) { c.hpLblEl.textContent = hpBarTxt; c.hpBarTxt = hpBarTxt; wrote = true; }
      if (c.matTxt !== matTxt) { c.matValEl.textContent = matTxt; c.matTxt = matTxt; wrote = true; }
      if (c.lvTxt !== lvTxt) { c.xpLblEl.textContent = lvTxt; c.lvTxt = lvTxt; wrote = true; }
      if (c.hpW !== hpW) { c.hpFillEl.style.width = hpW; c.hpW = hpW; wrote = true; }
      if (c.xpW !== xpW) { c.xpFillEl.style.width = xpW; c.xpW = xpW; wrote = true; }
      if (wrote) st.coopHudWrites++; else st.coopHudSkipped++;
    }
  }

  // ---------- 9. 椭圆判定（ShopNPC 商人圈与复活祈祷圈，PHYS-14） ----------
  function inEllipse(px, py, cx, cy, rx, ry) {
    var dx = (px - cx) / (rx || 1);
    var dy = (py - cy) / (ry || 1);
    return (dx * dx + dy * dy) <= 1;
  }

  var api = {
    on: on,
    st: st,
    QUERY_BUF: QUERY_BUF,
    S2_BUF: S2_BUF,
    SPLASH_BUF: SPLASH_BUF,
    safeGet: safeGet,
    safeSet: safeSet,
    speedMult: speedMult,
    clampVal: clampVal,
    dampFactor: dampFactor,
    freeCanvas: freeCanvas,
    buildEnemyGrid: buildEnemyGrid,
    queryEnemies: queryEnemies,
    findNearestEnemy: findNearestEnemy,
    separateEnemies: separateEnemies,
    segCircleHit: segCircleHit,
    bulletHasHit: bulletHasHit,
    bulletMarkHit: bulletMarkHit,
    safeSpawnPos: safeSpawnPos,
    pushDrop: pushDrop,
    allocBullet: allocBullet,
    swapPopPool: swapPopPool,
    recycle: recycle,
    selectSnapEnemies: selectSnapEnemies,
    selectSnapEnemyBullets: selectSnapEnemyBullets,
    selectSnapDrops: selectSnapDrops,
    buildBossBarSnap: buildBossBarSnap,
    buildSpawnsSnap: buildSpawnsSnap,
    renderCoopHudFast: renderCoopHudFast,
    resetCoopHudCache: resetCoopHudCache,
    inEllipse: inEllipse
  };

  G.AUDITFIX = api;
  try { G.__auditfix = api; } catch (e) {}
})(typeof window !== 'undefined' ? window : globalThis);
