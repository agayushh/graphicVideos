#!/usr/bin/env python3
"""22 · LUMEN — 18s smart-lamp spot (fictional brand). Dust gathers into a lamp, the lamp lives through a day,
then scatters into its own name."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter

DUR, FPS = 18.0, 60
N = 14000
CREAM, MUTE = rgb("#F3EDE2"), rgb("#8E8A84")
TABLE = 900
CX0, CX1 = 600, 270                     # lamp base x: hero position, feature position

# lamp geometry in local coords (origin = base centre on the table)
J0, ELB, TOP = (0, -30), (-120, -330), (130, -500)
B, O = np.array([150.0, -490.0]), np.array([240.0, -390.0])
D = (O - B) / np.linalg.norm(O - B); NRM = np.array([-D[1], D[0]])
POOL_X = O[0] + D[0] * (-O[1] / D[1])

def head_poly():
    return [tuple(B + NRM * 26), tuple(O + NRM * 70), tuple(O - NRM * 70), tuple(B - NRM * 26)]

def lamp_path(c, fat=0):
    rrect(c, -120 - fat, -30 - fat, 240 + 2 * fat, 30 + 2 * fat, 12); c.fill()
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(16 + 2 * fat)
    c.move_to(*J0); c.line_to(*ELB); c.line_to(*TOP); c.stroke()
    for p in (J0, ELB, TOP): c.arc(*p, 16 + fat, 0, 6.3); c.fill()
    pts = head_poly(); c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    c.close_path(); c.fill(); c.arc(*B, 30 + fat, 0, 6.3); c.fill()

def sample_mask(draw, n, seed):
    s, c = new_ctx(); c.set_source_rgb(1, 1, 1); draw(c)
    m = arr(s)[:, :, 0] > 128
    yx = np.argwhere(m); g = np.random.default_rng(seed)
    pick = yx[g.integers(0, len(yx), n)].astype(np.float32) + g.uniform(-0.5, 0.5, (n, 2)).astype(np.float32)
    return pick[:, 1], pick[:, 0]

def _lamp_draw(c):
    c.translate(CX0, TABLE); lamp_path(c, fat=2)

def _text_draw(c):
    font(c, "URW Gothic", 300, True); w = text_w(c, "LUMEN", 30); x = W / 2 - w / 2
    for ch in "LUMEN":
        c.move_to(x, 600); c.show_text(ch); x += c.text_extents(ch).x_advance + 30

G = np.random.default_rng(3)
LX, LY = sample_mask(_lamp_draw, N, 4)
TX, TY = sample_mask(_text_draw, N, 5)
_rank, _ti = np.argsort(np.argsort(LX)), np.argsort(TX)       # left of the lamp flies to the left of the word
TX, TY = TX[_ti][_rank], TY[_ti][_rank]
DX0, DY0 = G.uniform(-60, W + 60, N), G.uniform(-60, H + 60, N)
PH = G.uniform(0, 6.3, (4, N)); DEL = G.uniform(0, 0.7, N); BRI = G.uniform(0.45, 1.0, N)
VR, VA = G.uniform(60, 520, N), G.uniform(0, 6.3, N)

# times of day: (start, bg, light colour, intensity, kelvin, clock, line)
DAY = [(5.0, (0.10, 0.12, 0.18), (1.00, 0.84, 0.68), 0.60, 3000, "07:00", "Wakes you gently."),
       (6.8, (0.17, 0.18, 0.20), (0.90, 0.95, 1.00), 1.00, 5600, "13:00", "Bright when you focus."),
       (8.6, (0.06, 0.05, 0.05), (1.00, 0.60, 0.30), 0.50, 2200, "22:00", "Warm when you wind down.")]
OFF_BG, OFF_LIGHT = (0.025, 0.03, 0.045), (1.0, 0.86, 0.70)

def ambience(t):
    """background, light colour, intensity, kelvin at time t"""
    bg, lc, I, K = OFF_BG, OFF_LIGHT, 0.85, 2700
    for st, b, l, i, k, *_ in DAY:
        a = eio_cubic(prog(t, st - 0.2, st + 0.35))
        bg, lc, I, K = lerpc(bg, b, a), lerpc(lc, l, a), lerp(I, i, a), lerp(K, k, a)
    a = eio_cubic(prog(t, 10.2, 10.9))
    return lerpc(bg, OFF_BG, a), lerpc(lc, OFF_LIGHT, a), lerp(I, 0.85, a), K

def lamp_x(t):
    return lerp(CX0, CX1, eio_cubic(prog(t, 4.3, 5.1)) * (1 - eio_cubic(prog(t, 10.4, 11.0))))

def dust(t):
    x = DX0 + 50 * np.sin(DY0 * 0.004 + t * 0.35 + PH[0]) + 26 * np.sin(DX0 * 0.011 - t * 0.6 + PH[1])
    y = DY0 + 40 * np.sin(DX0 * 0.005 - t * 0.3 + PH[2]) + 22 * np.cos(DY0 * 0.009 + t * 0.5 + PH[3]) - 14 * t
    return x, y

def vortex(t):
    a = VA + t * (1.8 - VR / 700)
    return W / 2 + VR * np.cos(a) * 1.5, H / 2 + VR * np.sin(a) * 0.62

def stagger(t, t0, dur=1.0):
    u = np.clip((t - t0 - DEL) / dur, 0, 1)
    return np.where(u < .5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2)

def particles(t):
    off = lamp_x(t) - CX0
    if t < 3.6:
        ax, ay = dust(t); bx, by = LX, LY; k = stagger(t, 1.8, 1.1)
    elif t < 10.6:
        return LX + off, LY, 0.0
    elif t < 12.4:
        ax, ay = LX + off, LY; bx, by = vortex(t); k = stagger(t, 10.6, 1.0)
    else:
        ax, ay = vortex(t); bx, by = TX, TY; k = stagger(t, 12.3, 1.1)
    swirl = np.sin(np.pi * k) * 90
    x = ax + (bx - ax) * k + swirl * np.sin(PH[0] + t * 3); y = ay + (by - ay) * k + swirl * np.cos(PH[1] + t * 3)
    vis = 1 - prog(t, 3.35, 3.8) if t < 3.6 else prog(t, 10.45, 10.75)
    if t > 13.6:                                          # resting shimmer in the word
        x = x + 1.2 * np.sin(PH[2] + t * 4); y = y + 1.2 * np.cos(PH[3] + t * 4)
    return x, y, vis

def splat(x, y, w):
    buf = np.zeros((H, W), np.float32)
    xi, yi = x.astype(np.int32), y.astype(np.int32)
    ok = (xi >= 0) & (xi < W - 1) & (yi >= 0) & (yi < H - 1)
    xi, yi, w = xi[ok], yi[ok], w[ok]
    for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)): np.add.at(buf, (yi + dy, xi + dx), w)
    return gaussian_filter(buf, 0.9)

def draw_scene(c, t):
    bg, lc, I, K = ambience(t)
    on = 0.0 if t < 3.8 else (0.35 if 3.86 < t < 3.92 else 1.0) * (1 - 0.0 * t)
    g = cairo.LinearGradient(0, 0, 0, TABLE)
    g.add_color_stop_rgb(0, *[v * 0.8 for v in bg]); g.add_color_stop_rgb(1, *[min(1, v * 1.25) for v in bg])
    c.set_source(g); c.rectangle(0, 0, W, TABLE); c.fill()
    c.set_source_rgb(*[v * 0.7 for v in bg]); c.rectangle(0, TABLE, W, H - TABLE); c.fill()
    lamp_a = prog(t, 3.3, 3.75) * (1 - prog(t, 10.5, 10.9))
    if lamp_a <= 0: return
    cx = lamp_x(t)
    c.save(); c.translate(cx, TABLE)
    if on > 0:
        e = on * I * lamp_a
        rg = cairo.RadialGradient(O[0], O[1], 10, O[0], O[1], 900)        # spill on the wall
        rg.add_color_stop_rgba(0, *lc, 0.28 * e); rg.add_color_stop_rgba(1, *lc, 0)
        c.set_source(rg); c.rectangle(-cx, -TABLE, W, TABLE); c.fill()
        p1, p2 = O + NRM * 66, O - NRM * 66                                     # beam
        lg = cairo.LinearGradient(O[0], O[1], POOL_X, 0)
        lg.add_color_stop_rgba(0, *lc, 0.55 * e); lg.add_color_stop_rgba(1, *lc, 0.12 * e)
        c.move_to(*p1); c.line_to(*p2); c.line_to(POOL_X + 280, 0); c.line_to(POOL_X - 280, 0); c.close_path()
        c.set_source(lg); c.fill()
        c.save(); c.translate(POOL_X, 8); c.scale(1, 0.16)                       # pool on the table
        pg = cairo.RadialGradient(0, 0, 0, 0, 0, 340)
        pg.add_color_stop_rgba(0, *lc, 0.75 * e); pg.add_color_stop_rgba(1, *lc, 0); c.set_source(pg); c.arc(0, 0, 340, 0, 6.3); c.fill()
        c.restore()
    c.save(); c.translate(14, 6); c.set_source_rgba(0, 0, 0, 0.35 * lamp_a); c.scale(1, 1); lamp_path(c); c.restore()
    c.set_source_rgba(0.16, 0.16, 0.18, lamp_a); lamp_path(c)
    c.set_source_rgba(1, 1, 1, 0.10 * lamp_a); c.set_line_width(3)                # rim light
    c.move_to(*ELB); c.line_to(*TOP); c.stroke(); c.move_to(-112, -28); c.line_to(112, -28); c.stroke()
    if on > 0:
        c.set_source_rgba(*lerpc(lc, (1, 1, 1), 0.6), lamp_a * on)
        c.move_to(*(O + NRM * 62)); c.line_to(*(O - NRM * 62)); c.set_line_width(10); c.stroke()
    c.restore()

def draw_text(c, t):
    if t < 2.2:
        a = prog(t, 0.25, 0.7) * (1 - prog(t, 1.7, 2.1))
        centred(c, "Every room has a mood.", W / 2, H / 2 + 20, 64, "C059", CREAM, italic=True, alpha=a)
    x0 = 1120
    if 4.6 < t < 10.6:
        for i, (st, _, _, _, _, clock, line) in enumerate(DAY):
            t_out = DAY[i + 1][0] - 0.3 if i + 1 < len(DAY) else 10.15
            if st - 0.4 < t < t_out + 0.7:
                reveal(c, clock, x0, 440, 170, t, st, CREAM, face="Nimbus Sans", bold=False, align="left",
                       stagger=0.04, t_out=t_out, track=4)
                reveal(c, line, x0 + 6, 530, 52, t, st + 0.15, CREAM, face="C059", bold=False, italic=True,
                       align="left", stagger=0.012, t_out=t_out)
        a = prog(t, 5.0, 5.4) * (1 - prog(t, 10.0, 10.4))
        _, lc, _, K = ambience(t)
        bx, bw, by = x0 + 6, 520, 700
        g = cairo.LinearGradient(bx, 0, bx + bw, 0)
        g.add_color_stop_rgba(0, 1.0, 0.55, 0.25, a); g.add_color_stop_rgba(0.5, 1, 0.93, 0.85, a); g.add_color_stop_rgba(1, 0.65, 0.8, 1.0, a)
        rrect(c, bx, by, bw, 8, 4); c.set_source(g); c.fill()
        kx = bx + bw * (K - 2000) / 4500
        c.set_source_rgba(*CREAM, a); c.arc(kx, by + 4, 16, 0, 6.3); c.fill()
        c.set_source_rgba(*lc, a); c.arc(kx, by + 4, 9, 0, 6.3); c.fill()
        plain(c, f"{int(round(K / 100) * 100)} K", kx, by - 30, 22, CREAM, face="Nimbus Sans", bold=True, align="center", alpha=a)
        plain(c, "COLOUR TEMPERATURE", bx, by + 56, 16, MUTE, face="Nimbus Sans", track=5, alpha=a)
        plain(c, "FOLLOWS THE SUN, AUTOMATICALLY", bx, by + 84, 16, MUTE, face="Nimbus Sans", track=5, alpha=a * 0.8)
    if t > 13.9:
        endcard_line(c, "Light, tuned to you.", 760, 54, CREAM, t, 14.2, face="C059", bold=False, italic=True)
        a = prog(t, 14.9, 15.4)
        plain(c, "THE SMART LAMP  ·  AVAILABLE THIS WINTER", W / 2, 840, 17, MUTE, face="Nimbus Sans", track=6, align="center", alpha=a)

def render_frame(n):
    t = n / FPS
    s, c = new_ctx(); draw_scene(c, t)
    img = arr(s)
    x, y, vis = particles(t)
    if vis > 0:
        tw = 0.55 + 0.45 * np.sin(PH[3] + t * (2 + PH[2])) ** 2
        buf = splat(x, y, BRI * tw * vis * 280)
        _, lc, _, _ = ambience(t)
        col = np.array([0.80, 0.90, 1.0], np.float32) if t < 4 else np.array([0.78, 0.9, 1.0], np.float32)
        img = img + buf[..., None] * col
    img = bloom(img, threshold=110, amount=1.3, radii=(3, 12))
    s2, c2 = new_ctx(); draw_text(c2, t); img = overlay(img, s2)
    return finish(img, n, grain_amt=3.0, vignette=0.25).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(2)
    for k in range(40):                                                         # dust shimmer
        m.add(sfx.bell(sfx.note(int(r.choice([84, 88, 91, 93, 96, 100]))), 1.2), r.uniform(0, 3.4), 0.025, r.uniform(-0.8, 0.8), rev=0.7)
    pad = lambda ns, t0, d, g: [m.add(sfx.lp(sfx.rhodes(sfx.note(x), d), 1800), t0, g, rev=0.6) for x in ns]
    pad((50, 57, 62, 66), 0.0, 4.0, 0.05)
    m.add(sfx.whoosh(1.3, 200, 5000), 1.9, 0.18)
    m.add(sfx.tock(1800, 0.05), 3.8, 0.5); m.add(sfx.thud(0.25), 3.8, 0.3); m.add(sfx.tock(1800, 0.04), 3.89, 0.2)
    B = 60 / 96
    chords = [(5.0, (52, 59, 64, 68)), (6.8, (57, 64, 69, 73)), (8.6, (50, 57, 62, 66))]
    for st, ns in chords:
        pad(ns, st, 2.6, 0.06)
        m.add(sfx.bass(sfx.note(ns[0] - 12), 1.6, 400), st, 0.35)
    for b in np.arange(4.4, 10.4, B):
        m.add(sfx.lp(sfx.kick(0.4, 110, 45), 1400), b, 0.35)
        m.add(sfx.hat(0.05), b + B / 2, 0.06, 0.3)
    arp = [76, 79, 83, 88, 83, 79]
    for k, b in enumerate(np.arange(5.0, 10.2, B / 2)):
        m.add(sfx.marimba(sfx.note(arp[k % 6] + (0, 5, -2)[int((b - 5.0) // 1.8) % 3]), 0.5), b, 0.05, (-0.4, 0.4)[k % 2], rev=0.4)
    for st, *_ in DAY: m.add(sfx.glide(600, 900, 0.18), st, 0.04)
    m.add(sfx.whoosh(1.6, 150, 7000), 10.5, 0.25)
    for k in range(30):
        m.add(sfx.bell(sfx.note(int(r.choice([88, 91, 95, 100]))), 1.0), 10.6 + r.uniform(0, 2.4), 0.02, r.uniform(-1, 1), rev=0.7)
    m.add(sfx.whoosh(1.0, 300, 4000), 12.4, 0.15)
    pad((45, 52, 57, 61, 64), 13.6, 4.4, 0.07)
    m.add(sfx.bell(sfx.note(81), 3.5), 13.6, 0.12, rev=0.7); m.add(sfx.bell(sfx.note(88), 3.0), 14.2, 0.07, rev=0.7)
    m.master(path, rt=2.4, wet=0.35, drive=1.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "22_lumen", make_audio)
