#!/usr/bin/env python3
"""
"Napoleon marched into Russia with 422,000 men. 10,000 came back." — de veldtocht naar Rusland (1812).
Alleen de kaart: gebieden, een legerband die steeds dunner wordt (zoals Minards beroemde kaart), pijlen,
gevechten, branden, sneeuw en tellers.

  python3 shorts/napoleon.py --stills
  python3 shorts/napoleon.py
"""
import math
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
import oorlog as O  # noqa: E402
from aarde import KL, cl, ell, hexc, lijn, mix, om, rr, sm, tekst, terug  # noqa: E402,F401

W, H, FPS = 1080, 1920, 30
PI = math.pi
MAP = Path(__file__).parent / 'napoleon'
STILLS = Path('/tmp/claude-0/s/283160760803/na')

BLAUW = hexc('#2f4c96')
BLAUW_D = hexc('#1e3166')
BLAUW_GEB = hexc('#4f7fd6')
GROEN = hexc('#4f7a3a')
GROEN_D = hexc('#2c4a20')
ZWART = hexc('#2b2522')
RIVIER = hexc('#6f9fb0')
IJS = hexc('#5f8fc8')

K = O.Kaart('europa', 52)
EUR = K.ring_bij(10, 50)
RINGEN = {r for r in (EUR, K.ring_bij(11.8, 55.4), K.ring_bij(9.1, 42.1)) if r is not None}
MEREN = K.extra.get('meren', [])

# Napoleons Europa (Frankrijk + bondgenoten), ruw 1812
FR_P = [(-1.8, 43.4), (-5.5, 48.3), (-5, 50.5), (2.5, 51.5), (4, 53.5), (8, 55), (8, 58), (11.5, 57.3), (12.75, 56.1),
        (12.75, 55.2), (14, 54.6), (21.0, 55.95), (22.5, 55.1), (23.9, 54.9), (23.8, 53.7), (23.6, 52.1),
        (24.0, 50.5), (26.2, 48.3), (26.2, 47.8), (25.5, 45.4), (22.5, 44.6), (19.0, 44.9), (18.7, 42.4),
        (18.5, 40), (8, 40), (3.2, 42.4)]
# Russisch Rijk (met Finland), ruw 1812
RU_P = [(21.0, 55.95), (19.5, 60), (23.8, 65.8), (25.0, 68.6), (28, 71), (70, 71), (70, 38), (45, 40), (28.2, 45.5),
        (26.2, 48.3), (24.0, 50.5), (23.6, 52.1), (23.8, 53.7), (23.9, 54.9), (22.5, 55.1)]

NEMAN = [(21.3, 55.3), (22.2, 55.08), (23.0, 55.02), (23.9, 54.9), (24.05, 54.4), (23.97, 54.0), (23.83, 53.68),
         (24.8, 53.5), (25.6, 53.4), (26.7, 53.48), (27.3, 53.6)]
BEREZINA = [(28.1, 54.95), (28.35, 54.5), (28.5, 54.23), (28.7, 53.8), (29.2, 53.15), (29.9, 52.6), (30.2, 52.25)]

# legerroutes: (lon, lat, manschappen)
HEEN = [(22.9, 54.85, 422000), (23.9, 54.9, 422000), (25.28, 54.69, 400000), (27.7, 55.15, 300000),
        (30.2, 55.19, 175000), (32.05, 54.78, 145000), (34.3, 55.21, 130000), (35.82, 55.52, 130000),
        (35.95, 55.52, 100000), (36.4, 55.6, 100000), (37.62, 55.75, 100000)]
TERUG = [(37.62, 55.75, 100000), (36.9, 55.3, 98000), (36.03, 55.01, 96000), (34.3, 54.85, 80000),
         (32.05, 54.42, 55000), (30.4, 54.15, 40000), (28.62, 54.45, 40000), (28.12, 54.45, 28000),
         (26.85, 53.95, 20000), (25.28, 54.35, 14000), (23.9, 54.6, 10000), (22.9, 54.55, 10000)]

Z_EU = (13.0, 50.0, 30)
Z_GATHER = (20.5, 54.0, 105)
Z_ROUTE = (30.6, 55.0, 95)
Z_ALL = (30.9, 54.9, 88)
Z_BER = (28.45, 54.45, 520)


# ------------------------------------------------------------------ routes
class Route:
    def __init__(self, pts, stap=24):
        P = np.array(pts, float)
        Q = np.vstack([P[0], P, P[-1]])
        uit = []
        for i in range(1, len(Q) - 2):
            for s in np.linspace(0, 1, stap, endpoint=False):
                p0, p1, p2, p3 = Q[i - 1, :2], Q[i, :2], Q[i + 1, :2], Q[i + 2, :2]
                q = 0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s
                           + (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3)
                uit.append((q[0], q[1], mix(Q[i, 2], Q[i + 1, 2], s)))
        uit.append(tuple(P[-1]))
        self.v = np.array(uit)
        d = np.hypot(np.diff(self.v[:, 0]) * K.cf, np.diff(self.v[:, 1]))
        self.cum = np.concatenate([[0], np.cumsum(d)])
        self.L = self.cum[-1]
        self.stap = stap

    def f(self, i):
        """Fractie bij routepunt i."""
        return self.cum[min(i * self.stap, len(self.cum) - 1)] / self.L

    def tot(self, f):
        """Punten tot fractie f, met geïnterpoleerd eindpunt."""
        L = self.L * cl(f)
        n = int(np.searchsorted(self.cum, L))
        if n <= 0:
            return self.v[:1].copy()
        if n >= len(self.v):
            return self.v.copy()
        a, b = self.v[n - 1], self.v[n]
        t = (L - self.cum[n - 1]) / max(self.cum[n] - self.cum[n - 1], 1e-9)
        return np.vstack([self.v[:n], a + (b - a) * t])

    def leger(self, f):
        return float(self.tot(f)[-1, 2])


R_HEEN = Route(HEEN)
R_TERUG = Route(TERUG)


