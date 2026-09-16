#!/usr/bin/env python3
"""36 · RIBBON — a type-printed ribbon loops and twists through 3D space, then unwinds into a flat band and a FLOW STATE poster."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 12.0, 60
FACE = "Nimbus Sans"
BG, RED, INK, PAPER = rgb("#EFEBE3"), rgb("#FF3B1F"), rgb("#111111"), rgb("#F4F1EA")
BGB = np.array([BG[2], BG[1], BG[0]]) * 255          # BGR 0-255 for numpy
FOCAL = 1500.0
CX, CY = W / 2, H / 2
GROUND = -5.9

def smooth(x): x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10)

# ───────────────────────── curve + frames ─────────────────────────
def build_curve(M=420, NREP=3):
    th = np.linspace(0, 2 * np.pi, 6001)
    sc = 3.25
    P = np.stack([np.sin(th) + 2 * np.sin(2 * th), -1.25 * np.sin(3 * th) * 1.0, np.cos(th) - 2 * np.cos(2 * th)], 1) * sc
    P[:, 1] *= 1.0
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)]); L = cum[-1]
    s = np.linspace(0, L, M + 1)
    Q = np.stack([np.interp(s, cum, P[:, k]) for k in range(3)], 1)
    T = np.roll(Q[:-1], -1, 0) - np.roll(Q[:-1], 1, 0); T /= np.linalg.norm(T, axis=1)[:, None]
    T = np.vstack([T, T[:1]])
    v = np.cross(T[0], [0, 1, 0]); v /= np.linalg.norm(v)
    V = [v]
    for i in range(1, M + 1):
        v = V[-1] - np.dot(V[-1], T[i]) * T[i]; v /= np.linalg.norm(v); V.append(v)
    V = np.array(V)
    h = np.arctan2(np.dot(T[0], np.cross(V[0], V[-1])), np.dot(V[0], V[-1]))
    k = 3
    phi = (2 * np.pi * k - h) * s / L + 1.1 * np.sin(2 * np.pi * 3 * s / L + 0.6) - 1.1 * np.sin(0.6)
    Bv = V * np.cos(phi)[:, None] + np.cross(T, V) * np.sin(phi)[:, None]
    return s, Q, T, Bv, L

S_, P_, T_, B_, LEN = build_curve()
M = len(S_) - 1
NREP = 5

# ───────────────────────── type textures ─────────────────────────
WORDS = [("SHAPE", False), ("SHIFT", True), ("FLOW", False)]
def make_tex(TH, bg, fg):
    s0 = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8); c0 = cairo.Context(s0)
    em = TH * 0.80; gap = TH * 0.30; track = -0.01 * em
    font(c0, FACE, em, True); items = []; x = gap * 0.5
    for wd, it in WORDS:
        font(c0, FACE, em, True, it); w = text_w(c0, wd, track); items.append((wd, it, x, w)); x += w + gap
    PW = int(round(x - gap * 0.5 + gap * 0.5 + gap * 0.0)); PW = int(x)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW, TH); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    c.set_source_rgb(*bg); c.paint(); c.set_source_rgb(*fg)
    for wd, it, xx, w in items:
        font(c, FACE, em, True, it); cx = xx
        for ch in wd:
            c.move_to(cx, TH * 0.5 + em * 0.36); c.show_text(ch); cx += c.text_extents(ch).x_advance + track
        c.arc(xx + w + gap * 0.5, TH * 0.5, TH * 0.045, 0, 2 * math.pi); c.fill()
    c.rectangle(0, TH * 0.065, PW, TH * 0.014); c.fill(); c.rectangle(0, TH * 0.921, PW, TH * 0.014); c.fill()
    s3 = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW * 3, TH); c3 = cairo.Context(s3)
    for q in range(3):
        c3.set_source_surface(s, q * PW, 0); c3.paint()
    return s3, PW

TH0 = 448
_tx = {}
def textures():
    if not _tx:
        for lv in range(6):
            TH = TH0 >> lv
            for side, (bg, fg) in enumerate(((RED, INK), (INK, PAPER))):
                s, PW = make_tex(TH, bg, fg)
                p = cairo.SurfacePattern(s); p.set_extend(cairo.EXTEND_NONE); p.set_filter(cairo.FILTER_GOOD)
                _tx[(lv, side)] = (p, s, PW, TH)
    return _tx

def ribbon_width():
    _, _, PW, TH = textures()[(0, 0)]
    return (LEN / NREP) * TH / PW
RW = ribbon_width()

# ───────────────────────── scroll / timeline ─────────────────────────
_ts = np.linspace(0, DUR + 1, 4000)
_sp = 3.4 - 2.7 * np.array([smooth((t - 7.4) / 2.4) for t in _ts]) + 5.0 * np.array([smooth((t - 3.0) / 1.5) * (1 - smooth((t - 6.5) / 2.0)) for t in _ts])
_sc = np.concatenate([[0], np.cumsum((_sp[1:] + _sp[:-1]) / 2 * np.diff(_ts))])
def scroll(t): return float(np.interp(t, _ts, _sc))

S_FOCUS = 58.0                                    # ribbon parameter that ends up centred in the final band
def cam_s(t):
    u = prog(t, 3.0, 8.0); return 12.0 + (S_FOCUS - 12.0) * (0.3 * u + 0.7 * eio_cubic(u))

def interp_loop(s):
    s = s % LEN
    p = np.array([np.interp(s, S_, P_[:, k]) for k in range(3)])
    b = np.array([np.interp(s, S_, B_[:, k]) for k in range(3)])
    t = np.array([np.interp(s, S_, T_[:, k]) for k in range(3)])
    return p, t / np.linalg.norm(t), b

def unit(v): return v / (np.linalg.norm(v) + 1e-9)

def camera(t):
    # shot A: wide orbit
    yaw = -0.55 + 0.20 * t; el = 0.36 - 0.02 * t; r = 25.0 - 0.8 * t
    A = np.array([r * math.sin(yaw) * math.cos(el), r * math.sin(el) + 1.0, r * math.cos(yaw) * math.cos(el)])
    At = np.array([0.0, 0.0, 0.0])
    # shot B: ride the ribbon
    sc = cam_s(t)
    p, tg, b = interp_loop(sc - 10.0)
    nn = np.cross(tg, b)
    B = p + nn * 6.8 + b * 1.2
    pt, _, _ = interp_loop(sc + 11.0)
    Bt = pt
    Bup = unit(0.55 * b + 0.45 * np.array([0, 1.0, 0]))
    w1 = smooth(prog(t, 2.6, 4.4))
    pos = A + (B - A) * w1; tgt = At + (Bt - At) * w1
    up = unit(np.array([0, 1.0, 0]) * (1 - w1) + Bup * w1)
    w2 = smooth(prog(t, 7.4, 9.5))
    D = FOCAL * RW / 172.0
    C = np.array([0.0, 0.0, D])
    pos = pos + (C - pos) * w2; tgt = tgt * (1 - w2); up = unit(up * (1 - w2) + np.array([0, 1.0, 0]) * w2)
    return pos, tgt, up

def cam_basis(pos, tgt, up):
    f = unit(tgt - pos); r = unit(np.cross(f, up)); u = np.cross(r, f); return f, r, u

def project(pts, pos, basis):
    f, r, u = basis; d = pts - pos
    zc = d @ f; xc = d @ r; yc = d @ u
    zs = np.maximum(zc, 1e-3)
    return CX + FOCAL * xc / zs, CY - FOCAL * yc / zs, zc

# ───────────────────────── ribbon geometry (loop -> flat) ─────────────────────────
ROWS = 3
FAILS = [0]
def slerp_dir(a, b, k, T):
    dot = np.clip((a * b).sum(1), -1, 1); om = np.arccos(dot)
    # antipodal fallback: rotate towards b around T
    sinom = np.sin(om)
    ok = sinom > 1e-3
    out = np.where(ok[:, None], (np.sin((1 - k) * om) / np.where(ok, sinom, 1))[:, None] * a + (np.sin(k * om) / np.where(ok, sinom, 1))[:, None] * b,
                   np.cos(k * np.pi)[:, None] * a + np.sin(k * np.pi)[:, None] * np.cross(T, a))
    return out

def geometry(t):
    U = smooth(prog(t, 7.2, 9.6))
    s = S_
    d = ((s - S_FOCUS + LEN / 2) % LEN) - LEN / 2
    k = np.vectorize(smooth)(np.clip((U * 1.7 - np.abs(d) / (LEN / 2)) / 0.65, 0, 1))
    flat = np.stack([d, np.zeros_like(d), np.zeros_like(d)], 1)
    Pm = P_ + (flat - P_) * k[:, None]
    Tm = np.zeros_like(Pm); Tm[1:-1] = Pm[2:] - Pm[:-2]; Tm[0] = Pm[1] - Pm[0]; Tm[-1] = Pm[-1] - Pm[-2]
    Tm /= np.linalg.norm(Tm, axis=1)[:, None] + 1e-9
    up = np.tile([0.0, 1.0, 0.0], (len(s), 1))
    Bm = slerp_dir(B_, up, k, Tm) if U > 0 else B_.copy()
    Bm = Bm - (Bm * Tm).sum(1)[:, None] * Tm; Bm /= np.linalg.norm(Bm, axis=1)[:, None] + 1e-9
    return Pm, Tm, Bm, U, d

LIGHT = unit(np.array([0.45, 0.85, 0.35]))

def draw_ribbon(surf, t, pos, basis):
    c = cairo.Context(surf); c.set_antialias(cairo.ANTIALIAS_BEST)
    Pm, Tm, Bm, U, dd = geometry(t)
    Nn = np.cross(Tm, Bm)
    g = eo_expo(prog(t, 0.05, 2.1)) * LEN
    rr = np.arange(ROWS + 1) / ROWS
    off = (RW / 2 - rr * RW)                                   # row offsets (top -> bottom)
    pts = Pm[:, None, :] + Bm[:, None, :] * off[None, :, None]  # (M+1, R+1, 3)
    sx, sy, zc = project(pts.reshape(-1, 3), pos, basis)
    sx = sx.reshape(M + 1, ROWS + 1); sy = sy.reshape(M + 1, ROWS + 1); zc = zc.reshape(M + 1, ROWS + 1)
    # per-segment shading
    cen = Pm - pos; dist = np.linalg.norm(cen, axis=1)
    toc = unit_rows(-cen)
    facing = (Nn * toc).sum(1)
    lam = np.abs((Nn * LIGHT).sum(1))
    amt = 1 - U
    fog = np.clip((dist - 14) / 34, 0, 1) ** 1.2 * 0.62 * (1 - 0.8 * U)
    scr = scroll(t) / (LEN / NREP)                          # period units
    sw = np.hypot(sx[:, 0] - sx[:, -1], sy[:, 0] - sy[:, -1])
    tex = textures()
    # cell list
    i = np.arange(M)
    ok = (zc[i].min(1) > 1.0) & (zc[i + 1].min(1) > 1.0) & (S_[i] <= g)
    xs = np.stack([sx[i], sx[i + 1]]); ys = np.stack([sy[i], sy[i + 1]])
    ok &= (xs.max((0, 2)) > -80) & (xs.min((0, 2)) < W + 80) & (ys.max((0, 2)) > -80) & (ys.min((0, 2)) < H + 80)
    ok &= np.linalg.norm(Pm[i + 1] - Pm[i], axis=1) < 1.2
    ok &= (np.abs(xs).max((0, 2)) < 12000) & (np.abs(ys).max((0, 2)) < 12000)
    idx = np.nonzero(ok)[0]
    if len(idx) == 0: return
    depth = zc[idx].mean(1) + zc[idx + 1].mean(1)
    order = idx[np.argsort(-depth)]
    pu = S_ / (LEN / NREP) - scr                            # texture period coordinate
    for ci in order:
        front = facing[ci] > 0
        side = 0 if front else 1
        lv = int(np.clip(np.floor(np.log2(TH0 / max(sw[ci], 1.0))), 0, 5))
        pat, _, PW, TH = tex[(lv, side)]
        uu0, uu1 = pu[ci] * PW, pu[ci + 1] * PW
        if not front: uu0, uu1 = -uu0, -uu1
        sh_ = (math.floor(uu0 / PW) - 1) * PW; uu0 -= sh_; uu1 -= sh_
        # shade overlay
        if front: a1, c1 = (1 - lam[ci]) * 0.30 * amt, (0.0, 0.0, 0.0)
        else: a1, c1 = lam[ci] * 0.07 * amt, (1.0, 1.0, 1.0)
        f = fog[ci]
        a = 1 - (1 - a1) * (1 - f)
        if a > 0.004:
            col = [(c1[q] * a1 * (1 - f) + BG[q] * f) / a for q in range(3)]
        for r in range(ROWS):
            v0, v1 = r / ROWS * TH, (r + 1) / ROWS * TH
            p00 = (sx[ci, r], sy[ci, r]); p10 = (sx[ci + 1, r], sy[ci + 1, r])
            p11 = (sx[ci + 1, r + 1], sy[ci + 1, r + 1]); p01 = (sx[ci, r + 1], sy[ci, r + 1])
            for (A, B, C, ta, tb, tc) in (((p00, p10, p11, (uu0, v0), (uu1, v0), (uu1, v1))), ((p00, p11, p01, (uu0, v0), (uu1, v1), (uu0, v1)))):
                du1, dv1 = tb[0] - ta[0], tb[1] - ta[1]; du2, dv2 = tc[0] - ta[0], tc[1] - ta[1]
                det = du1 * dv2 - du2 * dv1
                if abs(det) < 1e-9: continue
                s1x, s1y = B[0] - A[0], B[1] - A[1]; s2x, s2y = C[0] - A[0], C[1] - A[1]
                xx = (s1x * dv2 - s2x * dv1) / det; xy = (-s1x * du2 + s2x * du1) / det
                yx = (s1y * dv2 - s2y * dv1) / det; yy = (-s1y * du2 + s2y * du1) / det
                x0 = A[0] - xx * ta[0] - xy * ta[1]; y0 = A[1] - yx * ta[0] - yy * ta[1]
                dd_ = xx * yy - xy * yx
                if not (abs(dd_) > 1e-10 and math.isfinite(dd_) and math.isfinite(x0) and math.isfinite(y0)): continue
                m = cairo.Matrix(yy / dd_, -yx / dd_, -xy / dd_, xx / dd_, 0, 0)
                ix0 = -(m.xx * x0 + m.xy * y0); iy0 = -(m.yx * x0 + m.yy * y0)
                big = max(abs(m.xx), abs(m.yx), abs(m.xy), abs(m.yy)) > 12
                pat.set_filter(cairo.FILTER_BILINEAR if max(abs(m.xx), abs(m.yx), abs(m.xy), abs(m.yy)) > 5 else cairo.FILTER_GOOD)
                if not big: pat.set_matrix(cairo.Matrix(m.xx, m.yx, m.xy, m.yy, ix0, iy0))
                gx = (A[0] + B[0] + C[0]) / 3; gy = (A[1] + B[1] + C[1]) / 3
                if big: c.set_source_rgb(*(RED if front else INK))
                else: c.set_source(pat)
                first = True
                for Q in (A, B, C):
                    dx, dy = Q[0] - gx, Q[1] - gy; l = max(math.hypot(dx, dy), 1.5); e = 1 + 0.7 / l
                    px, py = gx + dx * e, gy + dy * e
                    if first: c.move_to(px, py); first = False
                    else: c.line_to(px, py)
                c.close_path()
                try:
                    if a > 0.004:
                        c.fill_preserve(); c.set_source_rgba(col[0], col[1], col[2], a); c.fill()
                    else:
                        c.fill()
                except cairo.Error:
                    FAILS[0] += 1; c = cairo.Context(surf); c.set_antialias(cairo.ANTIALIAS_BEST)

def unit_rows(v): return v / (np.linalg.norm(v, axis=1)[:, None] + 1e-9)

def shadow_layer(t, pos, basis, U):
    if U > 0.97: return None
    Pm, Tm, Bm, _, _ = geometry(t)
    s, c = new_ctx()
    g = eo_expo(prog(t, 0.05, 2.1)) * LEN
    lx, lz = 0.35, 0.22
    off = np.array([RW / 2, -RW / 2])
    for i in range(M):
        if S_[i] > g: break
        q = []
        for (a, b) in ((i, 1), (i + 1, 1), (i + 1, -1), (i, -1)):
            p = Pm[a] + Bm[a] * (RW / 2) * b
            hgt = p[1] - GROUND
            q.append(np.array([p[0] + lx * hgt, GROUND, p[2] + lz * hgt]))
        sx, sy, zc = project(np.array(q), pos, basis)
        if zc.min() < 0.5: continue
        c.move_to(sx[0], sy[0])
        for k in (1, 2, 3): c.line_to(sx[k], sy[k])
        c.close_path(); c.set_source_rgba(0, 0, 0, 1); c.fill()
    a = arr(s)[:, :, 0] / 255.0
    from scipy.ndimage import gaussian_filter
    sm = a.reshape(H // 4, 4, W // 4, 4).mean((1, 3))
    sm = gaussian_filter(sm, 7) * 0.8 + gaussian_filter(sm, 2) * 0.35
    big = np.repeat(np.repeat(sm, 4, 0), 4, 1)
    return np.clip(big, 0, 1)

# ───────────────────────── captions + poster ─────────────────────────
def labels(c, t):
    items = [("01", "SHAPE", 0.7, 3.0), ("02", "SHIFT", 3.3, 5.9), ("03", "FLOW", 6.1, 8.1)]
    for no, wd, a, b in items:
        if a - 0.1 < t < b + 0.6:
            reveal(c, no, 96, 106, 22, t, a, RED, face=FACE, bold=True, stagger=0.02, dur=0.5, align="left", track=3, t_out=b)
            reveal(c, wd, 150, 106, 22, t, a + 0.06, INK, face=FACE, bold=True, stagger=0.03, dur=0.5, align="left", track=5, t_out=b)
            k = eo_expo(prog(t, a, a + 0.7)) * (1 - eio_expo(prog(t, b, b + 0.5)))
            c.set_source_rgba(*INK, 1); c.rectangle(96, 126, 120 * k, 2); c.fill()

BAND_Y0, BAND_Y1 = CY - 86, CY + 86
def poster(c, t):
    t0 = 9.55
    if t < t0 - 0.1: return
    size = 410
    font(c, FACE, size, True)
    wf, ws = text_w(c, "FLOW", -10), text_w(c, "STATE", -10)
    reveal(c, "FLOW", 96, BAND_Y0 - 38, size, t, t0, INK, face=FACE, bold=True, stagger=0.045, dur=0.8, align="left", track=-10)
    reveal(c, "STATE", W - 96, BAND_Y1 + 38 + size * 0.72, size, t, t0 + 0.28, INK, face=FACE, bold=True, stagger=0.045, dur=0.8, align="right", track=-10)
    a = prog(t, 10.5, 11.1)
    endcard_line(c, "A type system in motion.", BAND_Y1 + 38 + size * 0.72, 38, INK, t, 10.55, face=FACE, bold=False, align="left", x=104)
    endcard_line(c, "No. 36", BAND_Y0 - 38 - size * 0.72 + 34, 22, INK, t, 10.8, face=FACE, bold=True, align="right", x=W - 100, track=4)
    k = eo_expo(prog(t, 10.55, 11.3))
    c.set_source_rgba(*INK, 1); c.rectangle(104, BAND_Y1 + 38 + size * 0.72 - 74, 64 * k, 2.5); c.fill()

# ───────────────────────── frame ─────────────────────────
def cam_motion_px(t):
    p0, t0_, u0 = camera(t); p1, t1_, u1 = camera(t + 1 / FPS)
    f0 = unit(t0_ - p0); f1 = unit(t1_ - p1)
    ang = math.acos(np.clip(f0 @ f1, -1, 1))
    return FOCAL * ang + FOCAL * np.linalg.norm(p1 - p0) / 7.0

def render_frame(n):
    t = n / FPS
    mpx = cam_motion_px(t)
    subs = int(np.clip(math.ceil(mpx / 10), 1, 6))
    acc = None
    for k in range(subs):
        tt_ = t + ((k + 0.5) / subs - 0.5) / FPS * 0.55
        pos, tgt, up = camera(tt_); basis = cam_basis(pos, tgt, up)
        img = np.empty((H, W, 3), np.float32); img[:] = BGB
        U = smooth(prog(tt_, 7.2, 9.6))
        sh = shadow_layer(tt_, pos, basis, U)
        if sh is not None: img = img * (1 - 0.30 * (1 - U) * sh[..., None] * 1.0)
        s, c = new_ctx()
        draw_ribbon(s, tt_, pos, basis)
        img = overlay(img, s)
        acc = img if acc is None else acc + img
    img = acc / subs
    if subs >= 3:
        from scipy.ndimage import gaussian_filter
        img = gaussian_filter(img, (0.6 + 0.12 * subs, 0.6 + 0.12 * subs, 0))
    s, c = new_ctx(); labels(c, t); poster(c, t)
    img = overlay(img, s)
    return finish(img, n, paper=0.25, grain_amt=2.6, vignette=0.16).tobytes()

# ───────────────────────── audio ─────────────────────────
def pass_times():
    ts = np.arange(3.2, 8.0, 0.02); ds = []
    for t in ts:
        pos, _, _ = camera(t); ds.append(np.min(np.linalg.norm(P_ - pos, axis=1)))
    ds = np.array(ds); out = []
    for i in range(2, len(ds) - 2):
        if ds[i] < ds[i - 2:i + 3].min() + 1e-9 and ds[i] < 5.5 and (not out or ts[i] - out[-1] > 0.6): out.append(ts[i])
    return out

def make_audio(path):
    m = sfx.Mix(DUR); B = 0.5
    # intro riser + draw-on
    y, u = sfx.sweep(2.6, 300, 7000, 2.0); m.add(y * u ** 1.5, 0.0, 0.22, rev=0.3)
    m.add(sfx.whoosh(1.5, 400, 5000), 0.2, 0.14, -0.3)
    prog_chords = [(45, 57, 60, 64), (41, 53, 57, 60), (48, 55, 60, 64), (43, 55, 59, 62)]
    for bar in range(6):
        t0 = bar * 4 * B
        if t0 > 9.3: break
        ch = prog_chords[bar % 4]
        for n_ in ch[1:]:
            m.add(sfx.lp(sfx.rhodes(sfx.note(n_ + 12), 2.2), 3000), t0 + (0.0 if bar > 0 else 0.5), 0.05, rev=0.5)
    for k, b in enumerate(np.arange(1.0, 9.5, B)):
        bar = int(b / (4 * B)); ch = prog_chords[bar % 4]
        loud = 3.0 <= b < 8.5
        if b >= 1.5 and not (8.5 <= b < 9.5):
            m.add(sfx.kick(0.3, 140, 45), b, 0.55 if loud else 0.35)
        if b >= 1.5: m.add(sfx.hat(0.04), b + B / 2, 0.11 if loud else 0.06, 0.3)
        if loud and k % 2 == 1: m.add(sfx.clap(), b, 0.15, rev=0.25)
        if loud:
            for h in (0, 1):
                bt = b + h * B / 2
                root = ch[0] + (0 if (k * 2 + h) % 4 != 3 else 12)
                m.add(sfx.bass(sfx.note(root), 0.28, 520), bt, 0.22)
        if b >= 3.0 and b < 8.5:
            arp = [ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12]
            for h in range(2):
                m.add(sfx.hp(sfx.marimba(sfx.note(arp[(k * 2 + h) % 4] + 12), 0.28), 400), b + h * B / 2, 0.05, (-0.5, 0.5)[(k + h) % 2], rev=0.35)
    for pt in pass_times():
        m.add(sfx.whoosh(0.7, 300, 7000), pt - 0.28, 0.17, (-0.6, 0.6)[int(pt * 3) % 2])
    m.add(sfx.kick(0.7, 130, 38), 3.0, 0.6); m.add(sfx.thud(0.4), 3.0, 0.3)
    y, u = sfx.sweep(2.2, 200, 9000, 2.0); m.add(y * u ** 2, 7.2, 0.20)
    y, u = sfx.sweep(0.8, 800, 120, 1.0); m.add(y * (1 - u), 9.0, 0.16)
    # lockup hit
    T0 = 9.55
    m.add(sfx.kick(1.0, 110, 32), T0, 0.8); m.add(sfx.thud(0.7), T0, 0.5)
    for n_ in (45, 52, 57, 60, 64, 69): m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 3.2), 2600), T0, 0.06, rev=0.6)
    m.add(sfx.whoosh(0.5, 500, 7000), T0 + 0.1, 0.12)
    m.add(sfx.kick(0.5, 120, 38), T0 + 0.28, 0.35)
    m.add(sfx.bell(sfx.note(81), 2.5), T0 + 0.28, 0.08, rev=0.7)
    m.add(sfx.bell(sfx.note(76), 2.5), T0 + 1.0, 0.06, 0.3, rev=0.7)
    m.add(sfx.tock(2400, 0.04), T0 + 1.05, 0.2)
    m.master(path, rt=1.9, wet=0.25, drive=1.5, fade=0.6)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "36_ribbon", make_audio)
