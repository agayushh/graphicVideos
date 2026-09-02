"""LOSER — landscape fan edit, 1920x1080, 30 fps.

The music video's own footage run through a stack of print processes: line engraving,
halftone, risograph duotone, photocopy, colour windows cut by giant letterforms,
time-echo trails, a pop-art grid, torn-paper wipes and a film burn. Beat-locked at 83 BPM
to the song's first note.

Needs your own copy of the official video. Extract 41–79 s as raw RGB first:
    ffmpeg -ss 41 -t 38 -i "Tame Impala - Loser (Official Video).mp4" -vf format=rgb24 -f rawvideo foot_rgb_41_1280x526.raw
then render, and lay the song (from 45.60 s) under the result.
"""
import math, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
import cairo
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom, binary_fill_holes

W, H, FPS = 1920, 1080, 30
BPM = 83.0
OFFSET = 0.136                     # video time of the song's first note
L_HIT, WALK, STACK, END, TOTAL = 0, 14, 26, 34, 42
LET = [("O", 4), ("S", 6), ("E", 9), ("R", 12)]
DUR = OFFSET + TOTAL * 60 / BPM
N = int(round(DUR * FPS))
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "loser_silent.mp4")

FOOT_PATH = os.environ.get("FOOT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "foot_rgb_41_1280x526.raw"))
FW, FH, F0, FFPS = 1280, 526, 41.0, 24
FOOT = np.memmap(FOOT_PATH, np.uint8, "r").reshape(-1, FH, FW, 3)
SONG_AT = 45.60

PAPER = np.array([0.93, 0.905, 0.85], np.float32)
RED = np.array([0.86, 0.17, 0.11], np.float32)
BLUE = np.array([0.12, 0.25, 0.62], np.float32)
INK = np.array([0.08, 0.075, 0.07], np.float32)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


def fbm(h, w, seed, octaves=5, base=4):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp = tot = 0.0
    amp = 1.0
    for o in range(octaves):
        s = base * 2 ** o
        g = r.random((s + 1, int(s * w / h) + 1)).astype(np.float32)
        out += amp * zoom(g, (h / g.shape[0], w / g.shape[1]), order=3)[:h, :w]
        tot += amp
        amp *= 0.55
    out /= tot
    return (out - out.min()) / (out.max() - out.min())


print("textures…", file=sys.stderr)
rng0 = np.random.default_rng(7)
EDGE = [fbm(H, W, 11 + i, 5, 16) for i in range(3)]
SPECK = []
for _ in range(3):
    s = gaussian_filter(rng0.random((H, W)).astype(np.float32), 1.1)
    SPECK.append((s - s.mean()) / s.std())
MOTTLE = fbm(H, W, 3, 6, 3)
FIBER = gaussian_filter(rng0.random((H, W)).astype(np.float32), (0.6, 3.5))
FIBER = (FIBER - FIBER.mean()) / FIBER.std()
VIG = (1 - 0.22 * (((XX - W / 2) / W) ** 2 + ((YY - H / 2) / H) ** 2) * 2.0).astype(np.float32)
PAPER_IMG = (PAPER[None, None, :] * (0.94 + 0.06 * MOTTLE[..., None]) + 0.012 * FIBER[..., None]).astype(np.float32)
TEAR1D = fbm(64, H, 41, 6, 4)[32]  # a ragged profile along y
TEAR1D = (TEAR1D - TEAR1D.mean()) / TEAR1D.std()


# ------------------------------------------------------------- timing ----
def beat(t):
    return (t - OFFSET) * BPM / 60.0


def tb(b):
    return OFFSET + b * 60.0 / BPM


def eo(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def sm(a, b, x):
    x = min(max((x - a) / (b - a), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def foot_time(t):
    if t < tb(LET[0][1]):
        return 42.0 + t
    return SONG_AT + 1.6 + t      # +1.6 s skips the video's black title card (45.8–50.1 s)


# ------------------------------------------------------------ footage ----
def grab(ft, w=W, h=H, zoomf=1.0, cx=0.5, cy=0.5, aspect=None):
    """Colour frame (h, w, 3) float, cropped to the target aspect around (cx, cy) and zoomed."""
    k = min(max(int((ft - F0) * FFPS), 0), FOOT.shape[0] - 1)
    a = aspect or (w / h)
    ch = FH / zoomf
    cw = ch * a
    if cw > FW:
        cw = FW / zoomf
        ch = cw / a
    x0 = min(max(cx * FW - cw / 2, 0), FW - cw)
    y0 = min(max(cy * FH - ch / 2, 0), FH - ch)
    im = Image.fromarray(np.ascontiguousarray(FOOT[k]))
    im = im.resize((w, h), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
    return np.asarray(im, np.float32) / 255.0


def lum(rgb, local=1.0):
    L = rgb[..., 0] * 0.3 + rgb[..., 1] * 0.59 + rgb[..., 2] * 0.11
    small = L[::8, ::8]
    lo, hi = np.percentile(small, 2), np.percentile(small, 99)
    L = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1)
    if local:
        L = np.clip(L + (L - gaussian_filter(L, 8)) * local, 0, 1)
    return L


def grade(rgb):
    """Film-print grade: lifted blacks, warm mids, a little more contrast."""
    small = rgb[::8, ::8].mean(-1)
    lo, hi = np.percentile(small, 1), np.percentile(small, 99.5)
    g = np.clip((rgb - lo) / max(hi - lo, 1e-3), 0, 1)
    g = g ** np.array([0.78, 0.84, 0.95], np.float32)   # lift and warm the dusk
    g = g * 0.88 + 0.07
    return g


# ------------------------------------------------------- print screens ----
_rot = {}


def rotated(angle, pitch):
    key = (angle, pitch)
    if key not in _rot:
        a = math.radians(angle)
        _rot[key] = ((XX * math.cos(a) + YY * math.sin(a)) / pitch, (-XX * math.sin(a) + YY * math.cos(a)) / pitch)
    return _rot[key]


def halftone(d, pitch=12.0, angle=45, gain=1.0, ox=0.0):
    d = np.clip(gaussian_filter(d, 1.5) * gain, 0, 1)
    d = np.clip((d - 0.08) / 0.9, 0, 1)
    u, v = rotated(angle, pitch)
    fu, fv = u + ox - np.round(u + ox), v - np.round(v)
    dist = np.sqrt(fu * fu + fv * fv) * pitch
    return np.clip(np.sqrt(d) * pitch * 0.72 - dist + 0.7, 0, 1)


def lines(d, pitch=9.0, angle=0, gain=1.0, wobble=0.0):
    d = np.clip(gaussian_filter(d, 1.0) * gain, 0, 1)
    u, _ = rotated(angle, pitch)
    if wobble:
        u = u + wobble * np.sin(XX / 140.0 + YY / 90.0)
    f = np.abs(u - np.floor(u) - 0.5) * 2
    return np.clip((d - f) * pitch * 0.5 + 0.5, 0, 1)


def photocopy(d, th=0.5, boil=0):
    return np.clip((d - th + SPECK[boil] * 0.06) * 9, 0, 1)


def riso(img, d, pitch, reg, cell=None, bshift=(5, -4)):
    """Two-ink risograph: blue carries the shadows, red the mids, light stays paper."""
    blue = halftone(np.clip(d * 1.15 - 0.15, 0, 1) ** 2.0, pitch, 75, 1.0)
    red = halftone(np.clip(d * 1.3 - 0.25, 0, 1) ** 1.2, pitch, 15, 0.6)
    if cell is not None:
        blue, red = blue * cell, red * cell
    img = ink(img, blue, BLUE, bshift)
    return ink(img, red, RED, reg)


def ink(img, a, color, shift=(0, 0)):
    if shift != (0, 0):
        a = np.roll(a, shift, (0, 1))
    img *= 1 - a[..., None] * (1 - color)
    return img


def photo(img, rgb, m):
    pr = rgb * (0.92 + 0.08 * MOTTLE[..., None])
    return img * (1 - m[..., None]) + pr * m[..., None]


# -------------------------------------------------------------- masks ----
def torn_rect(x0, y0, x1, y1, rot=0.0, boil=0, amp=14):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    a = math.radians(rot)
    u = (XX - cx) * math.cos(a) + (YY - cy) * math.sin(a)
    v = -(XX - cx) * math.sin(a) + (YY - cy) * math.cos(a)
    inside = np.minimum((x1 - x0) / 2 - np.abs(u), (y1 - y0) / 2 - np.abs(v))
    inside = inside + (EDGE[boil] - 0.5) * amp * 2 + SPECK[boil] * 1.2
    return np.clip(inside / 1.5 + 0.5, 0, 1)


def surf():
    s = cairo.ImageSurface(cairo.FORMAT_A8, W, H)
    return s, cairo.Context(s)


def arr(s):
    s.flush()
    a = np.ndarray((H, s.get_stride()), np.uint8, s.get_data())[:, :W]
    return a.astype(np.float32) / 255.0


def glyph(text, size, cx, cy, sc=1.0, rot=0.0, stroke=0.035, spacing=0.0):
    s, c = surf()
    c.select_font_face("Nimbus Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    adv = [c.text_extents(ch).x_advance for ch in text]
    e = c.text_extents(text)
    total = sum(adv) + spacing * (len(text) - 1)
    c.translate(cx, cy)
    c.rotate(rot)
    c.scale(sc, sc)
    x = -total / 2
    for ch, a in zip(text, adv):
        c.move_to(x, -e.y_bearing - e.height / 2)
        c.text_path(ch)
        x += a + spacing
    c.fill_preserve()
    c.set_line_width(size * stroke)
    c.stroke()
    return arr(s)


def letters_mask(text, size, cx, cy, scales, spacing=0.0):
    """Each letter scaled about its own centre (for per-letter beat bumps)."""
    s, c = surf()
    c.select_font_face("Nimbus Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    adv = [c.text_extents(ch).x_advance for ch in text]
    total = sum(adv) + spacing * (len(text) - 1)
    x = cx - total / 2
    for ch, a, scl in zip(text, adv, scales):
        e = c.text_extents(ch)
        c.save()
        c.translate(x + a / 2, cy)
        c.scale(scl, scl)
        c.move_to(-a / 2 + (a - e.x_advance) / 2, -e.y_bearing - e.height / 2)
        c.text_path(ch)
        c.restore()
        x += a + spacing
    c.fill_preserve()
    c.set_line_width(size * 0.03)
    c.stroke()
    return arr(s)


def rough(mask, boil, amt=0.36, speck=0.5, blur=2.2):
    m = gaussian_filter(mask, blur)
    a = np.clip((m + (EDGE[boil] - 0.5) * amt - 0.5) * 6 + 0.5, 0, 1)
    return a * (1 - np.clip((SPECK[boil] - 1.6) * speck, 0, 0.85))


def splatter(age, cx, cy, seed, n=30, reach=560):
    if age < 0:
        return None
    k = eo(age / 0.18)
    r = np.random.default_rng(seed)
    s, c = surf()
    for _ in range(n):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(0.35, 1.0) * reach * k
        c.arc(cx + math.cos(a) * d * 1.3, cy + math.sin(a) * d * 0.8, r.uniform(3, 15), 0, 2 * math.pi)
        c.fill()
    return arr(s)


def text_layer(items):
    s, c = surf()
    for txt, x, y, size, font, weight, alpha, spacing, align in items:
        if alpha <= 0:
            continue
        c.select_font_face(font, cairo.FONT_SLANT_NORMAL, weight)
        c.set_font_size(size)
        widths = [c.text_extents(ch).x_advance for ch in txt]
        total = sum(widths) + spacing * (len(txt) - 1)
        xx = x - total / 2 if align == "c" else (x - total if align == "r" else x)
        c.set_source_rgba(0, 0, 0, alpha)
        for ch, wd in zip(txt, widths):
            c.move_to(xx, y)
            c.show_text(ch)
            xx += wd + spacing
    return arr(s)


def tape(cx, cy, w, h, rot, boil):
    return torn_rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, rot, boil, amp=3) * 0.55


def shadow_of(m, dx=10, dy=14, blur=12, amt=0.28):
    return np.roll(gaussian_filter(m, blur), (dy, dx), (0, 1)) * amt


def tear_wipe(p, boil, direction=1):
    """Mask of the region already torn open (1) for progress p; plus edge band."""
    edge_x = (p * (W + 500) - 250) if direction > 0 else (W + 250 - p * (W + 500))
    prof = TEAR1D * 38 + (EDGE[boil][:, 960] - 0.5) * 60
    bx = edge_x + prof[:, None]
    dist = (bx - XX) if direction > 0 else (XX - bx)
    opened = np.clip(dist / 1.5 + 0.5, 0, 1)
    band = np.clip(1 - np.abs(dist + 9) / 9, 0, 1) * (1 - SPECK[boil] * 0.15)
    return opened, band


# ------------------------------------------------------------- frame ----
def frame(i):
    t = i / FPS
    b = beat(t)
    boil = (i // 2) % 3
    pulse = math.exp(-((b % 1.0) * 5.0)) if b >= 0 else 0.0
    ft = foot_time(t)
    img = PAPER_IMG.copy()
    texts = []
    rx = int(round(3 * math.sin(t * 7.0))) + 3  # red misregistration
    reg = (2, rx)
    shake = (0, 0)
    flash = 0.0
    burn = 0.0

    if b < LET[0][1]:  # ======================================== opening
        # photocopier light bar reveals a line-engraved print, taped to the paper
        x0, y0, x1, y1 = 760, 120, 1840, 930
        bar = -100 + (W + 300) * sm(-0.3, 1.8, b)
        m = torn_rect(x0, y0, x1, y1, -1.2, boil)
        img = ink(img, shadow_of(m), INK)
        img = photo(img, PAPER_IMG * 1.03, m)
        rgb = grab(ft, x1 - x0, y1 - y0, zoomf=1.05, cx=0.47, cy=0.45)
        d = 1 - lum(rgb, 1.4)
        full = np.zeros((H, W), np.float32)
        full[y0:y1, x0:x1] = d
        img = ink(img, lines(full, 8.0, -1.2, 1.0 + 0.12 * pulse, wobble=0.15) * m * (XX < bar), BLUE)
        glow = np.exp(-((XX - bar) / 40) ** 2) * (YY > 80) * (YY < 980)
        img = img + glow[..., None] * np.array([0.25, 0.3, 0.32], np.float32) * (b < 2.2)
        for tx_, ty_, rr in ((x0 + 60, y0 - 4, -22), (x1 - 70, y1 + 2, -18)):
            img = ink(img, tape(tx_, ty_, 170, 46, rr, boil), np.array([0.96, 0.93, 0.82], np.float32))
        if b >= L_HIT:
            k = eo((b - L_HIT) / 0.35)
            img = ink(img, rough(glyph("L", 1050, 390, 560, 1.3 - 0.3 * k, -0.04 * (1 - k)), boil), RED, reg)
            sp = splatter(t - tb(L_HIT), 390, 560, 1)
            if sp is not None:
                img = ink(img, rough(sp, boil, 0.2, 0, 1), RED, reg)
            shake = (int(10 * (1 - k)), 0)
        a = sm(0.6, 2.0, b)
        texts += [("Tame Impala", 120, 1010, 40, "C059", cairo.FONT_WEIGHT_BOLD, a, 1, "l"),
                  ("LOSER  —  A FAN EDIT", 1840, 1006, 18, "Nimbus Sans", cairo.FONT_WEIGHT_BOLD, a * 0.85, 7, "r")]

    elif b < WALK:  # =========================================== letters
        idx = max(k for k, (_, h) in enumerate(LET) if b >= h)
        ch, hit = LET[idx]
        age = b - hit
        k = eo(age / 0.3)
        zf = 1.0 + 0.05 * pulse
        if ch == "O":
            rgb = grab(ft, zoomf=1.15 * zf, cx=0.55, cy=0.45)
            d = 1 - lum(rgb, 1.2)
            img = ink(img, halftone(d, 13, 45, 1.0 + 0.15 * pulse), BLUE)
            ring = glyph("O", 1150, W / 2, 540, 1.25 - 0.25 * k)
            counter = binary_fill_holes(ring > 0.5).astype(np.float32) - (ring > 0.5)
            counter = gaussian_filter(np.clip(counter, 0, 1), 1.0)
            img = photo(img, grade(rgb), counter)
            img = ink(img, rough(ring, boil), RED, reg)
        elif ch == "S":
            rgb = grab(ft, zoomf=1.1 * zf, cx=0.55, cy=0.45)
            d = 1 - lum(rgb, 1.2)
            img = riso(img, d, 11, reg, bshift=(6, -5))
            S = glyph("S", 1250, W / 2, 540, 1.25 - 0.25 * k, rot=0.05 * (1 - k))
            win = gaussian_filter(S, 1.2)
            img = photo(img, grade(rgb), win)
            edge = rough(np.clip(gaussian_filter(S, 6) * 2.2 - 0.25, 0, 1) - win * 1.0, boil, 0.25, 0.3, 1.0)
            img = ink(img, np.clip(edge, 0, 1) * 0.9, INK)
        elif ch == "E":
            panels = [(-0.0, RED, "lines"), (-0.35, INK, "dots"), (-0.7, BLUE, "lines")]
            pw, gap = 560, 40
            for p, (lag, col, kind) in enumerate(panels):
                drop = eo((b - (hit + p * 0.75)) / 0.4)
                if drop <= 0:
                    continue
                px0 = (W - 3 * pw - 2 * gap) // 2 + p * (pw + gap)
                py0 = int(120 - (1 - drop) * 1100)
                rgb = grab(ft + lag, pw, 840, zoomf=1.0 + 0.04 * pulse, cx=0.5 + (p - 1) * 0.12, cy=0.5)
                d = 1 - lum(rgb, 1.3)
                full = np.zeros((H, W), np.float32)
                ya, yb = max(py0, 0), min(py0 + 840, H)
                if yb > ya:
                    full[ya:yb, px0:px0 + pw] = d[ya - py0:yb - py0]
                m = torn_rect(px0, py0, px0 + pw, py0 + 840, 0.6 * (p - 1), (boil + p) % 3, 8)
                img = ink(img, shadow_of(m, 8, 10, 10, 0.22), INK)
                img = photo(img, PAPER_IMG * 1.02, m)
                scr = lines(full, 7, 90 if p == 1 else 0, 1.1) if kind == "lines" else halftone(full, 10, 45, 1.1)
                img = ink(img, scr * m, col, reg if col is RED else (0, 0))
            E = glyph("E", 1150, W / 2, 560, 1.22 - 0.22 * k)
            Er = rough(E, boil, 0.3, 0.0)
            img = photo(img, PAPER_IMG, Er)  # knocked out of the panels
            outline = np.clip(gaussian_filter(E, 4) * 2 - 0.15, 0, 1) - Er
            img = ink(img, rough(np.clip(outline, 0, 1), boil, 0.2, 0, 0.6), RED, reg)
        else:  # R: strobing photocopy that builds into the drop
            stut = int(t * 10) / 10.0  # stutter the footage on tenths
            zf = 1.0 + 0.22 * sm(hit, WALK, b) + 0.04 * pulse
            rgb = grab(foot_time(stut), zoomf=zf, cx=0.55, cy=0.45)
            d = 1 - lum(rgb, 1.6)
            pc = photocopy(d, 0.52 - 0.04 * pulse, boil)
            inv = b >= 13 and int(b * 4) % 2 == 1
            img = ink(img, pc if not inv else 1 - pc, INK)
            R = glyph("R", 1200, W / 2, 560, 1.22 - 0.22 * k)
            img = ink(img, rough(R, boil), RED, reg)
            jit = 6 + 22 * sm(hit, WALK, b)
            r = np.random.default_rng(i)
            shake = (int(r.uniform(-jit, jit) * 0.5), int(r.uniform(-jit, jit)))
            # scan lines from the copier
            img *= (1 - 0.06 * (np.sin(YY * 0.9 + t * 40) > 0.6))[..., None]
        sp = splatter(t - tb(hit), W / 2, 540, 10 + idx, reach=620)
        if sp is not None and ch != "E":
            img = ink(img, rough(sp, boil, 0.2, 0, 1), RED, reg)
        if ch in "OS":
            shake = (int(8 * (1 - k)), int(-6 * (1 - k)))
        texts += [(f"{idx + 2:02d} / 05", 60, 70, 20, "Nimbus Sans", cairo.FONT_WEIGHT_BOLD, 0.85, 4, "l"),
                  ("L O S E R"[: (idx + 2) * 2 - 1], 1860, 70, 20, "Nimbus Sans", cairo.FONT_WEIGHT_BOLD, 0.85, 3, "r")]

    elif b < STACK:  # ========================================= the drop
        flash = math.exp(-max(b - WALK, 0) * 3.0)
        if b < 20:
            mode = int((b - WALK) // 2) % 3
            zf = 1.06 + 0.05 * pulse + 0.04 * (b - WALK) / 6
            rgb = grab(ft, zoomf=zf, cx=0.55, cy=0.45)
            d = 1 - lum(rgb, 1.1)
            if mode == 0:
                img = photo(img, grade(rgb), np.ones((H, W), np.float32))
            elif mode == 1:
                img = riso(img, d, 10, reg)
            else:
                img = photo(img, grade(rgb) * 0.5 + 0.5 * PAPER_IMG, np.ones((H, W), np.float32))
                img = ink(img, lines(d, 7, 0, 1.0), BLUE)
            # time-echo trails: the same shot 0.2 s and 0.4 s ago, overprinted
            for lag, col, sh in ((0.22, RED, (0, 14)), (0.45, BLUE, (0, -14))):
                de = 1 - lum(grab(ft - lag, zoomf=zf, cx=0.55, cy=0.45), 0.8)
                img = ink(img, halftone(de ** 1.5, 9, 30, 0.8) * 0.3, col, sh)
            # giant LOSER, each letter bumps on its own beat
            scales = [1.0 + 0.16 * math.exp(-((b - WALK - j) % 5) * 4.0) if b - WALK >= j else 1.0 for j in range(5)]
            slide = -160 + 320 * (b - WALK) / 6
            Lm = letters_mask("LOSER", 560, W / 2 + slide, 760, scales, 6)
            La = rough(Lm, boil, 0.3, 0.4)
            if mode == 0:  # opaque screen-print red over the colour footage
                La = np.roll(La, reg, (0, 1))
                img = img * (1 - 0.92 * La[..., None]) + (RED * 1.05) * 0.92 * La[..., None]
            else:
                img = ink(img, La, RED, reg)
        else:
            # pop-art grid: 2x2, then 3x3 on beat 22; every cell its own ink, flipping on beats
            n = 2 if b < 22 else 3
            gap = 14
            cw, chh = (W - gap * (n + 1)) // n, (H - gap * (n + 1)) // n
            modes = ["color", "red", "blue", "copy", "lines", "duo"]
            bump = math.exp(-((b - (20 if n == 2 else 22)) * 4.0)) if b >= 20 else 0
            for r_ in range(n):
                for c_ in range(n):
                    x0, y0 = gap + c_ * (cw + gap), gap + r_ * (chh + gap)
                    mode = modes[(r_ * n + c_ + int(b)) % len(modes)]
                    rgb = grab(ft - 0.08 * (r_ * n + c_), cw, chh, zoomf=1.0 + 0.05 * pulse, cx=0.55, cy=0.45)
                    d = 1 - lum(rgb, 1.2)
                    cell = np.zeros((H, W), np.float32)
                    cell[y0:y0 + chh, x0:x0 + cw] = 1
                    full = np.zeros((H, W), np.float32)
                    full[y0:y0 + chh, x0:x0 + cw] = d
                    if mode == "color":
                        big = np.zeros((H, W, 3), np.float32)
                        big[y0:y0 + chh, x0:x0 + cw] = grade(rgb)
                        img = photo(img, big, cell)
                    elif mode == "red":
                        img = ink(img, halftone(full, 9, 15, 1.05) * cell, RED)
                    elif mode == "blue":
                        img = ink(img, halftone(full, 9, 75, 1.05) * cell, BLUE)
                    elif mode == "copy":
                        img = ink(img, photocopy(full, 0.5, boil) * cell, INK)
                    elif mode == "lines":
                        img = ink(img, lines(full, 6, 0, 1.1) * cell, RED)
                    else:
                        img = riso(img, full, 9, (0, 4), cell, (4, -3))
            if bump > 0.02:
                flash = max(flash, bump * 0.6)
            Lm = glyph("LOSER", 300, W / 2, H / 2, 1.0 + 0.08 * pulse, spacing=10)
            img = photo(img, PAPER_IMG, rough(Lm, boil, 0.25, 0.0))
            img = ink(img, rough(np.clip(gaussian_filter(Lm, 3) * 2 - 0.1, 0, 1) - Lm, boil, 0.2, 0, 0.6), INK)
        shake = (int(6 * pulse * math.sin(i * 1.7)), int(6 * pulse * math.cos(i * 1.3)))

    elif b < END:  # ===================================== photocopy stack
        rgb = grab(ft, zoomf=1.1, cx=0.5, cy=0.45)
        d = 1 - lum(rgb, 1.2)
        m = torn_rect(160, 70, 1760, 1010, 0.8, boil, 18)
        img = ink(img, halftone(d, 12, 45, 0.95) * m, BLUE)
        rows = [170, 400, 630, 860]
        n = min(8, int(b - STACK) + 1)
        for k_ in range(n):
            y = rows[k_ % 4] + (k_ // 4) * 34
            age = b - (STACK + k_)
            sc = 1.08 - 0.08 * eo(age / 0.3)
            Lm = glyph("LOSER", 270, W / 2 + (k_ % 2) * 30 - 15 + (k_ // 4) * 24, y, sc)
            a = rough(Lm, (boil + k_) % 3, 0.36 + k_ * 0.06, 0.5 + k_ * 0.22, 2.2 + k_ * 0.3)
            img = ink(img, a, RED if k_ % 2 == 0 else INK, reg if k_ % 2 == 0 else (0, 0))
        if b < STACK + 1:  # tear the drop away to reveal the stack
            opened, band = tear_wipe(eo((b - STACK) / 0.9), boil, -1)
            prev = PAPER_IMG.copy()
            prev = ink(prev, halftone(d, 10, 15, 0.9), RED, reg)
            img = img * opened[..., None] + prev * (1 - opened[..., None])
            img = img * (1 - band[..., None]) + band[..., None] * np.array([0.98, 0.97, 0.94], np.float32)
        shake = (int(5 * pulse), 0)

    else:  # ========================================================= end
        x0, y0, x1, y1 = 780, 110, 1830, 900
        k = eo((b - END) / 0.35)
        m = torn_rect(x0, y0, x1, y1, 1.0, boil, 14)
        img = ink(img, shadow_of(m, 12, 16, 14, 0.3), INK)
        rgb = grab(ft, x1 - x0, y1 - y0, zoomf=1.0, cx=0.5, cy=0.45)
        big = np.zeros((H, W, 3), np.float32)
        big[y0:y1, x0:x1] = grade(rgb)
        img = photo(img, big, m)
        d = np.zeros((H, W), np.float32)
        d[y0:y1, x0:x1] = 1 - lum(rgb, 1.0)
        img = ink(img, halftone(d, 7, 45, 0.6) * m * 0.35, INK)
        for tx_, ty_, rr in ((x0 + 50, y0 + 4, -20), (x1 - 60, y0 - 2, 24)):
            img = ink(img, tape(tx_, ty_, 170, 46, rr, boil), np.array([0.96, 0.93, 0.82], np.float32))
        img = ink(img, rough(glyph("L", 1050, 390, 560, 1.25 - 0.25 * k), boil), RED, reg)
        sp = splatter(t - tb(END), 390, 560, 77)
        if sp is not None:
            img = ink(img, rough(sp, boil, 0.2, 0, 1), RED, reg)
        a = sm(END + 1, END + 2.5, b)
        texts += [("Tame Impala", 120, 1010, 40, "C059", cairo.FONT_WEIGHT_BOLD, a, 1, "l"),
                  ("LOSER", 1830, 1006, 22, "Nimbus Sans", cairo.FONT_WEIGHT_BOLD, a * 0.85, 12, "r")]
        burn = sm(TOTAL - 1.6, TOTAL + 0.4, b)
        flash = math.exp(-max(b - END, 0) * 4.0) * 0.5

    if texts:
        img = ink(img, text_layer(texts), INK)
    # film burn: warm blowout spreading from the right edge
    if burn > 0:
        f = np.clip((XX / W - 1 + burn * 1.6) * 2.2 + (EDGE[boil] - 0.5) * 0.8, 0, 1)
        img = img + (f ** 1.5)[..., None] * np.array([1.0, 0.55, 0.2], np.float32) * 1.3
        img = img * (1 - 0.5 * f[..., None] ** 3) + 0.5 * f[..., None] ** 3
    if flash > 0.01:  # light leak on hits
        leak = np.exp(-(((XX - 1500) / 900) ** 2 + ((YY - 300) / 600) ** 2))
        img = img + (flash * (0.6 * leak + 0.4))[..., None] * np.array([1.0, 0.75, 0.5], np.float32)
    img = (img + SPECK[(boil + 1) % 3][..., None] * 0.02) * VIG[..., None]
    if shake != (0, 0):
        img = np.roll(img, shake, (0, 1))
    if b >= 0:
        r = np.random.default_rng(i // 2)
        img = np.roll(img, (int(r.integers(-1, 2)), int(r.integers(-1, 2))), (0, 1))
    if t < 0.1:
        img = img * (t / 0.1) + PAPER * (1 - t / 0.1)
    if t > DUR - 0.4:
        f = sm(DUR - 0.4, DUR, t)
        img = img * (1 - f) + np.array([1.0, 0.92, 0.8], np.float32) * f
    return (np.clip(img, 0, 1) * 255).astype(np.uint8).tobytes()


def main():
    only = os.environ.get("ONLY")
    if only:
        for s in only.split(","):
            Image.frombytes("RGB", (W, H), frame(int(float(s) * FPS))).save(os.path.join(HERE, f"still_{s}.png"))
        return
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(14) as p:
        for k, fr in enumerate(p.imap(frame, range(N), chunksize=3)):
            ff.stdin.write(fr)
            if k % 60 == 0:
                print(f"{k}/{N}", file=sys.stderr)
    ff.stdin.close()
    ff.wait()
    print(OUT, f"{DUR:.2f}s")


if __name__ == "__main__":
    main()
