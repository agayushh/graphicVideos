#!/usr/bin/env python3
"""38 · NEON — a ramen-bar neon sign writes itself stroke by stroke on a rainy brick wall, gas igniting tube by tube, reflected in wet asphalt."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

DUR, FPS = 13.0, 60
PINK, CYAN, AMBER = rgb("#FF3D8B"), rgb("#3DF2FF"), rgb("#FFB547")
NIGHT = (0x07 / 255, 0x08 / 255, 0x0D / 255)          # RGB
YG = 736.0                                              # wall base / horizon line (world px)
CX, CY = 960.0, 470.0                                   # camera pivot

# ───────────────────────── geometry: tubes from splines ─────────────────────────
def spline(pts, step=3.0):
    """centripetal Catmull-Rom through pts, dense polyline (spacing ~step px)"""
    P = [np.array(p, float) for p in pts]
    if len(P) == 2:
        n = max(2, int(np.linalg.norm(P[1] - P[0]) / step)); return np.linspace(P[0], P[1], n)
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t1 = np.linalg.norm(p1 - p0) ** .5 + 1e-6; t2 = t1 + np.linalg.norm(p2 - p1) ** .5 + 1e-6
        t3 = t2 + np.linalg.norm(p3 - p2) ** .5 + 1e-6
        n = max(4, int(np.linalg.norm(p2 - p1) / step))
        ts = np.linspace(t1, t2, n, endpoint=False)[:, None]
        A1 = (t1 - ts) / t1 * p0 + ts / t1 * p1
        A2 = (t2 - ts) / (t2 - t1) * p1 + (ts - t1) / (t2 - t1) * p2
        A3 = (t3 - ts) / (t3 - t2) * p2 + (ts - t2) / (t3 - t2) * p3
        B1 = (t2 - ts) / t2 * A1 + ts / t2 * A2
        B2 = (t3 - ts) / (t3 - t1) * A2 + (ts - t1) / (t3 - t1) * A3
        out.append((t2 - ts) / (t2 - t1) * B1 + (ts - t1) / (t2 - t1) * B2)
    out.append(P[-2][None]); return np.vstack(out)

def rpoly(pts, r=7.0, step=3.0):
    """polyline with rounded corners (bent glass)"""
    P = [np.array(p, float) for p in pts]; out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        da, dc = a - b, c - b; la, lc = np.linalg.norm(da), np.linalg.norm(dc)
        rr = min(r, la * .45, lc * .45); s, e = b + da / la * rr, b + dc / lc * rr
        out.append(s)
        n = 7
        for u in np.linspace(0, 1, n)[1:-1]: out.append((1 - u) ** 2 * s + 2 * u * (1 - u) * b + u * u * e)
        out.append(e)
    out.append(P[-1]); P = out
    res = []
    for a, b in zip(P[:-1], P[1:]):
        n = max(2, int(np.linalg.norm(b - a) / step)); res.append(np.linspace(a, b, n, endpoint=False))
    res.append(np.array(P[-1])[None]); return np.vstack(res)

def ellipse_pts(cx, cy, rx, ry, a0=-90, n=18):
    a = np.radians(a0 + np.linspace(0, 360, n + 1)); a = np.r_[a, a[1] + 2 * np.pi * 0]
    return [(cx + rx * math.cos(t), cy + ry * math.sin(t)) for t in a[:-1]] + [
        (cx + rx * math.cos(a[1]), cy + ry * math.sin(a[1]))]

# ── monoline script glyphs (unit box, y up: baseline 0, x-height 1, ascender ~1.95, descender ~ -.85) ──
GLY = {
    "n": ([[(-.1, .72), (.08, .97), (.22, .86), (.2, .45), (.16, 0)],
           [(.16, 0), (.2, .42), (.42, .93), (.74, .9), (.86, .55), (.86, .12), (1.0, .02), (1.24, .16)]], 1.3),
    "i": ([[(.0, .95), (.05, .5), (.12, .07), (.34, .0), (.56, .14)]], .75),
    "g": ([[(.84, .74), (.6, .98), (.26, .92), (.06, .55), (.2, .12), (.56, .12), (.82, .5)],
           [(.84, .98), (.84, .3), (.78, -.36), (.52, -.86), (.2, -.8), (-.02, -.52)]], 1.25),
    "h": ([[(.12, 1.96), (.1, 1.2), (.04, 0)],
           [(.06, .45), (.3, .92), (.64, .94), (.84, .6), (.86, .14), (1.0, .02), (1.24, .16)]], 1.3),
    "t": ([[(.32, 1.62), (.3, .8), (.34, .24), (.54, .02), (.8, .16)],
           [(-.02, 1.02), (.3, 1.04), (.66, 1.0)]], 1.0),
    "o": ([[(.54, .97), (.22, .92), (.04, .5), (.2, .08), (.54, .03), (.84, .22), (.92, .56), (.8, .9), (.54, .97), (.3, .94)],
           [(.82, .9), (1.0, .97), (1.2, .92)]], 1.3),
    "w": ([[(-.02, .98), (.1, .34), (.3, .04), (.46, .4), (.54, .94)],
           [(.54, .94), (.64, .4), (.82, .04), (1.0, .34), (1.1, .96), (1.34, .92)]], 1.5),
    "l": ([[(.0, .12), (.2, .75), (.52, 1.92), (.26, 2.0), (.1, 1.5), (.18, .6), (.4, .05), (.78, .14)]], 1.05),
}
IDOT = [(0.02, 1.5), (0.07, 1.5)]

U, SL, BASE, X0 = 92.0, 0.17, 490.0, 296.0

def gp(key, ox):
    return [spline([(X0 + (ox + x + SL * y) * U, BASE - y * U) for x, y in st]) for st in GLY[key][0]]

# ── block letters (monoline, rounded glass) ──
def blk(ch, x, T, w, h, r):
    B, M = T + h, T + h / 2
    if ch == "N": return [rpoly([(x, B), (x, T), (x + w, B), (x + w, T)], r)]
    if ch == "O": return [rpoly([(x + w / 2, T), (x + w, T), (x + w, B), (x, B), (x, T), (x + w / 2, T)], min(w, h) * .45)]
    if ch == "D":
        c = x + w - h / 2 * .95
        return [rpoly([(x, T), (c, T)], 1) if False else np.vstack([rpoly([(x + 0.0, B), (x, T), (c, T)], r),
                [(c + h / 2 * .95 * math.sin(a), M - h / 2 * math.cos(a)) for a in np.linspace(0, math.pi, 18)[1:]],
                rpoly([(c, B), (x, B), (x, T + h * .3)], r)[1:]])]
    if ch == "L": return [rpoly([(x, T), (x, B), (x + w * .9, B)], r)]
    if ch == "E": return [rpoly([(x + w, T), (x, T), (x, B), (x + w, B)], r), rpoly([(x, M), (x + w * .8, M)], 1)]
    if ch == "P":
        c = x + w - h * .27
        return [np.vstack([rpoly([(x, B), (x, T), (c, T)], r),
                [(c + h * .27 * math.sin(a), T + h * .27 - h * .27 * math.cos(a)) for a in np.linspace(0, math.pi, 12)[1:]],
                rpoly([(c, T + h * .54), (x, T + h * .54)], 1)[1:]])]
    if ch == "A": return [rpoly([(x, B), (x + w / 2, T), (x + w, B)], 2), rpoly([(x + w * .2, T + h * .68), (x + w * .8, T + h * .68)], 1)]
    if ch == "T": return [rpoly([(x, T), (x + w, T)], 1), rpoly([(x + w / 2, T), (x + w / 2, B)], 1)]
    return []

def stadium(x, T, w, h):
    r = h / 2 * .9; pts = []
    cxl, cxr, cy = x + r, x + w - r, T + h / 2
    for a in np.linspace(math.pi / 2, 3 * math.pi / 2, 14): pts.append((cxl + r * math.cos(a), cy - r * math.sin(a) * h / (2 * r)))
    for a in np.linspace(-math.pi / 2, math.pi / 2, 14): pts.append((cxr + r * math.cos(a), cy + r * math.sin(a) * h / (2 * r)))
    pts.append(pts[0]); return np.array(pts)

# ───────────────────────── tubes & timeline ─────────────────────────
class Tube:
    def __init__(s, paths, col, t0, dur=0.5, w=9.0, mode="std", seed=0, blink=None, name=""):
        s.paths = [np.asarray(p, float) for p in paths]; s.col, s.t0, s.dur, s.w = col, t0, dur, w
        s.mode, s.seed, s.blink, s.name = mode, seed, blink or [], name
        s.cum, off = [], 0.0
        for p in s.paths:
            d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; s.cum.append(d + off); off += d[-1]
        s.L = off

def hz(a, b):
    x = (int(a) * 374761393 + int(b) * 668265263) & 0xffffffff
    x = ((x ^ (x >> 13)) * 1274126177) & 0xffffffff
    return ((x ^ (x >> 16)) & 0xffff) / 65535.0

def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)

TUBES = []
def add(paths, col, t0, dur=.5, **k):
    TUBES.append(Tube(paths, col, t0, dur, **k)); return TUBES[-1]

def build():
    # script "night owl" (pink)
    ox = 0.0; times = dict(n=1.00, i=1.42, g=1.78, h=2.72, t=3.12, o=3.62, w=3.98, l=4.36)
    seq = [("n", 0.0), ("i", None), ("g", None), ("h", None), ("t", None)]
    adv = 0.0; pos = {}
    for k in "night": pos[k] = adv; adv += GLY[k][1]
    adv += 0.72
    for k in "owl": pos[k] = adv; adv += GLY[k][1]
    for k in "night":
        mode = "stutter" if k == "g" else "std"
        add(gp(k, pos[k]), PINK, times[k], .5 if k != "g" else 1.1, mode=mode, seed=ord(k), name=k)
    sx = lambda x, y: (X0 + (pos["i"] + x + SL * y) * U, BASE - y * U)
    add([np.array([sx(*IDOT[0]), sx(*IDOT[1])])], PINK, 1.62, .15, seed=3, name="idot")
    for k in "owl": add(gp(k, pos[k]), PINK, times[k], .5, seed=ord(k), name=k)
    # owl / noodle-bowl icon (amber + cyan eyes + pink noodles)
    IX, IY, S = 1474.0, 442.0, 1.38
    P = lambda pts: [(IX + x * S, IY + y * S) for x, y in pts]
    head = spline(P([(-80, 8), (-94, -28), (-88, -72), (-66, -110), (-46, -82), (-22, -73), (0, -71), (22, -73), (46, -82), (66, -110), (88, -72), (94, -28), (80, 8)]))
    rim = spline(P([(-104, 10), (104, 10)]))
    bowl = spline(P([(-102, 10), (-94, 62), (-56, 102), (0, 114), (56, 102), (94, 62), (102, 10)]))
    foot = spline(P([(-34, 124), (34, 124)]))
    add([head], AMBER, 4.80, .9, seed=11, name="head"); add([rim], AMBER, 5.35, .35, seed=12, name="rim")
    add([bowl, foot], AMBER, 5.55, .8, seed=13, name="bowl")
    for sgn, tt0 in ((-1, 5.95), (1, 6.12)):
        add([spline(P(ellipse_pts(sgn * 35, -32, 23, 23, 90, 14)))], CYAN, tt0, .35, seed=20 + sgn, name="eye")
        add([spline(P([(sgn * 34, -30), (sgn * 34 + .01, -29.99)]))], PINK, tt0 + .3, .05, seed=24 + sgn, w=9, name="pupil")
    add([spline(P([(-9, -9), (0, 5), (9, -9)]))], PINK, 6.40, .25, seed=30, name="beak")
    add([spline(P([(-80, 36), (-54, 52), (-27, 36), (0, 52), (27, 36), (54, 52), (80, 36)])),
         spline(P([(-62, 72), (-36, 88), (-10, 72), (16, 88), (42, 72), (66, 84)]))], PINK, 6.62, .7, seed=31, name="noodles")
    # NOODLE (cyan)
    NT, NH, NW, NG = 598.0, 56.0, 66.0, 25.0
    nx = 470.0; nt = dict(N=7.15, O=7.42, D=7.95, L=8.22, E=8.48)
    for i, ch in enumerate("NOODLE"):
        tt0 = [7.15, 7.42, 7.68, 7.95, 8.22, 8.48][i]
        add(blk(ch, nx, NT, NW, NH, 8), CYAN, tt0, .32, seed=40 + i, mode="stutter2" if i == 3 else "std", name="n" + ch)
        nx += NW + NG
    # OPEN LATE sub-sign (amber), blinks on
    sx0, sy0, sw, sh = 1330.0, 640.0, 288.0, 56.0
    add([spline(np.array(ellipse_pts(0, 0, 1, 1, 0, 4)) * 0 + 0) if False else
         rpoly([(sx0 + 20, sy0), (sx0 + sw - 20, sy0), (sx0 + sw, sy0 + 20), (sx0 + sw, sy0 + sh - 20), (sx0 + sw - 20, sy0 + sh),
                (sx0 + 20, sy0 + sh), (sx0, sy0 + sh - 20), (sx0, sy0 + 20), (sx0 + 20, sy0)], 16)],
        AMBER, 9.30, .45, w=5.5, seed=50, name="subframe")
    tx = sx0 + 24; lw, lh, lg = 20.0, 24.0, 10.0; ty = sy0 + sh / 2 - lh / 2
    blinkA = [(9.95, 10.08), (10.22, 10.35), (10.55, 99)]; blinkB = [(10.05, 10.15), (10.38, 10.45), (10.65, 99)]
    for i, ch in enumerate("OPEN"):
        add(blk(ch, tx, ty, lw, lh, 4), AMBER, 0, .1, w=5.0, mode="blink", blink=blinkA, name="s" + ch)
        tx += lw + lg
    tx += 12
    for i, ch in enumerate("LATE"):
        add(blk(ch, tx, ty, lw, lh, 4), AMBER, 0, .1, w=5.0, mode="blink", blink=blinkB, name="s" + ch)
        tx += lw + lg
build()

def std_level(u, seed, life=0.9):
    if u <= 0: return 0.0
    w = u / life
    lv = 1.0
    if u < life:
        k = int(u * 28)
        if hz(seed, k) < 0.6 * (1 - w) + 0.08: lv = 0.12 + 0.5 * hz(seed + 7, k)
    else:
        lv = 1 + 0.012 * math.sin(u * 47 + seed) + 0.008 * math.sin(u * 13.7 + seed * 2)
    return lv * smooth(u / 0.1)

STUT_OFF = [(.30, .50), (.78, .90), (1.00, 1.07)]
def tube_state(tb, t):
    """-> (front fraction 0..1, level 0..~1.1)"""
    if tb.mode == "blink":
        for a, b in tb.blink:
            if a <= t < b: return 1.0, 1.0 + 0.05 * math.sin(t * 90)
        return 0.0, 0.0
    u = t - tb.t0
    if u <= 0: return 0.0, 0.0
    if tb.mode == "stutter":
        fr = float(np.interp(u, [0, .24, .58, .70, .90, 1.0, 1.4], [0, .36, .36, .74, .74, .74, 1.0]))
        lv = 1.0
        for a, b in STUT_OFF:
            if a <= u < b: lv = 0.05 + 0.1 * hz(tb.seed, int(u * 120))
        if lv == 1.0: lv = std_level(u - 1.07, tb.seed + 5, 0.7) if u > 1.07 else 0.95
        if u < 0.30: lv = 0.55 + 0.45 * hz(tb.seed, int(u * 60))
        return fr, lv
    if tb.mode == "stutter2":
        fr = smooth(u / tb.dur)
        lv = std_level(u, tb.seed, 1.4)
        if 0.55 < u < 0.7 or 0.82 < u < 0.88: lv *= 0.1
        return fr, lv
    return smooth(u / tb.dur), std_level(u, tb.seed)

def power(t):
    """total lit amount 0..1 (for hum swell)"""
    tot = sum(tb.L for tb in TUBES)
    return sum(tb.L * f * min(1.2, l) for tb in TUBES for f, l in [tube_state(tb, t)]) / tot

# ───────────────────────── colours / textures ─────────────────────────
def bgr(c): return np.array(c[::-1], np.float32)
G22 = (np.arange(256, dtype=np.float32) / 255) ** 2.2
NIGHT_LIN = (np.array(NIGHT[::-1], np.float32)) ** 2.2

_st = {}
def static():
    if "alb" in _st: return _st
    g = np.random.default_rng(5)
    yy, xx = np.mgrid[0:H, 0:W]
    bh, bw, mo = 46, 124, 5
    row = yy // bh; off = (row % 2) * (bw // 2); col = (xx + off) // bw
    bxp = (xx + off) % bw; byp = yy % bh
    var = g.uniform(0, 1, (H // bh + 2, W // bw + 3)).astype(np.float32)[row, col]
    blot = noise_field(4, 90) * .6 + noise_field(6, 30) * .3
    fine = gaussian_filter(g.normal(0, 1, (H, W)), .8).astype(np.float32)
    base = np.array([.17, .20, .36], np.float32)           # BGR (reddish brick), gamma space
    br = base[None, None] * (0.6 + 0.75 * var)[..., None] * (1 + .28 * blot)[..., None] * (1 + .12 * fine)[..., None]
    br[(byp >= mo) & (byp < mo + 3)] *= 1.18
    br[(byp > bh - 4)] *= .8
    mortar = (bxp < mo) | (byp < mo)
    br[mortar] = (np.array([.20, .21, .22], np.float32) * (1 + .15 * fine[mortar][:, None]))
    alb = br
    # plinth
    pl = (yy >= 700) & (yy < YG)
    alb[pl] = (np.array([.25, .27, .29], np.float32) * (1 + .1 * fine[pl][:, None] + .12 * blot[pl][:, None]))
    alb[(yy >= 700) & (yy < 706)] *= .55
    # ground
    sidew = (yy >= YG) & (yy < 806); curb = (yy >= 806) & (yy < 822); road = yy >= 822
    sp = np.array([.15, .16, .17], np.float32)
    alb[sidew] = sp * (1 + .22 * blot[sidew][:, None] + .12 * fine[sidew][:, None])
    alb[curb] = np.array([.28, .29, .30], np.float32) * (1 + .1 * fine[curb][:, None])
    spk = (g.random((H, W)) > .996)[road][:, None] * .12
    alb[road] = np.array([.10, .105, .115], np.float32) * (1 + .3 * blot[road][:, None] + .22 * fine[road][:, None]) + spk
    # pipes
    for pcx in (74, 1852):
        m = (np.abs(xx - pcx) < 15) & (yy < YG)
        sh = .12 + .24 * np.sqrt(np.clip(1 - ((xx - pcx) / 15.0) ** 2, 0, 1))
        alb[m] = np.stack([sh[m] * 1.05, sh[m] * 1.0, sh[m] * .95], 1)
        for by in range(60, 700, 190):
            mb = (np.abs(xx - pcx) < 20) & (yy > by) & (yy < by + 12)
            alb[mb] = np.array([.1, .1, .11], np.float32)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    buf = np.ndarray((H, W, 4), np.uint8, s.get_data())
    buf[..., :3] = np.clip(alb * 255, 0, 255).astype(np.uint8); buf[..., 3] = 255
    s.mark_dirty(); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    # sidewalk joints (fan toward the vanishing point)
    c.set_source_rgba(.045, .048, .055, .9); c.set_line_width(2.2)
    for jx in range(-600, 2600, 230):
        c.move_to(jx, YG); c.line_to(960 + (jx - 960) * 1.28, 806); c.stroke()
    c.move_to(0, 772); c.line_to(W, 772); c.set_line_width(1.6); c.stroke()
    c.set_source_rgba(.03, .03, .035, .9); c.rectangle(0, 806, W, 4); c.fill()
    c.set_source_rgba(.02, .02, .025, .8); c.rectangle(0, 700, W, 3); c.fill()
    # transformer box + conduit + wires
    c.set_source_rgb(.05, .05, .055); c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(1735, 566); c.line_to(1735, 400); c.curve_to(1735, 340, 1700, 330, 1660, 330); c.stroke()
    c.move_to(1700, 640); c.curve_to(1620, 700, 1360, 712, 1220, 706); c.stroke()
    c.set_source_rgb(.19, .2, .22); rrect(c, 1692, 566, 90, 112, 4); c.fill()
    c.set_source_rgb(.26, .27, .29); rrect(c, 1698, 572, 78, 100, 3); c.fill()
    c.set_source_rgb(.1, .1, .11)
    for bx_, by_ in ((1704, 578), (1768, 578), (1704, 664), (1768, 664)): c.arc(bx_, by_, 3, 0, 6.3); c.fill()
    c.rectangle(1712, 600, 52, 5); c.fill(); c.rectangle(1712, 614, 36, 5); c.fill()
    s.flush(); _st["alb"] = s
    # misc: B = wetness, G = ground mask
    n = noise_field(11, 150) * .55 + noise_field(12, 52) * .3 + noise_field(13, 14) * .1
    wet = np.clip(.5 + 1.5 * n, 0, 1); wet = wet * wet * (3 - 2 * wet)
    wet = np.where(yy >= 806, np.clip(.25 + wet * 1.0, 0, 1), np.clip(.15 + wet * .8, 0, 1)).astype(np.float32)
    s2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); b2 = np.ndarray((H, W, 4), np.uint8, s2.get_data())
    b2[..., 0] = (wet * 255).astype(np.uint8); b2[..., 1] = ((yy >= YG) * 255).astype(np.uint8); b2[..., 2] = 0; b2[..., 3] = 255
    s2.mark_dirty(); _st["misc"] = s2; _st["bufs"] = (buf, b2)
    # noise for reflections (half-res, ground rows, anisotropic: coherent along y => vertical streaks)
    r = np.random.default_rng(9); nz = lambda sg, rows: (lambda a: (a / a.std()).astype(np.float32))(
        gaussian_filter(r.normal(0, 1, (rows, 960)), sg))
    _st["n1"] = nz((22, 3.2), 900); _st["n2"] = nz((5, 14), 900); _st["n3"] = nz((2, 1.5), 900)
    # drops
    dr = np.random.default_rng(21)
    big = [(dr.uniform(1.0, 12.2), dr.uniform(80, 1840), dr.uniform(YG + 40, 1070), dr.uniform(46, 120), dr.uniform(1.4, 2.2)) for _ in range(70)]
    small = [(dr.uniform(0.2, 12.9), dr.uniform(20, 1900), dr.uniform(YG + 12, 1075), dr.uniform(9, 28), dr.uniform(.35, .6)) for _ in range(620)]
    _st["big"], _st["small"] = big, small
    # rain streaks
    rr = np.random.default_rng(33)
    nb, nf = 380, 46
    _st["rain"] = dict(x=rr.uniform(-100, W + 100, nb), y=rr.uniform(0, H + 200, nb), v=rr.uniform(780, 1100, nb),
                       L=rr.uniform(34, 70, nb), a=rr.uniform(.12, .42, nb))
    _st["fore"] = dict(x=rr.uniform(-100, W + 100, nf), y=rr.uniform(0, H + 300, nf), v=rr.uniform(1500, 2100, nf),
                       L=rr.uniform(110, 210, nf), a=rr.uniform(.08, .2, nf))
    return _st

# ───────────────────────── numeric helpers ─────────────────────────
_im = {}
def imat(n_out, n_in):
    k = (n_out, n_in)
    if k not in _im:
        x = (np.arange(n_out) + .5) * n_in / n_out - .5
        i0 = np.clip(np.floor(x).astype(int), 0, n_in - 1); i1 = np.clip(i0 + 1, 0, n_in - 1); f = np.clip(x - np.floor(x), 0, 1)
        M = np.zeros((n_out, n_in), np.float32); r = np.arange(n_out)
        M[r, i0] += 1 - f; M[r, i1] += f; _im[k] = M
    return _im[k]

def upsample(a, Ho, Wo):
    h, w, _ = a.shape; Ry, Rx = imat(Ho, h), imat(Wo, w)
    t = (Ry @ a.reshape(h, w * 3)).reshape(Ho, w, 3)
    out = np.empty((Ho, Wo, 3), np.float32)
    for c in range(3): out[:, :, c] = t[:, :, c] @ Rx.T
    return out

def glow_of(C):
    s4 = C.reshape(270, 4, 480, 4, 3).mean((1, 3)); s8 = s4.reshape(135, 2, 240, 2, 3).mean((1, 3))
    g1 = gaussian_filter(s4, (2, 2, 0), mode="constant"); g2 = gaussian_filter(s4, (6, 6, 0), mode="constant")
    g3 = gaussian_filter(s8, (5, 5, 0), mode="constant"); g4 = gaussian_filter(s8, (14, 14, 0), mode="constant")
    far = upsample(g3 * .6 + g4 * .5, 270, 480)
    return upsample(g1 * 1.0 + g2 * .8 + far, H, W)

def cam(t):
    p = clamp(t / 12.6); e = p * p * (3 - 2 * p)
    s = 1.03 + 0.085 * (0.5 * p + 0.5 * e)
    return s, 10 * math.sin(t * .21) - 8 * p, 3 * math.sin(t * .17)

def setcam(c, t):
    s, dx, dy = cam(t)
    c.translate(CX + dx, CY + dy); c.scale(s, s); c.translate(-CX, -CY)

# ───────────────────────── tube drawing ─────────────────────────
def stroke_pts(c, pts, width, col, a):
    if len(pts) < 2: return
    c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    c.set_source_rgba(col[0], col[1], col[2], a); c.set_line_width(width); c.stroke()

def draw_tubes(t, c_glass, c_col, c_core):
    for c in (c_glass, c_col, c_core):
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c_col.set_operator(cairo.OPERATOR_ADD); c_core.set_operator(cairo.OPERATOR_ADD)
    for tb in TUBES:
        fr, lv = tube_state(tb, t)
        # dark glass + highlight always visible
        for p in tb.paths:
            stroke_pts(c_glass, p, tb.w + 1.5, (.07, .085, .105), .95)
            stroke_pts(c_glass, p, tb.w - 3, (.13, .15, .18), .55)
            stroke_pts(c_glass, p + np.array([-1.6, -2.0]), 1.5, (.55, .6, .7), .22)
            # electrode caps
            for q in (p[0], p[-1]): c_glass.arc(q[0], q[1], tb.w * .62, 0, 6.3); c_glass.set_source_rgba(.03, .03, .035, .95); c_glass.fill()
        if tb.w > 6:
            for k in (0.3, 0.7):
                if tb.L > 140:
                    ell_ = tb.L * k
                    for p, cu in zip(tb.paths, tb.cum):
                        if cu[0] <= ell_ <= cu[-1]:
                            i = int(np.searchsorted(cu, ell_)); q = p[min(i, len(p) - 1)]
                            c_glass.rectangle(q[0] - 3.5, q[1] - 3.5, 7, 7); c_glass.set_source_rgba(.16, .17, .19, 1); c_glass.fill()
        if fr <= 0 or lv <= 0.01: continue
        ell = fr * tb.L; col = tb.col
        for p, cu in zip(tb.paths, tb.cum):
            if ell <= cu[0]: continue
            i1 = int(np.searchsorted(cu, ell)); i1 = min(i1, len(p) - 1)
            pts = p[:i1 + 1]
            if ell < cu[-1] and i1 > 0:
                u = (ell - cu[i1 - 1]) / max(cu[i1] - cu[i1 - 1], 1e-6); pts = np.vstack([p[:i1], p[i1 - 1] + (p[i1] - p[i1 - 1]) * u])
            w = tb.w
            stroke_pts(c_col, pts, w * 1.9, col, .16 * lv)
            stroke_pts(c_col, pts, w * 1.25, col, .55 * lv)
            stroke_pts(c_col, pts, w * .75, col, .9 * lv)
            stroke_pts(c_core, pts, w * .42, (1, .9 + .1 * col[1], .9 + .1 * col[2]), .85 * min(lv, 1.15))
            if fr < 1:   # igniting head
                h0 = int(np.searchsorted(cu, ell - 34)); hp = pts[max(0, min(h0 - (cu[0] > ell - 34), len(pts) - 2)):]
                if len(hp) > 1:
                    stroke_pts(c_col, hp, w * 1.9, col, .5); stroke_pts(c_core, hp, w * .7, (1, 1, 1), .9)

# ───────────────────────── frame ─────────────────────────
def lin_of(surf):
    surf.flush(); a = np.ndarray((H, W, 4), np.uint8, surf.get_data())[:, :, :3]
    return G22[a]

AMB = np.array([.0145, .0105, .0075], np.float32)       # BGR cool moonlight / sodium haze
def tonemap(x):
    return (1 - np.exp(-1.15 * x)) ** (1 / 2.2) * 255

_gcol = {}
def render_lin(t):
    st = static()
    s, dx, dy = cam(t)
    # static scene, camera applied
    S1, c1 = new_ctx(); c1.save(); setcam(c1, t); c1.set_source_surface(st["alb"], 0, 0)
    c1.get_source().set_filter(cairo.FILTER_BILINEAR); c1.paint(); c1.restore()
    S2, c2 = new_ctx(); c2.save(); setcam(c2, t); c2.set_source_surface(st["misc"], 0, 0)
    c2.get_source().set_filter(cairo.FILTER_BILINEAR); c2.paint(); c2.restore()
    # tubes
    Sg, cg = new_ctx(); Sc, cc = new_ctx(); Sk, ck = new_ctx()
    for c in (cc, ck): c.set_source_rgb(0, 0, 0); c.paint()
    for c in (cg, cc, ck): c.save(); setcam(c, t)
    draw_tubes(t, cg, cc, ck)
    for c in (cg, cc, ck): c.restore()
    alb = lin_of(S1)
    Sg.flush(); ga = np.ndarray((H, W, 4), np.uint8, Sg.get_data()).astype(np.float32) / 255
    galb = G22[np.clip(ga[:, :, :3] / np.maximum(ga[:, :, 3:4], 1e-3) * 255, 0, 255).astype(np.uint8)]
    a = ga[:, :, 3:4]; alb = alb * (1 - a) + galb * a
    misc = np.ndarray((H, W, 4), np.uint8, S2.get_data()).astype(np.float32) / 255
    wet, ground = misc[:, :, 0], misc[:, :, 1]
    C = lin_of(Sc); K = lin_of(Sk)
    Gf = glow_of(C)
    gate = 1.0
    amb = AMB * (1 - .35 * ground[..., None])
    lin = NIGHT_LIN + alb * (amb + 5.0 * Gf * (1 - .45 * ground[..., None])) + 0.32 * Gf
    lin += C * 2.4 + K * 3.0
    gm = ground[..., None]
    lin += gm * (0.45 * Gf + wet[..., None] ** 2 * np.array([.016, .011, .008], np.float32))   # wet sheen of the sky + diffuse spill
    return lin, Gf, wet, ground, (s, dx, dy)

def ring_layer(t, refl_half, yg):
    """visible raindrop ripple rings on the wet ground + tiny impact splashes (additive)"""
    st = static(); S, c = new_ctx(); c.set_source_rgb(0, 0, 0); c.paint(); c.set_operator(cairo.OPERATOR_ADD)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for t0, x, y, Rm, life in st["big"] + st["small"]:
        age = t - t0
        if age < 0 or age > life or y < yg + 6: continue
        p = age / life; R = Rm * (1 - (1 - p) ** 2.2); fade = (1 - p) ** 1.6 * min(1, age * 12)
        # tint from local reflection colour
        jj, ii = int(clamp((y / 2 - yg / 2) , 0, refl_half.shape[0] - 1)), int(clamp(x / 2, 0, 959))
        col = refl_half[jj, ii]; lum = float(col.mean()) + 1e-4
        base = np.array([.05, .06, .08]) + np.clip(col / (lum + .02), 0, 3) * min(0.2, lum * 1.5)
        c.save(); c.translate(x, y); c.scale(1, .3)
        c.set_line_width(max(1.0, 2.6 * (1 - p) + 0.6))
        c.set_source_rgba(float(base[2]), float(base[1]), float(base[0]), float(min(1, fade * 1.3)))
        c.arc(0, 0, max(R, .5), 0, 6.3); c.stroke(); c.restore()
    return lin_of(S)

def reflection(lin, wet, t, yg):
    st = static()
    half = lin.reshape(540, 2, 960, 2, 3).mean((1, 3))
    j0 = max(0, int(yg // 2) - 1); rows = np.arange(j0, 540, dtype=np.float32); nr = len(rows)
    yg2 = yg / 2; d = np.clip((rows - yg2) / (540 - yg2), 0, 1)[:, None]
    off = int(t * 11) % 300
    n1 = st["n1"][off:off + nr]; n2 = st["n2"][off:off + nr]; n3 = st["n3"][off * 2 % 300:off * 2 % 300 + nr]
    wetH = wet[j0 * 2:1080:2, ::2][:nr]
    amp = (1.6 + 5.0 * d) * (.45 + .8 * (1 - wetH))
    ddx = amp * (n1 * .75 + n2 * .55 + n3 * .25)
    ddy = (1.2 + 3 * d) * n2 * .4
    # raindrop ripple displacement
    jj = rows[:, None] + 0 * ddx; ii = np.arange(960, dtype=np.float32)[None] + 0 * ddx
    for t0, x, y, Rm, life in st["big"]:
        age = t - t0
        if age < 0 or age > life or y < yg + 6: continue
        p = age / life; R = Rm * (1 - (1 - p) ** 2.2) / 2; px, py = x / 2, y / 2; wd = 3.5 + 3 * p
        ya, yb = int(max(j0, py - (R + 3 * wd) * .35 - 2)) - j0, int(min(539, py + (R + 3 * wd) * .35 + 2)) - j0 + 1
        xa, xb = int(max(0, px - R - 3 * wd)), int(min(960, px + R + 3 * wd))
        if yb <= ya or xb <= xa: continue
        gy, gx = np.mgrid[ya:yb, xa:xb].astype(np.float32); ry = (gy + j0 - py) / .35; rx = gx - px
        r = np.sqrt(rx * rx + ry * ry) + 1e-3; q = (r - R) / wd
        prof = np.exp(-q * q) * np.cos(q * 2.4) * (1 - p) ** 1.4 * 7.0
        ddx[ya:yb, xa:xb] += prof * rx / r; ddy[ya:yb, xa:xb] += prof * ry / r * .5
    K = 1.45
    src_y = yg2 - (rows[:, None] + .5 - yg2) * K + ddy; src_x = ii + ddx
    out = np.empty((nr, 960, 3), np.float32)
    for c_ in range(3):
        out[:, :, c_] = map_coordinates(half[:, :, c_], [np.clip(src_y, 0, 539), np.clip(src_x, 0, 959)], order=1, mode="nearest")
    # distance- and roughness-dependent vertical blur (streaks)
    lv = [out] + [gaussian_filter1d(out, s_, axis=0, mode="nearest") for s_ in (2.0, 6.0, 15.0)]
    lv = [gaussian_filter1d(v, 1.2, axis=1) for v in lv]
    sig = (0.6 + 4.0 * (1 - wetH) + 4.5 * d) * 1.0                 # target blur
    pos = np.clip(np.interp(sig, [0, 2, 6, 15], [0, 1, 2, 3]), 0, 3)
    i0 = np.clip(np.floor(pos).astype(int), 0, 2); f = (pos - i0)[..., None]
    stack = np.stack(lv, 0)
    ri, ci = np.mgrid[0:nr, 0:960]
    res = stack[i0, ri, ci] * (1 - f) + stack[i0 + 1, ri, ci] * f
    res *= ((0.28 + 1.0 * wetH) * np.exp(-1.2 * d))[..., None]
    return res, j0

def render_frame(n):
    t = n / FPS
    lin, Gf, wet, ground, (s, dx, dy) = render_lin(t)
    yg = CY + dy + (YG - CY) * s
    refl, j0 = reflection(lin, wet, t, yg)
    # ring splashes added into reflection (half-res coords for tint)
    rings = ring_layer(t, refl, yg)
    ru = upsample(refl, (540 - j0) * 2, W)
    g_ = ground[j0 * 2:, :, None]
    lin[j0 * 2:] += ru * g_ * 1.0
    lin += rings * ground[..., None] * 1.2
    # rain
    rs, rc = new_ctx(); rc.set_source_rgb(0, 0, 0); rc.paint(); rc.set_operator(cairo.OPERATOR_ADD); rc.set_line_cap(cairo.LINE_CAP_ROUND)
    st = static()
    for key, wdt in (("rain", 1.3), ("fore", 3.2)):
        r = st[key]; span = H + 400
        ys = (r["y"] + r["v"] * t) % span - 200; xs = r["x"] - 0.11 * (r["v"] * t)
        xs = (xs + 300) % (W + 600) - 300
        for x, y, L, a in zip(xs, ys, r["L"], r["a"]):
            rc.move_to(x, y); rc.line_to(x - .11 * L, y - L); rc.set_source_rgba(a, a, a, 1); rc.set_line_width(wdt); rc.stroke()
    Mr = lin_of(rs)[:, :, :1] if False else (np.ndarray((H, W, 4), np.uint8, rs.get_data())[:, :, :1].astype(np.float32) / 255)
    rl = Mr * (0.010 + 2.4 * Gf + 0.45 * Gf.mean(2, keepdims=True))
    lin += rl
    out = tonemap(lin)
    fade = smooth(t / 0.9); out *= fade
    # caption
    ca = smooth(prog(t, 11.0, 11.9))
    if ca > 0:
        cs, cc = new_ctx(); cy_ = 1042
        cc.save(); cc.translate(W / 2, cy_ - 8); cc.scale(1, .14)
        grad = cairo.RadialGradient(0, 0, 10, 0, 0, 380); grad.add_color_stop_rgba(0, 0, 0, 0, .6 * ca); grad.add_color_stop_rgba(1, 0, 0, 0, 0)
        cc.set_source(grad); cc.rectangle(-400, -400, 800, 800); cc.fill(); cc.restore()
        out = overlay(out, cs)
        cs, cc = new_ctx()
        centred(cc, "Open till 3 a.m.", W / 2, cy_, 27, "C059", rgb("#FFD9A0"), italic=True, track=5, alpha=.85 * ca)
        out = overlay(out, cs)
    return finish(out, n, paper=0, grain_amt=2.6, vignette=0.38).tobytes()

# ───────────────────────── audio ─────────────────────────
def ep(f, d=1.6, vel=1.0, detune=1.0):
    """warm electric piano: tine + body, soft attack"""
    t = sfx.tt(d); ph = 2 * np.pi * f * t
    tine = np.sin(ph * 3.0 * detune + 1.2 * np.sin(ph)) * np.exp(-t * 9) * .25 * vel
    body = np.sin(ph + (0.7 * vel) * np.sin(ph * detune) * np.exp(-t * 3.5)) * np.exp(-t * 1.5)
    sub = np.sin(ph * .5) * np.exp(-t * 2.5) * .15
    trem = 1 + .12 * np.sin(2 * np.pi * 4.6 * t)
    return (body + tine + sub) * trem * np.minimum(1, t * 260)

def make_audio(path):
    SR = sfx.SR; rng = np.random.default_rng(38)
    m = sfx.Mix(DUR); tg = np.arange(0, DUR, 0.01)
    # ── rain bed ──
    for pan in (-.85, .85):
        r = sfx.lp(sfx.hp(sfx.noise(DUR), 700), 9000)
        r = r * (.85 + .15 * sfx.lp(sfx.noise(DUR), 3)[:len(r)] * 40)
        env = np.minimum(1, sfx.tt(DUR) / 1.2)
        m.add(r * env * .038, 0, 1.0, pan)
    m.add(sfx.lp(sfx.noise(DUR), 260) * np.minimum(1, sfx.tt(DUR) / 2) * .025, 0, 1.0)
    for pan in (-.7, .7):
        m.add(sfx.crackle(DUR, 160) * .05, 0, 1, pan, rev=.1)
    for _ in range(26):                                     # gutter drips
        f = rng.choice([1760, 2093, 2349, 2637, 3136]); tt_ = rng.uniform(.5, 12.5)
        t_ = sfx.tt(.25); m.add(np.sin(2 * np.pi * f * t_ * (1 + .2 * np.exp(-t_ * 60))) * np.exp(-t_ * 40) * .5, tt_, .012, rng.uniform(-.8, .8), rev=.6)
    # ── power: relay clunk, ballast hum swell ──
    m.add(sfx.thud(.5), .72, .30); m.add(sfx.tock(1100, .06), .70, .5)
    P = np.array([power(x) for x in tg]); Pe = np.interp(sfx.tt(DUR), tg, P)
    Pe = sfx.lp(Pe, 18, 1); Pe = np.clip(Pe, 0, None); tt = sfx.tt(DUR)
    swell = (np.minimum(1, tt / .9) * .35 + Pe * .85)
    hum = sum(a * np.sin(2 * np.pi * 100 * k * tt + k) for k, a in ((1, 1), (2, .5), (3, .32), (4, .18), (5, .1), (6, .08)))
    m.add(hum * swell * .034 * (1 + .04 * np.sin(2 * np.pi * .3 * tt)), 0, 1.0, 0)
    buzz = sfx.bp(sfx.noise(DUR), 1800, 5200) * np.abs(np.sin(2 * np.pi * 50 * tt)) ** 3 * Pe * .55
    m.add(buzz, 0, .10, 0, rev=.05)
    m.add(sfx.lp(sfx.noise(DUR), 900) * Pe * .12, 0, .1, .3)
    # ── ignition crackles (synced to the tube timeline) ──
    for tb in TUBES:
        if tb.mode == "blink":
            for a, b in tb.blink:
                if a < DUR:
                    m.add(sfx.tock(2300, .04), a, .22, .5, rev=.2)
                    m.add(sfx.hp(sfx.noise(.05), 2500) * np.exp(-sfx.tt(.05) * 90), a, .22, .5)
                    if b < DUR: m.add(sfx.tock(1700, .03), b, .10, .5)
            continue
        t0 = tb.t0; zap = sfx.bp(sfx.noise(.09), 2500, 9500) * np.exp(-sfx.tt(.09) * 55)
        big = tb.name in ("g", "head") or tb.name == "subframe"
        pan = float(np.clip((np.mean([p[:, 0].mean() for p in tb.paths]) - 960) / 700, -.8, .8))
        m.add(zap * (1 if not big else 1.5), t0, .30, pan, rev=.15)
        m.add(sfx.crackle(max(.1, tb.dur * 1.2), 70) * .8, t0, .22, pan, rev=.2)
        if tb.mode != "blink" and tb.L > 100: m.add(sfx.tock(rng.choice([1900, 2200, 2600]), .04), t0 + tb.dur * .9, .10, pan, rev=.25)
        # flicker clicks at the dips
        if tb.mode == "std":
            for k in range(26):
                if hz(tb.seed, k) < .6 * (1 - k / 26 / 1.0) + .08 and hz(tb.seed, k - 1) >= .5: m.add(sfx.hp(sfx.noise(.02), 3000) * np.exp(-sfx.tt(.02) * 120), t0 + k / 28, .22, pan)
    # stutter on "g"
    g_ = [tb for tb in TUBES if tb.name == "g"][0]
    for a, b in STUT_OFF:
        m.add(sfx.crackle(.12, 200) * 1.2, g_.t0 + a - .03, .3, -.1, rev=.2); m.add(sfx.tock(2000, .03), g_.t0 + a, .2, -.1)
        m.add(sfx.bp(sfx.noise(.14), 600, 2400) * np.exp(-sfx.tt(.14) * 25), g_.t0 + b - .01, .3, -.1)
    # ── lo-fi score (sub-mix) ──
    mus = sfx.Mix(DUR); B = 60 / 76; bar = 4 * B; T0 = .6
    chords = [  # (voicing, bass root)
        ([57, 60, 64, 67], 41), ([55, 59, 62, 66], 40), ([53, 57, 60, 64], 38), ([53, 59, 62, 64], 43), ([59, 62, 64, 67], 36)]
    prog_ = [0, 1, 2, 2, 3, 3, 4, 4, 4, 4, 4, 4]     # per half-bar... mapped below
    # half-bar chord timeline: bars from T0 -> Fmaj9 | Em9 | Dm9 G13 (half each) | Cmaj9 (held)
    cht = [(T0, 0), (T0 + bar, 1), (T0 + 2 * bar, 2), (T0 + 2 * bar + 2 * B, 3), (T0 + 3 * bar, 4)]
    swing = lambda k: (k // 2) * B + (k % 2) * B * (2 / 3)            # swung eighth positions within beats
    for ci, (ct, cidx) in enumerate(cht):
        end = cht[ci + 1][0] if ci + 1 < len(cht) else DUR
        v, root = chords[cidx]; ln = end - ct
        gain = .05 if ct > 1.0 else .035
        # held comp: long chord, then swung stabs
        for j, nn in enumerate(v):
            mus.add(ep(sfx.note(nn), min(3.5, ln + .5), 1.0, 1.0 + .001 * j), ct + .012 * j, gain, (-.35, -.1, .1, .35)[j], rev=.4)
        if ct < T0 + 3 * bar - .01:
            for k in (3, 6) if ln > 2.5 * B else (3,):
                tt_ = ct + swing(k)
                if tt_ < end - .1:
                    for j, nn in enumerate(v[1:]): mus.add(ep(sfx.note(nn), 1.0, .8), tt_ + .01 * j, gain * .55, (-.2, 0, .2)[j], rev=.35)
        # bass walking line, enters with bar 2
        if ct >= T0 + bar - .01 and ct < T0 + 3 * bar + .1:
            seq = [root, root + 7, root + 12, root + 10 if cidx not in (3,) else root + 11]
            nsteps = int(round(ln / B))
            for k in range(nsteps):
                nn = seq[k % 4]
                if k == nsteps - 1: nn = (chords[cidx + 1][1] if cidx + 1 < len(chords) else root) + 1 * (1 if chords[min(cidx + 1, 4)][1] < root else -1)
                mus.add(sfx.bass(sfx.note(nn + (12 if nn < 40 else 0)), .55, 520), ct + k * B + .005, .2, -.05)
        if cidx == 4:
            mus.add(sfx.bass(sfx.note(36 + 12), 3.0, 420), ct, .22, 0)
            for j, nn in enumerate((59, 62, 64, 67, 71, 74)):
                mus.add(ep(sfx.note(nn), 3.0, .9), ct + .05 + j * .055, .045, -.3 + j * .12, rev=.5)
    # brushes / light drums enter in bar 3
    for k in range(int((DUR - T0) / B) + 1):
        bt = T0 + k * B
        if bt < T0 + 2 * bar - .01 or bt > T0 + 3 * bar + 2.7: continue
        if k % 2 == 0: mus.add(sfx.lp(sfx.kick(.3, 100, 46), 400), bt, .30)
        else:
            sn = sfx.bp(sfx.noise(.22), 1500, 7000) * np.exp(-sfx.tt(.22) * 14) * .6; mus.add(sn, bt, .09, .1, rev=.2)
        mus.add(sfx.hat(.05, 70), bt, .05, -.25); mus.add(sfx.hat(.04, 90), bt + B * 2 / 3, .035, -.25)
    # sparse melody (rhodes + glassy bell on the final)
    mel = [(T0 + .0 * B + 4 * B, 76, .5), (T0 + bar + 2 * B, 74, .5), (T0 + bar + 3 * B, 71, 1.0),
           (T0 + 2 * bar + 0 * B, 69, .8), (T0 + 2 * bar + 1.5 * B, 72, .6), (T0 + 2 * bar + 2 * B, 71, .6), (T0 + 2 * bar + 3 * B, 67, 1.0),
           (T0 + 3 * bar + .2, 76, 2.5), (T0 + 3 * bar + 2.5 * B, 79, 2.0)]
    for tt_, nn, dd in mel:
        mus.add(ep(sfx.note(nn), 2.2, .7), tt_, .06, .35, rev=.5)
    mus.add(sfx.bell(sfx.note(91), 2.5) * .5, 10.45, .05, .4, rev=.6)
    # tape character
    mus.dry = sfx.lp(mus.dry.T, 5200, 2).T; mus.send = sfx.lp(mus.send.T, 4200, 2).T
    mus.dry += (sfx.lp(sfx.noise(DUR), 3000) * .0025)[:, None]
    fadein = np.minimum(1, np.arange(mus.N) / SR / 1.0)[:, None]
    m.dry += mus.dry * fadein * 1.0; m.send += mus.send * fadein
    # ceiling vinyl dust
    m.add(sfx.crackle(DUR, 11) * .06, 0, 1, .2, rev=.1)
    m.master(path, rt=2.4, wet=.3, drive=1.25, fade=.8)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "38_neon", make_audio)
