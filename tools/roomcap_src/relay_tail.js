// [ROOMCAP] 房间上限 + 排队 + 释放。配置项（环境变量）：
//   MAX_ROOMS     同时进行中的联机房间上限，默认 30
//   ROOM_IDLE_MS  空房超时：房间内连续这么久没有任何非心跳消息就关闭并释放名额，默认 600000（10 分钟）
//   HEARTBEAT_MS  心跳间隔：两次心跳都没回 pong 的连接判为断线，默认 15000
const MAX_ROOMS = Math.max(1, parseInt(process.env.MAX_ROOMS || '30', 10) || 30);
const ROOM_IDLE_MS = Math.max(1000, parseInt(process.env.ROOM_IDLE_MS || '600000', 10) || 600000);
const HEARTBEAT_MS = Math.max(500, parseInt(process.env.HEARTBEAT_MS || '15000', 10) || 15000);
const queue = []; // 排队中的房主连接（先到先得）
const roomMeta = new Map(); // room -> { openedAt, lastActive }
const counters = { opened: 0, released: { ended: 0, dropped: 0, idle: 0 }, enqueued: 0, promoted: 0, cancelled: 0 };
const logEv = (ev, o) => { try { console.log(JSON.stringify({ t: new Date().toISOString(), ev, ...(o || {}), active: rooms.size, queued: queue.length })); } catch (e) {} };
const reserved = (r) => queue.some((q) => q.meta.room === r);
const touch = (r) => { const m = roomMeta.get(r); if (m) m.lastActive = Date.now(); };

function sendQueuePositions() {
  queue.forEach((q, i) => send(q, { type: '_sys', event: 'queued', room: q.meta.room, ahead: i, pos: i + 1, cap: MAX_ROOMS, active: rooms.size, queued: queue.length }));
}

function openHostRoom(ws, room) {
  if (!rooms.has(room)) rooms.set(room, new Set());
  rooms.get(room).add(ws);
  roomMeta.set(room, { openedAt: Date.now(), lastActive: Date.now() });
  counters.opened++;
  ws.meta = { role: 'host', peerId: '', joinedAt: Date.now(), room };
  send(ws, { type: '_sys', event: 'created', room, hint: HINT, colo: '', country: '', label: LABEL });
  logEv('room_open', { room });
}

function pumpQueue() {
  let changed = false;
  while (queue.length && rooms.size < MAX_ROOMS) {
    const q = queue.shift(); changed = true;
    if (q.readyState !== 1) continue;
    counters.promoted++;
    logEv('queue_promote', { room: q.meta.room, waitedMs: Date.now() - q.meta.queuedAt });
    openHostRoom(q, q.meta.room);
  }
  if (changed) sendQueuePositions();
}

function releaseRoom(room, reason) {
  if (!rooms.has(room)) return;
  rooms.delete(room); roomMeta.delete(room);
  counters.released[reason] = (counters.released[reason] || 0) + 1;
  logEv('room_release', { room, reason });
  pumpQueue();
}

function removeFromQueue(ws, why) {
  const i = queue.indexOf(ws); if (i < 0) return false;
  queue.splice(i, 1);
  if (why === 'cancel') counters.cancelled++;
  logEv('queue_leave', { room: ws.meta.room, why });
  sendQueuePositions();
  return true;
}

