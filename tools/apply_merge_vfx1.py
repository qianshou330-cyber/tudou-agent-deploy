#!/usr/bin/env python3
"""把程序2 的 VFX1 锚点重放到 tutlb / lbsrv 链上（不改他的脚本和目录）。

vfx1 定稿：release_vfx1/index.html md5 c4316eb21063b70c3b254b7dc0db3999，基线是 sfx2。
本脚本读取 tools/vfx1_src/vfx1.js 与 apply_vfx1.py 相同的锚点原文，打到 --src（须为 sfx2 系、且尚未含 [VFX1]）。
OWN_CYL=false（这些基线都带 sfx2 的 wInst.cyl）。

用法  python3 tools/apply_merge_vfx1.py [--src DIR] [--out DIR] [--check-only]
      --help 不构建。默认 --src 为临时目录，--out release_lbsrv。
不写  release_vfx1、gaps/、程序2 其它目录、stack_final。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
MARK = '[VFX1]'
SRC_JS = ROOT / 'tools' / 'vfx1_src' / 'vfx1.js'
FORBID_EXACT = {'release_vfx1', 'gaps', 'stack_final', 'release_sfx2', 'release_sfx1', 'release_tutlb'}
# 允许写出 release_lbsrv* 以及 lbsrv_build 下

def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()

def die(msg):
    print('错误：' + msg, file=sys.stderr)
    sys.exit(1)

def rep(text, old, new, name):
    n = text.count(old)
    if n != 1:
        die(f'锚点「{name}」出现 {n} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)

# 与 tools/apply_vfx1.py 保持同一组锚点原文（只复制常量，不改他的文件）
A_MODULE = "  // ===== [FEEL1] 打击手感第一批（参照土豆兄弟）：纯表现层 =====\n"
A_DUST_OLD = """      if (def.id === 'shotgun') {
        for (let sm = 0; sm < 5; sm++) {
          const sa = wInst.angle + rand(-0.45, 0.45);
          game.particles.push({ x: wx + Math.cos(wInst.angle)*18, y: wy + Math.sin(wInst.angle)*18, vx: Math.cos(sa)*rand(90,170), vy: Math.sin(sa)*rand(90,170), r: rand(5, 9), color: '#f1f5f9', life: 0.32, maxLife: 0.32, isDust: true });
        }
      }
"""
A_DUST_NEW = """      if (def.id === 'shotgun') {
        if (!VFX1.on) {
        for (let sm = 0; sm < 5; sm++) {
          const sa = wInst.angle + rand(-0.45, 0.45);
          game.particles.push({ x: wx + Math.cos(wInst.angle)*18, y: wy + Math.sin(wInst.angle)*18, vx: Math.cos(sa)*rand(90,170), vy: Math.sin(sa)*rand(90,170), r: rand(5, 9), color: '#f1f5f9', life: 0.32, maxLife: 0.32, isDust: true });
        }
        } else { for (let _vr = 0; _vr < 20; _vr++) rand(0, 1); } // [VFX1] 烟尘改由 VFX1 烟团画；照原次数消耗 rand，保持随机序列不变
      }
"""
A_SHELL_OLD = """      if (def.id !== 'laser') {
        const ejectA = wInst.angle - Math.PI / 2 * (Math.cos(wInst.angle) >= 0 ? 1 : -1) + rand(-0.35, 0.35);
        if (game.shells.length > 36) game.shells.shift();
        game.shells.push({
          x: wx, y: wy,
          vx: Math.cos(ejectA) * rand(55, 95),
          vy: Math.sin(ejectA) * rand(55, 95) - 45,
          z: 6, vz: rand(65, 110),
          rot: rand(0, 6.28), vrot: rand(-14, 14),
          color: def.id === 'shotgun' ? '#ef4444' : '#fbbf24',
          life: 1.8, maxLife: 1.8
        });
      }