def band(c, z, route, f, kl, wmax=0.75):
    """Legerband (breedte = aantal manschappen) tot fractie f. Geeft kop (x, y) en aantal terug."""
    v = route.tot(f)
    xs, ys = K.p(z, v[:, 0], v[:, 1])
    if len(v) < 2:
        return (xs[0], ys[0]), v[-1, 2]
    w = np.maximum(v[:, 2] / 422000 * wmax * z[2], 4.0)
    P = np.stack([xs, ys], 1)
    d = np.gradient(P, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    lk = P + n * w[:, None] / 2
    rk = P - n * w[:, None] / 2
    c.new_path()
    c.move_to(*lk[0])
    for q in lk[1:]:
        c.line_to(*q)
    kop = P[-1]
    c.arc(kop[0], kop[1], w[-1] / 2, math.atan2(n[-1, 1], n[-1, 0]), math.atan2(n[-1, 1], n[-1, 0]) + PI)
    for q in rk[::-1]:
        c.line_to(*q)
    c.close_path()
    c.set_source_rgba(0.15, 0.1, 0.05, 0.25)
    c.save()
    c.translate(5, 7)
    c.fill_preserve()
    c.restore()
    c.new_path()
    c.move_to(*lk[0])
    for q in lk[1:]:
        c.line_to(*q)
    c.arc(kop[0], kop[1], w[-1] / 2, math.atan2(n[-1, 1], n[-1, 0]), math.atan2(n[-1, 1], n[-1, 0]) + PI)
    for q in rk[::-1]:
        c.line_to(*q)
    c.close_path()
    om(c, kl, 4)
    return (kop[0], kop[1]), v[-1, 2]


# ------------------------------------------------------------------ kaart
def lijnpad(c, z, pts):
    c.move_to(*K.p(z, *pts[0]))
    for q in pts[1:]:
        c.line_to(*K.p(z, *q))


def kaart(c, z, u, fr=1.0, ru=1.0, fr_cirkel=None, ru_cirkel=None, rivier_gloed=None):
    K.teken(c, z, u)
    if fr > 0:
        K.gebied(c, z, RINGEN, BLAUW_GEB, 0.5 * fr, FR_P, cirkel=fr_cirkel)
    if ru > 0:
        K.gebied(c, z, RINGEN, GROEN, 0.42 * ru, RU_P, cirkel=ru_cirkel)
    for r in MEREN:                                                   # meren
        x0, y1 = K.p(z, r[:, 0].min(), r[:, 1].min())
        x1, y0 = K.p(z, r[:, 0].max(), r[:, 1].max())
        if x1 < -50 or x0 > W + 50 or y1 < -50 or y0 > H + 50:
            continue
        c.new_path()
        K._ring(c, z, r)
        c.set_source_rgba(*O.ZEE1)
        c.fill_preserve()
        c.set_source_rgba(*A.OM)
        c.set_line_width(2.5)
        c.stroke()
    bw = max(3.0, z[2] / 28)
    for naam_, pts in (('neman', NEMAN), ('berezina', BEREZINA)):
        gl = (rivier_gloed or {}).get(naam_, 0.0)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        if gl > 0:
            lijnpad(c, z, pts)
            c.set_source_rgba(1, 0.97, 0.8, 0.6 * gl)
            c.set_line_width(bw * 4)
            c.stroke()
        lijnpad(c, z, pts)
        c.set_source_rgba(*RIVIER)
        c.set_line_width(bw)
        c.stroke()


def stad(c, z, lon, lat, s, t, dx=0, dy=-44, size=32):
    if t < 0:
        return
    x, y = K.p(z, lon, lat)
    sc = terug(t / 0.3)
    ell(c, x, y, 11 * sc, 11 * sc)
    om(c, KL['papier'], 4)
    O.naam(c, s, x + dx, y + dy, t, size, A.OM, sp=0.1)


def datum(c, s, t, y=455):
    if t < 0:
        return
    sc = terug(t / 0.3)
    c.save()
    c.translate(540, y)
    c.scale(sc, sc)
    c.select_font_face(A.TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(36)
    bw = c.text_extents(s).x_advance + 70
    rr(c, -bw / 2, -32, bw, 64, 32)
    om(c, A.OM, 0.1)
    tekst(c, s, 0, 0, 36, KL['papier'])
    c.restore()


def label(c, s, x, y, t, kl=None):
    """Klein bordje dat oppopt (NO FOOD, HEAT ...)."""
    if t < 0:
        return
    sc = terug(t / 0.3)
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    c.rotate(-0.04)
    c.select_font_face(A.TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(46)
    bw = c.text_extents(s).x_advance + 60
    rr(c, -bw / 2 + 6, -40 + 8, bw, 80, 18)
    c.set_source_rgba(0.15, 0.1, 0.05, 0.35)
    c.fill()
    rr(c, -bw / 2, -40, bw, 80, 18)
    om(c, KL['papier'], 6)
    tekst(c, s, 0, 2, 46, kl or KL['rood'])
    c.restore()


def leger(c, n, t, kl=None):
    O.teller(c, 540, 1680, "NAPOLEON'S ARMY", O.getal(n), t, kl or BLAUW_D)


def vlam(c, x, y, s, u, seed=0):
    if s <= 0:
        return
    fl = math.sin(u * 13 + seed * 2.1) * 0.08 + math.sin(u * 7.3 + seed) * 0.06
    c.save()
    c.translate(x, y)
    c.scale(s * (1 - fl * 0.5), s * (1 + fl))
    g = cairo.RadialGradient(0, -20, 5, 0, -20, 90)
    g.add_color_stop_rgba(0, 1, 0.6, 0.2, 0.45)
    g.add_color_stop_rgba(1, 1, 0.5, 0.1, 0)
    c.set_source(g)
    c.arc(0, -20, 90, 0, 2 * PI)
    c.fill()
    for k, (kl, sch) in enumerate(((hexc('#d9452b'), 1.0), (hexc('#f08a2c'), 0.72), (hexc('#f7d25a'), 0.42))):
        c.save()
        c.scale(sch, sch)
        c.move_to(0, -66)
        c.curve_to(28, -30, 32, -6, 0, 0)
        c.curve_to(-32, -6, -28, -30, 0, -66)
        c.close_path()
        if k == 0:
            om(c, kl, 4 / sch)
        else:
            c.set_source_rgba(*kl)
            c.fill()
        c.restore()
    c.restore()


def sneeuw(c, u, a, n=160):
    if a <= 0:
        return
    rng = np.random.default_rng(4)
    for k in range(n):
        sp = rng.uniform(110, 260)
        x = (rng.uniform(0, W) + math.sin(u * 1.3 + k) * 40 - u * 60) % W
        y = (rng.uniform(0, H) + u * sp) % H
        r = rng.uniform(3, 8)
        c.arc(x, y, r, 0, 2 * PI)
        c.set_source_rgba(1, 1, 1, 0.85 * a)
        c.fill()


def vorst(c, a):
    if a <= 0:
        return
    c.set_source_rgba(0.88, 0.93, 1.0, 0.3 * a)
    c.paint()
    g = cairo.RadialGradient(W / 2, H / 2, 350, W / 2, H / 2, 1150)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(1, 0.95, 0.98, 1, 0.55 * a)
    c.set_source(g)
    c.paint()


def rus_pijl(c, z, pts, f, w=24):
    O.pijl(c, [K.p(z, *q) for q in pts], f, GROEN, w)


def gloed(c, x, y, r, a, kl=(1, 0.45, 0.1)):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *kl, a)
    g.add_color_stop_rgba(1, *kl, 0)
    c.set_source(g)
    c.arc(x, y, r, 0, 2 * PI)
    c.fill()


DORPEN = [(26.5, 54.9), (27.9, 55.25), (29.2, 55.25), (30.2, 55.19), (31.2, 55.05), (32.05, 54.78), (33.2, 55.05),
          (34.3, 55.21)]


PETERSBURG = (30.32, 59.94)
LONDEN = (-0.1, 51.5)
HANDEL = [(29.6, 59.95), (27, 60.0), (23.5, 59.6), (20.5, 58.3), (18.8, 56.5), (15.5, 55.4), (12.9, 55.9),
          (11.4, 57.4), (9.5, 58.2), (6.5, 57.3), (3.5, 54.5), (1.6, 52.4), (0.6, 51.5)]
SLEE = [(26.4, 54.48), (25.28, 54.69), (21.0, 52.23), (17.0, 51.1), (13.74, 51.05), (8.7, 50.1), (2.35, 48.85)]
GB = K.ring_bij(-1.5, 52.5)


def _graven(route, n, seed):
    """Kruisjes langs de route, vaker waar het leger het hardst krimpt."""
    v = route.v
    verlies = np.maximum(v[:-1, 2] - v[1:, 2], 0) + 60
    p = verlies / verlies.sum()
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(p), n, p=p)
    uit = []
    for i in idx:
        f = route.cum[i] / route.L
        kant = rng.choice([-1, 1]) * rng.uniform(0.45, 0.85) * max(v[i, 2] / 422000, 0.35)
        uit.append((v[i, 0] + rng.uniform(-0.2, 0.2), v[i, 1] + kant, f))
    return uit


GRAVEN_HEEN = _graven(R_HEEN, 55, 1)
GRAVEN_TERUG = _graven(R_TERUG, 45, 2)


def graven(c, z, lijst, f, a=1.0):
    s = min(1.0, z[2] / 110) * 0.9 + 0.3
    for (lon, lat, r) in lijst:
        if f < r:
            continue
        sc = terug((f - r) / 0.025) * s
        x, y = K.p(z, lon, lat)
        if not (-20 < x < W + 20 and -20 < y < H + 20):
            continue
        c.save()
        c.translate(x, y)
        c.scale(sc, sc)
        for breed, kl in ((9, (0.98, 0.95, 0.85, 0.9 * a)), (4.5, (0.22, 0.15, 0.1, a))):
            c.set_source_rgba(*kl)
            c.set_line_width(breed)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.move_to(0, -11)
            c.line_to(0, 11)
            c.move_to(-7, -4)
            c.line_to(7, -4)
            c.stroke()
        c.restore()


def meter(c, frac, t, kop='FOOD', y=1430):
    if t < 0:
        return
    sc = terug(t / 0.3)
    c.save()
    c.translate(540, y)
    c.scale(sc, sc)
    bw = 600
    rr(c, -bw / 2, -46, bw, 92, 26)
    om(c, KL['papier'], 6)
    tekst(c, kop, -bw / 2 + 80, 0, 30, A.OM)
    x0, w = -bw / 2 + 150, bw - 180
    rr(c, x0, -18, w, 36, 18)
    om(c, hexc('#d8c8a0'), 4)
    if frac > 0.01:
        kl = (mix(0.75, 0.35, frac), mix(0.25, 0.6, frac), mix(0.2, 0.25, frac))
        rr(c, x0 + 4, -14, (w - 8) * frac, 28, 14)
        c.set_source_rgb(*kl)
        c.fill()
    else:
        tekst(c, 'EMPTY', x0 + w / 2, 0, 30, KL['rood'])
    c.restore()


def langs(pts, f):
    pts = np.array(pts, float)
    d = np.hypot(*np.diff(pts, axis=0).T)
    cs = np.concatenate([[0], np.cumsum(d)])
    L = (f % 1.0) * cs[-1]
    i = int(min(np.searchsorted(cs, L), len(pts) - 1))
    i = max(i, 1)
    a, b = pts[i - 1], pts[i]
    t = (L - cs[i - 1]) / max(cs[i] - cs[i - 1], 1e-9)
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, math.atan2(b[1] - a[1], b[0] - a[0])


def stippel(c, pts, f, kl, w=6):
    pts = np.array(pts, float)
    d = np.hypot(*np.diff(pts, axis=0).T)
    cs = np.concatenate([[0], np.cumsum(d)])
    L = cl(f) * cs[-1]
    c.set_dash([14, 12])
    c.set_line_width(w)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(*pts[0])
    for i in range(1, len(pts)):
        if cs[i] <= L:
            c.line_to(*pts[i])
        else:
            t = (L - cs[i - 1]) / max(cs[i] - cs[i - 1], 1e-9)
            c.line_to(*(pts[i - 1] + (pts[i] - pts[i - 1]) * t))
            break
    c.set_source_rgba(*kl)
    c.stroke()
    c.set_dash([])


def brief(c, x, y, s, a=1.0, hoek=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.scale(s, s)
    c.push_group()
    rr(c, -26, -18, 52, 36, 4)
    om(c, hexc('#f4efe2'), 3.5)
    c.move_to(-24, -16)
    c.line_to(0, 3)
    c.line_to(24, -16)
    c.set_source_rgba(*A.OM)
    c.set_line_width(3)
    c.stroke()
    ell(c, 0, 4, 6, 6)
    c.set_source_rgba(*KL['rood'])
    c.fill()
    c.pop_group_to_source()
    c.paint_with_alpha(a)
    c.restore()


def slee(c, x, y, s, u, hoek=0.0):
    c.save()
    c.translate(x, y + math.sin(u * 14) * 2)
    c.scale(s, s)
    lijn(c, (-40, 20), (36, 20), 6, A.OM)
    c.move_to(36, 20)
    c.curve_to(50, 20, 52, 6, 44, 2)
    c.set_line_width(6)
    c.stroke()
    c.move_to(-34, 14)
    c.line_to(-38, -14)
    c.line_to(20, -14)
    c.line_to(28, 14)
    c.close_path()
    om(c, hexc('#7a2a22'), 4)
    c.move_to(-26, -14)                                               # Napoleon: steek
    c.curve_to(-22, -40, 6, -40, 10, -14)
    c.close_path()
    om(c, hexc('#e9d3b3'), 4)
    c.move_to(-34, -34)
    c.curve_to(-20, -58, 4, -58, 18, -34)
    c.curve_to(4, -40, -20, -40, -34, -34)
    om(c, hexc('#1f1c1c'), 4)
    c.restore()


def koppen(c, z, pts, a, u):
    """Hoofdjes van de pontonniers in het ijswater."""
    for k, (lon, lat) in enumerate(pts):
        x, y = K.p(z, lon, lat)
        ell(c, x, y + math.sin(u * 3 + k) * 2, 9, 9)
        c.set_source_rgba(0.85, 0.65, 0.5, a)
        c.fill_preserve()
        c.set_source_rgba(*A.OM[:3], a)
        c.set_line_width(3)
        c.stroke()


def brug(c, z, lat, f, u, brand=0.0):
    x0, y0 = K.p(z, 28.18, lat)
    x1, y1 = K.p(z, mix(28.18, 28.56, f), lat)
    if f <= 0:
        return
    rr(c, x0, y0 - 11, x1 - x0, 22, 4)
    om(c, KL['hout'], 4)
    n = int((x1 - x0) / 18)
    for k in range(n):
        lijn(c, (x0 + 9 + k * 18, y0 - 11), (x0 + 9 + k * 18, y0 + 11), 3, KL['hout2'])
    if brand > 0:
        for k in range(5):
            vlam(c, mix(x0, x1, (k + 0.5) / 5), y0, 0.35 * brand, u, k)


# ------------------------------------------------------------------ shots
class Shots:
    def __init__(self, duren, ev):
        self.d = duren
        self.ev = ev

    def e(self, nr, woord, standaard):
        v = self.ev.get(str(nr), {}).get(woord)
        return float(v) if v is not None else standaard * self.d[nr - 1]

    def frame(self, nr, u):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(s)
        c.set_antialias(cairo.ANTIALIAS_GOOD)
        c.save()
        if nr > 1:
            A.camera(c, 1 + 0.05 * (1 - sm(u / 0.22)))
        getattr(self, f's{nr}')(c, u, self.d[nr - 1])
        c.restore()
        return s

    # 1 — "deze lijn is een leger"
    def s1(self, c, u, d):
        tw = self.e(1, 'width', 0.3)
        tk = self.e(1, 'watch', 0.72)
        z = O.zicht((30.9, 54.9, 92), (30.9, 54.9, 88), u / d)
        kaart(c, z, u, 1.0, 1.0)
        if u < tk:
            kop, n = band(c, z, R_HEEN, mix(0.0, R_HEEN.f(3), sm(u / 1.2)), BLAUW)
        else:
            v = (u - tk) / max(d - tk - 0.2, 0.6)
            kop, n = band(c, z, R_HEEN, mix(R_HEEN.f(3), 1.0, sm(v / 0.5)), BLAUW)
            if v > 0.5:
                kop, n = band(c, z, R_TERUG, sm((v - 0.5) / 0.5), ZWART)
            graven(c, z, GRAVEN_HEEN, mix(R_HEEN.f(3), 1.0, sm(v / 0.5)))
            graven(c, z, GRAVEN_TERUG, sm((v - 0.5) / 0.5))
        if tw - 0.1 < u < tk + 0.3:                                   # breedte-maatstreep
            a = cl((u - tw + 0.1) / 0.3) * cl((tk + 0.3 - u) / 0.3)
            x, y = K.p(z, 24.6, 54.8)
            h = 422000 / 422000 * 0.75 * z[2]
            c.set_source_rgba(*KL['rood'][:3], a)
            c.set_line_width(5)
            for yy in (y - h / 2 - 6, y + h / 2 + 6):
                c.move_to(x - 16, yy)
                c.line_to(x + 16, yy)
            c.move_to(x, y - h / 2 - 6)
            c.line_to(x, y - h / 2 - 50)
            c.stroke()
            c.save()
            c.push_group()
            label(c, '= 422,000 MEN', x + 120, y - h / 2 - 90, u - tw)
            c.pop_group_to_source()
            c.paint_with_alpha(a)
            c.restore()
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, u - 0.2, KL['rood'] if n < 20000 else None)
        if u < tk:
            A.titel(c, 'THIS LINE IS AN ARMY', u - 0.05, y=300, size=82)
        else:
            A.titel(c, 'WATCH IT', u - tk, y=300, size=100)

    # 2 — Europa, maar Rusland handelt met Groot-Brittannië
    def s2(self, c, u, d):
        tr = self.e(2, 'russia', 0.55)
        tb = self.e(2, 'britain', 0.9)
        z = O.zicht((6, 48.5, 26), (14, 53, 28), u / d)
        r = sm(u / (tr * 0.9)) * z[2] * 32
        kaart(c, z, u, 1.0, 1.0 if u > tr else 0.0, fr_cirkel=(2.35, 48.85, r),
              ru_cirkel=(37.6, 55.75, sm((u - tr) / 0.6) * z[2] * 45))
        if u > tb - 0.2 and GB is not None:
            K.gebied(c, z, {GB}, KL['rood'], 0.55 * sm((u - tb + 0.2) / 0.3))
        O.vlag(c, *K.p(z, 2.35, 48.85), u - 0.2, 'frankrijk', 0.6, u)
        O.vlag(c, *K.p(z, 37.6, 55.75), u - tr, 'rusland', 0.6, u)
        O.naam(c, 'BRITAIN', *K.p(z, -2.5, 53.6), u - tb, 34, KL['rood'])
        O.naam(c, 'RUSSIA', *K.p(z, 32, 61.5), u - tr, 56, GROEN_D)
        if u > tr:
            pts = [K.p(z, *q) for q in HANDEL]
            stippel(c, pts, sm((u - tr) / 1.2), (0.3, 0.2, 0.1, 0.7), 5)
            for k in range(4):
                if u - tr - 0.4 - k * 0.25 < 0:
                    continue
                x, y, hk = langs(pts, u * 0.12 + k / 4)
                O.scheepje(c, x, y, hk, 1.0, KL['rood'], u * 6 + k)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, '1812' if u < tb else 'TRADING WITH THE ENEMY', u - 0.05 if u < tb else u - tb, y=300,
                size=110 if u < tb else 76)

    # 3 — het grootste leger ooit, uit 20 landen
    def s3(self, c, u, d):
        tt = self.e(3, 'twenty', 0.5)
        tv = self.e(3, 'four', 0.72)
        z = O.zicht((16, 52.5, 62), Z_GATHER, u / d)
        kaart(c, z, u, 1.0, 1.0)
        volken = [('FRENCH', (4, 49), hexc('#2f4c96')), ('GERMANS', (11, 51.5), hexc('#e0b030')),
                  ('POLES', (19.5, 52.3), hexc('#d24a3a')), ('ITALIANS', (11, 45.5), hexc('#3f8f4a')),
                  ('AUSTRIANS', (16.4, 48.2), hexc('#f2f0e6')), ('DUTCH', (5, 52.2), hexc('#e87d2a'))]
        rng = np.random.default_rng(9)
        N = 132
        aankomst = 0
        for k in range(N):
            nm, (bx, by), kl = volken[k % len(volken)]
            ts = k / N * min(tv, d * 0.7)
            if u < ts:
                continue
            f = sm((u - ts) / 1.6)
            ox, oy = rng.uniform(-0.9, 0.2), rng.uniform(-0.5, 0.5)
            lon = mix(bx + rng.uniform(-1, 1), 23.1 + ox, f)
            lat = mix(by + rng.uniform(-0.6, 0.6), 54.7 + oy, f)
            x, y = K.p(z, lon, lat)
            ell(c, x, y, 9, 9)
            om(c, kl, 3)
            aankomst += f
        for i, (nm, (bx, by), kl) in enumerate(volken):
            t = u - tt + 0.6 - i * 0.12
            if t > 0 and u < tv + 0.6:
                x, y = K.p(z, bx, by + 0.9)
                O.naam(c, nm, x, y, t, 28, A.OM, sp=0.1)
        stad(c, z, 23.9, 54.9, 'KOVNO', u - 0.4, dx=60, dy=-40)
        A.afwerking(c, 0.12, 0.45)
        n = 422000 * cl(aankomst / N * 1.08) if u < tv else 422000
        leger(c, n, u - 0.1)
        datum(c, 'JUNE 1812', u - 0.2)
        A.titel(c, 'THE BIGGEST ARMY IN EUROPE' if u < tt else 'FROM 20+ NATIONS', u - 0.05 if u < tt else u - tt,
                y=300, size=72)

    # 4 — over de Neman; plan: kort; eten voor 3 weken
    def s4(self, c, u, d):
        tc = self.e(4, 'crossed', 0.15)
        tp = self.e(4, 'plan', 0.4)
        tf = self.e(4, 'food', 0.8)
        z = O.zicht((23.6, 54.85, 210), (25.6, 54.9, 125), u / d)
        kaart(c, z, u, 1.0, 1.0, rivier_gloed={'neman': 0.5 + 0.5 * math.sin(u * 5)})
        f = mix(0.004, R_HEEN.f(2), sm((u - tc) / max(d - tc - 0.2, 0.5)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        O.vlag(c, kop[0], kop[1], u - tc, 'frankrijk', 0.5, u)
        stad(c, z, 23.9, 54.9, 'KOVNO', 0.5, dx=-40, dy=-70)
        stad(c, z, 25.28, 54.69, 'VILNA', u - d * 0.7, dx=0, dy=60)
        O.naam(c, 'NEMAN', *K.p(z, 23.75, 54.15), u - 0.2, 34, hexc('#3f6f80'), hoek=1.35)
        A.afwerking(c, 0.12, 0.45)
        meter(c, 1.0, u - tf, 'FOOD')
        leger(c, n, 1)
        datum(c, 'JUNE 24, 1812', u - 0.1)
        t_ = 'INTO RUSSIA' if u < tp else ('THE PLAN: A SHORT WAR' if u < tf else 'FOOD FOR 3 WEEKS')
        A.titel(c, t_, u - 0.05 if u < tp else (u - tp if u < tf else u - tf), y=300, size=80)

    # 5 — de Russen vechten niet, ze trekken terug en branden alles plat
    def s5(self, c, u, d):
        tr = self.e(5, 'retreating', 0.45)
        tb = self.e(5, 'burned', 0.65)
        z = O.zicht((25.6, 54.9, 125), Z_ROUTE, u / 1.6)
        kaart(c, z, u, 1.0, 1.0)
        rus_pijl(c, z, [(26.6, 54.3), (28.5, 54.55), (31, 54.5), (34.5, 54.9)], sm((u - tr + 0.2) / 1.6))
        for k, (lon, lat) in enumerate(DORPEN):
            x, y = K.p(z, lon, lat - 0.12)
            vlam(c, x, y, 0.5 * terug((u - tb - k * 0.1) / 0.35) if u > tb + k * 0.1 else 0, u, k)
        f = mix(R_HEEN.f(2), R_HEEN.f(3), sm(u / d))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        graven(c, z, GRAVEN_HEEN, f)
        O.vlag(c, kop[0], kop[1], 1, 'frankrijk', 0.45, u)
        stad(c, z, 25.28, 54.69, 'VILNA', 1, dx=0, dy=62)
        A.afwerking(c, 0.12, 0.45)
        meter(c, mix(1.0, 0.45, sm(u / d)), 1, 'FOOD')
        leger(c, n, 1)
        A.titel(c, 'NO BATTLE' if u < tb else 'THEY BURNED EVERYTHING', u - 0.05 if u < tb else u - tb, y=300)

    # 6 — eten op, paarden dood, tyfus
    def s6(self, c, u, d):
        th = self.e(6, 'horses', 0.35)
        tt = self.e(6, 'typhus', 0.7)
        z = O.zicht(Z_ROUTE, (30.0, 55.0, 105), u / d)
        kaart(c, z, u, 1.0, 1.0)
        for k, (lon, lat) in enumerate(DORPEN):
            x, y = K.p(z, lon, lat - 0.12)
            vlam(c, x, y, 0.4, u, k)
        f = mix(R_HEEN.f(3), R_HEEN.f(4), sm(u / d))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        graven(c, z, GRAVEN_HEEN, f + (0.05 if u > tt else 0))
        O.vlag(c, kop[0], kop[1], 1, 'frankrijk', 0.45, u)
        stad(c, z, 30.2, 55.19, 'VITEBSK', u - d * 0.6, dx=0, dy=-64)
        A.afwerking(c, 0.12, 0.45)
        label(c, '10,000 HORSES DEAD', 540, 1190, u - th)
        label(c, 'TYPHUS', 540, 1290, u - tt)
        meter(c, mix(0.45, 0.0, sm(u / max(th, 0.6))), 1, 'FOOD')
        leger(c, n, 1)
        A.titel(c, 'THE FOOD RAN OUT', u - 0.05, y=300)

    # 7 — de helft is al weg
    def s7(self, c, u, d):
        th = self.e(7, 'half', 0.55)
        z = O.zicht((30.0, 55.0, 105), (31.5, 55.0, 105), u / d)
        kaart(c, z, u, 1.0, 1.0)
        f = mix(R_HEEN.f(4), R_HEEN.f(5), sm(u / (d * 0.9)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        graven(c, z, GRAVEN_HEEN, f + 0.05)
        O.vlag(c, kop[0], kop[1], 1, 'frankrijk', 0.45, u)
        stad(c, z, 32.05, 54.78, 'SMOLENSK', u - d * 0.6, dx=30, dy=66)
        A.afwerking(c, 0.12, 0.45)
        x, y = 540, 1220
        if u > th:
            label(c, '- 277,000', x, y, u - th)
        leger(c, n, 1, KL['rood'] if u > th else None)
        A.titel(c, 'NO BIG BATTLE YET' if u < th else 'MORE THAN HALF: GONE', u - 0.05 if u < th else u - th,
                y=300, size=80)

    # 8 — Borodino
    def s8(self, c, u, d):
        tf = self.e(8, 'fought', 0.25)
        tv = self.e(8, 'fell', 0.5)
        tw = self.e(8, 'won', 0.78)
        z = O.zicht((33.5, 55.1, 120), (35.9, 55.45, 230), u / (tf + 0.6))
        c.save()
        O.schud(c, u - tf, 20, 0.4)
        kaart(c, z, u, 1.0, 1.0)
        x, y = K.p(z, 36.25, 55.55)
        for k in range(5):
            rr(c, x - 60 + k * 26, y - 70 + (k % 2) * 30, 22, 44, 6)
            om(c, GROEN, 4)
        f = mix(R_HEEN.f(5), R_HEEN.f(7), sm(u / max(tf, 0.5)))
        if u > tv - 0.3:
            f = mix(R_HEEN.f(7), R_HEEN.f(8) + 0.004, sm((u - tv + 0.3) / 1.2))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        bx, by = K.p(z, 35.85, 55.53)
        O.slag(c, bx, by - 20, u - tf, 1.25)
        rng = np.random.default_rng(3)                               # kanonvuur
        for k in range(16):
            tk = tf + k * 0.18
            v = u - tk
            if 0 < v < 0.5:
                px, py = bx + rng.uniform(-170, 170), by + rng.uniform(-150, 150)
                ell(c, px, py, 18 + v * 60, 14 + v * 50)
                c.set_source_rgba(0.95, 0.92, 0.85, 0.7 * (1 - v / 0.5))
                c.fill()
        stad(c, z, 35.82, 55.52, 'BORODINO', u - 0.2, dx=0, dy=110, size=36)
        c.restore()
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1, KL['rood'] if u > tv + 0.4 else None)
        datum(c, 'SEPT 7, 1812', u - 0.1)
        if u < tv:
            A.titel(c, 'BORODINO', u - 0.05, y=300)
        elif u < tw:
            A.titel(c, '70,000 FELL IN ONE DAY', u - tv, y=300, size=76)
        else:
            A.titel(c, 'NAPOLEON WON. BARELY.', u - tw, y=300, size=76)

    # 9 — Moskou: leeg, en dan brandt het
    def s9(self, c, u, d):
        tm_ = self.e(9, 'moscow', 0.15)
        te = self.e(9, 'empty', 0.3)
        tb = self.e(9, 'burn', 0.55)
        tz = self.e(9, 'themselves', 0.9)
        z = O.zicht((36.4, 55.55, 230), (37.45, 55.7, 360), u / d)
        kaart(c, z, u, 1.0, 1.0)
        f = mix(R_HEEN.f(8), 1.0, sm(u / max(tm_ + 0.4, 0.6)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        mx, my = K.p(z, 37.62, 55.75)
        if u > tb - 0.1:
            v = u - tb + 0.1
            gloed(c, mx, my, 300 * sm(v / 1.2), 0.65)
            rng = np.random.default_rng(5)
            for k in range(22):
                a, r = rng.uniform(0, 2 * PI), rng.uniform(10, 170)
                vlam(c, mx + math.cos(a) * r, my + math.sin(a) * r * 0.7 + 20,
                     0.5 * terug((v - k * 0.06) / 0.35) if v > k * 0.06 else 0, u, k)
            rng = np.random.default_rng(6)                           # rook
            for k in range(10):
                t = (u * 0.35 + k / 10) % 1
                ell(c, mx + rng.uniform(-120, 120) + t * 80, my - 60 - t * 420, 40 + t * 70, 30 + t * 50)
                c.set_source_rgba(0.3, 0.27, 0.25, 0.35 * (1 - t) * cl(v / 0.8))
                c.fill()
        O.vlag(c, mx - 10, my - 10, u - tm_, 'frankrijk', 0.6, u)
        stad(c, z, 37.62, 55.75, 'MOSCOW', u - tm_, dx=-30, dy=80, size=40)
        A.afwerking(c, 0.12, 0.45)
        if u > tz:
            label(c, 'SET BY THE RUSSIANS?', 540, 1300, u - tz)
        leger(c, n, 1)
        datum(c, 'SEPT 14, 1812', u - 0.1)
        t_ = 'MOSCOW' if u < te else ('EMPTY' if u < tb else 'MOSCOW BURNS')
        A.titel(c, t_, u - 0.05 if u < te else (u - te if u < tb else u - tb), y=300)

    # 10 — brieven aan de tsaar, geen antwoord
    def s10(self, c, u, d):
        tt = self.e(10, 'tsar', 0.15)
        tn = self.e(10, 'never', 0.7)
        z = O.zicht((37.2, 55.8, 260), (34.2, 57.7, 95), u / 1.4)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        mx, my = K.p(z, 37.62, 55.75)
        px, py = K.p(z, *PETERSBURG)
        gloed(c, mx, my, 160, 0.35)
        for k in range(5):
            vlam(c, mx + (k - 2) * 26, my + 20, 0.3, u, k)
        stad(c, z, *PETERSBURG, 'ST. PETERSBURG', u - tt + 0.3, dx=0, dy=-80, size=34)
        O.vlag(c, px + 90, py + 30, u - tt + 0.2, 'rusland', 0.45, u)
        O.vlag(c, mx - 10, my - 10, 1, 'frankrijk', 0.45, u)
        for k in range(5):
            t0 = tt + k * 0.45
            v = (u - t0) / 1.1
            if 0 < v < 1.25:
                f = sm(cl(v))
                bx = mix(mx, px, f) + math.sin(f * PI) * 120
                by = mix(my, py, f) - math.sin(f * PI) * 40
                brief(c, bx, by, 1.7, cl((1.25 - v) / 0.25), math.sin(u * 4 + k) * 0.2)
        A.afwerking(c, 0.12, 0.45)
        if u > tn:
            sc = terug((u - tn) / 0.3) * 1.1
            c.save()
            c.translate(px + 40, py + 170)
            c.rotate(-0.15)
            c.scale(sc, sc)
            rr(c, -190, -50, 380, 100, 14)
            c.set_source_rgba(*KL['rood'][:3], 0.92)
            c.set_line_width(9)
            c.stroke()
            tekst(c, 'NO REPLY', 0, 0, 62, KL['rood'])
            c.restore()
        dag = int(mix(0, 30, sm(u / d)))
        m, dd = ('SEPT', 14 + dag) if 14 + dag <= 30 else ('OCT', 14 + dag - 30)
        datum(c, f'{m} {dd}, 1812', u - 0.05)
        A.titel(c, 'LETTERS TO THE TSAR', u - 0.05, y=300, size=80)

    # 11 — na vijf weken terug, over dezelfde kale weg
    def s11(self, c, u, d):
        tt = self.e(11, 'turned', 0.35)
        ts = self.e(11, 'same', 0.6)
        z = O.zicht((36.6, 55.4, 200), (34.0, 55.1, 120), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        graven(c, z, GRAVEN_HEEN, 1.0)
        if u > ts:                                                    # de kale weg licht op
            a = 0.5 + 0.5 * math.sin((u - ts) * 8)
            for k, (lon, lat) in enumerate(DORPEN):
                x, y = K.p(z, lon, lat - 0.12)
                ell(c, x, y, 22, 12)
                c.set_source_rgba(0.25, 0.22, 0.2, 0.75)
                c.fill()
            label(c, 'NOTHING LEFT TO EAT', 540, 1250, u - ts)
        f = mix(0.0, R_TERUG.f(3), sm((u - tt) / max(d - tt, 0.6)))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        pts = [(37.62, 55.75), (37.4, 55.32), (36.9, 55.15), (36.3, 55.05)]
        O.pijl(c, [K.p(z, *q) for q in pts], sm((u - tt) / 0.6) * (1 - sm((u - tt - 1.2) / 0.4)), ZWART, 22)
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1)
        datum(c, 'OCT 19, 1812', u - 0.05)
        A.titel(c, 'FIVE WEEKS LATER' if u < tt else 'RETREAT', u - 0.05 if u < tt else u - tt, y=300)

    # 12 — de kou
    def s12(self, c, u, d):
        tm = self.e(12, 'minus', 0.3)
        tf = self.e(12, 'froze', 0.65)
        z = O.zicht((34.0, 55.1, 120), (32.2, 54.8, 115), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        f = mix(R_TERUG.f(3), R_TERUG.f(5), sm(u / d))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        graven(c, z, GRAVEN_HEEN, 1.0)
        graven(c, z, GRAVEN_TERUG, f + (0.06 if u > tf else 0))
        stad(c, z, 32.05, 54.78, 'SMOLENSK', 1, dx=0, dy=-64)
        vorst(c, sm(u / 0.8))
        sneeuw(c, u, sm(u / 0.5), 220)
        A.afwerking(c, 0.05, 0.45)
        leger(c, n, 1)
        tv = mix(0, -30, sm((u - 0.1) / max(tm + 0.4, 0.6)))
        O.teller(c, 540, 1395, 'TEMPERATURE', ('0' if tv > -0.5 else f'{tv:.0f}') + ' °C', u, IJS, breed=520, size=70)
        datum(c, 'NOVEMBER 1812', u - 0.1)
        A.titel(c, 'WINTER' if u < tf else 'FROZEN IN THEIR SLEEP', u if u < tf else u - tf, y=300,
                size=110 if u < tf else 74)

    # 13 — Berezina: twee bruggen in het ijswater
    def s13(self, c, u, d):
        tt = self.e(13, 'trapped', 0.25)
        te = self.e(13, 'engineers', 0.4)
        z = O.zicht((30.2, 54.4, 140), Z_BER, u / 1.4)
        c.save()
        kaart(c, z, u, 1.0, 1.0, rivier_gloed={'berezina': 0.4 + 0.4 * math.sin(u * 5)})
        f = mix(R_TERUG.f(5), R_TERUG.f(6), sm(u / max(tt + 0.5, 0.8)))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        rus_pijl(c, z, [(28.5, 55.9), (28.42, 55.2), (28.4, 54.72)], sm((u - tt + 0.4) / 0.9), 26)
        rus_pijl(c, z, [(28.8, 53.0), (28.55, 53.7), (28.45, 54.2)], sm((u - tt + 0.3) / 0.9), 26)
        rus_pijl(c, z, [(30.4, 54.75), (29.6, 54.7), (29.05, 54.62)], sm((u - tt + 0.2) / 0.9), 26)
        for k, lat in enumerate((54.38, 54.52)):
            brug(c, z, lat, sm((u - te - 0.3 - k * 0.5) / 1.6), u)
        if u > te:
            koppen(c, z, [(28.22 + k * 0.045, 54.38 + (k % 2) * 0.14 + 0.03) for k in range(8)],
                   cl((u - te) / 0.3), u)
        O.naam(c, 'BEREZINA', *K.p(z, 28.25, 54.05), u - 0.2, 32, hexc('#3f6f80'), hoek=-1.25)
        c.restore()
        vorst(c, 0.7)
        sneeuw(c, u, 0.7, 120)
        A.afwerking(c, 0.05, 0.45)
        leger(c, n, 1)
        A.titel(c, 'TRAPPED' if u < te else 'BUILT IN ICE WATER', u - tt if u < te else u - te, y=300,
                size=88 if u < te else 76)

    # 14 — 28.000 komen over
    def s14(self, c, u, d):
        to = self.e(14, 'only', 0.05)
        z = O.zicht(Z_BER, (28.2, 54.42, 330), u / d)
        c.save()
        O.schud(c, u - 0.9, 16, 0.35)
        kaart(c, z, u, 1.0, 1.0, rivier_gloed={'berezina': 0.3})
        for k, lat in enumerate((54.38, 54.52)):
            brug(c, z, lat, 1.0, u, brand=sm((u - 1.0 - k * 0.3) / 0.6))
        f = mix(R_TERUG.f(6), R_TERUG.f(7) + 0.01, sm(u / (d * 0.7)))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        graven(c, z, GRAVEN_TERUG, f + 0.04)
        bx, by = K.p(z, 28.62, 54.45)
        O.slag(c, bx, by, u - 0.5, 1.0)
        c.restore()
        vorst(c, 0.7)
        sneeuw(c, u, 0.7, 120)
        A.afwerking(c, 0.05, 0.45)
        leger(c, n, 1, KL['rood'] if u > d * 0.6 else None)
        A.titel(c, '28,000 MADE IT', u - to, y=300)

    # 15 — Napoleon laat zijn leger achter, per slee naar Parijs
    def s15(self, c, u, d):
        tu = self.e(15, 'unbelievable', 0.25)
        tl = self.e(15, 'left', 0.45)
        tr = self.e(15, 'raced', 0.65)
        z = O.zicht((26.5, 54.3, 130), (13.5, 52.0, 34), sm(cl((u - tl) / max(d - tl - 0.3, 0.8))))
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        kop, n = band(c, z, R_TERUG, R_TERUG.f(8), ZWART)
        pts = [K.p(z, *q) for q in SLEE]
        fs = sm((u - tl) / max(d - tl - 0.2, 0.8))
        if u > tl:
            stippel(c, pts, fs, (0.2, 0.12, 0.06, 0.85), 6)
            x, y, hk = langs(pts, min(fs, 0.999))
            slee(c, x, y - 10, 1.3, u)
        else:
            x, y = K.p(z, *SLEE[0])
            slee(c, x, y - 10, 1.3 * terug((u - tu) / 0.3) if u > tu else 0.001, u)
        x, y = K.p(z, 2.35, 48.85)
        if u > tr:
            stad(c, z, 2.35, 48.85, 'PARIS', u - tr - 0.4, dx=0, dy=-50, size=34)
        sneeuw(c, u, 0.4, 80)
        A.afwerking(c, 0.1, 0.45)
        datum(c, 'DEC 5, 1812', u - 0.05)
        A.titel(c, 'THEN THIS HAPPENED' if u < tl else 'HE LEFT THEM BEHIND', u - 0.05 if u < tl else u - tl,
                y=300, size=78)

    # 16 — 10.000 terug over de Neman
    def s16(self, c, u, d):
        tb = self.e(16, 'barely', 0.3)
        z = O.zicht((26.5, 54.4, 130), Z_ALL, u / 1.6)
        c.save()
        O.schud(c, u - tb - 0.7, 14, 0.35)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        f = mix(R_TERUG.f(8), 1.0, sm(u / (tb + 0.7)))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        graven(c, z, GRAVEN_HEEN, 1.0)
        graven(c, z, GRAVEN_TERUG, f)
        stad(c, z, 23.9, 54.9, 'KOVNO', 1, dx=0, dy=-58)
        c.restore()
        sneeuw(c, u, 0.4 * (1 - sm(u / d)), 100)
        A.afwerking(c, 0.08, 0.45)
        leger(c, n, 1, KL['rood'] if u > tb + 0.7 else None)
        datum(c, 'DECEMBER 1812', u - 0.1)
        A.titel(c, '10,000', u - tb - 0.7, y=300, size=120)

    # 17 — slot
    def s17(self, c, u, d):
        th = self.e(17, 'hunger', 0.35)
        tz = self.e(17, 'disease', 0.42)
        tk = self.e(17, 'cold', 0.5)
        tw = self.e(17, 'would', 0.68)
        z = O.zicht(Z_ALL, (30.6, 54.7, 80), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        band(c, z, R_TERUG, 1.0, ZWART)
        graven(c, z, GRAVEN_HEEN, 1.0)
        graven(c, z, GRAVEN_TERUG, 1.0)
        x, y = K.p(z, 23.0, 55.6)
        label(c, '422,000 IN', x + 70, y - 80, u - 0.2, BLAUW_D)
        x, y = K.p(z, 23.0, 54.0)
        label(c, '10,000 OUT', x + 70, y + 70, u - 0.4, ZWART)
        for k, (s, t) in enumerate((('HUNGER', th), ('DISEASE', tz), ('COLD', tk))):
            label(c, s, (250, 540, 830)[k], 1350, u - t)
        sneeuw(c, u, 0.3, 70)
        A.afwerking(c, 0.12, 0.5)
        t_ = 'NOT KILLED IN BATTLE' if u < tw else 'WOULD YOU HAVE FOLLOWED HIM?'
        A.titel(c, t_, u - 0.05 if u < tw else u - tw, y=320, size=74)
        if u > d - 0.35:
            A.flits(c, (u - d + 0.35) / 0.35 * 0.5)


if __name__ == '__main__':
    O.run(Shots, MAP, STILLS)
