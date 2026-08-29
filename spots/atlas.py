#!/usr/bin/env python3
"""26 · ATLAS — 18s data-platform spot (fictional brand). A dot-matrix globe with live routes peels open into a flat
map, the same dots stack into a bar chart, then into the logo. Land outlines: Natural Earth (public domain)."""
import os, sys
SPOTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(SPOTS), "clips"))
from kit import *
from scipy.ndimage import gaussian_filter

DUR, FPS = 18.0, 60
NAVY, CYAN, AMBER, CREAM, MUTE = rgb("#060A15"), rgb("#5CE1E6"), rgb("#FFB547"), rgb("#EEF2F6"), rgb("#7D8799")
GC, GR = (1180, 545), 400                       # globe centre, radius
TILT = 0.38
MAP_X0, MAP_X1, MAP_Y0, MAP_Y1 = 110, W - 110, 190, 860
LAT_TOP, LAT_BOT = 84, -58

def _land():
    s = cairo.ImageSurface.create_from_png(os.path.join(SPOTS, "land_mask.png"))
    a = np.ndarray((s.get_height(), s.get_stride() // 4, 4), np.uint8, s.get_data())[:, :s.get_width(), 0]
    return a > 127
LAND = _land()
pts = []
for lat in np.arange(LAT_TOP - 1, LAT_BOT, -1.45):
    step = 1.45 / max(0.2, math.cos(math.radians(lat)))
    for lon in np.arange(-180, 180, step):
        if LAND[int((90 - lat) / 180 * LAND.shape[0]), int((lon + 180) / 360 * LAND.shape[1]) % LAND.shape[1]]:
            pts.append((lat, lon))
P = np.radians(np.array(pts, np.float64)); LAT, LON = P[:, 0], P[:, 1]; N = len(P)
G = np.random.default_rng(8)
SEED = G.uniform(0, 1, N)

HUBS = {"NYC": (40.7, -74.0), "LON": (51.5, -0.1), "SAO": (-23.5, -46.6), "LOS": (6.5, 3.4), "DXB": (25.2, 55.3),
        "BOM": (19.1, 72.9), "SIN": (1.35, 103.8), "TYO": (35.7, 139.7), "SYD": (-33.9, 151.2), "SFO": (37.8, -122.4),
        "NBO": (-1.3, 36.8), "MEX": (19.4, -99.1)}
ROUTES = [("LON", "NYC"), ("SIN", "SYD"), ("DXB", "LON"), ("SFO", "TYO"), ("SAO", "LOS"), ("BOM", "SIN"),
          ("NYC", "SAO"), ("TYO", "SIN"), ("NBO", "DXB"), ("MEX", "SFO"), ("LON", "BOM"), ("LOS", "NBO"),
          ("SYD", "SFO"), ("NYC", "LON"), ("DXB", "SIN"), ("SAO", "MEX")]

def rot(t): return -0.9 + 0.22 * min(t, 6.6)        # globe stops turning as it unwraps
THETA_M = rot(6.6)

def project(lat, lon, t, r=1.0):
    l = lon + rot(t)
    x3, y3, z3 = np.cos(lat) * np.sin(l) * r, np.sin(lat) * r, np.cos(lat) * np.cos(l) * r
    y2 = y3 * math.cos(TILT) - z3 * math.sin(TILT); z2 = y3 * math.sin(TILT) + z3 * math.cos(TILT)
    return GC[0] + GR * x3, GC[1] - GR * y2, z2

def flat(lat, lon):
    l = (lon + THETA_M + np.pi) % (2 * np.pi) - np.pi
    return MAP_X0 + (l + np.pi) / (2 * np.pi) * (MAP_X1 - MAP_X0), MAP_Y0 + (math.radians(LAT_TOP) - lat) / math.radians(LAT_TOP - LAT_BOT) * (MAP_Y1 - MAP_Y0)

FX, FY = flat(LAT, LON)
# bar-chart targets: 15 columns by map x, dots stacked in a grid
NB, CPB, SP = 15, 11, 7.0
col = np.clip(((FX - MAP_X0) / (MAP_X1 - MAP_X0) * NB).astype(int), 0, NB - 1)
BX, BY = np.zeros(N), np.zeros(N)
for b in range(NB):
    idx = np.where(col == b)[0]; idx = idx[np.argsort(FY[idx])[::-1]]
    xc = 300 + b * (W - 600) / (NB - 1)
    j = np.arange(len(idx)); BX[idx] = xc + (j % CPB - CPB / 2 + 0.5) * SP; BY[idx] = 890 - (j // CPB) * SP
BAR_TOP = {b: BY[col == b].min() if (col == b).any() else 890 for b in range(NB)}
BARTOP_ARR = np.array([BAR_TOP[b] for b in range(NB)])

def _logo_mask(c):
    cx, cy, r = 660, 520, 120
    c.set_line_width(16); c.arc(cx, cy, r, 0, 6.3); c.stroke()
    c.save(); c.translate(cx, cy); c.scale(0.45, 1); c.arc(0, 0, r, 0, 6.3); c.restore(); c.stroke()
    c.move_to(cx - r, cy); c.line_to(cx + r, cy); c.stroke()
    font(c, "Nimbus Sans", 230, True); c.move_to(840, 600); c.show_text("atlas")
def _sample(draw, n, seed):
    s, c = new_ctx(); c.set_source_rgb(1, 1, 1); draw(c)
    yx = np.argwhere(arr(s)[:, :, 0] > 128); g = np.random.default_rng(seed)
    pick = yx[g.choice(len(yx), n, replace=len(yx) < n)].astype(np.float64)
    return pick[:, 1] + g.uniform(-.5, .5, n), pick[:, 0] + g.uniform(-.5, .5, n)
LX, LY = _sample(_logo_mask, N, 3)
_r, _i = np.argsort(np.argsort(BX)), np.argsort(LX)
LX, LY = LX[_i][_r], LY[_i][_r]

def ease_arr(u): u = np.clip(u, 0, 1); return np.where(u < .5, 4 * u ** 3, 1 - (-2 * u + 2) ** 3 / 2)

def dots(t):
    """positions, brightness, amber share"""
    gx, gy, gz = project(LAT, LON, min(t, 6.6))
    vis_globe = np.where(gz > 0, 0.35 + 0.65 * gz, 0.08 * (1 + gz))
    if t < 6.5:
        k = ease_arr((t - SEED * 0.6) / 0.9)                  # gather from deep space
        ang = SEED * 40; rr = 1400 + SEED * 600
        sx, sy = GC[0] + np.cos(ang) * rr, GC[1] + np.sin(ang) * rr * 0.7
        x, y = sx + (gx - sx) * k, sy + (gy - sy) * k
        return x, y, vis_globe * np.clip(k * 1.4, 0, 1), np.zeros(N)
    if t < 12.4:
        u = (FX - MAP_X0) / (MAP_X1 - MAP_X0)
        k = ease_arr((t - 6.6 - np.abs(u - 0.5) * 1.0) / 1.2)
        x, y = gx + (FX - gx) * k, gy + (FY - gy) * k
        b = vis_globe + (1 - vis_globe) * k * 0.8
        heat = np.zeros(N)
        if t > 8.6:
            for i, (hn, (la, lo)) in enumerate(HUBS.items()):
                hx, hy = flat(math.radians(la), math.radians(lo))
                d = np.hypot(FX - hx, FY - hy)
                pulse = 0.6 + 0.4 * math.sin(t * 3 + i * 1.7)
                heat = np.maximum(heat, np.exp(-(d / 70) ** 2) * pulse)
            heat *= prog(t, 8.6, 9.4) * (1 - prog(t, 12.0, 12.4))
        return x, y, b, heat
    if t < 14.6:
        k = ease_arr((t - 12.4 - (BX / W) * 0.6) / 1.0)
        x, y = FX + (BX - FX) * k, FY + (BY - FY) * k
        top = (BY - BARTOP_ARR[col] < 1.5 * SP).astype(float)
        return x, y, 0.8 + 0.2 * k, top * k
    k = ease_arr((t - 14.6 - SEED * 0.5) / 1.0)
    x, y = BX + (LX - BX) * k, BY + (LY - BY) * k
    sh = 1.0 + 0.3 * np.sin(SEED * 50 + t * 5) * prog(t, 16, 17)
    return x, y, 0.8 * sh, np.where(LX < 800, 1.0, 0.0) * k

def splat(x, y, w):
    buf = np.zeros((H, W), np.float32)
    xi, yi = np.round(x).astype(np.int32), np.round(y).astype(np.int32)
    ok = (xi > 1) & (xi < W - 2) & (yi > 1) & (yi < H - 2)
    xi, yi, w = xi[ok], yi[ok], w[ok]
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            np.add.at(buf, (yi + dy, xi + dx), w * (1.0 if dx == dy == 0 else 0.55))
    return gaussian_filter(buf, 0.8)

def slerp_pts(a, b, n=60, lift=0.28):
    la1, lo1 = map(math.radians, a); la2, lo2 = map(math.radians, b)
    p1 = np.array([math.cos(la1) * math.cos(lo1), math.cos(la1) * math.sin(lo1), math.sin(la1)])
    p2 = np.array([math.cos(la2) * math.cos(lo2), math.cos(la2) * math.sin(lo2), math.sin(la2)])
    om = math.acos(np.clip(p1 @ p2, -1, 1)); u = np.linspace(0, 1, n)
    v = (np.sin((1 - u)[:, None] * om) * p1 + np.sin(u[:, None] * om) * p2) / math.sin(om)
    lat = np.arcsin(np.clip(v[:, 2], -1, 1)); lon = np.arctan2(v[:, 1], v[:, 0])
    return lat, lon, 1 + lift * om / math.pi * 2 * np.sin(np.pi * u)

def arcs(c, t):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for i, (a, b) in enumerate(ROUTES):
        for rep in range(3):
            t0 = 1.6 + i * 0.31 + rep * 5.0
            u = (t - t0) / 1.3
            if not 0 < u < 1.5: continue
            if t0 > 6.1 and t < 8.6: continue
            mode = "globe" if t0 < 6.1 else "flat"
            if mode == "globe" and t > 6.6: continue
            if mode == "flat" and (t0 < 8.6 or t > 12.3): continue
            lat, lon, r = slerp_pts(HUBS[a], HUBS[b])
            if mode == "globe":
                x, y, z = project(lat, lon, t, r)
                vis = (z > -0.02) | (np.hypot(x - GC[0], y - GC[1]) > GR * 1.01)
            else:
                (x1, y1), (x2, y2) = flat(math.radians(HUBS[a][0]), math.radians(HUBS[a][1])), flat(math.radians(HUBS[b][0]), math.radians(HUBS[b][1]))
                if abs(x2 - x1) > (MAP_X1 - MAP_X0) / 2: continue
                s_ = np.linspace(0, 1, 60); cxp, cyp = (x1 + x2) / 2, min(y1, y2) - abs(x2 - x1) * 0.3 - 30
                x = (1 - s_) ** 2 * x1 + 2 * (1 - s_) * s_ * cxp + s_ ** 2 * x2; y = (1 - s_) ** 2 * y1 + 2 * (1 - s_) * s_ * cyp + s_ ** 2 * y2
                vis = np.ones(60, bool)
            head = min(1.0, u); tail = max(0.0, u - 0.45)
            i0, i1 = int(tail * 59), int(head * 59)
            fade = 1 - prog(u, 1.2, 1.5)
            for j in range(i0, i1):
                if vis[j] and vis[j + 1]:
                    aa = (j - i0) / max(1, i1 - i0)
                    c.set_source_rgba(*AMBER, 0.9 * aa * fade); c.set_line_width(2.6)
                    c.move_to(x[j], y[j]); c.line_to(x[j + 1], y[j + 1]); c.stroke()
            if u < 1 and vis[i1]:
                c.set_source_rgba(1, 0.95, 0.8, fade); c.arc(x[i1], y[i1], 4.5, 0, 6.3); c.fill()
            if u >= 1 and vis[-1]:
                p = prog(u, 1.0, 1.5)
                c.set_source_rgba(*AMBER, (1 - p) * 0.9); c.set_line_width(2); c.arc(x[-1], y[-1], 6 + 30 * p, 0, 6.3); c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)

def background(c, t):
    c.set_source_rgb(*NAVY); c.paint()
    ga = 1 - prog(t, 6.6, 7.4)
    if ga > 0:                                                # atmosphere
        rg = cairo.RadialGradient(*GC, GR * 0.9, *GC, GR * 1.35)
        rg.add_color_stop_rgba(0, *CYAN, 0.0); rg.add_color_stop_rgba(0.25, *CYAN, 0.10 * ga); rg.add_color_stop_rgba(1, *CYAN, 0)
        c.set_source(rg); c.arc(*GC, GR * 1.35, 0, 6.3); c.fill()
        rg = cairo.RadialGradient(GC[0] - 120, GC[1] - 140, 0, *GC, GR)
        rg.add_color_stop_rgba(0, 0.12, 0.22, 0.36, 0.55 * ga); rg.add_color_stop_rgba(1, 0.03, 0.06, 0.12, 0.55 * ga)
        c.set_source(rg); c.arc(*GC, GR, 0, 6.3); c.fill()
    ma = prog(t, 7.6, 8.4) * (1 - prog(t, 12.2, 12.6))
    if ma > 0:                                                # graticule on the flat map
        c.set_source_rgba(*CYAN, 0.07 * ma); c.set_line_width(1)
        for k in range(13):
            x = MAP_X0 + k * (MAP_X1 - MAP_X0) / 12; c.move_to(x, MAP_Y0); c.line_to(x, MAP_Y1)
        for k in range(8):
            y = MAP_Y0 + k * (MAP_Y1 - MAP_Y0) / 7; c.move_to(MAP_X0, y); c.line_to(MAP_X1, y)
        c.stroke()
    ba = prog(t, 12.8, 13.3) * (1 - prog(t, 14.5, 14.9))
    if ba > 0:
        c.set_source_rgba(*MUTE, 0.5 * ba); c.set_line_width(2); c.move_to(240, 902); c.line_to(W - 240, 902); c.stroke()

def kpi(c, x, y, label, value, delta, a):
    if a <= 0: return
    c.save(); c.translate(0, 30 * (1 - a))
    rrect(c, x, y, 360, 118, 18); c.set_source_rgba(0.08, 0.12, 0.2, 0.86 * a); c.fill()
    rrect(c, x, y, 360, 118, 18); c.set_source_rgba(*CYAN, 0.25 * a); c.set_line_width(1.5); c.stroke()
    plain(c, label, x + 26, y + 38, 15, MUTE, face="Nimbus Sans", bold=True, track=4, alpha=a)
    plain(c, value, x + 26, y + 92, 46, CREAM, face="Nimbus Sans", bold=True, alpha=a)
    plain(c, delta, x + 334, y + 92, 22, AMBER, face="Nimbus Sans", bold=True, align="right", alpha=a)
    c.restore()

def draw_text(c, t):
    x0 = 120
    if t < 6.8:
        reveal(c, "Your business", x0, 430, 92, t, 1.0, CREAM, face="Nimbus Sans", align="left", t_out=6.2, stagger=0.02, track=-2)
        reveal(c, "never sleeps.", x0, 528, 92, t, 1.12, CREAM, face="Nimbus Sans", align="left", t_out=6.25, stagger=0.02, track=-2)
        a = prog(t, 1.8, 2.3) * (1 - prog(t, 6.0, 6.4))
        n = int(1_284_331 + max(0, t - 1.8) * 48_211 + 900 * math.sin(t * 7))
        plain(c, "ORDERS TODAY", x0 + 4, 660, 16, MUTE, face="Nimbus Sans", bold=True, track=5, alpha=a)
        plain(c, f"{n:,}", x0, 730, 64, AMBER, face="Cascadia Mono", alpha=a)
        plain(c, "LIVE ACROSS 140 COUNTRIES", x0 + 26, 790, 16, MUTE, face="Nimbus Sans", bold=True, track=5, alpha=a)
        c.set_source_rgba(*AMBER, a * (0.5 + 0.5 * math.sin(t * 6) ** 2)); c.arc(x0 + 10, 784, 6, 0, 6.3); c.fill()
    if 7.2 < t < 12.6:
        reveal(c, "See it all at once.", W / 2, 120, 64, t, 7.4, CREAM, face="Nimbus Sans", t_out=9.0, stagger=0.015)
        reveal(c, "Every region. Every second.", W / 2, 120, 64, t, 9.35, CREAM, face="Nimbus Sans", t_out=12.1, stagger=0.015)
        for i, (lab, val, dl) in enumerate((("REVENUE", "$4.8M", "+18%"), ("P95 LATENCY", "42 ms", "−9%"), ("UPTIME", "99.99%", "30 d"))):
            a = eo_cubic(prog(t, 9.6 + i * 0.15, 10.1 + i * 0.15)) * (1 - prog(t, 11.9, 12.2))
            kpi(c, W / 2 - 570 + i * 390, 910, lab, val, dl, a)
    if 12.6 < t < 14.9:
        reveal(c, "One clear picture.", W / 2, 200, 76, t, 12.75, CREAM, face="Nimbus Sans", t_out=14.4, stagger=0.015)
        a = prog(t, 13.4, 13.8) * (1 - prog(t, 14.3, 14.6))
        for b in (2, 7, 12):
            x = 300 + b * (W - 600) / (NB - 1)
            plain(c, ("AMERICAS", "EMEA", "APAC")[(b - 2) // 5], x, 950, 15, MUTE, face="Nimbus Sans", bold=True, track=5, align="center", alpha=a)
    if t > 15.4:
        endcard_line(c, "See the whole picture.", 760, 46, CREAM, t, 15.6, face="Nimbus Sans", bold=False)
        a = prog(t, 16.2, 16.7)
        plain(c, "REAL-TIME ANALYTICS FOR EVERY TEAM", W / 2, 830, 16, MUTE, face="Nimbus Sans", bold=True, track=6, align="center", alpha=a)

def render_frame(n):
    t = n / FPS
    s, c = new_ctx(); background(c, t); arcs(c, t); img = arr(s)
    x, y, b, heat = dots(t)
    wc = splat(x, y, b * (1 - heat) * 300); wa = splat(x, y, b * heat * 420)
    img = img + wc[..., None] * np.array(CYAN[::-1], np.float32) + wa[..., None] * np.array(AMBER[::-1], np.float32)
    img = bloom(img, threshold=120, amount=0.8, radii=(3, 12))
    s2, c2 = new_ctx(); draw_text(c2, t); img = overlay(img, s2)
    return finish(img, n, grain_amt=2.4, vignette=0.3).tobytes()

def make_audio(path):
    m = sfx.Mix(DUR); r = np.random.default_rng(5); B = 60 / 100
    y, u = sfx.sweep(1.2, 100, 6000, 1.5); m.add(y * u, 0.0, 0.25)
    for k in range(50): m.add(sfx.tock(r.uniform(3000, 6000), 0.02), r.uniform(0, 1.4) ** 1.5, 0.05, r.uniform(-1, 1))
    m.add(sfx.thud(0.4), 1.0, 0.4)
    chords = [(45, 52, 57, 60, 64), (41, 48, 53, 57, 60), (43, 50, 55, 59, 62), (40, 47, 52, 55, 59)]
    for k, b in enumerate(np.arange(1.0, 15.0, 4 * B)):
        for n_ in chords[k % 4]: m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 2.8), 2200), b, 0.04, rev=0.5)
        m.add(sfx.bass(sfx.note(chords[k % 4][0] - 12), 2.0, 300), b, 0.3)
    for k, b in enumerate(np.arange(1.0, 14.6, B / 2)):
        m.add(sfx.hat(0.03), b, 0.05 if k % 2 else 0.03, 0.4)
        if k % 2 == 0: m.add(sfx.lp(sfx.kick(0.35, 110, 45), 1500), b, 0.35 if k % 4 == 0 else 0.12)
        if k % 8 == 4: m.add(sfx.clap(), b, 0.1, rev=0.3)
    for i, (a, b) in enumerate(ROUTES):
        for rep in range(3):
            t0 = 1.6 + i * 0.31 + rep * 5.0
            if (t0 < 6.1 or 8.6 < t0 < 11.0) and t0 < 12.3:
                m.add(sfx.glide(900, 1500, 0.25), t0, 0.015, r.uniform(-0.6, 0.6))
                m.add(sfx.bell(sfx.note(int(r.choice([81, 84, 88, 91]))), 0.8), t0 + 1.3, 0.03, r.uniform(-0.6, 0.6), rev=0.5)
    m.add(sfx.whoosh(1.8, 150, 5000), 6.6, 0.25)
    for i in range(3): m.add(sfx.tock(2000, 0.04), 9.6 + i * 0.15, 0.2)
    m.add(sfx.whoosh(1.2, 300, 3000), 12.4, 0.2)
    for k in range(NB): m.add(sfx.marimba(sfx.note([69, 72, 76, 79, 81][k % 5] + 12 * (k // 5 % 2)), 0.4), 12.5 + k * 0.05, 0.05, (k / NB - 0.5))
    m.add(sfx.whoosh(1.0, 200, 6000), 14.6, 0.2)
    for n_ in (45, 52, 57, 61, 64, 69): m.add(sfx.lp(sfx.rhodes(sfx.note(n_), 3.4), 2500), 15.3, 0.05, rev=0.6)
    m.add(sfx.bell(sfx.note(81), 3.0), 15.3, 0.1, rev=0.7)
    m.master(path, rt=2.0, wet=0.3, drive=1.3)

if __name__ == "__main__":
    main(render_frame, DUR, FPS, "26_atlas", make_audio)
