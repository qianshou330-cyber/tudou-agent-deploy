#!/usr/bin/env python3
"""[AVATARFIT] 把各次检查 json 里的头像行测量整理成 Markdown 表（好友视角；房主视角数值相同，单独核对）。"""
import json, pathlib
L = pathlib.Path('/workspace/share/uploaded_game/gaps/avatarfit/logs')
out = ['| 宽×高 | 头像数 | 版本 | 可点区域（最小 宽×高 px） | 行数 | 每行个数 | 各行左/右留白 px | 结论 |', '|---|---|---|---|---|---|---|---|']
same = True
for k in ('7', '9'):
    for ver, tag in (('修前 4_save_album', 'before'), ('修后 5_avatarfit', 'after')):
        js = json.load(open(L / f'{tag}_{k}.json'))
        by = {}
        for m in js['avatar']: by.setdefault(m['size'], {})[m['who']] = m
        for size, d in by.items():
            m = d['好友']; h = d.get('房主')
            if h and (round(h['minW'], 1), [r['n'] for r in h['rows']]) != (round(m['minW'], 1), [r['n'] for r in m['rows']]): same = False
            gaps = ' / '.join(f"{r['gapL']:.1f}/{r['gapR']:.1f}" for r in m['rows'])
            out.append(f"| {size} | {m['n']} | {ver} | {m['minW']:.1f}×{m['minH']:.1f} | {len(m['rows'])} | {'+'.join(str(r['n']) for r in m['rows'])} | {gaps} | {'达标' if m['ok'] else '；'.join(m['bad'])} |")
out.append(''); out.append('房主视角与好友视角数值' + ('一致。' if same else '有不一致，见 json。'))
(L / 'avatar_table.md').write_text('\n'.join(out) + '\n'); print('\n'.join(out))
