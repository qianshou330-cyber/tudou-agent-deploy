#!/usr/bin/env python3
"""[EBTOP] v2.0.1 WebGL 敌方子弹置顶补丁生成器（release_perf3 -> release_v201）。

问题：
  在 WebGL 双层渲染模式下，敌人子弹画在下层 GL 画布（PIXI1.renderFrame），
  而玩家、联机队友、Boss 及 BOSSANIM 精英画在上层 2D 画布，导致敌弹临近命中玩家
  或从 Boss 身上发射出来时会被角色/头目身体盖住。
  此外 PIXI1.renderFrame 误读 eb.fromKind（实际字段为 eb.ek），导致 GL 下未命中手绘敌弹贴图。

改动（遵循 AGENTS.md §3 补丁规范，URL 开关 ?ebtop=0 一键关闭）：
  1. 新增 EBTOP 模块：GL 模式下在 2D 顶层（玩家与头目绘制之后）只补画可能被遮挡的敌弹：
     - 优先：任一存活玩家/队友周围 52px 内的敌弹；
     - 其次：Boss / 顶层 2D 精英身体半径 + 28px 内的敌弹；
     - 每帧严格封顶 24 颗，零分配复用缓冲，draw call 数量不变，单人/房主/客机全部生效；
  2. 修复 PIXI1.renderFrame 敌弹贴图字段（eb.ek || eb.fromKind），确保 GL 与顶层 2D 画法完全一致；
  3. 同步更新 PN1 内置 v2.0.1 公告与 version.json，并通过 syntax_check.mjs。

用法：
  python3 tools/apply_ebtop.py --src release_perf3 --out release_v201
"""
import argparse, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    '860e04feb05658082c0306a3d96c2ac5',  # release_perf3
}


def md5_of(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text, old, new, label):
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_ebtop] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


