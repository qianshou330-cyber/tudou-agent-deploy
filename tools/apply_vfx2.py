#!/usr/bin/env python3
"""[VFX2] 性能框架 +「特效：高/低」开关 + 精英死亡爆炸 + 命中火花 + 掉落弹出/绘制上限 + 伤害数字合并 + 引信火花。

输入：release_vfxsmoke（2603b88c = 线上 lbsrv a46b282b〔tutlb + 排行榜后台 + vfx1〕+ apply_vfxsmoke.py 序列帧烟），只接受 BASES 里的 md5。
（旧版基于 release_tutlb_vfx1 75d1eacc 的产物已挪到 release_vfx2_old/ 保留。）
输出：release_vfx2/（默认）。只改 index.html；其它文件原样复制。
每个锚点必须恰好命中 1 次，否则报错退出；输入已含 [VFX2] 报错；--help 不构建；--check-only 只做文本试套。
锚点避开 tutlb 的 8 处、排行榜代码、vfxsmoke 的 10 处（都在 VFX1 模块内部）、retention_art 的 14 处和它包装的函数（见 gaps/vfx2/README.md）。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_JS = ROOT / 'tools' / 'vfx2_src' / 'vfx2.js'
MARK = '[VFX2]'
BASES = {'2603b88c9877057060ec542388248072': 'vfxsmoke'}  # release_vfxsmoke/index.html（lbsrv a46b282b + apply_vfxsmoke.py）


def md5(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()


def die(msg):
    print('[apply_vfx2] 错误：' + msg, file=sys.stderr)
    sys.exit(1)


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1:
        die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return text.replace(old, new, 1)


# 1. 模块：插在 FEEL1 模块注释之前（VFX1 模块之后）
A_MODULE = "  // ===== [FEEL1] 打击手感第一批（参照土豆兄弟）：纯表现层 =====\n"

# 2. damageEnemy：伤害数字合并 + 命中火花（替换 3/7 个圆点粒子，照原次数消耗 Math.random）
A_HIT_OLD = """    addFloatText(
      enemy.x + rand(-10, 10),
      enemy.y - enemy.radius - 4,
      isCrit ? `${finalDmg}!` : `${finalDmg}`,
      isCrit ? '#fbbf24' : '#ffffff',
      isCrit ? 16 : 13
    );
    addParticles(enemy.x, enemy.y, isCrit ? '#fbbf24' : enemy.color, isCrit ? 7 : 3, 125);
"""
A_HIT_NEW = """    VFX2.dmgFloat(enemy, // [VFX2] 同一只怪 0.1s 内非暴击数字合并（快照 ft 照旧逐条发）
      enemy.x + rand(-10, 10),
      enemy.y - enemy.radius - 4,
      isCrit ? `${finalDmg}!` : `${finalDmg}`,
      isCrit ? '#fbbf24' : '#ffffff',
      isCrit ? 16 : 13
    );
    if (VFX2.on) { VFX2.hit(enemy, isCrit, srcX, srcY); for (let _vr = (isCrit ? 7 : 3) * 4; _vr > 0; _vr--) Math.random(); } // [VFX2] 1 个命中火花；照原次数消耗随机数
    else addParticles(enemy.x, enemy.y, isCrit ? '#fbbf24' : enemy.color, isCrit ? 7 : 3, 125);
