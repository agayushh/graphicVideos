#!/usr/bin/env python3
"""35 · GOO — a microinteraction reel in liquid: toggle, tab droplet, like burst, download ring, pull-to-refresh."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, zoom

DUR, FPS = 12.0, 60
FACE = "URW Gothic"

def bgr(h): return np.array(rgb(h)[::-1], np.float32) * 255
PRIM, PINK, WHITE, SLATE = bgr("#5B5CFF"), bgr("#FF4D8D"), bgr("#F7F8FF"), bgr("#4C5096")
def rgbf(v): return tuple(float(x) / 255 for x in v[::-1])
LAV = (0.64, 0.66, 0.92)
CX, CY = 960, 520
OX, OY, RW, RH = 160, 130, 1600, 810
S = 1.18                                        # design-space scale about the centre          # goo region of interest (full-res)
HRW, HRH = RW // 2, RH // 2

# ───────────────────────── motion helpers ─────────────────────────
def sp(t, f=2.4, z=0.5):
    """damped spring step response, t seconds after the trigger"""
    if t <= 0: return 0.0
    w = 2 * math.pi * f
    if z < 1:
        wd = w * math.sqrt(1 - z * z)
        return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))
    return 1 - math.exp(-w * t) * (1 + w * t)

def trk(t, v0, keys, f=2.4, z=0.5):
    """value that springs towards each key's value as its time passes (superposed, so interruptions stay smooth)"""
    v = prev = v0
    for ti, vi in keys:
        if t > ti: v += (vi - prev) * sp(t - ti, f, z)
        prev = vi
    return v

def ramp(t, a, b):
    x = prog(t, a, b); return x * x * (3 - 2 * x)
def win(t, a, b, c, d): return ramp(t, a, b) * (1 - ramp(t, c, d))
def mixc(a, b, k): return np.array([lerp(x, y, k) for x, y in zip(a, b)], np.float32)

# ───────────────────────── goo shape primitives (full-res coordinates) ─────────────────────────
def circ(c, x, y, r): c.new_sub_path(); c.new_sub_path(); c.arc(x, y, max(r, 0.05), 0, 2 * math.pi)
def ell(c, x, y, rx, ry, rot=0.0):
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(max(rx, 0.05), max(ry, 0.05)); c.new_sub_path()
    c.new_sub_path(); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
def link(c, x0, y0, r0, x1, y1, r1, neck=0.6):
    d = math.hypot(x1 - x0, y1 - y0); n = max(2, int(d / 5))
    for i in range(n + 1):
        u = i / n; k = 1 - (1 - neck) * math.sin(math.pi * u)
        circ(c, lerp(x0, x1, u), lerp(y0, y1, u), lerp(r0, r1, u) * k)
def fillm(c): c.set_source_rgba(0, 0, 0, 1); c.fill()

def heart_path(c, x, y, s):
    c.new_path(); c.move_to(x, y + 0.95 * s)
    c.curve_to(x - 0.40 * s, y + 0.62 * s, x - 1.02 * s, y + 0.18 * s, x - 1.02 * s, y - 0.30 * s)
    c.curve_to(x - 1.02 * s, y - 0.82 * s, x - 0.34 * s, y - 1.02 * s, x, y - 0.46 * s)
    c.curve_to(x + 0.34 * s, y - 1.02 * s, x + 1.02 * s, y - 0.82 * s, x + 1.02 * s, y - 0.30 * s)
    c.curve_to(x + 1.02 * s, y + 0.18 * s, x + 0.40 * s, y + 0.62 * s, x, y + 0.95 * s); c.close_path()

# ───────────────────────── goo layer renderer ─────────────────────────
def make_mask(draw):
    s = cairo.ImageSurface(cairo.FORMAT_A8, HRW, HRH); c = cairo.Context(s)
    c.scale(0.5, 0.5); c.translate(-OX, -OY); c.translate(CX, CY); c.scale(S, S); c.translate(-CX, -CY); draw(c); s.flush()
    return np.frombuffer(s.get_data(), np.uint8).reshape(HRH, s.get_stride())[:, :HRW].astype(np.float32) / 255

