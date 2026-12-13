// 土豆特工 联机中继（Node 版）：移植自 relay/room.js（Cloudflare Durable Object）。
// 一个 4 位房号 = 一个内存房间；只转发消息，游戏逻辑由房主客户端权威模拟。
// 只监听 127.0.0.1，由 nginx 反代 /ws 与 /region。
// [AUDITFIX] 加固：64KB 载荷上限、bufferedAmount 背压丢旧快照/512KB 断连、单连接限速、
// 全局房间与单 IP 连接上限、15 分钟无业务空闲踢出(4006)、无 to 快照直转快路径、promoted 下发存活客机清单、URL 容错。
import http from 'node:http';
import crypto from 'node:crypto';
import { WebSocketServer } from 'ws';

const PORT = parseInt(process.env.RELAY_PORT || '8787', 10);
const HOST = process.env.RELAY_HOST || '127.0.0.1';
const LABEL = process.env.RELAY_LABEL || '自有服务器';
const HINT = 'apac';
const HINT_LABELS = { apac: LABEL };

const MAX_PAYLOAD = parseInt(process.env.RELAY_MAX_PAYLOAD || String(64 * 1024), 10);
const MAX_ROOMS = parseInt(process.env.RELAY_MAX_ROOMS || '500', 10);
const MAX_IP_CONNS = parseInt(process.env.RELAY_MAX_IP_CONNS || '24', 10);
const IDLE_MS = parseInt(process.env.RELAY_IDLE_MS || String(15 * 60 * 1000), 10);
const SNAP_BACKPRESSURE = 64 * 1024;
const HARD_BACKPRESSURE = 512 * 1024;
const MSG_RATE_DROP = parseInt(process.env.RELAY_MSG_RATE_DROP || '120', 10);
const MSG_RATE_KICK = parseInt(process.env.RELAY_MSG_RATE_KICK || '300', 10);

// room -> { host: ws|null, guests: Set<ws>, lastBizAt: number }
const rooms = new Map();
const ipConns = new Map();

const isLive = (w) => !!(w && (w.readyState === 0 || w.readyState === 1));
const send = (ws, obj) => {
  try {
    if (!ws || ws.readyState !== 1) return;
    if (ws.bufferedAmount > HARD_BACKPRESSURE) { ws.terminate(); return; }
    ws.send(JSON.stringify(obj));
  } catch (e) {}
};
const sendRaw = (ws, raw, isSnap) => {
  try {
    if (!ws || ws.readyState !== 1) return;
    const ba = ws.bufferedAmount || 0;
    if (ba > HARD_BACKPRESSURE) { ws.terminate(); return; }
    if (isSnap && ba > SNAP_BACKPRESSURE) return;
    ws.send(raw);
  } catch (e) {}
};
const liveCount = (rec) => {
  if (!rec) return 0;
  let n = isLive(rec.host) ? 1 : 0;
  for (const g of rec.guests) if (isLive(g)) n++;
  return n;
};
const liveGuests = (rec) => {
  const out = [];
  if (!rec) return out;
  for (const g of rec.guests) if (isLive(g)) out.push(g);
  return out;
};
const clientIp = (req) => {
  const cf = req.headers['cf-connecting-ip'];
  if (typeof cf === 'string' && cf.trim()) return cf.trim();
  const xff = req.headers['x-forwarded-for'];
  if (typeof xff === 'string' && xff.trim()) return xff.split(',')[0].trim();
  const xri = req.headers['x-real-ip'];
  if (typeof xri === 'string' && xri.trim()) return xri.trim();
  return (req.socket && req.socket.remoteAddress) || '';
};

function promoteFrom(room, oldHost) {
  const rec = rooms.get(room);
  if (!rec) return false;
  if (rec.host && rec.host !== oldHost && isLive(rec.host)) return false;
  const gs = liveGuests(rec).filter((g) => g !== oldHost);
  if (!gs.length) {
    if (rec.host === oldHost) rec.host = null;
    return false;
  }
  gs.sort((a, b) => (a.meta.joinedAt || 0) - (b.meta.joinedAt || 0));
  const next = gs[0];
  const nextPid = next.meta.peerId;
  rec.guests.delete(next);
  rec.host = next;
  next.meta.role = 'host';
  const restPeers = [];
  for (const g of gs) if (g !== next && g.meta.peerId) restPeers.push(g.meta.peerId);
  send(next, { type: '_sys', event: 'promoted', peerId: nextPid, peers: restPeers });
  for (const g of gs) if (g !== next) send(g, { type: '_sys', event: 'host_migrated', peerId: nextPid });
  next.meta.peerId = '';
  rec.lastBizAt = Date.now();
  return true;
}

