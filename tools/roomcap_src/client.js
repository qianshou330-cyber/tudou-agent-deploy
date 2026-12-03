  // ===== [ROOMCAP] 联机房间上限排队 + 结算页「返回房间」 =====
  function roomcapShowQueue(msg, ws) {
    const ahead = Math.max(0, (msg && msg.ahead) | 0);
    const text = `房间繁忙，排队等待中，前面还有 ${ahead} 人`;
    const box = document.getElementById('roomQueueBox');
    const view = document.getElementById('lobbyRoomView');
    if (box) box.style.display = 'block';
    if (view) view.classList.add('rc-queued');
    const t = document.getElementById('roomQueueText'); if (t) t.textContent = text;
    document.getElementById('netStatusText').textContent = ''; // 排队提示只在橙色面板里显示一次，状态行排队时隐藏
    document.getElementById('roomCodeDisplay').textContent = '----';
    net.rcQueued = true;
    if (ws && !ws._rcQ) { ws._rcQ = true; ws.addEventListener('close', () => roomcapHideQueue()); }
  }
  function roomcapHideQueue() {
    net.rcQueued = false;
    const box = document.getElementById('roomQueueBox'); if (box) box.style.display = 'none';
    const view = document.getElementById('lobbyRoomView'); if (view) view.classList.remove('rc-queued');
  }
  function roomcapCancelQueue() {
    try { if (net.ws && net.ws.readyState === 1) net.ws.send(JSON.stringify({ type: '_queue_cancel' })); } catch (e) {}
    roomcapHideQueue();
    resetNet();
    document.getElementById('lobbyEntryView').style.display = 'block';
    document.getElementById('lobbyRoomView').style.display = 'none';
    showToast('已取消排队');
  }
  function roomcapWatchWs(ws) {
    if (!ws || ws._rcW) return;
    ws._rcW = true;
    ws.addEventListener('close', ev => {
      if (ev.code !== 4006 || net.ws !== ws && net.ws) return;
      setTimeout(() => {
        const t = '房间长时间无操作，已自动关闭以释放名额，请重新开房';
        document.getElementById('netStatusText').textContent = t;
        showToast(t);
        const rb = document.getElementById('backRoomBtn'); if (rb) rb.style.display = 'none';
      }, 0);
    });
  }
  function roomcapMarkGameEnd() {
    const rb = document.getElementById('backRoomBtn');
    const rs = document.getElementById('restartBtn');
    const coop = isCoopMode() && net.ws && net.ws.readyState === 1;
    if (rb) rb.style.display = coop ? 'block' : 'none';
    // 联机时「返回房间」放到按钮区最前（主要操作）。chars_b1 的 cb1RenderEnd 随后会把其它按钮依次 append 到末尾，不影响它在最前；单人时它隐藏，单人顺序不变
    if (coop && rb && rb.parentNode && rb.parentNode.firstElementChild !== rb) rb.parentNode.insertBefore(rb, rb.parentNode.firstElementChild);
    if (rs) rs.style.display = isCoopMode() ? 'none' : '';
    if (!isCoopMode()) return;
    net.rcAfter = true;
    net.rcSelfBack = false;
    net.rcHostBack = false;
    net.rcBack = new Set();
    net.rcAtEnd = new Set((net.roster || []).filter(r => !r.isBot && r.peerId).map(r => r.peerId));
    net.rcPending = [];
  }
  function roomcapResetAfter() {
    net.rcAfter = false;
    net.rcSelfBack = false;
    net.rcBack = new Set();
    net.rcAtEnd = new Set();
    net.rcPending = [];
  }
  function roomcapPendingSlots() {
    if (net.mode !== 'host' || !net.rcAfter) return [];
    return (net.roster || []).filter(r => !r.isBot && r.peerId && net.rcAtEnd && net.rcAtEnd.has(r.peerId) && !(net.rcBack && net.rcBack.has(r.peerId))).map(r => r.slot);
  }
  function roomcapBroadcastState() {
    if (net.mode !== 'host') return;
    const msg = { type: 'room_state', pending: roomcapPendingSlots(), hostBack: !!net.rcHostBack };
    Object.values(net.conns).forEach(c => { try { c.conn.send(msg); } catch (e) {} });
  }
  function roomcapSlotTag(i) {
    const base = i === 0 ? '房主' : '已就绪';
    if (!net.rcAfter) return base;
    if (i === 0) {
      const hb = net.mode === 'host' ? net.rcHostBack : net.rcHostBack;
      return hb ? '房主 · 已回房间' : '房主 · 结算中';
    }
    if (net.mode === 'client' && i === net.mySlot) return net.rcSelfBack ? '已回房间' : '结算中';
    const pending = net.mode === 'host' ? roomcapPendingSlots() : (net.rcPending || []);
    return pending.includes(i) ? '结算中' : '已回房间';
  }
  function roomcapLobbyText() {
    if (!net.rcAfter) return '';
    if (net.mode === 'host') {
      const p = roomcapPendingSlots();
      if (!Object.keys(net.conns || {}).length) return `已回到房间 ${net.roomCode}。队友已离开，可以把房号发给好友重新加入，或直接「全员出击」`;
      return p.length ? `已回到房间 ${net.roomCode}。${p.map(s => 'P' + (s + 1)).join('、')} 还在结算页，可以等一等，也可以直接「全员出击」` : `已回到房间 ${net.roomCode}，队友都在，点「全员出击」再开一局`;
    }
    return net.rcHostBack ? `已回到房间 ${net.roomCode}，房主已回房，等待房主开局…` : `已回到房间 ${net.roomCode}，房主还在结算页，回来后会开局…`;
  }
  function roomcapOnPeerBack(peerId) {
    if (net.mode !== 'host') return;
    if (!net.rcBack) net.rcBack = new Set();
    net.rcBack.add(peerId);
    roomcapBroadcastState();
    const m = (net.roster || []).find(r => r.peerId === peerId);
    if (state === 'title' && net.rcHostBack) {
      renderLobbySlots();
      const t = roomcapLobbyText(); if (t) document.getElementById('netStatusText').textContent = t;
    }
    showToast(`${m ? m.name : '队友'} 已回到房间`);
  }
  function roomcapOnState(data) {
    net.rcPending = Array.isArray(data.pending) ? data.pending : [];
    const wasBack = net.rcHostBack;
    net.rcHostBack = !!data.hostBack;
    if (state === 'title' && net.rcSelfBack) {
      renderLobbySlots();
      const t = roomcapLobbyText(); if (t) document.getElementById('netStatusText').textContent = t;
      if (!wasBack && net.rcHostBack) showToast('房主已回到房间');
    }
  }
  function roomcapBackToRoom() {
    if (!isCoopMode() || !net.ws || net.ws.readyState !== 1) {
      showToast('与房间的连接已断开，请重新开房或输入房号加入');
      resetNet();
      state = 'title';
      document.getElementById('lobbyEntryView').style.display = 'block';
      document.getElementById('lobbyRoomView').style.display = 'none';
      setOverlay('lobbyOverlay');
      return;
    }
    endlessMode = false;
    stopCoopCountdown();
    net.hostReady = false;
    net.readyPeers = new Set();
    net.clientReady = false;
    net.remoteReadyInfo = null;
    net.waitNextWave = false;
    updateCoopCountdownBanners();
    if (net.mode === 'host') {
      net.rcHostBack = true;
      broadcastLobby();
      roomcapBroadcastState();
      returnToCoopLobby(roomcapLobbyText(), '已返回房间');
    } else {
      net.rcSelfBack = true;
      try { net.ws.send(JSON.stringify({ type: '_room_back' })); } catch (e) {}
      returnToCoopLobby(roomcapLobbyText(), '已返回房间');
    }
  }
  function roomcapLeaveRoom() {
    // 在结算页离开房间：房主先交出房主身份（中继会交给最早回房的人），不踢其他人
    try {
      if (net.mode === 'host' && net.ws && net.ws.readyState === 1) {
        Object.values(net.conns).forEach(c => { try { c.conn.open = false; } catch (e) {} });
        net.conns = {};
        net.ws.send(JSON.stringify({ type: '_resign' }));
      }
    } catch (e) {}
    resetNet();
    roomcapResetAfter();
  }

  // 测试钩子：只有地址带 ?rctest=1 才挂出来，用于自动测试/演示里直接触发「全员阵亡」结算
  try { if (/(?:^|[?&])rctest=1(?:&|$)/.test(location.search || '')) window.__rctest = { gameOver: (v) => triggerGameOver(!!v), net: () => net, state: () => state }; } catch (e) {}