"""
A_SHELL_NEW = """      if (def.id !== 'laser') {
        if (!VFX1.on) {
        const ejectA = wInst.angle - Math.PI / 2 * (Math.cos(wInst.angle) >= 0 ? 1 : -1) + rand(-0.35, 0.35);
        if (game.shells.length > 36) game.shells.shift();
        game.shells.push({
          x: wx, y: wy,
          vx: Math.cos(ejectA) * rand(55, 95),
          vy: Math.sin(ejectA) * rand(55, 95) - 45,
          z: 6, vz: rand(65, 110),
          rot: rand(0, 6.28), vrot: rand(-14, 14),
          color: def.id === 'shotgun' ? '#ef4444' : '#fbbf24',
          life: 1.8, maxLife: 1.8
        });
        } else { for (let _vr = 0; _vr < 6; _vr++) rand(0, 1); } // [VFX1] 旧抛壳停用；照原次数消耗 rand
      }
      VFX1.onFire(wInst, def.id, wx, wy); // [VFX1] 枪口冒烟 + 抛壳（本地渲染，限流 + 上限）
"""
A_LOOP_OLD = """    update(dt);
    try { vdFrame(dt); } catch (e) { console.error('[VAMP_DRAIN]', e); } // [VAMP_DRAIN]
    try { updateTouchHint(dt); layoutTopBanners(); } catch (e) {}
    render();
"""
A_LOOP_NEW = """    update(dt);
    if (state === 'playing') { try { VFX1.update(dt); } catch (e) { console.warn('[VFX1]', e); } } // [VFX1]
    try { vdFrame(dt); } catch (e) { console.error('[VAMP_DRAIN]', e); } // [VAMP_DRAIN]
    try { updateTouchHint(dt); layoutTopBanners(); } catch (e) {}
    render();
