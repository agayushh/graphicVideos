#!/usr/bin/env python3
"""
ARCLINE — 20s product launch film for a (fictional) data platform.
1920x1080 @ 60fps, 120 BPM: 40 beats, every cut on the grid.

  python3 arcline.py                 # -> arcline_video.mp4 (silent; mux with arcline_audio.wav)
  python3 arcline.py --stills 1,3,7  # preview PNGs
"""
import cairo, numpy as np, math, random, subprocess, sys, os, argparse
from multiprocessing import Pool
from scipy.ndimage import zoom as nd_zoom
from reel import (clamp, prog, lerp, lerpc, eo_expo, eio_expo, eo_cubic, eio_cubic, eo_back,
                  font, text_w, reveal, typewriter, plain, fit_size, catmull, SANS, SERIF, MONO)

W, H, FPS, DUR = 1920, 1080, 60, 20.0
BRAND = "Arcline"

INK    = (0.027, 0.027, 0.047)
PANEL  = (0.067, 0.067, 0.110)
WHITE  = (1.0, 1.0, 1.0)
GREY   = (0.76, 0.77, 0.84)
VIOLET = (0.431, 0.337, 1.000)
DEEP   = (0.150, 0.090, 0.520)
CYAN   = (0.240, 0.878, 1.000)
LIME   = (0.831, 1.000, 0.247)

def bg(ctx, c): ctx.set_source_rgb(*c); ctx.paint()

def brand_grad(x0=0, y0=0, x1=W, y1=H, a=VIOLET, b=DEEP):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, *a); g.add_color_stop_rgb(1, *b); return g

def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()

def grad_text(ctx, fn, x0, y0, x1, y1, a=VIOLET, b=CYAN):
    """Draw anything with fn(ctx) in white, then refill it with a gradient."""
    ctx.push_group(); fn(ctx); mask = ctx.pop_group()
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, *a); g.add_color_stop_rgb(1, *b)
    ctx.set_source(g); ctx.mask(mask)

# ════════════ 1 · CHAOS → ORDER (0 – 2.5) ════════════
rng = np.random.default_rng(21)
GC, GR_ = 48, 27
GRID = np.stack(np.meshgrid(np.arange(GC) * 40 + 20, np.arange(GR_) * 40 + 20), -1).reshape(-1, 2).astype(float)
NP = len(GRID)
CH_BASE = rng.uniform([-100, -100], [W + 100, H + 100], (NP, 2))
CH_PH = rng.uniform(0, 2 * math.pi, (NP, 2))
CH_V = rng.normal(0, 30, (NP, 2))
CH_KIND = rng.choice([0, 1, 2], NP, p=[0.86, 0.10, 0.04])  # dot / data chip / accent
CH_D = rng.uniform(0, 1, NP)

def chaos_pos(t):
    return CH_BASE + 46 * np.sin(t * 0.8 + CH_PH) + CH_V * t

def scene1(ctx, t):
    bg(ctx, INK)
    e = np.array([eio_expo(prog(t, 1.85 + d * 0.3, 2.35 + d * 0.3)) for d in CH_D])[:, None]
    P = chaos_pos(t) * (1 - e) + GRID * e
    wave = 0.0
    for i, (x, y) in enumerate(P):
        k = CH_KIND[i]; ee = e[i, 0]
        if k == 1 and ee < 0.6:
            ctx.set_source_rgba(*GREY, 0.35 * (1 - ee)); rrect(ctx, x - 9, y - 3, 18, 6, 3); ctx.fill()
        else:
            col = (VIOLET if i % 2 else CYAN) if k == 2 else GREY
            ctx.set_source_rgba(*col, 0.5 + 0.3 * (k == 2))
            ctx.arc(x, y, 1.7 + 0.8 * (k == 2), 0, 2 * math.pi); ctx.fill()
    reveal(ctx, "Your data lives", W / 2, 505, 118, t, 0.2, WHITE, track=-3, stagger=0.03, t_out=1.75)
    reveal(ctx, "everywhere.", W / 2, 650, 132, t, 0.65, CYAN, face=SERIF, bold=False, italic=True,
           stagger=0.035, t_out=1.8)

