#!/usr/bin/env python3
"""34 · PALETTE — a launcher's command palette springs open, fuzzy-filters, sends an invite, flips the theme."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter, zoom as nd_zoom

DUR, FPS = 12.0, 60

# flat "screen" canvas is larger than the frame so the tilted camera never runs out of picture
FW, FH, OX, OY = 2176, 1224, 128, 72          # UI space is 1920x1080, placed at (OX, OY)
LX, LY, LW, LH = OX + 400, OY + 24, 1120, 880  # region where palette / toast live (flat coords)
SIM_DT = 1 / 480

# ═══════════════════════════ colour ═══════════════════════════
def mix(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))

ACC = rgb("#5B5CFF")
LIGHT = dict(name="light", ink=rgb("#15161C"), mute=rgb("#6F7285"), faint=rgb("#A4A7B6"),
             win=rgb("#FCFCFD"), side=rgb("#F3F3F7"), hair=(0.09, 0.10, 0.20), acc=rgb("#4B4CF0"),
             wall=["#FBE3D3", "#E9D8F4", "#C7DCF7"], blobs=[("#FFB199", .85, (330, 180, 640)), ("#A9A8FF", .7, (1540, 260, 700)),
                                                          ("#8FE3D4", .55, (1280, 980, 620)), ("#FFD1E8", .7, (260, 900, 560))],
             glass=(1, 1, 1, 0.58), glass_edge=1.0, scrim=0.07, shadow=0.30, bar=0.11)
DARK = dict(name="dark", ink=rgb("#F2F3F8"), mute=rgb("#8D90A3"), faint=rgb("#5B5E70"),
            win=rgb("#16171D"), side=rgb("#111217"), hair=(1, 1, 1), acc=rgb("#9A9BFF"),
            wall=["#14122E", "#1C1A44", "#0A1A33"], blobs=[("#5B3FFF", .55, (330, 180, 700)), ("#FF4F8B", .30, (1560, 300, 640)),
                                                         ("#1FA2FF", .38, (1280, 1000, 700)), ("#7B4DFF", .35, (260, 920, 520))],
            glass=(0.075, 0.08, 0.11, 0.60), glass_edge=0.55, scrim=0.26, shadow=0.55, bar=0.17)
THEMES = {"light": LIGHT, "dark": DARK}

PAL = {  # tile gradients
    "blue": ("#6C9BFF", "#3F5CFF"), "indigo": ("#8A8CFF", "#5456F2"), "pink": ("#FF86BD", "#EE4797"),
    "ink": ("#5A5D75", "#272A3A"), "gray": ("#9FA3B5", "#6B6F85"), "teal": ("#3FDCC8", "#0FA39E"),
    "amber": ("#FFC247", "#FF8F0F"), "green": ("#46DB9C", "#10B27A"), "purple": ("#B99CFF", "#7C5CFA"),
    "sky": ("#58C8FF", "#2790F5"), "orange": ("#FF9B5C", "#F5612B"), "slate": ("#7C8AA8", "#4A5775"),
}

# ═══════════════════════════ type ═══════════════════════════
_fo = {}
def fnt(c, size, w=400):
    c.select_font_face("Ubuntu Sans")
    fo = _fo.get(w)
    if fo is None:
        fo = cairo.FontOptions(); fo.set_variations(f"wght={w}")
        fo.set_hint_style(cairo.HINT_STYLE_NONE); fo.set_hint_metrics(cairo.HINT_METRICS_OFF)
        fo.set_antialias(cairo.ANTIALIAS_GRAY); _fo[w] = fo
    c.set_font_options(fo); c.set_font_size(size)

_ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8); _mc = cairo.Context(_ms)
def tw(s, size, w=400, c=None, track=0):
    c = c or _mc; fnt(c, size, w)
    return c.text_extents(s).x_advance + track * max(0, len(s) - 1)

def T(c, s, x, y, size, col, w=400, a=1.0, align="l", track=0):
    fnt(c, size, w); width = tw(s, size, w, c, track)
    x0 = x - width / 2 if align == "c" else x - width if align == "r" else x
    c.set_source_rgba(*col, a)
    if track:
        for ch in s:
            c.move_to(x0, y); c.show_text(ch); x0 += c.text_extents(ch).x_advance + track
    else:
        c.move_to(x0, y); c.show_text(s)
    return width

def T_hl(c, s, pos, x, y, size, col, hcol, w=500, hw=700, a=1.0):
    """text with fuzzy-matched characters picked out"""
    pos = set(pos); i = 0
    while i < len(s):
        j = i
        while j < len(s) and ((j in pos) == (i in pos)): j += 1
        run = s[i:j]; hit = i in pos
        x += T(c, run, x, y, size, hcol if hit else col, hw if hit else w, a)
        i = j
    return x

# ═══════════════════════════ motion ═══════════════════════════
def sim(events, x0=0.0, k=800.0, z=0.8, T_=DUR + 0.3):
    n = int(T_ / SIM_DT) + 2; out = np.empty(n); x, v, tgt = x0, 0.0, x0
    ev = sorted(events); ei = 0; cc = 2 * z * math.sqrt(k)
    for i in range(n):
        t = i * SIM_DT
        while ei < len(ev) and ev[ei][0] <= t:
            tgt = ev[ei][1]
            if len(ev[ei]) > 2 and ev[ei][2]: x = tgt; v = 0.0   # instant jump
            ei += 1
        v += (k * (tgt - x) - cc * v) * SIM_DT; x += v * SIM_DT; out[i] = x
    return out

def S(a, t):
    f = max(0.0, t) / SIM_DT; i = int(f)
    if i >= len(a) - 1: return float(a[-1])
    return float(a[i] + (a[i + 1] - a[i]) * (f - i))

def sstep(x): x = clamp(x); return x * x * (3 - 2 * x)

# ═══════════════════════════ content ═══════════════════════════
ITEMS = [  # name, icon, tile, shortcut
    ("New Event", "cal_plus", "blue", ("⌘", "N")),
    ("Invite Teammates", "users", "pink", ("⌘", "I")),
    ("Toggle Dark Mode", "moon", "ink", ("⌘", "⇧", "D")),
    ("Open Settings", "gear", "gray", ("⌘", ",")),
    ("Search Files", "search", "teal", ("⌘", "P")),
    ("Start Focus Timer", "timer", "orange", ("⌘", "T")),
    ("New Document", "doc", "indigo", ("⌘", "⇧", "N")),
    ("New Reminder", "bell", "amber", ("⌘", "R")),
    ("Next Week Overview", "next", "green", ("⌘", "→")),
    ("Snooze Weekend Events", "pause", "purple", ()),
    ("Copy Invite Link", "link", "sky", ("⌘", "L")),
    ("New Event from Template", "template", "blue", ("⌘", "⇧", "E")),
    ("Schedule Dark Mode", "clock", "slate", ()),
    ("Share Calendar", "share", "green", ("⌘", "S")),
]
NI = len(ITEMS)

def fuzzy(q, s):
    """best subsequence alignment -> (score, positions) or None"""
    q = q.lower(); sl = s.lower(); n, m = len(q), len(s)
    if not q: return 0.0, []
    NEG = -1e9
    dp = [[NEG] * m for _ in range(n)]; bk = [[-1] * m for _ in range(n)]
    for i in range(n):
        for j in range(m):
            if sl[j] != q[i]: continue
            wb = 3.0 if (j == 0 or s[j - 1] == " ") else 0.0
            if i == 0:
                dp[i][j] = 1 + wb + (4.0 if j == 0 else 0) - 0.12 * j; continue
            best, arg = NEG, -1
            for p in range(j):
                if dp[i - 1][p] == NEG: continue
                v = dp[i - 1][p] + (4.0 if p == j - 1 else -0.35 * (j - p - 1))
                if v > best: best, arg = v, p
            if arg >= 0: dp[i][j] = best + 1 + wb; bk[i][j] = arg
    j = max(range(m), key=lambda j: dp[n - 1][j])
    if dp[n - 1][j] == NEG: return None
    sc = dp[n - 1][j]; pos = []
    for i in range(n - 1, -1, -1): pos.append(j); j = bk[i][j]
    return sc, pos[::-1]

def rank(q):
    res = []
    for i, (name, *_r) in enumerate(ITEMS):
        f = fuzzy(q, name)
        if f: res.append((-f[0], i, f[1]))
    res.sort()
    return [(i, pos) for _, i, pos in res]

# ── the script of the film: every key press lives here, picture and sound both read it ──
K_A = (1.16, 1.33, 1.82)       # cmd down, K down, release both
T_OPEN_A = 1.36
TYPE_A = ("new ev", [2.10, 2.235, 2.35, 2.56, 2.70, 2.82])
DOWN_A, UP_A = 3.40, None
BACK_A = [3.90, 3.96, 4.02, 4.09, 4.15, 4.21]
TYPE_B = ("invite", [4.50, 4.60, 4.68, 4.78, 4.87, 4.96])
DOWN_B, UP_B = 5.22, 5.36
ENTER_A = 5.62
MORPH_A = 5.80
TOAST_OUT = 7.32
K_B = (7.18, 7.36, 7.86)
T_OPEN_B = 7.52
TYPE_C = ("dark mode", [8.05, 8.13, 8.20, 8.27, 8.42, 8.50, 8.58, 8.64, 8.72])
ENTER_B = 9.12
CLOSE_B = 9.20
WIPE0, WIPE1 = 9.24, 10.30
END0 = 10.45

# display-query events: (t, display, results_query, kind)
QEV = [(0, "", "", "reset")]
for ch, t in zip(TYPE_A[0], TYPE_A[1]): QEV.append((t, TYPE_A[0][:TYPE_A[1].index(t) + 1], TYPE_A[0][:TYPE_A[1].index(t) + 1], "type"))
for k, t in enumerate(BACK_A):
    d = "new ev"[:5 - k]
    QEV.append((t, d, d if len(d) in (3, 0) else None, "back"))
for t, n in zip(TYPE_B[1], range(1, 7)): QEV.append((t, "invite"[:n], "invite"[:n], "type"))
QEV.append((7.44, "", "", "reset"))
for t, n in zip(TYPE_C[1], range(1, 10)): QEV.append((t, "dark mode"[:n], "dark mode"[:n], "type"))
QEV.sort(key=lambda e: e[0])

def disp_at(t):
    cur = ("", 0.0)
    for te, d, rq, kind in QEV:
        if te <= t: cur = (d, te)
    return cur
def last_keystroke(t):
    return max([te for te, d, rq, kind in QEV if te <= t and kind != "reset"] + [-9])

# result sets over time (only when results_query changes)
RES = []  # (t, ranked, instant)
_cur = None
for te, d, rq, kind in QEV:
    if rq is None: continue
    RES.append((te, rank(rq) if rq else [(i, []) for i in range(NI)], kind == "reset" and te > 1)); _cur = rq
RES_T = [r[0] for r in RES]

def res_at(t):
    cur = RES[0]
    for r in RES:
        if r[0] <= t: cur = r
    return cur

# selection events (t, idx)
SEL = [(0, 0)]
for te, rk, inst in RES: SEL.append((te + 0.0, 0, inst))
SEL += [(DOWN_A, 1), (DOWN_B, 1), (UP_B, 0)]
SEL.sort(key=lambda e: e[0])
def sel_at(t):
    cur = 0
    for e in SEL:
        if e[0] <= t: cur = e[1]
    return cur
SEL_CHANGES = []   # times where the bar actually moves (for sound)
_p = 0
for e in SEL:
    if e[1] != _p and e[0] > 1: SEL_CHANGES.append(e[0])
    _p = e[1]

ROW = 56
def build_item_tracks():
    yt, at = [], []
    prev_vis = [True] * NI
    ev_y = [[] for _ in range(NI)]; ev_a = [[] for _ in range(NI)]
    first = True
    for te, ranked, inst in RES:
        slot = {i: r for r, (i, _) in enumerate(ranked)}
        for i in range(NI):
            if i in slot:
                r = slot[i]; ta = te + (0 if inst or first else r * 0.028)
                yy = r * ROW
                if not prev_vis[i] and not inst:
                    ev_y[i].append((ta, yy + 14, True)); ev_y[i].append((ta + 0.001, yy))
                else:
                    ev_y[i].append((ta, yy, inst or first))
                ev_a[i].append((ta, 1.0 if r < 7 else 0.0, inst or first)); prev_vis[i] = True
            else:
                ev_a[i].append((te, 0.0, inst)); prev_vis[i] = False
        first = False
    for i in range(NI):
        yt.append(sim(ev_y[i], x0=ev_y[i][0][1], k=620, z=0.74))
        at.append(sim(ev_a[i], x0=0.0, k=900, z=1.0))
    return yt, at
ITEM_Y, ITEM_A = build_item_tracks()

BAR_Y = sim([(e[0], e[1] * ROW, bool(len(e) > 2 and e[2])) for e in SEL], k=520, z=0.80)
ROWS_F = sim([(te, clamp(len(rk), 2, 6)) for te, rk, inst in RES] + [(0.5, 6, True)], x0=6, k=380, z=0.82)

P_A = sim([(T_OPEN_A, 1.0)], k=420, z=0.55)
M_A = sim([(MORPH_A, 1.0)], k=330, z=0.60)
X_A = sim([(TOAST_OUT, 1.0)], k=360, z=0.9)
P_B = sim([(T_OPEN_B, 1.0), (CLOSE_B, 0.0)], k=420, z=0.58)
# speed-up for closing: stiffer on the way out is handled by a second track
P_B_OUT = sim([(CLOSE_B, 1.0)], k=900, z=1.0)

# typed-text geometry
Q_SIZE = 22
CARET = sim([(e[0], tw(e[1], Q_SIZE, 400)) for e in QEV], k=3200, z=1.0)

# keycaps: per key a press spring
def press_track(down, up): return sim([(down, 1.0), (up, 0.0)], k=1700, z=0.55)
KEYGROUPS = [
    dict(show=(0.95, 2.02), keys=[("cmd", K_A[0], K_A[2]), ("K", K_A[1], K_A[2])], cap="Open the palette"),
    dict(show=(5.50, 6.05), keys=[("ret", ENTER_A, ENTER_A + 0.22)], cap="Run command"),
    dict(show=(7.04, 8.02), keys=[("cmd", K_B[0], K_B[2]), ("K", K_B[1], K_B[2])], cap="Quick command"),
    dict(show=(8.95, 9.50), keys=[("ret", ENTER_B, ENTER_B + 0.22)], cap="Run command"),
]
for g in KEYGROUPS:
    g["press"] = [press_track(d, u) for _, d, u in g["keys"]]
    g["vis"] = sim([(g["show"][0], 1.0), (g["show"][1], 0.0)], k=520, z=0.8)

# ═══════════════════════════ palette geometry ═══════════════════════════
PW, PX, PY = 760, 580, 168
TW_, TH_, TX_, TY_ = 544, 64, 960 - 272, 112

def pal_h(rows): return 168 + ROW * rows

# ═══════════════════════════ drawing helpers ═══════════════════════════
def gradient(c, hexpair, x0, y0, x1, y1):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, *rgb(hexpair[0])); g.add_color_stop_rgb(1, *rgb(hexpair[1])); return g

def shadow(c, x, y, w, h, r, dy, blur, alpha, n=18, spread=0.0, excl=True):
    """soft shadow built from nested translucent rounded rects, kept out from under the (glass) shape"""
    c.save()
    if excl:
        c.rectangle(x - 400, y - 400, w + 800, h + 800 + dy); rrect(c, x, y, w, h, r)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.clip()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
    for i in range(n):
        u = (i + 1) / n; g = blur * (1 - u) ** 1.0 + spread
        rrect(c, x - g, y + dy - g, w + 2 * g, h + 2 * g, r + g)
        c.set_source_rgba(0, 0, 0, alpha / n * (1.6 - u)); c.fill()
    c.restore()

def icon(c, name, cx, cy, s=1.0, col=(1, 1, 1), a=1.0, lw=1.8):
    c.new_path(); c.save(); c.translate(cx, cy); c.scale(s, s); c.set_source_rgba(*col, a); c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    if name == "cal_plus":
        rrect(c, -7.5, -6.5, 15, 14.5, 3.2); c.stroke(); c.move_to(-7.5, -2.2); c.line_to(7.5, -2.2); c.stroke()
        for x in (-3.6, 3.6): c.move_to(x, -9); c.line_to(x, -5.4); c.stroke()
        c.move_to(0, 1.2); c.line_to(0, 5.6); c.move_to(-2.2, 3.4); c.line_to(2.2, 3.4); c.stroke()
    elif name == "doc":
        c.move_to(-5.5, -8); c.line_to(2.5, -8); c.line_to(6.5, -4); c.line_to(6.5, 6.5); c.curve_to(6.5, 7.6, 5.6, 8, 5, 8)
        c.line_to(-5, 8); c.curve_to(-5.6, 8, -6.5, 7.6, -6.5, 6.5); c.line_to(-6.5, -6.5); c.curve_to(-6.5, -7.5, -6, -8, -5.5, -8); c.stroke()
        c.move_to(2.5, -8); c.line_to(2.5, -4); c.line_to(6.5, -4); c.stroke()
        c.move_to(-3, 1); c.line_to(3, 1); c.move_to(-3, 4.2); c.line_to(1, 4.2); c.stroke()
    elif name == "bell":
        c.move_to(-6.2, 4.4); c.curve_to(-4.8, 3.2, -4.4, 1.8, -4.4, -1); c.curve_to(-4.4, -4.6, -2.6, -6.8, 0, -6.8)
        c.curve_to(2.6, -6.8, 4.4, -4.6, 4.4, -1); c.curve_to(4.4, 1.8, 4.8, 3.2, 6.2, 4.4); c.close_path(); c.stroke()
        c.arc(0, 7, 1.7, 0, math.pi); c.stroke()
    elif name == "users":
        c.arc(-2.2, -3.6, 3.1, 0, 2 * math.pi); c.stroke()
        c.move_to(-8, 8); c.curve_to(-8, 2.8, -5, 1.6, -2.2, 1.6); c.curve_to(0.6, 1.6, 3.6, 2.8, 3.6, 8); c.stroke()
        c.arc(4.4, -4.4, 2.5, -2.2, 1.9); c.stroke()
        c.move_to(6.2, 2.2); c.curve_to(8.2, 2.9, 8.6, 5.2, 8.6, 8); c.stroke()
    elif name == "moon":
        c.arc(0, 0, 7.2, 0.55, 2 * math.pi - 0.55); c.arc_negative(2.6, -1.6, 6.0, 2 * math.pi - 0.95, 0.95); c.close_path()
        c.set_source_rgba(*col, a); c.fill()
    elif name == "gear":
        c.arc(0, 0, 2.6, 0, 2 * math.pi); c.stroke()
        for k in range(8):
            a0 = k * math.pi / 4; c.move_to(5.6 * math.cos(a0), 5.6 * math.sin(a0)); c.line_to(8 * math.cos(a0), 8 * math.sin(a0))
        c.stroke(); c.arc(0, 0, 5.6, 0, 2 * math.pi); c.stroke()
    elif name == "search":
        c.arc(-1.5, -1.5, 5.8, 0, 2 * math.pi); c.stroke(); c.move_to(2.8, 2.8); c.line_to(7.6, 7.6); c.stroke()
    elif name == "timer":
        c.arc(0, 1.2, 6.8, 0, 2 * math.pi); c.stroke(); c.move_to(0, 1.2); c.line_to(2.8, -1.6); c.stroke()
        c.move_to(-2.4, -8.6); c.line_to(2.4, -8.6); c.stroke()
    elif name == "clock":
        c.arc(0, 0, 7.6, 0, 2 * math.pi); c.stroke(); c.move_to(0, -4); c.line_to(0, 0.4); c.line_to(3.2, 2.2); c.stroke()
    elif name == "next":
        for dx in (-3.8, 1.8):
            c.move_to(dx - 2.6, -5.6); c.line_to(dx + 2.6, 0); c.line_to(dx - 2.6, 5.6); c.stroke()
    elif name == "pause":
        c.arc(0, 0, 7.6, 0, 2 * math.pi); c.stroke()
        for x in (-2.4, 2.4): c.move_to(x, -3); c.line_to(x, 3); c.stroke()
    elif name == "link":
        c.save(); c.rotate(-math.pi / 4)
        for dx in (-3.8, 3.8): rrect(c, dx - 4.6, -3.2, 9.2, 6.4, 3.2); c.stroke()
        c.restore()
    elif name == "template":
        rrect(c, -7.5, -7.5, 15, 15, 3.2); c.stroke(); c.move_to(-7.5, -2.6); c.line_to(7.5, -2.6); c.stroke()
        c.move_to(-1.8, -2.6); c.line_to(-1.8, 7.5); c.stroke()
    elif name == "share":
        for (x, y) in ((-5.2, 0), (4.8, -5.2), (4.8, 5.2)): c.arc(x, y, 2.5, 0, 2 * math.pi); c.stroke()
        c.move_to(-3, -1.1); c.line_to(2.8, -4.2); c.move_to(-3, 1.1); c.line_to(2.8, 4.2); c.stroke()
    elif name == "inbox":
        c.move_to(-7.5, 1); c.line_to(-5.2, -6); c.line_to(5.2, -6); c.line_to(7.5, 1); c.line_to(7.5, 6); c.curve_to(7.5, 7.2, 6.8, 7.8, 6, 7.8)
        c.line_to(-6, 7.8); c.curve_to(-6.8, 7.8, -7.5, 7.2, -7.5, 6); c.close_path(); c.stroke()
        c.move_to(-7.5, 1); c.line_to(-3, 1); c.line_to(-2, 3.6); c.line_to(2, 3.6); c.line_to(3, 1); c.line_to(7.5, 1); c.stroke()
    elif name == "sun":
        c.arc(0, 0, 3.4, 0, 2 * math.pi); c.stroke()
        for k in range(8):
            a0 = k * math.pi / 4; c.move_to(5.9 * math.cos(a0), 5.9 * math.sin(a0)); c.line_to(8 * math.cos(a0), 8 * math.sin(a0))
        c.stroke()
    elif name == "cal":
        rrect(c, -7.5, -6.5, 15, 14.5, 3.2); c.stroke(); c.move_to(-7.5, -2.2); c.line_to(7.5, -2.2); c.stroke()
        for x in (-3.6, 3.6): c.move_to(x, -9); c.line_to(x, -5.4); c.stroke()
    elif name == "folder":
        c.move_to(-7.5, -4); c.curve_to(-7.5, -5.4, -6.8, -6, -5.8, -6); c.line_to(-2, -6); c.line_to(0, -3.6); c.line_to(5.8, -3.6)
        c.curve_to(6.8, -3.6, 7.5, -3, 7.5, -2); c.line_to(7.5, 5.4); c.curve_to(7.5, 6.6, 6.8, 7, 5.8, 7); c.line_to(-5.8, 7)
        c.curve_to(-6.8, 7, -7.5, 6.6, -7.5, 5.4); c.close_path(); c.stroke()
    elif name == "grid":
        for x in (-6, 0.8):
            for y in (-6, 0.8): rrect(c, x, y, 5.2, 5.2, 1.6); c.stroke()
    c.restore()

def key_glyph(c, g, cx, cy, size, col, a=1.0, lw=1.5):
    """vector key legends (⌘ ⇧ ↵ ↑ ↓ → ) so they stay crisp and consistent"""
    c.new_path(); c.save(); c.translate(cx, cy); c.set_source_rgba(*col, a); c.set_line_width(lw)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    u = size / 12
    if g == "⌘":
        s_ = 1.9 * u; r = 1.9 * u
        c.rectangle(-s_, -s_, 2 * s_, 2 * s_); c.stroke()
        for sx, sy, a0 in ((-1, -1, 0.5), (1, -1, 1.0), (1, 1, 1.5), (-1, 1, 0.0)):
            c.new_sub_path(); c.arc(sx * s_, sy * s_, r, a0 * math.pi, (a0 + 1.5) * math.pi)
            c.stroke()
    elif g == "⇧":
        c.move_to(0, -5 * u); c.line_to(5 * u, 0); c.line_to(2.4 * u, 0); c.line_to(2.4 * u, 4.6 * u); c.line_to(-2.4 * u, 4.6 * u)
        c.line_to(-2.4 * u, 0); c.line_to(-5 * u, 0); c.close_path(); c.stroke()
    elif g == "↵":
        c.move_to(5 * u, -4 * u); c.line_to(5 * u, 1.5 * u); c.line_to(-4.5 * u, 1.5 * u); c.stroke()
        c.move_to(-1.4 * u, -1.4 * u); c.line_to(-4.8 * u, 1.5 * u); c.line_to(-1.4 * u, 4.4 * u); c.stroke()
    elif g in ("↑", "↓"):
        d = -1 if g == "↑" else 1
        c.move_to(0, -5 * d * u); c.line_to(0, 5 * d * u); c.stroke()
        c.move_to(-3.4 * u, 1.6 * d * u); c.line_to(0, 5 * d * u); c.line_to(3.4 * u, 1.6 * d * u); c.stroke()
    elif g == "→":
        c.move_to(-5 * u, 0); c.line_to(5 * u, 0); c.stroke()
        c.move_to(1.6 * u, -3.4 * u); c.line_to(5 * u, 0); c.line_to(1.6 * u, 3.4 * u); c.stroke()
    c.restore()

SYM = set("⌘⇧↵↑↓→")
def chip_w(g, h=24): return h if (g in SYM or len(g) == 1) else tw(g, 12, 600) + 14

def chip(c, g, x, cy, th, h=24, a=1.0, emph=0.0):
    """key chip, x = left edge; returns right edge"""
    w = chip_w(g, h); y = cy - h / 2; ink = th["ink"]
    hc = th["hair"]
    rrect(c, x, y, w, h, 7); c.set_source_rgba(*ink, (0.055 + 0.04 * emph) * a); c.fill()
    rrect(c, x + 0.5, y + 0.5, w - 1, h - 1, 6.5); c.set_source_rgba(*hc, (0.10 + 0.06 * emph) * a if th["name"] == "light" else 0.10 * a)
    c.set_line_width(1); c.stroke()
    col = mix(th["mute"], ink, 0.35 + 0.5 * emph)
    if g in SYM: key_glyph(c, g, x + w / 2, cy, 11.5, col, a * (0.8 + 0.2 * emph), 1.1)
    else: T(c, g, x + w / 2, cy + 4.3, 12.5, col, 600, a, "c")
    return x + w

def chips_right(c, keys, xr, cy, th, a=1.0, emph=0.0, gap=4):
    x = xr - sum(chip_w(g) for g in keys) - gap * (len(keys) - 1)
    for g in keys: x = chip(c, g, x, cy, th, 24, a, emph) + gap

def avatar(c, cx, cy, r, i, ring, a=1.0):
    pairs = [("#FF9A7A", "#F0507F"), ("#5FD8CF", "#3D82F6"), ("#FFCB57", "#F7822B"), ("#B79BFF", "#6A6CF5"), ("#7DDC9B", "#1FAE85")]
    ini = "AMJSK"[i % 5]
    c.arc(cx, cy, r + 2.2, 0, 2 * math.pi); c.set_source_rgba(*ring, a); c.fill()
    c.arc(cx, cy, r, 0, 2 * math.pi); c.set_source(gradient(c, pairs[i % 5], cx - r, cy - r, cx + r, cy + r))
    c.paint_with_alpha(a) if False else c.fill()
    T(c, ini, cx, cy + r * 0.34, r * 0.95, (1, 1, 1), 700, a, "c")

def comma_mark(c, cx, cy, r, col, a=1.0):
    """the Comma logo: a dot with a swept tail"""
    c.save(); c.translate(cx, cy); c.set_source_rgba(*col, a)
    c.arc(0, 0, r, 0, 2 * math.pi); c.fill()
    c.move_to(r * 0.82, r * 0.5); c.curve_to(r * 1.05, r * 1.9, r * 0.1, r * 3.0, -r * 1.15, r * 3.25)
    c.curve_to(-r * 0.45, r * 2.45, -r * 0.55, r * 1.55, -r * 0.7, r * 0.78); c.close_path(); c.fill()
    c.restore()

# ═══════════════════════════ wallpaper + window (static, per theme) ═══════════════════════════
_base = {}
def wallpaper(th):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, FW, FH); c = cairo.Context(s)
    g = cairo.LinearGradient(0, 0, FW, FH)
    for i, h in enumerate(th["wall"]): g.add_color_stop_rgb(i / 2, *rgb(h))
    c.set_source(g); c.paint()
    for h, a, (bx, by, br) in th["blobs"]:
        rg = cairo.RadialGradient(bx + OX, by + OY, 0, bx + OX, by + OY, br * 1.25)
        rg.add_color_stop_rgba(0, *rgb(h), a); rg.add_color_stop_rgba(1, *rgb(h), 0); c.set_source(rg); c.paint()
    return s

def ev_col(name, th):
    base = {"blue": "#5B7CFF", "violet": "#8B5CF6", "green": "#22B07D", "amber": "#F5A524", "pink": "#EC4899",
            "teal": "#14B8A6", "indigo": "#5B5CFF", "gray": "#8A8EA3"}[name]
    return rgb(base)

EVENTS = [
    (0, 9.0, 1.0, "Standup", "9:00", "blue"), (0, 11.0, 1.5, "Roadmap review", "11:00 – 12:30", "violet"), (0, 14.0, 1.0, "1:1 · Maya", "2:00", "green"),
    (1, 10.0, 2.0, "Product launch sync", "10:00 – 12:00", "indigo"), (1, 13.5, 1.0, "Customer call", "1:30", "amber"), (1, 15.5, 1.5, "Design critique", "3:30 – 5:00", "pink"),
    (2, 9.5, 1.0, "Sprint planning", "9:30", "teal"), (2, 12.0, 1.0, "Lunch & learn", "12:00", "amber"), (2, 14.5, 2.0, "Offsite prep", "2:30 – 4:30", "blue"),
    (3, 10.5, 1.5, "Hiring panel", "10:30 – 12:00", "violet"), (3, 13.0, 1.0, "Team retro", "1:00", "green"), (3, 16.0, 1.0, "Inbox zero", "4:00", "gray"),
    (4, 9.0, 1.0, "Demo day", "9:00", "pink"), (4, 11.5, 1.0, "Ship party", "11:30", "amber"), (4, 14.0, 2.0, "Launch review", "2:00 – 4:00", "blue"),
]
GX0, GX1, GY0, GH = 560, 1656, 288, 74
COLW = (GX1 - GX0) / 5
LAUNCH = (GX0 + 4 * COLW, GY0 + 5 * GH, COLW, 2 * GH)   # event that gets the "12 invited" badge

def draw_window(c, th):
    ink, mute, faint, hc, win, side, acc = th["ink"], th["mute"], th["faint"], th["hair"], th["win"], th["side"], th["acc"]
    dark = th["name"] == "dark"
    ha = lambda k: (*hc, k)
    # window
    wx, wy, ww, wh = 240, 96, 1440, 784
    shadow(c, wx, wy, ww, wh, 16, 34, 70, 0.30 if dark else 0.16, n=26)
    shadow(c, wx, wy, ww, wh, 16, 4, 14, 0.14, n=10)
    rrect(c, wx, wy, ww, wh, 16); c.set_source_rgb(*win); c.fill()
    c.save(); rrect(c, wx, wy, ww, wh, 16); c.clip()
    c.rectangle(wx, wy, 256, wh); c.set_source_rgb(*side); c.fill()
    c.rectangle(wx + 256, wy, 1, wh); c.set_source_rgba(*hc, 0.09 if not dark else 0.08); c.fill()
    # title bar
    for i, col in enumerate(("#FF5F57", "#FEBC2E", "#28C840")):
        c.arc(wx + 24 + i * 20, wy + 28, 6, 0, 2 * math.pi); c.set_source_rgb(*rgb(col)); c.fill()
    T(c, "Week of December 8", wx + 256 + 32, wy + 33, 14, mute, 500)
    # sidebar
    sx, sy = wx + 24, wy + 72
    rrect(c, sx, sy, 32, 32, 9); c.set_source(gradient(c, ("#FF9A7A", "#F0507F"), sx, sy, sx + 32, sy + 32)); c.fill()
    T(c, "N", sx + 16, sy + 22, 17, (1, 1, 1), 700, 1, "c")
    T(c, "Northwind", sx + 44, sy + 15, 15, ink, 650); T(c, "12 members", sx + 44, sy + 31, 12, mute, 400)
    nav = [("inbox", "Inbox", "4"), ("today", "Today", ""), ("cal", "Calendar", ""), ("proj", "Projects", ""), ("people", "People", "")]
    ny = wy + 136
    for i, (ic, label, badge) in enumerate(nav):
        y = ny + i * 40; act = label == "Calendar"
        if act:
            rrect(c, wx + 16, y, 224, 32, 9); c.set_source_rgba(*acc, 0.13 if not dark else 0.18); c.fill()
        col = acc if act else mute
        icon(c, {"inbox": "inbox", "today": "sun", "cal": "cal", "proj": "folder", "people": "users"}[ic], wx + 40, y + 16, 0.82, col, 0.95 if act else 0.6, 1.8)
        T(c, label, wx + 60, y + 21, 14.5, acc if act else ink, 600 if act else 450, 1 if act else 0.86)
        if badge:
            rrect(c, wx + 240 - 16 - 22, y + 8, 22, 16, 8); c.set_source_rgba(*acc, 0.9); c.fill(); T(c, badge, wx + 240 - 27, y + 20, 11.5, (1, 1, 1), 700, 1, "c")
    T(c, "TEAMS", wx + 32, wy + 380, 11, faint, 700, 1, "l", 1.4)
    for i, (nm, col) in enumerate((("Design", "#EC4899"), ("Engineering", "#5B7CFF"), ("Growth", "#22B07D"))):
        y = wy + 400 + i * 36; c.arc(wx + 40, y + 16, 4.5, 0, 2 * math.pi); c.set_source_rgb(*rgb(col)); c.fill()
        T(c, nm, wx + 60, y + 21, 14, ink, 450, 0.84)
    # header
    hx = wx + 256 + 32
    T(c, "This week", hx, wy + 112, 28, ink, 700); T(c, "Dec 8 – 12", hx + 146, wy + 112, 16, mute, 450)
    seg_x = wx + ww - 136 - 16 - 168 + 8
    rrect(c, seg_x - 8, wy + 80, 176, 32, 10); c.set_source_rgba(*ink, 0.055); c.fill()
    for i, lb in enumerate(("Day", "Week", "Month")):
        bx = seg_x - 8 + 4 + i * 56
        if lb == "Week":
            rrect(c, bx, wy + 84, 56, 24, 7); c.set_source_rgb(*(mix(win, (1, 1, 1), 0.08) if dark else (1, 1, 1))); c.fill()
        T(c, lb, bx + 28, wy + 100, 13, ink, 600 if lb == "Week" else 450, 1 if lb == "Week" else 0.6, "c")
    bx = wx + ww - 32 - 104
    rrect(c, bx, wy + 80, 104, 32, 10); c.set_source(gradient(c, ("#6B6CFF", "#4B4CF0"), bx, wy + 80, bx, wy + 112)); c.fill()
    T(c, "+  New", bx + 52, wy + 101, 14, (1, 1, 1), 650, 1, "c")
    # grid
    days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    for i, d in enumerate(days):
        cx = GX0 + COLW * i + 16
        lw_ = T(c, d.upper(), cx, 262, 11.5, faint if i else acc, 700, 1, "l", 1.2)
        if i == 0:
            c.arc(cx + lw_ + 22, 256, 15, 0, 2 * math.pi); c.set_source(gradient(c, ("#6B6CFF", "#4B4CF0"), cx + lw_ + 7, 241, cx + lw_ + 37, 271)); c.fill()
            T(c, str(8 + i), cx + lw_ + 22, 262, 16, (1, 1, 1), 700, 1, "c")
        else: T(c, str(8 + i), cx + lw_ + 12, 262, 16, ink, 600, 0.9, "l")
    c.rectangle(wx + 257, 281, ww - 257, 1); c.set_source_rgba(*hc, 0.08); c.fill()
    for h in range(8):
        y = GY0 + h * GH
        T(c, f"{(h + 8) % 12 + 1} {'AM' if h + 9 < 12 else 'PM'}", GX0 - 16, y + 4, 11.5, faint, 500, 1, "r")
        c.rectangle(GX0, y, GX1 - GX0 + 24, 1); c.set_source_rgba(*hc, 0.06); c.fill()
    for i in range(6):
        c.rectangle(GX0 + COLW * i, 282, 1, 880 - 282); c.set_source_rgba(*hc, 0.06); c.fill()
    # today tint
    c.rectangle(GX0 + 1, 282, COLW - 1, 880 - 282); c.set_source_rgba(*acc, 0.045); c.fill()
    for (d, h0, dur, title, sub, col) in EVENTS:
        x = GX0 + COLW * d + 6; y = GY0 + (h0 - 9) * GH + 3; w = COLW - 12; h = dur * GH - 6
        cc = ev_col(col, th)
        rrect(c, x, y, w, h, 9); c.set_source_rgba(*cc, 0.22 if dark else 0.14); c.fill()
        c.save(); rrect(c, x, y, w, h, 9); c.clip(); c.rectangle(x, y, 3.5, h); c.set_source_rgb(*cc); c.fill(); c.restore()
        tcol = mix(cc, (1, 1, 1), 0.55) if dark else mix(cc, (0, 0, 0), 0.52)
        T(c, title, x + 14, y + 22, 13.5, tcol, 650)
        if h > 50: T(c, sub, x + 14, y + 40, 12, tcol, 400, 0.72)
    # now line
    ny_ = GY0 + (10.35 - 9) * GH
    c.rectangle(GX0, ny_ - 1, GX1 - GX0 + 24, 2); c.set_source_rgb(*rgb("#FF4D5E")); c.fill()
    c.arc(GX0, ny_, 5, 0, 2 * math.pi); c.fill()
    c.restore()
    rrect(c, wx + .5, wy + .5, ww - 1, wh - 1, 16); c.set_source_rgba(*((1, 1, 1) if dark else (1, 1, 1)), 0.14 if dark else 0.7); c.set_line_width(1); c.stroke()

def dither(img, seed=3):
    g = np.random.default_rng(seed); return img + g.uniform(-0.55, 0.55, img.shape[:2])[..., None].astype(np.float32)

def get_base(name):
    if name in _base: return _base[name]
    th = THEMES[name]
    s = wallpaper(th); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    c.translate(OX, OY); draw_window(c, th)
    img = dither(arr_flat(s))
    reg = img[LY:LY + LH, LX:LX + LW]
    small = reg.reshape(LH // 8, 8, LW // 8, 8, 3).mean((1, 3))
    small = gaussian_filter(small, (2.3, 2.3, 0), mode="nearest")
    blur = nd_zoom(small, (8, 8, 1), order=1)[:LH, :LW]
    gray = blur.mean(2, keepdims=True); blur = gray + (blur - gray) * 1.22
    _base[name] = (img.astype(np.float32), blur.astype(np.float32)); return _base[name]

def arr_flat(s):
    s.flush(); return np.ndarray((s.get_height(), s.get_width(), 4), np.uint8, s.get_data())[:, :, :3].astype(np.float32)

# ═══════════════════════════ shells: palette + toast ═══════════════════════════
def glass_shell(c, th, x, y, w, h, r, bgsurf, scrim_pat=None):
    """shadow + frosted fill + edge light, returns nothing; content is drawn by the caller after"""
    dark = th["name"] == "dark"
    shadow(c, x, y, w, h, r, 24, 48, th["shadow"] * 0.55, n=24)
    shadow(c, x, y, w, h, r, 3, 10, th["shadow"] * 0.45, n=8)
    c.save(); rrect(c, x, y, w, h, r); c.clip()
    pat = cairo.SurfacePattern(bgsurf); pat.set_matrix(c.get_matrix()); pat.set_filter(cairo.FILTER_BILINEAR)
    c.set_source(pat); c.paint()
    c.set_source_rgba(*th["glass"]); c.paint()
    g = cairo.LinearGradient(0, y, 0, y + h)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.20 if not dark else 0.07); g.add_color_stop_rgba(0.35, 1, 1, 1, 0.0); g.add_color_stop_rgba(1, 0, 0, 0, 0.03 if not dark else 0.12)
    c.set_source(g); c.paint(); c.restore()
    eg = cairo.LinearGradient(0, y, 0, y + h)
    eg.add_color_stop_rgba(0, 1, 1, 1, 0.9 * th["glass_edge"]); eg.add_color_stop_rgba(0.5, 1, 1, 1, 0.28 * th["glass_edge"]); eg.add_color_stop_rgba(1, 1, 1, 1, 0.5 * th["glass_edge"])
    rrect(c, x + 0.5, y + 0.5, w - 1, h - 1, r - 0.5); c.set_source(eg); c.set_line_width(1); c.stroke()
    rrect(c, x - 0.5, y - 0.5, w + 1, h + 1, r + 0.5); c.set_source_rgba(0, 0, 0, 0.16 if not dark else 0.5); c.set_line_width(1); c.stroke()

def draw_palette_content(c, th, t, rect, alpha_c, pulse):
    px, py, pw, ph = rect
    ink, mute, faint, acc = th["ink"], th["mute"], th["faint"], th["acc"]; hc = th["hair"]; dark = th["name"] == "dark"
    c.save(); c.translate(px, py)
    disp, tk = disp_at(t); disp_w = tw(disp, Q_SIZE, 400)
    # header: search glyph + query
    icon(c, "search", 36, 36, 1.05, mute, 0.95 * alpha_c, 1.7)
    if disp == "": T(c, "Search commands…", 64, 44, Q_SIZE, mute, 400, 0.62 * alpha_c)
    else:
        n = len(disp); lastc = disp[-1]; head = disp[:-1]
        ka = sstep((t - tk) / 0.07) if tk > 0.5 and QEV and any(e[0] == tk and e[3] == "type" for e in QEV) else 1.0
        T(c, head, 64, 44, Q_SIZE, ink, 400, alpha_c)
        T(c, lastc, 64 + tw(head, Q_SIZE, 400), 44 - (1 - ka) * 3, Q_SIZE, ink, 400, alpha_c * ka)
    cx_ = 64 + S(CARET, t)
    since = t - last_keystroke(t)
    blink = 1.0 if since < 0.45 else (0.5 + 0.5 * math.cos((since - 0.45) * math.pi * 1.9)) ** 0.7
    rrect(c, cx_ + 1.5, 21, 2.2, 30, 1.1); c.set_source_rgba(*acc, 0.95 * blink * alpha_c); c.fill()
    chip(c, "esc", PW - 24 - chip_w("esc"), 36, th, 24, alpha_c * 0.9)
    c.rectangle(0, 72, PW, 1); c.set_source_rgba(*hc, (0.09 if not dark else 0.09) * alpha_c); c.fill()
    # section label
    T(c, "SUGGESTIONS" if disp == "" else "BEST MATCHES", 24, 99, 11, faint, 700, alpha_c, "l", 1.4)
    rt, ranked, inst = res_at(t)
    T(c, f"{len(ranked)} commands" if disp == "" else f"{len(ranked)} results", PW - 24, 99, 11.5, faint, 500, alpha_c * 0.9, "r")
    # list
    lt = 112; rows_f = S(ROWS_F, t); list_h = ROW * rows_f
    c.save(); c.rectangle(0, lt, PW, list_h + 8); c.clip()
    sel = sel_at(t); by = S(BAR_Y, t)
    pp = pulse
    bs = 1 + 0.022 * math.sin(math.pi * pp) if 0 < pp < 1 else 1.0
    bh, bw = 48 * bs, (PW - 16) * bs
    bx, byy = PW / 2 - bw / 2, lt + by + 4 + (48 - bh) / 2
    flash = math.sin(math.pi * pp) if 0 < pp < 1 else 0
    rrect(c, bx, byy, bw, bh, 12); c.set_source_rgba(*acc, (th["bar"] + 0.12 * flash) * alpha_c); c.fill()
    rrect(c, bx + .5, byy + .5, bw - 1, bh - 1, 11.5); c.set_source_rgba(*acc, (0.20 + 0.35 * flash) * alpha_c); c.set_line_width(1); c.stroke()
    rank_pos = {i: p for i, p in ranked}
    for i in range(NI):
        a = S(ITEM_A[i], t) * alpha_c
        if a < 0.01: continue
        y = lt + S(ITEM_Y[i], t); name, ic, tile, keys = ITEMS[i]
        near = clamp(1 - abs((y - lt) - by) / ROW)
        sc = 1 + 0.022 * math.sin(math.pi * pp) * near if 0 < pp < 1 else 1.0
        c.save(); c.translate(PW / 2, y + 28); c.scale(sc, sc); c.translate(-PW / 2, -(y + 28))
        c.push_group()
        rrect(c, 24, y + 12, 32, 32, 9.5); c.set_source(gradient(c, PAL[tile], 24, y + 12, 40, y + 44)); c.fill()
        rrect(c, 24.5, y + 12.5, 31, 31, 9); hl = cairo.LinearGradient(0, y + 12, 0, y + 44)
        hl.add_color_stop_rgba(0, 1, 1, 1, 0.45); hl.add_color_stop_rgba(0.5, 1, 1, 1, 0.0); c.set_source(hl); c.set_line_width(1); c.stroke()
        icon(c, ic, 40, y + 28, 0.98, (1, 1, 1), 1.0, 1.8)
        T_hl(c, name, rank_pos.get(i, []), 72, y + 34, 16.5, ink, acc, 500, 700, 1.0)
        chips_right(c, list(keys), PW - 24, y + 28, th, 1.0, near)
        c.pop_group_to_source(); c.paint_with_alpha(a)
        c.restore()
    c.restore()
    # footer
    fy = ph - 48
    c.rectangle(0, fy, PW, 48); c.set_source_rgba(*((0, 0, 0) if not dark else (0, 0, 0)), (0.035 if not dark else 0.18) * alpha_c); c.fill()
    c.rectangle(0, fy, PW, 1); c.set_source_rgba(*hc, 0.09 * alpha_c); c.fill()
    x = 24
    for g, lb in (("↵", "Open"), ("↑", ""), ("↓", "Navigate"), ("esc", "Close")):
        x = chip(c, g, x, fy + 24, th, 24, alpha_c * 0.95) + (4 if g == "↑" else 8)
        if lb: x += T(c, lb, x, fy + 28.5, 13, mute, 450, alpha_c) + 20
    comma_mark(c, PW - 24 - 54, fy + 19, 3.4, acc, alpha_c * 0.95)
    T(c, "Comma", PW - 24, fy + 29, 13, mute, 600, alpha_c, "r")
    c.restore()

def draw_toast_content(c, th, t, rect, alpha_c):
    x, y, w, h = rect; ink, mute = th["ink"], th["mute"]
    c.save(); c.translate(x, y)
    # check badge, stroke draws on
    cx, cy = 36, h / 2
    pop = eo_back(prog(t, MORPH_A + 0.18, MORPH_A + 0.48), 1.8)
    c.arc(cx, cy, 14 * pop, 0, 2 * math.pi); c.set_source(gradient(c, ("#48E0A0", "#12B57F"), cx - 14, cy - 14, cx + 14, cy + 14)); c.fill()
    pts = [(-5.2, 0.4), (-1.6, 4), (5.4, -3.8)]; L1, L2 = 5.1, 9.9
    pr = eo_cubic(prog(t, MORPH_A + 0.30, MORPH_A + 0.62)) * (L1 + L2)
    c.set_source_rgba(1, 1, 1, alpha_c); c.set_line_width(2.4); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(cx + pts[0][0], cy + pts[0][1])
    if pr > 0:
        if pr <= L1:
            u = pr / L1; c.line_to(cx + pts[0][0] + (pts[1][0] - pts[0][0]) * u, cy + pts[0][1] + (pts[1][1] - pts[0][1]) * u)
        else:
            u = (pr - L1) / L2; c.line_to(cx + pts[1][0], cy + pts[1][1])
            c.line_to(cx + pts[1][0] + (pts[2][0] - pts[1][0]) * u, cy + pts[1][1] + (pts[2][1] - pts[1][1]) * u)
        c.stroke()
    ta = sstep((t - MORPH_A - 0.10) / 0.28)
    T(c, "Invite sent to 12 people", 64, h / 2 + 5.8 + (1 - ta) * 6, 17, ink, 600, alpha_c * ta)
    # avatar stack
    ax = w - 24 - 36 - 3 * 22 - 14
    for i in range(4):
        s_ = eo_back(prog(t, MORPH_A + 0.30 + i * 0.05, MORPH_A + 0.62 + i * 0.05), 2.2)
        if s_ <= 0: continue
        c.save(); c.translate(ax + i * 22 + 14, h / 2); c.scale(s_, s_); c.translate(-(ax + i * 22 + 14), -h / 2)
        avatar(c, ax + i * 22 + 14, h / 2, 13, i, mix(th["win"], (1, 1, 1), 0.2) if th["name"] == "dark" else (1, 1, 1), 1.0); c.restore()
    s_ = eo_back(prog(t, MORPH_A + 0.50, MORPH_A + 0.80), 2.2)
    if s_ > 0:
        cx = ax + 3 * 22 + 14 + 34
        c.save(); c.translate(cx, h / 2); c.scale(s_, s_)
        c.arc(0, 0, 15.2, 0, 2 * math.pi); c.set_source_rgba(*((1, 1, 1) if th["name"] == "light" else (0.2, 0.21, 0.28)), 1); c.fill()
        c.arc(0, 0, 13, 0, 2 * math.pi); c.set_source_rgba(*ink, 0.10); c.fill()
        T(c, "+8", 0, 4.6, 12.5, ink, 700, 1, "c"); c.restore()
    c.restore()

def shells_at(t):
    """geometry of every glass shell alive at time t -> list of dicts"""
    out = []
    # session A: palette -> toast
    pa = S(P_A, t); m = S(M_A, t); xo = S(X_A, t)
    if t >= T_OPEN_A - 0.01 and xo < 0.995:
        rows = S(ROWS_F, t)
        px, py, pw, ph = PX, PY, PW, pal_h(rows)
        mm = m
        x = lerp(px, TX_, mm); y = lerp(py, TY_, mm); w = lerp(pw, TW_, mm); h = lerp(ph, TH_, mm)
        r = lerp(22, TH_ / 2, clamp(mm)); r = min(r, h / 2)
        alpha = clamp(pa * 1.7) * (1 - clamp(xo * 1.5))
        sc = (0.93 + 0.07 * pa) if m < 0.01 else 1.0
        sc *= 1 - 0.06 * xo
        yo = -26 * xo
        out.append(dict(kind="A", rect=(x, y + yo, w, h), r=r, alpha=alpha, scale=sc, pa=pa, m=mm, blur=max(0, 1 - pa) * 9 + 6 * clamp(xo)))
    # session B: palette (quick command)
    pb = S(P_B, t); po = S(P_B_OUT, t)
    if t >= T_OPEN_B - 0.01 and not (t > CLOSE_B + 0.6):
        rows = S(ROWS_F, t); sc = 0.93 + 0.07 * min(1.0, pb) if t < CLOSE_B else 1 - 0.045 * po
        alpha = clamp(pb * 1.7) * (1 - clamp(po * 1.25))
        out.append(dict(kind="B", rect=(PX, PY, PW, pal_h(rows)), r=22, alpha=alpha, scale=sc, pa=pb, m=0.0, blur=max(0, 1 - pb) * 9 + 8 * clamp(po)))
    return out

def render_layer(th, t, bg_u8_surf, shells):
    """draw glass shells for one sub-frame into a premultiplied BGRA float layer (LH, LW, 4)"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, LW, LH); c = cairo.Context(s); c.set_antialias(cairo.ANTIALIAS_BEST)
    for sh in shells:
        x, y, w, h = sh["rect"]; r = sh["r"]
        c.save(); c.translate(OX - LX, OY - LY)
        cx, cy = x + w / 2, y + h / 2
        c.translate(cx, cy); c.scale(sh["scale"], sh["scale"]); c.translate(-cx, -cy)
        c.push_group()
        glass_shell(c, th, x, y, w, h, r, bg_u8_surf)
        c.save(); rrect(c, x, y, w, h, r); c.clip()
        m = sh["m"]
        if sh["kind"] == "A":
            ca = clamp(1 - m * 4.5)
            if ca > 0.003:
                pulse = prog(t, ENTER_A, ENTER_A + 0.34)
                draw_palette_content(c, th, t, (x, y, PW, pal_h(S(ROWS_F, t))), ca, pulse)
            if m > 0.4: draw_toast_content(c, th, t, (x, y, w, h), clamp((m - 0.5) * 3))
        else:
            pulse = prog(t, ENTER_B, ENTER_B + 0.34)
            draw_palette_content(c, th, t, (x, y, PW, pal_h(S(ROWS_F, t))), 1.0, pulse)
        c.restore()
        c.pop_group_to_source(); c.paint_with_alpha(sh["alpha"]); c.restore()
    s.flush(); a = np.ndarray((LH, LW, 4), np.uint8, s.get_data()).astype(np.float32)
    return a

