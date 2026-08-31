#!/usr/bin/env python3
"""27 · NORTHBOUND — 18s studio reel (fictional studio). Type in real perspective: a tunnel of words, rotating type
cylinders, a Swiss index, then the wordmark."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *

DUR, FPS = 18.0, 60
BG, WHITE, LIME, GREY = rgb("#0B0B0D"), rgb("#F4F4F0"), rgb("#D4FF3A"), rgb("#5E5E66")
FACE = "Nimbus Sans"
CX, CY = W / 2, H / 2

# ── 1 · tunnel ──
RING_TXT = "DESIGN — MOTION — BRAND — TYPE — "
NR, SPACING, FOC, RW = 14, 260.0, 900.0, 560.0

def tunnel(c, t, amount):
    if amount <= 0: return
    speed = 900 + 500 * prog(t, 3.4, 4.5)
    n_ch = 64
    rings = []
    for k in range(NR):
        z = (k * SPACING - t * speed) % (NR * SPACING) + 60
        rings.append((z, k))
    font(c, FACE, 100, True)
    for z, k in sorted(rings, reverse=True):
        a = prog(z, NR * SPACING, NR * SPACING * 0.55) * prog(z, 60, 420) * amount
        if a <= 0.01: continue
        sc = FOC / z; r = RW * sc
        size = 2 * math.pi * RW / n_ch * 1.15 * sc
        col = LIME if k % 4 == 0 else WHITE
        spin = (0.25 if k % 2 else -0.25) * t + k * 0.4
        c.set_font_size(size)
        for i in range(n_ch):
            ch = RING_TXT[(i + k * 3) % len(RING_TXT)]
            if ch == " ": continue
            ang = spin + i * 2 * math.pi / n_ch
            x, y = CX + r * math.cos(ang), CY + r * math.sin(ang)
            if not (-size < x < W + size and -size < y < H + size): continue
            c.save(); c.translate(x, y); c.rotate(ang + math.pi / 2)
            ex = c.text_extents(ch); c.move_to(-ex.x_advance / 2, size * 0.36)
            c.set_source_rgba(*col, a); c.show_text(ch); c.restore()

# ── 2 · cylinders ──
ROWS = ["IDENTITY · ", "MOTION · ", "PRODUCT · ", "CAMPAIGNS · ", "TYPE · "]
ROW_Y = [-340, -170, 0, 170, 340]
CR, CD, CF = 720.0, 1850.0, 1350.0

def cylinders(c, t, amount, spin_boost):
    if amount <= 0: return
    size = 118
    font(c, FACE, size, True)
    items = []
    for r_i, (txt, ry) in enumerate(zip(ROWS, ROW_Y)):
        adv = [c.text_extents(ch).x_advance for ch in txt]
        unit = sum(adv); reps = max(1, int(2 * math.pi * CR // unit))
        circ = unit * reps
        rot = (1 if r_i % 2 else -1) * (0.35 * t + spin_boost) + r_i * 0.7
        s = 0.0
        for rep in range(reps):
            for ch, w in zip(txt, adv):
                a = (s + w / 2) / circ * 2 * math.pi + rot; s += w
                if ch == " ": continue
                X, Z = CR * math.sin(a), CD - CR * math.cos(a)
                items.append((Z, X, ry, ch, w, math.cos(a), r_i))
    for Z, X, ry, ch, w, ca, r_i in sorted(items, key=lambda it: -it[0]):
        k = CF / Z
        x, y = CX + X * k, CY + ry * k
        front = ca > 0
        col = LIME if r_i == 1 else WHITE
        alpha = (0.95 if front else 0.16) * amount * (0.35 + 0.65 * max(ca, 0) if front else 1)
        c.save(); c.translate(x, y); c.scale(k * ca if abs(ca) > 0.03 else 0.03, k)
        c.move_to(-w / 2, size * 0.36); c.set_source_rgba(*col, alpha); c.show_text(ch); c.restore()

# ── 3 · Swiss index ──
LIST = [("01", "Identity", "Marks, systems, guidelines"), ("02", "Motion", "Launch films, idents, UI motion"),
        ("03", "Product", "Interfaces people enjoy"), ("04", "Campaigns", "Ideas that travel")]
LY0, LDY = 330, 150
HL = [10.0, 10.7, 11.4, 12.1]

def index_list(c, t):
    if not 8.9 < t < 13.9: return
    hl = 0.0
    for i, th in enumerate(HL): hl += eio_cubic(prog(t, th, th + 0.3))
    hl -= 1
    act = prog(t, 9.9, 10.2) * (1 - prog(t, 12.8, 13.0))
    if act > 0:                                               # moving highlight bar
        y = LY0 + hl * LDY
        c.set_source_rgba(*LIME, act); c.rectangle(0, y - 104, W * eo_expo(prog(t, 9.9, 10.3)), LDY - 8); c.fill()
    for i, (no, word, desc) in enumerate(LIST):
        y = LY0 + i * LDY
        out = eio_cubic(prog(t, 13.0 + i * 0.06, 13.45 + i * 0.06))
        dx = -out * 2200
        k = eo_expo(prog(t, 9.0 + i * 0.1, 9.6 + i * 0.1))
        c.set_source_rgba(*GREY, 1); c.rectangle(160 + dx, y + 36, (W - 320) * k, 1.5); c.fill()
        on = max(0.0, 1 - abs(hl - i) * 2.5) * act
        tc = lerpc(WHITE, BG, on)
        c.save(); c.rectangle(0, y - 110, W, LDY - 4); c.clip()
        plain(c, no, 160 + dx, y - 50 + 120 * (1 - k), 22, lerpc(LIME, BG, on), face=FACE, bold=True)
        plain(c, word, 300 + dx + 30 * on, y + 120 * (1 - k), 120, tc, face=FACE, bold=True, italic=on > 0.5, track=-3)
        plain(c, desc, W - 160 + dx, y - 20 + 120 * (1 - k), 24, lerpc(GREY, BG, on), face=FACE, align="right", alpha=1)
        c.restore()

def arrow(c, x, y, s, col, a):
    c.save(); c.translate(x, y); c.scale(s, s)
    c.move_to(0, -60); c.line_to(44, -10); c.line_to(16, -10); c.line_to(16, 60); c.line_to(-16, 60); c.line_to(-16, -10); c.line_to(-44, -10)
    c.close_path(); c.set_source_rgba(*col, a); c.fill(); c.restore()

def centre_word(c, t, s, t0, t1, size=230, col=WHITE):
    if t0 - 0.05 < t < t1 + 0.6:
        reveal(c, s, CX, CY + size * 0.36, size, t, t0, col, face=FACE, bold=True, t_out=t1, stagger=0.03, dur=0.5, track=-8)

def draw(c, t):
    c.set_source_rgb(*BG); c.paint()
    ta = 1 - prog(t, 4.3, 4.8)
    tunnel(c, t, ta)
    if t < 4.8:
        rg = cairo.RadialGradient(CX, CY, 0, CX, CY, 620)
        rg.add_color_stop_rgba(0, *BG, 0.92 * ta); rg.add_color_stop_rgba(1, *BG, 0); c.set_source(rg); c.paint()
        centre_word(c, t, "We make", 0.35, 1.9)
        centre_word(c, t, "brands", 2.1, 3.15)
        centre_word(c, t, "move.", 3.3, 4.3, col=LIME)
    ca = prog(t, 4.5, 5.1) * (1 - prog(t, 8.7, 9.1))
    boost = 3.0 * eio_cubic(prog(t, 8.2, 9.1)) - 1.6 * (1 - eo_expo(prog(t, 4.5, 5.6)))
    if ca > 0:
        cylinders(c, t, ca, boost)
        a = prog(t, 5.6, 6.0) * (1 - prog(t, 8.4, 8.7))
        if a > 0:
            font(c, FACE, 24, True); s = "FIVE DISCIPLINES  ·  ONE STUDIO"; w = text_w(c, s, 6)
            rrect(c, CX - w / 2 - 28, CY + 470, w + 56, 52, 26); c.set_source_rgba(*BG, 0.9 * a); c.fill()
            plain(c, s, CX, CY + 504, 24, LIME, face=FACE, bold=True, track=6, align="center", alpha=a)
    index_list(c, t)
    if t > 13.5:
        e = eo_back(prog(t, 13.6, 14.1), 1.6)
        arrow(c, 560, lerp(H + 200, 410, e), 1.6, LIME, 1)
        endcard_line(c, "Northbound", 490, 170, WHITE, t, 13.9, face=FACE, track=-6, align="left", x=680)
        endcard_line(c, "Design & motion studio.", 580, 50, GREY, t, 14.4, face=FACE, bold=False, align="left", x=686)
        a = prog(t, 15.0, 15.5)
        c.set_source_rgba(*LIME, a); c.rectangle(686, 650, 300 * eo_expo(prog(t, 15.0, 15.8)), 4); c.fill()
        plain(c, "SINCE 2016  ·  120+ BRANDS MOVED", 686, 705, 20, WHITE, face=FACE, bold=True, track=6, alpha=a)

def render_frame(n):
    t = n / FPS
    acc = None
    subs = 3 if (t < 4.6 or 8.2 < t < 9.2) else 1              # motion blur where things move fastest
    for k in range(subs):
        s, c = new_ctx(); draw(c, t + k / FPS / subs * 0.8)
        f = arr(s); acc = f if acc is None else acc + f
    img = acc / subs
    img = bloom(img, threshold=200, amount=0.4, radii=(3, 10))
    return finish(img, n, grain_amt=3.2, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); B = 60 / 124
    y, u = sfx.sweep(0.5, 3000, 200, 1.0); m.add(y * (1 - u), 0.0, 0.3)
    m.add(sfx.kick(0.6, 160, 40), 0.35, 0.6)
    for t0 in (0.35, 2.1, 3.3): m.add(sfx.thud(0.3), t0, 0.4)
    for k, b in enumerate(np.arange(0.35, 13.0, B)):
        if 8.4 < b < 9.0: continue
        m.add(sfx.kick(0.3, 140, 45), b, 0.5)
        m.add(sfx.hat(0.04), b + B / 2, 0.1, 0.3)
        if k % 2: m.add(sfx.clap(), b, 0.16, rev=0.25)
        if k % 4 == 0: m.add(sfx.bass(sfx.note((33, 33, 31, 36)[k // 4 % 4]), 4 * B, 500), b, 0.25)
    arp = [69, 72, 76, 79, 76, 72]
    for k, b in enumerate(np.arange(0.35, 13.0, B / 2)):
        m.add(sfx.hp(sfx.marimba(sfx.note(arp[k % 6] + (0, 0, -2, 3)[int(b / (4 * B)) % 4]), 0.25), 400), b, 0.05, (-0.5, 0.5)[k % 2], rev=0.3)
    for k in range(9): m.add(sfx.whoosh(0.3, 600, 4000), 0.4 + k * 0.45, 0.06, (-0.7, 0.7)[k % 2])
    y, u = sfx.sweep(1.2, 200, 8000, 2.0); m.add(y * u ** 2, 3.3, 0.18)
    m.add(sfx.kick(0.8, 120, 35), 4.5, 0.6); m.add(sfx.thud(0.5), 4.5, 0.4)
    y, u = sfx.sweep(0.9, 300, 9000, 2.0); m.add(y * u ** 2, 8.2, 0.2)
    m.add(sfx.kick(0.8, 120, 35), 9.0, 0.6)
    for th in HL: m.add(sfx.tock(2400, 0.04), th, 0.3); m.add(sfx.glide(600, 900, 0.12), th, 0.05)
    m.add(sfx.whoosh(0.6, 300, 6000), 13.0, 0.25)
    m.add(sfx.kick(0.9, 110, 32), 13.6, 0.7); m.add(sfx.thud(0.6), 13.6, 0.4)
    for n_ in (45, 52, 57, 60, 64, 69): m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 3.8), 2600), 13.6, 0.05, rev=0.6)
    m.add(sfx.bell(sfx.note(81), 3.0), 13.9, 0.09, rev=0.7)
    m.master(path, rt=1.8, wet=0.25, drive=1.5)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "27_northbound", make_audio)
