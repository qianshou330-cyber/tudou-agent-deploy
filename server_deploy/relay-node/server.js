// 土豆特工 联机中继（Node 版）：移植自 relay/room.js（Cloudflare Durable Object）。
// 一个 4 位房号 = 一个内存房间；只转发消息，游戏逻辑由房主客户端权威模拟。
// 只监听 127.0.0.1，由 nginx 反代 /ws 与 /region。
import http from 'node:http';
import crypto from 'node:crypto';
import { WebSocketServer } from 'ws';

const PORT = parseInt(process.env.RELAY_PORT || '8787', 10);
const HOST = process.env.RELAY_HOST || '127.0.0.1';
const LABEL = process.env.RELAY_LABEL || '自有服务器';
const HINT = 'apac';
const HINT_LABELS = { apac: LABEL };
const rooms = new Map(); // room -> Set<sock>; sock.meta = {role, peerId, joinedAt}

const send = (ws, obj) => { try { if (ws.readyState === 1) ws.send(JSON.stringify(obj)); } catch (e) {} };
const live = (r) => [...(rooms.get(r) || [])].filter((w) => w.readyState === 0 || w.readyState === 1);
const hosts = (r) => live(r).filter((w) => w.meta.role === 'host');
const guests = (r) => live(r).filter((w) => w.meta.role !== 'host');

function promoteFrom(r, ws) {
  if (hosts(r).filter((h) => h !== ws).length > 0) return false;
  const gs = guests(r).filter((g) => g !== ws);
  if (!gs.length) return false;
  gs.sort((a, b) => (a.meta.joinedAt || 0) - (b.meta.joinedAt || 0));
  const next = gs[0];
  next.meta.role = 'host';
  send(next, { type: '_sys', event: 'promoted', peerId: next.meta.peerId });
  for (const g of gs) if (g !== next) send(g, { type: '_sys', event: 'host_migrated', peerId: next.meta.peerId });
  return true;
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/region') {
    res.writeHead(200, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
    res.end(JSON.stringify({ hint: HINT, label: LABEL, country: '', continent: '', colo: '', city: '', hints: HINT_LABELS }));
    return;
  }
  if (url.pathname === '/healthz') { res.writeHead(200); res.end('ok rooms=' + rooms.size); return; }
  res.writeHead(url.pathname === '/ws' ? 426 : 404); res.end(url.pathname === '/ws' ? 'Expected WebSocket' : 'not found');
});

const wss = new WebSocketServer({ noServer: true, maxPayload: 1 << 20 });
server.on('upgrade', (req, socket, head) => {
  const url = new URL(req.url, 'http://x');
  const room = String(url.searchParams.get('room') || '');
  if (url.pathname !== '/ws' || !/^\d{4}$/.test(room)) { socket.write('HTTP/1.1 400 Bad Request\r\n\r\n'); socket.destroy(); return; }
  wss.handleUpgrade(req, socket, head, (ws) => onConn(ws, room, url.searchParams.get('role') === 'host' ? 'host' : 'guest'));
});

function onConn(ws, room, role) {
  const info = { hint: HINT, colo: '', country: '', label: LABEL };
  ws.meta = { role: 'pending' };
  if (role === 'host') {
    if (hosts(room).length > 0) { send(ws, { type: '_sys', event: 'error', code: 'room_taken' }); ws.close(4003, 'room_taken'); return; }
  } else {
    if (hosts(room).length === 0) { send(ws, { type: '_sys', event: 'error', code: 'room_not_found' }); ws.close(4001, 'room_not_found'); return; }
    if (live(room).length >= 4) { send(ws, { type: '_sys', event: 'error', code: 'room_full' }); ws.close(4002, 'room_full'); return; }
  }
  if (!rooms.has(room)) rooms.set(room, new Set());
  rooms.get(room).add(ws);
  if (role === 'host') {
    ws.meta = { role: 'host', peerId: '', joinedAt: Date.now() };
    send(ws, { type: '_sys', event: 'created', room, ...info });
  } else {
    const peerId = crypto.randomUUID();
    ws.meta = { role: 'guest', peerId, joinedAt: Date.now() };
    send(ws, { type: '_sys', event: 'joined', room, peerId, ...info });
    for (const h of hosts(room)) send(h, { type: '_sys', event: 'peer-join', peerId });
  }
  ws.isAlive = true;
  ws.on('pong', () => { ws.isAlive = true; });
  ws.on('message', (data, isBinary) => {
    let msg; try { msg = JSON.parse(isBinary ? Buffer.from(data).toString('utf8') : data.toString()); } catch (e) { return; }
    if (msg && msg.type === '_ping') { send(ws, { type: '_pong', t: msg.t || 0 }); return; }
    if (ws.meta.role === 'host') {
      if (msg && (msg.type === '_resign' || msg.type === '_host_leave')) { promoteFrom(room, ws); try { ws.meta.role = 'left'; ws.close(4000, 'resigned'); } catch (e) {} return; }
      if (msg && msg.type === '_kick' && msg.to) { for (const g of guests(room)) if (g.meta.peerId === msg.to) try { g.close(4005, 'kicked'); } catch (e) {} return; }
      const payload = msg && Object.prototype.hasOwnProperty.call(msg, 'data') ? msg.data : msg;
      const out = JSON.stringify({ type: '_data', data: payload });
      for (const g of guests(room)) if (!msg.to || g.meta.peerId === msg.to) { try { g.send(out); } catch (e) {} }
      return;
    }
    if (ws.meta.role !== 'guest') return;
    for (const h of hosts(room)) send(h, { type: '_data', peerId: ws.meta.peerId, data: msg });
  });
  ws.on('close', () => onClose(room, ws));
  ws.on('error', () => {});
}

function onClose(room, ws) {
  const set = rooms.get(room); if (!set || !set.has(ws)) return;
  const wasHost = ws.meta.role === 'host';
  set.delete(ws);
  const remainingHosts = hosts(room);
  if (wasHost || remainingHosts.length === 0) promoteFrom(room, ws);
  else if (ws.meta.peerId) for (const h of remainingHosts) send(h, { type: '_sys', event: 'peer-leave', peerId: ws.meta.peerId });
  if (live(room).length === 0) rooms.delete(room);
}

setInterval(() => { for (const set of rooms.values()) for (const ws of set) { if (!ws.isAlive) { try { ws.terminate(); } catch (e) {} continue; } ws.isAlive = false; try { ws.ping(); } catch (e) {} } }, 30000);
server.listen(PORT, HOST, () => console.log(`potato-relay listening on ${HOST}:${PORT}`));
