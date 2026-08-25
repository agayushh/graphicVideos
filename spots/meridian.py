#!/usr/bin/env python3
"""23 · MERIDIAN — 18s automatic-watch spot (fictional brand). Macro of a ticking movement, pull back through the
open-heart dial to the whole watch, specs, end card."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 18.0, 60
CREAM, GOLD, MUTE = rgb("#F2EBDD"), rgb("#D9B26C"), rgb("#8C877E")
BPS = 4                                       # beats per second (28,800 per hour)

# movement layout (units: movement radius = 400)
BARREL = ((-150, -130), 150, 96)
CENTRE = ((60, 0), 97, 62)
THIRD = ((204.6, 83.5), 70, 45)
FOURTH = ((139.6, 196.0), 60, 38)
ESCAPE = ((41.0, 213.0), 40, 20)
BAL = (-150, 210); BAL_R = 118
APERTURE = 138

def ticks(t):
    """beat counter with a snappy, slightly overshooting step on every beat"""
    k = math.floor(t * BPS); f = t * BPS - k
    return k + eo_back(min(1.0, f / 0.14), 2.2)

def gear_angles(t):
    e = ticks(t) * (2 * math.pi / ESCAPE[2]) / 2
    f = -e * ESCAPE[2] / FOURTH[2] + 0.1
    th = -f * FOURTH[2] / THIRD[2] + 0.05
    ce = -th * THIRD[2] / CENTRE[2] + 0.03
    ba = -ce * CENTRE[2] / BARREL[2]
    return {"escape": e, "fourth": f, "third": th, "centre": ce, "barrel": ba}

def gear(c, pos, r, n, ang, profile=((0, 0), (0.18, 1), (0.42, 1), (0.6, 0)), depth=None, spokes=5, z=1.0):
    depth = depth or max(4.0, r * 0.07)
    c.save(); c.translate(*pos)
    g = cairo.LinearGradient(-r, -r, r, r)
    g.add_color_stop_rgb(0, 1.0, 0.90, 0.64); g.add_color_stop_rgb(0.5, 0.83, 0.66, 0.38); g.add_color_stop_rgb(1, 0.48, 0.34, 0.16)
    c.rotate(ang)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    p = 2 * math.pi / n
    for i in range(n):
        for fr, tip in profile:
            a = (i + fr) * p; rr = r - depth + depth * tip
            (c.line_to if i or fr else c.move_to)(rr * math.cos(a), rr * math.sin(a))
    c.close_path()
    c.new_sub_path(); c.arc_negative(0, 0, r * 0.74, 2 * math.pi, 0)
    c.set_source(g); c.fill_preserve()
    c.set_source_rgba(1, 0.95, 0.8, 0.35); c.set_line_width(0.8); c.stroke()
    c.set_fill_rule(cairo.FILL_RULE_WINDING)
    for k in range(spokes):                                   # spokes
        a = k * 2 * math.pi / spokes
        c.save(); c.rotate(a); rrect(c, r * 0.18, -r * 0.055, r * 0.6, r * 0.11, r * 0.03); c.restore()
    c.arc(0, 0, r * 0.26, 0, 6.3); c.set_source(g); c.fill()
    c.set_source_rgba(0.3, 0.2, 0.08, 0.12); c.set_line_width(0.6)       # circular graining on the rim
    for k in range(5): c.arc(0, 0, r * (0.77 + k * 0.04), 0, 6.3); c.stroke()
    c.restore()
    jewel(c, pos, max(5, r * 0.08))

def jewel(c, pos, r):
    c.save(); c.translate(*pos)
    c.set_source_rgb(0.75, 0.72, 0.68); c.arc(0, 0, r * 1.5, 0, 6.3); c.fill()
    rg = cairo.RadialGradient(-r * 0.3, -r * 0.3, 0, 0, 0, r)
    rg.add_color_stop_rgb(0, 1.0, 0.45, 0.5); rg.add_color_stop_rgb(0.5, 0.72, 0.04, 0.12); rg.add_color_stop_rgb(1, 0.35, 0.0, 0.05)
    c.set_source(rg); c.arc(0, 0, r, 0, 6.3); c.fill()
    c.set_source_rgba(1, 1, 1, 0.7); c.arc(-r * 0.35, -r * 0.35, r * 0.22, 0, 6.3); c.fill()
    c.restore()

def screw(c, pos, r, ang):
    c.save(); c.translate(*pos); c.rotate(ang)
    rg = cairo.RadialGradient(-r * 0.3, -r * 0.4, 0, 0, 0, r)
    rg.add_color_stop_rgb(0, 0.45, 0.55, 0.95); rg.add_color_stop_rgb(1, 0.05, 0.1, 0.35)
    c.set_source(rg); c.arc(0, 0, r, 0, 6.3); c.fill()
    c.set_source_rgb(0.02, 0.03, 0.08); c.rectangle(-r, -r * 0.14, 2 * r, r * 0.28); c.fill()
    c.restore()

_plate = {}
def plate_surface():
    if "s" not in _plate:
        S = 2; R = 425; sz = 2 * R * S
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, sz, sz); c = cairo.Context(s)
        c.translate(R * S, R * S); c.scale(S, S)
        rg = cairo.RadialGradient(-120, -160, 0, 0, 0, 420)
        rg.add_color_stop_rgb(0, 0.34, 0.34, 0.36); rg.add_color_stop_rgb(1, 0.16, 0.16, 0.18)
        c.arc(0, 0, 402, 0, 6.3); c.set_source(rg); c.fill()
        c.save(); c.arc(0, 0, 400, 0, 6.3); c.clip()
        g = np.random.default_rng(9)
        for yy in range(-420, 421, 17):                       # perlage
            for xx in range(-420, 421, 17):
                x, y = xx + (yy // 17 % 2) * 8.5 + g.uniform(-1, 1), yy + g.uniform(-1, 1)
                pg = cairo.RadialGradient(x - 4, y - 4, 1, x, y, 13)
                pg.add_color_stop_rgba(0, 1, 1, 1, 0.16); pg.add_color_stop_rgba(0.7, 1, 1, 1, 0.03); pg.add_color_stop_rgba(1, 0, 0, 0, 0.14)
                c.set_source(pg); c.arc(x, y, 13, 0, 6.3); c.fill()
        c.restore()
        c.set_source_rgba(1, 1, 1, 0.15); c.set_line_width(2); c.arc(0, 0, 399, 0, 6.3); c.stroke()
        _plate["s"] = s
    return _plate["s"]

def balance(c, t):
    a = 1.25 * math.sin(2 * math.pi * BPS / 2 * t)
    x, y = BAL
    c.save(); c.translate(x, y)
    c.set_source_rgb(0.62, 0.70, 0.86); c.set_line_width(1.1)          # hairspring breathes
    for i in range(700):
        u = i / 699; rr = 14 + 70 * u; th = u * 13 * 2 * math.pi + a * (1 - u) * 1.4
        (c.line_to if i else c.move_to)(rr * math.cos(th), rr * math.sin(th))
    c.stroke()
    c.rotate(a)
    g = cairo.LinearGradient(-BAL_R, -BAL_R, BAL_R, BAL_R)
    g.add_color_stop_rgb(0, 1.0, 0.9, 0.62); g.add_color_stop_rgb(1, 0.5, 0.36, 0.17)
    c.set_source(g); c.set_line_width(16); c.arc(0, 0, BAL_R - 8, 0, 6.3); c.stroke()
    for k in range(3):
        c.save(); c.rotate(k * 2 * math.pi / 3); rrect(c, 0, -5, BAL_R - 10, 10, 4); c.set_source(g); c.fill(); c.restore()
    for k in range(10):
        ang = k * 2 * math.pi / 10
        c.set_source_rgb(0.9, 0.78, 0.5); c.arc((BAL_R + 2) * math.cos(ang), (BAL_R + 2) * math.sin(ang), 5, 0, 6.3); c.fill()
    c.restore()
    # balance cock (steel bridge) with its jewel
    c.save(); c.translate(x, y); c.rotate(math.radians(160))
    sg = cairo.LinearGradient(0, -40, 0, 40); sg.add_color_stop_rgb(0, 0.86, 0.87, 0.9); sg.add_color_stop_rgb(1, 0.45, 0.46, 0.5)
    c.move_to(-18, -20); c.line_to(150, -30); c.line_to(166, 0); c.line_to(150, 30); c.line_to(-18, 20); c.arc(0, 0, 26, math.pi * 0.75, math.pi * 1.25)
    c.close_path(); c.set_source(sg); c.fill()
    c.set_source_rgba(0, 0, 0, 0.12); c.set_line_width(0.7)
    for k in range(-18, 22, 6): c.move_to(20, k); c.line_to(160, k * 1.4)
    c.stroke()
    c.restore()
    jewel(c, BAL, 9)
    screw(c, (x - 140, y + 52), 9, 0.4)
    # pallet fork rocking between the escape wheel and the balance
    fx, fy = (x + ESCAPE[0][0]) / 2 + 20, (y + ESCAPE[0][1]) / 2 - 40
    rock = 0.16 * math.tanh(4 * math.sin(2 * math.pi * BPS / 2 * t))
    c.save(); c.translate(fx, fy); c.rotate(rock)
    c.set_source_rgb(0.78, 0.8, 0.84); c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(-80, 30); c.line_to(0, 0); c.line_to(60, 40); c.move_to(0, 0); c.line_to(48, -18); c.stroke()
    c.set_source_rgb(0.72, 0.04, 0.12); c.rectangle(54, 36, 12, 8); c.rectangle(44, -24, 8, 12); c.fill()
    c.set_line_cap(cairo.LINE_CAP_BUTT); c.restore()
    jewel(c, (fx, fy), 5)

def movement(c, t):
    c.save(); c.scale(0.5, 0.5); c.set_source_surface(plate_surface(), -850, -850); c.paint(); c.restore()
    A = gear_angles(t)
    gear(c, *BARREL, A["barrel"], spokes=6)
    c.save(); c.translate(*BARREL[0]); c.rotate(A["barrel"] * 0.2)        # barrel cover with a sunburst
    c.arc(0, 0, 98, 0, 6.3); c.set_source_rgb(0.7, 0.71, 0.74); c.fill()
    for k in range(90):
        c.move_to(0, 0); c.line_to(98 * math.cos(k * 0.0698), 98 * math.sin(k * 0.0698))
    c.set_source_rgba(1, 1, 1, 0.12); c.set_line_width(0.6); c.stroke(); c.restore()
    screw(c, BARREL[0], 16, A["barrel"] * 3)
    gear(c, *CENTRE, A["centre"])
    gear(c, *THIRD, A["third"])
    gear(c, *FOURTH, A["fourth"])
    gear(c, *ESCAPE, A["escape"], profile=((0, 0), (0.06, 1), (0.22, 0.75), (0.7, 0)), depth=14, spokes=4)
    balance(c, t)
    for p, a in (((-300, -40), 0.3), ((240, -180), 1.2), ((310, 150), 2.2), ((-40, -300), 0.8), ((-30, 120), 2.9)):
        screw(c, p, 10, a)

def dial(c, t, a):
    c.save()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.arc(0, 0, 400, 0, 6.3); c.new_sub_path(); c.arc(*BAL, APERTURE, 0, 6.3)
    rg = cairo.RadialGradient(0, 0, 0, 0, 0, 420)
    rg.add_color_stop_rgba(0, 0.11, 0.17, 0.31, a); rg.add_color_stop_rgba(1, 0.03, 0.05, 0.11, a)
    c.set_source(rg); c.fill_preserve(); c.save(); c.clip()
    for k in range(240):                                      # sunburst
        ang = k * 2 * math.pi / 240
        c.move_to(0, 0); c.line_to(420 * math.cos(ang), 420 * math.sin(ang))
        c.set_source_rgba(1, 1, 1, (0.035 if k % 2 else 0.0) * a); c.set_line_width(2.2); c.stroke()
    c.restore(); c.set_fill_rule(cairo.FILL_RULE_WINDING)
    c.set_source_rgba(*GOLD, a); c.set_line_width(3); c.arc(*BAL, APERTURE, 0, 6.3); c.stroke()
    for k in range(60):                                       # minute track
        ang = k * 2 * math.pi / 60 - math.pi / 2
        p = (380 * math.cos(ang), 380 * math.sin(ang))
        if math.dist(p, BAL) < APERTURE + 12: continue
        c.move_to(372 * math.cos(ang), 372 * math.sin(ang)); c.line_to(388 * math.cos(ang), 388 * math.sin(ang))
        c.set_source_rgba(*CREAM, 0.6 * a); c.set_line_width(2); c.stroke()
    for k in range(12):                                       # applied indices
        ang = k * 2 * math.pi / 12 - math.pi / 2
        mid = (320 * math.cos(ang), 320 * math.sin(ang))
        if math.dist(mid, BAL) < APERTURE + 40: continue
        c.save(); c.translate(*mid); c.rotate(ang)
        for dx in ((-9, 9) if k == 0 else (0,)):
            c.save(); c.translate(0, dx)
            rrect(c, -36, -6, 72, 12, 3); c.set_source_rgba(0, 0, 0, 0.4 * a); c.save(); c.translate(3, 4); c.fill(); c.restore()
            rrect(c, -36, -6, 72, 12, 3)
            gg = cairo.LinearGradient(0, -6, 0, 6); gg.add_color_stop_rgba(0, 1, 0.92, 0.7, a); gg.add_color_stop_rgba(1, 0.6, 0.44, 0.2, a)
            c.set_source(gg); c.fill(); c.restore()
        c.restore()
    plain(c, "MERIDIAN", 0, -200, 30, CREAM, face="P052", bold=True, track=8, align="center", alpha=a)
    plain(c, "AUTOMATIC", 0, -168, 14, GOLD, face="Nimbus Sans", track=6, align="center", alpha=a)
    c.restore()

def hand(c, ang, length, width, tail, col, a):
    c.save(); c.rotate(ang)
    for off, cc, aa in (((6, 9), (0, 0, 0), 0.45), ((0, 0), None, 1)):
        c.save(); c.translate(*off)
        c.move_to(-width / 2, tail); c.line_to(-width * 0.35, -length); c.line_to(0, -length - width * 0.8)
        c.line_to(width * 0.35, -length); c.line_to(width / 2, tail); c.close_path()
        if cc: c.set_source_rgba(*cc, aa * a)
        else:
            g = cairo.LinearGradient(-width / 2, 0, width / 2, 0)
            g.add_color_stop_rgba(0, *[min(1, v * 1.2) for v in col], a); g.add_color_stop_rgba(0.5, *col, a); g.add_color_stop_rgba(0.51, *[v * 0.6 for v in col], a)
            g.add_color_stop_rgba(1, *[v * 0.75 for v in col], a); c.set_source(g)
        c.fill(); c.restore()
    c.restore()

def case(c, t):
    fade = lerp(3000, 700, eio_cubic(prog(t, 13.4, 14.4)))
    for sgn in (-1, 1):                                       # strap + lugs
        c.save(); c.scale(1, sgn)
        c.push_group()
        c.move_to(-170, 380); c.line_to(170, 380); c.line_to(176, 1400); c.line_to(-176, 1400); c.close_path()
        sg = cairo.LinearGradient(-176, 0, 176, 0)
        for o, v in ((0, 0.08), (0.15, 0.17), (0.5, 0.13), (0.85, 0.17), (1, 0.07)): sg.add_color_stop_rgb(o, v * 1.2, v * 0.9, v * 0.7)
        c.set_source(sg); c.fill()
        c.set_dash([10, 8]); c.set_source_rgba(0.75, 0.6, 0.4, 0.6); c.set_line_width(2)
        c.move_to(-150, 470); c.line_to(-154, 1400); c.move_to(150, 470); c.line_to(154, 1400); c.stroke(); c.set_dash([])
        c.pop_group_to_source()
        mk = cairo.LinearGradient(0, fade - 260, 0, fade); mk.add_color_stop_rgba(0, 0, 0, 0, 1); mk.add_color_stop_rgba(1, 0, 0, 0, 0)
        c.mask(mk)
        for x in (-215, 140):
            c.move_to(x, 300); c.line_to(x + 75, 300); c.line_to(x + 70, 500); c.line_to(x + 8, 500); c.close_path()
            lg = cairo.LinearGradient(x, 0, x + 75, 0); lg.add_color_stop_rgb(0, 0.42, 0.43, 0.46); lg.add_color_stop_rgb(0.5, 0.9, 0.91, 0.93); lg.add_color_stop_rgb(1, 0.38, 0.39, 0.42)
            c.set_source(lg); c.fill()
        c.restore()
    rrect(c, 440, -38, 54, 76, 10)                            # crown
    cg = cairo.LinearGradient(0, -38, 0, 38); cg.add_color_stop_rgb(0, 0.95, 0.95, 0.96); cg.add_color_stop_rgb(1, 0.35, 0.36, 0.4)
    c.set_source(cg); c.fill()
    c.set_source_rgba(0, 0, 0, 0.35); c.set_line_width(1.5)
    for k in range(-30, 34, 7): c.move_to(462, k); c.line_to(494, k)
    c.stroke()
    bg = cairo.LinearGradient(-450, -450, 450, 450)
    for o, v in ((0, 0.95), (0.3, 0.55), (0.5, 0.85), (0.7, 0.4), (1, 0.75)): bg.add_color_stop_rgb(o, v, v, v * 1.02)
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    c.arc(0, 0, 452, 0, 6.3); c.new_sub_path(); c.arc(0, 0, 400, 0, 6.3); c.set_source(bg); c.fill()
    c.set_fill_rule(cairo.FILL_RULE_WINDING)
    c.set_source_rgba(0, 0, 0, 0.5); c.set_line_width(3); c.arc(0, 0, 401, 0, 6.3); c.stroke()
    c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(1.5); c.arc(0, 0, 451, 0, 6.3); c.stroke()

def camera(t):
    if t < 4.2:
        u = t / 4.2
        return 3.4 - 0.15 * u, lerp(-120, 110, u), lerp(-60, 100, u), W / 2, H / 2
    if t < 7.0:
        u = prog(t, 4.2, 7.0)
        return 3.6 - 0.2 * u, BAL[0] + 10 * u, BAL[1] - 6 * u, W / 2, H / 2
    if t < 13.4:
        k = eio_cubic(prog(t, 7.0, 9.0))
        z = math.exp(lerp(math.log(3.4), math.log(0.95), k)) * (1 + 0.04 * prog(t, 9.0, 13.4))
        return z, lerp(BAL[0] + 10, 0, k), lerp(BAL[1] - 6, 0, k), lerp(W / 2, 640, k), H / 2
    k = eio_cubic(prog(t, 13.4, 14.4))
    return lerp(0.988, 0.56, k), 0, 0, lerp(640, W / 2, k), lerp(H / 2, 410, k)

def draw(c, t):
    c.set_source_rgb(0.035, 0.035, 0.04); c.paint()
    rg = cairo.RadialGradient(W / 2, H / 2, 0, W / 2, H / 2, 1100)
    rg.add_color_stop_rgba(0, 0.16, 0.13, 0.09, 1); rg.add_color_stop_rgba(1, 0, 0, 0, 0); c.set_source(rg); c.paint()
    z, fx, fy, sx, sy = camera(t)
    c.save(); c.translate(sx, sy); c.scale(z, z); c.translate(-fx, -fy)
    if z < 3.0 or t > 6.9: case(c, t)
    movement(c, t)
    da = prog(t, 7.5, 8.4)
    if da > 0:
        dial(c, t, da)
        k = eio_cubic(prog(t, 8.0, 9.4))
        mins = 8.25 * k; hrs = 10 * k + mins / 60
        hand(c, hrs / 12 * 2 * math.pi, 210, 22, 30, GOLD, da)
        hand(c, mins / 60 * 2 * math.pi, 330, 16, 36, GOLD, da)
        sec = ticks(t) * 2 * math.pi / (60 * BPS) + 4.2
        c.save(); c.rotate(sec); c.set_source_rgba(0.85, 0.32, 0.22, da)
        c.rectangle(-1.6, -360, 3.2, 440); c.fill(); c.arc(0, 60, 9, 0, 6.3); c.fill(); c.restore()
        c.set_source_rgba(*GOLD, da); c.arc(0, 0, 13, 0, 6.3); c.fill()
        c.set_source_rgba(0.2, 0.15, 0.05, da); c.arc(0, 0, 4, 0, 6.3); c.fill()
    # crystal reflection
    c.save(); c.arc(0, 0, 400, 0, 6.3); c.clip()
    rg2 = cairo.RadialGradient(-160, -200, 0, -160, -200, 520)
    rg2.add_color_stop_rgba(0, 1, 1, 1, 0.07); rg2.add_color_stop_rgba(1, 1, 1, 1, 0); c.set_source(rg2); c.paint()
    sw = prog(t, 10.3, 11.5)
    if 0 < sw < 1:
        x = lerp(-700, 700, eio_cubic(sw)); lg = cairo.LinearGradient(x - 160, -160, x + 160, 160)
        lg.add_color_stop_rgba(0, 1, 1, 1, 0); lg.add_color_stop_rgba(0.5, 1, 1, 1, 0.22); lg.add_color_stop_rgba(1, 1, 1, 1, 0)
        c.set_source(lg); c.paint()
    c.restore()
    c.restore()

def macro_title(c, t, s, t0, t1, sub=None):
    if t0 - 0.1 < t < t1 + 0.7:
        reveal(c, s, 130, 930, 118, t, t0, CREAM, face="P052", bold=True, align="left", stagger=0.03, t_out=t1, track=-1)
        if sub:
            a = prog(t, t0 + 0.3, t0 + 0.6) * (1 - prog(t, t1, t1 + 0.3))
            plain(c, sub, 136, 990, 19, GOLD, face="Nimbus Sans", bold=True, track=8, alpha=a)

def draw_text(c, t):
    if t < 7.2:                                               # scrim keeps macro type readable
        g = cairo.LinearGradient(0, 640, 0, H); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.78 * (1 - prog(t, 6.9, 7.2)))
        c.set_source(g); c.rectangle(0, 640, W, H - 640); c.fill()
    macro_title(c, t, "212 parts.", 0.3, 2.0, "ASSEMBLED BY HAND")
    macro_title(c, t, "One heartbeat.", 2.3, 3.95)
    macro_title(c, t, "28,800 beats an hour.", 4.35, 5.6, "THE BALANCE WHEEL")
    macro_title(c, t, "Regulated by hand.", 5.85, 6.85)
    if 9.2 < t < 13.9:
        x0, to = 1130, 13.0
        reveal(c, "Built to", x0, 400, 104, t, 9.3, CREAM, face="P052", bold=True, align="left", t_out=to, stagger=0.03)
        reveal(c, "the second.", x0, 510, 104, t, 9.45, CREAM, face="P052", bold=True, italic=True, align="left", t_out=to + 0.05, stagger=0.03)
        k = eo_expo(prog(t, 9.9, 10.6)) * (1 - eio_cubic(prog(t, to, to + 0.4)))
        c.set_source_rgb(*GOLD); c.rectangle(x0 + 4, 572, 120 * k, 3); c.fill()
        for i, s in enumerate(("72-HOUR POWER RESERVE", "SAPPHIRE CRYSTAL, BOTH SIDES", "WATER-RESISTANT TO 100 M")):
            a = eo_cubic(prog(t, 10.2 + i * 0.25, 10.7 + i * 0.25)) * (1 - prog(t, to + 0.1 * i, to + 0.3 + 0.1 * i))
            plain(c, s, x0 + 4 + 24 * (1 - a), 650 + i * 50, 22, CREAM, face="Nimbus Sans", track=6, alpha=a)
    if t > 14.3:
        endcard_line(c, "MERIDIAN", 870, 92, GOLD, t, 14.5, face="P052", track=34)
        endcard_line(c, "Time, kept honestly.", 940, 44, CREAM, t, 14.95, face="P052", bold=False, italic=True)
        a = prog(t, 15.5, 16.0)
        plain(c, "AUTOMATIC  ·  40 MM  ·  HAND-FINISHED", W / 2, 1000, 16, MUTE, face="Nimbus Sans", track=6, align="center", alpha=a)

def render_frame(n):
    t = n / FPS
    s, c = new_ctx(); draw(c, t); img = arr(s)
    img = bloom(img, threshold=200, amount=0.35, radii=(4, 14))
    s2, c2 = new_ctx(); draw_text(c2, t); img = overlay(img, s2)
    if abs(t - 4.2) < 1 / FPS or abs(t - 7.0) < 0.5 / FPS: img = img * 0.6         # cut flash-down
    return finish(img, n, grain_amt=2.6, vignette=0.35).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    for k in range(int(DUR * BPS)):                           # the movement itself
        tk = k / BPS; loud = 0.5 if tk < 7.0 else (0.22 if tk < 14.0 else 0.12)
        m.add(sfx.tock(4200 if k % 2 else 3500, 0.03), tk + 0.004, loud * 0.5, -0.2 if k % 2 else 0.2)
        m.add(sfx.hp(sfx.noise(0.012), 5000) * np.exp(-sfx.tt(0.012) * 300), tk + 0.03, loud * 0.12)
    drone = lambda n_, t0, d, g: m.add(sfx.lp(sfx.rhodes(sfx.note(n_), d), 900), t0, g, rev=0.6)
    for t0, ns in ((0.0, (38, 45, 50)), (2.3, (36, 43, 48)), (4.2, (41, 48, 53)), (5.85, (40, 47, 52))):
        for n_ in ns: drone(n_, t0, 3.0, 0.07)
    for t0 in (0.3, 2.3, 4.2, 5.85): m.add(sfx.thud(0.5), t0, 0.5); m.add(sfx.kick(0.6, 80, 35), t0, 0.35)
    y, u = sfx.sweep(1.6, 200, 9000, 2.5); m.add(y * u ** 2, 5.4, 0.12)
    m.add(sfx.whoosh(2.0, 120, 3000), 7.0, 0.22)
    m.add(sfx.kick(0.9, 90, 32), 9.0, 0.6); m.add(sfx.thud(0.6), 9.0, 0.4)
    B = 60 / 120
    for n_ in (45, 52, 57, 61, 64): drone(n_ + 12, 9.0, 4.4, 0.05)
    for k, b in enumerate(np.arange(9.0, 13.4, B)):
        m.add(sfx.lp(sfx.kick(0.4, 100, 40), 1200), b, 0.32)
        if k % 2: m.add(sfx.lp(sfx.snare(0.25), 3500), b, 0.07, rev=0.4)
        m.add(sfx.bass(sfx.note((33, 33, 36, 31)[k // 2 % 4]), 0.45, 300), b, 0.3)
    m.add(sfx.whoosh(0.8, 300, 6000), 10.3, 0.1)
    for i in range(3): m.add(sfx.tock(2600, 0.04), 10.2 + i * 0.25, 0.15)
    m.add(sfx.whoosh(1.0, 200, 4000), 13.4, 0.15)
    for n_ in (45, 52, 57, 64, 69): drone(n_, 14.4, 3.6, 0.06)
    m.add(sfx.bell(sfx.note(81), 3.2), 14.5, 0.12, rev=0.7); m.add(sfx.bell(sfx.note(76), 3.0), 14.95, 0.07, rev=0.7)
    m.master(path, rt=2.2, wet=0.3, drive=1.4)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "23_meridian", make_audio)
