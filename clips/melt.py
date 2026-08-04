#!/usr/bin/env python3
"""17 · MELT — liquid type: drops merge into a word, it drips, flows and sets."""
from kit import *
from scipy.ndimage import gaussian_filter, zoom, map_coordinates

DUR, FPS = 9.0, 60
CREAM = np.array(rgb("#F3EEE6")[::-1], np.float32) * 255
C1, C2 = np.array(rgb("#FF6A2B")[::-1], np.float32), np.array(rgb("#FF3D8B")[::-1], np.float32)
HW, HH = W // 2, H // 2
WORDS = ["melt", "flow", "form."]

def mask(word):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, HW, HH); c = cairo.Context(s)
    font(c, "URW Gothic", 230, True); w = text_w(c, word)
    c.set_source_rgb(1, 1, 1); c.move_to(HW / 2 - w / 2, HH / 2 + 80); c.show_text(word); s.flush()
    return np.ndarray((HH, HW, 4), np.uint8, s.get_data())[:, :, 0].astype(np.float32) / 255
MASKS = [mask(w) for w in WORDS]
YY, XX = np.mgrid[0:HH, 0:HW].astype(np.float32)

r_ = random.Random(3)
DROPS = [(r_.uniform(300, 660), r_.uniform(-300, -40), r_.uniform(18, 34), r_.uniform(0.0, 0.5)) for _ in range(22)]
def drips_for(m, seed):
    """drip origins along the bottoms of the letters"""
    rr = random.Random(seed); bottom = (m[:-6] > 0.5) & (m[6:] < 0.5)
    ys, xs = np.nonzero(bottom); out = []
    for _ in range(9):
        k = rr.randrange(len(xs)); out.append((xs[k], ys[k], rr.uniform(0.0, 0.8), rr.uniform(40, 110)))
    return out
DRIPS = drips_for(MASKS[0], 1)

def field(t):
    # word weights
    a = 1 - prog(t, 2.6, 3.6); c3 = prog(t, 5.6, 6.6); b = 1 - a - c3
    m = MASKS[0] * a + MASKS[1] * max(0, b) + MASKS[2] * c3
    # morph blur: soft in the middle of a change, crisp when settled
    soft = max(math.sin(math.pi * prog(t, 2.6, 3.6)), math.sin(math.pi * prog(t, 5.6, 6.6)))
    sig = 2.0 + 13 * soft + 6 * (1 - prog(t, 0.6, 1.4)) - 1.2 * prog(t, 6.6, 7.0)
    form = eo_cubic(prog(t, 0.4, 1.3))
    f = gaussian_filter(m, max(0.8, sig)) * form
    # falling drops that merge into the first word
    for (x, y0, r, d) in DROPS:
        p = prog(t, d, d + 0.9)
        if p <= 0 or p >= 1: continue
        y = lerp(y0, HH / 2, eio_cubic(p)); rr = r * (1 - 0.6 * p)
        f += np.exp(-((XX - x) ** 2 + (YY - y) ** 2) / (2 * rr ** 2)) * (1 - p) * 0.9
    # drips hanging off "melt"
    if a > 0:
        for (x, y, d, L) in DRIPS:
            p = prog(t, 1.2 + d, 2.4 + d)
            if p <= 0: continue
            ly = y + L * eo_cubic(p); w = 5 + 3 * (1 - p)
            f += np.exp(-((XX - x) ** 2) / (2 * w ** 2)) * ((YY > y) & (YY < ly)) * 0.75 * a
            f += np.exp(-((XX - x) ** 2 + (YY - ly) ** 2) / (2 * (w * 1.5) ** 2)) * 0.8 * a
    # "flow" ripples sideways
    if b > 0.05:
        dx = 10 * math.sin(t * 2) * np.sin(YY / 18 + t * 5) * b
        f = map_coordinates(f, [YY, XX + dx], order=1, mode="nearest")
    return f

def render_frame(n):
    t = n / FPS
    f = zoom(field(t), 2, order=1)
    edge = np.clip((f - 0.42) / 0.06, 0, 1)
    gy, gx = np.gradient(gaussian_filter(f, 3))
    shade = np.clip(0.55 + 6.5 * (-gx * 0.6 - gy * 0.8), 0, 1.4)[..., None]
    spec = np.clip((-gx * 0.5 - gy * 0.85) * 26 - 0.55, 0, 1)[..., None] ** 2
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    base = (C1 * (1 - yy) + C2 * yy) * 255
    liquid = base * (0.62 + 0.45 * shade) + 255 * spec * 0.85
    shadow = gaussian_filter(np.clip((zoom(field(max(0, t)), 2, order=1) - 0.42) / 0.06, 0, 1), 18)
    shadow = np.roll(shadow, 22, axis=0)[..., None]
    img = CREAM * (1 - 0.22 * shadow)
    img = img * (1 - edge[..., None]) + liquid * edge[..., None]
    if t > 7.2:
        s, c = new_ctx()
        plain(c, "A  LIQUID  TYPE  STUDY", W / 2, 900, 20, (1, 1, 1), face="Nimbus Sans", track=6, align="center",
              alpha=prog(t, 7.2, 7.7))
        mm = arr(s)[:, :, :1] / 255; img = img * (1 - mm * 0.55)
    return finish(img, n, paper=0.15, grain_amt=2.0, vignette=0.12).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for (x, y0, r, d) in DROPS: m.add(sfx.glide(300 + r * 10, 1400, 0.09), d + 0.85, 0.06, (x / HW) * 2 - 1, rev=0.3)
    for (x, y, d, L) in DRIPS: m.add(sfx.glide(500, 1800, 0.08), 2.2 + d, 0.05, (x / HW) * 2 - 1, rev=0.4)
    for t0 in (2.6, 5.6):
        y, u = sfx.sweep(1.0, 150, 1200, 1.0); m.add(y * np.sin(np.pi * u) * 0.8, t0, 0.3, rev=0.3)
    for k, ch in enumerate(([53, 57, 60, 64], [50, 53, 57, 60], [46, 50, 53, 57], [48, 52, 55, 60])):
        for n_ in ch: m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 2.6), 2200), 0.6 + k * 2.1, 0.05, rev=0.4)
        m.add(sfx.bass(sfx.note(ch[0] - 12), 1.8, 350), 0.6 + k * 2.1, 0.3)
    m.add(sfx.bell(sfx.note(84), 2.0), 6.6, 0.1, rev=0.5)
    m.master(path, rt=1.6, wet=0.3)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "17_melt", make_audio)
