#!/usr/bin/env python3
"""[TELFIX] 远程怪蓄力预警异常膨胀（巨型粉色/紫色/蓝色大圆盘）根因修复补丁生成器。

标本兼治（严格遵循 AGENTS.md §3 补丁规范，URL 开关 ?telfix=0 一键回退对照）：
  1. 逻辑层治本（index.html）：全部 9 处 en.aiTimer 递减增加 >= 0 底线钳制，
     根治 spitter/sniper/ghost/inferno/charger/healer/boss/bomber/弹幕风暴在射程外计时跌成巨额负数的问题（0 数值变动）；
  2. 渲染层双保险 + 射程过滤 + 美化（anim_upgrade/anim-upgrade.js）：
     - telegraphWindow(en) 对死亡/冰冻早退、按全队最近距离过滤射程外假预警，并强制 clamp(v, 0, 1)；
     - drawTelegraph(ctx, en) 入口二次 clamp(w, 0, 1)，确保任何异常输入下蓄力球半径恒 ≤ 8px、不炸屏；
     - 蓄力点升级为「柔和外晕 + 实色小珠 + 亮白核」的精致蓄力珠；
  3. 同步更新 PN1 内置公告与 version.json：
     - --src release_v201 --out release_v202（v2.0.2 热修，theme=winter）
     - --src release_cny1 --out release_v210（v2.1.0 候选，theme=cny）

用法：
  python3 tools/apply_telfix.py --src release_v201 --out release_v202
  python3 tools/apply_telfix.py --src release_cny1 --out release_v210
"""
import argparse, gzip, hashlib, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_MD5S = {
    'e7ad7050f1f057a65b4f0cf21e95d698': 'v202',  # release_v201 -> release_v202
    'fba147de4e681e4398bcf9862783d8b6': 'v210',  # release_cny1 -> release_v210
}


def md5_of(p: pathlib.Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def replace_once(text: str, old: str, new: str, label: str) -> str:
    cnt = text.count(old)
    if cnt != 1:
        raise RuntimeError(f'[apply_telfix] 锚点 {label} 命中 {cnt} 次（要求恰好 1 次）')
    return text.replace(old, new, 1)


def patch_index_html(txt: str, target: str, notes_data: dict) -> str:
    # 1. 注入 TELFIX 全局开关（紧跟 window.__ebtop = api;）
    txt = replace_once(
        txt,
        '    try { window.__ebtop = api; } catch (e) {}\n    return api;\n  })();',
        '    try { window.__ebtop = api; } catch (e) {}\n    return api;\n  })();\n'
        '  // ===== [TELFIX] 远程怪冷却防负漂与蓄力预警封顶开关（?telfix=0 回退） =====\n'
        '  const TELFIX = { on: !/(?:^|[?&])telfix=0(?:&|$)/.test(location.search || \'\'), clamped: 0 };\n'
        '  try { window.__telfix = TELFIX; } catch (e) {}',
        'init_telfix',
    )

    # 2. 修复全部 9 处 en.aiTimer 负向漂移（精确上下文逐一命中 1 次）
    pairs = [
        (
            'mut_danmaku_aitimer',
            "      if (hasMut('mut_danmaku') && (en.kind === 'spitter' || en.kind === 'sniper' || en.kind === 'inferno' || en.boss)) {\n"
            "        en.aiTimer -= dt * 0.25;\n"
            "      }",
            "      if (hasMut('mut_danmaku') && (en.kind === 'spitter' || en.kind === 'sniper' || en.kind === 'inferno' || en.boss)) {\n"
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt * 0.25) : (en.aiTimer - dt * 0.25); // [TELFIX]\n"
            "      }",
        ),
        (
            'charger_aitimer',
            "      if (en.kind === 'charger') {\n"
            "        en.aiTimer -= dt;",
            "      if (en.kind === 'charger') {\n"
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]",
        ),
        (
            'spitter_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0 && dist < 440) {\n"
            "          en.aiTimer = rand(1.8, 2.6);",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0 && dist < 440) {\n"
            "          en.aiTimer = rand(1.8, 2.6);",
        ),
        (
            'sniper_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0 && dist < 560) {\n"
            "          en.aiTimer = rand(2.2, 3.0);",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0 && dist < 560) {\n"
            "          en.aiTimer = rand(2.2, 3.0);",
        ),
        (
            'healer_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0) {\n"
            "          en.aiTimer = 3.4;",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0) {\n"
            "          en.aiTimer = 3.4;",
        ),
        (
            'ghost_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0 && dist > 110 && dist < 420) {\n"
            "          en.aiTimer = rand(2.8, 3.8);",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0 && dist > 110 && dist < 420) {\n"
            "          en.aiTimer = rand(2.8, 3.8);",
        ),
        (
            'inferno_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0 && dist < 440) {\n"
            "          en.aiTimer = 2.4;",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0 && dist < 440) {\n"
            "          en.aiTimer = 2.4;",
        ),
        (
            'boss_aitimer',
            "        en.aiTimer -= dt;\n"
            "        if (en.aiTimer <= 0) {\n"
            "          en.aiTimer = 2.1;",
            "        en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]\n"
            "        if (en.aiTimer <= 0) {\n"
            "          en.aiTimer = 2.1;",
        ),
        (
            'bomber_aitimer',
            "        if (en.aiState === 'fuse') {\n"
            "          en.vx *= 0.85; en.vy *= 0.85;\n"
            "          en.aiTimer -= dt;",
            "        if (en.aiState === 'fuse') {\n"
            "          en.vx *= 0.85; en.vy *= 0.85;\n"
            "          en.aiTimer = TELFIX.on ? Math.max(0, en.aiTimer - dt) : (en.aiTimer - dt); // [TELFIX]",
        ),
    ]
    for label, old, new in pairs:
        txt = replace_once(txt, old, new, label)

    # 3. 更新 PN1 内置 DATA
    pn_marker = '    const DATA = {"theme": '
    idx_s = txt.find(pn_marker)
    if idx_s < 0:
        raise RuntimeError('[apply_telfix] 未找到 PN1 DATA 起点')
    idx_e = txt.find(';\n', idx_s)
    if idx_e < 0:
        raise RuntimeError('[apply_telfix] 未找到 PN1 DATA 终点')
    old_pn_line = txt[idx_s:idx_e + 1]
    if target == 'v202':
        # v2.0.2 热修版不包含尚未发布的 2.1.0，保留 winter 主题
        hotfix_notes = {
            'theme': 'winter',
            'glRollout': notes_data.get('glRollout', 0.1),
            'versions': [v for v in notes_data['versions'] if v.get('ver') != '2.1.0'],
        }
        new_pn_line = '    const DATA = ' + json.dumps(hotfix_notes, ensure_ascii=False) + ';'
    else:
        new_pn_line = '    const DATA = ' + json.dumps(notes_data, ensure_ascii=False) + ';'
    txt = replace_once(txt, old_pn_line, new_pn_line, 'pn1_update_data')
    return txt


