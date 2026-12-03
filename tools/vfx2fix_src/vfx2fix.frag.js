//@@ flags
    let off = false, qOverride = null;
    try { const q = new URLSearchParams(location.search); off = q.get('vfx') === '0'; const v = q.get('vfxq'); if (v === 'low' || v === 'high') qOverride = v; } catch (e) {}
    // [VFX2FIX] 联机一致：房主发可选字段 vx（顶层）/ ft[5] 组号、ft[6] 累计值 / d[4..5] 弹出起点；客机收到 vx 时照字段画，没有 vx（旧房主）时用改进的推断。
    // 测试开关（只测试用）：?vfxsync=legacy（房主不发字段、客机用 59b6 原推断）/ ?vfxsync=infer（房主不发字段、客机用改进推断）；?vfxrec=1 一致性记录器。
    let syncMode = 'auto', REC = null;
    try { const q = new URLSearchParams(location.search); const s = q.get('vfxsync'); if (s === 'legacy' || s === 'infer') syncMode = s;
      if (q.get('vfxrec') === '1') REC = { seq: 0, dseq: 0, h: {}, hTot: {}, hUnsent: 0, c: {}, cTot: {}, hd: [], cd: [] }; } catch (e) {}
    const SYNC_TX = syncMode === 'auto';
    let fieldMode = false, gSeq = 0, pendG = 0, pendE = null, pendId = null;
    let snapE = [], goneE = [], dropPrev = new Map(), prevLen = -1;
    function pfN() { return (net.pendingFloats || []).length; }
    function recTag(i, f, head) { // 记录器：给发出去的 ft 条目编号（ft[7]），记下房主把它算进哪一组
      if (!REC || net.mode !== 'host' || i < 0 || i >= pfN()) return;
      const e = net.pendingFloats[i]; const id = ++REC.seq;
      while (e.length < 7) e.push(null); e[7] = id;
      if (f && head) { f._v2h = id; REC.hTot[id] = parseInt(e[2], 10) || 0; }
      REC.h[id] = [f && f._v2h != null ? f._v2h : id, /^\d+$/.test(String(e[2])) ? 1 : 0];
    }
    function recC(c) { if (!REC) return; if (pendId != null) REC.c[pendId] = c._v2h; if (c._v2h != null) REC.cTot[c._v2h] = parseInt(c.text, 10) || 0; }
    function recCD(dr, info) { if (REC && dr[0] !== 2 && REC.cd.length < 20000) REC.cd.push([dr[0], dr[1], dr[2], info.pop ? 1 : 0, Math.round(info.ox || 0), Math.round(info.oy || 0), dr.length > 6 ? dr[6] : 0]); }
    function ftEnemy(ft) { // 飘字 → 快照里的怪（房主飘字在 x±10、y = 怪 y − 半径 − 4）；本包刚消失的怪也算（致命一击）
      let best = null, bd = 1e9;
      const chk = (e) => { if (!e || !e[0]) return; const dx = ft[0] - e[2], dy = ft[1] - (e[3] - (e[4] || 16) - 4);
        if (Math.abs(dx) > 16 || Math.abs(dy) > 12) return; const q = dx * dx + dy * dy; if (q < bd) { bd = q; best = e[0]; } };
      for (const e of snapE) chk(e); for (const e of goneE) chk(e);
      return best;
    }
    function hostSee(d) {
      st.dropsSeen++; const pi = (d.kind === 'crate') ? { pop: false } : popInfo(d.x, d.y); if (pi.pop) st.dropPops++; seenHost.set(d, pi);
      if (REC && d.kind !== 'crate') { d._rid = ++REC.dseq; if (REC.hd.length < 20000) REC.hd.push([d.kind === 'fruit' ? 1 : 0, Math.round(d.x), Math.round(d.y), pi.pop ? 1 : 0, Math.round(pi.ox || 0), Math.round(pi.oy || 0), d._rid]); }
      return pi;
    }
//@@ st
floatSkipLow: 0, clientFloatMerged: 0,
      ftFull: 0, ftTotFix: 0, ftLost: 0, snapField: 0, snapInfer: 0, cDropPops: 0, cDropMoved: 0 }; // [VFX2FIX]