const server = http.createServer((req, res) => {
  let url;
  try { url = new URL(req.url || '/', 'http://x'); } catch (e) { res.writeHead(400); res.end('bad request'); return; }
  if (url.pathname === '/region') {
    res.writeHead(200, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ hint: HINT, label: LABEL, country: '', continent: '', colo: '', city: '', hints: HINT_LABELS }));
    return;
  }
  if (url.pathname === '/healthz') { res.writeHead(200); res.end('ok rooms=' + rooms.size); return; }
  res.writeHead(url.pathname === '/ws' ? 426 : 404); res.end(url.pathname === '/ws' ? 'Expected WebSocket' : 'not found');
});

const wss = new WebSocketServer({ noServer: true, maxPayload: MAX_PAYLOAD });
server.on('upgrade', (req, socket, head) => {
  let url;
  try { url = new URL(req.url || '/', 'http://x'); } catch (e) { socket.write('HTTP/1.1 400 Bad Request\r\n\r\n'); socket.destroy(); return; }
  const room = String(url.searchParams.get('room') || '');
  if (url.pathname !== '/ws' || !/^\d{4}$/.test(room)) { socket.write('HTTP/1.1 400 Bad Request\r\n\r\n'); socket.destroy(); return; }
  const ip = clientIp(req);
  const curIpN = ipConns.get(ip) || 0;
  if (curIpN >= MAX_IP_CONNS) { socket.write('HTTP/1.1 429 Too Many Requests\r\n\r\n'); socket.destroy(); return; }
  const role = url.searchParams.get('role') === 'host' ? 'host' : 'guest';
  wss.handleUpgrade(req, socket, head, (ws) => onConn(ws, room, role, ip));
});

function releaseIp(ws) {
  if (!ws || ws._ipReleased) return;
  ws._ipReleased = true;
  const ip = ws._ip;
  if (ip == null) return;
  const n = (ipConns.get(ip) || 1) - 1;
  if (n <= 0) ipConns.delete(ip); else ipConns.set(ip, n);
}

