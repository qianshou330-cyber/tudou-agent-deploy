#!/usr/bin/env python3
"""ANIMFW4e（只叠在 release_bossanim_live 85088e2b 上；模块源 tools/animfw4e_src/animfw.js，由 animfw4e_build/tools/mk_animfw4e.py 从 animfw4d 模块源 8257c5a9 生成）：
animfw4e 相对 animfw4d（详见 animfw4e_build/README4e.md；游戏其它代码一个字不动，快照字段不变）：
  1. 对局中（playing / paused / levelup / shop）rigDrawHero 不再退回 PotatoGameRig 整身骨骼：清单 / 角色 JSON / 图集没到时用内存里同角色（要戴帽先 hat4）
     任意已加载的 站立 / idle / walk / hit / death 帧，都没有就这一帧不画主角（ANIMFW.draw 返回 true）；只有角色 JSON 或站立 1x 下载失败才退原版；
  2. 清单在路上时 api.on 先为 true（局内主角不画骨骼），清单失败 / 空清单再关；
  3. 对局中选中角色当前造型的站立 / walk 图集（2x 在就只留 2x）和每个角色最后画过的那张不按到期释放；
  4. rAF 停摆（切后台 / 主线程卡死）时 gc 暂停，恢复时所有到期时间顺延停摆时长；
  5. 每 250ms 看门：选角页（含 load 前）选中变了立即重排；已进局立即排选中角色站立 / walk 1x（不等原版骨骼库到；戴帽等 hat4 JSON 时排基础 1x）；
  6. 素材：--assets 复制时不带纯测试文件 anim/index_fallback_test.json 和 anim/placeholder/（正式清单 index.json 不引用它们）。
基线只认 85088e2b（release_bossanim_live），其它 md5 一律拒绝。
以下是 animfw4d 的说明：
ANIMFW4d（只叠在 release_bossanim_live 85088e2b 上；模块源 tools/animfw4d_src/animfw.js，由 animfw4d_build/tools/mk_animfw4d.py 从 animfw4c 模块源 4767f549 生成）：
animfw4d 相对 animfw4c（详见 animfw4d_build/README4d.md；游戏其它代码一个字不动，快照字段不变）：
  1. 任何情况都不中止在飞图集请求（pump / 翻卡 / 点开始 / gc / hat4 切换）；不要的只降优先级、不再新开；
  2. 站立图集（st.stand，否则 st.walk）1x 优先级最高，walk 1x 其次；同一图集的 2x 等 1x 下完才开；
  3. 翻卡换人 1x 立即排，0.15s 只限 2x；上一个角色在下的 2x 不挡新选中的 1x（关键 1x 可多占下载位）；
  4. 戴帽等 hat4 JSON 时先下并 hold 基础站立 1x + walk 1x；hat 站立 1x 插最前；没好先画基础；
  5. 选角页：选中站立 1x 好了以后，其余角色（按卡片显示的造型）的站立图集 1x 预载（pr4）；
  6. 卡片 idle 不等选中 2x，但排在所有关键 1x 之后；7. 局内当前状态 1x 先下完再开 2x，站立 1x 后仍排 walk 1x。
基线只认 85088e2b（release_bossanim_live），其它 md5 一律拒绝。
以下是 animfw4c 的说明：
ANIMFW4c（模块源 tools/animfw4c_src/animfw.js）：
animfw4c 相对 animfw4b 的改动（详见 animfw4c_build/README4c.md；游戏其它代码一个字不动，快照字段不变）：
  D. 当前选中角色（含默认）角色 JSON 一就绪就开始预加载 stand/walk/idle：不等 0.15s，不被 0.25s 节流挡第一次（只有翻卡换人才等 0.15s）；
     戴帽等 hat4 JSON 时先下基础造型的 stand/walk/idle，hat4 JSON 到了再追加 hat4 的；
  E. 2x 没好时同时加载同状态的 1x（1x 优先级最高，先到先画），2x 到了自动切回 2x；1x 和 2x 帧坐标相同（同一帧号），切换不跳帧；
  F. 点开始不取消已在飞的选角页请求（gc 不再取消在飞单位；抢下载位的 abort 只在选角页）；idle（含选中卡片 idle）优先级低于 stand/walk。
以下是 animfw4b 的：animfw3 + 选角页预加载选中角色 + 局内 idle 兜底（模块源 tools/animfw4_src/animfw.js）。
animfw4 相对 animfw3 的改动（详见 animfw4_build/README4.md；游戏其它代码一个字不动，快照字段不变）：
  A. 选角页只为当前选中的角色预加载 idle + stand + walk（戴四件套帽子只预加载 hat4 的），优先级高于别的卡片；hit / death 进局再加载；
  B. 点开始时还没加载完的单位不取消，继续加载；换选中角色时上一个的预加载单位很快释放；
  C. 局内 stand / walk / hit 图集没好但 idle 已在内存 → 先画 idle，不退原版骨骼（尸体 death 除外）。
以下是 animfw3 起就有的改动：
  1. 选角页卡片只加载 idle（戴四件套帽子只加载 hat4 的 idle），切成每帧小位图后立即 close 整张图集；
  2. 局内只加载在场角色（本机 + 联机里别的玩家，凡是正在画的）的 walk/stand/hit/death，结算页才加载 victory / 失败姿势；
     一段时间没被画到的素材自动释放（选角卡 2 秒、局内 10 秒、结算页 3 秒），回到选角页再按需加载；
  3. hat4 变体只在戴上四件套帽子时才加载，戴帽时不加载基础造型；没加载好时回退原版骨骼画法；
  4. 冗余不切：同一张图集里矩形相同的帧（idle / stand 共用）只切一次，网格里没用到的格子不切；
     素材 JSON 有 trim 提示（本脚本离线算好写入，每帧不透明包围盒 +1px）时只切不透明部分，全透明帧不切。
用法:
  python3 tools/apply_animfw4e.py --base release_bossanim_live --out release_animfw4e --assets release_charanim2/anim   # 只接受这一个基线（85088e2b）一步叠加 + 9 角色素材
基线要求（按内容判定 + md5；其它基线一律拒绝，没有 --allow-unknown-base）:
  - index.html md5 必须是 85088e2b0e0934d459bcfe6e2ad58a65（release_bossanim_live）。其它 md5（包括 a219a18f、464a6ee2、e433dd2f、7c35cf8a、1513feef、201239f5）一律拒绝；
  - 另须内容检查通过：index.html 里恰好有 1 段 ANIMFW 旧模块原文：v3（tools/animfw3_src/animfw.js，md5 8e3fa34c…）、v2（tools/animfw2_src/animfw.js，md5 2b1ed415…）或 v1（tools/animfw_src/animfw.js，md5 d52adf35…），
    其后紧跟 `  const HERO_ANCHORS = {`（恰好 1 次），且 rigDrawHero 里的 hook `if (ANIMFW.on && ANIMFW.draw(ctx, charId, x, y, st, opt)) return true;` 恰好 1 次。
素材步骤（out/anim/index.json 里列出的角色 JSON 及其 variants）:
  - 每个用网格（grid）的状态，按 1x / 2x 图集算每帧不透明包围盒，写入 states.X.trim = {"1":[x,y,w,h,…],"2":[…]}（已有 trim 的不动）；需要 Pillow，没有就跳过（运行时照常工作，只是不去透明边）。
--assets 复制时跳过 index_fallback_test.json 与 placeholder/（仅测试用）；--out 已存在时拒绝；--help 不构建；任何锚点不是恰好 1 次就报错退出，不写任何文件。"""
import argparse, hashlib, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.join(HERE, 'animfw_src', 'animfw.js')
V2 = os.path.join(HERE, 'animfw2_src', 'animfw.js')
V3 = os.path.join(HERE, 'animfw3_src', 'animfw.js')
V4 = os.path.join(HERE, 'animfw4e_src', 'animfw.js')
V1_MD5 = 'd52adf356e57458930e6b6ab42dae49f'
V2_MD5 = '2b1ed415312ea0a8a8cff37c591bb0b9'
V3_MD5 = '8e3fa34cab05890bf4e330028e4a78c8'
V4_MD5 = '2e269f4ef0c31b7ac6728939bf9e7aad'
KNOWN = {'85088e2b0e0934d459bcfe6e2ad58a65': 'release_bossanim_live（线上基线 20261202-201933 = gfx2hitfx + bossanim，animfw v1，空清单）'}   # [4e] 只认这一个
A1 = "  const HERO_ANCHORS = {\n"
HOOK = "    if (ANIMFW.on && ANIMFW.draw(ctx, charId, x, y, st, opt)) return true;"