"""
A_WAVE_OLD = "    game.muzzleFlashes = [];\n    game.shells = [];\n"
A_WAVE_NEW = "    game.muzzleFlashes = [];\n    game.shells = [];\n    VFX1.reset(); // [VFX1]\n"
A_GROUND = "    // 3. 刷怪预警手绘红叉（Krita 涂鸦粗描边 + 弹性脉冲）\n"
A_GROUND_NEW = "    VFX1.drawGround(ctx); // [VFX1] 落地弹壳：在怪物、掉落物下面\n" + A_GROUND
A_AIR = "    // 10. 玩家子弹（粗黑描边亮色弹丸 / 激光束）\n"
A_AIR_NEW = "    VFX1.drawAir(ctx); // [VFX1] 飞行中的弹壳 + 枪口烟（敌方子弹层在其上）\n" + A_AIR
A_SNAP = "    const aliveEids = new Set();\n    const waveChanged = "
A_SNAP_NEW = "    try { VFX1.onClientSnap(data); } catch (e) {} // [VFX1] 客机：用快照 sh（sfx2）+ 玩家行生成烟壳；老房主无 sh 时用子弹推断\n" + A_SNAP
A_TAG_OLD = '<script src="anim_upgrade/skills-fx-ingame.js?v=feel1"></script>'
A_TAG_NEW = '<script src="anim_upgrade/skills-fx-ingame.js?v=vfx1"></script>'
S_OLD = "      if (tt < 0.7) {\n"
S_NEW = "      if (tt < 0.7 && !(G.__vfx1 && G.__vfx1.on)) { // [VFX1] 弹壳改由 VFX1 统一画\n"

ANCHORS = [('模块插入点 FEEL1 注释', 'html', A_MODULE), ('fireWeapon 霰弹枪烟尘', 'html', A_DUST_OLD), ('fireWeapon 抛壳', 'html', A_SHELL_OLD),
           ('loop update/render', 'html', A_LOOP_OLD), ('startWave 清空列表', 'html', A_WAVE_OLD), ('render 第 3 层注释', 'html', A_GROUND),
           ('render 第 10 层注释', 'html', A_AIR), ('handleClientSnapshot aliveEids', 'html', A_SNAP), ('skills-fx script 标签', 'html', A_TAG_OLD),
           ('skills-fx drawShot 弹壳', 'sk', S_OLD)]


def check(src):
    html = (src / 'index.html').read_text(encoding='utf-8')
    sk = (src / 'anim_upgrade' / 'skills-fx-ingame.js').read_text(encoding='utf-8')
    bad = 0
    for name, which, old in ANCHORS:
        t = html if which == 'html' else sk
        n = t.count(old)
        bad += n != 1
        print(f'[merge_vfx1] 试套 {name}: {n} 次' + ('' if n == 1 else '  ← 不是恰好 1 次'))
    print(f'[merge_vfx1] 试套 {src.name} md5 {md5(src / "index.html")}：{"全部恰好 1 次" if not bad else f"{bad} 个不合格"}')
    return bad


def build(src, out):
    if not (src / 'index.html').is_file():
        die(f'找不到 {src}/index.html')
    if src.resolve() == out.resolve():
        die('--src 和 --out 不能相同')
    rel = out.name
    if rel in FORBID_EXACT or out.resolve() == (ROOT / 'release_vfx1').resolve() or 'gaps' in out.resolve().parts:
        die(f'禁止写入 {out}')
    html = (src / 'index.html').read_text(encoding='utf-8')
    if MARK in html:
        die('输入已含 [VFX1]')
    if "wInst.cyl = ((wInst.cyl || 0) % 6) + 1;" not in html:
        die('源里找不到 sfx2 的 wInst.cyl，拒绝用 OWN_CYL=true 偷偷改随机（本合并只打在 sfx2 系上）')
    sk = (src / 'anim_upgrade' / 'skills-fx-ingame.js').read_text(encoding='utf-8')
    if MARK in sk:
        die('skills-fx 已含 [VFX1]')
    js = SRC_JS.read_text(encoding='utf-8')
    js = rep(js, '__VFX1_OWN_CYL__', 'false', 'OWN_CYL')
    html = rep(html, A_MODULE, js + A_MODULE, '模块插入点 FEEL1 注释')
    html = rep(html, A_DUST_OLD, A_DUST_NEW, 'fireWeapon 霰弹枪烟尘')
    html = rep(html, A_SHELL_OLD, A_SHELL_NEW, 'fireWeapon 抛壳')
    html = rep(html, A_LOOP_OLD, A_LOOP_NEW, 'loop update/render')
    html = rep(html, A_WAVE_OLD, A_WAVE_NEW, 'startWave 清空列表')
    html = rep(html, A_GROUND, A_GROUND_NEW, 'render 第 3 层注释')
    html = rep(html, A_AIR, A_AIR_NEW, 'render 第 10 层注释')
    html = rep(html, A_SNAP, A_SNAP_NEW, 'handleClientSnapshot aliveEids')
    html = rep(html, A_TAG_OLD, A_TAG_NEW, 'skills-fx script 标签')
    sk = rep(sk, S_OLD, S_NEW, 'skills-fx drawShot 弹壳')
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(src, out, ignore=lambda d, n: [x for x in n if x in ('.git', 'node_modules', '__pycache__')], symlinks=True)
    (out / 'index.html').write_text(html, encoding='utf-8')
    (out / 'anim_upgrade' / 'skills-fx-ingame.js').write_text(sk, encoding='utf-8')
    print(f'[merge_vfx1] 输入 {src}/index.html {md5(src / "index.html")}')
    print(f'[merge_vfx1] 输出 {out}/index.html {md5(out / "index.html")}')
    print(f'[merge_vfx1] 输出 skills-fx-ingame.js {md5(out / "anim_upgrade" / "skills-fx-ingame.js")}')
    print('[merge_vfx1] vfx1 已合入（OWN_CYL=false）')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default='lbsrv_build/pre_vfx', help='输入目录')
    ap.add_argument('--out', default='release_lbsrv', help='输出目录')
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = (ROOT / a.src).resolve() if not pathlib.Path(a.src).is_absolute() else pathlib.Path(a.src)
    out = (ROOT / a.out).resolve() if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out)
    if a.check_only:
        sys.exit(1 if check(src) else 0)
    if check(src):
        die('锚点试套未全部命中 1 次，拒绝构建')
    build(src, out)

if __name__ == '__main__':
    main()
