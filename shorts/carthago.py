#!/usr/bin/env python3
"""
"Rome had no navy, so they copied a shipwreck" — de Eerste Punische Oorlog (264–241 v.Chr.).
Verhaalboekstijl (zoals Eratosthenes) + rustige kaartanimaties met gebieden, vlaggen, pijlen en tellers.
Geen Kyran of Jay: alleen de oorlog.

  python3 shorts/carthago.py --stills
  python3 shorts/carthago.py
"""
import math
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
import oorlog as O  # noqa: E402
from aarde import KL, cl, ell, hexc, lijn, mix, om, rr, sm, tekst, terug  # noqa: E402

W, H, FPS = 1080, 1920, 30
PI = math.pi
MAP = Path(__file__).parent / 'carthago'
STILLS = Path('/tmp/claude-0/s/283160760803/ca')

ROOD = hexc('#b8382e')
ROOD_D = hexc('#7a2a22')
PAARS = hexc('#6a3d8a')
PAARS_D = hexc('#3f2257')
BRONS = hexc('#c99a4a')

K = O.Kaart('middellandse_zee', 37)
EUR = K.ring_bij(12, 43)                     # (Afro-)Eurazië is één ring in de data
SIC = K.ring_bij(14, 37.5)
SAR = K.ring_bij(9, 40)
BAL = K.ring_bij(2.9, 39.6)
ROME_P = [(9.5, 44.4), (12.4, 44.4), (13.8, 43.8), (16.3, 42.2), (18.6, 40.6), (19.0, 39.9), (18.6, 39.2),
          (16.5, 37.5), (15.0, 37.5), (7, 40), (8, 44)]
CARTH_P = [(-9, 36), (-9, 33.5), (-2, 34.3), (3, 35.3), (8, 34.6), (9.5, 33.0), (11, 32.2), (13, 32.0), (15.5, 31.0),
           (19, 30.0), (19.5, 31.5), (15, 33.5), (11.5, 37.6), (8, 37.8), (0, 37.0), (-9, 36.5)]
SPANJE_P = [(-7.5, 36.0), (-7.5, 37.6), (-4.5, 37.5), (-1.5, 37.8), (-0.5, 38.6), (0.5, 38.2), (-1, 36.5), (-5.5, 35.8)]
WSIC_P = [(11, 36), (11, 39), (13.9, 39), (13.6, 36)]
Z_MED = (12.3, 38.2, 60)
Z_SIC = (14.0, 37.7, 165)


def kaart_basis(c, z, u, rome=1.0, carth=1.0, sicilie_rood=0.0):
    K.teken(c, z, u)
    if rome > 0:
        K.gebied(c, z, {EUR}, ROOD, 0.62 * rome, ROME_P)
    if carth > 0:
        K.gebied(c, z, {EUR}, PAARS, 0.62 * carth, CARTH_P)
        K.gebied(c, z, {EUR}, PAARS, 0.62 * carth, SPANJE_P)
        K.gebied(c, z, {SAR, BAL}, PAARS, 0.62 * carth)
        if sicilie_rood < 1:
            K.gebied(c, z, {SIC}, PAARS, 0.62 * carth, WSIC_P)
    if sicilie_rood > 0:
        lon, lat = 14.0, 37.6
        K.gebied(c, z, {SIC}, ROOD, 0.7, cirkel=(12.3, 37.9, sicilie_rood * z[2] * 5))


def langs(pts, f):
    """Positie + richting langs een lijn van schermpunten (f = 0..1, loopt rond)."""
    pts = np.array(pts, float)
    d = np.hypot(*np.diff(pts, axis=0).T)
    cs = np.concatenate([[0], np.cumsum(d)])
    L = (f % 1.0) * cs[-1]
    i = min(np.searchsorted(cs, L) - 1, len(d) - 1)
    i = max(i, 0)
    t = (L - cs[i]) / (d[i] + 1e-9)
    p = pts[i] + (pts[i + 1] - pts[i]) * t
    v = pts[i + 1] - pts[i]
    return p[0], p[1], math.atan2(v[1], v[0])


