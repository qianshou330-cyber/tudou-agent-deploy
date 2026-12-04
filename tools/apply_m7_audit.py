#!/usr/bin/env python3
"""[M7_AUDIT] 自查 P1 专项补丁（基线：release_m6_hf1）：
- P1-1：每日挑战本地算分与服务端一致（含难度倍率 + 上报 mutId 白名单查表）
- P1-2：每日挑战局仅进每日榜，不污染城市周榜（lbCollectRun 排除 _m6Daily）
- P1-3：双随机数流（玩法确定性流 gRnd/gRand/gRandInt 与表现层原生 Math.random 隔离，不同帧率不影响每日挑战局）
- P1-6：首屏瘦身——将 index.html 内嵌 ≥5KB base64 字体与手绘 WebP 外置为带哈希可缓存静态文件（assets_ext/ 与 fonts/）
开关：?noaudit=1 关闭 P1-1/P1-2/P1-3 行为改动。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, base64, gzip, hashlib, pathlib, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASES = {
    'bb424439ce578ab8b244b2001f519e21': 'release_m6_hf1（release_m6 + HOTFIX1）',
}
MARK = '[M7_AUDIT]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_m6_hf1）')
ap.add_argument('--out', default='release_m7_audit', help='产物目录（必须不存在）')
ap.add_argument('--no-extract', action='store_true', help='跳过 base64 外置（仅调试用）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [M7_AUDIT]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

anchors = [
    # 1. P1-3: RNG6 双随机数流——保持原生 Math.random 供粒子/特效，新增 RNG6.next() 供玩法确定性流
    ('AUD-01 RNG6 改为双随机数流并导出 __m7Audit',
     """    const RNG6 = {
      get active() { return rngActive; },
      get seed() { return rngSeed; },
      enable(seed) {
        if (!on) return;
        rngSeed = (seed >>> 0) || 1;
        rngState = rngSeed;
        rngActive = true;
        Math.random = mulberry32Next;
      },
      disable() {
        rngActive = false;
        Math.random = _origRand;
      }
    };""",
     """    const auditOn = !/(?:^|[?&])noaudit=1(?:&|$)/.test(location.search || ''); /* [M7_AUDIT] */
    const RNG6 = {
      get active() { return rngActive; },
      get seed() { return rngSeed; },
      get dualStream() { return auditOn; },
      next() { return rngActive ? mulberry32Next() : _origRand(); },
      enable(seed) {
        if (!on) return;
        rngSeed = (seed >>> 0) || 1;
        rngState = rngSeed;
        rngActive = true;
        if (!auditOn) Math.random = mulberry32Next;
      },
      disable() {
        rngActive = false;
        Math.random = _origRand;
      }
    };
    window.__m7Rand = () => RNG6.next();
    window.__m7Audit = { on: auditOn, dualStream: auditOn };"""),

    # 2. P1-1: submitDailyRun 发送 mutId 且本地算分与服务端对齐（含难度倍率 + mut.mult）
    ('AUD-02 submitDailyRun 本地算分对齐并上报 mutId',
     """      const score = Math.round((wave * 1000 + kills * 10 + (victory ? 5000 : 0)) * (spec.mut.mult || 1));""",
     """      const _dm = (auditOn ? ([1, 1.2, 1.45][spec.diff] || 1) : 1);
      const score = Math.round((wave * 1000 + kills * 10 + (victory ? 5000 : 0)) * _dm * (spec.mut.mult || 1)); /* [M7_AUDIT] P1-1 */"""),

    ('AUD-03 submitDailyRun payload 补充 mutId',
     """        diff: spec.diff,
        charId: spec.charId,
        cleared20: !!victory
      };""",
     """        diff: spec.diff,
        charId: spec.charId,
        mutId: (spec.mut && spec.mut.id) || '', /* [M7_AUDIT] P1-1 */
        cleared20: !!victory
      };"""),

    # 3. P1-2: lbCollectRun 排除每日挑战局（每日局只进每日榜，不污染周榜）
    ('AUD-04 lbCollectRun 排除 _m6Daily 每日挑战局',
     """  function lbCollectRun(victory) {
    try {
      if (!game || net.mode === 'client') return null;""",
     """  function lbCollectRun(victory) {
    try {
      if (!game || net.mode === 'client') return null;
      if (game._m6Daily && (!window.__m7Audit || window.__m7Audit.on)) return null; /* [M7_AUDIT] P1-2 */"""),

    ('AUD-04b 暴露 lbCollectRun 调试引用供 P1-2 复测',
     "  function tutHostAnyoneNeeds() {",
     "  try { if (window.__m7Audit) window.__m7Audit.collectWeekly = lbCollectRun; } catch (e) {} /* [M7_AUDIT] */\n  function tutHostAnyoneNeeds() {"),

    # 4. P1-3: 声明玩法专用确定性随机函数 gRnd / gRand / gRandInt
    ('AUD-05 新增玩法确定性随机助手 gRnd/gRand/gRandInt',
     """  function rand(min, max) { return min + Math.random() * (max - min); }
  function randInt(min, max) { return Math.floor(rand(min, max + 1)); }""",
     """  function rand(min, max) { return min + Math.random() * (max - min); }
  function randInt(min, max) { return Math.floor(rand(min, max + 1)); }
  function gRnd() { return (window.__m7Rand ? window.__m7Rand() : Math.random()); } /* [M7_AUDIT] P1-3 */
  function gRand(min, max) { return min + gRnd() * (max - min); }
  function gRandInt(min, max) { return Math.floor(gRand(min, max + 1)); }"""),

    # 5. P1-3: 核心玩法随机接入 gRnd / gRand / gRandInt
    ('AUD-06 商店品级抽取使用 gRnd',
     "  function sdRollTier(src, w, L) { const ge = sdTierGe(src, w, L), r = Math.random(); for (let k = ge.length - 2; k >= 2; k--) if (r < ge[k]) return k; return 1; }",
     "  function sdRollTier(src, w, L) { const ge = sdTierGe(src, w, L), r = gRnd(); for (let k = ge.length - 2; k >= 2; k--) if (r < ge[k]) return k; return 1; } /* [M7_AUDIT] */"),

    ('AUD-07 商店武器族抽取使用 gRnd',
     "    let r = Math.random() * tot, last = null;\n    for (let i = 0; i < keys.length; i++) { if (wts[i] <= 0) continue; last = keys[i]; r -= wts[i]; if (r < 0) return keys[i]; }",
     "    let r = gRnd() * tot, last = null; /* [M7_AUDIT] */\n    for (let i = 0; i < keys.length; i++) { if (wts[i] <= 0) continue; last = keys[i]; r -= wts[i]; if (r < 0) return keys[i]; }"),

    ('AUD-08 商店道具抽取使用 gRandInt',
     "    for (let tier = sdRollTier('item', w, L); tier >= 1; tier--) {\n      const pool = ITEMS.filter(it => it.tier === tier && sdItemAllowed(it, items));\n      if (pool.length) return pool[randInt(0, pool.length - 1)];",
     "    for (let tier = sdRollTier('item', w, L); tier >= 1; tier--) {\n      const pool = ITEMS.filter(it => it.tier === tier && sdItemAllowed(it, items));\n      if (pool.length) return pool[gRandInt(0, pool.length - 1)]; /* [M7_AUDIT] */"),

    ('AUD-09 商店武器/道具分支使用 gRnd',
     "    const isWeapon = Math.random() < (game.weapons.length < 6 ? 0.62 : 0.42);",
     "    const isWeapon = gRnd() < (game.weapons.length < 6 ? 0.62 : 0.42); /* [M7_AUDIT] */"),

    ('AUD-10 升级三选一抽取使用 gRandInt',
     "    for (let i = 0; i < 4; i++) {\n      const idx = randInt(0, pool.length - 1);",
     "    for (let i = 0; i < 4; i++) {\n      const idx = gRandInt(0, pool.length - 1); /* [M7_AUDIT] */"),

    ('AUD-11 波次树位置与事件使用 gRand/gRandInt',
     """      game.waveEvent = evs[randInt(0, evs.length - 1)];
    }
    const treeCount = cb1TreeCount((game.waveEvent && game.waveEvent.id === 'trees') ? 13 : 6); // [CHARS_B1] 果农：至少 10 棵
    game.trees = [];
    for (let i = 0; i < treeCount; i++) {
      let tx, ty;
      for (let tries = 0; tries < 10; tries++) {
        tx = rand(-HALF_ARENA + 120, HALF_ARENA - 120);
        ty = rand(-HALF_ARENA + 120, HALF_ARENA - 120);""",
     """      game.waveEvent = evs[gRandInt(0, evs.length - 1)]; /* [M7_AUDIT] */
    }
    const treeCount = cb1TreeCount((game.waveEvent && game.waveEvent.id === 'trees') ? 13 : 6); // [CHARS_B1] 果农：至少 10 棵
    game.trees = [];
    for (let i = 0; i < treeCount; i++) {
      let tx, ty;
      for (let tries = 0; tries < 10; tries++) {
        tx = gRand(-HALF_ARENA + 120, HALF_ARENA - 120);
        ty = gRand(-HALF_ARENA + 120, HALF_ARENA - 120);"""),

    ('AUD-12 queueSpawn 与 pickWaveMonster 与 spawnEnemyPack 使用 gRand/gRnd',
     """      for (let tries = 0; tries < 10; tries++) {
        x = rand(-HALF_ARENA + 70, HALF_ARENA - 70);
        y = rand(-HALF_ARENA + 70, HALF_ARENA - 70);""",
     """      for (let tries = 0; tries < 10; tries++) {
        x = gRand(-HALF_ARENA + 70, HALF_ARENA - 70); /* [M7_AUDIT] */
        y = gRand(-HALF_ARENA + 70, HALF_ARENA - 70);"""),

    ('AUD-13 pickWaveMonster 权重抽取使用 gRnd',
     """    const total = roster.reduce((s, x) => s + x[1], 0);
    let r = Math.random() * total;
    for (const [kind, weight] of roster) {""",
     """    const total = roster.reduce((s, x) => s + x[1], 0);
    let r = gRnd() * total; /* [M7_AUDIT] */
    for (const [kind, weight] of roster) {"""),

    ('AUD-14 spawnEnemyPack 伴生幼蝗使用 gRnd',
     "      if (kind === 'swarmer' && Math.random() < 0.55) queueSpawn('swarmer');",
     "      if (kind === 'swarmer' && gRnd() < 0.55) queueSpawn('swarmer'); /* [M7_AUDIT] */"),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

shutil.copytree(base, out)

# P1-6: 提取 ≥5KB base64 字体与 HAND_DRAWN_URLS WebP 外置为可缓存静态文件
ext_count = 0
saved_bytes = 0
if not a.no_extract:
    ext_dir = out / 'assets_ext'
    ext_dir.mkdir(exist_ok=True)
    fonts_dir = out / 'fonts'
    fonts_dir.mkdir(exist_ok=True)

    # 1) PotatoSans base64 woff -> fonts/potato-sans_<h8>.woff
    m_font = re.search(r'url\("data:font/woff;base64,([A-Za-z0-9+/=]{5000,})"\)', html)
    if m_font:
        fbytes = base64.b64decode(m_font.group(1))
        fh = hashlib.md5(fbytes).hexdigest()[:8]
        fname = f'fonts/potato-sans_{fh}.woff'
        (out / fname).write_bytes(fbytes)
        html = html[:m_font.start()] + f'url("{fname}")' + html[m_font.end():]
        ext_count += 1
        saved_bytes += len(m_font.group(0))

    # 2) HAND_DRAWN_URLS 内的 data:image/webp;base64,... -> assets_ext/<key>_<h8>.webp
    def repl_img(m):
        global ext_count, saved_bytes
        key, b64 = m.group(1), m.group(2)
        if len(b64) < 5000:
            return m.group(0)
        ibytes = base64.b64decode(b64)
        ih = hashlib.md5(ibytes).hexdigest()[:8]
        rel = f'assets_ext/{key}_{ih}.webp'
        (out / rel).write_bytes(ibytes)
        ext_count += 1
        saved_bytes += len(b64)
        return f'{key}: "{rel}"'

    html = re.sub(r'\b([a-zA-Z0-9_]+):\s*"data:image/webp;base64,([A-Za-z0-9+/=]+)"', repl_img, html)

(out / 'index.html').write_text(html, encoding='utf-8')
out_bytes = (out / 'index.html').read_bytes()
out_md5 = hashlib.md5(out_bytes).hexdigest()
gz_old = len(gzip.compress(raw, compresslevel=6))
gz_new = len(gzip.compress(out_bytes, compresslevel=6))
print(f'[apply_m7_audit] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 外置资源 {ext_count} 个')
print(f'  index.html: {len(raw)//1024} KB -> {len(out_bytes)//1024} KB | gzip: {gz_old//1024} KB -> {gz_new//1024} KB ({(1-gz_new/gz_old)*100:.1f}% reduction)')
