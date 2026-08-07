#!/usr/bin/env python3
"""18 · TIME SLICE — slit-scan: every strip of the frame shows a different moment."""
from kit import *

DUR, FPS = 8.0, 60
BG, CREAM, RED, BLUE = rgb("#0D0D10"), rgb("#F4EFE4"), rgb("#FF4A2E"), rgb("#3D6BFF")
BANDS = 150

def source(c, t):
    """the scene being sliced: a spinning word, an orbit, a stripe field"""
    c.set_source_rgb(*BG); c.paint()
    for k in range(9):
        y = (k * 140 + t * 220) % 1260 - 90
        c.set_source_rgba(*BLUE, 0.35); c.rectangle(0, y, W, 34); c.fill()
    a = t * 2.6
    amp = eio_cubic(prog(t, 0.6, 1.6)) * (1 - eio_cubic(prog(t, 6.2, 7.0)))
    c.set_source_rgb(*RED); c.arc(W / 2 + 470 * math.cos(a), H / 2 + 260 * math.sin(a), 90, 0, 2 * math.pi); c.fill()
    c.save(); c.translate(W / 2 + 330 * amp * math.sin(t * 1.9), H / 2); c.rotate(1.1 * amp * math.sin(t * 2.3)); s = 1 + 0.18 * amp * math.sin(t * 3.1); c.scale(s, s)
    font(c, "URW Gothic", 380, True); w = text_w(c, "TIME", -10)
    plain(c, "TIME", -w / 2, 135, 380, CREAM, face="URW Gothic", bold=True, track=-10); c.restore()

def delay_mode(t):
    """returns (kind, amount in seconds)"""
    if t < 1.2: return "rows", 0.0
    if t < 3.6: return "rows", 1.4 * eio_cubic(prog(t, 1.2, 2.4))
    if t < 5.4: return "cols", 1.4
    if t < 7.0: return "rings", 1.4 * (1 - eio_cubic(prog(t, 6.4, 7.0)))
    return "rows", 0.0

def draw(c, t):
    kind, amt = delay_mode(t)
    if amt < 1e-3:
        source(c, t); return
    for b in range(BANDS):
        u = b / (BANDS - 1)
        c.save()
        if kind == "rows":
            h = H / BANDS; c.rectangle(0, b * h, W, h + 1)
        elif kind == "cols":
            w = W / BANDS; c.rectangle(b * w, 0, w + 1, H)
        else:
            R = 1150 * (b + 1) / BANDS; r0 = 1150 * b / BANDS
            c.arc(W / 2, H / 2, R + 1, 0, 2 * math.pi); c.new_sub_path(); c.arc_negative(W / 2, H / 2, r0, 2 * math.pi, 0)
        c.clip(); source(c, t - u * amt); c.restore()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    if t > 7.0:
        a = prog(t, 7.1, 7.6)
        plain(c, "time slice", W / 2, 940, 46, CREAM, face="C059", italic=True, align="center", alpha=a)
    return finish(arr(s), n, paper=0, grain_amt=3.0, vignette=0.25).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for k, b in enumerate(np.arange(0.0, 8.0, 0.5)): m.add(sfx.tock(2200 if k % 2 else 1700, 0.05), b, 0.3, (-0.3, 0.3)[k % 2])
    for b in np.arange(1.2, 7.0, 0.5): m.add(sfx.kick(0.4, 100, 40), b, 0.45)
    for t0, d in ((1.2, 1.2), (3.6, 0.6), (5.4, 0.8)):
        y, u = sfx.sweep(d, 4000, 300, 1.0); m.add(y * u ** 2, t0, 0.35, rev=0.3)       # reverse swell
        m.add(sfx.glide(800, 120, d), t0, 0.12, rev=0.3)
    T_ = sfx.tt(5.8)
    drone = (np.sin(2 * np.pi * 110 * T_) + np.sin(2 * np.pi * 110.7 * T_ * (1 + 0.002 * np.sin(T_ * 2)))) * np.minimum(1, T_) * np.minimum(1, (5.8 - T_))
    m.add(sfx.lp(drone, 900), 1.2, 0.06, rev=0.4)
    m.add(sfx.bell(sfx.note(81), 2.0), 7.0, 0.1, rev=0.5)
    m.master(path, rt=1.4, wet=0.25)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "18_time_slice", make_audio)
