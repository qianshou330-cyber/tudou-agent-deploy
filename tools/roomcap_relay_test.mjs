// [ROOMCAP] 中继自动测试：上限、排序、取消、三种释放、加入不受限、返回房间/房主转交、旧客户端兼容。
// 自己起两个中继：127.0.0.1:4262（上限 30，心跳 500ms）和 127.0.0.1:4263（上限 2，空房超时 1500ms），测完关掉。
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const G = '/workspace/share/uploaded_game';
const WebSocket = require(G + '/relay_roomcap/node/node_modules/ws');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = []; let failed = 0;
const ok = (name, cond, info) => { results.push({ name, pass: !!cond, info }); if (!cond) failed++; console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${info !== undefined ? ' ' + JSON.stringify(info) : ''}`); };

function startRelay(port, env) {
  const p = spawn('node', [G + '/relay_roomcap/node/server.js'], { env: { ...process.env, RELAY_PORT: String(port), RELAY_HOST: '127.0.0.1', ...env }, stdio: ['ignore', 'pipe', 'pipe'] });
  p.logs = []; p.stdout.on('data', (d) => p.logs.push(...d.toString().trim().split('\n'))); p.stderr.on('data', (d) => p.logs.push('ERR ' + d));
  return new Promise((res) => { const t = setInterval(() => { if (p.logs.some((l) => l.includes('listening'))) { clearInterval(t); res(p); } }, 50); });
}
const stats = async (port) => (await fetch(`http://127.0.0.1:${port}/stats`)).json();

class C {
  constructor(port, room, role) {
    this.msgs = []; this.closed = null; this.waiters = [];
    this.ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=${room}&role=${role}`);
    this.ws.on('message', (d) => { const m = JSON.parse(d.toString()); this.msgs.push(m); this.waiters = this.waiters.filter((w) => !w(m)); });
    this.ws.on('close', (code, reason) => { this.closed = { code, reason: reason.toString() }; });
    this.ws.on('error', () => {});
  }
  sys(ev) { return this.msgs.filter((m) => m.type === '_sys' && m.event === ev); }
  last(ev) { const a = this.sys(ev); return a[a.length - 1]; }
  wait(pred, ms = 3000) { const hit = this.msgs.find(pred); if (hit) return Promise.resolve(hit); return new Promise((res) => { const t = setTimeout(() => res(null), ms); this.waiters.push((m) => { if (pred(m)) { clearTimeout(t); res(m); return true; } return false; }); }); }
  ev(ev, ms) { return this.wait((m) => m.type === '_sys' && m.event === ev, ms); }
  send(o) { this.ws.send(JSON.stringify(o)); }
  waitClose(ms = 3000) { return new Promise(async (res) => { const t0 = Date.now(); while (!this.closed && Date.now() - t0 < ms) await sleep(30); res(this.closed); }); }
  close() { try { this.ws.close(1000); } catch (e) {} }
}

const A = +(process.env.RC_PORT_A || 4262), B = +(process.env.RC_PORT_B || 4263);
const ra = await startRelay(A, { MAX_ROOMS: '30', ROOM_IDLE_MS: '600000', HEARTBEAT_MS: '500' });
const rb = await startRelay(B, { MAX_ROOMS: '2', ROOM_IDLE_MS: '1500', HEARTBEAT_MS: '500' });
try {
  // 1 上限：30 个房间都能开
  const hosts = []; for (let i = 0; i < 30; i++) hosts.push(new C(A, 1000 + i, 'host'));
  await Promise.all(hosts.map((h) => h.ev('created')));
  ok('上限内 30 个房间全部开成', hosts.every((h) => h.sys('created').length === 1), (await stats(A)).active);
  // 2 第 31、32、33 个排队，名次正确
  const q1 = new C(A, 2001, 'host'); await q1.ev('queued');
  const q2 = new C(A, 2002, 'host'); await q2.ev('queued');
  const q3 = new C(A, 2003, 'host'); await q3.ev('queued');
  await sleep(150);
  ok('第 31/32/33 个开房请求排队，前面分别 0/1/2 人', q1.last('queued').ahead === 0 && q2.last('queued').ahead === 1 && q3.last('queued').ahead === 2, [q1.last('queued').ahead, q2.last('queued').ahead, q3.last('queued').ahead]);
  ok('排队时连接不关闭、没有 created', !q1.closed && q1.sys('created').length === 0);
  ok('stats：active=30 queued=3', (await stats(A)).active === 30 && (await stats(A)).queued === 3, await stats(A));
  // 3 排队中的房号被占用：别人用同一房号开房 → room_taken；好友加入 → room_not_found
  const dup = new C(A, 2003, 'host'); const dupErr = await dup.ev('error');
  ok('排队中的房号对其他房主算已占用（room_taken）', dupErr && dupErr.code === 'room_taken');
  const gq = new C(A, 2003, 'guest'); const gqErr = await gq.ev('error');
  ok('好友加入排队中的房号 → room_not_found', gqErr && gqErr.code === 'room_not_found');
  // 4 加入已有房间不受上限限制
  const g0 = new C(A, 1000, 'guest'); const j0 = await g0.ev('joined');
  ok('满 30 间时，好友用房号加入已有房间不受限', !!j0 && (await stats(A)).active === 30);
  // 5 房间结束（全员正常离开）→ 释放，队首自动开房，名次递减
  hosts[0].close(); g0.close();
  const c1 = await q1.ev('created');
  await sleep(150);
  ok('房间结束（全员正常离开）释放名额，队首自动开房', !!c1 && c1.room === '2001');
  ok('名次递减：原第 2、3 名变为前面 0/1 人', q2.last('queued').ahead === 0 && q3.last('queued').ahead === 1, [q2.last('queued').ahead, q3.last('queued').ahead]);
  ok('释放原因计为 ended', (await stats(A)).released.ended === 1, (await stats(A)).released);
  // 6 取消排队
  q2.send({ type: '_queue_cancel' }); const qc = await q2.ev('queue_cancelled'); const qcClose = await q2.waitClose();
  await sleep(150);
  ok('取消排队：收到 queue_cancelled，连接以 4007 关闭', !!qc && qcClose && qcClose.code === 4007, qcClose);
  ok('取消后后面的人名次前移（q3 前面 0 人）', q3.last('queued').ahead === 0);
  // 7 排队的人直接断线也移出队列
  const q4 = new C(A, 2004, 'host'); await q4.ev('queued'); const q5 = new C(A, 2005, 'host'); await q5.ev('queued');
  await sleep(100);
  ok('q5 排在 q4 后（前面 2 人）', q5.last('queued').ahead === 2, q5.last('queued').ahead);
  q4.ws.terminate(); await sleep(300);
  ok('排队的人断线 → 移出队列，后面的人前移', q5.last('queued').ahead === 1 && (await stats(A)).queued === 2, [q5.last('queued').ahead, (await stats(A)).queued]);
  // 8 全员断线（心跳超时）→ 释放
  hosts[1].ws._socket.pause(); // 不再读包 → 不回 pong
  const c3 = await q3.ev('created', 4000);
  ok('全员断线（心跳 2 次无回应）释放名额，队首 q3 自动开房', !!c3 && c3.room === '2003');
  ok('释放原因计为 dropped', (await stats(A)).released.dropped >= 1, (await stats(A)).released);
  // 9 全员断线（连接直接断掉，1006）→ 释放
  hosts[2].ws._socket.destroy();
  const c5 = await q5.ev('created', 3000);
  ok('全员断线（TCP 直接断开）释放名额，队首 q5 自动开房', !!c5 && c5.room === '2005');
  ok('dropped 计 2 次', (await stats(A)).released.dropped === 2, (await stats(A)).released);
  ok('现在 active=30 queued=0', (await stats(A)).active === 30 && (await stats(A)).queued === 0, await stats(A));
  // 10 结算页「返回房间」：房间一直在，不占新名额；房主离开时交给最早回房的人
  const H = hosts[5]; const room = '1005';
  const ga = new C(A, room, 'guest'); const ja = await ga.ev('joined'); await sleep(30);
  const gb = new C(A, room, 'guest'); const jb = await gb.ev('joined');
  await H.wait((m) => m.event === 'peer-join' && m.peerId === jb.peerId);
  H.send({ data: { type: 'start' } }); await sleep(50);
  H.send({ data: { type: 'game_end', victory: false, wave: 3, kills: 10 } });
  await ga.wait((m) => m.type === '_data' && m.data.type === 'game_end'); await gb.wait((m) => m.type === '_data' && m.data.type === 'game_end');
  gb.send({ type: '_room_back' }); // gb 后加入，但先回房
  const fwd = await H.wait((m) => m.type === '_data' && m.data && m.data.type === '_room_back');
  ok('好友的 _room_back 照常转给房主（带 peerId）', fwd && fwd.peerId === jb.peerId);
  const full = new C(A, 2010, 'host'); await full.ev('queued');
  const before = await stats(A);
  H.send({ type: '_resign' });
  const pr = await gb.ev('promoted'); const mig = await ga.ev('host_migrated');
  ok('房主离开 → 房主交给最早回房的 gb（而不是更早加入的 ga）', !!pr && !!mig && mig.peerId === jb.peerId);
  const after = await stats(A);
  ok('回房/房主转交期间房间数不变，也不受上限影响（满员排队者仍在排队）', before.active === 30 && after.active === 30 && after.queued === 1 && full.sys('created').length === 0, { before: [before.active, before.queued], after: [after.active, after.queued] });
  // 没人回房时按加入先后
  const H2 = hosts[6]; const r2 = '1006';
  const gc = new C(A, r2, 'guest'); const jc = await gc.ev('joined'); await sleep(30);
  const gd = new C(A, r2, 'guest'); await gd.ev('joined'); await sleep(50);
  H2.send({ type: '_resign' }); const pr2 = await gc.ev('promoted');
  ok('没人回房时房主按加入先后转交（gc）', !!pr2 && pr2.peerId === jc.peerId);
  // 新一局 start 后回房记录清零
  // 全员离开 → 房间结束释放，排队者进入
  gb.close(); ga.close();
  const cf = await full.ev('created', 3000);
  ok('结算后全员离开 → 房间按「房间结束」释放，排队者自动开房', !!cf);
  // 10b 快照里新增的可选字段（chars_b1 的 dc/tp/su/cr/cx、tr 第三位等）原样转发，不丢不改
  {
    const Hs = hosts[8]; const rs = '1008';
    const gs = new C(A, rs, 'guest'); const js = await gs.ev('joined'); await Hs.wait((m) => m.event === 'peer-join');
    const snap = { type: 's', q: 7, w: 3, t: 12.3, st: 1, p: [[0, 'vampire', 10, -20, 1, 18, 20, 2, 5, 16, 30, 0, [['pistol', 1, 0.5]], ['fang']]], tr: [[1, 2], [3, 4, 1]], dc: 0.42, tp: [[5, 6, 1.5]], su: [2], cr: { s: 1, a: [0.1, 0.2] }, cx: [[7, 8, 30]], hx: [[1, 0, 4], [2, 1, 0], [1, 2, 0]], vd: { 1: [0, 1] }, zz_future: { nested: [1, { deep: true }] } };
    Hs.send({ data: snap });
    const got = await gs.wait((m) => m.type === '_data' && m.data && m.data.type === 's');
    ok('快照新增字段（dc/tp/su/cr/cx/hx 客机受击/tr 第三位/未知字段）房主→好友逐字段原样转发', !!got && JSON.stringify(got.data) === JSON.stringify(snap), got && Object.keys(got.data));
    const up = { type: 'input', dx: 0.5, dy: -1, extra_cb1: [1, 2, 3] };
    gs.send(up);
    const gotUp = await Hs.wait((m) => m.type === '_data' && m.data && m.data.type === 'input');
    ok('好友→房主的消息（含未知字段）原样转发，带上 peerId', !!gotUp && JSON.stringify(gotUp.data) === JSON.stringify(up) && gotUp.peerId === js.peerId);
    gs.close();
  }
  // 11 旧客户端兼容：不认识 queued 的连接，轮到后照样收到 created
  const old = new C(A, 2020, 'host'); await old.ev('queued');
  hosts[7].close(); const co = await old.ev('created', 3000);
  ok('旧客户端（忽略 queued）轮到后照常收到 created，字段与原来一致', !!co && ['type', 'event', 'room', 'hint', 'colo', 'country', 'label'].every((k) => k in co), co && Object.keys(co));
  // 12 空房超时（中继 B：上限 2，超时 1.5s）
  const b1 = new C(B, 3001, 'host'); await b1.ev('created');
  const b2 = new C(B, 3002, 'host'); await b2.ev('created');
  const bq = new C(B, 3003, 'host'); await bq.ev('queued');
  const keep = setInterval(() => { try { b2.send({ to: 'x', data: { type: 'lobby' } }); } catch (e) {} }, 400); // b2 一直有操作
  b1.send({ type: '_ping', t: 1 }); // 心跳不算活动
  const exp = await b1.ev('room_expired', 4000); const expClose = await b1.waitClose();
  const cq = await bq.ev('created', 2000);
  clearInterval(keep);
  ok('空房超时：1.5s 内无非心跳消息 → room_expired + 4006 关闭', !!exp && expClose && expClose.code === 4006, expClose);
  ok('空房超时释放名额，排队者自动开房', !!cq);
  ok('有操作的房间不会被超时关闭', !b2.closed && b2.sys('room_expired').length === 0);
  ok('释放原因计为 idle', (await stats(B)).released.idle >= 1, (await stats(B)).released);
  // 13 关停清理
  for (const c of [...hosts, q1, q3, q5, full, old, gc, gd, b2, bq]) c.close();
} catch (e) { ok('异常', false, String(e && e.stack || e)); }
await sleep(300);
ra.kill(); rb.kill();
console.log('--- relay A log (tail) ---'); console.log(ra.logs.slice(-12).join('\n'));
console.log(`SUMMARY ${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
