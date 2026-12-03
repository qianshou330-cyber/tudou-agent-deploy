#!/usr/bin/env python3
"""[ROOMCAP] 联机房间上限 30 + 排队 + 释放，以及联机结算页「返回房间」。

用法：
  python3 tools/apply_roomcap.py [--src release_feel1] [--out release_roomcap] [--relay-out relay_roomcap] [--no-relay]
- 读 --src 目录（只读），整目录复制到 --out，再对 --out/index.html 做精确匹配替换；
  每个锚点必须恰好命中 1 次，否则报错退出（不会静默跳过），--out 不会留下半成品。
- 中继：relay/（Cloudflare 版，原样拷到 <relay-out>/cf/，本轮不改）；
        server_deploy/relay-node/（Node 版 potato-relay，补丁后输出到 <relay-out>/node/）。
可在 release_feel1b / release_chars_b1 的结果上叠加运行（--src 指过去即可）。
"""
import argparse, pathlib, shutil, sys, tempfile

G = pathlib.Path('/workspace/share/uploaded_game')
SRC_DIR = pathlib.Path(__file__).resolve().parent / 'roomcap_src'
ap = argparse.ArgumentParser()
ap.add_argument('--src', default='release_feel1')
ap.add_argument('--out', default='release_roomcap')
ap.add_argument('--relay-out', default='relay_roomcap')
ap.add_argument('--no-relay', action='store_true')
a = ap.parse_args()
src = (G / a.src) if not a.src.startswith('/') else pathlib.Path(a.src)
out = (G / a.out) if not a.out.startswith('/') else pathlib.Path(a.out)
rout = (G / a.relay_out) if not a.relay_out.startswith('/') else pathlib.Path(a.relay_out)
if src.resolve() == out.resolve(): sys.exit('输出目录不能等于输入目录')

def patcher(text, label):
    st = {'s': text}
    def rep(old, new, n=1):
        c = st['s'].count(old)
        if c != n: sys.exit(f'[{label}] 锚点命中 {c} 次（期望 {n}）：{old[:100]!r}')
        st['s'] = st['s'].replace(old, new)
    return st, rep

# ---------------- 客户端 index.html ----------------
html = (src / 'index.html').read_text()
if '[ROOMCAP]' in html: sys.exit('输入里已经有 [ROOMCAP] 标记，不重复打补丁')
st, rep = patcher(html, 'index.html')
CLIENT_JS = (SRC_DIR / 'client.js').read_text()

# 1) 样式
rep("  .net-status {\n", """  /* [ROOMCAP] 排队提示 */
  .room-queue-box { margin: 4px 0 10px; padding: 12px 12px 10px; border: 2px solid #f59e0b; border-radius: 12px; background: rgba(245,158,11,0.12); text-align: center; }
  .room-queue-text { font-size: 16px; font-weight: 900; color: #fde68a; line-height: 1.35; }
  .room-queue-sub { font-size: 12px; color: var(--muted); margin: 4px 0 8px; }
  #roomQueueCancelBtn { min-height: 44px; width: 100%; font-size: 14px; }
  #lobbyRoomView.rc-queued #netStatusText { display: none; }
  #lobbyRoomView.rc-queued #copyRoomBtn, #lobbyRoomView.rc-queued #addBotBtn, #lobbyRoomView.rc-queued #startCoopBtn { display: none !important; }
  .net-status {
""")
# 2) 排队提示框（房间视图里，状态行下面）
rep('<div id="netStatusText" class="net-status">正在连接 P2P 联机服务...</div>\n',
    '<div id="netStatusText" class="net-status">正在连接 P2P 联机服务...</div>\n'
    '        <div id="roomQueueBox" class="room-queue-box" style="display:none;" role="status" aria-live="polite">\n'
    '          <div id="roomQueueText" class="room-queue-text">房间繁忙，排队等待中，前面还有 0 人</div>\n'
    '          <div class="room-queue-sub">有空位会按先后顺序自动开房，请不要关闭页面</div>\n'
    '          <button id="roomQueueCancelBtn" class="btn-secondary" type="button">取消排队</button>\n'
    '        </div>\n')
# 3) 结算页「返回房间」按钮
rep('        <button id="restartBtn" class="btn-primary" type="button"></button>\n',
    '        <button id="backRoomBtn" class="btn-primary" style="display:none;" type="button">返回房间</button>\n'
    '        <button id="restartBtn" class="btn-primary" type="button"></button>\n')