def blur_layer(layer, sigma):
    return np.stack([gaussian_filter(layer[..., k], sigma) for k in range(4)], -1)

# ═══════════════════════════ launch badge on the calendar ═══════════════════════════
def badge_layer(th, t):
    t0 = MORPH_A + 0.75
    p = eo_back(prog(t, t0, t0 + 0.4), 2.0)
    if p <= 0: return None
    bx, by, bw, bh = LAUNCH
    w, h = 112, 28
    ox, oy = int(bx + bw - w - 12) + OX - 8, int(by + bh - h - 12) + OY - 8
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w + 16, h + 16); c = cairo.Context(s); c.translate(8, 8)
    c.translate(w / 2, h / 2); c.scale(p, p); c.translate(-w / 2, -h / 2)
    shadow(c, 0, 0, w, h, 14, 4, 8, 0.25, n=8, excl=False)
    rrect(c, 0, 0, w, h, 14); c.set_source_rgb(*((0.16, 0.17, 0.23) if th["name"] == "dark" else (1, 1, 1))); c.fill()
    for i in range(3): avatar(c, 14 + i * 12, h / 2, 9 if False else 8, i, (0.16, 0.17, 0.23) if th["name"] == "dark" else (1, 1, 1), 1.0)
    T(c, "12 invited", 14 + 36 + 8, h / 2 + 4.3, 12, th["ink"], 650)
    return ox, oy, s

