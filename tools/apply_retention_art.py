#!/usr/bin/env python3
"""RETART：把角色留存正式美术接进《土豆特工》（design/character_retention/art/DELIVERY.md）。

输入  --base 目录的 index.html（默认 release_sfx1，md5 b58b5e2394224ddd6e0fc089e0337770；也可是 release_sfx2，md5 8c852f157f9717388a1283c0ff1baf1c）。先校验，不符即退出
输出  --out 目录（默认 release_retention_art）：index.html 打补丁；基线目录其余文件（fonts/ audio/ rig/ npc/ splash/ functions/ …）原样复制；
      美术文件从 design/character_retention/art/ 复制：
        rig/heroes/<7 个老角色>/  hat4.webp（+ 机械 hat4_glow.webp、全能/爆破 body_nohat.webp）+ rig.hat4.patch.json
        rig/heroes/shopkeeper|orchard/  rig.json + rig.hat4.patch.json + 全部 @1x 部件 webp
        retention/ui|fx|portraits/  帽子图标、账本、欠字章、果园叶子、树苗 3 阶段、挂果树、土块、收账拖尾、立绘（webp @1x + @2x）
补丁  新代码全在 retention_art_build/tools/src/retart.js / retart.css；每个锚点必须在基线里恰好出现 1 次，否则报错退出。
不写  release_sfx1/ 本身、stack_final/、程序2 的目录（release_roomcap、relay_roomcap、release_save_album、release_panelfit、cf_roomcap、gaps/、release_vfx1）、
      release_merge、site-combined、release_shop*、site-deploy-*。
用法  python3 tools/apply_retention_art.py [--out DIR] [--base DIR]
"""
import argparse, hashlib, json, pathlib, shutil, sys

ROOT = pathlib.Path('/workspace/share/uploaded_game')
ART = ROOT / 'design' / 'character_retention' / 'art'
SRC = ROOT / 'retention_art_build' / 'tools' / 'src'
FONTS_MAN = ROOT / 'uipolish_build' / 'fonts' / 'manifest.json'
KNOWN_BASE = {
    'release_sfx1': 'b58b5e2394224ddd6e0fc089e0337770',
    'release_sfx2': '8c852f157f9717388a1283c0ff1baf1c',
}
MARK = '[RETART]'
FORBID = ['release_sfx1', 'release_sfx2', 'stack_final', 'release_roomcap', 'relay_roomcap', 'release_save_album', 'release_panelfit', 'cf_roomcap', 'gaps',
          'release_vfx1', 'release_merge', 'site-combined', 'release_feel1b', 'release_chars_b1', 'release_hatfit', 'release_uipolish', 'design', 'tools']
FORBID_PREFIX = ['release_shop', 'site-deploy-']
OLD = ['balanced', 'brawler', 'ranger', 'engineer', 'demoman', 'vampire', 'detective']
NEW = ['shopkeeper', 'orchard']

def md5(p): return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()
def die(msg): print('错误：' + msg, file=sys.stderr); sys.exit(1)
def rd(name): return (SRC / name).read_text(encoding='utf-8')

