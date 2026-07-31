#!/usr/bin/env python3
"""
SHOWREEL — procedural motion-design reel. 1920x1080 @ 60fps, 32s.
Every frame is drawn in code (pycairo + numpy), piped to ffmpeg.

  python3 reel.py                      # full render -> reel_video.mp4 (silent)
  python3 reel.py --name "ACME STUDIO" # change the end-card wordmark
  python3 reel.py --stills 2,5,10      # render preview PNGs at those seconds
"""
import cairo, numpy as np, math, random, subprocess, sys, os, argparse
from multiprocessing import Pool

W, H, FPS, DUR = 1920, 1080, 60, 32.0
STUDIO = "MOTION STUDIO"

INK   = (0.039, 0.039, 0.055)
PAPER = (0.945, 0.929, 0.894)
VERM  = (1.000, 0.310, 0.122)
LILAC = (0.745, 0.690, 1.000)

SANS, SERIF, MONO = "Nimbus Sans", "Noto Serif Display", "Cascadia Mono"

# ───────────────────────── easing / math ─────────────────────────
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def prog(t, a, b): return clamp((t - a) / (b - a))
def lerp(a, b, k): return a + (b - a) * k
def lerpc(c1, c2, k): return tuple(lerp(a, b, k) for a, b in zip(c1, c2))
def eo_expo(x): return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def eio_expo(x):
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    return 2 ** (20 * x - 10) / 2 if x < 0.5 else (2 - 2 ** (-20 * x + 10)) / 2
def eo_cubic(x): return 1 - (1 - x) ** 3
def eio_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eo_back(x, s=1.70158):
    x = x - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2