function onConn(ws, room, role, ip) {
  const info = { hint: HINT, colo: '', country: '', label: LABEL };
  ws._ip = ip;
  ws._ipReleased = false;
  ipConns.set(ip, (ipConns.get(ip) || 0) + 1);
  ws.meta = { role: 'pending', peerId: '', joinedAt: Date.now() };

  let rec = rooms.get(room);
  if (role === 'host') {
    if (rec && isLive(rec.host)) { send(ws, { type: '_sys', event: 'error', code: 'room_taken' }); releaseIp(ws); ws.close(4003, 'room_taken'); return; }
    if (!rec && rooms.size >= MAX_ROOMS) { send(ws, { type: '_sys', event: 'error', code: 'server_busy' }); releaseIp(ws); ws.close(4007, 'server_busy'); return; }
  } else {
    if (!rec || !isLive(rec.host)) { send(ws, { type: '_sys', event: 'error', code: 'room_not_found' }); releaseIp(ws); ws.close(4001, 'room_not_found'); return; }
    if (liveCount(rec) >= 4) { send(ws, { type: '_sys', event: 'error', code: 'room_full' }); releaseIp(ws); ws.close(4002, 'room_full'); return; }
  }

  const nowMs = Date.now();
  if (!rec) { rec = { host: null, guests: new Set(), lastBizAt: nowMs }; rooms.set(room, rec); }
  rec.lastBizAt = nowMs;

  if (role === 'host') {
    rec.host = ws;
    ws.meta = { role: 'host', peerId: '', joinedAt: nowMs };
    send(ws, { type: '_sys', event: 'created', room, ...info });
  } else {
    const peerId = crypto.randomUUID();
    ws.meta = { role: 'guest', peerId, joinedAt: nowMs };
    rec.guests.add(ws);
    send(ws, { type: '_sys', event: 'joined', room, peerId, ...info });
    if (isLive(rec.host)) send(rec.host, { type: '_sys', event: 'peer-join', peerId });
  }

  ws.isAlive = true;
  ws._rateSec = Math.floor(nowMs / 1000);
  ws._rateCnt = 0;
  ws.on('pong', () => { ws.isAlive = true; });

  ws.on('message', (data, isBinary) => {
    const curRec = rooms.get(room);
    if (!curRec) return;
    const tMs = Date.now();
    const sec = Math.floor(tMs / 1000);
    if (ws._rateSec !== sec) { ws._rateSec = sec; ws._rateCnt = 0; }
    ws._rateCnt++;
    if (ws._rateCnt > MSG_RATE_KICK) { try { ws.close(4009, 'rate_limit'); } catch (e) {} return; }
    if (ws._rateCnt > MSG_RATE_DROP) return;

    const raw = isBinary ? Buffer.from(data).toString('utf8') : data.toString();

    // [AUDITFIX] 房主无 to 紧凑快照直转快路径（禁绝第二个 "type" 与 \u 转义，彻底杜绝 _sys/to 伪造绕过）
    if (
      ws.meta.role === 'host' &&
      raw.length > 20 &&
      raw.startsWith('{"data":{"type":"s",') &&
      raw.endsWith('}}') &&
      raw.indexOf('"to"') === -1 &&
      raw.indexOf('"type"', 16) === -1 &&
      raw.indexOf('\\u') === -1
    ) {
      curRec.lastBizAt = tMs;
      if (curRec.guests.size > 0) {
        const out = '{"type":"_data",' + raw.slice(1);
        for (const g of curRec.guests) sendRaw(g, out, true);
      }
      return;
    }

    let msg;
    try { msg = JSON.parse(raw); } catch (e) { return; }
    if (!msg || typeof msg !== 'object') return;
    if (msg.type === '_ping') { send(ws, { type: '_pong', t: msg.t || 0 }); return; }
    curRec.lastBizAt = tMs;

    if (ws.meta.role === 'host') {
      if (msg.type === '_resign' || msg.type === '_host_leave') {
        promoteFrom(room, ws);
        try { ws.meta.role = 'left'; ws.close(4000, 'resigned'); } catch (e) {}
        return;
      }
      if (msg.type === '_kick' && msg.to) {
        for (const g of curRec.guests) if (g.meta.peerId === msg.to) { try { g.close(4005, 'kicked'); } catch (e) {} }
        return;
      }
      const payload = Object.prototype.hasOwnProperty.call(msg, 'data') ? msg.data : msg;
      const out = JSON.stringify({ type: '_data', data: payload });
      const isSnap = !!(payload && payload.type === 's');
      for (const g of curRec.guests) {
        if (!msg.to || g.meta.peerId === msg.to) sendRaw(g, out, isSnap);
      }
      return;
    }
    if (ws.meta.role !== 'guest') return;
    if (isLive(curRec.host)) send(curRec.host, { type: '_data', peerId: ws.meta.peerId, data: msg });
  });

  ws.on('close', () => onClose(room, ws));
  ws.on('error', () => {});
}

function onClose(room, ws) {
  releaseIp(ws);
  const rec = rooms.get(room);
  if (!rec) return;
  const wasHost = rec.host === ws || ws.meta.role === 'host';
  if (rec.host === ws) rec.host = null;
  rec.guests.delete(ws);
  if (wasHost || !isLive(rec.host)) {
    promoteFrom(room, ws);
  } else if (ws.meta.role === 'guest' && ws.meta.peerId && isLive(rec.host)) {
    send(rec.host, { type: '_sys', event: 'peer-leave', peerId: ws.meta.peerId });
  }
  if (liveCount(rec) === 0) rooms.delete(room);
}

setInterval(() => {
  const nowMs = Date.now();
  for (const [room, rec] of rooms.entries()) {
    if (nowMs - (rec.lastBizAt || 0) > IDLE_MS) {
      const all = [];
      if (rec.host) all.push(rec.host);
      for (const g of rec.guests) all.push(g);
      for (const ws of all) { try { ws.close(4006, 'idle_timeout'); } catch (e) {} }
      rooms.delete(room);
      continue;
    }
    const all = [];
    if (rec.host) all.push(rec.host);
    for (const g of rec.guests) all.push(g);
    for (const ws of all) {
      if (!ws.isAlive) { try { ws.terminate(); } catch (e) {} continue; }
      ws.isAlive = false;
      try { ws.ping(); } catch (e) {}
    }
    if (liveCount(rec) === 0) rooms.delete(room);
  }
}, 30000);

server.listen(PORT, HOST, () => console.log(`potato-relay listening on ${HOST}:${PORT}`));
