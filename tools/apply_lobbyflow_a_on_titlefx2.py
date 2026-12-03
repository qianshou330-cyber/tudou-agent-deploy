#!/usr/bin/env python3
"""[LOBBYFLOW A on TITLEFX2] 大厅流程改版 · 第 A 步（单人路径 + 视图状态机 + 返回栈），叠加城市榜返回修复（CITYFIX C1）。可重放补丁。
用法:
  python3 tools/apply_lobbyflow_a_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_lobbyflow
基线: index.html md5 只认 3f05d9cca10267349236b0c2c571cc22（线上 release_animfw4e_titlefx2），其它一律拒绝；基线里已有 CITYFIX / LOBBYFLOW 也拒绝。
步骤:
  1) C1：复现 tools/apply_cityfix_on_titlefx2.py 的同一处替换（城市榜根视图「返回」= 关面板），并校验替换后的这一行与 release_cityfix/index.html 中对应行逐字相同
     （若 release_cityfix 不在，则校验内置的期望行，且 release_cityfix 的 index md5 必须是 dca1ef22…）。
  2) 大厅改版 A 步：HTML H0–H3、城市榜返回图防拖 D1–D2、CSS S1、JS J1–J5（见 A 列表）。大块源文件在 tools/lobbyflow_src/，md5 写死校验。
设计依据: design_lobby_flow/PLAN.md §3.2 §4 §6 §7（Q1–Q12 按推荐）。不新增 overlay、不改 setOverlay 的 id 列表、state 始终是 'title'；
  不改联机网络逻辑 / 消息格式 / 存档字段；不碰子弹 / 弹壳代码；ANIMFW 只在 titleOn()/tick() 加大厅视图判断（PLAN §7.8）；TITLEFX、sfx/bgm/vfx_smoke/蛮牛、
  window.onload（含 ?room=）、REV 一律不动。
规则: 每个锚点必须在当前文本里恰好 1 次，否则报错退出且不写任何文件；--out 已存在拒绝覆盖；--help 不构建。"""
import sys, hashlib, shutil, pathlib, argparse
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_MD5 = '3f05d9cca10267349236b0c2c571cc22'
CITYFIX_MD5 = 'dca1ef22dcd8ff65b4d5a6cc18f08d12'
SRC_DIR = ROOT / 'tools' / 'lobbyflow_src'
SRC_MD5 = {
    'lobbyflow.css': '8e90bda6bfe9dff5b472b7a454adc0f0',
    'title_body.html': '489c701e43c7c18d2169bf6e1fe08110',
    'lobbyflow.js': '4084f46542bf9a23db94c6759f70b9a9',
}
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（index.html md5 必须是 3f05d9cc…，即 release_animfw4e_titlefx2）')
ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
ap.add_argument('--cityfix', default='release_cityfix', help='用于逐行比对 C1 的 release_cityfix 目录（只读；默认 release_cityfix）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out, cfdir = P(a.base), P(a.out), P(a.cityfix)
raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 != BASE_MD5: sys.exit(f'拒绝：基线 md5 {md5} ≠ {BASE_MD5}（只认 release_animfw4e_titlefx2）')
html = raw.decode('utf-8')
if 'CITYFIX' in html or 'LOBBYFLOW' in html: sys.exit('拒绝：基线里已有 CITYFIX / LOBBYFLOW')
if out.exists(): sys.exit(f'拒绝：{out} 已存在，不覆盖')
src = {}
for fn, want in SRC_MD5.items():
    b = (SRC_DIR / fn).read_bytes(); got = hashlib.md5(b).hexdigest()
    if got != want: sys.exit(f'拒绝：源文件 {fn} md5 {got} ≠ {want}')
    src[fn] = b.decode('utf-8')

# ---------- 1) CITYFIX C1（与 tools/apply_cityfix_on_titlefx2.py 同一处、同一替换） ----------
C1_OLD = "        if (t.dataset.act === 'back') { if (view === 'consent' || view === 'confirm' || view === 'unavail') back(); else go('near'); }\n"
C1_NEW = "        if (t.dataset.act === 'back') { if (view === 'consent' || view === 'confirm' || view === 'unavail' || view === 'near' || view === 'global' || view === 'tier' || view === 'prov' || view === 'prog') back(); else go('near'); } // [CITYFIX] 根视图返回=回大厅\n"
n = html.count(C1_OLD); print(f'C1 城市榜返回（复现 cityfix）: 命中 {n} 次')
if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
if (cfdir / 'index.html').exists():
    cfb = (cfdir / 'index.html').read_bytes()
    if hashlib.md5(cfb).hexdigest() != CITYFIX_MD5: sys.exit(f'拒绝：{cfdir}/index.html md5 不是 {CITYFIX_MD5}')
    cf = cfb.decode('utf-8')
    if cf.count(C1_NEW) != 1: sys.exit('C1 校验失败：release_cityfix 里找不到逐字相同的替换行')
    # cityfix 与基线的差别必须只有这一行
    if cf != html.replace(C1_OLD, C1_NEW, 1): sys.exit('C1 校验失败：基线 + C1 ≠ release_cityfix/index.html')
    print('C1 校验：基线 + C1 与 release_cityfix/index.html 逐字节相同 ✓')
else:
    print(f'C1 校验：{cfdir} 不在，按内置期望行校验')
html = html.replace(C1_OLD, C1_NEW, 1)

# ---------- 2) LOBBYFLOW A ----------
A = [
  ('H0 #titleOverlay 加 data-view="home" data-sheet=""（不新增 overlay）',
   '  <div id="titleOverlay" class="overlay active">\n',
   '  <div id="titleOverlay" class="overlay active" data-view="home" data-sheet=""><!-- [LOBBYFLOW] 大厅 home / 选角 select；半屏 settings / mode -->\n'),
  ('H1 去掉顶栏 4 个小按钮（整体搬进设置半屏静态 DOM，id 不变），开 .lf-home / .lf-home-brand',
   '    <div class="screen-card title-screen-card">\n      <div class="title-top-utils">\n'
   '        <button id="guideBtn" class="mini-util-btn" type="button">玩法说明</button>\n'
   '        <button id="tutReplayBtn" class="mini-util-btn" type="button">重玩教学</button>\n'
   '        <button id="fullScreenBtn" class="mini-util-btn" type="button">全屏游玩</button>\n'
   '        <button id="paTitleSoundBtn" class="mini-util-btn pa-title-sound" type="button" aria-label="声音设置">声音</button>\n'
   '      </div>\n      <div class="hero-header">',
   '    <div class="screen-card title-screen-card">\n      <div class="lf-home" id="lfHome"><!-- [LOBBYFLOW] 大厅 HOME -->\n      <div class="lf-home-brand">\n      <div class="hero-header">'),
  ('H2 角色卡…底部按钮整段 → 大厅入口（城市榜横幅 / 单人游玩 / 建房联机 / 特工任务（cb1InitUI 追加）/ 设置）+ 选角页 + 设置半屏 + 联机半屏占位',
   '      <div id="charGrid" class="char-grid"></div>\n      <p id="charDescBar" class="char-desc-bar"></p>\n\n'
   '      <div id="diffRow" class="diff-row">\n'
   '        <button class="diff-btn active" data-diff="0" type="button">普通</button>\n'
   '        <button class="diff-btn" data-diff="1" type="button">困难</button>\n'
   '        <button class="diff-btn" data-diff="2" type="button">噩梦</button>\n'
   '      </div>\n      <button type="button" id="lbEntry">城市榜</button>\n      <div class="title-actions">\n'
   '        <button id="startBtn" class="btn-primary" type="button"></button>\n'
   '        <button id="openLobbyBtn" class="btn-coop" type="button">联机开房</button>\n'
   '      </div>\n    </div>\n  </div>\n\n  <!-- Level Up Modal -->\n',
   src['title_body.html']),
  ('H3 玩法说明关闭按钮文案「明白了」（仍写 guide_seen，回到设置半屏）',
   '<button id="guideCloseBtn" class="btn-primary" type="button">明白了，开始战斗！</button>',
   '<button id="guideCloseBtn" class="btn-primary" type="button">明白了</button>'),
  ('D1 城市榜「不可用」视图返回按钮 img 防拖（draggable="false"；鼠标按住移动 >4px 松手不再被当拖拽吞掉点击）',
   '<img src="${lbImg(\'btn_back\')}" alt="返回"></button><h2>城市榜</h2></div><div class="lb-empty">',
   '<img src="${lbImg(\'btn_back\')}" alt="返回" draggable="false"></button><h2>城市榜</h2></div><div class="lb-empty">'),
  ('D2 城市榜各视图顶栏返回按钮 img 防拖（draggable="false"）',
   'const top = (title) => `<div class="lb-top"><button type="button" class="lb-back" data-act="back"><img src="${lbImg(\'btn_back\')}" alt="返回">',
   'const top = (title) => `<div class="lb-top"><button type="button" class="lb-back" data-act="back"><img src="${lbImg(\'btn_back\')}" alt="返回" draggable="false">'),
  ('S1 </head> 前插 LOBBYFLOW 样式',
   '</head>\n',
   '<style id="lobbyflow-css">\n' + src['lobbyflow.css'] + '</style>\n</head>\n'),
  ('J1 startBtn 原处理提成 startSolo()（函数体一字不改）',
   "  // ===== Wire Up Buttons =====\n  document.getElementById('startBtn').addEventListener('click', () => {\n    SFX.init();\n",
   "  // ===== Wire Up Buttons =====\n  function startSolo() { // [LOBBYFLOW] 原 startBtn 点击处理，行为不变\n    SFX.init();\n"),
  ('J2 startSolo() 收尾 + startBtn 绑定（A 步只有单人；B 步按 intent 分派）',
   "    game = createFreshGame(selectedCharId);\n    startWave(1);\n  });\n\n  document.getElementById('muteBtn').addEventListener('click', toggleMute);\n",
   "    game = createFreshGame(selectedCharId);\n    startWave(1);\n  }\n  document.getElementById('startBtn').addEventListener('click', () => { startSolo(); }); // [LOBBYFLOW]\n\n  document.getElementById('muteBtn').addEventListener('click', toggleMute);\n"),
  ('J3 ANIMFW titleOn()：标题层激活但在大厅视图 → 不算选角页（大厅不预取选角动画；联机房间仍按 state===title）',
   "tlV = !!(el && el.classList.contains('active')); try { if (state === 'title') tlV = true; } catch (e) {} } return tlV; }",
   "tlV = !!(el && el.classList.contains('active')); try { if (state === 'title') tlV = true; } catch (e) {} if (el && el.classList.contains('active') && el.dataset.view === 'home') tlV = false; } return tlV; } // [LOBBYFLOW] 大厅视图不预取"),
  ('J4 ANIMFW tick()：大厅视图不画角色卡动画',
   "      const tOn = title && title.classList.contains('active');\n",
   "      const tOn = title && title.classList.contains('active') && title.dataset.view !== 'home'; // [LOBBYFLOW] 大厅视图不画\n"),
  ('J5 主闭包末尾插 LOBBYFLOW 模块（视图 / 半屏 / 设置 / 重玩教学 / 回流 / History API / 快捷键）',
   "  // ===== end anim_upgrade hooks =====\n\n})();\n</script>\n",
   "  // ===== end anim_upgrade hooks =====\n\n" + src['lobbyflow.js'] + "})();\n</script>\n"),
]
for name, old, new in A:
    n = html.count(old); print(f'{name}: 命中 {n} 次')
    if n != 1: sys.exit('锚点不是恰好 1 次，退出（未写任何文件）')
    html = html.replace(old, new, 1)
# 必须仍在且唯一的 id（PLAN §2.2）
for i in ['titleOverlay', 'charGrid', 'charDescBar', 'diffRow', 'startBtn', 'openLobbyBtn', 'lbEntry', 'guideBtn', 'tutReplayBtn', 'fullScreenBtn',
          'paTitleSoundBtn', 'singleBtn', 'lobbyOverlay', 'lobbyEntryView', 'lobbyRoomView', 'guideCloseBtn', 'quitBtn', 'backTitleBtn']:
    c = html.count(f'id="{i}"')
    if c != 1: sys.exit(f'校验失败：id="{i}" 出现 {c} 次')
if 'title-top-utils">' in html.split('<body>')[1].split('<script')[0]: sys.exit('校验失败：顶栏还在')
shutil.copytree(base, out, symlinks=True)
(out / 'index.html').write_text(html, encoding='utf-8')
print('输出', out, 'index md5', hashlib.md5(html.encode('utf-8')).hexdigest())
