#!/usr/bin/env python3
"""
"Don't touch that: Kyran vs. the Persians" — schuur -> Athene (Socrates) -> Thermopylae -> terug.
Zelf getekend (pycairo) met meer diepte: wazige achtergrondlagen, parallax, nevel en lichtgradering.

  python3 shorts/grieken.py --stills
  python3 shorts/grieken.py
  python3 shorts/grieken.py --shot 10
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import tijdmachine as tm  # noqa: E402
from cobra import (STAAN, catmull, clamp, ellipse, fase, gloed, hexc, kroon, lerp, lijn,  # noqa: E402
                   loop_pose, mixc, nieuw, persoon, rrect, schaduw, smooth, tekst)
from tijdmachine import (GY, KS, KYRAN, aankomst, camera, knop_pos, machine, meter,  # noqa: E402
                         vertrek, vignet)

W, H, FPS = 1080, 1920, 30
MAP = Path(__file__).parent / 'grieken'
PI = math.pi
LW = W + 600                    # laagbreedte (ruimte voor parallax)

SPARTAAN = dict(KYRAN, huid=hexc('#c48b5c'), huid_d=hexc('#a06c42'), shirt=hexc('#b98a3e'), shirt_d=hexc('#8f6528'),
                broek=hexc('#9b1f1f'), broek_d=hexc('#7a1616'), schoen=hexc('#5b3b22'), haar=hexc('#2a1d14'),
                lang=False)
PERZ = dict(KYRAN, huid=hexc('#bf8a62'), huid_d=hexc('#9c6a45'), shirt=hexc('#d8b04a'), shirt_d=hexc('#b08a30'),
            broek=hexc('#3b2d6e'), broek_d=hexc('#2c2154'), schoen=hexc('#4a3322'), haar=hexc('#151010'), lang=True)
SOCRATES = dict(KYRAN, huid=hexc('#d2a07a'), huid_d=hexc('#b07e58'), shirt=hexc('#ebe3cf'), shirt_d=hexc('#cfc4aa'),
                broek=hexc('#ebe3cf'), broek_d=hexc('#cfc4aa'), schoen=hexc('#c99a72'), haar=hexc('#b9b4aa'),
                lang=False)
ATHEENS = [hexc(k) for k in ('#e9e1cc', '#c9b27c', '#8aa1c9', '#b0563f', '#d8c48a', '#7d9a6a')]


# ------------------------------------------------------------------ diepte-gereedschap
def laag(fn, f=1):
    """Teken een laag (LW x H) op 1/f resolutie: f>1 geeft een zachte, wazige achtergrond."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(LW / f), int(H / f))
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    c.scale(1 / f, 1 / f)
    fn(c)
    return s, f


def plak_laag(ctx, lg, pan, par, alfa=1.0):
    s, f = lg
    ctx.save()
    ctx.translate(-300 + pan * par, 0)
    ctx.scale(f, f)
    ctx.set_source_surface(s, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
    ctx.paint_with_alpha(alfa)
    ctx.restore()


def nevel(ctx, y0, y1, kl, a):
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, *kl[:3], 0)
    g.add_color_stop_rgba(0.6, *kl[:3], a)
    g.add_color_stop_rgba(1, *kl[:3], a * 0.6)
    ctx.set_source(g)
    ctx.rectangle(-800, y0, LW + 1600, y1 - y0)
    ctx.fill()


def gradeer(ctx, lx, ly, kl, a, donker=0.0):
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT)
    g = cairo.RadialGradient(lx, ly, 50, lx, ly, 1500)
    g.add_color_stop_rgba(0, *kl[:3], a)
    g.add_color_stop_rgba(1, 0, 0, 0, a * 0.6 + donker)
    ctx.set_source(g)
    ctx.paint()
    ctx.restore()


def berg(c, y, amp, seed, top, voet, freq=1.0, x0=-400, x1=LW + 400, bodem=H + 200, ruw=True):
    rng = np.random.default_rng(seed)
    fz = rng.uniform(0, 6, 4)
    pts = []
    for x in range(x0, x1 + 30, 24):
        yy = y - amp * (0.55 * math.sin(x / 300 * freq + fz[0]) + 0.3 * math.sin(x / 120 * freq + fz[1])
                        + 0.15 * math.sin(x / 41 * freq + fz[2]))
        pts.append((x, yy))
    top_y = min(p[1] for p in pts)
    c.move_to(x0, bodem)
    for p in pts:
        c.line_to(*p)
    c.line_to(x1, bodem)
    c.close_path()
    g = cairo.LinearGradient(0, top_y, 0, y + amp * 0.6)
    g.add_color_stop_rgba(0, *top)
    g.add_color_stop_rgba(1, *voet)
    c.set_source(g)
    c.fill()
    if ruw:                                       # lichte graat-accenten (zonkant)
        c.set_source_rgba(1, 1, 1, 0.12)
        c.set_line_width(3)
        for i in range(0, len(pts) - 3, 3):
            if pts[i + 1][1] < pts[i][1]:
                c.move_to(*pts[i])
                c.line_to(pts[i][0] + 10, pts[i][1] + 40)
        c.stroke()


def zuil(c, x, yt, yb, w, kl=None, kap=True):
    kl = kl or hexc('#ece4d2')
    g = cairo.LinearGradient(x - w / 2, 0, x + w / 2, 0)
    g.add_color_stop_rgba(0, *mixc(kl, (0.4, 0.35, 0.3, 1), 0.45))
    g.add_color_stop_rgba(0.35, *kl)
    g.add_color_stop_rgba(0.55, *mixc(kl, (1, 1, 1, 1), 0.3))
    g.add_color_stop_rgba(1, *mixc(kl, (0.3, 0.25, 0.2, 1), 0.55))
    c.set_source(g)
    c.move_to(x - w * 0.5, yb)
    c.line_to(x - w * 0.42, yt)
    c.line_to(x + w * 0.42, yt)
    c.line_to(x + w * 0.5, yb)
    c.close_path()
    c.fill()
    c.set_source_rgba(0, 0, 0, 0.12)
    c.set_line_width(max(1, w * 0.04))
    for k in (-0.25, 0, 0.25):
        c.move_to(x + k * w, yb)
        c.line_to(x + k * w * 0.85, yt)
    c.stroke()
    if kap:
        c.set_source_rgba(*mixc(kl, (1, 1, 1, 1), 0.15))
        rrect(c, x - w * 0.65, yt - w * 0.3, w * 1.3, w * 0.3, w * 0.06)
        c.fill()
        c.set_source_rgba(*mixc(kl, (0, 0, 0, 1), 0.15))
        rrect(c, x - w * 0.6, yb, w * 1.2, w * 0.22, w * 0.05)
        c.fill()


def huisje(c, x, y, w, h, rng, waas=0.0):
    muur = mixc(hexc(['#efe6d2', '#e6d6b4', '#f2ece0', '#dcc9a6'][rng.integers(4)]), hexc('#c9c6d6'), waas)
    dak = mixc(hexc(['#b5523a', '#a8472f', '#c2653f'][rng.integers(3)]), hexc('#c9c6d6'), waas)
    zij = w * 0.35
    c.set_source_rgba(*mixc(muur, (0.3, 0.25, 0.25, 1), 0.3))
    c.move_to(x + w, y)
    c.line_to(x + w + zij, y - zij * 0.5)
    c.line_to(x + w + zij, y - h - zij * 0.5)
    c.line_to(x + w, y - h)
    c.close_path()
    c.fill()
    c.set_source_rgba(*muur)
    c.rectangle(x, y - h, w, h)
    c.fill()
    c.set_source_rgba(*dak)
    c.move_to(x - 4, y - h)
    c.line_to(x + w * 0.5, y - h - w * 0.28)
    c.line_to(x + w + zij, y - h - zij * 0.5 - w * 0.1)
    c.line_to(x + w + 4, y - h)
    c.close_path()
    c.fill()
    if w > 30:
        c.set_source_rgba(0.2, 0.15, 0.12, 0.6 * (1 - waas))
        c.rectangle(x + w * 0.4, y - h * 0.55, w * 0.18, h * 0.55)
        c.fill()


