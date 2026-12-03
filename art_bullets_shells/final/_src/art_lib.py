"""子弹/弹壳绘制库：shapely 矢量 + 16x 超采样；粗描边 #120605 + 平涂 + 单层阴影新月 + 高光 + 颗粒。
单位 = @1x 游戏像素；原点 = 画布中心；+x 朝右；y 向下。"""
import numpy as np, cv2, math
from shapely.geometry import Polygon, Point, LineString, box, MultiPolygon, GeometryCollection
from shapely import affinity as af
from shapely.ops import unary_union

K = 16
INK = (0x12, 0x06, 0x05)

def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def mixc(a, b, t):
    a, b = hexc(a) if isinstance(a, str) else a, hexc(b) if isinstance(b, str) else b
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))

# ---------- 几何 ----------
def ell(cx, cy, rx, ry=None, rot=0):
    ry = rx if ry is None else ry
    g = af.scale(Point(0, 0).buffer(1, 48), rx, ry)
    if rot: g = af.rotate(g, rot, origin=(0, 0), use_radians=True)
    return af.translate(g, cx, cy)
def poly(pts): return Polygon(pts)
def rpoly(pts, r):          # 圆角多边形（先内缩再外扩 = 圆掉凸角）
    return Polygon(pts).buffer(-r, join_style=1, resolution=16).buffer(r, join_style=1, resolution=16)
def capsule(x0, x1, hh): return LineString([(x0 + hh, 0), (x1 - hh, 0)]).buffer(hh, resolution=24)
def star(cx, cy, ro, ri, n, rot=0, skew=0.0):
    pts = []
    for i in range(n):
        a0 = rot + 2 * math.pi * i / n
        pts.append((cx + ro * math.cos(a0 + skew), cy + ro * math.sin(a0 + skew)))
        a1 = a0 + math.pi / n
        pts.append((cx + ri * math.cos(a1), cy + ri * math.sin(a1)))
    return Polygon(pts)
def hline(x0, y0, x1, y1, w): return LineString([(x0, y0), (x1, y1)]).buffer(w / 2, cap_style=1, resolution=8)

