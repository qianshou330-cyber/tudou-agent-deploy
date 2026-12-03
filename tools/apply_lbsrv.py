#!/usr/bin/env python3
"""LBSRV：把城市排行榜接到自有服务器 /api/lb/*，去掉模拟数据，补联机教学同步。

输入  --base 目录的 index.html（默认 release_tutlb，md5 a2fbd3e3306cde28e10ff4b1384a5d20）。先校验，不符即退出。
输出  --out 目录（默认 release_lbsrv）：复制基线后打补丁。特效合并请再用 tools/apply_merge_vfx1.py。
补丁  源码 tutlb_build 已入库的教学层之上，替换 LbApi 等；源文件 lbsrv_build/tools/src/lbsrv_api.js。
不写  release_tutlb / release_vfx1 / gaps / stack_final / 程序2 目录 / release_merge / site-combined / release_shop* / site-deploy-*。
用法  python3 tools/apply_lbsrv.py [--out DIR] [--base DIR]
      --help 只打印说明，不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
SRC = ROOT / 'lbsrv_build' / 'tools' / 'src'
KNOWN_BASE = {
    'release_tutlb': 'a2fbd3e3306cde28e10ff4b1384a5d20',
}
FORBID = [
    'release_sfx1', 'release_sfx2', 'release_retention_art', 'release_ra_sfx2', 'release_tutlb',
    'stack_final', 'release_roomcap', 'relay_roomcap', 'release_save_album',
    'release_panelfit', 'cf_roomcap', 'gaps', 'release_vfx1', 'release_merge',
    'site-combined', 'release_feel1b', 'release_chars_b1', 'release_hatfit',
    'release_uipolish', 'design', 'tools',
]
FORBID_PREFIX = ['release_shop', 'site-deploy-']


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()

def die(msg):
    print('错误：' + msg, file=sys.stderr)
    sys.exit(1)

def rd(name):
    return (SRC / name).read_text(encoding='utf-8')

def reps():
    api = rd('lbsrv_api.js')
    if not api.endswith('\n'):
        api += '\n'
    return [
        ('替换 LbApi 为真实接口，去掉模拟数据页（本省/进步默认不显示）',
         "  const LbApi = {\n    kind: 'mock',",
         api + "  const LbApi_REMOVED = {\n    kind: 'mock',",
         # wait, this would leave old body. Better replace from start to init comment.
        ),
    ]

# We'll build reps properly below

BLOCK_START = "  // ---------- 城市排行榜（模拟数据，LbApi 可替换）----------\n"
BLOCK_END = "  // ---------- 初始化：只包一层已有函数，锚点远离特效 ----------\n"


def apply_text(txt):
    api = rd('lbsrv_api.js')
    if not api.endswith('\n'):
        api += '\n'
    i = txt.find(BLOCK_START)
    j = txt.find(BLOCK_END)
    if i < 0 or j < 0 or j <= i:
        die('找不到 LbApi 块（必须恰好各 1 次）')
    if txt.count(BLOCK_START) != 1 or txt.count(BLOCK_END) != 1:
        die(f'LbApi 锚点不唯一：start={txt.count(BLOCK_START)} end={txt.count(BLOCK_END)}')
    txt = txt[:i] + api + BLOCK_END + txt[j + len(BLOCK_END):]

    patches = [
        ('开头注释不再写模拟数据',
         '  // 排行榜：前端 + 本地模拟数据（画面标明「模拟数据」）；数据层 LbApi，以后换后端只改这一处。\n',
         '  // 排行榜：LbApi 走同源 /api/lb/，接口不可用时降级；本省/进步页签默认关闭。\n'),
        ('标题入口去掉「模拟数据」',
         '      <button type="button" id="lbEntry">城市榜（模拟数据）</button>\n',
         '      <button type="button" id="lbEntry">城市榜</button>\n'),
        ('联机：房主按全员需求开教学第 1 波，并记录开局时间',
         "      if (waveNum === 1 && isCoopMode() && net.mode === 'host') hostWant = tutShouldRun() || false;\n",
         "      if (waveNum === 1 && isCoopMode() && net.mode === 'host') hostWant = tutHostAnyoneNeeds();\n      if (waveNum === 1) { try { T._runT0 = performance.now(); T._sawHostTut = false; } catch (e) {} }\n"),
        ('客机换角色时附带可选 ttNeed（老房主忽略）',
         "          net.hostConn.send({ type: 'char', charId: ch.id, ld: cb1Loadout(ch.id), ttl: cb1Title(ch.id) });\n",
         "          net.hostConn.send({ type: 'char', charId: ch.id, ld: cb1Loadout(ch.id), ttl: cb1Title(ch.id), ttNeed: tutShouldRunCombat() ? 1 : 0 }); // [LBSRV] 可选\n"),
        ('客机入房时附带可选 ttNeed',
         "          conn.send({ type: 'char', charId: selectedCharId, ld: cb1Loadout(selectedCharId), ttl: cb1Title(selectedCharId) });\n",
         "          conn.send({ type: 'char', charId: selectedCharId, ld: cb1Loadout(selectedCharId), ttl: cb1Title(selectedCharId), ttNeed: (typeof tutShouldRunCombat==='function' && tutShouldRunCombat()) ? 1 : 0 }); // [LBSRV] 可选\n"),
        ('房主记录客机教学需求（可选字段）',
         "    } else if (data.type === 'char') {\n      const m = net.roster.find(r => r.peerId === peerId);\n      if (m) { m.charId = data.charId; if (data.ld) m.ld = data.ld; m.ttl = data.ttl || ''; broadcastLobby(); renderLobbySlots(); } // [CHARS_B1] ld = 开局武器/天赋（可选）\n",
         "    } else if (data.type === 'char') {\n      const m = net.roster.find(r => r.peerId === peerId);\n      if (m) { m.charId = data.charId; if (data.ld) m.ld = data.ld; m.ttl = data.ttl || ''; broadcastLobby(); renderLobbySlots(); } // [CHARS_B1] ld = 开局武器/天赋（可选）\n      try { if (!net.tutNeed) net.tutNeed = {}; if (data.ttNeed) net.tutNeed[peerId] = 1; else delete net.tutNeed[peerId]; } catch (e) {}\n"),
        ('快照可选字段 tt（不用 tu，tu 已是临时炮台）',
         "    Object.values(net.conns).forEach(c => { try { const ch = (c.fastConn && c.fastConn.open) ? c.fastConn : c.conn; ch.send(snap); } catch (e) {} });\n",
         "    try { if (typeof T !== 'undefined' && T) snap.tt = [T.on ? 1 : 0, T.phase || '', (typeof tutHostAnyoneNeeds==='function' && tutHostAnyoneNeeds()) ? 1 : 0]; } catch (e) {} // [LBSRV] 可选，老客机忽略\n    Object.values(net.conns).forEach(c => { try { const ch = (c.fastConn && c.fastConn.open) ? c.fastConn : c.conn; ch.send(snap); } catch (e) {} });\n"),
        ('结算后提交成绩；客机不提交',
         "      try { lbOnEnd(); } catch (e) {}\n      return r;\n",
         "      try { lbOnEnd(); } catch (e) {}\n      try { const payload = lbCollectRun(!!v); if (payload && payload.wave >= 3) LbApi.submitRun(payload); } catch (e) {}\n      return r;\n"),
        ('初始化：客机跟随可选 tt、冲刷提交队列',
         "    try { Object.defineProperty(window, '__tutorial', { configurable: true, get() { return { T, store: tutStore, should: tutShouldRun, veteran: tutIsVeteran, setPhase: tutSetPhase, skip: tutSkipNow, api: LbApi }; } }); } catch (e) {}",
         "    try {\n      const _hcs = handleClientSnapshot;\n      handleClientSnapshot = function (data) {\n        const r = _hcs.apply(this, arguments);\n        try {\n          if (net.mode === 'client' && data && data.tt) {\n            T._sawHostTut = true;\n            if (tutShouldRunCombat() && data.tt[0]) {\n              T.on = true;\n              if (data.tt[1] && data.tt[1] !== T.phase) { T.phase = data.tt[1]; const layer = document.getElementById('tutLayer'); if (layer) layer.hidden = false; }\n            }\n          }\n        } catch (e) {}\n        return r;\n      };\n    } catch (e) {}\n    try { setTimeout(lbQueueFlush, 2000); setInterval(lbQueueFlush, 30000); } catch (e) {}\n    try { Object.defineProperty(window, '__lbPid', { configurable: true, get() { return lbPlayerId(); } }); } catch (e) {}\n    try { Object.defineProperty(window, '__tutorial', { configurable: true, get() { return { T, store: tutStore, should: tutShouldRun, veteran: tutIsVeteran, setPhase: tutSetPhase, skip: tutSkipNow, api: LbApi, hostNeeds: tutHostAnyoneNeeds }; } }); } catch (e) {}"),
        ('入口在接口不可用时走降级文案',
         "    if (entry) entry.addEventListener('click', () => {\n      LbApi.getProfile().then(p => { if (!p.consent && !p.later) lbOpen('consent'); else lbOpen('near'); });\n    });\n",
         "    if (entry) entry.addEventListener('click', () => {\n      LbApi.getProfile().then(p => {\n        if (p.unavailable) {\n          const ov = document.getElementById('lbOverlay'), card = document.getElementById('lbCard');\n          if (ov && card) { ov.classList.add('on'); card.innerHTML = ''; lbUnavail(card); }\n          return;\n        }\n        if (!p.consent && !p.later) lbOpen('consent');\n        else if (p.consent && !p.cityId) lbOpen('confirm');\n        else lbOpen('near');\n      }).catch(() => {\n        const ov = document.getElementById('lbOverlay'), card = document.getElementById('lbCard');\n        if (ov && card) { ov.classList.add('on'); card.innerHTML = ''; lbUnavail(card); }\n      });\n    });\n"),
    ]
    for name, old, new in patches:
        c = txt.count(old)
        if c != 1:
            die(f'锚点「{name}」出现 {c} 次（必须恰好 1 次）')
        txt = txt.replace(old, new, 1)
    return txt, [BLOCK_START, BLOCK_END] + [p[1] for p in patches]


def trial(path, anchors):
    if not path.exists():
        return None
    t = path.read_text(encoding='utf-8', errors='replace')
    return [(a, t.count(a)) for a in anchors]


def build(base, out):
    bi = base / 'index.html'
    if not bi.exists():
        die('找不到基线 ' + str(bi))
    got = md5(bi)
    expect = KNOWN_BASE.get(base.name)
    if expect and got != expect:
        die(f'基线 md5 不符：{got} ≠ {expect}（{base.name}）')
    if not expect:
        die(f'未登记的基线 {base.name}（md5 {got}）')
    rel = str(out.resolve().relative_to(ROOT.resolve())) if str(out.resolve()).startswith(str(ROOT.resolve())) else str(out)
    top = pathlib.Path(rel).parts[0] if rel else ''
    if (not top or top in FORBID or any(top.startswith(p) for p in FORBID_PREFIX) or out.resolve() == base.resolve()):
        die(f'禁止写入 {rel}')
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out, ignore=lambda d, names: [n for n in names if n in ('.git', 'node_modules', '__pycache__')], symlinks=True)
    txt = (out / 'index.html').read_text(encoding='utf-8')
    txt, anchors = apply_text(txt)
    (out / 'index.html').write_text(txt, encoding='utf-8')
    out_md5 = md5(out / 'index.html')
    print('输出', out / 'index.html', 'md5', out_md5)
    vfx = ROOT / 'release_vfx1' / 'index.html'
    if vfx.exists():
        vmd = md5(vfx)
        print(f'release_vfx1 md5 {vmd}')
        hits = trial(vfx, anchors)
        bad = 0
        for a, c in hits:
            label = a.strip().split('\n')[0][:60]
            ok = 'OK' if c == 1 else f'命中{c}'
            if c != 1:
                bad += 1
            print(f'  试套 [{ok}] {label}')
        print('vfx1 试套：', '全部恰好 1 次' if bad == 0 else f'{bad} 个不是 1 次（部分锚点依赖 tutlb，属预期）')
    return out_md5


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default='release_lbsrv', help='输出目录（相对项目根）')
    ap.add_argument('--base', default='release_tutlb', help='基线目录（相对项目根）')
    args = ap.parse_args()
    base = (ROOT / args.base).resolve() if not pathlib.Path(args.base).is_absolute() else pathlib.Path(args.base)
    out = (ROOT / args.out).resolve() if not pathlib.Path(args.out).is_absolute() else pathlib.Path(args.out)
    build(base, out)


if __name__ == '__main__':
    main()
