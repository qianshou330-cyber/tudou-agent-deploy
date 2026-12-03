#!/usr/bin/env python3
"""TUTLB：在 ra_sfx2 合并版上接入新手教学 + 城市排行榜。

输入  --base 目录的 index.html（默认 release_ra_sfx2，md5 378403800ebd05c0332e1ce0bb052a44）。先校验，不符即退出。
输出  --out 目录（默认 release_tutlb）：复制基线后打补丁；排行榜切图复制到 tutlb/parts/（@2x 改名为 _2x，避免路径里的 @）。
补丁  源码在 tutlb_build/tools/src/（tutlb.css / tutlb.js / tutlb.html）。每个锚点必须在基线里恰好出现 1 次，否则报错退出。
不写  release_ra_sfx2 / release_sfx2 / release_retention_art / release_vfx1 / gaps / stack_final / 程序2 目录 / release_merge / site-combined / release_shop* / site-deploy-*。
用法  python3 tools/apply_tutlb.py [--out DIR] [--base DIR]
      --help 只打印说明，不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
SRC = ROOT / 'tutlb_build' / 'tools' / 'src'
PARTS = ROOT / 'design' / 'leaderboard' / 'mockups' / 'parts'
KNOWN_BASE = {
    'release_ra_sfx2': '378403800ebd05c0332e1ce0bb052a44',
}
MARK = '[TUTLB]'
FORBID = [
    'release_sfx1', 'release_sfx2', 'release_retention_art', 'release_ra_sfx2',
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
    css = rd('tutlb.css')
    if not css.endswith('\n'):
        css += '\n'
    js = rd('tutlb.js')
    if not js.endswith('\n'):
        js += '\n'
    html = rd('tutlb.html')
    if not html.endswith('\n'):
        html += '\n'
    return [
        ('CSS（插在 icon 链接前的独立 style，避开特效相关位置）',
         '</style>\n<link rel="icon" href="data:,">\n<style>\n  /* [FIX1] 商店卡片',
         '</style>\n<style>\n' + css + '</style>\n<link rel="icon" href="data:,">\n<style>\n  /* [FIX1] 商店卡片'),
        ('标题「玩法说明」旁加「重玩教学」',
         '        <button id="guideBtn" class="mini-util-btn" type="button">玩法说明</button>\n        <button id="fullScreenBtn" class="mini-util-btn" type="button">全屏游玩</button>\n',
         '        <button id="guideBtn" class="mini-util-btn" type="button">玩法说明</button>\n        <button id="tutReplayBtn" class="mini-util-btn" type="button">重玩教学</button>\n        <button id="fullScreenBtn" class="mini-util-btn" type="button">全屏游玩</button>\n'),
        ('暂停菜单「减少动态」',
         '        <button id="pauseShakeBtn" class="btn-secondary" type="button">震屏：已开启</button>\n        <button id="quitBtn" class="btn-secondary" style="color:var(--red);" type="button"></button>\n',
         '        <button id="pauseShakeBtn" class="btn-secondary" type="button">震屏：已开启</button>\n        <button id="pauseReduceBtn" class="btn-secondary" type="button">减少动态：已关闭</button>\n        <button id="quitBtn" class="btn-secondary" style="color:var(--red);" type="button"></button>\n'),
        ('标题城市榜入口（模拟数据）',
         '      <div class="title-actions">\n        <button id="startBtn" class="btn-primary" type="button"></button>\n        <button id="openLobbyBtn" class="btn-coop" type="button">联机开房</button>\n      </div>\n',
         '      <button type="button" id="lbEntry">城市榜（模拟数据）</button>\n      <div class="title-actions">\n        <button id="startBtn" class="btn-primary" type="button"></button>\n        <button id="openLobbyBtn" class="btn-coop" type="button">联机开房</button>\n      </div>\n'),
        ('教学层 + 排行榜弹层（插在主脚本之前）',
         '</div>\n\n<script src="rig/potato-rig.js"></script>\n',
         '</div>\n' + html + '\n<script src="rig/potato-rig.js"></script>\n'),
        ('JS 模块（插在 CHARS_B1 初始化注释前，远离特效）',
         '  // [CHARS_B1] 初始化：任务按钮 / 暂停页规则 / 占位美术 / 联机房间过滤；window.__cb1 供测试\n',
         js + '  // [CHARS_B1] 初始化：任务按钮 / 暂停页规则 / 占位美术 / 联机房间过滤；window.__cb1 供测试\n'),
        ('调用 tutlbInit（紧挨原初始化，在 raInit 之后）',
         '    renderLobbyCharPicker = (function (orig) { return function () { orig.apply(this, arguments); try { cb1LobbyPickerPost(); } catch (e) {} }; })(renderLobbyCharPicker);\n',
         '    tutlbInit(); // [TUTLB]\n    renderLobbyCharPicker = (function (orig) { return function () { orig.apply(this, arguments); try { cb1LobbyPickerPost(); } catch (e) {} }; })(renderLobbyCharPicker);\n'),
        ('新玩家不再自动弹出 3 秒指南',
         "      } else if (!localStorage.getItem('tudou_agent_guide_seen_v1')) {\n        setOverlay('guideOverlay');\n      }",
         "      } else {\n        /* [TUTLB] 新玩家走第一关教学，不再自动弹出 3 秒指南；完成或跳过教学时再写 guide_seen */\n      }"),
    ]

def copy_parts(out):
    dst = out / 'tutlb' / 'parts'
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(PARTS.glob('*.png')):
        name = p.name.replace('@2x', '_2x').replace('@', '_at_')
        shutil.copy2(p, dst / name)
        n += 1
    return n

def trial_vfx1(anchors):
    vp = ROOT / 'release_vfx1' / 'index.html'
    if not vp.exists():
        return {'exists': False}
    txt = vp.read_text(encoding='utf-8', errors='replace')
    hits = []
    for name, old, _new in anchors:
        c = txt.count(old)
        hits.append((name, c))
    return {'exists': True, 'hits': hits}

def build(base, out):
    bi = base / 'index.html'
    if not bi.exists():
        die('找不到基线 ' + str(bi))
    got = md5(bi)
    rel_base = base.name
    expect = KNOWN_BASE.get(rel_base)
    if expect and got != expect:
        die(f'基线 md5 不符：{got} ≠ {expect}（{rel_base}）')
    if not expect:
        die(f'未登记的基线 {rel_base}（md5 {got}）。请先确认后再加进 KNOWN_BASE')
    rel = str(out.resolve().relative_to(ROOT.resolve())) if str(out.resolve()).startswith(str(ROOT.resolve())) else str(out)
    top = pathlib.Path(rel).parts[0] if rel else ''
    if (not top or top in FORBID or any(top.startswith(p) for p in FORBID_PREFIX) or out.resolve() == base.resolve()):
        die(f'禁止写入 {rel}')
    if out.exists():
        shutil.rmtree(out)
    def ignore(dir, names):
        return [n for n in names if n in ('.git', 'node_modules', '__pycache__')]
    shutil.copytree(base, out, ignore=ignore, symlinks=True)
    txt = (out / 'index.html').read_text(encoding='utf-8')
    anchors = reps()
    for name, old, new in anchors:
        c = txt.count(old)
        if c != 1:
            die(f'锚点「{name}」在基线中出现 {c} 次（必须恰好 1 次）')
        txt = txt.replace(old, new, 1)
    (out / 'index.html').write_text(txt, encoding='utf-8')
    nparts = copy_parts(out)
    out_md5 = md5(out / 'index.html')
    trial = trial_vfx1(anchors)
    print('输出', out / 'index.html', 'md5', out_md5)
    print('排行榜切图', nparts, '个 →', out / 'tutlb' / 'parts')
    if trial.get('exists'):
        print('release_vfx1 文本试套：')
        bad = False
        for name, c in trial['hits']:
            flag = 'OK' if c == 1 else f'命中{c}（非 1）'
            if c != 1:
                bad = True
            print(f'  [{flag}] {name}')
        if bad:
            print('说明：若某锚点依赖 retention_art 合并后的字符串，vfx1（尚未叠 RETART）命中 0 是预期；本批锚点已尽量选两边都有的原文。')
    return out_md5

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default='release_tutlb', help='输出目录（相对项目根，默认 release_tutlb）')
    ap.add_argument('--base', default='release_ra_sfx2', help='基线目录（相对项目根，默认 release_ra_sfx2）')
    args = ap.parse_args()
    base = (ROOT / args.base).resolve() if not pathlib.Path(args.base).is_absolute() else pathlib.Path(args.base)
    out = (ROOT / args.out).resolve() if not pathlib.Path(args.out).is_absolute() else pathlib.Path(args.out)
    build(base, out)

if __name__ == '__main__':
    main()
