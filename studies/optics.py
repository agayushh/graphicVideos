#!/usr/bin/env python3
"""OPTICS — an op-art study. Warped stripes, moiré, a vortex, and a word that only exists while it moves."""
from fxlib import *
import sfx

DUR, FPS = 10.0, 60
PAPER = np.array([0.91, 0.94, 0.95], np.float32) * 255     # BGR
BLACK = np.array([0.06, 0.06, 0.065], np.float32) * 255

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
X, Y = xx - W / 2, yy - H / 2
R = np.sqrt(X * X + Y * Y) + 1e-3
TH = np.arctan2(Y, X)

def band(phase, k=5.0): return 0.5 + 0.5 * np.tanh(k * np.sin(phase))

def look_mask():
    s, c = new_ctx(); font(c, "URW Gothic", 560, True); w = text_w(c, "LOOK", -10)
    plain(c, "LOOK", W / 2 - w / 2, H / 2 + 200, 560, (1, 1, 1), face="URW Gothic", bold=True, track=-10)
    return arr(s)[:, :, 0] > 127
LOOK = look_mask()

def warp(t):
    duty = eo_cubic(prog(t, 0.0, 0.45))
    bx = lerp(-1300, 1300, eio_cubic(prog(t, 0.55, 2.45)))
    disp = 85 * np.exp(-((X - bx) ** 2 + (Y * 1.3) ** 2) / (2 * 230 ** 2))
    disp += 14 * prog(t, 0.3, 1.0) * np.sin(X / 130 - t * 4.5)
    ph = 2 * np.pi * (Y + disp) / 30
    return 0.5 + 0.5 * np.tanh(5 * (np.sin(ph) - (1 - duty)))

def moire(t):
    c1 = (-230 + 130 * math.sin(1.3 * t), 70 * math.cos(t * 1.1))
    c2 = (230 * math.cos(0.9 * t), -50 + 40 * math.sin(1.7 * t))
    r1 = np.sqrt((X - c1[0]) ** 2 + (Y - c1[1]) ** 2); r2 = np.sqrt((X - c2[0]) ** 2 + (Y - c2[1]) ** 2)
    return 0.5 + 0.5 * np.tanh(4 * np.sin(2 * np.pi * r1 / 26) * np.sin(2 * np.pi * r2 / 26) * 2.2)

def vortex(t):
    tw = 9 * eio_cubic(prog(t, 5.0, 7.3))
    a = 12 * TH + tw * np.log(R / 60)
    b = 9 * np.log(R / 40) - (t - 5.0) * 6
    ga = np.sqrt(12 ** 2 + tw ** 2) / R; gb = 9 / R        # phase change per pixel -> exact 1px edges
    sa = np.clip(np.sin(a) / (ga * 1.2), -1, 1); sb = np.clip(np.sin(b) / (gb * 1.2), -1, 1)
    return 0.5 + 0.5 * sa * sb

def hidden(t):
    s = 110 * eio_cubic(prog(t, 7.55, 9.1))          # ends on a whole number of periods: word vanishes
    sh = np.where(LOOK, s, -s)
    return band(2 * np.pi * (X + sh) / 22, 6)

def frame_val(t):
    if t < 2.85:
        v = warp(t)
        if t > 2.45:
            rad = 1300 * eio_expo(prog(t, 2.45, 2.85))
            v = np.where(R < rad, moire(t), v)
            v = np.where(np.abs(R - rad) < 5, 1.0, v)
        return v
    if t < 5.25:
        v = moire(t)
        if t > 4.85:
            sw = -math.pi + 2 * math.pi * eio_cubic(prog(t, 4.85, 5.25))
            v = np.where(TH < sw, vortex(t), v)
        return v
    if t < 7.5: return vortex(t)
    v = hidden(t)
    if t > 9.2:
        rad = 1300 * (1 - eio_expo(prog(t, 9.2, 9.6)))
        v = np.where(R < rad, v, 0.0)
        v = np.maximum(v, (R < 10 * prog(t, 9.45, 9.6)).astype(np.float32))
    return v

def render_frame(n):
    t = n / FPS
    v = frame_val(t)[..., None]
    img = PAPER + (BLACK - PAPER) * v
    if t > 9.5:
        s, c = new_ctx(); a = prog(t, 9.55, 9.85)
        plain(c, "optics", W / 2, 655, 80, (1, 1, 1), face="C059", italic=True, align="center", alpha=a)
        plain(c, "AN  OP-ART  STUDY  —  NO. 4", W / 2, 705, 20, (1, 1, 1), face="Nimbus Sans", track=5,
              align="center", alpha=prog(t, 9.7, 9.95))
        m = arr(s)[:, :, :1] / 255
        img = img * (1 - m * 0.8) + BLACK * m * 0.8
    return finish(img, n, paper=0.15, grain_amt=2.0, vignette=0.0).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); T_ = sfx.tt(DUR)
    for b in np.arange(0.0, 9.2, 0.5): m.add(sfx.kick(0.4, 110, 42, 25, 9, 0.15), b, 0.7)
    for b in np.arange(0.0, 9.2, 0.125): m.add(sfx.hat(0.03, 160), b, 0.05 + 0.04 * (b % 0.5 == 0.25), 0.3)
    y, u = sfx.sweep(2.0, 300, 3000, 1.0)                 # follows the lens across the screen, L → R
    sig = y * np.sin(np.pi * u) ** 2
    for k in range(10):
        seg = slice(int(len(sig) * k / 10), int(len(sig) * (k + 1) / 10))
        m.add(sig[seg], 0.55 + 1.9 * k / 10, 0.18, -0.9 + 1.8 * k / 9)
    seg = sfx.tt(2.4)                                    # acoustic moiré: two tones a few Hz apart
    beat = (np.sin(2 * np.pi * 220 * seg) + np.sin(2 * np.pi * 223.5 * seg) + 0.5 * np.sin(2 * np.pi * 330 * seg)
            + 0.5 * np.sin(2 * np.pi * 334 * seg)) * np.minimum(1, seg / 0.2) * np.minimum(1, (2.4 - seg) / 0.3)
    m.add(beat, 2.6, 0.06, rev=0.3)
    for b in np.arange(5.5, 7.5, 1.0): m.add(sfx.clap(), b, 0.35, rev=0.2)
    m.add(sfx.glide(110, 880, 2.4, 0.01), 5.05, 0.1, rev=0.3)
    for n_ in (69, 72, 76, 81): m.add(sfx.bell(sfx.note(n_), 1.6), 7.5, 0.06, rev=0.4)
    m.add(sfx.bass(sfx.note(45), 1.5, 500), 7.5, 0.4)
    m.add(sfx.glide(900, 60, 0.45), 9.2, 0.3)
    m.add(sfx.tock(1800), 9.58, 0.5)
    m.add(sfx.bell(sfx.note(88), 2.0), 9.6, 0.07, rev=0.5)
    m.master(path, rt=1.3, wet=0.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "04_optics", make_audio)