# ------------------------------------------------------------------ rekwisieten
def galei(c, x, y, s, u, streep=ROOD, zeil=hexc('#efe2c2'), kijk=1, corvus=None, kantel=0.0, roei=1.0,
          kapot=0.0, deining=1.0):
    """Oorlogsgalei (vijfriemer) van opzij. y = waterlijn, boeg + ram naar rechts (kijk=1)."""
    c.save()
    c.translate(x, y + math.sin(u * 1.7) * 6 * deining)
    c.rotate(kantel + math.sin(u * 1.3) * 0.015 * deining)
    c.scale(s * kijk, s)
    # riemen (achter)
    if roei:
        for k in range(11):
            xx = -330 + k * 62
            a = 0.35 * math.sin(u * 4 * roei + k * 0.25) * (1 - kapot)
            lijn(c, (xx, -70), (xx - 40 + math.sin(a) * 120, 70 + math.cos(a) * 20), 9, A.OM)
            lijn(c, (xx, -70), (xx - 40 + math.sin(a) * 120, 70 + math.cos(a) * 20), 4, KL['hout'])
    # mast + zeil
    if kapot < 0.5:
        lijn(c, (-30, -110), (-30, -560), 16, A.OM)
        lijn(c, (-30, -110), (-30, -560), 9, KL['hout2'])
        lijn(c, (-230, -520), (170, -520), 12, A.OM)
        c.move_to(-220, -515)
        c.curve_to(-230, -400, -220, -320, -210, -250)
        c.curve_to(-80, -230, 40, -230, 150, -250)
        c.curve_to(165, -330, 170, -420, 160, -515)
        c.close_path()
        om(c, zeil, 6)
        c.set_source_rgba(*streep[:3], 0.85)
        c.rectangle(-215, -470, 370, 36)
        c.rectangle(-212, -350, 365, 36)
        c.fill()
    else:
        lijn(c, (-30, -110), (-80, -300), 14, A.OM)
        lijn(c, (-30, -110), (-80, -300), 8, KL['hout2'])
    # romp
    c.move_to(-450, -120)
    c.line_to(430, -120)
    c.curve_to(468, -95, 480, -50, 472, -12)
    c.line_to(560, 4)
    c.line_to(498, 32)
    c.curve_to(300, 74, -300, 74, -430, 22)
    c.curve_to(-470, 0, -482, -60, -450, -120)
    c.close_path()
    om(c, KL['hout'])
    c.save()
    c.move_to(-450, -120)
    c.line_to(430, -120)
    c.curve_to(468, -95, 480, -50, 472, -12)
    c.line_to(560, 4)
    c.line_to(498, 32)
    c.curve_to(300, 74, -300, 74, -430, 22)
    c.curve_to(-470, 0, -482, -60, -450, -120)
    c.clip()
    c.rectangle(-500, -96, 1100, 30)
    c.set_source_rgba(*streep)
    c.fill()
    c.set_source_rgba(*A.OM[:3], 0.3)
    c.set_line_width(3)
    for yy in (-40, 0, 30):
        c.move_to(-480, yy)
        c.line_to(540, yy + 8)
    c.stroke()
    c.restore()
    for k in range(11):                                             # riemgaten
        ell(c, -330 + k * 62, -48, 8, 6)
        c.set_source_rgba(*A.OM)
        c.fill()
    # ram
    c.move_to(472, -12)
    c.line_to(560, 4)
    c.line_to(498, 32)
    c.close_path()
    om(c, BRONS, 5)
    # oog op de boeg
    ell(c, 410, -62, 20, 13)
    om(c, KL['wit'], 4)
    ell(c, 414, -62, 7, 7)
    c.set_source_rgba(*A.OM)
    c.fill()
    # achtersteven-krul
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for breed, kl in ((34, A.OM), (22, KL['hout'])):
        c.move_to(-450, -110)
        c.curve_to(-500, -170, -520, -250, -470, -270)
        c.curve_to(-430, -285, -415, -240, -445, -225)
        c.set_source_rgba(*kl)
        c.set_line_width(breed)
        c.stroke()
    # schilden langs de reling
    for k in range(13):
        ell(c, -380 + k * 62, -132, 24, 24)
        om(c, streep if k % 2 else BRONS, 4)
    if corvus is not None:
        corvus_brug(c, 300, -120, corvus, u)
    if kapot > 0:                                                    # gaten en scheuren
        c.set_source_rgba(*A.OM[:3], 0.8 * kapot)
        for (xx, yy, r) in ((-120, -30, 30), (160, -10, 22), (60, -60, 16)):
            ell(c, xx, yy, r, r * 0.7)
            c.fill()
    c.restore()


def corvus_brug(c, x, y, f, u):
    """De corvus: paal met een brug die naar voren valt (f: 0 = omhoog, 1 = neer). Lokale coördinaten."""
    top = (x, y - 420)
    lijn(c, (x, y), top, 20, A.OM)
    lijn(c, (x, y), top, 12, KL['hout2'])
    ell(c, top[0], top[1], 14, 14)
    om(c, KL['grijs'], 4)
    a = mix(-PI / 2 - 0.12, 0.18, f)
    L = 430
    hx, hy = x - 10, y - 20
    ex, ey = hx + math.cos(a) * L, hy + math.sin(a) * L
    c.save()
    c.translate(hx, hy)
    c.rotate(a)
    rr(c, 0, -22, L, 44, 8)
    om(c, KL['hout'], 6)
    c.set_source_rgba(*A.OM[:3], 0.5)
    c.set_line_width(3)
    for k in range(1, 9):
        c.move_to(k * L / 9, -22)
        c.line_to(k * L / 9, 22)
    c.stroke()
    lijn(c, (10, -34), (L - 10, -34), 6, A.OM)                       # leuning
    for k in range(5):
        lijn(c, (20 + k * (L - 40) / 4, -34), (20 + k * (L - 40) / 4, -22), 5, A.OM)
    # ijzeren pin onder het uiteinde
    c.move_to(L - 30, 18)
    c.line_to(L - 6, 18)
    c.line_to(L - 18, 90)
    c.close_path()
    om(c, KL['grijs'], 4)
    c.restore()
    c.set_source_rgba(*A.OM)
    c.set_line_width(3)
    c.move_to(*top)
    c.line_to(ex, ey)
    c.stroke()
    return ex, ey


ROMEIN = dict(soort='teller', huid=KL['huid_k'], shirt=hexc('#b8382e'), broek=KL['huid_k'], schoen=KL['hout2'])
ROEIER = dict(soort='teller', huid=hexc('#c98f68'), shirt=hexc('#b9a27a'), broek=hexc('#c98f68'), schoen=KL['hout2'])
CARTHAGER = dict(soort='teller', huid=hexc('#b97e56'), shirt=PAARS, broek=hexc('#b97e56'), schoen=KL['hout2'])