# ════════════ 2 · MERGE — metaballs (2.5 – 5.0) ════════════
NB = 9
B_ANG = np.linspace(0, 2 * math.pi, NB, endpoint=False) + 0.3
B_RAD = rng.uniform(380, 560, NB)
B_R = rng.uniform(44, 62, NB)
ORB = (960, 470)
_yy, _xx = np.mgrid[0:H // 3, 0:W // 3].astype(np.float32) * 3

def blob_state(t):
    c = eio_cubic(prog(t, 2.9, 4.45))
    ang = B_ANG + (t - 2.5) * 0.9 + c * 1.5
    rad = B_RAD * (1 - c)
    cx = ORB[0] + rad * np.cos(ang) + 20 * np.sin(t * 3 + B_ANG) * (1 - c)
    cy = ORB[1] + rad * np.sin(ang) * 0.75 + 20 * np.cos(t * 2.4 + B_ANG) * (1 - c)
    grow = np.array([eo_back(prog(t, 2.45 + i * 0.03, 2.95 + i * 0.03)) for i in range(NB)])
    zoom = 1 + 16 * eio_expo(prog(t, 4.6, 5.2))
    return cx, cy, B_R * grow * zoom

def metaballs(ctx, t):
    cx, cy, r = blob_state(t)
    f = np.zeros_like(_xx); spec = np.zeros_like(_xx)
    for i in range(NB):
        if r[i] < 0.5: continue
        f += r[i] ** 2 / ((_xx - cx[i]) ** 2 + (_yy - cy[i]) ** 2 + 1)
        sx, sy, sr = cx[i] - r[i] * 0.35, cy[i] - r[i] * 0.4, r[i] * 0.42
        spec += sr ** 2 / ((_xx - sx) ** 2 + (_yy - sy) ** 2 + 1)
    f = nd_zoom(f, 3, order=1)[:H, :W]; spec = nd_zoom(spec, 3, order=1)[:H, :W]
    a = np.clip((f - 0.93) / 0.14, 0, 1)
    a = a * a * (3 - 2 * a)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.clip(xx / W * 0.5 + yy / H * 0.5, 0, 1)
    inner = np.clip((f - 1) / 4, 0, 1)
    zoomk = prog(t, 4.6, 5.2)
    s = np.clip((spec - 0.9) / 0.6, 0, 1) * 0.55 * (1 - zoomk)
    col = np.empty((H, W, 3), np.float32)
    for ch in range(3):
        base = VIOLET[ch] * (1 - g) + DEEP[ch] * g
        rim = CYAN[ch] * (1 - inner) * 0.35 * (1 - zoomk)
        col[..., ch] = np.clip(base * (0.85 + 0.15 * inner) + rim + s, 0, 1)
    buf = np.empty((H, W, 4), np.uint8)
    buf[..., 0] = col[..., 2] * a * 255; buf[..., 1] = col[..., 1] * a * 255
    buf[..., 2] = col[..., 0] * a * 255; buf[..., 3] = a * 255
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H, W * 4)
    ctx.set_source_surface(surf, 0, 0); ctx.paint()

def scene2(ctx, t):
    bg(ctx, INK)
    # grid dots collapse into the blobs
    cx, cy, _ = blob_state(t)
    k = eio_expo(prog(t, 2.5, 2.95))
    if k < 1:
        near = np.argmin((GRID[:, None, 0] - cx[None]) ** 2 + (GRID[:, None, 1] - cy[None]) ** 2, 1)
        for i, (x, y) in enumerate(GRID):
            j = near[i]
            px, py = lerp(x, cx[j], k), lerp(y, cy[j], k)
            ctx.set_source_rgba(*GREY, 0.6 * (1 - k)); ctx.arc(px, py, 1.7, 0, 2 * math.pi); ctx.fill()
    metaballs(ctx, t)
    reveal(ctx, "One platform.", W / 2, 820, 104, t, 3.25, WHITE, track=-3, stagger=0.03, t_out=4.4)
    reveal(ctx, "Every source, in sync.", W / 2, 890, 40, t, 3.6, GREY, bold=False, stagger=0.012,
           t_out=4.42)

# ════════════ 3 · PRODUCT — bento UI (5.0 – 9.75) ════════════
BIG = (300, 210, 1320, 690)
STAGE_B = [(160, 200, 1000, 700)] * 3 + [(1190, 200, 570, 700)] * 2
STAGE_C = [(160, 200, 1000, 480), (160, 700, 490, 200), (670, 700, 490, 200),
           (1190, 200, 570, 340), (1190, 560, 570, 340)]
SERIES = [0.30, 0.34, 0.31, 0.38, 0.42, 0.40, 0.47, 0.45, 0.52, 0.58, 0.55, 0.61, 0.66, 0.63,
          0.70, 0.74, 0.71, 0.79, 0.83, 0.88]
SOURCES = ["PG", "S3", "KFK", "API", "CSV", "SQL", "BQ", "SF", "MDB", "REST", "LOG", "GCS"]
REGIONS = ["us-east-1", "eu-west-2", "ap-south-1", "sa-east-1"]
BTN = (1190 + 570 - 28 - 180, 560 + 340 - 28 - 58, 180, 58)

def panel_rects(t):
    a = eio_expo(prog(t, 5.95, 6.35)); b = eio_expo(prog(t, 6.45, 6.85))
    out = []
    for i in range(5):
        r1 = tuple(lerp(BIG[j], STAGE_B[i][j], a) for j in range(4))
        out.append(tuple(lerp(r1[j], STAGE_C[i][j], b) for j in range(4)))
    return out

def label(ctx, s, x, y, a): plain(ctx, s.upper(), x, y, 19, GREY, track=2, alpha=a)

