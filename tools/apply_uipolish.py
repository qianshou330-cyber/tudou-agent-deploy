#!/usr/bin/env python3
"""UIPOLISH（stack_final 第 7 步）：特工任务 / 结算 / 熟练度 / 称号 面板 → 游戏内手绘图标 + 木牌粗描边风格，去 emoji，换字体。

输入  stack_final/6_hatfit/index.html（md5 b6e43358ddb98a13a9b4d6c712561bc7，先校验，不符即退出）
输出  --out 目录（默认 release_uipolish）：index.html 打补丁；其余文件从基线目录原样复制；fonts/ 从 uipolish_build/fonts/ 复制并校验 md5。
补丁  每个锚点必须在基线里恰好出现 1 次，否则报错退出；旧块逐字存放在 uipolish_build/tools/src/old_*.js。
不写  stack_final/、程序2 的目录（release_roomcap、relay_roomcap、release_save_album、release_panelfit、cf_roomcap、gaps/）、release_merge、site-combined、release_shop*、site-deploy-*。
用法  python3 tools/apply_uipolish.py [--out DIR] [--base DIR]
"""
import argparse, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
SRC = ROOT / 'uipolish_build' / 'tools' / 'src'
FONTS = ROOT / 'uipolish_build' / 'fonts'
BASE_MD5 = 'b6e43358ddb98a13a9b4d6c712561bc7'
FORBID = ['stack_final', 'release_roomcap', 'relay_roomcap', 'release_save_album', 'release_panelfit', 'cf_roomcap', 'gaps',
          'release_merge', 'site-combined', 'release_feel1b', 'release_chars_b1', 'release_hatfit']
FORBID_PREFIX = ['release_shop', 'site-deploy-']
FONT_FILES = ['uip-head.woff2', 'uip-body.woff2', 'OFL-NotoSansSC.txt', 'OFL-ZCOOLKuaiLe.txt', 'README.md', 'manifest.json']
CSS_ANCHOR = "  .cb1-ttl { margin-left: 5px; font-size: 10px; padding: 1px 5px; border-radius: 6px; background: rgba(251,191,36,0.2); color: #fde047; }\n"
# 「领取」规则（策划 2026-12-01）：局内完成只标「可领取」，奖励在任务面板点「领取」时才入账
RW_REPS = [
    ('新存档带三态版本号 cb1NewProfile',
     "winChars: [], tele: [], migrated: 0, updatedAt: 0 };",
     "winChars: [], tele: [], migrated: 0, updatedAt: 0, rwv: 1 }; // [UIPOLISH] rwv=1：任务奖励三态"),
    ('读档时迁移旧存档 cb1Load',
     "    if (!p.tele) p.tele = [];\n    CB1P = p;\n",
     "    if (!p.tele) p.tele = [];\n    try { uipMigrate(p); } catch (e) {} // [UIPOLISH] 旧存档：已完成=已领取\n    CB1P = p;\n"),
    ('任务状态默认 rw cb1TaskState',
     "if (!p.tasks[id]) p.tasks[id] = { p: 0, done: false, t: 0 }; return p.tasks[id]; }",
     "if (!p.tasks[id]) p.tasks[id] = { p: 0, done: false, t: 0, rw: 0 }; return p.tasks[id]; } // [UIPOLISH] rw 0/1/2"),
    ('任务完成只标可领取 cb1TaskDone',
     None, None),  # 整段替换，见 src/old_taskdone.js → new_taskdone.js
    ('结算档案经验不再含任务奖励 cb1EndRun',
     "    const pgain = Math.round(run.xp * 0.5) + (game.cb1TaskXp || 0);\n",
     "    const pgain = Math.round(run.xp * 0.5); // [UIPOLISH] 任务经验改为领取时入账\n"),
    ('开始按钮：解锁奖励待领取时提示 startBtn',
     "    if (!cb1Unlocked(selectedCharId)) { const _t = cb1TaskDef((CHARACTERS.find(c => c.id === selectedCharId) || {}).unlockTask); showToast(`未解锁：${_t ? _t.desc : ''}`); return; } // [CHARS_B1]\n",
     "    if (!cb1Unlocked(selectedCharId)) { const _t = cb1TaskDef((CHARACTERS.find(c => c.id === selectedCharId) || {}).unlockTask); const _r = _t && cb1TaskState(_t.id).rw === 1; showToast(_r ? '奖励待领取：去「特工任务」领取后就能选' : `未解锁：${_t ? _t.desc : ''}`); return; } // [CHARS_B1] [UIPOLISH]\n"),
]
MARK = '[UIPOLISH]'