# ═══════════════════════════ keycaps (screen space, not warped) ═══════════════════════════
KW, KH, KD = 88, 80, 10
def draw_key(c, kind, x, y, press, alpha, w=KW):
    d = KD * (1 - press) + 2 * press
    # contact shadow
    shadow(c, x, y + 8, w, KH, 20, 18, 26 - 8 * press, 0.34 * alpha, n=14, excl=False)
    # side
    rrect(c, x, y + KD, w, KH, 20); c.set_source_rgba(0.05, 0.055, 0.075, alpha); c.fill()
    # face
    fy = y + (KD - d)
    rrect(c, x, fy, w, KH, 20); g = cairo.LinearGradient(0, fy, 0, fy + KH)
    g.add_color_stop_rgba(0, 0.30, 0.31, 0.38, alpha); g.add_color_stop_rgba(1, 0.17, 0.175, 0.225, alpha); c.set_source(g); c.fill()
    rrect(c, x + 0.75, fy + 0.75, w - 1.5, KH - 1.5, 19.5); eg = cairo.LinearGradient(0, fy, 0, fy + KH)
    eg.add_color_stop_rgba(0, 1, 1, 1, 0.38 * alpha); eg.add_color_stop_rgba(0.4, 1, 1, 1, 0.06 * alpha); eg.add_color_stop_rgba(1, 1, 1, 1, 0.10 * alpha)
    c.set_source(eg); c.set_line_width(1.5); c.stroke()
    # dish
    rrect(c, x + 8, fy + 8, w - 16, KH - 18, 14); dg = cairo.LinearGradient(0, fy + 8, 0, fy + KH - 10)
    dg.add_color_stop_rgba(0, 0.12, 0.125, 0.165, alpha); dg.add_color_stop_rgba(1, 0.22, 0.23, 0.29, alpha); c.set_source(dg); c.fill()
    cxk, cyk = x + w / 2, fy + KH / 2 - 3
    if kind == "cmd":
        key_glyph(c, "⌘", cxk, cyk, 34, (0.96, 0.97, 1), 0.95 * alpha, 3.0)
    elif kind == "ret":
        key_glyph(c, "↵", cxk, cyk, 34, (0.96, 0.97, 1), 0.95 * alpha, 3.0)
    else:
        T(c, kind, cxk, cyk + 13, 38, (0.96, 0.97, 1), 600, 0.95 * alpha, "c")