def md5b(b): return hashlib.md5(b).hexdigest()

def grid_rects(s, W1, H1):
    g = s.get('grid'); n = lambda v, d=0: (float(v) if isinstance(v, (int, float)) else d)
    if not isinstance(g, dict): return None
    cols, rows, fw, fh = n(g.get('cols')), n(g.get('rows')), n(g.get('frameW')), n(g.get('frameH'))
    mg, sp = n(g.get('margin')), n(g.get('spacing'))
    if not fw and cols: fw = (W1 - 2 * mg + sp) // cols - sp
    if not fh and rows: fh = (H1 - 2 * mg + sp) // rows - sp
    if not cols and fw: cols = max(1, (W1 - 2 * mg + sp) // (fw + sp))
    if not (fw > 0 and fh > 0 and cols > 0): return None
    cols = int(cols)
    start = n(s.get('start')) if s.get('start') is not None else n(s.get('row')) * cols
    count = n(s.get('count')) if s.get('count') is not None else ((cols * rows - start) if rows else cols)
    out = []
    for i in range(int(count)):
        k = int(start) + i; c, r = k % cols, k // cols
        out.append((mg + c * (fw + sp), mg + r * (fh + sp), fw, fh))
    return out

def trim_json(path, Image):
    """给一个角色 JSON 的网格状态加 trim；返回 (加了几个状态, 跳过原因列表)"""
    t = open(path, encoding='utf-8').read(); d = json.loads(t); trail = t.endswith('\n')
    base = os.path.dirname(path); added = 0; skipped = []; ph = {}
    for name, s in (d.get('states') or {}).items():
        if not isinstance(s, dict) or 'trim' in s: continue
        a = s.get('atlas') if s.get('atlas') is not None else d.get('atlas')
        if isinstance(a, str): a = {'1x': a}
        if not isinstance(a, dict) or not a.get('1x'): skipped.append(name + ':atlas'); continue
        tr = {}
        for res, key in ((1, '1x'), (2, '2x')):
            fn = a.get(key)
            if not fn: continue
            p = os.path.join(base, fn)
            if not os.path.isfile(p): skipped.append(f'{name}:{key} missing'); tr = None; break
            im = Image.open(p).convert('RGBA'); W, H = im.size
            rects = grid_rects(s, W / res, H / res)
            if rects is None: skipped.append(name + ':no grid'); tr = None; break
            A = im.getchannel('A'); arr = []
            for (x, y, w, h) in rects:
                fx, fy, fw, fh = round(x * res), round(y * res), round(w * res), round(h * res)
                bb = A.crop((fx, fy, fx + fw, fy + fh)).getbbox()
                if not bb: arr += [0, 0, 0, 0]; continue
                x0, y0 = max(0, bb[0] - 1), max(0, bb[1] - 1); x1, y1 = min(fw, bb[2] + 1), min(fh, bb[3] + 1)
                arr += [x0, y0, x1 - x0, y1 - y0]
            tr[str(res)] = arr
        if tr:
            k = f'@@TRIM{len(ph)}@@'; ph[k] = tr; s['trim'] = k; added += 1
    if added:
        txt = json.dumps(d, indent=1, ensure_ascii=False)
        for k, v in ph.items(): txt = txt.replace(json.dumps(k), json.dumps(v, separators=(',', ':')), 1)
        open(path, 'w', encoding='utf-8').write(txt + ('\n' if trail else ''))
    return added, skipped

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True, help='基线目录（内含 index.html）')
    ap.add_argument('--out', required=True, help='产物目录（必须不存在）')
    ap.add_argument('--assets', help='可选：用这个 anim 目录（含 index.json）整体替换产物里的 anim/，例如 release_charanim2/anim')
    a = ap.parse_args()
    src_p = os.path.join(a.base, 'index.html')
    if not os.path.isfile(src_p): sys.exit(f'找不到 {src_p}')
    if os.path.exists(a.out): sys.exit(f'{a.out} 已存在，不覆盖')
    if a.assets and not os.path.isfile(os.path.join(a.assets, 'index.json')): sys.exit(f'{a.assets}/index.json 不存在')
    for p, m in ((V1, V1_MD5), (V2, V2_MD5), (V3, V3_MD5)):
        if not os.path.isfile(p) or md5b(open(p, 'rb').read()) != m: sys.exit(f'{p} 不存在或 md5 不是 {m}（旧模块原文被改过），停止')
    v4b = open(V4, 'rb').read()
    if md5b(v4b) != V4_MD5: sys.exit(f'{V4} md5 {md5b(v4b)} ≠ {V4_MD5}，停止')
    raw = open(src_p, 'rb').read(); m = md5b(raw)
    print(f'基线 {src_p} md5 {m}：{KNOWN.get(m, "不在白名单")}')
    if m not in KNOWN: sys.exit('基线 md5 不是 85088e2b（release_bossanim_live），4e 只接受这个基线，停止')
    html = raw.decode('utf-8'); v1 = open(V1, encoding='utf-8').read(); v2 = open(V2, encoding='utf-8').read(); v3 = open(V3, encoding='utf-8').read(); v4 = v4b.decode('utf-8')
    n1, n2, n3, n4 = html.count(v1), html.count(v2), html.count(v3), html.count(v4)
    if n4: sys.exit('基线里已经是 animfw4 模块，停止')
    if n1 + n2 + n3 != 1: sys.exit(f'ANIMFW 旧模块原文应恰好出现 1 次（v1 {n1} 次，v2 {n2} 次，v3 {n3} 次），停止')
    old, oldn = (v3, 'v3') if n3 else ((v2, 'v2') if n2 else (v1, 'v1'))
    for name, anc, want in (('A1 HERO_ANCHORS', A1, 1), ('hook', HOOK, 1), ('旧模块+A1', old + A1, 1), ('const ANIMFW =', 'const ANIMFW =', 1)):
        c = html.count(anc)
        if c != want: sys.exit(f'锚点 {name} 出现 {c} 次（应为 {want}），停止')
    new_html = html.replace(old + A1, v4 + A1, 1)
    assert new_html.count(v4) == 1 and new_html.count(v1) == 0 and new_html.count(v2) == 0 and new_html.count(v3) == 0
    # ---- 写产物 ----
    shutil.copytree(a.base, a.out, symlinks=True)
    open(os.path.join(a.out, 'index.html'), 'w', encoding='utf-8', newline='').write(new_html)
    print(f'模块替换：{oldn} → v4e（{V4_MD5}）')
    anim = os.path.join(a.out, 'anim')
    if a.assets:
        if os.path.exists(anim): shutil.rmtree(anim)
        shutil.copytree(a.assets, anim, symlinks=False, ignore=lambda d, names: [n for n in names if os.path.abspath(d) == os.path.abspath(a.assets) and n in ('index_fallback_test.json', 'placeholder')])   # [4e] 不带纯测试素材
        print(f'素材：anim/ 换成 {a.assets} 的副本')
    man = os.path.join(anim, 'index.json')
    try: Image = __import__('PIL.Image', fromlist=['Image'])
    except Exception: Image = None; print('警告：没有 Pillow，跳过 trim 提示（运行时照常工作，只是不去透明边）')
    if Image and os.path.isfile(man):
        j = json.load(open(man, encoding='utf-8')); paths = []
        for cid, e in ((j.get('chars') or {}).items()):
            if isinstance(e, dict) and isinstance(e.get('json'), str): paths.append(e['json'])
            for vp in ((e or {}).get('variants') or {}).values():
                if isinstance(vp, str): paths.append(vp)
        tot = 0
        for rel in paths:
            p = os.path.normpath(os.path.join(anim, rel))
            if not p.startswith(os.path.normpath(anim) + os.sep) or not os.path.isfile(p): print(f'  跳过 {rel}（不存在）'); continue
            n, sk = trim_json(p, Image); tot += n
            print(f'  trim {rel}: +{n} 个状态' + (f'；跳过 {sk}' if sk else ''))
        print(f'trim 提示：共 {tot} 个状态，{len(paths)} 个 JSON')
    print('index.html md5', md5b(open(os.path.join(a.out, 'index.html'), 'rb').read()))
    if os.path.isfile(man): print('anim/index.json md5', md5b(open(man, 'rb').read()))

if __name__ == '__main__':
    main()