# 4) 工具函数
rep('  function roomWsUrl(room, role) {', CLIENT_JS + '  function roomWsUrl(room, role) {')
# 5) 开房：排队消息
rep("""        if (msg && msg.type === '_sys' && msg.event === 'created') {
          settled = true;
          net.roomCode = code;""", """        if (msg && msg.type === '_sys' && msg.event === 'queued') { roomcapShowQueue(msg, ws); return; } // [ROOMCAP]
        if (msg && msg.type === '_sys' && msg.event === 'queue_cancelled') { settled = true; return; } // [ROOMCAP]
        if (msg && msg.type === '_sys' && msg.event === 'created') {
          settled = true;
          roomcapHideQueue(); // [ROOMCAP]
          net.roomCode = code;""")
# 6) 心跳启动时挂上空房超时提示
rep('    if (net.hbTimer) clearInterval(net.hbTimer);', '    roomcapWatchWs(net.ws); // [ROOMCAP]\n    if (net.hbTimer) clearInterval(net.hbTimer);')
# 7) resetNet 清回房状态
rep("    net.mode = 'solo';\n    net.roomCode = '';", "    net.mode = 'solo';\n    net.roomCode = '';\n    roomcapResetAfter(); roomcapHideQueue(); // [ROOMCAP]")
# 8) 结算页
# 只锚 endlessBtn 这一行（chars_b1 在它和 setOverlay('endOverlay') 之间插了 cb1RenderEnd），在它后面紧接插入
rep("    document.getElementById('endlessBtn').style.display = victory ? 'block' : 'none';\n",
    "    document.getElementById('endlessBtn').style.display = victory ? 'block' : 'none';\n    roomcapMarkGameEnd(); // [ROOMCAP]\n")
# 9) 房主收到好友回房
rep("    if (data.type === 'vdrain') { vdOnPeerMsg(peerId, data); return; } // [VAMP_DRAIN]\n",
    "    if (data.type === '_room_back') { roomcapOnPeerBack(peerId); return; } // [ROOMCAP]\n"
    "    if (data.type === 'vdrain') { vdOnPeerMsg(peerId, data); return; } // [VAMP_DRAIN]\n")
# 10) 好友收到回房状态
rep("    } else if (data.type === 'lobby') {", "    } else if (data.type === 'room_state') { // [ROOMCAP]\n      roomcapOnState(data);\n    } else if (data.type === 'lobby') {")
# 11) 新一局开始：清回房状态（好友 / 房主）
rep("      if (data.type === 'start') {\n        game = createFreshGame(selectedCharId);",
    "      if (data.type === 'start') {\n        roomcapResetAfter(); // [ROOMCAP]\n        game = createFreshGame(selectedCharId);")
rep("    createCoopTeammates();\n", "    createCoopTeammates();\n    roomcapResetAfter(); // [ROOMCAP]\n")
# 12) 房主转交后大家都在房间里
rep("  function onHostMigrated() {", "  function onHostMigrated() {\n    roomcapResetAfter(); // [ROOMCAP]")
rep("    net.roster = [{ slot: 0, name: 'P1 房主', charId: selectedCharId || me.charId, isBot: false, peerId: net.myPeerId || null }];",
    "    roomcapResetAfter(); // [ROOMCAP]\n    net.roster = [{ slot: 0, name: 'P1 房主', charId: selectedCharId || me.charId, isBot: false, peerId: net.myPeerId || null }];")
# 13) 有人离开时刷新回房状态
rep("    if (state === 'shop' || state === 'levelup') checkCoopAllReady();\n  }",
    "    if (state === 'shop' || state === 'levelup') checkCoopAllReady();\n"
    "    if (net.rcAfter) { roomcapBroadcastState(); if (state === 'title' && net.rcHostBack) { const t = roomcapLobbyText(); if (t) document.getElementById('netStatusText').textContent = t; } } // [ROOMCAP]\n  }")
# 14) 大厅头像状态
rep("${m.isBot ? 'AI队友' : (i === 0 ? '房主' : '已就绪')}", "${m.isBot ? 'AI队友' : roomcapSlotTag(i)}")
# 15) 结算页按钮：返回房间；联机时「更换土豆特工」= 离开房间
# 只锚 backTitleBtn 监听的第一行，不依赖它下面的内容（chars_b1 等可能改结算页逻辑）
rep("  document.getElementById('backTitleBtn').addEventListener('click', () => {\n",
    "  document.getElementById('backRoomBtn').addEventListener('click', () => { SFX.init(); roomcapBackToRoom(); }); // [ROOMCAP]\n"
    "  document.getElementById('roomQueueCancelBtn').addEventListener('click', () => { SFX.init(); roomcapCancelQueue(); }); // [ROOMCAP]\n"
    "  document.getElementById('backTitleBtn').addEventListener('click', () => {\n    if (isCoopMode()) roomcapLeaveRoom(); // [ROOMCAP] 联机结算页点这里 = 离开房间\n")
