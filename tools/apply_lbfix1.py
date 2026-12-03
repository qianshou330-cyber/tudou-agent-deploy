#!/usr/bin/env python3
"""lbfix1: 修 window.__lb 测试钩子引用已删除的 lbWeekId（读 __lb 会 ReferenceError）。
只改 1 处锚点，不影响玩家界面、排行榜请求和快照。
用法: python3 tools/apply_lbfix1.py --base release_vfx2 --out release_lbfix1
允许的基线: lbsrv a46b282b / vfxsmoke 2603b88c / vfx2 初版 9e945c5b / 当前 vfx2 59b6401c
（程序2 在初版 9e945c5b 之后重打了 release_vfx2，现盘文件是 59b6401c。）
"""
import argparse, hashlib, os, shutil, sys
BASES = {
    'a46b282bd57f8d2056f9d09be1644e71': 'lbsrv',
    '2603b88c9877057060ec542388248072': 'vfxsmoke',
    '9e945c5b31bed2ab464f3bc064c86882': 'vfx2',
    '59b6401cbdb366f3ecbb401db958a301': 'vfx2',
}
OLD = "get() { return { api: LbApi, open: lbOpen, week: lbWeekId }; }"
NEW = "get() { return { api: LbApi, open: lbOpen, week: null }; }"
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    src = os.path.join(a.base, 'index.html')
    raw = open(src, 'rb').read(); md5 = hashlib.md5(raw).hexdigest()
    if md5 not in BASES: sys.exit(f'基线 md5 {md5} 不在允许列表')
    s = raw.decode('utf-8')
    if s.count(OLD) != 1: sys.exit(f'锚点出现 {s.count(OLD)} 次，应为 1')
    s = s.replace(OLD, NEW)
    if os.path.exists(a.out): sys.exit(f'{a.out} 已存在，不覆盖')
    shutil.copytree(a.base, a.out)
    open(os.path.join(a.out, 'index.html'), 'wb').write(s.encode('utf-8'))
    print(BASES[md5], '->', hashlib.md5(s.encode('utf-8')).hexdigest())
if __name__ == '__main__': main()
