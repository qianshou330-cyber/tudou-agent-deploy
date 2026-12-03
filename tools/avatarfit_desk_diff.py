#!/usr/bin/env python3
"""[AVATARFIT] 桌面离线比对：5_avatarfit 与 4_save_album 两次独立运行中，每个弹窗全部元素的位置 + 计算样式摘要（md5 前 12 位）逐个比较。"""
import json, sys, pathlib
L = pathlib.Path('/workspace/share/uploaded_game/gaps/avatarfit/logs')
tot = 0
for k in ('9', '7'):
    a = json.load(open(L / f'desktop_after_{k}.json'))['results']; b = json.load(open(L / f'desktop_before_{k}.json'))['results']
    for x, y in zip(a, b):
        assert x['scene'] == y['scene'] and x['size'] == y['size']
        sa, sb = x['snap'], y['snap']
        d = [(p[0], p[1:], q[1:]) for p, q in zip(sa, sb) if p != q]
        n = len(d) + abs(len(sa) - len(sb)); tot += n
        print(f"{'同' if n == 0 else '异'} {k} 个头像 {x['size']} {x['scene']}：元素 {len(sa)}/{len(sb)}，差异 {n}" + (f"，例 {d[:2]}" if d else ''))
print(f'合计差异 {tot}')