# ───────────────────────── drawing helpers ─────────────────────────
def font(ctx, face, size, bold=False, italic=False):
    ctx.select_font_face(face,
                         cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def text_w(ctx, s, track=0):
    return sum(ctx.text_extents(c).x_advance for c in s) + track * (len(s) - 1)

def fill_bg(ctx, c):
    ctx.set_source_rgb(*c); ctx.paint()

def reveal(ctx, s, x, y, size, t, t0, color, face=SANS, bold=True, italic=False,
           stagger=0.035, dur=0.7, align="center", track=0, t_out=None, out_dur=0.55,
           alpha=1.0, stroke=None, clip=None):
    """Per-letter masked rise-in (and optional rise-out)."""
    font(ctx, face, size, bold, italic)
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    ctx.save()
    top, bot = clip if clip else (y - size * 1.05, y + size * 0.36)
    ctx.rectangle(x0 - size, top, w + 2 * size, bot - top)
    ctx.clip()
    cx = x0
    for i, c in enumerate(s):
        adv = ctx.text_extents(c).x_advance
        p = eo_expo(prog(t, t0 + i * stagger, t0 + i * stagger + dur))
        dy = (1 - p) * size * 1.2
        if t_out is not None:
            q = eio_expo(prog(t, t_out + i * stagger * .6, t_out + i * stagger * .6 + out_dur))
            dy -= q * size * 1.2
        if p > 0 and c != " ":
            ctx.move_to(cx, y + dy)
            if stroke:
                ctx.text_path(c); ctx.set_source_rgba(*color, alpha)
                ctx.set_line_width(stroke); ctx.stroke()
            else:
                ctx.set_source_rgba(*color, alpha); ctx.show_text(c)
        cx += adv + track
    ctx.restore()
    return x0, w

def typewriter(ctx, s, x, y, size, t, t0, color, cps=38, track=2, alpha=1.0, align="left",
               cursor=True):
    font(ctx, MONO, size)
    n = int(clamp((t - t0) * cps, 0, len(s)))
    if t < t0: return
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    cx = x0
    ctx.set_source_rgba(*color, alpha)
    for c in s[:n]:
        ctx.move_to(cx, y); ctx.show_text(c)
        cx += ctx.text_extents(c).x_advance + track
    if cursor and (n < len(s) or int(t * 4) % 2 == 0) and t - t0 < len(s) / cps + 0.8:
        ctx.rectangle(cx + 2, y - size * 0.8, size * 0.55, size * 0.95); ctx.fill()

def plain(ctx, s, x, y, size, color, face=MONO, bold=False, italic=False, track=0,
          align="left", alpha=1.0):
    font(ctx, face, size, bold, italic)
    w = text_w(ctx, s, track)
    x0 = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    ctx.set_source_rgba(*color, alpha)
    cx = x0
    for c in s:
        ctx.move_to(cx, y); ctx.show_text(c)
        cx += ctx.text_extents(c).x_advance + track
    return w

def fit_size(ctx, s, size, maxw, face=SANS, bold=True, italic=False, track=0):
    font(ctx, face, size, bold, italic)
    w = text_w(ctx, s, track)
    return size if w <= maxw else size * maxw / w

def brackets(ctx, x, y, w, h, L, color, alpha=1, lw=2):
    ctx.set_source_rgba(*color, alpha); ctx.set_line_width(lw)
    for (px, py, dx, dy) in [(x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)]:
        ctx.move_to(px + dx * L, py); ctx.line_to(px, py); ctx.line_to(px, py + dy * L)
    ctx.stroke()

# ───────────────────────── SCENE 1 · INTENT (0–4) ─────────────────────────
def scene1(ctx, t):
    fill_bg(ctx, INK)
    cx, cy = W / 2, H / 2
    pl = eio_expo(prog(t, 0.6, 1.3))
    ly = lerp(cy, 640, eio_cubic(prog(t, 1.25, 1.85)))
    # opening pulse
    pr = prog(t, 0.05, 0.9)
    if 0 < pr < 1:
        ctx.set_source_rgba(*VERM, (1 - pr) * 0.6); ctx.set_line_width(2)
        ctx.arc(cx, cy, 10 + 140 * eo_expo(pr), 0, 2 * math.pi); ctx.stroke()
    r = 10 * eo_back(prog(t, 0.05, 0.5)) * (1 - pl)
    if r > 0.3:
        ctx.set_source_rgb(*VERM); ctx.arc(cx, ly, r, 0, 2 * math.pi); ctx.fill()
    # the line
    exit_p = eio_expo(prog(t, 3.25, 3.75))
    half = 860 * pl
    if half > 1:
        x1 = cx - half + exit_p * 1720
        ctx.set_source_rgb(*VERM); ctx.set_line_width(4)
        ctx.move_to(x1, ly); ctx.line_to(cx + half, ly); ctx.stroke()
        # ruler ticks
        ctx.set_line_width(1.5)
        for i in range(-21, 22):
            tx = cx + i * 40
            k = eo_expo(prog(t, 1.35 + abs(i) * 0.012, 1.75 + abs(i) * 0.012))
            if k <= 0 or tx < x1: continue
            hgt = (16 if i % 5 == 0 else 8) * k
            ctx.set_source_rgba(*PAPER, 0.45)
            ctx.move_to(tx, ly + 10); ctx.line_to(tx, ly + 10 + hgt); ctx.stroke()
    # headline rising out of the line
    reveal(ctx, "EVERY FRAME", cx, ly - 46, 210, t, 1.45, PAPER, stagger=0.04, dur=0.8,
           track=-4, t_out=3.1, clip=(ly - 300, ly - 4))
    typewriter(ctx, "( 01 )  INTENT", cx - 860, ly + 78, 22, t, 2.0, PAPER, alpha=0.75)
    typewriter(ctx, "EVERY DETAIL, CONSIDERED.", cx + 860, ly + 78, 22, t, 2.2, PAPER,
               alpha=0.75, align="right")
    # slab wipe out
    k = eio_expo(prog(t, 3.45, 4.0))
    if k > 0:
        ctx.set_source_rgb(*VERM); ctx.rectangle(0, H * (1 - k), W, H * k + 1); ctx.fill()

# ───────────────────────── SCENE 2 · PURPOSE (4–8) ─────────────────────────
def scene2(ctx, t):
    fill_bg(ctx, VERM)
    cx = W / 2
    reveal(ctx, "has a", cx, 430, 150, t, 4.05, INK, face=SERIF, bold=False, italic=True,
           stagger=0.05, dur=0.8, t_out=6.85)
    size = fit_size(ctx, "PURPOSE.", 340, 1720, track=-6)
    # beat bounce
    bt = (t - 4.5) % 0.5
    bump = 1 + 0.012 * math.exp(-bt * 14) * (1 if 5.0 <= t < 6.9 else 0)
    ctx.save(); ctx.translate(cx, 700); ctx.scale(bump, bump); ctx.translate(-cx, -700)
    reveal(ctx, "PURPOSE.", cx, 760, size, t, 4.45, INK, stagger=0.045, dur=0.85, track=-6,
           t_out=6.9)
    ctx.restore()
    # marquee band
    bw = eio_expo(prog(t, 4.8, 5.5)) * (1 - eio_expo(prog(t, 6.8, 7.25)))
    if bw > 0:
        y0 = 940
        ctx.save()
        ctx.rectangle(0, y0, W * bw, 64); ctx.clip()
        ctx.set_source_rgb(*INK); ctx.paint()
        unit = "MOTION DESIGN  —  BRAND FILMS  —  EXPLAINERS  —  TITLES  —  "
        font(ctx, MONO, 24)
        uw = text_w(ctx, unit, 3)
        off = -((t * 220) % uw)
        for k in range(4):
            plain(ctx, unit, off + k * uw, y0 + 41, 24, PAPER, track=3)
        ctx.restore()
    plain(ctx, "( 01 )", 120, 160, 22, INK, alpha=0.8 * prog(t, 4.3, 4.8) * (1 - prog(t, 6.8, 7.0)))
    # iris to ink
    r = 14 * eo_back(prog(t, 6.95, 7.3)) + 1150 * eio_expo(prog(t, 7.3, 8.0))
    if r > 0.5:
        ctx.set_source_rgb(*INK); ctx.arc(cx, H / 2, r, 0, 2 * math.pi); ctx.fill()

# ───────────────────────── SCENE 3 · FORM (8–13) ─────────────────────────
def ngon_r(theta, n, rot):
    if n == 0: return np.ones_like(theta)
    seg = 2 * math.pi / n
    a = np.mod(theta - rot, seg) - seg / 2
    return math.cos(math.pi / n) / np.cos(a)

SHAPE_KEYS = [(9.5, 0, 4, math.pi / 4), (10.5, 4, 3, -math.pi / 2), (11.5, 3, 6, 0.0),
              (12.0, 6, 0, 0.0)]

def morph_radius(theta, t):
    cur_n, cur_rot = 0, 0.0
    r = ngon_r(theta, 0, 0)
    for (tk, n_from, n_to, rot) in SHAPE_KEYS:
        k = eio_expo(prog(t, tk, tk + 0.4))
        if k <= 0: break
        r_from = r
        r_to = ngon_r(theta, n_to, rot)
        r = r_from * (1 - k) + r_to * k
    return r

def scene3(ctx, t):
    fill_bg(ctx, INK)
    gx, gy = 1250, 540
    zoom = eio_expo(prog(t, 12.4, 13.0))
    fade = 1 - zoom
    # crosshair
    k = eo_expo(prog(t, 8.05, 8.9))
    ctx.set_source_rgba(*PAPER, 0.12 * fade); ctx.set_line_width(1)
    ctx.move_to(gx - 900 * k, gy); ctx.line_to(gx + 900 * k, gy)
    ctx.move_to(gx, gy - 600 * k); ctx.line_to(gx, gy + 600 * k); ctx.stroke()
    # rings
    ctx.save(); ctx.translate(gx, gy); ctx.scale(1 + zoom * 3, 1 + zoom * 3)
    for i in range(11):
        r = 130 + i * 28
        p = eio_expo(prog(t, 8.1 + i * 0.05, 9.0 + i * 0.05))
        if p <= 0: continue
        rot = t * (0.25 + 0.09 * i) * (-1) ** i
        span = 2 * math.pi * p * (0.78 if i % 3 == 0 else 1.0)
        if i == 7:
            ctx.set_source_rgba(*VERM, fade); ctx.set_line_width(3); ctx.set_dash([])
        elif i % 2:
            ctx.set_source_rgba(*PAPER, 0.5 * fade); ctx.set_line_width(2); ctx.set_dash([2, 9])
        else:
            ctx.set_source_rgba(*PAPER, 0.28 * fade); ctx.set_line_width(1.5); ctx.set_dash([])
        ctx.new_sub_path(); ctx.arc(0, 0, r, rot, rot + span); ctx.stroke()
    ctx.set_dash([])
    for i, (ri, sp, col) in enumerate([(3, 1.4, PAPER), (6, -1.0, VERM), (9, 0.7, PAPER), (10, -0.5, LILAC)]):
        p = eo_back(prog(t, 9.0 + i * 0.12, 9.5 + i * 0.12))
        if p <= 0: continue
        r = 130 + ri * 28
        a = t * sp + i
        ctx.set_source_rgba(*col, fade)
        ctx.arc(r * math.cos(a), r * math.sin(a), 7 * p, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    # morphing core
    app = eo_back(prog(t, 8.5, 9.0))
    if app > 0:
        theta = np.linspace(0, 2 * math.pi, 240, endpoint=False)
        rr = morph_radius(theta, t)
        spin = 0.0
        for (tk, *_rest) in SHAPE_KEYS:
            spin += eio_expo(prog(t, tk, tk + 0.4)) * math.pi / 2
        R = 95 * app * (1 + zoom * 14)
        col = lerpc(VERM, PAPER, prog(t, 12.3, 12.55))
        ctx.set_source_rgb(*col)
        for j, (th, rv) in enumerate(zip(theta, rr)):
            x = gx + R * rv * math.cos(th + spin); y = gy + R * rv * math.sin(th + spin)
            (ctx.move_to if j == 0 else ctx.line_to)(x, y)
        ctx.close_path(); ctx.fill()
    # annotations
    sides = "∞"
    for (tk, nf, nt, _r) in SHAPE_KEYS:
        if t >= tk + 0.2: sides = "∞" if nt == 0 else str(nt)
    a = prog(t, 9.2, 9.6) * fade
    if a > 0:
        ctx.set_source_rgba(*PAPER, 0.35 * a); ctx.set_line_width(1)
        ctx.move_to(gx + 70, gy - 70); ctx.line_to(gx + 170, gy - 170); ctx.line_to(gx + 330, gy - 170)
        ctx.stroke()
        plain(ctx, f"SIDES  {sides}", gx + 180, gy - 182, 20, PAPER, track=2, alpha=0.8 * a)
        plain(ctx, f"R  {95.0 + 3 * math.sin(t * 3):05.1f}", gx + 180, gy - 148, 20, PAPER,
              track=2, alpha=0.5 * a)
    # type
    reveal(ctx, "DESIGN", 130, 640, 210, t, 8.6, PAPER, align="left", stroke=2.2, track=-2,
           stagger=0.05, t_out=12.05)
    reveal(ctx, "with intent.", 136, 740, 64, t, 9.1, VERM, face=SERIF, bold=False, italic=True,
           align="left", stagger=0.03, t_out=12.1)
    typewriter(ctx, "( 02 )  FORM", 136, 380, 22, t, 8.4, PAPER, alpha=0.75 * fade)

# ───────────────────────── SCENE 4 · MOTION (13–18) ─────────────────────────
_rng = np.random.default_rng(7)
NPTS = 1100
_i = np.arange(NPTS) + 0.5
_phi = np.arccos(1 - 2 * _i / NPTS)
_th = math.pi * (1 + 5 ** 0.5) * _i
SPHERE = np.stack([np.cos(_th) * np.sin(_phi), np.sin(_th) * np.sin(_phi), np.cos(_phi)], 1)
_u = 2 * math.pi * ((_i * 0.6180339887) % 1)
_v = 2 * math.pi * ((_i * 0.7548776662 * 3.0) % 1)
TORUS = np.stack([(0.78 + 0.34 * np.cos(_v)) * np.cos(_u), 0.34 * np.sin(_v),
                  (0.78 + 0.34 * np.cos(_v)) * np.sin(_u)], 1)
CLOUD = _rng.uniform(-1, 1, (NPTS, 3)) * np.array([4.5, 2.6, 2.0])
DELAY = _rng.uniform(0, 0.55, NPTS)
ACCENT = (np.arange(NPTS) % 9 == 0)

def scene4(ctx, t):
    fill_bg(ctx, PAPER)
    sx, sy, R = 1310, 540, 330
    conv = np.array([eo_expo(prog(t, 13.0 + d, 14.5 + d)) for d in DELAY])[:, None]
    tor = eio_cubic(prog(t, 15.7, 16.6))
    shape = SPHERE * (1 - tor) + TORUS * tor
    P = CLOUD * (1 - conv) + shape * conv
    ex = eio_expo(prog(t, 17.3, 18.0))
    P = P * (1 + 7 * ex)
    ay, ax = t * 0.55, 0.38 + 0.15 * math.sin(t * 0.7) + tor * 0.5
    cy_, sy_ = math.cos(ay), math.sin(ay)
    x = P[:, 0] * cy_ + P[:, 2] * sy_
    z = -P[:, 0] * sy_ + P[:, 2] * cy_
    y = P[:, 1]
    cx_, sx_ = math.cos(ax), math.sin(ax)
    y, z = y * cx_ - z * sx_, y * sx_ + z * cx_
    D = 3.4
    zz = D - z
    vis = zz > 0.15
    s = np.where(vis, D / np.maximum(zz, 0.15), 0)
    px = sx + x * R * s; py = sy + y * R * s
    depth = np.clip((z + 1) / 2, 0, 1)
    for acc in (False, True):
        idx = np.where(vis & (ACCENT == acc))[0]
        for j in idx:
            if not (-50 < px[j] < W + 50 and -50 < py[j] < H + 50): continue
            rad = (2.0 if not acc else 3.6) * s[j]
            al = 0.22 + 0.78 * depth[j]
            if acc: ctx.set_source_rgba(*VERM, min(1, al + 0.2))
            else:   ctx.set_source_rgba(*INK, al)
            ctx.arc(px[j], py[j], rad, 0, 2 * math.pi); ctx.fill()
    # HUD around sphere
    b = eo_expo(prog(t, 14.0, 14.8)) * (1 - prog(t, 17.1, 17.4))
    if b > 0:
        pad = 40 + 30 * (1 - b)
        brackets(ctx, sx - R - pad, sy - R - pad, 2 * (R + pad), 2 * (R + pad), 26, INK, 0.7 * b)
        deg = math.degrees(ay) % 360
        plain(ctx, f"ROT.Y {deg:06.2f}°", sx - R - pad, sy + R + pad + 40, 18, INK, track=2, alpha=0.7 * b)
        plain(ctx, f"PTS {NPTS}", sx + R + pad, sy + R + pad + 40, 18, INK, track=2, alpha=0.7 * b,
              align="right")
        mode = "TORUS" if tor > 0.5 else "SPHERE"
        plain(ctx, f"MESH / {mode}", sx - R - pad, sy - R - pad - 18, 18, INK, track=2, alpha=0.7 * b)
    typewriter(ctx, "( 03 )  MOTION", 136, 380, 22, t, 13.3, INK, alpha=0.75 * (1 - prog(t, 17.0, 17.3)))
    reveal(ctx, "MOTION", 130, 600, 200, t, 13.4, INK, align="left", track=-4, stagger=0.05,
           t_out=17.0)
    reveal(ctx, "that feels inevitable.", 136, 700, 62, t, 13.9, INK, face=SERIF, bold=False,
           italic=True, align="left", stagger=0.022, t_out=17.05)
    # wipe to ink
    k = eio_expo(prog(t, 17.5, 18.0))
    if k > 0:
        ctx.set_source_rgb(*INK); ctx.rectangle(0, 0, W * k, H); ctx.fill()

# ───────────────────────── SCENE 5 · STORY (18–23) ─────────────────────────
VALS = [0.22, 0.30, 0.27, 0.39, 0.45, 0.53, 0.62, 0.76, 0.96]

def catmull(pts, steps=24):
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(steps):
            u = s / steps
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * u +
                         (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u +
                         (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u ** 3) for k in range(2)))
    out.append(pts[-1])
    return out

def scene5(ctx, t):
    fill_bg(ctx, INK)
    x0, x1, base, top = 900, 1780, 830, 290
    k = eio_expo(prog(t, 18.1, 18.7))
    ctx.set_source_rgba(*PAPER, 0.6); ctx.set_line_width(2)
    ctx.move_to(x0, base); ctx.line_to(x0 + (x1 - x0) * k, base); ctx.stroke()
    ctx.set_line_width(1); ctx.set_dash([3, 7])
    for g in range(1, 5):
        kk = eio_expo(prog(t, 18.2 + g * 0.06, 18.8 + g * 0.06))
        gy = base - (base - top) * g / 4
        ctx.set_source_rgba(*PAPER, 0.13)
        ctx.move_to(x0, gy); ctx.line_to(x0 + (x1 - x0) * kk, gy); ctx.stroke()
        if kk > 0.5:
            plain(ctx, f"{g * 25}", x1 + 16, gy + 6, 16, PAPER, alpha=0.35 * kk)
    ctx.set_dash([])
    n = len(VALS); slot = (x1 - x0) / n; bw = slot * 0.56
    pts = []
    for i, v in enumerate(VALS):
        p = eo_expo(prog(t, 18.4 + i * 0.07, 19.3 + i * 0.07))
        bx = x0 + slot * i + (slot - bw) / 2
        hgt = (base - top) * v * p
        if i == n - 1: ctx.set_source_rgb(*VERM)
        else: ctx.set_source_rgba(*PAPER, 0.16 + 0.03 * i)
        ctx.rectangle(bx, base - hgt, bw, hgt); ctx.fill()
        pts.append((bx + bw / 2, base - (base - top) * (v + 0.06)))
        if p > 0.7:
            plain(ctx, f"{int(v * 100):02d}", bx + bw / 2, base + 34, 16, PAPER, align="center",
                  alpha=0.45 * prog(p, 0.7, 1))
    curve = catmull(pts)
    lp = eio_cubic(prog(t, 19.3, 20.6))
    m = int(lp * (len(curve) - 1))
    if m >= 1:
        ctx.set_source_rgb(*PAPER); ctx.set_line_width(3)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(*curve[0])
        for q in curve[1:m + 1]: ctx.line_to(*q)
        ctx.stroke()
        hx, hy = curve[m]
        pulse = (t * 1.6) % 1
        ctx.set_source_rgba(*VERM, 0.5 * (1 - pulse))
        ctx.arc(hx, hy, 8 + 26 * pulse, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(*VERM); ctx.arc(hx, hy, 8, 0, 2 * math.pi); ctx.fill()
        ctx.set_source_rgb(*INK); ctx.arc(hx, hy, 3.5, 0, 2 * math.pi); ctx.fill()
    # counter
    val = int(round(248 * eo_expo(prog(t, 18.6, 20.6))))
    typewriter(ctx, "( 04 )  STORY", 136, 380, 22, t, 18.3, PAPER, alpha=0.75)
    reveal(ctx, f"+{val}%", 130, 610, 220, t, 18.5, PAPER, align="left", stagger=0.04, track=-6,
           t_out=None)
    reveal(ctx, "numbers, made to feel.", 136, 710, 62, t, 19.0, VERM, face=SERIF, bold=False,
           italic=True, align="left", stagger=0.022)
    plain(ctx, "FIG. 04 — ILLUSTRATIVE DATA", x0, base + 84, 16, PAPER, track=3,
          alpha=0.4 * prog(t, 19.5, 20.0))

# ───────────────────────── SCENE 6 · MONTAGE (23–27) ─────────────────────────
CUTS = ["BRAND FILMS", "PRODUCT", "SOCIAL", "EXPLAINERS", "UI MOTION", "titles", "LAUNCHES", "3D"]

def scene6(ctx, t):
    c = min(7, int((t - 23) / 0.5)); lt = t - 23 - c * 0.5
    word = CUTS[c]; cx, cy = W / 2, H / 2
    e = eo_expo(clamp(lt / 0.35))
    zs = 1.06 - 0.06 * eo_cubic(clamp(lt / 0.5))
    ctx.save(); ctx.translate(cx, cy); ctx.scale(zs, zs); ctx.translate(-cx, -cy)
    if c == 0:
        fill_bg(ctx, VERM)
        s = fit_size(ctx, word, 250, 1600, track=-6)
        dx = (1 - e) * 500
        for g in range(4):  # motion streak ghosts
            plain(ctx, word, cx + dx * (1 + g * 0.4), cy + s * 0.35, s, INK, face=SANS, bold=True,
                  align="center", track=-6, alpha=(0.25 / (g + 1)) * (1 - e))
        plain(ctx, word, cx + dx, cy + s * 0.35, s, INK, face=SANS, bold=True, align="center", track=-6)
    elif c == 1:
        fill_bg(ctx, INK)
        s = 200
        for row in range(-2, 3):
            off = (1 - e) * 700 * (1 if row % 2 else -1) + row * 60 * (1 - e)
            y = cy + s * 0.35 + row * s * 0.9
            font(ctx, SANS, s, True)
            w = text_w(ctx, word, -4)
            if row == 0:
                plain(ctx, word, cx + off, y, s, VERM, face=SANS, bold=True, align="center", track=-4)
            else:
                ctx.save(); ctx.set_line_width(1.6); ctx.set_source_rgba(*PAPER, 0.55)
                xx = cx + off - w / 2
                for ch in word:
                    ctx.move_to(xx, y); ctx.text_path(ch); xx += ctx.text_extents(ch).x_advance - 4
                ctx.stroke(); ctx.restore()
    elif c == 2:
        fill_bg(ctx, PAPER)
        s = 300
        reveal(ctx, word, cx, cy + 90, s, lt + 23, 23 - 0.02, INK, stagger=0.025, dur=0.4, track=-8)
        font(ctx, SANS, s, True); w = text_w(ctx, word, -8)
        bw = w * eio_expo(clamp((lt - 0.05) / 0.35))
        ctx.set_source_rgb(*VERM); ctx.rectangle(cx - w / 2, cy + 140, bw, 26); ctx.fill()
    elif c == 3:
        fill_bg(ctx, INK)
        s = fit_size(ctx, word, 260, 1650, track=-6)
        off = (1 - e) * 380
        for half, sgn in ((0, -1), (1, 1)):
            ctx.save()
            yb = cy + s * 0.35
            if half == 0: ctx.rectangle(0, 0, W, yb - s * 0.36)
            else: ctx.rectangle(0, yb - s * 0.36, W, H)
            ctx.clip()
            plain(ctx, word, cx + sgn * off, yb, s, PAPER, face=SANS, bold=True, align="center", track=-6)
            ctx.restore()
        ctx.set_source_rgba(*VERM, 1 - e); ctx.set_line_width(3)
        ctx.move_to(0, cy + s * 0.35 - s * 0.36); ctx.line_to(W, cy + s * 0.35 - s * 0.36); ctx.stroke()
    elif c == 4:
        fill_bg(ctx, LILAC)
        sc = 1.5 - 0.5 * e
        ctx.save(); ctx.translate(cx, cy); ctx.scale(sc, sc); ctx.translate(-cx, -cy)
        s = fit_size(ctx, word, 270, 1600, track=-6)
        plain(ctx, word, cx, cy + s * 0.35, s, INK, face=SANS, bold=True, align="center", track=-6)
        ctx.restore()
        for i in range(3):  # UI chips
            k = eo_back(clamp((lt - 0.08 - i * 0.05) / 0.3))
            if k <= 0: continue
            ctx.set_source_rgb(*INK)
            bx, by = cx - 330 + i * 230, cy + 230
            ctx.new_path(); r = 28
            ctx.arc(bx + r, by + r, r * k, 0, 2 * math.pi); ctx.fill()
            ctx.rectangle(bx + 70, by + 18, 120 * k, 10); ctx.fill()
            ctx.rectangle(bx + 70, by + 36, 80 * k, 8); ctx.fill()
    elif c == 5:
        fill_bg(ctx, INK)
        reveal(ctx, word, cx, cy + 110, 380, lt + 23, 23 - 0.02, PAPER, face=SERIF, bold=False,
               italic=True, stagger=0.03, dur=0.42)
        plain(ctx, "— SEQUENCE / TYPE —", cx, cy + 250, 20, VERM, track=6, align="center",
              alpha=e)
    elif c == 6:
        fill_bg(ctx, VERM)
        font(ctx, MONO, 22)
        for r in range(12):
            for q in range(6):
                a = 0.18 if (r + q) % 2 else 0.08
                plain(ctx, "LAUNCH", 60 + q * 320 + ((r % 2) * 160) - lt * 200 * (1 if r % 2 else -1),
                      70 + r * 90, 22, INK, track=6, alpha=a)
        s = fit_size(ctx, word, 260, 1600, track=-6)
        reveal(ctx, word, cx, cy + s * 0.35, s, lt + 23, 23 - 0.02, PAPER, stagger=0.02, dur=0.38,
               track=-6)
    else:
        fill_bg(ctx, PAPER)
        s = 620
        depth = int(26 * e)
        font(ctx, SANS, s, True)
        w = text_w(ctx, word, -20)
        bx, by = cx - w / 2 - 20, cy + s * 0.36
        for d in range(depth, 0, -1):
            g = d / 26
            plain(ctx, word, bx + d * 2.2, by + d * 2.2, s, lerpc(VERM, INK, g * 0.7 + 0.3),
                  face=SANS, bold=True, track=-20)
        plain(ctx, word, bx, by, s, VERM, face=SANS, bold=True, track=-20)
    ctx.restore()
    # cut counter + flash
    plain(ctx, f"{c + 1:02d} / 08", 120, H - 110, 20, PAPER if c in (1, 3, 5) else INK, track=3,
          alpha=0.7)
    fl = max(0.0, 0.35 - lt * 4)
    if fl > 0:
        ctx.set_source_rgba(1, 1, 1, fl); ctx.paint()

# ───────────────────────── SCENE 7 · RESOLVE (27–32) ─────────────────────────
def mark(ctx, t, mx, my, k, ghost=1.0):
    """Converging logo mark. k = arrival progress 0..1"""
    ease = eio_expo(k)
    # circle from top-left
    c0 = (-300, -200); cx_ = lerp(c0[0], mx - 40, ease); cy_ = lerp(c0[1], my, ease)
    ctx.set_source_rgba(*VERM, ghost); ctx.arc(cx_, cy_, 88, 0, 2 * math.pi); ctx.fill()
    # square outline from bottom-right, ends as diamond
    s0 = (W + 300, H + 300); sx_ = lerp(s0[0], mx + 40, ease); sy_ = lerp(s0[1], my, ease)
    idle = max(0.0, t - 28.2)
    rot = lerp(-2.5, math.pi / 4, ease) + idle * 0.25
    ctx.save(); ctx.translate(sx_, sy_); ctx.rotate(rot)
    ctx.set_source_rgba(*PAPER, ghost); ctx.set_line_width(7)
    ctx.rectangle(-78, -78, 156, 156); ctx.stroke(); ctx.restore()
    # orbit dot from top-right
    ang = -math.pi / 4 + idle * 1.4
    tx, ty = mx + 40 + 150 * math.cos(ang), my + 150 * math.sin(ang)
    d0 = (W + 200, -200)
    ctx.set_source_rgba(*LILAC, ghost)
    ctx.arc(lerp(d0[0], tx, ease), lerp(d0[1], ty, ease), 12, 0, 2 * math.pi); ctx.fill()

def scene7(ctx, t):
    fill_bg(ctx, INK)
    mx, my = W / 2, 400
    shake = max(0.0, 1 - (t - 28.2) / 0.45) if t >= 28.2 else 0
    rnd = random.Random(int(t * 1000))
    ctx.save()
    if shake > 0:
        ctx.translate(rnd.uniform(-1, 1) * 14 * shake, rnd.uniform(-1, 1) * 14 * shake)
    k = prog(t, 27.0, 28.2)
    if 0 < k < 1:  # motion-blur ghosts
        for g in range(6, 0, -1):
            mark(ctx, t, mx, my, max(0, k - g * 0.018), ghost=0.08)
    mark(ctx, t, mx, my, k)
    # shockwave
    sp = prog(t, 28.2, 29.3)
    if 0 < sp < 1:
        ctx.set_source_rgba(*PAPER, 0.7 * (1 - sp)); ctx.set_line_width(3)
        ctx.arc(mx, my, 100 + 900 * eo_expo(sp), 0, 2 * math.pi); ctx.stroke()
        ctx.set_source_rgba(*VERM, 0.5 * (1 - sp)); ctx.set_line_width(1.5)
        ctx.arc(mx, my, 100 + 600 * eo_expo(prog(t, 28.25, 29.3)), 0, 2 * math.pi); ctx.stroke()
    ctx.restore()
    # lockup
    size = fit_size(ctx, STUDIO, 120, 1500, track=14)
    reveal(ctx, STUDIO, mx, 700, size, t, 28.55, PAPER, stagger=0.04, dur=0.8, track=14)
    lw = 560 * eio_expo(prog(t, 29.0, 29.7))
    ctx.set_source_rgba(*PAPER, 0.35); ctx.set_line_width(1)
    ctx.move_to(mx - lw / 2, 748); ctx.line_to(mx + lw / 2, 748); ctx.stroke()
    typewriter(ctx, "MOTION DESIGN  /  BRAND FILMS  /  EXPLAINERS", mx, 795, 22, t, 29.15,
               PAPER, cps=60, track=4, alpha=0.75, align="center", cursor=False)
    reveal(ctx, "Let’s make it move.", mx, 905, 64, t, 29.9, VERM, face=SERIF, bold=False,
           italic=True, stagger=0.03, dur=0.9)
    flash = 0.55 * (1 - prog(t, 28.2, 28.5)) if t >= 28.2 else 0
    if flash > 0:
        ctx.set_source_rgba(*PAPER, flash); ctx.paint()

# ───────────────────────── HUD (difference-blended) ─────────────────────────
def hud(ctx, t, n):
    a = prog(t, 0.3, 1.0) * (1 - prog(t, 30.4, 31.0))
    if a <= 0: return
    ctx.save(); ctx.set_operator(cairo.OPERATOR_DIFFERENCE)
    col = (0.85, 0.85, 0.85)
    plain(ctx, "SHOWREEL — 2026", 64, 72, 17, col, track=4, alpha=a)
    fr = n % FPS; s = int(t)
    plain(ctx, f"00:00:{s:02d}:{fr:02d}", W - 64, 72, 17, col, track=3, align="right", alpha=a)
    plain(ctx, "1920 × 1080 / 60", W - 64, H - 56, 17, col, track=3, align="right", alpha=a)
    ctx.set_line_width(1.5); ctx.set_source_rgba(*col, a)
    for (x, y) in [(40, 40), (W - 40, 40), (40, H - 40), (W - 40, H - 40)]:
        ctx.move_to(x - 9, y); ctx.line_to(x + 9, y); ctx.move_to(x, y - 9); ctx.line_to(x, y + 9)
    ctx.stroke()
    # progress tick
    ctx.rectangle(64, H - 62, 220, 1.5); ctx.set_source_rgba(*col, 0.3 * a); ctx.fill()
    ctx.rectangle(64, H - 62, 220 * t / DUR, 1.5); ctx.set_source_rgba(*col, a); ctx.fill()
    ctx.restore()

# ───────────────────────── compositor ─────────────────────────
def render_scene_to(fn, t):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    fn(c, t); return s

def draw(ctx, t, n):
    if t < 4.0: scene1(ctx, t)
    elif t < 8.0: scene2(ctx, t)
    elif t < 13.0: scene3(ctx, t)
    elif t < 18.0: scene4(ctx, t)
    elif t < 22.4: scene5(ctx, t)
    elif t < 23.0:
        # venetian-strip transition: story slides away over montage
        scene6(ctx, 23.0)
        s5 = render_scene_to(scene5, t)
        strips = 9; sh = H / strips
        for i in range(strips):
            k = eio_expo(prog(t, 22.4 + i * 0.025, 22.85 + i * 0.025))
            dx = (W + 10) * k * (1 if i % 2 else -1)
            ctx.save(); ctx.rectangle(0, i * sh, W, sh + 1); ctx.clip()
            ctx.set_source_surface(s5, dx, 0); ctx.paint(); ctx.restore()
    elif t < 27.0: scene6(ctx, t)
    else: scene7(ctx, t)
    hud(ctx, t, n)
    fo = prog(t, 31.2, 32.0)
    if fo > 0:
        ctx.set_source_rgba(0, 0, 0, eio_cubic(fo)); ctx.paint()

TRANS = [3.72, 7.65, 12.7, 17.75, 22.62, 28.2] + [23 + 0.5 * i for i in range(1, 8)]

_post = {}
def post(arr, t, n):
    if "vig" not in _post:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        _post["vig"] = (1 - 0.22 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
        g = np.random.default_rng(3)
        _post["grain"] = [g.normal(0, 7.5, (H, W, 1)).astype(np.float32) for _ in range(6)]
    img = arr[:, :, :3].astype(np.float32)
    img = img * _post["vig"] + _post["grain"][n % 6]
    ca = sum(math.exp(-((t - tt) / 0.06) ** 2) * (1.0 if tt in TRANS[:6] else 0.55) for tt in TRANS)
    sh = int(round(ca * 12))
    if sh:
        img[:, :, 2] = np.roll(img[:, :, 2], sh, axis=1)   # R
        img[:, :, 0] = np.roll(img[:, :, 0], -sh, axis=1)  # B
    return np.clip(img, 0, 255).astype(np.uint8)

def render_frame(n):
    t = n / FPS
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf); ctx.set_antialias(cairo.ANTIALIAS_BEST)
    draw(ctx, t, n)
    surf.flush()
    arr = np.ndarray((H, W, 4), np.uint8, surf.get_data())
    return post(arr, t, n).tobytes()

def _init(name):
    global STUDIO; STUDIO = name

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default=STUDIO)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "reel_video.mp4"))
    ap.add_argument("--outdir", default=".")
    a = ap.parse_args()
    STUDIO = a.name
    if a.stills:
        for ts in a.stills.split(","):
            n = int(round(float(ts) * FPS))
            b = render_frame(n)
            img = np.frombuffer(b, np.uint8).reshape(H, W, 3)
            out = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
            dst = np.ndarray((H, W, 4), np.uint8, out.get_data()); dst[:, :, :3] = img
            out.mark_dirty(); out.write_to_png(os.path.join(a.outdir, f"still_{float(ts):05.2f}.png"))
        sys.exit()
    N = int(DUR * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                           "-preset", "slow", "-crf", "15", "-pix_fmt", "yuv420p", a.out],
                          stdin=subprocess.PIPE)
    with Pool(os.cpu_count() - 1, initializer=_init, initargs=(a.name,)) as pool:
        for i, b in enumerate(pool.imap(render_frame, range(N), chunksize=4)):
            ff.stdin.write(b)
            if i % 120 == 0: print(f"frame {i}/{N}", flush=True)
    ff.stdin.close(); ff.wait()
    print("done", a.out)