def parthenon(c, x, y, s, kleur=True):
    """x,y = linksonder van het platform; s = schaal."""
    marmer = hexc('#efe8d8')
    for k in range(3):                                           # treden
        c.set_source_rgba(*mixc(marmer, (0.4, 0.38, 0.35, 1), 0.12 + k * 0.08))
        c.rectangle(x - k * 8 * s, y - 14 * s * (3 - k), 560 * s + k * 16 * s, 14 * s)
        c.fill()
    yb = y - 42 * s
    yt = yb - 170 * s
    c.set_source_rgba(0.35, 0.3, 0.28, 0.8)                     # donker interieur achter de zuilen
    c.rectangle(x + 10 * s, yt, 540 * s, yb - yt)
    c.fill()
    for k in range(12):
        zuil(c, x + 25 * s + k * 46.5 * s, yt, yb, 26 * s, marmer, kap=True)
    # hoofdgestel
    c.set_source_rgba(*marmer)
    c.rectangle(x - 6 * s, yt - 26 * s, 572 * s, 20 * s)
    c.fill()
    fr = hexc('#2f5fa8') if kleur else hexc('#e2dccb')
    c.set_source_rgba(*fr)
    c.rectangle(x - 6 * s, yt - 52 * s, 572 * s, 26 * s)
    c.fill()
    for k in range(24):                                          # triglyfen
        c.set_source_rgba(*(hexc('#1f2f5a') if kleur else hexc('#cfc8b6')))
        c.rectangle(x + k * 24 * s, yt - 50 * s, 9 * s, 22 * s)
        c.fill()
    c.set_source_rgba(*(hexc('#b8322a') if kleur else hexc('#e6e0cf')))
    c.rectangle(x - 6 * s, yt - 60 * s, 572 * s, 8 * s)
    c.fill()
    # dak / fronton (zijaanzicht: lage dakrand)
    c.set_source_rgba(*(hexc('#b8322a') if kleur else marmer))
    c.move_to(x - 14 * s, yt - 60 * s)
    c.line_to(x + 280 * s, yt - 120 * s)
    c.line_to(x + 574 * s, yt - 60 * s)
    c.close_path()
    c.fill()
    c.set_source_rgba(*(hexc('#3a6fc0') if kleur else hexc('#e2dccb')))
    c.move_to(x + 30 * s, yt - 64 * s)
    c.line_to(x + 280 * s, yt - 112 * s)
    c.line_to(x + 530 * s, yt - 64 * s)
    c.close_path()
    c.fill()
    if kleur:                                                    # beschilderde beelden in het fronton
        for k in range(9):
            hx = x + 120 * s + k * 40 * s
            hh = (30 - abs(k - 4) * 5) * s
            c.set_source_rgba(*[hexc('#e6c37a'), hexc('#c8452f'), hexc('#efe8d8')][k % 3])
            rrect(c, hx, yt - 66 * s - hh, 16 * s, hh, 5 * s)
            c.fill()
    for k in range(13):                                          # dakpannen-randje
        c.set_source_rgba(*hexc('#a8472f'))
        ellipse(c, x + k * 44 * s, yt - 61 * s, 7 * s, 4 * s)
        c.fill()


def akropolis(c, kleur):
    rng = np.random.default_rng(31)
    # rots: brede voet die overloopt in de stad (niet zwevend)
    pts = [(260, 1330), (330, 1150), (420, 1000), (470, 860), (520, 760), (640, 720), (1100, 715), (1230, 740),
           (1290, 830), (1360, 960), (1440, 1120), (1560, 1330)]
    catmull(c, pts, closed=False)
    c.line_to(1560, 1400)
    c.line_to(260, 1400)
    c.close_path()
    g = cairo.LinearGradient(0, 700, 0, 1330)
    g.add_color_stop_rgba(0, *hexc('#d9c7a2'))
    g.add_color_stop_rgba(0.5, *hexc('#b59c74'))
    g.add_color_stop_rgba(1, *hexc('#8f7a5c'))
    c.set_source(g)
    c.fill()
    c.set_source_rgba(0.35, 0.28, 0.2, 0.25)                    # rotsschaduw aan de schaduwkant
    catmull(c, [(1100, 715), (1230, 740), (1290, 830), (1360, 960), (1440, 1120), (1560, 1330), (1300, 1330),
                (1200, 1000), (1150, 800)])
    c.fill()
    c.set_line_width(3)
    for _ in range(40):                                          # gesteentelagen
        x = rng.uniform(380, 1400)
        y = rng.uniform(780, 1250)
        c.set_source_rgba(0.3, 0.24, 0.18, 0.18)
        c.move_to(x, y)
        c.line_to(x + rng.uniform(40, 120), y + rng.uniform(-6, 6))
        c.stroke()
    for _ in range(45):                                          # struikjes op de helling
        x = rng.uniform(330, 1450)
        y = rng.uniform(900, 1300)
        c.set_source_rgba(*hexc('#6f7f4a', 0.9))
        ellipse(c, x, y, rng.uniform(6, 14), rng.uniform(5, 9))
        c.fill()
    # muur op de rand
    c.set_source_rgba(*hexc('#c9b38a'))
    c.rectangle(500, 735, 780, 30)
    c.fill()
    parthenon(c, 700, 730, 0.9, kleur)
    # Erechtheion (klein) en Athena-beeld
    c.set_source_rgba(*hexc('#e9e1cc'))
    c.rectangle(560, 640, 110, 90)
    c.fill()
    for k in range(4):
        zuil(c, 575 + k * 27, 650, 730, 12, hexc('#efe8d8'), kap=False)
    c.set_source_rgba(*hexc('#b07a3a'))
    rrect(c, 1180, 560, 16, 170, 6)
    c.fill()
    ellipse(c, 1188, 552, 12, 12)
    c.fill()
    gloed(c, 1190, 560, 40, (1, 0.9, 0.6), 0.6)


# ------------------------------------------------------------------ figuren
def helm(ctx, hoofd, s, kijk, kam=True):
    hx, hy = hoofd
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(s * kijk, s)
    g = cairo.LinearGradient(-40, -40, 40, 40)
    g.add_color_stop_rgba(0, *hexc('#f0c66a'))
    g.add_color_stop_rgba(0.5, *hexc('#b9832e'))
    g.add_color_stop_rgba(1, *hexc('#6e4612'))
    ctx.set_source(g)
    ctx.move_to(-38, 10)
    ctx.curve_to(-44, -40, 30, -52, 40, -10)
    ctx.line_to(42, 30)
    ctx.line_to(30, 44)
    ctx.line_to(18, 22)
    ctx.line_to(10, 40)
    ctx.line_to(-30, 40)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0.08, 0.05, 0.03, 0.95)                 # oogspleet
    ctx.move_to(8, -6)
    ctx.line_to(40, -6)
    ctx.line_to(40, 2)
    ctx.line_to(26, 2)
    ctx.line_to(24, 24)
    ctx.line_to(18, 24)
    ctx.line_to(16, 2)
    ctx.line_to(8, 2)
    ctx.close_path()
    ctx.fill()
    if kam:
        ctx.set_source_rgba(*hexc('#4a2a1a'))
        rrect(ctx, -6, -52, 10, 14, 3)
        ctx.fill()
        ctx.move_to(-62, -30)
        ctx.curve_to(-50, -100, 40, -110, 52, -40)
        ctx.curve_to(30, -78, -36, -74, -48, -26)
        ctx.close_path()
        ctx.set_source_rgba(*hexc('#b3241e'))
        ctx.fill()
        ctx.set_source_rgba(*hexc('#7a1410'))
        ctx.set_line_width(2.5)
        for k in range(10):
            a = PI + 0.3 + k * 0.25
            ctx.move_to(-5 + math.cos(a) * 48, -34 + math.sin(a) * 50)
            ctx.line_to(-5 + math.cos(a) * 62, -34 + math.sin(a) * 64)
        ctx.stroke()
    ctx.restore()