def sstep(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
def shift(a, dy, dx): return np.roll(np.roll(a, int(dy), 0), int(dx), 1)
_ix = {}
def _lin(src, dst):
    if (src, dst) not in _ix:
        x = (np.arange(dst) + 0.5) * src / dst - 0.5; i0 = np.clip(np.floor(x).astype(int), 0, src - 1)
        i1 = np.clip(i0 + 1, 0, src - 1); w = np.clip(x - i0, 0, 1).astype(np.float32)
        _ix[(src, dst)] = (i0, i1, w)
    return _ix[(src, dst)]
def upto(a, h, w):
    """fast separable bilinear resize of (h0,w0[,3]) to (h,w[,3])"""
    i0, i1, wt = _lin(a.shape[0], h); wt = wt.reshape((-1,) + (1,) * (a.ndim - 1))
    a = a[i0] * (1 - wt) + a[i1] * wt
    j0, j1, wt = _lin(a.shape[1], w); wt = wt.reshape((1, -1) + (1,) * (a.ndim - 2))
    return a[:, j0] * (1 - wt) + a[:, j1] * wt
def up2(a): return upto(a, RH, RW)

def goo_layer(roi, draws, col, sigma=5.0, thr=0.46, dome=8.0, glow=0.3, cast=0.5, alpha=1.0, k=1.0):
    m = sum(make_mask(d) for d in draws) / len(draws)
    if m.max() < 0.02 or alpha <= 0.003: return
    F = gaussian_filter(m, sigma)
    ah = np.clip((F - thr + 0.06) / 0.12, 0, 1); ah = ah * ah * (3 - 2 * ah)
    a = sstep((up2(F) - thr + 0.06) / 0.12) * alpha
    # height dome -> diffuse
    Hh = gaussian_filter(ah, dome); gy, gx = np.gradient(Hh)
    diff = np.clip((0.55 * gx + 0.83 * gy) * 26, -1, 1)
    ahb = gaussian_filter(ah, 1.0)
    top = gaussian_filter(np.clip(ahb - shift(ahb, 9, 5), 0, 1), 1.6)          # glossy crescent, top-left
    bot = gaussian_filter(np.clip(ahb - shift(ahb, -14, -4), 0, 1), 2.5)       # inner shadow, bottom
    bnc = gaussian_filter(np.clip(ahb - shift(ahb, -4, 0), 0, 1), 1.5)         # bounce light on the very rim
    rim = gaussian_filter(np.clip(ahb - gaussian_filter(ahb, 7), 0, 1), 1.0)   # soft inner edge falloff
    c = col[None, None, :]
    light = np.minimum(c * 1.0 + 70, 255)
    out = c * (1 - 0.14 * k + 0.26 * k * diff[..., None])
    out = out * (1 - 0.40 * k * bot[..., None] - 0.18 * k * rim[..., None])
    out = out + (light - c) * 0.55 * bnc[..., None] * 1.2
    out = out + 255 * ((0.30 + 0.22 * k) * top[..., None])
    spec = np.clip((diff - 0.6) / 0.4, 0, 1) ** 2
    out = out + 255 * 0.22 * spec[..., None]
    # shadows / glow onto what is underneath (quarter-res for speed)
    q = ah[::2, ::2]
    gl = upto(shift(gaussian_filter(q, 9), 8, 0), RH, RW)
    ct = upto(shift(gaussian_filter(q, 3), 4, 1), RH, RW)
    sat = (col.max() - col.min()) / (col.max() + 1e-6)
    roi *= (1 - cast * 0.38 * ct[..., None] * alpha)
    roi += col[None, None, :] * (glow * (0.10 + 0.5 * sat) * gl[..., None] * alpha)
    roi *= 1 - a[..., None]
    roi += np.clip(up2(out), 0, 255) * a[..., None]

# ───────────────────────── scene geometry ─────────────────────────
TABS = [CX - 345, CX - 115, CX + 115, CX + 345]
def head_state(t):
    # morphing body
    w = trk(t, 84, [(0.64, 460), (2.3, 1040), (4.4, 520), (6.2, 600), (7.0, 208), (8.3, 224), (8.95, 128)], 2.3, 0.55)
    h = trk(t, 84, [(0.64, 230), (2.3, 180), (4.4, 190), (6.2, 156), (7.0, 208), (8.3, 224), (8.95, 128)], 2.9, 0.6)
    # little pulses (heart pop, download press)
    w += 26 * math.exp(-(t - 5.0) * 9) * math.cos(2 * math.pi * 3.2 * (t - 5.0)) * (t > 5.0)
    pr = win(t, 6.7, 6.78, 6.84, 7.0); w += 22 * pr; h -= 16 * pr
    return max(w, 20), max(h, 20)

def body_col(t):
    c = SLATE
    c = mixc(c, PRIM, ramp(t, 1.30, 1.75)); c = mixc(c, WHITE, ramp(t, 2.25, 2.7))
    c = mixc(c, PRIM, ramp(t, 6.15, 6.55)); c = mixc(c, WHITE, ramp(t, 8.32, 8.62))
    c = mixc(c, PRIM, ramp(t, 8.95, 9.25)); c = mixc(c, PINK, ramp(t, 10.3, 10.8))
    return c

def sats(c, t, T, n, bw, bh, seed, D=105, dur=0.5, rmin=15, rmax=28):
    rr = random.Random(seed)
    for i in range(n):
        a = rr.uniform(0, 2 * math.pi); d0 = rr.uniform(0, 0.09); Di = D * rr.uniform(0.6, 1.25); r = rr.uniform(rmin, rmax)
        p = prog(t, T + d0, T + d0 + dur)
        if p <= 0 or p >= 1: continue
        s = math.sin(math.pi * p) ** 0.85; ca, sa = math.cos(a), math.sin(a)
        ex = clamp(ca * bw * 0.7, -(bw / 2 - r), bw / 2 - r); ey = clamp(sa * bh * 0.7, -(bh / 2 - r), bh / 2 - r)
        x = CX + ex + ca * Di * s; y = CY + ey + sa * Di * s + 40 * s * s
        link(c, CX + ex, CY + ey, r * 0.8, x, y, r * (0.5 + 0.5 * s), neck=1 - 0.8 * s)
    c.set_source_rgba(0, 0, 0, 1); c.fill()

# wordmark layout
_s, _c = new_ctx(); WM, WYB = 170, 548
font(_c, FACE, WM, True); W_GOO, W_UI = text_w(_c, "goo"), text_w(_c, "ui"); GAP = WM * 0.30
WX0 = CX - (W_GOO + GAP + W_UI) / 2; DX, DY, DR = WX0 + W_GOO + GAP / 2, WYB - 19, 19
DXd, DYd, DRd = CX + (DX - CX) / S, CY + (DY - CY) / S, DR / S

def head_y(t):
    p = eio_cubic(prog(t, 9.15, 9.62))
    y = CY + 205 * p if t < 9.65 else CY + 205 * (1 - sp(t - 9.65, 3.0, 0.3))
    return y + (DY - CY) * 0 + trk(t, 0, [(10.32, DYd - CY)], 2.5, 0.5)
def head_x(t): return CX + trk(t, 0, [(10.32, DXd - CX)], 2.6, 0.55)

def draw_body(c, t):
    bw, bh = head_state(t)
    if t < 0.64:                                   # the falling drop
        p = prog(t, 0.14, 0.64); y = lerp(200, CY, p * p); g = eo_cubic(prog(t, 0.14, 0.34))
        ell(c, CX, y, 42 * g * (1 - 0.16 * p), 42 * g * (1 + 0.55 * p)); fillm(c); return
    if t < 8.95:
        hole = trk(t, 0, [(7.2, 84), (8.3, 0)], 3.0, 0.85) if t < 8.3 else 84 * (1 - eo_cubic(prog(t, 8.3, 8.55)))
        if hole > 1:
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            rrect(c, CX - bw / 2, CY - bh / 2, bw, bh, min(bw, bh) / 2 * 0.999); circ(c, CX, CY, hole); fillm(c)
            c.set_fill_rule(cairo.FILL_RULE_WINDING)
        else:
            rrect(c, CX - bw / 2, CY - bh / 2, bw, bh, min(bw, bh) / 2 * 0.999); fillm(c)
        for T, n, sd in ((0.64, 6, 3), (2.3, 6, 5), (4.4, 6, 8), (6.2, 6, 11), (7.0, 5, 14), (8.3, 4, 4)):
            sats(c, t, T, n, bw, bh, sd)
        return
    # ── pull to refresh / end drop ──
    rh = trk(t, 112, [(8.95, 64)], 2.6, 0.5) * (1 - 0.0)
    if t > 10.32: rh = 64 + (DRd - 64) * sp(t - 10.32, 1.7, 0.7)
    hx, hy = head_x(t), head_y(t)
    p = eio_cubic(prog(t, 9.15, 9.62)) if t < 9.65 else 1.0
    bwid = 460 * sp(t - 9.0, 2.6, 0.55) * (1 - eio_cubic(prog(t, 9.85, 10.1)))
    bh_ = 30 + (14 * math.exp(-(t - 9.65) * 8) * math.cos(2 * math.pi * 5 * (t - 9.65)) if t > 9.65 else 0)
    by = 330
    if bwid > 6: rrect(c, CX - bwid / 2, by - bh_ / 2, bwid, bh_, bh_ / 2); fillm(c)
    if 9.0 < t < 9.65 and bwid > 40:
        nk = 1 - 0.70 * p ** 2
        link(c, CX, by + 6, 24, CX, hy, rh * (1 - 0.15 * p), neck=nk); fillm(c)
    if 9.65 <= t < 10.12:                          # snapped strand retracts, bead drops
        u = eo_cubic(prog(t, 9.65, 9.95)); ty = lerp(CY + 120, by + 6, u)
        if 1 - u > 0.05: link(c, CX, by + 6, 24, CX, ty, 22 * (1 - u) + 8, neck=0.85); fillm(c)
        q = prog(t, 9.65, 10.1)
        circ(c, CX, CY + 105 + 120 * q * q, 20 * (1 - 0.45 * q)); fillm(c)
    vy = (head_y(t + 0.004) - head_y(t - 0.004)) / 0.008; vx = (head_x(t + 0.004) - head_x(t - 0.004)) / 0.008
    sp_ = math.hypot(vx, vy); st = 1 + clamp(sp_ / 2600, 0, 0.45)
    ell(c, hx, hy, rh / math.sqrt(st), rh * st, math.atan2(vy, vx) - math.pi / 2 if sp_ > 1 else 0); fillm(c)

def draw_white(c, t):
    # knob
    ks = sp(t - 0.85, 2.6, 0.55)
    if 0.85 < t < 2.9 and ks > 0.02:
        kr = 88 * ks
        hd = trk(t, -115, [(1.30, 115)], 2.0, 0.6); tl = trk(t, -115, [(1.32, 115)], 1.25, 0.9)
        pr = win(t, 1.16, 1.28, 1.5, 1.75)
        d = hd - tl
        grow = 1 + 0.5 * ramp(t, 2.25, 2.6)
        link(c, CX + tl, CY, kr * (1 - 0.28 * min(1, abs(d) / 200)), CX + hd, CY, kr, neck=0.62)
        ell(c, CX + hd, CY, kr * (1 + 0.15 * pr) * grow, kr * (1 - 0.06 * pr) * grow)
        fillm(c)
    # progress ring
    if 7.38 < t < 9.0:
        u = prog(t, 7.4, 8.25); pgs = (u * u * (3 - 2 * u)) * 0.55 + u * 0.45
        R = trk(t, 104, [(8.3, 112)], 2.3, 0.55) - 10
        if pgs > 0.004:
            c.set_line_width(20); c.set_line_cap(cairo.LINE_CAP_ROUND)
            a0 = -math.pi / 2
            if pgs >= 0.999: c.new_sub_path(); c.arc(CX, CY, R, 0, 2 * math.pi)
            else: c.new_sub_path(); c.arc(CX, CY, R, a0, a0 + 2 * math.pi * pgs)
            c.set_source_rgba(0, 0, 0, 1); c.stroke()
            ang = a0 + 2 * math.pi * pgs
            circ(c, CX + R * math.cos(ang), CY + R * math.sin(ang), 15 if pgs < 0.999 else 0.1); fillm(c)

def draw_accent(c, t):
    # tab indicator
    ks = sp(t - 2.75, 2.8, 0.5) * (1 - ramp(t, 4.4, 4.75))
    if 2.75 < t < 4.8 and ks > 0.02:
        hd = trk(t, TABS[0], [(3.2, TABS[1]), (3.65, TABS[3]), (4.05, TABS[2]), (4.4, CX)], 2.6, 0.6)
        tl = trk(t, TABS[0], [(3.23, TABS[1]), (3.68, TABS[3]), (4.08, TABS[2]), (4.43, CX)], 1.5, 0.9)
        r = 64 * ks; d = abs(hd - tl); rise = 0
        link(c, tl, CY, r * (1 - 0.3 * min(1, d / 350)), hd, CY, r, neck=0.6)
        ell(c, hd, CY, r * (1 + 0.04 * min(1, d / 100)), r * (1 - 0.02 * min(1, d / 100))); fillm(c)
    # heart + burst
    if 5.0 < t < 6.6:
        hs = trk(t, 0, [(5.0, 1)], 3.0, 0.4) * (1 - ramp(t, 6.15, 6.42))
        hx, hy = CX - 135, CY
        if hs > 0.02:
            heart_path(c, hx, hy, 60 * hs); fillm(c)
        rr = random.Random(21)
        for i in range(11):
            a = i * 2 * math.pi / 11 + rr.uniform(-0.25, 0.25); D = rr.uniform(120, 215); p = prog(t, 5.03 + rr.uniform(0, 0.06), 5.85)
            if p <= 0 or p >= 1: continue
            e = eo_expo(p); x = hx + math.cos(a) * (34 + D * e); y = hy + math.sin(a) * (34 + D * e) + 80 * p * p
            r = lerp(21, 12, p) * rr.uniform(0.85, 1.1)
            circ(c, x, y, r); fillm(c)

def layers(t, ts):
    col = body_col(t)
    sat = (col.max() - col.min()) / (col.max() + 1e-6)
    bcol_glow = 0.2 + 0.55 * sat
    acol = PRIM if t < 4.4 else PINK
    kb = 0.55 + 0.45 * min(1, sat * 2.2)
    return [([(lambda c, u=u: draw_body(c, u)) for u in ts], col, dict(glow=bcol_glow, cast=0.6, sigma=5.0, k=kb)),
            ([(lambda c, u=u: draw_white(c, u)) for u in ts], WHITE, dict(glow=0.0, cast=0.9, sigma=4.0, k=0.5, alpha=1 - ramp(t, 2.4, 2.85) * (t < 3) - ramp(t, 8.75, 8.95) * (t > 8))),
            ([(lambda c, u=u: draw_accent(c, u)) for u in ts], acol, dict(glow=0.5, cast=0.7, sigma=4.6))]

# ───────────────────────── crisp overlays ─────────────────────────
def icon(c, k, x, y, col, a=1.0):
    c.save(); c.translate(x, y); c.set_source_rgba(*col, a); c.set_line_width(5.5); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    if k == 0:       # home
        c.move_to(-26, 2); c.line_to(0, -24); c.line_to(26, 2); c.stroke()
        c.move_to(-17, -4); c.line_to(-17, 24); c.line_to(17, 24); c.line_to(17, -4); c.stroke()
    elif k == 1:     # search
        c.new_sub_path(); c.arc(-4, -4, 17, 0, 2 * math.pi); c.stroke(); c.move_to(9, 9); c.line_to(25, 25); c.stroke()
    elif k == 2:     # bell
        c.move_to(-20, 14); c.curve_to(-14, 8, -16, -22, 0, -22); c.curve_to(16, -22, 14, 8, 20, 14); c.close_path(); c.stroke()
        c.move_to(-7, 24); c.curve_to(-3, 29, 3, 29, 7, 24); c.stroke()
    else:            # profile
        c.new_sub_path(); c.arc(0, -10, 11, 0, 2 * math.pi); c.stroke()
        c.new_sub_path(); c.arc(0, 32, 24, math.pi * 1.12, math.pi * 1.88); c.stroke()
    c.restore()

def sparkle(c, x, y, s, a, col=(1, 1, 1), rot=0.0):
    if a <= 0.01 or s <= 0.5: return
    c.save(); c.translate(x, y); c.rotate(rot); c.set_source_rgba(*col, a)
    c.move_to(0, -s)
    for (px, py) in ((0.2 * s, -0.2 * s), (s, 0), (0.2 * s, 0.2 * s), (0, s), (-0.2 * s, 0.2 * s), (-s, 0), (-0.2 * s, -0.2 * s)):
        c.line_to(px, py)
    c.close_path(); c.fill(); c.restore()

def poly_partial(c, pts, k):
    L = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]; tot = sum(L); rem = tot * k
    c.move_to(*pts[0])
    for (a, b), l in zip(zip(pts, pts[1:]), L):
        if rem <= 0: break
        f = min(1, rem / l); c.line_to(lerp(a[0], b[0], f), lerp(a[1], b[1], f)); rem -= l
    c.stroke()