def soldaat(c, x, y, s, st, p, u, helm='rome', schild=True, ezel=0.0):
    p = dict(p or {})
    kijk = p.get('kijk', 1)
    bob = p.get('bob', 0.0)
    h = A.pop(c, x, y, s, st, p, u)
    hx, hy = x, y + s * (bob - 700)
    c.save()
    c.translate(hx, hy)
    c.scale(s * kijk, s)
    if ezel > 0:                                                      # ezelsoren (Asina)
        for side in (-1, 1):
            c.save()
            c.translate(side * 50, -110)
            c.rotate(side * 0.35 + math.sin(u * 5 + side) * 0.06)
            c.scale(ezel, ezel)
            ell(c, 0, -80, 30, 90)
            om(c, hexc('#9a948a'))
            ell(c, 0, -76, 14, 62)
            c.set_source_rgba(*hexc('#e2a9a0'))
            c.fill()
            c.restore()
    kl = BRONS if helm == 'rome' else hexc('#b9b2a2')
    c.move_to(-104, -6)
    c.curve_to(-112, -150, 112, -150, 104, -6)
    c.line_to(80, -14)
    c.curve_to(60, -70, -60, -70, -80, -14)
    c.close_path()
    om(c, kl)
    for side in (-1, 1):                                              # wangplaten
        c.move_to(side * 96, -10)
        c.line_to(side * 104, 40)
        c.line_to(side * 74, 56)
        c.line_to(side * 70, -6)
        c.close_path()
        om(c, kl, 5)
    kam = ROOD if helm == 'rome' else KL['wit']
    c.move_to(-70, -108)
    c.curve_to(-60, -190, 60, -190, 70, -108)
    c.close_path()
    om(c, kam, 5)
    c.restore()
    if schild and h:
        sx, sy = h[0]
        c.save()
        c.translate(sx, sy)
        c.scale(s, s)
        rr(c, -80, -130, 160, 250, 30)
        om(c, ROOD if helm == 'rome' else PAARS)
        rr(c, -60, -110, 120, 210, 22)
        c.set_source_rgba(*KL['goud'][:3], 0.9)
        c.set_line_width(6)
        c.stroke()
        ell(c, 0, -5, 26, 26)
        om(c, BRONS, 5)
        c.restore()
    return h