def p_chart(ctx, r, t, a):
    x, y, w, h = r
    label(ctx, "Throughput · live", x + 30, y + 46, a)
    val = 1.24 * eo_expo(prog(t, 6.7, 7.8))
    plain(ctx, f"{val:.2f}M", x + 30, y + 108, 56, WHITE, face=SANS, bold=True, alpha=a)
    font(ctx, SANS, 56, True); vw = text_w(ctx, f"{val:.2f}M")
    plain(ctx, "events / sec", x + 30 + vw + 18, y + 108, 28, GREY, face=SANS, alpha=a)
    cx0, cx1, cy0, cy1 = x + 30, x + w - 30, y + 150, y + h - 34
    ctx.set_line_width(1); ctx.set_dash([2, 6])
    for g in range(4):
        gy = lerp(cy0, cy1, g / 3)
        ctx.set_source_rgba(*WHITE, 0.07 * a); ctx.move_to(cx0, gy); ctx.line_to(cx1, gy); ctx.stroke()
    ctx.set_dash([])
    n = len(SERIES); drift = (t - 7.6) * 0.8 if t > 7.6 else 0
    pts = [(lerp(cx0, cx1, i / (n - 1)),
            lerp(cy1, cy0, SERIES[i] + 0.03 * math.sin(i * 1.7 + drift * 3))) for i in range(n)]
    pts = catmull(pts, 16)
    lp = eio_cubic(prog(t, 6.75, 7.65)); m = int(lp * (len(pts) - 1))
    if m < 1: return
    vis = pts[: m + 1]
    ctx.move_to(vis[0][0], cy1)
    for p in vis: ctx.line_to(*p)
    ctx.line_to(vis[-1][0], cy1); ctx.close_path()
    g = cairo.LinearGradient(0, cy0, 0, cy1)
    g.add_color_stop_rgba(0, *VIOLET, 0.45 * a); g.add_color_stop_rgba(1, *VIOLET, 0)
    ctx.set_source(g); ctx.fill()
    ctx.move_to(*vis[0])
    for p in vis[1:]: ctx.line_to(*p)
    ctx.set_source(brand_grad(cx0, 0, cx1, 0, VIOLET, CYAN)); ctx.set_line_width(4)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke()
    hx, hy = vis[-1]; pu = (t * 1.5) % 1
    ctx.set_source_rgba(*CYAN, 0.45 * (1 - pu) * a); ctx.arc(hx, hy, 8 + 22 * pu, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgba(*CYAN, a); ctx.arc(hx, hy, 7, 0, 2 * math.pi); ctx.fill()

def p_kpi(ctx, r, t, a, title, value, sub, bars):
    x, y, w, h = r
    label(ctx, title, x + 30, y + 46, a)
    plain(ctx, value, x + 30, y + 118, 58, WHITE, face=SANS, bold=True, alpha=a)
    plain(ctx, sub, x + 30, y + 162, 21, LIME, face=MONO, track=1, alpha=a)
    for i in range(12):
        k = eo_expo(prog(t, 6.9 + i * 0.03, 7.4 + i * 0.03))
        bh = (12 + 40 * bars[i]) * k
        ctx.set_source_rgba(*(CYAN if i == 11 else WHITE), (0.9 if i == 11 else 0.2) * a)
        rrect(ctx, x + w - 30 - (12 - i) * 11, y + h - 32 - bh, 7, bh, 3); ctx.fill()

def p_sources(ctx, r, t, a):
    x, y, w, h = r
    label(ctx, "Connected sources", x + 30, y + 46, a)
    cnt = int(round(12 * eo_expo(prog(t, 6.9, 7.7))))
    plain(ctx, f"{cnt}", x + w - 30, y + 50, 30, WHITE, face=SANS, bold=True, align="right", alpha=a)
    for i, s in enumerate(SOURCES):
        k = eo_back(prog(t, 6.9 + i * 0.045, 7.25 + i * 0.045))
        if k <= 0: continue
        cx, cy = x + 30 + (i % 4) * 130 + 55, y + 112 + (i // 4) * 72
        ctx.save(); ctx.translate(cx, cy); ctx.scale(k, k)
        ctx.set_source_rgba(*WHITE, 0.06 * a); rrect(ctx, -55, -26, 110, 52, 12); ctx.fill()
        ctx.set_source_rgba(*(VIOLET, CYAN, LIME)[i % 3], a); ctx.arc(-34, 0, 5, 0, 2 * math.pi); ctx.fill()
        plain(ctx, s, -20, 7, 18, WHITE, face=MONO, bold=True, alpha=a)
        ctx.restore()

def p_regions(ctx, r, t, a):
    x, y, w, h = r
    label(ctx, "Regions", x + 30, y + 46, a)
    for i, s in enumerate(REGIONS):
        ry = y + 92 + i * 44
        live = t > 8.32 + i * 0.07
        pk = prog(t, 8.32 + i * 0.07, 8.5 + i * 0.07)
        ctx.set_source_rgba(*lerpc(GREY, LIME, pk), a)
        ctx.arc(x + 38, ry - 6, 5 + 2 * math.sin(pk * math.pi), 0, 2 * math.pi); ctx.fill()
        plain(ctx, s, x + 58, ry, 22, WHITE, face=MONO, alpha=a)
        plain(ctx, "live" if live else "idle", x + w - 30, ry, 21, LIME if live else GREY, face=MONO,
              align="right", alpha=a)
    bx, by, bw, bh = BTN
    press = 1 - 0.07 * math.sin(math.pi * prog(t, 8.12, 8.3))
    ctx.save(); ctx.translate(bx + bw / 2, by + bh / 2); ctx.scale(press, press)
    done = t > 8.3
    ctx.push_group()
    ctx.set_source(brand_grad(-bw / 2, 0, bw / 2, 0, LIME if done else VIOLET, (0.6, 0.9, 0.2) if done else CYAN))
    rrect(ctx, -bw / 2, -bh / 2, bw, bh, bh / 2); ctx.fill()
    ctx.pop_group_to_source(); ctx.paint_with_alpha(a)
    plain(ctx, "Deployed" if done else "Deploy", 0, 8, 22, INK, face=SANS, bold=True, align="center", alpha=a)
    ctx.restore()

def cursor(ctx, t):
    if not (7.35 < t < 9.4): return
    bx, by, bw, bh = BTN
    tx, ty = bx + bw * 0.6, by + bh * 0.6
    k = eio_cubic(prog(t, 7.4, 8.05))
    x, y = lerp(1780, tx, k), lerp(1070, ty, k)
    s = 1 - 0.15 * math.sin(math.pi * prog(t, 8.12, 8.3))
    rp = prog(t, 8.18, 8.7)
    if 0 < rp < 1:
        ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - rp)); ctx.set_line_width(2)
        ctx.arc(tx, ty, 10 + 50 * eo_expo(rp), 0, 2 * math.pi); ctx.stroke()
    ctx.save(); ctx.translate(x, y); ctx.scale(s * 1.4, s * 1.4)
    ctx.move_to(0, 0); ctx.line_to(0, 22); ctx.line_to(6, 17); ctx.line_to(10, 26); ctx.line_to(14, 24)
    ctx.line_to(10, 15); ctx.line_to(17, 15); ctx.close_path()
    ctx.set_source_rgb(1, 1, 1); ctx.fill_preserve(); ctx.set_source_rgb(*INK); ctx.set_line_width(1.4)
    ctx.stroke(); ctx.restore()

