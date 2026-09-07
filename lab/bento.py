#!/usr/bin/env python3
"""30 · BENTO — 13s layout-system film for a fictional productivity app, "Tilde". One panel splits 1 → 2 → 4 → 9 on
the beat, each cell running a live mini-UI, then the grid rearranges twice and collapses into the wordmark."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 13.0, 60
BPM = 120; BEAT = 60 / BPM

# ───────────────────────── palette ─────────────────────────
BG = rgb("#0E0F13"); LIME = rgb("#C8FF2E"); VIO = rgb("#7B61FF")
INK = rgb("#F3F4F6"); MUTE = rgb("#8D92A0"); DIM = rgb("#555A67")
PAN_T = rgb("#1D1F27"); PAN_B = rgb("#14161C"); CARD = rgb("#262932"); TRACK = rgb("#2B2E38")
PEACH = rgb("#FFB38A"); ICE = rgb("#8FD3FF")
SANS = "Nimbus Sans"

FO = cairo.FontOptions(); FO.set_hint_style(cairo.HINT_STYLE_NONE); FO.set_hint_metrics(cairo.HINT_METRICS_OFF)

# ───────────────────────── timeline (shared by picture and sound) ─────────────────────────
TK = [0.05, 1.5, 3.0, 4.5, 7.0, 9.0]          # layout transition starts (beats 0, 3, 6, 9, 14, 18)
T_COLL = 10.4; POINT = 11.0                   # collapse start / all panels arrive at the point
EV = dict(count=(0.35, 1.45), chart=(1.8, 2.9), tip=2.95, tog=[3.75, 4.0, 4.25], donut=(3.35, 4.65),
          prog1=(5.1, 1.3), cal=[5.5, 7.5, 9.5], card=[5.75, 9.9], roll=[6.0, 10.0], prog2=(7.55, 0.9), prog3=(9.55, 0.8),
          togA=[(8.25, 0), (9.75, 1)])
DEL = [{}, {"B": 0.04}, {"C": 0.06, "D": 0.12},
       {"B": 0.02, "E": 0.06, "I": 0.10, "C": 0.12, "D": 0.14, "H": 0.16, "F": 0.20, "G": 0.26},
       {"I": 0.0, "A": 0.05, "E": 0.09, "B": 0.12, "G": 0.17, "C": 0.20, "H": 0.25, "D": 0.29, "F": 0.34},
       {"A": 0.0, "B": 0.05, "H": 0.10, "I": 0.14, "E": 0.19, "G": 0.23, "C": 0.28, "D": 0.32, "F": 0.37}]
SPR = [(9.0, 0.80), (13, 0.72), (13, 0.72), (13, 0.70), (11.5, 0.68), (11.5, 0.68)]
RAD = [64, 48, 40, 28, 32, 24]
EDGE = {"B": "L", "C": "T", "D": "T", "E": "T", "I": "L", "H": "L", "F": "T", "G": "T"}
ORDER = list("ABCDEIHFG")

# ───────────────────────── grid ─────────────────────────
M, GAP = 48, 18
CW = (W - 2 * M - 11 * GAP) / 12; RH = (H - 2 * M - 5 * GAP) / 6
def R(c0, r0, c1, r1):
    return (M + c0 * (CW + GAP), M + r0 * (RH + GAP), (c1 - c0) * (CW + GAP) - GAP, (r1 - r0) * (RH + GAP) - GAP)

LAY = [
    {"A": (0, 0, 12, 6)},
    {"A": (0, 0, 4, 6), "B": (4, 0, 12, 6)},
    {"A": (0, 0, 4, 6), "B": (4, 0, 12, 3), "C": (4, 3, 8, 6), "D": (8, 3, 12, 6)},
    {"A": (0, 0, 4, 3), "B": (4, 0, 9, 3), "I": (9, 0, 12, 3), "E": (0, 3, 4, 6), "C": (4, 3, 6.5, 6),
     "H": (6.5, 3, 9, 6), "D": (9, 3, 12, 4), "F": (9, 4, 12, 5), "G": (9, 5, 12, 6)},
    {"I": (0, 0, 3, 6), "A": (3, 0, 8, 2), "B": (3, 2, 8, 5), "G": (3, 5, 8, 6), "E": (8, 0, 12, 3),
     "C": (8, 3, 10, 5), "H": (10, 3, 12, 5), "D": (8, 5, 10, 6), "F": (10, 5, 12, 6)},
    {"A": (0, 0, 5, 4), "B": (5, 0, 12, 2), "I": (5, 2, 8, 4), "C": (8, 2, 10, 4), "D": (10, 2, 12, 4),
     "E": (0, 4, 3, 6), "H": (3, 4, 8, 6), "F": (8, 4, 10, 6), "G": (10, 4, 12, 6)},
]
NS = len(LAY)

# ───────────────────────── motion helpers ─────────────────────────
def spring(tau, w=13.0, z=0.72):
    if tau <= 0: return 0.0
    wd = w * math.sqrt(1 - z * z); e = math.exp(-z * w * tau)
    return 1 - e * (math.cos(wd * tau) + z * w / wd * math.sin(wd * tau))

def track(v0, evs, t, w=14.0, z=0.78):
    """value that springs between event targets: evs = [(time, value)]"""
    prev = cur = v0; tl = 0.0
    for te, val in evs:
        if t >= te: prev, cur, tl = cur, val, t - te
        else: break
    return prev + (cur - prev) * spring(tl, w, z)

def ease_track(v0, evs, t, ease=eio_cubic):
    """value that eases between event targets: evs = [(time, value, duration)]"""
    v = v0
    for te, val, d in evs:
        if t >= te: v = v + (val - v) * ease(prog(t, te, te + d))
        else: break
    return v

def sliver(r, e):
    x, y, w, h = r
    return {"L": (x, y, 0, h), "R": (x + w, y, 0, h), "T": (x, y, w, 0), "B": (x, y + h, w, 0)}[e]

def lerp_r(a, b, k): return tuple(lerp(p, q, k) for p, q in zip(a, b))

def geom(i, t):
    """(rect, radius, birth_time) of panel i at time t, or None before it exists"""
    res = None; prev_t = prev_r = None; birth = None
    for k in range(NS):
        if i not in LAY[k]: continue
        tk = TK[k] + DEL[k].get(i, 0.0)
        if t < tk: break
        tgt = R(*LAY[k][i]); rad = RAD[k]
        if res is None:
            birth = tk
            if k == 0:
                x, y, w, h = tgt; st = (x + w * 0.05, y + h * 0.05 + 30, w * 0.9, h * 0.9); sr = RAD[0] * 1.5
            else: st = sliver(tgt, EDGE[i]); sr = rad * 0.6
        else: st, sr = prev_t, prev_r
        p = spring(t - tk, *SPR[k])
        res = (lerp_r(st, tgt, p), lerp(sr, rad, p)); prev_t, prev_r = tgt, rad
    return None if res is None else (res[0], res[1], birth)

# ───────────────────────── drawing helpers ─────────────────────────
def ctx():
    s, c = new_ctx(); c.set_font_options(FO); return s, c

def tx(c, s, x, y, size, col, bold=False, align="l", track_=0.0, a=1.0):
    font(c, SANS, size, bold)
    w = c.text_extents(s).x_advance if track_ == 0 else text_w(c, s, track_)
    x0 = x if align == "l" else (x - w / 2 if align == "c" else x - w)
    c.set_source_rgba(*col, a)
    if track_ == 0: c.move_to(x0, y); c.show_text(s); c.new_path()
    else:
        cx = x0
        for ch in s:
            c.move_to(cx, y); c.show_text(ch); cx += c.text_extents(ch).x_advance + track_
    c.new_path()
    return w

def label(c, s, x, y, col, size=16, a=1.0):
    tx(c, s.upper(), x, y, size, col, True, "l", size * 0.16, a)

def pad(w, h): return clamp(min(w, h) * 0.085, 18, 56)
def fs(w, h, k, lo, hi): return clamp(min(w, h) * k, lo, hi)

def smooth(pts, n=14):
    P = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for j in range(n):
            u = j / n
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u ** 3) for k in (0, 1)))
    out.append(tuple(pts[-1])); return out

def pill(c, x, y, w, h, col, a=1.0):
    rrect(c, x, y, w, h, h / 2); c.set_source_rgba(*col, a); c.fill()

def circle(c, x, y, r, col, a=1.0):
    c.new_path()
    c.arc(x, y, max(0.01, r), 0, 6.2832); c.set_source_rgba(*col, a); c.fill()

# ───────────────────────── widgets ─────────────────────────
BARS = [0.34, 0.5, 0.42, 0.62, 0.55, 0.78, 0.95]

CT = [0.0]
def count_val(t):
    t = CT[0]
    v = 4280 * eo_expo(prog(t, *EV["count"]))
    return int(v + max(0, t - 1.6) * 7)

def w_hero(c, w, h, t, tl):
    p = pad(w, h); ink = BG; ls = fs(w, h, 0.03, 15, 22)
    s = min(h * 0.46, w * 0.30)
    label(c, "Tasks done · this week" if w > 520 else "Tasks done", p, p + ls * 0.8, ink, ls, 0.62)
    # delta chip
    cs = fs(w, h, 0.034, 14, 30); txt = "12.4%"; font(c, SANS, cs, True)
    tw_ = text_w(c, txt); ph = cs * 2.0; pw = tw_ + cs * 2.5
    pill(c, w - p - pw, p - ph * 0.05, pw, ph, ink, 1)
    ax, ay = w - p - pw + cs * 0.95, p - ph * 0.05 + ph / 2
    c.move_to(ax - cs * 0.42, ay + cs * 0.28); c.line_to(ax, ay - cs * 0.36); c.line_to(ax + cs * 0.42, ay + cs * 0.28)
    c.set_source_rgb(*LIME); c.set_line_width(cs * 0.16); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    tx(c, txt, ax + cs * 0.75, ay + cs * 0.36, cs, LIME, True)
    # number
    by = h - p - s * 0.05
    tx(c, f"{count_val(t):,}", p - s * 0.02, by, s, ink, True, "l", -s * 0.035)
    # bars: to the right of the number when there is room, otherwise above it
    bx0 = p + s * 2.5 + 40; rw = w - p - bx0; right = clamp((rw - 150) / 150)
    if right > 0:
        y1 = h - p; y0 = p + ph + 26; n = 7; bw = rw / n
        for i, v in enumerate(BARS):
            g = eo_expo(prog(tl, 0.45 + i * 0.07, 1.25 + i * 0.07)); bh = (y1 - y0) * v * g
            rrect(c, bx0 + i * bw + bw * 0.1, y1 - bh, bw * 0.8, bh, bw * 0.28)
            c.set_source_rgba(*ink, right * (0.92 if i == n - 1 else 0.14 + 0.05 * i)); c.fill()
    if right < 1:
        top = p + ph + 24; bot = by - s * 0.78 - 20
        if bot - top > 70:
            x0, x1 = p, w - p; n = 7; bw = (x1 - x0) / n; hh = bot - top
            for i, v in enumerate(BARS):
                g = eo_expo(prog(tl, 0.45 + i * 0.07, 1.25 + i * 0.07)); bh = hh * v * g
                rrect(c, x0 + i * bw + bw * 0.14, bot - bh, bw * 0.72, bh, bw * 0.2)
                c.set_source_rgba(*ink, (1 - right) * (0.9 if i == n - 1 else 0.16 + 0.04 * i)); c.fill()

CH_DATA = [0.30, 0.44, 0.38, 0.60, 0.55, 0.76, 0.92]
CH_PREV = [0.24, 0.30, 0.42, 0.36, 0.48, 0.52, 0.58]
def w_chart(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    label(c, "Focus time", p, p + ls * 0.8, MUTE, ls)
    vs = clamp(h * 0.12, 26, 70)
    show_big = h > 250
    top = p + ls + 14
    if show_big:
        vw = tx(c, "32h 40m", p - 2, top + vs * 0.95, vs, INK, True, "l", -vs * 0.03)
        cs = max(14, vs * 0.30)
        if w > 560:
            font(c, SANS, cs, True); tw_ = text_w(c, "+18% vs last week", 0); bx = p + vw + vs * 0.35
            pill(c, bx, top + vs * 0.95 - cs * 1.6, tw_ + cs * 1.8, cs * 2.1, LIME, 0.14)
            tx(c, "+18% vs last week", bx + cs * 0.9, top + vs * 0.95 - cs * 0.28, cs, LIME, True)
        top += vs * 1.25
    x0, x1 = p + 6, w - p - 6; y0 = top + 14; y1 = h - p - 30
    for i in range(4):
        y = y0 + (y1 - y0) * i / 3
        c.set_source_rgba(1, 1, 1, 0.06); c.set_line_width(1); c.move_to(x0 - 6, y); c.line_to(x1 + 6, y); c.stroke()
    for i, d in enumerate("MTWTFSS"):
        tx(c, d, x0 + (x1 - x0) * i / 6, y1 + 30, 15, LIME if i == 6 else DIM, True, "c")
    def P(data): return [(x0 + (x1 - x0) * i / 6, y1 - (y1 - y0) * v) for i, v in enumerate(data)]
    # last week (dashed)
    sm0 = smooth(P(CH_PREV)); g0 = eo_cubic(prog(tl, 0.1, 0.8)); n0 = int(g0 * (len(sm0) - 1))
    if n0 > 1:
        c.set_dash([6, 7]); c.set_line_width(2.2); c.set_source_rgba(1, 1, 1, 0.22)
        c.move_to(*sm0[0])
        for q in sm0[1:n0 + 1]: c.line_to(*q)
        c.stroke(); c.set_dash([])
    sm = smooth(P(CH_DATA)); g = eio_cubic(prog(t, *EV["chart"])); cnt = g * (len(sm) - 1); n = int(cnt)
    if n >= 1:
        pts = sm[:n + 1]
        if n < len(sm) - 1:
            f = cnt - n; a_, b_ = sm[n], sm[n + 1]; pts = pts + [(a_[0] + (b_[0] - a_[0]) * f, a_[1] + (b_[1] - a_[1]) * f)]
        hx, hy = pts[-1]
        c.move_to(pts[0][0], y1)
        for q in pts: c.line_to(*q)
        c.line_to(hx, y1); c.close_path()
        gr = cairo.LinearGradient(0, y0, 0, y1); gr.add_color_stop_rgba(0, *LIME, 0.30); gr.add_color_stop_rgba(1, *LIME, 0.0)
        c.set_source(gr); c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        for lw, al in ((12, 0.07), (7, 0.12), (3.6, 1.0)):
            c.set_line_width(lw); c.set_source_rgba(*LIME, al); c.move_to(*pts[0])
            for q in pts[1:]: c.line_to(*q)
            c.stroke()
        pulse = 0.5 + 0.5 * math.sin(t * 5)
        circle(c, hx, hy, 14 + 4 * pulse, LIME, 0.18 + 0.1 * pulse); circle(c, hx, hy, 7.5, INK, 1); circle(c, hx, hy, 4, LIME, 1)
        # tooltip
        tp = spring(t - EV["tip"], 14, 0.65)
        if tp > 0.02 and g >= 1:
            fz = 16; tw_ = 96; th = 44; px, py = min(hx - tw_ / 2, w - p - tw_), hy - th - 24
            c.save(); c.translate(px + tw_ / 2, hy - 14); c.scale(tp, tp); c.translate(-(px + tw_ / 2), -(hy - 14))
            rrect(c, px, py, tw_, th, 12); c.set_source_rgba(*INK, 1); c.fill()
            tx(c, "Sun", px + 14, py + 18, 13, rgb("#6B707D"), True)
            tx(c, "6h 12m", px + 14, py + 37, 17, BG, True)
            c.restore()

def w_donut(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    label(c, "Weekly goal", p, p + ls * 0.8, MUTE, ls)
    top = p + ls + 8
    cx, cy = w / 2, top + (h - p - top) / 2
    Rr = min(w - 2 * p, h - p - top) / 2 * 0.98
    th = Rr * 0.17
    g = eo_cubic(prog(t, *EV["donut"])); g2 = eo_cubic(prog(t, EV["donut"][0] + 0.15, EV["donut"][1] + 0.15))
    def ring(r, wid, frac, c0, c1):
        c.set_line_width(wid); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgba(1, 1, 1, 0.07); c.arc(cx, cy, r, 0, 6.2832); c.stroke()
        a0 = -math.pi / 2; tot = 6.2832 * frac
        if tot < 0.02: return
        m = max(2, int(tot / 0.05))
        for j in range(m):
            u = j / max(1, m - 1); a1 = a0 + tot * j / m; a2 = a0 + tot * (j + 1) / m + 0.012
            c.set_source_rgb(*lerpc(c0, c1, u)); c.set_line_cap(cairo.LINE_CAP_ROUND if j in (0, m - 1) else cairo.LINE_CAP_BUTT)
            c.arc(cx, cy, r, a1, a2); c.stroke()
        ex, ey = cx + r * math.cos(a0 + tot), cy + r * math.sin(a0 + tot)
        circle(c, ex, ey, wid * 0.9, c1, 0.16)
    ring(Rr - th / 2, th, 0.78 * g, rgb("#5B43E8"), rgb("#B7A8FF"))
    if Rr > 95:
        ring(Rr - th * 1.9, th * 0.55, 0.54 * g2, rgb("#9ABF1B"), LIME)
    v = int(78 * g); s = Rr * 0.60
    wv = tx(c, f"{v}", cx - s * 0.17, cy + s * 0.30, s, INK, True, "c", -s * 0.03)
    tx(c, "%", cx - s * 0.17 + wv / 2 + 4, cy + s * 0.30, s * 0.42, MUTE, True, "l")
    if Rr > 120: tx(c, "of 40h focus", cx, cy + s * 0.30 + s * 0.42, s * 0.2, MUTE, False, "c")

TOG = [[(3.75, 1)], [(4.0, 1)], [(4.25, 1)]]
TOG[0] = [(3.75, 1)] + EV["togA"]
TOG_NAMES = [("Focus mode", "Silence alerts"), ("Do not disturb", "Until 6 pm"), ("Auto-schedule", "Plan my day")]
def w_toggles(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    rows = 3 if h >= 290 else 1
    if rows == 3:
        label(c, "Quick settings", p, p + ls * 0.8, MUTE, ls)
        top = p + ls + 16; rh = (h - p - top) / 3
    else:
        top = 0; rh = h
    for r in range(rows):
        cy = top + rh * r + rh / 2
        if r:
            c.set_source_rgba(1, 1, 1, 0.06); c.set_line_width(1); c.move_to(p, top + rh * r); c.line_to(w - p, top + rh * r); c.stroke()
        tw_ = clamp(rh * 0.9, 54, 88); th = tw_ * 0.56
        on = track(0, TOG[r], t, 15, 0.72)
        tx0 = w - p - tw_; ty = cy - th / 2
        col = lerpc(TRACK, LIME, clamp(on))
        rrect(c, tx0, ty, tw_, th, th / 2); c.set_source_rgb(*col); c.fill()
        kr = th / 2 - 4; kx = tx0 + 4 + kr + (tw_ - 8 - 2 * kr) * on
        circle(c, kx, cy + 2, kr, (0, 0, 0), 0.25); circle(c, kx, cy, kr, rgb("#FFFFFF") if on > 0.5 else rgb("#C9CCD4"), 1)
        sz = clamp(rh * 0.27, 17, 28)
        font(c, SANS, sz, True); sz = min(sz, sz * (w - 2 * p - tw_ - 14) / max(1, text_w(c, TOG_NAMES[r][0])))
        tx(c, TOG_NAMES[r][0], p, cy - sz * 0.05 + (0 if rows == 1 and h < 200 else 0), sz, INK, True)
        tx(c, TOG_NAMES[r][1] if on < 0.5 else ("Active" if r == 0 else TOG_NAMES[r][1]), p, cy + sz * 1.15, sz * 0.7, MUTE, False)
    if rows == 1 and h < 200:
        pass

DAYS_IN = 31; FIRST = 1   # December starts on a Tuesday (Mon-first grid)
def w_calendar(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    label(c, "December", p, p + ls * 0.8, MUTE, ls)
    tx(c, "2026", w - p, p + ls * 0.8, ls, DIM, True, "r", ls * 0.1)
    gy0 = p + ls + 18; wk = clamp(h * 0.07, 16, 22)
    cw_ = (w - 2 * p) / 7; ch_ = (h - p - gy0 - wk - 8) / 5
    for i, d in enumerate("MTWTFSS"): tx(c, d, p + cw_ * (i + .5), gy0 + wk, wk * 0.78, DIM, True, "c")
    gy = gy0 + wk + 8
    def cell(d):
        k = FIRST + d - 1; return p + cw_ * (k % 7 + 0.5), gy + ch_ * (k // 7 + 0.5)
    rad = min(cw_, ch_) * 0.43; fz = min(cw_, ch_) * 0.36
    # highlight
    e = EV["cal"]
    a_ = cell(11); b_ = cell(16); c_ = cell(18)
    if t >= e[0]:
        if t < e[1]: hx, hy = a_; sc = spring(t - e[0], 16, 0.6); hx2 = hx
        elif t < e[2]:
            k = spring(t - e[1], 13, 0.8); hx = lerp(a_[0], b_[0], k); hy = lerp(a_[1], b_[1], k); sc = 1; hx2 = hx
        else:
            k = spring(t - e[2], 13, 0.75); hx, hy = b_; hx2 = lerp(b_[0], c_[0], k); sc = 1
        c.save(); c.translate(hx, hy); c.scale(sc, sc)
        # glow
        rrect(c, -rad - 8, -rad - 8, hx2 - hx + 2 * rad + 16, 2 * rad + 16, rad + 8); c.set_source_rgba(*LIME, 0.12); c.fill()
        rrect(c, -rad, -rad, hx2 - hx + 2 * rad, 2 * rad, rad); c.set_source_rgb(*LIME); c.fill()
        c.restore()
    ev_days = {3: VIO, 9: ICE, 11: VIO, 17: PEACH, 22: ICE, 24: VIO, 29: PEACH}
    for d in range(1, DAYS_IN + 1):
        x, y = cell(d); sel = False
        if t >= e[0]:
            cur = 11 if t < e[1] else 16
            sel = (d == cur) or (t >= e[2] and d in (16, 17, 18))
            if t >= e[1] and t < e[1] + 0.12 and d == 11: sel = False
        if d == 8:
            c.set_source_rgba(*LIME, 0.5); c.set_line_width(1.6); c.arc(x, y, rad, 0, 6.2832); c.stroke()
        tx(c, str(d), x, y + fz * 0.36, fz, BG if sel else (INK if d != 8 else LIME), True if (sel or d == 8) else False, "c")
        if d in ev_days and not sel: circle(c, x, y + rad * 0.82, max(2, fz * 0.1), ev_days[d], 0.95)

def w_avatars(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    cols = [(VIO, (1, 1, 1), "M"), (LIME, BG, "J"), (PEACH, BG, "A"), (ICE, BG, "K"), (rgb("#C7CAD3"), BG, "+3")]
    compact = h < 230; label_only = compact and w < 340
    if compact:
        r = clamp(h * 0.22, 18, 34)
        r = min(r, (w - 2 * p) / 7.8) if label_only else min(r, (w - 2 * p - 150) / 7.8)
    else:
        r = clamp(min(w * 0.12, h * 0.2), 22, 52); r = min(r, (w - 2 * p) / 7.8)
        label(c, "Team", p, p + ls * 0.8, MUTE, ls)
    step = r * 1.45; cy = h / 2 - (0 if compact else 6)
    cx0 = (w / 2 - 2 * step) if (not compact or label_only) else p + r
    for j, (col, tc, ini) in enumerate(cols):
        s = spring(tl - 0.35 - j * 0.07, 16, 0.55)
        if s <= 0.01: continue
        x = cx0 + j * step; y = cy
        c.save(); c.translate(x, y); c.scale(s, s)
        circle(c, 0, 0, r + 4, PAN_B, 1)
        gr = cairo.LinearGradient(0, -r, 0, r); gr.add_color_stop_rgb(0, *lerpc(col, (1, 1, 1), 0.18)); gr.add_color_stop_rgb(1, *lerpc(col, (0, 0, 0), 0.15))
        c.set_source(gr); c.arc(0, 0, r, 0, 6.2832); c.fill()
        tx(c, ini, 0, r * 0.2, r * (0.62 if ini != "+3" else 0.5), tc, True, "c")
        c.restore()
    # online dot
    od = spring(tl - 0.9, 14, 0.6)
    if od > 0: circle(c, cx0 + r * 0.72, cy + r * 0.72, r * 0.2 * od, LIME, 1); c.new_path(); c.arc(cx0 + r * 0.72, cy + r * 0.72, r * 0.2 * od, 0, 6.2832); c.set_source_rgb(*PAN_B); c.set_line_width(3); c.stroke()
    ta = prog(tl, 0.9, 1.3)
    if label_only: pass
    elif compact:
        tx(c, "Design team", cx0 + 4 * step + r + 22, cy - 2, clamp(h * 0.16, 17, 24), INK, True, "l", 0, ta)
        tx(c, "5 online", cx0 + 4 * step + r + 22, cy + clamp(h * 0.16, 17, 24) * 0.95, clamp(h * 0.12, 14, 18), MUTE, False, "l", 0, ta)
    else:
        sz = clamp(r * 0.5, 18, 28); yy = cy + r + sz * 1.9
        tx(c, "Design team", w / 2, yy, sz, INK, True, "c", 0, ta); tx(c, "5 online now", w / 2, yy + sz * 1.2, sz * 0.7, MUTE, False, "c", 0, ta)

def w_progress(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    label(c, "Sprint 24", p, p + ls * 0.8, MUTE, ls)
    v = ease_track(0, [(EV["prog1"][0], 0.64, EV["prog1"][1]), (EV["prog2"][0], 0.86, EV["prog2"][1]), (EV["prog3"][0], 1.0, EV["prog3"][1])], t, eio_cubic)
    bh = clamp(h * 0.09, 10, 20); by = h - p - bh
    s = clamp(min(h * 0.36, w * 0.22), 28, 96)
    ny = min(by - 18 - (0 if h < 230 else 6), p + ls + 8 + s * 0.96) if h < 230 else by - 26
    tx(c, f"{int(round(v * 100))}", p - 2, ny, s, INK, True, "l", -s * 0.03)
    wv = text_w(c, f"{int(round(v * 100))}", -s * 0.03)
    tx(c, "%", p + wv + 4, ny, s * 0.45, MUTE, True)
    done = v >= 0.995
    sub = "Shipped" if done else "6 days left"
    if w > 330 or True:
        tx(c, sub, w - p, ny, clamp(s * 0.3, 15, 24), LIME if done else MUTE, True, "r")
    rrect(c, p, by, w - 2 * p, bh, bh / 2); c.set_source_rgb(*TRACK); c.fill()
    fw = (w - 2 * p) * v
    if fw > bh * 0.6:
        rrect(c, p, by, fw, bh, bh / 2)
        gr = cairo.LinearGradient(p, 0, p + w - 2 * p, 0); gr.add_color_stop_rgb(0, *rgb("#8FBF12")); gr.add_color_stop_rgb(1, *LIME)
        c.set_source(gr); c.fill()
        circle(c, p + fw - bh / 2, by + bh / 2, bh * 1.2, LIME, 0.12)

CARDS = [("Plan sprint", ICE, 0, 0), ("Write brief", PEACH, 0, 2), ("Review PR", VIO, 1, 0)]
def w_kanban(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22)
    cols = 3 if w > 420 else 2
    names = ["To do", "Doing", "Done"]
    cg = 12; cwid = (w - 2 * p - cg * (cols - 1)) / cols
    hy = p + ls * 0.8
    ctop = hy + 22; chh = clamp((h - ctop - p) / 3.2, 50, 92) if h > 300 else clamp((h - ctop - p) / 2.2, 44, 80)
    m1 = spring(t - EV["card"][0], 12, 0.62); m2 = spring(t - EV["card"][1], 12, 0.62)
    for ci in range(cols):
        x = p + ci * (cwid + cg)
        tx(c, names[ci].upper(), x + 4, hy, ls * 0.8, MUTE, True, "l", ls * 0.14)
        rrect(c, x, ctop - 4, cwid, h - ctop - p + 4, 14); c.set_source_rgba(1, 1, 1, 0.035); c.fill()
    def draw_card(title, tag, col, slot, lift=0.0, rot=0.0, vis=1.0):
        x = p + col * (cwid + cg) + 7; y = ctop + 6 + slot * (chh + 8); cw2 = cwid - 14
        c.save(); c.translate(x + cw2 / 2, y + chh / 2 - lift * 8); c.rotate(rot); c.translate(-cw2 / 2, -chh / 2)
        if lift > 0.02: soft_shadow(c, lambda g: rrect(c, -g / 2, -g / 2, cw2 + g, chh + g, 12 + g / 2), dy=14, blur_steps=4, spread=16, alpha=0.5 * lift)
        rrect(c, 0, 0, cw2, chh, 12); c.set_source_rgb(*lerpc(CARD, rgb("#30343F"), lift)); c.fill()
        rrect(c, 0, 0, cw2, chh, 12); c.set_source_rgba(1, 1, 1, 0.07 + 0.1 * lift); c.set_line_width(1.2); c.stroke()
        pill(c, 12, 12, min(34, cw2 * 0.25), 6, tag, 1)
        tx(c, title, 12, chh - 16, clamp(chh * 0.22, 14, 19), INK, True)
        c.restore()
    for j, (title, tag, c0, s0) in enumerate(CARDS):
        a = clamp(prog(tl, 0.35 + j * 0.1, 0.65 + j * 0.1));
        if a <= 0: continue
        slot = s0 - (m1 if (c0 == 0 and s0 > 1) else 0)
        c.push_group(); draw_card(title, tag, c0, slot + (1 - a) * 0.3); c.pop_group_to_source(); c.paint_with_alpha(a)
    # moving card
    a = clamp(prog(tl, 0.5, 0.8))
    if a > 0:
        col = min(1, m1) + (min(cols - 1, 2) - 1) * m2 if cols == 3 else min(1, m1)
        col = m1 + (m2 if cols == 3 else 0)
        slot = 1 + (m1 * 0) - m2 * 1
        slot = lerp(1, 1, m1) * (1 - min(1, m2)) + 0.0
        mv = (1 if prog(t, EV["card"][0], EV["card"][0] + 0.7) < 1 and t > EV["card"][0] else 0)
        mv2 = (1 if t > EV["card"][1] and prog(t, EV["card"][1], EV["card"][1] + 0.7) < 1 else 0)
        lift = max(math.sin(math.pi * clamp(prog(t, EV["card"][0], EV["card"][0] + 0.7))) if mv else 0,
                   math.sin(math.pi * clamp(prog(t, EV["card"][1], EV["card"][1] + 0.7))) if mv2 else 0)
        rot = 0.05 * lift * (1 if mv else -1)
        c.push_group(); draw_card("Ship v2.4", LIME, col, 1 - (0.0 if cols == 2 else m2) , lift, rot); c.pop_group_to_source(); c.paint_with_alpha(a)

def w_weather(c, w, h, t, tl):
    p = pad(w, h); ls = fs(w, h, 0.03, 15, 22); W_ = (1, 1, 1)
    circle(c, p + 5, p + ls * 0.5, 5, W_, 0.85)
    label(c, "Lisbon", p + 18, p + ls * 0.8, W_, ls, 0.85)
    ts = clamp(min(w * 0.31, h * 0.22), 34, 150); ty = p + ls + 18 + ts * 0.86
    font(c, SANS, ts, True); dw = c.text_extents("0").x_advance - ts * 0.03; colw = ts * 0.3
    mn = 41 + sum(1 for e in EV["roll"] if t >= e + 0.5)
    roll = None
    for e in EV["roll"]:
        if e <= t < e + 0.5: roll = e
    x = p - ts * 0.03
    def glyph(ch, x_, y_, a=1.0): tx(c, ch, x_, y_, ts, W_, True, "l", 0, a)
    glyph("9", x, ty); x += dw; ca = 0.55 + 0.45 * math.cos(t * math.pi) ** 2
    glyph(":", x, ty - ts * 0.03, ca); x += colw
    glyph("4", x, ty); x += dw
    if roll is not None:
        k = eio_cubic(prog(t, roll, roll + 0.45)); od = str(mn % 10); nd = str((mn + 1) % 10)
        c.save(); c.rectangle(x - 4, ty - ts * 0.95, dw + 8, ts * 1.05); c.clip()
        glyph(od, x, ty - k * ts * 0.95, 1 - k); glyph(nd, x, ty + (1 - k) * ts * 0.95, k); c.restore()
    else: glyph(str(mn % 10), x, ty)
    dsz = clamp(ts * 0.17, 15, 22)
    tx(c, "Tuesday, 8 Dec", p, ty + dsz * 1.9, dsz, W_, False, "l", 0, 0.72)
    # sun + cloud (bottom right)
    r = clamp(min(w, h) * 0.17, 22, 90); sx, sy = w - p - r * 1.05, h - p - r * 1.35
    if h > 560: r = clamp(w * 0.19, 30, 80); sx = w / 2 + r * 0.3; sy = ty + dsz * 2.4 + r * 1.9
    rot_ = t * 0.25
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(12):
        a = rot_ + i * math.pi / 6; c.set_line_width(r * 0.1); c.set_source_rgba(1, 0.86, 0.6, 0.55)
        c.move_to(sx + math.cos(a) * r * 1.3, sy + math.sin(a) * r * 1.3); c.line_to(sx + math.cos(a) * r * 1.6, sy + math.sin(a) * r * 1.6); c.stroke()
    gl = cairo.RadialGradient(sx, sy, r * 0.5, sx, sy, r * 2.4); gl.add_color_stop_rgba(0, 1, 0.75, 0.5, 0.35); gl.add_color_stop_rgba(1, 1, 0.75, 0.5, 0)
    c.set_source(gl); c.arc(sx, sy, r * 2.4, 0, 6.2832); c.fill()
    gr = cairo.LinearGradient(sx - r, sy - r, sx + r, sy + r); gr.add_color_stop_rgb(0, 1, 0.88, 0.55); gr.add_color_stop_rgb(1, 1, 0.62, 0.42)
    c.set_source(gr); c.arc(sx, sy, r, 0, 6.2832); c.fill()
    cx = sx - r * 0.6 + math.sin(t * 0.6) * r * 0.12; cy = sy + r * 0.55
    for dx, dy, rr in ((-0.5, 0.1, 0.42), (0.0, -0.18, 0.55), (0.62, 0.05, 0.42), (0.1, 0.12, 0.5)):
        circle(c, cx + dx * r, cy + dy * r, rr * r, (1, 1, 1), 0.96)
    # temp
    tsz = clamp(ts * 0.82, 30, 110)
    ty2 = h - p - tsz * 0.12 - (dsz * 1.5)
    tx(c, "21°", p - 3, ty2, tsz, W_, True, "l", -tsz * 0.03)
    tx(c, "Mostly sunny", p, h - p, dsz, W_, False, "l", 0, 0.72)
    # forecast rows when tall
    if h > 560:
        fy = sy + r * 2.3; rows = [("11 AM", "22°"), ("1 PM", "24°"), ("3 PM", "23°"), ("5 PM", "20°")]
        n = int(clamp((ty2 - tsz * 0.9 - fy) / (dsz * 2.6), 0, 4))
        for i in range(n):
            yy = fy + i * dsz * 2.6
            c.set_source_rgba(1, 1, 1, 0.14); c.set_line_width(1); c.move_to(p, yy - dsz * 1.3); c.line_to(w - p, yy - dsz * 1.3); c.stroke()
            tx(c, rows[i][0], p, yy + dsz * 0.4, dsz, W_, False, "l", 0, 0.75); tx(c, rows[i][1], w - p, yy + dsz * 0.4, dsz * 1.1, W_, True, "r")
            circle(c, w / 2, yy + dsz * 0.05, dsz * 0.42, (1, 0.85, 0.6), 0.9)

WIDGETS = {"A": w_hero, "B": w_chart, "C": w_donut, "D": w_toggles, "E": w_calendar, "F": w_avatars, "G": w_progress,
           "H": w_kanban, "I": w_weather}
KIND = {"A": "lime", "I": "vio"}

# ───────────────────────── panels ─────────────────────────
def paint_panel(c, x, y, w, h, r, kind, a, flash, q):
    if kind == "lime": c0, c1 = rgb("#D5FF55"), rgb("#BBF020")
    elif kind == "vio": c0, c1 = rgb("#8670FF"), rgb("#4B38C4")
    else: c0, c1 = PAN_T, PAN_B
    c0, c1 = lerpc(c0, LIME, q), lerpc(c1, LIME, q)
    if a > 0.99 or True:
        soft_shadow(c, lambda g: rrect(c, x - g / 2, y - g / 2, w + g, h + g, r + g / 2), dy=18, blur_steps=5, spread=30, alpha=0.5 * a)
    rrect(c, x, y, w, h, r)
    gr = cairo.LinearGradient(0, y, 0, y + h); gr.add_color_stop_rgba(0, *c0, a); gr.add_color_stop_rgba(1, *c1, a)
    c.set_source(gr); c.fill()
    c.save(); rrect(c, x, y, w, h, r); c.clip()
    rg = cairo.RadialGradient(x + w * 0.2, y - h * 0.1, 0, x + w * 0.2, y - h * 0.1, max(w, h) * 0.9)
    rg.add_color_stop_rgba(0, 1, 1, 1, 0.07 * a if kind == "dark" else 0.13 * a); rg.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(rg); c.paint(); c.restore()
    rrect(c, x + 0.6, y + 0.6, w - 1.2, h - 1.2, r)
    bg = cairo.LinearGradient(0, y, 0, y + h)
    bg.add_color_stop_rgba(0, 1, 1, 1, (0.16 if kind == "dark" else 0.34) * a); bg.add_color_stop_rgba(0.5, 1, 1, 1, 0.04 * a); bg.add_color_stop_rgba(1, 1, 1, 1, 0.05 * a)
    c.set_source(bg); c.set_line_width(1.3); c.stroke()
    if flash > 0.01:
        rrect(c, x, y, w, h, r); c.set_source_rgba(*LIME, 0.7 * flash * a); c.set_line_width(2.2); c.stroke()

def ease_in_back(x, s=1.1): return x * x * ((s + 1) * x - s)

def scene(c, t):
    # background
    c.set_source_rgb(*BG); c.paint()
    pa = 0.5 + 0.5 * math.sin(t * 0.35)
    g = cairo.RadialGradient(260 + 80 * math.sin(t * 0.3), H + 80, 0, 260, H + 80, 1100)
    g.add_color_stop_rgba(0, *LIME, 0.04); g.add_color_stop_rgba(1, *LIME, 0); c.set_source(g); c.paint()
    g = cairo.RadialGradient(W - 200, -120 + 40 * pa, 0, W - 200, -120, 1200)
    g.add_color_stop_rgba(0, *VIO, 0.14); g.add_color_stop_rgba(1, *VIO, 0); c.set_source(g); c.paint()
    cam = 1 + 0.018 * eio_cubic(prog(t, 0, T_COLL))
    c.save(); c.translate(W / 2, H / 2); c.scale(cam, cam); c.translate(-W / 2, -H / 2)
    if t < POINT:
        cx, cy = W / 2, H / 2
        items = []
        for i in ORDER:
            gm = geom(i, t)
            if gm is None: continue
            (x, y, w, h), rad, birth = gm
            q = 0.0; ca = prog(t - birth, 0.12, 0.5)
            if t > T_COLL:
                px, py = x + w / 2, y + h / 2
                d = math.hypot(px - cx, py - cy); dl = 0.05 * (1 - d / 1000)
                u = clamp((t - T_COLL - dl) / 0.56); q = ease_in_back(u)
                q = min(q, 1.0) if u >= 1 else q
                ex, ey = lerp(px, cx, q), lerp(py, cy, q)
                nw, nh = lerp(w, 28, clamp(q)), lerp(h, 28, clamp(q))
                x, y, w, h = ex - nw / 2, ey - nh / 2, nw, nh; rad = lerp(rad, 40, clamp(q))
                ca *= 1 - prog(q, 0, 0.35); q = clamp(q) ** 1.6
            items.append((i, x, y, w, h, rad, birth, ca, q))
        for i, x, y, w, h, rad, birth, ca, q in items:
            if w < 3 or h < 3: continue
            tau = t - birth
            paint_panel(c, x, y, w, h, rad, KIND.get(i, "dark"), min(1, tau / 0.08), 0.0 if q > 0 else math.exp(-tau * 5) * (tau > 0), q)
        for i, x, y, w, h, rad, birth, ca, q in items:
            if ca <= 0.01 or w < 60 or h < 60: continue
            c.save(); rrect(c, x, y, w, h, rad); c.clip(); c.translate(x, y + (1 - min(1, ca * 1.6)) * 14)
            if ca < 0.99: c.push_group()
            WIDGETS[i](c, w, h, t, t - birth)
            if ca < 0.99: c.pop_group_to_source(); c.paint_with_alpha(ca)
            c.restore()
    c.restore()

def endcard(c, t):
    if t < POINT - 0.03: return
    cy = H / 2 - 40; MS = 176; TS = 198; TRK = -7
    font(c, SANS, TS, True); tw = text_w(c, "tilde", TRK); gap = 30
    total = MS + gap + tw; left = W / 2 - total / 2
    mxf = left + MS / 2
    kk = spring(t - 11.0, 12, 0.62)
    sz = lerp(28, MS, kk); rad = lerp(14, 40, clamp(kk))
    mx = lerp(W / 2, mxf, spring(t - 11.22, 10, 0.82))
    # shock ring + glow
    u = prog(t, 11.0, 11.7)
    if 0 < u < 1:
        c.set_source_rgba(*LIME, 0.55 * (1 - u) ** 1.5); c.set_line_width(4 * (1 - u) + 1); c.arc(W / 2, H / 2 - 36 if False else cy, 20 + 340 * eo_expo(u), 0, 6.2832); c.stroke()
    gl = cairo.RadialGradient(mx, cy, 0, mx, cy, 520)
    gl.add_color_stop_rgba(0, *LIME, 0.16 * math.exp(-(t - 11.0) * 1.6) + 0.035); gl.add_color_stop_rgba(1, *LIME, 0)
    c.set_source(gl); c.paint()
    # letters emerge from behind the mark
    x = left + MS + gap; font(c, SANS, TS, True)
    for j, ch in enumerate("tilde"):
        adv = c.text_extents(ch).x_advance
        k = spring(t - (11.30 + j * 0.035), 12, 0.92)
        if k > 0:
            xs = mx - adv / 2
            c.set_source_rgba(*INK, clamp(k * 3)); c.move_to(lerp(xs, x, k), cy + TS * 0.36); c.show_text(ch)
        x += adv + TRK
    # mark
    c.save(); c.translate(mx, cy)
    soft_shadow(c, lambda g: rrect(c, -sz / 2 - g / 2, -sz / 2 - g / 2, sz + g, sz + g, rad + g / 2), dy=14, blur_steps=4, spread=24, alpha=0.5)
    rrect(c, -sz / 2, -sz / 2, sz, sz, rad)
    gr = cairo.LinearGradient(0, -sz / 2, 0, sz / 2); gr.add_color_stop_rgb(0, *rgb("#D8FF5E")); gr.add_color_stop_rgb(1, *rgb("#BCF21C"))
    c.set_source(gr); c.fill()
    ps = eo_cubic(prog(t, 11.55, 12.0))
    if ps > 0:
        n = 60; A = 0.115 * MS; wd = 0.62 * MS
        c.set_line_width(0.1 * MS); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgb(*BG)
        for j in range(int(n * ps) + 1):
            uu = j / n; px, py = (uu - 0.5) * wd, -A * math.sin(2 * math.pi * uu)
            c.line_to(px, py) if j else c.move_to(px, py)
        c.stroke()
    c.restore()
    reveal(c, "Everything, in its place.", W / 2, cy + TS * 0.36 + 128, 40, t, 11.9, (0.72, 0.74, 0.79), face=SANS, bold=False, stagger=0.016, dur=0.55, track=0.6)

def flash(c, t):
    pass

def frame_at(t, n):
    s, c = ctx(); scene(c, t)
    if t >= POINT - 0.03:
        endcard(c, t)
    else:
        # the point: panels have merged into a lime dot, glow builds
        u = prog(t, T_COLL + 0.3, POINT)
        if u > 0:
            gl = cairo.RadialGradient(W / 2, H / 2, 0, W / 2, H / 2, 260); gl.add_color_stop_rgba(0, *LIME, 0.28 * u * u); gl.add_color_stop_rgba(1, *LIME, 0)
            c.set_source(gl); c.paint()
    return arr(s)

def motion_windows():
    w = [(0.0, 0.95)]
    for k in range(1, NS): w.append((TK[k] - 0.02, TK[k] + max(DEL[k].values()) + 0.75))
    w += [(T_COLL - 0.02, POINT + 0.05), (POINT, 11.9)]
    return w
WINS = motion_windows()

def render_frame(n):
    t = n / FPS; CT[0] = t
    S = 10 if any(a <= t <= b for a, b in WINS) else 1
    if S == 1: img = frame_at(t, n)
    else:
        img = 0
        for j in range(S):
            img = img + frame_at(t + ((j + 0.5) / S - 0.5) * 0.5 / FPS, n)
        img = img / S
    img = bloom(img, threshold=232, amount=0.5, radii=(4, 16))
    return finish(img, n, grain_amt=2.4, vignette=0.2).tobytes()

# ───────────────────────── sound ─────────────────────────
def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(30)
    B = BEAT; N = sfx.note
    def pad_(f, d):
        t = sfx.tt(d); s = 0
        for dt in (-0.004, 0.0, 0.005): s = s + (2 * ((f * (1 + dt) * t) % 1) - 1)
        env = np.minimum(1, t / 0.5) * np.minimum(1, (d - t) / 0.8).clip(0, 1)
        return sfx.lp(s / 3, 1300) * env
    def pop(f=620, d=0.14):
        t = sfx.tt(d); fr = f * (1 + 1.2 * np.exp(-t * 40))
        return np.sin(2 * np.pi * np.cumsum(fr) / sfx.SR) * np.exp(-t * 28) + sfx.hp(sfx.noise(d), 4000) * np.exp(-t * 300) * 0.15
    def click(f=1900):
        return sfx.tock(f, 0.05) + sfx.tock(f * 0.55, 0.05) * 0.6
    def pluck(f, d=0.5):
        t = sfx.tt(d); return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 14)) * np.exp(-t * 9) * np.minimum(1, t * 800)
    def sub(f, d):
        t = sfx.tt(d); return np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.4) * np.minimum(1, (d - t) / 0.4).clip(0, 1)

    # progression per 2 s bar: D, Bm, G, A, D, G, then D at the wordmark
    CH = {"D": ([50, 54, 57, 61, 64], 38), "Bm": ([47, 54, 57, 61, 66], 35), "G": ([47, 50, 55, 59, 62], 43), "A": ([49, 52, 56, 59, 64], 45)}
    prog_ = [(0.0, "D"), (2.0, "Bm"), (4.0, "G"), (6.0, "A"), (8.0, "D"), (10.0, "G"), (11.0, "D")]
    for i, (t0, name) in enumerate(prog_):
        d = (prog_[i + 1][0] if i + 1 < len(prog_) else 13.0) - t0
        notes, root = CH[name]
        for nn in notes:
            m.add(pad_(N(nn + 12), d + 0.9), t0, 0.022 if t0 < 11 else 0.035, r.uniform(-0.5, 0.5), 0.5)
    # sub drone / intro shimmer
    m.add(sub(N(38), 1.7), 0.0, 0.22)
    y, u = sfx.sweep(1.45, 160, 5200, 1.6); m.add(y * u ** 1.5, 0.0, 0.18, rev=0.2)
    for j, nn in enumerate((86, 90, 93, 98)): m.add(sfx.bell(N(nn), 1.4), 0.2 + j * 0.3, 0.03, (j - 1.5) * 0.3, 0.7)
    m.add(sfx.thud(0.5), 0.05, 0.38)
    # drums
    for b in range(int(13.0 / B)):
        t0 = b * B
        if t0 < 1.5 or t0 >= 10.4 and t0 < 11.0 - 1e-6 or t0 >= 11.0 and False: continue
        if t0 >= 11.0: continue
        full = t0 >= TK[2]
        if full or b % 2 == 0:
            m.add(sfx.lp(sfx.kick(0.4, 120, 46, dec=8), 1800), t0, 0.5 if full else 0.28)
        if full and b % 2 == 1: m.add(sfx.clap(), t0, 0.17, 0.1, 0.35)
        if t0 >= 1.5:
            for h8 in (0, 1):
                tt_ = t0 + h8 * B / 2
                m.add(sfx.hat(0.04), tt_, (0.035 if h8 else 0.02) * (1.3 if full else 0.8), 0.45 if h8 else -0.3)
    for tt_ in (6.75, 6.875, 8.75, 8.875, 10.0, 10.125, 10.25):   # fills into the rearrangements
        m.add(sfx.snare(0.2, 220, 22), tt_, 0.14, 0.0, 0.3)
    # bass + comping + arpeggio
    for i, (t0, name) in enumerate(prog_):
        d = (prog_[i + 1][0] if i + 1 < len(prog_) else 13.0) - t0
        notes, root = CH[name]
        if 3.0 <= t0 < 10.4:
            for st, dur in ((0, 0.5), (3, 0.4), (5, 0.3), (6, 0.5)):
                if t0 + st * B / 2 < 10.4: m.add(sfx.bass(N(root), dur, 520), t0 + st * B / 2, 0.42)
        if 3.0 <= t0 < 10.4:
            for st in (0, 3, 6):
                for nn in notes[1:4]:
                    m.add(sfx.lp(sfx.rhodes(N(nn + 12), 0.9), 3000), t0 + st * B / 2, 0.034, r.uniform(-0.6, 0.6), 0.45)
        if 4.5 <= t0 < 10.4:
            arp = [notes[1] + 12, notes[2] + 12, notes[3] + 12, notes[4] + 12, notes[3] + 12, notes[2] + 12, notes[4] + 24, notes[3] + 12]
            for st in range(8):
                tt_ = t0 + st * B / 2
                if 4.5 <= tt_ < 10.4: m.add(pluck(N(arp[st]), 0.5), tt_, 0.05 + 0.02 * (st % 2 == 0), (st - 3.5) / 5, 0.4)
    # ── UI foley on the picture's frames ──
    c0, c1 = EV["count"]
    for j in range(18):
        u = j / 17; tt_ = c0 + (c1 - c0) * (1 - (1 - u) ** 2.2)
        m.add(sfx.marimba(N(62 + int(u * 14) * 1) * 2, 0.2), tt_, 0.05, -0.2)
        m.add(sfx.tock(2600 + 900 * u, 0.03), tt_, 0.06, -0.2)
    for k in range(1, NS):
        tk = TK[k]
        if k < 5: m.add(sfx.thud(0.4), tk, 0.34 if k > 0 else 0.4); m.add(sfx.whoosh(0.5, 300, 6500), tk - 0.12, 0.15, 0, 0.3)
        else: m.add(sfx.thud(0.4), tk, 0.3); m.add(sfx.whoosh(0.5, 300, 6500), tk - 0.12, 0.15, 0, 0.3)
        for pid, dl in DEL[k].items():
            if dl > 0.0 or k < 4:
                if pid in ("A", "B") and k <= 2: continue
                m.add(pop(520 + 90 * (ord(pid) % 7), 0.12), tk + dl + 0.02, 0.1, (ord(pid) % 5 - 2) / 3, 0.25)
    # chart draw
    t0, t1 = EV["chart"]; m.add(sfx.glide(520, 1750, t1 - t0) * 0.5, t0, 0.07, 0.2, 0.4)
    for j in range(7): m.add(sfx.tock(2400 + 140 * j, 0.03), t0 + (t1 - t0) * j / 6, 0.05, 0.2)
    m.add(sfx.bell(N(93), 1.2), EV["tip"], 0.07, 0.3, 0.6); m.add(pop(900, 0.14), EV["tip"], 0.12)
    # toggles
    for tt_ in EV["tog"]: m.add(click(), tt_, 0.28, 0.5); m.add(pop(480, 0.1), tt_ + 0.03, 0.12, 0.5)
    for tt_, v in EV["togA"]: m.add(click(1500 if v else 1100), tt_, 0.28, 0.4)
    # donut
    t0, t1 = EV["donut"]; y, u = sfx.sweep(t1 - t0, 300, 3500, 1.3); m.add(y * u ** 2 * 0.5, t0, 0.14, -0.2, 0.3)
    m.add(sfx.bell(N(86), 1.5), t1 - 0.05, 0.08, -0.3, 0.6); m.add(sfx.marimba(N(81), 0.4), t1 - 0.05, 0.1, -0.3)
    # avatars
    for j in range(5): m.add(pop(560 + 110 * j, 0.1), 4.7 + 0.35 + j * 0.07, 0.11, -0.3 + j * 0.15, 0.3)
    # progress
    for (t0, d) in (EV["prog1"], EV["prog2"], EV["prog3"]):
        m.add(sfx.glide(380, 1400, d) * 0.4, t0, 0.06, 0.5, 0.3)
    m.add(sfx.bell(N(88), 1.4), EV["prog3"][0] + EV["prog3"][1], 0.06, 0.5, 0.6)
    # calendar
    for j, tt_ in enumerate(EV["cal"]): m.add(sfx.marimba(N((81, 84, 88)[j]), 0.5), tt_, 0.14, 0.2); m.add(sfx.tock(2200, 0.03), tt_, 0.07)
    # kanban
    for tt_ in EV["card"]:
        m.add(sfx.paper(0.22), tt_, 0.12, 0.0, 0.2); m.add(sfx.tock(1300, 0.05), tt_ + 0.34, 0.2, 0.0)
    # weather roll
    for tt_ in EV["roll"]: m.add(sfx.tock(1700, 0.04), tt_, 0.12, 0.6); m.add(sfx.tock(2300, 0.04), tt_ + 0.4, 0.07, 0.6)
    # collapse + wordmark
    y, u = sfx.sweep(POINT - T_COLL + 0.1, 120, 7000, 1.2); m.add(y * u ** 1.6, T_COLL - 0.05, 0.3, 0, 0.2)
    m.mute(POINT - 0.045, POINT)
    m.add(sfx.thud(0.7), POINT, 0.7); m.add(sfx.lp(sfx.kick(0.8, 90, 36, dec=5), 400), POINT, 0.6)
    m.add(sfx.bell(N(86), 3.0), POINT, 0.12, 0, 0.8); m.add(sfx.bell(N(74), 3.0), POINT, 0.1, 0, 0.8)
    m.add(sfx.whoosh(0.6, 400, 4500), 11.12, 0.16, 0, 0.3)
    for j, nn in enumerate((81, 85, 88, 93)): m.add(sfx.marimba(N(nn), 0.6), 11.55 + j * 0.1, 0.1, -0.4 + j * 0.27, 0.4)
    m.add(sfx.bell(N(93), 2.5), 11.9, 0.08, 0.2, 0.8)
    for j in range(25): m.add(sfx.tock(3000 + (j % 5) * 120, 0.02), 11.9 + j * 0.016, 0.025, 0.0)
    m.master(path, rt=2.0, wet=0.26, drive=1.35, fade=0.6)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "30_bento", make_audio)