"""

# 3. spawnDeathFx：记录死亡点（掉落弹出用）+ 精英/Boss 死亡附加爆炸
A_DEATH_OLD = """    const color = opts.color || '#7dd3fc';
    if (elite || boss) {
      spawnExplosion(x, y, boss ? 145 : 95, true);
"""
A_DEATH_NEW = """    const color = opts.color || '#7dd3fc';
    VFX2.onDeath(x, y); // [VFX2] 死亡点（掉落物从这里弹出）
    if (elite || boss) {
      spawnExplosion(x, y, boss ? 145 : 95, true);
      VFX2.eliteDeath(x, y, radius, color, boss); // [VFX2] 只给精英/Boss：白闪 + 冲击环 + 星火 + 灰烟
"""

# 4. render 第 4 层：房主/单人掉落物（屏幕外不画、同格合并、上限；弹出只加绘制偏移）
A_DROP_OLD = """    // 4. 掉落物（从 Sprite Sheet 图集调用 + 轻快上下跳动）
    for (const d of game.drops) {
      ctx.save();
      if (window.AnimUpgrade) AnimUpgrade.applyDropTransform(ctx, d, t);
      else {
        const hop = Math.abs(Math.sin(t * 4.5 + d.x * 0.08)) * 3.5;
        ctx.translate(d.x, d.y);
        ctx.fillStyle = 'rgba(0,0,0,0.34)';
        ctx.beginPath(); ctx.ellipse(0, 8, 7, 3, 0, 0, Math.PI * 2); ctx.fill();
        ctx.translate(0, -hop);
      }
"""
A_DROP_NEW = """    // 4. 掉落物（从 Sprite Sheet 图集调用 + 轻快上下跳动）
    VFX2.dropsBegin(); // [VFX2]
    for (const d of game.drops) {
      if (VFX2.dropSkip(d)) continue; // [VFX2] 屏幕外 / 同格重叠 / 超上限：这一帧不画（逻辑、拾取不变）
      ctx.save();
      if (window.AnimUpgrade) AnimUpgrade.applyDropTransform(ctx, d, t);
      else {
        const hop = Math.abs(Math.sin(t * 4.5 + d.x * 0.08)) * 3.5;
        ctx.translate(d.x, d.y);
        ctx.fillStyle = 'rgba(0,0,0,0.34)';
        ctx.beginPath(); ctx.ellipse(0, 8, 7, 3, 0, 0, Math.PI * 2); ctx.fill();
        ctx.translate(0, -hop);
      }
      VFX2.dropPop(ctx, d); // [VFX2] 从死亡点弹出的绘制偏移
"""

# 5. render 第 8 层：客机掉落物（sn.d）
A_DROPC_OLD = """      for (const dr of (sn.d || [])) {
        ctx.save(); ctx.translate(dr[1], dr[2]);
"""
A_DROPC_NEW = """      VFX2.dropsBeginC(); // [VFX2]
      for (const dr of (sn.d || [])) {
        if (VFX2.dropSkipC(dr)) continue; // [VFX2]
        ctx.save(); ctx.translate(dr[1], dr[2]); VFX2.dropPopC(ctx, dr); // [VFX2]
"""

# 6. render 第 13 层前：火花 / 精英爆炸附加 / 引信火花
A_DRAW = "    // 13. 伤害飘字\n"
A_DRAW_NEW = "    VFX2.draw(ctx); // [VFX2] 命中火花、精英死亡附加、引信火花\n" + A_DRAW

# 7. 客机：飘字合并 + 命中火花（都由已有 ft 推断）
A_CFT_OLD = "      net.clientFloats.push(FEEL1.initFloat({ x: ft[0], y: ft[1], text: ft[2], color: ft[3], size: ft[4], life: 0.62, maxLife: 0.62, vy: -48 }));\n"
A_CFT_NEW = "      if (!VFX2.clientFloat(ft)) { // [VFX2] 客机按位置合并 0.1s 内的非暴击数字\n" \
            "      net.clientFloats.push(FEEL1.initFloat({ x: ft[0], y: ft[1], text: ft[2], color: ft[3], size: ft[4], life: 0.62, maxLife: 0.62, vy: -48 }));\n" \
            "      VFX2.clientFloatMark(); }\n"
A_CHIT = "    if (FEEL1.on) FEEL1.clientHits(data.ft, net.interpEnemies); // [FEEL1] 客机受击闪白/轻抖（由已有飘字反推）\n"
A_CHIT_NEW = A_CHIT + "    try { VFX2.clientHits(data.ft, net.interpEnemies); } catch (e) {} // [VFX2] 客机命中火花（由已有飘字反推）\n"

# 8. 主循环 / 波次开始：挂在 VFX1 的两行后面
A_UPD = "    if (state === 'playing') { try { VFX1.update(dt); } catch (e) { console.warn('[VFX1]', e); } } // [VFX1]\n"
A_UPD_NEW = A_UPD + "    if (state === 'playing') { try { VFX2.update(dt); } catch (e) { console.warn('[VFX2]', e); } } // [VFX2]\n"
A_RST = "    VFX1.reset(); // [VFX1]\n"
A_RST_NEW = A_RST + "    VFX2.reset(); // [VFX2]\n"

# 9. 设置开关：暂停菜单把「震屏」「特效」放同一行（点击区域 ≥44px，各自独立）；标题「声音设置」仍在完成按钮前单独一行
A_PAUSE = (
    '        <button id="pauseShakeBtn" class="btn-secondary" type="button">震屏：已开启</button>\n'
    '        <button id="pauseReduceBtn" class="btn-secondary" type="button">减少动态：已关闭</button>\n'
    '        <button id="quitBtn" class="btn-secondary" style="color:var(--red);" type="button"></button>\n'
)
A_PAUSE_NEW = (
    '        <div id="pauseVfxShakeRow" style="display:flex;gap:8px;align-items:stretch;"><!-- [VFX2] -->\n'
    '        <button id="pauseShakeBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">震屏：已开启</button>\n'
    '        <button id="pauseVfxBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">特效：高</button>\n'
    '        </div>\n'
    '        <button id="pauseReduceBtn" class="btn-secondary" type="button">减少动态：已关闭</button>\n'
    '        <button id="quitBtn" class="btn-secondary" style="color:var(--red);" type="button"></button>\n'
)
A_TSET = '      <button id="paTCloseBtn" class="btn-primary" type="button">完成</button>\n'
A_TSET_NEW = '      <button id="paTVfxBtn" class="btn-secondary" type="button">特效：高</button><!-- [VFX2] -->\n' + A_TSET

# 10. 绘制缓存：drawFloatTextItem（粗描边文字 → 预渲染位图）、drawHandSprite 着色（160×160 合成 → 缓存）
A_FT_OLD = """    ctx.font = `900 ${sz}px PotatoSans, "PingFang SC", "Microsoft YaHei", sans-serif`;
    ctx.lineJoin = 'round';
    ctx.miterLimit = 2;
    ctx.strokeStyle = '#141118';
    ctx.lineWidth = isCrit ? 6 : 5;
"""
A_FT_NEW = """    if (VFX2.drawText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [VFX2] 同样的字，预渲染位图 1 次 drawImage
""" + A_FT_OLD
A_TINT_OLD = """      if (tintColor) {
        _fctx.globalCompositeOperation = 'source-over';
        _fctx.clearRect(0, 0, 160, 160);
"""
A_TINT_NEW = """      if (tintColor) {
        if (VFX2.tintDraw(ctx, img, key, tintColor, size)) return true; // [VFX2] 着色结果按（图, 颜色）缓存
        _fctx.globalCompositeOperation = 'source-over';
        _fctx.clearRect(0, 0, 160, 160);
"""

ANCHORS = [
    ('模块插入点 FEEL1 注释', A_MODULE, None),
    ('damageEnemy 飘字 + 粒子', A_HIT_OLD, A_HIT_NEW),
    ('spawnDeathFx 精英分支', A_DEATH_OLD, A_DEATH_NEW),
    ('render 第 4 层掉落物', A_DROP_OLD, A_DROP_NEW),
    ('render 客机掉落物 sn.d', A_DROPC_OLD, A_DROPC_NEW),
    ('render 第 13 层注释', A_DRAW, A_DRAW_NEW),
    ('handleClientSnapshot 客机飘字', A_CFT_OLD, A_CFT_NEW),
    ('handleClientSnapshot FEEL1.clientHits', A_CHIT, A_CHIT_NEW),
    ('loop VFX1.update 行', A_UPD, A_UPD_NEW),
    ('startWave VFX1.reset 行', A_RST, A_RST_NEW),
    ('暂停菜单 特效与震屏同行', A_PAUSE, A_PAUSE_NEW),
    ('声音设置 paTCloseBtn', A_TSET, A_TSET_NEW),
    ('drawFloatTextItem 描边文字', A_FT_OLD, A_FT_NEW),
    ('drawHandSprite 着色', A_TINT_OLD, A_TINT_NEW),
]


def main():
    ap = argparse.ArgumentParser(description='[VFX2] 第二批特效（release_vfxsmoke → release_vfx2）')
    ap.add_argument('--src', default='release_vfxsmoke', help='输入目录（默认 release_vfxsmoke）')
    ap.add_argument('--out', default='release_vfx2', help='输出目录（默认 release_vfx2）')
    ap.add_argument('--check-only', action='store_true', help='只做文本试套：报告锚点命中次数，不校验 md5、不写文件')
    a = ap.parse_args()
    src = (ROOT / a.src).resolve() if not pathlib.Path(a.src).is_absolute() else pathlib.Path(a.src).resolve()
    out = (ROOT / a.out).resolve() if not pathlib.Path(a.out).is_absolute() else pathlib.Path(a.out).resolve()
    if not (src / 'index.html').is_file():
        die(f'找不到 {src}/index.html')
    if src == out:
        die('--src 和 --out 不能相同')
    ok_out = (out.name.startswith('release_vfx2') and not out.name.endswith('_old') and out.parent == ROOT) or str(out).startswith('/tmp/') \
        or str(out).startswith(str(ROOT / 'gaps' / 'vfx2') + '/')
    if not ok_out:
        die(f'--out 不允许写到 {out}（只允许 release_vfx2*〔不含 release_vfx2_old〕、/tmp/、gaps/vfx2/ 下）')
    html = (src / 'index.html').read_text(encoding='utf-8')
    if MARK in html:
        die('输入 index.html 已含 [VFX2] 标记，已经打过补丁')
    if a.check_only:
        bad = 0
        for name, old, _ in ANCHORS:
            n = html.count(old); bad += n != 1
            print(f'[apply_vfx2] 试套 {name}: {n} 次' + ('' if n == 1 else '  ← 不是恰好 1 次'))
        print(f'[apply_vfx2] 试套 {src.name} md5 {md5(src / "index.html")}：{"全部恰好 1 次" if not bad else f"{bad} 个锚点不合格"}（未写文件）')
        sys.exit(1 if bad else 0)
    if md5(src / 'index.html') not in BASES:
        die(f'输入 index.html md5 是 {md5(src / "index.html")}，不是支持的基线 {list(BASES)}（先用 apply_vfxsmoke.py 打出 release_vfxsmoke）')
    if '[VFX1]' not in html or '[VFXSEQ]' not in html:
        die('输入没有 [VFX1]/[VFXSEQ]，VFX2 依赖 VFX1 和序列帧烟')
    js = SRC_JS.read_text(encoding='utf-8')
    if MARK not in js:
        die('vfx2.js 缺少 [VFX2] 标记')
    for name, old, new in ANCHORS:
        html = rep(html, old, (js + old) if new is None else new, name)
    if out.exists():
        oi = out / 'index.html'
        if not (oi.is_file() and MARK in oi.read_text(encoding='utf-8', errors='replace')):
            die(f'{out} 已存在且不是 vfx2 产物，拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(html, encoding='utf-8')
    print(f'[apply_vfx2] 输入 {src}/index.html {md5(src / "index.html")}')
    print(f'[apply_vfx2] 输出 {out}/index.html {md5(out / "index.html")}')


if __name__ == '__main__':
    main()