def toast(ctx, t):
    k = eo_expo(prog(t, 8.38, 8.8)) * (1 - eio_expo(prog(t, 9.15, 9.4)))
    if k <= 0: return
    w, h = 470, 72
    x = lerp(W + 20, W - 160 - w, k); y = 104
    ctx.set_source_rgba(*PANEL, 0.96); rrect(ctx, x, y, w, h, 18); ctx.fill()
    ctx.set_source_rgba(*WHITE, 0.12); ctx.set_line_width(1); rrect(ctx, x, y, w, h, 18); ctx.stroke()
    ctx.set_source_rgb(*LIME); ctx.arc(x + 38, y + h / 2, 15, 0, 2 * math.pi); ctx.fill()
    ctx.set_source_rgb(*INK); ctx.set_line_width(3.2); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x + 31, y + h / 2); ctx.line_to(x + 36, y + h / 2 + 6); ctx.line_to(x + 46, y + h / 2 - 6)
    ctx.stroke(); ctx.set_line_cap(cairo.LINE_CAP_BUTT)
    plain(ctx, "Deployed to 32 regions", x + 70, y + 45, 26, WHITE, face=SANS, bold=True)
    plain(ctx, "0.8s", x + w - 24, y + 45, 20, GREY, face=MONO, align="right")

KPI_BARS1 = rng.uniform(0.2, 0.9, 18)
KPI_BARS2 = rng.uniform(0.7, 1.0, 18)

