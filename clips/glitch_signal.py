#!/usr/bin/env python3
"""20 · SIGNAL — glitch art: pixel sorting, block shifts, RGB split, VHS tracking, then a clean resolve."""
from kit import *

DUR, FPS = 8.0, 60
BG, CREAM, ACID, HOT = rgb("#08080A"), rgb("#F2F0EA"), rgb("#B6FF2E"), rgb("#FF2E88")

def word_for(t):
    if t < 2.2: return "SIGNAL"
    if t < 3.3: return "S1GN4L"
    if t < 4.9: return "NOISE"
    return "CLEAR"

def glitch_amount(t):
    if t < 0.8: return 0.0
    if t < 4.9: return 0.25 + 0.75 * prog(t, 0.8, 4.6) + 0.3 * (math.sin(t * 13) > 0.6)
    return 1.6 * (1 - eio_cubic(prog(t, 4.9, 5.6)))

def base(c, t):
    c.set_source_rgb(*BG); c.paint()
    clear = t >= 4.9
    g = cairo.LinearGradient(0, 0, W, 0)
    g.add_color_stop_rgb(0, *(ACID if not clear else CREAM)); g.add_color_stop_rgb(1, *(HOT if not clear else CREAM))
    c.set_source(g); c.rectangle(0, 760, W * (0.2 + 0.8 * prog(t, 0.0, 1.0)), 16); c.fill()
    wd = word_for(t)
    font(c, "URW Gothic", 300, True); w = text_w(c, wd, -6)
    plain(c, wd, W / 2 - w / 2, 640, 300, CREAM, face="URW Gothic", bold=True, track=-6)
    plain(c, "CH 04" if not clear else "SIGNAL RESTORED", 160, 900, 20, (0.6, 0.6, 0.6), face="Cascadia Mono", track=4)
    plain(c, f"{int(t * 30) % 100:02d}:{int(t * 60) % 60:02d}", W - 160, 900, 20, (0.6, 0.6, 0.6), face="Cascadia Mono", track=4, align="right")

def pixel_sort(img, rows, x0, x1, thresh):
    seg = img[rows, x0:x1]
    lum = seg.mean(-1)
    for i in range(seg.shape[0]):
        m = lum[i] > thresh
        if m.sum() < 4: continue
        idx = np.nonzero(m)[0]; a, b = idx[0], idx[-1] + 1
        order = np.argsort(lum[i, a:b])
        seg[i, a:b] = seg[i, a:b][order]
    img[rows, x0:x1] = seg

def render_frame(n):
    t = n / FPS; g = glitch_amount(t)
    s, c = new_ctx(); base(c, t); img = arr(s)
    r = np.random.default_rng(n * 7 + 1)
    if g > 0:
        burst = r.random() < 0.25 * g
        # block displacement
        for _ in range(int(6 + 18 * g * burst + 4 * g)):
            y = r.integers(0, H - 20); h = r.integers(6, 30 + int(60 * g)); dx = int(r.normal(0, 60 * g))
            img[y:y + h] = np.roll(img[y:y + h], dx, axis=1)
        # pixel sorting in bands
        for _ in range(int(2 + 5 * g)):
            y = r.integers(200, 820); h = r.integers(10, 60); x0 = r.integers(0, W // 2); x1 = min(W, x0 + r.integers(300, 1100))
            pixel_sort(img, slice(y, y + h), x0, x1, 40 + 80 * r.random())
        # RGB split
        sh = int(4 + 22 * g * (1.5 if burst else 1))
        img[:, :, 2] = np.roll(img[:, :, 2], sh, axis=1); img[:, :, 0] = np.roll(img[:, :, 0], -sh, axis=1)
        img[:, :, 1] = np.roll(img[:, :, 1], int(sh * 0.4), axis=0)
        # VHS tracking band rolling down
        ty = int((t * 340) % (H + 200)) - 100
        band = slice(max(0, ty), min(H, ty + 40))
        img[band] = np.roll(img[band], int(30 * g), axis=1) * 0.75 + 35 * g
        # noise burst frames
        if burst and r.random() < 0.12:
            img = img * 0.8 + r.normal(90, 60, (H, W, 1)).astype(np.float32) * 0.2 * min(1, g)
    # scanlines (always, faint)
    img[::3] *= 0.86
    if t > 6.3:
        s2, c2 = new_ctx()
        plain(c2, "a glitch study", W / 2, 1010, 34, (1, 1, 1), face="C059", italic=True, align="center", alpha=prog(t, 6.4, 6.9))
        m = arr(s2)[:, :, :1] / 255; img = img * (1 - m) + 220 * m
    return finish(img, n, paper=0, grain_amt=4.0, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(5)
    for b in np.arange(0.0, 4.9, 0.5): m.add(sfx.kick(0.35, 120, 40), b, 0.5)
    for b in np.arange(0.25, 4.9, 0.25): m.add(sfx.hat(0.03, 160), b, 0.06, 0.3)
    for k in range(70):                                   # digital stutters and blips
        tk = r.uniform(0.8, 4.9)
        if r.random() < 0.5:
            f = r.uniform(400, 3000); d = r.uniform(0.02, 0.08)
            m.add(np.sign(np.sin(2 * np.pi * f * sfx.tt(d))) * 0.5, tk, 0.06 * (0.5 + tk / 5), r.uniform(-1, 1))
        else:
            m.add(sfx.bp(sfx.noise(0.06), 1500, 9000) * np.exp(-sfx.tt(0.06) * 40), tk, 0.15, r.uniform(-1, 1))
    for t0 in (2.2, 3.3): m.add(sfx.bp(sfx.noise(0.25), 200, 8000), t0, 0.35); m.add(sfx.glide(1500, 60, 0.3), t0, 0.2)
    m.add(sfx.bp(sfx.noise(0.6), 100, 10000) * np.linspace(1, 0, int(0.6 * sfx.SR)), 4.3, 0.5)
    m.add(sfx.thud(0.5), 4.9, 0.7)
    for n_ in (57, 64, 69, 72): m.add(sfx.bell(sfx.note(n_), 2.8), 4.95, 0.07, rev=0.5)
    m.add(sfx.lp(sfx.rhodes(sfx.note(45), 3.0), 800), 4.95, 0.2, rev=0.3)
    m.master(path, rt=1.6, wet=0.25, drive=1.4)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "20_signal", make_audio)
