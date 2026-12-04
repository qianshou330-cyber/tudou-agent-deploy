#!/usr/bin/env python3
"""[CNY1] 2027 丁未羊年新春主题 + 新春商店 + 福气铜钱 + 头像框称号 + 武器外观补丁生成器
（release_rig2 -> release_cny1 = v2.1.0 候选）。

严格遵循 AGENTS.md §3 补丁规范（URL 开关 ?cny1=0 一键回退）：
  1. 基线 md5 白名单校验（release_rig2: 593d1f8f632a550008a34a0df445a981）；
  2. 复制 cny/cny1-audio.js 与 cny/cny1-core.js 到 <out>/cny/；
  3. 同步更新 PN1 内置更新简报数据并生成 <out>/version.json（v2.1.0, theme=cny, glRollout=0.1）；
  4. 与 THEME1 无缝协同（保持 test_theme1.py 8/8 全部兼容），自动按北京时间切瑞雪迎春 / 红火新春 / 除夕烟花夜 / 延展期；
  5. 接入战斗地表 P1-④ 低对比暖褐暗纹烘焙、波次/通关/每日/成就福气铜钱结算（战中零写盘）、
     击杀「福」字碎屑、2D 与 WebGL 双模红包/爆竹纯外观子弹、D38 联机房间与排行榜头像框/称号显示。

用法：
  python3 tools/apply_cny1.py --src release_rig2 --out release_cny1
"""
import argparse, gzip, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    '593d1f8f632a550008a34a0df445a981',  # release_rig2
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_cny1] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