def lucht_zee(c, u, y_zee=980, storm=0.0):
    g = cairo.LinearGradient(0, 0, 0, y_zee)
    g.add_color_stop_rgba(0, *mix_kl('#bcd3d2', '#4a5560', storm), 1)
    g.add_color_stop_rgba(1, *mix_kl('#f1e3bf', '#7d8587', storm), 1)
    c.set_source(g)
    c.rectangle(0, 0, W, y_zee + 2)
    c.fill()
    g = cairo.LinearGradient(0, y_zee, 0, H)
    g.add_color_stop_rgba(0, *mix_kl('#86b3b4', '#3f5a62', storm), 1)
    g.add_color_stop_rgba(1, *mix_kl('#4f8790', '#22353d', storm), 1)
    c.set_source(g)
    c.rectangle(0, y_zee, W, H)
    c.fill()
    c.set_source_rgba(1, 1, 1, 0.35)
    c.set_line_width(4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for r in range(9):
        yy = y_zee + 40 + r * r * 14
        for k in range(7):
            xx = ((k * 190 + r * 77 + u * (40 + r * 8)) % (W + 200)) - 100
            g_ = 10 + r * 3
            c.move_to(xx - g_ * 2, yy)
            c.curve_to(xx - g_, yy - g_ * 0.5, xx, yy - g_ * 0.5, xx + g_, yy)
    c.stroke()


def mix_kl(a, b, t):
    ka, kb = hexc(a), hexc(b)
    return tuple(mix(x, y, t) for x, y in zip(ka[:3], kb[:3]))


def _strand(c):
    lucht_zee(c, 0, 900)
    c.move_to(0, 900)                                                # bergen in de verte
    for k in range(9):
        c.line_to(k * 140 + 70, 800 + (k % 3) * 30)
        c.line_to(k * 140 + 140, 900)
    c.close_path()
    c.set_source_rgba(*hexc('#9fb7a8'))
    c.fill()
    c.move_to(-50, H)
    c.line_to(-50, 1280)
    c.curve_to(300, 1200, 800, 1260, W + 50, 1180)
    c.line_to(W + 50, H)
    c.close_path()
    om(c, KL['zand'])
    rng = np.random.default_rng(4)
    for _ in range(40):
        x, y = rng.uniform(0, W), rng.uniform(1320, H)
        ell(c, x, y, rng.uniform(4, 10), 3)
        c.set_source_rgba(*KL['zand3'][:3], 0.6)
        c.fill()
    for (x, y, r) in ((90, 1420, 60), (980, 1330, 44)):
        ell(c, x, y, r, r * 0.6)
        om(c, KL['grijs'])


def _werf(c):
    A.lucht(c, 1100)
    c.rectangle(0, 1100, W, H)
    om(c, KL['zand2'])
    c.set_source_rgba(*KL['zand3'][:3], 0.5)
    for k in range(12):
        c.rectangle(k * 95, 1100, 6, 820)
    c.fill()
    for x in (60, 1020):                                              # kraanpalen
        lijn(c, (x, 1110), (x, 400), 22, A.OM)
        lijn(c, (x, 1110), (x, 400), 14, KL['hout2'])
    lijn(c, (40, 430), (1040, 430), 18, A.OM)
    lijn(c, (40, 430), (1040, 430), 10, KL['hout2'])


def _veld(c):
    A.lucht(c, 1000)
    c.move_to(-50, H)
    c.line_to(-50, 1000)
    c.curve_to(400, 960, 700, 1010, W + 50, 970)
    c.line_to(W + 50, H)
    c.close_path()
    om(c, KL['zand'])
    c.rectangle(0, 930, W, 50)
    c.set_source_rgba(*hexc('#86b3b4'))
    c.fill()
    c.move_to(-50, H)
    c.line_to(-50, 990)
    c.curve_to(400, 960, 700, 1010, W + 50, 975)
    c.line_to(W + 50, H)
    c.close_path()
    om(c, KL['zand'])


def ster_bliksem(c, x, y, a):
    if a <= 0:
        return
    c.move_to(x, y)
    for (dx, dy) in ((-40, 120), (30, 110), (-50, 160), (40, 140), (-20, 200)):
        x += dx
        y += dy
        c.line_to(x, y)
    c.set_source_rgba(1, 0.97, 0.8, a)
    c.set_line_width(10)
    c.stroke()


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
            A.camera(c, 1 + 0.06 * (1 - sm(u / 0.22)))
        getattr(self, f's{nr}')(c, u, self.d[nr - 1])
        c.restore()
        return s

    # 1 — hook: Rome had geen vloot → wrak op het strand
    def s1(self, c, u, d):
        tso = self.e(1, 'so', 0.42)
        tw = self.e(1, 'shipwreck', 0.72)
        if u < tso:
            z = O.zicht((12.6, 40.5, 110), (12.6, 40.0, 130), u / tso)
            kaart_basis(c, z, u, 1.0, 0.0)
            x, y = K.p(z, 12.4, 42.0)
            O.vlag(c, x, y, u - 0.1, 'rome', 0.9, u)
            pts = [K.p(z, *q) for q in ((8.5, 41.5), (11.2, 39.2), (14.2, 38.6), (17.2, 38.8), (19.5, 40.8),
                                         (17.8, 41.9), (15.0, 43.6), (10.0, 44.6))]
            for k in range(12):
                sx, sy, hk = langs(pts, u * 0.08 + k / 12)
                O.scheepje(c, sx, sy, hk, 1.5, PAARS, u * 6 + k)
            O.teller(c, 540, 1660, 'ROMAN WARSHIPS', '0', u - 0.35)
            A.afwerking(c, 0.12, 0.45)
            A.titel(c, 'ROME HAD NO NAVY', u - 0.05, y=300)
            return
        v = u - tso
        c.save()
        O.schud(c, u - tw, 22, 0.4)
        A.camera(c, mix(1.15, 1.0, sm(v / 0.7)), 540, 1300)
        A.plak(c, A.bg('ca_strand', _strand))
        galei(c, 600, 1330, 0.95, 0, PAARS, kantel=-0.1, roei=0, kapot=1.0, deining=0)
        A.stofwolk(c, 640, 1400, u - tw, 12, 3, 1.1)
        soldaat(c, 170, 1720, 0.62, ROMEIN, dict(armen=((0.3, 0.3), (1.9, -0.6)), mond='oh', ogen=(1, -0.4)), u,
                schild=False)
        soldaat(c, 930, 1760, 0.62, ROMEIN, dict(kijk=-1, armen=((0.4, 0.2), (2.4, -0.2)), mond='grijns',
                                                 ogen=(1, -0.6), wenk=0.5), u, schild=False)
        c.restore()
        A.afwerking(c, 0.18)
        A.flits(c, 1 - v / 0.2)
        A.titel(c, 'SO THEY COPIED A SHIPWRECK', v, y=300)

    # 2 — 264 v.Chr.: Rome = land, Carthago = zee
    def s2(self, c, u, d):
        tr = self.e(2, 'rome', 0.3)
        tc = self.e(2, 'carthage', 0.62)
        ts = self.e(2, 'sea', 0.85)
        z = O.zicht((12.3, 38.6, 52), Z_MED, u / d)
        kaart_basis(c, z, u, sm((u - tr) / 0.4), sm((u - tc) / 0.4))
        x, y = K.p(z, 13.0, 41.8)
        O.naam(c, 'ROME', x + 40, y + 20, u - tr, 66, ROOD_D, -0.85)
        O.vlag(c, *K.p(z, 12.5, 42.6), u - tr - 0.1, 'rome', 0.75, u)
        O.naam(c, 'CARTHAGE', *K.p(z, 7.5, 34.0), u - tc, 66, PAARS_D)
        O.vlag(c, *K.p(z, 10.2, 36.6), u - tc - 0.1, 'carthago', 0.75, u)
        if u > tc:
            routes = [[(10.3, 37.1), (8.2, 38.5), (8.0, 40.5), (6.5, 41.0), (4.0, 39.5), (2.0, 38.0), (5.0, 37.3), (10.3, 37.1)],
                      [(10.6, 37.1), (12.0, 36.6), (14.5, 36.3), (16.5, 37.0), (17.5, 38.6), (16.0, 39.6), (13.5, 39.2),
                       (11.8, 38.3), (10.6, 37.1)]]
            for r, route in enumerate(routes):
                pts = [K.p(z, *q) for q in route]
                for k in range(6):
                    if u - tc - 0.2 - k * 0.12 < 0:
                        continue
                    sx, sy, hk = langs(pts, u * 0.07 + k / 6 + r * 0.3)
                    O.scheepje(c, sx, sy, hk, 1.15, PAARS, u * 6 + k)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, '264 BC' if u < ts else 'LAND VS SEA', u - 0.05 if u < ts else u - ts, y=300, size=96)

    # 3 — Sicilië
    def s3(self, c, u, d):
        ts = self.e(3, 'sicily', 0.7)
        z = O.zicht(Z_MED, Z_SIC, u / (ts + 0.3))
        kaart_basis(c, z, u)
        g = 0.5 + 0.5 * math.sin(u * 6)
        if u > ts - 0.6:
            K.lijnring(c, z, K.rings[SIC], (*KL['goud'][:3], 0.6 + 0.4 * g), 12)
        f = sm((u - 0.3) / (ts - 0.2))
        O.pijl(c, [K.p(z, 15.9, 39.6), K.p(z, 16.0, 38.6), K.p(z, 15.0, 38.0)], f, ROOD)
        O.pijl(c, [K.p(z, 10.4, 36.6), K.p(z, 11.4, 36.6), K.p(z, 12.6, 37.3)], f, PAARS)
        O.naam(c, 'SICILY', *K.p(z, 14.1, 37.45), u - ts, 70, A.OM)
        O.slag(c, *K.p(z, 14.4, 37.9), u - ts - 0.15, 1.3)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'BOTH WANTED THE SAME ISLAND' if u < ts else 'SICILY', u - 0.05 if u < ts else u - ts, y=300)

    # 4 — enorme vloot vs. niets
    def s4(self, c, u, d):
        tr = self.e(4, 'rome', 0.52)
        z = (12.4, 38.4, 70)
        kaart_basis(c, z, u)
        rng = np.random.default_rng(2)
        for k in range(46):                                         # Carthaagse vloot overal
            lon0, lat0 = rng.uniform(3, 18), rng.uniform(35.6, 40.5)
            if K.ring_bij(lon0, lat0) is not None:
                continue
            a = rng.uniform(0, 2 * PI)
            ww = u * 0.25 + k
            lon, lat = lon0 + math.cos(a + ww) * 0.4, lat0 + math.sin(a + ww) * 0.3
            x, y = K.p(z, lon, lat)
            if u < k * 0.03:
                continue
            O.scheepje(c, x, y, a + ww + PI / 2, 1.1, PAARS, u * 6 + k)
        O.teller(c, 540, 1450, 'CARTHAGE', 'HUGE FLEET', u - 0.2, PAARS, 660, size=56)
        rx, ry = K.p(z, 12.3, 41.75)
        if u > tr:                                                  # het Romeinse vlotje
            c.save()
            c.translate(rx - 30, ry + math.sin(u * 4) * 5)
            c.rotate(math.sin(u * 3) * 0.1)
            rr(c, -36, -12, 72, 24, 6)
            om(c, KL['hout'], 4)
            lijn(c, (0, -12), (0, -60), 5, A.OM)
            c.move_to(2, -58)
            c.line_to(30, -40)
            c.line_to(2, -24)
            c.close_path()
            om(c, ROOD, 3)
            c.restore()
            A.label(c, '?', rx + 40, ry - 80, u - tr - 0.3, 44, KL['papier'])
        O.teller(c, 540, 1700, 'ROME', 'ALMOST NOTHING', u - tr, ROOD, 660, size=56)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'CARTHAGE RULED THE WAVES', u - 0.05, y=300)

    # 5 — vastgelopen schip, plank voor plank uit elkaar
    def s5(self, c, u, d):
        ta = self.e(5, 'aground', 0.32)
        tp = self.e(5, 'plank', 0.7)
        c.save()
        O.schud(c, u - ta, 22, 0.45)
        A.plak(c, A.bg('ca_strand', _strand), mix(1.0, 1.08, u / d), 540, 1300)
        f = sm(u / ta)
        sx = mix(1500, 600, f)
        kant = mix(0, -0.1, sm((u - ta) / 0.3))
        sloop = sm((u - tp + 0.4) / (d - tp + 0.2))
        galei(c, sx, mix(1100, 1330, f), mix(0.6, 0.95, f), u if u < ta else 0, PAARS, kantel=kant,
              roei=1.0 if u < ta else 0, kapot=sloop, deining=1 - f)
        A.stofwolk(c, sx + 300, 1360, u - ta, 12, 4, 1.2)
        if u > ta:
            A.label(c, 'RAN AGROUND', 600, 900, u - ta, 52, KL['papier'], -0.06)
        if u > tp - 0.5:                                            # planken vliegen eraf
            for k in range(8):
                t0 = tp - 0.5 + k * 0.28
                v = u - t0
                if v < 0:
                    continue
                v = v % 2.2
                px = 600 + (k - 4) * 60 + v * (180 if k % 2 else -180)
                py = 1220 - v * 500 + v * v * 380
                c.save()
                c.translate(px, py)
                c.rotate(v * 3 + k)
                rr(c, -70, -12, 140, 24, 5)
                om(c, KL['hout'], 4)
                c.restore()
            for i, (x, kj) in enumerate(((160, 1), (930, -1))):
                soldaat(c, x, 1760, 0.6, ROMEIN, dict(kijk=kj, armen=((2.4, -0.4), (2.5, -0.4)), mond='grijns',
                                                      ogen=(1, -0.6), wenk=0.4, bob=math.sin(u * 8 + i) * 6),
                        u, schild=False)
                c.save()
                c.translate(x, 1760 - 0.6 * 860 + math.sin(u * 8 + i) * 4)
                rr(c, -110, -14, 220, 28, 6)
                om(c, KL['hout'], 4)
                c.restore()
        c.restore()
        A.afwerking(c, 0.18)
        A.titel(c, 'A CARTHAGINIAN WARSHIP…' if u < tp - 0.3 else 'PLANK BY PLANK', u - 0.05 if u < tp - 0.3 else u - tp + 0.3,
                y=300)

    # 6 — gekopieerd: 100 schepen in 60 dagen
    def s6(self, c, u, d):
        th = self.e(6, 'hundred', 0.35)
        A.plak(c, A.bg('ca_werf', _werf), mix(1.08, 1.0, u / d), 540, 1200)
        n = int(100 * sm((u - th + 0.6) / (d - th + 0.3)) ** 1.2)
        posities = [(270, 900, 0.36), (800, 900, 0.36), (540, 1160, 0.46), (230, 1450, 0.55), (850, 1450, 0.55)]
        for i, (x, y, s) in enumerate(posities):
            t0 = i * 0.35 + 0.1
            if u < t0:
                continue
            sc = terug((u - t0) / 0.35)
            c.save()
            c.translate(x, y)
            c.scale(sc, sc)
            galei(c, 0, 0, s, 0, ROOD, roei=0, deining=0)
            c.restore()
        O.teller(c, 300, 1730, 'SHIPS', O.getal(n), u - 0.2, ROOD, 440)
        dagen = int(60 * sm((u - th + 0.6) / (d - th + 0.3)))
        O.teller(c, 780, 1730, 'DAYS', str(dagen), u - 0.3, A.OM, 440)
        A.afwerking(c, 0.18)
        A.titel(c, 'COPY. PASTE.', u - 0.05, y=300, size=100)

    # 7 — roeien op het droge
    def s7(self, c, u, d):
        tl = self.e(7, 'land', 0.82)
        A.plak(c, A.bg('ca_veld', _veld), mix(1.0, 1.08, u / d), 540, 1300)
        for rij, (y, s) in enumerate(((1250, 0.42), (1500, 0.5), (1780, 0.6))):
            for k in range(4):
                x = 150 + k * 260 + (rij % 2) * 60
                fz = u * 4 + k * 0.1
                a = math.sin(fz)
                h = A.pop(c, x, y + 120 * s, s, ROEIER, dict(armen=((1.2 + 0.45 * a, -0.5), (1.2 + 0.45 * a, -0.5)),
                                                             mond='open' if (k + rij) % 3 == 0 else 'plat',
                                                             ogen=(1, 0), bob=a * 8), u)
                hx = (h[0][0] + h[1][0]) / 2
                hy = (h[0][1] + h[1][1]) / 2
                ang = 0.5 + 0.35 * a
                p0 = (hx - math.cos(ang) * 80 * s, hy - math.sin(ang) * 80 * s)
                p1 = (hx + math.cos(ang) * 330 * s, hy + math.sin(ang) * 330 * s)
                lijn(c, p0, p1, 16 * s + 7, A.OM)
                lijn(c, p0, p1, 16 * s, KL['hout'])
            rr(c, 40, y - 20 * s, 1000, 300 * s * 1.0, 10)
            om(c, KL['hout2'], 6)
        A.label(c, 'NO WATER. NO SHIP.', 540, 760, u - tl - 0.2, 44, KL['papier'], 0.05)
        A.afwerking(c, 0.18)
        A.titel(c, 'ROWING PRACTICE…' if u < tl else '…ON DRY LAND', u - 0.05 if u < tl else u - tl, y=300)

    # 8 — eerste gevecht: 17 schepen gevangen + bijnaam "Asina"
    def s8(self, c, u, d):
        tc = self.e(8, 'captured', 0.38)
        tn = self.e(8, 'nickname', 0.6)
        z = (15.0, 38.55, 330)
        K.teken(c, z, u)
        K.gebied(c, z, {SIC}, PAARS, 0.4, WSIC_P)
        lx, ly = K.p(z, 14.95, 38.48)
        ell(c, lx, ly, 46, 34)
        om(c, LAND_KL)
        O.naam(c, 'LIPARI', lx, ly + 90, u - 0.1, 44, A.OM)
        dicht = sm(u / tc)
        for k in range(17):
            a = 2 * PI * k / 17
            r = 70 + (k % 3) * 34
            x, y = lx + math.cos(a) * r * 1.4, ly - 170 + math.sin(a) * r * 0.8
            kl = ROOD if u < tc else PAARS
            O.scheepje(c, x, y, a + PI / 2, 1.0, kl, u * 3 + k)
        for k in range(22):
            a = 2 * PI * k / 22 + u * 0.1
            r = mix(560, 260, dicht)
            O.scheepje(c, lx + math.cos(a) * r, ly - 170 + math.sin(a) * r * 0.75, a - PI / 2, 1.2, PAARS, u * 6 + k)
        if u > tc:
            A.label(c, '17 SHIPS CAPTURED', 540, 1500, u - tc, 52, KL['papier'], -0.04)
        A.flits(c, 0.6 * (1 - (u - tc) / 0.2) if u > tc else 0)
        if u > tn:                                                  # de commandant met ezelsoren
            v = u - tn
            c.save()
            c.translate(540, 1220)
            sc = terug(v / 0.35)
            c.scale(sc, sc)
            c.translate(-540, -1220)
            rr(c, 160, 640, 760, 1020, 40)
            om(c, KL['papier'], 8)
            soldaat(c, 540, 1520, 0.95, ROMEIN, dict(mond='hmm', ogen=(-0.6, -0.4), wenk=-0.6,
                                                     armen=((0.3, 0.2), (0.3, 0.2))), u, schild=False,
                    ezel=sm((v - 0.3) / 0.4))
            rr(c, 250, 1540, 580, 100, 20)
            om(c, ROOD, 6)
            tekst(c, '"ASINA" = DONKEY', 540, 1592, 50, KL['papier'])
            c.restore()
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'FIRST BATTLE, 260 BC' if u < tn else 'THE NICKNAME', u - 0.05 if u < tn else u - tn, y=300)

    # 9 — de corvus
    def s9(self, c, u, d):
        tc = self.e(9, 'corvus', 0.45)
        tb = self.e(9, 'bridge', 0.72)
        lucht_zee(c, u, 1100)
        f = 0.1 * (0.5 + 0.5 * math.sin(u * 2)) if u < tb else sm((u - tb) / 0.6) * 0.62
        c.save()
        A.camera(c, mix(1.0, 1.08, sm(u / d)), 540, 1100)
        galei(c, 330, 1360, 0.85, u, ROOD, corvus=f, deining=0.6)
        c.restore()
        if u > tc:
            A.label(c, 'CORVUS = "RAVEN"', 540, 620, u - tc, 54, KL['zon'], -0.04)
        if u > tb:
            A.label(c, '≈ 11 METERS', 820, 760, u - tb - 0.2, 42, KL['papier'], -0.5)
            A.label(c, 'IRON SPIKE', 860, 1120, u - tb - 0.5, 40, KL['papier'], -0.05)
        A.afwerking(c, 0.15, 0.45)
        A.titel(c, "ROME'S CHEAT CODE", u - 0.05, y=300)

    # 10 — rammen, brug neer, oversteken
    def s10(self, c, u, d):
        tr = self.e(10, 'ram', 0.05)
        td = self.e(10, 'drop', 0.22)
        tl = self.e(10, 'land', 0.82)
        c.save()
        O.schud(c, u - td - 0.25, 26, 0.45)
        lucht_zee(c, u, 1050)
        A.camera(c, 0.82, 540, 1300)
        nadert = sm((u + 0.4) / (td + 0.4))
        f = sm((u - td) / 0.3)
        galei(c, 1160, 1380, 0.8, u, PAARS, kijk=-1, deining=0.8, roei=0.3)
        rx = mix(-40, 160, nadert)
        galei(c, rx, 1400, 0.8, u, ROOD, corvus=f, deining=0.8)
        if f > 0.9:                                                  # soldaten rennen over de brug
            hx, hy = rx + 0.8 * 290, 1400 - 0.8 * 140
            ex, ey = hx + 0.8 * 430 * math.cos(0.18), hy + 0.8 * 430 * math.sin(0.18)
            for k in range(4):
                g = ((u - td - 0.35) * 0.7 - k * 0.22)
                if g < 0:
                    continue
                g = g % 1.2
                x = mix(hx, ex + 120, g / 1.2)
                y = mix(hy, ey, g / 1.2) - 8
                soldaat(c, x, y, 0.32, ROMEIN, dict(A.lopen(u + k, 1.6), mond='open', ogen=(1, 0)), u, schild=True)
        if u > td + 0.25:
            A.label(c, 'THUNK!', 900, 900, u - td - 0.25, 72, KL['zon'], -0.12)
        c.restore()
        A.afwerking(c, 0.15, 0.45)
        tit = ('RAM.' if u < td else 'DROP. CHARGE.') if u < tl else 'NOW IT’S A LAND BATTLE'
        A.titel(c, tit, u - (0 if u < td else td if u < tl else tl), y=300)

    # 11 — Mylae
    def s11(self, c, u, d):
        tl = self.e(11, 'lost', 0.6)
        z = O.zicht((14.95, 38.42, 560), (15.0, 38.47, 650), u / d)
        kaart_basis(c, z, u)
        mx, my = K.p(z, 15.0, 38.65)
        for k in range(14):
            lon = 14.45 + (k % 4) * 0.09 + (k // 4) * 0.03 + sm(u / d) * 0.12
            lat = 38.5 + (k // 4) * 0.08 + (k % 2) * 0.02
            O.scheepje(c, *K.p(z, lon, lat), -0.15, 1.3, ROOD, u * 6 + k)
        rng = np.random.default_rng(5)
        verloren = int(50 * sm((u - tl + 0.2) / (d - tl)))
        for k in range(20):
            x, y = K.p(z, rng.uniform(15.05, 15.5), rng.uniform(38.45, 38.85))
            zinkt = k < verloren * 20 / 50
            if zinkt:
                a = 1 - sm((u - tl - k * 0.05) / 0.5)
                if a <= 0:
                    ell(c, x, y, 20, 8)
                    c.set_source_rgba(1, 1, 1, 0.35)
                    c.fill()
                    continue
                c.push_group()
                O.scheepje(c, x, y, PI - 0.2 + (1 - a) * 1.2, 1.3, PAARS)
                c.pop_group_to_source()
                c.paint_with_alpha(a)
            else:
                O.scheepje(c, x, y, PI - 0.2, 1.3, PAARS, u * 6 + k)
        O.slag(c, *K.p(z, 15.0, 38.65), u - 0.4, 1.3)
        ell(c, *K.p(z, 15.24, 38.22), 10, 10)
        om(c, A.OM, 1)
        O.naam(c, 'MYLAE', *K.p(z, 15.2, 38.12), u - 0.2, 52, A.OM)
        O.teller(c, 540, 1680, 'CARTHAGINIAN SHIPS LOST', f'~{verloren}', u - tl, PAARS, 700)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'MYLAE, 260 BC', u - 0.05, y=300)

    # 12 — de storm
    def s12(self, c, u, d):
        ts = self.e(12, 'storm', 0.55)
        st = sm((u - ts + 0.6) / 0.8)
        c.save()
        lucht_zee(c, u * (1 + st * 2), 1000, 0.25 + 0.6 * st)
        ster_bliksem(c, 760, 80, (1 - ((u - ts) % 1.7) / 0.25) if u > ts else 0)
        kant = 0.08 * math.sin(u * 2.2) + st * 0.35 * math.sin(u * 1.5)
        galei(c, 560, 1380, 0.85, u, ROOD, corvus=0.0, kantel=kant + 0.1 * st, deining=1 + st * 3, roei=0.4)
        galei(c, 200, 1180, 0.45, u + 2, ROOD, corvus=0.0, kantel=-kant * 1.2, deining=1 + st * 2, roei=0.4)
        galei(c, 900, 1150, 0.4, u + 4, ROOD, corvus=0.0, kantel=kant * 1.4 - 0.2 * st, deining=1 + st * 2, roei=0.4)
        if st > 0:                                                    # regen
            c.set_source_rgba(0.85, 0.9, 0.95, 0.35 * st)
            c.set_line_width(3)
            rng = np.random.default_rng(1)
            for _ in range(120):
                x = (rng.uniform(0, W) + u * 300) % W
                y = (rng.uniform(0, H) + u * 1400) % H
                c.move_to(x, y)
                c.line_to(x - 30, y + 70)
            c.stroke()
        c.restore()
        if u < ts:
            A.label(c, 'TOP-HEAVY!', 560, 700, u - 0.4, 56, KL['zon'], 0.08)
        n = int(280 * sm((u - ts) / (d - ts - 0.3)))
        O.teller(c, 540, 1700, 'ROMAN SHIPS LOST', f'~{n}', u - ts, ROOD, 640)
        A.afwerking(c, 0.1, 0.55)
        A.titel(c, 'TOO HEAVY' if u < ts else 'ONE STORM', u - 0.05 if u < ts else u - ts, y=300)

    # 13 — Rome wint: Sicilië wordt rood
    def s13(self, c, u, d):
        tw = self.e(13, 'won', 0.6)
        z = O.zicht((13.6, 37.8, 165), (13.2, 37.85, 175), u / d)
        kaart_basis(c, z, u, sicilie_rood=sm((u - tw + 0.4) / 1.0))
        rx, ry = K.p(z, 12.15, 37.97)
        O.slag(c, rx - 150, ry - 40, u - 0.3, 1.2)
        O.naam(c, 'AEGATES ISLANDS', rx - 40, ry - 170, u - 0.4, 44, A.OM)
        for k in range(10):
            x = rx - 60 + (k % 4) * 45 - u * 25
            y = ry + 60 + (k // 4) * 50
            O.scheepje(c, x, y, PI + 0.1, 1.3, ROOD, u * 6 + k)
        for k in range(6):
            a = 1 - sm((u - 0.6 - k * 0.3) / 0.6)
            if a > 0:
                c.push_group()
                O.scheepje(c, rx - 260 - (k % 3) * 50, ry - 20 + (k // 3) * 60, PI + (1 - a), 1.3, PAARS)
                c.pop_group_to_source()
                c.paint_with_alpha(a)
        O.vlag(c, *K.p(z, 14.1, 37.5), u - tw, 'rome', 1.1, u)
        O.naam(c, 'SICILY', *K.p(z, 14.2, 37.2), u - tw - 0.3, 62, ROOD_D)
        O.teller(c, 540, 1700, 'WINNER', 'ROME', u - tw - 0.2, ROOD, 520)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, '241 BC' if u < tw else 'ROME WINS', u - 0.05 if u < tw else u - tw, y=300, size=96)

    # 14 — afsluiter + vraag, met loop naar shot 1
    def s14(self, c, u, d):
        tq = self.e(14, 'could', 0.42)
        c.save()
        A.camera(c, mix(1.0, 1.1, u / d), 600, 1300)
        A.plak(c, A.bg('ca_strand', _strand))
        c.set_source_rgba(0.95, 0.55, 0.25, 0.3)
        c.paint()
        A.zon(c, 860, 700, 80)
        galei(c, 600, 1330, 0.95, 0, PAARS, kantel=-0.1, roei=0, kapot=1.0, deining=0)
        c.restore()
        A.afwerking(c, 0.3)
        A.titel(c, 'ALL FROM ONE SHIPWRECK' if u < tq else 'COULD YOU HAVE BUILT A NAVY?', u - 0.1 if u < tq else u - tq,
                y=320)
        f = sm((u - (d - 0.6)) / 0.5)
        if f > 0:
            c.push_group()
            self.s1(c, 0.0, self.d[0])
            c.pop_group_to_source()
            c.paint_with_alpha(f)


LAND_KL = O.LAND


if __name__ == '__main__':
    O.run(Shots, MAP, STILLS)
