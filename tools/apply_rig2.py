#!/usr/bin/env python3
"""[RIG2] 9 层部件化角色系统补丁生成器（release_v201 -> release_rig2）。

改动（遵循 AGENTS.md §3 补丁规范，URL 开关 ?rig2=0 一键回退）：
  1. 复制 rig2/potato-rig2.js、rig2/rig2-bridge.js 及 21 组贴身部件图集到 <out>/rig2/；
  2. 在 index.html 引入 RIG2 运行时并在 RIG2.on 时阻止 ANIMFW 下载 81MB 旧 PNG 序列帧；
  3. 全部 15 名特工（含 S3 6 新角）+ 波间商人 + 选角卡 + 联机队友/客机/灵魂/冲刺残影 + 结算姿势接入 RIG2；
  4. D33：每把武器配 1 只浮动小手球 360° 瞄准，独臂土豆严格仅 1 只手；
  5. D34：16 件局内道具自动挂载到 9 层部件（同部位高品阶优先、同品阶后捡优先），暂停菜单与设置加「外观显示：优先道具/皮肤」开关；
  6. 联机快照可选字段 ap / eq 同步外观与道具槽位（老客机/老房主完全向后兼容）；
  7. 技术规范评审 P1 三项：
     - P1-① 脚底原点 + 面积守恒呼吸 + 0.12s 待机↔走路平滑过渡；
     - P1-② 2D 与 WebGL 敌人按 y 坐标零分配插入排序 + 地面影子统一垫底；
     - P1-③ 暴击飘字前 80ms 1.5x -> 1.0x 弹性缩放。

用法：
  python3 tools/apply_rig2.py --src release_v201 --out release_rig2
"""
import argparse, hashlib, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    'e7ad7050f1f057a65b4f0cf21e95d698',  # release_v201 (live v2.0.1)
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_rig2] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