def patch_anim_upgrade(au_txt: str) -> str:
    # 1. 新增最近存活目标距离计算辅助函数（兼容单人与联机 2-4 人）+ TELFIX 开关
    au_txt = replace_once(
        au_txt,
        '  function gamePlayer(api) {\n'
        '    var g = api && api.game ? api.game() : null;\n'
        '    return g && g.player ? g.player : null;\n'
        '  }',
        '  var TELFIX_ON = qParam(\'telfix\') !== \'0\'; // [TELFIX]\n'
        '  function gamePlayer(api) {\n'
        '    var g = api && api.game ? api.game() : null;\n'
        '    return g && g.player ? g.player : null;\n'
        '  }\n'
        '  function nearestHeroDist(api, en) { // [TELFIX] 单人/联机均取最近存活角色距离\n'
        '    var g = api && api.game ? api.game() : null;\n'
        '    if (!g || !en) return Infinity;\n'
        '    var best = Infinity;\n'
        '    if (g.player && !(g.player.hp <= 0)) {\n'
        '      best = Math.hypot(g.player.x - en.x, g.player.y - en.y);\n'
        '    }\n'
        '    var als = g.allies || [];\n'
        '    for (var i = 0; i < als.length; i++) {\n'
        '      var a = als[i];\n'
        '      if (!a || a.dead) continue;\n'
        '      var d = Math.hypot(a.x - en.x, a.y - en.y);\n'
        '      if (d < best) best = d;\n'
        '    }\n'
        '    return best;\n'
        '  }',
        'au_nearest_hero_dist',
    )

    # 2. 修复 telegraphWindow(en)：冰冻/死亡早退 + 射程过滤 + 强制 clamp(0, 1)
    old_tw = (
        "    telegraphWindow: function (en) {\n"
        "      if (!en) return 0;\n"
        "      if (en.kind === 'charger' && en.aiState === 'windup') return 1;\n"
        "      if (en.kind === 'bomber' && en.aiState === 'fuse') return 1;\n"
        "      var t = en.aiTimer;\n"
        "      if (t == null) return 0;\n"
        "      if (en.boss && t <= 0.6) return (0.6 - t) / 0.6;\n"
        "      if (en.kind === 'sniper' && t <= 0.55) return (0.55 - t) / 0.55;\n"
        "      if (en.kind === 'inferno' && t <= 0.45) return (0.45 - t) / 0.45;\n"
        "      if (en.kind === 'spitter' && t <= 0.35) return (0.35 - t) / 0.35;\n"
        "      if (en.kind === 'healer' && t <= 0.5) return (0.5 - t) / 0.5;\n"
        "      if (en.kind === 'ghost' && t <= 0.35) return (0.35 - t) / 0.35;\n"
        "      return 0;\n"
        "    },"
    )
    new_tw = (
        "    telegraphWindow: function (en) {\n"
        "      if (!en || en.dead) return 0;\n"
        "      if (TELFIX_ON && (en.s2Freeze || 0) > 0) return 0; // [TELFIX] 冰冻不亮蓄力预警\n"
        "      if (en.kind === 'charger' && en.aiState === 'windup') return 1;\n"
        "      if (en.kind === 'bomber' && en.aiState === 'fuse') return 1;\n"
        "      var t = en.aiTimer;\n"
        "      if (t == null) return 0;\n"
        "      if (TELFIX_ON) { // [TELFIX] 射程外不开火不亮假预警 + 返回值强钳 [0, 1]\n"
        "        var dist = nearestHeroDist(this, en);\n"
        "        if (en.kind === 'spitter' && dist > 460) return 0;\n"
        "        if (en.kind === 'sniper' && dist > 580) return 0;\n"
        "        if (en.kind === 'inferno' && dist > 460) return 0;\n"
        "        if (en.kind === 'ghost' && (dist < 100 || dist > 440)) return 0;\n"
        "        var raw = 0;\n"
        "        if (en.boss && t <= 0.6) raw = (0.6 - t) / 0.6;\n"
        "        else if (en.kind === 'sniper' && t <= 0.55) raw = (0.55 - t) / 0.55;\n"
        "        else if (en.kind === 'inferno' && t <= 0.45) raw = (0.45 - t) / 0.45;\n"
        "        else if (en.kind === 'spitter' && t <= 0.35) raw = (0.35 - t) / 0.35;\n"
        "        else if (en.kind === 'healer' && t <= 0.5) raw = (0.5 - t) / 0.5;\n"
        "        else if (en.kind === 'ghost' && t <= 0.35) raw = (0.35 - t) / 0.35;\n"
        "        if (raw > 1 && G.__telfix) G.__telfix.clamped++;\n"
        "        return clamp(raw, 0, 1);\n"
        "      }\n"
        "      if (en.boss && t <= 0.6) return (0.6 - t) / 0.6;\n"
        "      if (en.kind === 'sniper' && t <= 0.55) return (0.55 - t) / 0.55;\n"
        "      if (en.kind === 'inferno' && t <= 0.45) return (0.45 - t) / 0.45;\n"
        "      if (en.kind === 'spitter' && t <= 0.35) return (0.35 - t) / 0.35;\n"
        "      if (en.kind === 'healer' && t <= 0.5) return (0.5 - t) / 0.5;\n"
        "      if (en.kind === 'ghost' && t <= 0.35) return (0.35 - t) / 0.35;\n"
        "      return 0;\n"
        "    },"
    )
    au_txt = replace_once(au_txt, old_tw, new_tw, 'au_telegraph_window_clamp')

    # 3. drawTelegraph 入口二次钳制 + 蓄力小珠柔和美化（柔和外晕 + 实色小珠 + 亮白核，半径恒 ≤ 8px）
    au_txt = replace_once(
        au_txt,
        '    drawTelegraph: function (ctx, en) {\n'
        '      var w = en._auTel || this.telegraphWindow(en);\n'
        '      if (w <= 0) return;',
        '    drawTelegraph: function (ctx, en) {\n'
        '      var w = en._auTel || this.telegraphWindow(en);\n'
        '      if (w <= 0) return;\n'
        '      if (TELFIX_ON) { if (w > 1 && G.__telfix) G.__telfix.clamped++; w = clamp(w, 0, 1); } // [TELFIX] 双重封顶防炸屏',
        'au_draw_telegraph_clamp',
    )
    au_txt = replace_once(
        au_txt,
        '          ctx.beginPath(); ctx.moveTo(12, 0); ctx.lineTo(len, 0); ctx.stroke();\n'
        '          ctx.setLineDash([]);\n'
        '          ctx.fillStyle = col;\n'
        '          ctx.beginPath(); ctx.arc(8 + w * 6, 0, 5 + w * 3, 0, Math.PI * 2); ctx.fill();',
        '          ctx.beginPath(); ctx.moveTo(12, 0); ctx.lineTo(len, 0); ctx.stroke();\n'
        '          ctx.setLineDash([]);\n'
        '          if (TELFIX_ON) { // [TELFIX] 柔和发光蓄力小珠（半径 4.5..7.3px）\n'
        '            var bx = 10 + w * 5, br = 4.5 + w * 2.8;\n'
        '            ctx.fillStyle = col;\n'
        '            ctx.globalAlpha = 0.22 + 0.16 * w;\n'
        '            ctx.beginPath(); ctx.arc(bx, 0, br + 3.5, 0, Math.PI * 2); ctx.fill();\n'
        '            ctx.globalAlpha = 0.72 + 0.22 * w;\n'
        '            ctx.beginPath(); ctx.arc(bx, 0, br, 0, Math.PI * 2); ctx.fill();\n'
        '            ctx.fillStyle = \'#fff5fa\';\n'
        '            ctx.globalAlpha = 0.85;\n'
        '            ctx.beginPath(); ctx.arc(bx - 1, -1, br * 0.42, 0, Math.PI * 2); ctx.fill();\n'
        '          } else {\n'
        '            ctx.fillStyle = col;\n'
        '            ctx.beginPath(); ctx.arc(8 + w * 6, 0, 5 + w * 3, 0, Math.PI * 2); ctx.fill();\n'
        '          }',
        'au_draw_telegraph_soft_orb',
    )
    return au_txt


