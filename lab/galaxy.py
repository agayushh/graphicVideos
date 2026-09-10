#!/usr/bin/env python3
"""32 · GALAXY — 14s particle film (fictional space-tech brand). A point ignites, 20,000 stars burst into a tilted spiral
galaxy, the camera drifts through a warp, and the streaks converge into the wordmark."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, zoom, map_coordinates

DUR, FPS = 14.0, 60
CX, CY = W / 2, H / 2
SPACE = rgb("#05060B")
GOLD, BLUE, MAGENTA = rgb("#FFC98A"), rgb("#7FB2FF"), rgb("#C46BFF")
lin = lambda c: np.array(c, np.float32) ** 2.2
GOLD_L, BLUE_L, MAG_L = lin(GOLD), lin(BLUE), lin(MAGENTA)
WARM_L = lin((1.0, 0.93, 0.80))

T_IGN, T_BURST = 0.45, 1.0
T_WARP0, T_WARP1, T_FLASH = 8.2, 9.6, 9.7
T_CONV, T_LOCK = 9.8, 11.35
G_MAX = math.log(9.0)

# ───────────────────────── galaxy population ─────────────────────────
rg = np.random.default_rng(32)
NB, ND = 4200, 15800
N = NB + ND

def build():
    # disc: exponential radial profile, log-spiral arms
    Rd = 0.25
    r = Rd * (rg.exponential(1, ND) + rg.exponential(1, ND)) + 0.03
    far = r > 1.12; r[far] = rg.uniform(0.25, 1.12, far.sum())
    arm = rg.integers(0, 2, ND)
    sig = 0.12 + 0.45 * np.exp(-r / 0.2)
    th = arm * math.pi + 1.65 * np.log(1 + r / 0.10) + rg.normal(0, 1, ND) * sig
    inter = rg.random(ND) < 0.2
    th[inter] = rg.uniform(0, 2 * math.pi, inter.sum())
    z = rg.normal(0, 1, ND) * (0.010 + 0.03 * np.exp(-r / 0.16))
    # bulge
    v = rg.normal(0, 1, (NB, 3)) * (0.5 + rg.exponential(0.5, (NB, 1)))
    v *= np.array([0.10, 0.10, 0.065])
    rb = np.hypot(v[:, 0], v[:, 1]); thb = np.arctan2(v[:, 1], v[:, 0])
    R = np.concatenate([r, rb]); TH = np.concatenate([th, thb]); Z = np.concatenate([z, v[:, 2]])
    isb = np.concatenate([np.zeros(ND, bool), np.ones(NB, bool)])
    # colour: gold core -> pale -> blue arms, a few magenta / white
    m = np.clip((R - 0.06) / 0.45, 0, 1) ** 0.8
    col = GOLD_L[None] * (1 - m[:, None]) + BLUE_L[None] * m[:, None]
    mid = np.exp(-((R - 0.32) / 0.16) ** 2)[:, None]
    col = col + 0.35 * mid * np.array([1.0, 0.85, 0.62], np.float32) ** 2.2
    wh = rg.random(N) < 0.18; col[wh] = col[wh] * 0.45 + 0.55 * np.array([1, 0.97, 0.95], np.float32) ** 2.2
    mg = (rg.random(N) < 0.07) & (R > 0.25) & ~isb; col[mg] = col[mg] * 0.3 + MAG_L * 0.8
    col *= rg.uniform(0.8, 1.15, (N, 1)).astype(np.float32)
    bri = 0.12 + 1.6 * rg.random(N) ** 9 + 0.22 * rg.random(N)
    bri[isb] *= 0.8
    bri *= 1.0 + 0.5 * np.clip(R - 0.15, 0, 0.4)
    return R.astype(np.float32), TH, Z, col.astype(np.float32), bri.astype(np.float32), isb

R_, TH0, Z0, COL, BRI, ISB = build()
BV = rg.normal(0, 1, (N, 3)); BV /= np.linalg.norm(BV, axis=1, keepdims=True); BV *= rg.random((N, 1)) ** 0.5
DEL = rg.uniform(0, 0.3, N) + 0.35 * np.exp(-R_ / 0.2) * 0 + 0.0
PH = rg.uniform(0, 6.3, N); TWK = rg.uniform(0.6, 2.4, N)

def omega(r): return 0.5 / (0.30 + r)

def galaxy_k(t, dl, dur=3.4):
    u = np.clip((t - T_BURST - dl) / dur, 0, 1)
    return 1 - (1 - u) ** 4, u

def galaxy3d(t, R, TH, Z, B, dl):
    k, u = galaxy_k(t, dl)
    tau = max(0.0, t - T_BURST)
    th = TH + (omega(R) - 0.25) * 0.55 * tau + (1 - k) * 2.4
    T = np.stack([R * np.cos(th), R * np.sin(th), Z], 1)
    P = k[:, None] * T + (k * (1 - k) * 2.0)[:, None] * B
    return P, k, u

# dust lanes: leading edge of each arm (screen-space dimming) and nebula knots (magenta / blue glow)
ND_ = 6500
dr = 0.12 + 0.9 * rg.random(ND_) ** 0.9
darm = rg.integers(0, 2, ND_)
dth = darm * math.pi + 1.65 * np.log(1 + dr / 0.10) - (0.20 + 0.10 * np.exp(-dr / 0.3)) + rg.normal(0, 0.07 + 0.05 * dr, ND_)
dz = rg.normal(0, 0.012, ND_)
dB = rg.normal(0, 1, (ND_, 3)); dB /= np.linalg.norm(dB, axis=1, keepdims=True)
dDEL = rg.uniform(0, 0.3, ND_)
NK = 420
kr = 0.30 + 0.65 * rg.random(NK) ** 0.9
karm = rg.integers(0, 2, NK)
kth = karm * math.pi + 1.65 * np.log(1 + kr / 0.10) + rg.normal(0, 0.10, NK)
kz = rg.normal(0, 0.012, NK)
kB = rg.normal(0, 1, (NK, 3)); kB /= np.linalg.norm(kB, axis=1, keepdims=True)
kDEL = rg.uniform(0, 0.3, NK)
kcol = np.where((rg.random(NK) < 0.42)[:, None], MAG_L[None] * 0.8, BLUE_L[None] * 0.9).astype(np.float32)
kw = rg.uniform(0.5, 1.5, NK)

# distant starfield
NS = 3400
SD = rg.normal(0, 1, (NS, 3)); SD /= np.linalg.norm(SD, axis=1, keepdims=True)
SBRI = 0.18 + 1.4 * rg.random(NS) ** 7
sc_ = rg.random(NS)[:, None]
SCOL = (np.array([0.75, 0.85, 1.0]) ** 2.2 * (1 - sc_) + np.array([1.0, 0.9, 0.75]) ** 2.2 * sc_).astype(np.float32)
SBRIGHT = np.argsort(-SBRI)[:14]

# warp dust (continuous streaming tunnel)
NW = 5200
WPH = rg.random(NW); WANG = rg.uniform(0, 2 * math.pi, NW); WEXP = rg.uniform(0.55, 1.45, NW)
WBRI = 0.25 + 1.2 * rg.random(NW) ** 3
WCOL = (BLUE_L[None] * 0.7 + 0.5 * rg.random((NW, 1)) * WARM_L[None]).astype(np.float32)

# ───────────────────────── wordmark targets ─────────────────────────
WORD, TAG = "PERIHELION", "Closer than you think."
W_SIZE, W_TRACK, W_Y = 168, 40, 520

def draw_word(c, col=(1, 1, 1)):
    font(c, "URW Gothic", W_SIZE, True); w = text_w(c, WORD, W_TRACK); x = CX - w / 2
    c.set_source_rgb(*col)
    for ch in WORD:
        c.move_to(x, W_Y); c.show_text(ch); x += c.text_extents(ch).x_advance + W_TRACK
    return w

_s, _c = new_ctx(); _c.set_source_rgb(0, 0, 0); _c.paint(); WORD_W = draw_word(_c)
WMASK = (arr(_s)[:, :, 0] / 255).astype(np.float32)
_yx = np.argwhere(WMASK > 0.5)
_sel = rg.integers(0, len(_yx), N)
TX = _yx[_sel, 1].astype(np.float32) + rg.uniform(-0.5, 0.5, N).astype(np.float32)
TY = _yx[_sel, 0].astype(np.float32) + rg.uniform(-0.5, 0.5, N).astype(np.float32)
# far ring each particle arrives from; match by angle so the implosion is clean
FAR_A = np.sort(rg.uniform(0, 2 * math.pi, N))
FAR_R = rg.uniform(1250, 2300, N)
_ta = np.arctan2(TY - CY, TX - CX); _ord = np.argsort(_ta)
TX, TY = TX[_ord], TY[_ord]
_perm = rg.permutation(N)                      # decouple galaxy index from angle sorting
TX, TY, FAR_A, FAR_R = TX[_perm], TY[_perm], FAR_A[_perm], FAR_R[_perm]
FX, FY = CX + FAR_R * np.cos(FAR_A), CY + FAR_R * np.sin(FAR_A)
XN = (TX - (CX - WORD_W / 2)) / WORD_W
CDEL = np.clip(0.38 * XN, 0, 0.4) + rg.uniform(0, 0.08, N)
CURL = rg.normal(0, 0.05, N)
WHIT = rg.random(N)
WEXP_G = rg.uniform(0.5, 1.5, N)

# ───────────────────────── rendering helpers ─────────────────────────
def cam(t):
    D = 3.5 - 0.5 * eio_cubic(prog(t, 1.0, 8.2))
    el = lerp(1.36, 0.92, eio_cubic(prog(t, 1.3, 7.6))) + 0.025 * math.sin(t * 0.6)
    az = -0.35 + 0.075 * (t - 1)
    roll = -0.22 + 0.012 * t
    pos = D * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    f = -pos / D; right = np.cross(f, [0, 0, 1.0]); right /= np.linalg.norm(right); up = np.cross(right, f)
    return pos, right, up, f, roll

def project(P, cm, F=1900.0, ofs=None):
    pos, right, up, f, roll = cm
    d = P - (pos if ofs is None else 0)
    xc, yc, zc = d @ right, d @ up, d @ f
    zs = np.maximum(zc, 0.05)
    sx, sy = xc / zs * F, yc / zs * F
    cr, sr = math.cos(roll), math.sin(roll)
    return CX + sx * cr - sy * sr, CY - (sx * sr + sy * cr), zc

def splat(x, y, col, w=W, h=H):
    xi = np.floor(x).astype(np.int64); yi = np.floor(y).astype(np.int64)
    fx = (x - xi).astype(np.float32); fy = (y - yi).astype(np.float32)
    ok = (xi >= 0) & (xi < w - 1) & (yi >= 0) & (yi < h - 1)
    xi, yi, fx, fy, col = xi[ok], yi[ok], fx[ok], fy[ok], col[ok]
    idx = yi * w + xi
    ii = np.concatenate([idx, idx + 1, idx + w, idx + w + 1])
    ww = np.concatenate([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy])
    out = np.empty((h * w, 3), np.float32)
    for ch in range(3):
        out[:, ch] = np.bincount(ii, np.tile(col[:, ch], 4) * ww, minlength=h * w)
    return out.reshape(h, w, 3)

def streak(xa, ya, xb, yb, col, K=36, gain=0.6):
    """col is per-particle energy (n,3) at rest; streak keeps per-pixel brightness decent"""
    L = np.hypot(xb - xa, yb - ya)
    e = (1 + L * 0.05) ** 0.8 * gain + (1 - gain)
    s = np.linspace(0, 1, K, dtype=np.float32)[None]
    X = (xa[:, None] + (xb - xa)[:, None] * s).ravel(); Y = (ya[:, None] + (yb - ya)[:, None] * s).ravel()
    C = np.repeat(col * (e / K)[:, None] * np.maximum(1, K * 0 + 1), K, 0)
    return splat(X, Y, C)

def spikes(x, y, A, L, col):
    """four-point diffraction spikes (+ short diagonals)"""
    n = int(np.clip(L.max() / 1.1, 60, 900)); s = np.linspace(0, 1, n, dtype=np.float32)[None]
    out = np.zeros((H, W, 3), np.float32)
    for (dx, dy, k) in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (.7, .7, .35), (-.7, .7, .35), (.7, -.7, .35), (-.7, -.7, .35)):
        Ls = (L * k)[:, None]; d = s * Ls
        I = A[:, None] / (1 + d / 3.0) ** 1.35 * (1 - s) ** 1.6 * (Ls / n)
        out += splat((x[:, None] + dx * d).ravel(), (y[:, None] + dy * d).ravel(), np.repeat(col, n, 0) * I.ravel()[:, None])
    return out

def lowres_blob(x, y, col, sig):
    h, w = H // 4, W // 4
    b = splat(x / 4, y / 4, col, w, h)
    return gaussian_filter(b, (sig, sig, 0))

def up4(a): return zoom(a, (4, 4, 1), order=1)

def bloom(img):
    a = img.reshape(H // 4, 4, W // 4, 4, 3).mean((1, 3))
    b = a.reshape(H // 8, 2, W // 8, 2, 3).mean((1, 3))
    g1 = gaussian_filter(a, (0.9, 0.9, 0)) * 0.16 + gaussian_filter(a, (3.2, 3.2, 0)) * 0.20
    g2 = gaussian_filter(b, (4, 4, 0)) * 0.20 + gaussian_filter(b, (12, 12, 0)) * 0.22
    g = g1 + np.repeat(np.repeat(g2, 2, 0), 2, 1)
    return img + up4(g)

def tonemap(x):
    x = np.maximum(x, 0)
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    return np.clip(y, 0, 1) ** (1 / 2.2)

_ca = {}
def chroma(img):
    if "g" not in _ca:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _ca["g"] = (yy - CY, xx - CX)
    dy, dx = _ca["g"]
    out = img.copy()
    for ch, k in ((0, 1.0035), (2, 0.9965)):
        out[..., ch] = map_coordinates(img[..., ch], (CY + dy / k, CX + dx / k), order=1, mode="nearest")
    return out

def tag_mask(t):
    s, c = new_ctx()
    endcard_line(c, TAG, 668, 44, (1, 1, 1), t, 12.1, face="URW Gothic", bold=False, track=7)
    return arr(s)[:, :, 0] / 255

def ring_pts(t):
    """shockwave ring in the disc plane"""
    u = prog(t, T_BURST - 0.02, T_BURST + 2.3)
    if u <= 0 or u >= 1: return None
    rho = 1.9 * eo_cubic(u) ** 1.2
    a = np.linspace(0, 2 * math.pi, 1800, endpoint=False)
    P = np.stack([rho * np.cos(a), rho * np.sin(a), 0 * a], 1)
    return P, (1 - u) ** 2.2

# ───────────────────────── scene ─────────────────────────
def gw_curve(t):
    """warp depth: rises through the warp, then recedes while the streaks converge"""
    up = eio_cubic(prog(t, T_WARP0, T_WARP1)) ** 1.35
    dn = eo_cubic(prog(t, T_CONV, T_LOCK + 0.1))
    return G_MAX * up * (1 - dn) if t > T_FLASH else G_MAX * up

def scene_points(t):
    """returns list of (x, y, energy(n,3)) for plain points, list of streaks, spikes list"""
    cm = cam(t)
    outx, outy, outc = [], [], []
    img = np.zeros((H, W, 3), np.float32)
    # ---- galaxy
    P, k, u = galaxy3d(t, R_, TH0, Z0, BV, DEL)
    sx, sy, zc = project(P, cm)
    depth = np.clip((3.2 / np.maximum(zc, 0.4)) ** 1.5, 0.4, 2.2)
    wb = (0.15 + 0.85 * np.clip(u * 3.5, 0, 1)) * (1 - 0.0 * u)
    tw = 0.8 + 0.35 * np.sin(PH + t * TWK)
    en = COL * (BRI * tw * depth * wb)[:, None]
    ign = prog(t, T_IGN, T_BURST)
    return sx, sy, en, k, cm, zc

def render_frame(n):
    t = n / FPS
    img = np.zeros((H, W, 3), np.float32)
    fade_out = 1 - prog(t, 13.55, 14.0)
    cm = cam(t)
    gw = gw_curve(t); gw_p = gw_curve(t - 0.05)
    spk = []                                                  # (x, y, amp, len, col)

    # ---------- background starfield
    pos, right, up_, f, roll = cm
    zc = SD @ f; vis = zc > 0.12
    cr, sr = math.cos(roll), math.sin(roll)
    sxb, syb = (SD @ right) / np.maximum(zc, 0.12) * 1150, (SD @ up_) / np.maximum(zc, 0.12) * 1150
    bx, by = CX + sxb * cr - syb * sr, CY - (sxb * sr + syb * cr)
    bfade = prog(t, 0.0, 1.0) * (1 - prog(t, 8.7, 9.55)) + prog(t, 10.9, 12.6) * 0.8
    bw = SBRI * bfade * vis
    bexp = 1.0
    if t < T_FLASH + 0.05 and gw > 0.001:
        s0 = np.exp(gw * bexp); s1 = np.exp(gw_p * bexp)
        xa, ya = CX + (bx - CX) * s1, CY + (by - CY) * s1
        xb, yb = CX + (bx - CX) * s0, CY + (by - CY) * s0
        img += streak(xa, ya, xb, yb, SCOL * bw[:, None] * 0.9)
    else:
        img += splat(bx, by, SCOL * bw[:, None] * 0.9)
    bsp = SBRIGHT
    spk.append((bx[bsp], by[bsp], 0.9 * (SBRI[bsp] / SBRI[bsp].max()) * bfade * vis[bsp] * (gw < 0.05), 70 + 110 * SBRI[bsp] / SBRI.max(), SCOL[bsp]))

    # ---------- ignition point
    ig = prog(t, T_IGN - 0.05, T_BURST)
    flash = math.exp(-max(0, t - T_BURST) / 0.28) * prog(t, T_BURST - 0.02, T_BURST + 0.02)
    cxs, cys, _ = project(np.zeros((1, 3)), cm)
    ign_en = (eo_cubic(ig) * (1.0 + 0.25 * math.sin(t * 26)) * 5.5 + flash * 60) * (1 - prog(t, T_BURST + 0.3, T_BURST + 2.5) * 0.85)
    if t > T_IGN - 0.05:
        img += splat(cxs, cys, np.array([WARM_L * ign_en]))
        spk.append((cxs, cys, np.array([ign_en * 0.22]), np.array([40 + 360 * eo_expo(ig) * (1 - 0.8 * prog(t, T_BURST + .3, T_BURST + 1.6)) + 520 * flash]),
                    np.array([WARM_L * 0.9 + 0.1])))

    # ---------- galaxy population
    if t < T_FLASH + 0.2:
        P, k, u = galaxy3d(t, R_, TH0, Z0, BV, DEL)
        sx, sy, zc_ = project(P, cm)
        depth = np.clip((3.2 / np.maximum(zc_, 0.4)) ** 1.5, 0.4, 2.2)
        wb = 0.12 + 0.88 * np.clip(u * 3.0, 0, 1) ** 1.2
        twk = 0.8 + 0.35 * np.sin(PH + t * TWK)
        gal_fade = 1 - prog(t, T_FLASH - 0.28, T_FLASH + 0.02)
        en = COL * (BRI * twk * depth * wb * gal_fade * 1.0)[:, None]
        ok = zc_ > 0.1
        en[~ok] = 0
        # dust lanes
        dust = None
        if u.max() > 0.05:
            kd, ud = galaxy_k(t, dDEL)
            tau = max(0.0, t - T_BURST)
            thd = dth + (omega(dr) - 0.25) * 0.55 * tau + (1 - kd) * 2.4
            Pd = kd[:, None] * np.stack([dr * np.cos(thd), dr * np.sin(thd), dz], 1) + (kd * (1 - kd) * 2.0)[:, None] * dB
            dx, dy_, dzc = project(Pd, cm)
            dd = lowres_blob(dx, dy_, np.ones((ND_, 3), np.float32) * (0.6 * np.clip(ud * 3, 0, 1))[:, None], 1.7)[..., :1]
            dust = np.exp(-2.1 * up4(dd))
        if gw > 0.0005:
            e = np.exp(gw * WEXP_G); e_p = np.exp(gw_p * WEXP_G)
            xa, ya = CX + (sx - CX) * e_p, CY + (sy - CY) * e_p
            xb, yb = CX + (sx - CX) * e, CY + (sy - CY) * e
            g_img = streak(xa, ya, xb, yb, en * 1.0, gain=0.7)
        elif T_BURST < t < T_BURST + 2.4:
            Pp, _k, _u = galaxy3d(t - 0.035, R_, TH0, Z0, BV, DEL)
            xp, yp, _z = project(Pp, cam(t - 0.035))
            g_img = gaussian_filter(streak(xp, yp, sx, sy, en, K=18, gain=0.5), (0.55, 0.55, 0))
        else:
            g_img = splat(sx, sy, en)
            g_img = gaussian_filter(g_img, (0.55, 0.55, 0))
        if dust is not None and gw < 0.3: g_img = g_img * dust[..., :3] if dust.shape[-1] == 3 else g_img * dust
        img += g_img
        if gw < 0.01:
            img += up4(lowres_blob(sx, sy, en * 0.22, 1.1))
        # nebula knots
        kk, ku = galaxy_k(t, kDEL); tau = max(0.0, t - T_BURST)
        thk = kth + (omega(kr) - 0.25) * 0.55 * tau + (1 - kk) * 2.4
        Pk = kk[:, None] * np.stack([kr * np.cos(thk), kr * np.sin(thk), kz], 1) + (kk * (1 - kk) * 2.0)[:, None] * kB
        kx, ky, _z = project(Pk, cm)
        neb_fade = np.clip(ku * 2, 0, 1) * (1 - prog(t, T_WARP0 + 0.1, T_WARP0 + 0.9)) * gal_fade
        if neb_fade.max() > 0 and gw < 0.05:
            neb = lowres_blob(kx, ky, kcol * (kw * neb_fade * 0.34)[:, None], 6.0)
            neb2 = lowres_blob(kx, ky, kcol * (kw * neb_fade * 0.22)[:, None], 2.4)
            nb = up4(neb + neb2)
            if dust is not None: nb = nb * (0.45 + 0.55 * dust)
            img += nb
        # bright stars with diffraction spikes (pick a stable set of luminous galaxy stars)
        sp = SPIKE_IDX
        spa = (BRI[sp] / BRI[sp].max()) * (0.35 + 0.65 * np.clip((u[sp] - 0.7) / 0.3, 0, 1)) * gal_fade * ok[sp] * (gw < 0.02)
        spk.append((sx[sp], sy[sp], spa * 1.4, 60 + 140 * (BRI[sp] / BRI[sp].max()) ** 1.5, COL[sp] * 0.6 + 0.4))
        # core glow
        cx0, cy0, _z = project(np.zeros((1, 3)), cm)
        core = (0.0 if t < T_BURST else 1.0) * eo_cubic(prog(t, T_BURST + 0.2, T_BURST + 3.0)) * gal_fade
        img += splat(cx0, cy0, np.array([GOLD_L * 26 * core * (1 + 0.04 * math.sin(t * 1.3))]))
    # ---------- shockwave ring
    rp = ring_pts(t)
    if rp is not None:
        Pr, a = rp
        rx, ry, _z = project(Pr, cm)
        img += gaussian_filter(splat(rx, ry, np.tile((BLUE_L * 0.55 + WARM_L * 0.30) * a * 0.55, (len(rx), 1))), (4.0, 4.0, 0))

    # ---------- warp dust tunnel
    wenv = prog(t, T_WARP0 - 0.1, T_WARP0 + 0.5) * (1 - prog(t, T_FLASH - 0.05, T_FLASH + 0.12)) \
        + prog(t, T_FLASH + 0.12, T_CONV + 0.2) * (1 - prog(t, T_LOCK - 0.5, T_LOCK + 0.15)) * 0.55
    if wenv > 0.002 and gw > 0.001:
        def wpos(g):
            fr = np.mod(WPH + g * WEXP * 0.85, 1.0)
            r = 22 * np.exp(fr * math.log(55))
            a = (np.sin(math.pi * fr)) ** 0.7
            return CX + r * np.cos(WANG) * 1.0, CY + r * np.sin(WANG), a
        xa, ya, a0 = wpos(gw_p); xb, yb, a1 = wpos(gw)
        a = np.minimum(a0, a1)
        img += streak(xa, ya, xb, yb, WCOL * (WBRI * a * wenv * 0.9)[:, None], gain=0.65)

    # ---------- converge: galaxy streaks implode into the wordmark
    if t > T_CONV - 0.05:
        def cpos(tt):
            u = np.clip((tt - T_CONV - CDEL) / 1.25, 0, 1)
            kq = 1 - (1 - u) ** 4.2
            curl = CURL * np.sin(np.pi * kq) * (1 - kq)
            px = FX + (TX - FX) * kq; py = FY + (TY - FY) * kq
            dxv, dyv = TX - FX, TY - FY
            return px - dyv * curl, py + dxv * curl, u, kq
        xb, yb, u1, kq1 = cpos(t); xa, ya, u0, _ = cpos(t - 0.035)
        lock = np.clip((u1 - 0.9) / 0.1, 0, 1)
        shim = 1.0 + 0.35 * np.sin(PH * 2 + t * 5 * TWK)
        glint_x = CX - WORD_W / 2 - 200 + (WORD_W + 400) * eio_cubic(prog(t, 11.55, 12.45))
        glint = 1 + 3.2 * np.exp(-((TX - glint_x) / 70) ** 2) * (prog(t, 11.55, 11.7) * (1 - prog(t, 12.3, 12.5)))
        cw = 0.55 * (WHIT * 0.6 + 0.4)
        col = COL * (1 - 0.7 * lock[:, None]) + (WARM_L[None] * 0.8 + 0.2 * BLUE_L[None] * (WHIT[:, None] > 0.7)) * 0.7 * lock[:, None]
        appear = np.clip(u1 / 0.08, 0, 1) * prog(t, T_FLASH + 0.1, T_FLASH + 0.35)
        en = col * ((0.75 + 1.0 * BRI * 0.5) * shim * glint * (0.8 + 1.0 * lock) * appear)[:, None]
        jit = lock * 0.7
        xb = xb + jit * np.sin(PH * 3 + t * 3) ; yb = yb + jit * np.cos(PH * 5 + t * 2.7)
        xa = xa + jit * np.sin(PH * 3 + t * 3) ; ya = ya + jit * np.cos(PH * 5 + t * 2.7)
        m = u1 < 0.995
        g_img = streak(xa, ya, xb, yb, en, K=36, gain=0.8)
        img += g_img

    # ---------- wordmark solid (cairo mask) + tagline + rule
    wa = eo_cubic(prog(t, T_LOCK - 0.5, T_LOCK + 0.5)) * 0.38
    if wa > 0:
        gl = 1 + 1.4 * math.exp(-max(0, t - T_LOCK) / 0.25) * prog(t, T_LOCK - 0.08, T_LOCK)
        img += WMASK[..., None] * (WARM_L * wa * gl)[None, None]
    if t > 12.0:
        tm = tag_mask(t)
        img += tm[..., None] * (lin((0.80, 0.88, 1.0)) * 0.80)[None, None]
    ra = eo_expo(prog(t, 11.75, 12.45))
    if ra > 0:
        y0 = int(W_Y + 62)
        x0, x1 = int(CX - WORD_W / 2 * ra), int(CX + WORD_W / 2 * ra)
        xs = np.arange(x0, x1)
        edge = np.sin(np.pi * (xs - x0) / max(1, x1 - x0)) ** 0.7
        img[y0:y0 + 2, x0:x1] += (WARM_L * 0.55 * 0.5)[None, None] * edge[None, :, None] * np.array([0.6, 1.0], np.float32)[:, None, None]

    # ---------- flash at the warp apex + lock hit
    fl = math.exp(-((t - T_FLASH + 0.02) / 0.09) ** 2)
    hit = math.exp(-max(0, t - T_LOCK) / 0.16) * prog(t, T_LOCK - 0.04, T_LOCK)
    if fl > 0.01:
        img += splat(np.array([CX]), np.array([CY]), np.array([WARM_L * 900 * fl]))
        spk.append((np.array([CX]), np.array([CY]), np.array([60.0 * fl]), np.array([900.0 * fl]), np.array([WARM_L * 0.5 + 0.5])))
    if hit > 0.01:
        img += splat(np.array([CX]), np.array([CY - 55]), np.array([WARM_L * 500 * hit]))
        spk.append((np.array([CX]), np.array([CY - 55]), np.array([8.0 * hit]), np.array([700.0 * hit]), np.array([WARM_L * 0.5 + 0.5])))

    # ---------- spikes
    sx_, sy_, sa_, sl_, sc__ = [np.concatenate([np.atleast_1d(s[i]) if i < 4 else s[i] for s in spk]) for i in range(5)]
    mk = sa_ > 0.003
    if mk.any():
        img += spikes(sx_[mk], sy_[mk], sa_[mk], sl_[mk], sc__[mk])

    # ---------- post: bloom, exposure, filmic tonemap, chroma, grain
    img = bloom(img)
    expo = 1.0 * fade_out
    out = tonemap(img * expo)
    sp_c = np.array(SPACE, np.float32)
    out = out + sp_c[None, None] * (1 - out)
    out = chroma(out) * 255
    return finish(out[..., ::-1].copy(), n, grain_amt=2.2, vignette=0.3).tobytes()

# a stable set of luminous disc stars that get diffraction spikes
_cand = np.where((~ISB) & (R_ > 0.25) & (R_ < 0.95))[0]
SPIKE_IDX = _cand[np.argsort(-BRI[_cand])[:16]]

# ───────────────────────── audio ─────────────────────────
def pad(notes, d, cut=1500, att=1.6, rel=2.2, g=1.0):
    t = sfx.tt(d); s = np.zeros_like(t)
    for nn in notes:
        f = sfx.note(nn)
        for dt in (-0.0045, 0.0, 0.0042):
            ph = (f * (1 + dt) * t) % 1.0; s += (2 * ph - 1) + 0.6 * np.sin(2 * np.pi * f * 0.5 * t)
    s = sfx.lp(s, cut) / (len(notes) * 3)
    env = np.minimum(1, t / att) ** 2 * np.clip((d - t) / rel, 0, 1) ** 2
    return s * env * g

def sub(f0, f1, d, att=0.5, rel=0.5):
    t = sfx.tt(d); f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / sfx.SR) * np.minimum(1, t / att) * np.clip((d - t) / rel, 0, 1)

def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(32)
    # ignition: sub swell + reversed shimmer, then the burst
    m.add(sub(28, 46, 0.7, 0.5, 0.05), 0.3, 0.55)
    y, u = sfx.sweep(0.6, 400, 9000, 2.2); m.add(y * u ** 2, 0.4, 0.10, rev=0.5)
    m.add(sfx.bell(sfx.note(98), 2.0)[:int(0.55 * sfx.SR)], 0.4, 0.05, rev=0.8)
    m.add(sfx.kick(1.5, 95, 30, k=9, dec=2.4), 1.0, 0.95)
    m.add(sfx.thud(0.5), 1.0, 0.5)
    t = sfx.tt(3.2); m.add(sfx.lp(sfx.noise(3.2), 900) * np.exp(-t * 1.5), 1.0, 0.5, rev=0.5)
    m.add(sfx.hp(sfx.noise(2.5), 3500) * np.exp(-sfx.tt(2.5) * 2.4), 1.0, 0.10, rev=0.6)
    # drone + chord pads
    m.add(sub(36.7, 36.7, 7.6, 1.2, 1.5), 1.0, 0.40)
    m.add(pad((50, 57, 62, 65, 69), 4.5, 1300, 1.4, 1.6), 1.0, 0.16, rev=0.6)
    m.add(pad((46, 53, 58, 62, 65, 70), 4.4, 1600, 1.4, 1.8), 4.4, 0.16, rev=0.6)
    m.add(sub(29.1, 29.1, 4.0, 1.0, 1.2), 4.5, 0.42)
    # shimmer
    sc = [74, 77, 79, 81, 84, 86, 89, 93, 96]
    for i in range(70):
        tt = 1.5 + 6.4 * r.random() ** 0.9
        m.add(sfx.bell(sfx.note(int(r.choice(sc))), 2.2), tt, r.uniform(0.012, 0.03), r.uniform(-0.9, 0.9), rev=0.85)
    for i, tt in enumerate(np.arange(2.0, 8.0, 0.6)):                  # slow rising arpeggio
        m.add(sfx.bell(sfx.note([62, 65, 69, 74, 77, 81][i % 6] + (0 if tt < 4.5 else -4)), 2.0), tt, 0.035, (-0.5, 0.5)[i % 2], rev=0.8)
    for tt in np.arange(2.2, 8.0, 1.2):                                # soft heartbeat
        m.add(sfx.lp(sfx.kick(0.5, 80, 38, k=22, dec=6), 200), tt, 0.28)
    # warp
    y, u = sfx.sweep(1.9, 180, 9500, 2.4); m.add(y * u ** 1.4, 7.9, 0.65, rev=0.3)
    m.add(sfx.glide(110, 1800, 1.8) * np.linspace(0.2, 1, int(1.8 * sfx.SR)) ** 2, 7.9, 0.22, rev=0.4)
    m.add(sfx.glide(165, 2700, 1.8) * np.linspace(0.1, 1, int(1.8 * sfx.SR)) ** 2, 7.9, 0.07, 0.4, rev=0.4)
    m.add(pad((43, 50, 55, 58, 62, 67), 1.9, 900, 1.0, 0.2, g=1.0) * 1.0, 7.9, 0.30, rev=0.4)
    tk, k = 8.0, 0.30
    while tk < 9.68:
        m.add(sfx.hat(0.05), tk, 0.10 + 0.25 * (tk - 8.0) / 1.7, r.uniform(-0.5, 0.5)); tk += k; k *= 0.88
    m.add(sfx.hp(sfx.noise(0.9), 2000) * np.linspace(0, 1, int(0.9 * sfx.SR)) ** 3, 8.8, 0.22)
    m.add(sfx.kick(0.8, 120, 38, k=14, dec=4), 9.7, 0.7)           # flash thump
    m.mute(9.74, 9.80)                                             # suck-out
    # converge: inward rush, per-letter chimes as the word locks in
    y, u = sfx.sweep(1.6, 9000, 300, 1.0)
    m.add(y * np.sin(np.pi * np.linspace(0.05, 0.85, len(y))) ** 1.5, 9.8, 0.16, rev=0.4)
    m.add(sfx.sub if False else sub(52, 31, 1.5, 0.3, 0.1), 9.82, 0.45)
    pent = [74, 77, 79, 81, 84, 86, 89, 91, 93, 96]
    cw = W_SIZE * 0.0
    for i in range(10):
        xn = (i + 0.5) / 10
        tt = T_CONV + 0.38 * xn + 1.05
        m.add(sfx.bell(sfx.note(pent[i]), 1.6), tt, 0.05, -0.7 + 1.4 * xn, rev=0.7)
        m.add(sfx.tock(2600 + 90 * i, 0.04), tt, 0.10, -0.7 + 1.4 * xn)
    # the lock: big hit
    m.add(sfx.kick(2.2, 90, 26, k=7, dec=1.6), T_LOCK, 1.1)
    m.add(sfx.thud(0.5), T_LOCK, 0.6)
    t = sfx.tt(3.5)
    m.add(sfx.hp(sfx.noise(3.5), 2500, 3) * np.exp(-t * 1.9), T_LOCK, 0.22, rev=0.7)
    m.add(sfx.lp(sfx.noise(3.0), 500) * np.exp(-sfx.tt(3.0) * 1.1), T_LOCK, 0.5, rev=0.5)
    m.add(pad((38, 50, 57, 62, 66, 69, 74), 5.2, 3400, 0.04, 2.8, g=1.0), T_LOCK, 0.20, rev=0.7)
    m.add(sub(36.7, 36.7, 4.6, 0.05, 2.0), T_LOCK, 0.6)
    for j, nn in enumerate((86, 90, 93, 98)):
        m.add(sfx.bell(sfx.note(nn), 3.5), T_LOCK + 0.02 * j, 0.07, (-0.6, -0.2, 0.2, 0.6)[j], rev=0.8)
    # tagline
    for j, (nn, tt) in enumerate(((86, 12.15), (93, 12.55), (98, 12.95))):
        m.add(sfx.bell(sfx.note(nn), 3.0), tt, 0.06, (-0.3, 0.3, 0)[j], rev=0.85)
    m.master(path, rt=3.2, wet=0.38, drive=1.1, fade=0.7)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "32_galaxy", make_audio)