def copy_rig2_assets(out_dir: pathlib.Path):
    dst_rig2 = out_dir / 'rig2'
    dst_rig2.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'rig2' / 'potato-rig2.js', dst_rig2 / 'potato-rig2.js')
    shutil.copy2(ROOT / 'rig2' / 'rig2-bridge.js', dst_rig2 / 'rig2-bridge.js')

    src_assets = ROOT / 'art_src' / 'rig2' / 'out'
    dst_assets = dst_rig2 / 'assets'
    if not src_assets.is_dir():
        raise RuntimeError(f'[apply_rig2] 缺少 RIG2 资产目录：{src_assets}')
    shutil.copytree(src_assets, dst_assets)


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_rig2] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_rig2] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_rig2] 基线 md5 不在白名单：{h}')

    shutil.copytree(src_dir, out_dir)
    copy_rig2_assets(out_dir)

    out_idx = out_dir / 'index.html'
    txt = out_idx.read_text(encoding='utf-8')

    # 1. 引入 potato-rig2.js 与 rig2-bridge.js + 结算页隐藏旧 pose 样式
    txt = replace_once(
        txt,
        '<script src="rig/potato-game-rig.js?v=feel1"></script>',
        '<style>#endOverlay.r2-end-on #auEndPose{display:none!important}</style><!-- [RIG2] -->\n'
        '<script src="rig/potato-game-rig.js?v=feel1"></script>\n'
        '<script src="rig2/potato-rig2.js"></script><!-- [RIG2] -->\n'
        '<script src="rig2/rig2-bridge.js"></script><!-- [RIG2] -->',
        'inject_rig2_scripts',
    )

    # 2. 暂停菜单与大厅设置新增 D34「外观显示：优先道具/皮肤」按钮
    txt = replace_once(
        txt,
        '''        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [PERF3] -->
          <button id="pauseFpsBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">显示帧率：已关闭</button>
          <button id="pauseFpsCapBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">帧率：跟随屏幕</button>
        </div>''',
        '''        <div style="display:flex;gap:8px;align-items:stretch;"><!-- [PERF3] -->
          <button id="pauseFpsBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">显示帧率：已关闭</button>
          <button id="pauseFpsCapBtn" class="btn-secondary" type="button" style="flex:1;min-width:44px;min-height:44px;white-space:nowrap;">帧率：跟随屏幕</button>
        </div>
        <button id="pauseSkinPrioBtn" class="btn-secondary" type="button">外观显示：优先道具</button><!-- [RIG2] -->''',
        'pause_skin_prio_btn',
    )
    txt = replace_once(
        txt,
        '<button id="paTFpsCapBtn" class="btn-secondary" type="button">帧率：跟随屏幕</button><!-- [PERF3] -->',
        '<button id="paTFpsCapBtn" class="btn-secondary" type="button">帧率：跟随屏幕</button><!-- [PERF3] -->\n'
        '      <button id="paTSkinPrioBtn" class="btn-secondary" type="button">外观显示：优先道具</button><!-- [RIG2] -->',
        'settings_skin_prio_btn',
    )

    # 3. 初始化 RIG2 单例（紧跟 EBTOP 之后）
    rig2_init = (
        '    const api = { on, MAX_OVERLAY, st, drawHost, drawClient };\n'
        '    try { window.__ebtop = api; } catch (e) {}\n'
        '    return api;\n'
        '  })();\n\n'
        '  // ===== [RIG2] 9 层部件化角色与 P1 视觉增强运行时实例 =====\n'
        '  const RIG2 = (window.RIG2Bridge ? window.RIG2Bridge.create() : {\n'
        '    on: false, skipEnShadow: false, st: { on: false }, has: () => false, getPack: () => null,\n'
        '    predecodeRun: () => Promise.resolve(), drawHero: () => false, drawMerchant: () => false,\n'
        '    decorateCharSelect: () => {}, startEndPose: () => {}, stopEndPose: () => {},\n'
        '    sortByY: () => {}, critPopScale: () => 1, buildNetAp: () => undefined,\n'
        '    buildNetEq: () => undefined, onClientSnap: () => {}, remoteAp: {}, remoteEq: {}\n'
        '  });\n'
        '  try { window.__rig2 = RIG2; } catch (e) {}\n'
        '  const _r2EnSort = [], _r2CEnSort = [], _r2GlSort = []; // [RIG2] P1-② 零分配 y-sort 缓冲\n'
        '  const _r2GetEnY = e => e.y;\n'
        '  const _r2GetCEnY = o => o.ey;\n'
    )
    txt = replace_once(
        txt,
        '    const api = { on, MAX_OVERLAY, st, drawHost, drawClient };\n'
        '    try { window.__ebtop = api; } catch (e) {}\n'
        '    return api;\n'
        '  })();',
        rig2_init,
        'init_rig2_instance',
    )

    # 4. P1-② WebGL PIXI1.renderFrame 敌人按 y 排序 + 影子统一垫底（单图集 Draw Call 不变）
    old_gl_enemies = '''        // 6. 非 Boss 敌人主体 + 影子（全部在单图集批处理内；Boss 与 BOSSANIM 精英留顶层 2D）
        if (isClient) {
          const ens = netObj.remoteSnap.e || [];
          const ipMap = netObj.interpEnemies || {};
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i], kind = en[1];
            if (isTopEnemyKind(kind)) continue;
            const ie = ipMap[en[0]];
            const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3], er = en[4] || 18;
            if (!perf1Obj.vis(ex, ey, er * 3 + 48)) continue;
            const wf = (ie && ie._wf > 0);
            if (wf) ie._wf--;
            const sz = er * 2.8;
            const phase = t * 9.5 + ex * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            putSprite(texShadow, ex, ey + er * 0.86, er * 1.76, er * 0.68, 0, 0.85, 0xffffff, false);
            const tKey = wf ? ('en_' + kind + '__w') : ('en_' + kind);
            const tx = getTex(tKey, imgs) || getTex('en_' + kind, imgs);
            putSprite(tx, ex, ey - hop, sz, sz, Math.sin(phase) * 0.08, 1, 0xffffff, false);
          }
        } else {
          const ens = gObj.enemies || [];
          const px = gObj.player ? gObj.player.x : 0;
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i];
            if (!en || isTopEnemy(en)) continue;
            if (!perf1Obj.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue;
            const phase = t * (en.kind === 'spitter' ? 12 : 9.5) + en.x * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            const hitSq = (en.hitFlash > 0 ? 0.14 : 0);
            let sqX = 1 + Math.cos(phase * 2) * 0.08 + hitSq;
            let sqY = 1 - Math.cos(phase * 2) * 0.08 - hitSq * 0.7;
            let spY = 0;
            if (en.spawnAnim > 0) {
              const p = 1 - en.spawnAnim / 0.26;
              if (p < 0.55) { const k = p / 0.55; sqX *= 0.32 + k * 0.86; sqY *= 1.55 - k * 0.7; spY = -Math.sin(k * Math.PI) * 14; }
              else { const k = (p - 0.55) / 0.45; sqX *= 1.18 - k * 0.18; sqY *= 0.85 + k * 0.15; }
            }
            const sz = HAND_SIZE_MAP[en.kind] || 54;
            const faceLeft = px < en.x;
            const flashWhite = (en._wf > 0) || (en.hitFlash > 0 && !(typeof FEEL1 !== 'undefined' && FEEL1.on));
            if (en._wf > 0) en._wf--;
            const fuseFlash = en.kind === 'bomber' && en.aiState === 'fuse' && Math.floor(t * 20) % 2 === 0;
            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);
            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;
            if (!tx) tx = getTex(flashWhite ? ('en_' + en.kind + '__w') : ('en_' + en.kind), imgs) || getTex('en_' + en.kind, imgs);
            const tint = fuseFlash ? 0xffe678 : 0xffffff;
            putSprite(tx, en.x, en.y - hop + spY, sz * sqX, sz * sqY, Math.sin(phase) * 0.09, 1, tint, faceLeft);
          }
        }'''
    new_gl_enemies = '''        // 6. 非 Boss 敌人主体 + 影子（[RIG2] P1-② 影子统一垫底 + y 坐标升序排序，单图集 Draw Call 不变）
        if (isClient) {
          const ens = netObj.remoteSnap.e || [];
          const ipMap = netObj.interpEnemies || {};
          let gn = 0;
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i], kind = en[1];
            if (isTopEnemyKind(kind)) continue;
            const ie = ipMap[en[0]];
            const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3], er = en[4] || 18;
            if (!perf1Obj.vis(ex, ey, er * 3 + 48)) continue;
            let o = _r2GlSort[gn];
            if (!o) { o = { en: null, ie: null, ex: 0, ey: 0, er: 18 }; _r2GlSort[gn] = o; }
            o.en = en; o.ie = ie; o.ex = ex; o.ey = ey; o.er = er;
            gn++;
          }
          if (typeof RIG2 !== 'undefined' && RIG2.on && gn > 1) RIG2.sortByY(_r2GlSort, gn, _r2GetCEnY);
          for (let i = 0; i < gn; i++) {
            const o = _r2GlSort[i];
            putSprite(texShadow, o.ex, o.ey + o.er * 0.86, o.er * 1.76, o.er * 0.68, 0, 0.85, 0xffffff, false);
          }
          for (let i = 0; i < gn; i++) {
            const o = _r2GlSort[i], en = o.en, ie = o.ie, kind = en[1], ex = o.ex, ey = o.ey, er = o.er;
            const wf = (ie && ie._wf > 0);
            if (wf) ie._wf--;
            const sz = er * 2.8;
            const phase = t * 9.5 + ex * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            const tKey = wf ? ('en_' + kind + '__w') : ('en_' + kind);
            const tx = getTex(tKey, imgs) || getTex('en_' + kind, imgs);
            putSprite(tx, ex, ey - hop, sz, sz, Math.sin(phase) * 0.08, 1, 0xffffff, false);
          }
        } else {
          const ens = gObj.enemies || [];
          const px = gObj.player ? gObj.player.x : 0;
          let gn = 0;
          for (let i = 0; i < ens.length; i++) {
            const en = ens[i];
            if (!en || isTopEnemy(en)) continue;
            if (!perf1Obj.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue;
            _r2GlSort[gn++] = en;
          }
          if (typeof RIG2 !== 'undefined' && RIG2.on && gn > 1) RIG2.sortByY(_r2GlSort, gn, _r2GetEnY);
          // Pass 1：统一绘制全部脚底阴影（绝不压盖后排怪身）
          for (let i = 0; i < gn; i++) {
            const en = _r2GlSort[i];
            putSprite(texShadow, en.x, en.y + en.radius * 0.86, en.radius * 1.76, en.radius * 0.68, 0, 0.85, 0xffffff, false);
          }
          // Pass 2：按 y 从小到大画怪体（2.5D 遮挡感）
          for (let i = 0; i < gn; i++) {
            const en = _r2GlSort[i];
            const phase = t * (en.kind === 'spitter' ? 12 : 9.5) + en.x * 0.03;
            const hop = Math.abs(Math.sin(phase)) * 4.5;
            const hitSq = (en.hitFlash > 0 ? 0.14 : 0);
            let sqX = 1 + Math.cos(phase * 2) * 0.08 + hitSq;
            let sqY = 1 - Math.cos(phase * 2) * 0.08 - hitSq * 0.7;
            let spY = 0;
            if (en.spawnAnim > 0) {
              const p = 1 - en.spawnAnim / 0.26;
              if (p < 0.55) { const k = p / 0.55; sqX *= 0.32 + k * 0.86; sqY *= 1.55 - k * 0.7; spY = -Math.sin(k * Math.PI) * 14; }
              else { const k = (p - 0.55) / 0.45; sqX *= 1.18 - k * 0.18; sqY *= 0.85 + k * 0.15; }
            }
            const sz = HAND_SIZE_MAP[en.kind] || 54;
            const faceLeft = px < en.x;
            const flashWhite = (en._wf > 0) || (en.hitFlash > 0 && !(typeof FEEL1 !== 'undefined' && FEEL1.on));
            if (en._wf > 0) en._wf--;
            const fuseFlash = en.kind === 'bomber' && en.aiState === 'fuse' && Math.floor(t * 20) % 2 === 0;
            let tx = ext.enemyTex ? ext.enemyTex(en, t, flashWhite) : null;
            if (!tx) tx = getTex(flashWhite ? ('en_' + en.kind + '__w') : ('en_' + en.kind), imgs) || getTex('en_' + en.kind, imgs);
            const tint = fuseFlash ? 0xffe678 : 0xffffff;
            putSprite(tx, en.x, en.y - hop + spY, sz * sqX, sz * sqY, Math.sin(phase) * 0.09, 1, tint, faceLeft);
          }
        }'''
    txt = replace_once(txt, old_gl_enemies, new_gl_enemies, 'gl_enemy_ysort_shadow')

    # 5. 波间商人 ShopNPC.drawTop 优先走 RIG2（保持 priest 形态用旧大祭司精灵）
    txt = replace_once(
        txt,
        '''        if (reviveLinked) { const np = window.__REV.npcPos(); reviveAdapter.draw(ctx, np.x, np.y, t, window.__REV.priestState()); }
        else { npc.showName = S.active || !!S.priest; npc.draw(ctx); }''',
        '''        if (reviveLinked) {
          const np = window.__REV.npcPos(), ps = window.__REV.priestState();
          if (ps && ps.form !== 'priest' && RIG2.drawMerchant(ctx, npc, np.x, np.y, t, { showName: S.active || !!S.priest, hideBubble: !!ps.hideBubble })) { /* [RIG2] */ }
          else reviveAdapter.draw(ctx, np.x, np.y, t, ps);
        } else {
          npc.showName = S.active || !!S.priest;
          if (!RIG2.drawMerchant(ctx, npc, npc.x, npc.y, t, { showName: npc.showName })) npc.draw(ctx); // [RIG2]
        }''',
        'shop_npc_rig2_merchant',
    )

    # 6. startWave(1) 预解码当前角色与队友的 RIG2 图集
    txt = replace_once(
        txt,
        'if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} try { PERF3.predecodeRun(game && game.char && game.char.id); } catch (e) {} } // [PERF1][GFXM4][PERF3]',
        'if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} try { PERF3.predecodeRun(game && game.char && game.char.id); } catch (e) {} try { RIG2.predecodeRun(game && game.char && game.char.id, (game && game.allies || []).map(a => a.charId)); } catch (e) {} } // [PERF1][GFXM4][PERF3][RIG2]',
        'startwave_rig2_predecode',
    )

    # 7. 暴击/捡道具表情触发（6 表情动态切换）
    txt = replace_once(
        txt,
        '''    if (isCrit) {
      game.rings.push({ x: enemy.x, y: enemy.y, r: 8, maxR: 38, color: '#fbbf24', life: 0.22, maxLife: 0.22 });
    }''',
        '''    if (isCrit) {
      game.rings.push({ x: enemy.x, y: enemy.y, r: 8, maxR: 38, color: '#fbbf24', life: 0.22, maxLife: 0.22 });
      if (game.player) game.player._r2CritT = (game.animTime || 0) + 0.35; // [RIG2] 暴击兴奋表情
    }''',
        'crit_face_trigger',
    )
    txt = replace_once(
        txt,
        '      game.items.push(it.id);\n      sdApplyItemEffects(it, 1);',
        '      game.items.push(it.id);\n      if (game.player) game.player._r2HappyT = (game.animTime || 0) + 0.7; // [RIG2] 买道具开心表情\n      sdApplyItemEffects(it, 1);',
        'happy_face_shop_trigger',
    )
    txt = replace_once(
        txt,
        '    game.items.push(it.id);\n    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]',
        '    game.items.push(it.id);\n    if (game.player) game.player._r2HappyT = (game.animTime || 0) + 0.7; // [RIG2] 捡宝箱道具开心表情\n    try { M6.onAcquireItem(it.id); } catch (e) {} // [M6]',
        'happy_face_crate_trigger',
    )

    # 8. setOverlay 关闭结算页停播 RIG2 结算动画；triggerGameOver 开启 RIG2 结算动画
    txt = replace_once(
        txt,
        "  function setOverlay(id) {\n    try { M7A.syncSpeedUI(); M7A.hideTip(); } catch (e) {} /* [PACE][SHOP_READ] */",
        "  function setOverlay(id) {\n    if (id !== 'endOverlay') { try { RIG2.stopEndPose(); } catch (e) {} } // [RIG2]\n    try { M7A.syncSpeedUI(); M7A.hideTip(); } catch (e) {} /* [PACE][SHOP_READ] */",
        'setoverlay_stop_endpose',
    )
    txt = replace_once(
        txt,
        "    try { cb1RenderEnd(victory); } catch (e) { console.warn('cb1 end', e); } // [CHARS_B1] 差一点 / 熟练度 / 档案 / 任务 / 解锁\n    setOverlay('endOverlay');",
        "    try { cb1RenderEnd(victory); } catch (e) { console.warn('cb1 end', e); } // [CHARS_B1] 差一点 / 熟练度 / 档案 / 任务 / 解锁\n    setOverlay('endOverlay');\n    try { RIG2.startEndPose(game && game.char && game.char.id, victory); } catch (e) {} // [RIG2]",
        'gameover_start_endpose',
    )

    # 9. P1-③ 暴击飘字前 80ms 1.5x -> 1.0x 弹性缩放
    txt = replace_once(
        txt,
        '    const sz = Math.round(((ft.size || 14) * (isCrit ? 1.45 : 1.28) + (isCrit ? 4 : 2)) * (FEEL1.on ? FEEL1.dmgScale(raw) : 1)); // [FEEL1] 按伤害放大',
        '    const sz = Math.round(((ft.size || 14) * (isCrit ? 1.45 : 1.28) + (isCrit ? 4 : 2)) * (FEEL1.on ? FEEL1.dmgScale(raw) : 1) * RIG2.critPopScale(ft, isCrit)); // [FEEL1][RIG2] P1-③ 暴击前80ms 1.5x->1.0x 弹跳',
        'crit_float_bounce',
    )

    # 10. 选角卡片接入 RIG2 立绘 + 小队标签
    txt = replace_once(
        txt,
        "      card.className = `char-card ${ch.id === selectedCharId ? 'selected' : ''}${cb1Unlocked(ch.id) ? '' : ' cb1-locked'}`;",
        "      card.setAttribute('data-char-id', ch.id); // [RIG2]\n      card.className = `char-card ${ch.id === selectedCharId ? 'selected' : ''}${cb1Unlocked(ch.id) ? '' : ' cb1-locked'}`;",
        'char_card_data_id',
    )
    txt = replace_once(
        txt,
        '    updateBestRecordUI();\n  }\n\n  function updateBestRecordUI()',
        '    try { RIG2.decorateCharSelect(); } catch (e) {} // [RIG2] 立绘与小队标签\n    updateBestRecordUI();\n  }\n\n  function updateBestRecordUI()',
        'char_select_decorate',
    )

    # 11. P1-② 2D 房主/单人敌人按 y 排序 + 地面影子统一垫底
    txt = replace_once(
        txt,
        '''    // 7. 敌人（从 Sprite Sheet 渲染 + Godot 式一跳一跳挤压拉伸程序化动画）
    let activeBoss = null;
    for (const en of game.enemies) {
      if (en.boss) activeBoss = en;
      if (!en.boss && !(en.kind === 'charger' && en.aiState === 'windup') && !PERF1.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue; // [PERF1]
      drawEnemy(en, t);
    }''',
        '''    // 7. 敌人（[RIG2] P1-② 按 y 坐标零分配插入排序 + 脚底影子统一垫底）
    let activeBoss = null, _enN = 0;
    for (let _ei = 0; _ei < game.enemies.length; _ei++) {
      const en = game.enemies[_ei];
      if (en.boss) activeBoss = en;
      if (!en.boss && !(en.kind === 'charger' && en.aiState === 'windup') && !PERF1.vis(en.x, en.y, en.kind === 'bomber' ? 120 : (en.radius || 16) * 3 + 48)) continue; // [PERF1]
      _r2EnSort[_enN++] = en;
    }
    if (RIG2.on && _enN > 1) RIG2.sortByY(_r2EnSort, _enN, _r2GetEnY);
    if (RIG2.on && _enN > 0) {
      ctx.fillStyle = 'rgba(0,0,0,0.38)';
      for (let _ei = 0; _ei < _enN; _ei++) {
        const en = _r2EnSort[_ei];
        if (_glOn && !PIXI1.isTopEnemy(en)) continue;
        ctx.beginPath(); ctx.ellipse(en.x, en.y + en.radius * 0.86, en.radius * 0.88, en.radius * 0.34, 0, 0, Math.PI * 2); ctx.fill();
      }
      RIG2.skipEnShadow = true;
    }
    for (let _ei = 0; _ei < _enN; _ei++) drawEnemy(_r2EnSort[_ei], t);
    RIG2.skipEnShadow = false;''',
        'host_2d_enemy_ysort',
    )

    # drawEnemy 内按 RIG2.skipEnShadow 跳过重复影子
    txt = replace_once(
        txt,
        '''    // 地面影子
    ctx.fillStyle = 'rgba(0,0,0,0.38)';
    ctx.beginPath(); ctx.ellipse(0, en.radius * 0.86, en.radius * 0.88, en.radius * 0.34, 0, 0, Math.PI * 2); ctx.fill();''',
        '''    // 地面影子（[RIG2] P1-② 统一垫底时跳过单怪重复绘影）
    if (!RIG2.skipEnShadow) {
      ctx.fillStyle = 'rgba(0,0,0,0.38)';
      ctx.beginPath(); ctx.ellipse(0, en.radius * 0.86, en.radius * 0.88, en.radius * 0.34, 0, 0, Math.PI * 2); ctx.fill();
    }''',
        'drawenemy_skip_shadow',
    )

    # 12. P1-② 2D 客机敌人按 y 排序 + 影子垫底
    txt = replace_once(
        txt,
        '''      for (const en of (sn.e || [])) {
        const ie = net.interpEnemies[en[0]];
        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];
        if (en[6] && en[6].length && PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) S2.drawEnemyAffixes(ctx, ex, ey, en[4] || 18, en[6], 0, false, false); // [S2]
        if (_glOn && !PIXI1.isTopEnemyKind(en[1])) continue; // [PIXI1]
        if (!PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) continue; // [PERF1]
        let _feelTint = null; // [FEEL1] 客机受击纯白帧
        if (FEEL1.on && ie && ie._wf > 0) { ie._wf--; _feelTint = '#ffffff'; }
        if (window.AnimUpgrade && AnimUpgrade.enabled) {
          AnimUpgrade.drawClientEnemy(ctx, en[1], ex, ey, en[4], t, drawHandSprite, _feelTint);
        } else {
          ctx.save(); ctx.translate(ex, ey);
          drawHandSprite('en_' + en[1], en[4] * 2.8, _feelTint);
          ctx.restore();
        }
      }''',
        '''      let _cenN = 0; // [RIG2] P1-② 客机敌人本地 y-sort + 统一垫底影子
      for (const en of (sn.e || [])) {
        const ie = net.interpEnemies[en[0]];
        const ex = ie ? ie.rx : en[2], ey = ie ? ie.ry : en[3];
        if (en[6] && en[6].length && PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) S2.drawEnemyAffixes(ctx, ex, ey, en[4] || 18, en[6], 0, false, false); // [S2]
        if (_glOn && !PIXI1.isTopEnemyKind(en[1])) continue; // [PIXI1]
        if (!PERF1.vis(ex, ey, (en[4] || 20) * 3 + 48)) continue; // [PERF1]
        let o = _r2CEnSort[_cenN]; if (!o) { o = { en: null, ie: null, ex: 0, ey: 0 }; _r2CEnSort[_cenN] = o; }
        o.en = en; o.ie = ie; o.ex = ex; o.ey = ey; _cenN++;
      }
      if (RIG2.on && _cenN > 1) RIG2.sortByY(_r2CEnSort, _cenN, _r2GetCEnY);
      if (RIG2.on && _cenN > 0) {
        ctx.fillStyle = 'rgba(0,0,0,0.34)';
        for (let _ci = 0; _ci < _cenN; _ci++) {
          const o = _r2CEnSort[_ci], er = o.en[4] || 18;
          ctx.beginPath(); ctx.ellipse(o.ex, o.ey + er * 0.86, er * 0.86, er * 0.32, 0, 0, Math.PI * 2); ctx.fill();
        }
      }
      for (let _ci = 0; _ci < _cenN; _ci++) {
        const o = _r2CEnSort[_ci], en = o.en, ie = o.ie, ex = o.ex, ey = o.ey;
        let _feelTint = null; // [FEEL1] 客机受击纯白帧
        if (FEEL1.on && ie && ie._wf > 0) { ie._wf--; _feelTint = '#ffffff'; }
        if (window.AnimUpgrade && AnimUpgrade.enabled) {
          AnimUpgrade.drawClientEnemy(ctx, en[1], ex, ey, en[4], t, drawHandSprite, _feelTint);
        } else {
          ctx.save(); ctx.translate(ex, ey);
          drawHandSprite('en_' + en[1], en[4] * 2.8, _feelTint);
          ctx.restore();
        }
      }''',
        'client_2d_enemy_ysort',
    )

    # 13. 客机玩家与房主队友：RIG2 就绪时交由 RIG2 统一绘制 1–6 手 + 武器 + 道具叠穿
    txt = replace_once(
        txt,
        '''        const wpns = pl[12] || [];
        for (let wi = 0; wi < wpns.length; wi++) {
          const [wid, wtier, wang] = wpns[wi];
          const oA = (Math.PI * 2 * wi) / Math.max(1, wpns.length) - Math.PI / 2;
          ctx.save(); ctx.translate(Math.cos(oA) * 37, Math.sin(oA) * 37); ctx.rotate(wang);
          drawOrbitAura(wtier, t);
          if (Math.cos(wang) < 0) ctx.scale(1, -1);
          drawHandSprite(weaponDrawKey(wid, wtier), 45);
          ctx.restore();
        }
        const _prevRx = ip ? (ip._lastRx ?? px) : px;
        const _prevRy = ip ? (ip._lastRy ?? py) : py;
        const _moved = Math.hypot(px - _prevRx, py - _prevRy) > 0.35;
        if (ip) {
          ip._lastRx = px; ip._lastRy = py;
          if (_moved) ip._walkPhase = (ip._walkPhase || 0) + 0.24;
        }
        const _wp = ip ? (ip._walkPhase || 0) : t * 8;
        const _pItems = (pl[0] === net.mySlot && game.items && game.items.length > 0) ? game.items : (pl[13] || []);
        if (window.PotatoGameRig && PotatoGameRig.has(pl[1])) {
          const stW = (wpns || []).map(w => ({ id: w[0], tier: w[1], angle: w[2] }));
          const _cb1H = cb1HfOf(pl[0]); // [B9] 受击闪红 + 无敌闪烁
          rigDrawHero(ctx, pl[1], 0, 0, { hat4: raHatSlot(pl[0], pl[1]), // [RETART]
            facing: pl[4] || 1, moving: _moved, walkPhase: _wp, t: t,
            items: _pItems, weapons: stW, skipWeapons: true, hitFlash: _cb1H.flash, invuln: _cb1H.inv
          }, _cb1H.flash > 0 ? 'rgba(255,70,70,0.65)' : null);
        }''',
        '''        const wpns = pl[12] || [];
        const _r2ClOk = RIG2.on && RIG2.has(pl[1]) && !!RIG2.getPack(pl[1]); // [RIG2]
        if (!_r2ClOk) {
          for (let wi = 0; wi < wpns.length; wi++) {
            const [wid, wtier, wang] = wpns[wi];
            const oA = (Math.PI * 2 * wi) / Math.max(1, wpns.length) - Math.PI / 2;
            ctx.save(); ctx.translate(Math.cos(oA) * 37, Math.sin(oA) * 37); ctx.rotate(wang);
            drawOrbitAura(wtier, t);
            if (Math.cos(wang) < 0) ctx.scale(1, -1);
            drawHandSprite(weaponDrawKey(wid, wtier), 45);
            ctx.restore();
          }
        }
        const _prevRx = ip ? (ip._lastRx ?? px) : px;
        const _prevRy = ip ? (ip._lastRy ?? py) : py;
        const _moved = Math.hypot(px - _prevRx, py - _prevRy) > 0.35;
        if (ip) {
          ip._lastRx = px; ip._lastRy = py;
          if (_moved) ip._walkPhase = (ip._walkPhase || 0) + 0.24;
        }
        const _wp = ip ? (ip._walkPhase || 0) : t * 8;
        const _pItems = (RIG2.remoteEq && RIG2.remoteEq[pl[0]]) || ((pl[0] === net.mySlot && game.items && game.items.length > 0) ? game.items : (pl[13] || []));
        if (_r2ClOk || (window.PotatoGameRig && PotatoGameRig.has(pl[1]))) {
          const stW = (wpns || []).map(w => ({ id: w[0], tier: w[1], angle: w[2] }));
          const _cb1H = cb1HfOf(pl[0]); // [B9] 受击闪红 + 无敌闪烁
          rigDrawHero(ctx, pl[1], 0, 0, { hat4: raHatSlot(pl[0], pl[1]), // [RETART][RIG2]
            facing: pl[4] || 1, moving: _moved, walkPhase: _wp, t: t,
            items: _pItems, weapons: stW, skipWeapons: !_r2ClOk, hitFlash: _cb1H.flash, invuln: _cb1H.inv,
            entRef: ip, slotId: pl[0], isLocal: pl[0] === net.mySlot, lowHp: (pl[6] > 0 && pl[5] / pl[6] <= 0.30)
          }, _cb1H.flash > 0 ? 'rgba(255,70,70,0.65)' : null);
        }''',
        'client_player_rig2',
    )

    txt = replace_once(
        txt,
        '''          const wc = al.weapons.length;
          for (let i = 0; i < wc; i++) {
            const wInst = al.weapons[i];
            const oA = (Math.PI * 2 * i) / Math.max(1, wc) - Math.PI / 2;
            ctx.save(); ctx.translate(Math.cos(oA) * 36, Math.sin(oA) * 36); ctx.rotate(wInst.angle);
            drawOrbitAura(wInst.tier, t);
            if (Math.cos(wInst.angle) < 0) ctx.scale(1, -1);
            drawHandSprite(weaponDrawKey(wInst.id, wInst.tier), 44);
            ctx.restore();
          }
          const movingAl = Math.hypot(al.vx || 0, al.vy || 0) > 15;
          if (window.PotatoGameRig && PotatoGameRig.has(al.charId)) {
            rigDrawHero(ctx, al.charId, 0, 0, { hat4: raHatSlot(al.slot, al.charId), // [RETART]
              facing: al.facing || 1, moving: movingAl, walkPhase: al.walkPhase, t: t,
              hitFlash: al.hitFlash, items: al.items, weapons: al.weapons, skipWeapons: true,
              charColor: (CHARACTERS.find(c => c.id === al.charId) || {}).color
            }, al.hitFlash > 0 ? 'rgba(255,70,70,0.65)' : null);
          }''',
        '''          const _r2AlOk = RIG2.on && RIG2.has(al.charId) && !!RIG2.getPack(al.charId); // [RIG2]
          if (!_r2AlOk) {
            const wc = al.weapons.length;
            for (let i = 0; i < wc; i++) {
              const wInst = al.weapons[i];
              const oA = (Math.PI * 2 * i) / Math.max(1, wc) - Math.PI / 2;
              ctx.save(); ctx.translate(Math.cos(oA) * 36, Math.sin(oA) * 36); ctx.rotate(wInst.angle);
              drawOrbitAura(wInst.tier, t);
              if (Math.cos(wInst.angle) < 0) ctx.scale(1, -1);
              drawHandSprite(weaponDrawKey(wInst.id, wInst.tier), 44);
              ctx.restore();
            }
          }
          const movingAl = Math.hypot(al.vx || 0, al.vy || 0) > 15;
          if (_r2AlOk || (window.PotatoGameRig && PotatoGameRig.has(al.charId))) {
            rigDrawHero(ctx, al.charId, 0, 0, { hat4: raHatSlot(al.slot, al.charId), // [RETART][RIG2]
              facing: al.facing || 1, moving: movingAl, walkPhase: al.walkPhase, t: t,
              hitFlash: al.hitFlash, items: al.items, weapons: al.weapons, skipWeapons: !_r2AlOk,
              entRef: al, slotId: al.slot, isLocal: false, lowHp: (al.maxHp > 0 && al.hp / al.maxHp <= 0.30),
              charColor: (CHARACTERS.find(c => c.id === al.charId) || {}).color
            }, al.hitFlash > 0 ? 'rgba(255,70,70,0.65)' : null);
          }''',
        'host_ally_rig2',
    )

    # 14. 冲刺残影兼容全部 15 个 RIG2 角色
    txt = replace_once(
        txt,
        'if (window.PotatoGameRig && PotatoGameRig.has(dg.charId)) {',
        'if (RIG2.has(dg.charId) || (window.PotatoGameRig && PotatoGameRig.has(dg.charId))) { // [RIG2]',
        'dash_ghost_rig2',
    )

    # 15. RIG2 启用时禁止 ANIMFW 自动下载 81MB 旧序列帧 PNG（保留 ?rig2=0 完整回退）
    txt = replace_once(
        txt,
        "    function boot() {\n      if (mode === 'off') return;",
        "    function boot() {\n      if (mode === 'off' || (typeof RIG2 !== 'undefined' && RIG2.on)) return; // [RIG2] 省去 81MB 旧序列帧下载",
        'animfw_skip_when_rig2',
    )

    # 16. rigDrawHero 优先走 RIG2（覆盖全部 15 角色、灵魂/尸体/复活金身、D33/D34）
    txt = replace_once(
        txt,
        '''  function rigDrawHero(ctx, charId, x, y, st, tint, size) {
    if (window.__FORCE_SPRITE) return false;
    if (!(window.PotatoGameRig && PotatoGameRig.has(charId))) return false;
    if (REV) { const _ro = REV.rigOverride(st); if (_ro) { if (_ro.tint) tint = _ro.tint; if (_ro.poseFn) st.poseFn = _ro.poseFn; if (_ro.invuln != null) st.invuln = _ro.invuln; if (_ro.facing) st.facing = _ro.facing; } }''',
        '''  function rigDrawHero(ctx, charId, x, y, st, tint, size) {
    if (window.__FORCE_SPRITE) return false;
    if (REV && st) { const _ro = REV.rigOverride(st); if (_ro) { if (_ro.tint) tint = _ro.tint; if (_ro.poseFn) st.poseFn = _ro.poseFn; if (_ro.invuln != null) st.invuln = _ro.invuln; if (_ro.facing) st.facing = _ro.facing; } }
    if (RIG2.on && RIG2.has(charId)) { // [RIG2] 15 特工全员 9 层部件渲染
      const _isSoul = (tint === BF1.SOUL_TINT);
      const _isCorpse = (tint === 'rgba(110,110,125,0.45)');
      if (RIG2.drawHero(ctx, charId, x, y, st, tint, size, {
        imgs: HAND_DRAWN_IMGS, weaponDrawKey, WEAPONS, FEEL1, drawOrbitAura,
        isSoul: _isSoul, isCorpse: _isCorpse
      })) {
        if (_isSoul && BF1.soul) BF1.st.soul++;
        return true;
      }
    }
    if (!(window.PotatoGameRig && PotatoGameRig.has(charId))) return false;''',
        'rig_draw_hero_hook',
    )

    # 17. drawPotato：RIG2 就绪时跳过双层影子并传完整状态（15 角色含 S3 6 新角全生效）
    txt = replace_once(
        txt,
        '''    // 地面影子（跳跃时随高度缩小，增强立体感）
    const shScale = 1 - hopSin * 0.22;
    ctx.fillStyle = 'rgba(0,0,0,0.42)';
    ctx.beginPath();
    ctx.ellipse(0, 22, 20 * shScale, 7.5 * shScale, 0, 0, Math.PI * 2);
    ctx.fill();
    if (FEEL1.on) FEEL1.applyLean(ctx, FEEL1.leanOf(game.weapons)); // [FEEL1] 开火后仰：只偏移绘制，影子不动

    const _rigOk = window.PotatoGameRig && PotatoGameRig.has(game.char.id);
    if (_rigOk) {
      if (game.char.id === 'detective' && p.skateTime > 0) {
        ctx.save();
        ctx.translate(0, 18);
        ctx.scale(p.facing, 1);
        drawHandSprite('detective_board', 56);
        ctx.restore();
      }
      const heroTint = p.hitFlash > 0 ? 'rgba(255, 70, 70, 0.65)' : null;
      const maxSwing = Math.max(0, ...game.weapons.map(w => w.swingAnim || 0));
      rigDrawHero(ctx, game.char.id, 0, 0, {
        facing: p.facing,
        moving: moving,
        walkPhase: p.walkPhase,
        t: t,
        hitFlash: p.hitFlash,
        invuln: p.invuln,
        dashTime: p.dashTime,
        items: game.items,
        weapons: game.weapons,
        slash: maxSwing,
        charColor: game.char.color,
        ult: !!game._rigUlt
      }, heroTint);
      ctx.restore();
      return;
    }''',
        '''    const _r2Ready = RIG2.on && RIG2.has(game.char.id) && !!RIG2.getPack(game.char.id); // [RIG2]
    if (!_r2Ready) {
      // 地面影子（跳跃时随高度缩小，增强立体感；RIG2 自带脚底原点影子）
      const shScale = 1 - hopSin * 0.22;
      ctx.fillStyle = 'rgba(0,0,0,0.42)';
      ctx.beginPath();
      ctx.ellipse(0, 22, 20 * shScale, 7.5 * shScale, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    if (FEEL1.on) FEEL1.applyLean(ctx, FEEL1.leanOf(game.weapons)); // [FEEL1] 开火后仰：只偏移绘制，影子不动

    const _rigOk = _r2Ready || (window.PotatoGameRig && PotatoGameRig.has(game.char.id));
    if (_rigOk) {
      if (game.char.id === 'detective' && p.skateTime > 0) {
        ctx.save();
        ctx.translate(0, 18);
        ctx.scale(p.facing, 1);
        drawHandSprite('detective_board', 56);
        ctx.restore();
      }
      const heroTint = p.hitFlash > 0 ? 'rgba(255, 70, 70, 0.65)' : null;
      const maxSwing = Math.max(0, ...game.weapons.map(w => w.swingAnim || 0));
      const _effMaxHp = (typeof getEffectiveStats === 'function' ? getEffectiveStats().maxHp : p.maxHp) || 20;
      rigDrawHero(ctx, game.char.id, 0, 0, {
        facing: p.facing,
        moving: moving,
        walkPhase: p.walkPhase,
        t: t,
        hitFlash: p.hitFlash,
        invuln: p.invuln,
        dashTime: p.dashTime,
        items: game.items,
        weapons: game.weapons,
        slash: maxSwing,
        charColor: game.char.color,
        ult: !!game._rigUlt,
        entRef: p,
        slotId: 0,
        isLocal: true,
        critUntil: p._r2CritT || 0,
        happyUntil: p._r2HappyT || 0,
        lowHp: (p.hp > 0 && p.hp / _effMaxHp <= 0.30)
      }, heroTint);
      ctx.restore();
      return;
    }''',
        'draw_potato_rig2',
    )

    # 18. 联机快照新增可选字段 ap / eq，客机接收解析（老客机/老房主忽略）
    txt = replace_once(
        txt,
        '      ...cb1SnapFields() // [CHARS_B1] 可选：tp 炮台 / dc 客机冲刺冷却 / su 嫌犯 / cr 护盾+瞄准 / cx 连锁爆炸特效\n    };',
        '      ap: RIG2.buildNetAp(game.char.id, game.allies), // [RIG2] 可选外观同步，旧客机忽略\n'
        '      eq: RIG2.buildNetEq(game.items, game.allies), // [RIG2] 可选道具顺序，旧客机忽略\n'
        '      ...cb1SnapFields() // [CHARS_B1] 可选：tp 炮台 / dc 客机冲刺冷却 / su 嫌犯 / cr 护盾+瞄准 / cx 连锁爆炸特效\n    };',
        'coop_snap_ap_eq',
    )
    txt = replace_once(
        txt,
        '    cb1ClientSnap(data); // [CHARS_B1]',
        '    cb1ClientSnap(data); // [CHARS_B1]\n    try { RIG2.onClientSnap(data); } catch (e) {} // [RIG2]',
        'coop_client_ap_eq',
    )

    # 19. 选角右侧详情大头像(#lfSelHead)与联机房间槽位头像接入 RIG2 实时立绘
    txt = replace_once(
        txt,
        "let url = ''; try { url = HAND_DRAWN_URLS['hero_' + ch.id] || getCharPortraitDataURL(ch.id); } catch (e) {}",
        "let url = ''; try { url = (RIG2.on && RIG2.getPortraitDataURL(ch.id)) || HAND_DRAWN_URLS['hero_' + ch.id] || getCharPortraitDataURL(ch.id); } catch (e) {} // [RIG2]",
        'selhead_rig2_portrait',
    )
    txt = replace_once(
        txt,
        "        const src = HAND_DRAWN_URLS['hero_' + m.charId] || '';",
        "        const src = (RIG2.on && RIG2.getPortraitDataURL(m.charId, m.ap || null)) || HAND_DRAWN_URLS['hero_' + m.charId] || ''; // [RIG2]",
        'lobby_slot_rig2_portrait',
    )

    out_idx.write_text(txt, encoding='utf-8')

    # 语法检查
    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True)
    subprocess.run(['node', '--check', str(out_dir / 'rig2' / 'potato-rig2.js')], check=True)
    subprocess.run(['node', '--check', str(out_dir / 'rig2' / 'rig2-bridge.js')], check=True)

    new_md5 = md5_of(out_idx)
    print(f'[apply_rig2] OK: {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5})')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_v201'))
    ap.add_argument('--out', default=str(ROOT / 'release_rig2'))
    a = ap.parse_args()
    build(pathlib.Path(a.src), pathlib.Path(a.out))


if __name__ == '__main__':
    main()
