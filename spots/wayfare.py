#!/usr/bin/env python3
"""24 · WAYFARE — 18s travel-app spot (fictional brand). A paper-cut pop-up world: mountains, islands, a city at night,
then a boarding pass to anywhere."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 18.0, 60
CORAL, NAVY, CREAM, PAPER = rgb("#F2664F"), rgb("#1A2A4C"), rgb("#FBF6EC"), rgb("#F4EDE0")
G = np.random.default_rng(12)
XS = np.arange(-300, W + 1500, 6, dtype=np.float64)

def ridge(seed, base, amp, peaks):
    g = np.random.default_rng(seed)
    px = np.sort(g.uniform(XS[0], XS[-1], peaks)); ph = base - amp * g.uniform(0.45, 1.0, peaks)
    vx = (px[:-1] + px[1:]) / 2; vh = base - amp * g.uniform(0.0, 0.3, peaks - 1)
    kx = np.concatenate([[XS[0]], np.ravel(np.column_stack([px[:-1], vx])), [px[-1], XS[-1]]])
    ky = np.concatenate([[base], np.ravel(np.column_stack([ph[:-1], vh])), [ph[-1], base]])
    y = np.interp(XS, kx, ky) + g.normal(0, 1.2, len(XS))
    return y

def trees(seed, y, n, size):
    g = np.random.default_rng(seed); xs = g.uniform(XS[0], XS[-1], n)
    return [(x, np.interp(x, XS, y) + 6, size * g.uniform(0.6, 1.1)) for x in xs]

# ── scene A: mountains at dawn ──
A_COLS = [rgb(h) for h in ("#EDB3A3", "#CF8384", "#9C5A72", "#6A3C5E", "#3A2240")]
A_RIDGES = [ridge(20 + i, 560 + i * 90, 300 - i * 25, 9 - i) for i in range(5)]
A_TREES = {3: trees(40, A_RIDGES[3], 60, 40), 4: trees(41, A_RIDGES[4], 70, 62)}
# ── scene B: islands ──
B_COLS = [rgb(h) for h in ("#5FA39A", "#4DB6C6", "#2A93AE", "#17708F", "#0B4B68")]
# ── scene C: city at night ──
C_COLS = [rgb(h) for h in ("#3B3C6E", "#2C2B55", "#1D1C3D", "#100F24")]
def skyline(seed, base, hmin, hmax, wmin, wmax):
    g = np.random.default_rng(seed); x = XS[0]; out = []
    while x < XS[-1]:
        w = g.uniform(wmin, wmax); h = g.uniform(hmin, hmax); out.append((x, base - h, w, h + 400)); x += w + g.uniform(0, 10)
    return out
C_BLDG = [skyline(60 + i, 700 + i * 90, 160 - i * 20, 460 - i * 70, 70 + i * 15, 150 + i * 20) for i in range(4)]
WIN = {i: [(bx + 12 + cx * 22, by + 18 + cy * 30, G.random()) for bx, by, bw, bh in C_BLDG[i]
           for cx in range(int((bw - 20) // 22)) for cy in range(int(min(bh - 400, 400) // 30))] for i in (2, 3)}
CLOUDS = [(G.uniform(-200, W + 1200), G.uniform(120, 380), G.uniform(0.6, 1.2)) for _ in range(7)]

SCENES = {"A": (0.0, 4.9), "B": (5.0, 9.6), "C": (9.7, 13.2)}
SKY = {"A": ((0.99, 0.82, 0.70), (1.0, 0.93, 0.83)), "B": ((0.56, 0.86, 0.90), (0.99, 0.95, 0.84)),
       "C": ((0.06, 0.07, 0.18), (0.27, 0.21, 0.42)), "D": (PAPER, PAPER)}

def pan(t): return 70 * t

def layer_y(t, scene, i, n):
    t_in, t_out = SCENES[scene]
    a = prog(t, t_in + 0.05 + i * 0.09, t_in + 0.8 + i * 0.09)
    k = 1 - (eo_back(a, 1.3) if a < 1 else 1)
    q = eio_cubic(prog(t, t_out - 0.2 + (n - 1 - i) * 0.06, t_out + 0.45 + (n - 1 - i) * 0.06))
    return (k + q) * H * 0.9

def paper_layer(c, build, col, shadow=0.16):
    for d, a in ((16, 0.05), (9, 0.07), (4, 0.10)):
        c.save(); c.translate(d * 0.4, d); build(c); c.set_source_rgba(0, 0, 0, a * shadow / 0.16); c.fill(); c.restore()
    build(c); c.set_source_rgb(*col); c.fill_preserve()
    c.set_source_rgba(1, 1, 1, 0.10); c.set_line_width(1.5); c.stroke()

def poly_path(c, ys, dx, dy, bottom=H + 600):
    c.move_to(XS[0] + dx, bottom + dy)
    for x, y in zip(XS[::2], ys[::2]): c.line_to(x + dx, y + dy)
    c.line_to(XS[-1] + dx, bottom + dy); c.close_path()

def tree_path(c, x, y, s):
    for k in range(3):
        w = s * (0.55 - k * 0.12); top = y - s * (0.55 + k * 0.32); b = y - s * k * 0.3
        c.move_to(x - w, b); c.line_to(x, top - s * 0.25); c.line_to(x + w, b); c.close_path()
    c.rectangle(x - s * 0.06, y - s * 0.1, s * 0.12, s * 0.3)

def cloud_path(c, x, y, s):
    for dx, dy, r in ((0, 0, 40), (45, -22, 52), (100, -6, 42), (140, 8, 30)):
        c.new_sub_path(); c.arc(x + dx * s, y + dy * s, r * s, 0, 6.3)
    rrect(c, x - 30 * s, y, 200 * s, 38 * s, 19 * s)

def scene_A(c, t):
    n = 5
    for i in range(n):
        dy = layer_y(t, "A", i, n)
        if dy > H: continue
        dx = -pan(t) * (0.25 + i * 0.22)
        def build(c, i=i, dx=dx, dy=dy):
            poly_path(c, A_RIDGES[i], dx, dy)
            for x, y, s in A_TREES.get(i, []): tree_path(c, x + dx, y + dy, s)
        paper_layer(c, build, A_COLS[i])
        if i == 1:                                            # clouds tucked between ridges
            for x, y, s in CLOUDS[:4]:
                cx = (x - pan(t) * 0.35 + 30 * t) % (W + 600) - 300
                paper_layer(c, lambda c, cx=cx, y=y, s=s: cloud_path(c, cx, y + 120 + dy, s), (1.0, 0.96, 0.92), 0.10)

def wave_ys(t, i):
    return 640 + i * 95 + 16 * np.sin(XS * (0.006 - i * 0.0006) + t * (1.4 + i * 0.3) + i) + 7 * np.sin(XS * 0.017 - t * 2 + i * 2)

def palm(c, x, y, s, t):
    c.save(); c.translate(x, y)
    c.move_to(-s * 0.06, 0); c.curve_to(-s * 0.02, -s * 0.5, s * 0.1, -s * 0.8, s * 0.2, -s); c.line_to(s * 0.26, -s * 0.98)
    c.curve_to(s * 0.16, -s * 0.78, s * 0.06, -s * 0.5, s * 0.06, 0); c.close_path()
    for k in range(6):
        a = -math.pi / 2 + (k - 2.5) * 0.55 + 0.05 * math.sin(t * 2 + k)
        tx, ty = s * 0.23, -s
        ex, ey = tx + s * 0.55 * math.cos(a), ty + s * 0.55 * math.sin(a) + s * 0.18
        c.move_to(tx, ty); c.curve_to(tx + s * 0.3 * math.cos(a - 0.4), ty + s * 0.3 * math.sin(a - 0.4) - s * 0.1, ex, ey - s * 0.12, ex, ey)
        c.curve_to(ex - s * 0.05, ey - s * 0.02, tx + s * 0.2 * math.cos(a + 0.3), ty + s * 0.2 * math.sin(a + 0.3), tx, ty)
    c.restore()

def scene_B(c, t):
    n = 5
    dy0 = layer_y(t, "B", 0, n)
    if dy0 < H:
        dx = -pan(t) * 0.25
        def island(c):
            for cx, w, h in ((900, 520, 150), (1650, 380, 110)):
                x = cx + dx; c.move_to(x - w / 2, 660 + dy0)
                c.curve_to(x - w / 4, 660 - h + dy0, x + w / 4, 660 - h + dy0, x + w / 2, 660 + dy0); c.close_path()
            palm(c, 860 + dx, 560 + dy0, 170, t); palm(c, 960 + dx, 570 + dy0, 130, t + 1); palm(c, 1640 + dx, 590 + dy0, 110, t + 2)
            c.rectangle(-500, 655 + dy0, W + 2000, 900)
        paper_layer(c, island, B_COLS[0])
    for i in range(1, n):
        dy = layer_y(t, "B", i, n)
        if dy > H: continue
        dx = -pan(t) * (0.25 + i * 0.22)
        ys = wave_ys(t, i)
        paper_layer(c, lambda c, ys=ys, dx=dx, dy=dy: poly_path(c, ys, dx, dy), B_COLS[i])
        if i == 2:                                            # sailboat riding the swell
            bx = 1250 - pan(t) * 0.1; by = np.interp(bx - dx, XS, ys) + dy
            tilt = 0.08 * math.sin(t * 1.6 + 1)
            c.save(); c.translate(bx, by - 4); c.rotate(tilt)
            def boat(c):
                c.move_to(-70, -10); c.line_to(70, -10); c.line_to(48, 18); c.line_to(-52, 18); c.close_path()
                c.move_to(-4, -14); c.line_to(-4, -170); c.line_to(-80, -24); c.close_path()
                c.move_to(4, -150); c.line_to(4, -16); c.line_to(66, -16); c.close_path()
            paper_layer(c, boat, (0.99, 0.97, 0.93), 0.12)
            c.restore()

def scene_C(c, t):
    n = 4
    for i in range(n):
        dy = layer_y(t, "C", i, n)
        if dy > H: continue
        dx = -pan(t) * (0.25 + i * 0.25)
        def build(c, i=i, dx=dx, dy=dy):
            for bx, by, bw, bh in C_BLDG[i]: c.rectangle(bx + dx, by + dy, bw, bh)
            if i == 1:
                bx = 1400 + dx; c.rectangle(bx, 220 + dy, 40, 600); c.move_to(bx + 20, 120 + dy); c.line_to(bx + 26, 220 + dy); c.line_to(bx + 14, 220 + dy); c.close_path()
        paper_layer(c, build, C_COLS[i], 0.3)
        if i in WIN:
            for wx, wy, r in WIN[i]:
                if r > 0.55:
                    lit = 0.65 + 0.35 * math.sin(t * 3 + r * 40) if r > 0.93 else 1.0
                    c.rectangle(wx + dx, wy + dy, 10, 14); c.set_source_rgba(1.0, 0.82, 0.45, (0.9 if i == 3 else 0.6) * lit); c.fill()

def sky(c, t):
    order = ["A", "B", "C", "D"]; cuts = [(4.9, 5.6), (9.6, 10.3), (13.1, 13.7)]
    top, bot = SKY["A"]
    for k, (a, b) in enumerate(cuts):
        m = eio_cubic(prog(t, a, b)); nt, nb = SKY[order[k + 1]]
        top, bot = lerpc(top, nt, m), lerpc(bot, nb, m)
    g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot)
    c.set_source(g); c.paint()
    a = prog(t, 0.0, 0.6) * (1 - prog(t, 4.55, 4.95))
    if a > 0:
        c.set_source_rgba(1.0, 0.58, 0.42, a); c.arc(1330 - pan(t) * 0.08, lerp(560, 400, eo_cubic(prog(t, 0, 4))), 110, 0, 6.3); c.fill()
    a = prog(t, 5.5, 6.0) * (1 - prog(t, 9.15, 9.55))
    if a > 0:
        c.set_source_rgba(1.0, 0.86, 0.5, a); c.arc(470 - pan(t) * 0.05 + 300, lerp(420, 330, prog(t, 5, 9)), 130, 0, 6.3); c.fill()
    a = prog(t, 9.9, 10.4) * (1 - prog(t, 13.0, 13.4))
    if a > 0:
        g = np.random.default_rng(7)
        for _ in range(120):
            x, y, ph = g.uniform(0, W), g.uniform(0, 520), g.uniform(0, 6.3)
            c.set_source_rgba(1, 1, 0.95, a * (0.4 + 0.6 * math.sin(t * 3 + ph) ** 2)); c.arc(x, y, 1.8, 0, 6.3); c.fill()
        mx, my = 1690, 190
        c.set_source_rgba(0.98, 0.95, 0.86, a); c.arc(mx, my, 80, 0, 6.3); c.fill()
        c.set_source_rgba(0.85, 0.82, 0.74, a * 0.6)
        for ox, oy, r in ((-24, -10, 16), (20, 22, 11), (26, -26, 8)): c.arc(mx + ox, my + oy, r, 0, 6.3); c.fill()

PLANE_PATHS = [((-150, 760), (500, 160), (1300, 760), (2150, 240), 4.3, 6.2),
               ((-150, 300), (700, 820), (1200, 120), (2150, 520), 9.1, 10.9)]

def plane(c, t):
    for p0, p1, p2, p3, t0, t1 in PLANE_PATHS:
        u = prog(t, t0, t1)
        if u <= 0 or u >= 1 and t > t1 + 0.6: continue
        u = eio_cubic(u)
        pts = bezier(p0, p1, p2, p3, 120); k = max(2, int(u * 119))
        fade = 1 - prog(t, t1, t1 + 0.6)
        c.set_dash([14, 12]); c.set_line_width(4); c.set_source_rgba(1, 1, 1, 0.85 * fade)
        c.move_to(*pts[0])
        for p in pts[1:k + 1]: c.line_to(*p)
        c.stroke(); c.set_dash([])
        if u < 1:
            (x, y), (x2, y2) = pts[k - 1], pts[k]; a = math.atan2(y2 - y, x2 - x)
            c.save(); c.translate(x2, y2); c.rotate(a)
            for d, al in ((10, 0.15),):
                c.save(); c.translate(0, d); c.move_to(40, 0); c.line_to(-36, -26); c.line_to(-22, 0); c.line_to(-36, 24); c.close_path()
                c.set_source_rgba(0, 0, 0, al); c.fill(); c.restore()
            c.move_to(40, 0); c.line_to(-36, -26); c.line_to(-22, 0); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
            c.move_to(40, 0); c.line_to(-22, 0); c.line_to(-36, 24); c.close_path(); c.set_source_rgb(0.86, 0.86, 0.84); c.fill()
            c.restore()

CITIES = ["LISBON", "KYOTO", "OAXACA", "REYKJAVIK", "HANOI", "ANYWHERE"]

def ticket(c, t, cx, cy, sc, rot):
    w, h = 920, 360; stub = 250
    c.save(); c.translate(cx, cy); c.rotate(rot); c.scale(sc, sc)
    def shape(c):
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        rrect(c, -w / 2, -h / 2, w, h, 22)
        for yy in (-h / 2, h / 2): c.new_sub_path(); c.arc(w / 2 - stub, yy, 22, 0, 6.3)
    for d, a in ((26, 0.05), (14, 0.07), (6, 0.1)):
        c.save(); c.translate(d * 0.3, d); shape(c); c.set_source_rgba(0, 0, 0, a); c.fill(); c.restore()
    shape(c); c.set_source_rgb(*CREAM); c.fill(); c.set_fill_rule(cairo.FILL_RULE_WINDING)
    c.save(); shape(c); c.clip(); c.rectangle(-w / 2, -h / 2, w, 70); c.set_source_rgb(*CORAL); c.fill(); c.restore()
    plain(c, "wayfare", -w / 2 + 40, -h / 2 + 50, 36, CREAM, face="URW Gothic", bold=True)
    plain(c, "BOARDING PASS", w / 2 - stub - 40, -h / 2 + 46, 16, CREAM, face="Nimbus Sans", bold=True, track=5, align="right")
    plain(c, "FROM", -w / 2 + 40, -40, 15, MUTE_T, face="Nimbus Sans", track=4)
    plain(c, "HERE", -w / 2 + 40, 20, 54, NAVY, face="URW Gothic", bold=True)
    plain(c, "TO", -w / 2 + 330, -40, 15, MUTE_T, face="Nimbus Sans", track=4)
    k = int(clamp((t - 14.35) / 0.17, 0, len(CITIES) - 1)); city = CITIES[k]
    flip = (t - 14.35) / 0.17 - k if k < len(CITIES) - 1 and t > 14.35 else 1
    c.save(); c.rectangle(-w / 2 + 320, -30, 360, 70); c.clip()
    plain(c, city, -w / 2 + 330, 20 + 50 * (1 - eo_cubic(min(1, flip * 1.6))), 54, CORAL if k == len(CITIES) - 1 else NAVY, face="URW Gothic", bold=True)
    c.restore()
    c.save(); c.translate(-w / 2 + 262, 0); c.scale(0.5, 0.5); c.move_to(40, 0); c.line_to(-36, -26); c.line_to(-22, 0); c.line_to(-36, 24); c.close_path()
    c.set_source_rgb(*CORAL); c.fill(); c.restore()
    for i, (lab, val) in enumerate((("PASSENGER", "YOU"), ("SEAT", "WINDOW"), ("DEPARTS", "WHENEVER"))):
        plain(c, lab, -w / 2 + 40 + i * 190, 100, 13, MUTE_T, face="Nimbus Sans", track=4)
        plain(c, val, -w / 2 + 40 + i * 190, 132, 24, NAVY, face="Nimbus Sans", bold=True)
    c.set_dash([8, 8]); c.set_source_rgba(*NAVY, 0.35); c.set_line_width(2)
    c.move_to(w / 2 - stub, -h / 2 + 26); c.line_to(w / 2 - stub, h / 2 - 26); c.stroke(); c.set_dash([])
    g = np.random.default_rng(3); x = w / 2 - stub + 50
    while x < w / 2 - 50:
        bw = g.choice([2, 3, 5]); c.rectangle(x, -40, bw, 150); x += bw + g.choice([2, 4, 6])
    c.set_source_rgb(*NAVY); c.fill()
    plain(c, "GATE OPEN", w / 2 - stub / 2, -70, 18, NAVY, face="Nimbus Sans", bold=True, track=4, align="center")
    c.restore()

MUTE_T = rgb("#8A8476")

def headline(c, t, s, kicker, t0, t1, col, pill_col):
    if t0 - 0.1 < t < t1 + 0.7:
        reveal(c, s, W / 2, 230, 104, t, t0, col, face="URW Gothic", bold=True, t_out=t1, stagger=0.025, track=-2)
        a = eo_cubic(prog(t, t0 + 0.35, t0 + 0.7)) * (1 - prog(t, t1, t1 + 0.3))
        if a > 0:
            font(c, "Nimbus Sans", 18, True); tw = text_w(c, kicker, 5)
            rrect(c, W / 2 - tw / 2 - 24, 268, tw + 48, 44, 22); c.set_source_rgba(*pill_col, 0.85 * a); c.fill()
            plain(c, kicker, W / 2, 297, 18, col, face="Nimbus Sans", bold=True, track=5, align="center", alpha=a)

def draw(c, t):
    sky(c, t)
    if t < 5.8: scene_A(c, t)
    if 4.9 < t < 10.4: scene_B(c, t)
    if 9.6 < t < 14.0: scene_C(c, t)
    plane(c, t)
    headline(c, t, "Go somewhere quiet.", "MOUNTAINS  ·  3 NIGHTS", 0.9, 4.5, rgb("#3A1E3C"), (1, 0.95, 0.9))
    headline(c, t, "Somewhere warm.", "ISLANDS  ·  5 NIGHTS", 5.9, 9.2, rgb("#0B3550"), (1, 0.98, 0.92))
    headline(c, t, "Somewhere awake.", "CITIES  ·  2 NIGHTS", 10.6, 12.9, CREAM, (0.36, 0.33, 0.62))
    if t > 13.4:
        e = eo_back(prog(t, 13.5, 14.2), 1.4); up = eio_cubic(prog(t, 15.5, 16.2))
        cy = lerp(H + 300, H / 2, e) - 120 * up
        ticket(c, t, W / 2, cy, 1 - 0.22 * up, lerp(0.06, -0.02, e) + 0.02 * up)
        endcard_line(c, "wayfare", 800, 120, CORAL, t, 15.9, track=-2)
        endcard_line(c, "Go somewhere new.", 872, 42, NAVY, t, 16.25, face="C059", bold=False, italic=True)
        a = eo_back(prog(t, 16.6, 17.0), 2)
        if a > 0:
            c.save(); c.translate(W / 2, 950); c.scale(a, a)
            rrect(c, -120, -30, 240, 60, 30); c.set_source_rgb(*NAVY); c.fill()
            plain(c, "Get the app", 0, 9, 24, CREAM, face="Nimbus Sans", bold=True, align="center"); c.restore()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.35, grain_amt=2.4, vignette=0.18).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); B = 60 / 112
    for sc_, (t_in, t_out) in SCENES.items():
        n = {"A": 5, "B": 5, "C": 4}[sc_]
        for i in range(n): m.add(sfx.paper(0.18), t_in + 0.25 + i * 0.09, 0.35, (i - 2) * 0.3)
        for i in range(n): m.add(sfx.paper(0.14), t_out + i * 0.06, 0.2, (2 - i) * 0.3)
        m.add(sfx.thud(0.3), t_in + 0.6, 0.25)
    for p0, p1, p2, p3, t0, t1 in PLANE_PATHS: m.add(sfx.whoosh(t1 - t0, 200, 5000), t0, 0.22)
    keys = [(57, 64, 69, 73), (54, 61, 66, 69), (50, 57, 62, 66), (52, 59, 64, 68)]
    mel = [76, 78, 81, 78, 76, 73, 71, 73]
    beat = 0
    for b in np.arange(0.9, 13.3, B):
        bar = int((b - 0.9) / (4 * B)) % 4
        m.add(sfx.lp(sfx.kick(0.35, 120, 50), 1800), b, 0.45 if beat % 2 == 0 else 0.0)
        if beat % 2: m.add(sfx.clap(), b, 0.18, 0.1, rev=0.3)
        m.add(sfx.hat(0.04), b + B / 2, 0.06, -0.3)
        if beat % 4 == 0:
            for n_ in keys[bar]: m.add(sfx.rhodes(sfx.note(n_), 2.0), b, 0.04, rev=0.4)
            m.add(sfx.bass(sfx.note(keys[bar][0] - 24), 1.0, 500), b, 0.3)
        m.add(sfx.marimba(sfx.note(mel[beat % 8] + (0, -3, -7, -5)[bar]), 0.4), b + (B / 2 if beat % 3 == 2 else 0), 0.07, 0.3, rev=0.3)
        beat += 1
    m.add(sfx.whoosh(0.7, 300, 3000), 13.4, 0.2); m.add(sfx.paper(0.3), 13.6, 0.4)
    for k in range(len(CITIES)): m.add(sfx.tock(2600 if k < len(CITIES) - 1 else 1800, 0.04), 14.35 + k * 0.17, 0.3)
    m.add(sfx.bell(sfx.note(81), 2.0), 14.35 + 5 * 0.17, 0.1, rev=0.5)
    for n_ in (57, 64, 69, 73, 76): m.add(sfx.rhodes(sfx.note(n_), 3.0), 15.9, 0.05, rev=0.5)
    m.add(sfx.marimba(sfx.note(81), 0.8), 15.9, 0.12); m.add(sfx.marimba(sfx.note(88), 0.8), 16.25, 0.1)
    m.add(sfx.boing(700, 400, 0.15), 16.6, 0.08)
    m.master(path, rt=1.6, wet=0.22, drive=1.4)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "24_wayfare", make_audio)