//@@ dmg
      // 伤害数字合并（房主，damageEnemy 调用）：同一只怪 mergeWin 内的非暴击数字合并；快照 ft 照旧逐条发
      // [VFX2FIX] 另加可选 ft[5] = 组号（1..999 循环）、合并条再加 ft[6] = 房主当前累计值；本包已满时改写本包里同组条目的 ft[6]
      dmgFloat(enemy, x, y, text, color, size) {
        const raw = String(text);
        if (!api.on || raw.indexOf('!') !== -1 || !/^\d+$/.test(raw)) { const n0 = pfN(); addFloatText(x, y, text, color, size); if (pfN() > n0) recTag(n0, null); return; }
        const f = enemy && enemy._v2f;
        if (f && now - enemy._v2ft <= CAP.mergeWin && f.life > f.maxLife * 0.35 && /^\d+$/.test(String(f.text))) {
          f.text = String((parseInt(f.text, 10) || 0) + (parseInt(raw, 10) || 0));
          f.life = f.maxLife; enemy._v2ft = now; st.floatMerged++;
          if (REC && f._v2h != null) REC.hTot[f._v2h] = parseInt(f.text, 10) || 0;
          if (net.mode === 'host') {
            if (net.pendingFloats.length < 14) {
              const e = [Math.round(x), Math.round(y), text, color, size];
              if (SYNC_TX && f._v2g) e.push(f._v2g, parseInt(f.text, 10) || 0);
              net.pendingFloats.push(e); recTag(net.pendingFloats.length - 1, f);
            } else {
              st.ftFull++; let fixed = false;
              if (SYNC_TX && f._v2g) for (const e of net.pendingFloats) if (e[5] === f._v2g) { e[6] = parseInt(f.text, 10) || 0; fixed = true; }
              if (fixed) st.ftTotFix++; else st.ftLost++;
              if (REC) REC.hUnsent++;
            }
          }
          return;
        }
        if (game.floatTexts.length >= CAP.floatVis) { // 低档：非暴击可见飘字上限（快照照发）
          st.floatSkipLow++;
          if (net.mode === 'host' && net.pendingFloats.length < 14) { net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]); recTag(net.pendingFloats.length - 1, null); }
          return;
        }
        const n0 = pfN();
        addFloatText(x, y, text, color, size);
        const L = game.floatTexts, nf = L[L.length - 1];
        if (enemy && L.length) { enemy._v2f = nf; enemy._v2ft = now; }
        if (nf) { gSeq = gSeq % 999 + 1; nf._v2g = gSeq; }
        if (net.mode === 'host' && nf) {
          if (pfN() > n0) { const e = net.pendingFloats[net.pendingFloats.length - 1]; if (SYNC_TX) e[5] = nf._v2g; recTag(net.pendingFloats.length - 1, nf, true); }
          else if (REC) { nf._v2h = -(++REC.seq); REC.hUnsent++; REC.hTot[nf._v2h] = parseInt(raw, 10) || 0; }
        }
      },