def hoplon(ctx, x, y, r, kijk=1, pijlen=0, seed=0, licht=1.0):
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r * 1.05)
    g.add_color_stop_rgba(0, *hexc('#f6d27a'))
    g.add_color_stop_rgba(0.6, *hexc('#b9832e'))
    g.add_color_stop_rgba(1, *hexc('#5e3a10'))
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ellipse(ctx, x + 8, y + 10, r, r)
    ctx.fill()
    ctx.set_source(g)
    ellipse(ctx, x, y, r, r)
    ctx.fill()
    g2 = cairo.RadialGradient(x - r * 0.3, y - r * 0.35, r * 0.05, x, y, r * 0.85)
    g2.add_color_stop_rgba(0, *hexc('#d23a2e'))
    g2.add_color_stop_rgba(1, *hexc('#7c1612'))
    ctx.set_source(g2)
    ellipse(ctx, x, y, r * 0.84, r * 0.84)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#f0c66a'))                       # lambda
    ctx.set_line_width(r * 0.13)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(x - r * 0.38, y + r * 0.42)
    ctx.line_to(x, y - r * 0.45)
    ctx.line_to(x + r * 0.38, y + r * 0.42)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 0.25 * licht)
    ellipse(ctx, x - r * 0.35, y - r * 0.45, r * 0.25, r * 0.12)
    ctx.fill()
    if pijlen:                                                    # pijlen die in het schild steken
        rng = np.random.default_rng(seed)
        for _ in range(pijlen):
            a = rng.uniform(0, 2 * PI)
            d = rng.uniform(0, 0.75) * r
            px, py = x + math.cos(a) * d, y + math.sin(a) * d
            ang = rng.uniform(-2.6, -2.0) if kijk > 0 else rng.uniform(-1.1, -0.5)
            L = r * rng.uniform(0.7, 1.0)
            ex, ey = px - math.cos(ang) * L, py - math.sin(ang) * L
            lijn(ctx, (px, py), (ex, ey), max(2, r * 0.035), hexc('#4a3420'))
            ctx.set_source_rgba(*hexc('#e8e2d0'))
            ellipse(ctx, ex, ey, r * 0.06, r * 0.035)
            ctx.fill()


def cape(ctx, x, y, s, kijk, t):
    w = 10 * math.sin(t * 2 + x)
    ctx.set_source_rgba(*hexc('#8e1a16'))
    ctx.move_to(x - kijk * 5 * s, y - 300 * s)
    ctx.curve_to(x - kijk * 70 * s, y - 220 * s, x - kijk * (90 + w) * s, y - 120 * s, x - kijk * (95 + w) * s, y - 40 * s)
    ctx.line_to(x - kijk * 20 * s, y - 70 * s)
    ctx.line_to(x - kijk * 0 * s, y - 280 * s)
    ctx.close_path()
    ctx.fill()


def spartaan(ctx, x, y, s, t, kijk=1, p=None, schild=True, pijlen=0, seed=0, speer=True):
    p = p or dict(STAAN, arm=(1.1, 2.6), elleboog=(1.3, 0.5), romp=0.08)
    cape(ctx, x, y, s, kijk, t)
    info = persoon(ctx, x, y, s, p, kijk=kijk, kl=SPARTAAN)
    helm(ctx, info['hoofd'], s, kijk)
    hx, hy = info['hoofd']
    if speer:                                     # speer over de schouder, punt naar voren
        a0 = (x - kijk * 160 * s, hy + 60 * s)
        a1 = (x + kijk * 330 * s, hy - 40 * s)
        lijn(ctx, a0, a1, 7 * s, hexc('#6b4a2a'))
        ctx.set_source_rgba(*hexc('#d8c08a'))
        ctx.move_to(a1[0] + kijk * 40 * s, a1[1] - 4 * s)
        ctx.line_to(a1[0], a1[1] - 10 * s)
        ctx.line_to(a1[0], a1[1] + 6 * s)
        ctx.close_path()
        ctx.fill()
    if schild:
        hoplon(ctx, x + kijk * 48 * s, y - 225 * s, 92 * s, kijk, pijlen, seed)
    return info


def perzisch(ctx, x, y, s, t, kijk=-1, p=None, onsterfelijk=True):
    p = p or loop_pose(t * 9)
    info = persoon(ctx, x, y, s, p, kijk=kijk, kl=PERZ)
    hx, hy = info['hoofd']
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(s * kijk, s)
    ctx.set_source_rgba(*hexc('#efe6d0' if onsterfelijk else '#c9b27c'))       # hoofddoek
    ctx.move_to(-38, 10)
    ctx.curve_to(-46, -50, 34, -58, 38, -16)
    ctx.line_to(36, 30)
    ctx.curve_to(10, 46, -30, 40, -38, 10)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*hexc('#bf8a62'))
    ellipse(ctx, 22, 2, 18, 22)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.04, 0.04, 1)
    ellipse(ctx, 26, -6, 4, 4)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#151010'))                          # baard
    ctx.move_to(8, 14)
    ctx.curve_to(10, 52, 40, 52, 42, 14)
    ctx.close_path()
    ctx.fill()
    ctx.restore()
    # rieten schild + speer
    sx, sy = x + kijk * 55 * s, y - 230 * s
    ctx.set_source_rgba(*hexc('#a7834e'))
    rrect(ctx, sx - 40 * s, sy - 110 * s, 80 * s, 200 * s, 30 * s)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#7a5c32'))
    ctx.set_line_width(2.5 * s)
    for k in range(8):
        ctx.move_to(sx - 38 * s, sy - 90 * s + k * 24 * s)
        ctx.line_to(sx + 38 * s, sy - 90 * s + k * 24 * s)
    ctx.stroke()
    lijn(ctx, (x - kijk * 60 * s, hy + 30 * s), (x + kijk * 260 * s, hy + 10 * s), 7 * s, hexc('#5a3d24'))
    ctx.set_source_rgba(*hexc('#d0d4da'))
    ctx.move_to(x + kijk * 300 * s, hy + 8 * s)
    ctx.line_to(x + kijk * 258 * s, hy + 2 * s)
    ctx.line_to(x + kijk * 258 * s, hy + 18 * s)
    ctx.close_path()
    ctx.fill()
    return info


def socrates(ctx, x, y, s, t, p, kijk=-1):
    info = persoon(ctx, x, y, s, p, kijk=kijk, kl=SOCRATES)
    hx, hy = info['hoofd']
    px, py = info['heup']
    ctx.set_source_rgba(*hexc('#a8794a'))                           # himation (sjaal over de schouder)
    ctx.move_to(px - kijk * 30 * s, py + 10 * s)
    ctx.line_to(px + kijk * 30 * s, py - 10 * s)
    ctx.line_to(hx - kijk * 20 * s, hy + 70 * s)
    ctx.line_to(hx - kijk * 46 * s, hy + 80 * s)
    ctx.close_path()
    ctx.fill()
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(s * kijk, s)
    ctx.set_source_rgba(*hexc('#d2a07a'))                           # kaal hoofd over het haar
    ellipse(ctx, 2, -10, 30, 26)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.25)
    ellipse(ctx, 4, -24, 12, 6)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#d9d4ca'))                           # baard
    ctx.move_to(-6, 8)
    ctx.curve_to(-8, 62, 34, 66, 40, 14)
    ctx.curve_to(30, 26, 10, 24, -6, 8)
    ctx.fill()
    ctx.set_source_rgba(0.1, 0.08, 0.06, 1)
    ellipse(ctx, 20, -6, 4.5, 4.5)
    ctx.fill()
    lijn(ctx, (12, -18), (28, -14), 4, hexc('#9a958c'))
    ctx.set_source_rgba(*hexc('#d2a07a'))
    ellipse(ctx, 34, 4, 9, 8)                                       # stompe neus
    ctx.fill()
    ctx.restore()
    return info


