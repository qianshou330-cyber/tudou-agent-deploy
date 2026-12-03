  // ===== [VFX1] 枪口冒烟 + 抛壳重做（纯本地渲染，不进快照；不消耗 Math.random）=====
  // ?vfx=0 整体关闭，回到基线（sfx2/sfx1）的表现（旧抛壳、霰弹枪烟尘、SkillsGameFX 大弹壳）。
  // 左轮倒壳读 sfx2 的 wInst.cyl（每发 cyl=((cyl||0)%6)+1，cyl===6 时播 shot_pistol_last），第 6 发后倒出 6 颗。
  // 客机：优先用 sfx2 快照可选字段 sh（[[slot,kind(,1)],...]）知道谁开了哪种枪；房主没有 sh（sfx1 老房主）时才退回用子弹位置推断。
  // 上限：烟全场 32 股；壳全场 48 颗 + 8 个淡出位（硬上限 56）；每把枪限流；屏幕外不生成、不画。对象池预分配，不 splice。
  const VFX1 = (function () {
    let seed = 0x6C8E9CF5 >>> 0;
    function rnd() { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }
    function rr(a, b) { return a + rnd() * (b - a); }
    const OWN_CYL = __VFX1_OWN_CYL__; // apply_vfx1.py 按基线填：sfx2=false（读游戏自己的 cyl）；sfx1=true（基线没有 cyl，VFX1 按同一公式维护同一字段）
    let off = false;
    try { off = new URLSearchParams(location.search).get('vfx') === '0'; } catch (e) {}
    // 上限参数：池子按「高」档上限预分配；CAPS 是当前生效值，以后设置里「特效：低」直接调 setQuality('low') / setCaps() 调低即可（本批未接 UI）
    const SMOKE_MAX = 32, SHELL_MAX = 48, SHELL_FADE_SLOTS = 8, SHELL_HARD = SHELL_MAX + SHELL_FADE_SLOTS, PEND_MAX = 48;
    // 高档烟 24（池子 32）：4 人全冲锋枪实测 32 股时桌面 worst4 掉约 1–4 帧，24 股在噪声内；单人 6 把冲锋枪峰值只有 12 股，不受影响
    const PRESETS = { high: { smoke: 24, shells: 48, fadeSlots: 8 }, low: { smoke: 12, shells: 16, fadeSlots: 4 } };
    const CAPS = { smoke: PRESETS.high.smoke, shells: SHELL_MAX, fadeSlots: SHELL_FADE_SLOTS };
    const REVOLVER_CYL = 6; // 左轮写实版：每把左轮各自计数，打满 6 发一次倒出 6 颗壳（游戏本身没有弹匣/换弹，按 6 发轮转算）
    const SHELL_GROUND = 1.2, SHELL_FADE = 0.4, SHELL_FAST_FADE = 0.15, SHELL_G = 900;
    const MARGIN = 90;
    // 每种武器：烟（kind/size/life）、壳（null=不抛）、限流（秒）
    const W = {
      smg:     { smoke: 'puff', sz: 9,  life: 0.35, shell: 'smg',     delay: 0,    smokeGap: 0.2,  shellGap: 0.1 },
      pistol:  { smoke: 'puff', sz: 12, life: 0.45, shell: 'pistol',  delay: 0,    smokeGap: 0.12, shellGap: 0, dump: REVOLVER_CYL },
      shotgun: { smoke: 'puff2', sz: 14, life: 0.5, shell: 'shotgun', delay: 0.40, smokeGap: 0.12, shellGap: 0.1 },
      laser:   { smoke: 'spark', sz: 0, life: 0.15, shell: null,      delay: 0,    smokeGap: 0.12, shellGap: 0 },
      rocket:  { smoke: 'back', sz: 18, life: 0.5,  shell: null,      delay: 0,    smokeGap: 0.12, shellGap: 0 },
      watch:   { smoke: 'ring', sz: 0,  life: 0.12, shell: null,      delay: 0,    smokeGap: 0.12, shellGap: 0 }
    };
    const SHELL_DIM = { smg: [7, 3], pistol: [8.5, 3.4], shotgun: [10, 4.6] };
    // 对象池
    const sm = [], sh = [], pend = [];
    for (let i = 0; i < SMOKE_MAX; i++) sm.push({});
    for (let i = 0; i < SHELL_HARD; i++) sh.push({});
    for (let i = 0; i < PEND_MAX; i++) pend.push({});
    let smN = 0, shN = 0, pendN = 0, now = 0, shellSeq = 0;
    const st = { smokePeak: 0, shellPeak: 0, fadingPeak: 0, smokeSkipCap: 0, shellSkipCap: 0, shellFastFade: 0, smokeThrottled: 0, shellThrottled: 0, offscreenSkip: 0, revolverDumps: 0, shFires: 0, fires: 0, clientFires: 0 };
    const gapHost = new WeakMap();   // wInst -> {s, c}
    const gapClient = new Map();     // 'slot:wi:id' -> {s, c, f}
    // 预渲染贴图（4 倍分辨率）
    let SPR = null, BM = null; // BM：绘制开始时的画布矩阵
    function mk(w, h, fn, k) { k = k || 4; const c = document.createElement('canvas'); c.width = Math.ceil(w * k); c.height = Math.ceil(h * k); const g = c.getContext('2d'); g.scale(k, k); fn(g); return c; }
    function buildSprites() {
      SPR = {};
      // 烟团：参照 FEEL1 白烟画法（黑描边 + 白团 + 浅灰阴影），半径 R=12，画布 32×32
      SPR.puff = mk(32, 32, (g) => {
        const R = 10, cx = 16, cy = 16;
        const P = [[0, 0, 1], [-0.62, 0.2, 0.68], [0.6, 0.18, 0.7], [0.08, -0.5, 0.64]];
        g.fillStyle = '#141118'; g.beginPath();
        for (const q of P) { g.moveTo(cx + q[0] * R + q[2] * R + 1.6, cy + q[1] * R); g.arc(cx + q[0] * R, cy + q[1] * R, q[2] * R + 1.6, 0, Math.PI * 2); }
        g.fill();
        g.fillStyle = '#f1f5f9'; g.beginPath();
        for (const q of P) { g.moveTo(cx + q[0] * R + q[2] * R, cy + q[1] * R); g.arc(cx + q[0] * R, cy + q[1] * R, q[2] * R, 0, Math.PI * 2); }
        g.fill();
        g.fillStyle = 'rgba(203,213,225,0.9)'; g.beginPath(); g.arc(cx + R * 0.12, cy + R * 0.3, R * 0.42, 0, Math.PI * 2); g.fill();
      }, 2); // 烟贴图 2 倍（64px）：绘制时缩放采样更便宜，DPR2 下也够清楚
      const shell = (len, wd, body, cap) => mk(len + 4, wd + 4, (g) => {
        g.translate(2, 2);
        g.fillStyle = '#141118'; g.beginPath(); g.roundRect(-1, -1, len + 2, wd + 2, (wd + 2) / 2.6); g.fill();
        g.fillStyle = body; g.beginPath(); g.roundRect(0, 0, len, wd, wd / 2.6); g.fill();
        if (cap) { g.fillStyle = cap; g.fillRect(0, 0, len * 0.28, wd); }
        g.fillStyle = 'rgba(255,255,255,0.55)'; g.fillRect(len * 0.32, wd * 0.18, len * 0.5, Math.max(0.7, wd * 0.22));
      });
      SPR.smg = shell(7, 3, '#e0a83a', '#b7791f');
      SPR.pistol = shell(8.5, 3.4, '#d97706', '#92400e');
      SPR.shotgun = shell(10, 4.6, '#dc2626', '#fbbf24');
    }
    function camOK(x, y, m) {
      const c = game.camera || { x: 0, y: 0 };
      return Math.abs(x - c.x) <= viewW / 2 + (m || MARGIN) && Math.abs(y - c.y) <= viewH / 2 + (m || MARGIN);
    }
    function addSmoke(kind, x, y, ang, sz, life) {
      if (smN >= CAPS.smoke) { st.smokeSkipCap++; return null; } // 满了不生成，不删旧的（避免旧烟突然消失）
      const s = sm[smN++];
      s.kind = kind; s.x = x; s.y = y; s.ang = ang; s.sz = sz; s.life = life; s.max = life; s.rot = rr(-0.5, 0.5);
      const sp = kind === 'back' ? rr(30, 50) : rr(28, 46);
      s.vx = Math.cos(ang) * sp; s.vy = Math.sin(ang) * sp - rr(6, 14);
      if (smN > st.smokePeak) st.smokePeak = smN;
      return s;
    }
    function spawnSmoke(id, mx, my, ang, wx, wy) {
      const cfg = W[id];
      if (cfg.smoke === 'puff') addSmoke('puff', mx, my, ang, cfg.sz, cfg.life);
      else if (cfg.smoke === 'puff2') {
        const a1 = addSmoke('puff', mx, my, ang + 0.35, cfg.sz, cfg.life);
        const a2 = addSmoke('puff', mx, my, ang - 0.35, cfg.sz * 0.8, cfg.life * 0.9);
        if (a1) { a1.vx *= 1.4; a1.vy *= 1.4; } if (a2) { a2.vx *= 1.4; a2.vy *= 1.4; }
      } else if (cfg.smoke === 'back') addSmoke('puff', wx - Math.cos(ang) * 14, wy - Math.sin(ang) * 14, ang + Math.PI, cfg.sz, cfg.life);
      else if (cfg.smoke === 'spark') addSmoke('spark', mx, my, ang, 0, cfg.life);
      else if (cfg.smoke === 'ring') addSmoke('ring', mx, my, ang, 0, cfg.life);
    }
    function addShell(kind, x, y, ang, ownerY) {
      if (shN >= CAPS.shells + CAPS.fadeSlots) { st.shellSkipCap++; return; }
      let normal = 0, fading = 0, oi = -1, ob = Infinity;
      for (let i = 0; i < shN; i++) { const s = sh[i]; if (s.fast) fading++; else { normal++; if (s.seq < ob) { ob = s.seq; oi = i; } } }
      if (normal >= CAPS.shells) {
        if (fading >= CAPS.fadeSlots || oi < 0) { st.shellSkipCap++; return; }
        const o = sh[oi]; o.fast = true; o.fadeT = SHELL_FAST_FADE; st.shellFastFade++; fading++;
      }
      const s = sh[shN++];
      const side = Math.cos(ang) >= 0 ? 1 : -1;
      const ea = ang - Math.PI / 2 * side + rr(-0.35, 0.35) + Math.PI * 0.12 * side; // 侧后方
      const sp = rr(80, 140);
      // 落点在持枪人脚下那条线（俯视下的地面），从枪的位置（高度 z）落下
      const gy = (ownerY != null ? Math.max(ownerY + 24, y + 6) : y + 20) + rr(-4, 8);
      s.kind = kind; s.x = x; s.y = gy; s.z = gy - y; s.vx = Math.cos(ea) * sp; s.vy = Math.sin(ea) * sp * 0.5;
      s.vz = rr(100, 140); s.rot = rr(0, 6.28); s.vrot = rr(-16, 16) ; s.bounces = 0; s.ground = false; s.gt = 0;
      s.fast = false; s.fadeT = 0; s.seq = shellSeq++;
      if (shN > st.shellPeak) st.shellPeak = shN;
      if (fading > st.fadingPeak) st.fadingPeak = fading;
    }
    function queueShell(kind, delay, ref, refMode, ox, oy, ang) { // ox/oy：相对持枪人的偏移
      if (pendN >= PEND_MAX) { st.shellSkipCap++; return; }
      const p = pend[pendN++];
      p.kind = kind; p.t = delay; p.ref = ref; p.mode = refMode; p.ox = ox; p.oy = oy; p.ang = ang;
    }
    function refPos(p) {
      if (!p.ref) return [p.ox, p.oy, null];
      return p.mode === 'interp' ? [p.ref.rx + p.ox, p.ref.ry + p.oy, p.ref.ry] : [p.ref.x + p.ox, p.ref.y + p.oy, p.ref.y];
    }
    // 通用开火：x,y = 武器位置；gap = 限流记录
    // dumpNow：左轮这一发是第 6 发（由调用方按 cyl / sh 的收尾标记判断）
    function fire(id, wx, wy, ang, gap, owner, ownerMode, dumpNow) {
      const cfg = W[id];
      if (!cfg) return;
      st.fires++;
      if (!camOK(wx, wy)) { st.offscreenSkip++; return; }
      const mx = wx + Math.cos(ang) * 22, my = wy + Math.sin(ang) * 22;
      if (now - gap.s >= cfg.smokeGap) { gap.s = now; spawnSmoke(id, mx, my, ang, wx, wy); } else st.smokeThrottled++;
      if (cfg.dump) {
        if (dumpNow) {
          st.revolverDumps++;
          const ox = owner ? wx - (ownerMode === 'interp' ? owner.rx : owner.x) : wx, oy = owner ? wy - (ownerMode === 'interp' ? owner.ry : owner.y) : wy;
          for (let k = 0; k < cfg.dump; k++) queueShell(cfg.shell, 0.1 + k * 0.035 + rr(0, 0.025), owner || null, owner ? ownerMode : '', ox + rr(-3, 3), oy + rr(-3, 3), ang + rr(-0.6, 0.6));
        }
      } else if (cfg.shell) {
        if (now - gap.c >= cfg.shellGap) {
          gap.c = now;
          if (cfg.delay > 0) {
            if (owner) queueShell(cfg.shell, cfg.delay, owner, ownerMode, wx - (ownerMode === 'interp' ? owner.rx : owner.x), wy - (ownerMode === 'interp' ? owner.ry : owner.y), ang);
            else queueShell(cfg.shell, cfg.delay, null, '', wx, wy, ang);
          } else addShell(cfg.shell, wx, wy, ang, owner ? (ownerMode === 'interp' ? owner.ry : owner.y) : null);
        } else st.shellThrottled++;
      }
    }
    function nearestOwner(x, y) {
      let best = null, bd = 80;
      const cand = [game.player].concat(game.allies || []);
      for (const o of cand) { if (!o) continue; const d = Math.hypot(o.x - x, o.y - y); if (d < bd) { bd = d; best = o; } }
      return best;
    }
    const rr0 = new Map(); // 客机 sh 路径：同种多把枪的轮转指针
    // 客机：在插值后的玩家位置（与客机画武器同一半径 37）生成烟壳
    function spawnClient(pl, wi, n, id, ang, last, g) {
      const ip = net.interpPlayers && net.interpPlayers[pl[0]];
      const oA = (Math.PI * 2 * wi) / Math.max(1, n) - Math.PI / 2;
      const rx = ip ? ip.rx : pl[2], ry = ip ? ip.ry : pl[3];
      const key = pl[0] + ':' + wi + ':' + id;
      if (!g) { g = gapClient.get(key); if (!g) { g = { s: -9, c: -9, f: -9, cyl: 0 }; gapClient.set(key, g); } }
      fire(id, rx + Math.cos(oA) * 37, ry + Math.sin(oA) * 37, ang, g, ip || null, 'interp', last);
    }
    const api = {
      on: !off,
      W, st, SMOKE_MAX, SHELL_MAX, SHELL_FADE_SLOTS, CAPS, PRESETS, REVOLVER_CYL,
      // 以后「特效：高/低」开关用：setQuality('low') 或 setCaps({ smoke, shells, fadeSlots })，不超过预分配上限
      setCaps(o) { o = o || {}; if (o.smoke != null) CAPS.smoke = Math.max(0, Math.min(SMOKE_MAX, o.smoke | 0)); if (o.shells != null) CAPS.shells = Math.max(0, Math.min(SHELL_MAX, o.shells | 0)); if (o.fadeSlots != null) CAPS.fadeSlots = Math.max(0, Math.min(SHELL_FADE_SLOTS, o.fadeSlots | 0)); return Object.assign({}, CAPS); },
      setQuality(q) { return api.setCaps(PRESETS[q] || PRESETS.high); },
      counts() {
        let fading = 0; for (let i = 0; i < shN; i++) if (sh[i].fast) fading++;
        return { smoke: smN, shells: shN, shellsNormal: shN - fading, shellsFading: fading, pending: pendN };
      },
      reset() { smN = 0; shN = 0; pendN = 0; gapClient.clear(); rr0.clear(); },
      // 房主/单机：fireWeapon 里调用
      onFire(wInst, id, wx, wy) {
        if (!api.on || !W[id]) return;
        let g = gapHost.get(wInst); if (!g) { g = { s: -9, c: -9 }; gapHost.set(wInst, g); }
        let dump = false;
        if (id === 'pistol') {
          if (OWN_CYL) wInst.cyl = ((wInst.cyl || 0) % 6) + 1; // 仅 sfx1 基线：与 sfx2 同一公式、同一字段
          dump = wInst.cyl === 6;
        }
        fire(id, wx, wy, wInst.angle || 0, g, nearestOwner(wx, wy), 'obj', dump);
      },
      // 客机：快照里的玩家行（p）给位置和武器角度；sh 给「谁、开了哪种枪、是不是左轮第 6 发」。不改协议。
      onClientSnap(data) {
        if (!api.on || !data || net.mode !== 'client') return;
        const rows = data.p || [];
        if (Array.isArray(data.sh)) { // sfx2 房主：直接用 sh（与 SFX.playNet 补播枪声同一来源）
          for (const e of data.sh) {
            if (!e) continue;
            const slot = e[0]; let kind = e[1];
            const last = kind === 'pistol_last' || (kind === 'pistol' && !!e[2]); // 与 SFX.playNet 判定第 6 发一致
            if (kind === 'pistol_last') kind = 'pistol';
            if (!W[kind]) continue; // 炮台、近战没有烟壳
            let pl = null; for (const r of rows) if (r[0] === slot) { pl = r; break; }
            if (!pl || pl[11]) continue;
            const wpns = pl[12] || []; const n = wpns.length; if (!n) continue;
            // 同一玩家同种枪有多把时轮流分配到各把枪口（sh 不带武器序号）
            const rk = slot + ':' + kind; let c = rr0.get(rk) || 0; let wi = -1;
            for (let t = 0; t < n; t++) { const k = (c + t) % n; if (wpns[k][0] === kind) { wi = k; break; } }
            if (wi < 0) continue;
            rr0.set(rk, wi + 1);
            st.clientFires++; st.shFires++;
            spawnClient(pl, wi, n, kind, wpns[wi][2] || 0, last);
          }
          return;
        }
        // 老房主（没有 sh 字段，如 sfx1）：退回用快照子弹位置推断；左轮按同一公式在本地每把各自数 6 发
        const bl = data.b || [];
        if (!bl.length) return;
        for (const pl of rows) {
          if (pl[11]) continue;
          const wpns = pl[12] || [];
          for (let wi = 0; wi < wpns.length; wi++) {
            const wid = wpns[wi][0], wang = wpns[wi][2] || 0;
            const def = WEAPONS[wid];
            if (!def || def.type !== 'ranged' || !W[wid]) continue;
            const oA = (Math.PI * 2 * wi) / Math.max(1, wpns.length) - Math.PI / 2;
            const hx = pl[2] + Math.cos(oA) * 34, hy = pl[3] + Math.sin(oA) * 34;
            const maxD = 16 + (def.speed || 700) * 0.055 + 10;
            const tol = (def.spread || 0) / 2 + 0.28;
            let hit = false;
            for (let k = 0; k < bl.length && !hit; k++) {
              const b = bl[k];
              const dx = b[0] - hx, dy = b[1] - hy, d = Math.hypot(dx, dy);
              if (d < 6 || d > maxD) continue;
              let da = Math.atan2(dy, dx) - wang; da = Math.atan2(Math.sin(da), Math.cos(da));
              if (Math.abs(da) > tol) continue;
              if (wid === 'laser') { if ((b[3] || 0) < 5.5) continue; }
              else if (b[2] !== def.color) continue;
              hit = true;
            }
            if (!hit) continue;
            const key = pl[0] + ':' + wi + ':' + wid;
            let g = gapClient.get(key); if (!g) { g = { s: -9, c: -9, f: -9, cyl: 0 }; gapClient.set(key, g); }
            if (now - g.f < 0.07) continue;
            g.f = now; st.clientFires++;
            let last = false;
            if (wid === 'pistol') { g.cyl = ((g.cyl || 0) % 6) + 1; last = g.cyl === 6; }
            spawnClient(pl, wi, wpns.length, wid, wang, last, g);
          }
        }
      },
      update(dt) {
        if (!api.on) return;
        now += dt;
        for (let i = pendN - 1; i >= 0; i--) {
          const p = pend[i]; p.t -= dt;
          if (p.t <= 0) {
            const xy = refPos(p);
            if (camOK(xy[0], xy[1])) addShell(p.kind, xy[0], xy[1], p.ang, xy[2]); else st.offscreenSkip++;
            const last = pend[--pendN]; pend[pendN] = p; pend[i] = last;
          }
        }
        const kd = Math.exp(-3.2 * dt);
        for (let i = smN - 1; i >= 0; i--) {
          const s = sm[i]; s.life -= dt;
          if (s.life <= 0) { const last = sm[--smN]; sm[smN] = s; sm[i] = last; continue; }
          s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= kd; s.vy = s.vy * kd - 14 * dt;
        }
        for (let i = shN - 1; i >= 0; i--) {
          const s = sh[i];
          let dead = false;
          if (s.fast) { s.fadeT -= dt; if (s.fadeT <= 0) dead = true; }
          if (!dead && !s.ground) {
            s.x += s.vx * dt; s.y += s.vy * dt; s.z += s.vz * dt; s.vz -= SHELL_G * dt; s.rot += s.vrot * dt;
            if (s.z <= 0 && s.vz < 0) {
              s.z = 0;
              if (s.bounces < 2 && -s.vz > 55) { s.vz = -s.vz * 0.36; s.vx *= 0.5; s.vy *= 0.5; s.vrot *= 0.45; s.bounces++; }
              else { s.ground = true; s.vx = s.vy = s.vz = 0; s.gt = 0; }
            }
          } else if (!dead) {
            s.gt += dt;
            if (s.gt >= SHELL_GROUND + SHELL_FADE) dead = true;
          }
          if (!dead && !camOK(s.x, s.y, 200)) dead = true; // 滚出屏幕就回收
          if (dead) { const last = sh[--shN]; sh[shN] = s; sh[i] = last; }
        }
      },
      _drawShell(c, s) {
        const spr = SPR[s.kind]; if (!spr) return;
        let a = 1;
        if (s.fast) a = Math.max(0, s.fadeT / SHELL_FAST_FADE);
        else if (s.ground && s.gt > SHELL_GROUND) a = Math.max(0, 1 - (s.gt - SHELL_GROUND) / SHELL_FADE);
        if (a <= 0.01) return;
        const dim = SHELL_DIM[s.kind];
        c.globalAlpha = a;
        // 不用 save/restore（每颗都拷一遍整套画布状态太贵）：直接在基准矩阵上叠平移+旋转
        const m = BM, cs = Math.cos(s.rot), sn = Math.sin(s.rot), tx = s.x, ty = s.y - s.z;
        c.setTransform(m.a * cs + m.c * sn, m.b * cs + m.d * sn, m.c * cs - m.a * sn, m.d * cs - m.b * sn, m.a * tx + m.c * ty + m.e, m.b * tx + m.d * ty + m.f);
        c.drawImage(spr, -dim[0] / 2 - 2, -dim[1] / 2 - 2, dim[0] + 4, dim[1] + 4);
      },
      // 地面层（怪物下面）：已落地的壳
      drawGround(c) {
        if (!api.on || !shN) return;
        if (!SPR) buildSprites();
        const a0 = c.globalAlpha; BM = c.getTransform();
        for (let i = 0; i < shN; i++) { const s = sh[i]; if (s.ground && camOK(s.x, s.y, 20)) api._drawShell(c, s); }
        c.setTransform(BM); c.globalAlpha = a0;
      },
      // 空中层（角色/枪口火光之上、子弹之下）：飞行中的壳 + 烟
      drawAir(c) {
        if (!api.on || (!shN && !smN)) return;
        if (!SPR) buildSprites();
        const a0 = c.globalAlpha; BM = c.getTransform();
        for (let i = 0; i < shN; i++) { const s = sh[i]; if (!s.ground && camOK(s.x, s.y, 20)) api._drawShell(c, s); }
        c.setTransform(BM);
        for (let i = 0; i < smN; i++) {
          const s = sm[i];
          if (!camOK(s.x, s.y, 40)) continue;
          const p = 1 - s.life / s.max;
          if (s.kind === 'puff') {
            const e = 1 - (1 - p) * (1 - p);
            const R = s.sz * (0.7 + 0.9 * e);
            const al = 0.9 * Math.pow(1 - p, 1.1);
            if (al < 0.04) continue; // 快消失的烟不画
            c.globalAlpha = al;
            const m = BM, r = s.rot + p * 0.6, cs = Math.cos(r), sn = Math.sin(r);
            c.setTransform(m.a * cs + m.c * sn, m.b * cs + m.d * sn, m.c * cs - m.a * sn, m.d * cs - m.b * sn, m.a * s.x + m.c * s.y + m.e, m.b * s.x + m.d * s.y + m.f);
            c.drawImage(SPR.puff, -R * 1.6, -R * 1.6, R * 3.2, R * 3.2);
            c.setTransform(m);
          } else if (s.kind === 'spark') {
            c.globalAlpha = 1 - p;
            c.fillStyle = '#67e8f9'; c.strokeStyle = '#141118'; c.lineWidth = 1.2;
            for (let k = -1; k <= 1; k += 2) {
              const a = s.ang + k * 1.2, d = 6 + p * 14;
              const x = s.x + Math.cos(a) * d, y = s.y + Math.sin(a) * d, z = 2.6 * (1 - p * 0.5);
              c.fillRect(x - z, y - z, z * 2, z * 2); c.strokeRect(x - z, y - z, z * 2, z * 2);
            }
          } else if (s.kind === 'ring') {
            c.globalAlpha = 0.9 * (1 - p);
            c.strokeStyle = '#f8fafc'; c.lineWidth = 2;
            c.beginPath(); c.arc(s.x, s.y, 3 + p * 8, 0, Math.PI * 2); c.stroke();
          }
        }
        c.setTransform(BM); c.globalAlpha = a0;
      }
    };
    try { window.__vfx1 = api; } catch (e) {}
    return api;
  })();

