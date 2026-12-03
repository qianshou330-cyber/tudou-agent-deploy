#!/usr/bin/env python3
"""把 retention_art 重放到 release_sfx2 上，产物写到 release_ra_sfx2/。

基线必须是 release_sfx2（md5 8c852f157f9717388a1283c0ff1baf1c，基于 sfx1 b58b5e23）。
实际打补丁走 apply_retention_art.py（同一套锚点，可重放）。
用法  python3 tools/apply_merge_ra_sfx2.py [--out DIR] [--base DIR]
"""
import runpy, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
# 转给 apply_retention_art.py；本脚本 --help 也不触发构建（argparse 在那边）
argv = sys.argv[1:]
if '--base' not in argv:
    argv = ['--base', 'release_sfx2'] + argv
if '--out' not in argv and '-h' not in argv and '--help' not in argv:
    argv = ['--out', 'release_ra_sfx2'] + argv
sys.argv = ['apply_retention_art.py'] + argv
runpy.run_path(str(HERE / 'apply_retention_art.py'), run_name='__main__')
