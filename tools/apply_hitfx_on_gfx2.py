#!/usr/bin/env python3
"""[HITFX] Godot 美术工厂第二批：打击感（按武器命中序列帧 / 暴击大爆点 + 单人顿帧 / 击杀白闪）、场景（每 5 波换场景 + 视差深渊 + 地面氛围）、
掉落演出（宝箱光柱 / 开箱序列帧 / 升级卡牌翻面）。纯表现层：不改逻辑与随机数；快照只加可选顶层字段 hf（旧客机忽略）。

输入：release_merge1（线上版，index md5 必须在 BASES 里）。输出：release_hitfx/（默认）。
- index.html 打补丁（每个锚点必须恰好命中 1 次；输入已含 [HITFX] 报错）；其它文件原样复制；
- design/godot_hitfx/sheets/ 的图集复制到 vfx_hit/（素材清单 hitfx_manifest.json 与参数 tools/hitfx_src/hitfx_params.json 构建时内联进 JS）；
- 写 .hitfx_build.json（基线、各源文件 md5、参数，无密钥/IP）。
用法：
  python3 tools/apply_hitfx.py                 # 生成 release_hitfx/
  python3 tools/apply_hitfx.py --check-only    # 内存试套，打印产物 md5，不写文件
  python3 tools/apply_hitfx.py --out /tmp/x    # 指定输出目录（已存在且不是本脚本产物 → 拒绝）
  python3 tools/apply_hitfx.py --params p.json # 换一份参数试
幂等：同样的输入 + 素材 + 参数，产物逐字相同（重跑会先删掉旧的 release_hitfx/ 再生成）。
"""
import os, argparse, hashlib, json, pathlib, shutil, sys
sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_JS = ROOT / 'tools' / 'hitfx_src' / 'hitfx.js'
PARAMS = ROOT / 'tools' / 'hitfx_src' / 'hitfx_params.json'
SHEETS = ROOT / 'design' / 'godot_hitfx' / 'sheets'
MARK = '[HITFX]'
BASES = {'1513feef4e00e2f6f916fedeb1f0f7f2': 'release_merge1（线上 2026-12-02）', 'd55934b69e1ba3e52ae1d0b975cead47': 'release_godotfx2（叶川之怒）'}
PROTECT = ['release_merge1', 'release_vfx2', 'release_godotfx2', 'release_charanim', 'release_charanim2', 'release_charanim_own',
           'release_animfw2', 'release_bossanim', 'release_titlefx', 'release_lbfix1', 'release_vfx2fix', 'release_godotfx', 'release_animfw']
BUILD_REC = '.hitfx_build.json'


def md5b(b): return hashlib.md5(b).hexdigest()
def md5(p): return md5b(pathlib.Path(p).read_bytes())
def die(msg): print('[apply_hitfx] 错误：' + msg, file=sys.stderr); sys.exit(1)


def rep(text, old, new, name):
    n = text.count(old)
    if n != 1: die(f'锚点「{name}」命中 {n} 次（必须恰好 1 次）')
    return text.replace(old, new, 1)