def scene3(ctx, t):
    ctx.set_source(brand_grad()); ctx.paint()
    dive = eio_expo(prog(t, 9.2, 9.75))
    ctx.save()
    if dive > 0:
        cx, cy = 660, 470; s = 1 + 9 * dive
        ctx.translate(cx, cy); ctx.scale(s, s); ctx.translate(-cx, -cy)
    # subtle grid on the gradient
    ctx.set_source_rgba(1, 1, 1, 0.05); ctx.set_line_width(1)
    for gx in range(0, W, 80): ctx.move_to(gx, 0); ctx.line_to(gx, H)
    for gy in range(0, H, 80): ctx.move_to(0, gy); ctx.line_to(W, gy)
    ctx.stroke()
    reveal(ctx, "Everything, in one view.", 162, 157, 60, t, 5.3, (0.08, 0.04, 0.3), align="left",
           stagger=0.015, track=-1, alpha=0.35)
    reveal(ctx, "Everything, in one view.", 160, 154, 60, t, 5.3, WHITE, align="left", stagger=0.015,
           track=-1)
    app = eo_expo(prog(t, 5.0, 5.55))
    rects = panel_rects(t)
    for i, (x, y, w, h) in enumerate(rects):
        if app <= 0: break
        sc = 0.85 + 0.15 * app
        ctx.save(); ctx.translate(x + w / 2, y + h / 2 + 60 * (1 - app)); ctx.scale(sc, sc)
        ctx.translate(-(x + w / 2), -(y + h / 2))
        ctx.set_source_rgba(0, 0, 0, 0.25 * app); rrect(ctx, x + 6, y + 18, w, h, 26); ctx.fill()
        ctx.set_source_rgba(*PANEL, 0.97 * app); rrect(ctx, x, y, w, h, 26); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.10 * app); ctx.set_line_width(1.2); rrect(ctx, x, y, w, h, 26); ctx.stroke()
        ctx.restore()
    a = prog(t, 6.65, 6.95)
    if a > 0:
        r = rects
        for i, fn in enumerate([lambda: p_chart(ctx, r[0], t, a),
                                lambda: p_kpi(ctx, r[1], t, a, "p50 latency",
                                              f"{int(round(lerp(48, 12, eo_expo(prog(t, 6.8, 7.9)))))} ms", "-74% vs last wk", KPI_BARS1),
                                lambda: p_kpi(ctx, r[2], t, a, "Uptime",
                                              f"{lerp(97.0, 99.99, eo_expo(prog(t, 6.8, 7.9))):.2f}%", "SLA met · 90d", KPI_BARS2),
                                lambda: p_sources(ctx, r[3], t, a),
                                lambda: p_regions(ctx, r[4], t, a)]):
            x, y, w, h = r[i]
            ctx.save(); rrect(ctx, x, y, w, h, 26); ctx.clip(); fn(); ctx.restore()
    cursor(ctx, t)
    ctx.restore()
    toast(ctx, t)
    if dive > 0:
        ctx.set_source_rgba(*INK, eio_cubic(prog(t, 9.4, 9.75))); ctx.paint()

# ════════════ 4 · GLOBAL — globe network (9.75 – 13.0) ════════════
NG = 1700
_i = np.arange(NG) + 0.5
_phi = np.arccos(1 - 2 * _i / NG); _th = math.pi * (1 + 5 ** 0.5) * _i
GLOBE = np.stack([np.cos(_th) * np.sin(_phi), np.cos(_phi), np.sin(_th) * np.sin(_phi)], 1)
NODES = GLOBE[rng.choice(NG, 22, replace=False)]
PAIRS = [(i, (i * 7 + 3) % 22) for i in range(16)]

def slerp(p, q, s):
    om = math.acos(clamp(float(np.dot(p, q)), -1, 1))
    if om < 1e-4: return p
    return (math.sin((1 - s) * om) * p + math.sin(s * om) * q) / math.sin(om)

def scene4(ctx, t):
    bg(ctx, INK)
    gx, gy, R = 1260, 540, 360
    app = eo_expo(prog(t, 9.7, 10.5))
    ex = eio_expo(prog(t, 12.55, 13.0))
    R = R * (0.2 + 0.8 * app) * (1 + 3.5 * ex)
    ay = t * 0.45 + 2.5 * (1 - eo_expo(prog(t, 9.7, 10.8)))
    ax = 0.32
    ca, sa, cb, sb = math.cos(ay), math.sin(ay), math.cos(ax), math.sin(ax)
    def proj(P):
        P = np.atleast_2d(P)
        x = P[:, 0] * ca + P[:, 2] * sa; z = -P[:, 0] * sa + P[:, 2] * ca; y = P[:, 1]
        y, z = y * cb - z * sb, y * sb + z * cb
        s = 3.2 / (3.2 - z)
        return gx + x * R * s, gy - y * R * s, z, s
    # atmosphere glow
    g = cairo.RadialGradient(gx, gy, R * 0.8, gx, gy, R * 1.35)
    g.add_color_stop_rgba(0, *VIOLET, 0.22 * app * (1 - ex)); g.add_color_stop_rgba(1, *VIOLET, 0)
    ctx.set_source(g); ctx.paint()
    px, py, pz, ps = proj(GLOBE)
    for j in range(NG):
        al = (0.12 + 0.6 * clamp((pz[j] + 1) / 2)) * app * (1 - ex)
        if al < 0.02: continue
        ctx.set_source_rgba(0.55, 0.6, 0.85, al); ctx.arc(px[j], py[j], 1.5 * ps[j], 0, 2 * math.pi); ctx.fill()
    # arcs
    for k, (i, j) in enumerate(PAIRS):
        p0 = eio_cubic(prog(t, 10.2 + k * 0.1, 10.85 + k * 0.1))
        if p0 <= 0: continue
        p, q = NODES[i], NODES[j]
        dist = math.acos(clamp(float(np.dot(p, q)), -1, 1))
        S = np.linspace(0, p0, 40)
        pts = np.array([slerp(p, q, s) * (1 + 0.32 * dist / math.pi * math.sin(math.pi * s)) for s in S])
        ax_, ay_, az, _ = proj(pts)
        col = CYAN if k % 2 else VIOLET
        ctx.set_line_width(2)
        for m in range(len(S) - 1):
            al = (0.15 + 0.8 * clamp((az[m] + 0.3) / 1.3)) * (1 - ex)
            ctx.set_source_rgba(*col, al); ctx.move_to(ax_[m], ay_[m]); ctx.line_to(ax_[m + 1], ay_[m + 1]); ctx.stroke()
        if p0 >= 1:
            u = ((t - 10.85 - k * 0.1) * 0.9 + k * 0.37) % 1
            pp = slerp(p, q, u) * (1 + 0.32 * dist / math.pi * math.sin(math.pi * u))
            qx, qy, qz, _ = proj(pp)
            if qz[0] > -0.4:
                ctx.set_source_rgba(1, 1, 1, 0.9 * (1 - ex)); ctx.arc(qx[0], qy[0], 3.2, 0, 2 * math.pi); ctx.fill()
    nx, ny, nz, _ = proj(NODES)
    for k in range(len(NODES)):
        if nz[k] < -0.2: continue
        a = app * (1 - ex)
        pu = ((t + k * 0.23) * 0.8) % 1
        ctx.set_source_rgba(*CYAN, 0.6 * (1 - pu) * a); ctx.set_line_width(1.5)
        ctx.arc(nx[k], ny[k], 4 + 18 * pu, 0, 2 * math.pi); ctx.stroke()
        ctx.set_source_rgba(*CYAN, a); ctx.arc(nx[k], ny[k], 4, 0, 2 * math.pi); ctx.fill()
    reveal(ctx, "Connected.", 140, 500, 118, t, 9.95, WHITE, align="left", track=-3, stagger=0.03, t_out=12.4)
    grad_text(ctx, lambda c: reveal(c, "Everywhere.", 140, 635, 118, t, 10.2, WHITE, align="left",
                                    track=-3, stagger=0.03, t_out=12.45), 140, 0, 800, 0)
    typewriter(ctx, "32 REGIONS  ·  4 MS P50  ·  99.99% UPTIME", 146, 724, 25, t, 10.8, GREY,
               cps=50, track=3, alpha=1 - prog(t, 12.3, 12.5))