def draw_keys(c, t):
    for g in KEYGROUPS:
        v = S(g["vis"], t)
        if v < 0.01 and t > g["show"][0] + 0.3: continue
        if v < 0.004: continue
        alpha = clamp(v * 1.4); yoff = (1 - clamp(v)) * 44
        ws = [128 if k[0] == "ret" else KW for k in g["keys"]]
        capw = tw(g["cap"], 20, 500)
        total = sum(ws) + 16 * (len(ws) - 1) + 28 + capw
        x = 960 - total / 2; y = 944 + yoff
        for (kind, d, u), pt, w in zip(g["keys"], g["press"], ws):
            draw_key(c, kind, x, y, clamp(S(pt, t), -0.1, 1.2), alpha, w); x += w + 16
        T(c, g["cap"], x + 12, y + KH / 2 + 5, 20, (0.10, 0.11, 0.16), 560, 0.78 * alpha)

# ═══════════════════════════ camera (perspective via affine cells in cairo) ═══════════════════════════
def camera(t):
    intro = eo_expo(prog(t, 0, 1.4))
    yaw = -0.060 + 0.010 * math.sin(t * 0.52) + 0.04 * (1 - intro)
    pitch = 0.022 + 0.006 * math.sin(t * 0.37 + 1.0) - 0.02 * (1 - intro)
    pa = S(P_A, t) * (1 - sstep((t - MORPH_A) / 0.6)) + S(P_B, t)
    zoom = 1.035 + 0.030 * (t / DUR) + 0.045 * (1 - intro) + 0.010 * clamp(pa)
    panx = 14 * math.sin(t * 0.41) - 6 * (1 - intro); pany = 8 * math.sin(t * 0.33 + 0.8) - 10 * clamp(pa) + 5 * (1 - intro)
    return yaw, pitch, zoom, panx, pany

