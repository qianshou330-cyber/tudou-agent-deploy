#!/usr/bin/env python3
"""[LOBBYFLOW B on LOBBYFLOW A] 大厅流程改版 · 第 B 步（联机路径）。可重放补丁。
用法:
  python3 tools/apply_lobbyflow_b_on_lobbyflow.py --base release_lobbyflow --out release_lobbyflow_b
基线: index.html md5 只认 6f4bc698d446a906fe52c479e0671416（release_lobbyflow，A 步），其它一律拒绝；已含 LOBBYFLOW-B 也拒绝。
内容（design_lobby_flow/PLAN.md §3.3 §3.4 §6 §7.2 §7.5 §7.6，Q3/Q4/Q7/Q10/Q11）:
  联机半屏（创建房间 / 输房号加入 / 线路）只记意图；选角页按意图（single/host/join/edit）分派主按钮；?room= 落选角页（加入）；
  sendMyCharMsg() 合并两处 char 发送（字段不变）；房间页「详细选角」/ 退出确认 /「添加 AI 队友」；P5 联机暂停「退出并离开房间」；返回栈补全联机层。
  不改联机网络逻辑 / 消息字段 / 存档字段；不碰子弹 / 弹壳；window.onload 只改 ?room= 这一处。
规则: 每个锚点必须在当前文本里恰好 1 次，否则报错退出且不写任何文件；--out 已存在拒绝覆盖；--help 不构建；源文件 md5 写死校验。"""
import sys, hashlib, shutil, pathlib, argparse
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_MD5 = '6f4bc698d446a906fe52c479e0671416'
SRC_DIR = ROOT / 'tools' / 'lobbyflow_b_src'
A_JS = ROOT / 'tools' / 'lobbyflow_src' / 'lobbyflow.js'          # 锚点：A 步模块原文（整段替换为 B 模块）
A_JS_MD5 = '4084f46542bf9a23db94c6759f70b9a9'
SRC_MD5 = {
    'lobbyflow_b.js': '60030c5565294a89395f74488b5b51e4',
    'mode_sheet.html': '9e0c1589c3404415782732442ebb77fd',
    'lobbyflow_b.css': '04cf925091dd9a2eb5830eaafa7758ce',
}
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（index.html md5 必须是 6f4bc698…，即 release_lobbyflow）')
ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)
raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 != BASE_MD5: sys.exit(f'拒绝：基线 md5 {md5} ≠ {BASE_MD5}（只认 release_lobbyflow）')
html = raw.decode('utf-8')
if 'LOBBYFLOW-B' in html: sys.exit('拒绝：基线里已有 LOBBYFLOW-B')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src = {}
for fn, want in SRC_MD5.items():
    b = (SRC_DIR / fn).read_bytes(); got = hashlib.md5(b).hexdigest()
    if got != want: sys.exit(f'拒绝：源文件 {fn} md5 {got} ≠ {want}')
    src[fn] = b.decode('utf-8')
ab = A_JS.read_bytes()
if hashlib.md5(ab).hexdigest() != A_JS_MD5: sys.exit(f'拒绝：{A_JS} md5 不是 {A_JS_MD5}')
a_js = ab.decode('utf-8')