//@@ cft
      // 客机收到 ft 一条：能合并就合并（返回 true = 已合并，不再新建）
      // [VFX2FIX] 有 vx：按 ft[5] 组号合并、ft[6] 直接用房主累计值；没有 vx：按快照里的怪（eid）归属，规则同房主；?vfxsync=legacy：59b6 原样按位置
      clientFloat(ft) {
        pendG = 0; pendE = null; pendId = (REC && ft && ft[7] != null) ? ft[7] : null;
        if (!api.on || !ft) return false;
        const raw = String(ft[2] || '');
        if (!/^\d+$/.test(raw)) return false;
        const L = net.clientFloats;
        if (fieldMode) {
          const g = ft[5];
          if (g) {
            for (let i = L.length - 1, n = 0; i >= 0 && n < 40; i--, n++) {
              const c = L[i]; if (c._v2g !== g || !(c.life > 0)) continue;
              c.text = String(ft[6] != null ? ft[6] : (parseInt(c.text, 10) || 0) + (parseInt(raw, 10) || 0)); c.life = c.maxLife; c._v2t = now;
              st.clientFloatMerged++; recC(c); return true;
            }
            if (ft[6] != null) ft[2] = String(ft[6]); // 这组的第一条没收到：直接显示房主累计值
            pendG = g;
          }
        } else if (syncMode === 'legacy') {
          for (let i = L.length - 1, n = 0; i >= 0 && n < 10; i--, n++) {
            const c = L[i];
            if (!c._v2 || now - c._v2t > CAP.mergeWin || !(c.life > c.maxLife * 0.35)) continue;
            if (Math.abs(c._v2x - ft[0]) > 22 || Math.abs(c._v2y - ft[1]) > 14) continue;
            c.text = String((parseInt(c.text, 10) || 0) + (parseInt(raw, 10) || 0)); c.life = c.maxLife; c._v2t = now;
            st.clientFloatMerged++; recC(c);
            return true;
          }
        } else {
          const eid = ftEnemy(ft);
          if (eid != null) {
            for (let i = L.length - 1, n = 0; i >= 0 && n < 40; i--, n++) {
              const c = L[i]; if (c._v2e !== eid) continue;
              if (now - c._v2t <= CAP.mergeWin && c.life > c.maxLife * 0.35) {
                c.text = String((parseInt(c.text, 10) || 0) + (parseInt(raw, 10) || 0)); c.life = c.maxLife; c._v2t = now;
                st.clientFloatMerged++; recC(c); return true;
              }
              break; // 房主只往这只怪最新的那条上合并
            }
            pendE = eid;
          }
        }
        if (L.length >= CAP.floatVis && !/!$/.test(raw)) { st.floatSkipLow++; return true; }
        return false;
      },
      clientFloatMark() { // 刚 push 的那条记下原始位置（FEEL1 弧线会移动 x/y）
        const L = net.clientFloats, c = L[L.length - 1];
        if (c && /^\d+$/.test(String(c.text))) { c._v2 = 1; c._v2t = now; c._v2x = c.x; c._v2y = c.y; c._v2g = pendG; c._v2e = pendE; }
        if (c && pendId != null) { c._v2h = pendId; recC(c); }
      },
//@@ dskip
      dropSkip(d) {
        if (!api.on) return false;
        if (!seenHost.has(d)) hostSee(d); // [VFX2FIX] 同原逻辑，抽成 hostSee（快照也要用）
        return dropGate(d.x, d.y, d.kind);
      },
