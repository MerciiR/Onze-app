#!/usr/bin/env python3
"""
"What happens when a king cobra bites you": volledig zelf getekend (pycairo), geen AI-video nodig.

Rendert per shot een clip naar shorts/cobra/clips/NN.mp4 (precies op de lengte van de zin)
en monteert daarna alles met bouw.py (stem, ondertitels, grote getallen, muziek, sfx).

  python3 shorts/cobra.py --stills     # contactsheet per shot (snelle check)
  python3 shorts/cobra.py              # alle clips + eindvideo -> shorts/uit/cobra.mp4
  python3 shorts/cobra.py --shot 4     # alleen shot 4 opnieuw renderen
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

W, H, FPS = 1080, 1920, 30
MAP = Path(__file__).parent / 'cobra'
FONT = 'Inter Display Black'

# zijaanzicht-wereld
WW, WH = 2600, 3600
GY = 2950            # achterrand van de grond
TY = 3040            # waar voeten op het pad staan
CAM_Y = TY - 490     # standaard camerahoogte (pad op ~3/4 van het scherm)

PI = math.pi


# ------------------------------------------------------------------ hulpjes
def hexc(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def mixc(c1, c2, f):
    return tuple(a + (b - a) * f for a, b in zip(c1, c2))


def clamp(x, a=0.0, b=1.0):
    return min(max(x, a), b)


def smooth(f):
    f = clamp(f)
    return f * f * (3 - 2 * f)


def fase(u, a, b):
    return smooth((u - a) / max(b - a, 1e-6))


def lerp(a, b, f):
    return a + (b - a) * f


def ellipse(ctx, x, y, rx, ry):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(max(rx, 0.01), max(ry, 0.01))
    ctx.arc(0, 0, 1, 0, 2 * PI)
    ctx.restore()


def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 1.5 * PI)
    ctx.close_path()


def catmull(ctx, pts, closed=True):
    n = len(pts)
    ctx.move_to(*pts[0])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        if not closed:
            p0 = pts[max(i - 1, 0)]
            p3 = pts[min(i + 2, n - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        ctx.curve_to(*c1, *c2, *p2)
    if closed:
        ctx.close_path()


def lijn(ctx, a, b, w, kleur, cap=cairo.LINE_CAP_ROUND):
    ctx.move_to(*a)
    ctx.line_to(*b)
    ctx.set_line_cap(cap)
    ctx.set_line_width(w)
    ctx.set_source_rgba(*kleur)
    ctx.stroke()


def tekst(ctx, s, x, y, size, vul=(1, 1, 1, 1), rand=None, rw=0, anker='mid', font=FONT):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, w, h, _, _ = ctx.text_extents(s)
    x0 = x - w / 2 - xb if anker == 'mid' else x - xb
    ctx.move_to(x0, y - h / 2 - yb)
    ctx.text_path(s)
    if rand:
        ctx.set_source_rgba(*rand)
        ctx.set_line_width(rw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*vul)
    ctx.fill()


def nieuw(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    return s, c


# ------------------------------------------------------------------ planten
def blad(ctx, x, y, L, b, hoek, kleur, nerf=None):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(hoek)
    ctx.move_to(0, 0)
    ctx.curve_to(L * 0.3, -b, L * 0.75, -b * 0.75, L, 0)
    ctx.curve_to(L * 0.75, b * 0.75, L * 0.3, b, 0, 0)
    ctx.close_path()
    ctx.set_source_rgba(*kleur)
    ctx.fill()
    if nerf:
        ctx.move_to(0, 0)
        ctx.line_to(L * 0.92, 0)
        ctx.set_source_rgba(*nerf)
        ctx.set_line_width(max(1.0, b * 0.1))
        ctx.stroke()
    ctx.restore()


def varen(ctx, x, y, L, hoek, krom, kleur, n=16, licht=None):
    """Varenblad vanaf (x,y) in richting hoek (0 = omhoog), buigend met krom."""
    px, py = x, y
    stap = L / n
    for i in range(n):
        f = i / n
        a = hoek + krom * f
        nx, ny = px + math.sin(a) * stap, py - math.cos(a) * stap
        lijn(ctx, (px, py), (nx, ny), max(2.0, 7 * (1 - f)), kleur)
        lf = L * 0.26 * (1 - f) ** 0.8 + 8
        for zij in (-1, 1):
            blad(ctx, nx, ny, lf, lf * 0.22, a - PI / 2 + zij * 1.0, kleur)
        if licht and i % 2 == 0:
            blad(ctx, nx, ny, lf * 0.7, lf * 0.12, a - PI / 2 + 1.0, licht)
        px, py = nx, ny


def kroon(ctx, x, y, r, basis, licht, rng, n=9, alfa=1.0):
    for _ in range(n):
        a = rng.uniform(0, 2 * PI)
        d = rng.uniform(0, r * 0.55)
        rr = r * rng.uniform(0.35, 0.6)
        cx, cy = x + math.cos(a) * d, y + math.sin(a) * d * 0.7
        k = mixc(basis, licht, rng.uniform(0, 0.35))
        ctx.set_source_rgba(k[0], k[1], k[2], alfa)
        ellipse(ctx, cx, cy, rr, rr * 0.9)
        ctx.fill()
        ctx.set_source_rgba(licht[0], licht[1], licht[2], 0.45 * alfa)
        ellipse(ctx, cx - rr * 0.25, cy - rr * 0.3, rr * 0.55, rr * 0.45)
        ctx.fill()


def stam(ctx, x, y_top, y_bot, w, kleur, donker, wortels=True, rng=None, mos=None):
    g = cairo.LinearGradient(x - w / 2, 0, x + w / 2, 0)
    g.add_color_stop_rgba(0, *donker)
    g.add_color_stop_rgba(0.45, *kleur)
    g.add_color_stop_rgba(1, *donker)
    ctx.move_to(x - w * 0.42, y_top)
    ctx.line_to(x + w * 0.42, y_top)
    ctx.line_to(x + w / 2, y_bot)
    if wortels:
        ctx.curve_to(x + w * 0.7, y_bot - 20, x + w * 1.1, y_bot, x + w * 1.4, y_bot + 25)
        ctx.line_to(x - w * 1.4, y_bot + 25)
        ctx.curve_to(x - w * 1.1, y_bot, x - w * 0.7, y_bot - 20, x - w / 2, y_bot)
    else:
        ctx.line_to(x - w / 2, y_bot)
    ctx.close_path()
    ctx.set_source(g)
    ctx.fill()
    if rng is not None:
        ctx.set_source_rgba(*donker[:3], 0.35)
        ctx.set_line_width(max(1.5, w * 0.03))
        for _ in range(int((y_bot - y_top) / 90)):
            yy = rng.uniform(y_top, y_bot)
            xx = x + rng.uniform(-0.3, 0.3) * w
            ctx.move_to(xx, yy)
            ctx.line_to(xx + rng.uniform(-6, 6), yy + rng.uniform(40, 120))
            ctx.stroke()
        if mos:
            for _ in range(int((y_bot - y_top) / 120)):
                yy = rng.uniform(y_top, y_bot)
                ctx.set_source_rgba(*mos[:3], 0.55)
                ellipse(ctx, x - w * 0.3 + rng.uniform(-5, 5), yy, w * 0.18, rng.uniform(20, 60))
                ctx.fill()


def liaan(ctx, x, y0, y1, kleur, rng, w=5):
    pts = []
    for k in range(9):
        f = k / 8
        pts.append((x + math.sin(f * 7 + x) * 25 + rng.uniform(-6, 6), lerp(y0, y1, f)))
    catmull(ctx, pts, closed=False)
    ctx.set_source_rgba(*kleur)
    ctx.set_line_width(w)
    ctx.stroke()
    for k in range(5):
        p = pts[rng.integers(1, 8)]
        blad(ctx, p[0], p[1], 34, 10, rng.uniform(0, 2 * PI), kleur)


# ------------------------------------------------------------------ lagen (één keer per proces)
_L = {}


def lagen():
    if _L:
        return _L
    rng = np.random.default_rng(11)
    # L0: lucht / ver licht
    s0, c = nieuw(WW, WH)
    g = cairo.LinearGradient(0, 0, 0, WH)
    for st, k in ((0, '#f4f7cf'), (0.18, '#c6e3a0'), (0.45, '#86b98f'), (0.75, '#5d9479'), (1, '#466f5d')):
        g.add_color_stop_rgba(st, *hexc(k))
    c.set_source(g)
    c.paint()
    for _ in range(80):
        kroon(c, rng.uniform(0, WW), rng.uniform(-50, 900), rng.uniform(120, 260),
              hexc('#a9cf8e'), hexc('#e4f2c0'), rng, 8, 0.7)
    for _ in range(26):
        x = rng.uniform(0, WW)
        stam(c, x, 500, GY + 20, rng.uniform(18, 40), hexc('#9fc1a6', 0.8), hexc('#86ad92', 0.8), False)
    g = cairo.LinearGradient(0, GY - 900, 0, GY + 50)
    g.add_color_stop_rgba(0, 0.85, 0.95, 0.88, 0)
    g.add_color_stop_rgba(1, 0.85, 0.95, 0.88, 0.55)
    c.set_source(g)
    c.rectangle(0, GY - 900, WW, 950)
    c.fill()
    # L1: middenver
    s1, c = nieuw(WW, WH)
    for _ in range(14):
        x = rng.uniform(0, WW)
        stam(c, x, 200, GY + 10, rng.uniform(45, 85), hexc('#6d977a'), hexc('#557d64'), True, rng)
    for _ in range(60):
        kroon(c, rng.uniform(0, WW), rng.uniform(0, 1100), rng.uniform(140, 280),
              hexc('#5f9a5e'), hexc('#a8d48a'), rng, 9)
    for _ in range(18):
        liaan(c, rng.uniform(0, WW), rng.uniform(300, 900), rng.uniform(1500, 2500), hexc('#5d8a58'), rng, 4)
    for _ in range(40):
        kroon(c, rng.uniform(0, WW), GY - rng.uniform(0, 80), rng.uniform(80, 160),
              hexc('#5b8f57'), hexc('#8fc27a'), rng, 7)
    # L2: dichtbij-achter
    s2, c = nieuw(WW, WH)
    for x in rng.uniform(0, WW, 7):
        stam(c, x, -100, GY + 30, rng.uniform(90, 150), hexc('#3e5f45'), hexc('#263d2c'), True, rng, hexc('#5b8a45'))
    for _ in range(40):
        kroon(c, rng.uniform(0, WW), rng.uniform(-100, 700), rng.uniform(160, 320),
              hexc('#2f6640'), hexc('#6ba35e'), rng, 10)
    for _ in range(16):
        liaan(c, rng.uniform(0, WW), rng.uniform(0, 600), rng.uniform(1800, 2800), hexc('#2f5c37'), rng, 6)
    for _ in range(55):
        x = rng.uniform(0, WW)
        varen(c, x, GY + 15, rng.uniform(110, 230), rng.uniform(-0.9, 0.9), rng.uniform(-1.2, 1.2),
              hexc('#3d7a45'), 12, hexc('#6aa85e'))
    # L3: grond + pad
    s3, c = nieuw(WW, WH)
    g = cairo.LinearGradient(0, GY, 0, WH)
    g.add_color_stop_rgba(0, *hexc('#5e4a2c'))
    g.add_color_stop_rgba(0.25, *hexc('#4a3721'))
    g.add_color_stop_rgba(1, *hexc('#2a1f13'))
    c.set_source(g)
    pts = [(x, GY + 8 * math.sin(x / 140)) for x in range(-50, WW + 100, 50)]
    c.move_to(-50, WH)
    for p in pts:
        c.line_to(*p)
    c.line_to(WW + 100, WH)
    c.close_path()
    c.fill()
    # pad (lichtere, modderige strook)
    g = cairo.LinearGradient(0, TY - 70, 0, TY + 120)
    g.add_color_stop_rgba(0, *hexc('#7d6040', 0))
    g.add_color_stop_rgba(0.3, *hexc('#7d6040', 0.9))
    g.add_color_stop_rgba(0.7, *hexc('#6e5236', 0.9))
    g.add_color_stop_rgba(1, *hexc('#6e5236', 0))
    c.set_source(g)
    c.rectangle(0, TY - 70, WW, 190)
    c.fill()
    for _ in range(900):        # bladafval
        x, y = rng.uniform(0, WW), rng.uniform(GY, WH)
        k = [hexc('#8a5a2b'), hexc('#a8743a'), hexc('#6b4a26'), hexc('#7b7a3a'), hexc('#5a3e22')][rng.integers(5)]
        sc = 0.6 + (y - GY) / (WH - GY)
        blad(c, x, y, rng.uniform(18, 34) * sc, rng.uniform(5, 9) * sc, rng.uniform(0, 2 * PI), k,
             (0, 0, 0, 0.25))
    for _ in range(20):         # wortels over het pad
        x = rng.uniform(0, WW)
        y = rng.uniform(GY + 20, WH - 100)
        c.move_to(x, y)
        c.curve_to(x + 60, y - 15, x + 140, y + 20, x + rng.uniform(180, 320), y + rng.uniform(-10, 30))
        c.set_source_rgba(*hexc('#3b2a17', 0.8))
        c.set_line_width(rng.uniform(8, 16))
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    _L.update(l0=s0, l1=s1, l2=s2, l3=s3)

    # bovenaanzicht bladerdak met pad
    TW, TH = 2200, 3800
    st, c = nieuw(TW, TH)
    c.set_source_rgba(*hexc('#1d3a24'))
    c.paint()

    def padx(y):
        return TW / 2 + 260 * math.sin(y / 430) + 110 * math.sin(y / 170 + 1)
    _L['padx'] = padx
    kronen = []
    for _ in range(1500):
        x, y = rng.uniform(-100, TW + 100), rng.uniform(-100, TH + 100)
        r = rng.uniform(70, 170)
        if abs(x - padx(y)) < r * 0.55 + 40:
            continue
        kronen.append((x, y, r))
    for x, y, r in kronen:
        c.set_source_rgba(0, 0, 0, 0.25)
        ellipse(c, x + r * 0.25, y + r * 0.3, r, r)
        c.fill()
    for x, y, r in kronen:
        basis = [hexc('#2f6b3a'), hexc('#3f7f3f'), hexc('#4f8a3a'), hexc('#2a5e3a'), hexc('#5a9440')][rng.integers(5)]
        if rng.random() < 0.03:
            basis = hexc('#c9a13b') if rng.random() < 0.5 else hexc('#b8564a')
        kroon(c, x, y, r, basis, hexc('#b6dc7e'), rng, 7)
    # pad
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for w, k in ((64, '#4a3520'), (46, '#8a6a42'), (20, '#9c7b4f')):
        c.move_to(padx(0), 0)
        for y in range(0, TH, 20):
            c.line_to(padx(y), y)
        c.set_source_rgba(*hexc(k))
        c.set_line_width(w)
        c.stroke()
    for _ in range(160):                # kronen die over de randen van het pad hangen
        y = rng.uniform(0, TH)
        x = padx(y) + rng.choice([-1, 1]) * rng.uniform(60, 90)
        kroon(c, x, y, rng.uniform(50, 80), hexc('#3a7a40'), hexc('#a8d47a'), rng, 5)
    _L['top'] = st
    _L['TW'], _L['TH'] = TW, TH

    # vignet
    sv, c = nieuw(W, H)
    g = cairo.RadialGradient(W / 2, H / 2, 380, W / 2, H / 2, 1150)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    c.set_source(g)
    c.paint()
    _L['vignet'] = sv
    _L['stof'] = np.random.default_rng(3).uniform(0, 1, (60, 4))
    return _L


def plak(ctx, surf, x, y):
    ctx.set_source_surface(surf, x, y)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint()


def stralen(ctx, t, sterkte=1.0, kleur=(1.0, 0.96, 0.72)):
    for k, (x0, w, a) in enumerate(((120, 150, 0.08), (430, 90, 0.06), (720, 190, 0.09), (1010, 110, 0.05))):
        sw = 25 * math.sin(t * 0.35 + k * 1.7)
        g = cairo.LinearGradient(0, -100, 0, H)
        g.add_color_stop_rgba(0, *kleur, a * sterkte)
        g.add_color_stop_rgba(1, *kleur, 0)
        ctx.move_to(x0 + sw + 260, -100)
        ctx.line_to(x0 + w + sw + 260, -100)
        ctx.line_to(x0 + w + sw - 420, H)
        ctx.line_to(x0 + sw - 420 - w * 0.4, H)
        ctx.close_path()
        ctx.set_source(g)
        ctx.fill()


def stofjes(ctx, t, alfa=0.7):
    for x, y, s, f in lagen()['stof']:
        px = (x * W + 30 * math.sin(t * 0.4 + f * 9)) % W
        py = (y * H - t * (8 + 14 * s)) % H
        ctx.set_source_rgba(1, 0.97, 0.8, alfa * (0.3 + 0.5 * f) * (0.5 + 0.5 * math.sin(t * 2 + f * 20)))
        ellipse(ctx, px, py, 2 + 3 * s, 2 + 3 * s)
        ctx.fill()


def wereld(ctx, cam, t, figuren, voorgrond=True, stralen_sterkte=1.0, ruis=None):
    """Zijaanzicht-jungle. cam=(cx, cy, zoom). figuren(ctx) tekent in wereldcoördinaten."""
    L = lagen()
    cx, cy, z = cam
    ctx.save()
    ctx.set_source_rgba(*hexc('#466f5d'))
    ctx.paint()
    ctx.translate(W / 2, H / 2)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)
    for naam, par in (('l0', 0.15), ('l1', 0.4), ('l2', 0.7), ('l3', 1.0)):
        dx = (cx - WW / 2) * (1 - par)
        dy = (cy - CAM_Y) * (1 - par) * 0.5
        plak(ctx, L[naam], dx, dy)
    figuren(ctx)
    if voorgrond:
        dx = (cx - WW / 2) * -0.3
        for k, (x, ang, L_, kr) in enumerate(((cx - 620, 0.6, 520, 0.7), (cx + 560, -0.7, 560, -0.6),
                                              (cx - 380, 0.2, 380, 0.5), (cx + 330, -0.25, 420, -0.5))):
            sway = 0.04 * math.sin(t * 1.1 + k)
            varen(ctx, x + dx * 0.2, cy + 980 / z, L_, ang + sway, kr, hexc('#13301e'), 16, hexc('#1f4a2a'))
    ctx.restore()
    stralen(ctx, t, stralen_sterkte)
    stofjes(ctx, t)


def vignet(ctx, extra=0.0):
    plak(ctx, lagen()['vignet'], 0, 0)
    if extra:
        ctx.set_source_rgba(0, 0, 0, extra)
        ctx.paint()


# ------------------------------------------------------------------ personage
HIKER = dict(huid=hexc('#dba27a'), huid_d=hexc('#bb8158'), shirt=hexc('#cbb37c'), shirt_d=hexc('#a8905c'),
             broek=hexc('#5f6c3b'), broek_d=hexc('#4a5530'), schoen=hexc('#5b3b22'), tas=hexc('#c83a2e'),
             tas_d=hexc('#962a22'), hoed=hexc('#bb995f'), hoed_d=hexc('#94753f'), haar=hexc('#3b2a1d'))
DOKTER = dict(HIKER, huid=hexc('#9a6a4a'), huid_d=hexc('#7d5236'), shirt=hexc('#5fb0c9'), shirt_d=hexc('#4a91a8'),
              broek=hexc('#5fb0c9'), broek_d=hexc('#4a91a8'), schoen=hexc('#eeeeee'), tas=None, hoed=None,
              haar=hexc('#1e1410'))

STAAN = dict(heup=(0.04, -0.04), knie=(0.06, 0.06), arm=(0.12, -0.1), elleboog=(0.25, 0.2), romp=0.0, hoofd=0.0,
             hy=0.0, gezicht='normaal')


def loop_pose(f, slap=0.0):
    a = 0.42 * math.sin(f)
    return dict(STAAN, heup=(a, -a),
                knie=(0.12 + 0.65 * max(0, math.cos(f)), 0.12 + 0.65 * max(0, -math.cos(f))),
                arm=(-0.35 * math.sin(f) * (1 - slap) + 0.05, 0.35 * math.sin(f) * (1 - slap) - 0.05),
                elleboog=(0.35, 0.35), hy=-7 * abs(math.cos(f)))


def persoon(ctx, x, y, s, p, kijk=1, kl=HIKER, rot=0.0, t=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s * kijk, s)
    hip = (0.0, -175 + p.get('hy', 0))
    lean = p['romp']
    sh = (hip[0] + 125 * math.sin(lean), hip[1] - 125 * math.cos(lean))

    def lid(start, a1, a2, L1, L2):
        j = (start[0] + L1 * math.sin(a1), start[1] + L1 * math.cos(a1))
        e = (j[0] + L2 * math.sin(a2), j[1] + L2 * math.cos(a2))
        return j, e

    def been(i):
        a, k = p['heup'][i], p['knie'][i]
        knie, enkel = lid(hip, a, a - k, 88, 86)
        d = i == 1
        lijn(ctx, hip, knie, 34, kl['huid_d'] if d else kl['huid'])
        lijn(ctx, knie, enkel, 27 if not kl.get('lang') else 33,
             (kl['broek_d'] if d else kl['broek']) if kl.get('lang') else (kl['huid_d'] if d else kl['huid']))
        m = (lerp(hip[0], knie[0], 0.8), lerp(hip[1], knie[1], 0.8))
        lijn(ctx, hip, m, 40, kl['broek_d'] if d else kl['broek'])
        sa = a - k
        teen = (enkel[0] + 30 * math.cos(sa), enkel[1] - 30 * math.sin(sa) * 0.3 + 6)
        lijn(ctx, (enkel[0] - 6, enkel[1] + 4), teen, 26, mixc(kl['schoen'], (0, 0, 0, 1), 0.25 if d else 0))
        lijn(ctx, (enkel[0], enkel[1] - 14), (enkel[0], enkel[1] + 2), 28, mixc(kl['schoen'], (0, 0, 0, 1), 0.25 if d else 0))
        return knie, enkel

    def arm(i):
        a, e = p['arm'][i] + lean * 0.6, p['elleboog'][i]
        el, hand = lid(sh, a, a + e, 66, 60)
        d = i == 1
        lijn(ctx, sh, el, 22, kl['huid_d'] if d else kl['huid'])
        lijn(ctx, el, hand, 19, kl['huid_d'] if d else kl['huid'])
        m = (lerp(sh[0], el[0], 0.55), lerp(sh[1], el[1], 0.55))
        lijn(ctx, sh, m, 30, kl['shirt_d'] if d else kl['shirt'])
        ctx.set_source_rgba(*(kl['huid_d'] if d else kl['huid']))
        ellipse(ctx, hand[0], hand[1], 12, 12)
        ctx.fill()
        return hand

    arm(1)
    been(1)
    if kl.get('tas'):
        ctx.save()
        ctx.translate(*hip)
        ctx.rotate(lean)
        rrect(ctx, -78, -130, 50, 112, 14)
        ctx.set_source_rgba(*kl['tas'])
        ctx.fill()
        rrect(ctx, -84, -80, 22, 50, 8)
        ctx.set_source_rgba(*kl['tas_d'])
        ctx.fill()
        ctx.restore()
    lijn(ctx, (hip[0] - 4, hip[1] + 4), (hip[0] + 4, hip[1] + 4), 58, kl['broek'])
    lijn(ctx, hip, sh, 64, kl['shirt'])
    ctx.save()                                      # schaduwzijde romp
    ctx.translate(*hip)
    ctx.rotate(lean)
    rrect(ctx, -32, -130, 22, 125, 10)
    ctx.set_source_rgba(*kl['shirt_d'][:3], 0.6)
    ctx.fill()
    if kl.get('tas'):
        lijn(ctx, (-24, -122), (8, -112), 9, kl['tas_d'])
    ctx.restore()
    knie, enkel = been(0)
    # hoofd
    ha = lean + p['hoofd']
    nek = (sh[0] + 18 * math.sin(lean), sh[1] - 18 * math.cos(lean))
    lijn(ctx, sh, nek, 24, kl['huid_d'])
    hc = (nek[0] + 30 * math.sin(ha), nek[1] - 30 * math.cos(ha))
    ctx.save()
    ctx.translate(*hc)
    ctx.rotate(ha)
    ctx.set_source_rgba(*kl['huid'])
    ellipse(ctx, 0, 0, 34, 36)
    ctx.fill()
    ctx.set_source_rgba(*kl['huid'])
    ellipse(ctx, 33, 4, 7, 8)                       # neus
    ctx.fill()
    ctx.set_source_rgba(*kl['haar'])
    ctx.move_to(-34, 2)
    ctx.curve_to(-36, -30, -10, -42, 14, -34)
    ctx.line_to(-6, -18)
    ctx.curve_to(-14, -10, -22, 0, -26, 14)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*kl['huid_d'])
    ellipse(ctx, -8, 2, 7, 9)                       # oor
    ctx.fill()
    gz = p.get('gezicht', 'normaal')
    ctx.set_source_rgba(0.12, 0.08, 0.06, 1)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if gz in ('normaal', 'bang', 'blij'):
        r = 5.5 if gz == 'bang' else 4.5
        ctx.set_source_rgba(1, 1, 1, 1) if gz == 'bang' else None
        if gz == 'bang':
            ellipse(ctx, 18, -6, 8, 9)
            ctx.fill()
        ctx.set_source_rgba(0.12, 0.08, 0.06, 1)
        ellipse(ctx, 19, -6, r, r)
        ctx.fill()
    elif gz in ('pijn', 'hijg'):
        ctx.set_line_width(3.5)
        ctx.move_to(12, -9)
        ctx.line_to(24, -5)
        ctx.line_to(13, -1)
        ctx.stroke()
    elif gz in ('moe', 'dicht'):
        ctx.set_line_width(3.5)
        ctx.move_to(12, -4)
        ctx.curve_to(16, 0 if gz == 'dicht' else -2, 22, 0 if gz == 'dicht' else -2, 25, -4)
        ctx.stroke()
        if gz == 'moe':
            ctx.set_source_rgba(*kl['huid_d'])
            ellipse(ctx, 19, -9, 8, 4)
            ctx.fill()
    ctx.set_source_rgba(0.12, 0.08, 0.06, 0.9)
    ctx.set_line_width(3.5)
    wb = not kl.get('geen_wenkbrauw')
    if gz in ('normaal', 'blij'):                  # wenkbrauw + mond
        if wb:
            ctx.move_to(12, -16 if gz == 'normaal' else -19)
            ctx.line_to(26, -15 if gz == 'normaal' else -19)
            ctx.stroke()
        if gz == 'blij':
            ctx.set_line_width(4)
            ctx.move_to(12, 13)
            ctx.curve_to(16, 24, 26, 24, 31, 12)
            ctx.stroke()
        else:
            ctx.move_to(18, 18)
            ctx.line_to(28, 17)
            ctx.stroke()
    elif gz in ('pijn', 'bang', 'hijg'):
        if wb:
            ctx.move_to(10, -20)
            ctx.line_to(26, -14 if gz != 'bang' else -21)
            ctx.stroke()
        ctx.set_source_rgba(0.35, 0.08, 0.08, 1)
        ellipse(ctx, 23, 18, 7 if gz != 'hijg' else 8, {'bang': 6, 'pijn': 4, 'hijg': 9}[gz])
        ctx.fill()
    else:
        ctx.move_to(19, 19)
        ctx.line_to(27, 20)
        ctx.stroke()
    if kl.get('hoed'):
        ctx.set_source_rgba(*kl['hoed_d'])
        ellipse(ctx, 2, -26, 56, 10)
        ctx.fill()
        ctx.set_source_rgba(*kl['hoed'])
        rrect(ctx, -28, -58, 58, 34, 14)
        ctx.fill()
        ctx.set_source_rgba(*kl['hoed_d'])
        ctx.rectangle(-28, -34, 58, 7)
        ctx.fill()
    ctx.restore()
    hand = arm(0)
    ctx.restore()

    def wpt(pt):
        lx, ly = pt[0] * s * kijk, pt[1] * s
        return (x + lx * math.cos(rot) - ly * math.sin(rot), y + lx * math.sin(rot) + ly * math.cos(rot))
    return dict(knie=wpt(knie), enkel=wpt(enkel), kuit=wpt(((knie[0] + enkel[0]) / 2, (knie[1] + enkel[1]) / 2)),
                hoofd=wpt(hc), hand=wpt(hand), heup=wpt(hip))


def schaduw(ctx, x, y, rx, a=0.3):
    ctx.set_source_rgba(0, 0, 0, a)
    ellipse(ctx, x, y, rx, rx * 0.16)
    ctx.fill()


# ------------------------------------------------------------------ king cobra
COBRA = hexc('#5c5a2c')
COBRA_D = hexc('#3a381a')
COBRA_BAND = hexc('#d8c98c')
BUIK = hexc('#cdbf86')


def cobra_lijn(bx, gy, kijk, lengte, h=0.0, vooruit=120.0, fase=0.0, golf=1.0, doel=None):
    n1 = 90
    f = np.linspace(0, 1, n1)
    xs = bx - kijk * lengte * (1 - f)
    ys = gy + golf * (26 * np.sin(f * 4.2 * PI + fase) * (0.5 + 0.5 * f))
    pts = list(zip(xs, ys))
    if h > 2 or doel is not None:
        if doel is None:
            hx, hy = bx + kijk * vooruit, gy - h
        else:
            hx, hy = doel
            h = gy - hy
        p0 = np.array([bx, ys[-1]])
        p1 = np.array([bx + kijk * 25, ys[-1] - max(h, 40) * 0.6])
        p2 = np.array([hx - kijk * max(abs(hx - bx), 80) * 0.45, hy + 6])
        p3 = np.array([hx, hy])
        for tt in np.linspace(0, 1, 60)[1:]:
            q = (1 - tt) ** 3 * p0 + 3 * (1 - tt) ** 2 * tt * p1 + 3 * (1 - tt) * tt ** 2 * p2 + tt ** 3 * p3
            pts.append((q[0], q[1]))
    return np.array(pts)


def cobra(ctx, pts, dikte=30.0, kap=0.0, tong=0.0, mond=0.0, t=0.0):
    pts = np.asarray(pts, float)
    d = np.diff(pts, axis=0)
    sl = np.hypot(d[:, 0], d[:, 1])
    u = np.concatenate([[0], np.cumsum(sl)])
    tot = u[-1] if u[-1] > 0 else 1
    u /= tot
    tg = np.gradient(pts, axis=0)
    tg /= np.maximum(np.hypot(tg[:, 0], tg[:, 1]), 1e-6)[:, None]
    nrm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    prof = np.minimum(u / 0.35, 1) ** 0.6 * 0.95 + 0.05
    prof *= np.where(u > 0.9, 0.82, 1.0)
    prof *= 1 + 1.9 * kap * np.exp(-((u - 0.86) / 0.045) ** 2)
    w = dikte * prof
    L = pts + nrm * w[:, None] / 2
    R = pts - nrm * w[:, None] / 2
    # schaduw
    ctx.set_source_rgba(0, 0, 0, 0.22)
    ctx.move_to(*(L[0] + (8, 10)))
    for p in L[1:]:
        ctx.line_to(*(p + (8, 10)))
    for p in R[::-1]:
        ctx.line_to(*(p + (8, 10)))
    ctx.close_path()
    ctx.fill()
    ctx.move_to(*L[0])
    for p in L[1:]:
        ctx.line_to(*p)
    for p in R[::-1]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(*COBRA)
    ctx.fill_preserve()
    ctx.save()
    ctx.clip_preserve()
    ctx.set_source_rgba(*COBRA_D)
    ctx.set_line_width(3)
    ctx.stroke()
    # lichte buik aan één kant
    zij = R if np.mean(R[:, 1] - L[:, 1]) > 0 else L
    ctx.move_to(*zij[0])
    for p in zij[1:]:
        ctx.line_to(*p)
    ctx.set_source_rgba(*BUIK[:3], 0.55)
    ctx.set_line_width(dikte * 0.3)
    ctx.stroke()
    for k in np.arange(0.1, 0.84, 0.042):
        i = int(np.searchsorted(u, k))
        i = min(i, len(pts) - 1)
        ctx.move_to(*L[i])
        ctx.line_to(*R[i])
        ctx.set_source_rgba(*COBRA_BAND[:3], 0.5)
        ctx.set_line_width(max(2.0, dikte * 0.2))
        ctx.stroke()
    if kap > 0.2:                                   # kaptekening
        i = int(np.searchsorted(u, 0.86))
        i = min(i, len(pts) - 1)
        ctx.set_source_rgba(*BUIK[:3], 0.7 * kap)
        ellipse(ctx, pts[i][0], pts[i][1], dikte * 0.55 * kap, dikte * 0.55 * kap)
        ctx.fill()
    ctx.restore()
    # kop
    p = pts[-1]
    dv = tg[-1]
    hoek = math.atan2(dv[1], dv[0])
    ctx.save()
    ctx.translate(p[0] + dv[0] * dikte * 0.35, p[1] + dv[1] * dikte * 0.35)
    ctx.rotate(hoek)
    flip = -1 if math.cos(hoek) < 0 else 1
    ctx.scale(1, flip)
    if mond > 0:
        ctx.save()
        ctx.rotate(-0.5 * mond)
        ctx.set_source_rgba(*COBRA)
        ellipse(ctx, 6, 0, dikte * 0.85, dikte * 0.32)
        ctx.fill()
        ctx.restore()
        ctx.save()
        ctx.rotate(0.45 * mond)
        ctx.set_source_rgba(*BUIK)
        ellipse(ctx, 6, 6, dikte * 0.8, dikte * 0.22)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.95, 0.9, 1)        # giftanden
        for fx in (dikte * 0.55, dikte * 0.4):
            ctx.move_to(fx, 0)
            ctx.line_to(fx - 3, 10)
            ctx.line_to(fx - 7, 0)
            ctx.fill()
        ctx.restore()
        ctx.set_source_rgba(0.6, 0.15, 0.2, 1)
        ellipse(ctx, 4, 2, dikte * 0.45, dikte * 0.1 + 6 * mond)
        ctx.fill()
    else:
        ctx.set_source_rgba(*COBRA)
        ctx.move_to(-dikte * 0.5, -dikte * 0.42)
        ctx.curve_to(dikte * 0.4, -dikte * 0.55, dikte * 1.0, -dikte * 0.3, dikte * 1.05, 0)
        ctx.curve_to(dikte * 1.0, dikte * 0.3, dikte * 0.4, dikte * 0.45, -dikte * 0.5, dikte * 0.38)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(*BUIK[:3], 0.7)
        ellipse(ctx, dikte * 0.3, dikte * 0.25, dikte * 0.55, dikte * 0.12)
        ctx.fill()
    # oog
    ctx.set_source_rgba(0.95, 0.75, 0.2, 1)
    ellipse(ctx, dikte * 0.45, -dikte * 0.18, dikte * 0.14, dikte * 0.14)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
    ellipse(ctx, dikte * 0.47, -dikte * 0.18, dikte * 0.07, dikte * 0.11)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.9)
    ellipse(ctx, dikte * 0.42, -dikte * 0.23, dikte * 0.03, dikte * 0.03)
    ctx.fill()
    if tong > 0.05:
        Lt = dikte * 1.1 * tong
        x0 = dikte * 1.0
        ctx.set_source_rgba(0.75, 0.1, 0.15, 1)
        ctx.set_line_width(3.5)
        ctx.move_to(x0, 4)
        ctx.line_to(x0 + Lt, 4)
        ctx.line_to(x0 + Lt + 10, -4)
        ctx.move_to(x0 + Lt, 4)
        ctx.line_to(x0 + Lt + 10, 12)
        ctx.stroke()
    ctx.restore()
    return pts[-1]


def tong_flits(u, periode=1.3):
    f = (u % periode) / periode
    return math.sin(clamp(f / 0.25) * PI) if f < 0.25 else 0.0


# ------------------------------------------------------------------ medisch (x-ray)
def med_achtergrond(ctx, t):
    g = cairo.RadialGradient(W / 2, H * 0.45, 100, W / 2, H * 0.45, 1200)
    g.add_color_stop_rgba(0, *hexc('#13305a'))
    g.add_color_stop_rgba(1, *hexc('#040a16'))
    ctx.set_source(g)
    ctx.paint()
    ctx.set_source_rgba(0.4, 0.7, 1, 0.06)
    ctx.set_line_width(1.5)
    off = (t * 20) % 80
    for x in range(0, W + 80, 80):
        ctx.move_to(x, 0)
        ctx.line_to(x, H)
    for y in range(-80, H + 80, 80):
        ctx.move_to(0, y + off)
        ctx.line_to(W, y + off)
    ctx.stroke()


def lichaam_masker(cx, cy, s):
    """Silhouet vooraanzicht als masker. (cx, cy) = midden borst."""
    surf, c = nieuw(W, H)
    c.set_source_rgba(1, 1, 1, 1)
    c.set_line_cap(cairo.LINE_CAP_ROUND)

    def P(x, y):
        return cx + x * s, cy + y * s
    ellipse(c, *P(0, -330), 78 * s, 96 * s)
    c.fill()
    c.rectangle(*P(-30, -260), 60 * s, 70 * s)
    c.fill()
    catmull(c, [P(-150, -190), P(150, -190), P(165, -60), P(120, 120), P(130, 260), P(-130, 260),
                P(-120, 120), P(-165, -60)])
    c.fill()
    for zij in (-1, 1):
        for a, b, w in (((150, -170), (205, 100), 58), ((205, 100), (225, 330), 48)):
            c.move_to(*P(zij * a[0], a[1]))
            c.line_to(*P(zij * b[0], b[1]))
            c.set_line_width(w * s)
            c.stroke()
        ellipse(c, *P(zij * 228, 372), 30 * s, 42 * s)
        c.fill()
        for a, b, w in (((70, 240), (90, 560), 90), ((90, 560), (95, 860), 64)):
            c.move_to(*P(zij * a[0], a[1]))
            c.line_to(*P(zij * b[0], b[1]))
            c.set_line_width(w * s)
            c.stroke()
        ellipse(c, *P(zij * 105, 890), 40 * s, 18 * s)
        c.fill()
    return surf


def teken_lichaam(ctx, masker, cx, cy, s, alfa=1.0):
    g = cairo.LinearGradient(0, cy - 450 * s, 0, cy + 900 * s)
    g.add_color_stop_rgba(0, 0.45, 0.8, 1, 0.32 * alfa)
    g.add_color_stop_rgba(1, 0.25, 0.55, 0.95, 0.16 * alfa)
    for dx, dy, a in ((-4, 0, 0.35), (4, 0, 0.35), (0, -4, 0.35), (0, 4, 0.35)):      # gloeiende rand
        ctx.set_source_rgba(0.5, 0.85, 1, 0.12 * alfa)
        ctx.mask_surface(masker, dx, dy)
    ctx.set_source_rgba(*hexc('#0a1830'))
    ctx.mask_surface(masker, 0, 0)
    ctx.set_source(g)
    ctx.mask_surface(masker, 0, 0)


def gloei_lijn(ctx, pts, kleur, w, alfa=1.0):
    for ww, aa in ((w * 4, 0.12), (w * 2, 0.25), (w, 1.0)):
        catmull(ctx, pts, closed=False)
        ctx.set_source_rgba(*kleur[:3], aa * alfa)
        ctx.set_line_width(ww)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()


def punt_op(pts, f):
    pts = np.asarray(pts, float)
    d = np.hypot(*np.diff(pts, axis=0).T)
    u = np.concatenate([[0], np.cumsum(d)]) / d.sum()
    return np.interp(f, u, pts[:, 0]), np.interp(f, u, pts[:, 1])


def gloed(ctx, x, y, r, kleur, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *kleur[:3], a)
    g.add_color_stop_rgba(1, *kleur[:3], 0)
    ctx.set_source(g)
    ellipse(ctx, x, y, r, r)
    ctx.fill()


# ------------------------------------------------------------------ shots
class Shots:
    def __init__(self, duren):
        self.d = duren
        lagen()
        self._masker = {}

    def masker(self, cx, cy, s):
        k = (round(cx), round(cy), round(s, 3))
        if k not in self._masker:
            self._masker = {k: lichaam_masker(cx, cy, s)}
        return self._masker[k]

    def frame(self, nr, u):
        surf, ctx = nieuw(W, H)
        getattr(self, f's{nr}')(ctx, u, self.d[nr - 1])
        return surf

    # 1: hoog boven het bladerdak, wandelaar op het pad
    def s1(self, ctx, u, d):
        L = lagen()
        padx = L['padx']
        f = u / d
        y = lerp(2500, 2180, f)
        x = padx(y)
        z = lerp(0.7, 1.75, smooth(f))
        ctx.set_source_rgba(*hexc('#1d3a24'))
        ctx.paint()
        ctx.save()
        ctx.translate(W / 2, H * 0.55)
        ctx.scale(z, z)
        ctx.rotate(-0.08 + 0.08 * f)
        ctx.translate(-x, -y)
        plak(ctx, L['top'], 0, 0)
        # wandelaar van bovenaf
        a = math.atan2(padx(y - 5) - x, -5)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(-a + PI)
        ctx.scale(1.7, 1.7)
        st = math.sin(u * 7) * 6
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ellipse(ctx, 6, 8, 22, 26)
        ctx.fill()
        ctx.set_source_rgba(*HIKER['huid'])
        ellipse(ctx, -16, st, 6, 9)
        ellipse(ctx, 16, -st, 6, 9)
        ctx.fill()
        rrect(ctx, -15, -12, 30, 24, 8)
        ctx.set_source_rgba(*HIKER['shirt'])
        ctx.fill()
        rrect(ctx, -11, 2, 22, 20, 6)
        ctx.set_source_rgba(*HIKER['tas'])
        ctx.fill()
        ctx.set_source_rgba(*HIKER['hoed'])
        ellipse(ctx, 0, -6, 14, 14)
        ctx.fill()
        ctx.set_source_rgba(*HIKER['hoed_d'])
        ellipse(ctx, 0, -6, 8, 8)
        ctx.fill()
        ctx.restore()
        ctx.restore()
        # wolkjes/nevel boven het dak
        for k in range(5):
            xx = (k * 320 + u * 30) % (W + 600) - 300
            g = cairo.RadialGradient(xx, 300 + k * 330, 0, xx, 300 + k * 330, 380)
            g.add_color_stop_rgba(0, 1, 1, 1, 0.22 * (1 - f * 0.6))
            g.add_color_stop_rgba(1, 1, 1, 1, 0)
            ctx.set_source(g)
            ctx.paint()
        stralen(ctx, u, 0.6)
        vignet(ctx)

    # 2: laag bij de grond, cobra ligt op het pad, laarzen komen eraan
    def s2(self, ctx, u, d):
        f = u / d
        bx = 1180
        z = lerp(1.75, 2.05, smooth(f))
        cam = (lerp(1020, 1120, f), TY - 150, z)

        def fig(c):
            pts = cobra_lijn(bx, TY + 10, 1, 820, fase=0.3 + 0.15 * math.sin(u * 0.8), golf=1.0)
            cobra(c, pts, 42, tong=tong_flits(u + 0.4))
            rng = np.random.default_rng(5)                          # bladeren erover (camouflage)
            for _ in range(10):
                i = rng.integers(5, 80)
                blad(c, pts[i][0] + rng.uniform(-20, 20), pts[i][1] + rng.uniform(-5, 15),
                     rng.uniform(22, 32), 7, rng.uniform(0, 2 * PI), hexc('#8a5a2b'), (0, 0, 0, 0.25))
            hx = lerp(1750, 1420, smooth(f * 1.05))
            fs = u * 5.2 * (1 - 0.6 * f)
            schaduw(c, hx, TY + 50, 120)
            persoon(c, hx, TY + 50, 1.6, loop_pose(fs), kijk=-1)
        wereld(ctx, cam, u, fig, voorgrond=False)
        vignet(ctx)

    # 3: de cobra komt omhoog, kap open
    def s3(self, ctx, u, d):
        f = u / d
        bx, hx = 1180, 1640
        h = 470 * fase(u, 0.2, 1.8)
        kap = fase(u, 1.3, 2.4)
        cam = (lerp(1380, 1440, f), CAM_Y - 60, lerp(1.0, 1.12, smooth(f)))

        def fig(c):
            schaduw(c, hx, TY + 50, 120)
            schrik = fase(u, 0.5, 1.0)
            p = dict(STAAN, arm=(lerp(0.12, 1.1, schrik), lerp(-0.1, 0.9, schrik)),
                     elleboog=(lerp(0.25, 1.4, schrik), lerp(0.2, 1.3, schrik)), romp=-0.12 * schrik,
                     gezicht='bang' if schrik > 0.3 else 'normaal')
            persoon(c, hx, TY + 50, 1.6, p, kijk=-1)
            sw = 18 * math.sin(u * 1.6) * fase(u, 1.5, 2.2)
            pts = cobra_lijn(bx, TY + 10, 1, 640, h=h, vooruit=110 + sw, fase=0.3)
            cobra(c, pts, 48, kap=kap, tong=tong_flits(u, 1.1))
        wereld(ctx, cam, u, fig)
        vignet(ctx)

    # 4: de beet
    def s4(self, ctx, u, d):
        bx, hx0 = 1180, 1640
        t_aanval, t_raak = 0.55, 0.78
        sprong = fase(u, t_raak, t_raak + 0.45)
        hx = hx0 + 170 * sprong
        punch = math.exp(-max(u - t_raak, 0) * 6) if u > t_raak else 0
        cam = (1420 + 8 * punch * math.sin(u * 80), CAM_Y - 60 + 6 * punch * math.cos(u * 70),
               1.08 + 0.18 * punch + 0.04 * fase(u, 1.5, d))
        doel_x, doel_y = hx0 - 22 * 1.6, TY + 50 - 70 * 1.6

        def fig(c):
            schaduw(c, hx, TY + 50, 120)
            lift = 60 * math.sin(PI * sprong) if 0 < sprong < 1 else 0
            if u < t_raak:
                p = dict(STAAN, arm=(1.1, 0.9), elleboog=(1.4, 1.3), romp=-0.12, gezicht='bang')
            else:
                k = fase(u, t_raak + 0.6, t_raak + 1.2)
                p = dict(STAAN, heup=(lerp(0.4, 0.15, k), -0.1), knie=(lerp(0.9, 0.3, k), 0.1),
                         arm=(lerp(1.6, 0.9, k), lerp(1.2, 0.7, k)), elleboog=(0.6, 0.6),
                         romp=lerp(-0.25, 0.45, k), hoofd=0.35 * k, gezicht='pijn')
            persoon(c, hx, TY + 50 - lift, 1.6, p, kijk=-1)
            # cobra
            if u < t_aanval:
                pts = cobra_lijn(bx, TY + 10, 1, 640, h=470, vooruit=110 + 18 * math.sin(u * 1.6), fase=0.3)
                cobra(c, pts, 48, kap=1, tong=tong_flits(u, 0.9))
            elif u < t_raak + 0.25:
                k = fase(u, t_aanval, t_raak)
                terug = fase(u, t_raak, t_raak + 0.25)
                tx = lerp(lerp(bx + 110, doel_x, k), bx + 110, terug)
                ty = lerp(lerp(TY + 10 - 470, doel_y, k), TY + 10 - 440, terug)
                pts = cobra_lijn(bx + 120 * k * (1 - terug), TY + 10, 1, 640 - 120 * k * (1 - terug), doel=(tx, ty), fase=0.3)
                cobra(c, pts, 48, kap=1, mond=clamp(k * 1.5) * (1 - terug))
            else:
                k = fase(u, t_raak + 0.25, t_raak + 1.4)
                pts = cobra_lijn(bx - 700 * k, TY + 10, 1, 640, h=400 * (1 - fase(u, t_raak + 0.2, t_raak + 0.9)),
                                 vooruit=110, fase=0.3 + u * 6 * k)
                cobra(c, pts, 48, kap=1 - k)
            # opvliegende blaadjes
            if u > t_raak:
                rng = np.random.default_rng(9)
                tt = u - t_raak
                for _ in range(14):
                    vx, vy = rng.uniform(-260, 260), rng.uniform(-520, -260)
                    px = doel_x + vx * tt
                    py = doel_y + 80 + vy * tt + 600 * tt * tt
                    if py < TY + 60:
                        blad(c, px, py, 24, 7, rng.uniform(0, 6) + tt * 8, hexc('#9a6a33'))
        wereld(ctx, cam, u, fig)
        if t_raak < u < t_raak + 0.25:
            ctx.set_source_rgba(1, 1, 1, 0.75 * (1 - (u - t_raak) / 0.25))
            ctx.paint()
        vignet(ctx, 0.0)

    # 5: pijn, zwelling
    def s5(self, ctx, u, d):
        f = u / d
        hx = 1360
        stoel = TY + 40
        z = lerp(1.15, 1.9, smooth(f))
        p = dict(STAAN, hy=86, heup=(1.5, 1.3), knie=(1.9, 1.6), romp=0.75 + 0.03 * math.sin(u * 3), hoofd=0.2,
                 arm=(-0.14, -0.1), elleboog=(-0.76, -0.7), gezicht='pijn')
        info = {}

        def fig(c):
            # boomstam om op te zitten
            c.set_source_rgba(*hexc('#6b4a2c'))
            rrect(c, hx - 330, stoel - 150, 420, 120, 50)
            c.fill()
            c.set_source_rgba(*hexc('#7a5634'))
            ellipse(c, hx + 85, stoel - 90, 22, 58)
            c.fill()
            c.set_source_rgba(*hexc('#4f7f3a', 0.8))
            ellipse(c, hx - 180, stoel - 148, 90, 14)
            c.fill()
            schaduw(c, hx + 60, stoel + 8, 160)
            info.update(persoon(c, hx, stoel, 1.6, p, kijk=1))
            kx, ky = info['kuit']
            zw = 0.4 + 0.6 * smooth(f)
            gloed(c, kx + 4, ky, 70 * zw, (0.9, 0.15, 0.1), 0.65)
            c.set_source_rgba(*hexc('#e8907a'))
            ellipse(c, kx + 6, ky, 24 * zw + 4, 34 * zw + 6)
            c.fill()
            for dx in (-6, 10):
                c.set_source_rgba(0.45, 0.05, 0.05, 1)
                ellipse(c, kx + 6 + dx, ky - 4, 3.5, 3.5)
                c.fill()
            # pijnringen op het ritme van het hart
            for k in range(3):
                r = ((u * 1.6 + k / 3) % 1)
                c.set_source_rgba(1, 0.2, 0.15, 0.6 * (1 - r))
                c.set_line_width(5)
                ellipse(c, kx + 6, ky, 40 + 110 * r, 40 + 110 * r)
                c.stroke()
        cam = (lerp(1360, hx + 110, smooth(f)), lerp(CAM_Y - 60, TY - 160, smooth(f)), z)
        wereld(ctx, cam, u, fig, voorgrond=False)
        puls = 0.5 + 0.5 * math.sin(u * 2 * PI * 1.6)
        g = cairo.RadialGradient(W / 2, H / 2, 350, W / 2, H / 2, 1100)
        g.add_color_stop_rgba(0, 0.6, 0, 0, 0)
        g.add_color_stop_rgba(1, 0.6, 0, 0, 0.25 + 0.2 * puls)
        ctx.set_source(g)
        ctx.paint()
        vignet(ctx)

    # 6: wankelen, dubbel zien, oogleden zakken
    def s6(self, ctx, u, d):
        f = u / d
        tx = 1500
        hx = lerp(1080, 1420, smooth(f * 0.95))
        fs = u * 3.0
        wankel = 0.14 * math.sin(u * 2.3)
        lean = 0.12 + wankel + 0.1 * f

        def fig(c):
            stam(c, tx + 210, 1800, TY + 20, 170, hexc('#4a6a4c'), hexc('#2c4130'), True)
            schaduw(c, hx, TY + 50, 120)
            p = dict(loop_pose(fs, slap=0.6), romp=lean, hoofd=0.3 + 0.15 * math.sin(u * 1.7), gezicht='moe')
            if f > 0.7:
                k = fase(f, 0.7, 0.9)
                p['arm'] = (lerp(p['arm'][0], 1.7, k), p['arm'][1])
                p['elleboog'] = (lerp(0.35, 0.2, k), 0.35)
            persoon(c, hx, TY + 50, 1.6, p, kijk=1)
        cam = (lerp(1320, 1450, f), CAM_Y - 40, 1.12 + 0.03 * math.sin(u * 1.3))
        s, c = nieuw(W, H)
        wereld(c, cam, u, fig)
        dx = lerp(4, 34, smooth(f)) * (0.7 + 0.3 * math.sin(u * 2.1))
        ctx.set_source_surface(s, -dx, 0)
        ctx.paint()
        ctx.set_source_surface(s, dx, dx * 0.15)
        ctx.paint_with_alpha(0.5)
        # oogleden
        uk = (u - 1.2) % 2.4
        knip = math.sin(uk / 0.3 * PI) if u > 1.2 and uk < 0.3 else 0
        dicht = lerp(0.0, 0.2, smooth(f)) + 0.32 * knip
        for boven in (True, False):
            hh = H * dicht * (1.0 if boven else 0.8)
            ctx.set_source_rgba(0.02, 0.01, 0.01, 1)
            if boven:
                ctx.move_to(-10, -10)
                ctx.line_to(W + 10, -10)
                ctx.line_to(W + 10, hh * 0.6)
                ctx.curve_to(W * 0.7, hh * 1.25, W * 0.3, hh * 1.25, -10, hh * 0.6)
            else:
                ctx.move_to(-10, H + 10)
                ctx.line_to(W + 10, H + 10)
                ctx.line_to(W + 10, H - hh * 0.6)
                ctx.curve_to(W * 0.7, H - hh * 1.2, W * 0.3, H - hh * 1.2, -10, H - hh * 0.6)
            ctx.close_path()
            ctx.fill()
        vignet(ctx, 0.1 * f)

    # 7: zenuw -> spier, gif blokkeert het signaal
    def s7(self, ctx, u, d):
        f = u / d
        med_achtergrond(ctx, u)
        cx, cy, s = W / 2, 760, 1.0
        m = self.masker(cx, cy, s)
        teken_lichaam(ctx, m, cx, cy, s)

        def P(x, y):
            return (cx + x * s, cy + y * s)
        brein = P(0, -340)
        ctx.set_source_rgba(0.6, 0.85, 1, 0.25 + 0.1 * math.sin(u * 4))
        ellipse(ctx, *brein, 55, 45)
        ctx.fill()
        gloed(ctx, *brein, 120, (0.5, 0.8, 1), 0.35)
        rug = [P(0, -300), P(0, -200), P(0, 0), P(0, 220)]
        zenuwen = [
            [P(0, -200), P(-120, -175), P(-185, -40), P(-205, 100), P(-220, 330)],
            [P(0, -200), P(120, -175), P(185, -40), P(205, 100), P(220, 330)],
            [P(0, 220), P(-70, 300), P(-85, 520), P(-92, 700), P(-98, 860)],
            [P(0, 220), P(70, 300), P(85, 520), P(92, 700), P(98, 860)],
        ]
        spieren = [(-195, 0, 34, 70), (195, 0, 34, 70), (-215, 220, 26, 60), (215, 220, 26, 60),
                   (-85, 420, 46, 100), (85, 420, 46, 100), (-95, 720, 32, 80), (95, 720, 32, 80)]
        gif = fase(f, 0.3, 0.55)
        for k, (x, y, rx, ry) in enumerate(spieren):
            actief = 0.5 + 0.5 * math.sin(u * 7 + k)
            kl = mixc((1.0, 0.35, 0.4, 1), (0.35, 0.35, 0.4, 1), gif)
            ctx.set_source_rgba(*kl[:3], (0.35 + 0.35 * actief * (1 - gif)))
            ellipse(ctx, *P(x, y), rx * s, ry * s)
            ctx.fill()
        gloei_lijn(ctx, rug, (0.6, 0.9, 1), 7)
        for z in zenuwen:
            gloei_lijn(ctx, z, (0.6, 0.9, 1), 4.5)
        # signalen
        for k, z in enumerate(zenuwen):
            for j in range(3):
                pf = ((u * 0.9 + j / 3 + k * 0.1) % 1)
                x, y = punt_op(z, pf)
                if gif > 0.5 and pf > 0.55:
                    # geblokkeerd: rood en stopt bij de spier
                    x, y = punt_op(z, 0.55)
                    gloed(ctx, x, y, 26, (1, 0.2, 0.2), 0.8 * (1 - (pf - 0.55) / 0.45))
                else:
                    gloed(ctx, x, y, 22, (1, 1, 0.7), 0.95)
        # gifdeeltjes die naar de verbindingen stromen
        if gif > 0:
            rng = np.random.default_rng(4)
            for z in zenuwen:
                jx, jy = punt_op(z, 0.55)
                for _ in range(14):
                    a = rng.uniform(0, 2 * PI)
                    r0 = rng.uniform(80, 260)
                    k = clamp(gif * 1.3 - rng.uniform(0, 0.3))
                    r = r0 * (1 - k) + 14 * k + 6 * math.sin(u * 5 + a)
                    gloed(ctx, jx + math.cos(a) * r, jy + math.sin(a) * r, 12, (0.4, 1, 0.3), 0.8 * gif)
                if gif > 0.6:
                    a = 0.9 * (0.6 + 0.4 * math.sin(u * 9))
                    ctx.set_source_rgba(1, 0.25, 0.25, a)
                    ctx.set_line_width(7)
                    for sx in (-1, 1):
                        ctx.move_to(jx - 18, jy - 18 * sx)
                        ctx.line_to(jx + 18, jy + 18 * sx)
                    ctx.stroke()
        # labels
        if f > 0.08:
            a = fase(f, 0.08, 0.18)
            x, y = punt_op(zenuwen[1], 0.35)
            ctx.set_source_rgba(1, 1, 1, 0.6 * a)
            ctx.set_line_width(2.5)
            ctx.move_to(x + 10, y)
            ctx.line_to(x + 90, y - 80)
            ctx.stroke()
            tekst(ctx, 'NERVE', x + 100, y - 100, 42, (0.7, 0.92, 1, a), anker='links')
            mx, my = P(215, 220)
            ctx.move_to(mx + 30, my)
            ctx.line_to(mx + 70, my + 70)
            ctx.stroke()
            tekst(ctx, 'MUSCLE', mx - 30, my + 100, 42, (1, 0.6, 0.6, a), anker='links')
        if gif > 0.3:
            a = fase(f, 0.45, 0.55)
            x, y = punt_op(zenuwen[0], 0.55)
            tekst(ctx, 'BLOCKED', x - 110, y - 10, 46, (0.5, 1, 0.4, a), (0, 0, 0, 0.6 * a), 8)
        vignet(ctx)

    # 8: tegen een reuzenboom, kan niet slikken of praten
    def s8(self, ctx, u, d):
        f = u / d
        bx = 1180
        z = lerp(1.6, 1.12, smooth(f))
        adem = math.sin(u * 2 * PI * 0.35)

        def fig(c):
            stam(c, bx, 1300, TY + 40, 300, hexc('#4f6b4c'), hexc('#26382a'), True, np.random.default_rng(2),
                 hexc('#6c9a4a'))
            c.set_source_rgba(*HIKER['tas'])
            rrect(c, bx + 470, TY - 50, 70, 95, 16)
            c.fill()
            schaduw(c, bx + 300, TY + 60, 200)
            p = dict(STAAN, hy=145 + 2 * adem, heup=(1.45, 1.35), knie=(0.15, 0.3), romp=-0.32 + 0.015 * adem,
                     hoofd=0.75, arm=(0.25, 0.05), elleboog=(0.15, 0.1),
                     gezicht='moe' if (u % 3) > 0.4 else 'dicht')
            persoon(c, bx + 220, TY + 55, 1.6, dict(p), kijk=1, kl=dict(HIKER, tas=None))
        cam = (bx + 300, lerp(TY - 230, CAM_Y - 40, smooth(f)), z)
        wereld(ctx, cam, u, fig, stralen_sterkte=0.6)
        # nevel
        for k in range(4):
            xx = (k * 420 + u * 40) % (W + 800) - 400
            g = cairo.RadialGradient(xx, 1250 + k * 90, 0, xx, 1250 + k * 90, 500)
            g.add_color_stop_rgba(0, 0.9, 0.97, 0.92, 0.25)
            g.add_color_stop_rgba(1, 0.9, 0.97, 0.92, 0)
            ctx.set_source(g)
            ctx.paint()
        vignet(ctx, 0.15)

    # 9: longen en middenrif vallen stil
    def s9(self, ctx, u, d):
        f = u / d
        med_achtergrond(ctx, u)
        cx, cy, s = W / 2, 1200, 2.0
        m = self.masker(cx, cy, s)
        teken_lichaam(ctx, m, cx, cy, s, 0.9)
        amp = lerp(0.09, 0.004, smooth(f * 1.15))
        frq = lerp(0.45, 0.3, f)
        ad = math.sin(u * 2 * PI * frq)
        sc = 1 + amp * ad
        lcx, lcy = cx, 760
        lijn(ctx, (lcx, 380), (lcx, 640), 30, (0.6, 0.85, 1, 0.5))
        for zij in (-1, 1):
            ctx.save()
            ctx.translate(lcx + zij * 150, lcy)
            ctx.scale(sc, sc)
            pts = [(zij * -20, -260), (zij * 60, -220), (zij * 130, -60), (zij * 150, 160), (zij * 90, 250),
                   (zij * -40, 240), (zij * -90, 120), (zij * -70, -120)]
            catmull(ctx, pts)
            g = cairo.RadialGradient(zij * 20, -40, 20, 0, 0, 300)
            g.add_color_stop_rgba(0, 1, 0.6, 0.65, 0.9)
            g.add_color_stop_rgba(1, 0.75, 0.25, 0.35, 0.85)
            ctx.set_source(g)
            ctx.fill_preserve()
            ctx.set_source_rgba(1, 0.8, 0.8, 0.8)
            ctx.set_line_width(3)
            ctx.stroke()
            for k in range(5):                     # luchtwegjes
                ctx.move_to(zij * -40, -180)
                ctx.curve_to(zij * 10, -100 + k * 40, zij * 40, -40 + k * 50, zij * (40 + k * 18), 40 + k * 40)
            ctx.set_source_rgba(1, 0.85, 0.85, 0.35)
            ctx.set_line_width(4)
            ctx.stroke()
            ctx.restore()
        # hart (klopt nog)
        slag = math.exp(-((u * 1.25) % 1) * 7)
        hs = 1 + 0.12 * slag
        ctx.save()
        ctx.translate(lcx + 40, lcy + 120)
        ctx.scale(hs, hs)
        ctx.move_to(0, 60)
        ctx.curve_to(-90, 0, -60, -70, 0, -30)
        ctx.curve_to(60, -70, 90, 0, 0, 60)
        ctx.set_source_rgba(0.95, 0.2, 0.3, 0.95)
        ctx.fill()
        ctx.restore()
        # middenrif
        rood = fase(f, 0.15, 0.6)
        dy = 40 * amp / 0.09 * ad
        ctx.move_to(cx - 330, lcy + 330)
        ctx.curve_to(cx - 200, lcy + 160 + dy, cx + 200, lcy + 160 + dy, cx + 330, lcy + 330)
        kl = mixc((1, 0.55, 0.6, 1), (0.85, 0.1, 0.12, 1), rood)
        for w, a in ((40, 0.15), (18, 1.0)):
            ctx.set_source_rgba(*kl[:3], a)
            ctx.set_line_width(w)
            ctx.stroke_preserve()
        ctx.new_path()
        tekst(ctx, 'DIAPHRAGM', cx, lcy + 420, 44, (1, 0.7, 0.7, fase(f, 0.1, 0.2)))
        # gif
        rng = np.random.default_rng(8)
        for _ in range(40):
            x0 = cx + rng.uniform(-330, 330)
            k = clamp(rood * 1.4 - rng.uniform(0, 0.4))
            y = lerp(lcy + 700, lcy + 250 + rng.uniform(-30, 30), k)
            gloed(ctx, x0, y + 8 * math.sin(u * 4 + x0), 12, (0.4, 1, 0.3), 0.7 * rood)
        # ademhalingsgrafiek
        gx0, gx1, gy = 120, 960, 1640
        ctx.set_source_rgba(1, 1, 1, 0.15)
        rrect(ctx, gx0 - 30, gy - 110, gx1 - gx0 + 60, 220, 24)
        ctx.fill()
        tekst(ctx, 'BREATHING', gx0, gy - 80, 34, (0.8, 0.9, 1, 0.9), anker='links')
        ctx.move_to(gx0, gy)
        for i in range(181):
            x = lerp(gx0, gx1, i / 180)
            tt = u - (180 - i) / 180 * 4.0
            ff = clamp(tt / d)
            a = lerp(0.09, 0.004, smooth(ff * 1.15)) / 0.09
            ctx.line_to(x, gy + 10 - 70 * a * math.sin(tt * 2 * PI * lerp(0.45, 0.3, ff)) * (tt > 0))
        kl = mixc((0.5, 1, 0.6, 1), (1, 0.3, 0.3, 1), smooth(f))
        ctx.set_source_rgba(*kl[:3], 1)
        ctx.set_line_width(5)
        ctx.stroke()
        vignet(ctx)

    # 10: hij ligt op het pad, camera stijgt op; hart klopt nog, adem staat stil
    def s10(self, ctx, u, d):
        f = u / d
        hx = 1300
        omhoog = smooth(fase(f, 0.25, 1.0))
        cam = (1320, lerp(TY - 180, 1250, omhoog), lerp(1.45, 1.0, smooth(f)))

        def fig(c):
            c.set_source_rgba(*HIKER['tas'])
            rrect(c, hx + 380, TY + 10, 90, 70, 16)
            c.fill()
            schaduw(c, hx, TY + 70, 260, 0.35)
            p = dict(STAAN, heup=(0.1, -0.05), knie=(0.15, 0.05), arm=(0.25, -0.2), elleboog=(0.1, 0.3),
                     hoofd=0.1, gezicht='moe' if (u % 2.5) > 0.3 else 'dicht')
            persoon(c, hx + 300, TY + 30, 1.5, p, kijk=1, kl=dict(HIKER, tas=None), rot=-PI / 2)
        wereld(ctx, cam, u, fig, stralen_sterkte=1.2)
        vignet(ctx, 0.1)
        # monitor-sporen
        a = fase(f, 0.05, 0.15)
        ctx.set_source_rgba(0, 0, 0, 0.55 * a)
        rrect(ctx, 70, 1430, W - 140, 330, 28)
        ctx.fill()
        tekst(ctx, 'HEART', 110, 1478, 34, (0.6, 1, 0.6, a), anker='links')
        tekst(ctx, 'BREATHING', 110, 1628, 34, (1, 0.5, 0.5, a), anker='links')
        ctx.move_to(110, 1560)
        for i in range(241):
            x = lerp(110, W - 110, i / 240)
            tt = u - (240 - i) / 240 * 3.0
            ph = (tt * 1.2) % 1
            y = -110 * math.exp(-((ph - 0.3) / 0.025) ** 2) + 35 * math.exp(-((ph - 0.36) / 0.03) ** 2) \
                - 18 * math.exp(-((ph - 0.6) / 0.06) ** 2)
            ctx.line_to(x, 1570 + y)
        ctx.set_source_rgba(0.4, 1, 0.5, a)
        ctx.set_line_width(4.5)
        ctx.stroke()
        ctx.move_to(110, 1700)
        ctx.line_to(W - 110, 1700)
        ctx.set_source_rgba(1, 0.35, 0.35, a * (0.6 + 0.4 * math.sin(u * 6)))
        ctx.set_line_width(4.5)
        ctx.stroke()

    # 11: helikopter bij zonsopgang -> ziekenhuis met antigif en beademing
    def s11(self, ctx, u, d):
        knip = d * 0.42
        if u < knip:
            self._heli(ctx, u, knip)
        else:
            self._ziekenhuis(ctx, u - knip, d - knip)
        dd = abs(u - knip)
        if dd < 0.25:
            ctx.set_source_rgba(1, 1, 1, 0.9 * (1 - dd / 0.25))
            ctx.paint()

    def _heli(self, ctx, u, d):
        f = u / d
        g = cairo.LinearGradient(0, 0, 0, H)
        for st, k in ((0, '#2c2f63'), (0.35, '#a0558a'), (0.6, '#f08a4b'), (0.72, '#ffd27a'), (1, '#ffd27a')):
            g.add_color_stop_rgba(st, *hexc(k))
        ctx.set_source(g)
        ctx.paint()
        gloed(ctx, 700, 1330, 520, (1, 0.85, 0.5), 0.8)
        ctx.set_source_rgba(1, 0.95, 0.8, 1)
        ellipse(ctx, 700, 1330, 120, 120)
        ctx.fill()
        rng = np.random.default_rng(21)
        for laag, (y0, kl, par) in enumerate(((1300, '#3a3550', 0.2), (1420, '#262a3a', 0.5), (1560, '#141a22', 1.0))):
            for _ in range(28):
                x = (rng.uniform(-200, W + 400) - u * 40 * par) % (W + 400) - 200
                kroon(ctx, x, y0 + rng.uniform(-40, 60), rng.uniform(110, 190), hexc(kl), mixc(hexc(kl), hexc('#ffb070'), 0.25), rng, 6)
            ctx.set_source_rgba(*hexc(kl))
            ctx.rectangle(0, y0 + 40, W, H)
            ctx.fill()
        # helikopter
        x = lerp(-250, 1250, f)
        y = 760 + 25 * math.sin(u * 1.5)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(0.08)
        ctx.set_source_rgba(*hexc('#d23a32'))
        ctx.move_to(-40, -40)
        ctx.curve_to(70, -70, 150, -40, 160, 10)
        ctx.curve_to(150, 50, 60, 60, -40, 40)
        ctx.close_path()
        ctx.fill()
        lijn(ctx, (-40, 0), (-260, -20), 26, hexc('#d23a32'))
        lijn(ctx, (-255, -20), (-275, -70), 14, hexc('#d23a32'))
        ctx.set_source_rgba(*hexc('#9fd3ff', 0.9))
        ctx.move_to(80, -45)
        ctx.curve_to(130, -40, 152, -10, 156, 8)
        ctx.line_to(90, 8)
        ctx.close_path()
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.rectangle(-20, -12, 60, 22)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#d23a32'))
        ctx.rectangle(4, -12, 12, 22)
        ctx.rectangle(-9, -5, 38, 8)
        ctx.fill()
        lijn(ctx, (-40, 70), (130, 70), 7, hexc('#333333'))
        lijn(ctx, (0, 45), (-10, 70), 6, hexc('#333333'))
        lijn(ctx, (90, 45), (100, 70), 6, hexc('#333333'))
        lijn(ctx, (40, -60), (40, -78), 10, hexc('#333333'))
        for k in range(3):
            a = 0.25 + 0.15 * math.sin(u * 40 + k * 2)
            ctx.set_source_rgba(0.15, 0.15, 0.2, a)
            ellipse(ctx, 40, -80, 260 - k * 40, 7)
            ctx.fill()
        ctx.set_source_rgba(0.15, 0.15, 0.2, 0.4)
        ellipse(ctx, -270, -45, 8, 50 * abs(math.sin(u * 30)) + 10)
        ctx.fill()
        ctx.restore()
        vignet(ctx)

    def _ziekenhuis(self, ctx, u, d):
        f = u / d
        z = lerp(1.0, 1.08, smooth(f))
        ctx.save()
        ctx.translate(W / 2, H / 2)
        ctx.scale(z, z)
        ctx.translate(-W / 2 - 20 * f, -H / 2)
        g = cairo.LinearGradient(0, 0, 0, 1350)
        g.add_color_stop_rgba(0, *hexc('#e8f3f1'))
        g.add_color_stop_rgba(1, *hexc('#cfe4e2'))
        ctx.set_source(g)
        ctx.rectangle(-200, -200, W + 400, 1550)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#a9bfbf'))
        ctx.rectangle(-200, 1350, W + 400, 800)
        ctx.fill()
        # raam met zonsopgang
        g = cairo.LinearGradient(0, 300, 0, 820)
        g.add_color_stop_rgba(0, *hexc('#f6b37a'))
        g.add_color_stop_rgba(1, *hexc('#ffe2a8'))
        ctx.set_source(g)
        rrect(ctx, 90, 300, 380, 520, 16)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.set_line_width(14)
        rrect(ctx, 90, 300, 380, 520, 16)
        ctx.stroke()
        lijn(ctx, (280, 300), (280, 820), 10, (1, 1, 1, 1))
        # lichtbundel op de vloer
        ctx.set_source_rgba(1, 0.9, 0.7, 0.18)
        ctx.move_to(90, 820)
        ctx.line_to(470, 820)
        ctx.line_to(820, 1700)
        ctx.line_to(250, 1700)
        ctx.close_path()
        ctx.fill()
        # monitor
        ctx.set_source_rgba(*hexc('#2a3238'))
        rrect(ctx, 640, 360, 330, 230, 18)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#0c1418'))
        rrect(ctx, 658, 378, 294, 194, 10)
        ctx.fill()
        ctx.move_to(670, 470)
        for i in range(121):
            x = lerp(670, 940, i / 120)
            ph = ((u - (120 - i) / 120 * 2.0) * 1.25) % 1
            y = -60 * math.exp(-((ph - 0.3) / 0.025) ** 2) + 20 * math.exp(-((ph - 0.36) / 0.03) ** 2)
            ctx.line_to(x, 470 + y)
        ctx.set_source_rgba(0.4, 1, 0.5, 1)
        ctx.set_line_width(3.5)
        ctx.stroke()
        tekst(ctx, 'HR 78', 880, 540, 30, (0.4, 1, 0.5, 1))
        # infuus met antigif
        lijn(ctx, (600, 480), (600, 1360), 8, hexc('#9aa4a8'))
        lijn(ctx, (560, 480), (640, 480), 8, hexc('#9aa4a8'))
        ctx.set_source_rgba(0.85, 0.95, 1, 0.9)
        rrect(ctx, 548, 500, 104, 150, 20)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.85, 0.3, 0.85)
        rrect(ctx, 556, 560, 88, 82, 14)
        ctx.fill()
        tekst(ctx, 'ANTI', 600, 586, 24, (0.2, 0.15, 0.05, 1))
        tekst(ctx, 'VENOM', 600, 614, 22, (0.2, 0.15, 0.05, 1))
        druppel = (u * 1.4) % 1
        ctx.set_source_rgba(0.95, 0.85, 0.3, 0.9)
        ellipse(ctx, 600, 680 + druppel * 40, 5, 7)
        ctx.fill()
        ctx.move_to(600, 700)
        ctx.curve_to(600, 900, 520, 980, 470, 1060)
        ctx.set_source_rgba(0.8, 0.9, 0.95, 0.9)
        ctx.set_line_width(5)
        ctx.stroke()
        # beademingsmachine
        ctx.set_source_rgba(*hexc('#dfe6e8'))
        rrect(ctx, 760, 820, 230, 520, 24)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#0c1418'))
        rrect(ctx, 785, 850, 180, 120, 10)
        ctx.fill()
        balg = 0.5 + 0.5 * math.sin(u * 2 * PI * 0.3)
        ctx.move_to(800, 920)
        for i in range(61):
            x = lerp(800, 950, i / 60)
            ctx.line_to(x, 920 - 35 * max(0, math.sin((u - (60 - i) / 60 * 3) * 2 * PI * 0.3)))
        ctx.set_source_rgba(0.4, 0.85, 1, 1)
        ctx.set_line_width(3)
        ctx.stroke()
        hb = 120 + 90 * balg
        ctx.set_source_rgba(*hexc('#8fd0e8', 0.85))
        rrect(ctx, 815, 1300 - hb - 30, 120, hb, 10)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.6)
        for k in range(5):
            yy = 1300 - 30 - hb * (k + 0.5) / 5
            lijn(ctx, (820, yy), (930, yy), 3, (1, 1, 1, 0.6))
        # dokter (achter het bed)
        persoon(ctx, 470, 1330, 1.45, dict(STAAN, arm=(0.9, 0.2), elleboog=(1.2, 0.3), romp=0.08, hoofd=0.25),
                kijk=-1, kl=DOKTER)
        # bed + patiënt
        ctx.set_source_rgba(*hexc('#8a9aa2'))
        rrect(ctx, 30, 1180, 720, 40, 10)
        ctx.fill()
        lijn(ctx, (60, 1220), (60, 1420), 14, hexc('#8a9aa2'))
        lijn(ctx, (720, 1220), (720, 1420), 14, hexc('#8a9aa2'))
        ctx.set_source_rgba(1, 1, 1, 1)
        rrect(ctx, 40, 1090, 700, 110, 30)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 1)
        rrect(ctx, 50, 1020, 190, 90, 40)
        ctx.fill()
        adem = 0.5 + 0.5 * math.sin(u * 2 * PI * 0.3)
        pi = persoon(ctx, 720, 1105, 1.25, dict(STAAN, gezicht='dicht', arm=(0.1, 0.1)), kijk=1,
                     kl=dict(HIKER, tas=None, hoed=None), rot=-PI / 2)
        mx, my = pi['hoofd'][0] + 8, pi['hoofd'][1] - 30
        ctx.set_source_rgba(*hexc('#9cc8dc'))
        catmull(ctx, [(345, 1050 - 8 * adem), (480, 1035 - 14 * adem), (700, 1060), (735, 1110), (700, 1170),
                      (345, 1170)])
        ctx.fill()
        ctx.set_source_rgba(*hexc('#7fb0c6'))
        rrect(ctx, 340, 1040 - 8 * adem, 70, 135, 18)
        ctx.fill()
        # masker + slang
        ctx.set_source_rgba(0.85, 0.95, 1, 0.85)
        ellipse(ctx, mx, my, 26, 20)
        ctx.fill()
        ctx.move_to(mx + 5, my - 15)
        ctx.curve_to(260, 860, 600, 900, 800, 1000)
        ctx.set_source_rgba(0.8, 0.88, 0.92, 1)
        ctx.set_line_width(14)
        ctx.stroke()
        ctx.restore()
        stralen(ctx, u, 0.5, (1, 0.9, 0.7))
        vignet(ctx, 0.0)

    # 12: de cobra glijdt weg, camera stijgt naar het licht
    def s12(self, ctx, u, d):
        f = u / d
        bx = lerp(1500, 800, smooth(f * 0.9))
        omhoog = fase(f, 0.55, 1.0)
        cam = (bx + 200, lerp(CAM_Y + 40, 900, omhoog), lerp(1.35, 1.0, smooth(f)))

        def fig(c):
            cobra(c, cobra_lijn(bx, TY + 20, -1, 900, fase=u * 7, golf=1.5), 42, tong=tong_flits(u, 1.4))
            for k, x in enumerate((900, 700, 560)):
                varen(c, x, TY + 160, 420, -0.4 + 0.3 * k, 0.6, hexc('#1d4a2a'), 16, hexc('#3f7a45'))
        wereld(ctx, cam, u, fig, voorgrond=False, stralen_sterkte=1.4)
        vignet(ctx)


# ------------------------------------------------------------------ timing + render
def tijden_shots(sc):
    sleutel = hashlib.md5(json.dumps([sc.get('stem'), sc.get('snelheid'), sc.get('pauze'), sc.get('slot'),
                                      [s['tekst'] for s in sc['shots']]]).encode()).hexdigest()
    cache = MAP / '.tijden.json'
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get('sleutel') == sleutel:
            return c['duren']
    from bouw import stem_en_tijden
    _, _, tijden, totaal = stem_en_tijden(sc)
    duren = []
    for i in range(len(tijden)):
        start = 0 if i == 0 else tijden[i][0] - 0.12
        eind = tijden[i + 1][0] - 0.12 if i + 1 < len(tijden) else totaal
        duren.append(eind - start)
    cache.write_text(json.dumps({'sleutel': sleutel, 'duren': duren}))
    return duren


_shots = None


def _init(duren):
    global _shots
    _shots = Shots(duren)


def _render(arg):
    nr, i = arg
    return bytes(_shots.frame(nr, i / FPS).get_data())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    sc = json.loads((MAP / 'script.json').read_text(encoding='utf-8'))
    duren = tijden_shots(sc)
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren))
    if a.stills:
        from PIL import Image
        sh = Shots(duren)
        uit = Path('/tmp/claude-0/s/283160760803/cobra_ref')
        uit.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.1, 0.4, 0.7, 0.95):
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
    with mp.get_context('spawn').Pool(4, initializer=_init, initargs=(duren,)) as pool:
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


if __name__ == '__main__':
    main()