B = [
  ('B1 window.onload 的 ?room=NNNN：不再直接 joinFriendRoom，改落选角页（加入）；lfbHooks 不在时退回原行为',
   "        document.getElementById('joinCodeInput').value = qp;\n        updateRegionBadge();\n        setOverlay('lobbyOverlay');\n        joinFriendRoom(qp);\n",
   "        document.getElementById('joinCodeInput').value = qp;\n        updateRegionBadge();\n        if (!(lfbHooks.invite && lfbHooks.invite(qp))) { setOverlay('lobbyOverlay'); joinFriendRoom(qp); } // [LOBBYFLOW-B] Q2：落选角页（加入），一键加入；URL 保留 ?room=\n"),
  ('B2 startBtn：按意图分派（host / join / edit），single 仍是 startSolo()',
   "  document.getElementById('startBtn').addEventListener('click', () => { startSolo(); }); // [LOBBYFLOW]\n",
   "  document.getElementById('startBtn').addEventListener('click', () => { if (lfbHooks.start && lfbHooks.start()) return; startSolo(); }); // [LOBBYFLOW] [LOBBYFLOW-B] 按意图分派\n"),
  ('B3 新增 sendMyCharMsg()（房主 roster[0].charId + broadcastLobby；客机 hostConn.send，字段不变）',
   "\n  function renderLobbyCharPicker() {\n",
   "\n  function sendMyCharMsg(cid, conn) { // [LOBBYFLOW-B] 两处 char 发送点合一：条件与字段 {type,charId,ld,ttl,ttNeed} 不变\n"
   "    cid = cid || selectedCharId;\n"
   "    if (net.mode === 'host' && net.roster[0]) { net.roster[0].charId = cid; broadcastLobby(); return 'host'; }\n"
   "    const c = conn || net.hostConn;\n"
   "    if (net.mode === 'client' && c && c.open) { c.send({ type: 'char', charId: cid, ld: cb1Loadout(cid), ttl: cb1Title(cid), ttNeed: (typeof tutShouldRunCombat === 'function' && tutShouldRunCombat()) ? 1 : 0 }); return 'client'; }\n"
   "    return '';\n  }\n\n  function renderLobbyCharPicker() {\n"),
  ('B4 房间页点头像换角色：改调 sendMyCharMsg(ch.id)',
   "        if (net.mode === 'host' && net.roster[0]) {\n          net.roster[0].charId = ch.id;\n          broadcastLobby();\n        } else if (net.mode === 'client' && net.hostConn && net.hostConn.open) {\n"
   "          net.hostConn.send({ type: 'char', charId: ch.id, ld: cb1Loadout(ch.id), ttl: cb1Title(ch.id), ttNeed: tutShouldRunCombat() ? 1 : 0 }); // [LBSRV] 可选\n        }\n",
   "        sendMyCharMsg(ch.id); // [LOBBYFLOW-B] 原：房主改 roster[0] + broadcastLobby / 客机 hostConn.send（条件、字段不变）\n"),
  ('B5 加入成功时的 char 消息：改调 sendMyCharMsg(selectedCharId, conn)',
   "          conn.send({ type: 'char', charId: selectedCharId, ld: cb1Loadout(selectedCharId), ttl: cb1Title(selectedCharId), ttNeed: (typeof tutShouldRunCombat==='function' && tutShouldRunCombat()) ? 1 : 0 }); // [LBSRV] 可选\n",
   "          sendMyCharMsg(selectedCharId, conn); // [LOBBYFLOW-B] 字段不变（原 [LBSRV] 可选字段 ld/ttl/ttNeed）\n"),
  ('B6 Q11「添加AI队友测试」→「添加 AI 队友」',
   '>+ 添加AI队友测试</button>', '>+ 添加 AI 队友</button>'),
  ('B7 #lobbyBackBtn 文案与去向一致（resetNet + 回大厅）',
   '>返回单人选角</button>', '>返回大厅</button>'),
  ('B8 房间页新增「详细选角」（回选角页 edit）',
   '<div id="lobbyCharPicker" class="lobby-char-picker"></div>\n',
   '<div id="lobbyCharPicker" class="lobby-char-picker"></div>\n        <button id="lfEditBtn" class="btn-secondary lf-edit-btn" type="button">详细选角（开局武器 / 天赋 / 帽子）</button><!-- [LOBBYFLOW-B] -->\n'),
  ('B9 选角页难度行旁加「难度由房主决定」（Q10，join / 客机 edit 时显示）',
   '        <button id="lfBackBtn" class="btn-secondary lf-back-btn" type="button">‹ 返回</button>\n',
   '        <div id="lfDiffNote" class="lf-diff-note">难度由房主决定</div><!-- [LOBBYFLOW-B] -->\n        <button id="lfBackBtn" class="btn-secondary lf-back-btn" type="button">‹ 返回</button>\n'),
  ('B10 联机半屏占位 → 创建房间 / 输房号加入 / 线路',
   '    <div class="lf-sheet" id="lfSheetMode" role="dialog" aria-modal="true" aria-label="建房联机"><!-- [LOBBYFLOW] B 步：联机半屏（创建房间 / 输房号加入 / 线路）。A 步留空壳，「建房联机」仍走原 #openLobbyBtn → #lobbyOverlay -->\n'
   '      <div class="lf-sheet-mask" data-lf-close="1"></div>\n'
   '      <div class="lf-sheet-card"><div class="lf-sheet-grip"></div><h2 class="lf-sheet-title">建房联机</h2><p class="lf-sheet-note">（B 步实现）</p></div>\n'
   '    </div>\n',
   src['mode_sheet.html']),
  ('B11 A 步 LOBBYFLOW 模块整段 → A+B 模块（意图 / 联机半屏 / 邀请 / 详细选角 / 退出确认 / P5 / 返回栈联机层）',
   a_js, src['lobbyflow_b.js']),
  ('B12 </head> 前插 LOBBYFLOW-B 样式',
   '</head>\n', '<style id="lobbyflow-b-css">\n' + src['lobbyflow_b.css'] + '</style>\n</head>\n'),
]
for name, old, new in B:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
    html = html.replace(old, new, 1)
for i in ['titleOverlay', 'charGrid', 'startBtn', 'openLobbyBtn', 'lbEntry', 'singleBtn', 'lobbyOverlay', 'lobbyEntryView', 'lobbyRoomView', 'joinCodeInput',
          'lobbyBackBtn', 'leaveRoomBtn', 'addBotBtn', 'quitBtn', 'backTitleBtn', 'lfSheetMode', 'lfCreateBtn', 'lfJoinInput', 'lfJoinBtn', 'lfEditBtn', 'lfDiffNote']:
    c = html.count(f'id="{i}"')
    if c != 1: sys.exit(f'校验失败：id="{i}" 出现 {c} 次')
if html.count("type: 'char'") != 1: sys.exit("校验失败：char 消息构造应只剩 sendMyCharMsg 一处")
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