# ════════════ 5 · KINETIC (13.0 – 15.5) ════════════
def scene5(ctx, t):
    cx, cy = W / 2, H / 2
    lt = (t - 13.0) % 0.5
    e = eo_expo(clamp(lt / 0.32))
    if t < 13.5:
        bg(ctx, INK)
        s = 360; off = (1 - e) * 420; yb = cy + s * 0.35
        for half, sgn in ((0, -1), (1, 1)):
            ctx.save()
            ctx.rectangle(0, 0, W, yb - s * 0.36) if half == 0 else ctx.rectangle(0, yb - s * 0.36, W, H)
            ctx.clip()
            plain(ctx, "SYNC", cx + sgn * off, yb, s, WHITE, face=SANS, bold=True, align="center", track=-10)
            ctx.restore()
        ctx.set_source_rgba(*CYAN, 1 - e); ctx.set_line_width(4)
        ctx.move_to(0, yb - s * 0.36); ctx.line_to(W, yb - s * 0.36); ctx.stroke()
    elif t < 14.0:
        ctx.set_source(brand_grad()); ctx.paint()
        for k, (sc, al) in enumerate([(1.0, 1.0), (1.25, 0.35), (1.55, 0.15), (1.9, 0.06)]):
            s = 330 * (0.15 + 0.85 * e) * (1 + (sc - 1) * e)
            font(ctx, SANS, s, True); w = text_w(ctx, "SCALE", -8)
            ctx.move_to(cx - w / 2, cy + s * 0.35)
            if k == 0:
                plain(ctx, "SCALE", cx, cy + s * 0.35, s, WHITE, face=SANS, bold=True, align="center", track=-8)
            else:
                xx = cx - w / 2
                for ch in "SCALE":
                    ctx.move_to(xx, cy + s * 0.35); ctx.text_path(ch); xx += ctx.text_extents(ch).x_advance - 8
                ctx.set_source_rgba(1, 1, 1, al); ctx.set_line_width(2); ctx.stroke()
    elif t < 14.5:
        bg(ctx, LIME)
        s = 380; dx = (1 - e) * -700
        for gi in range(5, 0, -1):
            plain(ctx, "SHIP.", cx + dx * (1 + gi * 0.25), cy + s * 0.35, s, INK, face=SANS, bold=True,
                  align="center", track=-10, alpha=0.18 / gi * (1 - e))
        plain(ctx, "SHIP.", cx + dx, cy + s * 0.35, s, INK, face=SANS, bold=True, align="center", track=-10)
    else:
        bg(ctx, INK)
        reveal(ctx, "at the speed", cx, 500, 130, t, 14.52, WHITE, track=-3, stagger=0.025, dur=0.6)
        grad_text(ctx, lambda c: reveal(c, "of thought.", cx, 650, 150, t, 14.8, WHITE, face=SERIF,
                                        bold=False, italic=True, stagger=0.03, dur=0.6),
                  cx - 450, 0, cx + 450, 0)
        k = eio_expo(prog(t, 15.2, 15.5))
        if k > 0:  # everything sucks into the centre point
            ctx.set_source_rgba(*INK, k); ctx.paint()
    fl = max(0.0, 0.3 - lt * 3) if t < 14.5 else 0
    if fl > 0: ctx.set_source_rgba(1, 1, 1, fl); ctx.paint()