function onConn(ws, room, role) {
  const info = { hint: HINT, colo: '', country: '', label: LABEL };
  ws.meta = { role: 'pending', room };
  ws.isAlive = true;
  ws.on('pong', () => { ws.isAlive = true; });
  ws.on('error', () => {});
  if (role === 'host') {
    if (hosts(room).length > 0 || reserved(room)) { send(ws, { type: '_sys', event: 'error', code: 'room_taken' }); ws.close(4003, 'room_taken'); return; }
    if (!rooms.has(room) && rooms.size >= MAX_ROOMS) {
      ws.meta = { role: 'queued', room, queuedAt: Date.now() };
      queue.push(ws); counters.enqueued++;
      logEv('queue_add', { room });
      sendQueuePositions();
    } else {
      openHostRoom(ws, room);
    }
  } else {
    // 加入已有房间不受上限限制：不会增加房间数
    if (hosts(room).length === 0) { send(ws, { type: '_sys', event: 'error', code: 'room_not_found' }); ws.close(4001, 'room_not_found'); return; }
    if (live(room).length >= 4) { send(ws, { type: '_sys', event: 'error', code: 'room_full' }); ws.close(4002, 'room_full'); return; }
    rooms.get(room).add(ws);
    const peerId = crypto.randomUUID();
    ws.meta = { role: 'guest', peerId, joinedAt: Date.now(), room };
    touch(room);
    send(ws, { type: '_sys', event: 'joined', room, peerId, ...info });
    for (const h of hosts(room)) send(h, { type: '_sys', event: 'peer-join', peerId });
  }
  ws.on('message', (data, isBinary) => {
    let msg; try { msg = JSON.parse(isBinary ? Buffer.from(data).toString('utf8') : data.toString()); } catch (e) { return; }
    if (msg && msg.type === '_ping') { send(ws, { type: '_pong', t: msg.t || 0 }); return; }
    if (ws.meta.role === 'queued') {
      if (msg && msg.type === '_queue_cancel') { removeFromQueue(ws, 'cancel'); ws.meta.role = 'left'; send(ws, { type: '_sys', event: 'queue_cancelled' }); try { ws.close(4007, 'queue_cancelled'); } catch (e) {} }
      return;
    }
    const r = ws.meta.room;
    if (ws.meta.role === 'host') {
      touch(r);
      if (msg && (msg.type === '_resign' || msg.type === '_host_leave')) { promoteFrom(r, ws); try { ws.meta.role = 'left'; ws.close(4000, 'resigned'); } catch (e) {} return; }
      if (msg && msg.type === '_kick' && msg.to) { for (const g of guests(r)) if (g.meta.peerId === msg.to) try { g.close(4005, 'kicked'); } catch (e) {} return; }
      const payload = msg && Object.prototype.hasOwnProperty.call(msg, 'data') ? msg.data : msg;
      if (payload && payload.type === 'start') for (const g of guests(r)) g.meta.backAt = 0; // 新一局开始：清掉上一局的回房记录
      const out = JSON.stringify({ type: '_data', data: payload });
      for (const g of guests(r)) if (!msg.to || g.meta.peerId === msg.to) { try { g.send(out); } catch (e) {} }
      return;
    }
    if (ws.meta.role !== 'guest') return;
    touch(r);
    if (msg && msg.type === '_room_back') ws.meta.backAt = Date.now(); // [ROOMCAP] 结算页「返回房间」：记下回房先后，房主离开时优先交给最早回房的人
    for (const h of hosts(r)) send(h, { type: '_data', peerId: ws.meta.peerId, data: msg });
  });
  ws.on('close', (code) => {
    if (ws.meta.role === 'queued') { removeFromQueue(ws, ws.meta.dropped ? 'dropped' : 'closed'); return; }
    onClose(ws.meta.room, ws, code);
  });
}

function onClose(room, ws, code) {
  const set = rooms.get(room); if (!set || !set.has(ws)) return;
  const wasHost = ws.meta.role === 'host';
  if (ws.meta.dropped || code === 1006) { const m = roomMeta.get(room); if (m) m.lastDrop = true; } else { const m = roomMeta.get(room); if (m) m.lastDrop = false; }
  set.delete(ws);
  const remainingHosts = hosts(room);
  if (wasHost || remainingHosts.length === 0) promoteFrom(room, ws);
  else if (ws.meta.peerId) for (const h of remainingHosts) send(h, { type: '_sys', event: 'peer-leave', peerId: ws.meta.peerId });
  if (live(room).length === 0) {
    const m = roomMeta.get(room);
    releaseRoom(room, m && m.lastDrop ? 'dropped' : 'ended'); // 全员断线 / 房间结束（全员正常离开）
  }
}

function sweepIdle() {
  const now = Date.now();
  for (const [room, m] of [...roomMeta]) {
    if (now - m.lastActive < ROOM_IDLE_MS) continue;
    const set = rooms.get(room) || new Set();
    rooms.delete(room); // 先移出，避免 close 回调里再做房主转交
    for (const ws of set) { ws.meta.role = 'left'; send(ws, { type: '_sys', event: 'room_expired', idleMs: now - m.lastActive }); try { ws.close(4006, 'room_expired'); } catch (e) {} }
    rooms.set(room, set); releaseRoom(room, 'idle');
  }
}

setInterval(() => {
  for (const ws of [...[...rooms.values()].flatMap((s) => [...s]), ...queue]) {
    if (!ws.isAlive) { ws.meta.dropped = true; try { ws.terminate(); } catch (e) {} continue; }
    ws.isAlive = false; try { ws.ping(); } catch (e) {}
  }
}, HEARTBEAT_MS);
setInterval(sweepIdle, Math.min(5000, Math.max(250, Math.floor(ROOM_IDLE_MS / 4))));
server.listen(PORT, HOST, () => console.log(`potato-relay listening on ${HOST}:${PORT} cap=${MAX_ROOMS} idleMs=${ROOM_IDLE_MS} heartbeatMs=${HEARTBEAT_MS}`));
