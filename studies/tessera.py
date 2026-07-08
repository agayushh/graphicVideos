#!/usr/bin/env python3
"""TESSERA — a mosaic study. Tiles are laid by hand, flip, subdivide, then blow away."""
from fxlib import *
import sfx

DUR, FPS = 10.0, 60
PAPER = (0.937, 0.906, 0.855); TERRA = (0.80, 0.33, 0.22); TEAL = (0.12, 0.31, 0.35)
OCHRE = (0.89, 0.64, 0.22); INK = (0.11, 0.105, 0.10); SKY = (0.62, 0.77, 0.79); ROSE = (0.93, 0.70, 0.60)
T = 30; GX, GY = W // T, H // T          # 64 x 36 tiles
ST = 15; SX, SY = W // ST, H // ST       # 128 x 72 small tiles
SUN = (1180, 450)

# ── the three source pictures ──
def pic_landscape(c):
    g = cairo.LinearGradient(0, 0, 0, 640)
    g.add_color_stop_rgb(0, *SKY); g.add_color_stop_rgb(1, *ROSE); c.set_source(g); c.paint()
    c.set_source_rgb(*OCHRE); c.arc(*SUN, 175, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*PAPER); c.set_line_width(14); c.arc(*SUN, 225, 0, 2 * math.pi); c.stroke()
    for base, amp, fr, ph, col in ((640, 70, 0.004, 0.5, lerpc(TEAL, SKY, 0.45)), (720, 90, 0.0032, 2.0, TERRA),
                                   (830, 60, 0.005, 4.0, TEAL)):
        c.move_to(0, H)
        for x in range(0, W + 20, 20): c.line_to(x, base - amp * math.sin(x * fr + ph) - 30 * math.sin(x * fr * 2.7))
        c.line_to(W, H); c.close_path(); c.set_source_rgb(*col); c.fill()
    c.set_source_rgb(*INK); c.rectangle(0, 960, W, 120); c.fill()
    c.set_source_rgb(*OCHRE)
    for x in range(0, W, 120): c.rectangle(x + 30, 1000, 60, 30); c.fill()

def pic_words(c):
    c.set_source_rgb(*OCHRE); c.paint()
    font(c, "URW Gothic", 390, True); w = text_w(c, "piece")
    c.set_source_rgb(*INK); c.move_to(W / 2 - w / 2, 470); c.show_text("piece")
    font(c, "URW Gothic", 300, True); w = text_w(c, "by piece")
    c.set_source_rgb(*TERRA); c.move_to(W / 2 - w / 2, 840); c.show_text("by piece")

