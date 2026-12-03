// [CF_ROOMCAP] 由 tools/roomcap_relay_test.mjs（md5 c83b9e43…）复制改写：同样 31 项，改为指向本地 wrangler dev（--local）跑的 CF 中继 cf_roomcap/。
// 端口只用 127.0.0.1:4262（中继）+ 4263（wrangler 调试口）；A（上限 30）、B（上限 2 + 空房超时 1.5s）、R（重启/并发）三段依次起停。
// 与 Node 版测试的唯一不同：CF 的 Durable Object 发不了协议层 ping，断线判定靠应用层 _ping（真实客户端每 20s 发一次），
// 所以这里的测试客户端每 300ms 发 _ping 模拟真实心跳；第 8 项「不回 pong」改为「客户端卡死：既不读也不发心跳」。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const G = '/workspace/share/uploaded_game';
const WebSocket = require(G + '/relay_roomcap/node/node_modules/ws');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const results = []; let failed = 0;
const ok = (name, cond, info) => { results.push({ name, pass: !!cond, info }); if (!cond) failed++; console.log(`${cond ? 'PASS' : 'FAIL'} ${name}${info !== undefined ? ' ' + JSON.stringify(info) : ''}`); };

const CF = G + '/cf_roomcap';
const PORT = +(process.env.RC_PORT_A || 4262), INSPECT = +(process.env.RC_PORT_INSPECT || 4263);
const PIDLOG = process.env.CF_PIDLOG || '/tmp/cf_roomcap_pids.log';
const PING_MS = 300, STALE_MS = 1200;
let STATE_SEQ = 0;
// 起一个本地 wrangler dev（--local）；env 是 --var 覆盖项。persist 相同表示「重启」。
async function startRelay(port, env, persist) {
  persist = persist || `/tmp/cf_roomcap_state_${process.pid}_${++STATE_SEQ}`;
  const vars = Object.entries({ ROOMCAP_STATS: '1', ...env }).flatMap(([k, v]) => ['--var', `${k}:${v}`]);
  const args = ['dev', '--local', '--config', CF + '/wrangler.toml', '--name', 'potatobro-rooms-cfrc-local', '--ip', '127.0.0.1', '--port', String(port), '--inspector-port', String(INSPECT), '--persist-to', persist, '--show-interactive-dev-session=false', ...vars];
  const p = spawn(CF + '/node_modules/.bin/wrangler', args, { cwd: CF, detached: true, env: { ...process.env, WRANGLER_SEND_METRICS: 'false', NO_COLOR: '1' }, stdio: ['ignore', 'pipe', 'pipe'] });
  p.persist = persist; p.port = port;
  fs.appendFileSync(PIDLOG, `${new Date().toString()} start wrangler pgid=${p.pid} port=${port} persist=${persist}\n`);
  p.logs = []; p.stdout.on('data', (d) => p.logs.push(...d.toString().trim().split('\n'))); p.stderr.on('data', (d) => p.logs.push('ERR ' + d));
  p.stop = async () => {
    if (p.stopped) return; p.stopped = true; // 只关自己起的、且只关一次（避免进程组号被复用时误杀）
    try { process.kill(-p.pid, 'SIGTERM'); } catch (e) {}
    for (let i = 0; i < 100 && p.exitCode === null && p.signalCode === null; i++) await sleep(100);
    try { process.kill(-p.pid, 'SIGKILL'); } catch (e) {}
    fs.appendFileSync(PIDLOG, `${new Date().toString()} stop wrangler pgid=${p.pid}\n`);
    for (let i = 0; i < 50; i++) { try { await fetch(`http://127.0.0.1:${port}/stats`); await sleep(100); } catch (e) { break; } }
  };
  const t0 = Date.now();
  while (Date.now() - t0 < 60000) { try { const r = await fetch(`http://127.0.0.1:${port}/stats`); if (r.ok) { await r.json(); return p; } } catch (e) {} await sleep(200); }
  console.log(p.logs.join('\n')); throw new Error('wrangler dev 没起来');
}
const stats = async (port) => (await fetch(`http://127.0.0.1:${port}/stats`)).json();

