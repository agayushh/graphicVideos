#!/usr/bin/env python3
"""16 · EMBER INVITE — a paper note burns away to reveal a gold-foil save-the-date."""
from kit import *

DUR, FPS = 10.0, 60
VELVET, GOLD1, GOLD2, GOLD3 = rgb("#0F2A22"), rgb("#F7E2A3"), rgb("#B88A3B"), rgb("#7A5520")
PAPER, BROWN = rgb("#EFE6D4"), rgb("#4A2F1C")
B0, B1 = 1.6, 6.6
ORIGIN = (1520, 860)

def gold_text_mask():
    s, c = new_ctx()
    c.set_source_rgb(1, 1, 1)
    c.set_line_width(2); rrect(c, 330, 120, W - 660, H - 240, 18); c.stroke()
    c.set_line_width(1); rrect(c, 350, 140, W - 700, H - 280, 12); c.stroke()
    centred(c, "TOGETHER WITH THEIR FAMILIES", W / 2, 300, 24, "C059", (1, 1, 1), track=6)
    centred(c, "Aanya & Rohan", W / 2, 500, 150, "Z003", (1, 1, 1), italic=True)
    centred(c, "INVITE YOU TO SAVE THE DATE", W / 2, 600, 24, "C059", (1, 1, 1), track=6)
    centred(c, "12  ·  12  ·  2026", W / 2, 730, 60, "C059", (1, 1, 1), track=8)
    centred(c, "JAIPUR", W / 2, 820, 26, "C059", (1, 1, 1), track=14)
    for sgn in (-1, 1):
        c.move_to(W / 2 + sgn * 90, 650); c.line_to(W / 2 + sgn * 330, 650); c.stroke()
    c.arc(W / 2, 650, 5, 0, 2 * math.pi); c.fill()
    return arr(s)[:, :, 0] / 255

def paper_note():
    s, c = new_ctx(); c.set_source_rgb(*PAPER); c.paint()
    centred(c, "open me", W / 2, 580, 190, "Z003", BROWN, italic=True)
    c.set_source_rgba(*BROWN, 0.6); c.set_line_width(2)
    c.move_to(W / 2 - 260, 640); c.curve_to(W / 2 - 80, 660, W / 2 + 100, 625, W / 2 + 270, 645); c.stroke()
    img = arr(s) * (1 + 0.05 * noise_field(31, 80)[..., None] + 0.03 * noise_field(32, 8)[..., None])
    return img

GOLD = gold_text_mask()
NOTE = paper_note()
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
DIST = np.sqrt((XX - ORIGIN[0]) ** 2 + (YY - ORIGIN[1]) ** 2) / 2100 + 0.10 * noise_field(41, 70) + 0.03 * noise_field(42, 12)
VEL = np.array(VELVET[::-1], np.float32) * 255 * (1 + 0.10 * noise_field(51, 6)[..., None] + 0.06 * noise_field(52, 90)[..., None])

def card(t):
    sh = lerp(-0.4, 1.4, eio_cubic(prog(t, 7.0, 8.4)))
    band = np.exp(-(((XX + YY * 0.5) / (W + H * 0.5) - sh) / 0.06) ** 2)
    yg = YY / H
    g = np.stack([lerp(GOLD1[2], GOLD3[2], yg), lerp(GOLD1[1], GOLD3[1], yg), lerp(GOLD1[0], GOLD3[0], yg)], -1) * 255
    g = g * (1.0 + 0.12 * np.sin(XX / 37 + YY / 53)[..., None]) * 1.12 + band[..., None] * 170
    return VEL * (1 - GOLD[..., None]) + g * GOLD[..., None]

r_ = random.Random(5)
EMBERS = [(r_.uniform(0, 2 * math.pi), r_.uniform(B0, B1), r_.uniform(0.8, 1.6), r_.uniform(-40, 40)) for _ in range(260)]

def render_frame(n):
    t = n / FPS
    front = lerp(-0.05, 0.98, prog(t, B0, B1) ** 1.25)
    img_card = card(t)
    hole = np.clip((front - DIST) / 0.012, 0, 1)
    rim = np.exp(-((DIST - front) / 0.012) ** 2) * (t < B1 + 0.6)
    scorch = np.clip(1 - (DIST - front) / 0.06, 0, 1) * (1 - hole)
    note = NOTE * (1 - 0.85 * scorch[..., None] ** 1.5)
    img = note * (1 - hole[..., None]) + img_card * hole[..., None]
    img = img + rim[..., None] * np.array([40, 150, 255], np.float32) * 1.6
    img = img + (np.exp(-((DIST - front) / 0.035) ** 2) * (t < B1 + 0.6))[..., None] * np.array([10, 60, 180], np.float32) * 0.6
    s, c = new_ctx()
    for ang, ts, life, drift in EMBERS:                     # embers lifting off the burning edge
        age = t - ts
        if age < 0 or age > life: continue
        rr = (lerp(-0.05, 0.98, prog(ts, B0, B1) ** 1.25)) * 2100
        x = ORIGIN[0] + rr * math.cos(ang) + drift * age; y = ORIGIN[1] + rr * math.sin(ang) * 0.9 - 220 * age
        if not (0 < x < W and 0 < y < H): continue
        a = 1 - age / life
        c.set_source_rgba(1, 0.6 + 0.3 * a, 0.2, a); c.arc(x, y, 2.2 + 2 * a, 0, 2 * math.pi); c.fill()
    emb = arr(s)
    img = np.maximum(img, emb)
    return finish(img, n, paper=0, grain_amt=2.5, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR)
    y, u = sfx.sweep(0.35, 1500, 6000, 0.5); m.add(y * (1 - u) ** 0.5 * 1.5, B0 - 0.35, 0.5, 0.4)   # match strike
    m.add(sfx.whoosh(0.6, 200, 2000), B0 - 0.05, 0.3, 0.3)
    m.add(sfx.lp(sfx.noise(B1 - B0 + 1), 900) * 0.6 * np.sin(np.linspace(0, np.pi, int((B1 - B0 + 1) * sfx.SR))), B0, 0.4, rev=0.2)
    m.add(sfx.crackle(B1 - B0 + 1, 160) * 2.5, B0, 0.45, 0.2)
    for n_ in (50, 57, 62, 66, 69): m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 5.0), 3000), 5.2, 0.05, rev=0.6)
    for k, n_ in enumerate((86, 90, 93, 98)): m.add(sfx.bell(sfx.note(n_), 2.5), 7.0 + k * 0.18, 0.06, -0.4 + k * 0.27, rev=0.6)
    m.master(path, rt=2.2, wet=0.3, drive=1.2)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "16_ember_invite", make_audio)