def overlay_frame(t):
    s, c = new_ctx(); ink = (0.09, 0.10, 0.24); wh = (1, 1, 1)
    c.save(); c.translate(CX, CY); c.scale(S, S); c.translate(-CX, -CY)
    bw, bh = head_state(t)
    # ── 1 toggle labels
    a = win(t, 0.95, 1.2, 2.2, 2.4)
    if a > 0.01:
        on = ramp(t, 1.38, 1.6)
        centred(c, "OFF", CX + 78, CY + 15, 40, FACE, wh, True, track=3, alpha=0.55 * a * (1 - on), sy=1)
        centred(c, "ON", CX - 78, CY + 15, 40, FACE, wh, True, track=3, alpha=0.9 * a * on)
    # ── 2 tab bar icons
    a = win(t, 2.55, 2.9, 4.3, 4.55)
    if a > 0.01:
        hd = trk(t, TABS[0], [(3.2, TABS[1]), (3.65, TABS[3]), (4.05, TABS[2]), (4.4, CX)], 2.6, 0.6)
        for i, x in enumerate(TABS):
            near = clamp(1 - abs(hd - x) / 90) * ramp(t, 2.9, 3.1)
            ic = lerpc((0.50, 0.53, 0.78), wh, near)
            icon(c, i, x, CY, ic, a)
        bp = sp(t - 4.0, 3.2, 0.4) if t > 4.0 else 0     # notification badge pops
        if bp > 0.02:
            c.new_sub_path(); c.arc(TABS[2] + 20, CY - 26, 11 * bp, 0, 2 * math.pi); c.set_source_rgba(*rgbf(PINK), a); c.fill()
    # ── 3 heart
    a = win(t, 4.7, 5.0, 6.0, 6.25)
    if a > 0.01:
        hx, hy = CX - 135, CY
        if t < 5.1:
            heart_path(c, hx, hy, 52); c.set_source_rgba(0.62, 0.64, 0.86, a * (1 - ramp(t, 5.0, 5.1))); c.set_line_width(7)
            c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        # count
        lk = ramp(t, 5.02, 5.2); roll = eio_cubic(prog(t, 5.04, 5.32))
        col = lerpc(ink, rgbf(PINK), lk); cx0 = CX + 100; sz = 80
        font(c, FACE, sz, True); wd = text_w(c, "1,204"); x0 = cx0 - wd / 2
        pre = "1,20"; wp = text_w(c, pre); c.save()
        c.rectangle(x0 - 20, CY - 60, wd + 40, 100); c.clip()
        c.set_source_rgba(*ink if lk < 0.5 else col, a); 
        for i_, chh in enumerate(pre):
            c.set_source_rgba(*lerpc(ink, rgbf(PINK), lk), a); c.move_to(x0 + text_w(c, pre[:i_]), CY + 28); c.show_text(chh)
        xd = x0 + wp
        c.set_source_rgba(*ink, a * (1 - roll)); c.move_to(xd, CY + 28 - 70 * roll); c.show_text("4")
        c.set_source_rgba(*rgbf(PINK), a * roll); c.move_to(xd, CY + 28 + 70 * (1 - roll)); c.show_text("5")
        c.restore()
        # ripple + sparkles
        rp = prog(t, 5.0, 5.7)
        if 0 < rp < 1:
            c.new_sub_path(); c.arc(hx, hy, lerp(50, 150, eo_expo(rp)), 0, 2 * math.pi); c.set_source_rgba(*rgbf(PINK), 0.4 * (1 - rp) * a)
            c.set_line_width(lerp(10, 1.5, rp)); c.stroke()
        rr = random.Random(7)
        for i in range(7):
            ang = rr.uniform(0, 2 * math.pi); D = rr.uniform(105, 165); d0 = rr.uniform(0.0, 0.18); q = prog(t, 5.05 + d0, 5.7 + d0)
            if 0 < q < 1:
                e = eo_expo(q); sparkle(c, hx + math.cos(ang) * D * (0.5 + 0.5 * e), hy + math.sin(ang) * D * (0.5 + 0.5 * e),
                                        rr.uniform(10, 17) * math.sin(math.pi * q), 0.95 * a, (1, 1, 1) if i % 2 else rgbf(PINK), rot=q)
    # ── 4 download
    a = win(t, 6.45, 6.7, 7.0, 7.22)
    if a > 0.01:
        font(c, FACE, 54, True); tw = text_w(c, "Download", 1); icw = 44; gap = 24
        x0 = CX - (tw + icw + gap) / 2; pr = win(t, 6.7, 6.78, 6.84, 7.0)
        c.set_source_rgba(*wh, a); font(c, FACE, 54, True)
        xx = x0 + icw + gap
        for chh in "Download":
            c.move_to(xx, CY + 19 + 3 * pr); c.show_text(chh); xx += c.text_extents(chh).x_advance + 1
    # arrow
    a = win(t, 6.45, 6.7, 6.95, 7.2)
    if a > 0.01:
        font(c, FACE, 54, True); tw = text_w(c, "Download", 1); icw = 44; gap = 24
        ax = lerp(CX - (tw + icw + gap) / 2 + icw / 2, CX, ramp(t, 6.9, 7.2))
        dip = 12 * math.sin(math.pi * clamp((t - 6.72) / 0.28)) if 6.72 < t < 7.0 else 0
        c.set_source_rgba(*wh, a); c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(ax, CY - 22 + dip); c.line_to(ax, CY + 14 + dip); c.stroke()
        c.move_to(ax - 15, CY + 1 + dip); c.line_to(ax, CY + 16 + dip); c.line_to(ax + 15, CY + 1 + dip); c.stroke()
        c.move_to(ax - 18, CY + 30); c.line_to(ax + 18, CY + 30); c.stroke()
    a = win(t, 7.3, 7.5, 8.15, 8.3)
    if a > 0.01:
        u = prog(t, 7.4, 8.25); pgs = (u * u * (3 - 2 * u)) * 0.55 + u * 0.45
        centred(c, f"{int(pgs * 100)}", CX - 8, CY + 20, 58, FACE, wh, True, alpha=a)
        font(c, FACE, 28, True); wn = text_w(c, f"{int(pgs * 100)}")
        centred(c, "%", CX - 8 + wn / 2 + 24, CY + 8, 28, FACE, wh, True, alpha=0.7 * a)
    a = prog(t, 8.45, 8.8)
    if a > 0 and t < 9.2:
        k = sp(t - 8.45, 3.0, 0.45); fade = 1 - ramp(t, 8.95, 9.1)
        c.save(); c.translate(CX, CY + 4); c.scale(0.9 + 0.1 * k, 0.9 + 0.1 * k)
        c.set_source_rgba(*rgbf(PRIM), fade); c.set_line_width(20); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        poly_partial(c, [(-44, 2), (-12, 34), (48, -32)], eo_cubic(a)); c.restore()
        rp = prog(t, 8.3, 8.9)
        if 0 < rp < 1:
            c.new_sub_path(); c.arc(CX, CY, lerp(110, 260, eo_expo(rp)), 0, 2 * math.pi); c.set_source_rgba(*wh, 0.5 * (1 - rp)); c.set_line_width(lerp(8, 1.5, rp)); c.stroke()
        rr = random.Random(9)
        for i in range(6):
            ang = i * math.pi / 3 + 0.4; q = prog(t, 8.4 + 0.02 * i, 9.0)
            if 0 < q < 1:
                sparkle(c, CX + math.cos(ang) * (150 + 80 * eo_expo(q)), CY + math.sin(ang) * (150 + 80 * eo_expo(q)),
                        rr.uniform(11, 18) * math.sin(math.pi * q), 0.95, (1, 1, 1) if i % 2 else rgbf(PINK), rot=q)
    # ── 5 spinner
    a = win(t, 9.9, 10.0, 10.25, 10.36)
    if a > 0.01:
        hx, hy = head_x(t), head_y(t); th = 2 * math.pi * 1.9 * eo_cubic(prog(t, 9.95, 10.4)) - 1.0
        c.save(); c.translate(hx, hy); c.rotate(th); c.set_source_rgba(*wh, a); c.set_line_width(8); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.new_sub_path(); c.arc(0, 0, 28, 0.3, 0.3 + 4.5); c.stroke()
        ex, ey = 28 * math.cos(4.8), 28 * math.sin(4.8)
        c.move_to(ex, ey); c.save(); c.translate(ex, ey); c.rotate(4.8 + math.pi / 2)
        c.move_to(-12, 2); c.line_to(0, -13); c.line_to(12, 2); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke(); c.restore(); c.restore()
    c.restore()
    # ── end card
    if t > 10.2:
        reveal(c, "goo", WX0, WYB, WM, t, 10.45, wh, face=FACE, bold=True, stagger=0.05, dur=0.6, align="left")
        reveal(c, "ui", WX0 + W_GOO + GAP, WYB, WM, t, 10.62, wh, face=FACE, bold=True, stagger=0.05, dur=0.6, align="left")
        reveal(c, "Interfaces that feel alive.", CX, WYB + 100, 40, t, 10.95, (0.68, 0.70, 0.93), face=FACE, bold=False,
               stagger=0.011, dur=0.5, align="center", track=2)
    # ── captions + progress
    scenes = [(0.95, 2.3, "TOGGLE"), (2.3, 4.4, "TAB BAR"), (4.4, 6.2, "LIKE"), (6.2, 8.95, "DOWNLOAD"), (8.95, 10.4, "PULL TO REFRESH")]
    acts = []
    for i, (a0, a1, nm) in enumerate(scenes):
        k = win(t, a0 + 0.05, a0 + 0.4, a1 - 0.1, a1 + 0.2) if i < 4 else win(t, a0 + 0.05, a0 + 0.4, a1 - 0.15, a1 + 0.1)
        acts.append(k)
        if k > 0.01:
            centred(c, f"0{i + 1}   {nm}", CX, 905 - 8 * (1 - k), 22, FACE, LAV, True, track=7, alpha=0.85 * k)
    vis = win(t, 0.9, 1.3, 10.1, 10.4)
    if vis > 0.01:
        widths = [12 + 34 * k for k in acts]; tot = sum(widths) + 16 * 4; x = CX - tot / 2
        for k, wdt in zip(acts, widths):
            rrect(c, x, 948, wdt, 12, 6); c.set_source_rgba(*lerpc((0.38, 0.40, 0.66), (1, 1, 1), k), vis * (0.55 + 0.45 * k)); c.fill(); x += wdt + 16
    return s

