#!/usr/bin/env python3
"""Convert all PNG screenshots under a docs/*_build directory to JPG (q=86) and remove the raw PNGs."""
import pathlib, sys
from PIL import Image

if len(sys.argv) < 2:
    sys.exit('usage: png2jpg_docs.py <docs_dir>')
root = pathlib.Path(sys.argv[1])
pngs = sorted(root.rglob('*.png'))
raw_b = jpg_b = 0
for p in pngs:
    raw_b += p.stat().st_size
    dst = p.with_suffix('.jpg')
    Image.open(p).convert('RGB').save(dst, format='JPEG', quality=86, optimize=True)
    jpg_b += dst.stat().st_size
    p.unlink()
print(f'[png2jpg_docs] {root}: converted {len(pngs)} PNGs ({raw_b/1024:.0f} KB -> {jpg_b/1024:.0f} KB)')