def reps():
    return [
        ('CSS（接在 #shopTitle .sd-fortune 之后）',
         "  #shopTitle .sd-fortune { margin-left: 0; }\n",
         "  #shopTitle .sd-fortune { margin-left: 0; }\n" + rd('retart.css')),
        ('CB1.ART 清空（掌柜/果农有正式骨骼）',
         "    ART: { shopkeeper: 'balanced', orchard: 'balanced' }, // 占位美术：借全能土豆骨骼 + 程序绘制帽子（美术待出）\n",
         "    ART: {}, // [RETART] 掌柜 / 果农已有正式骨骼 rig/heroes/shopkeeper|orchard，不再借全能土豆 + 程序画帽（cb1DrawHat / hfBuild 留着但不再走到）\n"),
        ('REWARD_TXT 4 级文案',
         "4: '帽子外观（美术待出）'",
         "4: '帽子外观'"),
        ('HATS 注释',
         "    // 4 级帽子（JSON v0.2 mastery.rewards.4.hats）：存 mastery.<cid>.hat；正式美术前不在局内绘制\n",
         "    // 4 级帽子（JSON v0.2 mastery.rewards.4.hats）：存 mastery.<cid>.hat；[RETART] 局内按 rig.hat4.patch.json 戴上，mastery.<cid>.hatOff=true 时不戴\n"),
        ('cb1Loadout 带可选字段 h（帽子）',
         "    return { w, t };\n  }\n  function cb1Title(cid)",
         "    return { w, t, h: raHatId(cid) }; // [RETART] h = 戴着的帽子 id（可选，老版本忽略）\n  }\n  function cb1Title(cid)"),
        ('结算揭晓：4 级帽子图标 + 去掉「美术待出」',
         "      const t = (l === 4 && CB1.HATS[E.cid]) ? `帽子「${CB1.HATS[E.cid].name}」（美术待出）` : ",
         "      const t = (l === 4 && CB1.HATS[E.cid]) ? `帽子「${CB1.HATS[E.cid].name}」` : "),
        ('结算揭晓：4 级用帽子图标代替星标',
         'lvUps.push(`<div class="uip-lvup">${uipLvStar(l, true)}',
         'lvUps.push(`<div class="uip-lvup">${raLvIco(E.cid, l)}'),
        ('新函数块（插在「新角色占位美术」注释前）',
         "  // ---------- 新角色占位美术：借骨骼 + 程序绘制帽子 ----------\n",
         rd('retart.js') + "  // ---------- 新角色占位美术：借骨骼 + 程序绘制帽子 ----------\n"),
        ('客机树：快照第 4 位 = 树苗阶段',
         "cb1Grow: a[2] ? 1 : 0 }))",
         "cb1Grow: a[2] ? 1 : 0, raSt: a[3] != null ? a[3] : 0 })) /* [RETART] */"),
        ('画树：树苗 3 阶段 / 果农在场挂果树',
         "if (!drawHandSprite('alien_tree', tr.cb1Grow > 0 ? 38 : 74, ",
         "if (!drawHandSprite(raTreeKey(tr), raTreeSize(tr), "),
        ('客机画别的玩家：带帽子',
         "rigDrawHero(ctx, pl[1], 0, 0, {\n",
         "rigDrawHero(ctx, pl[1], 0, 0, { hat4: raHatSlot(pl[0], pl[1]), // [RETART]\n"),
        ('房主画队友：带帽子',
         "rigDrawHero(ctx, al.charId, 0, 0, {\n",
         "rigDrawHero(ctx, al.charId, 0, 0, { hat4: raHatSlot(al.slot, al.charId), // [RETART]\n"),
        ('HERO_ANCHORS 加掌柜 / 果农（DELIVERY 第 5 节）',
         "    detective: { headTop: [0.09, -0.40], eyes: [0.11, -0.10], eyeW: 0.42, mouth: [0.11, 0.02],  mouthW: 0.15, chest: [0.06, 0.22], torsoW: 0.40, feetL: [-0.11, 0.43], feetR: [0.20, 0.41] }\n  };\n",
         "    detective: { headTop: [0.09, -0.40], eyes: [0.11, -0.10], eyeW: 0.42, mouth: [0.11, 0.02],  mouthW: 0.15, chest: [0.06, 0.22], torsoW: 0.40, feetL: [-0.11, 0.43], feetR: [0.20, 0.41] },\n"
         "    // [RETART] DELIVERY 第 5 节\n"
         "    shopkeeper: { headTop: [0.05, -0.46], eyes: [0.09, -0.14], eyeW: 0.30, mouth: [0.09, -0.07], mouthW: 0.16, chest: [0.04, 0.15], torsoW: 0.42, feetL: [-0.04, 0.44], feetR: [0.15, 0.44] },\n"
         "    orchard:    { headTop: [0.06, -0.49], eyes: [0.06, -0.12], eyeW: 0.27, mouth: [0.06, -0.05], mouthW: 0.14, chest: [0.04, 0.15], torsoW: 0.41, feetL: [-0.05, 0.47], feetR: [0.14, 0.47] }\n  };\n"),
        ('快照 tr：树苗多带阶段（可选第 4 位）',
         "tr: game.trees.map(t => t.cb1Grow > 0 ? [Math.round(t.x), Math.round(t.y), 1] : ",
         "tr: game.trees.map(t => t.cb1Grow > 0 ? [Math.round(t.x), Math.round(t.y), 1, raSapStage(t)] : "),
        ('初始化 raInit',
         "    cb1InitUI(); cb1PatchRig(); cb1MakePortraits();\n",
         "    cb1InitUI(); cb1PatchRig(); cb1MakePortraits(); raInit(); // [RETART]\n"),
    ]

