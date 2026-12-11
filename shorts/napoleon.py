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
         (32.05, 54.42, 55000), (30.4, 54.15, 40000), (28.75, 54.05, 40000), (28.25, 54.05, 28000),
         (26.85, 53.95, 20000), (25.28, 54.35, 14000), (23.9, 54.6, 10000), (22.9, 54.55, 10000)]

Z_EU = (13.0, 50.0, 30)
Z_GATHER = (20.5, 54.0, 105)
Z_ROUTE = (30.6, 55.0, 95)
Z_ALL = (30.9, 54.9, 88)
Z_BER = (28.6, 54.25, 250)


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

    # 1 — hook: de hele band in één keer, 422.000 → 10.000
    def s1(self, c, u, d):
        to = self.e(1, 'only', 0.62)
        tt = self.e(1, 'ten', 0.75)
        c.save()
        O.schud(c, u - tt - 0.25, 16, 0.35)
        z = O.zicht((30.6, 54.8, 80), (30.9, 54.9, 92), u / d)
        kaart(c, z, u, 1.0, 1.0)
        fa = sm(u / (to * 0.95))
        kop, n = band(c, z, R_HEEN, fa, BLAUW)
        if u > to:
            kop, n = band(c, z, R_TERUG, sm((u - to) / max(tt - to + 0.3, 0.5)), ZWART)
        stad(c, z, 37.62, 55.75, 'MOSCOW', u - to * 0.8, dx=-20, dy=-56)
        c.restore()
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, u - 0.1, KL['rood'] if u > tt + 0.2 else None)
        A.titel(c, '1812' if u < to else 'ONLY 10,000 CAME BACK', u - 0.05 if u < to else u - to, y=300,
                size=110 if u < to else 84)

    # 2 — Napoleons Europa
    def s2(self, c, u, d):
        z = O.zicht((4, 48, 26), Z_EU, u / d)
        r = sm(u / (d * 0.75)) * z[2] * 32
        kaart(c, z, u, 1.0, 0.0, fr_cirkel=(2.35, 48.85, r))
        O.vlag(c, *K.p(z, 2.35, 48.85), u - 0.2, 'frankrijk', 0.7, u)
        O.naam(c, "NAPOLEON'S", *K.p(z, 17.5, 51.0), u - d * 0.45, 44, BLAUW_D)
        O.naam(c, 'EUROPE', *K.p(z, 17.5, 49.4), u - d * 0.5, 44, BLAUW_D)
        O.naam(c, 'BRITAIN', *K.p(z, -2.2, 53.0), u - d * 0.6, 26, A.OM)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'EUROPE, 1812', u - 0.05, y=300)

    # 3 — maar Rusland niet
    def s3(self, c, u, d):
        tr = self.e(3, 'russia', 0.8)
        z = O.zicht(Z_EU, (26, 54, 26), u / d)
        r = sm((u - tr + 0.35) / 0.7) * z[2] * 45
        c.save()
        O.schud(c, u - tr, 14, 0.3)
        kaart(c, z, u, 1.0, 1.0 if u > tr - 0.35 else 0.0, ru_cirkel=(37.6, 55.75, r))
        O.vlag(c, *K.p(z, 2.35, 48.85), 1, 'frankrijk', 0.6, u)
        O.vlag(c, *K.p(z, 37.6, 55.75), u - tr, 'rusland', 0.75, u)
        O.naam(c, 'RUSSIA', *K.p(z, 40, 59), u - tr - 0.1, 70, GROEN_D)
        c.restore()
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'ONE LAST ENEMY' if u < tr else 'RUSSIA', u - 0.05 if u < tr else u - tr, y=300)

    # 4 — het grootste leger ooit verzamelt zich aan de Neman
    def s4(self, c, u, d):
        tv = self.e(4, 'four', 0.55)
        z = O.zicht((19, 53, 70), Z_GATHER, u / d)
        kaart(c, z, u, 1.0, 1.0)
        bronnen = [(8, 50.5), (13, 52.5), (17, 51.5), (21, 52.2), (19.5, 54.3), (14, 50.5), (10.5, 53.5)]
        rng = np.random.default_rng(9)
        aankomst = 0
        N = 110
        for k in range(N):
            bx, by = bronnen[k % len(bronnen)]
            ts = k / N * min(tv, d * 0.7)
            f = sm((u - ts) / 1.5)
            if u < ts:
                continue
            ox, oy = rng.uniform(-0.8, 0.2), rng.uniform(-0.45, 0.45)
            lon = mix(bx + rng.uniform(-1, 1), 23.1 + ox, f)
            lat = mix(by + rng.uniform(-0.6, 0.6), 54.7 + oy, f)
            x, y = K.p(z, lon, lat)
            ell(c, x, y, 9, 9)
            om(c, BLAUW, 3)
            aankomst += f
        stad(c, z, 23.9, 54.9, 'KOVNO', u - 0.4, dx=60, dy=-40)
        O.naam(c, 'NEMAN', *K.p(z, 24.6, 54.2), u - 0.6, 30, RIVIER, hoek=1.2)
        A.afwerking(c, 0.12, 0.45)
        n = 422000 * cl(aankomst / N * 1.08) if u < tv else 422000
        leger(c, n, u - 0.1)
        datum(c, 'JUNE 1812', u - 0.2)
        A.titel(c, 'THE BIGGEST ARMY IN EUROPE', u - 0.05, y=300, size=72)

    # 5 — over de Neman
    def s5(self, c, u, d):
        tc = self.e(5, 'crossed', 0.4)
        z = O.zicht((23.6, 54.85, 210), (25.6, 54.9, 125), u / d)
        kaart(c, z, u, 1.0, 1.0, rivier_gloed={'neman': 0.5 + 0.5 * math.sin(u * 5)})
        f = mix(0.004, R_HEEN.f(2), sm((u - tc) / max(d - tc - 0.2, 0.5)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        O.vlag(c, kop[0], kop[1], u - tc, 'frankrijk', 0.5, u)
        stad(c, z, 23.9, 54.9, 'KOVNO', 0.5, dx=-40, dy=-70)
        stad(c, z, 25.28, 54.69, 'VILNA', u - d * 0.7, dx=0, dy=60)
        O.naam(c, 'NEMAN', *K.p(z, 23.75, 54.15), u - 0.2, 34, hexc('#3f6f80'), hoek=1.35)
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1)
        datum(c, 'JUNE 24, 1812', u - 0.1)
        A.titel(c, 'INTO RUSSIA', u - tc, y=300)

    # 6 — de Russen trekken terug en verbranden alles
    def s6(self, c, u, d):
        tr = self.e(6, 'retreating', 0.55)
        tb = self.e(6, 'burned', 0.75)
        z = O.zicht((25.6, 54.9, 125), Z_ROUTE, u / 1.6)
        kaart(c, z, u, 1.0, 1.0)
        rus_pijl(c, z, [(26.6, 54.3), (28.5, 54.55), (31, 54.5), (34.5, 54.9)], sm((u - tr + 0.2) / 1.6))
        for k, (lon, lat) in enumerate(DORPEN):
            x, y = K.p(z, lon, lat - 0.12)
            vlam(c, x, y, 0.5 * terug((u - tb - k * 0.12) / 0.35) if u > tb + k * 0.12 else 0, u, k)
        f = mix(R_HEEN.f(2), R_HEEN.f(3), sm(u / d))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        O.vlag(c, kop[0], kop[1], 1, 'frankrijk', 0.45, u)
        stad(c, z, 25.28, 54.69, 'VILNA', 1, dx=0, dy=62)
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1)
        A.titel(c, 'NO BATTLE' if u < tb else 'THEY BURNED EVERYTHING', u - 0.05 if u < tb else u - tb, y=300)

    # 7 — honger, hitte, ziekte: de helft is al weg
    def s7(self, c, u, d):
        th = self.e(7, 'half', 0.8)
        z = O.zicht(Z_ROUTE, (31.2, 55.0, 105), u / d)
        kaart(c, z, u, 1.0, 1.0)
        for k, (lon, lat) in enumerate(DORPEN):
            x, y = K.p(z, lon, lat - 0.12)
            vlam(c, x, y, 0.42, u, k)
        f = mix(R_HEEN.f(3), R_HEEN.f(5), sm(u / (d * 0.9)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        O.vlag(c, kop[0], kop[1], 1, 'frankrijk', 0.45, u)
        stad(c, z, 30.2, 55.19, 'VITEBSK', u - 0.3, dx=0, dy=-64)
        stad(c, z, 32.05, 54.78, 'SMOLENSK', u - d * 0.7, dx=30, dy=66)
        for k, (w_, s) in enumerate((('food', 'NO FOOD'), ('heat', 'HEAT'), ('disease', 'DISEASE'))):
            t = self.e(7, w_, 0.1 + 0.15 * k)
            label(c, s, (270, 560, 820)[k], 1270 + (k % 2) * 40, u - t + 0.1)
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1, KL['rood'] if u > th else None)
        A.titel(c, 'HALF THE ARMY: GONE', u - th, y=300, size=80)

    # 8 — Borodino
    def s8(self, c, u, d):
        tf = self.e(8, 'fought', 0.35)
        tv = self.e(8, 'over', 0.5)
        z = O.zicht((33.5, 55.1, 120), (35.9, 55.45, 230), u / (tf + 0.6))
        c.save()
        O.schud(c, u - tf, 20, 0.4)
        kaart(c, z, u, 1.0, 1.0)
        x, y = K.p(z, 36.25, 55.55)                                   # Russisch leger, ingegraven
        for k in range(5):
            rr(c, x - 60 + k * 26, y - 70 + (k % 2) * 30, 22, 44, 6)
            om(c, GROEN, 4)
        f = mix(R_HEEN.f(5), R_HEEN.f(7), sm(u / max(tf, 0.5)))
        if u > tv:
            f = mix(R_HEEN.f(7), R_HEEN.f(8) + 0.004, sm((u - tv) / 1.2))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        bx, by = K.p(z, 35.85, 55.53)
        O.slag(c, bx, by - 20, u - tf, 1.25)
        stad(c, z, 35.82, 55.52, 'BORODINO', u - 0.2, dx=0, dy=100, size=36)
        c.restore()
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1, KL['rood'] if u > tv + 0.4 else None)
        datum(c, 'SEPT 7, 1812', u - 0.1)
        A.titel(c, 'BORODINO' if u < tv else '70,000 FELL IN ONE DAY', u - 0.05 if u < tv else u - tv, y=300,
                size=88 if u < tv else 76)

    # 9 — Moskou: leeg, en dan brandt het
    def s9(self, c, u, d):
        tm_ = self.e(9, 'moscow', 0.25)
        te = self.e(9, 'empty', 0.5)
        tb = self.e(9, 'burn', 0.85)
        z = O.zicht((36.4, 55.55, 230), (37.35, 55.68, 330), u / d)
        kaart(c, z, u, 1.0, 1.0)
        f = mix(R_HEEN.f(8), 1.0, sm(u / max(tm_ + 0.4, 0.6)))
        kop, n = band(c, z, R_HEEN, f, BLAUW)
        mx, my = K.p(z, 37.62, 55.75)
        if u > tb - 0.1:
            v = u - tb + 0.1
            gloed(c, mx, my, 260 * sm(v / 1.0), 0.6)
            rng = np.random.default_rng(5)
            for k in range(14):
                a, r = rng.uniform(0, 2 * PI), rng.uniform(10, 130)
                vlam(c, mx + math.cos(a) * r, my + math.sin(a) * r * 0.7 + 20,
                     0.55 * terug((v - k * 0.07) / 0.35) if v > k * 0.07 else 0, u, k)
        O.vlag(c, mx - 10, my - 10, u - tm_, 'frankrijk', 0.6, u)
        stad(c, z, 37.62, 55.75, 'MOSCOW', u - tm_, dx=-30, dy=80, size=40)
        A.afwerking(c, 0.12, 0.45)
        leger(c, n, 1)
        datum(c, 'SEPT 14, 1812', u - 0.1)
        t_ = 'MOSCOW' if u < te else ('EMPTY' if u < tb else 'MOSCOW BURNS')
        A.titel(c, t_, u - 0.05 if u < te else (u - te if u < tb else u - tb), y=300)

    # 10 — vijf weken wachten, dan terug
    def s10(self, c, u, d):
        tt = self.e(10, 'turned', 0.8)
        z = O.zicht((37.35, 55.68, 330), (36.6, 55.4, 200), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        mx, my = K.p(z, 37.62, 55.75)
        gloed(c, mx, my, 200, 0.35)
        for k in range(6):
            vlam(c, mx + (k - 2.5) * 34, my + 30 + (k % 2) * 20, 0.35 * (1 - 0.5 * sm(u / d)), u, k)
        rus_pijl(c, z, [(37.6, 56.9), (37.7, 56.3)], sm((u - 0.5) / 1.2), 20)
        rus_pijl(c, z, [(36.6, 54.4), (36.9, 55.0)], sm((u - 0.8) / 1.2), 20)
        pts = [(37.62, 55.75), (37.4, 55.32), (36.9, 55.15), (36.3, 55.05)]
        O.pijl(c, [K.p(z, *q) for q in pts], sm((u - tt) / 0.8), ZWART, 24)
        O.vlag(c, mx - 10, my - 10, 1, 'frankrijk', 0.6, u)
        A.afwerking(c, 0.12, 0.45)
        dag = int(mix(0, 35, sm(u / max(tt, 0.5))))
        m, dd = ('SEPT', 14 + dag) if 14 + dag <= 30 else ('OCT', 14 + dag - 30)
        datum(c, f'{m} {dd}, 1812', u - 0.05)
        A.titel(c, 'WAITING...' if u < tt else 'RETREAT', u - 0.05 if u < tt else u - tt, y=300)

    # 11 — de winter
    def s11(self, c, u, d):
        tw = self.e(11, 'winter', 0.15)
        tmin = self.e(11, 'minus', 0.75)
        z = O.zicht((36.3, 55.3, 170), (33.6, 55.0, 115), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        kop, n = band(c, z, R_TERUG, mix(0.0, R_TERUG.f(4), sm(u / d)), ZWART)
        stad(c, z, 32.05, 54.78, 'SMOLENSK', u - d * 0.6, dx=0, dy=-64)
        vorst(c, sm((u - tw + 0.2) / 1.2))
        sneeuw(c, u, sm((u - tw + 0.2) / 0.8))
        A.afwerking(c, 0.05, 0.45)
        leger(c, n, 1)
        tv = mix(0, -30, sm((u - tw) / max(tmin - tw + 0.4, 0.6)))
        O.teller(c, 540, 1395, 'TEMPERATURE', ('0' if tv > -0.5 else f'{tv:.0f}') + ' °C', u - tw, IJS, breed=520,
                 size=70)
        datum(c, 'NOVEMBER 1812', u - 0.1)
        A.titel(c, 'WINTER', u - tw, y=300, size=110)

    # 12 — de Berezina
    def s12(self, c, u, d):
        tb = self.e(12, 'both', 0.5)
        to = self.e(12, 'only', 0.75)
        z = O.zicht((30.5, 54.4, 140), Z_BER, u / 1.6)
        c.save()
        O.schud(c, u - tb - 0.6, 16, 0.35)
        kaart(c, z, u, 1.0, 1.0, rivier_gloed={'berezina': 0.4 + 0.4 * math.sin(u * 5)})
        f = mix(R_TERUG.f(5), R_TERUG.f(6), sm(u / max(tb, 0.6)))
        if u > to:
            f = mix(R_TERUG.f(6), R_TERUG.f(7) + 0.003, sm((u - to) / 0.9))
        kop, n = band(c, z, R_TERUG, f, ZWART)
        rus_pijl(c, z, [(28.9, 55.7), (28.75, 55.0), (28.55, 54.35)], sm((u - tb + 0.4) / 0.9), 26)
        rus_pijl(c, z, [(29.1, 52.8), (28.9, 53.4), (28.6, 53.9)], sm((u - tb + 0.3) / 0.9), 26)
        rus_pijl(c, z, [(31.0, 54.4), (30.1, 54.2), (29.5, 54.1)], sm((u - tb + 0.2) / 0.9), 26)
        bx, by = K.p(z, 28.5, 54.08)
        O.slag(c, bx, by, u - tb - 0.6, 1.1)
        O.naam(c, 'BEREZINA', *K.p(z, 28.05, 53.55), u - 0.2, 32, hexc('#3f6f80'), hoek=-1.25)
        c.restore()
        vorst(c, 0.75)
        sneeuw(c, u, 0.7, 120)
        A.afwerking(c, 0.05, 0.45)
        leger(c, n, 1, KL['rood'] if u > to + 0.5 else None)
        A.titel(c, 'TRAPPED' if u < to else '28,000 MADE IT', u - 0.05 if u < to else u - to, y=300)

    # 13 — terug over de Neman: 10.000
    def s13(self, c, u, d):
        tb = self.e(13, 'barely', 0.3)
        z = O.zicht(Z_BER, Z_ALL, u / 1.6)
        c.save()
        O.schud(c, u - tb - 0.9, 14, 0.35)
        kaart(c, z, u, 1.0, 1.0)
        if z[2] < 150:
            band(c, z, R_HEEN, 1.0, BLAUW)
        kop, n = band(c, z, R_TERUG, mix(R_TERUG.f(7), 1.0, sm(u / (tb + 0.9))), ZWART)
        stad(c, z, 23.9, 54.9, 'KOVNO', 1, dx=0, dy=-58)
        c.restore()
        vorst(c, 0.6 * (1 - sm(u / d)))
        sneeuw(c, u, 0.6 * (1 - sm(u / d)), 100)
        A.afwerking(c, 0.08, 0.45)
        leger(c, n, 1, KL['rood'] if u > tb + 0.9 else None)
        datum(c, 'DECEMBER 1812', u - 0.1)
        A.titel(c, '10,000', u - tb - 0.9, y=300, size=120)

    # 14 — slot
    def s14(self, c, u, d):
        tr = self.e(14, 'road', 0.4)
        tw = self.e(14, 'would', 0.72)
        z = O.zicht(Z_ALL, (30.0, 54.8, 80), u / d)
        kaart(c, z, u, 1.0, 1.0)
        band(c, z, R_HEEN, 1.0, BLAUW)
        band(c, z, R_TERUG, 1.0, ZWART)
        x, y = K.p(z, 23.0, 55.6)
        label(c, '422,000 IN', x + 60, y - 70, u - 0.3, BLAUW_D)
        x, y = K.p(z, 23.0, 54.0)
        label(c, '10,000 OUT', x + 60, y + 60, u - 0.6, ZWART)
        sneeuw(c, u, 0.35, 70)
        A.afwerking(c, 0.12, 0.5)
        t_ = 'IT WAS THE ROAD AND THE WINTER' if u < tw else 'WOULD YOU HAVE FOLLOWED HIM?'
        A.titel(c, t_, u - tr if u < tw else u - tw, y=320, size=70)
        if u > d - 0.35:                                              # naadloze loop terug naar shot 1
            A.flits(c, (u - d + 0.35) / 0.35 * 0.5)


if __name__ == '__main__':
    O.run(Shots, MAP, STILLS)