def md5(p): return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()
def die(msg): print('错误：' + msg, file=sys.stderr); sys.exit(1)
def rd(name): return (SRC / name).read_text(encoding='utf-8')

def build(base, out):
    bi = base / 'index.html'
    if not bi.is_file(): die(f'找不到基线 {bi}')
    if md5(bi) != BASE_MD5: die(f'基线 md5 不符：{md5(bi)} ≠ {BASE_MD5}')
    s = bi.read_text(encoding='utf-8')
    if MARK in s: die('基线里已有 [UIPOLISH] 标记（已打过补丁？）')
    svg = rd('dossier.svg').strip()
    js = rd('uipolish.js').replace('__UIP_DOSSIER_SVG__', json.dumps(svg, ensure_ascii=False))
    reps = [
        ('CSS 块（接在 .cb1-ttl 之后）', CSS_ANCHOR, CSS_ANCHOR + rd('uipolish.css')),
        ('结算页 cb1RenderEnd 渲染段', rd('old_end.js'), rd('new_end.js')),
        ('选角卡 cb1CardExtra', rd('old_cardextra.js'), rd('new_cardextra.js')),
        ('任务面板 cb1OpenTasks（含 UIP 工具函数）', rd('old_opentasks.js'), js),
        ('任务按钮 cb1InitUI 开头', rd('old_initui.js'), rd('new_initui.js')),
    ]
    for name, old, new in RW_REPS:
        if old is None: old, new = rd('old_taskdone.js'), rd('new_taskdone.js')
        reps.append((name, old, new))
    for name, old, new in reps:
        n = s.count(old)
        if n != 1: die(f'锚点「{name}」出现 {n} 次（应为 1）')
    for name, old, new in reps: s = s.replace(old, new, 1)
    # 字体：manifest 里的字表必须覆盖输出 html 的全部非 ASCII 字符（emoji 等符号除外，由系统字体显示）
    for f in FONT_FILES:
        if not (FONTS / f).is_file(): die(f'缺字体文件 {FONTS / f}（先跑 uipolish_build/tools/make_fonts.py）')
    man = json.loads((FONTS / 'manifest.json').read_text(encoding='utf-8'))
    for f, h in man['md5'].items():
        if md5(FONTS / f) != h: die(f'字体文件 md5 不符：{f}')
    have = set(man['chars'])
    need = {c for c in s if ord(c) > 127 and (0x2000 <= ord(c) <= 0x206F or 0x3000 <= ord(c) <= 0x9FFF or 0xFF00 <= ord(c) <= 0xFFEF)}
    miss = sorted(need - have)
    if miss: die('字体子集缺字：' + ''.join(miss[:60]) + '（重跑 make_fonts.py）')
    # 输出
    if out.exists():
        oi = out / 'index.html'
        if not (oi.is_file() and MARK in oi.read_text(encoding='utf-8', errors='ignore')): die(f'输出目录 {out} 已存在且不是本脚本生成的，拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(base, out, ignore=shutil.ignore_patterns('index.html'))
    (out / 'index.html').write_text(s, encoding='utf-8')
    (out / 'fonts').mkdir(exist_ok=True)
    for f in FONT_FILES:
        if f != 'manifest.json': shutil.copy2(FONTS / f, out / 'fonts' / f)
    print('输出', out / 'index.html', 'md5', md5(out / 'index.html'))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default='release_uipolish', help='输出目录（相对项目根，默认 release_uipolish）')
    ap.add_argument('--base', default='stack_final/6_hatfit', help='基线目录（默认 stack_final/6_hatfit）')
    a = ap.parse_args()
    base = (ROOT / a.base).resolve(); out = (ROOT / a.out).resolve()
    try: rel = out.relative_to(ROOT)
    except ValueError: die('输出目录必须在项目根目录下')
    top = rel.parts[0] if rel.parts else ''
    if not top or top in FORBID or any(top.startswith(p) for p in FORBID_PREFIX) or out == base: die(f'禁止写入 {rel}')
    build(base, out)

if __name__ == '__main__':
    main()