_bgc = {}
def background():
    if "b" not in _bgc:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - CX) / 1100) ** 2 + ((yy - 500) / 760) ** 2)
        k = np.clip(1 - d, 0, 1)[..., None] ** 1.6
        _bgc["b"] = (bgr("#0B0C1E") * (1 - k) + bgr("#1E2047") * k).astype(np.float32)
        _bgc["g"] = np.exp(-(((xx - CX) / 520) ** 2 + ((yy - 520) / 340) ** 2))[..., None].astype(np.float32)
    return _bgc["b"], _bgc["g"]

SUB = 5
def render_frame(n):
    t = n / FPS
    bg, gl = background()
    ts = [t + (k / (SUB - 1) - 0.5) * 0.8 / FPS for k in range(SUB)]
    roi = bg[OY:OY + RH, OX:OX + RW].copy()
    for draw, col, kw in layers(t, ts): goo_layer(roi, draw, col, **kw)
    img = bg.copy(); img[OY:OY + RH, OX:OX + RW] = roi
    e = ramp(t, 10.3, 11.0)
    if e > 0: img = img + gl * (bgr("#5B5CFF") * 0.10 * e)
    img = overlay(img, overlay_frame(t))
    return finish(img, n, grain_amt=2.4, vignette=0.2).tobytes()

