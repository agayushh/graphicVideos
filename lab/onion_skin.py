#!/usr/bin/env python3
"""29 · ONION SKIN — 12s animation-principles film: a ball bounces across an animator's desk with onion-skin ghosts,
spacing ticks and pencil annotations, then launches at the lens and lands as the dot of the "i" in "timing"."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 12.0, 60
PAPER, INK = rgb("#F2EEE6"), rgb("#1B1A18")
CORAL, BLUE = rgb("#FF5A3C"), rgb("#3D6BFF")
CORAL_D = rgb("#D9411F")
GOTHIC, MONOF = "URW Gothic", "Cascadia Mono"

# ───────────────────────── timeline (120 bpm, 16th = 0.125 s) ─────────────────────────
BPM = 120; BEAT = 60 / BPM
FY, R0, X0 = 830, 62, 360                       # floor y, ball radius, start x
T_DROP, TC = 0.875, [1.5, 2.375, 3.0, 3.375]    # drop start; contact times
SEG = [(T_DROP, 1.5, 618), (1.5, 2.375, 303), (2.375, 3.0, 155), (3.0, 3.375, 56)]
SQK = [1.4, 1.25, 1.12, 1.06]                   # squash factors at the four contacts
X_END, T_XEND = 1060, 4.0
T_ANT, T_REL, T_APEX, T_LAND = 4.5, 5.125, 5.875, 6.5
FADE0, FADE1 = 5.2, 5.75                        # desk elements leave

# wordmark layout
WS, BASE = 380, 690
LETTERS = "timıng"                         # dotless i; dots are drawn separately
TRACK = -2
_s, _c = new_ctx(); font(_c, GOTHIC, WS, True)
ADV = [_c.text_extents(ch).x_advance for ch in LETTERS]
TOTW = sum(ADV) + TRACK * 5
LX0 = W / 2 - TOTW / 2
LXS = [LX0 + sum(ADV[:i]) + TRACK * i for i in range(6)]
def stem_cx(i):
    e = _c.text_extents(LETTERS[i]) if False else None
    return LXS[i] + 20 + 26
XH = 211
TIT_R = 46
DOT_R = 40
TIT_X = stem_cx(1)
TIT_Y = BASE - XH - 38 - TIT_R
LET_T0 = 5.95

def spr(u, k=6.0, f=2.2):
    """damped spring, 1 -> 0 with overshoot"""
    return 0.0 if u < 0 else math.exp(-k * u) * math.cos(2 * math.pi * f * u)

# ───────────────────────── ball motion ─────────────────────────
def xpath(t):
    u = clamp((t - T_DROP) / (T_XEND - T_DROP))
    return X0 + (X_END - X0) * (1 - (1 - u) ** 2)

def height(t):
    for a, b, Hh in SEG:
        if a <= t < b:
            if a == T_DROP: return Hh * (1 - ((t - a) / (b - a)) ** 2)
            m = (a + b) / 2; return Hh * (1 - ((t - m) / (m - a)) ** 2)
    return 0.0

def core(t):
    """ideal centre path -> (cx, cy, r, spin)"""
    if t < T_DROP:
        return X0, FY - R0 - 618 + 3 * math.sin(t * 5), R0, 0.0
    if t < T_ANT:
        x = xpath(t); return x, FY - R0 - height(t), R0, x / R0 * 0.7
    xs = xpath(T_XEND); sp = xs / R0 * 0.7
    if t < T_REL:
        c = eio_cubic(prog(t, T_ANT, T_REL - 0.08))
        return xs - 30 * c, FY - R0, R0, sp - 0.5 * c
    x0, y0 = xs - 30, FY - R0
    xa, ya, Ra = W / 2 + 40, 310, 330
    if t < T_APEX:
        u = prog(t, T_REL, T_APEX)
        return (lerp(x0, xa, eio_cubic(u)), lerp(y0, ya, eo_cubic(u)), lerp(R0, Ra, u ** 2.1), sp - 0.5 + 3.5 * u)
    if t < T_LAND:
        v = prog(t, T_APEX, T_LAND)
        return (lerp(xa, TIT_X, eio_cubic(v)), lerp(ya, TIT_Y, v ** 2.0), TIT_R + (Ra - TIT_R) * (1 - v) ** 2.3,
                sp + 3.0 + 3 * v)
    tau = t - T_LAND
    dy = 26 * math.exp(-6.5 * tau) * math.sin(2 * math.pi * 2.3 * tau)
    br = 1 + 0.012 * math.sin(t * 2.4)
    return TIT_X, TIT_Y + dy, TIT_R * (br if tau > 0.8 else 1), sp + 6.0 + 0.4 * (1 - math.exp(-tau * 3))

def ball(t):
    """full pose: cx, cy, r, e (elongation along axis theta), theta, spin, speed"""
    cx, cy, r, sp = core(t)
    a, b = core(t - 0.004), core(t + 0.004)
    vx, vy = (b[0] - a[0]) / 0.008, (b[1] - a[1]) / 0.008
    spd = math.hypot(vx, vy)
    e, th = 1.0 + 0.30 * min(spd / 2100, 1), math.atan2(vy, vx)
    if t >= T_LAND:                                       # tittle spring: vertical squash follows the dip
        dy = cy - TIT_Y
        return cx, cy, r, 1 - 0.011 * dy, math.pi / 2, sp, 0.0
    a_c = 0.0
    for i, tc in enumerate(TC):                           # contact squash windows
        w = 0.07 if i < 3 else 0.05
        if abs(t - tc) < w:
            a_c = math.cos(math.pi * (t - tc) / w / 2) ** 1.3
            e_sq = 1 / (1 + (SQK[i] - 1) * 1.0)
            e_sq = 1 / SQK[i]
            e = e_air_v(spd) * (1 - a_c) + e_sq * a_c; th = math.pi / 2
            cy = min(cy, FY - r * e)
            return cx, cy, r, e, th, sp, spd
    if T_ANT <= t < T_REL:                                # anticipation crouch, pinned to the floor
        c = eio_cubic(prog(t, T_ANT, T_REL - 0.08)); e = 1 / (1 + 0.55 * c)
        return cx, FY - r * e, r, e, math.pi / 2, sp, 0.0
    if T_REL <= t < T_REL + 0.14:                         # release stretch
        k = prog(t, T_REL, T_REL + 0.04) * (1 - prog(t, T_REL + 0.06, T_REL + 0.14))
        e = lerp(1 / 1.55, 1.55, eo_cubic(prog(t, T_REL, T_REL + 0.04)))
        e = lerp(e, 1 + 0.3 * min(spd / 2100, 1), prog(t, T_REL + 0.05, T_REL + 0.14))
        return cx, cy, r, e, th, sp, spd
    if t < T_DROP:
        k = eo_back(prog(t, 0.375, 0.8)); return cx, cy, r * k, 1.0, math.pi / 2, sp, 0.0
    if t >= TC[3] and t < T_ANT:                          # tiny settle wobble after last contact
        wob = 1 + 0.05 * math.exp(-(t - TC[3]) * 9) * math.sin((t - TC[3]) * 50)
        return cx, FY - r * wob, r, wob, math.pi / 2, sp, 0.0
    return cx, cy, r, e, th, sp, spd

def e_air_v(spd): return 1.0 + 0.30 * min(spd / 2100, 1)

# ───────────────────────── drawing primitives ─────────────────────────
def ball_shape(c, r, spin, ghost=False, ga=0.5, lw=None):
    lw = lw or min(6.5, max(2.4, r * 0.05))
    if ghost:
        c.new_path(); c.arc(0, 0, r, 0, 6.2832); c.set_source_rgba(*CORAL, 0.10 * ga / 0.5); c.fill_preserve()
        c.set_source_rgba(*BLUE, ga); c.set_line_width(max(2.0, r * 0.03)); c.stroke()
        return
    c.new_path(); c.arc(0, 0, r, 0, 6.2832)
    g = cairo.RadialGradient(-r * 0.35, -r * 0.4, r * 0.1, 0, 0, r * 1.05)
    g.add_color_stop_rgb(0, 1.0, 0.43, 0.30); g.add_color_stop_rgb(0.55, *CORAL); g.add_color_stop_rgb(1, *CORAL_D)
    c.set_source(g); c.fill_preserve(); c.save(); c.clip()
    c.new_path(); c.save(); c.rotate(spin); c.scale(1, 0.45)                 # seam (shows spin)
    c.arc(0, 0, r * 0.99, 0, math.pi); c.restore()
    c.set_source_rgba(*INK, 0.7); c.set_line_width(lw * 0.8); c.stroke()
    c.restore()
    c.save(); c.translate(-r * 0.36, -r * 0.42); c.rotate(-0.6); c.scale(1, 0.55)
    c.arc(0, 0, r * 0.22, 0, 6.2832); c.restore(); c.set_source_rgba(1, 0.96, 0.9, 0.5); c.fill()
    c.new_path(); c.arc(0, 0, r, 0, 6.2832); c.set_source_rgb(*INK); c.set_line_width(lw); c.stroke()

def draw_pose(c, st, ghost=False, ga=0.5):
    cx, cy, r, e, th, sp, _ = st
    c.save(); c.translate(cx, cy); c.rotate(th); c.scale(e, 1 / e); c.rotate(sp - th)
    ball_shape(c, r, sp if not ghost else 0, ghost, ga)
    c.restore()

def smear(c, t, st):
    cx, cy, r, e, th, sp, spd = st
    if spd < 1300 or t >= T_LAND: return
    pr = ball(t - 0.035); L = min(1.0, (spd - 1300) / 1000)
    dx, dy = cx - pr[0], cy - pr[1]; d = math.hypot(dx, dy)
    if d < 6: return
    ux, uy = dx / d, dy / d; nx, ny = -uy, ux
    r0, r1 = pr[2] * 0.85, r * 0.95 * (1 / math.sqrt(e) if e > 1 else 1)
    g = cairo.LinearGradient(pr[0], pr[1], cx, cy)
    g.add_color_stop_rgba(0, *CORAL, 0.0); g.add_color_stop_rgba(1, *CORAL, 0.55 * L)
    c.move_to(pr[0] + nx * r0, pr[1] + ny * r0); c.line_to(cx + nx * r1, cy + ny * r1)
    c.line_to(cx - nx * r1, cy - ny * r1); c.line_to(pr[0] - nx * r0, pr[1] - ny * r0); c.close_path()
    c.set_source(g); c.fill()
    for k, off in enumerate((-0.55, 0.0, 0.6)):                     # ink flick lines
        ln = d * (1.5 - 0.35 * abs(off)) * L
        sx, sy = cx + nx * r * off - ux * r * 0.4, cy + ny * r * off - uy * r * 0.4
        gg = cairo.LinearGradient(sx, sy, sx - ux * ln, sy - uy * ln)
        gg.add_color_stop_rgba(0, *INK, 0.55 * L); gg.add_color_stop_rgba(1, *INK, 0)
        c.set_source(gg); c.set_line_width(2.2); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.move_to(sx, sy); c.line_to(sx - ux * ln, sy - uy * ln); c.stroke()

def pencil(c, pts, col, a, w=2.2, seed=0):
    """two slightly offset strokes for a graphite look"""
    if len(pts) < 2: return
    for k, (ox, oy, aa, ww) in enumerate(((0, 0, a, w), (0.9, -0.7, a * 0.45, w * 0.55))):
        c.set_source_rgba(*col, aa); c.set_line_width(ww); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(pts[0][0] + ox, pts[0][1] + oy)
        for p in pts[1:]: c.line_to(p[0] + ox, p[1] + oy)
        c.stroke()

def mono(c, s, x, y, size, col, a=1.0, align="left", track=1.0, n=None):
    s = s if n is None else s[:n]
    if not s: return 0
    font(c, MONOF, size); full = text_w(c, s, track)
    return plain(c, s, x, y, size, col, face=MONOF, track=track, align=align, alpha=a)

# ───────────────────────── annotations ─────────────────────────
def apos(tt): cx, cy, *_ = core(tt); return cx, cy
ANN = [  # text, t0, anchor time, label pos (x, y), align, t_out, anchor-y override
    ("hold", 0.5, 0.5, (470, 118), "left", 0.86, None),
    ("ease in", 1.0, 1.2, "L", "right", None, None),
    ("squash 1.4×", 1.5, 1.5, (574, 905), "center", None, FY),
    ("ease out", 1.75, 1.7, (720, 712), "center", None, None),
    ("slow in, slow out", 1.9375, 1.9375, (742, 372), "center", None, None),
    ("1.25×", 2.375, 2.375, (855, 905), "center", None, FY),
    ("height × 0.5", 2.6875, 2.6875, (926, 540), "center", None, None),
    ("1.12×", 3.0, 3.0, (990, 905), "center", None, FY),
    ("settle", 3.4, 3.375, (1175, 735), "left", 4.45, None),
    ("anticipation", 4.55, 4.7, (1150, 640), "left", None, None),
]
CPS = 34

def draw_annotations(c, t, da):
    for text, t0, ta, lp, al, tout, ay_o in ANN:
        if t < t0 - 0.02: continue
        ax, ay = apos(ta)
        if ay_o: ay = ay_o
        if lp == "L": lp = (ax - 58, ay + 6)
        a = da * (1 - prog(t, tout, tout + 0.25) if tout else 1)
        if a <= 0: continue
        lx, ly = lp
        # leader from anchor to label
        tx = lx if al == "center" else (lx + 40 if al == "left" else lx - 40)
        pr = eo_cubic(prog(t, t0, t0 + 0.28))
        sx, sy = ax, ay
        if ay_o == FY: sy = FY + 12
        ex, ey = tx, ly - 24 if ly > ay else ly + 8
        px, py = lerp(sx, ex, pr), lerp(sy, ey, pr)
        pencil(c, [(sx, sy), (px, py)], BLUE, 0.7 * a, 1.8)
        c.set_source_rgba(*BLUE, 0.8 * a); c.new_path(); c.arc(sx, sy, 3.5, 0, 6.3); c.fill()
        n = int(clamp((t - t0 - 0.12) * CPS, 0, len(text)))
        w = mono(c, text, lx, ly, 21, INK, 0.85 * a, al, 1.2, n)
        if n >= len(text):
            ux = lx - w / 2 if al == "center" else (lx if al == "left" else lx - w)
            pencil(c, [(ux, ly + 7), (ux + w * eo_cubic(prog(t, t0 + 0.12 + len(text) / CPS, t0 + 0.4 + len(text) / CPS)), ly + 7.5)],
                   BLUE, 0.5 * a, 1.5)

# ───────────────────────── desk ─────────────────────────
def draw_desk_static(c, t):
    c.set_source_rgb(*PAPER); c.paint()
    # drafting dot grid
    a = 0.07 * prog(t, 0, 0.6)
    c.set_source_rgba(*BLUE, a)
    for gx in range(120, W, 120):
        for gy in range(120, H, 120): c.new_path(); c.arc(gx, gy, 1.6, 0, 6.3); c.fill()
    # registration corner marks
    pa = 0.5 * eo_cubic(prog(t, 0.0, 0.7))
    c.set_source_rgba(*INK, pa); c.set_line_width(1.6); c.new_path()
    for (x, y, sx, sy) in ((64, 64, 1, 1), (W - 64, 64, -1, 1), (64, H - 64, 1, -1), (W - 64, H - 64, -1, -1)):
        c.move_to(x, y + 26 * sy); c.line_to(x, y); c.line_to(x + 26 * sx, y); c.stroke()
    # peg holes (round centre, two slots)
    ph = eo_cubic(prog(t, 0.05, 0.6))
    for dx, sw in ((-250, 70), (0, 30), (250, 70)):
        hx, hy = W / 2 + dx, 62
        rrect(c, hx - sw / 2 - 2, hy - 15, sw + 4, 32, 16); c.set_source_rgba(1, 1, 1, 0.5 * ph); c.fill()
        rrect(c, hx - sw / 2, hy - 15, sw, 30, 15)
        g = cairo.LinearGradient(0, hy - 15, 0, hy + 15)
        g.add_color_stop_rgba(0, 0.45, 0.42, 0.37, ph); g.add_color_stop_rgba(1, 0.70, 0.67, 0.61, ph)
        c.set_source(g); c.fill()
    # labels
    mono(c, "29 / ONION SKIN", 96, 104, 15, INK, 0.5 * pa / 0.5, "left", 3)
    fr = int(round(t * FPS))
    mono(c, f"F {fr:04d} / {int(DUR * FPS):04d}", W - 96, 104, 15, INK, 0.5 * pa / 0.5, "right", 3)

def draw_strip(c, t):
    a = eo_cubic(prog(t, 0.2, 0.9))
    x0, x1, y = 160, W - 160, 992
    k = (x1 - x0) / DUR
    c.set_line_width(1.2)
    i = 0
    while i * 0.05 <= DUR + 1e-6:
        tt = i * 0.05; x = x0 + tt * k; major = i % 10 == 0; mid = i % 5 == 0
        L = 16 if major else (10 if mid else 6)
        c.set_source_rgba(*INK, (0.62 if tt <= t else 0.2) * a)
        c.move_to(x, y); c.line_to(x, y - L); c.stroke()
        if i % 20 == 0 and tt < DUR: mono(c, f"{int(tt)}s", x, y + 22, 12, INK, 0.4 * a, "center", 1)
        i += 1
    c.set_source_rgba(*INK, 0.35 * a); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
    for kt in (T_DROP, *TC, T_REL, T_APEX, T_LAND):
        x = x0 + kt * k; on = t >= kt
        c.move_to(x, y - 30); c.line_to(x + 6, y - 24); c.line_to(x, y - 18); c.line_to(x - 6, y - 24); c.close_path()
        if on: c.set_source_rgba(*BLUE, a); c.fill()
        else: c.set_source_rgba(*BLUE, 0.5 * a); c.set_line_width(1.3); c.stroke()
    px = x0 + t * k
    c.set_source_rgba(*CORAL, a); c.set_line_width(2.6); c.move_to(px, y - 38); c.line_to(px, y + 4); c.stroke()
    c.move_to(px - 6, y - 48); c.line_to(px + 6, y - 48); c.line_to(px, y - 38); c.close_path(); c.fill()

def draw_floor(c, t, da):
    p = eio_cubic(prog(t, 0.1, 0.85))
    if p <= 0 or da <= 0: return
    x0, x1 = 120, 120 + (W - 240) * p
    # wobble-free ruled line + hatching
    c.set_source_rgba(*INK, 0.92 * da); c.set_line_width(3.2); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x0, FY); c.line_to(x1, FY); c.stroke()
    c.set_line_width(1.5); c.set_source_rgba(*INK, 0.35 * da)
    xx = x0
    while xx < x1 - 6:
        c.move_to(xx + 14, FY + 6); c.line_to(xx, FY + 26); c.stroke(); xx += 26

def path_pts(ta, tb, step=0.01):
    ts = np.arange(ta, tb + 1e-9, step); return [apos(x) for x in ts]

def draw_chart(c, t, da):
    if t < T_DROP - 0.05 or da <= 0: return
    # arc guide in pencil blue: solid behind, dashed ahead
    tb = min(t, 3.5)
    pencil(c, path_pts(T_DROP, tb), BLUE, 0.62 * da, 2.3)
    if t < 3.5:
        ahead = path_pts(tb, min(t + 0.5, 3.5))
        c.set_dash([5, 9]); pencil(c, ahead, BLUE, 0.4 * da, 1.8); c.set_dash([])
    # spacing ticks every 3 frames
    k = 0
    while True:
        tt = T_DROP + k * 0.05
        if tt > min(t, 3.5): break
        px, py = apos(tt); qx, qy = apos(tt + 0.006); ox, oy = apos(tt - 0.006)
        dx, dy = qx - ox, qy - oy; d = math.hypot(dx, dy) or 1; nx, ny = -dy / d, dx / d
        key = min(abs(tt - x) for x in (T_DROP, *TC)) < 0.026
        L = 17 if key else 10
        c.set_source_rgba(*BLUE, 0.85 * da); c.set_line_width(2.4 if key else 1.8)
        c.move_to(px - nx * L, py - ny * L); c.line_to(px + nx * L, py + ny * L); c.stroke()
        k += 1

def draw_ghosts(c, t):
    if t < T_DROP + 0.02 or t > T_LAND + 0.4: return
    step = 0.05 if t < 5.0 else 0.035
    prev = ball(t)
    for k in range(1, 6):
        tg = t - k * step
        if tg < T_DROP - 0.1: break
        st = ball(tg)
        if math.hypot(st[0] - prev[0], st[1] - prev[1]) < 2.5 and abs(st[2] - prev[2]) < 0.8 and abs(st[3] - prev[3]) < 0.03:
            continue
        draw_pose(c, st, True, 0.52 * (1 - (k - 1) / 5.5) ** 1.3)
        prev = st

def draw_shadow(c, t, da):
    if t > T_REL + 0.05 or t < 0.3 or da <= 0: return
    cx, cy, r, *_ = ball(t); h = max(0.0, (FY - R0) - cy) if t > T_DROP else 618
    rr = R0 * (1.15 - 0.45 * clamp(h / 650))
    a = 0.30 * (1 - 0.8 * clamp(h / 650)) * da * prog(t, 0.35, 0.75)
    c.save(); c.translate(cx, FY + 12); c.scale(1, 0.15)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, rr * 1.3)
    g.add_color_stop_rgba(0, *INK, a); g.add_color_stop_rgba(1, *INK, 0)
    c.set_source(g); c.new_path(); c.arc(0, 0, rr * 1.3, 0, 6.3); c.fill(); c.restore()

# ───────────────────────── wordmark ─────────────────────────
def letter_state(i, t):
    ts = LET_T0 + 0.07 * i; u = t - ts
    if u < 0: return None
    s = spr(u, 5.8, 2.0)
    return dict(dy=260 * s, rot=0.16 * s * (-1) ** i, sc=1 - 0.10 * s, a=eo_cubic(prog(u, 0, 0.09)))

def draw_letter(c, i, t, ghost=0):
    st = letter_state(i, t)
    if not st: return
    rip = 0.0
    tau = t - T_LAND - 0.045 * abs(i - 1)
    if tau > 0: rip = -9 * math.exp(-5.5 * tau) * math.sin(2 * math.pi * 3 * tau) * prog(t, T_LAND, T_LAND + 0.01)
    sy = 1.0
    if i == 1 and t >= T_LAND:
        dy = core(t)[1] - TIT_Y; sy = 1 - 0.0016 * dy
    font(c, GOTHIC, WS, True)
    ch = LETTERS[i]; e = c.text_extents(ch)
    c.save(); c.translate(LXS[i] + e.x_bearing + e.width / 2, BASE + st["dy"] + rip)
    c.rotate(st["rot"]); c.scale(st["sc"], st["sc"] * sy)
    c.translate(-(e.x_bearing + e.width / 2), 0)
    c.move_to(0, 0)
    if ghost:
        c.text_path(ch); c.set_source_rgba(*BLUE, 0.42 * ghost * st["a"]); c.set_line_width(2.2); c.stroke()
    else:
        c.set_source_rgba(*INK, st["a"]); c.show_text(ch)
    c.restore()

def draw_word(c, t):
    if t < LET_T0: return
    for i in range(6):                                   # onion-skin ghosts of the springing letters
        st = letter_state(i, t)
        if st and t - (LET_T0 + 0.07 * i) < 0.4:
            for k in range(1, 4):
                if abs(spr(t - k * 0.05 - (LET_T0 + 0.07 * i), 5.8, 2.0)) > 0.02 and letter_state(i, t - k * 0.05):
                    draw_letter(c, i, t - k * 0.05, ghost=(1 - (k - 1) / 3.2))
    for i in range(6): draw_letter(c, i, t)
    # ink tittle for the second i
    ts = LET_T0 + 0.07 * 3 + 0.12; u = t - ts
    if u > 0:
        s = 1 - spr(u, 6.2, 2.1); cx = stem_cx(3); cy = BASE - XH - 30 - TIT_R + 40 * spr(u, 6.2, 2.1) * 0
        cy = TIT_Y + 0
        rip = 0.0
        tau = t - T_LAND - 0.045 * 2
        if tau > 0: rip = -9 * math.exp(-5.5 * tau) * math.sin(2 * math.pi * 3 * tau)
        c.set_source_rgba(*INK, 1); c.new_path(); c.arc(cx, cy + rip, DOT_R * max(0, s), 0, 6.3); c.fill()

def draw_guides(c, t):
    p = eio_cubic(prog(t, 6.0, 6.7))
    if p <= 0: return
    fade = 1 - 0.45 * prog(t, 8.0, 9.0)
    ex = 140 + (W - 280) * p
    items = [(BASE, "baseline"), (BASE - XH, "x-height"), (BASE - XH - 30 - 2 * TIT_R, "dot"), (BASE + 0.2 * WS * 0.72, "descender")]
    for y, name in items:
        pencil(c, [(140, y), (ex, y)], BLUE, 0.5 * fade, 1.5)
        if p > 0.98: mono(c, name, W - 140, y - 8, 13, BLUE, 0.8 * fade, "right", 2)
    for x in (LX0 - 30, LX0 + TOTW + 30):
        pencil(c, [(x, BASE - XH - 90 * p), (x, BASE + 80 * p)], BLUE, 0.4 * fade, 1.4)

def draw_word_notes(c, t):
    for text, t0, (ax, ay), (lx, ly), al in (("overshoot", 6.2, (LXS[5] + 125, BASE - XH - 6), (LXS[5] + 125 - 62, BASE - XH - 66), "left"),
                                              ("follow-through", 6.75, (TIT_X - 52, TIT_Y - 10), (TIT_X - 130, 330), "right")):
        if t < t0: continue
        a = 1 - prog(t, 9.4, 9.9)
        pr = eo_cubic(prog(t, t0, t0 + 0.3))
        ex, ey = (lx + 60, ly + 10) if text == 'overshoot' else (lx + 6, ly + 8)
        pencil(c, [(ax, ay), (lerp(ax, ex, pr), lerp(ay, ey, pr))], BLUE, 0.7 * a, 1.8)
        n = int(clamp((t - t0 - 0.12) * CPS, 0, len(text)))
        mono(c, text, lx, ly, 21, INK, 0.85 * a, al, 1.2, n)

def draw_tagline(c, t):
    if t < 8.0: return
    reveal(c, "Principles, frame by frame.", W / 2, 880, 50, t, 8.0, INK, face=GOTHIC, bold=False,
           stagger=0.028, dur=0.6, align="center", track=2, alpha=0.88)
    p = eio_cubic(prog(t, 8.7, 9.3))
    if p > 0:
        font(c, GOTHIC, 50); w = text_w(c, "Principles, frame by frame.", 2); x0 = W / 2 - w / 2
        pencil(c, [(x0 + w * 0.0 + 6, 904), (x0 + 6 + (w - 12) * p, 902 - 3 * math.sin(p * 3))], BLUE, 0.6, 2.0)

def impact_ticks(c, t):
    tau = t - T_LAND
    if tau < 0 or tau > 0.5: return
    p = eo_cubic(prog(tau, 0, 0.3)); a = 1 - prog(tau, 0.2, 0.5)
    c.set_source_rgba(*BLUE, 0.85 * a); c.set_line_width(2.6); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(9):
        ang = -math.pi / 2 + (k - 4) * 0.36
        r1, r2 = TIT_R * 1.45 + 10 + 30 * p, TIT_R * 1.45 + 24 + 52 * p
        c.move_to(TIT_X + math.cos(ang) * r1, TIT_Y + math.sin(ang) * r1)
        c.line_to(TIT_X + math.cos(ang) * r2, TIT_Y + math.sin(ang) * r2); c.stroke()

# ───────────────────────── frame ─────────────────────────
def draw(c, t):
    da = 1 - eio_cubic(prog(t, FADE0, FADE1))
    draw_desk_static(c, t)
    draw_strip(c, t)
    draw_floor(c, t, da)
    draw_shadow(c, t, da)
    draw_chart(c, t, da)
    draw_annotations(c, t, da)
    draw_guides(c, t)
    draw_word(c, t)
    draw_word_notes(c, t)
    draw_tagline(c, t)
    draw_ghosts(c, t)
    if t >= 0.375:
        st = ball(t)
        smear(c, t, st); draw_pose(c, st)
    impact_ticks(c, t)

def render_frame(n):
    fast = 0.85 <= n / FPS <= 3.5 or 5.0 <= n / FPS <= 7.1
    K = 4 if fast else 1
    acc = None
    for k in range(K):
        t = (n + (k - (K - 1) / 2) / K * 0.6) / FPS
        s, c = new_ctx(); draw(c, max(0.0, t))
        a = arr(s); acc = a if acc is None else acc + a
    img = acc / K
    return finish(img, n, paper=0.4, grain_amt=2.4, vignette=0.13).tobytes()

# ───────────────────────── audio ─────────────────────────
def make_audio(path):
    m = sfx.Mix(DUR); rr = np.random.default_rng(7)
    nt = sfx.note
    F, DM, BB, CC = ([53, 57, 60, 64], [50, 57, 60, 65], [58, 62, 65, 69], [55, 60, 64, 67])
    # pad / harmony per bar (bar = 2 s)
    bars = [(0, F, 41), (2, DM, 38), (4, BB, 34), (5.0, CC, 36), (6.5, [53, 57, 60, 64, 67], 41), (8, [50, 57, 60, 64, 67], 38),
            (10, [53, 57, 60, 64, 67], 41)]
    ends = [2, 4, 5.0, 6.5, 8, 10, 12.0]
    for (s0, ch, bn), e0 in zip(bars, ends):
        d = (e0 - s0) + 0.5
        for x in ch:
            m.add(sfx.lp(sfx.rhodes(nt(x), d, 0.5), 2200), s0, 0.05 if s0 < 6.5 else 0.06, rr.uniform(-.4, .4), rev=0.5)
        # bass: root on 1 and the "and" of 2
        if s0 >= 4.0 or s0 == 0 or s0 == 2:
            for off, g in ((0, 0.34), (BEAT * 1.5, 0.22)):
                if s0 + off < e0 - 0.1 and not (4.5 <= s0 + off < T_REL + 0.9): m.add(sfx.bass(nt(bn), 0.5, 500), s0 + off, g)
    # intro: ball pops in
    m.add(sfx.boing(700, 260, 0.2), 0.375, 0.22); m.add(sfx.tock(2200, 0.05), 0.375, 0.3)
    m.add(sfx.bell(nt(84), 1.5), 0.375, 0.05, 0.3, rev=0.6)
    m.add(sfx.paper(0.75), 0.1, 0.08, -0.4)                                  # floor line pencil scratch
    for tt in np.arange(0.12, 0.85, 0.09): m.add(sfx.tock(3400, 0.02), tt, 0.015, rr.uniform(-.6, .6))
    # drop + bounces
    m.add(sfx.whoosh(0.6, 400, 3500), T_DROP + 0.05, 0.10, -0.2)
    notes = [72, 69, 67, 65]; gains = [0.42, 0.34, 0.26, 0.2]
    for i, tc in enumerate(TC):
        pan = -0.5 + 0.3 * i
        m.add(sfx.thud(0.3), tc, 0.55 - 0.1 * i, pan)
        m.add(sfx.tock(1700 - 150 * i, 0.05), tc, 0.45, pan)
        m.add(sfx.boing(520 - 60 * i, 200, 0.2), tc + 0.01, 0.12, pan, rev=0.2)
        m.add(sfx.marimba(nt(notes[i]), 0.9), tc, gains[i] * 0.5, pan, rev=0.4)
        m.add(sfx.bell(nt(notes[i] + 12), 1.4), tc, 0.04, pan, rev=0.7)
    # upbeat motif between bounces (marimba skips on the 16th grid)
    for tt, nn in ((1.875, 76), (2.75, 72), (3.25, 76)): m.add(sfx.marimba(nt(nn), 0.5), tt, 0.1, 0.3, rev=0.4)
    # chart annotation key-clicks (same schedule as the typed text)
    for text, t0, *_ in ANN:
        for j in range(len(text)):
            if text[j] != " ": m.add(sfx.typekey(), t0 + 0.12 + (j + 1) / CPS, 0.05, rr.uniform(-.3, .3))
        m.add(sfx.paper(0.3), t0, 0.05)
    # light tick-tock bed through bounces, then marimba ostinato
    for b in np.arange(0.0, 4.5, BEAT): m.add(sfx.hat(0.04), b + BEAT / 2, 0.05, 0.3)
    arp = {2: [72, 76, 79, 76], 4: [70, 74, 77, 74]}
    for t0 in np.arange(3.5, 4.5, BEAT / 2): m.add(sfx.marimba(nt([72, 76, 79, 76][int((t0 - 3.5) / (BEAT / 2)) % 4]), 0.4), t0, 0.07, -0.3, rev=0.4)
    # anticipation: creaking glide + accelerating ticks, then a gasp of silence
    m.add(sfx.glide(160, 300, T_REL - T_ANT - 0.08, 0.02), T_ANT, 0.12, rev=0.3)
    tt = T_ANT; gap = 0.25
    while tt < T_REL - 0.09:
        m.add(sfx.tock(2000 + 800 * (tt - T_ANT), 0.04), tt, 0.1 + 0.25 * (tt - T_ANT) / 0.6)
        tt += gap; gap = max(0.0625, gap * 0.8)
    m.mute(T_REL - 0.06, T_REL)
    # launch -> camera -> descent
    m.add(sfx.boing(900, 300, 0.25), T_REL, 0.3, rev=0.3); m.add(sfx.thud(0.3), T_REL, 0.35)
    wh = sfx.whoosh(T_APEX - T_REL + 0.1, 150, 7500); m.add(wh, T_REL - 0.05, 0.32, rev=0.3)
    m.add(sfx.glide(220, 880, T_APEX - T_REL, 0.0), T_REL, 0.05, rev=0.5)
    m.add(sfx.thud(0.45), T_APEX, 0.7); m.add(sfx.kick(0.5, 100, 38), T_APEX, 0.5)
    m.add(sfx.bell(nt(65), 2.5), T_APEX, 0.09, rev=0.8)
    dw = sfx.whoosh(T_LAND - T_APEX, 300, 5000)[::-1]; m.add(dw, T_APEX + 0.05, 0.22, 0.2, rev=0.3)
    m.add(sfx.glide(1100, 330, T_LAND - T_APEX - 0.05), T_APEX + 0.05, 0.04, rev=0.5)
    # letters springing in (pentatonic pops)
    for i, nn in enumerate((72, 76, 79, 81, 84, 88)):
        tl = LET_T0 + 0.07 * i
        m.add(sfx.boing(620 + 60 * i, 240, 0.18), tl, 0.12, -0.6 + 0.24 * i)
        m.add(sfx.marimba(nt(nn - 12 + 12), 0.6), tl, 0.13, -0.6 + 0.24 * i, rev=0.4)
        m.add(sfx.tock(1800 + 150 * i, 0.04), tl, 0.2, -0.6 + 0.24 * i)
    m.add(sfx.tock(2400, 0.05), LET_T0 + 0.07 * 3 + 0.12, 0.4, 0.2); m.add(sfx.boing(900, 400, 0.14), LET_T0 + 0.07 * 3 + 0.12, 0.15, 0.2)
    # landing as the tittle
    m.add(sfx.thud(0.4), T_LAND, 0.75); m.add(sfx.kick(0.5, 120, 42), T_LAND, 0.6)
    m.add(sfx.clap(0.4), T_LAND, 0.25, rev=0.4); m.add(sfx.boing(480, 150, 0.35), T_LAND, 0.2)
    for x in (65, 72, 76, 81, 84, 88):
        m.add(sfx.bell(nt(x), 3.5), T_LAND + 0.01 * (x - 65) / 3, 0.07, 0.0, rev=0.8)
    for k, tc in enumerate((T_LAND + 0.28, T_LAND + 0.5, T_LAND + 0.68)):                    # settling bounces
        m.add(sfx.tock(1400 + 200 * k, 0.05), tc, 0.22 - 0.06 * k)
    # groove 6.5 -> 10: soft kick, off-beat hat, clap on 2 and 4, marimba hook
    for b in np.arange(T_LAND + BEAT, 10.0, BEAT):
        k = int(round((b - T_LAND) / BEAT))
        if k % 2 == 0: m.add(sfx.lp(sfx.kick(0.4, 110, 45), 1500), b, 0.4)
        else: m.add(sfx.clap(0.3), b, 0.12, 0.2, rev=0.3)
        m.add(sfx.hat(0.05), b + BEAT / 2, 0.07, 0.35)
    hook = [79, 76, 72, 76, 79, 84, 81, 79]
    for k, b in enumerate(np.arange(T_LAND + BEAT, 10.0, BEAT / 2)):
        base = hook[k % 8] + (0 if b < 8 else (-2 if (int((b - 8) // 2) % 2 == 0) else 0))
        m.add(sfx.marimba(nt(base), 0.5), b, 0.08, (-0.5, 0.5)[k % 2], rev=0.4)
    # tagline
    m.add(sfx.whoosh(0.5, 300, 4500), 7.8, 0.10)
    for j in range(len("Principles, frame by frame.")):
        m.add(sfx.typekey(), 8.0 + j * 0.028, 0.025, rr.uniform(-.4, .4))
    m.add(sfx.bell(nt(88), 4.0), 8.0, 0.1, rev=0.8); m.add(sfx.bell(nt(84), 4.0), 8.125, 0.07, rev=0.8)
    m.add(sfx.paper(0.4), 8.7, 0.08)
    for k, x in enumerate((84, 88, 91, 96)):
        m.add(sfx.bell(nt(x), 2.5), 9.0 + 0.0625 * k, 0.05, 0.4 - 0.2 * k, rev=0.8)
    m.add(sfx.bell(nt(77), 3.0), 10.0, 0.06, rev=0.8); m.add(sfx.bell(nt(81), 3.0), 10.0, 0.04, rev=0.8)
    m.master(path, rt=2.2, wet=0.3, drive=1.3, fade=0.8)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "29_onion_skin", make_audio)