def build(src_dir: pathlib.Path, out_dir: pathlib.Path):
    if out_dir.exists():
        raise SystemExit(f'[apply_telfix] 输出目录已存在，拒绝覆盖：{out_dir}')
    src_idx = src_dir / 'index.html'
    if not src_idx.is_file():
        raise SystemExit(f'[apply_telfix] 找不到基线文件：{src_idx}')
    h = md5_of(src_idx)
    if h not in BASELINE_MD5S:
        raise SystemExit(f'[apply_telfix] 基线 md5 不在白名单：{h}')
    target = BASELINE_MD5S[h]

    notes_path = ROOT / 'patch_notes' / 'notes.json'
    notes_data = json.loads(notes_path.read_text(encoding='utf-8'))

    shutil.copytree(src_dir, out_dir)

    out_idx = out_dir / 'index.html'
    out_idx.write_text(patch_index_html(out_idx.read_text(encoding='utf-8'), target, notes_data), encoding='utf-8')

    out_au = out_dir / 'anim_upgrade' / 'anim-upgrade.js'
    out_au.write_text(patch_anim_upgrade(out_au.read_text(encoding='utf-8')), encoding='utf-8')

    # 生成对应 version.json
    if target == 'v202':
        v202 = next(v for v in notes_data['versions'] if v['ver'] == '2.0.2')
        vj = {
            'ver': v202['ver'],
            'date': v202['date'],
            'minVer': v202.get('minVer'),
            'theme': 'winter',
            'headline': v202['headline'],
            'glRollout': notes_data.get('glRollout', 0.1),
        }
        (out_dir / 'version.json').write_text(json.dumps(vj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        subprocess.run(
            [sys.executable, str(ROOT / 'tools' / 'build_patchnotes.py'), '--out-version', str(out_dir / 'version.json')],
            check=True, cwd=str(ROOT),
        )

    subprocess.run(['node', str(ROOT / 'tools' / 'syntax_check.mjs'), str(out_idx)], check=True, cwd=str(ROOT))
    subprocess.run(['node', '--check', str(out_au)], check=True, cwd=str(ROOT))

    gz_kb = len(gzip.compress(out_idx.read_bytes(), compresslevel=6)) / 1024
    new_md5 = md5_of(out_idx)
    print(f'[apply_telfix] OK ({target}): {src_dir.name} ({h[:8]}) -> {out_dir.name} ({new_md5}) | gzip={gz_kb:.1f} KB')
    if gz_kb > 600:
        raise RuntimeError(f'[apply_telfix] index.html gzip 超出 600 KB 红线：{gz_kb:.1f} KB')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    src = pathlib.Path(a.src) if pathlib.Path(a.src).is_absolute() else ROOT / a.src
    out = pathlib.Path(a.out) if pathlib.Path(a.out).is_absolute() else ROOT / a.out
    build(src, out)


if __name__ == '__main__':
    main()
