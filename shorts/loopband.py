#!/usr/bin/env python3
"""
"The treadmill was invented to punish prisoners" — Jay in Engeland, 1818.
Stripboekstijl: dikke zwarte lijnen, rasterpunten, actielijnen, gele vertelkaders en klanknabootsingen.

  python3 shorts/loopband.py --stills
  python3 shorts/loopband.py
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
import tijdmachine as tm  # noqa: E402
from stijlen_jay import halftoon, knal, tredmolen  # noqa: E402

W, H, FPS = 1080, 1920, 30
PI = math.pi
MAP = Path(__file__).parent / 'loopband'
STILLS = Path('/tmp/claude-0/s/283160760803/lb')
FONT = 'Inter Display Black'
hexc = A.hexc
cl, sm, mix, terug = A.cl, A.sm, A.mix, A.terug

# stripboek-omlijning voor alle getekende figuren
A.OM = (0.02, 0.02, 0.03, 1.0)
A.LW = 11.0
A.om.__defaults__ = (10.0,)
OM = A.OM
ZW = (0, 0, 0, 1)

JAY = dict(A.JAY, shirt=hexc('#1e1e24'), broek=hexc('#2f4f8f'), huid=hexc('#c0855a'))
GEVANGENE = dict(soort='teller', huid=hexc('#d9a47a'), shirt=hexc('#8d8a7e'), broek=hexc('#d9a47a'), schoen=hexc('#5a4030'))
GEVANGENE2 = dict(GEVANGENE, huid=hexc('#a8714c'), shirt=hexc('#7a776b'), broek=hexc('#a8714c'))
CUBITT = dict(soort='kyran', huid=hexc('#efc3a0'), shirt=hexc('#2f5a46'), broek=hexc('#3a3a42'), schoen=hexc('#2a2020'))
BEWAKER = dict(soort='teller', huid=hexc('#e2b08a'), shirt=hexc('#2c3e6b'), broek=hexc('#2c3e6b'), schoen=hexc('#1c1c22'))


# ------------------------------------------------------------------ stripboek-gereedschap
def _regels(c, s, size, maxw):
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    regels, huidig = [], ''
    for w in s.split():
        test = (huidig + ' ' + w).strip()
        if c.text_extents(test).x_advance > maxw and huidig:
            regels.append(huidig)
            huidig = w
        else:
            huidig = test
    regels.append(huidig)
    return regels


def kader(c, s, t, x=70, y=100, size=60, maxw=820, kl='#ffe26a', hoek=-0.02):
    """Geel vertelkader (zoals 'MEANWHILE…')."""
    if t < 0 or not s:
        return
    regels = _regels(c, s, size, maxw)
    bw = max(c.text_extents(r).x_advance for r in regels) + 60
    bh = len(regels) * size * 1.12 + 44
    sc = terug(t / 0.22)
    c.save()
    c.translate(x + bw / 2, y + bh / 2)
    c.rotate(hoek)
    c.scale(sc, sc)
    c.rectangle(-bw / 2 + 10, -bh / 2 + 12, bw, bh)
    c.set_source_rgba(0, 0, 0, 1)
    c.fill()
    c.rectangle(-bw / 2, -bh / 2, bw, bh)
    c.set_source_rgba(*hexc(kl))
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(8)
    c.stroke()
    for i, r in enumerate(regels):
        e = c.text_extents(r)
        c.move_to(-bw / 2 + 30, -bh / 2 + 22 + i * size * 1.12 + size * 0.82)
        c.set_source_rgba(*ZW)
        c.show_text(r)
    c.restore()


def ballon(c, s, x, y, t, staart=(0, 160), size=56, maxw=640, roep=False):
    if t < 0:
        return
    regels = _regels(c, s, size, maxw)
    bw = max(c.text_extents(r).x_advance for r in regels) + 90
    bh = len(regels) * size * 1.12 + 70
    sc = terug(t / 0.2)
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    c.move_to(-34, bh / 2 - 10)
    c.line_to(staart[0], staart[1])
    c.line_to(34, bh / 2 - 10)
    c.close_path()
    c.set_source_rgba(1, 1, 1, 1)
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(8)
    c.stroke()
    if roep:                                                          # gekartelde schreeuwballon
        n = 22
        for k in range(n + 1):
            a = 2 * PI * k / n
            f = 1.0 if k % 2 == 0 else 0.86
            px, py = math.cos(a) * bw * 0.62 * f, math.sin(a) * bh * 0.72 * f
            (c.move_to if k == 0 else c.line_to)(px, py)
        c.close_path()
    else:
        A.ell(c, 0, 0, bw * 0.58, bh * 0.64)
    c.set_source_rgba(1, 1, 1, 1)
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(8)
    c.stroke()
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    for i, r in enumerate(regels):
        e = c.text_extents(r)
        ry = (i - (len(regels) - 1) / 2) * size * 1.12
        c.move_to(-e.width / 2 - e.x_bearing, ry - e.height / 2 - e.y_bearing)
        c.set_source_rgba(*ZW)
        c.show_text(r)
    c.restore()


def klank(c, s, x, y, t, size=130, kl='#ffd23f', kl2='#e8322b', hoek=-0.12):
    """Klanknabootsing zonder ballon (BAM!, THUD!)."""
    if t < 0 or t > 1.6:
        return
    sc = terug(t / 0.18)
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.scale(sc, sc)
    c.select_font_face(FONT, cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    e = c.text_extents(s)
    x0, y0 = -e.width / 2 - e.x_bearing, -e.height / 2 - e.y_bearing
    c.move_to(x0 + 10, y0 + 12)
    c.text_path(s)
    c.set_source_rgba(0, 0, 0, 1)
    c.fill()
    c.move_to(x0, y0)
    c.text_path(s)
    c.set_source_rgba(0, 0, 0, 1)
    c.set_line_width(size * 0.14)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke_preserve()
    g = cairo.LinearGradient(0, y0 - size, 0, y0)
    g.add_color_stop_rgba(0, *hexc(kl))
    g.add_color_stop_rgba(1, *hexc(kl2))
    c.set_source(g)
    c.fill()
    c.restore()


def actielijnen(c, x, y, u, kl=(1, 1, 1, 0.55), n=30, r0=420):
    rng = np.random.default_rng(int(u * 12))
    for k in range(n):
        a = k * 2 * PI / n + rng.uniform(-0.05, 0.05)
        c.move_to(x + math.cos(a) * r0, y + math.sin(a) * r0)
        c.line_to(x + math.cos(a) * 2200, y + math.sin(a) * 2200)
    c.set_source_rgba(*kl)
    c.set_line_width(9)
    c.stroke()


def snelheidslijnen(c, u, kl=(1, 1, 1, 0.6), richting=1):
    rng = np.random.default_rng(5)
    for k in range(26):
        y = rng.uniform(300, 1800)
        L = rng.uniform(150, 500)
        x = (rng.uniform(0, W + 600) - u * 2400 * richting) % (W + 600) - 300
        c.move_to(x, y)
        c.line_to(x + L, y)
    c.set_source_rgba(*kl)
    c.set_line_width(7)
    c.stroke()


_HT = {}


def raster(c, kl, stip, ruimte=26):
    key = (kl, stip, ruimte)
    if key not in _HT:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        halftoon(cairo.Context(s), kl, stip, ruimte)
        _HT[key] = s
    c.set_source_surface(_HT[key], 0, 0)
    c.paint()


def paneel(c):
    c.rectangle(18, 18, W - 36, H - 36)
    c.set_source_rgba(*ZW)
    c.set_line_width(24)
    c.stroke()


def schud(c, t, k=20, duur=0.35):
    if 0 <= t < duur:
        f = (1 - t / duur) * k
        c.translate(math.sin(t * 95) * f, math.cos(t * 71) * f)


def flits(c, a, kl=(1, 1, 1)):
    if a > 0:
        c.set_source_rgba(*kl, cl(a))
        c.paint()


def zweet_druppels(c, x, y, u, n=4):
    for k in range(n):
        f = (u * 1.6 + k / n) % 1
        px = x + (k - n / 2) * 50 + math.sin(k * 3) * 20
        py = y + f * 220
        c.move_to(px, py - 24)
        c.curve_to(px - 14, py - 2, px - 10, py + 12, px, py + 12)
        c.curve_to(px + 10, py + 12, px + 14, py - 2, px, py - 24)
        c.close_path()
        c.set_source_rgba(0.62, 0.86, 1, 1 - f)
        c.fill_preserve()
        c.set_source_rgba(0, 0, 0, 1 - f)
        c.set_line_width(4)
        c.stroke()


# ------------------------------------------------------------------ decors
def loopband_modern(c, x, y, s, u, snel=1.0, scherm='10:00'):
    """Moderne loopband in zijaanzicht; (x,y) = midden van de band."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    A.rr(c, -330, -10, 660, 70, 30)
    A.om(c, hexc('#3a3d46'))
    A.rr(c, -310, -24, 620, 26, 12)
    A.om(c, hexc('#1b1c20'))
    off = (u * 400 * snel) % 60
    for k in range(12):
        xx = -300 + (k * 60 + off) % 600
        A.lijn(c, (xx, -16), (xx + 14, -16), 4, (0.4, 0.4, 0.45, 1))
    A.buis(c, [(260, -10), (300, -420)], 34, hexc('#5a5f6b'))
    A.rr(c, 200, -520, 220, 120, 20)
    A.om(c, hexc('#2a2c33'))
    A.rr(c, 222, -500, 176, 80, 10)
    A.om(c, hexc('#183a2a'), 5)
    A.tekst(c, scherm, 310, -460, 46, (0.45, 1, 0.55, 1), FONT)
    A.buis(c, [(300, -360), (60, -380)], 22, hexc('#5a5f6b'))
    c.restore()