def art_files():
    """(源, 目标相对路径) 列表"""
    out = []
    for cid in OLD + NEW:
        d = ART / 'rig' / 'heroes' / cid
        if not d.is_dir(): die(f'缺美术目录 {d}')
        patch = json.loads((d / 'rig.hat4.patch.json').read_text(encoding='utf-8'))
        names = ['rig.hat4.patch.json']
        if cid in NEW:
            rig = json.loads((d / 'rig.json').read_text(encoding='utf-8'))
            names.append('rig.json')
            names += sorted({p.get('file') or (k + '.webp') for k, p in rig['parts'].items()})
        names += sorted({p.get('file') or (k + '.webp') for k, p in patch.get('parts', {}).items()})
        names += sorted({o['file'] for o in patch.get('equip', {}).get('parts_override', {}).values() if 'file' in o})
        for n in dict.fromkeys(names):
            if not (d / n).is_file(): die(f'缺美术文件 {d / n}')
            out.append((d / n, f'rig/heroes/{cid}/{n}'))
    for sub, pats in (('ui', ['hat4_*.webp', 'ledger*.webp', 'orchard_leaf*.webp']), ('fx', ['*.webp']), ('portraits', ['*.webp'])):
        fs = sorted({f for p in pats for f in (ART / sub).glob(p)})
        if not fs: die(f'美术 {sub}/ 下没有文件')
        for f in fs: out.append((f, f'retention/{sub}/{f.name}'))
    return out

def build(base, out):
    bi = base / 'index.html'
    if not bi.is_file(): die(f'找不到基线 {bi}')
    got = md5(bi)
    try:
        rel_base = base.relative_to(ROOT).as_posix()
    except ValueError:
        rel_base = str(base)
    expect = KNOWN_BASE.get(rel_base)
    if expect and got != expect: die(f'基线 md5 不符：{got} ≠ {expect}（{rel_base}）')
    if not expect: die(f'未登记的基线 {rel_base}（md5 {got}）。请先确认后再加进 KNOWN_BASE')
    s = bi.read_text(encoding='utf-8')
    if MARK in s: die('基线里已有 [RETART] 标记（已打过补丁？）')
    R = reps()
    for name, old, new in R:
        n = s.count(old)
        if n != 1: die(f'锚点「{name}」出现 {n} 次（应为 1）')
    for name, old, new in R: s = s.replace(old, new, 1)
    # 字体：uipolish 字体是子集，新文案的字必须在子集里（否则面板里会掉回系统字体）
    if FONTS_MAN.is_file():
        have = set(json.loads(FONTS_MAN.read_text(encoding='utf-8'))['chars'])
        new_txt = rd('retart.js') + rd('retart.css')
        need = {c for c in new_txt if 0x3000 <= ord(c) <= 0x9FFF or 0xFF00 <= ord(c) <= 0xFFEF}
        miss = sorted(need - have)
        if miss: die('uipolish 字体子集缺字：' + ''.join(miss))
    files = art_files()
    if out.exists():
        oi = out / 'index.html'
        if not (oi.is_file() and MARK in oi.read_text(encoding='utf-8', errors='ignore')): die(f'输出目录 {out} 已存在且不是本脚本生成的，拒绝覆盖')
        shutil.rmtree(out)
    shutil.copytree(base, out, ignore=shutil.ignore_patterns('index.html'))
    (out / 'index.html').write_text(s, encoding='utf-8')
    man = {}
    for src, rel in files:
        dst = out / rel
        if dst.exists(): die(f'美术文件会覆盖基线文件 {rel}')
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        man[rel] = md5(dst)
    (out / 'retention' / 'MANIFEST.json').write_text(json.dumps({'from': str(ART), 'files': man}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'复制美术文件 {len(man)} 个')
    print('输出', out / 'index.html', 'md5', md5(out / 'index.html'))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default='release_retention_art', help='输出目录（相对项目根，默认 release_retention_art）')
    ap.add_argument('--base', default='release_sfx1', help='基线目录（默认 release_sfx1；合并音效用 release_sfx2）')
    a = ap.parse_args()
    base = (ROOT / a.base).resolve(); out = (ROOT / a.out).resolve()
    try: rel = out.relative_to(ROOT)
    except ValueError: die('输出目录必须在项目根目录下')
    top = rel.parts[0] if rel.parts else ''
    if not top or top in FORBID or any(top.startswith(p) for p in FORBID_PREFIX) or out == base: die(f'禁止写入 {rel}')
    build(base, out)

if __name__ == '__main__':
    main()