# (名称, 旧, 新)
def patches():
    P = []
    P.append(('模块插入（spawnDeathFx 前）', "  function spawnDeathFx(x, y, opts) {\n", '__MODULE__' + "  function spawnDeathFx(x, y, opts) {\n"))
    P.append(('击杀 pop', "    VFX2.onDeath(x, y); // [VFX2] 死亡点（掉落物从这里弹出）\n",
              "    VFX2.onDeath(x, y); // [VFX2] 死亡点（掉落物从这里弹出）\n    try { HITFX.kill(x, y, opts); } catch (e) {} // [HITFX] 击杀白闪 pop（精英/Boss 加全屏轻闪）\n"))
    P.append(('命中前记飘字条数', "    VFX2.dmgFloat(enemy, // [VFX2]", "    const _hfPf = HITFX.pf(); // [HITFX] 记下这次命中前的 pendingFloats 条数（给快照 hf 标武器）\n    VFX2.dmgFloat(enemy, // [VFX2]"))
    P.append(('命中特效', "if (VFX2.on) { VFX2.hit(enemy, isCrit, srcX, srcY); for (let _vr",
              "if (VFX2.on) { if (!HITFX.hit(enemy, isCrit, srcX, srcY, _hfPf, enemy.hp <= 0)) VFX2.hit(enemy, isCrit, srcX, srcY); for (let _vr")) # [HITFX] 按武器序列帧；没加载好退回 VFX2 火花
    P.append(('子弹命中设武器', "          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n",
              "          HITFX.setBullet(b); // [HITFX]\n          damageEnemy(en, b.dmg, b.crit, b.critMult, b.splashRadius ? 140 : 55, b.x - b.vx * 0.02, b.y - b.vy * 0.02);\n          HITFX.setSrc(b.splashRadius > 0 ? 'blast' : null); // [HITFX] 溅射算爆炸\n"))
    P.append(('子弹命中清武器', "          CB1_EXP = null;\n          if (b.pierce > 0) {\n", "          CB1_EXP = null;\n          HITFX.clr(); // [HITFX]\n          if (b.pierce > 0) {\n"))
    P.append(('近战命中设武器', "            damageEnemy(en, ws.dmg, ws.crit, ws.critMult, def.knockback || 90, wx, wy);\n",
              "            HITFX.setSrc(def.id); damageEnemy(en, ws.dmg, ws.crit, ws.critMult, def.knockback || 90, wx, wy); HITFX.clr(); // [HITFX]\n"))
    P.append(('快照 hf', "      vx: VFX2.netVer(), // [VFX2FIX] 可选：房主发了 ft[5..6] / d[4..5]，旧客机忽略\n",
              "      vx: VFX2.netVer(), // [VFX2FIX] 可选：房主发了 ft[5..6] / d[4..5]，旧客机忽略\n      hf: HITFX.netHf(net.pendingFloats), // [HITFX] 可选：每条 ft 的武器码（'0'..'8'/'-'），没有就不发；旧客机忽略\n"))
    P.append(('客机命中', "    try { VFX2.clientHits(data.ft, net.interpEnemies); } catch (e) {}",
              "    try { if (!HITFX.clientHits(data.ft, data.hf, net.interpEnemies)) VFX2.clientHits(data.ft, net.interpEnemies); } catch (e) {} // [HITFX] 有 hf 按武器出命中，旧房主照旧"))
    P.append(('每帧更新', "    if (state === 'playing') { try { VFX2.update(dt); } catch (e) { console.warn('[VFX2]', e); } } // [VFX2]\n",
              "    if (state === 'playing') { try { VFX2.update(dt); } catch (e) { console.warn('[VFX2]', e); } } // [VFX2]\n    try { HITFX.update(dt); } catch (e) {} // [HITFX]\n"))
    P.append(('世界层绘制', "    VFX2.draw(ctx); // [VFX2] 命中火花、精英死亡附加、引信火花\n",
              "    VFX2.draw(ctx); // [VFX2] 命中火花、精英死亡附加、引信火花\n    try { HITFX.draw(ctx); HITFX.drawTop(ctx); } catch (e) {} // [HITFX] 命中/击杀/开箱 + 精英击杀轻闪\n"))
    P.append(('场外深渊', "    ctx.fillStyle = '#0c0a0f';\n    ctx.fillRect(0, 0, viewW, viewH);\n\n    ctx.save();\n    const _auSh",
              "    ctx.fillStyle = '#0c0a0f';\n    ctx.fillRect(0, 0, viewW, viewH);\n    try { HITFX.backdrop(ctx); } catch (e) {} // [HITFX] 场外两层视差深渊（视野露出场外时）\n\n    ctx.save();\n    const _auSh"))
    P.append(('场景地表', "    ctx.drawImage(arenaTex, -HALF_ARENA, -HALF_ARENA);\n",
              "    let _hfA = false; try { _hfA = HITFX.arena(ctx, arenaTex); } catch (e) {} // [HITFX] 每 5 波换场景调色（交叉淡入）\n    if (!_hfA) ctx.drawImage(arenaTex, -HALF_ARENA, -HALF_ARENA);\n"))
    P.append(('地面氛围', "    ShopNPC.drawWorld(ctx);\n    // 1.4 地图正中心 ALLIN 祭坛",
              "    try { HITFX.ground(ctx, t); } catch (e) {} // [HITFX] 摇草 / 云影 / 光柱 / 烟 / 飘尘\n    ShopNPC.drawWorld(ctx);\n    // 1.4 地图正中心 ALLIN 祭坛"))
    P.append(('房主宝箱记录', "      if (VFX2.dropSkip(d)) continue; // [VFX2]", "      if (d.kind === 'crate') HITFX.crateSeen(d.cid, d.x, d.y); // [HITFX] 宝箱消失 → 开箱\n      if (VFX2.dropSkip(d)) continue; // [VFX2]"))
    P.append(('客机宝箱记录', "        if (VFX2.dropSkipC(dr)) continue; // [VFX2]", "        if (dr[0] === 2) HITFX.crateSeen(dr[3], dr[1], dr[2]); // [HITFX]\n        if (VFX2.dropSkipC(dr)) continue; // [VFX2]"))
    P.append(('房主宝箱光柱', "      if (d.kind === 'crate') {\n        ctx.fillStyle = 'rgba(251, 191, 36, 0.34)';",
              "      if (d.kind === 'crate') {\n        HITFX.pillar(ctx, t); // [HITFX] 稀有掉落光柱\n        ctx.fillStyle = 'rgba(251, 191, 36, 0.34)';"))
    P.append(('客机宝箱光柱', "        if (dr[0] === 2) {\n          ctx.fillStyle = 'rgba(251, 191, 36, 0.34)';",
              "        if (dr[0] === 2) {\n          HITFX.pillar(ctx, t); // [HITFX]\n          ctx.fillStyle = 'rgba(251, 191, 36, 0.34)';"))
    P.append(('开箱弹窗', "    setOverlay('crateOverlay');\n  }\n\n  function openShopModal() {",
              "    setOverlay('crateOverlay');\n    try { HITFX.crateModal(); } catch (e) {} // [HITFX] 开箱序列帧 + 物品弹出\n  }\n\n  function openShopModal() {"))
    P.append(('升级卡牌', "      grid.appendChild(card);\n    });\n\n    const rerollBtn",
              "      try { HITFX.card(card, idx, ch.tier); } catch (e) {} // [HITFX] 卡背翻面 + 高品质光芒\n      grid.appendChild(card);\n    });\n\n    const rerollBtn"))
    P.append(('新局重置', "    VFX2.reset(); // [VFX2]\n", "    VFX2.reset(); // [VFX2]\n    try { HITFX.reset(); } catch (e) {} // [HITFX]\n"))
    return P


