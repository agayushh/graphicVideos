#!/usr/bin/env python3
"""31 · IRIS — 12s 3D film. A glossy thin-film blob breathes on the beat, shatters into bevelled cubes that
re-form as a tunnel the camera flies through, then collapses into one small glowing sphere and a wordmark."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, zoom

DUR, FPS = 12.0, 60
BEAT = 0.5                                    # 120 bpm
FOCAL = 1500.0
CAM_D0 = 5.6
T_SHATTER, T_ASM, T_COLLAPSE, T_END = 4.0, 4.75, 9.35, 10.0
INK, WHITE, GREY = rgb("#06060D"), rgb("#F2F1F6"), rgb("#8C8CA3")

# ───────────────────────── small maths ─────────────────────────
def nrm(v): v = np.asarray(v, np.float32); return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)
def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, k): return a + (b - a) * k

_ST = np.array([0, .3, .6, 1.0])
_PC = np.array([(0.10, 0.88, 1.0), (0.42, 0.36, 1.0), (1.0, 0.22, 0.72), (1.0, 0.74, 0.26)], np.float32)
def pal(u):
    """iridescent cyan -> violet -> magenta -> gold ramp, u wraps"""
    u = np.mod(u, 2.0); u = np.where(u > 1.0, 2.0 - u, u)
    return np.stack([np.interp(u, _ST, _PC[:, i]) for i in range(3)], -1).astype(np.float32)

# ───────────────────────── studio environment ─────────────────────────
def _frame(centre, upv=(0, 1, 0)):
    c = nrm(centre); r = nrm(np.cross(np.asarray(upv, np.float32), c)); u = np.cross(c, r); return c, r, u
LIGHTS = [  # centre, half-width, half-height, edge, colour*intensity
    (_frame((-0.50, 0.62, -0.60)), 0.55, 0.40, 0.16, np.array((1.00, 0.95, 0.90), np.float32) * 3.4),    # key softbox
    (_frame((-0.97, 0.05, 0.30)), 0.10, 0.85, 0.07, np.array((0.35, 0.95, 1.00), np.float32) * 3.2),     # cyan strip
    (_frame((0.97, 0.05, 0.26)), 0.10, 0.85, 0.07, np.array((1.00, 0.40, 0.88), np.float32) * 3.0),      # magenta strip
    (_frame((0.70, -0.10, -0.70)), 0.50, 0.60, 0.30, np.array((0.60, 0.70, 1.00), np.float32) * 0.55),   # cool fill
    (_frame((0.0, 1.0, 0.08), (0, 0, 1)), 0.75, 0.55, 0.30, np.array((0.8, 0.85, 1.0), np.float32) * 0.55),  # overhead
    (_frame((0.0, -0.55, 0.83)), 0.70, 0.12, 0.10, np.array((1.00, 0.78, 0.40), np.float32) * 1.5),      # gold kicker
]
BASE_LO, BASE_HI = np.array((0.018, 0.020, 0.040), np.float32), np.array((0.060, 0.062, 0.130), np.float32)
def env(d):
    y = d[:, 1]; up = smooth(-0.35, 0.9, y)[:, None]
    out = BASE_LO * (1 - up) + BASE_HI * up
    for (c, r, u), hw, hh, ed, col in LIGHTS:
        cz = d @ c; ta = (d @ r) / np.maximum(cz, 0.05); tb = (d @ u) / np.maximum(cz, 0.05)
        m = smooth(hw + ed, hw - ed, np.abs(ta)) * smooth(hh + ed, hh - ed, np.abs(tb)) * (cz > 0.05)
        out = out + m[:, None] * col
    return out

# ───────────────────────── blob (displaced sphere, ray-marched) ─────────────────────────
def disp(n, t):
    x, y, z = n[:, 0], n[:, 1], n[:, 2]
    return (0.38 * np.sin(2.1 * x + 1.3 * y + 0.9 * t + 0.3) + 0.30 * np.sin(1.7 * y - 2.4 * z - 0.7 * t + 1.9)
            + 0.22 * np.sin(2.6 * z + 1.1 * x + 1.2 * t + 4.0) + 0.10 * np.sin(4.3 * x - 3.7 * y + 2.9 * z + 0.5 * t))

def pulse(t, rate=BEAT, k=8.0):
    return math.exp(-(t % rate) * k)

def blob_params(t):
    ramp = prog(t, 0.2, 1.6); tens = prog(t, 0.0, 4.0)
    pl = pulse(t) * (0.35 + 0.65 * ramp)
    if t > 3.0: pl = max(pl, 0.7 * pulse(t, BEAT / 2, 10.0) * prog(t, 3.0, 3.6))
    intro = eo_back(prog(t, 0.0, 1.8), 1.2)
    R = (0.50 + 0.50 * intro) * (1 + 0.022 * math.sin(math.pi * t) + 0.05 * pl)
    A = 0.12 + 0.09 * tens + 0.09 * pl
    return R, A, pl

def render_blob(cam, center, R, A, tp, scale=0.9, expo=1.0, glow=0.0, hue=0.0):
    """-> (x0, y0, bgr(h,w,3) 0-255+, alpha(h,w)) or None"""
    eye, fwd, right, up = cam
    cv = np.asarray(center, np.float32) - eye; zc = float(cv @ fwd)
    if zc < 0.3: return None
    sx = W / 2 + FOCAL * float(cv @ right) / zc; sy = H / 2 - FOCAL * float(cv @ up) / zc
    Rb = R * (1 + A * 1.05) + 0.03; dist = float(np.linalg.norm(cv))
    rp = Rb * FOCAL / math.sqrt(max(zc * zc - Rb * Rb, 0.05)) + 4
    x0, x1 = int(max(0, sx - rp)), int(min(W, sx + rp + 1)); y0, y1 = int(max(0, sy - rp)), int(min(H, sy + rp + 1))
    w, h = x1 - x0, y1 - y0
    if w < 3 or h < 3: return None
    wl, hl = max(2, int(math.ceil(w * scale))), max(2, int(math.ceil(h * scale)))
    px = (x0 + (np.arange(wl, dtype=np.float32) + 0.5) * w / wl); py = (y0 + (np.arange(hl, dtype=np.float32) + 0.5) * h / hl)
    PX, PY = np.meshgrid(px, py)
    d = (fwd * FOCAL)[None, None] + right[None, None] * (PX - W / 2)[..., None] - up[None, None] * (PY - H / 2)[..., None]
    d = (d / np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3).astype(np.float32)
    M = d.shape[0]; oc = (eye - np.asarray(center, np.float32)).astype(np.float32)
    b = d @ oc; c0 = float(oc @ oc) - Rb * Rb; disc = b * b - c0
    ok = disc > 0; sq = np.sqrt(np.maximum(disc, 0)); t = np.where(ok, -b - sq, 0).astype(np.float32); t1 = np.where(ok, -b + sq, 0)
    pixang = 1.0 / (FOCAL * scale * (w / wl))
    hit = np.zeros(M, bool); dmin = np.full(M, 9.0, np.float32)
    act = np.nonzero(ok)[0]
    ctr = np.asarray(center, np.float32)
    def f_at(P):
        r = np.linalg.norm(P, axis=1); return r - R * (1 + A * disp(P / r[:, None], tp))
    for _ in range(60):
        if act.size == 0: break
        P = oc + d[act] * t[act, None]
        f = f_at(P)
        dmin[act] = np.minimum(dmin[act], f / (t[act] * pixang + 1e-6))
        h_ = f < 6e-4; hit[act[h_]] = True
        t[act] += np.clip(f * 0.8, 1e-3, 0.5)
        keep = (~h_) & (t[act] < t1[act])
        act = act[keep]
    cov = np.where(hit, 1.0, np.clip(1.0 - dmin, 0, 1) * ok).astype(np.float32)
    col = np.zeros((M, 3), np.float32)
    hi = np.nonzero(hit)[0]
    if hi.size:
        P = oc + d[hi] * t[hi, None]; e = 4e-3
        g = np.zeros_like(P)
        for s in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)):
            sv = np.array(s, np.float32); g += sv * f_at(P + sv * e)[:, None]
        n = nrm(g); dd = d[hi]; v = -dd
        ndv = np.clip((n * v).sum(1), 0, 1)
        Rf = dd - 2 * (dd * n).sum(1, keepdims=True) * n
        E = env(Rf.astype(np.float32))
        fres = 0.10 + 0.90 * (1 - ndv) ** 4
        Dn = disp(nrm(P), tp)
        u = (0.10 + hue + 1.25 * (1 - ndv) ** 0.85 + 0.55 * Dn + 0.05 * tp + 0.22 * n[:, 1])
        film = pal(u)
        key = LIGHTS[0][0][0]
        dk = np.clip((n @ key) * 0.5 + 0.5, 0, 1) ** 2
        rim = (1 - ndv) ** 2.5
        body = film * (0.07 + 0.42 * dk[:, None]) + film * rim[:, None] * 0.55
        refl = E * (0.30 + 0.34 * film + 0.9 * fres[:, None])
        col[hi] = (body + refl) * 255 * expo
    rgb_ = (col * cov[:, None]).reshape(hl, wl, 3); a = cov.reshape(hl, wl)
    big = zoom(np.concatenate([rgb_, a[..., None]], -1), (h / hl, w / wl, 1), order=1, grid_mode=True, mode="nearest")[:h, :w]
    a_ = np.clip(big[..., 3], 1e-4, 1.0)
    bgr = (big[..., :3] / a_[..., None])[..., ::-1]
    return x0, y0, bgr.astype(np.float32), a_.astype(np.float32)

# ───────────────────────── camera ─────────────────────────
_TS = np.linspace(0, DUR, 7201)
def _speed(t): return 12.5 * eio_cubic(prog(t, 5.4, 7.0)) * (1 - eio_cubic(prog(t, 9.0, 10.2)))
_Z = np.concatenate([[0], np.cumsum([_speed(x) for x in _TS[1:]]) / 600.0])
def z_cam(t): return -(CAM_D0 - 0.5) + float(np.interp(t, _TS, _Z))

def cam_state(t):
    tn = prog(t, 0, 4.0)
    psi = 0.52 * (1 - eio_cubic(tn)); D = CAM_D0 - 0.5 * eo_cubic(tn)
    eyeA = np.array([D * math.sin(psi), 0.30 + 0.12 * math.sin(0.5 * t), -D * math.cos(psi)], np.float32)
    fl = prog(t, 5.0, 6.2)
    sw = fl * (1 - prog(t, 9.6, 10.2))
    zc = z_cam(t)
    eyeF = np.array([0.20 * math.sin(1.3 * t) * sw, 0.15 * math.sin(1.7 * t + 1) * sw, zc], np.float32)
    b = eio_cubic(prog(t, 4.0, 5.6))
    eye = eyeA * (1 - b) + eyeF * b
    tgtF = np.array([0.5 * eyeF[0], 0.5 * eyeF[1], zc + 6], np.float32)
    tgt = tgtF * b
    tgt = tgt + np.array([0, -0.10 * (1 - b), 0], np.float32)
    for t0, amp in ((T_SHATTER, 0.10), (T_END, 0.07)):
        if t > t0:
            k = math.exp(-(t - t0) * 7) * amp * (1 + 0.3 * (t - t0) * 0)
            tgt = tgt + np.array([k * math.sin(63 * (t - t0)), k * math.cos(51 * (t - t0)), 0], np.float32) * (1 if t0 == T_SHATTER else 0.6)
    fwd = nrm(tgt - eye)
    roll = 0.10 * math.sin(0.9 * (t - 5)) * prog(t, 5.5, 6.5) * (1 - prog(t, 9.4, 10.2))
    r0 = nrm(np.cross(np.array([0, 1, 0], np.float32), fwd)); u0 = np.cross(fwd, r0)
    cr, sr = math.cos(roll), math.sin(roll)
    return eye, fwd, (cr * r0 + sr * u0).astype(np.float32), (cr * u0 - sr * r0).astype(np.float32)

def project(P, cam):
    eye, fwd, right, up = cam
    q = P - eye; zc = q @ fwd
    zs = np.maximum(zc, 1e-3)
    return W / 2 + FOCAL * (q @ right) / zs, H / 2 - FOCAL * (q @ up) / zs, zc

# ───────────────────────── cubes ─────────────────────────
NC, NRING, NCOL = 640, 40, 16
RS, RZ0, RZ1 = 2.6, 2.5, 2.5 + 1.3 * (NRING - 1)
G = np.random.default_rng(31)
def _fib(n):
    i = np.arange(n) + 0.5; phi = np.arccos(1 - 2 * i / n); th = math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1).astype(np.float32)
N0 = nrm(_fib(NC) + G.normal(0, 0.035, (NC, 3)).astype(np.float32))
_R4, _A4, _ = blob_params(T_SHATTER)
P0 = N0 * (_R4 * (1 + _A4 * disp(N0, T_SHATTER)))[:, None]
S0 = G.uniform(0.15, 0.22, NC).astype(np.float32)
S1 = (0.60 * G.uniform(0.88, 1.12, NC)).astype(np.float32)
V0 = G.uniform(2.8, 9.5, NC).astype(np.float32)
DIR = nrm(N0 + G.normal(0, 0.25, (NC, 3)))
AX = nrm(G.normal(0, 1, (NC, 3))); OM = G.uniform(1.5, 7.0, NC).astype(np.float32)
Q0 = nrm(G.normal(0, 1, (NC, 4)))
PH = G.uniform(0, 1, NC).astype(np.float32)
EMIT = (G.uniform(0, 1, NC) < 0.075).astype(np.float32)
ARC = nrm(G.normal(0, 1, (NC, 3))) * G.uniform(0.6, 2.2, NC)[:, None].astype(np.float32)
# slot assignment: sweep around the z axis so paths don't tangle
_az = np.arctan2(P0[:, 1], P0[:, 0]); _o = np.argsort(_az)
SLOT_J, SLOT_K = np.zeros(NC, int), np.zeros(NC, int)
for j in range(NCOL):
    grp = _o[j * NRING:(j + 1) * NRING]; grp = grp[np.argsort(P0[grp, 2])]
    SLOT_J[grp] = j; SLOT_K[grp] = np.arange(NRING)
ZK = RZ0 + 1.3 * SLOT_K.astype(np.float32)
DLY_A = (0.70 * SLOT_K / (NRING - 1)).astype(np.float32)
PH = (PH * 0.25 + 1.6 * SLOT_J / NCOL + 0.01 * SLOT_K) % 2.0

FACES = []                                    # (normal, 4 corner offsets)
for a in range(3):
    for s in (-1, 1):
        b_, c_ = [i for i in range(3) if i != a]
        quad = []
        for (u, v) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = np.zeros(3); p[a] = s * 0.5; p[b_] = u * 0.5; p[c_] = v * 0.5; quad.append(p)
        nv = np.zeros(3); nv[a] = s; FACES.append((nv, np.array(quad)))
FN = np.array([f[0] for f in FACES], np.float32); FV = np.array([f[1] for f in FACES], np.float32)   # (6,3),(6,4,3)

def qmul(a, b):
    return np.stack([a[:, 0] * b[:, 0] - a[:, 1] * b[:, 1] - a[:, 2] * b[:, 2] - a[:, 3] * b[:, 3],
                     a[:, 0] * b[:, 1] + a[:, 1] * b[:, 0] + a[:, 2] * b[:, 3] - a[:, 3] * b[:, 2],
                     a[:, 0] * b[:, 2] - a[:, 1] * b[:, 3] + a[:, 2] * b[:, 0] + a[:, 3] * b[:, 1],
                     a[:, 0] * b[:, 3] + a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1] + a[:, 3] * b[:, 0]], 1)
def q2m(q):
    w, x, y, z = q[:, 0], q[:, 1], q[:, 2], q[:, 3]
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                     2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)

def slot_pos(t):
    th = 2 * np.pi * SLOT_J / NCOL + (SLOT_K % 2) * np.pi / NCOL + 0.12 * t + 0.035 * ZK
    r = RS + 0.16 * np.sin(0.35 * ZK + 1.2 * t) + 0.10 * pulse(t) * (t > 6.0)
    return np.stack([r * np.cos(th), r * np.sin(th), ZK], 1).astype(np.float32), th.astype(np.float32)

def P_target(t):
    return np.array([0.0, 110.0 / FOCAL * 5.0, z_cam(t) + 5.0], np.float32)

def cube_state(t):
    tau = max(t - T_SHATTER, 0.0)
    drag = 2.0
    ps = P0 + DIR * (V0 * ((1 - math.exp(-drag * tau)) / drag + 0.12 * tau))[:, None]
    th_s = OM * ((1 - math.exp(-1.5 * tau)) / 1.5 + 0.25 * tau)
    qs = qmul(np.concatenate([np.cos(th_s / 2)[:, None], AX * np.sin(th_s / 2)[:, None]], 1), Q0)
    slot, ths = slot_pos(t)
    qslot = np.stack([np.cos(ths / 2), np.zeros(NC), np.zeros(NC), np.sin(ths / 2)], 1).astype(np.float32)
    u = np.clip((t - T_ASM - DLY_A) / 0.9, 0, 1); e = (np.where(u < .5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2)).astype(np.float32)
    pos = ps * (1 - e[:, None]) + slot * e[:, None] + ARC * (np.sin(np.pi * e) * 0.9)[:, None]
    dq = (qs * qslot).sum(1, keepdims=True); qs2 = np.where(dq < 0, -qs, qs)
    q = nrm(qs2 * (1 - e[:, None]) + qslot * e[:, None])
    size = S0 + (S1 - S0) * e
    em = EMIT.copy(); cc = np.zeros(NC, np.float32)
    if t > T_COLLAPSE - 0.01:
        P = P_target(t)
        dly = 0.28 * np.clip(np.linalg.norm(pos - P, axis=1) / 40, 0, 1)
        x = np.clip((t - T_COLLAPSE - dly) / 0.62, 0, 1); cc = (np.where(x < .5, 4 * x ** 3, 1 - (-2 * x + 2) ** 3 / 2)).astype(np.float32)
        rel = pos - P; ang = 1.7 * cc; ca, sa = np.cos(ang), np.sin(ang)
        rel2 = np.stack([rel[:, 0] * ca - rel[:, 1] * sa, rel[:, 0] * sa + rel[:, 1] * ca, rel[:, 2]], 1)
        pos = P + rel2 * (1 - cc)[:, None]
        size = size * (1 - cc) ** 1.5
    return pos, q2m(q), size, em, cc, e

def cube_wave(z, t):
    """a bright pulse that rushes down the tunnel on every beat in the fly-through"""
    out = np.zeros_like(z)
    if not (6.0 <= t <= 9.6): return out
    k0 = int(t / BEAT)
    for k in range(k0, k0 - 3, -1):
        tb = k * BEAT
        if tb < 6.0 or tb > 9.5: continue
        front = z_cam(t) + 4 + 48 * (t - tb)
        out += np.exp(-((z - front) / 2.6) ** 2) * math.exp(-(t - tb) * 0.9)
    return out

LK = nrm((-0.4, 0.8, -0.45))
FOG = np.array([0.020, 0.022, 0.050], np.float32)
def cube_faces(t, cam, focus):
    pos, Rm, size, em, cc, e = cube_state(t)
    eye, fwd, right, up = cam
    cz = (pos - eye) @ fwd
    alive = (size > 0.012) & (cz > 0.35)
    idx = np.nonzero(alive)[0]
    if idx.size == 0: return None
    pos, Rm, size, em, cc, ph, cz = pos[idx], Rm[idx], size[idx], em[idx], cc[idx], PH[idx], cz[idx]
    wv = cube_wave(ZK[idx], t)
    verts = np.einsum("nij,fkj->nfki", Rm, FV) * size[:, None, None, None] + pos[:, None, None, :]   # N,6,4,3
    nw = np.einsum("nij,fj->nfi", Rm, FN)
    fc = verts.mean(2)
    vis = ((nw * (fc - eye)).sum(2) < 0) & (np.min(((verts - eye) @ fwd), axis=2) > 0.25)
    ni, fi = np.nonzero(vis)
    if ni.size == 0: return None
    cen = fc[ni, fi]; nn = nw[ni, fi]; V4 = verts[ni, fi]
    X, Y, Z = project(V4.reshape(-1, 3), cam)
    X, Y = X.reshape(-1, 4), Y.reshape(-1, 4)
    on = (X.max(1) > -50) & (X.min(1) < W + 50) & (Y.max(1) > -50) & (Y.min(1) < H + 50)
    ni, fi, cen, nn, X, Y = ni[on], fi[on], cen[on], nn[on], X[on], Y[on]
    if ni.size == 0: return None
    v = eye - cen; d = np.linalg.norm(v, axis=1); v = v / d[:, None]
    ndv = np.abs((nn * v).sum(1)); dz = (cen - eye) @ fwd
    diff = np.clip(nn @ LK, 0, 1)
    head = ndv / (1 + 0.018 * d * d)
    u = ph[ni] + 0.85 * (1 - ndv) ** 0.8 + 0.02 * cen[:, 2] + 0.04 * t
    film = pal(u)
    lit = 0.07 + 0.60 * diff + 0.55 * head
    film = film ** 1.1
    Hh = nrm(LK[None] + v); spec = np.clip((nn * Hh).sum(1), 0, 1) ** 40 * 1.3
    glow = (em[ni] * (0.8 + 0.5 * np.sin(3 * t + 9 * ph[ni])) + 0.55 * wv[ni] * (0.3 + em[ni]) + 0.7 * cc[ni])[:, None]
    face = film * lit[:, None] + spec[:, None] * 0.8 + film * glow
    edge = film * (0.30 + 0.75 * lit[:, None]) + 0.05 + spec[:, None] * 0.5 + film * glow * 1.3
    fk = (1 - np.exp(-(d / 24.0) ** 1.5))[:, None]
    face = face * (1 - fk) + FOG * fk; edge = edge * (1 - fk * 0.9) + FOG * fk * 0.9
    band = np.where(dz < 0.55 * focus, 2, np.where(dz > 2.3 * focus, 0, 1))
    order = np.argsort(-dz)
    return X[order], Y[order], np.clip(face[order], 0, 1.3), np.clip(edge[order], 0, 1.3), band[order]

def blur(x, sigma):
    k = 2 if sigma < 6 else 4
    s = x.reshape(H // k, k, W // k, k, x.shape[2]).mean((1, 3))
    s = gaussian_filter(s, (sigma / k, sigma / k, 0))
    ys = (np.arange(H) + 0.5) / k - 0.5; xs = (np.arange(W) + 0.5) / k - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, s.shape[0] - 2); fy = np.clip(ys - y0, 0, 1)[:, None, None].astype(np.float32)
    x0 = np.clip(np.floor(xs).astype(int), 0, s.shape[1] - 2); fx = np.clip(xs - x0, 0, 1)[None, :, None].astype(np.float32)
    r = s[y0] * (1 - fy) + s[y0 + 1] * fy
    return r[:, x0] * (1 - fx) + r[:, x0 + 1] * fx

def draw_cubes(img, t, focus):
    sub = int(os.environ.get("IRIS_SUB", 10))
    shutter = 0.75 / FPS
    acc = [None, None, None]
    for k in range(sub):
        tk = t + ((k + 0.5) / sub - 0.5) * shutter if sub > 1 else t
        tk = min(max(tk, 0), DUR)
        res = cube_faces(tk, cam_state(tk), focus)
        if res is None: continue
        X, Y, face, edge, band = res
        surfs, ctxs = [], []
        for b in range(3):
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_GOOD)
            c.set_line_join(cairo.LINE_JOIN_ROUND); surfs.append(s); ctxs.append(c)
        used = [False] * 3
        Xl, Yl, fl, el, bl = X.tolist(), Y.tolist(), face.tolist(), edge.tolist(), band.tolist()
        for i in range(len(Xl)):
            b = bl[i]; c = ctxs[b]; used[b] = True
            xs, ys = Xl[i], Yl[i]
            c.move_to(xs[0], ys[0]); c.line_to(xs[1], ys[1]); c.line_to(xs[2], ys[2]); c.line_to(xs[3], ys[3]); c.close_path()
            c.set_source_rgb(*el[i]); c.fill()
            cx, cy = (xs[0] + xs[1] + xs[2] + xs[3]) / 4, (ys[0] + ys[1] + ys[2] + ys[3]) / 4
            ex = max(abs(xs[0] - xs[2]), abs(ys[0] - ys[2]))
            if ex > 5:
                kq = 0.87
                c.move_to(cx + (xs[0] - cx) * kq, cy + (ys[0] - cy) * kq); c.line_to(cx + (xs[1] - cx) * kq, cy + (ys[1] - cy) * kq)
                c.line_to(cx + (xs[2] - cx) * kq, cy + (ys[2] - cy) * kq); c.line_to(cx + (xs[3] - cx) * kq, cy + (ys[3] - cy) * kq)
                c.close_path()
                if ex > 16:
                    f0 = fl[i]; gp = cairo.LinearGradient(xs[0], ys[0], xs[2], ys[2])
                    gp.add_color_stop_rgb(0, min(f0[0] * 1.25 + 0.05, 1.3), min(f0[1] * 1.25 + 0.05, 1.3), min(f0[2] * 1.25 + 0.05, 1.3))
                    gp.add_color_stop_rgb(0.55, *f0); gp.add_color_stop_rgb(1, f0[0] * 0.55, f0[1] * 0.55, f0[2] * 0.55)
                    c.set_source(gp)
                else: c.set_source_rgb(*fl[i])
                c.fill()
        for b in range(3):
            if used[b]:
                surfs[b].flush(); a = np.ndarray((H, W, 4), np.uint8, surfs[b].get_data()).astype(np.float32)
                acc[b] = a if acc[b] is None else acc[b] + a
    for b, sg in ((0, 3.2), (1, 0), (2, 8.0)):
        if acc[b] is None: continue
        L = acc[b] / sub
        if sg: L = blur(L, sg)
        img = img * (1 - L[..., 3:4] / 255) + L[..., :3]
    return img

# ───────────────────────── backdrop ─────────────────────────
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_cache = {}
def studio_bg():
    if "s" not in _cache:
        v = _yy / H
        base = np.array((0.030, 0.031, 0.058), np.float32) * (1 - v[..., None]) + np.array((0.052, 0.050, 0.092), np.float32) * smooth(0.0, 0.64, v)[..., None]
        base = base * (1 - 0.55 * smooth(0.62, 1.0, v)[..., None])                         # floor falls to charcoal
        hz = np.exp(-((v - 0.63) / 0.018) ** 2)[..., None] * np.array((0.045, 0.045, 0.085), np.float32)   # soft horizon line
        r = np.sqrt(((_xx - W / 2) / 760) ** 2 + ((_yy - H * 0.47) / 560) ** 2)
        halo = np.exp(-r ** 2 * 1.5)[..., None] * np.array((0.105, 0.095, 0.235), np.float32)
        halo2 = np.exp(-(((_xx - W * 0.66) / 600) ** 2 + ((_yy - H * 0.34) / 380) ** 2))[..., None] * np.array((0.02, 0.05, 0.075), np.float32)
        _cache["s"] = ((base + hz + halo + halo2) * 255).astype(np.float32)[..., ::-1].copy()
    return _cache["s"]

def tunnel_bg():
    if "t" not in _cache:
        r = np.sqrt(((_xx - W / 2) / 900) ** 2 + ((_yy - H / 2) / 600) ** 2)
        _cache["t"] = ((np.array((0.016, 0.017, 0.038), np.float32) + np.exp(-r ** 2 * 3)[..., None] * np.array((0.05, 0.045, 0.10), np.float32)) * 255)[..., ::-1].copy()
    return _cache["t"]

def end_bg(cy):
    r = np.sqrt(((_xx - W / 2) / 760) ** 2 + ((_yy - cy) / 520) ** 2)
    base = np.array((0.026, 0.027, 0.050), np.float32) + np.exp(-r ** 2 * 1.7)[..., None] * np.array((0.085, 0.075, 0.19), np.float32)
    return (base * 255)[..., ::-1].copy()

def add_glow(img, cx, cy, r, col_bgr, amt, power=1.6):
    R = int(min(max(r * 18, 20), 1500))
    x0, x1, y0, y1 = max(0, int(cx - R)), min(W, int(cx + R)), max(0, int(cy - R)), min(H, int(cy + R))
    if x1 <= x0 or y1 <= y0: return
    d2 = ((_xx[y0:y1, x0:x1] - cx) ** 2 + (_yy[y0:y1, x0:x1] - cy) ** 2) / (r * r)
    img[y0:y1, x0:x1] += (amt / (1 + d2) ** power)[..., None] * (np.array(col_bgr, np.float32) / 255)

def add_ring(img, cx, cy, r0, wd, amt, col_bgr):
    R = int(r0 + wd * 5); R = min(R, 2400)
    x0, x1, y0, y1 = max(0, int(cx - R)), min(W, int(cx + R)), max(0, int(cy - R)), min(H, int(cy + R))
    if x1 <= x0 or y1 <= y0: return
    rr = np.sqrt((_xx[y0:y1, x0:x1] - cx) ** 2 + (_yy[y0:y1, x0:x1] - cy) ** 2)
    img[y0:y1, x0:x1] += (amt * np.exp(-((rr - r0) / wd) ** 2))[..., None] * (np.array(col_bgr, np.float32) / 255)

def draw_bokeh(img, t, amt):
    if amt <= 0.01: return img
    g = np.random.default_rng(8); s, c = new_ctx()
    for i in range(34):
        x0, y0, r = g.uniform(0, W), g.uniform(0, H), g.uniform(8, 46); ph, col = g.uniform(0, 6.3), pal(g.uniform(0, 1))
        x = (x0 + 24 * math.sin(0.4 * t + ph)) % W; y = (y0 - 14 * t * g.uniform(0.3, 1) + 12 * math.sin(0.3 * t + ph)) % H
        a = g.uniform(0.035, 0.10) * amt * (0.6 + 0.4 * math.sin(0.7 * t + ph * 2))
        c.arc(x, y, r, 0, 6.3); c.set_source_rgba(*col, a); c.fill()
        c.arc(x, y, r, 0, 6.3); c.set_source_rgba(*col, a * 1.4); c.set_line_width(1.4); c.stroke()
    return overlay(img, s)

# ───────────────────────── frame ─────────────────────────
def tonemap(x):
    k = 200.0
    return np.where(x < k, x, k + 55.0 * np.tanh((x - k) / 55.0))

def sphere_stage(img, t):
    """the far light of the tunnel -> approaches and becomes the small glowing sphere"""
    g = eio_cubic(prog(t, 8.7, T_END))
    if t < 5.6: return img
    cam = cam_state(t)
    far = np.array([0, 0, 64.0], np.float32); Pt = P_target(t)
    Gp = far * (1 - g) + Pt * g
    X, Y, Z = project(Gp[None], cam); cx, cy, zc = float(X[0]), float(Y[0]), float(Z[0])
    if zc < 0.3: return img
    rw = 0.24 * (1 + 0.5 * (1 - g))
    rpx = rw * FOCAL / zc
    fade_in = prog(t, 5.6, 7.0)
    beat = pulse(t) if t > T_END else 0.0
    breath = 1 + 0.06 * math.sin(2 * math.pi * (t - T_END) / 2.0) * prog(t, T_END, 11)
    hit = math.exp(-(t - T_END) * 5.0) if t >= T_END else 0.0
    add_glow(img, cx, cy, max(rpx * 2.4, 3) * breath, (150, 225, 255), 190 * fade_in * (0.55 + 0.45 * g) + 220 * hit, 1.9)
    add_glow(img, cx, cy, max(rpx * 8, 8) * breath, (255, 150, 150), 70 * fade_in, 1.5)
    if rpx > 5:
        rb = render_blob(cam, Gp, rw * breath, 0.05, t * 0.7, scale=1.0, expo=1.15, hue=0.2)
        if rb is not None:
            x0, y0, bgr, a = rb; hh, ww = a.shape
            core = (1.0 - np.clip(np.hypot(*np.meshgrid(np.linspace(-1, 1, ww), np.linspace(-1, 1, hh))), 0, 1)) ** 1.5
            bgr = bgr + core[..., None] * np.array((255, 235, 215), np.float32) * 0.9 * g
            img[y0:y0 + hh, x0:x0 + ww] = img[y0:y0 + hh, x0:x0 + ww] * (1 - a[..., None]) + bgr * a[..., None]
        add_glow(img, cx, cy, rpx * 0.7, (240, 245, 255), 70 * g + 160 * hit, 2.2)
    return img

def render_frame(n):
    t = n / FPS
    dk1 = eio_cubic(prog(t, 4.2, 5.6)); dk2 = eio_cubic(prog(t, 9.9, 10.9))
    bg = studio_bg() * (1 - dk1) + tunnel_bg() * dk1
    if dk2 > 0: bg = bg * (1 - dk2) + end_bg(H / 2 - 110) * dk2
    img = bg.copy()
    cam = cam_state(t)
    # floor shadow + coloured pool under the blob
    if t < T_SHATTER + 0.8:
        R, A, pl = blob_params(t)
        k = 1 - prog(t, T_SHATTER, T_SHATTER + 0.3)
        sx = 300 * R; sy = 34 * R
        m = np.exp(-(((_xx - W / 2) / sx) ** 2 + ((_yy - H * 0.815) / sy) ** 2))
        img *= (1 - 0.55 * k * m)[..., None]
        img += (k * m * 0.5 * np.exp(-((_yy - H * 0.80) / 22) ** 2))[..., None] * np.array((205, 110, 130), np.float32) * 0.25
    img = draw_bokeh(img, t, 1.0 - prog(t, 4.0, 5.0))
    if t < T_SHATTER:
        R, A, pl = blob_params(t)
        rb = render_blob(cam, (0, 0, 0), R, A, t, expo=prog(t, 0.0, 0.9) ** 1.5)
        if rb is not None:
            x0, y0, bgr, a = rb; hh, ww = a.shape
            add_glow(img, W / 2, H / 2, 280 * R, (255, 160, 110), 30 * (0.6 + pl))
            img[y0:y0 + hh, x0:x0 + ww] = img[y0:y0 + hh, x0:x0 + ww] * (1 - a[..., None]) + bgr * a[..., None]
    else:
        tt = t - T_SHATTER
        X, Y, Z = project(np.zeros((1, 3), np.float32), cam)
        if tt < 1.4:                                   # core light, shock ring
            add_glow(img, float(X[0]), float(Y[0]), 120 + 380 * eo_expo(tt / 0.8), (255, 215, 190), 95 * math.exp(-tt * 3.6), 1.5)
            add_ring(img, float(X[0]), float(Y[0]), 40 + 1500 * eo_expo(prog(tt, 0, 1.0)), 5 + 26 * tt, 150 * math.exp(-tt * 3.0), (255, 225, 120))
    if T_SHATTER <= t < T_END - 0.05:
        focus = mix(CAM_D0 - 0.5, 9.0, eio_cubic(prog(t, 4.5, 6.0)))
        img = draw_cubes(img, t, focus)
    if t >= 5.6: img = sphere_stage(img, t)
    if t >= T_SHATTER and t < T_SHATTER + 0.6:
        f = math.exp(-(t - T_SHATTER) * 22)
        img = img + f * 230 * np.exp(-(((_xx - W / 2) / 900) ** 2 + ((_yy - H / 2) / 600) ** 2))[..., None]
    if t >= T_END:
        tt = t - T_END
        add_ring(img, W / 2, H / 2 - 110, 30 + 900 * eo_expo(prog(tt, 0, 1.1)), 4 + 14 * tt, 110 * math.exp(-tt * 3.6), (255, 215, 160))
    img = bloom(img, threshold=175, amount=1.0, radii=(4, 16))
    img = tonemap(img)
    # type
    if t > 10.3:
        s, c = new_ctx()
        w = text_w(c, "IRIS", 56)
        e = eo_expo(prog(t, 10.45, 11.5))
        a = prog(t, 10.45, 11.0)
        trk = 56 + 26 * (1 - e)
        gr = cairo.LinearGradient(W / 2 - 230, 0, W / 2 + 230, 0)
        gr.add_color_stop_rgb(0, 0.80, 0.97, 1.0); gr.add_color_stop_rgb(0.5, 0.97, 0.95, 1.0); gr.add_color_stop_rgb(1, 1.0, 0.86, 0.95)
        font(c, "URW Gothic", 112, True); wd = text_w(c, "IRIS", trk)
        x = W / 2 - wd / 2
        for k_, ch in enumerate("IRIS"):
            adv = c.text_extents(ch).x_advance
            pa = eo_expo(prog(t, 10.45 + 0.07 * k_, 11.15 + 0.07 * k_))
            c.save(); c.move_to(x + 4 * (1 - pa), 700 + 14 * (1 - pa)); c.text_path(ch); c.clip()
            c.set_source(gr); c.paint_with_alpha(pa); c.restore()
            x += adv + trk
        endcard_line(c, "Light, bent.", 770, 28, GREY, t, 11.0, face="Nimbus Sans", bold=False, italic=True, track=6)
        img = overlay(img, s)
    return finish(img, n, grain_amt=2.6, vignette=0.30).tobytes()

# ───────────────────────── audio ─────────────────────────
def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(31)
    B = BEAT
    n_ = sfx.note
    roots = [41, 45, 38, 34, 36, 41]
    chords = [(53, 57, 60, 64, 67), (57, 60, 64, 67, 71), (50, 57, 60, 64, 69), (46, 53, 58, 62, 65), (48, 55, 60, 64, 67), (53, 57, 60, 64, 67)]
    pad = lambda ns, t0, d, g: [m.add(sfx.lp(sfx.rhodes(n_(x), d), 2200), t0 + 0.02 * i, g, pan=(-0.5, 0.5, -0.2, 0.3, 0.0)[i % 5], rev=0.65) for i, x in enumerate(ns)]
    # sub drone swell into the shatter
    t = sfx.tt(4.0); env_ = prog_arr(t, 0, 3.9) ** 1.5
    m.add(np.sin(2 * np.pi * n_(29) * t) * env_ * 0.55 + np.sin(2 * np.pi * n_(41) * t) * env_ * 0.12, 0.0, 0.55)
    pad(chords[0], 0.0, 2.8, 0.05); pad(chords[1], 2.0, 2.8, 0.05)
    # breathing pulse on every beat, growing
    for k, b in enumerate(np.arange(0.5, 3.9, B)):
        g_ = 0.12 + 0.3 * b / 4
        m.add(sfx.lp(sfx.kick(0.5, 95, 42, 24, 6.5, 0.05), 600), b, g_)
        m.add(sfx.bell(n_(int(r.choice([84, 88, 91, 95]))), 1.8), b + 0.01, 0.03 + 0.012 * k, r.uniform(-.7, .7), rev=0.8)
    for b in np.arange(3.0, 3.9, B / 2): m.add(sfx.tock(2600, 0.04), b, 0.22)
    y, u = sfx.sweep(2.0, 300, 9000, 2.5); m.add(y * u ** 2.2, 2.0, 0.22)
    m.add(sfx.glide(300, 1800, 2.0), 2.0, 0.035)
    m.mute(3.93, 3.998)
    # shatter
    m.add(sfx.thud(0.9), 4.0, 0.75); m.add(sfx.kick(0.9, 110, 36, 18, 3.5, 0.3), 4.0, 0.75)
    t = sfx.tt(2.2); m.add(np.sin(2 * np.pi * n_(29) * t) * np.exp(-t * 1.6) * 0.7, 4.0, 0.7)
    m.add(sfx.whoosh(1.4, 400, 11000), 3.98, 0.32)
    m.add(sfx.hp(sfx.crackle(1.2, 260), 3000), 4.0, 0.18, rev=0.5)
    for _ in range(70):
        tt_ = 4.0 + 1.3 * r.beta(1, 3)
        m.add(sfx.bell(n_(int(r.choice([84, 88, 91, 93, 96, 100, 103, 108]))), 0.7), tt_, r.uniform(0.02, 0.07), r.uniform(-1, 1), rev=0.6)
    pad(chords[2], 4.0, 2.8, 0.05)
    # re-assembly: ticks accelerate into the tunnel
    for i, b in enumerate(np.arange(4.75, 6.3, B / 4)):
        m.add(sfx.tock(1500 + 60 * i, 0.04), b, 0.16 + 0.004 * i, (-0.5, 0.5)[i % 2], rev=0.2)
    y, u = sfx.sweep(1.5, 250, 7000, 2.0); m.add(y * u ** 2, 4.75, 0.18)
    for i, nn in enumerate((72, 76, 79, 83, 84, 88)): m.add(sfx.bell(n_(nn), 1.4), 4.9 + i * B / 2, 0.06, (-0.6, 0.6)[i % 2], rev=0.7)
    # fly-through
    pad(chords[3], 6.0, 2.8, 0.06); pad(chords[4], 8.0, 2.4, 0.06)
    m.add(sfx.whoosh(3.6, 150, 9000), 5.8, 0.30)
    for b in np.arange(6.0, 9.5, B):
        m.add(sfx.lp(sfx.kick(0.42, 150, 48, 30, 8, 0.3), 1800), b, 0.55)
        m.add(sfx.hat(0.05), b + B / 2, 0.10, 0.3)
        m.add(sfx.whoosh(0.5, 400, 6000), b - 0.05, 0.08, (-0.7, 0.7)[int(b / B) % 2], rev=0.3)
    for i, b in enumerate(np.arange(6.0, 9.5, B / 2)):
        bar = min(int(b / 2), 5)
        m.add(sfx.bass(n_(roots[bar] + (0, 0, 12, 0)[i % 4]), 0.26, 500), b, 0.34)
    for i, b in enumerate(np.arange(6.0, 9.4, B / 4)):
        bar = min(int(b / 2), 5); ch = chords[bar]
        m.add(sfx.marimba(n_(ch[(i * 3 + i // 4) % len(ch)] + 24), 0.4), b, 0.035, (-0.5, 0.5)[i % 2], rev=0.55)
        if i % 4 == 2: m.add(sfx.hat(0.04), b, 0.05, 0.4)
    # collapse into a point
    y, u = sfx.sweep(0.7, 9000, 200, 1.0); m.add(y * np.sin(np.pi * u * 0.5), 9.3, 0.22)
    m.add(sfx.glide(3200, 140, 0.7), 9.3, 0.05)
    m.mute(9.96, 9.998)
    m.add(sfx.thud(0.8), 10.0, 0.55); t = sfx.tt(2.5); m.add(np.sin(2 * np.pi * n_(29) * t) * np.exp(-t * 1.4) * 0.6, 10.0, 0.6)
    m.add(sfx.bell(n_(96), 4.0), 10.0, 0.16, rev=0.8); m.add(sfx.bell(n_(84), 4.0), 10.0, 0.11, -0.3, rev=0.8)
    m.add(sfx.bell(n_(91), 4.0), 10.02, 0.07, 0.3, rev=0.8)
    pad(chords[5], 10.0, 2.2, 0.075)
    for i, nn in enumerate((88, 91, 93, 96)): m.add(sfx.bell(n_(nn), 2.4), 10.5 + i * 0.5, 0.05 - 0.007 * i, (-0.4, 0.4)[i % 2], rev=0.85)
    m.add(sfx.whoosh(1.0, 300, 4000), 10.2, 0.07)
    m.master(path, rt=2.8, wet=0.38, drive=1.25, fade=0.9)

def prog_arr(t, a, b): return np.clip((t - a) / (b - a), 0, 1)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "31_iris", make_audio)