def homography(t):
    yaw, pitch, zoom, panx, pany = camera(t)
    f = 2600.0
    cy_, sy_ = math.cos(yaw), math.sin(yaw); cx_, sx_ = math.cos(pitch), math.sin(pitch)
    Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]]); Rx = np.array([[1, 0, 0], [0, cx_, -sx_], [0, sx_, cx_]])
    R = Ry @ Rx
    src = [(0, 0), (FW, 0), (FW, FH), (0, FH)]; dst = []
    for (x, y) in src:
        p = R @ np.array([x - FW / 2, y - FH / 2, 0.0]) + np.array([0, 0, f / zoom])
        dst.append((W / 2 + panx + f * p[0] / p[2], H / 2 + pany + f * p[1] / p[2]))
    A, b = [], []
    for (u, v), (x, y) in zip(dst, src):   # output (u,v) -> flat (x,y)
        A.append([u, v, 1, 0, 0, 0, -x * u, -x * v]); b.append(x)
        A.append([0, 0, 0, u, v, 1, -y * u, -y * v]); b.append(y)
    h = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(h, 1.0).reshape(3, 3)

def warp(flat_u8_bgra, t):
    src = cairo.ImageSurface.create_for_data(flat_u8_bgra, cairo.FORMAT_ARGB32, FW, FH, FW * 4)
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(out)
    Hm = homography(t)
    def ev(u, v):
        d = Hm[2, 0] * u + Hm[2, 1] * v + 1.0
        return (Hm[0, 0] * u + Hm[0, 1] * v + Hm[0, 2]) / d, (Hm[1, 0] * u + Hm[1, 1] * v + Hm[1, 2]) / d
    CS = 48
    for gy in range(0, H, CS):
        for gx in range(0, W, CS):
            mx, my = gx + CS / 2, gy + CS / 2
            u0, v0 = ev(mx, my); u1, v1 = ev(mx + 1, my); u2, v2 = ev(mx, my + 1)
            xx, yx, xy, yy = u1 - u0, v1 - v0, u2 - u0, v2 - v0
            pat = cairo.SurfacePattern(src); pat.set_filter(cairo.FILTER_BEST)
            pat.set_matrix(cairo.Matrix(xx, yx, xy, yy, u0 - xx * mx - xy * my, v0 - yx * mx - yy * my))
            c.rectangle(gx, gy, CS, CS); c.set_source(pat); c.fill()
    return out, src