class C {
  constructor(port, room, role) {
    this.msgs = []; this.closed = null; this.waiters = [];
    this.ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=${room}&role=${role}`);
    this.ws.on('message', (d) => { const m = JSON.parse(d.toString()); this.msgs.push(m); this.waiters = this.waiters.filter((w) => !w(m)); });
    this.ws.on('close', (code, reason) => { this.closed = { code, reason: reason.toString() }; clearInterval(this.hb); });
    this.hb = setInterval(() => { try { if (this.ws.readyState === 1) this.ws.send(JSON.stringify({ type: '_ping', t: Date.now() })); } catch (e) {} }, PING_MS); // 模拟真实客户端心跳
    // 本地 workerd 在服务端先关时不主动断 TCP，浏览器（Chrome 实测约 2s）会自己断开并照常触发 onclose(code)；这里照浏览器的做法：CLOSING 超过 2s 就断开
    this.cw = setInterval(() => { if (this.ws.readyState === 2) { this.closingSince = this.closingSince || Date.now(); if (Date.now() - this.closingSince > 2000) { clearInterval(this.cw); try { this.ws.terminate(); } catch (e) {} } } else if (this.ws.readyState === 3) clearInterval(this.cw); }, 100);
    this.ws.on('error', () => {});
  }
  sys(ev) { return this.msgs.filter((m) => m.type === '_sys' && m.event === ev); }
  last(ev) { const a = this.sys(ev); return a[a.length - 1]; }
  wait(pred, ms = 3000) { const hit = this.msgs.find(pred); if (hit) return Promise.resolve(hit); return new Promise((res) => { const t = setTimeout(() => res(null), ms); this.waiters.push((m) => { if (pred(m)) { clearTimeout(t); res(m); return true; } return false; }); }); }
  ev(ev, ms) { return this.wait((m) => m.type === '_sys' && m.event === ev, ms); }
  send(o) { this.ws.send(JSON.stringify(o)); }
  waitClose(ms = 3000) { return new Promise(async (res) => { const t0 = Date.now(); while (!this.closed && Date.now() - t0 < ms) await sleep(30); res(this.closed); }); }
  close() { clearInterval(this.hb); try { this.ws.close(1000); } catch (e) {} }
  startHb() { clearInterval(this.hb); this.hb = setInterval(() => { try { if (this.ws.readyState === 1) this.ws.send(JSON.stringify({ type: '_ping', t: Date.now() })); } catch (e) {} }, PING_MS); }
  freeze() { clearInterval(this.hb); this.ws._socket.pause(); } // 客户端卡死：不读包、不发心跳
}

const A = PORT, B = PORT;
let ra = null, rb = null, rr = null; const relays = [];
try {
  ra = await startRelay(A, { MAX_ROOMS: '30', ROOM_IDLE_MS: '600000', STALE_MS: String(STALE_MS) }); relays.push(ra);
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
  hosts[1].freeze(); // 客户端卡死 → 不读包也不发心跳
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
  for (const c of [...hosts, q1, q3, q5, full, old, gc, gd]) c.close();
  await sleep(300); console.log('--- relay A log (tail) ---'); console.log(ra.logs.filter((l) => l.includes('"ev"')).slice(-12).join('\n'));
  await ra.stop();
  // 12 空房超时（中继 B：上限 2，超时 1.5s）
  rb = await startRelay(B, { MAX_ROOMS: '2', ROOM_IDLE_MS: '1500', STALE_MS: String(STALE_MS) }); relays.push(rb);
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
  // ===== 以下为 CF 版新增 =====
  // 13 排队的人本身不会因空闲被回收（排队连接不发心跳也不算断线）
  {
    const bq2 = new C(B, 3011, 'host'); await bq2.ev('queued');
    const k2 = setInterval(() => { for (const x of [b2, bq]) try { x.send({ to: 'x', data: { type: 'lobby' } }); } catch (e) {} }, 400);
    clearInterval(bq2.hb); // 排队时真实客户端不发 _ping
    await sleep(3500); clearInterval(k2);
    ok('CF+ 排队中的人等 3.5s（> 空房超时、> 心跳超时）仍在排队，不被回收', !bq2.closed && bq2.sys('created').length === 0 && (await stats(B)).queued >= 1, await stats(B));
    // 14 有好友的房间：房主和好友都只发心跳 → 一起按空房超时关闭
    b2.close(); const c2 = await bq2.ev('created', 3000); bq2.startHb(); // 进房后真实客户端开始发心跳
    const gq2 = new C(B, 3011, 'guest'); await gq2.ev('joined');
    const e1 = await bq2.ev('room_expired', 4000); const e2 = await gq2.ev('room_expired', 1000);
    const cl1 = await bq2.waitClose(), cl2 = await gq2.waitClose();
    ok('CF+ 空房回收：房主和好友都只发心跳 → 两人都收到 room_expired 并以 4006 关闭', !!c2 && !!e1 && !!e2 && cl1 && cl1.code === 4006 && cl2 && cl2.code === 4006, [cl1, cl2]);
    // 14b 心跳超时：连接还在但不再发 _ping（真实客户端每 20s 一次）→ 判断线，以 1000 heartbeat_timeout 关闭并释放
    const b5 = new C(B, 3020, 'host'); await b5.ev('created', 3000); clearInterval(b5.hb);
    const cl5 = await b5.waitClose(6000); await sleep(200); const s5 = await stats(B);
    ok('CF+ 心跳超时：房主连接还在但不发心跳 → 以 1000 heartbeat_timeout 关闭，按 dropped 释放', cl5 && cl5.code === 1000 && cl5.reason === 'heartbeat_timeout' && s5.released.dropped >= 1, { cl5, released: s5.released, active: s5.active });
    for (const c of [b2, bq, bq2, gq2, b5]) c.close();
  }
  await sleep(300); await rb.stop();
  // 15 重启后计数正确：开 30 间 + 3 人排队 → 杀掉 wrangler dev → 同一存储目录重启
  rr = await startRelay(A, { MAX_ROOMS: '30', ROOM_IDLE_MS: '600000', STALE_MS: String(STALE_MS), LEASE_MS: '2000' }); relays.push(rr);
  {
    const hs = []; for (let i = 0; i < 30; i++) hs.push(new C(A, 6000 + i, 'host'));
    await Promise.all(hs.map((h) => h.ev('created')));
    const qs = []; for (let i = 0; i < 3; i++) { const q = new C(A, 6100 + i, 'host'); await q.ev('queued'); qs.push(q); }
    await sleep(4500); // 期间租约（2s）到期至少 2 次，向房间核对后应全部续期
    const s0 = await stats(A);
    ok('CF+ 租约到期核对：房间都在 → 续期，不误回收（4.5s 后仍 30/3）', s0.active === 30 && s0.queued === 3 && s0.released.dropped === 0, { active: s0.active, queued: s0.queued, released: s0.released });
    const persist = rr.persist;
    await rr.stop();
    await sleep(300);
    ok('CF+ 重启：wrangler dev 关掉后所有连接都断开', [...hs, ...qs].every((c) => c.closed), [...hs, ...qs].filter((c) => !c.closed).length);
    rr = await startRelay(A, { MAX_ROOMS: '30', ROOM_IDLE_MS: '600000', STALE_MS: String(STALE_MS), LEASE_MS: '2000' }, persist); relays.push(rr);
    const s1 = await stats(A);
    ok('CF+ 重启后计数正确：从存储恢复 30 间 + 3 人排队，核对后回收为 active=0 queued=0', s1.boot.restoredActive === 30 && s1.boot.restoredQueued === 3 && s1.active === 0 && s1.queued === 0 && s1.boot.reconcileReleased === 30 && s1.boot.reconcileDequeued === 3, { boot: s1.boot, active: s1.active, queued: s1.queued });
    // 16 并发抢第 30 间房：先开 29 间，再同时发 10 个开房请求
    const h2 = []; for (let i = 0; i < 29; i++) h2.push(new C(A, 6200 + i, 'host'));
    await Promise.all(h2.map((h) => h.ev('created')));
    const race = []; for (let i = 0; i < 10; i++) race.push(new C(A, 6300 + i, 'host'));
    await Promise.all(race.map((c) => c.wait((m) => m.type === '_sys' && (m.event === 'created' || m.event === 'queued'))));
    await sleep(300);
    const won = race.filter((c) => c.sys('created').length === 1);
    const aheads = race.filter((c) => !c.sys('created').length).map((c) => c.last('queued').ahead).sort((a, b) => a - b);
    const s2 = await stats(A);
    ok('CF+ 并发抢第 30 间：10 个同时开房 → 恰好 1 个开成，9 个排队，名次 0..8 不重复', won.length === 1 && aheads.join() === '0,1,2,3,4,5,6,7,8' && s2.active === 30 && s2.queued === 9, { won: won.length, aheads, active: s2.active, queued: s2.queued });
    // 并发释放：同时关 3 间 → 排队前 3 位依次进房，剩下 6 人名次变 0..5
    const order = race.filter((c) => !c.sys('created').length).sort((a, b) => a.sys('queued')[0].ahead - b.sys('queued')[0].ahead);
    h2[0].close(); h2[1].close(); h2[2].close();
    const got3 = await Promise.all(order.slice(0, 3).map((c) => c.ev('created', 3000)));
    await sleep(400);
    const rest = order.slice(3).map((c) => c.last('queued').ahead);
    const s3 = await stats(A);
    ok('CF+ 并发释放 3 间：排队前 3 位按先后进房，后面 6 人名次变 0..5，active 仍=30', got3.every(Boolean) && rest.join() === '0,1,2,3,4,5' && s3.active === 30 && s3.queued === 6, { rest, active: s3.active, queued: s3.queued, released: s3.released });
    for (const c of [...h2, ...race]) c.close();
    await sleep(500);
    const s4 = await stats(A);
    ok('CF+ 全部关闭后计数回到 0（不漏记、不多记）', s4.active === 0 && s4.queued === 0, { active: s4.active, queued: s4.queued, opened: s4.opened, released: s4.released });
  }
  // 17 单人模式不受限：单人不连中继（浏览器测试里验证满员时单人照常开局）；中继侧确认满员时 /ws 以外的请求照常
  ok('CF+ 中继对非房间请求照常应答（单人模式不连中继，不受上限影响；浏览器端另测）', (await (await fetch(`http://127.0.0.1:${A}/`)).text()) === 'ok');
} catch (e) { ok('异常', false, String(e && e.stack || e)); }
await sleep(300);
for (const r of relays) { try { await r.stop(); } catch (e) {} }
fs.writeFileSync(process.env.CF_RELAY_JSON || '/tmp/cf_roomcap_relay_test.json', JSON.stringify({ results, wrangler: relays.map((r) => ({ pgid: r.pid, persist: r.persist })) }, null, 1));
if (process.env.CF_LOGDIR) relays.forEach((r, i) => fs.writeFileSync(`${process.env.CF_LOGDIR}/wrangler_relaytest_${i + 1}_pgid${r.pid}.log`, r.logs.join('\n') + '\n'));
for (const r of relays) console.log(`--- wrangler pgid=${r.pid} log (gate events tail) ---\n` + r.logs.filter((l) => l.includes('"ev"') || l.includes('ERR') || /error/i.test(l)).slice(-15).join('\n'));
console.log(`SUMMARY ${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