# ───────────────────────── audio ─────────────────────────
SR = sfx.SR
def bubble(f0, f1, d=0.12, bright=0.2):
    t = sfx.tt(d); f = f0 * (f1 / f0) ** (np.minimum(t / d, 1) ** 0.6)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) + bright * np.sin(2 * ph)) * np.exp(-t * 5.5 / d) * np.minimum(1, t * 1500)
def squish(d=0.3, lo=200, hi=1800):
    y, u = sfx.sweep(d, lo, hi, 1.4); return sfx.bp(y, 150, 5000) * np.sin(np.pi * u) ** 1.2 * 0.8
def popfx(f=520, d=0.12):
    t = sfx.tt(d); return (np.sin(2 * np.pi * np.cumsum(f * (0.5 + 0.5 * np.exp(-t * 60))) / SR) * np.exp(-t * 38)) * np.minimum(1, t * 2000)
def sparkles(m, t0, notes, gap=0.045, g=0.05, rev=0.5):
    for i, nn in enumerate(notes): m.add(sfx.bell(sfx.note(nn), 1.4), t0 + i * gap, g * (0.85 ** i), (-1) ** i * 0.4, rev=rev)

def make_audio(path):
    m = sfx.Mix(DUR); rr = random.Random(4); BEAT = 60 / 112
    # ── score: warm chords, round bass, marimba arpeggio, tiny groove
    chords = [([53, 57, 60, 64], 41), ([57, 60, 64, 67], 45), ([50, 57, 60, 64], 38), ([55, 59, 62, 67], 43), ([48, 55, 59, 64], 36), ([53, 57, 60, 64, 69], 41)]
    for k, (ch, bs) in enumerate(chords):
        t0 = 0.05 + k * 4 * BEAT
        for i, nn in enumerate(ch): m.add(sfx.lp(sfx.rhodes(sfx.note(nn), 2.4, wow=1), 2600), t0 + i * 0.012, 0.045, (i - 1.5) * 0.25, rev=0.5)
        for off in (0, 2.5):
            m.add(sfx.bass(sfx.note(bs), 0.5, 380), t0 + off * BEAT, 0.28)
        if k < 5:
            for i, nn in enumerate(ch[1:]): m.add(sfx.lp(sfx.rhodes(sfx.note(nn), 0.5), 2200), t0 + 3.5 * BEAT + i * 0.015, 0.02, rev=0.4)
    pent = [0, 2, 4, 7, 9, 12, 9, 7]
    for i in range(int(10.2 / (BEAT / 2))):
        t0 = 0.9 + i * BEAT / 2
        if t0 > 10.4: break
        k = min(5, int(t0 / (4 * BEAT))); root = [65, 69, 62, 67, 72, 65][k]
        m.add(sfx.marimba(sfx.note(root + pent[i % 8] - (12 if root > 70 else 0)), 0.4), t0, 0.022 + 0.012 * (i % 2 == 0), math.sin(i * 0.9) * 0.5, rev=0.35)
    for i in range(int(10.4 / BEAT)):
        t0 = 1.07 + i * BEAT
        if t0 > 10.4: break
        m.add(sfx.kick(0.3, 120, 48, 30, 11, 0.1), t0, 0.16)
        m.add(sfx.hat(0.05), t0 + BEAT / 2, 0.035, 0.3)
        if i % 2 == 1: m.add(sfx.tock(1700, 0.04), t0, 0.05, -0.2, rev=0.2)
    # ── foley
    m.add(sfx.glide(1500, 600, 0.45), 0.18, 0.012, rev=0.3)
    m.add(bubble(220, 900, 0.18), 0.64, 0.30, rev=0.3); m.add(sfx.thud(0.3), 0.64, 0.25)
    for i in range(7): m.add(bubble(rr.uniform(500, 1200), rr.uniform(1500, 2800), 0.07), 0.7 + i * 0.05 + rr.uniform(0, 0.03), 0.07, rr.uniform(-.8, .8), rev=0.4)
    def gloop(t0, n=5, g=1.0):
        m.add(squish(0.45, 150, 1500), t0, 0.14 * g, rev=0.3)
        for i in range(n): m.add(bubble(rr.uniform(300, 700), rr.uniform(900, 2200), rr.uniform(0.06, 0.11)), t0 + 0.03 + i * rr.uniform(0.05, 0.08), 0.09 * g, rr.uniform(-.7, .7), rev=0.4)
    # toggle
    m.add(sfx.tock(2000, 0.04), 1.17, 0.18); m.add(squish(0.28, 250, 1600), 1.28, 0.2); m.add(bubble(300, 1100, 0.22), 1.3, 0.12)
    m.add(popfx(480), 1.5, 0.22); m.add(sfx.marimba(sfx.note(79), 0.5), 1.5, 0.12, rev=0.4); m.add(sfx.marimba(sfx.note(84), 0.5), 1.56, 0.1, 0.2, rev=0.4)
    gloop(2.3)
    # tab bar
    m.add(popfx(700), 2.75, 0.2); m.add(sfx.marimba(sfx.note(76), 0.4), 2.77, 0.1, rev=0.4)
    for t0, nn, dist in ((3.2, 81, 0.4), (3.65, 88, 1.0), (4.05, 84, 0.5)):
        m.add(squish(0.2 + 0.15 * dist, 300, 1800), t0, 0.14, rev=0.3); m.add(bubble(350, 1000, 0.15), t0 + 0.02, 0.1)
        m.add(popfx(640), t0 + 0.24, 0.18); m.add(sfx.marimba(sfx.note(nn), 0.5), t0 + 0.2, 0.13, rev=0.4)
    m.add(sfx.bell(sfx.note(96), 0.6), 4.0, 0.05, 0.4, rev=0.4)
    gloop(4.4)
    # like
    m.add(sfx.kick(0.25, 200, 60, 40, 12, 0.3), 5.0, 0.3); m.add(popfx(900, 0.1), 5.0, 0.3)
    sparkles(m, 5.03, [84, 88, 91, 96, 100], 0.04, 0.05)
    m.add(sfx.hat(0.25, 30), 5.02, 0.06, 0.3, rev=0.4)
    for i in range(9): m.add(bubble(rr.uniform(500, 1000), rr.uniform(1800, 3200), 0.06), 5.04 + i * 0.03 + rr.uniform(0, 0.02), 0.08, rr.uniform(-.8, .8), rev=0.4)
    m.add(sfx.tock(2600, 0.05), 5.1, 0.22); m.add(sfx.marimba(sfx.note(91), 0.4), 5.1, 0.1, rev=0.3); m.add(sfx.marimba(sfx.note(96), 0.6), 5.18, 0.1, 0.3, rev=0.4)
    gloop(6.2)
    # download
    m.add(sfx.tock(1500, 0.05), 6.72, 0.25); m.add(sfx.thud(0.2), 6.72, 0.12)
    gloop(7.0, 4, 1.2)
    t_ = sfx.tt(0.9); fm = 330 * (4.2 ** (t_ / 0.9) ** 1.2)
    m.add(np.sin(2 * np.pi * np.cumsum(fm) / SR) * np.minimum(1, t_ * 30) * (1 - np.exp(-(0.9 - t_) * 30)) * 0.8 * (1 + 0.25 * np.sin(2 * np.pi * 14 * t_)), 7.4, 0.045, rev=0.3)
    for i in range(17): m.add(sfx.tock(1400 + 90 * i, 0.03), 7.42 + i * 0.05, 0.05 + 0.002 * i, 0.5 * math.sin(i), rev=0.2)
    for nn, o in ((60, 0), (64, 0.012), (67, 0.024), (71, 0.036), (76, 0.05)): m.add(sfx.lp(sfx.rhodes(sfx.note(nn), 1.8), 3500), 8.3 + o, 0.10, rev=0.5)
    m.add(sfx.bass(sfx.note(36), 1.0, 400), 8.3, 0.3); m.add(sfx.kick(0.3, 130, 50, 30, 10, 0.2), 8.3, 0.2)
    sparkles(m, 8.32, [88, 91, 95, 100, 103], 0.05, 0.05)
    m.add(sfx.tock(3200, 0.05), 8.52, 0.22); m.add(sfx.marimba(sfx.note(96), 0.5), 8.55, 0.12, rev=0.4)
    gloop(8.95, 4)
    # refresh
    m.add(sfx.glide(180, 760, 0.5, 0.01), 9.15, 0.07, rev=0.3); m.add(squish(0.5, 200, 900), 9.15, 0.08)
    m.add(popfx(420, 0.14), 9.62, 0.35); m.add(sfx.boing(700, 200, 0.4), 9.65, 0.15, rev=0.3); m.add(bubble(500, 1600, 0.1), 9.75, 0.1, 0.3, rev=0.4)
    m.add(sfx.whoosh(0.5, 300, 4500), 9.9, 0.1, rev=0.3)
    m.add(squish(0.3, 300, 2000), 10.3, 0.12); m.add(bubble(300, 1300, 0.14), 10.72, 0.28, rev=0.3)
    # end card
    for i, nn in enumerate([65, 69, 72, 76, 81]): m.add(sfx.bell(sfx.note(nn), 2.4), 10.45 + i * 0.09, 0.07 * (0.9 ** i), (i - 2) * 0.25, rev=0.6)
    m.add(sfx.bell(sfx.note(89), 2.0), 10.78, 0.08, rev=0.6)
    for nn in (53, 57, 60, 64, 69): m.add(sfx.lp(sfx.rhodes(sfx.note(nn), 1.6), 2800), 10.75, 0.05, rev=0.6)
    m.master(path, rt=1.8, wet=0.28, drive=1.4, fade=0.6)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "35_goo", make_audio)
