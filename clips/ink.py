#!/usr/bin/env python3
"""21 · INK — drops bloom in water, curl into tendrils, then the ink finds a word."""
from kit import *
from scipy.ndimage import gaussian_filter, zoom, map_coordinates

DUR, FPS = 9.0, 60
HW, HH = W // 2, H // 2
WATER = np.array(rgb("#F3F1EC")[::-1], np.float32) * 255
INK_D, INK_L = np.array(rgb("#14205A")[::-1], np.float32) * 255, np.array(rgb("#5C7BD6")[::-1], np.float32) * 255
DROPS = [(0.25, 620, 300, 1.0), (0.8, 1260, 420, 0.8), (1.4, 900, 700, 1.1)]   # t, x, y, size (full-res px)

def noise_half(seed, scale): return noise_field(seed, scale, (HH, HW))
PADN = 320
def noise_big(seed, scale): return noise_field(seed, scale, (HH + PADN, HW + PADN))
NX1, NY1, NX2, NY2 = noise_big(61, 60), noise_big(62, 60), noise_big(63, 14), noise_big(64, 14)
def win(a, oy, ox): return a[oy:oy + HH, ox:ox + HW]
RIDGE = noise_half(65, 22); RIDGE2 = noise_half(66, 9)
YY, XX = np.mgrid[0:HH, 0:HW].astype(np.float32)

def word_mask():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, HW, HH); c = cairo.Context(s)
    font(c, "Z003", 330, False, True); w = text_w(c, "drift")
    c.set_source_rgb(1, 1, 1); c.move_to(HW / 2 - w / 2, HH / 2 + 90); c.show_text("drift"); s.flush()
    return gaussian_filter(np.ndarray((HH, HW, 4), np.uint8, s.get_data())[:, :, 0].astype(np.float32) / 255, 2.5)
WORD = word_mask()

def density(t):
    # domain warp: two octaves of scrolling noise, stronger while the ink is blooming
    flow = 1 - 0.75 * eio_cubic(prog(t, 4.0, 6.2))
    o1, o2 = int(t * 9), int(t * 23)
    dx = (win(NX1, 0, o1) * 70 + win(NX2, o2, 0) * 24) * flow
    dy = (win(NY1, o1, 0) * 70 + win(NY2, 0, o2) * 24) * flow
    qx, qy = XX + dx, YY + dy
    d = np.zeros((HH, HW), np.float32)
    for t0, x, y, sz in DROPS:
        if t < t0: continue
        age = t - t0
        R = 260 * sz * (1 - math.exp(-age * 0.9)) + 6
        rr = np.sqrt((qx - x / 2) ** 2 + (qy - y / 2) ** 2)
        ring = np.exp(-((rr - R * 0.62) / (R * 0.22)) ** 2) * 0.9 + np.exp(-(rr / (R * 0.4)) ** 2) * (0.8 * math.exp(-age * 0.3))
        d += ring * min(1, age * 4) * (1 - 0.6 * eio_cubic(prog(t, 4.0, 6.2)))
    # filaments: ridged noise, carried by the same flow
    fil = map_coordinates(RIDGE, [qy, qx], order=1, mode='mirror'); fil2 = map_coordinates(RIDGE2, [qy * 1.0, qx * 1.0], order=1, mode='mirror')
    ridge = (1 - np.abs(fil)) ** 5 * 0.8 + (1 - np.abs(fil2)) ** 7 * 0.6
    d = d * (0.45 + 1.1 * ridge)
    k = eio_cubic(prog(t, 4.0, 6.2))
    if k > 0:
        w = map_coordinates(WORD, [YY + dy * 0.25, XX + dx * 0.25], order=1, mode="constant")
        d = d * (1 - 0.88 * k) + w * 1.7 * k
    return d

def render_frame(n):
    t = n / FPS
    d = zoom(density(t), 2, order=1)
    edge = np.clip(d - gaussian_filter(d, 6), 0, None)
    a = np.clip(d + edge * 1.8, 0, 1.6)
    tone = np.clip(a / 1.4, 0, 1)[..., None]
    ink = INK_L * (1 - tone) + INK_D * tone
    cover = (1 - np.exp(-a * 2.2))[..., None]
    img = WATER * (1 - cover) + ink * cover
    if t > 7.0:
        s, c = new_ctx()
        plain(c, "AN  INK  STUDY", W / 2, 960, 20, (1, 1, 1), face="Nimbus Sans", track=6, align="center", alpha=prog(t, 7.0, 7.5))
        m = arr(s)[:, :, :1] / 255; img = img * (1 - m * 0.5)
    return finish(img, n, paper=0.3, grain_amt=2.0, vignette=0.12).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for t0, x, y, sz in DROPS:
        m.add(sfx.glide(250, 1500, 0.12), t0, 0.25, (x / W) * 2 - 1, rev=0.5)
        m.add(sfx.lp(sfx.noise(0.4), 600) * np.exp(-sfx.tt(0.4) * 8), t0 + 0.02, 0.3, (x / W) * 2 - 1)
    T_ = sfx.tt(DUR)
    pad = sum(np.sin(2 * np.pi * sfx.note(n_) * T_ * (1 + 0.003 * np.sin(T_ * 0.7 + n_))) for n_ in (45, 52, 57, 60, 64))
    m.add(sfx.lp(pad, 1200) * np.minimum(1, T_ / 1.5) * 0.02, 0, 1.0, rev=0.6)
    for k, n_ in enumerate((76, 72, 79, 76, 81, 79, 84)): m.add(sfx.rhodes(sfx.note(n_), 2.0), 1.6 + k * 0.75, 0.05, (-0.3, 0.3)[k % 2], rev=0.5)
    y, u = sfx.sweep(2.2, 200, 2000, 1.0); m.add(y * np.sin(np.pi * u) * 0.6, 4.0, 0.2, rev=0.5)
    m.add(sfx.bell(sfx.note(88), 2.5), 6.2, 0.08, rev=0.6)
    m.master(path, rt=2.4, wet=0.35, drive=1.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "21_ink", make_audio)