def manifest():
    m = json.loads((SHEETS / 'hitfx_manifest.json').read_text(encoding='utf-8'))
    m.pop('note', None)
    return m


def asset_files():
    fs = sorted(p.name for p in SHEETS.iterdir() if p.suffix in ('.png', '.webp'))
    need = ['hit_sheet', 'pillar_sheet', 'chest_sheet', 'cardback', 'tierrays', 'grass_sheet', 'motes_sheet', 'shadow', 'shafts_sheet', 'wisps_sheet'] + [f'far_s{i}' for i in range(4)] + [f'mid_s{i}' for i in range(4)]
    for n in need:
        for ext in ('webp', 'png'):
            if f'{n}.{ext}' not in fs: die(f'素材缺 {n}.{ext}（先跑 design/godot_hitfx/godot_tools/make_sheets.py）')
    return fs


def build(src_html, params):
    s = src_html
    if MARK in s: die('输入已含 [HITFX]')
    js = SRC_JS.read_text(encoding='utf-8')
    js = rep(js, '__HITFX_MANIFEST__', json.dumps(manifest(), ensure_ascii=False, separators=(',', ':')), '清单占位')
    js = rep(js, '__HITFX_PARAMS__', json.dumps(params, ensure_ascii=False, separators=(',', ':')), '参数占位')
    for name, old, new in patches():
        s = rep(s, old, new.replace('__MODULE__', js), name)
    return s


def syntax_check(html):
    """产物里每段内联 <script> 用 node --check 过一遍（有 node 才查），不过就不写文件。"""
    import re, shutil, subprocess, tempfile
    if not shutil.which('node'): print('（没有 node，跳过语法检查）'); return
    blocks = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', html, re.S)
    for i, b in enumerate(blocks):
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f: f.write(b); fn = f.name
        r = subprocess.run(['node', '--check', fn], capture_output=True, text=True); os.unlink(fn)
        if r.returncode: die(f'第 {i} 段内联 script 语法错误：' + r.stderr[:400])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_merge1'))
    ap.add_argument('--out', default=str(ROOT / 'release_hitfx'))
    ap.add_argument('--params', default=str(PARAMS))
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = pathlib.Path(a.src); h = md5(src / 'index.html')
    if h not in BASES: die(f'输入 index.html md5 {h} 不在 BASES 里（只接受 release_merge1 1513feef）')
    params = json.loads(pathlib.Path(a.params).read_text(encoding='utf-8'))
    out_html = build((src / 'index.html').read_text(encoding='utf-8'), params)
    syntax_check(out_html)
    files = asset_files()
    if a.check_only:
        print(f'check-only ok：{len(patches())} 个锚点各 1 次，产物 index md5 {md5b(out_html.encode("utf-8"))}，素材 {len(files)} 个'); return
    out = pathlib.Path(a.out).resolve()
    if out == src.resolve(): die('--out 不能等于输入')
    if out.name in PROTECT or any(out == (ROOT / p).resolve() for p in PROTECT): die(f'--out 不允许写 {out.name}')
    if out.exists():
        if not (out / BUILD_REC).exists(): die(f'{out} 已存在且不是本脚本产物（没有 {BUILD_REC}），拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(src, out)
    for junk in ('.merge1_build.json',):
        if (out / junk).exists(): (out / junk).unlink()
    (out / 'index.html').write_text(out_html, encoding='utf-8')
    (out / 'vfx_hit').mkdir(exist_ok=True)
    for f in files: shutil.copy2(SHEETS / f, out / 'vfx_hit' / f)
    rec = {'base': {'dir': src.name, 'md5': h}, 'index_md5': md5(out / 'index.html'),
           'script_md5': md5(__file__), 'hitfx_js_md5': md5(SRC_JS), 'params_md5': md5(a.params), 'manifest_md5': md5(SHEETS / 'hitfx_manifest.json'),
           'assets': {f: md5(SHEETS / f) for f in files}, 'params': params}
    (out / BUILD_REC).write_text(json.dumps(rec, ensure_ascii=False, indent=1, sort_keys=True), encoding='utf-8')
    print('ok', out, 'index.html md5', rec['index_md5'], '素材', len(files))


if __name__ == '__main__':
    main()