# ════════════ 6 · REVEAL — galaxy → logo (15.5 – 20.0) ════════════
NGX = 2600
GX_R0 = 120 + 1100 * rng.uniform(0, 1, NGX) ** 0.7
GX_A0 = (rng.integers(0, 3, NGX) * 2 * math.pi / 3) + GX_R0 * 0.0045 + rng.normal(0, 0.25, NGX)
GX_D = rng.uniform(0, 1, NGX)

def galaxy_pos(t):
    inn = 2 - eo_expo(prog(t, 15.45, 15.95))
    col = np.array([eio_expo(prog(t, 16.05 + d * 0.15, 16.62)) for d in GX_D])
    r = GX_R0 * inn * (1 - col)
    a = GX_A0 + (t - 15.5) * 1.6 + 5 * col
    return W / 2 + r * np.cos(a), H / 2 + r * np.sin(a) * 0.62, col

def mark(ctx, t, mx, my, R=72, lw=18):
    rot = lerp(-math.pi / 2, 0, eo_expo(prog(t, 16.6, 17.4)))
    sweep = eio_expo(prog(t, 16.62, 17.25))
    ln = eo_expo(prog(t, 16.95, 17.4))
    dot = eo_back(prog(t, 17.3, 17.6))
    ctx.save(); ctx.translate(mx, my); ctx.rotate(rot)
    gap = math.radians(32)
    g = brand_grad(-R, -R, R, R, CYAN, VIOLET)
    for glow, al in ((lw * 3.2, 0.08), (lw * 2, 0.12), (lw, 1.0)):
        if sweep <= 0: break
        ctx.set_line_width(glow); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.push_group()
        ctx.arc(0, 0, R, gap, gap + (2 * math.pi - 2 * gap) * sweep); ctx.set_source_rgb(1, 1, 1); ctx.stroke()
        if ln > 0:
            ctx.move_to(0, 0); ctx.line_to((R + 46) * ln, 0); ctx.stroke()
        m = ctx.pop_group()
        ctx.push_group(); ctx.set_source(g); ctx.mask(m)
        ctx.pop_group_to_source(); ctx.paint_with_alpha(al)
    if dot > 0:
        ctx.set_source_rgb(*LIME); ctx.arc(R + 46, 0, 15 * dot, 0, 2 * math.pi); ctx.fill()
    ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_BUTT)

def scene6(ctx, t):
    bg(ctx, INK)
    if t < 16.7:
        x1, y1, c1 = galaxy_pos(t); x0, y0, _ = galaxy_pos(t - 2.5 / FPS)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for j in range(NGX):
            if c1[j] >= 0.999: continue
            u = GX_R0[j] / 1220
            col = WHITE if u < 0.25 else (CYAN if u < 0.55 else VIOLET)
            ctx.set_source_rgba(*col, 0.85 - 0.4 * u)
            ctx.set_line_width(1.6 + 1.2 * (1 - u))
            ctx.move_to(x0[j], y0[j]); ctx.line_to(x1[j] + 0.01, y1[j]); ctx.stroke()
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        core = prog(t, 15.6, 16.6)
        g = cairo.RadialGradient(W / 2, H / 2, 0, W / 2, H / 2, 260)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.5 * core); g.add_color_stop_rgba(0.3, *VIOLET, 0.25 * core)
        g.add_color_stop_rgba(1, *VIOLET, 0); ctx.set_source(g); ctx.paint()
    # lockup
    font(ctx, SANS, 150, True); ww = text_w(ctx, BRAND, -4)
    total = 72 + 175 + ww
    mx = W / 2 - total / 2 + 72; my = 470
    sp = prog(t, 16.62, 17.7)
    if 0 < sp < 1:
        ctx.set_source_rgba(1, 1, 1, 0.6 * (1 - sp)); ctx.set_line_width(2.5)
        ctx.arc(W / 2, H / 2, 40 + 1100 * eo_expo(sp), 0, 2 * math.pi); ctx.stroke()
    mark(ctx, t, mx, my)
    reveal(ctx, BRAND, mx + 175, my + 54, 150, t, 17.15, WHITE, align="left", track=-4,
           stagger=0.04, dur=0.8)
    reveal(ctx, "The data platform that keeps up.", W / 2, 690, 46, t, 17.75, GREY, bold=False,
           stagger=0.012, dur=0.6)
    k = eo_back(prog(t, 18.3, 18.75))
    if k > 0:
        bw, bh = 330, 74; cx, cy = W / 2, 800
        ctx.save(); ctx.translate(cx, cy); ctx.scale(k, k)
        ctx.set_source(brand_grad(-bw / 2, 0, bw / 2, 0, VIOLET, CYAN))
        rrect(ctx, -bw / 2, -bh / 2, bw, bh, bh / 2); ctx.fill()
        plain(ctx, "Start building", -22, 9, 26, WHITE, face=SANS, bold=True, align="center")
        ax = 92 + 6 * math.sin(max(0, t - 18.8) * 5) * (t > 18.8)
        ctx.set_source_rgb(1, 1, 1); ctx.set_line_width(3); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(ax - 14, 0); ctx.line_to(ax + 8, 0); ctx.move_to(ax, -8); ctx.line_to(ax + 8, 0)
        ctx.line_to(ax, 8); ctx.stroke(); ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        ctx.restore()
    fl = 0.7 * (1 - prog(t, 16.62, 16.95)) if t >= 16.62 else 0
    if fl > 0: ctx.set_source_rgba(1, 1, 1, fl); ctx.paint()