# ═══════════════════════════ frame assembly ═══════════════════════════
def blur_fast(img, sigma):
    if sigma < 0.6: return img
    f = 4 if sigma > 5 else 2
    small = img.reshape(H // f, f, W // f, f, 3).mean((1, 3))
    small = gaussian_filter(small, (sigma / f, sigma / f, 0), mode="nearest")
    return nd_zoom(small, (f, f, 1), order=1)[:H, :W]

def compose_flat(t, name):
    th = THEMES[name]; base, blur = get_base(name)
    shells = shells_at(t)
    pres = 0.0
    for sh in shells: pres = max(pres, sh["alpha"] * (1 - clamp(sh["m"] * 2.5)))
    scr = 1 - th["scrim"] * clamp(pres)
    flat = base * scr
    if shells:
        bgu8 = np.empty((LH, LW, 4), np.uint8); bgu8[..., :3] = np.clip(blur * scr, 0, 255); bgu8[..., 3] = 255
        bgs = cairo.ImageSurface.create_for_data(bgu8, cairo.FORMAT_ARGB32, LW, LH, LW * 4)
        K = 5 if (max(sh["pa"] if sh["pa"] < 0.995 else 0 for sh in shells) > 0.01 or max(sh["m"] for sh in shells) > 0.01 and
                  abs(S(M_A, t + 0.01) - S(M_A, t - 0.01)) > 0.01 or abs(S(X_A, t + .01) - S(X_A, t - .01)) > .01) else 1
        mvq = max(abs(S(ITEM_Y[i], t + 0.008) - S(ITEM_Y[i], t - 0.008)) for i in range(NI)) / 0.016
        mvb = abs(S(BAR_Y, t + 0.008) - S(BAR_Y, t - 0.008)) / 0.016
        if K == 1 and max(mvq, mvb) > 260: K = 3
        reg = flat[LY:LY + LH, LX:LX + LW]
        acc = np.zeros_like(reg); sh_ = 1 / 120
        for k in range(K):
            tk = t + ((k / (K - 1) - 0.5) * sh_ * 1.0 if K > 1 else 0)
            shs = shells_at(tk) if K > 1 else shells
            lay = render_layer(th, tk, bgs, shs)
            bl = max([s_["blur"] for s_ in shs] + [0])
            if bl > 0.4 and k == K // 2: lay = blur_layer(lay, bl)
            elif bl > 0.4: lay = blur_layer(lay, bl)
            a = lay[..., 3:4] / 255.0
            acc += reg * (1 - a) + lay[..., :3]
        flat[LY:LY + LH, LX:LX + LW] = acc / K
    bd = badge_layer(th, t)
    if bd:
        ox, oy, s = bd; s.flush(); a = np.ndarray((s.get_height(), s.get_width(), 4), np.uint8, s.get_data()).astype(np.float32)
        h_, w_ = a.shape[:2]; reg = flat[oy:oy + h_, ox:ox + w_]
        flat[oy:oy + h_, ox:ox + w_] = reg * (1 - a[..., 3:4] / 255) + a[..., :3]
    return flat

_yy, _xx = np.mgrid[0:FH, 0:FW].astype(np.float32)

def wipe_center():
    return OX + PX + 64 + tw("dark mode", Q_SIZE, 400) + 2, OY + PY + 36

def scene_flat(t):
    if t < WIPE0: return compose_flat(t, "light")
    if t >= WIPE1 + 0.05: return compose_flat(t, "dark")
    a = compose_flat(t, "light"); b = compose_flat(t, "dark")
    u = (t - WIPE0) / (WIPE1 - WIPE0); R = 2700 * eio_expo(clamp(u)) ** 0.9 if False else 2700 * (eio_cubic(clamp(u)) * 0.55 + eo_expo(clamp(u)) * 0.45)
    cx, cy = wipe_center()
    d = np.hypot(_xx - cx, _yy - cy) - R
    m = np.clip(0.5 - d / 3.0, 0, 1)[..., None]
    ring = np.exp(-(d / 9.0) ** 2)[..., None] * clamp(1 - u * 0.5) * 0.5
    out = a * (1 - m) + b * m
    out = out + ring * (np.array([255, 190, 170], np.float32) if False else 120)
    return out

def render_frame(n):
    t = n / FPS
    flat = scene_flat(t)
    # intro fade
    flat = flat * (0.35 + 0.65 * eo_cubic(prog(t, 0, 0.9)))
    buf = np.empty((FH, FW, 4), np.uint8); buf[..., :3] = np.clip(flat, 0, 255); buf[..., 3] = 255
    out, _keep = warp(buf, t)
    c = cairo.Context(out); c.set_antialias(cairo.ANTIALIAS_BEST)
    draw_keys(c, t)
    img = arr(out) if False else np.ndarray((H, W, 4), np.uint8, (out.flush(), out.get_data())[1])[:, :, :3].astype(np.float32)
    if t > END0 - 0.01: img = end_card(img, t)
    return finish(img, n, grain_amt=2.4, vignette=0.14).tobytes()

# ═══════════════════════════ end card ═══════════════════════════
def rise(c, s, cx, by, size, w, col, t, t0, stagger=0.035, dur=0.7, track=0.0):
    widths = [tw(ch, size, w) for ch in s]; total = sum(widths) + track * (len(s) - 1)
    x = cx - total / 2
    c.save(); c.rectangle(cx - total / 2 - 30, by - size * 1.1, total + 60, size * 1.55); c.clip()
    for i, ch in enumerate(s):
        p = eo_expo(prog(t, t0 + i * stagger, t0 + i * stagger + dur))
        if p > 0 and ch != " ": T(c, ch, x, by + (1 - p) * size * 1.1, size, col, w, clamp(p * 3))
        x += widths[i] + track
    c.restore()

def end_card(img, t):
    k = eio_cubic(prog(t, END0, END0 + 0.75))
    img = blur_fast(img, 1 + 16 * k) * (1 - 0.5 * k)
    s, c = new_ctx()
    cx, cy = W / 2, 470
    rg = cairo.RadialGradient(cx, cy + 30, 0, cx, cy + 30, 640)
    rg.add_color_stop_rgba(0, 0.36, 0.36, 1.0, 0.30 * k); rg.add_color_stop_rgba(1, 0.36, 0.36, 1.0, 0)
    c.set_source(rg); c.paint()
    # logo tile
    p = eo_back(prog(t, END0 + 0.22, END0 + 0.72), 1.9)
    if p > 0:
        c.save(); c.translate(cx, 372); c.scale(p, p)
        shadow(c, -56, -56, 112, 112, 30, 24, 40, 0.5, n=14, excl=False)
        rrect(c, -56, -56, 112, 112, 30); c.set_source(gradient(c, ("#7C7DFF", "#4344EA"), -56, -56, 56, 56)); c.fill()
        rrect(c, -55.5, -55.5, 111, 111, 29.5); hl = cairo.LinearGradient(0, -56, 0, 56)
        hl.add_color_stop_rgba(0, 1, 1, 1, 0.5); hl.add_color_stop_rgba(0.5, 1, 1, 1, 0.0); c.set_source(hl); c.set_line_width(1.5); c.stroke()
        comma_mark(c, -1, -20, 13.5, (1, 1, 1), 1.0)
        c.restore()
    rise(c, "comma", cx, 600, 158, 640, (0.97, 0.97, 1.0), t, END0 + 0.40, 0.045, 0.8, -3)
    rise(c, "Do it in a keystroke.", cx, 690, 38, 400, (0.70, 0.72, 0.86), t, END0 + 0.85, 0.016, 0.7)
    # kbd hint
    ka = sstep((t - END0 - 1.15) / 0.35)
    if ka > 0:
        c.save(); c.translate(0, (1 - ka) * 10)
        draw_key_mini(c, cx - 30 - 4, 770, "cmd", ka); draw_key_mini(c, cx + 4, 770, "K", ka); c.restore()
    return overlay(img, s)

def draw_key_mini(c, x, y, kind, a):
    w = 44; h = 44
    rrect(c, x - w / 2 + 15, y, w, h, 11) if False else None
    rrect(c, x, y, w, h, 11); c.set_source_rgba(1, 1, 1, 0.09 * a); c.fill()
    rrect(c, x + .5, y + .5, w - 1, h - 1, 10.5); c.set_source_rgba(1, 1, 1, 0.22 * a); c.set_line_width(1); c.stroke()
    if kind == "cmd": key_glyph(c, "⌘", x + w / 2, y + h / 2, 18, (0.92, 0.93, 1), 0.9 * a, 1.8)
    else: T(c, kind, x + w / 2, y + h / 2 + 7, 20, (0.92, 0.93, 1), 600, 0.9 * a, "c")

# ═══════════════════════════ audio ═══════════════════════════
def thock(d=0.09, f=170, g=1.0):
    t = sfx.tt(d)
    body = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.8 * np.exp(-t * 60))) / sfx.SR) * np.exp(-t * 55)
    click = sfx.bp(sfx.noise(d), 1800, 7000) * np.exp(-t * 320) * 0.45
    return (body * 0.9 + click) * g

