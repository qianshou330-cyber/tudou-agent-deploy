#!/usr/bin/env python3
"""[CHARANIM] 全能土豆 Godot 骨骼动画序列帧（待机 / 走路 / 受击 / 死亡 / 胜利）接进游戏（只改绘制，逻辑 / 快照 / 随机数不变）。

输入：release_vfx2（59b6401c，线上版），只接受 BASES 里的 md5。
输出：release_charanim_own/（默认；备选方案，主交付见 apply_charanim_fw.py）。index.html 打 5 处补丁，rig/revive.js 打 2 处补丁；
另外复制 tools/charanim_src/charanim.js 和 charanim_build/out/pack/<hero>/<variant>/ 的图集到 charanim/。
每个锚点必须恰好命中 1 次；输入已含 [CHARANIM] 报错；--check-only 只做文本试套；--out 指定输出目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_JS = ROOT / 'tools' / 'charanim_src' / 'charanim.js'
PACK = ROOT / 'charanim_build' / 'out' / 'pack'
HEROES = {'balanced': ['base', 'hat4']}
MARK = '[CHARANIM]'
BASES = {'59b6401cbdb366f3ecbb401db958a301': 'vfx2'}


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def die(msg):
    print('[apply_charanim] 错误：' + msg, file=sys.stderr); sys.exit(1)


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1: die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return text.replace(old, new, 1)


BIND = "if (!CharAnim.hatFn) CharAnim.bind({ hat: (typeof raWear === 'function') ? raWear : null, quality: () => (typeof VFX2 !== 'undefined' ? VFX2.quality : null) });"

A_SCRIPT = '<script src="rig/revive.js"></script>'
A_SCRIPT_NEW = A_SCRIPT + '\n<script src="charanim/charanim.js?v=1"></script><!-- [CHARANIM] -->'

A_REV = "if (REV) { const _ro = REV.rigOverride(st); if (_ro) { if (_ro.tint) tint = _ro.tint; if (_ro.poseFn) st.poseFn = _ro.poseFn; if (_ro.invuln != null) st.invuln = _ro.invuln; if (_ro.facing) st.facing = _ro.facing; } }\n"
A_REV_NEW = A_REV + (
    "    let _caSel = null; // [CHARANIM] 有烘焙序列帧就选一帧（走路 / 受击 / 待机 / 死亡），没有就走原骨骼\n"
    "    try { if (window.CharAnim && CharAnim.on) { " + BIND + " _caSel = CharAnim.route(charId, st); if (_caSel && _caSel.noTint) tint = null; } } catch (e) { _caSel = null; }\n")

A_RET = "    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n    return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n  }"
A_RET_NEW = ("    st.getWeaponDef = function (id) { return WEAPONS[id]; };\n"
             "    if (!_caSel) return PotatoGameRig.draw(ctx, charId, x, y, st, opt);\n"
             "    CharAnim.arm(_caSel); try { return PotatoGameRig.draw(ctx, charId, x, y, st, opt); } finally { CharAnim.disarm(); } // [CHARANIM]\n  }")

A_DEAD = "        ult: !!game._rigUlt\n      }, heroTint);"
A_DEAD_NEW = "        ult: !!game._rigUlt,\n        caDead: p.hp <= 0 && state === 'gameover' // [CHARANIM] 单人失败：局内播倒地\n      }, heroTint);"

A_SEL = "    cb1RenderPicks(); // [CHARS_B1] 规则 / 开局武器 / 天赋\n"
A_SEL_NEW = A_SEL + "    try { if (window.CharAnim && CharAnim.on) { " + BIND + " CharAnim.decorateSelect(grid, CHARACTERS.map(c => c.id)); } } catch (e) {} // [CHARANIM] 选角卡片待机动画\n"

R_A = "      const lying = a > 0.95;\n      ctx.save();\n      ctx.translate(D.x, D.y + 22);\n"
R_A_NEW = """      const lying = a > 0.95;
      if (window.CharAnim && CharAnim.on && CharAnim.has(D.charId)) { // [CHARANIM] Godot 烘焙的倒地：受击 → 往后倒 → 弹一下 → 躺平 XX 眼（定格），之后慢慢变灰
        ctx.save();
        ctx.translate(D.x, D.y + 22);
        ctx.fillStyle = 'rgba(0,0,0,0.38)';
        ctx.beginPath(); ctx.ellipse(0, 0, 26, 8, 0, 0, Math.PI * 2); ctx.fill();
        ctx.translate(0, -22);
        S.cur = null;
        const ga = Math.max(0, Math.min(1, (a - 1.0) / 0.4)) * 0.45;
        api.rigDrawHero(ctx, D.charId, 0, 0, { facing: D.facing, moving: false, t, items: [], weapons: [], skipWeapons: true, caClip: 'death', caT: a }, ga > 0.01 ? 'rgba(110,110,125,' + ga.toFixed(2) + ')' : null);
        ctx.restore();
      } else {
      ctx.save();
      ctx.translate(D.x, D.y + 22);
"""
R_B = "      for (const ex of [-8, 8]) { ctx.beginPath(); ctx.moveTo(ex - 4, -10); ctx.lineTo(ex + 4, -2); ctx.moveTo(ex + 4, -10); ctx.lineTo(ex - 4, -2); ctx.stroke(); }\n      ctx.restore();\n"
R_B_NEW = R_B + "      } // [CHARANIM]\n"


def build(html, rev):
    if MARK in html: die('index.html 已含 [CHARANIM]')
    if MARK in rev: die('revive.js 已含 [CHARANIM]')
    html = rep(html, A_SCRIPT, A_SCRIPT_NEW, 'script 标签（revive.js 后）')
    html = rep(html, A_REV, A_REV_NEW, 'rigDrawHero 复活覆盖之后')
    html = rep(html, A_RET, A_RET_NEW, 'rigDrawHero 返回')
    html = rep(html, A_DEAD, A_DEAD_NEW, 'drawPotato 本机 st')
    html = rep(html, A_SEL, A_SEL_NEW, 'renderCharacterSelect 末尾')
    rev = rep(rev, R_A, R_A_NEW, 'revive drawCorpse 开头')
    rev = rep(rev, R_B, R_B_NEW, 'revive drawCorpse 叉叉眼之后')
    return html, rev


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_vfx2'))
    ap.add_argument('--out', default=str(ROOT / 'release_charanim_own'))
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = pathlib.Path(a.src); h = md5(src / 'index.html')
    if h not in BASES: die(f'输入 index.html md5 {h} 不在 BASES 里')
    html, rev = build((src / 'index.html').read_text(encoding='utf-8'), (src / 'rig' / 'revive.js').read_text(encoding='utf-8'))
    if a.check_only: print('check-only ok，index 5 处 + revive 2 处锚点各 1 次'); return
    out = pathlib.Path(a.out)
    if out.resolve() == src.resolve(): die('--out 不能等于输入')
    if 'godotfx' in out.name: die('--out 不能指向 release_godotfx（并行任务目录）')
    for hero, vs in HEROES.items():
        for v in vs:
            if not (PACK / hero / v / 'anim.json').exists(): die(f'缺图集 {hero}/{v}，先跑 charanim_build/tools/build_all.sh')
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(html, encoding='utf-8')
    (out / 'rig' / 'revive.js').write_text(rev, encoding='utf-8')
    d = out / 'charanim'; d.mkdir(exist_ok=True)
    shutil.copy2(SRC_JS, d / 'charanim.js')
    for hero, vs in HEROES.items():
        for v in vs:
            dst = d / hero / v; dst.mkdir(parents=True, exist_ok=True)
            for f in sorted((PACK / hero / v).iterdir()):
                if f.suffix in ('.json', '.webp', '.png'): shutil.copy2(f, dst / f.name)
    print('ok', out, 'index.html md5', md5(out / 'index.html'), 'revive.js md5', md5(out / 'rig' / 'revive.js'), 'charanim.js md5', md5(d / 'charanim.js'))


if __name__ == '__main__':
    main()
