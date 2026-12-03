  // ===== [VFX2] 性能框架 +「特效：高/低」+ 精英死亡爆炸 + 命中火花 + 掉落弹出/绘制上限 + 伤害数字合并 + 引信火花 =====
  // 纯本地渲染：不加快照字段、不改协议、不改游戏逻辑（d.x/d.y、拾取、伤害都不变）；不消耗 Math.random（替换掉的旧粒子照原次数消耗）。
  // 客机全部由已有快照推断：精英死亡走已有 spawnDeathFx（e[i][5]）；命中/数字合并用 ft；掉落弹出用 d；引信用 p + 房间名单帽子。
  // 档位：localStorage['tudou_vfx_quality_v1'] = 'high'|'low'（默认 high，不自动降档、不动 DPR）；?vfx=0 全关；?vfxq=low|high 测试用临时档位（不写存档）。
  const VFX2 = (function () {
    let seed = 0x1B873593 >>> 0;
    function rnd() { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
    function rr(a, b) { return a + rnd() * (b - a); }
    let off = false, qOverride = null;
    try { const q = new URLSearchParams(location.search); off = q.get('vfx') === '0'; const v = q.get('vfxq'); if (v === 'low' || v === 'high') qOverride = v; } catch (e) {}
    const QKEY = 'tudou_vfx_quality_v1';
    // ---- 档位与上限（池子按「高」预分配，低档只往下调）----
    const PRESETS = {
      high: { spark: 24, elite: 6, eliteLite: false, fuse: 16, fusePer: 4, drops: 150, dropCell: 8, mergeWin: 0.10, floatVis: 999,
              fx: { particles: 64, debris: 18, rings: 18, splats: 18, floatTexts: 40, explosions: 8 } },
      low:  { spark: 10, elite: 3, eliteLite: true, fuse: 8, fusePer: 2, drops: 80, dropCell: 12, mergeWin: 0.18, floatVis: 24,
              fx: { particles: 32, debris: 10, rings: 12, splats: 10, floatTexts: 24, explosions: 4 } }
    };
    const SPARK_MAX = 24, ELITE_MAX = 6, FUSE_MAX = 16, DEATH_RING = 16;
    let quality = 'high', CAP = PRESETS.high;
    const sp = [], el = [], fu = [];
    for (let i = 0; i < SPARK_MAX; i++) sp.push({});
    for (let i = 0; i < ELITE_MAX; i++) el.push({ st: [] });
    for (let i = 0; i < FUSE_MAX; i++) fu.push({});
    let spN = 0, elN = 0, fuN = 0, now = 0;
    const deaths = []; for (let i = 0; i < DEATH_RING; i++) deaths.push({ x: 0, y: 0, t: -9 }); let dI = 0;
    const st = { sparkPeak: 0, sparkSkipCap: 0, hostHits: 0, clientHits: 0, elitePeak: 0, eliteDeaths: 0, eliteSkip: 0, fusePeak: 0, fuseSpawn: 0,
      dropsSeen: 0, dropPops: 0, dropDrawnPeak: 0, dropCulled: 0, dropMerged: 0, dropCapSkip: 0, floatMerged: 0, floatSkipLow: 0, clientFloatMerged: 0 };
    const MARGIN = 60;
    function camOK(x, y, m) {
      const c = game.camera || { x: 0, y: 0 };
      return Math.abs(x - c.x) <= viewW / 2 + (m == null ? MARGIN : m) && Math.abs(y - c.y) <= viewH / 2 + (m == null ? MARGIN : m);
    }
    // ---- 预渲染贴图（2 倍）----
    let SPR = null, BM = null;
    function mk(w, h, fn, k) { k = k || 2; const c = document.createElement('canvas'); c.width = Math.ceil(w * k); c.height = Math.ceil(h * k); const g = c.getContext('2d'); g.scale(k, k); fn(g); return c; }
    function star(g, cx, cy, n, R, r, fill, ink, lw) {
      g.beginPath();
      for (let i = 0; i < n * 2; i++) { const a = -Math.PI / 2 + i * Math.PI / n, q = i % 2 ? r : R; g.lineTo(cx + Math.cos(a) * q, cy + Math.sin(a) * q); }
      g.closePath(); g.lineJoin = 'round';
      if (ink) { g.strokeStyle = ink; g.lineWidth = lw; g.stroke(); }
      g.fillStyle = fill; g.fill();
    }
    function buildSprites() {
      SPR = {};
      // 命中火花：4 角细长星（土豆兄弟式短促白黄），画布 32×32，中心 16
      SPR.hit = mk(32, 32, (g) => { star(g, 16, 16, 4, 13, 3.2, '#fffbe6', '#141118', 3); star(g, 16, 16, 4, 8, 2.2, '#fde047', null); });
      SPR.crit = mk(40, 40, (g) => { star(g, 20, 20, 5, 17, 5, '#fbbf24', '#141118', 3.4); star(g, 20, 20, 5, 10, 3.2, '#fff7c2', null); });
      SPR.ember = mk(14, 14, (g) => { g.fillStyle = '#141118'; g.beginPath(); g.arc(7, 7, 5.4, 0, 6.283); g.fill(); g.fillStyle = '#fb923c'; g.beginPath(); g.arc(7, 7, 4, 0, 6.283); g.fill(); g.fillStyle = '#fef08a'; g.beginPath(); g.arc(6.4, 6.4, 2, 0, 6.283); g.fill(); });
      SPR.estar = mk(20, 20, (g) => { star(g, 10, 10, 4, 8.5, 2.6, '#fde68a', '#141118', 2.4); });
      SPR.puff = mk(32, 32, (g) => {
        const R = 10, cx = 16, cy = 16, P = [[0, 0, 1], [-0.62, 0.2, 0.68], [0.6, 0.18, 0.7], [0.08, -0.5, 0.64]];
        g.fillStyle = '#141118'; g.beginPath(); for (const q of P) { g.moveTo(cx + q[0] * R + q[2] * R + 1.6, cy + q[1] * R); g.arc(cx + q[0] * R, cy + q[1] * R, q[2] * R + 1.6, 0, 6.283); } g.fill();
        g.fillStyle = '#d1d5db'; g.beginPath(); for (const q of P) { g.moveTo(cx + q[0] * R + q[2] * R, cy + q[1] * R); g.arc(cx + q[0] * R, cy + q[1] * R, q[2] * R, 0, 6.283); } g.fill();
      });
    }
    function setT(c, x, y, rot, sc) { // 在基准矩阵 BM 上叠「平移 + 旋转 + 缩放」，不用 save/restore
      const m = BM, cs = Math.cos(rot) * sc, sn = Math.sin(rot) * sc;
      c.setTransform(m.a * cs + m.c * sn, m.b * cs + m.d * sn, m.c * cs - m.a * sn, m.d * cs - m.b * sn, m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f);
    }
    // ---- 档位 ----
    function applyQuality(q) {
      quality = q === 'low' ? 'low' : 'high'; CAP = PRESETS[quality];
      if (off) { sync(); return; } // ?vfx=0：保持基线上限
      try { if (typeof VFX1 !== 'undefined' && VFX1.setQuality) VFX1.setQuality(quality); } catch (e) {}
      try { if (typeof FX_CAPS !== 'undefined') for (const k in CAP.fx) FX_CAPS[k] = CAP.fx[k]; } catch (e) {}
      sync();
    }
    function sync() {
      const txt = '特效：' + (quality === 'low' ? '低' : '高');
      for (const id of ['pauseVfxBtn', 'paTVfxBtn']) { const b = document.getElementById(id); if (b && b.textContent !== txt) b.textContent = txt; }
    }
    function addSpark(x, y, ang, crit) {
      if (spN >= CAP.spark) { st.sparkSkipCap++; return; }
      const s = sp[spN++]; s.x = x; s.y = y; s.rot = ang + rr(-0.35, 0.35); s.crit = crit; s.life = s.max = crit ? 0.12 : 0.08; s.sc = crit ? rr(0.95, 1.15) : rr(0.75, 1);
      if (spN > st.sparkPeak) st.sparkPeak = spN;
    }
    function recordDeath(x, y) { const d = deaths[dI]; d.x = x; d.y = y; d.t = now; dI = (dI + 1) % DEATH_RING; }
    function nearDeath(x, y, win, r) {
      let best = null, bd = r * r;
      for (const d of deaths) { if (now - d.t > win) continue; const dx = d.x - x, dy = d.y - y, q = dx * dx + dy * dy; if (q <= bd) { bd = q; best = d; } }
      return best;
    }
    // ---- 掉落物：弹出 + 绘制上限/合并 ----
    const POP = 0.26;
    const seenHost = new WeakMap();      // drop 对象 -> {t, ox, oy}
    let seenClient = new Map(), prevClient = new Map(); // 'x,y,kind' -> {t, ox, oy}
    const grid = new Set(); let drawn = 0;
    function popInfo(x, y) {
      const d = nearDeath(x, y, 0.35, 40);
      return { t: now, ox: d ? d.x - x : 0, oy: d ? d.y - y : 0, pop: true };
    }
    function popApply(c, info) {
      if (!info || !info.pop) return;
      const k = (now - info.t) / POP;
      if (k >= 1.3) { info.pop = false; return; }
      if (k < 1) {
        const e = k, h = 22 * 4 * e * (1 - e);
        c.translate(info.ox * (1 - e), info.oy * (1 - e) - h);
        const s = 0.6 + 0.4 * e; c.scale(s, s);
      } else { const q = (k - 1) / 0.3; const sq = 0.22 * Math.sin(q * Math.PI); c.translate(0, 6 * sq); c.scale(1 + sq, 1 - sq); }
    }
    function dropGate(x, y, kind) { // true = 这一帧不画
      if (!camOK(x, y, 40)) { st.dropCulled++; return true; }
      if (kind === 'crate' || kind === 2) { drawn++; return false; }
      const cs = CAP.dropCell, key = (kind === 'fruit' || kind === 1 ? 'f' : 'm') + Math.floor(x / cs) + ',' + Math.floor(y / cs);
      if (grid.has(key)) { st.dropMerged++; return true; }
      if (drawn >= CAP.drops) { st.dropCapSkip++; return true; }
      grid.add(key); drawn++;
      return false;
    }
    // ---- 引信火花 ----
    const fuseGap = new Map();
    function fuseEnts() {
      const out = [];
      try {
        if (net.mode === 'client') {
          for (const pl of ((net.remoteSnap && net.remoteSnap.p) || [])) {
            if (!pl || pl[1] !== 'demoman' || pl[11]) continue;
            if (!(typeof raHatSlot === 'function' && raHatSlot(pl[0], 'demoman'))) continue;
            const ip = net.interpPlayers && net.interpPlayers[pl[0]];
            out.push({ k: 's' + pl[0], x: ip ? ip.rx : pl[2], y: ip ? ip.ry : pl[3], f: pl[4] || 1 });
          }
        } else {
          if (game.char && game.char.id === 'demoman' && game.player && !game.player.dead && typeof raWear === 'function' && raWear('demoman'))
            out.push({ k: 'me', x: game.player.x, y: game.player.y, f: game.player.facing || 1 });
          for (const al of (game.allies || [])) {
            if (!al || al.charId !== 'demoman' || al.dead) continue;
            if (!(typeof raHatSlot === 'function' && raHatSlot(al.slot, 'demoman'))) continue;
            out.push({ k: 'a' + al.slot, x: al.x, y: al.y, f: al.facing || 1 });
          }
        }
      } catch (e) {}
      return out;
    }
    function fuseOffset(f) { // 骨骼 hat 的世界矩阵 × fuseTip（rig 像素）→ 相对角色中心的游戏像素
      try {
        const R = window.PotatoGameRig, rig = R && R.rigs && R.rigs['demoman#hat4'];
        const pt = rig && rig.def && rig.def.points && rig.def.points.fuseTip;
        if (!pt) return null;
        const b = rig.bones && (rig.bones.hat || rig.bones.hat4); if (!b || !b.world) return null;
        const p = b.world.transformPoint(new DOMPoint(pt[0], pt[1]));
        const size = (rig.def.size && rig.def.size[0]) || 384, s = 66 / size;
        return [f * (p.x - size / 2) * s, (p.y - size / 2) * s];
      } catch (e) { return null; }
    }
    // ---- 绘制缓存（性能框架）：同样的画面，少做重活 ----
    // 1) 伤害飘字：粗描边文字（strokeText 线宽 5–6）是满场时最贵的一项，按（文字, 颜色, 字号, 线宽）预渲染成位图，之后 1 次 drawImage
    const TXT = new Map(); let txtHit = 0, txtMiss = 0;
    const FONT_FAMILY = 'PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif';
    function textSprite(raw, color, sz, lw) {
      const key = raw + '|' + color + '|' + sz + '|' + lw;
      let e = TXT.get(key);
      if (e) { txtHit++; return e; }
      const font = '900 ' + sz + 'px ' + FONT_FAMILY;
      try { if (document.fonts && document.fonts.check && !document.fonts.check(font, raw)) return null; } catch (e2) {}
      if (TXT.size >= 192) TXT.clear();
      const k = Math.max(1, Math.min(2, (typeof dpr === 'number' && dpr) || 1));
      const cv = document.createElement('canvas'), g = cv.getContext('2d');
      g.font = font;
      const w = Math.ceil(g.measureText(raw).width + lw * 2 + 4), asc = Math.ceil(sz * 1.0 + lw), h = Math.ceil(sz * 1.3 + lw * 2 + 4);
      cv.width = Math.ceil(w * k); cv.height = Math.ceil(h * k);
      g.scale(k, k); g.font = font; g.textAlign = 'center'; g.lineJoin = 'round'; g.miterLimit = 2;
      g.strokeStyle = '#141118'; g.lineWidth = lw; g.strokeText(raw, w / 2, asc);
      g.fillStyle = color; g.fillText(raw, w / 2, asc);
      e = { cv, w, h, ax: w / 2, ay: asc }; TXT.set(key, e); txtMiss++;
      return e;
    }
    // 2) 受击纯白 / 受伤红 / 残影色：原来每次都在 160×160 离屏画布上重新合成，改成按（图, 颜色）缓存合成结果
    const TINT = new Map(); let tintHit = 0, tintMiss = 0;
    function tinted(img, key, color) {
      const k = key + '|' + color;
      let e = TINT.get(k);
      if (e && e.img === img) { tintHit++; return e.cv; }
      if (TINT.size >= 64) TINT.clear();
      const cv = document.createElement('canvas'); cv.width = cv.height = 160;
      const g = cv.getContext('2d');
      g.drawImage(img, 0, 0, 160, 160);
      g.globalCompositeOperation = 'source-atop'; g.fillStyle = color; g.fillRect(0, 0, 160, 160);
      TINT.set(k, { img, cv }); tintMiss++;
      return cv;
    }
    const api = {
      on: !off,
      cacheStats() { return { txtHit, txtMiss, txtSize: TXT.size, tintHit, tintMiss, tintSize: TINT.size }; },
      // drawFloatTextItem 里调用：画成功返回 true（字体没加载好时返回 false，走原来的 strokeText/fillText）
      drawText(c, raw, color, sz, lw, x, y) {
        if (!api.on) return false;
        const e = textSprite(raw, color, sz, lw); if (!e) return false;
        c.drawImage(e.cv, x - e.ax, y - e.ay, e.w, e.h);
        return true;
      },
      // drawHandSprite 带 tintColor 时调用
      tintDraw(c, img, key, color, size) {
        if (!api.on) return false;
        c.drawImage(tinted(img, key, color), -size / 2, -size / 2, size, size);
        return true;
      },
      st, PRESETS,
      get quality() { return quality; },
      get caps() { return CAP; },
      setQuality(q, persist) { applyQuality(q); if (persist !== false) { try { localStorage.setItem(QKEY, quality); } catch (e) {} } return quality; },
      toggle() { return api.setQuality(quality === 'low' ? 'high' : 'low'); },
      counts() { return { sparks: spN, elite: elN, fuse: fuN, dropsDrawn: drawn, quality }; },
      reset() { spN = 0; elN = 0; fuN = 0; for (const d of deaths) d.t = -9; seenClient = new Map(); prevClient = new Map(); fuseGap.clear(); },
      // 房主命中（damageEnemy）：1 个火花替代原 3/7 个粒子
      hit(enemy, crit, sx, sy) {
        if (!api.on || !enemy) return;
        st.hostHits++;
        if (crit && FEEL1.on) return; // 房主暴击已有 FEEL1 的 hit_spark，不叠第二个
        if (!camOK(enemy.x, enemy.y)) return;
        let a = (sx || sy) ? Math.atan2(enemy.y - sy, enemy.x - sx) : rr(0, 6.283);
        const r = (enemy.radius || 14) * 0.55;
        addSpark(enemy.x - Math.cos(a) * r, enemy.y - Math.sin(a) * r - 4, a, !!crit);
      },
      // 客机：用快照 ft（伤害飘字）反推被打的怪，在怪身上出火花
      clientHits(fts, interp) {
        if (!api.on || !fts || !fts.length || !interp) return;
        const list = Object.values(interp);
        const me = net.interpPlayers && net.interpPlayers[net.mySlot];
        for (const f of fts) {
          const txt = String(f[2] || '');
          if (!/^\d+!?$/.test(txt)) continue;
          let best = null, bd = 1e9;
          for (const ie of list) {
            const dx = f[0] - ie.tx, dy = f[1] - (ie.ty - (ie.r || 16) - 4);
            if (Math.abs(dx) > 24 || Math.abs(dy) > 20) continue;
            const q = dx * dx + dy * dy; if (q < bd) { bd = q; best = ie; }
          }
          if (!best) continue;
          st.clientHits++;
          const ex = best.rx != null ? best.rx : best.tx, ey = best.ry != null ? best.ry : best.ty;
          if (!camOK(ex, ey)) continue;
          const a = me ? Math.atan2(ey - me.ry, ex - me.rx) : rr(0, 6.283), r = (best.r || 14) * 0.55;
          addSpark(ex - Math.cos(a) * r, ey - Math.sin(a) * r - 4, a, txt.indexOf('!') !== -1);
        }
      },
      // 所有死亡（房主/客机都经过 spawnDeathFx）：记死亡点给掉落弹出用
      onDeath(x, y) { if (api.on) recordDeath(x, y); },
      // 精英 / Boss 死亡：白闪 + 冲击环 + 星火 + 灰烟（只在 elite/boss 分支里调用）
      eliteDeath(x, y, radius, color, boss) {
        if (!api.on) return;
        st.eliteDeaths++;
        if (!camOK(x, y, 120)) return;
        if (elN >= CAP.elite) { st.eliteSkip++; return; }
        const e = el[elN++]; e.lite = CAP.eliteLite; e.x = x; e.y = y; e.t = 0; e.boss = !!boss; e.R = boss ? 150 : 100; e.color = color || '#fbbf24';
        const n = boss ? 12 : 8; e.st.length = 0;
        for (let i = 0; i < n; i++) { const a = i * 6.283 / n + rr(-0.25, 0.25), v = rr(170, 260) * (boss ? 1.2 : 1); e.st.push([Math.cos(a) * v, Math.sin(a) * v, rr(0, 6.28)]); }
        e.p = [[rr(-14, 14), rr(-10, 6)], [rr(-14, 14), rr(-10, 6)]];
        if (elN > st.elitePeak) st.elitePeak = elN;
      },
      // 伤害数字合并（房主，damageEnemy 调用）：同一只怪 mergeWin 内的非暴击数字合并；快照 ft 照旧逐条发
      dmgFloat(enemy, x, y, text, color, size) {
        const raw = String(text);
        if (!api.on || raw.indexOf('!') !== -1 || !/^\d+$/.test(raw)) return addFloatText(x, y, text, color, size);
        const f = enemy && enemy._v2f;
        if (f && now - enemy._v2ft <= CAP.mergeWin && f.life > f.maxLife * 0.35 && /^\d+$/.test(String(f.text))) {
          f.text = String((parseInt(f.text, 10) || 0) + (parseInt(raw, 10) || 0));
          f.life = f.maxLife; enemy._v2ft = now; st.floatMerged++;
          if (net.mode === 'host' && net.pendingFloats.length < 14) net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]);
          return;
        }
        if (game.floatTexts.length >= CAP.floatVis) { // 低档：非暴击可见飘字上限（快照照发）
          st.floatSkipLow++;
          if (net.mode === 'host' && net.pendingFloats.length < 14) net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]);
          return;
        }
        addFloatText(x, y, text, color, size);
        const L = game.floatTexts; if (enemy && L.length) { enemy._v2f = L[L.length - 1]; enemy._v2ft = now; }
      },
      // 客机收到 ft 一条：能合并就合并（返回 true = 已合并，不再新建）
      clientFloat(ft) {
        if (!api.on || !ft) return false;
        const raw = String(ft[2] || '');
        if (!/^\d+$/.test(raw)) return false;
        const L = net.clientFloats;
        for (let i = L.length - 1, n = 0; i >= 0 && n < 10; i--, n++) {
          const c = L[i];
          if (!c._v2 || now - c._v2t > CAP.mergeWin || !(c.life > c.maxLife * 0.35)) continue;
          if (Math.abs(c._v2x - ft[0]) > 22 || Math.abs(c._v2y - ft[1]) > 14) continue;
          c.text = String((parseInt(c.text, 10) || 0) + (parseInt(raw, 10) || 0)); c.life = c.maxLife; c._v2t = now;
          st.clientFloatMerged++;
          return true;
        }
        if (L.length >= CAP.floatVis && !/!$/.test(raw)) { st.floatSkipLow++; return true; }
        return false;
      },
      clientFloatMark() { // 刚 push 的那条记下原始位置（FEEL1 弧线会移动 x/y）
        const L = net.clientFloats, c = L[L.length - 1];
        if (c && /^\d+$/.test(String(c.text))) { c._v2 = 1; c._v2t = now; c._v2x = c.x; c._v2y = c.y; }
      },
      // 掉落物（房主 / 单人：render 第 4 层 game.drops）
      dropsBegin() { if (drawn > st.dropDrawnPeak) st.dropDrawnPeak = drawn; grid.clear(); drawn = 0; },
      dropSkip(d) {
        if (!api.on) return false;
        if (!seenHost.has(d)) { st.dropsSeen++; const pi = (d.kind === 'crate') ? { pop: false } : popInfo(d.x, d.y); if (pi.pop) st.dropPops++; seenHost.set(d, pi); }
        return dropGate(d.x, d.y, d.kind);
      },
      dropPop(c, d) { if (api.on) popApply(c, seenHost.get(d)); },
      // 客机（render 第 8 层 sn.d）
      dropSkipC(dr) {
        if (!api.on) return false;
        const key = dr[0] + ':' + dr[1] + ',' + dr[2];
        let info = seenClient.get(key) || prevClient.get(key);
        if (!info) { st.dropsSeen++; info = dr[0] === 2 ? { pop: false } : popInfo(dr[1], dr[2]); if (info.pop) { if (info.ox || info.oy) st.dropPops++; else info.pop = false; } }
        seenClient.set(key, info);
        return dropGate(dr[1], dr[2], dr[0]);
      },
      dropPopC(c, dr) { if (api.on) popApply(c, seenClient.get(dr[0] + ':' + dr[1] + ',' + dr[2])); },
      dropsBeginC() { api.dropsBegin(); prevClient = seenClient; seenClient = new Map(); },
      update(dt) {
        if (!api.on) return;
        now += dt;
        for (let i = spN - 1; i >= 0; i--) { const s = sp[i]; s.life -= dt; if (s.life <= 0) { const l = sp[--spN]; sp[spN] = s; sp[i] = l; } }
        for (let i = elN - 1; i >= 0; i--) { const e = el[i]; e.t += dt; if (e.t >= 0.75) { const l = el[--elN]; el[elN] = e; el[i] = l; } }
        for (let i = fuN - 1; i >= 0; i--) { const s = fu[i]; s.life -= dt; s.x += s.vx * dt; s.y += s.vy * dt; s.vy -= 30 * dt; if (s.life <= 0) { const l = fu[--fuN]; fu[fuN] = s; fu[i] = l; } }
        // 引信火花
        const ents = fuseEnts();
        if (ents.length) {
          for (const e of ents) {
            if (!camOK(e.x, e.y)) continue;
            const g = fuseGap.get(e.k) || { t: 0, n: 0 }; g.t -= dt; fuseGap.set(e.k, g);
            if (g.t > 0) continue;
            g.t = rr(0.08, 0.11);
            let mine = 0; for (let i = 0; i < fuN; i++) if (fu[i].k === e.k) mine++;
            if (mine >= CAP.fusePer || fuN >= CAP.fuse) continue;
            const o = fuseOffset(e.f); if (!o) continue;
            const s = fu[fuN++]; s.k = e.k; s.ox = e.x; s.oy = e.y; s.x = o[0] + rr(-1.5, 1.5); s.y = o[1]; s.vx = rr(-22, 22); s.vy = rr(-70, -35); s.life = s.max = rr(0.24, 0.34);
            st.fuseSpawn++; if (fuN > st.fusePeak) st.fusePeak = fuN;
          }
        }
      },
      // 第 13 层（伤害飘字）之前：火花 / 精英爆炸附加 / 引信火花
      draw(c) {
        if (!api.on || (!spN && !elN && !fuN)) return;
        if (!SPR) buildSprites();
        const a0 = c.globalAlpha; BM = c.getTransform();
        for (let i = 0; i < elN; i++) {
          const e = el[i], t = e.t;
          if (t < 0.07 && !e.lite) { c.setTransform(BM); c.globalAlpha = 0.85 * (1 - t / 0.07); c.fillStyle = '#ffffff'; c.beginPath(); c.arc(e.x, e.y, e.R * 0.55, 0, 6.283); c.fill(); }
          if (t < 0.22) {
            const k = t / 0.22, R = e.R * (0.35 + 0.85 * (1 - (1 - k) * (1 - k)));
            c.setTransform(BM); c.globalAlpha = 1 - k;
            c.lineWidth = 9 * (1 - k) + 2; c.strokeStyle = '#141118'; c.beginPath(); c.arc(e.x, e.y, R, 0, 6.283); c.stroke();
            c.lineWidth = 5 * (1 - k) + 1; c.strokeStyle = '#fff7c2'; c.stroke();
          }
          if (t < 0.4) {
            const k = t / 0.4, al = 1 - k * k, d = 1 - (1 - k) * (1 - k);
            c.globalAlpha = al;
            for (const s of e.st) { setT(c, e.x + s[0] * d * 0.42, e.y + s[1] * d * 0.42, s[2] + k * 4, 1 - 0.4 * k); c.drawImage(SPR.estar, -10, -10, 20, 20); }
          }
          if (t > 0.12 && !e.lite) {
            const k = (t - 0.12) / 0.63, al = 0.42 * (1 - k);
            if (al > 0.04) { c.globalAlpha = al; for (const p of e.p) { const R = e.R * (0.14 + 0.12 * k); setT(c, e.x + p[0], e.y + p[1] - 14 * k, k, 1); c.drawImage(SPR.puff, -R, -R, R * 2, R * 2); } }
          }
        }
        for (let i = 0; i < spN; i++) {
          const s = sp[i], k = 1 - s.life / s.max;
          c.globalAlpha = k < 0.5 ? 1 : 1 - (k - 0.5) * 1.6;
          const sc = s.sc * (k < 0.35 ? 0.6 + k / 0.35 * 0.6 : 1.2 - (k - 0.35) * 0.6);
          setT(c, s.x, s.y, s.rot, sc);
          if (s.crit) c.drawImage(SPR.crit, -20, -20, 40, 40); else c.drawImage(SPR.hit, -16, -16, 32, 32);
        }
        for (let i = 0; i < fuN; i++) {
          const s = fu[i], k = 1 - s.life / s.max;
          let ox = s.ox, oy = s.oy;
          if (s.k === 'me' && game.player) { ox = game.player.x; oy = game.player.y; }
          else if (s.k[0] === 's') { const ip = net.interpPlayers && net.interpPlayers[+s.k.slice(1)]; if (ip) { ox = ip.rx; oy = ip.ry; } }
          else if (s.k[0] === 'a') { const al = (game.allies || []).find(a => a && ('a' + a.slot) === s.k); if (al) { ox = al.x; oy = al.y; } }
          c.globalAlpha = k < 0.6 ? 1 : 1 - (k - 0.6) / 0.4;
          setT(c, ox + s.x, oy + s.y, 0, 1 - 0.5 * k);
          c.drawImage(SPR.ember, -4.5, -4.5, 9, 9);
        }
        c.setTransform(BM); c.globalAlpha = a0;
      }
    };
    // 设置开关：暂停菜单 #pauseVfxBtn、标题声音设置 #paTVfxBtn（事件委托，弹窗 HTML 在脚本后面也能接上）
    try {
      document.addEventListener('click', (ev) => {
        const b = ev.target && ev.target.closest && ev.target.closest('#pauseVfxBtn, #paTVfxBtn');
        if (!b) return;
        api.toggle(); // 按钮文字即时变成「特效：高/低」，不弹提示
      });
      let q0 = 'high'; try { q0 = localStorage.getItem(QKEY) === 'low' ? 'low' : 'high'; } catch (e) {}
      applyQuality(qOverride || q0);
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sync); else setTimeout(sync, 0);
      setTimeout(sync, 500);
    } catch (e) {}
    try { window.__vfx2 = api; } catch (e) {}
    return api;
  })();

