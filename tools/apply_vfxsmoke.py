#!/usr/bin/env python3
"""[VFXSEQ] 把美术 16 帧手绘枪口烟（design/vfx_smoke/）接进 vfx1 烟雾系统，打在线上 release_lbsrv（a46b282b，已含 [VFX1]）上。

做法：在 [VFX1] 模块里插入通用序列帧播放器（tools/vfxsmoke_src/seq.js），精确替换 9 处，全部在 VFX1 模块内部
（不碰 tutlb 的 8 处锚点、排行榜后台代码、快照/协议）。素材复制到 <out>/vfx_smoke/：
  sheets_smokeonly/smokeonly_{std,shotgun}_sheet(.png/.webp, @2x)  —— 牵手定方案 B（只有烟，保留原 muzzle_star）
  sheets/smoke_rocket_sheet(.png/.webp, @2x)                       —— 火箭没有 B 版，用 A
其余目录（audio、fonts、rig…）原样从 --src 复制。

用法  python3 tools/apply_vfxsmoke.py [--src DIR] [--out DIR] [--check-only]
      默认 --src release_lbsrv  --out release_vfxsmoke；--help 不构建。
      输入 index.html 的 md5 必须在 BASES 里；含 [VFXSEQ] 的输入拒绝；任一锚点不是恰好 1 次就报错退出。
      --out 只允许 release_vfxsmoke*、/tmp/ 下、gaps/vfx_smoke/ 下。
"""
import argparse, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
MARK = '[VFXSEQ]'
SEQ_JS = ROOT / 'tools' / 'vfxsmoke_src' / 'seq.js'
ART = ROOT / 'design' / 'vfx_smoke'
BASES = {'a46b282bd57f8d2056f9d09be1644e71': 'lbsrv'}
ASSETS = [('sheets_smokeonly', f'smokeonly_{s}_sheet{r}.{x}') for s in ('std', 'shotgun') for r in ('', '@2x') for x in ('webp', 'png')] + \
         [('sheets', f'smoke_rocket_sheet{r}.{x}') for r in ('', '@2x') for x in ('webp', 'png')]

def md5b(b): return hashlib.md5(b).hexdigest()
def die(m): print('错误：' + m, file=sys.stderr); sys.exit(1)

A_INS = "    const SHELL_DIM = { smg: [7, 3], pistol: [8.5, 3.4], shotgun: [10, 4.6] };\n"
EDITS = [
    ('播放器插入点（SHELL_DIM 之后）', A_INS, None),
    ('spawnSmoke 先试序列帧',
     "    function spawnSmoke(id, mx, my, ang, wx, wy) {\n      const cfg = W[id];\n",
     "    function spawnSmoke(id, mx, my, ang, wx, wy, gap) {\n      if (SEQ.spawn(id, mx, my, ang, wx, wy, gap)) return; // [VFXSEQ] 序列帧烟；没载好/低档不载/失败 → 下面的程序烟\n      const cfg = W[id];\n"),
    ('fire 传限流记录',
     "if (now - gap.s >= cfg.smokeGap) { gap.s = now; spawnSmoke(id, mx, my, ang, wx, wy); }",
     "if (now - gap.s >= cfg.smokeGap) { gap.s = now; spawnSmoke(id, mx, my, ang, wx, wy, gap); }"),
    ('update 懒加载扫描',
     "      update(dt) {\n        if (!api.on) return;\n        now += dt;\n",
     "      update(dt) {\n        if (!api.on) return;\n        now += dt;\n        SEQ.tick(dt); // [VFXSEQ] 按当前装备懒加载\n"),
    ('update 序列帧不移动',
     "          s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= kd; s.vy = s.vy * kd - 14 * dt;\n",
     "          if (s.kind === 'seq') continue; // [VFXSEQ] 位移已画在帧里，不再漂\n          s.x += s.vx * dt; s.y += s.vy * dt; s.vx *= kd; s.vy = s.vy * kd - 14 * dt;\n"),
    ('drawAir 画序列帧',
     "          const s = sm[i];\n          if (!camOK(s.x, s.y, 40)) continue;\n",
     "          const s = sm[i];\n          if (s.kind === 'seq') { if (camOK(s.x, s.y, 160)) SEQ.draw(c, s, BM); continue; } // [VFXSEQ]\n          if (!camOK(s.x, s.y, 40)) continue;\n"),
    ('setQuality 联动',
     "      setQuality(q) { return api.setCaps(PRESETS[q] || PRESETS.high); },\n",
     "      setQuality(q) { SEQ.setQ(q); return api.setCaps(PRESETS[q] || PRESETS.high); }, // [VFXSEQ] 低档：序列帧用 @1x（可设为不加载）\n"),
    ('客机扫描快照装备',
     "        if (!api.on || !data || net.mode !== 'client') return;\n        const rows = data.p || [];\n",
     "        if (!api.on || !data || net.mode !== 'client') return;\n        const rows = data.p || [];\n        SEQ.scanRows(rows); // [VFXSEQ] 客机：按快照里各玩家装备懒加载\n"),
    ('api 暴露 seq',
     "      W, st, SMOKE_MAX, SHELL_MAX, SHELL_FADE_SLOTS, CAPS, PRESETS, REVOLVER_CYL,\n",
     "      W, st, SMOKE_MAX, SHELL_MAX, SHELL_FADE_SLOTS, CAPS, PRESETS, REVOLVER_CYL,\n      seq: SEQ.api, // [VFXSEQ]\n"),
    ('启动时读高/低档',
     "    try { window.__vfx1 = api; } catch (e) {}\n",
     "    try { const q = new URLSearchParams(location.search).get('vfxq') || localStorage.getItem('tudou_vfx_quality_v1'); if (q === 'low') api.setQuality('low'); } catch (e) {} // [VFXSEQ] 与设置里「特效：高/低」同一个键\n    try { window.__vfx1 = api; } catch (e) {}\n"),
]

