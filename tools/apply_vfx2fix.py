#!/usr/bin/env python3
"""[VFX2FIX] 客机掉落弹出 / 伤害数字合并与房主一致（可选快照字段 vx、ft[5..6]、d[4..5]，旧房主自动退回改进推断）。

输入：release_vfx2（59b6401c，线上 20261202-110245），只接受 BASES 里的 md5。输出：release_vfx2fix/（默认）。只改 index.html，其它文件原样复制。
新代码片段在 tools/vfx2fix_src/vfx2fix.frag.js（按 //@@ 名字 分段）。
每个锚点必须恰好命中 1 次，否则报错退出；输入已含 [VFX2FIX] 报错；--help 不构建；--check-only 只做文本试套。
不碰：window.__lb 的 `week: lbWeekId` 行（程序的 apply_lbfix1.py 改它）、dc、tp/su/cr/cx、tr 第 3 位、hx、sh 已有语义。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRAG = ROOT / 'tools' / 'vfx2fix_src' / 'vfx2fix.frag.js'
MARK = '[VFX2FIX]'
BASES = {'59b6401cbdb366f3ecbb401db958a301': 'vfx2'}  # release_vfx2/index.html（线上 20261202-110245）

# (说明, 片段名, 原文)
ANCHORS = [
    ('VFX2 模块：测试开关 + 一致性辅助函数', 'flags', "    let off = false, qOverride = null;\n    try { const q = new URLSearchParams(location.search); off = q.get('vfx') === '0'; const v = q.get('vfxq'); if (v === 'low' || v === 'high') qOverride = v; } catch (e) {}\n"),
    ('VFX2 模块：计数器', 'st', 'floatSkipLow: 0, clientFloatMerged: 0 };\n'),
    ('VFX2 模块：房主 dmgFloat', 'dmg', "      // 伤害数字合并（房主，damageEnemy 调用）：同一只怪 mergeWin 内的非暴击数字合并；快照 ft 照旧逐条发\n      dmgFloat(enemy, x, y, text, color, size) {\n        const raw = String(text);\n        if (!api.on || raw.indexOf('!') !== -1 || !/^\\d+$/.test(raw)) return addFloatText(x, y, text, color, size);\n        const f = enemy && enemy._v2f;\n        if (f && now - enemy._v2ft <= CAP.mergeWin && f.life > f.maxLife * 0.35 && /^\\d+$/.test(String(f.text))) {\n          f.text = String((parseInt(f.text, 10) || 0) + (parseInt(raw, 10) || 0));\n          f.life = f.maxLife; enemy._v2ft = now; st.floatMerged++;\n          if (net.mode === 'host' && net.pendingFloats.length < 14) net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]);\n          return;\n        }\n        if (game.floatTexts.length >= CAP.floatVis) { // 低档：非暴击可见飘字上限（快照照发）\n          st.floatSkipLow++;\n          if (net.mode === 'host' && net.pendingFloats.length < 14) net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]);\n          return;\n        }\n        addFloatText(x, y, text, color, size);\n        const L = game.floatTexts; if (enemy && L.length) { enemy._v2f = L[L.length - 1]; enemy._v2ft = now; }\n      },\n"),
    ('VFX2 模块：客机 clientFloat/Mark', 'cft', "      // 客机收到 ft 一条：能合并就合并（返回 true = 已合并，不再新建）\n      clientFloat(ft) {\n        if (!api.on || !ft) return false;\n        const raw = String(ft[2] || '');\n        if (!/^\\d+$/.test(raw)) return false;\n        const L = net.clientFloats;\n        for (let i = L.length - 1, n = 0; i >= 0 && n < 10; i--, n++) {\n          const c = L[i];\n          if (!c._v2 || now - c._v2t > CAP.mergeWin || !(c.life > c.maxLife * 0.35)) continue;\n          if (Math.abs(c._v2x - ft[0]) > 22 || Math.abs(c._v2y - ft[1]) > 14) continue;\n          c.text = String((parseInt(c.text, 10) || 0) + (parseInt(raw, 10) || 0)); c.life = c.maxLife; c._v2t = now;\n          st.clientFloatMerged++;\n          return true;\n        }\n        if (L.length >= CAP.floatVis && !/!$/.test(raw)) { st.floatSkipLow++; return true; }\n        return false;\n      },\n      clientFloatMark() { // 刚 push 的那条记下原始位置（FEEL1 弧线会移动 x/y）\n        const L = net.clientFloats, c = L[L.length - 1];\n        if (c && /^\\d+$/.test(String(c.text))) { c._v2 = 1; c._v2t = now; c._v2x = c.x; c._v2y = c.y; }\n      },\n"),
    ('VFX2 模块：房主 dropSkip', 'dskip', "      dropSkip(d) {\n        if (!api.on) return false;\n        if (!seenHost.has(d)) { st.dropsSeen++; const pi = (d.kind === 'crate') ? { pop: false } : popInfo(d.x, d.y); if (pi.pop) st.dropPops++; seenHost.set(d, pi); }\n        return dropGate(d.x, d.y, d.kind);\n      },\n"),
    ('VFX2 模块：客机掉落 + netDrops/netVer/onSnap', 'dc', "      // 客机（render 第 8 层 sn.d）\n      dropSkipC(dr) {\n        if (!api.on) return false;\n        const key = dr[0] + ':' + dr[1] + ',' + dr[2];\n        let info = seenClient.get(key) || prevClient.get(key);\n        if (!info) { st.dropsSeen++; info = dr[0] === 2 ? { pop: false } : popInfo(dr[1], dr[2]); if (info.pop) { if (info.ox || info.oy) st.dropPops++; else info.pop = false; } }\n        seenClient.set(key, info);\n        return dropGate(dr[1], dr[2], dr[0]);\n      },\n      dropPopC(c, dr) { if (api.on) popApply(c, seenClient.get(dr[0] + ':' + dr[1] + ',' + dr[2])); },\n      dropsBeginC() { api.dropsBegin(); prevClient = seenClient; seenClient = new Map(); },\n"),
    ('VFX2 模块：reset', 'reset', '      reset() { spN = 0; elN = 0; fuN = 0; for (const d of deaths) d.t = -9; seenClient = new Map(); prevClient = new Map(); fuseGap.clear(); },\n'),
    ('broadcastGameSnapshot 的 d 行', 'snapd', "      d: game.drops.slice(0, 65).map(d => [d.kind === 'crate' ? 2 : (d.kind === 'fruit' ? 1 : 0), Math.round(d.x), Math.round(d.y), d.cid || 0]),\n"),
    ('handleClientSnapshot 的 ft 循环前', 'snaphook', '    for (const ft of (data.ft || [])) {\n'),
]


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def die(msg):
    print('[apply_vfx2fix] 错误：' + msg, file=sys.stderr)
    sys.exit(1)


def frags():
    txt = FRAG.read_text(encoding='utf-8')
    out, cur = {}, None
    for line in txt.splitlines(keepends=True):
        if line.startswith('//@@ '):
            cur = line[5:].strip(); out[cur] = ''
        elif cur:
            out[cur] += line
    return out


def main():
    ap = argparse.ArgumentParser(description='[VFX2FIX] 客机掉落弹出/数字合并与房主一致（release_vfx2 → release_vfx2fix）')
    ap.add_argument('--src', default='release_vfx2', help='输入目录（默认 release_vfx2）')
    ap.add_argument('--out', default='release_vfx2fix', help='输出目录（默认 release_vfx2fix）')
    ap.add_argument('--check-only', action='store_true', help='只做文本试套：报告锚点命中次数，不校验 md5、不写文件')
    a = ap.parse_args()
    src = (ROOT / a.src).resolve() if not pathlib.Path(a.src).is_absolute() else pathlib.Path(a.src).resolve()
    out = (ROOT / a.out).resolve() if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out).resolve()
    if not (src / 'index.html').is_file():
        die(f'找不到 {src}/index.html')
    if src == out:
        die('--src 和 --out 不能相同')
    if out.name == 'release_godotfx' or 'release_godotfx' in out.parts:
        die('不允许写 release_godotfx')
    ok_out = (out.name.startswith('release_vfx2fix') and out.parent == ROOT) or str(out).startswith('/tmp/')
    if not ok_out:
        die(f'--out 不允许写到 {out}（只允许 release_vfx2fix*、/tmp/ 下）')
    html = (src / 'index.html').read_text(encoding='utf-8')
    if MARK in html:
        die('输入 index.html 已含 [VFX2FIX] 标记，已经打过补丁')
    F = frags()
    if a.check_only:
        bad = 0
        for desc, key, old in ANCHORS:
            n = html.count(old); bad += n != 1
            print(f'[apply_vfx2fix] 试套 {desc}: {n} 次' + ('' if n == 1 else '  ← 不是恰好 1 次'))
        print(f'[apply_vfx2fix] 试套 {src.name} md5 {md5(src / "index.html")}：{"全部恰好 1 次" if not bad else f"{bad} 个锚点不合格"}（未写文件）')
        sys.exit(1 if bad else 0)
    if md5(src / 'index.html') not in BASES:
        die(f'输入 index.html md5 是 {md5(src / "index.html")}，不是支持的基线 {list(BASES)}')
    if '[VFX2]' not in html:
        die('输入没有 [VFX2]')
    for desc, key, old in ANCHORS:
        if key not in F:
            die(f'片段文件缺少 //@@ {key}')
        n = html.count(old)
        if n != 1:
            die(f'锚点「{desc}」命中 {n} 次（必须恰好 1 次）')
        html = html.replace(old, F[key], 1)
    if MARK not in html:
        die('产物里没有 [VFX2FIX] 标记')
    if out.exists():
        oi = out / 'index.html'
        if not (oi.is_file() and MARK in oi.read_text(encoding='utf-8', errors='replace')):
            die(f'{out} 已存在且不是 vfx2fix 产物，拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(html, encoding='utf-8')
    print(f'[apply_vfx2fix] 输入 {src}/index.html {md5(src / "index.html")}')
    print(f'[apply_vfx2fix] 输出 {out}/index.html {md5(out / "index.html")}')


if __name__ == '__main__':
    main()
