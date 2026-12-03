// [ROOMCAP] 本地测试用：静态文件 + 把 /ws、/region、/stats 转发到本机中继（模拟线上 nginx）。只听 127.0.0.1。
// 用法：node tools/roomcap_devserver.mjs <站点目录> <监听端口> <中继端口>
import http from 'node:http'; import net from 'node:net'; import fs from 'node:fs'; import path from 'node:path';
const [dir, port, relayPort] = [path.resolve(process.argv[2]), +process.argv[3], +process.argv[4]];
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'application/javascript', '.json': 'application/json', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.wav': 'audio/wav', '.m4a': 'audio/mp4', '.css': 'text/css', '.mp4': 'video/mp4', '.webm': 'video/webm' };
const srv = http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname === '/__perf') { res.writeHead(204, { 'cache-control': 'no-store' }); res.end(); return; }
  if (u.pathname === '/region' || u.pathname === '/stats') {
    const p = http.request({ host: '127.0.0.1', port: relayPort, path: req.url, method: req.method }, (r) => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
    p.on('error', () => { res.writeHead(502); res.end('relay down'); }); p.end(); return;
  }
  let f = path.join(dir, decodeURIComponent(u.pathname)); if (f.endsWith('/')) f += 'index.html';
  if (!f.startsWith(path.resolve(dir))) { res.writeHead(403); res.end(); return; }
  fs.stat(f, (e, s) => { if (e || !s.isFile()) { res.writeHead(404); res.end('nf'); return; }
    res.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' }); fs.createReadStream(f).pipe(res); });
});
srv.on('upgrade', (req, sock, head) => {
  const up = net.connect(relayPort, '127.0.0.1', () => {
    up.write(`${req.method} ${req.url} HTTP/1.1\r\n` + Object.entries(req.headers).map(([k, v]) => `${k}: ${v}`).join('\r\n') + '\r\n\r\n');
    if (head && head.length) up.write(head); up.pipe(sock); sock.pipe(up);
  });
  up.on('error', () => sock.destroy()); sock.on('error', () => up.destroy());
});
srv.listen(port, '127.0.0.1', () => console.log(`dev ${dir} on 127.0.0.1:${port} → relay ${relayPort}`));