# ════════════ compositor ════════════
def hud(ctx, t, n):
    a = prog(t, 0.2, 0.8) * (1 - prog(t, 18.6, 19.2)) * 0.75
    if a <= 0: return
    col = INK if 14.0 <= t < 14.5 else WHITE
    plain(ctx, "ARCLINE — LAUNCH FILM", 64, 72, 17, col, track=4, alpha=a)
    plain(ctx, f"00:00:{int(t):02d}:{n % FPS:02d}", W - 64, 72, 17, col, track=3, align="right", alpha=a)
    ctx.rectangle(64, H - 60, 200, 1.5); ctx.set_source_rgba(*col, 0.3 * a); ctx.fill()
    ctx.rectangle(64, H - 60, 200 * t / DUR, 1.5); ctx.set_source_rgba(*col, a); ctx.fill()

def draw(ctx, t, n):
    if t < 2.5: scene1(ctx, t)
    elif t < 5.0: scene2(ctx, t)
    elif t < 9.75: scene3(ctx, t)
    elif t < 13.0: scene4(ctx, t)
    elif t < 15.5: scene5(ctx, t)
    else: scene6(ctx, t)
    hud(ctx, t, n)
    fo = prog(t, 19.35, 20.0)
    if fo > 0: ctx.set_source_rgba(0, 0, 0, eio_cubic(fo)); ctx.paint()

BLUR = [(1.85, 2.5), (4.55, 5.25), (5.9, 6.9), (9.15, 9.8), (12.5, 13.05), (13.0, 13.3), (13.5, 13.8),
        (14.0, 14.3), (15.4, 16.7)]
HITS = [2.45, 5.0, 9.72, 13.0, 13.5, 14.0, 14.5, 16.62]

_post = {}
def post(img, t, n):
    if "vig" not in _post:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        _post["vig"] = (1 - 0.25 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
        g = np.random.default_rng(3)
        _post["grain"] = [g.normal(0, 3.2, (H, W, 1)).astype(np.float32) for _ in range(6)]
    img = img * _post["vig"] + _post["grain"][n % 6]
    ca = sum(math.exp(-((t - h) / 0.05) ** 2) for h in HITS)
    sh = int(round(ca * 10))
    if sh:
        img[:, :, 2] = np.roll(img[:, :, 2], sh, axis=1)
        img[:, :, 0] = np.roll(img[:, :, 0], -sh, axis=1)
    return np.clip(img, 0, 255).astype(np.uint8)

def raw(t, n):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf); ctx.set_antialias(cairo.ANTIALIAS_BEST)
    draw(ctx, t, n); surf.flush()
    return np.ndarray((H, W, 4), np.uint8, surf.get_data())[:, :, :3].astype(np.float32)

def render_frame(n):
    t = n / FPS
    k = 5 if any(a <= t < b for a, b in BLUR) else 1
    if k == 1: img = raw(t, n)
    else:  # 180° shutter motion blur
        img = sum(raw(t + (i / (k - 1) - 0.5) * 0.5 / FPS, n) for i in range(k)) / k
    return post(img, t, n).tobytes()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills"); ap.add_argument("--outdir", default=".")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "arcline_video.mp4"))
    a = ap.parse_args()
    if a.stills:
        for ts in a.stills.split(","):
            img = np.frombuffer(render_frame(int(round(float(ts) * FPS))), np.uint8).reshape(H, W, 3)
            out = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
            np.ndarray((H, W, 4), np.uint8, out.get_data())[:, :, :3] = img
            out.mark_dirty(); out.write_to_png(os.path.join(a.outdir, f"a_{float(ts):05.2f}.png"))
        sys.exit()
    N = int(DUR * FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                           "-crf", "15", "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
    with Pool(os.cpu_count() - 1) as pool:
        for i, b in enumerate(pool.imap(render_frame, range(N), chunksize=2)):
            ff.stdin.write(b)
            if i % 120 == 0: print(f"frame {i}/{N}", flush=True)
    ff.stdin.close(); ff.wait(); print("done", a.out)