//@@ dc
      // 客机（render 第 8 层 sn.d）
      // [VFX2FIX] 默认：新旧判断在 onSnap 里按整包做（快照前后差集 + 吸附挪动配对），这里只查表；?vfxsync=legacy 走 59b6 原逻辑
      dropSkipC(dr) {
        if (!api.on) return false;
        if (syncMode === 'legacy') {
          const key = dr[0] + ':' + dr[1] + ',' + dr[2];
          let info = seenClient.get(key) || prevClient.get(key);
          if (!info) { st.dropsSeen++; info = dr[0] === 2 ? { pop: false } : popInfo(dr[1], dr[2]); if (info.pop) { if (info.ox || info.oy) st.dropPops++; else info.pop = false; } recCD(dr, info); }
          seenClient.set(key, info);
        }
        return dropGate(dr[1], dr[2], dr[0]);
      },
      dropPopC(c, dr) {
        if (!api.on) return;
        const key = dr[0] + ':' + dr[1] + ',' + dr[2];
        if (syncMode === 'legacy') { popApply(c, seenClient.get(key)); return; }
        const p = dropPrev.get(key); if (p) popApply(c, p.info);
      },
      dropsBeginC() { api.dropsBegin(); if (syncMode === 'legacy') { prevClient = seenClient; seenClient = new Map(); } },
      // [VFX2FIX] 房主：快照 d 里正在弹出的掉落（出现 0.15s 内，约 3 包）加 d[4], d[5] = 弹出起点相对落点的偏移（整数像素）
      netDrops(drops, rows) {
        if (!api.on || !(SYNC_TX || REC) || net.mode !== 'host') return rows;
        for (let i = 0; i < rows.length; i++) {
          const d = drops[i], r = rows[i]; if (!d || r[0] === 2) continue;
          const info = seenHost.get(d) || hostSee(d);
          if (SYNC_TX && info.pop && now - info.t < 0.15) r.push(Math.round(info.ox || 0), Math.round(info.oy || 0));
          else if (REC) r.push(null, null);
          if (REC) r.push(d._rid || 0); // 只测试（?vfxrec=1）：d[6] = 掉落编号，供分析器按身份配对
        }
        return rows;
      },
      netVer() { return (api.on && SYNC_TX && net.mode === 'host') ? 1 : undefined; },
      // [VFX2FIX] 客机每包：记快照里的怪（给飘字归属）、本包消失的怪（死亡点）、掉落新旧
      onSnap(data) {
        if (!api.on || !data) return;
        fieldMode = syncMode === 'auto' && data.vx === 1;
        if (fieldMode) st.snapField++; else st.snapInfer++;
        const E = data.e || [], cur = new Set();
        for (const e of E) cur.add(e[0]);
        goneE = []; for (const e of snapE) if (!cur.has(e[0])) goneE.push(e);
        snapE = E;
        if (syncMode === 'legacy') return;
        const D = data.d || [], prev = dropPrev, next = new Map(), fresh = [];
        for (const dr of D) {
          if (dr[0] === 2) continue;
          const key = dr[0] + ':' + dr[1] + ',' + dr[2], p = prev.get(key);
          if (p) { next.set(key, p); prev.delete(key); } else fresh.push([key, dr]);
        }
        const un = []; for (const p of prev.values()) un.push(p);
        for (const [key, dr] of fresh) {
          let info = null, moved = false;
          const fx = fieldMode && dr.length > 5 && dr[4] != null;
          // 先和上一包消失的同种掉落配对（吸附挪动）；带字段的只和同一偏移的配（同一颗还在弹出期内被吸走）
          let mi = -1, md = fx ? 6400 : 900; // 带字段：同偏移即同一颗，吸附快时一包可挪 30px 以上，放宽到 80px
          for (let i = 0; i < un.length; i++) {
            const p = un[i]; if (p.k !== dr[0]) continue;
            if (fx && !(p.info.pop && p.info.ox === dr[4] && p.info.oy === dr[5])) continue;
            const dx = p.x - dr[1], dy = p.y - dr[2], q = dx * dx + dy * dy; if (q < md) { md = q; mi = i; }
          }
          if (mi >= 0) { info = un[mi].info; un.splice(mi, 1); moved = true; st.cDropMoved++; }
          else if (fx) info = { t: now, ox: dr[4], oy: dr[5], pop: true };
          if (!info) {
            if (!fieldMode && prevLen >= 0) {
              let g = null, gd = 1600;
              for (const e of goneE) { const dx = e[2] - dr[1], dy = e[3] - dr[2], q = dx * dx + dy * dy; if (q <= gd) { gd = q; g = e; } }
              info = { t: now, ox: g ? g[2] - dr[1] : 0, oy: g ? g[3] - dr[2] : 0, pop: !!g || prevLen < 65 };
            } else info = { pop: false };
          }
          if (!moved) { st.dropsSeen++; if (info.pop) st.cDropPops++; recCD(dr, info); }
          next.set(key, { info, k: dr[0], x: dr[1], y: dr[2] });
        }
        dropPrev = next; prevLen = D.length;
      },
      rec() { return REC; },
      get sync() { return { mode: syncMode, field: fieldMode }; },
//@@ reset
      reset() { spN = 0; elN = 0; fuN = 0; for (const d of deaths) d.t = -9; seenClient = new Map(); prevClient = new Map(); fuseGap.clear(); dropPrev = new Map(); prevLen = -1; snapE = []; goneE = []; },
//@@ snapd
      d: VFX2.netDrops(game.drops, game.drops.slice(0, 65).map(d => [d.kind === 'crate' ? 2 : (d.kind === 'fruit' ? 1 : 0), Math.round(d.x), Math.round(d.y), d.cid || 0])), // [VFX2FIX] 可选 d[4..5]
      vx: VFX2.netVer(), // [VFX2FIX] 可选：房主发了 ft[5..6] / d[4..5]，旧客机忽略
//@@ snaphook
    try { VFX2.onSnap(data); } catch (e) {} // [VFX2FIX] 客机：怪的增减、掉落新旧（字段或推断）
    for (const ft of (data.ft || [])) {
