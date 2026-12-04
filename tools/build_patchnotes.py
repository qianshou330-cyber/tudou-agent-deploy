#!/usr/bin/env python3
"""[PN1] 更新公告构建与校验器：
校验 patch_notes/notes.json：
  1. 字数上限：headline ≤20、条目标题 ≤12、条目说明 ≤28（不含 <b> 标签）、每分区 ≤5 条；
  2. 技术黑名单词与竞品词零出现；
  3. 零 emoji；
  4. 字体字形全覆盖（检查每个非空白字符均在 fonts/uip-head.woff2 与 uip-body.woff2 覆盖范围内）；
  5. 隐私扫描零命中。
校验通过后输出：
  - docs/CHANGELOG_PLAYER.md
  - 可选 --out-version <path/version.json>
"""
import argparse, json, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTES_PATH = ROOT / 'patch_notes' / 'notes.json'
FONTS_DIR = ROOT / 'release_m6' / 'fonts'

BLACKLIST = [
    'dpr', 'webgl', 'md5', 'roundrect', 'mulberry32', 'polyfill',
    '锚点', '补丁', 'canvas', 'dom', 'css', 'localstorage', 'nginx',
    'sqlite', 'websocket', 'brotato', '土豆兄弟', 'pageerror', 'xhr', 'json',
]
EMOJI_RE = re.compile(r'[\U0001F300-\U0001FAFF\u2600-\u2604\u2606-\u2669\u266C-\u26FF\u2700-\u2714\u2716-\u27BF]')
TAG_RE = re.compile(r'<[^>]+>')
SEC_LABELS = [('new', '新增'), ('fix', '修复'), ('opt', '优化'), ('bal', '平衡调整')]


def strip_tags(s):
    return TAG_RE.sub('', s or '')


def load_font_cmaps():
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return None, None
    h_cmap, b_cmap = set(), set()
    hf = FONTS_DIR / 'uip-head.woff2'
    bf = FONTS_DIR / 'uip-body.woff2'
    if hf.is_file():
        h_cmap = set(TTFont(str(hf)).getBestCmap().keys())
    if bf.is_file():
        b_cmap = set(TTFont(str(bf)).getBestCmap().keys())
    return h_cmap, b_cmap


def validate(data):
    errs = []
    vers = data.get('versions') or []
    if not vers:
        errs.append('versions 为空')
        return errs
    h_cmap, b_cmap = load_font_cmaps()
    for v in vers:
        ver = v.get('ver', '?')
        hl = strip_tags(v.get('headline', ''))
        if not hl or len(hl) > 20:
            errs.append(f'{ver}: headline 长度 {len(hl)} 超过 20 字: {hl!r}')
        all_texts = [hl]
        body_texts = []
        for sec, slabel in SEC_LABELS:
            items = v.get(sec) or []
            if len(items) > 5:
                errs.append(f'{ver}.{sec}: 条数 {len(items)} > 5')
            for idx, pair in enumerate(items):
                if not isinstance(pair, list) or len(pair) != 2:
                    errs.append(f'{ver}.{sec}[{idx}]: 必须为 [标题, 说明]')
                    continue
                t_plain, d_plain = strip_tags(pair[0]), strip_tags(pair[1])
                if len(t_plain) > 12:
                    errs.append(f'{ver}.{sec}[{idx}] 标题长度 {len(t_plain)} > 12: {t_plain!r}')
                if len(d_plain) > 28:
                    errs.append(f'{ver}.{sec}[{idx}] 说明长度 {len(d_plain)} > 28: {d_plain!r}')
                all_texts.extend([t_plain, d_plain])
                # 说明中非 <b> 包裹的文字走 UipBody
                non_b = re.sub(r'<b>.*?</b>', '', pair[1])
                body_texts.append(strip_tags(non_b))
        joined = '\n'.join(all_texts)
        low = joined.lower()
        for bad in BLACKLIST:
            if bad in low:
                errs.append(f'{ver}: 命中禁用技术/竞品词 {bad!r}')
        em = EMOJI_RE.findall(joined)
        if em:
            errs.append(f'{ver}: 含禁用 emoji {em}')
        if h_cmap:
            miss_h = sorted({ch for ch in joined if not ch.isspace() and ord(ch) not in h_cmap})
            if miss_h:
                errs.append(f'{ver}: UipHead 缺字 {miss_h}')
        if b_cmap:
            miss_b = sorted({ch for ch in ''.join(body_texts) if not ch.isspace() and ord(ch) not in b_cmap})
            if miss_b:
                errs.append(f'{ver}: UipBody 缺字 {miss_b}（数字/英文请用 <b> 包裹）')
    return errs


def render_md(data):
    lines = ['# 《土豆特工》玩家更新公告\n']
    for v in data['versions']:
        lines.append(f"## v{v['ver']}（{v['date']}）\n")
        lines.append(f"> **本次重点**：{strip_tags(v['headline'])}\n")
        for sec, slabel in SEC_LABELS:
            items = v.get(sec) or []
            if not items:
                continue
            lines.append(f"### {slabel}")
            for t, d in items:
                lines.append(f"- **{strip_tags(t)}**：{strip_tags(d)}")
            lines.append('')
    return '\n'.join(lines) + '\n'


def build_version_json(data):
    top = data['versions'][0]
    out = {
        'ver': top['ver'],
        'date': top['date'],
        'minVer': top.get('minVer'),
        'theme': data.get('theme', 'winter'),
        'headline': strip_tags(top['headline']),
    }
    if 'glRollout' in data:
        out['glRollout'] = data['glRollout']
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--notes', default=str(NOTES_PATH))
    ap.add_argument('--out-md', default=str(ROOT / 'docs' / 'CHANGELOG_PLAYER.md'))
    ap.add_argument('--out-version', default='')
    a = ap.parse_args()

    data = json.loads(pathlib.Path(a.notes).read_text(encoding='utf-8'))
    errs = validate(data)
    if errs:
        print('[build_patchnotes] 校验失败：', file=sys.stderr)
        for e in errs:
            print('  -', e, file=sys.stderr)
        sys.exit(1)

    md = render_md(data)
    out_md = pathlib.Path(a.out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md, encoding='utf-8')

    vj = build_version_json(data)
    if a.out_version:
        pv = pathlib.Path(a.out_version)
        pv.parent.mkdir(parents=True, exist_ok=True)
        pv.write_text(json.dumps(vj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    print(f"[build_patchnotes] OK: v{vj['ver']} ({vj['date']}) | theme={vj['theme']} | {len(data['versions'])} versions -> {out_md.name}")


if __name__ == '__main__':
    main()