BB_FILES = [('sheets_smokeonly', 'smokeonly_std_sheet'), ('sheets_smokeonly', 'smokeonly_shotgun_sheet'), ('sheets', 'smoke_rocket_sheet')]

def bboxes():
    """从打包的 @1x png 算每帧 alpha 包围盒（4×4，256 px 一帧），外扩 2px（@2x 由 @1x 缩小得来，边缘半像素也包进去）。"""
    from PIL import Image
    out = {}
    for d, f in BB_FILES:
        a = Image.open(ART / d / (f + '.png')).convert('RGBA').split()[-1]
        if a.size != (1024, 1024): die(f'{f}.png 尺寸 {a.size}，应为 1024×1024')
        L = []
        for n in range(16):
            x0, y0 = (n % 4) * 256, (n // 4) * 256
            bb = a.crop((x0, y0, x0 + 256, y0 + 256)).getbbox()
            if not bb: L.append([0, 0, 0, 0]); continue
            l, t, r, b = max(0, bb[0] - 2), max(0, bb[1] - 2), min(256, bb[2] + 2), min(256, bb[3] + 2)
            L.append([l, t, r - l, b - t])
        out[f] = L
    return json.dumps(out, separators=(',', ':'))

def build(src_html):
    s = src_html
    if MARK in s: die('输入已含 [VFXSEQ]（已打过补丁），拒绝')
    if '[VFX1]' not in s: die('输入不含 [VFX1]，序列帧烟要打在含 vfx1 的版本上')
    a = s.index('  // ===== [VFX1] 枪口冒烟'); b = s.index('  // ===== [FEEL1]', a)
    for name, old, new in EDITS:
        n = s.count(old); m = s[a:b].count(old)
        if n != 1 or m != 1: die(f'锚点「{name}」全文 {n} 次 / VFX1 模块内 {m} 次（要求都恰好 1 次）')
    for name, old, new in EDITS:
        if new is None:
            js = SEQ_JS.read_text(encoding='utf-8')
            if js.count('__VFXSEQ_BB__') != 1: die('seq.js 里 __VFXSEQ_BB__ 占位不是 1 处')
            new = old + js.replace('__VFXSEQ_BB__', bboxes())
        s = s.replace(old, new, 1)
    return s

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_lbsrv'))
    ap.add_argument('--out', default=str(ROOT / 'release_vfxsmoke'))
    ap.add_argument('--check-only', action='store_true')
    a = ap.parse_args()
    src = pathlib.Path(a.src); out = pathlib.Path(a.out).resolve()
    raw = (src / 'index.html').read_bytes(); h = md5b(raw)
    if MARK.encode() in raw: die('输入已含 [VFXSEQ]（已打过补丁），拒绝')
    if h not in BASES: die(f'输入 md5 {h} 不在 BASES（只认 {list(BASES)}）')
    for d, f in ASSETS:
        if not (ART / d / f).is_file(): die(f'缺素材 {d}/{f}')
    html = build(raw.decode('utf-8'))
    if a.check_only:
        print(f'[apply_vfxsmoke] 检查通过：基线 {BASES[h]} {h}，{len(EDITS)} 处锚点各命中 1 次'); return
    so = str(out)
    if not (out.name.startswith('release_vfxsmoke') and out.parent == ROOT) and not so.startswith('/tmp/') and not so.startswith(str(ROOT / 'gaps' / 'vfx_smoke') + '/'):
        die('--out 只允许 release_vfxsmoke*、/tmp/ 下或 gaps/vfx_smoke/ 下')
    if out.resolve() == src.resolve(): die('--out 不能等于 --src')
    if out.exists(): shutil.rmtree(out)
    shutil.copytree(src, out)
    (out / 'index.html').write_text(html, encoding='utf-8')
    (out / 'vfx_smoke').mkdir()
    for d, f in ASSETS: shutil.copy2(ART / d / f, out / 'vfx_smoke' / f)
    print(f'[apply_vfxsmoke] 基线 {BASES[h]} {h} → {out}/index.html {md5b((out / "index.html").read_bytes())}，素材 {len(ASSETS)} 个')

if __name__ == '__main__':
    main()
