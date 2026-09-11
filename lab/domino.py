#!/usr/bin/env python3
"""33 · DOMINO — 13s chain-reaction film for a fictional logistics brand (Relay). A ball nudges the first of ~500
dominoes in a rectangular spiral; the wave accelerates, the camera rises to top-down and the fallen tiles spell RELAY."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, zoom

DUR, FPS = 13.0, 60
TABLE, WHITE, ORANGE, INK = rgb("#D9D4CB"), rgb("#F7F4EE"), rgb("#FF5B1F"), rgb("#1C1C1C")
GLOW = (1.0, 0.66, 0.34)
FACE = "Nimbus Sans Narrow"
CAM_F = 1500.0

# ───────────────────────── world: the spiral, the word ─────────────────────────
P, S = 1.30, 1.25                  # row pitch, domino spacing along the path
NL = 5                             # loops (2 rows each) -> 10 rows of tiles
TT, WW, HH = 0.28, 1.0, 2.0        # domino thickness (along path), width (across), height
CAX = P / 4                        # spiral axis offset so rows sit on a symmetric lattice
TH_F = math.acos(TT / S)           # resting lean when the tiles shingle onto each other
BALL_R = 0.9
T_START = 1.80                     # ball touches domino 0
T_REV = 10.0                       # reveal beat (beat 20 at 120 bpm)

# word metrics (cap height spans every row of tiles)
_s, _c = new_ctx(); font(_c, FACE, 100, True)
_cap = _c.text_extents("E").height
CAPH = NL * 2 * P * 0.985
TSC = CAPH / _cap
TRACK = 7.0
FAT = 0.9
_adv = [_c.text_extents(ch).x_advance for ch in "RELAY"]
TW = (sum(_adv) + TRACK * 4) * TSC
L = TW / 2 + 0.9

def _build_path():
    pts = []
    def line(x0, y0, x1, y1):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.04))
        for u in np.linspace(0, 1, n, endpoint=False): pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    def cap(cx, phi0, phi1, r0, r1):
        n = 400
        for u in np.linspace(0, 1, n, endpoint=False):
            r = r0 + (r1 - r0) * u; ph = phi0 + (phi1 - phi0) * u
            pts.append((cx + r * math.cos(ph), CAX + r * math.sin(ph)))
    for k in range(NL):
        ra = ((NL - 1 - k) + 0.5) * P + P / 4
        line(L, CAX - ra, -L, CAX - ra)
        cap(-L, -math.pi / 2, -3 * math.pi / 2, ra, ra - P / 2)
        line(-L, CAX + ra - P / 2, L, CAX + ra - P / 2)
        if k < NL - 1: cap(L, math.pi / 2, -math.pi / 2, ra - P / 2, ra - P)
    pts.append((L, CAX + ra - P / 2))
    return np.array(pts)

_pl = _build_path()
_cum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(_pl, axis=0).T))])
N = int(_cum[-1] // S) + 1
_s_i = np.arange(N) * S
X = np.interp(_s_i, _cum, _pl[:, 0]); Y = np.interp(_s_i, _cum, _pl[:, 1])
_xa = np.interp(_s_i + 0.06, _cum, _pl[:, 0]); _ya = np.interp(_s_i + 0.06, _cum, _pl[:, 1])
_xb = np.interp(np.maximum(_s_i - 0.06, 0), _cum, _pl[:, 0]); _yb = np.interp(np.maximum(_s_i - 0.06, 0), _cum, _pl[:, 1])
AL = np.arctan2(_ya - _yb, _xa - _xb)
CA, SA = np.cos(AL), np.sin(AL)
SP = np.hypot(np.diff(X), np.diff(Y)); SP = np.append(SP, S)

def _text_mask():
    res = 16
    XR, YR = L + 3, 10.0
    nx, ny = int(2 * XR * res), int(2 * YR * res)
    s = cairo.ImageSurface(cairo.FORMAT_A8, nx, ny); c = cairo.Context(s)
    font(c, FACE, 100 * TSC * res, True); x = XR * res - TW * res / 2
    by = (YR + CAPH / 2) * res
    c.set_source_rgba(0, 0, 0, 1)
    for ch, a in zip("RELAY", _adv):
        c.move_to(x, by); c.show_text(ch)
        c.move_to(x, by); c.text_path(ch); c.set_line_width(FAT * res); c.set_line_join(cairo.LINE_JOIN_MITER); c.stroke()
        x += (a + TRACK) * TSC * res
    s.flush()
    m = np.ndarray((ny, s.get_stride()), np.uint8, s.get_data())[:, :nx].astype(np.float32) / 255
    return m, res, XR, YR

_MASK, _RES, _XR, _YR = _text_mask()
def mask_at(x, y):
    ix = np.clip(((x + _XR) * _RES).astype(int), 0, _MASK.shape[1] - 1)
    iy = np.clip(((_YR - y) * _RES).astype(int), 0, _MASK.shape[0] - 1)
    return _MASK[iy, ix]

_cov = 0
for da in (-0.4, 0.0, 0.4):
    for db in (-0.3, 0.0, 0.3):
        _cov = _cov + mask_at(X + (1.45 + da) * CA - db * SA, Y + (1.45 + da) * SA + db * CA)
ORG = (_cov / 9) > 0.5                       # which tiles carry the word
ORG_F = ORG.astype(np.float64)

# ───────────────────────── the simulation (shared by picture and sound) ─────────────────────────
_g = np.random.default_rng(33)
_i = np.arange(N); _u = _i / N
_head = 0.27 * np.exp(-_i / 5.0)
_raw = 0.0035 + 0.050 * (1 - _u) ** 2.2
_raw = _raw * (1 + 0.07 * _g.normal(0, 1, N).clip(-2, 2))
SPAN = 6.1
_k = (SPAN - _head.sum()) / _raw.sum()
DT = _raw * _k + _head
T = T_START + np.concatenate([[0], np.cumsum(DT)[:-1]])            # moment each domino is hit
DFALL = 0.20 + 0.16 * np.exp(-_i / 40.0)
SETTLE = T + DFALL + 1.0
T_END = T[-1] + DFALL[-1]
THF = np.full(N, TH_F); THF[-1] = math.radians(88)

def thetas(t):
    x = (t - T) / DFALL
    xc = np.clip(x, 0, 1); ub = np.clip(x - 1, 0, None)
    th = THF * np.where(x < 1, xc ** 2.3, 1 - 0.09 * np.abs(np.sin(ub * 13)) * np.exp(-7 * ub))
    th = np.where(x <= 0, 0.0, th)
    hi = min(N, int(np.searchsorted(T, t)) + 3)
    lo = max(0, int(np.argmax(SETTLE > t)) - 2) if t < SETTLE[-1] else N
    tl = th.tolist(); sin, cos, atan2, asin, hyp = math.sin, math.cos, math.atan2, math.asin, math.hypot
    for i in range(lo, hi - 1):                   # contact: a leaning tile pushes the next one at least this far
        a = tl[i]
        if a > 0.33:
            d = HH * sin(a) - SP[i]; cy = HH * cos(a); r = hyp(cy, d)
            if r > TT:
                ph = atan2(d, cy) + asin(TT / r)
                if ph > tl[i + 1]: tl[i + 1] = min(ph, 1.55)
    return np.array(tl)

# ───────────────────────── camera ─────────────────────────
def sm(x): x = clamp(x); return x * x * (3 - 2 * x)

def front_pos(t):
    ts = t + np.linspace(-0.7, 0.7, 9)
    w = np.exp(-np.linspace(-1.6, 1.6, 9) ** 2)
    return (np.interp(ts, T, X) * w).sum() / w.sum(), (np.interp(ts, T, Y) * w).sum() / w.sum()

TOP_D = CAM_F / 27.5
TOP_TGT = (0.0, -1.6)

def camera(t):
    fx, fy = front_pos(t)
    k = sm(prog(t, 1.0, 6.4))
    tx = lerp(fx - 3.0, 0.0, k); ty = lerp(fy + 1.0, -0.8, k)
    d = lerp(33.0, 61.0, sm(prog(t, 0.9, 6.8)))
    el = math.radians(lerp(23.0, 43.0, sm(prog(t, 0.8, 6.6))))
    yaw = math.radians(-22.0 + 2.5 * math.sin(t * 0.35))
    r = eio_cubic(prog(t, 6.5, 9.8))
    tx, ty = lerp(tx, TOP_TGT[0], r), lerp(ty, TOP_TGT[1], r)
    d = lerp(d, TOP_D, r); el = lerp(el, math.pi / 2, r); yaw = lerp(yaw, 0.0, r)
    return (tx, ty, 0.0), yaw, el, d, r

class Cam:
    def __init__(self, t):
        tg, yaw, el, d, self.r = camera(t)
        self.right = np.array([math.cos(yaw), math.sin(yaw), 0.0])
        u = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
        self.fwd = math.cos(el) * u - math.sin(el) * np.array([0, 0, 1.0])
        self.up = math.sin(el) * u + math.cos(el) * np.array([0, 0, 1.0])
        self.pos = np.array(tg) - d * self.fwd
        self.el = el
    def proj(self, p):
        rel = p - self.pos
        zc = rel @ self.fwd
        return np.stack([W / 2 + CAM_F * (rel @ self.right) / zc, H / 2 - CAM_F * (rel @ self.up) / zc], -1), zc

# ───────────────────────── geometry ─────────────────────────
LA = np.array([a for a in (-1, 1) for b in (0, 1) for c in (0, 1)], float) * TT / 2
LB = np.array([(b - 0.5) * WW for a in (0, 1) for b in (0, 1) for c in (0, 1)])
LC = np.array([c * HH for a in (0, 1) for b in (0, 1) for c in (0, 1)])
def ci(a, b, c): return a * 4 + b * 2 + c
FACES = [  # quad corner indices, local outward normal
    ([ci(0, 0, 0), ci(0, 1, 0), ci(0, 1, 1), ci(0, 0, 1)], (-1, 0, 0)),     # back
    ([ci(1, 0, 0), ci(1, 1, 0), ci(1, 1, 1), ci(1, 0, 1)], (1, 0, 0)),      # front
    ([ci(0, 0, 0), ci(1, 0, 0), ci(1, 0, 1), ci(0, 0, 1)], (0, -1, 0)),     # side -b
    ([ci(0, 1, 0), ci(1, 1, 0), ci(1, 1, 1), ci(0, 1, 1)], (0, 1, 0)),      # side +b
    ([ci(0, 0, 1), ci(1, 0, 1), ci(1, 1, 1), ci(0, 1, 1)], (0, 0, 1)),      # top
]
FQ = np.array([f[0] for f in FACES])
FN = np.array([f[1] for f in FACES], float)
LIGHT = np.array([-0.60, 0.16, 0.79]); LIGHT /= np.linalg.norm(LIGHT)
FOOT = [ci(0, 0, 0), ci(0, 1, 0), ci(1, 1, 0), ci(1, 0, 0)]

def corners(th, lift):
    ca, sa = np.cos(th)[:, None], np.sin(th)[:, None]
    rel = LA[None] - TT / 2
    a_ = TT / 2 + rel * ca + LC[None] * sa
    c_ = LC[None] * ca - rel * sa
    wx = X[:, None] + a_ * CA[:, None] - LB[None] * SA[:, None]
    wy = Y[:, None] + a_ * SA[:, None] + LB[None] * CA[:, None]
    return np.stack([wx, wy, c_ + lift[:, None]], -1), ca[:, 0], sa[:, 0]

def normals(ca, sa):
    na, nb, nc = FN[None, :, 0], FN[None, :, 1], FN[None, :, 2]
    na_ = na * ca[:, None] + nc * sa[:, None]; nc_ = -na * sa[:, None] + nc * ca[:, None]
    nb_ = np.broadcast_to(nb, na_.shape)
    nx = na_ * CA[:, None] - nb_ * SA[:, None]; ny = na_ * SA[:, None] + nb_ * CA[:, None]
    return np.stack([nx, ny, nc_], -1)

def ball_state(t):
    xh = X[0] + TT / 2 + BALL_R + 0.02
    u = T_START - t
    if u >= 0: bx = xh + 7.5 * u + 0.5 * 9.5 * u * u; v = 7.5 + 9.5 * u
    else: bx = xh - 0.5 * (1 - math.exp(u / 0.07)) * 0.0 - 0.35 * (1 - math.exp(u / 0.10)); v = 7.5 * math.exp(u / 0.10)
    return bx, Y[0], v

# ───────────────────────── drawing ─────────────────────────
def draw_table(cam):
    s, c = new_ctx()
    c.set_source_rgb(*TABLE); c.paint()
    lp, _ = cam.proj(np.array([-8.0, 3.0, 0.0]))
    sc = CAM_F / max(1.0, np.linalg.norm(cam.pos)) * 70
    rg = cairo.RadialGradient(lp[0], lp[1], 0, lp[0], lp[1], sc)
    rg.add_color_stop_rgba(0, 1, 0.98, 0.93, 0.36); rg.add_color_stop_rgba(0.55, 1, 0.98, 0.93, 0.10); rg.add_color_stop_rgba(1, 0.42, 0.38, 0.33, 0.20)
    c.set_source(rg); c.paint()
    hz = 1 - prog(math.degrees(cam.el), 30, 75)
    if hz > 0:
        lg = cairo.LinearGradient(0, 0, 0, H * 0.8)
        lg.add_color_stop_rgba(0, 1, 0.97, 0.92, 0.30 * hz); lg.add_color_stop_rgba(1, 1, 0.97, 0.92, 0)
        c.set_source(lg); c.paint()
    return arr(s)

def mask_surf(div):
    s = cairo.ImageSurface(cairo.FORMAT_A8, W // div, H // div); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    c.scale(1 / div, 1 / div); return s, c

def mask_arr(s, div):
    s.flush(); return np.ndarray((H // div, s.get_stride()), np.uint8, s.get_data())[:, :W // div].astype(np.float32) / 255

def apply_shadows(img, cam, cw, vis_l, act, ball):
    sc_, cc = mask_surf(4); sa_, ca_ = mask_surf(2)
    gxy = cw[..., :2] - cw[..., 2:3] * (LIGHT[:2] / LIGHT[2])
    gs, _ = cam.proj(np.concatenate([gxy, np.zeros_like(gxy[..., :1])], -1))
    fs, _ = cam.proj(np.concatenate([cw[..., :2], np.zeros_like(cw[..., :1])], -1))
    gl, fl = gs.tolist(), fs.tolist(); cc.set_source_rgba(0, 0, 0, 1); ca_.set_source_rgba(0, 0, 0, 1)
    zmin = cw[..., 2].min(1)
    for k in act:
        g = gl[k]
        for f in range(5):
            if vis_l[k][f]:
                q = FACES[f][0]; cc.move_to(*g[q[0]]); cc.line_to(*g[q[1]]); cc.line_to(*g[q[2]]); cc.line_to(*g[q[3]]); cc.close_path()
        cc.fill()
        fo = fl[k]; ca_.set_source_rgba(0, 0, 0, max(0.0, 1 - zmin[k] / 0.7))
        ca_.move_to(*fo[FOOT[0]])
        for j in FOOT[1:]: ca_.line_to(*fo[j])
        ca_.close_path(); ca_.fill()
    if ball is not None:                       # ball: cast ellipse + contact
        bx, by, _ = ball
        pc, zc = cam.proj(np.array([bx - BALL_R * LIGHT[0] / LIGHT[2], by - BALL_R * LIGHT[1] / LIGHT[2], 0.0]))
        p0, z0 = cam.proj(np.array([bx, by, 0.0]))
        sx = CAM_F * BALL_R / z0
        for (cx_, cy_, rr, a, c_) in ((pc[0], pc[1], sx * 1.05, 1.0, cc), (p0[0], p0[1], sx * 0.85, 0.9, ca_)):
            c_.save(); c_.translate(cx_, cy_); c_.scale(1, max(0.25, math.sin(cam.el))); c_.arc(0, 0, rr, 0, 6.3)
            c_.restore(); c_.set_source_rgba(0, 0, 0, a); c_.fill()
    m1 = gaussian_filter(mask_arr(sc_, 4), 2.0); m2 = gaussian_filter(mask_arr(sa_, 2), 3.2)
    m1 = zoom(m1, 4, order=1)[:H, :W]; m2 = zoom(m2, 2, order=1)[:H, :W]
    a = np.clip(0.36 * m1 + 0.50 * m2, 0, 0.8)[..., None]
    return img * (1 - a * np.array([0.52, 0.60, 0.66], np.float32))

def render_scene(t):
    cam = Cam(t)
    img = draw_table(cam)
    th = thetas(t)
    lift = np.zeros(N); glow = np.zeros(N)
    if t > T_REV - 0.05:
        tau = t - T_REV - (X + L) / (2 * L) * 0.95
        lift = ORG_F * 0.55 * np.sin(np.pi * np.clip(tau / 0.55, 0, 1)) ** 2
        glow = ORG_F * (np.exp(-np.clip(tau, 0, None) * 2.4) * (tau > 0) * 0.85 + (tau > 0) * 0.0)
    cw, ca, sa = corners(th, lift)
    nm = normals(ca, sa)
    fc = cw[:, FQ, :].mean(2)                                    # (N,5,3) face centres
    sxy, zc = cam.proj(cw)
    vis = np.einsum("nfk,nfk->nf", nm, cam.pos[None, None] - fc) > 0
    on = (sxy[..., 0].max(1) > -80) & (sxy[..., 0].min(1) < W + 80) & (sxy[..., 1].max(1) > -80) & (sxy[..., 1].min(1) < H + 80)
    vis &= on[:, None]
    lam = nm @ LIGHT                                              # (N,5)
    vis_l = lam > 0.0
    act = np.nonzero(on)[0].tolist()
    ball = ball_state(t) if t < T_START + 2.5 else None
    img = apply_shadows(img, cam, cw, (vis_l & on[:, None]).tolist(), act, ball)

    # shading
    base = np.where(ORG[:, None], np.array(ORANGE), np.array(WHITE))          # (N,3) rgb
    base = base * (1 - glow[:, None]) + np.array(GLOW) * glow[:, None]
    f = np.clip(lam / 0.8, 0, 1)[..., None]
    lit = np.array([1.0, 0.985, 0.95]); shd = np.array([0.66, 0.69, 0.80])
    shd = shd[None, None] * (0.93 + 0.07 * nm[..., 2:3])
    col = base[:, None, :] * (shd + (lit[None, None] - shd) * f)
    colo = np.where(ORG[:, None, None], col * np.array([1.0, 0.94, 0.9]), col)
    col_l = np.clip(colo, 0, 1).tolist(); dep = zc.mean(1)

    # draw order: far first; lying tiles stack so that each rests over the one in front of it
    key = dep.copy()
    lying = (th > 0.9)
    for i in range(N - 2, -1, -1):
        if lying[i] and th[i + 1] > 0.4 and key[i] > key[i + 1] - 1e-3: key[i] = key[i + 1] - 1e-3
    order = np.argsort(-key)
    kb = None
    if ball is not None:
        pb, zb = cam.proj(np.array([ball[0], ball[1], BALL_R]))
        kb = float(zb)
    s, c = new_ctx(); c.set_line_join(cairo.LINE_JOIN_ROUND)
    sl = sxy.tolist(); vl = vis.tolist(); ol = on.tolist(); done_ball = ball is None
    for k in order.tolist():
        if not done_ball and kb > key[k]:
            draw_ball(c, cam, ball, pb, zb); done_ball = True
        if not ol[k]: continue
        q = sl[k]
        for fi in range(5):
            if not vl[k][fi]: continue
            idx = FACES[fi][0]; cr, cg, cb = col_l[k][fi]
            c.move_to(*q[idx[0]]); c.line_to(*q[idx[1]]); c.line_to(*q[idx[2]]); c.line_to(*q[idx[3]]); c.close_path()
            c.set_source_rgb(cr, cg, cb); c.fill_preserve()
            c.set_source_rgba(cr * 0.72, cg * 0.70, cb * 0.68, 0.55); c.set_line_width(0.9); c.stroke()
            if fi < 2:                                             # the groove across each broad face
                a0, a1, b0, b1 = q[idx[0]], q[idx[3]], q[idx[1]], q[idx[2]]
                c.move_to((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2); c.line_to((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2)
                c.set_source_rgba(0.1, 0.07, 0.05, 0.16); c.set_line_width(1.1); c.stroke()
    if not done_ball: draw_ball(c, cam, ball, pb, zb)
    img = overlay(img, s)
    gl_amt = 0.30 if t > T_REV - 0.05 else 0.12
    img = bloom(img, threshold=214, amount=gl_amt, radii=(4, 14))
    return img

def draw_ball(c, cam, ball, pb, zb):
    rr = CAM_F * BALL_R / math.sqrt(max(zb * zb - BALL_R ** 2, 1))
    x, y = pb
    hx, hy = x - rr * 0.34, y - rr * 0.40
    g = cairo.RadialGradient(hx, hy, rr * 0.05, x + rr * 0.1, y + rr * 0.1, rr * 1.05)
    g.add_color_stop_rgb(0, 0.60, 0.59, 0.58); g.add_color_stop_rgb(0.18, 0.27, 0.26, 0.26)
    g.add_color_stop_rgb(0.6, 0.11, 0.11, 0.12); g.add_color_stop_rgb(1, 0.03, 0.03, 0.04)
    c.arc(x, y, rr, 0, 6.3); c.set_source(g); c.fill()
    c.arc(x + rr * 0.12, y + rr * 0.22, rr * 0.93, 0.15 * math.pi, 0.85 * math.pi)
    c.set_source_rgba(1, 0.62, 0.38, 0.30); c.set_line_width(max(1.0, rr * 0.07)); c.stroke()
    c.arc(hx, hy, rr * 0.13, 0, 6.3); c.set_source_rgba(1, 1, 1, 0.75); c.fill()

def draw_text(c, t):
    ta = prog(t, 10.4, 10.9)
    if t > 10.3:
        endcard_line(c, "Every step, on time.", 902, 74, INK, t, 10.5, face="URW Gothic", bold=True, track=-1)
        a = eo_cubic(prog(t, 11.0, 11.6)); k = eo_expo(prog(t, 10.9, 11.5))
        c.set_source_rgba(*ORANGE, 1); c.rectangle(W / 2 - 34 * k, 934, 68 * k, 4); c.fill()
        plain(c, "RELAY  ·  LOGISTICS", 96, 118, 20, INK, face="Nimbus Sans", bold=True, track=7, alpha=a * 0.85)
        plain(c, "ON TIME, EVERY TIME", W - 96, 118, 20, INK, face="Nimbus Sans", bold=True, track=7, align="right", alpha=a * 0.55)

def render_frame(n):
    t = n / FPS
    img = render_scene(t)
    s2, c2 = new_ctx(); draw_text(c2, t); img = overlay(img, s2)
    if t < 0.5: img = img * (0.35 + 0.65 * eo_cubic(t / 0.5)) + (1 - eo_cubic(t / 0.5)) * 18
    if t > DUR - 0.5: img = img * (1 - 0.0)
    return finish(img, n, grain_amt=2.4, vignette=0.22).tobytes()

# ───────────────────────── sound ─────────────────────────
def click(f, d=0.05, hard=1.0, seed=0):
    r = np.random.default_rng(seed); tt = sfx.tt(d)
    n = sfx.bp(r.normal(0, 1, len(tt)), f * 0.8, f * 3.2) * np.exp(-tt * 330)
    body = np.sin(2 * np.pi * f * tt * (1 + 0.05 * np.exp(-tt * 120))) * np.exp(-tt * 150)
    body2 = np.sin(2 * np.pi * f * 2.31 * tt) * np.exp(-tt * 260) * 0.35
    return (n * 0.9 + body * 0.8 + body2) * hard

def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(7)
    banks = [click(900 + 90 * j, 0.05, 1.0, j) for j in range(10)]
    softb = [click(560 + 60 * j, 0.06, 1.0, 50 + j) for j in range(6)]
    # ball rolling in
    n = sfx.noise(2.0); tt = sfx.tt(2.0)
    roll = sfx.bp(n, 160, 700) * (0.3 + 0.7 * (1 - tt / 2.0)) * np.minimum(1, tt * 12)
    roll *= 1 + 0.4 * np.sin(2 * np.pi * (3 + 6 * (1 - tt / 2.0)) * tt)
    roll *= np.where(tt < 1.78, 1, np.exp(-(tt - 1.78) * 30))
    m.add(roll, 0.0, 0.16, pan=0.25, rev=0.2)
    m.add(sfx.thud(0.2), T_START - 0.01, 0.35, pan=0.2)
    # one impact per domino (+ a softer landing), densest part thinned so the roll stays clean
    dens = 1 / np.maximum(DT, 0.0035)
    for i in range(N):
        pan = float(np.clip(X[i] / (L + 8), -0.8, 0.8)) * 0.85
        gn = (0.50 / (1 + dens[i] / 85) ** 0.4) * (0.85 + 0.3 * r.random())
        m.add(banks[int(r.integers(10))], T[i] + 0.003, gn, pan=pan, rev=0.08)
        if i % (1 if dens[i] < 60 else 2) == 0:
            m.add(softb[int(r.integers(6))], T[i] + DFALL[i] * 0.98, gn * 0.55, pan=pan, rev=0.1)
    # the rolling hush of the fast section
    seg0, seg1 = T[N // 3], T_END + 0.2
    tt = sfx.tt(seg1 - seg0 + 0.3); env = np.sin(np.pi * np.clip(tt / (seg1 - seg0 + 0.3), 0, 1)) ** 1.5
    m.add(sfx.bp(sfx.noise(len(tt) / sfx.SR), 700, 2800) * env, seg0, 0.05, pan=0.0, rev=0.2)
    # score — marimba ladder triggered by the wave, accelerating with it
    scale = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81, 84]
    K = 36
    for k in range(K):
        idx = min(N - 1, int(N * (k / K) ** 1.5)); tk = T[idx]
        nn = scale[min(len(scale) - 1, int(k * len(scale) / K))] + (12 if k > K - 4 else 0) - 12
        g = 0.11 + 0.06 * k / K
        m.add(sfx.marimba(sfx.note(nn + 12), 0.5), tk, g, pan=-0.3 + 0.6 * ((k * 7) % 5) / 4, rev=0.35)
        if k % 3 == 0: m.add(sfx.marimba(sfx.note(nn), 0.6), tk, g * 0.7, pan=0.0, rev=0.3)
    # light pulse under the chain: soft hats on the 16th grid, rising
    B = 0.5
    for j in range(int((T_REV - 3.0) / (B / 4))):
        tk = 3.0 + j * B / 4
        if tk > T_REV - 0.02: break
        gain = 0.03 + 0.05 * prog(tk, 3.0, 9.6)
        if j % 2 == 0 or tk > 6.5: m.add(sfx.hat(0.05, 120) * (1 if j % 4 == 0 else 0.6), tk, gain, pan=0.35 if j % 2 else -0.35)
    for b in np.arange(4.0, T_REV, B):
        m.add(sfx.lp(sfx.kick(0.3, 100, 42, dec=11), 900), b, 0.22 * (0.4 + 0.6 * prog(b, 4.0, 8.0)))
    # pad / bass
    for t0, ch in ((0.0, (45, 52, 57)), (3.0, (41, 48, 57)), (6.0, (43, 50, 55)), (8.0, (45, 52, 59))):
        for nn in ch: m.add(sfx.lp(sfx.rhodes(sfx.note(nn), 3.2), 1400), t0, 0.045, rev=0.55)
    y, u = sfx.sweep(2.6, 300, 9000, 2.2); m.add(y * u ** 2.2 * 1.0, 7.3, 0.12, pan=0.0, rev=0.3)
    m.add(sfx.whoosh(0.5, 200, 2200), 1.35, 0.06, pan=0.3)
    # reveal: thump + chord + sparkle across the word
    m.add(sfx.kick(0.9, 95, 34, dec=5), T_REV, 0.85); m.add(sfx.thud(0.6), T_REV, 0.5)
    for nn, g in ((45, 0.18), (52, 0.14), (57, 0.12), (61, 0.12), (64, 0.12), (69, 0.11), (76, 0.08)):
        m.add(sfx.rhodes(sfx.note(nn), 3.2), T_REV, g, rev=0.55); m.add(sfx.bell(sfx.note(nn + 12), 2.4), T_REV, g * 0.25, rev=0.7)
    ords = np.argsort(X[ORG] + 0.001 * Y[ORG])
    pent = [81, 84, 86, 88, 91, 93, 96]
    for j, tau in enumerate(np.arange(0, 0.95, 0.095)):
        m.add(sfx.bell(sfx.note(pent[j % len(pent)]), 1.6), T_REV + tau + 0.04, 0.06, pan=-0.7 + 1.4 * tau / 0.95, rev=0.6)
    m.add(sfx.whoosh(0.9, 400, 5000), T_REV - 0.6, 0.0)
    m.add(sfx.bell(sfx.note(88), 3.0), 10.5, 0.10, rev=0.7); m.add(sfx.bell(sfx.note(81), 3.0), 10.75, 0.06, rev=0.7)
    for nn in (50, 57, 62, 66, 69): m.add(sfx.rhodes(sfx.note(nn), 3.0), 10.5, 0.06, rev=0.6)
    m.master(path, rt=1.9, wet=0.22, drive=1.5, fade=0.7)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "33_domino", make_audio)