# 16) 结算后在房间里点「退出房间」：房主交出房主身份而不是踢人（结算前的原行为不变）
rep("  document.getElementById('leaveRoomBtn').addEventListener('click', () => {\n    resetNet();",
    "  document.getElementById('leaveRoomBtn').addEventListener('click', () => {\n    if (net.rcAfter || net.rcQueued) roomcapLeaveRoom(); // [ROOMCAP]\n    resetNet();")

tmp = pathlib.Path(tempfile.mkdtemp(prefix='roomcap_', dir=str(out.parent)))
try:
    shutil.copytree(src, tmp / 'site', symlinks=True)
    (tmp / 'site' / 'index.html').write_text(st['s'])
    if out.exists(): shutil.rmtree(out)
    shutil.move(str(tmp / 'site'), str(out))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f'index.html → {out}/index.html')

# ---------------- 中继（Node 版 potato-relay） ----------------
if not a.no_relay:
    node_src = G / 'server_deploy' / 'relay-node'
    js = (node_src / 'server.js').read_text()
    if '[ROOMCAP]' in js: sys.exit('server.js 已含 [ROOMCAP]')
    rst, rrep = patcher(js, 'server.js')
    rrep("// 只监听 127.0.0.1，由 nginx 反代 /ws 与 /region。\n",
         "// 只监听 127.0.0.1，由 nginx 反代 /ws 与 /region。\n// [ROOMCAP] 同时进行中的房间上限 MAX_ROOMS（默认 30），超出的开房请求排队；见文件末尾。\n")
    rrep("  if (url.pathname === '/healthz') { res.writeHead(200); res.end('ok rooms=' + rooms.size); return; }\n",
         "  if (url.pathname === '/healthz') { res.writeHead(200); res.end('ok rooms=' + rooms.size); return; }\n"
         "  if (url.pathname === '/stats') { res.writeHead(200, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }); res.end(JSON.stringify({ cap: MAX_ROOMS, active: rooms.size, queued: queue.length, idleMs: ROOM_IDLE_MS, heartbeatMs: HEARTBEAT_MS, ...counters })); return; } // [ROOMCAP] 只在本机可见（nginx 只反代 /ws 和 /region）\n")
    rrep("  gs.sort((a, b) => (a.meta.joinedAt || 0) - (b.meta.joinedAt || 0));\n",
         "  // [ROOMCAP] 优先交给最早在结算页点「返回房间」的人，其次按加入先后\n"
         "  gs.sort((a, b) => ((a.meta.backAt ? 0 : 1) - (b.meta.backAt ? 0 : 1)) || ((a.meta.backAt || 0) - (b.meta.backAt || 0)) || ((a.meta.joinedAt || 0) - (b.meta.joinedAt || 0)));\n")
    i = rst['s'].find('function onConn(ws, room, role) {')
    if i < 0 or rst['s'].count('function onConn(ws, room, role) {') != 1: sys.exit('[server.js] 找不到 onConn')
    tail_old = rst['s'][i:]
    if not tail_old.rstrip().endswith("server.listen(PORT, HOST, () => console.log(`potato-relay listening on ${HOST}:${PORT}`));"):
        sys.exit('[server.js] 文件尾与预期不符')
    rst['s'] = rst['s'][:i] + (SRC_DIR / 'relay_tail.js').read_text()
    node_out = rout / 'node'
    if node_out.exists(): shutil.rmtree(node_out)
    node_out.mkdir(parents=True)
    (node_out / 'server.js').write_text(rst['s'])
    shutil.copy2(node_src / 'package.json', node_out / 'package.json')
    shutil.copy2(node_src / 'package-lock.json', node_out / 'package-lock.json')
    shutil.copytree(node_src / 'node_modules', node_out / 'node_modules', symlinks=True)
    svc = (G / 'server_deploy' / 'potato-relay.service').read_text()
    sst, srep = patcher(svc, 'potato-relay.service')
    srep("Environment=RELAY_PORT=8787\n", "Environment=RELAY_PORT=8787\nEnvironment=MAX_ROOMS=30\nEnvironment=ROOM_IDLE_MS=600000\nEnvironment=HEARTBEAT_MS=15000\n")
    (node_out / 'potato-relay.service').write_text(sst['s'])
    cf_out = rout / 'cf'
    if cf_out.exists(): shutil.rmtree(cf_out)
    cf_out.mkdir(parents=True)
    for f in ('room.js', 'wrangler.toml'):
        shutil.copy2(G / 'relay' / f, cf_out / f)
    (rout / 'README.txt').write_text('node/ = 打了 [ROOMCAP] 补丁的 potato-relay（Node 版，自有服务器用）；cf/ = Cloudflare Durable Object 版原样拷贝，本轮未改。均由 tools/apply_roomcap.py 生成，不要手改。\n')
    print(f'relay → {rout}/node/server.js（cf/ 原样）')