EBTOP_MODULE = r'''  // ===== [EBTOP] WebGL 双层渲染敌弹置顶：防止敌方子弹被玩家/队友/头目/顶层精英盖住 =====
  // 开关：?ebtop=0 关闭回退到补丁前行为。纯表现层，不改判定、不改联机协议、不消耗 Math.random。
  const EBTOP = (function () {
    let on = true;
    try { on = new URLSearchParams(location.search).get('ebtop') !== '0'; } catch (e) {}
    const MAX_OVERLAY = 24;
    const PLAYER_R2 = 52 * 52;
    let frameSeq = 0;
    const pBuf = [];
    const eBuf = [];
    const st = {
      on,
      maxOverlay: MAX_OVERLAY,
      lastHostCount: 0,
      lastClientCount: 0,
      lastNearPlayer: 0,
      lastOverBoss: 0,
      lastCapped: 0,
      totalOverlay: 0
    };

    function drawHostBullet(c, eb, baObj) {
      c.save();
      c.translate(eb.x, eb.y);
      if (!baObj || !baObj.drawEnemy(c, eb)) {
        const r = eb.radius || 6;
        c.fillStyle = '#f43f5e';
        c.strokeStyle = '#141118';
        c.lineWidth = 2.6;
        c.beginPath(); c.arc(0, 0, r + 1, 0, Math.PI * 2); c.fill(); c.stroke();
        c.fillStyle = '#ffe4e6';
        c.beginPath(); c.arc(-2, -2, r * 0.38, 0, Math.PI * 2); c.fill();
      }
      c.restore();
    }

    function drawClientBullet(c, eb, baObj) {
      if (baObj && baObj.drawClientE(c, eb)) return;
      const r = eb[2] || 6;
      c.save();
      c.fillStyle = '#f43f5e';
      c.strokeStyle = '#141118';
      c.lineWidth = 2.4;
      c.beginPath(); c.arc(eb[0], eb[1], r + 0.8, 0, Math.PI * 2); c.fill(); c.stroke();
      c.fillStyle = '#ffe4e6';
      c.beginPath(); c.arc(eb[0] - 2, eb[1] - 2, r * 0.36, 0, Math.PI * 2); c.fill();
      c.restore();
    }

    function nearList(x, y, buf, len) {
      for (let j = 0; j < len; j++) {
        const o = buf[j];
        const dx = x - o.x, dy = y - o.y;
        if (dx * dx + dy * dy <= o.r2) return true;
      }
      return false;
    }

    function setBuf(buf, idx, x, y, r2) {
      let o = buf[idx];
      if (!o) { o = { x: 0, y: 0, r2: 0 }; buf[idx] = o; }
      o.x = x; o.y = y; o.r2 = r2;
    }

    function drawHost(c, gObj, perf1Obj, pixiObj, baObj) {
      st.lastHostCount = 0; st.lastNearPlayer = 0; st.lastOverBoss = 0; st.lastCapped = 0;
      if (!on || !gObj) return 0;
      const ebs = gObj.enemyBullets;
      if (!ebs || !ebs.length) return 0;

      let pLen = 0;
      if (gObj.player && (gObj.player.hp == null || gObj.player.hp > 0)) {
        setBuf(pBuf, pLen++, gObj.player.x, gObj.player.y, PLAYER_R2);
      }
      const allies = gObj.allies;
      if (allies && allies.length) {
        for (let i = 0; i < allies.length; i++) {
          const al = allies[i];
          if (al && !al.dead) setBuf(pBuf, pLen++, al.x, al.y, PLAYER_R2);
        }
      }

      let eLen = 0;
      const ens = gObj.enemies;
      if (ens && ens.length && pixiObj && pixiObj.isTopEnemy) {
        for (let i = 0; i < ens.length; i++) {
          const en = ens[i];
          if (!en || !pixiObj.isTopEnemy(en)) continue;
          const rad = (en.radius || 32) + 28;
          setBuf(eBuf, eLen++, en.x, en.y, rad * rad);
        }
      }
      if (pLen === 0 && eLen === 0) return 0;

      frameSeq = (frameSeq + 1) | 0;
      let drawn = 0;
      // Pass 1（最高优先级）：玩家与队友附近 52px 内敌弹，确保临近命中永不被遮挡
      if (pLen > 0) {
        for (let i = 0; i < ebs.length; i++) {
          const eb = ebs[i];
          if (!perf1Obj.vis(eb.x, eb.y, 40)) continue;
          if (!nearList(eb.x, eb.y, pBuf, pLen)) continue;
          if (drawn >= MAX_OVERLAY) { st.lastCapped++; continue; }
          eb._ebt = frameSeq;
          drawHostBullet(c, eb, baObj);
          drawn++; st.lastNearPlayer++;
        }
      }
      // Pass 2（剩余预算）：Boss 与顶层 2D 精英身体上的敌弹
      if (eLen > 0 && drawn < MAX_OVERLAY) {
        for (let i = 0; i < ebs.length; i++) {
          const eb = ebs[i];
          if (eb._ebt === frameSeq) continue;
          if (!perf1Obj.vis(eb.x, eb.y, 40)) continue;
          if (!nearList(eb.x, eb.y, eBuf, eLen)) continue;
          if (drawn >= MAX_OVERLAY) { st.lastCapped++; break; }
          eb._ebt = frameSeq;
          drawHostBullet(c, eb, baObj);
          drawn++; st.lastOverBoss++;
        }
      }
      st.lastHostCount = drawn;
      st.totalOverlay += drawn;
      return drawn;
    }

    function drawClient(c, sn, perf1Obj, pixiObj, baObj) {
      st.lastClientCount = 0; st.lastNearPlayer = 0; st.lastOverBoss = 0; st.lastCapped = 0;
      if (!on || !sn) return 0;
      const ebs = sn.eb;
      if (!ebs || !ebs.length) return 0;

      let pLen = 0;
      const ps = sn.p || [];
      for (let i = 0; i < ps.length; i++) {
        const pl = ps[i];
        if (!pl) continue;
        setBuf(pBuf, pLen++, pl[2], pl[3], PLAYER_R2);
      }

      let eLen = 0;
      const es = sn.e || [];
      if (pixiObj && pixiObj.isTopEnemyKind) {
        for (let i = 0; i < es.length; i++) {
          const en = es[i];
          if (!en || !pixiObj.isTopEnemyKind(en[1])) continue;
          const rad = (en[4] || 32) + 28;
          setBuf(eBuf, eLen++, en[2], en[3], rad * rad);
        }
      }
      if (pLen === 0 && eLen === 0) return 0;

      let drawn = 0;
      const picked = new Uint8Array(ebs.length);
      if (pLen > 0) {
        for (let i = 0; i < ebs.length; i++) {
          const eb = ebs[i];
          if (!perf1Obj.vis(eb[0], eb[1], 40)) continue;
          if (!nearList(eb[0], eb[1], pBuf, pLen)) continue;
          if (drawn >= MAX_OVERLAY) { st.lastCapped++; continue; }
          picked[i] = 1;
          drawClientBullet(c, eb, baObj);
          drawn++; st.lastNearPlayer++;
        }
      }
      if (eLen > 0 && drawn < MAX_OVERLAY) {
        for (let i = 0; i < ebs.length; i++) {
          if (picked[i]) continue;
          const eb = ebs[i];
          if (!perf1Obj.vis(eb[0], eb[1], 40)) continue;
          if (!nearList(eb[0], eb[1], eBuf, eLen)) continue;
          if (drawn >= MAX_OVERLAY) { st.lastCapped++; break; }
          drawClientBullet(c, eb, baObj);
          drawn++; st.lastOverBoss++;
        }
      }
      st.lastClientCount = drawn;
      st.totalOverlay += drawn;
      return drawn;
    }

    const api = { on, MAX_OVERLAY, st, drawHost, drawClient };
    try { window.__ebtop = api; } catch (e) {}
    return api;
  })();
'''


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_ebtop] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_ebtop] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_ebtop] 基线 md5 不在白名单：{h}')

    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))

    shutil.copytree(src_dir, out_dir)
    out_idx = out_dir / 'index.html'
    txt = out_idx.read_text(encoding='utf-8')

    # 1. 注入 EBTOP 模块（紧跟 PIXI1 导出之后）
    txt = replace_once(
        txt,
        '    try { window.__pixi1 = api; window.__cam1 = CAM1; window.__read1 = READ1; } catch (e) {}\n    return api;\n  })();',
        '    try { window.__pixi1 = api; window.__cam1 = CAM1; window.__read1 = READ1; } catch (e) {}\n    return api;\n  })();\n\n' + EBTOP_MODULE,
        'inject_ebtop_module',
    )

    # 2. 修复 PIXI1.renderFrame 敌弹贴图读取 eb.ek || eb.fromKind（保证 GL 与顶层 2D 一致）
    txt = replace_once(
        txt,
        '''            let ek = null;
            if (eb.fromKind === 'sniper') ek = 'ebullet_sniper';
            else if (eb.fromKind === 'inferno') ek = 'ebullet_inferno';
            else if (eb.fromKind === 'boss_final') ek = 'ebullet_boss_final';
            else if (eb.fromKind === 'boss' || eb.fromKind === 'boss_mid') ek = 'ebullet_boss';
            else if (eb.fromKind === 'spitter') ek = 'ebullet_spitter';''',
        '''            let ek = null;
            const _efk = eb.ek || eb.fromKind; // [EBTOP] 修正字段读取
            if (_efk === 'sniper') ek = 'ebullet_sniper';
            else if (_efk === 'inferno') ek = 'ebullet_inferno';
            else if (_efk === 'boss_final') ek = 'ebullet_boss_final';
            else if (_efk === 'boss' || _efk === 'boss_mid') ek = 'ebullet_boss';
            else if (_efk === 'spitter') ek = 'ebullet_spitter';''',
        'fix_gl_ebullet_ek',
    )

    # 3. 客机模式：GL 开启时调用 EBTOP.drawClient 在 2D 顶层补画遮挡区敌弹
    txt = replace_once(
        txt,
        '''      for (const eb of (_glOn ? [] : (sn.eb || []))) { // [PIXI1]
        if (!PERF1.vis(eb[0], eb[1], 40)) continue; // [PERF1]
        if (BULLETART.drawClientE(ctx, eb)) continue; // [BULLETART]
        ctx.fillStyle = '#f43f5e'; ctx.beginPath(); ctx.arc(eb[0], eb[1], eb[2], 0, Math.PI * 2); ctx.fill();
      }''',
        '''      if (_glOn) { // [EBTOP]
        EBTOP.drawClient(ctx, sn, PERF1, PIXI1, BULLETART);
      } else {
        for (const eb of (sn.eb || [])) { // [PIXI1]
          if (!PERF1.vis(eb[0], eb[1], 40)) continue; // [PERF1]
          if (BULLETART.drawClientE(ctx, eb)) continue; // [BULLETART]
          ctx.fillStyle = '#f43f5e'; ctx.beginPath(); ctx.arc(eb[0], eb[1], eb[2], 0, Math.PI * 2); ctx.fill();
        }
      }''',
        'client_ebtop_overlay',
    )

    # 4. 单人/房主模式：GL 开启时调用 EBTOP.drawHost 在 2D 顶层补画遮挡区敌弹
    txt = replace_once(
        txt,
        '''    // 11. 敌人酸液弹（粗黑描边高对比红弹）
    for (const eb of (_glOn ? [] : game.enemyBullets)) { // [PIXI1]
      if (!PERF1.vis(eb.x, eb.y, 40)) continue; // [PERF1]
      ctx.save();
      ctx.translate(eb.x, eb.y);
      if (BULLETART.drawEnemy(ctx, eb)) { ctx.restore(); continue; } // [BULLETART]
      ctx.fillStyle = '#f43f5e';
      ctx.strokeStyle = '#141118';
      ctx.lineWidth = 2.6;
      ctx.beginPath(); ctx.arc(0, 0, eb.radius + 1, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#ffe4e6';
      ctx.beginPath(); ctx.arc(-2, -2, eb.radius * 0.38, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }''',
        '''    // 11. 敌人酸液弹（粗黑描边高对比红弹）
    if (_glOn) { // [EBTOP]
      EBTOP.drawHost(ctx, game, PERF1, PIXI1, BULLETART);
    } else {
      for (const eb of game.enemyBullets) { // [PIXI1]
        if (!PERF1.vis(eb.x, eb.y, 40)) continue; // [PERF1]
        ctx.save();
        ctx.translate(eb.x, eb.y);
        if (BULLETART.drawEnemy(ctx, eb)) { ctx.restore(); continue; } // [BULLETART]
        ctx.fillStyle = '#f43f5e';
        ctx.strokeStyle = '#141118';
        ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.arc(0, 0, eb.radius + 1, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#ffe4e6';
        ctx.beginPath(); ctx.arc(-2, -2, eb.radius * 0.38, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      }
    }''',
        'host_ebtop_overlay',
    )

    # 5. 更新 PN1 内置公告 DATA（同步新增的 2.0.1 修复条目）
    old_data_prefix = '    const DATA = {"theme": "winter", "glRollout": 0.1, "versions": [{"ver": "2.0.1",'
    if txt.count(old_data_prefix) != 1:
        raise RuntimeError('[apply_ebtop] 未找到 PN1 DATA 锚点')
    i0 = txt.index(old_data_prefix)
    i1 = txt.index('\n', i0)
    txt = txt[:i0] + '    const DATA = ' + json.dumps(notes_data, ensure_ascii=False) + ';' + txt[i1:]

    out_idx.write_text(txt, encoding='utf-8')

    # 重新生成 version.json
    subprocess.run([
        sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'),
        '--out-version', str(out_dir / 'version.json'),
    ], check=True)

    # 语法检查
    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True)

    new_md5 = md5_of(out_idx)
    print(f'[apply_ebtop] OK: {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5})')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--src', default=str(ROOT / 'release_perf3'))
    ap.add_argument('--out', default=str(ROOT / 'release_v201'))
    a = ap.parse_args()
    build(pathlib.Path(a.src), pathlib.Path(a.out))


if __name__ == '__main__':
    main()