def pijlenregen(ctx, u, start, dichtheid=1.0, richting=-1, seed=3):
    """Pijlen die vanaf rechts in een boog over het beeld vliegen."""
    if u < start:
        return
    rng = np.random.default_rng(seed)
    n = int(260 * dichtheid)
    for i in range(n):
        t0 = start + rng.uniform(0, 3.0)
        per = rng.uniform(1.4, 2.2)
        if u < t0:
            continue
        f = ((u - t0) / per) % 1
        x0, y0 = W + 300 + rng.uniform(0, 600), 900 + rng.uniform(-200, 300)
        x1, y1 = -300 + rng.uniform(-200, 500), 1500 + rng.uniform(-200, 300)
        x = lerp(x0, x1, f)
        y = lerp(y0, y1, f) - 1500 * f * (1 - f) * rng.uniform(0.8, 1.2)
        dx = x1 - x0
        dy = (y1 - y0) - 1500 * (1 - 2 * f)
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        lg = rng.uniform(26, 44)
        ctx.set_source_rgba(0.1, 0.07, 0.05, 0.85)
        ctx.set_line_width(2.2)
        ctx.move_to(x, y)
        ctx.line_to(x - ux * lg, y - uy * lg)
        ctx.stroke()


def stof(ctx, x, y, t, sterkte, seed=1, r=300):
    rng = np.random.default_rng(seed)
    for _ in range(14):
        a = rng.uniform(0, 2 * PI)
        d = rng.uniform(0, r)
        rr = rng.uniform(60, 160)
        ctx.set_source_rgba(0.75, 0.62, 0.45, 0.18 * sterkte)
        ellipse(ctx, x + math.cos(a) * d + 20 * math.sin(t + a), y + math.sin(a) * d * 0.4 - 20 * t, rr, rr * 0.6)
        ctx.fill()


