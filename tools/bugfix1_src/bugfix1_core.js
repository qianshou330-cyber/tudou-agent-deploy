  // ===== [BUGFIX1] bugfix1 公共模块（F1–F6 共用开关与工具；?bugfix1=0 全关，?dtfix=0 只关 F1）=====
  // F1 低帧率慢动作：loop() 按帧间隔切片，每片 ≤0.05s、总共 ≤0.2s、最多 4 片；间隔 >0.5s（切后台回来）按原版只走 0.05s
  // F2 联机暂停：联机时暂停只开菜单不停游戏；菜单开着输入清零；切后台不暂停；客机 >1.5s 没快照显示等待横幅
  // F3 客机火箭溅射 / 自爆怪爆炸：房主 cb1NetFx kind 3 / 4（复用 cx 字段，老客机也能看到爆炸），新客机再补一圈环
  // F4 bulletart 预加载挂起：只在单人且角色已解锁时挂起，8 秒安全释放
  // F5 新老混玩：老房主分不清的子弹 / 敌弹画回旧版圆点；lobby / char 消息带可选版本戳 bv，不一致提示刷新
  // F6 联机灵魂：用新美术站立帧（沿用 revive.js 的半透明、蓝色染色和漂浮）
  const BF1 = (function () {
    let q = null; try { q = new URLSearchParams(location.search); } catch (e) {}
    const g = k => { try { return q ? q.get(k) : null; } catch (e) { return null; } };
    const on = g('bugfix1') !== '0';
    const B = {
      on, dt: on && g('dtfix') !== '0', coop: on, fx: on, hold: on, mix: on, soul: on,
      BV: 'bf1-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500,
      snapAt: 0, warned: {}, banner: null,
      st: { slices: 0, sliced: 0, maxRaw: 0, longGap: 0, coopMenu: 0, bannerOn: 0, bvWarn: 0, holdSkip: 0, hold8s: 0, cxRing: 0, soul: 0 }
    };
    // F1：返回本帧要走的切片数（调用方逐片 update）
    B.slice = function (raw) {
      if (!B.dt || !(raw > 0.05)) return null;
      if (raw > 0.5) { B.st.longGap++; return null; }
      if (raw > B.st.maxRaw) B.st.maxRaw = raw;
      return Math.min(0.2, raw);
    };
    // F2：联机菜单是否开着（以暂停层 DOM 为准，开波 / 商店等切层会自然关掉）
    B.menuOpen = function () {
      if (!B.coop) return false;
      try {
        if (!isCoopMode() || state !== 'playing') return false;
        const el = document.getElementById('pauseOverlay');
        return !!(el && el.classList.contains('active'));
      } catch (e) { return false; }
    };
    B.toggleCoopMenu = function () {
      if (B.menuOpen()) { setOverlay(null); return 'close'; }
      try { joy.active = false; joy.dx = 0; joy.dy = 0; } catch (e) {}
      try { Object.keys(keys).forEach(k => { keys[k] = false; }); } catch (e) {}
      try { cb1RefreshPause(); } catch (e) {}
      setOverlay('pauseOverlay');
      B.st.coopMenu++;
      return 'open';
    };
    B.onSnap = function () { B.snapAt = performance.now(); };
    function bannerEl() {
      if (B.banner) return B.banner;
      const d = document.createElement('div');
      d.id = 'bf1NetBanner';
      d.setAttribute('role', 'status');
      d.textContent = '房主网络不稳或已切到后台，等待中…';
      d.style.cssText = 'position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 64px);transform:translateX(-50%);z-index:60;padding:8px 14px;border-radius:999px;background:rgba(15,23,42,.86);color:#fde68a;font:600 13px/1.3 system-ui,sans-serif;border:1px solid rgba(253,230,138,.45);pointer-events:none;display:none;white-space:nowrap;box-shadow:0 4px 14px rgba(0,0,0,.35)';
      document.body.appendChild(d);
      B.banner = d;
      return d;
    }
    B.netWatch = function () {
      if (!B.coop) return;
      let show = false;
      try { show = net.mode === 'client' && state === 'playing' && !net.waitNextWave && B.snapAt > 0 && performance.now() - B.snapAt > B.STALL_MS; } catch (e) {}
      if (!show && !B.banner) return;
      const d = bannerEl(), want = show ? 'block' : 'none';
      if (d.style.display !== want) { d.style.display = want; if (show) B.st.bannerOn++; }
    };
    // F3：新客机给 kind 3（火箭溅射）/ 4（自爆怪）补一圈环
    B.cxRing = function (c) {
      if (!B.fx || !c) return;
      const k = c[3] | 0; if (k !== 3 && k !== 4) return;
      try {
        game.rings.push(k === 3
          ? { x: c[0], y: c[1], r: 10, maxR: c[2], color: '#fb923c', life: 0.26, maxLife: 0.26 }
          : { x: c[0], y: c[1], r: 10, maxR: c[2], color: '#ef4444', life: 0.3, maxLife: 0.3 });
        B.st.cxRing++;
      } catch (e) {}
    };
    // F4：bulletart 开局挂起条件
    B.mayHold = function () {
      if (!B.hold) return true;
      let kind = '';
      try { const L = window.__lobbyflow; kind = (L && L.ui && L.ui.intent && L.ui.intent.kind) || ''; } catch (e) {}
      if (kind && kind !== 'single') { B.st.holdSkip++; return false; }
      try { if (typeof cb1Unlocked === 'function' && !cb1Unlocked(selectedCharId)) { B.st.holdSkip++; return false; } } catch (e) {}
      return true;
    };
    // F5：版本戳比对（对方没带 bv = 老版本）
    B.checkBv = function (bv, who) {
      if (!B.mix || bv === B.BV) return;
      const k = String(who || '?');
      if (B.warned[k]) return;
      B.warned[k] = 1; B.st.bvWarn++;
      try { showToast('队友之间游戏版本不一致，请双方都刷新页面'); } catch (e) {}
    };
    try { window.__bugfix1 = B; } catch (e) {}
    return B;
  })();
  // ===== end [BUGFIX1] 公共模块 =====

