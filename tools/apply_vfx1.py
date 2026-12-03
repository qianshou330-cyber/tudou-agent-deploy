#!/usr/bin/env python3
"""[VFX1] 枪口冒烟 + 抛壳重做 + 客机推断开火（第一次交付）。

输入：主基线 release_sfx2（index.html md5 8c852f157f9717388a1283c0ff1baf1c）；
      也支持 release_sfx1（b58b5e2394224ddd6e0fc089e0337770，此时 VFX1 自己按 sfx2 同一公式维护 wInst.cyl）。其它 md5 拒绝。
输出：release_vfx1（整目录复制后打补丁：index.html + anim_upgrade/skills-fx-ingame.js）
--check-only：只做文本试套（任何基线，如 release_retention_art），报告每个锚点命中次数，不写任何文件。
规则：每个锚点必须恰好出现 1 次，否则报错退出；输入已含 [VFX1] 标记也报错退出。
源码：tools/vfx1_src/vfx1.js（插入到 index.html 主脚本里，FEEL1 定义之前）

用法：python3 tools/apply_vfx1.py [--src DIR] [--out DIR] [--check-only]
  默认 --src release_sfx2 --out release_vfx1（相对游戏根目录）。
  --out 只允许 release_vfx1*、/tmp 下、gaps/vfx1/ 下；已存在时必须是之前的 vfx1 产物（index.html 含 [VFX1]）才会覆盖。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASES = {'8c852f157f9717388a1283c0ff1baf1c': 'sfx2', 'b58b5e2394224ddd6e0fc089e0337770': 'sfx1',
         'a2fbd3e3306cde28e10ff4b1384a5d20': 'tutlb'}  # tutlb = sfx2 + retention_art + 教学/排行榜（程序），有 wInst.cyl
MARK = '[VFX1]'
SRC_JS = pathlib.Path(__file__).resolve().parent / 'vfx1_src' / 'vfx1.js'


def die(msg):
    print('[apply_vfx1] 错误：' + msg, file=sys.stderr)
    sys.exit(1)


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1:
        die(f'锚点「{name}」出现 {n} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


# ---------- index.html 锚点 ----------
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

# ---------- skills-fx-ingame.js 锚点：VFX1 开启时不再画 demo 风格的大弹壳 ----------
S_OLD = "      if (tt < 0.7) {\n"
S_NEW = "      if (tt < 0.7 && !(G.__vfx1 && G.__vfx1.on)) { // [VFX1] 弹壳改由 VFX1 统一画\n"


def main():
    ap = argparse.ArgumentParser(description='[VFX1] 枪口冒烟 + 抛壳重做（release_sfx2 → release_vfx1；也支持 release_sfx1）')
    ap.add_argument('--src', default='release_sfx2', help='输入目录（默认 release_sfx2）')
    ap.add_argument('--check-only', action='store_true', help='只做文本试套：报告锚点命中次数，不校验 md5、不写文件')
    ap.add_argument('--out', default='release_vfx1', help='输出目录（默认 release_vfx1）')
    a = ap.parse_args()
    src = (ROOT / a.src).resolve() if not pathlib.Path(a.src).is_absolute() else pathlib.Path(a.src).resolve()
    out = (ROOT / a.out).resolve() if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out).resolve()
    if not (src / 'index.html').is_file():
        die(f'找不到 {src}/index.html')
    if src == out:
        die('--src 和 --out 不能相同')
    ok_out = (out.name.startswith('release_vfx1') or out.name == 'release_tutlb_vfx1') and out.parent == ROOT
    ok_out = ok_out or str(out).startswith('/tmp/') or str(out).startswith(str(ROOT / 'gaps' / 'vfx1') + '/')
    if not ok_out:
        die(f'--out 不允许写到 {out}（只允许 release_vfx1*、release_tutlb_vfx1、/tmp/、gaps/vfx1/ 下）')
    html = (src / 'index.html').read_text(encoding='utf-8')
    if MARK in html:
        die('输入 index.html 已含 [VFX1] 标记，已经打过补丁')
    if a.check_only:
        sk = (src / 'anim_upgrade' / 'skills-fx-ingame.js').read_text(encoding='utf-8')
        bad = 0
        for name, t, old in [('模块插入点 FEEL1 注释', html, A_MODULE), ('fireWeapon 霰弹枪烟尘', html, A_DUST_OLD), ('fireWeapon 抛壳', html, A_SHELL_OLD),
                             ('loop update/render', html, A_LOOP_OLD), ('startWave 清空列表', html, A_WAVE_OLD), ('render 第 3 层注释', html, A_GROUND),
                             ('render 第 10 层注释', html, A_AIR), ('handleClientSnapshot aliveEids', html, A_SNAP), ('skills-fx script 标签', html, A_TAG_OLD),
                             ('skills-fx drawShot 弹壳', sk, S_OLD)]:
            n = t.count(old); bad += n != 1
            print(f'[apply_vfx1] 试套 {name}: {n} 次' + ('' if n == 1 else '  ← 不是恰好 1 次'))
        print(f'[apply_vfx1] 试套 {src.name} md5 {md5(src / "index.html")}：{"全部恰好 1 次" if not bad else f"{bad} 个锚点不合格"}（未写文件）')
        sys.exit(1 if bad else 0)
    base = BASES.get(md5(src / 'index.html'))
    if not base:
        die(f'输入 index.html md5 是 {md5(src / "index.html")}，不是支持的基线 {list(BASES)}')
    sk_path = src / 'anim_upgrade' / 'skills-fx-ingame.js'
    sk = sk_path.read_text(encoding='utf-8')
    if MARK in sk:
        die('输入 skills-fx-ingame.js 已含 [VFX1] 标记')
    js = SRC_JS.read_text(encoding='utf-8')
    if MARK not in js:
        die('vfx1.js 缺少 [VFX1] 标记')
    js = rep(js, '__VFX1_OWN_CYL__', 'true' if base == 'sfx1' else 'false', 'vfx1.js OWN_CYL 占位')
    if base != 'sfx1' and "wInst.cyl = ((wInst.cyl || 0) % 6) + 1;" not in html:
        die('sfx2 基线里找不到左轮 wInst.cyl 计数')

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
        oi = out / 'index.html'
        if not (oi.is_file() and MARK in oi.read_text(encoding='utf-8', errors='replace')):
            die(f'{out} 已存在且不是 vfx1 产物，拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(html, encoding='utf-8')
    (out / 'anim_upgrade' / 'skills-fx-ingame.js').write_text(sk, encoding='utf-8')
    print(f'[apply_vfx1] 输入 {src}/index.html {md5(src / "index.html")}（{base}）')
    print(f'[apply_vfx1] 输出 {out}/index.html {md5(out / "index.html")}')
    print(f'[apply_vfx1] 输出 {out}/anim_upgrade/skills-fx-ingame.js {md5(out / "anim_upgrade" / "skills-fx-ingame.js")}')


if __name__ == '__main__':
    main()