# ------------------------------------------------------------------ shots
class Shots(tm.Shots):
    def __init__(self, duren, ev):
        super().__init__(duren, ev)
        self._lg = {}

    def L(self, naam, fn, f=1):
        if naam not in self._lg:
            self._lg[naam] = laag(fn, f)
        return self._lg[naam]

    # ---------- schuur (perspectief)
    def _schuur(self, c):
        vx, vy = 540, 1080
        g = cairo.LinearGradient(0, 300, 0, 1270)
        g.add_color_stop_rgba(0, *hexc('#4a3424'))
        g.add_color_stop_rgba(1, *hexc('#6e4d33'))
        c.set_source(g)
        c.rectangle(170, 300, 740, 970)
        c.fill()
        for x in range(170, 910, 62):
            c.set_source_rgba(0, 0, 0, 0.18)
            c.rectangle(x, 300, 4, 970)
            c.fill()
        for zij in (-1, 1):                                          # zijwanden
            xb = 170 if zij < 0 else 910
            xe = -400 if zij < 0 else W + 400
            g = cairo.LinearGradient(xb, 0, xe, 0)
            g.add_color_stop_rgba(0, *hexc('#3c2a1d'))
            g.add_color_stop_rgba(1, *hexc('#2a1d14'))
            c.set_source(g)
            c.move_to(xb, 300)
            c.line_to(xe, -500)
            c.line_to(xe, H + 400)
            c.line_to(xb, 1270)
            c.close_path()
            c.fill()
            c.set_source_rgba(0, 0, 0, 0.25)
            c.set_line_width(4)
            for k in range(1, 9):
                f = k / 9
                xx = lerp(xb, xe, f)
                c.move_to(xx, lerp(300, -500, f))
                c.line_to(xx, lerp(1270, H + 400, f))
            c.stroke()
        # raam in de linkerwand
        c.set_source_rgba(*hexc('#cfe8ff'))
        c.move_to(30, 520)
        c.line_to(140, 560)
        c.line_to(140, 820)
        c.line_to(30, 840)
        c.close_path()
        c.fill()
        # vloer
        g = cairo.LinearGradient(0, 1270, 0, H)
        g.add_color_stop_rgba(0, *hexc('#5a4030'))
        g.add_color_stop_rgba(1, *hexc('#2e2118'))
        c.set_source(g)
        c.move_to(170, 1270)
        c.line_to(910, 1270)
        c.line_to(W + 900, H + 300)
        c.line_to(-900, H + 300)
        c.close_path()
        c.fill()
        c.set_source_rgba(0, 0, 0, 0.3)
        c.set_line_width(3)
        for k in range(-8, 9):
            c.move_to(540 + k * 46, 1270)
            c.line_to(540 + k * 300, H + 300)
        c.stroke()
        # werkbank, gereedschap, dozen tegen de achterwand
        c.set_source_rgba(*hexc('#3b2a1d'))
        rrect(c, 200, 1040, 300, 26, 4)
        c.fill()
        lijn(c, (220, 1066), (220, 1268), 14, hexc('#3b2a1d'))
        lijn(c, (480, 1066), (480, 1268), 14, hexc('#3b2a1d'))
        for k, (x, w, h, kl) in enumerate(((620, 90, 70, '#a8794a'), (720, 120, 110, '#8b5e36'), (650, 70, 50, '#c9a46a'))):
            c.set_source_rgba(*hexc(kl))
            rrect(c, x, 1268 - h - (k == 2) * 70, w, h, 4)
            c.fill()
        lijn(c, (260, 520), (260, 760), 8, hexc('#7a5530'))           # schop
        c.set_source_rgba(*hexc('#8a9094'))
        rrect(c, 236, 760, 48, 70, 10)
        c.fill()
        c.set_source_rgba(*hexc('#8a9094'))                           # zaag
        c.move_to(330, 560)
        c.line_to(470, 600)
        c.line_to(470, 640)
        c.line_to(330, 620)
        c.close_path()
        c.fill()

    def schuur(self, ctx, u, licht=1.0):
        tm.plak(ctx, self.bg('schuur', self._schuur), 0, 0)
        # lichtbundel door het raam
        ctx.set_source_rgba(1, 0.95, 0.75, 0.13 * licht)
        ctx.move_to(30, 520)
        ctx.line_to(140, 560)
        ctx.line_to(760, 1600)
        ctx.line_to(380, 1700)
        ctx.close_path()
        ctx.fill()
        rng = np.random.default_rng(2)
        for _ in range(40):
            f = rng.uniform(0, 1)
            x = lerp(80, 570, f) + rng.uniform(-60, 60) + 10 * math.sin(u + f * 9)
            y = lerp(560, 1600, f) + rng.uniform(-40, 40) - (u * 10) % 60
            ctx.set_source_rgba(1, 0.97, 0.85, 0.5 * (0.5 + 0.5 * math.sin(u * 2 + f * 30)))
            ellipse(ctx, x, y, 2.5, 2.5)
            ctx.fill()

    # 1: schuur, hij ziet de knop
    def s1(self, ctx, u, d):
        f = u / d
        ctx.save()
        camera(ctx, lerp(540, 620, f), lerp(1000, 1100, f), lerp(1.0, 1.2, smooth(f)))
        self.schuur(ctx, u)
        machine(ctx, 760, GY, 1.0, u)
        t_stop = self.e(1, 'machine', 0.4)
        hx = lerp(-150, 410, clamp(u / max(t_stop, 0.5)))
        p = loop_pose(u * 6) if u < t_stop else dict(STAAN, hoofd=0.15 * math.sin(u), gezicht='normaal')
        if u > self.e(1, 'every', 0.75):
            p = dict(STAAN, arm=(0.6, 0.1), elleboog=(1.6, 0.2), hoofd=0.05, gezicht='bang')
        else:
            p['gezicht'] = 'blij' if u < t_stop else 'normaal'
        schaduw(ctx, hx, GY, 110)
        info = persoon(ctx, hx, GY, KS, p, kijk=1, kl=KYRAN)
        tm.tekstballon(ctx, info['hoofd'][0] + 70, info['hoofd'][1] - 120, 1.0,
                       fase(u, t_stop + 0.6, t_stop + 0.9))
        ctx.restore()
        gradeer(ctx, 100, 600, (1, 0.9, 0.7), 0.35)
        meter(ctx, 100, u)
        vignet(ctx, 0.65)

    # 2: aarzelen ... drukken
    def s2(self, ctx, u, d):
        tp = self.e(2, 'touches', 0.4)
        tp = max(tp, 0.6)
        bx, by = knop_pos(760, GY, 1.0)
        geduwd = u > tp + 0.3
        schud = math.exp(-(u - tp - 0.3) * 4) if geduwd else 0
        ctx.save()
        camera(ctx, bx - 140, by + 140, lerp(1.9, 2.4, smooth(u / d)), schud, u)
        self.schuur(ctx, u)
        machine(ctx, 760, GY, 1.0, u, druk=1.0 if geduwd else 0.0, gloei=1 + 2 * schud)
        tril = 0.04 * math.sin(u * 30) * (1 - fase(u, tp, tp + 0.3))
        reik = 1.25 + tril - 0.15 * fase(u, 0, tp * 0.6) + 0.55 * fase(u, tp, tp + 0.3)
        p = dict(STAAN, arm=(reik + 0.3, 0.1), elleboog=(0.25 - 0.2 * fase(u, tp, tp + 0.3), 0.3), romp=0.12,
                 gezicht='bang')
        persoon(ctx, 450, GY, KS, p, kijk=1, kl=KYRAN)
        ctx.restore()
        if geduwd:
            ctx.set_source_rgba(0.3, 0.9, 1, 0.3 * schud)
            ctx.paint()
        gradeer(ctx, 100, 600, (1, 0.9, 0.7), 0.3)
        meter(ctx, 100, u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx, 0.6)

    # ---------- Athene
    def _a_bergen(self, c):
        berg(c, 1000, 230, 41, hexc('#b7b3d1'), hexc('#cfc7dc'), 0.7)
        berg(c, 1080, 150, 42, hexc('#a6a3c2'), hexc('#c4bdd4'), 1.0)

    def _a_stad(self, c, kleur):
        rng = np.random.default_rng(43)
        for rij in range(7):                                         # huizen achter en rond de voet van de rots
            y = 1150 + rij * 30
            waas = 0.45 - rij * 0.06
            x = -200 + rng.uniform(0, 40)
            while x < LW + 200:
                w = rng.uniform(40, 80) * (0.7 + rij * 0.06)
                huisje(c, x, y + rng.uniform(-8, 8), w, w * rng.uniform(0.5, 0.8), rng, waas)
                x += w * rng.uniform(1.0, 1.4)
            if rij == 2:
                akropolis(c, kleur)
        nevel(c, 1100, 1330, hexc('#e9dcc6'), 0.25)

    def _a_agora(self, c):
        g = cairo.LinearGradient(0, 1320, 0, H)
        g.add_color_stop_rgba(0, *hexc('#d8c6a2'))
        g.add_color_stop_rgba(1, *hexc('#a48a62'))
        c.set_source(g)
        c.rectangle(-400, 1320, LW + 800, H)
        c.fill()
        c.set_source_rgba(0.35, 0.28, 0.2, 0.25)                    # tegelvoegen in perspectief
        c.set_line_width(2.5)
        for k in range(-20, 21):
            c.move_to(840 + k * 60, 1320)
            c.line_to(840 + k * 260, H + 200)
        for k in range(10):
            y = 1320 + (k ** 1.7) * 9
            c.move_to(-400, y)
            c.line_to(LW + 400, y)
        c.stroke()
        # stoa rechts (zuilen in perspectief)
        for k in range(8):
            f = k / 7
            x = lerp(1140, 1600, f ** 1.3)
            w = lerp(26, 70, f ** 1.3)
            yb = lerp(1330, 1520, f ** 1.3)
            yt = lerp(1060, 700, f ** 1.3)
            zuil(c, x, yt, yb, w)
        c.set_source_rgba(*hexc('#d9cdb2'))
        c.move_to(1120, 1040)
        c.line_to(1700, 640)
        c.line_to(1700, 690)
        c.line_to(1120, 1065)
        c.close_path()
        c.fill()
        c.set_source_rgba(*hexc('#a8472f'))
        c.move_to(1110, 1040)
        c.line_to(1700, 600)
        c.line_to(1700, 640)
        c.line_to(1120, 1040)
        c.close_path()
        c.fill()
        # olijfboom links
        lijn(c, (260, 1420), (240, 1150), 34, hexc('#6b5638'))
        lijn(c, (245, 1200), (170, 1080), 18, hexc('#6b5638'))
        rng = np.random.default_rng(44)
        for _ in range(4):
            kroon(c, 230 + rng.uniform(-90, 90), 1060 + rng.uniform(-60, 40), 110, hexc('#7d8f5a'), hexc('#b9c79a'), rng, 8)
        # mensen op de agora
        for k in range(16):
            x = rng.uniform(380, 1250)
            y = 1340 + rng.uniform(0, 50)
            s = 0.42 + (y - 1340) / 50 * 0.08
            kl = dict(SOCRATES, shirt=ATHEENS[rng.integers(6)], broek=ATHEENS[rng.integers(6)],
                      haar=hexc('#2a1d14'), schoen=hexc('#6b4a2a'))
            kl['shirt_d'] = mixc(kl['shirt'], (0, 0, 0, 1), 0.2)
            kl['broek_d'] = mixc(kl['broek'], (0, 0, 0, 1), 0.2)
            schaduw(c, x, y, 50)
            persoon(c, x, y, s, dict(STAAN, arm=(rng.uniform(0, 1.2), 0), elleboog=(0.5, 0.2)),
                    kijk=1 if rng.random() < 0.5 else -1, kl=kl)

    def athene(self, ctx, u, pan, kleur_f=1.0, z=1.0, fy=960, fx=540):
        ctx.save()
        camera(ctx, fx, fy, z)
        g = cairo.LinearGradient(0, 0, 0, 1300)
        g.add_color_stop_rgba(0, *hexc('#5f9fd6'))
        g.add_color_stop_rgba(0.6, *hexc('#bcd9ee'))
        g.add_color_stop_rgba(1, *hexc('#f1e6cf'))
        ctx.set_source(g)
        ctx.rectangle(-300, -300, W + 600, H + 600)
        ctx.fill()
        gloed(ctx, 180, 380, 420, (1, 0.95, 0.8), 0.7)
        plak_laag(ctx, self.L('a_bergen', self._a_bergen, 4), pan, 0.15)
        plak_laag(ctx, self.L('a_stad_wit', lambda c: self._a_stad(c, False), 2), pan, 0.35)
        if kleur_f > 0:
            plak_laag(ctx, self.L('a_stad_kleur', lambda c: self._a_stad(c, True), 2), pan, 0.35, kleur_f)
        plak_laag(ctx, self.L('a_agora', self._a_agora), pan, 0.7)
        ctx.restore()

    # 3: aankomst in Athene, Parthenon kleurt
    def s3(self, ctx, u, d):
        f = u / d
        pan = lerp(200, -150, smooth(f))
        tk = self.e(3, 'painted', 0.7)
        kf = fase(u, tk - 0.2, tk + 0.8)
        z = lerp(1.0, 1.06, f)
        self.athene(ctx, u, pan, kf, z)
        ctx.save()
        camera(ctx, 540, 960, z)
        ctx.translate(pan, 0)
        machine(ctx, 870, GY + 20, 0.85, u)
        schaduw(ctx, 520, GY + 10, 110)
        p = dict(STAAN, hoofd=-0.35, gezicht='blij' if kf > 0.5 else 'bang', arm=(0.3, -0.2), elleboog=(0.6, 0.3))
        persoon(ctx, 520, GY + 10, KS, p, kijk=1, kl=KYRAN)
        ctx.restore()
        if 0 < kf < 1:
            gloed(ctx, 820, 640, 500, (1, 0.9, 0.6), 0.35 * math.sin(PI * kf))
        gradeer(ctx, 180, 380, (1, 0.92, 0.75), 0.35)
        aankomst(ctx, u, 870, GY - 200)
        meter(ctx, 100, u)
        vignet(ctx, 0.45)

    # 4: Socrates
    def s4(self, ctx, u, d):
        f = u / d
        ts = self.e(4, 'soldier', 0.8)
        pan = lerp(-150, -250, f)
        z = lerp(1.25, 1.35, f)
        self.athene(ctx, u, pan, 1.0, z, fy=1150, fx=560)
        ctx.save()
        camera(ctx, 560, 1150, z)
        sx = lerp(1200, 760, fase(u, 0, 1.6))
        loopt = u < 1.6
        schaduw(ctx, 420, GY + 10, 110)
        persoon(ctx, 420, GY + 10, KS, dict(STAAN, gezicht='normaal', arm=(0.2, -0.1)), kijk=1, kl=KYRAN)
        schaduw(ctx, sx, GY + 10, 110)
        vraag = 0.5 + 0.5 * math.sin(u * 3)
        p = loop_pose(u * 5) if loopt else dict(STAAN, arm=(lerp(0.3, 1.6, vraag), 0.1), elleboog=(0.8, 0.2),
                                                gezicht='blij', hoofd=0.05)
        if u > ts:
            hoplon(ctx, sx - 70, GY - 230 + 60 * (1 - fase(u, ts, ts + 0.5)), 95, -1)
            p = dict(STAAN, arm=(1.3, 1.1), elleboog=(0.8, 0.9), gezicht='blij')
        socrates(ctx, sx, GY + 10, KS, u, p, kijk=-1)
        if u > ts:
            hoplon(ctx, sx - 75, GY - 235, 95, -1)
        ctx.restore()
        gradeer(ctx, 180, 380, (1, 0.92, 0.75), 0.35)
        meter(ctx, 100, u)
        vignet(ctx, 0.45)

    # 5: de les in het zand
    def s5(self, ctx, u, d):
        f = u / d
        z = lerp(1.35, 1.6, smooth(f))
        fy = lerp(1150, 1350, smooth(f))
        self.athene(ctx, u, -250, 1.0, z, fy=fy, fx=560)
        ctx.save()
        camera(ctx, 560, fy, z)
        # tekening in het zand: rij schilden die elkaar overlappen
        teken = fase(u, 0.3, d * 0.7)
        n = 5
        for k in range(n):
            if teken * n < k:
                break
            fk = clamp(teken * n - k)
            cx, cy = 360 + k * 85, GY + 90
            for dx, dy, a in ((3, 3, 0.35), (0, 0, 0.8)):
                ctx.set_source_rgba(0.45 if a < 0.5 else 0.98, 0.35 if a < 0.5 else 0.93, 0.22 if a < 0.5 else 0.82, a)
                ctx.set_line_width(5)
                ctx.arc(cx + dx, cy + dy, 46, PI, PI + 2 * PI * fk)
                ctx.stroke()
            if fk > 0.9:
                ctx.set_source_rgba(0.98, 0.93, 0.82, 0.8)
                ellipse(ctx, cx + 22, cy, 9, 9)                    # het mannetje achter elk schild
                ctx.fill()
        if teken > 0.75:                                           # pijl: dekt jou én je buurman
            a = fase(teken, 0.75, 1.0)
            ctx.set_source_rgba(1, 0.85, 0.3, a)
            ctx.set_line_width(6)
            ctx.move_to(530, GY + 160)
            ctx.curve_to(560, GY + 200, 610, GY + 200, 640, GY + 150)
            ctx.stroke()
        schaduw(ctx, 300, GY + 10, 110)
        p_k = dict(STAAN, hoofd=0.35, gezicht='normaal', arm=(0.2, -0.1))
        if u > self.e(5, 'never', 0.75):
            p_k = dict(STAAN, arm=(1.3, 1.1), elleboog=(0.9, 1.0), gezicht='blij')
        info = persoon(ctx, 300, GY + 10, KS, p_k, kijk=1, kl=KYRAN)
        if u > self.e(5, 'never', 0.75):
            hoplon(ctx, info['hand'][0] + 20, info['hand'][1] - 30, 95, 1)
        stok = math.sin(u * 4) * 0.15
        p = dict(STAAN, arm=(0.9 + stok, 0.2), elleboog=(0.3, 0.2), romp=0.35, hoofd=0.3, gezicht='blij')
        schaduw(ctx, 840, GY + 10, 110)
        info_s = socrates(ctx, 840, GY + 10, KS, u, p, kijk=-1)
        hx, hy = info_s['hand']
        lijn(ctx, (hx, hy), (hx - 130 + 30 * math.sin(u * 4), GY + 100), 6, hexc('#6b4a2a'))
        ctx.restore()
        gradeer(ctx, 180, 380, (1, 0.92, 0.75), 0.35)
        meter(ctx, 100, u)
        vignet(ctx, 0.5)

    # 6: glitch -> 50 jaar verder terug
    def s6(self, ctx, u, d):
        s, c = nieuw(W, H)
        self.athene(c, u, -250, 1.0, 1.2, fy=1100, fx=560)
        c.save()
        camera(c, 560, 1100, 1.2)
        machine(c, 840, GY + 10, 0.85, u, gloei=2.0 + 1.5 * math.sin(u * 20))
        persoon(c, 440, GY + 10, KS, dict(STAAN, arm=(1.3, 1.1), elleboog=(0.9, 1.0), gezicht='bang'), kijk=1, kl=KYRAN)
        hoplon(c, 520, GY - 220, 95, 1)
        c.restore()
        ctx.set_source_surface(s, 0, 0)
        ctx.paint()
        sterk = fase(u, 0.2, d * 0.8)
        rng = np.random.default_rng(int(u * 15))
        for _ in range(int(3 + 12 * sterk)):                        # verschoven stroken
            y = rng.uniform(0, H)
            h = rng.uniform(10, 120)
            dx = rng.uniform(-80, 80) * sterk
            ctx.save()
            ctx.rectangle(0, y, W, h)
            ctx.clip()
            ctx.set_source_surface(s, dx, 0)
            ctx.paint()
            ctx.set_source_rgba(*([(1, 0, 0.4), (0, 1, 1), (1, 1, 1)][rng.integers(3)]), 0.18 * sterk)
            ctx.paint()
            ctx.restore()
        for _ in range(int(40 * sterk)):                            # ruis
            ctx.set_source_rgba(1, 1, 1, rng.uniform(0.1, 0.5))
            ctx.rectangle(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(20, 200), 2)
            ctx.fill()
        meter(ctx, 100, u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx, 0.5)

    # ---------- Thermopylae
    def _t_ver(self, c):
        g = cairo.LinearGradient(0, 1100, 0, 1380)
        g.add_color_stop_rgba(0, *hexc('#5b8fb0'))
        g.add_color_stop_rgba(1, *hexc('#2f5f7f'))
        c.set_source(g)
        c.rectangle(-400, 1120, LW + 800, 400)
        c.fill()
        berg(c, 1120, 120, 51, hexc('#9aa6b8'), hexc('#b9c2cc'), 0.6, bodem=1125)
        rng = np.random.default_rng(52)
        for _ in range(140):
            c.set_source_rgba(1, 1, 0.9, rng.uniform(0.15, 0.5))
            x, y = rng.uniform(0, LW), rng.uniform(1130, 1360)
            c.rectangle(x, y, rng.uniform(10, 40), 2)
            c.fill()

    def _t_pas(self, c):
        # rotswand links (loopt door tot in de grond)
        pts = [(-400, -300), (520, -300), (600, 200), (560, 520), (700, 800), (640, 1050), (760, 1250), (900, 1340),
               (900, 1500), (-400, 1500)]
        catmull(c, pts)
        g = cairo.LinearGradient(-400, 0, 900, 0)
        g.add_color_stop_rgba(0, *hexc('#5e4a38'))
        g.add_color_stop_rgba(0.7, *hexc('#9a8064'))
        g.add_color_stop_rgba(1, *hexc('#c2a684'))
        c.set_source(g)
        c.fill()
        rng = np.random.default_rng(53)
        c.set_line_width(4)
        for _ in range(70):
            x, y = rng.uniform(-300, 700), rng.uniform(-200, 1300)
            c.set_source_rgba(0.25, 0.18, 0.12, 0.25)
            c.move_to(x, y)
            c.line_to(x + rng.uniform(-30, 60), y + rng.uniform(60, 160))
            c.stroke()
        for _ in range(60):
            x, y = rng.uniform(-300, 760), rng.uniform(0, 1300)
            c.set_source_rgba(*hexc('#5f6e3a', 0.85))
            ellipse(c, x, y, rng.uniform(8, 22), rng.uniform(6, 14))
            c.fill()
        # pas-bodem
        g = cairo.LinearGradient(0, 1320, 0, H)
        g.add_color_stop_rgba(0, *hexc('#c7ad84'))
        g.add_color_stop_rgba(1, *hexc('#8a7050'))
        c.set_source(g)
        c.move_to(-400, 1330)
        c.curve_to(400, 1340, 900, 1320, LW + 400, 1345)
        c.line_to(LW + 400, H + 200)
        c.line_to(-400, H + 200)
        c.close_path()
        c.fill()
        # Perzisch leger: eindeloze rijen in de verte
        for rij in range(9):
            y = 1300 + rij * 7
            sch = 0.35 + rij * 0.03
            waas = 0.55 - rij * 0.05
            x = 950 - rij * 12
            while x < LW + 300:
                kl = mixc([hexc('#3b2d6e'), hexc('#d8b04a'), hexc('#7a2a2a'), hexc('#2a4a6a')][rng.integers(4)],
                          hexc('#d9c7a6'), waas)
                c.set_source_rgba(*kl)
                rrect(c, x, y - 34 * sch * 2, 10 * sch * 2, 34 * sch * 2, 4)
                c.fill()
                c.set_source_rgba(*mixc(hexc('#3a2a20'), hexc('#d9c7a6'), waas))
                ellipse(c, x + 5 * sch * 2, y - 40 * sch * 2, 5 * sch * 2, 5 * sch * 2)
                c.fill()
                if rng.random() < 0.4:
                    lijn(c, (x + 5, y - 30 * sch * 2), (x + 8, y - 90 * sch * 2), 1.6, mixc(hexc('#2a2a2a'), hexc('#d9c7a6'), waas))
                if rng.random() < 0.02:
                    lijn(c, (x, y - 30), (x, y - 140), 3, hexc('#5a3d24'))
                    c.set_source_rgba(*hexc('#c22a2a'))
                    c.rectangle(x, y - 140, 40, 24)
                    c.fill()
                x += rng.uniform(9, 16)
        nevel(c, 1150, 1330, hexc('#e4d2b0'), 0.55)

    def _t_falanx(self, c):
        for k in range(9):
            x = 520 + k * 62
            spartaan(c, x, 1420, 0.62, k * 0.7, kijk=1, seed=k)

    def thermo(self, ctx, u, pan, z=1.0, fx=540, fy=960, donker=0.0, schud=0.0, falanx=True):
        ctx.save()
        camera(ctx, fx, fy, z, schud, u)
        g = cairo.LinearGradient(0, 0, 0, 1200)
        g.add_color_stop_rgba(0, *mixc(hexc('#6aa0cf'), hexc('#2a2a36'), donker))
        g.add_color_stop_rgba(1, *mixc(hexc('#efe0c0'), hexc('#5a5048'), donker))
        ctx.set_source(g)
        ctx.rectangle(-300, -300, W + 600, H + 600)
        ctx.fill()
        zon = 1 - donker
        gloed(ctx, 860, 360, 380, (1, 0.95, 0.8), 0.8 * zon)
        ctx.set_source_rgba(1, 0.98, 0.9, zon)
        ellipse(ctx, 860, 360, 60, 60)
        ctx.fill()
        plak_laag(ctx, self.L('t_ver', self._t_ver, 4), pan, 0.15)
        plak_laag(ctx, self.L('t_pas', self._t_pas, 2), pan, 0.4)
        if falanx:
            plak_laag(ctx, self.L('t_falanx', self._t_falanx), pan, 0.65)
        ctx.restore()
        if donker:
            ctx.set_source_rgba(0.05, 0.04, 0.06, 0.45 * donker)
            ctx.paint()

    # 7: Thermopylae, overzicht
    def s7(self, ctx, u, d):
        f = u / d
        pan = lerp(150, -100, smooth(f))
        z = lerp(1.0, 1.08, f)
        self.thermo(ctx, u, pan, z)
        ctx.save()
        camera(ctx, 540, 960, z)
        ctx.translate(pan, 0)
        machine(ctx, 150, GY + 30, 0.85, u)
        schaduw(ctx, 380, GY + 30, 110)
        p = dict(STAAN, gezicht='bang', hoofd=-0.1, arm=(1.0, 0.6), elleboog=(0.9, 0.6))
        persoon(ctx, 380, GY + 30, KS, p, kijk=1, kl=KYRAN)
        hoplon(ctx, 450, GY - 200, 95, 1)
        ctx.restore()
        stof(ctx, 900, 1250, u, 1.0, 5, 400)
        gradeer(ctx, 860, 360, (1, 0.9, 0.7), 0.35)
        aankomst(ctx, u, 150, GY - 200)
        meter(ctx, 100, u)
        vignet(ctx, 0.5)

    # 8: pijlen verduisteren de zon
    def s8(self, ctx, u, d):
        f = u / d
        tp = self.e(8, 'arrows', 0.35)
        donker = 0.75 * fase(u, tp, d)
        self.thermo(ctx, u, -100, lerp(1.08, 1.0, f), fy=lerp(960, 820, smooth(f)), donker=donker)
        pijlenregen(ctx, u, tp - 0.3, dichtheid=1.6)
        ctx.save()
        camera(ctx, 540, lerp(960, 820, smooth(f)), lerp(1.08, 1.0, f))
        ctx.translate(-100, 0)
        schaduw(ctx, 380, GY + 30, 110)
        persoon(ctx, 380, GY + 30, KS, dict(STAAN, gezicht='bang', hoofd=-0.45, arm=(1.0, 0.6), elleboog=(0.9, 0.6)),
                kijk=1, kl=KYRAN)
        hoplon(ctx, 450, GY - 200, 95, 1)
        ctx.restore()
        meter(ctx, lerp(100, 80, fase(u, tp, d)), u)
        vignet(ctx, 0.6)

    # 9: "Then we fight in the shade."
    def s9(self, ctx, u, d):
        f = u / d
        self.thermo(ctx, u, -100, 1.4, fy=900, donker=0.8, falanx=False)
        pijlenregen(ctx, u, 0, dichtheid=1.2, seed=9)
        ctx.save()
        ctx.translate(lerp(0, -40, f), 0)
        s = 3.3
        spartaan(ctx, 470, 1960 + 3.3 * 40, s, u, kijk=1, p=dict(STAAN, arm=(0.4, 2.6), elleboog=(1.4, 0.5),
                                                                    hoofd=-0.1), schild=False)
        ctx.restore()
        gloed(ctx, 300, 700, 600, (1, 0.6, 0.3), 0.15)
        meter(ctx, 80, u)
        vignet(ctx, 0.7)

    # 10: schildmuur
    def falanx_rij(self, ctx, u, schild_t, pijl_t, kyran_p=None, val=0.0, uit=()):
        info_k = None
        for k in range(5):
            x = 140 + k * 175
            if k in uit:
                continue
            if k == 2:
                up = fase(u, schild_t - 0.3, schild_t)
                p = kyran_p or dict(STAAN, arm=(lerp(0.8, 1.7, up), 1.4), elleboog=(lerp(0.8, 0.3, up), 0.9),
                                    gezicht='bang', romp=0.1)
                schaduw(ctx, x, GY + 30, 110)
                info_k = persoon(ctx, x, GY + 30, KS, p, kijk=1, kl=KYRAN, rot=val)
                if val < 0.2:
                    n = int(14 * fase(u, pijl_t, pijl_t + 2.5))
                    hoplon(ctx, x + 70, GY - 180 - 90 * up, 120, 1, n, seed=22)
            else:
                n = int(10 * fase(u, pijl_t, pijl_t + 2.5))
                p = dict(STAAN, arm=(1.1, 2.6), elleboog=(1.3, 0.5), romp=0.1)
                schaduw(ctx, x, GY + 30, 110)
                spartaan(ctx, x, GY + 30, KS, u + k, kijk=1, p=p, pijlen=n, seed=k)
        return info_k

    def s10(self, ctx, u, d):
        ts, tc = self.e(10, 'shield', 0.4), self.e(10, 'close', 0.75)
        schud = 0.4 * fase(u, tc, tc + 0.3) * (1 - fase(u, tc + 0.6, d))
        self.thermo(ctx, u, -200, 1.5, fy=1000, donker=0.7, schud=schud, falanx=False)
        pijlenregen(ctx, u, 0, dichtheid=1.4, seed=10)
        ctx.save()
        camera(ctx, 540, 960, 1.0, schud, u)
        self.falanx_rij(ctx, u, ts, tc - 0.3)
        ctx.restore()
        if tc < u < tc + 0.15:
            ctx.set_source_rgba(1, 0.9, 0.7, 0.3)
            ctx.paint()
        meter(ctx, lerp(80, 60, fase(u, tc, tc + 0.6)), u)
        vignet(ctx, 0.65)

    # 11: de Onsterfelijken stormen aan, Kyran gaat neer
    def s11(self, ctx, u, d):
        th = self.e(11, 'hit', 0.75)
        # slow motion rond de klap
        if u > th:
            uu = th + (u - th) * 0.35 if u < th + 1.2 else th + 0.42 + (u - th - 1.2)
        else:
            uu = u
        schud = 0.9 * math.exp(-(u - th) * 3) if u > th else 0.15
        self.thermo(ctx, u, -200, 1.5, fy=1000, donker=0.6, schud=schud, falanx=False)
        stof(ctx, 700, 1450, u, 0.6 + fase(u, th, th + 0.5), 7, 500)
        ctx.save()
        camera(ctx, 540, 960, 1.0 + 0.12 * fase(u, th - 0.2, th + 0.3), schud, u)
        val = -1.4 * fase(uu, th, th + 0.5)
        kp = dict(STAAN, arm=(1.7, 1.4), elleboog=(0.3, 0.9), gezicht='bang' if u < th else 'pijn', romp=0.1)
        self.falanx_rij(ctx, uu, -1, -1, kyran_p=kp, val=val, uit=(3,))
        if val < -0.2:
            k = fase(uu, th, th + 1.2)
            hoplon(ctx, 560 + 200 * k, GY - 300 + 340 * k ** 2, 120, 1, 14, seed=22)
        # Perzen
        for k in range(3):
            x = lerp(1400 + k * 220, 700 + k * 230, fase(uu, 0.0, th))
            perzisch(ctx, x, GY + 30 + k * 6, KS * (1 - k * 0.05), uu + k, kijk=-1,
                     p=loop_pose(uu * 9 + k) if uu < th else dict(STAAN, arm=(1.6, 0.6), elleboog=(0.2, 0.4), romp=0.3))
        ctx.restore()
        if th < u < th + 0.2:
            ctx.set_source_rgba(1, 0.2, 0.1, 0.45 * (1 - (u - th) / 0.2))
            ctx.paint()
        meter(ctx, lerp(60, 12, fase(u, th, th + 0.5)), u, alarm=u > th)
        vignet(ctx, 0.7)

    # 12: in het stof, de knop
    def s12(self, ctx, u, d):
        f = u / d
        ts = self.e(12, 'slams', 0.8)
        self.thermo(ctx, u, -250, 1.9, fy=1180, fx=520, donker=0.55, falanx=False)
        ctx.save()
        camera(ctx, 560, 1300, lerp(1.25, 1.4, f))
        # machine half begraven, scheef
        ctx.save()
        ctx.translate(820, GY + 90)
        ctx.rotate(-0.35)
        machine(ctx, 0, 0, 0.9, u, druk=1.0 if u > ts else 0.0, gloei=1.5 + math.sin(u * 6))
        ctx.restore()
        ctx.set_source_rgba(*hexc('#b49870'))
        catmull(ctx, [(600, GY + 120), (760, GY + 40), (920, GY + 30), (1080, GY + 110), (1080, GY + 300), (600, GY + 300)])
        ctx.fill()
        kruip = fase(u, 0.4, ts)
        p = dict(STAAN, arm=(lerp(0.4, 2.9, kruip), 0.2), elleboog=(0.2, 0.3), hoofd=0.2, gezicht='hijg')
        persoon(ctx, lerp(260, 420, kruip), GY + 120, KS, p, kijk=1, kl=KYRAN, rot=-1.45)
        ctx.restore()
        stof(ctx, 540, 1500, u, 1.2, 12, 600)
        ctx.set_source_rgba(0.75, 0.6, 0.4, 0.15)
        ctx.paint()
        meter(ctx, lerp(12, 5, fase(u, 0, ts)), u, alarm=True)
        vertrek(ctx, u, d, W / 2, H * 0.5, u)
        vignet(ctx, 0.75)

    # 13: terug in de schuur met een echt Spartaans schild
    def s13(self, ctx, u, d):
        f = u / d
        ctx.save()
        camera(ctx, lerp(520, 480, f), lerp(1060, 1000, f), lerp(1.15, 1.35, smooth(f)))
        self.schuur(ctx, u)
        machine(ctx, 800, GY, 1.0, u, gloei=0.4)
        schaduw(ctx, 430, GY, 110)
        p = dict(STAAN, arm=(1.3, 1.1), elleboog=(0.9, 1.0), gezicht='blij' if f > 0.4 else 'hijg',
                 hy=6 * math.sin(u * 3), romp=0.05)
        info = persoon(ctx, 430, GY, KS, p, kijk=1, kl=dict(KYRAN, shirt=hexc('#c99a5a'), shirt_d=hexc('#a87a3a')))
        hoplon(ctx, info['hand'][0] + 30, info['hand'][1] - 30, 120, 1, 14, seed=22)
        ctx.restore()
        gradeer(ctx, 100, 600, (1, 0.9, 0.7), 0.35)
        aankomst(ctx, u, 800, GY - 200)
        meter(ctx, lerp(5, 100, fase(u, 0.4, 1.6)), u)
        vignet(ctx, 0.6)

    # 14: het schild aan de muur, de knop knippert weer
    def s14(self, ctx, u, d):
        f = u / d
        bx, by = knop_pos(800, GY, 1.0)
        ctx.save()
        camera(ctx, lerp(600, bx, f), lerp(900, by + 40, f), lerp(1.3, 2.4, smooth(f)))
        self.schuur(ctx, u, licht=0.7)
        hoplon(ctx, 560, 820, 120, 1, 14, seed=22)
        machine(ctx, 800, GY, 1.0, u, gloei=1.0 + 0.8 * math.sin(u * 6))
        ctx.restore()
        if math.sin(u * 6) > 0:
            gloed(ctx, W / 2, H / 2 + 60, 500, (1, 0.1, 0.05), 0.2)
        gradeer(ctx, 100, 600, (1, 0.9, 0.7), 0.3)
        vignet(ctx, 0.7)


def main():
    tm.MAP = MAP
    tm.Shots = Shots
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    sj, duren, ev = tm.voorbereiden()
    tm.schrijf_script(sj, duren, ev)
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren), f'= {sum(duren):.1f}s')
    if a.stills:
        from PIL import Image
        sh = Shots(duren, ev)
        uit = Path('/tmp/claude-0/s/283160760803/gr')
        uit.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.15, 0.45, 0.7, 0.92):
                s = sh.frame(nr, d * fr)
                ims.append(Image.frombuffer('RGBA', (W, H), bytes(s.get_data()), 'raw', 'BGRA', 0, 1)
                           .convert('RGB').resize((360, 640)))
            vel = Image.new('RGB', (360 * 4, 640))
            for k, im in enumerate(ims):
                vel.paste(im, (360 * k, 0))
            vel.save(uit / f'shot{nr:02d}.png')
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
