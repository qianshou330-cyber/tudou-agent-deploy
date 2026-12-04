#!/usr/bin/env python3
"""[PIXI1] M3 渐进式 PixiJS v8 WebGL 双层画布 + 统一视野镜头（D14）+ 可读性降噪（G1/G2）补丁。

输入：release_perf2（index.html md5 必须在 BASES 白名单里）。
输出：新目录（默认 release_pixi1），拷贝全部静态资源 + vendor/ + atlas/，补丁 index.html 与 anim_upgrade/anim-upgrade.js。
开关：?pixi1=0 全关；?gl=1 启用 PixiJS WebGL（D23 默认关闭）；?cam1=0 经典 1:1 视野；?read1=0 关可读性降噪。
规则：基线 md5 白名单；每个锚点恰好命中 1 次；输入已含 [PIXI1] 拒绝；--out 已存在拒绝；--help 不构建。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / 'tools' / 'pixi1_src' / 'pixi1_core.js'
SRC_MD5 = 'e4bdb51e2581b69c0235547332bc1dab'
PIXI_JS = ROOT / 'vendor' / 'pixi-8.23.0.min.js'
PIXI_LIC = ROOT / 'vendor' / 'LICENSE-pixi.txt'
PIXI_SHA256 = 'a2c8ff6d25df3c712e87c7e4a2ddd9e2e2387e2fba01ee9f26d935ed183c0a3b'
ATLAS_DIR = ROOT / 'atlas'
BASES = {'e5450a4832c860a7a08537422aa6bdd7': 'release_perf2（M2 桌面 60fps 增强候选）'}
MARK = '[PIXI1]'

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_perf2，md5 e5450a48…）')
ap.add_argument('--out', default='release_pixi1', help='产物目录（必须不存在）')
a = ap.parse_args()
P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [PIXI1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')
src_md5 = hashlib.md5(SRC.read_bytes()).hexdigest()
if src_md5 != SRC_MD5:
    sys.exit(f'拒绝：pixi1_core.js md5 {src_md5} ≠ {SRC_MD5}')
pixi_sha = hashlib.sha256(PIXI_JS.read_bytes()).hexdigest()
if pixi_sha != PIXI_SHA256:
    sys.exit(f'拒绝：pixi-8.23.0.min.js sha256 {pixi_sha} ≠ {PIXI_SHA256}')
for req in ['m3_world.json', 'm3_world_0.webp', 'm3_world_0.png']:
    if not (ATLAS_DIR / req).is_file():
        sys.exit(f'拒绝：缺少图集文件 {ATLAS_DIR / req}，请先运行 tools/pixi_atlas/pack_atlas.py')

core = SRC.read_text(encoding='utf-8')
PERF1_END = '  // ===== end [PERF1] 公共模块 =====\n'

A = [
    # 0. 插入 PIXI1 公共模块 + 更新版本戳
    ('M3-01 在 PERF1 之后插入 PIXI1 公共模块',
     PERF1_END,
     PERF1_END + '\n' + core),
    ('M3-02a 更新联机版本戳 BV → px1-20261204',
     "      BV: 'pf2-20261203', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PERF2] 新版本戳\n",
     "      BV: 'px1-20261204', SOUL_TINT: 'rgba(190,235,255,0.75)', HOLD_MS: 8000, STALL_MS: 1500, // [PIXI1] 新版本戳\n"),
    ('M3-02b 更新 PERF1.VER → px1-20261204',
     "      VER: 'pf2-20261203', // [PERF2]\n",
     "      VER: 'px1-20261204', // [PIXI1]\n"),

    # 1. 暂停设置弹窗增加「视野：统一 / 经典」开关（D14）
    ('M3-03a 暂停弹窗增加 #pauseViewBtn',
     '        <button id="pauseReduceBtn" class="btn-secondary" type="button">减少动态：已关闭</button>\n',
     '        <button id="pauseReduceBtn" class="btn-secondary" type="button">减少动态：已关闭</button>\n'
     '        <button id="pauseViewBtn" class="btn-secondary" type="button">视野：统一（推荐）</button><!-- [PIXI1] -->\n'),
    ('M3-03b 初始化 #pauseViewBtn 事件',
     "    if (rb) { syncRb(); rb.addEventListener('click', () => { const on = localStorage.getItem(MOTION_KEY) === '1'; try { localStorage.setItem(MOTION_KEY, on ? '0' : '1'); } catch (e) {} syncRb(); }); }\n",
     "    if (rb) { syncRb(); rb.addEventListener('click', () => { const on = localStorage.getItem(MOTION_KEY) === '1'; try { localStorage.setItem(MOTION_KEY, on ? '0' : '1'); } catch (e) {} syncRb(); }); }\n"
     "    try { PIXI1.CAM1.initBtn(); } catch (e) {} // [PIXI1]\n"),

    # 2. PERF2 外框裁剪适配 CAM1 镜头缩放 z
    ('M3-04a PERF2.outerRects 适配缩放 z',
     '    function outerRects(vw, vh, camX, camY, halfArena, pad) {\n'
     '      const p = pad || 0;\n'
     '      const ax0 = Math.floor(vw / 2 - camX - halfArena + p);\n'
     '      const ay0 = Math.floor(vh / 2 - camY - halfArena + p);\n'
     '      const ax1 = Math.ceil(vw / 2 - camX + halfArena - p);\n'
     '      const ay1 = Math.ceil(vh / 2 - camY + halfArena - p);\n',
     '    function outerRects(vw, vh, camX, camY, halfArena, pad, zoom) {\n'
     '      const p = pad || 0, z = zoom || 1; // [PIXI1]\n'
     '      const ax0 = Math.floor(vw / 2 + (-halfArena + p - camX) * z);\n'
     '      const ay0 = Math.floor(vh / 2 + (-halfArena + p - camY) * z);\n'
     '      const ax1 = Math.ceil(vw / 2 + (halfArena - p - camX) * z);\n'
     '      const ay1 = Math.ceil(vh / 2 + (halfArena - p - camY) * z);\n'),
    ('M3-04b PERF2.clearOuter 透传缩放 z',
     '      clearOuter(c, vw, vh, camX, camY, halfArena) {\n'
     "        if (!P2.on) { c.fillStyle = '#0c0a0f'; c.fillRect(0, 0, vw, vh); return; }\n"
     '        const rects = outerRects(vw, vh, camX, camY, halfArena, 24);\n',
     '      clearOuter(c, vw, vh, camX, camY, halfArena, zoom) {\n'
     "        if (!P2.on) { c.fillStyle = '#0c0a0f'; c.fillRect(0, 0, vw, vh); return; }\n"
     '        const rects = outerRects(vw, vh, camX, camY, halfArena, 24, zoom); // [PIXI1]\n'),
    ('M3-04c PERF2.fillPatternOuter 透传缩放 z',
     '      fillPatternOuter(c, pat, ox, oy, vw, vh, camX, camY, halfArena) {\n'
     '        if (!P2.on) {\n'
     '          c.save(); c.fillStyle = pat; c.translate(ox, oy); c.fillRect(0, 0, vw + 1024, vh + 1024); c.restore();\n'
     '          return;\n'
     '        }\n'
     '        const rects = outerRects(vw, vh, camX, camY, halfArena, 24);\n',
     '      fillPatternOuter(c, pat, ox, oy, vw, vh, camX, camY, halfArena, zoom) {\n'
     '        if (!P2.on) {\n'
     '          c.save(); c.fillStyle = pat; c.translate(ox, oy); c.fillRect(0, 0, vw + 1024, vh + 1024); c.restore();\n'
     '          return;\n'
     '        }\n'
     '        const rects = outerRects(vw, vh, camX, camY, halfArena, 24, zoom); // [PIXI1]\n'),

    # 3. PERF1 接入 GL 烘焙地表查询、perfhud GL 显示与 /__perf gl 状态上报
    ('M3-05a PERF1 暴露 getBakedArena 供 PixiJS 共享同源烘焙地表',
     '      drawArenaTex(c, tex, base, halfArena, imgs) {\n',
     '      getBakedArena(tex, base, imgs) { // [PIXI1]\n'
     '        let src = tex, baked = false;\n'
     '        if (P.cache && tex) {\n'
     '          if (tex._p1Dec) { baked = true; }\n'
     '          else if (decalsReady(imgs)) {\n'
     '            if (tex === base) {\n'
     '              if (baseDecSrc !== base || !baseDecCv) {\n'
     "                const cv = document.createElement('canvas'); cv.width = base.width; cv.height = base.height;\n"
     "                cv.getContext('2d').drawImage(base, 0, 0); stampDecals(cv, imgs);\n"
     '                baseDecSrc = base; baseDecCv = cv; P.st.decalBuilt++;\n'
     '              }\n'
     '              src = baseDecCv; baked = true;\n'
     '            } else { stampDecals(tex, imgs); P.st.decalBuilt++; baked = true; }\n'
     '          } else { P.st.decalMiss++; }\n'
     '        }\n'
     '        if (baked) { frameDecalsDone = true; P.st.decalHit++; }\n'
     '        return src;\n'
     '      },\n'
     '      drawArenaTex(c, tex, base, halfArena, imgs) {\n'),
    ('M3-05b PERF1 perfhud 显示 GL 与 DrawCall',
     '          el.textContent = `FPS ${fps}  P95 ${p95}ms\\nDPR ${curDpr.toFixed(2)}(${modeTag}) W${wv}\\nE${eN} B${bN} P${pN}`;\n',
     "          const glTag = (typeof PIXI1 !== 'undefined' && PIXI1.glActive()) ? ` GL:${PIXI1.st.drawCalls}dc` : ''; // [PIXI1]\n"
     '          el.textContent = `FPS ${fps}  P95 ${p95}ms\\nDPR ${curDpr.toFixed(2)}(${modeTag}) W${wv}\\nE${eN} B${bN} P${pN}${glTag}`;\n'),
    ('M3-05c PERF1 sendBeacon 接入 PIXI1.glState()',
     '          gl: 0\n',
     "          gl: (typeof PIXI1 !== 'undefined' ? PIXI1.glState() : 0) // [PIXI1]\n"),

    # 4. 画布尺寸与 DPR 同步到 PixiJS + 宝箱点击坐标准确反算 zoom
    ('M3-06a resizeCanvas 同步 PixiJS 分辨率',
     '    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);\n    render();\n',
     '    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);\n'
     '    try { PIXI1.resize(viewW, viewH, dpr); } catch (e) {} // [PIXI1]\n'
     '    render();\n'),
    ('M3-06b PERF1.bindDpr 同步 PixiJS 分辨率',
     '  PERF1.bindDpr((nd) => { dpr = nd; canvas.width = Math.floor(viewW * dpr); canvas.height = Math.floor(viewH * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); }); // [PERF1] 切换 DPR 只重设画布，不重建贴图\n',
     '  PERF1.bindDpr((nd) => { dpr = nd; canvas.width = Math.floor(viewW * dpr); canvas.height = Math.floor(viewH * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); try { PIXI1.resize(viewW, viewH, dpr); } catch (e) {} }); // [PERF1][PIXI1]\n'),
    ('M3-07 宝箱点击坐标按 CAM1.zoom() 精确换算世界坐标',
     '    const _wx = (e.clientX - _rect.left) - viewW / 2 + game.camera.x;\n'
     '    const _wy = (e.clientY - _rect.top) - viewH / 2 + game.camera.y;\n',
     '    const _cz = PIXI1.CAM1.zoom(); // [PIXI1]\n'
     '    const _wx = ((e.clientX - _rect.left) - viewW / 2) / _cz + game.camera.x;\n'
     '    const _wy = ((e.clientY - _rect.top) - viewH / 2) / _cz + game.camera.y;\n'),

    # 5. 全量模块视野裁剪与屏幕坐标适配 CAM1.zoom()
    ('M3-08a VFX1 camOK 适配 zoom',
     '      return Math.abs(x - c.x) <= viewW / 2 + (m || MARGIN) && Math.abs(y - c.y) <= viewH / 2 + (m || MARGIN);\n',
     '      const _z = PIXI1.CAM1.zoom(); return Math.abs(x - c.x) <= (viewW / _z) / 2 + (m || MARGIN) && Math.abs(y - c.y) <= (viewH / _z) / 2 + (m || MARGIN); // [PIXI1]\n'),
    ('M3-08b VFX2 camOK 适配 zoom',
     '      return Math.abs(x - c.x) <= viewW / 2 + (m == null ? MARGIN : m) && Math.abs(y - c.y) <= viewH / 2 + (m == null ? MARGIN : m);\n',
     '      const _z = PIXI1.CAM1.zoom(); return Math.abs(x - c.x) <= (viewW / _z) / 2 + (m == null ? MARGIN : m) && Math.abs(y - c.y) <= (viewH / _z) / 2 + (m == null ? MARGIN : m); // [PIXI1]\n'),
    ('M3-08c HITFX camOK 适配 zoom',
     '    function camOK(x, y, m) { const c = game.camera || { x: 0, y: 0 }; return Math.abs(x - c.x) <= viewW / 2 + m && Math.abs(y - c.y) <= viewH / 2 + m; }\n',
     '    function camOK(x, y, m) { const c = game.camera || { x: 0, y: 0 }, _z = PIXI1.CAM1.zoom(); return Math.abs(x - c.x) <= (viewW / _z) / 2 + m && Math.abs(y - c.y) <= (viewH / _z) / 2 + m; } // [PIXI1]\n'),
    ('M3-08d HITFX drawTop/backdrop/cliff/ground 适配 zoom 并暴露 getArenaTex',
     '      drawTop(c) {\n'
     '        if (OFF || flashT <= 0) return;\n'
     '        const cam = game.camera || { x: 0, y: 0 };\n'
     "        c.save(); c.globalAlpha = flashA * (flashT / 0.12); c.fillStyle = '#fffbe8';\n"
     '        c.fillRect(cam.x - viewW / 2 - 60, cam.y - viewH / 2 - 60, viewW + 120, viewH + 120); c.restore();\n'
     '      },\n'
     '      // —— 场景 ——\n'
     '      // render() 开头：画场外深渊（替代纯黑底）；只在视野露出场外时画\n'
     '      backdrop(c) {\n'
     '        if (OFF || SKIP.backdrop) return false;\n'
     '        updScene();\n'
     '        const S = SCENES[sceneIdx], cam = game.camera || { x: 0, y: 0 };\n'
     '        const edge = HALF_ARENA - 30;\n'
     '        if (Math.abs(cam.x) + viewW / 2 < edge && Math.abs(cam.y) + viewH / 2 < edge) return false;\n'
     '        const far = S.far ? S1[S.far] : null, mid = S.mid ? S1[S.mid] : null;\n'
     '        if (!far || !far.ok) return false;\n'
     '        try {\n'
     "          if (!far.pat) far.pat = c.createPattern(far.img, 'repeat');\n"
     '          const ox = -((cam.x * P.parFar) % 512) - 512, oy = -((cam.y * P.parFar) % 512) - 512;\n'
     '          PERF2.fillPatternOuter(c, far.pat, ox, oy, viewW, viewH, cam.x, cam.y, HALF_ARENA); // [PERF2]\n'
     '          if (mid && mid.ok && !trim && !low()) {\n'
     "            if (!mid.pat) mid.pat = c.createPattern(mid.img, 'repeat');\n"
     '            const mx = -((cam.x * P.parMid + now * 6) % 512) - 512, my = -((cam.y * P.parMid) % 512) - 512;\n'
     '            PERF2.fillPatternOuter(c, mid.pat, mx, my, viewW, viewH, cam.x, cam.y, HALF_ARENA); // [PERF2]\n'
     '          }\n'
     '          return true;\n'
     '        } catch (e) { return false; }\n'
     '      },\n',
     '      getArenaTex(base) { if (OFF || !base || SKIP.arena) return base; updScene(); return gradeTex(base, sceneIdx); }, // [PIXI1]\n'
     '      drawTop(c) {\n'
     '        if (OFF || flashT <= 0) return;\n'
     '        const cam = game.camera || { x: 0, y: 0 }, _z = PIXI1.CAM1.zoom(), _vw = viewW / _z, _vh = viewH / _z; // [PIXI1]\n'
     "        c.save(); c.globalAlpha = flashA * (flashT / 0.12); c.fillStyle = '#fffbe8';\n"
     '        c.fillRect(cam.x - _vw / 2 - 60, cam.y - _vh / 2 - 60, _vw + 120, _vh + 120); c.restore();\n'
     '      },\n'
     '      // —— 场景 ——\n'
     '      // render() 开头：画场外深渊（替代纯黑底）；只在视野露出场外时画\n'
     '      backdrop(c) {\n'
     '        if (OFF || SKIP.backdrop) return false;\n'
     '        updScene();\n'
     '        const S = SCENES[sceneIdx], cam = game.camera || { x: 0, y: 0 }, _z = PIXI1.CAM1.zoom(); // [PIXI1]\n'
     '        const edge = HALF_ARENA - 30;\n'
     '        if (Math.abs(cam.x) + (viewW / _z) / 2 < edge && Math.abs(cam.y) + (viewH / _z) / 2 < edge) return false;\n'
     '        const far = S.far ? S1[S.far] : null, mid = S.mid ? S1[S.mid] : null;\n'
     '        if (!far || !far.ok) return false;\n'
     '        try {\n'
     "          if (!far.pat) far.pat = c.createPattern(far.img, 'repeat');\n"
     '          const ox = -((cam.x * P.parFar) % 512) - 512, oy = -((cam.y * P.parFar) % 512) - 512;\n'
     '          PERF2.fillPatternOuter(c, far.pat, ox, oy, viewW, viewH, cam.x, cam.y, HALF_ARENA, _z); // [PERF2][PIXI1]\n'
     '          if (mid && mid.ok && !trim && !low()) {\n'
     "            if (!mid.pat) mid.pat = c.createPattern(mid.img, 'repeat');\n"
     '            const mx = -((cam.x * P.parMid + now * 6) % 512) - 512, my = -((cam.y * P.parMid) % 512) - 512;\n'
     '            PERF2.fillPatternOuter(c, mid.pat, mx, my, viewW, viewH, cam.x, cam.y, HALF_ARENA, _z); // [PERF2][PIXI1]\n'
     '          }\n'
     '          return true;\n'
     '        } catch (e) { return false; }\n'
     '      },\n'),
    ('M3-08e HITFX cliff 与 ground 视野适配 zoom',
     '        if (S.far && !SKIP.cliff && (Math.abs(cmC.x) + viewW / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + viewH / 2 > HALF_ARENA - 10)) {\n',
     '        const _cz = PIXI1.CAM1.zoom(); if (S.far && !SKIP.cliff && (Math.abs(cmC.x) + (viewW / _cz) / 2 > HALF_ARENA - 10 || Math.abs(cmC.y) + (viewH / _cz) / 2 > HALF_ARENA - 10)) { // [PIXI1]\n'),
    ('M3-08f HITFX ground 视野与飘尘适配 zoom',
     '        const cam = game.camera || { x: 0, y: 0 }, mw = viewW / 2 + 80, mh = viewH / 2 + 80;\n',
     '        const cam = game.camera || { x: 0, y: 0 }, _gz = PIXI1.CAM1.zoom(), mw = (viewW / _gz) / 2 + 80, mh = (viewH / _gz) / 2 + 80; // [PIXI1]\n'),
    ('M3-08g HITFX motes 区域适配 zoom',
     '            const W2 = viewW + 160, H2 = viewH + 160, x0 = cam.x - W2 / 2, y0 = cam.y - H2 / 2;\n',
     '            const W2 = (viewW / _gz) + 160, H2 = (viewH / _gz) + 160, x0 = cam.x - W2 / 2, y0 = cam.y - H2 / 2; // [PIXI1]\n'),
    ('M3-08h ShopNPC.drawScreen 屏内判断适配 zoom',
     '      if (Math.abs(cx) < viewW / 2 - 50 && cy > -viewH / 2 + 150 && cy < viewH / 2 - 40) return;\n',
     '      const _sz = PIXI1.CAM1.zoom(); if (Math.abs(cx) * _sz < viewW / 2 - 50 && cy * _sz > -viewH / 2 + 150 && cy * _sz < viewH / 2 - 40) return; // [PIXI1]\n'),

    # 6. damageEnemy 记录受伤时间供 READ1 普通怪 2s 血条
    ('M3-09 damageEnemy 记录 READ1._hurtAt',
     '    enemy.hp -= finalDmg;\n    enemy.hitFlash = 0.11;\n',
     '    enemy.hp -= finalDmg;\n    enemy.hitFlash = 0.11;\n    PIXI1.READ1.markHurt(enemy, game.animTime || 0); // [PIXI1]\n'),

    # 7. render() 接入 CAM1 缩放 + READ1 预处理 + GLS 双层画布分流
    ('M3-10a render() 开头：双层画布分流 + 统一视野变换 + READ1 帧准备',
     '    PERF2.clearOuter(ctx, viewW, viewH, game.camera.x, game.camera.y, HALF_ARENA); // [PERF2]\n'
     '    try { HITFX.backdrop(ctx); } catch (e) {} // [HITFX] 场外两层视差深渊（视野露出场外时）\n'
     '\n'
     '    ctx.save();\n'
     '    const _auSh = (window.AnimUpgrade && AnimUpgrade.enabled)\n'
     '      ? AnimUpgrade.shakeOffset() : { x: (game.shake > 0 ? rand(-game.shake, game.shake) : 0),\n'
     '        y: (game.shake > 0 ? rand(-game.shake, game.shake) : 0) };\n'
     '    const shakeX = _auSh.x, shakeY = _auSh.y;\n'
     '    ctx.translate(viewW / 2 - game.camera.x + shakeX, viewH / 2 - game.camera.y + shakeY);\n'
     '    PERF1.beginFrame(game.camera.x, game.camera.y, viewW, viewH); // [PERF1] 视口包围盒\n'
     '\n'
     '    // 1. 地表\n'
     '    let _hfA = false; try { _hfA = HITFX.arena(ctx, arenaTex); } catch (e) {} // [HITFX] 每 5 波换场景调色（交叉淡入）\n'
     '    if (!_hfA) PERF1.drawArenaTex(ctx, arenaTex, arenaTex, HALF_ARENA, HAND_DRAWN_IMGS); // [PERF1] B3\n',
     '    const _camZ = PIXI1.CAM1.zoom(); // [PIXI1]\n'
     '    let _glOn = PIXI1.glActive();\n'
     '    PIXI1.READ1.prepFrame(game.enemies, game.player, t);\n'
     '    const _auSh = (window.AnimUpgrade && AnimUpgrade.enabled)\n'
     '      ? AnimUpgrade.shakeOffset() : { x: (game.shake > 0 ? rand(-game.shake, game.shake) : 0),\n'
     '        y: (game.shake > 0 ? rand(-game.shake, game.shake) : 0) };\n'
     '    const shakeX = _auSh.x, shakeY = _auSh.y;\n'
     '    PERF1.beginFrame(game.camera.x, game.camera.y, viewW / _camZ, viewH / _camZ); // [PERF1][PIXI1] 视口包围盒\n'
     '    if (_glOn) {\n'
     '      _glOn = PIXI1.renderFrame(game, net, game.camera, shakeX, shakeY, _camZ, t, arenaTex, HAND_DRAWN_IMGS, BULLETART, HITFX, PERF1);\n'
     '    }\n'
     '    if (_glOn) {\n'
     '      ctx.clearRect(0, 0, viewW, viewH);\n'
     '    } else {\n'
     '      PERF2.clearOuter(ctx, viewW, viewH, game.camera.x, game.camera.y, HALF_ARENA, _camZ); // [PERF2][PIXI1]\n'
     '      try { HITFX.backdrop(ctx); } catch (e) {} // [HITFX] 场外两层视差深渊（视野露出场外时）\n'
     '    }\n'
     '\n'
     '    ctx.save();\n'
     '    ctx.translate(viewW / 2, viewH / 2);\n'
     '    if (_camZ !== 1) ctx.scale(_camZ, _camZ);\n'
     '    ctx.translate(-game.camera.x + shakeX, -game.camera.y + shakeY);\n'
     '\n'
     '    // 1. 地表\n'
     '    if (!_glOn) { // [PIXI1] GL 模式地表已在下层绘制\n'
     '      let _hfA = false; try { _hfA = HITFX.arena(ctx, arenaTex); } catch (e) {} // [HITFX] 每 5 波换场景调色（交叉淡入）\n'
     '      if (!_hfA) PERF1.drawArenaTex(ctx, arenaTex, arenaTex, HALF_ARENA, HAND_DRAWN_IMGS); // [PERF1] B3\n'
     '    }\n'),
    ('M3-10b GL 模式跳过 2D 重复贴花',
     '    if (!PERF1.decalsDone) { // [PERF1] B3 贴花已烘焙进地表时零额外绘制\n',
     '    if (!_glOn && !PERF1.decalsDone) { // [PERF1][PIXI1]\n'),
    ('M3-10c GL 模式跳过 2D 重复树与污渍',
     '    const _sdTrees = net.mode === \'client\' ? ((net.remoteSnap && net.remoteSnap.tr) || []).map(a => ({ x: a[0], y: a[1], hitFlash: 0, cb1Grow: a[2] ? 1 : 0, raSt: a[3] != null ? a[3] : 0 })) /* [RETART] */ : (game.trees || []);\n'
     '    for (const tr of _sdTrees) {\n',
     '    const _sdTrees = _glOn ? [] : (net.mode === \'client\' ? ((net.remoteSnap && net.remoteSnap.tr) || []).map(a => ({ x: a[0], y: a[1], hitFlash: 0, cb1Grow: a[2] ? 1 : 0, raSt: a[3] != null ? a[3] : 0 })) /* [RETART] */ : (game.trees || [])); // [PIXI1]\n'
     '    for (const tr of _sdTrees) {\n'),
    ('M3-10d GL 模式跳过 2D 重复污渍',
     '    for (const sp of (game.splats || [])) {\n',
     '    for (const sp of (_glOn ? [] : (game.splats || []))) { // [PIXI1]\n'),
    ('M3-10e GL 模式跳过 2D 重复普通刷怪红叉（保留 Boss 预警）',
     '      if (BOSSANIM.drawSpawn(s, t)) continue; // [BOSSANIM]\n'
     '      if (!PERF1.vis(s.x, s.y, 50)) continue; // [PERF1]\n',
     '      if (BOSSANIM.drawSpawn(s, t)) continue; // [BOSSANIM]\n'
     '      if (_glOn && !PIXI1.isTopEnemyKind(s.kind)) continue; // [PIXI1]\n'
     '      if (!PERF1.vis(s.x, s.y, 50)) continue; // [PERF1]\n'),
    ('M3-10f GL 模式主掉落仅留宝箱在 2D 顶层',
     '      if (d.kind === \'crate\') HITFX.crateSeen(d.cid, d.x, d.y); // [HITFX] 宝箱消失 → 开箱\n'
     '      if (VFX2.dropSkip(d)) continue; // [VFX2] 屏幕外 / 同格重叠 / 超上限：这一帧不画（逻辑、拾取不变）\n',
     '      if (d.kind === \'crate\') HITFX.crateSeen(d.cid, d.x, d.y); // [HITFX] 宝箱消失 → 开箱\n'
     '      if (_glOn && d.kind !== \'crate\') continue; // [PIXI1]\n'
     '      if (VFX2.dropSkip(d)) continue; // [VFX2] 屏幕外 / 同格重叠 / 超上限：这一帧不画（逻辑、拾取不变）\n'),
    ('M3-10g GL 模式客机掉落仅留宝箱、客机敌人仅留 Boss/BOSSANIM',
     '        if (dr[0] === 2) HITFX.crateSeen(dr[3], dr[1], dr[2]); // [HITFX]\n'
     '        if (VFX2.dropSkipC(dr)) continue; // [VFX2]\n',
     '        if (dr[0] === 2) HITFX.crateSeen(dr[3], dr[1], dr[2]); // [HITFX]\n'
     '        if (_glOn && dr[0] !== 2) continue; // [PIXI1]\n'
     '        if (VFX2.dropSkipC(dr)) continue; // [VFX2]\n'),
    ('M3-10h GL 模式客机非 Boss 敌人跳过 2D 重复绘制',
     '      for (const en of (sn.e || [])) {\n'
     '        const ie = net.interpEnemies[en[0]];\n',
     '      for (const en of (sn.e || [])) {\n'
     '        if (_glOn && !PIXI1.isTopEnemyKind(en[1])) continue; // [PIXI1]\n'
     '        const ie = net.interpEnemies[en[0]];\n'),
    ('M3-10i GL 模式客机子弹跳过 2D 重复绘制',
     '      for (const b of (sn.b || [])) {\n'
     '        if (!PERF1.vis(b[0], b[1], 48)) continue; // [PERF1]\n',
     '      for (const b of (_glOn ? [] : (sn.b || []))) { // [PIXI1]\n'
     '        if (!PERF1.vis(b[0], b[1], 48)) continue; // [PERF1]\n'),
    ('M3-10j GL 模式客机敌弹跳过 2D 重复绘制',
     '      for (const eb of (sn.eb || [])) {\n'
     '        if (!PERF1.vis(eb[0], eb[1], 40)) continue; // [PERF1]\n',
     '      for (const eb of (_glOn ? [] : (sn.eb || []))) { // [PIXI1]\n'
     '        if (!PERF1.vis(eb[0], eb[1], 40)) continue; // [PERF1]\n'),
    ('M3-10k 主角与队友之后绘制 READ1 重叠剪影（G1）',
     '    try { vdRender(t); } catch (e) { console.error(\'[VAMP_DRAIN]\', e); } // [VAMP_DRAIN]\n',
     '    PIXI1.READ1.drawOverlapSilhouette(ctx, game, net, t, _glOn); // [PIXI1] G1 主角防遮挡剪影\n'
     '    try { vdRender(t); } catch (e) { console.error(\'[VAMP_DRAIN]\', e); } // [VAMP_DRAIN]\n'),
    ('M3-10l GL 模式跳过 2D 重复主机子弹/敌弹/碎屑/弹爆',
     '    for (const b of game.bullets) {\n'
     '      if (!b.isLaser && !PERF1.vis(b.x, b.y, 56)) continue; // [PERF1]\n',
     '    for (const b of (_glOn ? [] : game.bullets)) { // [PIXI1]\n'
     '      if (!b.isLaser && !PERF1.vis(b.x, b.y, 56)) continue; // [PERF1]\n'),
    ('M3-10m GL 模式跳过 2D 重复敌弹',
     '    for (const eb of game.enemyBullets) {\n'
     '      if (!PERF1.vis(eb.x, eb.y, 40)) continue; // [PERF1]\n',
     '    for (const eb of (_glOn ? [] : game.enemyBullets)) { // [PIXI1]\n'
     '      if (!PERF1.vis(eb.x, eb.y, 40)) continue; // [PERF1]\n'),
    ('M3-10n GL 模式跳过 2D 重复碎屑与弹爆',
     '    for (const db of (game.debris || [])) {\n',
     '    for (const db of (_glOn ? [] : (game.debris || []))) { // [PIXI1]\n'),
    ('M3-10o GL 模式跳过 2D 重复 popAnims',
     '    for (const pa of (game.popAnims || [])) {\n',
     '    for (const pa of (_glOn ? [] : (game.popAnims || []))) { // [PIXI1]\n'),
    ('M3-10p GL 模式跳过 2D 重复弹壳与非烟圆环',
     '    for (const sh of (game.shells || [])) {\n',
     '    for (const sh of (_glOn ? [] : (game.shells || []))) { // [PIXI1]\n'),
    ('M3-10q GL 模式圆环仅留烟雾给 2D FEEL1',
     '      if (rg.smoke) { FEEL1.drawSmoke(rg); continue; } // [FEEL1]\n'
     '      const prog = 1 - rg.life / rg.maxLife;\n',
     '      if (rg.smoke) { FEEL1.drawSmoke(rg); continue; } // [FEEL1]\n'
     '      if (_glOn) continue; // [PIXI1]\n'
     '      const prog = 1 - rg.life / rg.maxLife;\n'),
    ('M3-10r GL 模式跳过 2D 重复爆炸与粒子',
     '    for (const ex of (game.explosions || [])) {\n',
     '    for (const ex of (_glOn ? [] : (game.explosions || []))) { // [PIXI1]\n'),
    ('M3-10s GL 模式跳过 2D 重复粒子',
     '    for (const pt of game.particles) {\n',
     '    for (const pt of (_glOn ? [] : game.particles)) { // [PIXI1]\n'),

    # 8. drawEnemy() 接入 READ1 减速环降噪、GL 跳主体、READ1 血条筛选
    ('M3-11a drawEnemy 减速环降噪（G2）与 GL 跳过主体',
     '    // 麻醉减速青色冰冻环\n'
     '    if ((en.slowTimer || 0) > 0) {\n'
     "      ctx.strokeStyle = '#38bdf8';\n"
     "      ctx.fillStyle = 'rgba(56, 189, 248, 0.22)';\n"
     '      ctx.lineWidth = 2.5;\n'
     '      ctx.beginPath(); ctx.ellipse(0, en.radius * 0.82, en.radius * 1.05, en.radius * 0.42, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();\n'
     '    }\n'
     '    // 地面影子\n'
     "    ctx.fillStyle = 'rgba(0,0,0,0.38)';\n"
     '    ctx.beginPath(); ctx.ellipse(0, en.radius * 0.86, en.radius * 0.88, en.radius * 0.34, 0, 0, Math.PI * 2); ctx.fill();\n',
     '    // 麻醉减速青色冰冻环\n'
     '    if ((en.slowTimer || 0) > 0) {\n'
     '      const _sr = PIXI1.READ1.slowRingStyle(); // [PIXI1] G2\n'
     '      ctx.strokeStyle = _sr.stroke;\n'
     '      ctx.fillStyle = _sr.fill;\n'
     '      ctx.lineWidth = _sr.lw;\n'
     '      ctx.beginPath(); ctx.ellipse(0, en.radius * 0.82, en.radius * 1.05, en.radius * 0.42, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();\n'
     '    }\n'
     '    const _glSkipBody = PIXI1.glActive() && !PIXI1.isTopEnemy(en); // [PIXI1]\n'
     '    if (!_glSkipBody) {\n'
     '    // 地面影子\n'
     "    ctx.fillStyle = 'rgba(0,0,0,0.38)';\n"
     '    ctx.beginPath(); ctx.ellipse(0, en.radius * 0.86, en.radius * 0.88, en.radius * 0.34, 0, 0, Math.PI * 2); ctx.fill();\n'),
    ('M3-11b drawEnemy 闭合 _glSkipBody 并接入 READ1 血条降噪',
     '    if (en.hitFlash > 0 && (!FEEL1.on || en._wfCrit)) { // [FEEL1] 火花只留给暴击\n'
     '      ctx.save();\n'
     '      ctx.translate(0, -hop);\n'
     '      ctx.globalAlpha = clamp(en.hitFlash / 0.12, 0, 1);\n'
     '      ctx.rotate(en.hitFlash * 9);\n'
     "      drawHandSprite('hit_spark', Math.max(22, en.radius * 2.15));\n"
     '      ctx.restore();\n'
     '    }\n'
     '\n'
     '    // 血条\n'
     '    if ((en.hp < en.maxHp || en.elite) && !en.boss) {\n'
     '      const bw = en.radius * 2.1;\n',
     '    if (en.hitFlash > 0 && (!FEEL1.on || en._wfCrit)) { // [FEEL1] 火花只留给暴击\n'
     '      ctx.save();\n'
     '      ctx.translate(0, -hop);\n'
     '      ctx.globalAlpha = clamp(en.hitFlash / 0.12, 0, 1);\n'
     '      ctx.rotate(en.hitFlash * 9);\n'
     "      drawHandSprite('hit_spark', Math.max(22, en.radius * 2.15));\n"
     '      ctx.restore();\n'
     '    }\n'
     '    } // end !_glSkipBody [PIXI1]\n'
     '\n'
     '    // 血条（READ1：普通怪受伤后 2 秒内显示；精英仅掉血后显示且最多最近 4 条）\n'
     '    if (PIXI1.READ1.showHpBar(en, t)) { // [PIXI1] G2\n'
     '      const bw = PIXI1.READ1.hpBarWidth(en);\n'),

    # 9. drawPotato() 增加主角脚下柔和定位环（G1）
    ('M3-12 drawPotato 增加主角脚下定位环',
     '    ctx.save();\n    ctx.translate(p.x, p.y);\n\n    // 地面影子（跳跃时随高度缩小，增强立体感）\n',
     '    PIXI1.READ1.drawHeroRing(ctx, p.x, p.y, game.char && game.char.color, (p.dashCd || 0) <= 0, t); // [PIXI1] G1\n'
     '    ctx.save();\n    ctx.translate(p.x, p.y);\n\n    // 地面影子（跳跃时随高度缩小，增强立体感）\n'),

    # 10. loop() 喂帧耗时给 PIXI1 性能熔断
    ('M3-13 loop() 喂帧耗时给 PIXI1.onFrameMs',
     '    try { PERF1.frame(raw * 1000, now, state, game, net); } catch (e) {} // [PERF1] B1/B2/B4\n',
     '    try { PERF1.frame(raw * 1000, now, state, game, net); } catch (e) {} // [PERF1] B1/B2/B4\n'
     '    try { PIXI1.onFrameMs(raw * 1000, state); } catch (e) {} // [PIXI1] 性能熔断监测\n'),
]

for desc, old, new in A:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:120]!r}')
    html = html.replace(old, new, 1)

# 验证 anim-upgrade.js 补丁锚点（治疗圈降噪与数量上限）
au_path = base / 'anim_upgrade' / 'anim-upgrade.js'
au_src = au_path.read_text(encoding='utf-8')
AU_OLD = (
    "      } else if (en.kind === 'healer') {\n"
    "        ctx.strokeStyle = 'rgba(52,211,153,' + (0.35 + w * 0.5) + ')';\n"
    "        ctx.lineWidth = 2.5;\n"
    "        ctx.beginPath(); ctx.arc(0, 0, 18 + w * 28, 0, Math.PI * 2); ctx.stroke();\n"
    "        ctx.fillStyle = 'rgba(52,211,153,' + (0.08 + w * 0.12) + ')';\n"
    "        ctx.fill();\n"
)
AU_NEW = (
    "      } else if (en.kind === 'healer') {\n"
    "        var _r1 = window.__read1 && window.__read1.on; // [PIXI1] G2 治疗圈降噪\n"
    "        if (!_r1 || window.__read1.allowHealerRing()) {\n"
    "          ctx.strokeStyle = 'rgba(52,211,153,' + (_r1 ? (0.18 + w * 0.25) : (0.35 + w * 0.5)) + ')';\n"
    "          ctx.lineWidth = _r1 ? 1.6 : 2.5;\n"
    "          ctx.beginPath(); ctx.arc(0, 0, 18 + w * 28, 0, Math.PI * 2); ctx.stroke();\n"
    "          ctx.fillStyle = 'rgba(52,211,153,' + (_r1 ? (0.04 + w * 0.06) : (0.08 + w * 0.12)) + ')';\n"
    "          ctx.fill();\n"
    "        }\n"
)
if au_src.count(AU_OLD) != 1:
    sys.exit(f'锚点失败：anim-upgrade.js healer 环命中 {au_src.count(AU_OLD)} 次')
au_patched = au_src.replace(AU_OLD, AU_NEW, 1)

shutil.copytree(base, out)
(out / 'index.html').write_text(html, encoding='utf-8')
(out / 'anim_upgrade' / 'anim-upgrade.js').write_text(au_patched, encoding='utf-8')

# 复制本地 PixiJS v8 与纹理图集（不走任何外网 CDN）
(out / 'vendor').mkdir(exist_ok=True)
shutil.copy2(PIXI_JS, out / 'vendor' / PIXI_JS.name)
shutil.copy2(PIXI_LIC, out / 'vendor' / PIXI_LIC.name)
(out / 'atlas').mkdir(exist_ok=True)
for req in ['m3_world.json', 'm3_world_0.webp', 'm3_world_0.png']:
    shutil.copy2(ATLAS_DIR / req, out / 'atlas' / req)

out_bytes = (out / 'index.html').read_bytes()
out_md5 = hashlib.md5(out_bytes).hexdigest()
marks = html.count(MARK)
print(f'[apply_pixi1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(A)} + 1(anim-upgrade) 全命中 | [PIXI1] 标记 {marks} 处 | index.html 增量 {len(out_bytes) - len(raw):+d} B')
print(f'  vendor: {PIXI_JS.name} (sha256:{pixi_sha[:12]}) | atlas: m3_world.json + webp/png')
