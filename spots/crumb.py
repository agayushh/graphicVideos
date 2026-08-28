#!/usr/bin/env python3
"""25 · CRUMB — 16s food-delivery spot (fictional brand). Sticker-style: a burger stacks itself with squash and
stretch, rides across a map, then the menu and the order button."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 16.0, 60
YEL, RED, INK, CREAM, GREEN = rgb("#FFC83A"), rgb("#E8402F"), rgb("#2A1810"), rgb("#FFF4E0"), rgb("#6BBF4A")
BUN, BUN_D, PATTY, CHEESE, TOM = rgb("#E9A04F"), rgb("#C4772F"), rgb("#6B3A22"), rgb("#FFB81F"), rgb("#E8453A")
LW = 6
PX, PY = 760, 880                               # plate centre

def inked(c, col, lw=LW):
    c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(lw); c.stroke()

def sticker_text(c, s, cx, by, size, fill, face="URW Gothic", sx=1.0, sy=1.0, rot=0.0, alpha=1.0, shadow=10, track=0):
    font(c, face, size, True); w = text_w(c, s, track)
    c.save(); c.translate(cx, by); c.rotate(rot); c.scale(sx, sy)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    def path(dx, dy):
        x = -w / 2
        for ch in s:
            c.move_to(x + dx, dy); c.text_path(ch); x += c.text_extents(ch).x_advance + track
    path(shadow * 0.6, shadow); c.set_source_rgba(*INK, alpha); c.set_line_width(size * 0.09); c.stroke_preserve(); c.fill()
    path(0, 0); c.set_source_rgba(*INK, alpha); c.set_line_width(size * 0.09); c.stroke_preserve()
    c.set_source_rgba(*fill, alpha); c.fill()
    c.restore()

# ── ingredients (local coords: x centred, y=0 is the layer's base, drawn upward) ──
def bottom_bun(c, t):
    rrect(c, -205, -72, 410, 72, 30); inked(c, BUN)
    c.rectangle(-190, -72, 380, 14); c.set_source_rgba(*BUN_D, 0.5); c.fill()

def patty(c, t):
    c.move_to(-222, -8)
    for k in range(13):
        x = -222 + k * 37; c.curve_to(x + 8, 6, x + 28, 6, x + 37, -8)
    c.line_to(222, -58)
    for k in range(13):
        x = 222 - k * 37; c.curve_to(x - 8, -72, x - 28, -72, x - 37, -58)
    c.close_path(); inked(c, PATTY)
    c.set_source_rgba(0.2, 0.1, 0.05, 0.6); c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for x in (-140, -50, 40, 130): c.move_to(x, -50); c.line_to(x + 30, -20); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)

def cheese(c, t, land):
    melt = eo_cubic(prog(t, land, land + 1.4))
    c.move_to(-230, -20); c.line_to(230, -20); c.line_to(236, 0)
    for x, d in ((170, 70), (60, 40), (-60, 85), (-170, 50)):
        dd = 10 + d * melt
        c.line_to(x + 30, 0); c.curve_to(x + 26, dd, x + 22, dd + 14, x, dd + 14); c.curve_to(x - 22, dd + 14, x - 26, dd, x - 30, 0)
    c.line_to(-236, 0); c.close_path(); inked(c, CHEESE)

def lettuce(c, t):
    c.move_to(-240, -26)
    for k in range(25): c.line_to(-240 + k * 20, -30 + (12 if k % 2 else -4))
    c.line_to(240, 4)
    for k in range(25): c.line_to(240 - k * 20, 6 + (12 if k % 2 else -2))
    c.close_path(); inked(c, GREEN)

def tomato(c, t):
    for x in (-105, 105):
        rrect(c, x - 100, -34, 200, 34, 16); inked(c, TOM)
        c.set_source_rgba(1, 0.85, 0.6, 0.8)
        for dx in (-50, 0, 50): c.save(); c.translate(x + dx, -17); c.scale(1, 0.6); c.arc(0, 0, 9, 0, 6.3); c.restore(); c.fill()

def top_bun(c, t):
    c.move_to(-212, 0); c.curve_to(-212, -150, -120, -180, 0, -180); c.curve_to(120, -180, 212, -150, 212, 0); c.close_path()
    inked(c, BUN)
    c.save(); c.move_to(-150, -110); c.curve_to(-120, -150, -60, -162, -10, -160); c.set_source_rgba(1, 1, 1, 0.35); c.set_line_width(14)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke(); c.restore()
    g = np.random.default_rng(4)
    for _ in range(16):
        x = g.uniform(-160, 160); y = -30 - g.uniform(0, 1) * (130 - abs(x) * 0.45)
        c.save(); c.translate(x, y); c.rotate(g.uniform(-0.6, 0.6)); c.scale(1, 0.5); c.arc(0, 0, 9, 0, 6.3); c.restore()
        c.set_source_rgb(*CREAM); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(2.5); c.stroke()

STACK = [(bottom_bun, 1.00, 66), (patty, 1.45, 62), (cheese, 1.90, 16), (lettuce, 2.35, 26), (tomato, 2.80, 30), (top_bun, 3.45, 0)]

def squash(t, land, amt=0.28):
    if t < land: return 1.0, 1.0
    d = t - land; k = amt * math.exp(-d * 9) * math.cos(d * 26)
    return 1 + k, 1 - k

def burger(c, t, x, y, sc, t_shift=0.0, scale_drop=True):
    """the whole stack; ingredients drop in at their times (t_shift moves the clock for reuse)"""
    t = t + t_shift
    c.save(); c.translate(x, y); c.scale(sc, sc)
    base = 0.0
    lands = [ti + 0.38 for _, ti, _ in STACK]
    for i, (fn, ti, h) in enumerate(STACK):
        if t < ti: break
        fall = prog(t, ti, ti + 0.38) ** 2
        yy = lerp(-1300, -base, fall)
        sx, sy = squash(t, lands[i], 0.3 if i in (0, 5) else 0.22)
        for j in range(i + 1, len(STACK)):                    # pressed by what lands on top
            if t >= lands[j]: sy *= 1 - 0.06 * math.exp(-(t - lands[j]) * 10)
        c.save(); c.translate(0, yy); c.scale(sx, sy)
        if fn is cheese: fn(c, t, lands[i])
        else: fn(c, t)
        c.restore()
        base += h
    c.restore()

def plate(c, t, x, y, sc=1.0):
    k = eo_back(prog(t, 0.75, 1.05), 2.5)
    if k <= 0: return
    c.save(); c.translate(x, y + (1 - k) * 60); c.scale(sc * k, sc * k)
    c.save(); c.scale(1, 0.16); c.arc(0, 40, 340, 0, 6.3); c.restore(); inked(c, CREAM)
    c.save(); c.scale(1, 0.12); c.arc(0, 40, 250, 0, 6.3); c.restore(); c.set_source_rgba(*INK, 0.12); c.set_line_width(3); c.stroke()
    c.restore()

CALLOUTS = [("smashed to order", 1.45, 2), ("real cheddar", 1.9, 3), ("crisp, never sad", 2.35, 4), ("toasted brioche", 3.45, 6)]
STACK_Y = [0, 66, 128, 144, 170, 200, 300]

def callouts(c, t):
    for i, (s, t0, layer) in enumerate(CALLOUTS):
        a = eo_back(prog(t, t0 + 0.35, t0 + 0.6), 2) * (1 - prog(t, 4.3, 4.55))
        if a <= 0: continue
        ty = PY - 20 - 1.25 * (STACK_Y[min(layer, 6)] + (60 if layer == 6 else 0))
        lx, ly = 1200, (810, 690, 570, 390)[i]
        c.save(); c.translate(lx, ly); c.scale(a, a)
        font(c, "URW Gothic", 40, True); w = text_w(c, s)
        rrect(c, -14, -44, w + 28, 60, 14); c.set_source_rgba(*INK, 1); c.save(); c.translate(5, 6); c.fill(); c.restore()
        rrect(c, -14, -44, w + 28, 60, 14); inked(c, CREAM, 4)
        plain(c, s, 0, 0, 40, INK, face="URW Gothic", bold=True)
        c.restore()
        if a > 0.9:
            ex = PX + 290; d = prog(t, t0 + 0.5, t0 + 0.8)
            pts = bezier((lx - 24, ly - 14), (lx - 90, ly - 14), (ex + 70, ty), (ex, ty), 30)
            c.set_source_rgb(*INK); c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND)
            k = max(2, int(d * 29)); c.move_to(*pts[0])
            for p in pts[1:k + 1]: c.line_to(*p)
            c.stroke()
            if d >= 1:
                a2 = math.atan2(pts[-1][1] - pts[-3][1], pts[-1][0] - pts[-3][0])
                for s_ in (-1, 1):
                    c.move_to(ex, ty); c.line_to(ex - 22 * math.cos(a2 + s_ * 0.5), ty - 22 * math.sin(a2 + s_ * 0.5))
                c.stroke()
            c.set_line_cap(cairo.LINE_CAP_BUTT)

# ── map ──
ROUTE = [(-470, 200), (-470, 40), (-160, 40), (-160, -120), (180, -120), (180, 60), (430, 60), (430, -180)]
def route_point(u):
    segs = [math.dist(a, b) for a, b in zip(ROUTE, ROUTE[1:])]; L = sum(segs) * u
    for (a, b), s in zip(zip(ROUTE, ROUTE[1:]), segs):
        if L <= s: k = L / s; return (lerp(a[0], b[0], k), lerp(a[1], b[1], k)), math.atan2(b[1] - a[1], b[0] - a[0])
        L -= s
    return ROUTE[-1], 0.0

def map_card(c, t, cx, cy, sc):
    w, h = 1240, 640
    c.save(); c.translate(cx, cy); c.scale(sc, sc)
    rrect(c, -w / 2 + 14, -h / 2 + 18, w, h, 40); c.set_source_rgb(*INK); c.fill()
    rrect(c, -w / 2, -h / 2, w, h, 40); inked(c, rgb("#FFF0D6"))
    c.save(); rrect(c, -w / 2, -h / 2, w, h, 40); c.clip()
    c.set_source_rgb(*rgb("#BFE3F0")); c.set_line_width(70)                # river
    c.move_to(-w / 2, 240); c.curve_to(-200, 160, 100, 330, w / 2, 230); c.stroke()
    g = np.random.default_rng(5)
    for bx in range(-620, 620, 155):                                        # blocks
        for by in range(-320, 320, 160):
            if by > 120 and bx > -400 and bx < 300: continue
            col = rgb("#C6E5A8") if g.random() < 0.18 else rgb("#F7E2BD")
            rrect(c, bx + 18, by + 18, 120, 124, 14); c.set_source_rgb(*col); c.fill()
    c.restore()
    u = eio_cubic(prog(t, 6.9, 9.3))
    c.set_source_rgb(*RED); c.set_line_width(14); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(*ROUTE[0])
    segs = [math.dist(a, b) for a, b in zip(ROUTE, ROUTE[1:])]; L = sum(segs) * u
    for a, b in zip(ROUTE, ROUTE[1:]):
        s = math.dist(a, b)
        if L >= s: c.line_to(*b); L -= s
        else: k = L / s; c.line_to(lerp(a[0], b[0], k), lerp(a[1], b[1], k)); break
    c.stroke(); c.set_line_cap(cairo.LINE_CAP_BUTT)
    for (px, py), lab, col in ((ROUTE[0], "C", RED), (ROUTE[-1], "", INK)):
        c.save(); c.translate(px, py)
        c.move_to(0, 0); c.curve_to(-30, -40, -34, -60, -34, -74); c.arc(0, -74, 34, math.pi, 0); c.curve_to(34, -60, 30, -40, 0, 0); c.close_path()
        inked(c, col, 5)
        if lab: plain(c, lab, 0, -60, 34, CREAM, face="URW Gothic", bold=True, align="center")
        else:
            c.move_to(-14, -66); c.line_to(0, -84); c.line_to(14, -66); c.line_to(14, -56); c.line_to(-14, -56); c.close_path(); c.set_source_rgb(*CREAM); c.fill()
        c.restore()
    (sx, sy), ang = route_point(u)
    bob = 3 * math.sin(t * 30) if 6.9 < t < 9.3 else 0
    c.save(); c.translate(sx, sy - 34 + bob)
    flip = -1 if abs(ang) > math.pi / 2 else 1
    c.scale(flip, 1)
    rrect(c, -26, -40, 40, 34, 8); inked(c, RED, 4)                          # delivery box
    c.move_to(-36, 0); c.line_to(30, 0); c.line_to(40, -22); c.line_to(22, -22); c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
    for wx in (-28, 30): c.arc(wx, 6, 11, 0, 6.3); inked(c, CREAM, 4)
    c.restore()
    mins = max(1, int(round(lerp(20, 1, u)))); here = u >= 1
    chip = "Here!" if here else f"Arriving in {mins} min"
    font(c, "URW Gothic", 34, True); cw = text_w(c, chip)
    rrect(c, -w / 2 + 34, -h / 2 + 34, cw + 50, 64, 32); inked(c, YEL if here else CREAM, 4)
    plain(c, chip, -w / 2 + 59, -h / 2 + 78, 34, INK, face="URW Gothic", bold=True)
    c.restore()

def fries(c):
    g = np.random.default_rng(2)
    for k in range(9):
        x = -70 + k * 17; hgt = 110 + g.uniform(-20, 30)
        c.save(); c.translate(x, -60); c.rotate((k - 4) * 0.05); rrect(c, -9, -hgt, 18, hgt, 4); inked(c, rgb("#FFD45A"), 4); c.restore()
    c.move_to(-110, -90); c.line_to(110, -90); c.line_to(85, 70); c.line_to(-85, 70); c.close_path(); inked(c, RED)
    sticker_text(c, "c", 0, 30, 70, CREAM, shadow=0)

def shake(c):
    c.move_to(-80, -110); c.line_to(80, -110); c.line_to(62, 80); c.line_to(-62, 80); c.close_path(); inked(c, CREAM)
    c.rectangle(-72, -40, 144, 40); c.set_source_rgb(*rgb("#F59BB0")); c.fill()
    c.save(); c.move_to(-80, -110); c.line_to(80, -110); c.line_to(62, 80); c.line_to(-62, 80); c.close_path(); c.set_source_rgb(*INK); c.set_line_width(LW); c.stroke(); c.restore()
    for x, y, r in ((-50, -120, 38), (0, -138, 44), (50, -120, 38), (0, -170, 30)): c.new_sub_path(); c.arc(x, y, r, 0, 6.3)
    inked(c, rgb("#FFFFFF"))
    c.save(); c.translate(30, -230); c.rotate(0.3); rrect(c, -8, -10, 16, 120, 6); inked(c, RED, 4); c.restore()
    c.arc(-6, -210, 18, 0, 6.3); inked(c, RED, 4)

def menu(c, t):
    items = [("Burgers.", "$8", 9.75), ("Fries.", "$3", 10.25), ("Shakes.", "$4", 10.75)]
    out = eio_cubic(prog(t, 11.9, 12.4))
    for i, (lab, price, t0) in enumerate(items):
        x = 480 + i * 480; k = eo_back(prog(t, t0, t0 + 0.4), 2.2)
        if k <= 0: continue
        y = 640 - out * 1200 * (1 + i * 0.15)
        sx, sy = squash(t, t0 + 0.25, 0.2)
        c.save(); c.translate(x, y); c.scale(1.3 * k * sx, 1.3 * k * sy)
        if i == 0: burger(c, 99, 0, 80, 0.48)
        elif i == 1: fries(c)
        else: c.translate(0, 40); shake(c)
        c.restore()
        if k > 0.5:
            sticker_text(c, lab, x, y + 290, 66, CREAM, sx=k, sy=k)
            c.save(); c.translate(x + 150, y - 190); c.rotate(0.2); c.scale(k, k)
            c.arc(0, 0, 50, 0, 6.3); inked(c, RED, 5); plain(c, price, 0, 14, 40, CREAM, face="URW Gothic", bold=True, align="center"); c.restore()

def bg_red_circle(c, t):
    r = eio_cubic(prog(t, 5.7, 6.3)) * 1500 * (1 - 0) if t < 9.4 else 0
    if t >= 9.4:
        k = eio_cubic(prog(t, 9.45, 9.95))                       # yellow comes back from the top
        c.set_source_rgb(*RED); c.rectangle(0, H * k, W, H); c.fill()
        c.set_source_rgb(*INK); c.rectangle(0, H * k - 8, W, 16); c.fill()
        return
    if r > 0:
        c.arc(PX, PY - 200, r, 0, 6.3); c.set_source_rgb(*INK); c.fill()
        c.arc(PX, PY - 200, max(0, r - 18), 0, 6.3); c.set_source_rgb(*RED); c.fill()

def draw(c, t):
    c.set_source_rgb(*YEL); c.paint()
    g = cairo.RadialGradient(W / 2, H / 2, 100, W / 2, H / 2, 1100)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.18); g.add_color_stop_rgba(1, 0.9, 0.5, 0, 0.1); c.set_source(g); c.paint()
    c.set_source_rgba(*INK, 0.06)                               # dot pattern
    for yy in range(0, H, 48):
        for xx in range((yy // 48 % 2) * 24, W, 48): c.arc(xx, yy, 4, 0, 6.3); c.fill()
    if t < 1.2:                                                 # hook
        k = prog(t, 0.0, 0.22); e = 2.2 - 1.2 * eo_back(k, 2.0) if k < 1 else 1.0
        shake_ = (1 - prog(t, 0.22, 0.6)) * 14
        out = eio_cubic(prog(t, 0.8, 1.1))
        sticker_text(c, "HUNGRY?", W / 2 + random.Random(int(t * 40)).uniform(-shake_, shake_), H / 2 + 90 - out * 900, 300, RED,
                     sx=e, sy=e, rot=-0.05, shadow=14)
    if t < 6.4:
        plate(c, t, PX, PY, 1.25)
        burger(c, t, PX, PY - 4, 1.25)
        callouts(c, t)
        if t > 3.9:
            sticker_text(c, "STACKED.", 1490, 560, 160, CREAM, sx=eo_back(prog(t, 3.9, 4.2), 2), sy=eo_back(prog(t, 3.9, 4.2), 2), rot=-0.06)
        if 4.0 < t < 6.4:                                       # steam
            c.set_source_rgba(1, 1, 1, 0.8); c.set_line_width(8); c.set_line_cap(cairo.LINE_CAP_ROUND)
            for k in range(3):
                ph = ((t - 4.0) * 0.7 + k / 3) % 1
                x0, y0 = PX - 110 + k * 110, PY - 520 - ph * 160
                c.save(); c.set_source_rgba(1, 1, 1, 0.8 * math.sin(ph * math.pi))
                c.move_to(x0, y0)
                for j in range(1, 8): c.line_to(x0 + 14 * math.sin(j * 1.2 + t * 4 + k), y0 - j * 14)
                c.stroke(); c.restore()
            c.set_line_cap(cairo.LINE_CAP_BUTT)
    bg_red_circle(c, t)
    if 6.0 < t < 10.4:
        e = eo_back(prog(t, 6.2, 6.7), 1.5); drop = eio_cubic(prog(t, 9.35, 9.8))
        map_card(c, t, W / 2, lerp(H + 500, 600, e) + drop * 1100, 1.0)
        if t < 9.8:
            reveal(c, "Hot at your door.", W / 2, 190, 100, t, 6.4, CREAM, face="URW Gothic", bold=True, t_out=9.1, stagger=0.02)
    if 9.6 < t < 12.6: menu(c, t)
    if t > 12.1:
        k = eo_back(prog(t, 12.2, 12.6), 2.4)
        if k > 0: sticker_text(c, "crumb", W / 2, 560, 260, RED, sx=k, sy=k, rot=-0.04, shadow=16)
        endcard_line(c, "Eat happy.", 680, 60, INK, t, 12.8, track=-1)
        b = eo_back(prog(t, 13.3, 13.7), 2.2); press = 1 - 0.08 * math.sin(math.pi * prog(t, 14.3, 14.5))
        if b > 0:
            c.save(); c.translate(W / 2, 810); c.scale(b * press, b * press)
            rrect(c, -170 + 8, -46 + 10, 340, 92, 46); c.set_source_rgb(*INK); c.fill()
            rrect(c, -170, -46, 340, 92, 46); inked(c, INK, 4)
            plain(c, "Order now", 0, 14, 40, YEL, face="URW Gothic", bold=True, align="center"); c.restore()
            rp = prog(t, 14.4, 15.0)
            if 0 < rp < 1:
                c.set_source_rgba(*INK, 1 - rp); c.set_line_width(6); c.arc(W / 2 + 120, 830, 30 + 160 * rp, 0, 6.3); c.stroke()
            hx = lerp(W / 2 + 480, W / 2 + 128, eio_cubic(prog(t, 13.7, 14.3))); hy = lerp(1000, 840, eio_cubic(prog(t, 13.7, 14.3)))
            if t > 13.7:                                            # cursor hand
                c.save(); c.translate(hx, hy); c.scale(press, press); c.rotate(-0.3)
                rrect(c, -12, -60, 24, 70, 12); inked(c, CREAM, 4)
                rrect(c, -30, 0, 60, 60, 20); inked(c, CREAM, 4); c.restore()

def render_frame(n):
    t = n / FPS; s, c = new_ctx(); draw(c, t)
    return finish(arr(s), n, paper=0.25, grain_amt=2.2, vignette=0.1).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); B = 60 / 118
    m.add(sfx.thud(0.5), 0.0, 0.8); m.add(sfx.kick(0.6, 160, 40), 0.0, 0.6)
    for n_ in (50, 57, 62, 66): m.add(sfx.bass(sfx.note(n_), 0.4, 3000), 0.0, 0.12)
    m.add(sfx.whoosh(0.4, 400, 5000), 0.8, 0.2); m.add(sfx.tock(1200, 0.06), 0.95, 0.4)
    for i, (_, ti, _) in enumerate(STACK):
        m.add(sfx.whoosh(0.35, 800, 3000), ti, 0.1)
        m.add(sfx.boing(420 - i * 30, 160, 0.25), ti + 0.38, 0.3, (i - 3) * 0.15); m.add(sfx.thud(0.2), ti + 0.38, 0.35)
    for _, t0, _ in CALLOUTS: m.add(sfx.tock(3000, 0.04), t0 + 0.4, 0.2, 0.5)
    m.add(sfx.clap(), 3.9, 0.5, rev=0.4); m.add(sfx.kick(0.5, 150, 45), 3.9, 0.5)
    m.add(sfx.whoosh(0.6, 200, 4000), 5.7, 0.3)
    walk = [38, 38, 45, 43, 41, 41, 45, 40]
    for k, b in enumerate(np.arange(1.0, 12.1, B)):
        if 5.6 < b < 6.3: continue
        m.add(sfx.kick(0.3, 130, 50), b, 0.5 if k % 2 == 0 else 0.2)
        if k % 2: m.add(sfx.snare(0.2), b, 0.14, rev=0.3)
        m.add(sfx.hat(0.04), b + B / 2, 0.08, 0.3)
        m.add(sfx.bass(sfx.note(walk[k % 8]), 0.3, 900), b, 0.3)
    T = sfx.tt(2.4); buzz = np.sign(np.sin(2 * np.pi * np.cumsum(140 + 30 * np.sin(T * 7)) / sfx.SR)) * 0.2
    m.add(sfx.lp(buzz, 1200) * np.sin(np.pi * T / 2.4), 6.9, 0.25)
    for k in range(20): m.add(sfx.tock(2200, 0.03), 6.9 + k * 0.12, 0.12)
    m.add(sfx.bell(sfx.note(84), 1.2), 9.3, 0.15); m.add(sfx.bell(sfx.note(88), 1.2), 9.42, 0.12)
    m.add(sfx.whoosh(0.5, 300, 5000), 9.4, 0.2)
    for i, t0 in enumerate((9.75, 10.25, 10.75)): m.add(sfx.boing(500 + i * 120, 260, 0.2), t0 + 0.25, 0.3); m.add(sfx.marimba(sfx.note(72 + i * 4), 0.5), t0, 0.2)
    m.add(sfx.whoosh(0.5, 300, 5000), 11.9, 0.2)
    m.add(sfx.boing(300, 120, 0.3), 12.4, 0.4); m.add(sfx.kick(0.5, 150, 45), 12.4, 0.5)
    for n_ in (60, 64, 67, 72): m.add(sfx.marimba(sfx.note(n_), 1.0), 12.8 + (n_ - 60) * 0.02, 0.12)
    m.add(sfx.boing(800, 500, 0.12), 13.4, 0.15)
    m.add(sfx.tock(1800, 0.05), 14.4, 0.5); m.add(sfx.bell(sfx.note(88), 1.6), 14.45, 0.12, rev=0.4)
    m.master(path, rt=1.2, wet=0.15, drive=1.6)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "25_crumb", make_audio)
