#!/usr/bin/env python3
"""[BUGFIX1] M1 bugfix1：F1–F6 六项修复，叠在合并候选 release_merged_v1 上。

输入：release_merged_v1（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_bugfix1），index.html 打补丁，其余文件原样复制。
源码：tools/bugfix1_src/bugfix1_core.js（md5 必须是 SRC_MD5），插在主脚本开头（Audio Engine 之前）。
开关：?bugfix1=0 全关；?dtfix=0 只关 F1。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [BUGFIX1] 拒绝；--out 已存在拒绝；--help 不构建。

  F1 低帧率慢动作：loop() 帧间隔切片（每片 ≤0.05s、总 ≤0.2s、最多 4 片；间隔 >0.5s 按原版 0.05s）
  F2 联机暂停：联机只开 / 关菜单不停游戏；菜单开着输入清零；切后台不暂停；客机 >1.5s 没快照显示等待横幅
  F3 客机火箭溅射 / 自爆爆炸：cb1NetFx kind 3 / 4（cx 字段，老客机也能看到爆炸），新客机补环
  F4 bulletart 预加载挂起：只在单人且已解锁时挂起，8 秒安全释放
  F5 新老混玩：老房主分不清的子弹 / 敌弹画旧版圆点；lobby / char 带可选 bv，不一致提示刷新
  F6 联机灵魂：新美术站立帧（沿用 revive.js 的半透明、蓝色染色、漂浮）
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'bugfix1_src' / 'bugfix1_core.js'
SRC_MD5 = '9af69ac75f0765e008ee14d953eb4a85'
BASES = {'d47c4c5fe0f2c5ec8bfd07853ec9fca8': 'merged_v1（lobbyflow C + bulletart2）'}
MARK = '[BUGFIX1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_merged_v1，md5 d47c4c5f…）')
ap.add_argument('--out', default='release_bugfix1', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes(); md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES: sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html: sys.exit('拒绝：基线里已有 [BUGFIX1]')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5: sys.exit(f'拒绝：bugfix1_core.js md5 {src_md5} ≠ {SRC_MD5}（改过源码请同步更新 SRC_MD5）')
core = SRC.read_text(encoding='utf-8')

AUDIO = '  // ===== Audio Engine（sfx_upgrade v3'
A = [
    # ---------- 公共模块 ----------
    ('C0 主脚本开头插入 BF1 公共模块', AUDIO, core + AUDIO),

    # ---------- F1 ----------
    ('F1 loop() 帧间隔切片',
     '    const dt = Math.min(0.05, (now - lastTime) / 1000);\n    lastTime = now;\n    update(dt);\n',
     '    const raw = (now - lastTime) / 1000; // [BUGFIX1] F1 帧间隔切片（≥20fps 与原版逐位一致）\n'
     '    const dt = Math.min(0.05, raw);\n'
     '    lastTime = now;\n'
     '    const sl = BF1.slice(raw);\n'
     '    if (sl === null) update(dt);\n'
     '    else { let rem = sl, n = 0; do { const s = Math.min(rem, 0.05); update(s); rem -= s; n++; } while (rem > 1e-4 && n < 4 && state === \'playing\'); BF1.st.slices += n; BF1.st.sliced++; }\n'
     '    try { BF1.netWatch(); } catch (e) {} // [BUGFIX1] F2 客机等待横幅\n'),

    # ---------- F2 ----------
    ('F2a togglePause：联机只开 / 关菜单',
     '  function togglePause() {\n    if (state === \'playing\') {\n',
     '  function togglePause() {\n'
     '    if (state === \'playing\' && BF1.coop && isCoopMode()) { BF1.toggleCoopMenu(); return; } // [BUGFIX1] F2 联机暂停只开菜单，游戏继续\n'
     '    if (state === \'playing\') {\n'),
    ('F2b visibilitychange：联机切后台不暂停',
     "    if (document.hidden && state === 'playing') togglePause();\n",
     "    if (document.hidden && state === 'playing' && !(BF1.coop && isCoopMode())) togglePause(); // [BUGFIX1] F2 联机切后台不暂停\n"),
    ('F2c 客机输入：菜单开着清零',
     '      if (REV && REV.frozen(net.mySlot)) { mx = 0; my = 0; }\n',
     '      if ((REV && REV.frozen(net.mySlot)) || BF1.menuOpen()) { mx = 0; my = 0; } // [BUGFIX1] F2 菜单开着不移动\n'),
    ('F2d 房主输入：菜单开着清零',
     '    if (REV && REV.frozen(0)) { mx = 0; my = 0; }\n',
     '    if ((REV && REV.frozen(0)) || BF1.menuOpen()) { mx = 0; my = 0; } // [BUGFIX1] F2 菜单开着不移动\n'),
    ('F2e 客机快照心跳',
     '  function handleClientSnapshot(data) {\n    if (!data) return;\n',
     '  function handleClientSnapshot(data) {\n    if (!data) return;\n    BF1.onSnap(); // [BUGFIX1] F2 记录最近一次快照时间（等待横幅用）\n'),
    ('F2f LOBBYFLOW-B 退出确认「取消」：联机菜单同样关掉',
     "() => { try { if (state === 'paused') togglePause(); } catch (err) {} });   // 取消 = 继续游戏\n",
     "() => { try { if (state === 'paused' || BF1.menuOpen()) togglePause(); } catch (err) {} });   // 取消 = 继续游戏（[BUGFIX1] F2 联机菜单同样关掉）\n"),

    # ---------- F3 ----------
    ('F3a 火箭溅射同步给客机（kind 3）',
     '            spawnExplosion(b.x, b.y, b.splashRadius);\n',
     '            spawnExplosion(b.x, b.y, b.splashRadius);\n'
     '            if (BF1.fx) cb1NetFx(b.x, b.y, b.splashRadius, 3); // [BUGFIX1] F3 客机看到火箭溅射\n'),
    ('F3b 自爆怪爆炸同步给客机（kind 4）',
     '            spawnExplosion(en.x, en.y, 112);\n',
     '            spawnExplosion(en.x, en.y, 112);\n'
     '            if (BF1.fx) cb1NetFx(en.x, en.y, 112, 4); // [BUGFIX1] F3 客机看到自爆\n'),
    ('F3c 新客机 kind 3 / 4 补环',
     '    for (const c of (data.cx || [])) { try { spawnExplosion(c[0], c[1], c[2], false); } catch (e) {} }\n',
     '    for (const c of (data.cx || [])) { try { spawnExplosion(c[0], c[1], c[2], false); BF1.cxRing(c); } catch (e) {} } // [BUGFIX1] F3 kind 3 / 4 补环\n'),

    # ---------- F4 ----------
    ('F4a bulletart arm()：只在单人且已解锁时挂起',
     '      function arm() { if (!startHeld) { startHeld = true; st.holdN++; } }\n',
     '      function arm() { if (!BF1.mayHold()) return; if (!startHeld) { startHeld = true; st.holdN++; st.holdAt = performance.now(); } } // [BUGFIX1] F4 建房 / 加入 / 锁定角色不挂起\n'),
    ('F4b bulletart holding()：8 秒安全释放',
     "      try { if (typeof state !== 'undefined' && state === 'playing') { startHeld = false; return false; } } catch (err) {}\n      return startHeld;\n",
     "      try { if (typeof state !== 'undefined' && state === 'playing') { startHeld = false; return false; } } catch (err) {}\n"
     "      if (startHeld && BF1.hold && st.holdAt && performance.now() - st.holdAt > BF1.HOLD_MS) { startHeld = false; BF1.st.hold8s++; return false; } // [BUGFIX1] F4 8 秒安全释放\n"
     "      return startHeld;\n"),

    # ---------- F5 ----------
    ('F5a 老房主 #fb923c（霰弹 / 火箭分不清）画旧版圆点',
     "      if (r === 6) return 'laser';\n",
     "      if (r === 6) return 'laser';\n"
     "      if (BF1.mix && color === '#fb923c') return null; // [BUGFIX1] F5 霰弹 / 火箭同色同半径分不清：画回旧版圆点\n"),
    ('F5b 老房主敌弹：只保留 Boss 扇形，其它画旧版圆点',
     "    function ekFromR(r) { if (!(r > 0)) return null; if (r <= 6) return 'spitter';",
     "    function ekFromR(r) { if (!(r > 0)) return null; if (BF1.mix) return (r > 6 && r < 7.25) ? 'boss' : null; /* [BUGFIX1] F5 吐酸 / 狙击、炼狱 / 母皇环分不清：画回旧版圆点 */ if (r <= 6) return 'spitter';"),
    ('F5c 房主 lobby 消息带可选版本戳 bv',
     "    const msg = { type: 'lobby', roster: net.roster };\n",
     "    const msg = { type: 'lobby', roster: net.roster }; if (BF1.mix) msg.bv = BF1.BV; // [BUGFIX1] F5 可选版本戳\n"),
    ('F5d 客机 char 消息带可选版本戳 bv',
     "c.send({ type: 'char', charId: cid, ",
     "c.send({ type: 'char', bv: BF1.mix ? BF1.BV : undefined, charId: cid, "),
    ('F5e 房主收到 char：比对 bv',
     "    } else if (data.type === 'char') {\n      const m = net.roster.find(r => r.peerId === peerId);\n",
     "    } else if (data.type === 'char') {\n      BF1.checkBv(data.bv, 'p:' + peerId); // [BUGFIX1] F5\n      const m = net.roster.find(r => r.peerId === peerId);\n"),
    ('F5f 客机收到 lobby：比对 bv',
     "    } else if (data.type === 'lobby') {\n      net.roster = data.roster || [];\n",
     "    } else if (data.type === 'lobby') {\n      BF1.checkBv(data.bv, 'host'); // [BUGFIX1] F5\n      net.roster = data.roster || [];\n"),

    # ---------- F6 ----------
    ('F6a drawIn：灵魂改画新美术站立帧',
     "        if (opt.tint !== CORPSE_TINT) { keepAlive(rec, now); return false; }   // 灵魂等：原版（素材续命，不释放）\n"
     "        const slot = corpseSlot(); if (slot == null) return false;\n"
     "        const D = REV.S.anims[slot] && REV.S.anims[slot].death; if (!D) return false;\n"
     "        state = 'death'; t = Math.max(0, REV.S.clock - D.t0); corpse = D; facing = D.facing || 1; key = slot;\n"
     "        const tr = tracker('s' + slot, charId); tr.state = 'death'; tr.deadT0 = now - t; tr.seen = now;\n",
     "        const soulArt = BF1.soul && opt.tint === BF1.SOUL_TINT;   // [BUGFIX1] F6 灵魂：新美术站立帧（半透明 / 蓝色 / 漂浮由 revive.js 给）\n"
     "        if (opt.tint !== CORPSE_TINT && !soulArt) { keepAlive(rec, now); return false; }   // 灵魂等：原版（素材续命，不释放）\n"
     "        if (soulArt) { state = 'stand'; t = 0; BF1.st.soul++; }\n"
     "        else {\n"
     "        const slot = corpseSlot(); if (slot == null) return false;\n"
     "        const D = REV.S.anims[slot] && REV.S.anims[slot].death; if (!D) return false;\n"
     "        state = 'death'; t = Math.max(0, REV.S.clock - D.t0); corpse = D; facing = D.facing || 1; key = slot;\n"
     "        const tr = tracker('s' + slot, charId); tr.state = 'death'; tr.deadT0 = now - t; tr.seen = now;\n"
     "        }\n"),
    ('F6b drawIn：灵魂不走帽子变体（本机存档不代表队友）',
     "      if (rec.variants) {\n        const v = variantRec(rec, charId, st, key, now);\n",
     "      if (rec.variants && !(inRev && BF1.soul && opt.tint === BF1.SOUL_TINT)) { // [BUGFIX1] F6\n        const v = variantRec(rec, charId, st, key, now);\n"),
]
bad = False
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: bad = True
if bad: sys.exit('有锚点不是恰好 1 次，退出（未写任何文件）')
for name, old, new in A: html = html.replace(old, new, 1)
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