def copy_cny_assets(out_dir: pathlib.Path):
    dst = out_dir / 'cny'
    dst.mkdir(parents=True, exist_ok=True)
    for fn in ('cny1-audio.js', 'cny1-core.js'):
        src = ROOT / 'cny' / fn
        if not src.is_file():
            raise RuntimeError(f'[apply_cny1] 缺少脚本：{src}')
        shutil.copy2(src, dst / fn)


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_cny1] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_cny1] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_cny1] 基线 md5 不在白名单：{h}')

    # 先校验并生成最新 patch_notes 数据
    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))
    if not notes_data.get('versions') or notes_data['versions'][0].get('ver') != '2.1.0':
        raise SystemExit('[apply_cny1] patch_notes/notes.json 顶部版本不是 2.1.0')

    shutil.copytree(src_dir, out_dir)
    copy_cny_assets(out_dir)

    # 生成 release_cny1/version.json 与 docs/CHANGELOG_PLAYER.md
    subprocess.run(
        [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', str(out_dir / 'version.json')],
        check=True, cwd=str(ROOT),
    )

    out_idx = out_dir / 'index.html'
    txt = out_idx.read_text(encoding='utf-8')

    # 1. 引入 cny/cny1-audio.js 与 cny/cny1-core.js
    txt = replace_once(
        txt,
        '<script src="rig2/rig2-bridge.js"></script><!-- [RIG2] -->',
        '<script src="rig2/rig2-bridge.js"></script><!-- [RIG2] -->\n'
        '<script src="cny/cny1-audio.js"></script><!-- [CNY1] -->\n'
        '<script src="cny/cny1-core.js"></script><!-- [CNY1] -->',
        'inject_cny1_scripts',
    )

    # 2. 初始化 CNY1 运行时单例（紧跟 window.__rig2 = RIG2;）
    cny_init = (
        '  try { window.__rig2 = RIG2; } catch (e) {}\n'
        '  // ===== [CNY1] 2027 丁未羊年新春主题 + 新春商店 + 福气铜钱运行时 =====\n'
        '  const CNY1 = (window.CNY1Core ? window.CNY1Core.create({\n'
        '    getSelectedChar: () => (typeof selectedCharId !== \'undefined\' ? selectedCharId : \'balanced\'),\n'
        '    syncDecor: (frame, title) => {\n'
        '      try {\n'
        '        if (typeof LbApi !== \'undefined\' && LbApi._decorReady && typeof lbFetch === \'function\') {\n'
        '          lbFetch(\'/decor\', { method: \'POST\', body: JSON.stringify({ playerId: lbPlayerId(), frame, title }) }).catch(() => {});\n'
        '        }\n'
        '      } catch (e) {}\n'
        '    }\n'
        '  }) : {\n'
        '    on: false, phase: \'off\', apply: () => {}, applyRemote: () => {}, isFestiveActive: () => false,\n'
        '    merchantFestive: () => false, onRunStart: () => {}, onWaveFinish: () => 0, onRunEnd: () => 0,\n'
        '    bakeArenaDecals: () => {}, getWeaponSkin: () => \'\', drawBulletSkin: () => false, onEnemyKill: () => {},\n'
        '    lbDecor: () => ({ frame: \'\', title: \'\' }), renderTitlePill: () => \'\', frameCss: () => \'\', getCosmeticsForRig: () => ({})\n'
        '  });\n'
        '  try { window.__cny1 = CNY1; } catch (e) {}\n'
    )
    txt = replace_once(
        txt,
        '  try { window.__rig2 = RIG2; } catch (e) {}\n',
        cny_init,
        'init_cny1_instance',
    )

    # 3. 更新 PN1 内置 DATA 为 v2.1.0 + 防止开着新春商店时自动弹公告
    old_pn_marker = '    const DATA = {"theme": "winter", "glRollout": 0.1,'
    idx_s = txt.find(old_pn_marker)
    if idx_s < 0:
        raise RuntimeError('[apply_cny1] 未找到 PN1 DATA 起点')
    idx_e = txt.find(';\n', idx_s)
    if idx_e < 0:
        raise RuntimeError('[apply_cny1] 未找到 PN1 DATA 终点')
    old_pn_line = txt[idx_s:idx_e + 1]
    new_pn_line = '    const DATA = ' + json.dumps(notes_data, ensure_ascii=False) + ';'
    txt = replace_once(txt, old_pn_line, new_pn_line, 'pn1_update_data')

    txt = replace_once(
        txt,
        "const blocking = ['guideOverlay', 'lobbyOverlay', 'paSettingsOverlay', 'lbOverlay', 'm6DailyOverlay', 'm6CodexOverlay', 'cb1TasksOverlay'];",
        "const blocking = ['guideOverlay', 'lobbyOverlay', 'paSettingsOverlay', 'lbOverlay', 'm6DailyOverlay', 'm6CodexOverlay', 'cb1TasksOverlay', 'cnyShopOverlay']; /* [CNY1] */",
        'pn1_blocking_cny_shop',
    )

    # 4. THEME1 与 CNY1 协同（严格保持 test_theme1.py 8/8 全部兼容）
    txt = replace_once(
        txt,
        '      syncSettingsBtn();\n    }\n\n    function init() {',
        '      syncSettingsBtn();\n      try { if (typeof CNY1 !== \'undefined\') CNY1.apply(); } catch (e) {} /* [CNY1] */\n    }\n\n    function init() {',
        'theme1_apply_sync_cny',
    )
    txt = replace_once(
        txt,
        "applyRemote(th) { if (th === 'winter' || th === 'off') { remoteTheme = th; apply(); } },",
        "applyRemote(th) { if (th === 'cny') { remoteTheme = 'winter'; apply(); try { if (typeof CNY1 !== 'undefined') CNY1.applyRemote('cny'); } catch (e) {} } else if (th === 'winter' || th === 'off') { remoteTheme = th; apply(); try { if (typeof CNY1 !== 'undefined') CNY1.applyRemote(th); } catch (e) {} } }, /* [CNY1] */",
        'theme1_remote_cny',
    )

    # 5. 战斗地表烘焙 P1-④ 极低对比暖褐暗纹（绝不用大红/亮金）
    txt = replace_once(
        txt,
        '    arenaTex = c;\n  }',
        '    try { CNY1.bakeArenaDecals(g, HALF_ARENA); c._cnyPhase = CNY1.phase; } catch (e) {} // [CNY1] P1-④\n    arenaTex = c;\n  }',
        'arena_bake_cny_decals',
    )

    # 6. 波次开始/结束、结算、击杀钩子（福气铜钱 + 击杀「福」碎屑 + 地表阶段变化重建）
    txt = replace_once(
        txt,
        '    if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} try { PERF3.predecodeRun(game && game.char && game.char.id); } catch (e) {} try { RIG2.predecodeRun(game && game.char && game.char.id, (game && game.allies || []).map(a => a.charId)); } catch (e) {} } // [PERF1][GFXM4][PERF3][RIG2]',
        '    if (waveNum === 1 || !PERF1.active) { PERF1.onRunStart(); try { GFXM4.Q2.onRunStart(); } catch (e) {} try { PERF3.predecodeRun(game && game.char && game.char.id); } catch (e) {} try { RIG2.predecodeRun(game && game.char && game.char.id, (game && game.allies || []).map(a => a.charId)); } catch (e) {} if (waveNum === 1) { try { CNY1.onRunStart(); } catch (e) {} } } // [PERF1][GFXM4][PERF3][RIG2][CNY1]\n'
        '    if (arenaTex && arenaTex._cnyPhase !== CNY1.phase) arenaTex = null; // [CNY1] 节日阶段切换时重烘焙地表',
        'cny_on_run_start',
    )
    txt = replace_once(
        txt,
        '    try { M8.onWaveFinish(game.wave); } catch (e) {} /* [CHAR_RULE] */',
        '    try { M8.onWaveFinish(game.wave); } catch (e) {} /* [CHAR_RULE] */\n'
        '    try { CNY1.onWaveFinish(game.wave, (typeof M8 !== \'undefined\' && M8.curDanger) ? M8.curDanger() : ((game.diff && game.diff.id) || 0)); } catch (e) {} /* [CNY1] */',
        'cny_on_wave_finish',
    )
    txt = replace_once(
        txt,
        '    try { M6.onGameEnd(victory); } catch (e) {} // [M6]',
        '    try { M6.onGameEnd(victory); } catch (e) {} // [M6]\n'
        '    try { CNY1.onRunEnd(victory, (typeof M8 !== \'undefined\' && M8.curDanger) ? M8.curDanger() : ((game && game.diff && game.diff.id) || 0), !!(game && game._m6Daily)); } catch (e) {} // [CNY1]',
        'cny_on_run_end',
    )
    txt = replace_once(
        txt,
        '    try { M6.onEnemyKill(enemy); } catch (e) {} // [M6]',
        '    try { M6.onEnemyKill(enemy); } catch (e) {} // [M6]\n'
        '    try { CNY1.onEnemyKill(enemy, addFloatText); } catch (e) {} // [CNY1]',
        'cny_on_enemy_kill',
    )

    # 7. 新春武器外观子弹（2D + WebGL 双模生效，纯视觉零数值，未装备时 0 额外开销）
    # 7a. PIXI1 GL 客机：若存在武器外观则交由 2D 顶层绘制
    txt = replace_once(
        txt,
        '          const bs = netObj.remoteSnap.b || [];\n'
        '          for (let i = 0; i < bs.length; i++) {',
        '          const _cnyCliW = (typeof CNY1 !== \'undefined\' && CNY1.getWeaponSkin) ? CNY1.getWeaponSkin((typeof RIG2 !== \'undefined\' && RIG2.remoteAp) ? RIG2.remoteAp[0] : null) : \'\'; // [CNY1]\n'
        '          const bs = _cnyCliW ? [] : (netObj.remoteSnap.b || []);\n'
        '          for (let i = 0; i < bs.length; i++) {',
        'cny_gl_client_bullet_skip',
    )
    # 7b. PIXI1 GL 房主：若本地装备武器外观，非激光子弹交由 2D 顶层绘制（激光照常走 GL）
    txt = replace_once(
        txt,
        '          const bs = gObj.bullets || [];\n'
        '          for (let i = 0; i < bs.length; i++) {\n'
        '            const b = bs[i];\n'
        '            if (!b.isLaser && !perf1Obj.vis(b.x, b.y, 56)) continue;',
        '          const _cnyHostW = (typeof CNY1 !== \'undefined\' && CNY1.getWeaponSkin) ? CNY1.getWeaponSkin() : \'\'; // [CNY1]\n'
        '          const bs = gObj.bullets || [];\n'
        '          for (let i = 0; i < bs.length; i++) {\n'
        '            const b = bs[i];\n'
        '            if (_cnyHostW && !b.isLaser) continue; // [CNY1] 顶层 2D 画纯外观红包/爆竹\n'
        '            if (!b.isLaser && !perf1Obj.vis(b.x, b.y, 56)) continue;',
        'cny_gl_host_bullet_skip',
    )
    # 7c. 2D 客机玩家子弹（GL 开启且装备武器外观时也走此循环补画皮肤弹丸）
    txt = replace_once(
        txt,
        '      for (const b of (_glOn ? [] : (sn.b || []))) { // [PIXI1]\n'
        '        if (!PERF1.vis(b[0], b[1], 48)) continue; // [PERF1]',
        '      const _cnyCliWS = CNY1.getWeaponSkin(RIG2.remoteAp && RIG2.remoteAp[0]); // [CNY1]\n'
        '      for (const b of ((_glOn && !_cnyCliWS) ? [] : (sn.b || []))) { // [PIXI1][CNY1]\n'
        '        if (!PERF1.vis(b[0], b[1], 48)) continue; // [PERF1]\n'
        '        if (_cnyCliWS && CNY1.drawBulletSkin(ctx, b[0], b[1], b[6] || 0, b[3] || 4, b[4] || 1, t, false, _cnyCliWS)) continue; // [CNY1]',
        'cny_2d_client_bullet_skin',
    )
    # 7d. 2D 房主玩家子弹（GL 开启且装备武器外观时仅补画非激光皮肤弹丸）
    txt = replace_once(
        txt,
        '    for (const b of (_glOn ? [] : game.bullets)) { // [PIXI1]\n'
        '      if (!b.isLaser && !PERF1.vis(b.x, b.y, 56)) continue; // [PERF1]\n'
        '      const ang = Math.atan2(b.vy, b.vx);',
        '    const _cnyHostWS = CNY1.getWeaponSkin(); // [CNY1]\n'
        '    for (const b of ((_glOn && !_cnyHostWS) ? [] : game.bullets)) { // [PIXI1][CNY1]\n'
        '      if (_glOn && b.isLaser) continue; // [CNY1] GL 模式激光已在下层批处理\n'
        '      if (!b.isLaser && !PERF1.vis(b.x, b.y, 56)) continue; // [PERF1]\n'
        '      const ang = Math.atan2(b.vy, b.vx);\n'
        '      if (_cnyHostWS && !b.isLaser && CNY1.drawBulletSkin(ctx, b.x, b.y, ang, b.radius, b.tier, t, false, _cnyHostWS)) continue; // [CNY1]',
        'cny_2d_host_bullet_skin',
    )

    # 8. D38 排行榜：LbApi._decorReady 标志 + 周榜/每日榜 payload 附加 frame/title + 渲染头像框与称号
    txt = replace_once(
        txt,
        '        if (r && !r.error) { LbApi.available = true; return Object.assign({ playerId: pid }, r); }',
        '        if (r && !r.error) { LbApi.available = true; LbApi._decorReady = !!(r.consent && r.cityId); return Object.assign({ playerId: pid }, r); } // [CNY1]',
        'cny_lb_decor_ready',
    )
    txt = replace_once(
        txt,
        '        cleared20: !!(victory || wave >= 20), endedAt: Date.now()\n      })); /* [DANGER] */',
        '        cleared20: !!(victory || wave >= 20), endedAt: Date.now(),\n        ...CNY1.lbDecor()\n      })); /* [DANGER][CNY1] */',
        'cny_lb_collect_run',
    )
    txt = replace_once(
        txt,
        '        mutId: (spec.mut && spec.mut.id) || \'\', /* [M7_AUDIT] P1-1 */\n'
        '        cleared20: !!victory\n      };',
        '        mutId: (spec.mut && spec.mut.id) || \'\', /* [M7_AUDIT] P1-1 */\n'
        '        cleared20: !!victory,\n'
        '        ...CNY1.lbDecor()\n      }; /* [CNY1] */',
        'cny_m6_submit_daily',
    )
    txt = replace_once(
        txt,
        '${rows.length ? rows.map((p, i) => `<div class="lb-row${b.me && p.player_id === (window.__lbPid || \'\') ? \' me\' : \'\'}"><span class="name">${i + 1}. ${p.name || \'特工\'}</span><span class="score cyan">${lbFmt(p.contrib)}</span></div>`).join(\'\') : \'<div class="lb-empty">本城本周还没有贡献记录</div>\'}',
        '${rows.length ? rows.map((p, i) => `<div class="lb-row${b.me && p.player_id === (window.__lbPid || \'\') ? \' me\' : \'\'}"><span class="name">${p.frame ? `<span class="cny-lb-fr" style="display:inline-block;width:12px;height:12px;border-radius:4px;margin-right:6px;vertical-align:middle;${CNY1.frameCss(p.frame)}"></span>` : \'\'}${i + 1}. ${p.name || \'特工\'}${CNY1.renderTitlePill(p.title)}</span><span class="score cyan">${lbFmt(p.contrib)}</span></div>`).join(\'\') : \'<div class="lb-empty">本城本周还没有贡献记录</div>\'}',
        'cny_lb_people_render',
    )
    txt = replace_once(
        txt,
        '            <span>${i + 1}. ${r.name || \'特工\'}（第 ${r.wave} 波）</span><b style="color:#38bdf8;">${r.score}</b>',
        '            <span>${r.frame ? `<span class="cny-lb-fr" style="display:inline-block;width:11px;height:11px;border-radius:4px;margin-right:5px;vertical-align:middle;${CNY1.frameCss(r.frame)}"></span>` : \'\'}${i + 1}. ${r.name || \'特工\'}${CNY1.renderTitlePill(r.title)}（第 ${r.wave} 波）</span><b style="color:#38bdf8;">${r.score}</b>',
        'cny_m6_daily_board_render',
    )

    # 9. D38 联机房间槽位：房主/客机同步 frame / title / ap（可选字段，老版本忽略）并渲染
    txt = replace_once(
        txt,
        "    net.roster = [{ slot: 0, name: 'P1 房主', charId: selectedCharId, isBot: false }];",
        "    net.roster = [{ slot: 0, name: 'P1 房主', charId: selectedCharId, isBot: false, ...CNY1.lbDecor(), ap: CNY1.getCosmeticsForRig() }]; // [CNY1]",
        'cny_coop_host_roster_init',
    )
    txt = replace_once(
        txt,
        "    if (net.mode === 'host' && net.roster[0]) { net.roster[0].charId = cid; broadcastLobby(); return 'host'; }\n"
        "    const c = conn || net.hostConn;\n"
        "    if (net.mode === 'client' && c && c.open) { c.send({ type: 'char', bv: BF1.mix ? BF1.BV : undefined, charId: cid, ld: cb1Loadout(cid), ttl: cb1Title(cid), ttNeed: (typeof tutShouldRunCombat === 'function' && tutShouldRunCombat()) ? 1 : 0 }); return 'client'; }",
        "    const _cDec = CNY1.lbDecor(), _cAp = CNY1.getCosmeticsForRig(); // [CNY1]\n"
        "    if (net.mode === 'host' && net.roster[0]) { net.roster[0].charId = cid; net.roster[0].frame = _cDec.frame; net.roster[0].title = _cDec.title; net.roster[0].ap = _cAp; broadcastLobby(); return 'host'; }\n"
        "    const c = conn || net.hostConn;\n"
        "    if (net.mode === 'client' && c && c.open) { c.send({ type: 'char', bv: BF1.mix ? BF1.BV : undefined, charId: cid, ld: cb1Loadout(cid), ttl: cb1Title(cid), ttNeed: (typeof tutShouldRunCombat === 'function' && tutShouldRunCombat()) ? 1 : 0, fr: _cDec.frame, ti: _cDec.title, ap: _cAp }); return 'client'; }",
        'cny_coop_send_char_decor',
    )
    txt = replace_once(
        txt,
        "      if (m) { m.charId = data.charId; if (data.ld) m.ld = data.ld; m.ttl = data.ttl || ''; broadcastLobby(); renderLobbySlots(); } // [CHARS_B1] ld = 开局武器/天赋（可选）",
        "      if (m) { m.charId = data.charId; if (data.ld) m.ld = data.ld; m.ttl = data.ttl || ''; if (typeof data.fr === 'string') m.frame = data.fr; if (typeof data.ti === 'string') m.title = data.ti; if (data.ap && typeof data.ap === 'object') m.ap = data.ap; broadcastLobby(); renderLobbySlots(); } // [CHARS_B1][CNY1]",
        'cny_coop_host_recv_decor',
    )
    txt = replace_once(
        txt,
        '          <img src="${src}" alt="" style="width:36px;height:36px;object-fit:contain;">\n'
        '          <div>\n'
        '            <div style="font-size:12px;font-weight:900;color:${COOP_COLORS[i]};">${m.name}</div>',
        '          <img src="${src}" alt="" style="width:36px;height:36px;object-fit:contain;border-radius:8px;${CNY1.frameCss(m.frame)}">\n'
        '          <div>\n'
        '            <div style="font-size:12px;font-weight:900;color:${COOP_COLORS[i]};">${m.name}${CNY1.renderTitlePill(m.title)}</div>',
        'cny_coop_render_slot_decor',
    )
    txt = replace_once(
        txt,
        '      btn.innerHTML = `<img src="${HAND_DRAWN_URLS[\'hero_\' + ch.id] || \'\'}" alt="${ch.name}" style="width:38px;height:38px;object-fit:contain;">`;',
        '      const _lcpSrc = (RIG2.on && RIG2.getPortraitDataURL(ch.id)) || HAND_DRAWN_URLS[\'hero_\' + ch.id] || \'\'; // [CNY1][RIG2]\n'
        '      btn.innerHTML = `<img src="${_lcpSrc}" alt="${ch.name}" style="width:38px;height:38px;object-fit:contain;">`;\n'
        '      if (RIG2.on && RIG2.has(ch.id) && !RIG2.getPack(ch.id)) { const _im = btn.querySelector(\'img\'); RIG2.loadPack(ch.id).then(() => { const u = RIG2.getPortraitDataURL(ch.id); if (u && _im) _im.src = u; }); }',
        'cny_coop_picker_rig2_portraits',
    )

    out_idx.write_text(txt, encoding='utf-8')

    # 语法检查全部产出脚本 + 核对 gzip 体积红线
    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True, cwd=str(ROOT))
    for js in (out_dir / 'cny' / 'cny1-audio.js', out_dir / 'cny' / 'cny1-core.js'):
        subprocess.run(['node', '--check', str(js)], check=True, cwd=str(ROOT))

    gz_kb = len(gzip.compress(out_idx.read_bytes(), compresslevel=6)) / 1024
    new_md5 = md5_of(out_idx)
    print(f'[apply_cny1] OK: {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5}) | gzip={gz_kb:.1f} KB')
    if gz_kb > 600:
        raise RuntimeError(f'[apply_cny1] index.html gzip 超出 600 KB 红线：{gz_kb:.1f} KB')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--src', default='release_rig2')
    ap.add_argument('--out', default='release_cny1')
    a = ap.parse_args()
    src = pathlib.Path(a.src) if pathlib.Path(a.src).is_absolute() else ROOT / a.src
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    build(src, out)


if __name__ == '__main__':
    main()