def pic_bauhaus(c):
    c.set_source_rgb(*PAPER); c.paint()
    c.set_source_rgb(*TERRA); c.move_to(0, H); c.arc(0, H, 760, -math.pi / 2, 0); c.close_path(); c.fill()
    c.set_source_rgb(*TEAL); c.arc(1460, 330, 250, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*OCHRE); c.arc(1460, 330, 120, 0, 2 * math.pi); c.fill()
    c.save(); c.rectangle(820, 0, 1100, H); c.clip(); c.set_source_rgb(*INK)
    for k in range(-10, 20):
        c.move_to(820 + k * 70, H); c.line_to(820 + k * 70 + 30, H); c.line_to(820 + k * 70 + 30 + 600, H - 600)
        c.line_to(820 + k * 70 + 600, H - 600); c.close_path(); c.fill()
    c.restore()
    c.set_source_rgb(*PAPER); c.rectangle(820, 0, 1100, 470); c.fill()
    c.set_source_rgb(*TEAL); c.arc(1460, 330, 250, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*OCHRE); c.arc(1460, 330, 120, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*INK)
    for i in range(6):
        for j in range(4): c.arc(180 + i * 70, 150 + j * 70, 14, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(*OCHRE); c.move_to(980, 1080); c.arc(980, 1080, 190, math.pi, 2 * math.pi); c.fill()

def render_pic(fn):
    s, c = new_ctx(); fn(c); return arr(s) / 255.0   # BGR floats

PA, PB, PC = render_pic(pic_landscape), render_pic(pic_words), render_pic(pic_bauhaus)
def sample(P, x, y, size=T):
    """Majority colour inside the tile, favouring ink so thin strokes (like an i-dot) survive."""
    xs = np.linspace(x - size * 0.42, x + size * 0.42, 6).astype(int).clip(0, W - 1)
    ys = np.linspace(y - size * 0.42, y + size * 0.42, 6).astype(int).clip(0, H - 1)
    px = P[np.ix_(ys, xs)].reshape(-1, 3)
    keys, idx, counts = np.unique(np.round(px * 20).astype(int), axis=0, return_inverse=True, return_counts=True)
    order = np.argsort(-counts)
    pick = order[0]
    if len(order) > 1 and counts[order[1]] >= 0.28 * len(px):
        lum = lambda k: (px[idx.ravel() == k].mean(0) * [0.11, 0.59, 0.3]).sum()
        pick = min(order[:2], key=lum)          # the darker / inkier one wins a close call
    b, g, r = px[idx.ravel() == pick].mean(0)
    return (r, g, b)

rng = np.random.default_rng(4)
CA = [[sample(PA, i * T + T / 2, j * T + T / 2) for j in range(GY)] for i in range(GX)]
# lettering set tile-by-tile, the way a mosaicist would (rows: 3 ascender, 7 x-height, 3 descender)
GLYPHS = {
 "p": ["......", "......", "......", "#####.", "##..##", "##..##", "##..##", "##..##", "##..##", "#####.", "##....", "##....", "##...."],
 "i": ["..", "##", "..", "##", "##", "##", "##", "##", "##", "##", "..", "..", ".."],
 "e": ["......", "......", "......", ".####.", "##..##", "##..##", "######", "##....", "##..##", ".####.", "......", "......", "......"],
 "c": ["......", "......", "......", ".####.", "##..##", "##....", "##....", "##....", "##..##", ".####.", "......", "......", "......"],
 "b": ["##....", "##....", "##....", "#####.", "##..##", "##..##", "##..##", "##..##", "##..##", "#####.", "......", "......", "......"],
 "y": ["......", "......", "......", "##..##", "##..##", "##..##", "##..##", "##..##", ".#####", "....##", "....##", "##..##", ".####."],
 " ": ["......"] * 13,
}
def set_words():
    grid = [[OCHRE for _ in range(GY)] for _ in range(GX)]
    for word, top, col in (("piece", 3, INK), ("by piece", 18, TERRA)):
        width = sum(len(GLYPHS[ch][0]) + 1 for ch in word) - 1
        x0 = (GX - width) // 2
        for ch in word:
            g = GLYPHS[ch]
            for r, row in enumerate(g):
                for k, cell in enumerate(row):
                    if cell == "#": grid[x0 + k][top + r] = col
            x0 += len(g[0]) + 1
    return grid
CB = set_words()
CC = [[sample(PC, i * ST + ST / 2, j * ST + ST / 2, ST) for j in range(SY)] for i in range(SX)]
VAR = rng.uniform(0.93, 1.06, (SX, SY)); ROT = rng.normal(0, 0.022, (SX, SY)); SZ = rng.uniform(0.88, 0.94, (SX, SY))
JIT = rng.uniform(0, 1, (SX, SY))

def t_lay(i, j): return 0.1 + ((i + (GY - 1 - j)) / (GX + GY)) * 2.1 + JIT[i, j] * 0.12
def t_flip(i, j):
    d = math.hypot(i * T + T / 2 - SUN[0], j * T + T / 2 - SUN[1]) / 1300
    return 3.35 + d * 1.25 + JIT[i, j] * 0.08
def t_split(i, j):
    d = math.hypot(i * T + T / 2 - 960, j * T + T / 2 - 540) / 1100
    return 6.1 + d * 1.3 + JIT[i, j] * 0.06
def t_blow(x, y, k): return 8.75 + (x / W) * 0.75 + k * 0.18

def shade(col, f): return tuple(min(1, max(0, c * f)) for c in col)

def tile(c, x, y, size, col, rot=0.0, scale=1.0, sx=1.0, shadow=2.0, alpha=1.0, glint=0.0):
    s = size * scale
    c.save(); c.translate(x, y); c.rotate(rot); c.scale(sx, 1)
    if shadow > 0:
        rr(c, -s / 2 + shadow * 0.6, -s / 2 + shadow, s, s, 3); c.set_source_rgba(0.15, 0.1, 0.05, 0.22 * alpha); c.fill()
    rr(c, -s / 2, -s / 2, s, s, 3)
    col = tuple(min(1, v + glint) for v in col)
    c.set_source_rgba(*col, alpha); c.fill()
    c.set_line_width(1.2)
    c.move_to(-s / 2 + 2, s / 2 - 2); c.line_to(-s / 2 + 2, -s / 2 + 2); c.line_to(s / 2 - 2, -s / 2 + 2)
    c.set_source_rgba(1, 1, 1, 0.16 * alpha); c.stroke()
    c.move_to(s / 2 - 2, -s / 2 + 2); c.line_to(s / 2 - 2, s / 2 - 2); c.line_to(-s / 2 + 2, s / 2 - 2)
    c.set_source_rgba(0, 0, 0, 0.18 * alpha); c.stroke()
    c.restore()

def rr(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()

def blow(t, x, y, k):
    """offset, rotation, scale, alpha for a tile carried off by the wind"""
    b = prog(t, t_blow(x, y, k), t_blow(x, y, k) + 0.9)
    if b <= 0: return 0, 0, 0, 1, 1
    e = b * b
    return e * (900 + 600 * k), e * (260 + 340 * k) - math.sin(b * 3) * 40 * k, e * 6 * (k - 0.5), 1 - 0.6 * e, 1 - b ** 3

def draw(c, t):
    c.set_source_rgb(*PAPER); c.paint()
    z = 1 + 0.035 * eo_cubic(prog(t, 0, 8.7))
    c.save(); c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2)
    sweep = lerp(-600, 2600, eio_cubic(prog(t, 7.4, 8.7)))
    for i in range(GX):
        for j in range(GY):
            x, y = i * T + T / 2, j * T + T / 2
            v, r0, sz = VAR[i * 2, j * 2], ROT[i * 2, j * 2], SZ[i * 2, j * 2]
            tl = t_lay(i, j)
            if t < tl: continue
            ts = t_split(i, j)
            if t >= ts + 0.25:      # replaced by four small tiles
                continue
            p = prog(t, tl, tl + 0.42)
            e = eo_back(p, 1.3)
            drop = 1 + 0.55 * (1 - e)
            rot = r0 + (1 - e) * (JIT[i, j] - 0.5) * 0.8
            tf = t_flip(i, j); fp = prog(t, tf, tf + 0.5)
            ang = math.pi * eio_cubic(fp)
            col = CA[i][j] if ang < math.pi / 2 else CB[i][j]
            col = shade(col, v * (1 - 0.35 * math.sin(ang)))
            lift = 1 + 0.12 * math.sin(ang)
            sp = prog(t, ts, ts + 0.25)
            tile(c, x, y, T * sz, col, rot, drop * lift * (1 - 0.4 * sp), sx=max(0.04, abs(math.cos(ang))),
                 shadow=2 + 12 * (1 - e) + 6 * math.sin(ang), alpha=min(1, p * 3) * (1 - sp))
    for i in range(SX):
        for j in range(SY):
            pi_, pj = i // 2, j // 2
            ts = t_split(pi_, pj) + 0.05 * ((i % 2) + 2 * (j % 2)) * 0.5
            if t < ts: continue
            x, y = i * ST + ST / 2, j * ST + ST / 2
            k = JIT[i, j]
            dx, dy, drot, dsc, al = blow(t, x, y, k)
            if al <= 0: continue
            e = eo_back(prog(t, ts, ts + 0.3), 2.0)
            proj = (x + y * 0.6)
            gl = 0.22 * math.exp(-((proj - sweep) / 90) ** 2)
            tile(c, x + dx, y + dy, ST * SZ[i, j], shade(CC[i][j], VAR[i, j]), ROT[i, j] + drot, e * dsc,
                 shadow=1.5 + dy * 0.02, alpha=al, glint=gl)
    c.restore()
    a = prog(t, 9.15, 9.6)
    if a > 0:
        plain(c, "tessera", W / 2, 560, 92, INK, face="C059", italic=True, align="center", alpha=a)
        plain(c, "A  MOSAIC  STUDY  —  NO. 1", W / 2, 620, 20, lerpc(INK, PAPER, 0.35), face="Nimbus Sans",
              track=5, align="center", alpha=prog(t, 9.35, 9.8))

def render_frame(n):
    t = n / FPS
    s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.45, grain_amt=3.0, vignette=0.15).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    # marimba: Fmaj7 – Dm7 – Bbmaj7 – C, eighth notes at 100 bpm
    chords = [[53, 57, 60, 64], [50, 53, 57, 60], [46, 50, 53, 57], [48, 52, 55, 60]]
    order = [0, 2, 1, 3, 2, 1, 3, 2]
    for k, tk in enumerate(np.arange(0.15, 9.0, 0.3)):
        ch = chords[int(tk // 2.4) % 4]; n = ch[order[k % 8]] + 12
        m.add(sfx.marimba(sfx.note(n)), tk, 0.13, (-0.4, 0.4)[k % 2], rev=0.15)
        if k % 8 == 0: m.add(sfx.marimba(sfx.note(ch[0])), tk, 0.18, 0, rev=0.1)
    m.add(sfx.marimba(sfx.note(65), 2.5), 9.3, 0.22, 0, rev=0.4); m.add(sfx.marimba(sfx.note(72), 2.5), 9.45, 0.12, 0.3, rev=0.4)
    r = np.random.default_rng(2)
    lay = sorted(t_lay(i, j) + 0.4 for i in range(GX) for j in range(GY))
    for tk in r.choice(lay, 420, replace=False):
        m.add(sfx.tock(r.uniform(1600, 3400)), tk, 0.05, r.uniform(-0.7, 0.7))
    flip = sorted(t_flip(i, j) + 0.25 for i in range(GX) for j in range(GY))
    for tk in r.choice(flip, 320, replace=False):
        m.add(sfx.tock(r.uniform(3000, 5200), 0.03), tk, 0.035, r.uniform(-0.8, 0.8))
    m.add(sfx.whoosh(1.6, 300, 3000), 3.35, 0.12, rev=0.3)
    split = sorted(t_split(i, j) + 0.1 for i in range(GX) for j in range(GY))
    for tk in r.choice(split, 300, replace=False):
        m.add(sfx.bell(r.uniform(2400, 4800), 0.25), tk, 0.025, r.uniform(-0.8, 0.8), rev=0.2)
    m.add(sfx.bell(sfx.note(84), 2.0), 7.5, 0.06, rev=0.5)
    m.add(sfx.whoosh(1.4, 200, 5000), 8.7, 0.3, 0.3, rev=0.2)
    for tk in np.sort(r.uniform(8.8, 9.9, 140)):
        m.add(sfx.tock(r.uniform(1500, 3000)), tk, 0.03 * (1.6 - (tk - 8.8)), r.uniform(-1, 1))
    m.master(path, rt=1.6, wet=0.3)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "01_tessera", make_audio)