class Art:
    def __init__(s, cw, ch, lw=1.7, sc=1.0, shade_off=(-0.35, -1.0), seed=1):
        s.cw, s.ch, s.lw, s.sc, s.so, s.seed = cw, ch, lw, sc, shade_off, seed
        s.parts = []; s.lines = []; s.aura = None; s.overlay = []
    def _t(s, g):
        return af.scale(g, s.sc, s.sc, origin=(0, 0)) if s.sc != 1 else g
    def part(s, g, base, shade=None, hi=None, hi_col=None, shade_k=1.0):
        """g: shapely 几何；base/shade/hi_col: '#hex'。hi: 高光几何（会被 g 裁剪）"""
        g = s._t(g)
        sh = None
        if shade:
            dx, dy = s.so[0] * s.sc * shade_k, s.so[1] * s.sc * shade_k
            sh = g.difference(af.translate(g, dx, dy))
        s.parts.append(dict(g=g, base=hexc(base), shade=hexc(shade) if shade else None, sg=sh,
                            hi=s._t(hi).intersection(g) if hi is not None else None, hc=hexc(hi_col) if hi_col else None))
    def line(s, g, w=0.8, col=None, scale=True):      # 内部描线（默认墨色），宽度 w 不随 sc 放大
        s.lines.append((s._t(g) if scale else g, w, hexc(col) if col else INK, 'ink'))
    def paint(s, g, col, clip=None):                   # 直接涂色块（在所有 part 之后），可裁剪到某个 part
        s.overlay.append((s._t(g), hexc(col), clip))
    def set_aura(s, col, w, alpha=0.9): s.aura = (hexc(col), w, alpha)

    # --- 光栅化 ---
    def _mask(s, g):
        W, H = s.cw * K, s.ch * K
        m = np.zeros((H, W), np.uint8)
        if g is None or g.is_empty: return m
        geoms = [g] if isinstance(g, Polygon) else [x for x in getattr(g, 'geoms', []) if isinstance(x, Polygon)]
        for p in geoms:
            ext = np.array(p.exterior.coords); ext = ((ext + [s.cw / 2, s.ch / 2]) * K * 16).round().astype(np.int32)
            cv2.fillPoly(m, [ext], 255, lineType=cv2.LINE_8, shift=4)
            for h in p.interiors:
                hh = np.array(h.coords); hh = ((hh + [s.cw / 2, s.ch / 2]) * K * 16).round().astype(np.int32)
                cv2.fillPoly(m, [hh], 0, lineType=cv2.LINE_8, shift=4)
        return m.astype(np.float32) / 255
    def render(s, grain=1.0):
        W, H = s.cw * K, s.ch * K
        rgb = np.zeros((H, W, 3), np.float32); a = np.zeros((H, W), np.float32)
        def over(m, col, alpha=1.0):
            nonlocal rgb, a
            mm = (m * alpha)[..., None]
            rgb = np.array(col, np.float32) * mm + rgb * (1 - mm); a = mm[..., 0] + a * (1 - mm[..., 0])
        union = unary_union([p['g'] for p in s.parts])
        if s.aura:
            col, w, al = s.aura; over(s._mask(union.buffer(s.lw + w, resolution=16)), col, al)
        over(s._mask(union.buffer(s.lw, resolution=16)), INK)
        fillmask = np.zeros((H, W), np.float32)
        rng = np.random.RandomState(s.seed)
        for p in s.parts:
            m = s._mask(p['g']); over(m, p['base'])
            if p['sg'] is not None and not p['sg'].is_empty:
                over(s._mask(p['sg'].intersection(p['g'])), p['shade'])
            if p['hi'] is not None and not p['hi'].is_empty:
                over(s._mask(p['hi']), p['hc'] or (255, 255, 255))
            fillmask = np.maximum(fillmask, m)
        for g, w, col, _ in s.lines:
            over(s._mask(g.buffer(w / 2, cap_style=1, resolution=8) if not isinstance(g, Polygon) else g), col)
        for g, col, clip in s.overlay:
            gg = g if clip is None else g.intersection(s._t(clip))
            over(s._mask(gg), col)
        # 颗粒：细斑点 + 粗斑驳，只作用在填色区（墨线保持纯 #120605）
        if grain:
            n1 = cv2.GaussianBlur(rng.randn(H, W).astype(np.float32), (0, 0), K * 0.30); n1 /= (n1.std() + 1e-6)
            n2 = cv2.GaussianBlur(rng.randn(H, W).astype(np.float32), (0, 0), K * 1.3); n2 /= (n2.std() + 1e-6)
            lum = (0.055 * n1 + 0.04 * n2) * grain
            fm = cv2.erode(fillmask, np.ones((3, 3), np.uint8))[..., None]
            inkish = (np.abs(rgb - np.array(INK, np.float32)).sum(-1) < 6)[..., None]
            lf = (1 - 0.75 * rgb.mean(-1, keepdims=True) / 255)
            rgb = np.where(inkish, rgb, np.clip(rgb * (1 + lum[..., None] * fm * lf), 0, 255))
        s.rgb, s.a = rgb, a
        return s
    def out(s, scale):
        """scale: 输出像素/游戏像素，如 1、2、4。预乘平均缩放。"""
        W, H = s.cw * scale, s.ch * scale
        pm = np.dstack([s.rgb * s.a[..., None], s.a])
        r = cv2.resize(pm, (W, H), interpolation=cv2.INTER_AREA)
        al = r[..., 3:4]; col = np.where(al > 1e-4, r[..., :3] / np.maximum(al, 1e-4), 0)
        img = np.dstack([col, al * 255]).clip(0, 255).round().astype(np.uint8)
        return img  # RGBA
    def bounds(s):
        u = unary_union([p['g'] for p in s.parts]).buffer(s.lw, resolution=16); b = u.bounds
        return (round(b[2] - b[0], 1), round(b[3] - b[1], 1))
    def bbox1(s):
        al = s.out(1)[..., 3] > 40
        ys, xs = np.where(al); return (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1) if len(xs) else (0, 0)