def sportschool(c, u, tint='#ffb347', stip='#ff9a2e'):
    raster(c, tint, stip)
    c.rectangle(-20, 1480, W + 40, H)
    c.set_source_rgba(*hexc('#8a6a5a'))
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(10)
    c.stroke()
    for k in range(3):                                               # ramen
        A.rr(c, 80 + k * 330, 520, 260, 380, 16)
        A.om(c, hexc('#cdeeff'))
        A.lijn(c, (210 + k * 330, 520), (210 + k * 330, 900), 9, ZW)
    A.rr(c, 60, 1330, 360, 26, 8)                                    # halterrek
    A.om(c, hexc('#5a5f6b'))
    for k in range(4):
        A.ell(c, 100 + k * 90, 1300, 30, 30)
        A.om(c, hexc('#e8322b') if k % 2 else hexc('#2c3e6b'))
    A.tekst(c, 'GYM', 900, 1000, 90, ZW, FONT)


def gevangenis_buiten(c):
    raster(c, '#7d8aa0', '#6a778d')
    c.rectangle(-20, 700, W + 40, 900)
    c.set_source_rgba(*hexc('#9a9184'))
    c.fill()
    rng = np.random.default_rng(3)
    for r in range(700, 1600, 80):
        off = 0 if (r // 80) % 2 else 70
        for x in range(-off, W, 140):
            A.rr(c, x + 3, r + 3, 134, 74, 6)
            c.set_source_rgba(*hexc('#8a8174' if rng.random() < 0.5 else '#a39a8c'))
            c.fill_preserve()
            c.set_source_rgba(*ZW)
            c.set_line_width(4)
            c.stroke()
    for x in range(0, W, 120):                                       # kantelen
        c.rectangle(x, 640, 70, 70)
        c.set_source_rgba(*hexc('#9a9184'))
        c.fill_preserve()
        c.set_source_rgba(*ZW)
        c.set_line_width(6)
        c.stroke()
    c.move_to(340, 1600)
    c.line_to(340, 1050)
    c.curve_to(340, 880, 740, 880, 740, 1050)
    c.line_to(740, 1600)
    c.close_path()
    c.set_source_rgba(*hexc('#3a2a20'))
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(12)
    c.stroke()
    for k in range(6):
        A.lijn(c, (380 + k * 64, 960), (380 + k * 64, 1600), 12, (0.12, 0.12, 0.14, 1))
    A.tekst(c, 'H.M. GAOL', 540, 820, 64, ZW, FONT)
    c.rectangle(-20, 1600, W + 40, H)
    c.set_source_rgba(*hexc('#6a5f55'))
    c.fill()


def cel_binnen(c, tint='#9a8f84', stip='#867b70'):
    raster(c, tint, stip)
    A.rr(c, 720, 260, 240, 260, 16)
    A.om(c, hexc('#dfeef0'))
    for k in range(4):
        A.lijn(c, (750 + k * 60, 260), (750 + k * 60, 520), 14, ZW)
    c.rectangle(-20, 1560, W + 40, H)
    c.set_source_rgba(*hexc('#6a5f55'))
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(10)
    c.stroke()


def grote_trommel(c, u, x0=40, x1=1040, y=1250, R=330, snel=1.0):
    """Tredmolen vooraanzicht: lange trommel met treden die naar beneden draaien."""
    c.save()
    c.rectangle(x0, y - R, x1 - x0, 2 * R)
    c.clip()
    c.set_source_rgba(*hexc('#a8743f'))
    c.paint()
    for k in range(-1, 12):
        a = (k / 12 + (u * 0.35 * snel) % (1 / 12)) * PI - PI / 2
        yy = y + math.sin(a) * R
        dikte = max(4, math.cos(a) * 46)
        c.rectangle(x0, yy - dikte / 2, x1 - x0, dikte)
        c.set_source_rgba(*hexc('#c98a4a'))
        c.fill_preserve()
        c.set_source_rgba(*ZW)
        c.set_line_width(5)
        c.stroke()
    g = cairo.LinearGradient(0, y - R, 0, y + R)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.45)
    g.add_color_stop_rgba(0.45, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    c.set_source(g)
    c.paint()
    c.restore()
    c.rectangle(x0, y - R, x1 - x0, 2 * R)
    c.set_source_rgba(*ZW)
    c.set_line_width(12)
    c.stroke()


def schotten(c, xs, y, R):
    for x in xs:
        c.rectangle(x - 14, y - R - 520, 28, 560)
        c.set_source_rgba(*hexc('#7a5233'))
        c.fill_preserve()
        c.set_source_rgba(*ZW)
        c.set_line_width(7)
        c.stroke()
    A.buis(c, [(20, y - R - 380), (W - 20, y - R - 380)], 26, hexc('#9a6c45'))


def hoge_hoed(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    A.ell(c, 0, 0, 130, 26)
    A.om(c, hexc('#1c1c22'))
    A.rr(c, -80, -190, 160, 190, 10)
    A.om(c, hexc('#1c1c22'))
    c.rectangle(-80, -50, 160, 26)
    c.set_source_rgba(*hexc('#7a2a2a'))
    c.fill()
    c.restore()


def bakkebaarden(c, x, y, s):
    for side in (-1, 1):
        A.ell(c, x + side * 92 * s, y + 10 * s, 22 * s, 54 * s)
        A.om(c, hexc('#7a4a2a'), 6)


def klok(c, x, y, R, uren):
    A.ell(c, x, y, R, R)
    A.om(c, hexc('#fff3c4'), 12)
    for k in range(12):
        a = k * PI / 6
        A.lijn(c, (x + math.cos(a) * R * 0.78, y + math.sin(a) * R * 0.78),
               (x + math.cos(a) * R * 0.9, y + math.sin(a) * R * 0.9), 9, ZW)
    a = -PI / 2 + uren * PI / 6
    A.lijn(c, (x, y), (x + math.cos(a) * R * 0.5, y + math.sin(a) * R * 0.5), 18, ZW)
    a = -PI / 2 + uren * 2 * PI
    A.lijn(c, (x, y), (x + math.cos(a) * R * 0.78, y + math.sin(a) * R * 0.78), 11, hexc('#e8322b'))
    A.ell(c, x, y, 16, 16)
    c.set_source_rgba(*ZW)
    c.fill()


def papier(c, x, y, w, h, hoek=0.0, kl='#fbf3dc'):
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.rectangle(-w / 2 + 14, -h / 2 + 16, w, h)
    c.set_source_rgba(0, 0, 0, 1)
    c.fill()
    c.rectangle(-w / 2, -h / 2, w, h)
    c.set_source_rgba(*hexc(kl))
    c.fill_preserve()
    c.set_source_rgba(*ZW)
    c.set_line_width(9)
    c.stroke()
    c.restore()


def stempel(c, s, x, y, t, hoek=-0.2, kl='#e8322b', size=120):
    if t < 0:
        return
    sc = mix(2.2, 1.0, sm(t / 0.14))
    a = cl(t / 0.08)
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.scale(sc, sc)
    c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    e = c.text_extents(s)
    bw, bh = e.width + 70, size + 50
    A.rr(c, -bw / 2, -bh / 2, bw, bh, 18)
    c.set_source_rgba(*hexc(kl)[:3], a)
    c.set_line_width(14)
    c.stroke()
    c.move_to(-e.width / 2 - e.x_bearing, -e.height / 2 - e.y_bearing)
    c.set_source_rgba(*hexc(kl)[:3], a)
    c.show_text(s)
    c.restore()


def jay(c, x, y, s, u, **kw):
    p = dict(mond='grijns', ogen=(1, -0.3), wenk=0.3)
    p.update(kw)
    return A.pop(c, x, y, s, JAY, p, u)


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
            A.camera(c, 1 + 0.07 * (1 - sm(u / 0.2)))
        getattr(self, f's{nr}')(c, u, self.d[nr - 1])
        c.restore()
        paneel(c)
        return s

    # 1 — hook: sportschool → tralies slaan dicht
    def s1(self, c, u, d):
        tit = self.e(1, 'it', 0.54)
        tp = self.e(1, 'punish', 0.72)
        c.save()
        schud(c, u - tp, 30, 0.45)
        sportschool(c, u)
        actielijnen(c, 540, 1100, u, (1, 1, 1, 0.35))
        loopband_modern(c, 520, 1560, 1.15, u, 1.4, '6.5 KM/H')
        jay(c, 500, 1535, 0.92, u, **A.lopen(u, 1.6), mond='grijns', ogen=(1, -0.2), wenk=0.4)
        val = sm((u - tp + 0.15) / 0.15)
        if val > 0:                                                     # tralies vallen
            yy = mix(-1900, 0, val)
            for k in range(8):
                x = 70 + k * 135
                A.buis(c, [(x, yy - 40), (x, yy + 1880)], 34, hexc('#3a3d46'))
            A.buis(c, [(20, yy + 260), (W - 20, yy + 260)], 30, hexc('#3a3d46'))
            A.buis(c, [(20, yy + 1500), (W - 20, yy + 1500)], 30, hexc('#3a3d46'))
        klank(c, 'SLAM!', 540, 1000, u - tp, 190)
        c.restore()
        kader(c, "THE TREADMILL WASN'T INVENTED FOR EXERCISE…" if u < tit else '…IT WAS MADE TO PUNISH PRISONERS',
              u - 0.05 if u < tit else u - tit, size=56)

    # 2 — Jay haat de loopband
    def s2(self, c, u, d):
        tc = self.e(2, 'calls', 0.6)
        z = mix(1.0, 1.2, sm(u / d))
        c.save()
        A.camera(c, z, 520, 1100)
        sportschool(c, u, '#ffcf6b', '#ffb83e')
        loopband_modern(c, 520, 1560, 1.15, u, 1.0, '10:00')
        jay(c, 500, 1535, 0.92, u, **A.lopen(u, 1.1), mond='hmm' if u < tc else 'open', ogen=(0.2, 0.6),
            wenk=-0.6, zweet=u)
        zweet_druppels(c, 560, 780, u)
        c.restore()
        kader(c, 'JAY HATES THE TREADMILL.', u - 0.05)
        ballon(c, 'THIS IS TORTURE!', 560, 520, u - tc, (-80, 230), 64, 640, roep=True)

    # 3 — sneller en sneller → draaikolk
    def s3(self, c, u, d):
        tf = self.e(3, 'faster', 0.35)
        f = sm(u / d)
        c.save()
        schud(c, (u * 7) % 0.35, 10 * f, 0.35)
        raster(c, '#ff8a5b', '#ff6a3a')
        snelheidslijnen(c, u * (1 + 3 * f))
        kmh = 6.5 + 60 * f ** 2
        loopband_modern(c, 520, 1560, 1.15, u, 1 + 10 * f, f'{kmh:.0f} KM/H')
        jay(c, 500, 1535 - 30 * f, 0.92, u, **A.lopen(u, 1.5 + 3 * f), mond='open', ogen=(0, -0.9), wenk=-0.8,
            zweet=u * 3)
        A.portaal(c, 540, 1100, u - d + 1.0, 1100)
        c.restore()
        klank(c, 'WHOOSH!', 560, 520, u - tf, 160, '#9ff0ff', '#3aa0ff', -0.08)
        flits(c, sm((u - d + 0.2) / 0.2))

    # 4 — Engeland, 1818
    def s4(self, c, u, d):
        land = 0.4
        c.save()
        schud(c, u - land, 24, 0.35)
        gevangenis_buiten(c)
        f = cl(u / land)
        y = mix(-300, 1790, f * f) if u < land else 1790
        jay(c, 540, y, 0.95, u, mond='oh', ogen=(0, -0.8), wenk=-0.5,
            armen=((2.6, 0.2), (2.6, 0.2)) if u < land else ((0.5, 0.4), (0.5, 0.4)),
            sterren=u if u > land else 0)
        c.restore()
        klank(c, 'THUD!', 760, 1450, u - land, 140)
        kader(c, 'ENGLAND, 1818', u - 0.05, size=70)
        flits(c, 1 - u / 0.2)

    # 5 — William Cubitt
    def s5(self, c, u, d):
        ti = self.e(5, 'idea', 0.5)
        raster(c, '#8fd17f', '#76bd66')
        actielijnen(c, 540, 900, u, (1, 1, 1, 0.3), 24, 300)
        papier(c, 760, 1380, 420, 340, 0.08, '#cfe3ff')
        c.save()
        c.translate(760, 1380)
        c.rotate(0.08)
        A.ell(c, 0, 0, 110, 110)
        c.set_source_rgba(0.1, 0.3, 0.7, 1)
        c.set_line_width(6)
        c.stroke()
        for k in range(12):
            a = k * PI / 6 + u
            A.lijn(c, (0, 0), (math.cos(a) * 110, math.sin(a) * 110), 4, (0.1, 0.3, 0.7, 1))
        A.tekst(c, 'PLAN', 0, -140, 40, (0.1, 0.3, 0.7, 1), FONT)
        c.restore()
        A.pop(c, 330, 1760, 1.0, CUBITT, dict(armen=((0.3, 0.3), (2.6 if u > ti else 1.4, -0.4)), mond='grijns',
                                               ogen=(1, -0.4), wenk=0.7, bob=math.sin(u * 3) * 3), u)
        bakkebaarden(c, 330, 1060, 1.0)
        hoge_hoed(c, 330, 975, 1.0)
        if u > ti:
            klank(c, 'IDEA!', 650, 640, u - ti, 150, '#fff27a', '#ffb000', 0.1)
        kader(c, 'WILLIAM CUBITT, ENGINEER', u - 0.05)

    # 6 — de tredmolen
    def s6(self, c, u, d):
        tn = self.e(6, 'never', 0.67)
        cel_binnen(c)
        grote_trommel(c, u, 40, 1040, 1380, 300)
        xs = (180, 400, 680, 900)
        schotten(c, (290, 540, 790), 1380, 300)
        for i, x in enumerate(xs):
            st = GEVANGENE if i % 2 else GEVANGENE2
            p = dict(A.lopen(u + i * 0.3, 0.9), mond='plat', ogen=(0, 0.5), wenk=-0.3)
            p['armen'] = ((2.9, 0.0), (2.9, 0.0))
            A.pop(c, x, 1120 + 10 * math.sin(u * 6 + i), 0.62, st, p, u)
        kader(c, 'A GIANT WHEEL WITH STEPS', u - 0.05)
        if u > tn:
            kader(c, '…THAT GOES NOWHERE.', u - tn, 70, 1740, 56, kl='#ffffff', hoek=0.02)

    # 7 — Jay moet erop
    def s7(self, c, u, d):
        tit = self.e(7, 'it', 0.66)
        c.save()
        schud(c, u - tit, 22, 0.3)
        A.camera(c, mix(1.2, 1.35, sm(u / d)), 600, 1250)
        cel_binnen(c, '#c9a0a0', '#b88c8c')
        grote_trommel(c, u, 40, 1040, 1420, 300)
        schotten(c, (330, 750), 1420, 300)
        p = dict(A.lopen(u, 1.0), mond='open', ogen=(-1, -0.4), wenk=-0.8, zweet=u)
        p['armen'] = ((2.9, 0.0), (2.9, 0.0))
        jay(c, 540, 1160, 0.7, u, **p)
        A.pop(c, 930, 1880, 0.75, BEWAKER, dict(kijk=-1, armen=((0.2, 0.2), (1.6, -0.1)), mond='grijns', ogen=(-1, 0),
                                                wenk=0.8), u)
        c.restore()
        ballon(c, 'WAIT, WHAT?!', 330, 230, u - tit + 0.2, (170, 190), 70, 600, roep=True)

    # 8 — tot tien uur per dag
    def s8(self, c, u, d):
        tt = self.e(8, '10', 0.6)
        cel_binnen(c, '#a7b8d6', '#93a6c7')
        grote_trommel(c, u, 40, 1040, 1640, 260, 0.7)
        schotten(c, (330, 750), 1640, 260)
        p = dict(A.lopen(u, 0.6), mond='plat', ogen=(0, 0.8), wenk=-0.9, zweet=u, bob=8)
        p['armen'] = ((2.9, 0.0), (2.9, 0.0))
        jay(c, 540, 1400, 0.7, u, **p)
        uren = mix(0, 10, sm(u / d))
        klok(c, 400, 480, 170, uren)
        A.tekst(c, f'HOUR {max(1, int(uren) + 1 if uren < 9.95 else 10)}', 400, 700, 60, ZW, FONT)
        if u > tt - 0.2:
            klank(c, 'UP TO 10 HOURS!', 540, 150, u - tt + 0.2, 100, '#fff27a', '#ff8a00', -0.04)

    # 9 — graan… of niets
    def s9(self, c, u, d):
        to = self.e(9, 'others', 0.45)
        top = u < to
        raster(c, '#e9d29a' if top else '#b7b2c9', '#dcc07a' if top else '#a39dba')
        tredmolen(c, 300, 1250, 300, u * 1.5, '#c98a4a', '#9a6130', ZW, 11)
        A.buis(c, [(300, 1250), (760, 1250)], 30, hexc('#5a5f6b'))
        if top:
            A.ell(c, 820, 1250, 170, 170)                               # molensteen + graan
            A.om(c, hexc('#a9a196'))
            for k in range(6):
                a = u * 2 + k * PI / 3
                A.lijn(c, (820, 1250), (820 + math.cos(a) * 150, 1250 + math.sin(a) * 150), 6, ZW)
            A.rr(c, 700, 1500, 240, 260, 60)
            A.om(c, hexc('#e8d6a8'))
            A.tekst(c, 'GRAIN', 820, 1640, 50, ZW, FONT)
            kader(c, 'SOME WHEELS GROUND GRAIN…', u - 0.05)
        else:
            A.tekst(c, '???', 860, 1250, 140, ZW, FONT)
            kader(c, '…OTHERS POWERED NOTHING.', u - to)
            klank(c, 'NOTHING.', 560, 600, u - self.e(9, 'nothing', 0.8), 140, '#ffffff', '#c9c4dc', 0.05)

    # 10 — de wet van 1898
    def s10(self, c, u, d):
        te = self.e(10, 'ended', 0.2)
        ty = self.e(10, '1898', 0.63)
        c.save()
        schud(c, u - te, 26, 0.35)
        raster(c, '#e85d5d', '#d64848')
        actielijnen(c, 540, 1000, u, (1, 1, 1, 0.35))
        papier(c, 540, 1000, 700, 900, -0.04)
        c.save()
        c.translate(540, 1000)
        c.rotate(-0.04)
        A.tekst(c, 'PRISON ACT', 0, -330, 76, ZW, FONT)
        A.tekst(c, '1898' if u > ty - 0.1 else '', 0, -230, 70, hexc('#e8322b'), FONT)
        for k in range(9):
            A.lijn(c, (-260, -120 + k * 52), (220 - (k % 3) * 60, -120 + k * 52), 10, (0.5, 0.5, 0.5, 1))
        c.restore()
        stempel(c, 'ENDED', 560, 1050, u - te, -0.22, '#e8322b', 150)
        c.restore()
        jay(c, 860, 1880, 0.7, u, mond='grijns', ogen=(-1, -0.6), wenk=0.6,
            armen=((2.7, 0.1), (2.7, 0.1)), bob=-abs(math.sin(u * 7)) * 30)

    # 11 — het patent van 1913
    def s11(self, c, u, d):
        tt = self.e(11, 'training', 0.75)
        raster(c, '#9ad6e8', '#7cc3d8')
        papier(c, 600, 900, 760, 980, 0.05, '#f4efe2')
        c.save()
        c.translate(600, 900)
        c.rotate(0.05)
        A.tekst(c, 'U.S. PATENT', 0, -390, 64, ZW, FONT)
        A.tekst(c, '1913', 0, -310, 64, hexc('#e8322b'), FONT)
        A.tekst(c, '"TRAINING-MACHINE"', 0, -220, 48, ZW, FONT)
        c.set_source_rgba(0.1, 0.25, 0.6, 1)
        c.set_line_width(6)
        c.rectangle(-240, 60, 480, 40)
        c.stroke()
        c.move_to(200, 60)
        c.line_to(240, -160)
        c.line_to(120, -170)
        c.stroke()
        for k in range(8):
            c.move_to(-220 + k * 60, 80)
            c.line_to(-200 + k * 60, 80)
        c.stroke()
        c.restore()
        jay(c, 240, 1880, 0.85, u, kijk=1, mond='hmm', ogen=(1, -0.5), wenk=-0.6,
            armen=((0.3, 0.3), (1.5, -0.5)))
        if u > tt:
            klank(c, 'FOR TRAINING?!', 560, 1560, u - tt, 110, '#fff27a', '#ff8a00', -0.05)

    # 12 — "exact hetzelfde"
    def s12(self, c, u, d):
        ts = self.e(12, 'same', 0.67)
        sportschool(c, u)
        loopband_modern(c, 520, 1560, 1.15, u, 1.0, '10:00')
        jay(c, 500, 1535, 0.92, u, **A.lopen(u, 1.0), mond='plat', ogen=(0, 0), wenk=-0.2, zweet=u)
        papier(c, 860, 620, 300, 380, 0.08)
        c.save()
        c.translate(860, 620)
        c.rotate(0.08)
        A.tekst(c, 'GYM', 0, -130, 50, ZW, FONT)
        A.tekst(c, 'MEMBERSHIP', 0, -80, 34, ZW, FONT)
        A.tekst(c, '$$$', 0, 10, 90, hexc('#2a8a3a'), FONT)
        A.tekst(c, '/MONTH', 0, 100, 40, ZW, FONT)
        c.restore()
        kader(c, 'AND NOW WE PAY FOR IT.', u - 0.05)
        klank(c, 'SAME. THING.', 440, 440, u - ts, 100, '#ffffff', '#ffd23f', -0.06)

    # 13 — de vraag; loopt terug naar shot 1
    def s13(self, c, u, d):
        c.save()
        A.camera(c, mix(1.0, 1.1, u / d), 540, 1200)
        cel_binnen(c, '#2c2c3a', '#3a3a4c')
        grote_trommel(c, u, 40, 1040, 1500, 300, 0.6)
        schotten(c, (330, 750), 1500, 300)
        p = dict(A.lopen(u, 0.6), mond='hmm', ogen=(1, -0.3), wenk=-0.4, zweet=u)
        p['armen'] = ((2.9, 0.0), (2.9, 0.0))
        jay(c, 540, 1240, 0.7, u, **p)
        c.restore()
        kader(c, 'WOULD YOU HAVE SURVIVED 10 HOURS ON THE WHEEL?', u - 0.05, 70, 180, 66, 880)
        f = sm((u - (d - 0.5)) / 0.45)
        if f > 0:
            c.push_group()
            sportschool(c, u)
            loopband_modern(c, 520, 1560, 1.15, u, 1.4, '6.5 KM/H')
            jay(c, 500, 1535, 0.92, u, **A.lopen(u, 1.6))
            c.pop_group_to_source()
            c.paint_with_alpha(f)


# ------------------------------------------------------------------ pipeline
def voorbereiden():
    tm.MAP = MAP
    sj, duren, ev = tm.voorbereiden()
    tm.schrijf_script(sj, duren, ev)
    return sj, duren, ev


def main():
    A.zorg_voor_font()
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    sj, duren, ev = voorbereiden()
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren), f'= {sum(duren):.1f}s')
    if a.stills:
        from PIL import Image
        sh = Shots(duren, ev)
        STILLS.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.15, 0.45, 0.7, 0.95):
                s = sh.frame(nr, d * fr)
                ims.append(Image.frombuffer('RGBA', (W, H), bytes(s.get_data()), 'raw', 'BGRA', 0, 1)
                           .convert('RGB').resize((360, 640)))
            vel = Image.new('RGB', (360 * 4, 640))
            for k, im in enumerate(ims):
                vel.paste(im, (360 * k, 0))
            vel.save(STILLS / f'shot{nr:02d}.png')
        print('stills klaar')
        return
    (MAP / 'clips').mkdir(exist_ok=True)
    import multiprocessing as mp
    with mp.get_context('spawn').Pool(4, initializer=_init, initargs=(duren, ev)) as pool:
        for nr in nrs:
            n = int(math.ceil(duren[nr - 1] * FPS)) + 3
            pad = MAP / 'clips' / f'{nr:02d}.mp4'
            cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}',
                   '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
                   '-pix_fmt', 'yuv420p', str(pad)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            for buf in pool.imap(_render, [(nr, i) for i in range(n)], chunksize=4):
                proc.stdin.write(buf)
            proc.stdin.close()
            if proc.wait():
                sys.exit('ffmpeg mislukt')
            print(f'  shot {nr:02d} klaar ({n} beelden)', flush=True)
    if not a.geen_montage:
        subprocess.run([sys.executable, str(Path(__file__).parent / 'bouw.py'), str(MAP)], check=True)


_shots = None


def _init(duren, ev):
    global _shots
    tm.MAP = MAP
    _shots = Shots(duren, ev)


def _render(arg):
    nr, i = arg
    return bytes(_shots.frame(nr, i / FPS).get_data())


if __name__ == '__main__':
    main()
