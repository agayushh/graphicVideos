#!/usr/bin/env python3
"""37 · REFRACT — glass objects (a reeded panel, a sphere, a bevelled slab, a prism) refract a Swiss poster, then align under a wordmark."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, map_coordinates

DUR, FPS = 12.0, 60
PAPER, INK, COBALT, APRICOT = rgb("#F3F1EC"), rgb("#121212"), rgb("#2346FF"), rgb("#FF9A62")
DEEP = rgb("#E2DED3")
SANS, SERIF = "Nimbus Sans", "Noto Serif Display"
ML, MR = 80, W - 80                       # poster margins
COL = (MR - ML) / 12                      # grid column

# ───────────────────────────── poster ─────────────────────────────
def _fit():
    s, c = new_ctx(); font(c, SANS, 100, True)
    em = text_w(c, "THROUGH") / 100
    size = (MR - ML) / (em - 7 * 0.018)
    return size
BIG = _fit(); CAP = BIG * 0.729; TRK = -0.018 * BIG
Y1 = 190 + CAP; Y2 = Y1 + 40 + CAP                   # SEE / THROUGH baselines
SLOTS = (480, 800, 1120, 1440)                       # final row x centres
SW_Y0, SW_Y1 = 590, 830

def grid(c, a=1.0):
    c.set_source_rgba(*INK, 0.075 * a); c.set_line_width(1)
    for i in range(13):
        x = round(ML + i * COL) + 0.5; c.move_to(x, 100); c.line_to(x, 1000)
    c.stroke()
    c.set_source_rgba(*INK, 0.85 * a); c.set_line_width(2)
    c.move_to(ML, 101); c.line_to(MR, 101); c.stroke()
    c.set_line_width(1); c.set_source_rgba(*INK, 0.55 * a)
    c.move_to(ML, 878.5); c.line_to(MR, 878.5); c.stroke()

def cross(c, x, y, r=9, a=1.0):
    c.set_source_rgba(*INK, 0.8 * a); c.set_line_width(1.5)
    c.move_to(x - r, y); c.line_to(x + r, y); c.move_to(x, y - r); c.line_to(x, y + r); c.stroke()

def small(c, s, x, y, size=15, bold=False, a=1.0, align="left", col=INK, track=3.2):
    plain(c, s, x, y, size, col, face=SANS, bold=bold, track=track, align=align, alpha=a)

def header(c, a, right):
    small(c, "PRISM & PANE", ML, 80, 16, True, a)
    small(c, "OPTICAL OBJECTS / GLASS FRAGRANCE", ML + 4 * COL, 80, 16, False, a)
    small(c, right, MR, 80, 16, True, a, "right")

def poster_a(t):
    s, c = new_ctx(); c.set_source_rgb(*PAPER); c.paint()
    ea = eio_cubic(prog(t, 0.0, 0.9))
    grid(c, ea); header(c, ea, "N°37 — FW 2026")
    c.set_source_rgb(*COBALT); c.rectangle(ML + 6 * COL, 190, MR - ML - 6 * COL, CAP)
    wp = eo_expo(prog(t, 0.25, 1.05))
    c.fill()
    c.set_source_rgb(*APRICOT); c.arc(MR - CAP / 2, 190 + CAP / 2, CAP / 2 * wp, 0, 2 * math.pi); c.fill()
    for (x, y) in ((ML, 150), (MR, 150), (ML, 800), (MR, 800)): cross(c, x, y, 9, ea)
    ox = ML - 0.036 * BIG
    reveal(c, "SEE", ox, Y1, BIG, t, 0.12, INK, face=SANS, bold=True, stagger=0.07, dur=1.0, align="left",
           track=TRK, clip=(190 - 8, Y1 + 12))
    reveal(c, "THROUGH", ox, Y2, BIG, t, 0.30, INK, face=SANS, bold=True, stagger=0.055, dur=1.0, align="left",
           track=TRK, clip=(Y1 + 40 - 8, Y2 + 12))
    eb = eio_cubic(prog(t, 1.0, 1.8))
    c.set_source_rgba(*APRICOT, eb); c.rectangle(ML, 800, COL, 9); c.fill()
    small(c, "PRISM & PANE", ML, 930, 15, True, eb)
    small(c, "Optics & fragrance, Paris — Lisbon", ML, 956, 15, False, eb, track=1.2)
    small(c, "EAU DE VERRE N°37", ML + 3 * COL, 930, 15, True, eb)
    small(c, "Eau de parfum, 50 ml, cut glass", ML + 3 * COL, 956, 15, False, eb, track=1.2)
    small(c, "FW 2026", ML + 9 * COL, 930, 15, True, eb)
    small(c, "Look through it.", ML + 9 * COL, 956, 15, False, eb, track=1.2)
    small(c, "01", ML, 862, 15, True, eb); small(c, "SEE THROUGH", MR, 862, 15, False, eb, "right")
    return s

def poster_b():
    s, c = new_ctx(); c.set_source_rgb(*PAPER); c.paint()
    grid(c); header(c, 1.0, "N°37 — FW 2026")
    for (x, y) in ((ML, 150), (MR, 150), (ML, 800), (MR, 800)): cross(c, x, y, 9)
    # swatch band the glass will stand on
    cols = (COBALT, APRICOT, DEEP, INK)
    for i, cc in enumerate(cols):
        x0 = SLOTS[i] - 160
        c.set_source_rgb(*cc); c.rectangle(x0, SW_Y0, 320, SW_Y1 - SW_Y0); c.fill()
    c.set_source_rgba(*INK, 0.5); c.set_line_width(1.2)
    for k in range(0, 320, 10):                                   # fine pinstripes on the third swatch
        c.move_to(SLOTS[2] - 160 + k + 0.5, SW_Y0); c.line_to(SLOTS[2] - 160 + k + 0.5, SW_Y1)
    c.stroke()
    x0 = SLOTS[0] - 160                                           # test lines for the lenses to bend
    c.set_source_rgb(*PAPER)
    for dx_, ww in ((92, 5), (150, 3), (228, 5)): c.rectangle(x0 + dx_, SW_Y0, ww, SW_Y1 - SW_Y0); c.fill()
    x0 = SLOTS[1] - 160; c.set_source_rgb(*INK)
    for dy_, hh_ in ((92, 8), (150, 4)): c.rectangle(x0, SW_Y0 + dy_, 320, hh_); c.fill()
    x0 = SLOTS[3] - 160
    for dx_, ww, cc in ((50, 16, COBALT), (112, 9, APRICOT), (176, 5, PAPER), (232, 16, APRICOT), (278, 6, COBALT)):
        c.set_source_rgb(*cc); c.rectangle(x0 + dx_, SW_Y0, ww, SW_Y1 - SW_Y0); c.fill()
    # wordmark: roman + italic ampersand
    size = 262; by = 405
    font(c, SERIF, size, False, False); w1 = text_w(c, "Prism", -4)
    font(c, SERIF, size, False, True); w2 = text_w(c, "&", 0)
    font(c, SERIF, size, False, False); w3 = text_w(c, "Pane", -4)
    gap = 34; tot = w1 + w2 + w3 + 2 * gap; x = W / 2 - tot / 2
    plain(c, "Prism", x, by, size, INK, face=SERIF, track=-4)
    plain(c, "&", x + w1 + gap, by, size, COBALT, face=SERIF, italic=True)
    plain(c, "Pane", x + w1 + gap + w2 + gap, by, size, INK, face=SERIF, track=-4)
    labels = ("01  PRISM", "02  SPHERE", "03  SLAB", "04  FLUTED PANEL")
    for i, lb in enumerate(labels):
        small(c, lb, SLOTS[i] - 160, SW_Y1 + 30, 14, i == 3, 1.0, track=3)
    small(c, "PRISM & PANE", ML, 930, 15, True); small(c, "Optics & fragrance, Paris — Lisbon", ML, 956, 15, False, track=1.2)
    small(c, "FW 2026", ML + 9 * COL, 930, 15, True); small(c, "Look through it.", ML + 9 * COL, 956, 15, False, track=1.2)
    small(c, "02", ML, 862, 15, True); small(c, "WORDMARK", MR, 862, 15, False, 1.0, "right")
    return s

def planes(surf):
    return np.ascontiguousarray(arr(surf).transpose(2, 0, 1))

_P = {}
def poster_planes(t):
    tex = paper_texture(0.22)[..., 0][None]
    if t >= 2.0:
        if "A" not in _P: _P["A"] = planes(poster_a(9.0)) * tex
        a = _P["A"]
    else:
        a = planes(poster_a(t)) * tex
    if "B" not in _P: _P["B"] = planes(poster_b()) * tex
    return a, _P["B"]

def layer(img, x0, y0, w, h, fn):
    """draw with cairo into a small transparent patch and composite it onto planar img"""
    x0, y0, w, h = int(x0), int(y0), int(w), int(h)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    c.translate(-x0, -y0); fn(c); s.flush()
    a = np.ndarray((h, s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :w].astype(np.float32)
    al = a[..., 3] / 255
    sub = img[:, y0:y0 + h, x0:x0 + w]
    for k in range(3): sub[k] = sub[k] * (1 - al) + a[..., k]

FIGS = ((0.8, "FIG. 1  FLUTED PANEL", "Reeded glass, 12 mm · n 1.52"),
        (3.2, "FIG. 2  BALL LENS", "Solid sphere, 80 mm · n 1.52"),
        (5.4, "FIG. 3  BEVELLED SLAB", "Frosted edge, 20 mm · n 1.52"),
        (6.4, "FIG. 4  PRISM", "Apex 60° · dispersion on"))

def dyn_text(img, t):
    # figure caption (crossfades) on A, tagline on B
    def fn(c):
        for i, (t0, a_, b_) in enumerate(FIGS):
            t1 = FIGS[i + 1][0] if i + 1 < len(FIGS) else 8.0
            al = eio_cubic(prog(t, t0, t0 + 0.5)) * (1 - eio_cubic(prog(t, t1 - 0.25 if i + 1 < len(FIGS) else 7.4,
                                                                         t1 + 0.25 if i + 1 < len(FIGS) else 7.9)))
            if al > 0.003:
                small(c, a_, ML + 6 * COL, 930, 15, True, al); small(c, b_, ML + 6 * COL, 956, 15, False, al, track=1.2)
    if 0.8 < t < 8.2:
        # caption only exists on poster A; masked by the reveal edge below
        layer(img, ML + 6 * COL - 4, 905, 420, 70, fn)

def tagline(img, t):
    if t < 10.0: return
    def fn(c):
        reveal(c, "Light, rearranged.", W / 2, 508, 46, t, 10.0, INK, face=SERIF, bold=False, italic=True,
               stagger=0.028, dur=0.8, align="center", track=0.5, clip=(460, 535))
        a = eio_cubic(prog(t, 10.5, 11.2))
        c.set_source_rgba(*APRICOT, a); c.rectangle(W / 2 - 24, 548, 48, 4); c.fill()
    layer(img, W // 2 - 360, 450, 720, 120, fn)

# ───────────────────────────── choreography ─────────────────────────────
def e_lin(x): return x
def e_o5(x): return 1 - (1 - x) ** 5
def e_o4(x): return 1 - (1 - x) ** 4
def e_io(x): return eio_cubic(x)
def e_mix(x): return 0.62 * x + 0.38 * eio_cubic(x)
EASE = dict(lin=e_lin, o5=e_o5, o4=e_o4, io=e_io, mix=e_mix)

class Track:
    def __init__(self, keys): self.k = keys
    def at(self, t):
        k = self.k
        if t <= k[0][0]: return np.array(k[0][1], float)
        for (t0, v0, *_), (t1, v1, ez) in zip(k, k[1:]):
            if t <= t1:
                u = EASE[ez]((t - t0) / (t1 - t0))
                return np.array(v0, float) * (1 - u) + np.array(v1, float) * u
        return np.array(k[-1][1], float)

# (x, y, p1, p2, rot)
PANEL_A = Track([(0.5, (-440, 540, 420, 1300, -0.05)), (5.0, (2400, 540, 420, 1300, -0.05), "mix"),
                 (7.3, (2400, 540, 420, 1300, -0.05), "lin"), (7.31, (-440, 540, 420, 1300, -0.05), "lin"),
                 (9.1, (2400, 540, 420, 1300, -0.05), "mix")])
SPHERE = Track([(2.7, (330, -330, 190, 0, 0)), (4.5, (560, 352, 190, 0, 0), "o5"),
                (6.7, (1090, 585, 190, 0, 0), "io"), (8.9, (1010, 540, 196, 0, 0), "io"),
                (10.3, (SLOTS[1], 715, 108, 0, 0), "io")])
SLAB = Track([(4.9, (1580, 1500, 400, 560, 0.85)), (6.9, (1500, 500, 400, 560, -0.06), "o4"),
              (8.8, (1450, 470, 400, 560, 0.04), "io"), (10.2, (SLOTS[2], 710, 165, 240, 0.0), "io")])
PRISM = Track([(5.9, (-330, 940, 330, 0, -1.5)), (7.7, (420, 640, 330, 0, 0.03), "o4"),
               (8.9, (450, 655, 330, 0, -0.02), "io"), (10.1, (SLOTS[0], 750, 240, 0, 0.0), "io")])
PANEL_B = Track([(9.2, (SLOTS[3], -520, 240, 250, 0.30)), (10.5, (SLOTS[3], 705, 240, 250, 0.0), "o5")])

OBJS = (("slab", SLAB, 4.9), ("prism", PRISM, 5.9), ("sphere", SPHERE, 2.7), ("panel", PANEL_A, 0.5), ("panel", PANEL_B, 9.2))

def obj_state(kind, tr, t):
    x, y, p1, p2, rot = tr.at(t)
    if t > 10.2 and kind != "panel" or (t > 10.5 and kind == "panel"):
        k = eio_cubic(prog(t, 10.2, 11.0)); tt = t - 10.2
        y += 3.5 * k * math.sin(tt * 1.3 + x * 0.01); rot += 0.018 * k * math.sin(tt * 0.9 + x * 0.02)
    return dict(kind=kind, x=x, y=y, p1=p1, p2=p2, rot=rot)

def extent(o):
    k, c, s = o["kind"], abs(math.cos(o["rot"])), abs(math.sin(o["rot"]))
    if k == "sphere": return o["p1"], o["p1"], o["p1"] * 2
    if k in ("panel", "slab"):
        hw, hh = o["p1"] / 2, o["p2"] / 2
        return hw * c + hh * s, hh * c + hw * s, o["p2"] * 0.75 if k == "slab" else min(o["p2"], 700) * 0.55
    a = o["p1"]; return a * 0.62, a * 0.62, a * 1.1

# ───────────────────────────── glass geometry ─────────────────────────────
def sdf_rr(lx, ly, hw, hh, r):
    qx = np.abs(lx) - (hw - r); qy = np.abs(ly) - (hh - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r, qx, qy

def aa(d): return np.clip(0.5 - d, 0, 1).astype(np.float32)

def loc(X, Y, o):
    dx = X - o["x"]; dy = Y - o["y"]; c, s = math.cos(o["rot"]), math.sin(o["rot"])
    return c * dx + s * dy, -s * dx + c * dy, c, s

def g_sphere(X, Y, o, t, lite):
    R = o["p1"]; dx = X - o["x"]; dy = Y - o["y"]; r = np.hypot(dx, dy)
    a = aa(r - R)
    L = np.exp(-(r / (0.32 * R)) ** 2) + 0.7 * np.exp(-((r - 0.9 * R) / (0.08 * R)) ** 2)
    out = dict(a=a, L=L)
    if lite: return out
    rn = np.minimum(r / R, 1.0)
    s = -0.72 + 1.67 * rn ** 3
    out["Dx"] = dx * (s - 1); out["Dy"] = dy * (s - 1)
    out["ddx"] = dx * s * 0.055; out["ddy"] = dy * s * 0.055
    out["e"] = rn ** 5
    ang = np.arctan2(dy, dx)
    lit = 0.35 + 0.65 * (0.5 + 0.5 * np.cos(ang - math.radians(-135)))
    u = ((dx + 0.40 * R) * 0.8 + (dy + 0.44 * R) * 0.6) / (0.30 * R); v = (-(dx + 0.40 * R) * 0.6 + (dy + 0.44 * R) * 0.8) / (0.15 * R)
    spec = 0.92 * np.exp(-(u * u + v * v)) * (rn < 0.97)
    u2 = ((dx - 0.42 * R) * 0.8 + (dy - 0.50 * R) * 0.6) / (0.20 * R); v2 = (-(dx - 0.42 * R) * 0.6 + (dy - 0.50 * R) * 0.8) / (0.05 * R)
    spec += 0.35 * np.exp(-(u2 * u2 + v2 * v2))
    spec += 0.40 * np.exp(-((rn - 0.80) / 0.11) ** 2) * np.clip((dx * 0.55 + dy * 0.85) / R, 0, 1)   # bottom caustic crescent
    spec += 0.75 * np.exp(-((r - (R - 1.6)) / 1.5) ** 2) * lit
    out["spec"] = spec
    out["shade"] = 0.975 - 0.20 * rn ** 2.5
    return out

def g_panel(X, Y, o, t, lite):
    w, h = o["p1"], o["p2"]; lx, ly, c, s = loc(X, Y, o)
    sd, _, _ = sdf_rr(lx, ly, w / 2, h / 2, 10); a = aa(sd)
    P = 30.0
    fx = (lx + w / 2) / P; u = 2 * (fx - np.floor(fx)) - 1
    L = np.exp(-(u / 0.30) ** 2)
    out = dict(a=a, L=L)
    if lite: return out
    xs = u * P / 2; sg = -1.55 + 0.8 * u * u
    Dxl = xs * (sg - 1); ddl = xs * sg * 0.20
    out["Dx"] = c * Dxl; out["Dy"] = s * Dxl; out["ddx"] = c * ddl; out["ddy"] = s * ddl
    depth = -sd
    out["e"] = np.clip(np.abs(u) ** 9 * 0.75 + np.clip(1 - depth / 5, 0, 1) * 0.9, 0, 1)
    spec = 0.62 * np.exp(-((u + 0.58) / 0.085) ** 2) + 0.16 * np.exp(-((u - 0.62) / 0.16) ** 2)
    q = lx * 0.8 + ly * 0.6; qp = 330 * math.sin(0.9 * t + 1.0)
    spec += 0.34 * np.exp(-((q - qp) / 60) ** 2) * (0.45 + 0.55 * (1 - u * u))
    spec += 0.8 * np.exp(-((depth - 1.2) / 1.2) ** 2) * (0.4 + 0.6 * np.clip(-(lx / (w / 2)) * 0.5 + 0.5 - ly / h * 0.4, 0, 1))
    out["spec"] = spec
    out["shade"] = 0.955 - 0.30 * np.abs(u) ** 12
    return out

def g_slab(X, Y, o, t, lite):
    w, h = o["p1"], o["p2"]; lx, ly, c, s = loc(X, Y, o)
    r = 0.17 * w if w > 300 else 0.2 * w
    sd, qx, qy = sdf_rr(lx, ly, w / 2, h / 2, r); a = aa(sd)
    depth = -sd; bw = 0.115 * min(w, h) * 1.15
    p = np.clip(depth / bw, 0, 1)
    L = np.clip(1 - p, 0, 1) ** 1.5 * 1.2 + 0.05
    out = dict(a=a, L=L)
    if lite: return out
    # outward normal (local)
    qxp, qyp = np.maximum(qx, 0), np.maximum(qy, 0); nl = np.hypot(qxp, qyp)
    inside = (qx < 0) & (qy < 0)
    nx = np.where(inside, np.where(qx > qy, np.sign(lx), 0), qxp / (nl + 1e-6) * np.sign(lx))
    ny = np.where(inside, np.where(qx > qy, 0, np.sign(ly)), qyp / (nl + 1e-6) * np.sign(ly))
    m = (1 - p) ** 2.0 * (depth > -1)
    S = 70.0 * (min(w, h) / 400)
    Dxl = nx * m * S - lx * 0.03; Dyl = ny * m * S - ly * 0.03
    out["Dx"] = c * Dxl - s * Dyl; out["Dy"] = s * Dxl + c * Dyl
    ddxl = nx * m * S * 0.26; ddyl = ny * m * S * 0.26
    out["ddx"] = c * ddxl - s * ddyl; out["ddy"] = s * ddxl + c * ddyl
    out["e"] = (1 - p) ** 3
    light = 0.3 + 0.7 * np.clip(-(nx * 0.55 + ny * 0.83) * 0.5 + 0.5, 0, 1)
    spec = 0.85 * np.exp(-((depth - 1.4) / 1.4) ** 2) * light
    spec += 0.20 * np.exp(-((depth - bw) / 1.6) ** 2) * (depth > 0)
    q = lx * 0.80 - ly * 0.60 + 0.0; qp = 0.34 * w * math.sin(0.55 * t + 0.4) - 0.1 * w
    spec += (0.20 * np.exp(-((q - qp) / (0.10 * w)) ** 2) + 0.14 * np.exp(-((q - qp - 0.19 * w) / (0.016 * w + 1)) ** 2)) * (p > 0.15)
    out["spec"] = spec
    out["shade"] = 0.972 - 0.16 * (1 - p) ** 2
    out["frost"] = np.clip(p * 1.4, 0, 1) * 0.45
    return out

def g_prism(X, Y, o, t, lite):
    A = o["p1"]; hh = A * math.sqrt(3) / 2; lx, ly, c, s = loc(X, Y, o)
    # inward normals / distances of the 3 faces (local coords, apex up)
    ex, ey = A / 2, -hh; ln = math.hypot(ex, ey)
    d1 = ((lx + A / 2) * hh + (ly - hh / 3) * (A / 2)) / ln                 # left face (apex-left)
    d2 = ((-(lx - A / 2)) * hh + (ly - hh / 3) * (A / 2)) / ln              # right face
    d3 = (hh / 3 - ly)                                                       # base
    mind = np.minimum(np.minimum(d1, d2), d3)
    a = aa(-mind)
    out = dict(a=a, L=np.zeros_like(a))
    if lite: return out
    tt = np.clip((ly + 2 * hh / 3) / hh, 0, 1)
    S = 0.30 * A
    Dxl = -S * (0.25 + 0.75 * tt) - lx * 0.10; Dyl = 0.12 * S * tt - ly * 0.10
    out["Dx"] = c * Dxl - s * Dyl; out["Dy"] = s * Dxl + c * Dyl
    ddxl = Dxl * 0.065 - 2.2; ddyl = Dyl * 0.03
    out["ddx"] = c * ddxl - s * ddyl; out["ddy"] = s * ddxl + c * ddyl
    out["e"] = np.clip(1 - mind / (0.10 * A), 0, 1) ** 1.4
    near = lambda d, k: (d <= mind + 0.6) * k * np.exp(-((d - 1.5) / 1.5) ** 2)
    spec = near(d1, 0.95) + near(d2, 0.40) + near(d3, 0.25)
    spec += 0.22 * np.exp(-((mind - 0.19 * A) / 1.3) ** 2)
    spec += 0.12 * (d1 <= np.minimum(d2, d3)) * np.clip(mind / (0.3 * A), 0, 1) * (1 - tt * 0.6)
    out["spec"] = spec
    out["shade"] = 0.975 - 0.10 * tt
    return out

GEOM = dict(sphere=g_sphere, panel=g_panel, slab=g_slab, prism=g_prism)

# ───────────────────────────── compositing ─────────────────────────────
def blur(a, sg):
    """gaussian blur; big radii are done on a pooled copy"""
    if sg < 5: return gaussian_filter(a, sg, truncate=3.0)
    f = int(sg / 2.2); h, w = a.shape; ph, pw = (-h) % f, (-w) % f
    b = np.pad(a, ((0, ph), (0, pw)), mode="edge") if (ph or pw) else a
    sm = b.reshape(b.shape[0] // f, f, b.shape[1] // f, f).mean((1, 3))
    sm = gaussian_filter(sm, sg / f, truncate=3.0, mode="nearest")
    yi = (np.arange(b.shape[0]) + 0.5) / f - 0.5; xi = (np.arange(b.shape[1]) + 0.5) / f - 0.5
    y0 = np.clip(np.floor(yi).astype(int), 0, sm.shape[0] - 1); y1 = np.clip(y0 + 1, 0, sm.shape[0] - 1)
    x0 = np.clip(np.floor(xi).astype(int), 0, sm.shape[1] - 1); x1 = np.clip(x0 + 1, 0, sm.shape[1] - 1)
    wy = np.clip(yi - y0, 0, 1).astype(np.float32)[:, None]; wx = np.clip(xi - x0, 0, 1).astype(np.float32)[None]
    r = sm[y0] * (1 - wy) + sm[y1] * wy
    r = r[:, x0] * (1 - wx) + r[:, x1] * wx
    return r[:h, :w].astype(np.float32)

ABSORB = np.array([0.08, 0.03, 0.10], np.float32)[:, None, None]      # BGR: glass thickens toward green-cyan
TINT = np.array([1.0, 0.992, 0.975], np.float32)[:, None, None]
KSH = np.array([0.92, 0.96, 1.0], np.float32)[:, None, None]

def glass(img, o, t):
    kind = o["kind"]; ex, ey, S = extent(o)
    sdx, sdy = 0.07 * S, 0.12 * S; sig = 0.04 * S + 4
    mg = int(max(sdx, sdy) + 3.2 * sig + 6)
    x0 = max(0, int(o["x"] - ex - mg)); x1 = min(W, int(o["x"] + ex + mg + 1))
    y0 = max(0, int(o["y"] - ey - mg)); y1 = min(H, int(o["y"] + ey + mg + 1))
    if x1 <= x0 or y1 <= y0: return
    yy, xx = np.mgrid[y0:y1, x0:x1]; X = xx.astype(np.float32); Y = yy.astype(np.float32)
    G = GEOM[kind]
    sub = img[:, y0:y1, x0:x1]
    # shadow + caustic on the paper (and on whatever lies below)
    f = G(X, Y, o, t, False)
    a = f["a"]; a0 = a
    g2 = G(X - sdx, Y - sdy, o, t, True)
    dl = blur(g2["a"], sig)
    Lm = np.clip(blur(g2["a"], 2.5) * g2["L"], 0, 1.3)
    ci, cj = int(0.03 * S + 5), int(0.012 * S + 3)
    ac = np.zeros_like(a); ac[ci:, cj:] = a[:-ci, :-cj]
    dc = blur(ac, 4.5 + 0.006 * S)
    dens = (0.20 * dl * (1 - 0.9 * np.clip(Lm, 0, 1)) + 0.14 * dc) * (1 - 0.8 * a0)
    sub *= (1 - dens[None] * KSH)
    # coloured light in the caustic: apricot where light is focused, cobalt fringe at the edge of the cast shadow
    fr = np.clip(dl * (1 - dl) * 4, 0, 1)
    warm = np.clip(Lm, 0, 1) * np.clip(dl * 2.2, 0, 1)
    tintm = np.array([0.60, 0.22, 0.0], np.float32)[:, None, None]
    sub *= (1 - (warm * (1 - a0))[None] * tintm * 0.05)
    cool = np.array([0.0, 0.25, 0.65], np.float32)[:, None, None]
    sub *= (1 - (fr * (1 - np.clip(Lm, 0, 1)) * dl * (1 - a0))[None] * cool * 0.20)
    if kind == "prism": beam(img, o, t)
    # refraction
    m = a > 0.002
    if not m.any(): return
    full = m.mean() > 0.85
    if full:
        iy = ix = None; Xm = X.ravel(); Ym = Y.ravel()
        Dx, Dy, ddx, ddy = f["Dx"].ravel(), f["Dy"].ravel(), f["ddx"].ravel(), f["ddy"].ravel(); nm = Xm.size
    else:
        iy, ix = np.nonzero(m); nm = len(iy)
        Xm = X[iy, ix]; Ym = Y[iy, ix]
        Dx, Dy = f["Dx"][iy, ix], f["Dy"][iy, ix]
        ddx, ddy = f["ddx"][iy, ix], f["ddy"][iy, ix]
    res = np.empty((3, nm), np.float32)
    for ch, sgn in ((2, -1.0), (1, 0.0), (0, 1.0)):                 # planes are BGR: R sampled least bent, B most
        cy = Ym + Dy + sgn * ddy; cx = Xm + Dx + sgn * ddx
        res[ch] = map_coordinates(img[ch], [cy, cx], order=1, mode="nearest", prefilter=False)
    if full: col = res.reshape(3, y1 - y0, x1 - x0)
    else:
        col = np.zeros((3, y1 - y0, x1 - x0), np.float32); col[:, iy, ix] = res
    if "frost" in f:
        bl = np.stack([gaussian_filter(col[k], 2.6, truncate=2.5) for k in range(3)])
        col = col + (bl - col) * f["frost"][None]
    e = f["e"]
    col = col * TINT * f["shade"][None] * (1 - e[None] * ABSORB * 2.2)
    sp = np.clip(f["spec"], 0, 1)[None]
    col = col + (255 - col) * sp * np.array([1.0, 0.99, 0.97], np.float32)[:, None, None]
    sub[:] = sub * (1 - a[None]) + col * a[None]

def beam(img, o, t):
    """a spectrum cast from the prism across the poster"""
    A = o["p1"]; hh = A * math.sqrt(3) / 2; c, s = math.cos(o["rot"]), math.sin(o["rot"])
    vx, vy = A * 0.20, 0.0
    ox, oy = o["x"] + c * vx - s * vy, o["y"] + s * vx + c * vy
    k = eio_cubic(prog(o["p1"], 0, 330))
    ramp = eio_cubic(prog(t, 7.0, 8.2)) * (1 - eio_cubic(prog(t, 9.0, 9.9)))
    if ramp <= 0.01: return
    q = 8; sw, sh = W // q, H // q
    ss = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh); cc = cairo.Context(ss); cc.scale(1 / q, 1 / q)
    cols = ("#FF4A3A", "#FF9A62", "#FFD25A", "#5FD39A", "#2DB6FF", "#2346FF", "#8A4DFF")
    base = math.radians(14) + o["rot"] * 0.5; spread = math.radians(1.9); Ln = 1500
    for i, hx in enumerate(cols):
        a0 = base + (i - 3.5) * spread; a1 = a0 + spread
        r_, g_, b_ = rgb(hx)
        gr = cairo.LinearGradient(ox, oy, ox + Ln * math.cos(base), oy + Ln * math.sin(base))
        gr.add_color_stop_rgba(0, r_, g_, b_, 0.0); gr.add_color_stop_rgba(0.08, r_, g_, b_, 0.55)
        gr.add_color_stop_rgba(0.6, r_, g_, b_, 0.32); gr.add_color_stop_rgba(1, r_, g_, b_, 0)
        cc.set_source(gr); cc.move_to(ox, oy)
        cc.line_to(ox + Ln * math.cos(a0), oy + Ln * math.sin(a0)); cc.line_to(ox + Ln * math.cos(a1), oy + Ln * math.sin(a1))
        cc.close_path(); cc.fill()
    ss.flush()
    a_ = np.ndarray((sh, ss.get_stride() // 4, 4), np.uint8, ss.get_data())[:, :sw].astype(np.float32) / 255
    a_ = gaussian_filter(a_, (0.8, 0.8, 0))
    yi = (np.arange(H) + 0.5) / q - 0.5; xi = (np.arange(W) + 0.5) / q - 0.5
    y0 = np.clip(np.floor(yi).astype(int), 0, sh - 1); y1 = np.clip(y0 + 1, 0, sh - 1)
    x0 = np.clip(np.floor(xi).astype(int), 0, sw - 1); x1 = np.clip(x0 + 1, 0, sw - 1)
    wy = np.clip(yi - y0, 0, 1).astype(np.float32)[:, None, None]; wx = np.clip(xi - x0, 0, 1).astype(np.float32)[None, :, None]
    big = a_[y0] * (1 - wy) + a_[y1] * wy
    big = big[:, x0] * (1 - wx) + big[:, x1] * wx
    al = big[..., 3] * 0.8 * ramp
    # un-premultiply for colour
    colr = big[..., :3] / np.maximum(big[..., 3:4], 1e-3) * 255
    for ch in range(3):
        img[ch] = img[ch] * (1 - al) + colr[..., ch] * al

# ───────────────────────────── frame ─────────────────────────────
def sweep_edge(t):
    if t < 7.3: return -1e4
    if t >= 9.1: return 1e4
    return PANEL_A.at(t)[0]

def scene(t):
    A, B = poster_planes(t)
    ed = sweep_edge(t)
    if ed <= -1e3: img = A.copy()
    elif ed >= 1e3: img = B.copy()
    else:
        xs = np.arange(W, dtype=np.float32)
        m = np.clip((ed - 6 - xs) / 60 + 0.5, 0, 1); m = m * m * (3 - 2 * m)
        img = A * (1 - m) + B * m
    # captions: only on A (fade with the wipe handled by 7.9 cut-off)
    if ed <= -1e3: dyn_text(img, t)
    tagline(img, t)
    objs = []
    for kind, tr, t0 in OBJS:
        if t < t0 - 0.01: continue
        o = obj_state(kind, tr, t)
        if kind == "panel" and tr is PANEL_A and not (0.5 <= t <= 5.1 or 7.3 <= t <= 9.2): continue
        objs.append(o)
    for o in objs: glass(img, o, t)
    return img

def speed(t):
    mx = 0.0
    for kind, tr, t0 in OBJS:
        if t < t0 - 0.05: continue
        a = obj_state(kind, tr, t - 0.5 / FPS); b = obj_state(kind, tr, t + 0.5 / FPS)
        if a["x"] < -600 or a["x"] > 2500: continue
        d = math.hypot(b["x"] - a["x"], b["y"] - a["y"]) + abs(b["rot"] - a["rot"]) * 150
        if kind == "panel" and tr is PANEL_A and (t > 5.2 and t < 7.2): d = 0
        mx = max(mx, d)
    return mx

def render_frame(n):
    t = n / FPS
    sp = speed(t)
    ns = int(min(4, max(1, math.ceil(sp * 0.5 / 4.5))))
    if ns == 1:
        img = scene(t)
    else:
        acc = None
        for i in range(ns):
            ti = t + ((i + 0.5) / ns - 0.5) * 0.55 / FPS
            im = scene(ti); acc = im if acc is None else acc + im
        img = acc / ns
    out = np.ascontiguousarray(img.transpose(1, 2, 0))
    return finish(out, n, paper=0.0, grain_amt=2.4, vignette=0.10).tobytes()

# ───────────────────────────── audio ─────────────────────────────
def ting(f, d=1.3, bright=1.0):
    t = sfx.tt(d)
    s = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * k) for a, r, k in
            ((1, 1, 2.6), (0.42 * bright, 2.32, 4.8), (0.22 * bright, 4.25, 8), (0.12 * bright, 6.63, 14)))
    return s * np.minimum(1, t * 900)

def pad(notes, d, g=1.0):
    t = sfx.tt(d); s = np.zeros_like(t)
    for i, n in enumerate(notes):
        f = sfx.note(n)
        for dt, ph in ((-0.0025, 0.3 * i), (0.0, 1.1 * i), (0.0028, 2.0 * i)):
            s += np.sin(2 * np.pi * f * (1 + dt) * t + ph) + 0.28 * np.sin(2 * np.pi * 2 * f * (1 + dt) * t + ph) \
                 + 0.08 * np.sin(2 * np.pi * 3 * f * t + ph)
    s *= (1 + 0.12 * np.sin(2 * np.pi * 0.22 * t)) * np.minimum(1, t / 1.3) * np.minimum(1, (d - t) / 1.4)
    return sfx.lp(s, 2300) * g / (len(notes) * 2)

def cross_time(tr, x, t0, t1):
    ts = np.linspace(t0, t1, 3000)
    for a, b in zip(ts, ts[1:]):
        if (tr.at(a)[0] - x) * (tr.at(b)[0] - x) <= 0: return b
    return None

def make_audio(path):
    m = sfx.Mix(DUR)
    F = [53, 57, 60, 64, 67]; D = [50, 53, 57, 60, 64]; BB = [46, 53, 57, 62, 64]
    for t0, ch, d in ((0.0, F, 3.6), (3.0, D, 3.6), (6.0, BB, 3.6), (8.9, [41] + F + [69], 3.1)):
        m.add(pad(ch, d, 0.9), t0, 0.16, 0.0, rev=0.5)
    for t0, n, d in ((0.0, 41, 3.0), (3.0, 38, 3.0), (6.0, 34, 3.0), (9.0, 29, 3.0)):
        b = sfx.lp(sfx.bass(sfx.note(n), d, 300), 300) * np.minimum(1, sfx.tt(d) * 4)
        m.add(np.tile(b, 1)[:int(d * sfx.SR)], t0, 0.26, 0.0)
    # rhodes arpeggio, eighth notes, over the chords
    seq = {0: F, 3: D, 6: BB}
    pat = (0, 2, 4, 3, 1, 3, 4, 2)
    for k in range(int(8.6 / 0.3)):
        t0 = 1.0 + k * 0.3
        if t0 > 8.8: break
        ch = seq[3 * min(2, int(t0 // 3))]
        n = ch[pat[k % 8] % len(ch)] + 12 * (1 + (k % 8 in (2, 4)))
        m.add(sfx.rhodes(sfx.note(n), 1.1), t0, 0.050 * (0.8 + 0.4 * ((k % 4) == 0)), (-0.4, 0.4)[k % 2], rev=0.5)
        if k % 2 == 1: m.add(sfx.tock(4800, 0.04), t0 + 0.15, 0.025, (0.3, -0.3)[k % 4 // 2], rev=0.3)
    pent = [77, 79, 81, 84, 86, 89, 91, 93, 96]
    # panel sweep A: chimes keyed to the flutes crossing the screen
    m.add(sfx.whoosh(3.2, 300, 5200), 0.9, 0.22, -0.3, rev=0.5)
    j = 0
    for x in range(-100, 2100, 140):
        tc = cross_time(PANEL_A, x, 0.6, 5.0)
        if tc is None: continue
        n = pent[(j * 3) % len(pent)] if j % 2 == 0 else pent[(j * 2 + 1) % len(pent)]
        m.add(ting(sfx.note(n), 1.4), tc, 0.075, np.clip(x / 960 - 1, -1, 1) * 0.8, rev=0.7); j += 1
    # sphere drop + landing
    m.add(sfx.whoosh(1.5, 400, 4500), 2.75, 0.18, 0.2, rev=0.4)
    m.add(ting(sfx.note(91), 2.2), 4.35, 0.16, -0.3, rev=0.8); m.add(ting(sfx.note(79), 2.2), 4.4, 0.10, -0.2, rev=0.8)
    m.add(sfx.tock(3200, 0.05), 4.4, 0.18, -0.2, rev=0.4)
    m.add(sfx.glide(520, 1040, 1.6, 0.0), 4.6, 0.020, 0.0, rev=0.7)
    # slab arrives
    m.add(sfx.whoosh(1.9, 250, 3200), 4.95, 0.22, 0.5, rev=0.5)
    m.add(ting(sfx.note(84), 2.4, 0.6), 6.6, 0.12, 0.5, rev=0.8); m.add(sfx.lp(sfx.thud(0.3), 700), 6.62, 0.10, 0.4)
    # prism shimmer: seven spectrum notes
    m.add(sfx.whoosh(1.7, 500, 6500), 5.95, 0.17, -0.5, rev=0.5)
    for i, n in enumerate((84, 86, 88, 91, 93, 96, 98)):
        m.add(ting(sfx.note(n), 1.3, 1.2), 6.55 + i * 0.1, 0.055, -0.6 + i * 0.18, rev=0.8)
    m.add(ting(sfx.note(88), 2.2), 7.6, 0.10, -0.5, rev=0.8)
    # second sweep: descending-then-rising chimes while the poster turns into the wordmark
    m.add(sfx.whoosh(2.0, 300, 6200), 7.25, 0.26, 0.0, rev=0.6)
    j = 0
    for x in range(-100, 2100, 130):
        tc = cross_time(PANEL_A, x, 7.31, 9.1)
        if tc is None: continue
        n = pent[(len(pent) - 1 - (j * 2) % len(pent))]
        m.add(ting(sfx.note(n), 1.6), tc, 0.07, np.clip(x / 960 - 1, -1, 1) * 0.8, rev=0.7); j += 1
    # resolution: bell chord as the wordmark lands
    for i, n in enumerate((65, 77, 81, 84, 88, 91)):
        m.add(sfx.bell(sfx.note(n), 3.6), 9.05 + i * 0.045, 0.07, (-0.5, 0.5)[i % 2] * 0.6, rev=0.7)
    m.add(ting(sfx.note(89), 3.0), 9.1, 0.12, 0.0, rev=0.8)
    # panel B lands, slots click into line
    m.add(sfx.whoosh(1.1, 300, 4000), 9.25, 0.13, 0.7, rev=0.4)
    for i, (tt_, n) in enumerate(((10.0, 84), (10.15, 88), (10.3, 91), (10.5, 96))):
        m.add(ting(sfx.note(n), 2.2), tt_, 0.09, (-0.6, -0.2, 0.2, 0.6)[i], rev=0.8)
    m.add(sfx.lp(sfx.thud(0.3), 600), 10.45, 0.08, 0.6)
    m.add(ting(sfx.note(100), 3.0, 0.7), 10.15, 0.05, 0.0, rev=0.9)
    m.master(path, rt=2.6, wet=0.34, drive=1.25, fade=1.1)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "37_refract", make_audio)
