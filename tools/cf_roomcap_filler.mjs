// [CF_ROOMCAP] 复制自 tools/roomcap_filler.mjs，加了真实客户端同样的 _ping 心跳（CF 中继靠它判断线）。
// [ROOMCAP] 本地模拟大量房间：用假房主连接把中继房间占满。命令从 stdin 读：
//   open N   再开 N 个假房间（满了就排队）   release  关掉最早开的一个假房间   status   打印状态   quit
// 用法：node tools/roomcap_filler.mjs <中继端口> <起始房号>
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const WebSocket = require('/workspace/share/uploaded_game/relay_roomcap/node/node_modules/ws');
const [port, startCode] = [+process.argv[2], +(process.argv[3] || 5000)];
setInterval(() => { for (const s of socks) if (s.st === 'room' && s.ws.readyState === 1) try { s.ws.send(JSON.stringify({ type: '_ping', t: Date.now() })); } catch (e) {} }, +(process.env.FILLER_PING_MS || 20000));
let next = startCode; const socks = [];
const out = (o) => console.log(JSON.stringify(o));
function open() {
  const code = String(next++); const ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=${code}&role=host`);
  const s = { code, ws, st: 'connecting' }; socks.push(s);
  ws.on('message', (d) => { const m = JSON.parse(d.toString()); if (m.event === 'created') { s.st = 'room'; out({ ev: 'created', code }); } else if (m.event === 'queued') { s.st = 'queued'; out({ ev: 'queued', code, ahead: m.ahead }); } });
  ws.on('close', (c) => { s.st = 'closed'; out({ ev: 'closed', code, c }); });
  ws.on('error', () => {});
}
process.stdin.setEncoding('utf8');
let buf = '';
process.stdin.on('data', (d) => { buf += d; let i; while ((i = buf.indexOf('\n')) >= 0) { const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1); cmd(line); } });
function cmd(line) {
  const [c, n] = line.split(/\s+/);
  if (c === 'open') for (let k = 0; k < (+n || 1); k++) open();
  else if (c === 'release') { const s = socks.find((x) => x.st === 'room'); if (s) { s.ws.close(1000, 'bye'); out({ ev: 'release', code: s.code }); } else out({ ev: 'release_none' }); }
  else if (c === 'status') out({ ev: 'status', rooms: socks.filter((x) => x.st === 'room').length, queued: socks.filter((x) => x.st === 'queued').length });
  else if (c === 'quit') { for (const s of socks) try { s.ws.close(); } catch (e) {} setTimeout(() => process.exit(0), 300); }
}
out({ ev: 'ready', port });