def ukey(pitch=1.0, g=1.0):
    t = sfx.tt(0.05)
    return (sfx.bp(sfx.noise(0.05), 2000 * pitch, 7500, 2) * np.exp(-t * 230) * 0.6 + np.sin(2 * np.pi * 1250 * pitch * t) * np.exp(-t * 120) * 0.22) * g

def tick(f=3200, g=1.0):
    t = sfx.tt(0.035); return np.sin(2 * np.pi * f * t) * np.exp(-t * 170) * 0.5 * g + sfx.bp(sfx.noise(0.035), 3000, 9000) * np.exp(-t * 400) * 0.2 * g

def pop(f0=380, f1=900, d=0.16):
    t = sfx.tt(d); f = f0 * (f1 / f0) ** np.minimum(1, t / 0.07)
    return np.sin(2 * np.pi * np.cumsum(f) / sfx.SR) * np.exp(-t * 28) * np.minimum(1, t * 600)

def airy(d, lo=500, hi=7000, up=True):
    y = sfx.whoosh(d, lo, hi); return y if up else y[::-1]

def make_audio(path):
    m = sfx.Mix(DUR); N = sfx
    # ── score: airy electric piano + soft marimba pulse over a warm bass, in F major ──
    bpm = 100.0; beat = 60 / bpm
    prog_ = [(53, [60, 64, 69, 72]), (50, [57, 62, 65, 69]), (46, [58, 62, 65, 69]), (48, [60, 64, 67, 71])]  # F6/9, Dm, Bbmaj, Cmaj7
    t0 = 0.9
    for bar in range(8):
        tb = t0 + bar * 4 * beat
        if tb >= DUR - 0.2: break
        root, ch = prog_[bar % 4]
        for i, nn in enumerate(ch): m.add(N.rhodes(N.note(nn), 3.2), tb + i * 0.012, 0.085, pan=-0.3 + i * 0.2, rev=0.55)
        m.add(N.bass(N.note(root - 12), 0.8, 380), tb, 0.30)
        m.add(N.bass(N.note(root - 12), 0.5, 380), tb + 2.5 * beat, 0.20)
        arp = [ch[0], ch[2], ch[3], ch[1] + 12, ch[3], ch[2], ch[1] + 12, ch[3] + 0]
        for i, nn in enumerate(arp):
            m.add(N.marimba(N.note(nn + 12), 0.5), tb + i * beat / 2, 0.050 + 0.02 * (i % 2 == 0), pan=0.45 * (1 if i % 2 else -1), rev=0.4)
        for i in range(8): m.add(N.hat(0.05, 120), tb + i * beat / 2 + beat / 4, 0.045, pan=0.3, rev=0.1)
        m.add(N.kick(0.3, 100, 42, 28, 9, 0.1), tb, 0.30); m.add(N.kick(0.3, 100, 42, 28, 9, 0.1), tb + 2 * beat, 0.26)
    # ── foley ──
    # keycaps
    for dn, up in ((K_A[0], K_A[2]), (K_B[0], K_B[2])):
        m.add(thock(0.1, 150, 1.0), dn, 0.55, -0.15); m.add(ukey(0.85), up, 0.18, -0.1)
    m.add(thock(0.1, 190, 1.0), K_A[1], 0.6, 0.1); m.add(thock(0.1, 190, 1.0), K_B[1], 0.6, 0.1)
    for e in (ENTER_A, ENTER_B): m.add(thock(0.12, 130, 1.2), e, 0.7); m.add(ukey(0.8), e + 0.2, 0.15)
    # palette pop (open) and close
    for to in (T_OPEN_A, T_OPEN_B):
        m.add(pop(), to, 0.34, 0.0, 0.25); m.add(airy(0.25, 600, 5000) * 0.5, to - 0.03, 0.05, 0, 0.2); m.add(N.bell(N.note(88), 0.8), to + 0.02, 0.025, 0.2, 0.5)
    m.add(pop(900, 300, 0.14), CLOSE_B + 0.02, 0.20, 0, 0.2)
    # typing: every character, with tiny variation
    rr = np.random.default_rng(5)
    for te, d, rq, kind in QEV:
        if kind == "type": m.add(ukey(rr.uniform(0.85, 1.2)), te, rr.uniform(0.34, 0.5), rr.uniform(-0.15, 0.15))
        elif kind == "back": m.add(ukey(0.7), te, 0.3, -0.05)
    # selection ticks and the soft whoosh of rows re-ordering
    for st in SEL_CHANGES: m.add(tick(3000 + 200 * rr.uniform(-1, 1), 1.0), st, 0.30, 0.1)
    for te, rk, inst in RES:
        if te > 2 and not inst: m.add(airy(0.18, 700, 4200) * 0.8, te, 0.018, 0.1)
    # row pulse
    for e in (ENTER_A, ENTER_B): m.add(pop(520, 1300, 0.12), e + 0.02, 0.16)
    # toast: morph swoosh + chime chord
    m.add(airy(0.35, 400, 5500), MORPH_A - 0.04, 0.07, 0, 0.3)
    for i, nn in enumerate((84, 88, 91, 96)): m.add(N.bell(N.note(nn), 2.2), MORPH_A + 0.20 + i * 0.07, 0.12 - 0.015 * i, -0.3 + 0.2 * i, 0.55)
    m.add(N.marimba(N.note(79), 0.5), MORPH_A + 0.20, 0.12, 0, 0.3)
    m.add(airy(0.3, 5000, 900, True)[::-1] * 0.6, TOAST_OUT, 0.05, 0, 0.3)
    # theme flip: low swell + whoosh + sparkle
    m.add(airy(1.0, 160, 9000), WIPE0 - 0.06, 0.20, 0, 0.35)
    m.add(N.thud(0.5), WIPE0, 0.32)
    for i, nn in enumerate((72, 76, 79, 83, 88)): m.add(N.bell(N.note(nn), 1.6), WIPE0 + 0.1 + i * 0.05, 0.07, -0.4 + 0.2 * i, 0.6)
    for i, nn in enumerate((55, 59, 62)): m.add(N.rhodes(N.note(nn), 2.4), WIPE1 - 0.35, 0.09, 0, 0.6)
    # end card: resolving chord and a last key tick
    m.add(N.thud(0.6), END0 + 0.22, 0.3)
    for i, nn in enumerate((53, 60, 65, 69, 72)): m.add(N.rhodes(N.note(nn), 2.8), END0 + 0.30, 0.10 - 0.008 * i, -0.3 + 0.15 * i, 0.7)
    m.add(N.bell(N.note(96), 2.0), END0 + 0.62, 0.07, 0.2, 0.6)
    m.add(tick(3600), END0 + 1.3, 0.2)
    # gentle intro
    m.add(airy(0.9, 200, 3000), 0.0, 0.05, 0, 0.3)
    m.master(path, rt=1.9, wet=0.30, drive=1.15, fade=0.5)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "34_palette", make_audio)
