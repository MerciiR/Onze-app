#!/usr/bin/env python3
"""
"The laziest genius on the sea floor": geanimeerde Short met een eigen zeesterfiguur.

Formule: probleem -> slimme oplossing -> "That's ___" (+ badge en teller),
getekende 2.5D-doorsnede van de zeebodem, snelle voice-over, woord-voor-woord
ondertitels, muziek en geluidseffecten. Alles lokaal gegenereerd.

  python3 shorts/zeester.py --stills   # één beeld per zin (snelle check)
  python3 shorts/zeester.py            # volledige video -> shorts/uit/zeester.mp4
"""
import argparse
import math
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

W, H = 1080, 1920
FPS = 30
SR = 48000
UIT = Path(__file__).parent / 'uit'
FONT = 'Inter Display Black'

# ---------------------------------------------------------------- script
# (tekst, beat, badge)
REGELS = [
    ("This lazy starfish has the best nap spot on the whole sea floor.", 'intro', None),
    ("Under a rock, he's already got a roof over his head.", 'intro2', None),
    ("But one pink leg is always sticking out.", 'been', None),
    ("And a hungry crab can easily spot it.", 'krab', None),
    ("One afternoon, the crab sneaks up, and snips it right off!", 'knip', None),
    ("So over the next few months, he grows a brand new one.", 'groei', None),
    ("That's regeneration.", 'badge', 'REGENERATION'),
    ("But now he's starving, and the only snack around is a clam, shut tight.", 'honger', None),
    ("So he hugs it, pulls it open just a crack, and pushes his own stomach inside.", 'eet', None),
    ("That's an inside-out lunch.", 'badge', 'INSIDE-OUT LUNCH'),
    ("But then the tide goes out, and his rock bakes in the hot sun.", 'eb', None),
    ("So he squeezes into a tide pool, and holds on with hundreds of tiny tube feet.", 'poel', None),
    ("That's suction power.", 'badge', 'SUCTION POWER'),
    ("But a seagull is circling above, looking for something pink.", 'meeuw', None),
    ("So he keeps watch, with a tiny eye at the tip of every arm.", 'ogen', None),
    ("That's five lookouts.", 'badge', 'FIVE LOOKOUTS'),
    ("When the tide rolls back in, the seagull gives up, and he slides right back under his rock.", 'vloed', None),
    ("No brain. No worries.", 'slot', None),
]
BADGES = [r[2] for r in REGELS if r[2]]


# ---------------------------------------------------------------- hulpjes

def hexc(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def smooth(f):
    f = min(max(f, 0.0), 1.0)
    return f * f * (3 - 2 * f)


def lerp(a, b, f):
    return a + (b - a) * f


def back_out(f):              # overshoot (pop)
    f = min(max(f, 0.0), 1.0)
    c = 2.2
    return 1 + (c + 1) * (f - 1) ** 3 + c * (f - 1) ** 2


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


def ellipse(ctx, x, y, rx, ry):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(max(rx, 0.01), max(ry, 0.01))
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def rrect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def radial(ctx, x, y, r, licht, donker, off=(-0.35, -0.4)):
    g = cairo.RadialGradient(x + off[0] * r, y + off[1] * r, r * 0.05, x, y, r * 1.15)
    g.add_color_stop_rgba(0, *licht)
    g.add_color_stop_rgba(1, *donker)
    return g


def tekst(ctx, s, x, y, size, vul=(1, 1, 1, 1), rand=(0.1, 0.06, 0.12, 1), rw=10, anker='mid'):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    xb, yb, w, h, xa, _ = ctx.text_extents(s)
    if anker == 'mid':
        x0 = x - w / 2 - xb
    else:
        x0 = x - xb
    y0 = y - h / 2 - yb
    ctx.move_to(x0, y0)
    ctx.text_path(s)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if rw:
        ctx.set_source_rgba(*rand)
        ctx.set_line_width(rw)
        ctx.stroke_preserve()
    ctx.set_source_rgba(*vul)
    ctx.fill()
    return w


# ---------------------------------------------------------------- wereld
FLOOR = 1310          # bovenkant zand
FRONT = 1385          # begin doorsnede
WATER_HOOG, WATER_LAAG = 300, 1268
THUIS = (720, 1262)
CLAM = (330, 1300)
POEL = (235, 1330)

ROTS = [(545, 1312), (560, 1180), (600, 1040), (690, 950), (820, 915), (950, 945), (1030, 1040),
        (1065, 1180), (1050, 1312), (990, 1312), (975, 1225), (900, 1205), (780, 1200), (660, 1215), (618, 1312)]


def achtergrond(ctx, t, water_y, zon, hitte):
    # lucht
    g = cairo.LinearGradient(0, 0, 0, water_y)
    g.add_color_stop_rgba(0, *hexc('#7cc8ff'))
    g.add_color_stop_rgba(1, *hexc('#d7f1ff'))
    ctx.set_source(g)
    ctx.rectangle(-400, -600, W + 800, water_y + 600)
    ctx.fill()
    # zon
    zx, zy, zr = 860, 150, 70 + 40 * zon
    ctx.save()
    ctx.translate(zx, zy)
    ctx.rotate(t * 0.25)
    for k in range(12):
        ctx.rotate(math.pi / 6)
        ctx.move_to(zr + 14, -9)
        ctx.line_to(zr + 40 + 25 * zon, 0)
        ctx.line_to(zr + 14, 9)
        ctx.close_path()
    ctx.set_source_rgba(*hexc('#ffd94a', 0.9))
    ctx.fill()
    ctx.restore()
    ctx.set_source(radial(ctx, zx, zy, zr, hexc('#fff7b0'), hexc('#ffc21f')))
    ellipse(ctx, zx, zy, zr, zr)
    ctx.fill()
    # wolken
    for (cx, cy, s, v) in ((180, 120, 1.0, 9), (520, 210, 0.8, 6), (-60, 260, 0.7, 7), (1000, 300, 0.6, 11)):
        x = (cx + t * v) % (W + 400) - 200
        ctx.set_source_rgba(1, 1, 1, 0.95)
        for dx, dy, r in ((0, 0, 48), (45, -18, 58), (95, 0, 46), (45, 12, 50)):
            ellipse(ctx, x + dx * s, cy + dy * s, r * s, r * s * 0.8)
            ctx.fill()

    # water (doorsnede)
    if water_y < FRONT:
        g = cairo.LinearGradient(0, water_y, 0, FRONT)
        g.add_color_stop_rgba(0, *hexc('#55c3f0'))
        g.add_color_stop_rgba(1, *hexc('#1d79c4'))
        ctx.set_source(g)
        ctx.move_to(-400, water_y)
        for x in range(-400, W + 401, 30):
            ctx.line_to(x, water_y + 7 * math.sin(x * 0.02 + t * 2.2))
        ctx.line_to(W + 400, FRONT)
        ctx.line_to(-400, FRONT)
        ctx.close_path()
        ctx.fill()
        # lichtstralen
        ctx.save()
        ctx.rectangle(-400, water_y, W + 800, FRONT - water_y)
        ctx.clip()
        for k in range(7):
            x = 80 + k * 170 + 40 * math.sin(t * 0.5 + k)
            ctx.move_to(x, water_y)
            ctx.line_to(x + 60, water_y)
            ctx.line_to(x - 140, FRONT)
            ctx.line_to(x - 260, FRONT)
            ctx.close_path()
            ctx.set_source_rgba(1, 1, 1, 0.07 + 0.03 * math.sin(t * 1.3 + k * 2))
            ctx.fill()
        # bubbels
        for k in range(14):
            y = FRONT - ((t * (40 + k * 6) + k * 137) % (FRONT - water_y))
            x = (k * 97) % W + 10 * math.sin(t * 2 + k)
            ctx.set_source_rgba(1, 1, 1, 0.5)
            ctx.set_line_width(3)
            ellipse(ctx, x, y, 6 + k % 4 * 2, 6 + k % 4 * 2)
            ctx.stroke()
        ctx.restore()
        # glinsterende oppervlaktelijn
        ctx.set_source_rgba(1, 1, 1, 0.75)
        ctx.set_line_width(5)
        ctx.move_to(-400, water_y)
        for x in range(-400, W + 401, 30):
            ctx.line_to(x, water_y + 7 * math.sin(x * 0.02 + t * 2.2))
        ctx.stroke()

    # zeewier
    for k, bx in enumerate((70, 130, 470, 1010)):
        h = 230 + 60 * (k % 2)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        nat = 1.0 if water_y < FLOOR - h else 0.25
        pts = [(bx + nat * 22 * math.sin(t * 1.6 + k + j * 0.7) * (j / 5), FLOOR - h * j / 5 * (1 if nat > 0.5 else 0.45))
               for j in range(6)]
        if nat < 0.5:
            pts = [(bx + j * 22, FLOOR - 8 - 6 * math.sin(j)) for j in range(6)]
        ctx.set_source_rgba(*hexc('#2f9a55'))
        ctx.set_line_width(22)
        catmull(ctx, pts, closed=False)
        ctx.stroke()
        ctx.set_source_rgba(*hexc('#56c777'))
        ctx.set_line_width(9)
        catmull(ctx, pts, closed=False)
        ctx.stroke()

    # basis onder alles (geen naden)
    ctx.set_source_rgba(*hexc('#dba656'))
    ctx.rectangle(-400, FLOOR + 20, W + 800, H + 600)
    ctx.fill()
    # zand: bovenvlak
    g = cairo.LinearGradient(0, FLOOR - 20, 0, FRONT)
    g.add_color_stop_rgba(0, *hexc('#ffe7a6' if hitte > 0.5 else '#f4d48d'))
    g.add_color_stop_rgba(1, *hexc('#e8bf6e'))
    ctx.set_source(g)
    ctx.move_to(-400, FRONT)
    for x in range(-400, W + 401, 40):
        ctx.line_to(x, FLOOR + 6 * math.sin(x * 0.013))
    ctx.line_to(W + 400, FRONT)
    ctx.close_path()
    ctx.fill()
    # getijdenpoel
    ctx.set_source_rgba(*hexc('#c49a50'))
    ellipse(ctx, POEL[0], POEL[1] + 6, 175, 44)
    ctx.fill()
    g = cairo.LinearGradient(0, POEL[1] - 30, 0, POEL[1] + 40)
    g.add_color_stop_rgba(0, *hexc('#6fd0f5'))
    g.add_color_stop_rgba(1, *hexc('#2b8fd0'))
    ctx.set_source(g)
    ellipse(ctx, POEL[0], POEL[1] + 4, 162, 36)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.55)
    ctx.set_line_width(3)
    ellipse(ctx, POEL[0] - 40 + 10 * math.sin(t * 2), POEL[1] - 6, 40, 6)
    ctx.stroke()
    # zand: doorsnede (lagen)
    lagen = [('#dba656', FRONT), ('#c8913f', FRONT + 140), ('#b37a33', FRONT + 300), ('#9c6629', FRONT + 450)]
    for kleur, y in lagen:
        ctx.set_source_rgba(*hexc(kleur))
        ctx.move_to(-400, y)
        for x in range(-400, W + 401, 40):
            ctx.line_to(x, y + 8 * math.sin(x * 0.01 + y))
        ctx.line_to(W + 400, H + 400)
        ctx.line_to(-400, H + 400)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.25)
    ctx.set_line_width(5)
    ctx.move_to(-400, FRONT)
    ctx.line_to(W + 400, FRONT)
    ctx.stroke()
    rng = np.random.default_rng(4)
    for k in range(38):
        x, y = rng.uniform(-50, W + 50), rng.uniform(FRONT + 30, H + 100)
        r = rng.uniform(6, 18)
        ctx.set_source_rgba(*hexc(['#8d8d8d', '#a5a39a', '#7b6a55', '#c2b59b'][k % 4]))
        ellipse(ctx, x, y, r, r * 0.7)
        ctx.fill()
    # schelpjes op het zand
    for (x, y, c) in ((140, 1318, '#ff9db5'), (600, 1330, '#fff0d0'), (950, 1335, '#ffc48a')):
        ctx.set_source_rgba(*hexc(c))
        ctx.move_to(x - 16, y)
        ctx.arc(x, y, 16, math.pi, 2 * math.pi)
        ctx.close_path()
        ctx.fill()
    if hitte > 0.01:   # hittetrillingen
        ctx.set_line_width(4)
        ctx.set_source_rgba(1, 1, 1, 0.35 * hitte)
        for k in range(6):
            x0 = 120 + k * 170
            ctx.move_to(x0, FLOOR - 40)
            for j in range(12):
                ctx.line_to(x0 + 8 * math.sin(t * 6 + j + k), FLOOR - 40 - j * 18 - (t * 60 % 40))
            ctx.stroke()


def rots(ctx):
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ellipse(ctx, 805, 1318, 270, 20)
    ctx.fill()
    catmull(ctx, ROTS)
    ctx.set_source(radial(ctx, 790, 1060, 300, hexc('#b9c2c9'), hexc('#5f6c78'), off=(-0.4, -0.5)))
    ctx.fill_preserve()
    ctx.set_source_rgba(*hexc('#46525c'))
    ctx.set_line_width(7)
    ctx.stroke()
    for (x, y, r) in ((700, 1010, 26), (880, 990, 18), (960, 1110, 22), (760, 1120, 14), (640, 1140, 12)):
        ctx.set_source_rgba(*hexc('#87939d', 0.8))
        ellipse(ctx, x, y, r, r * 0.7)
        ctx.fill()
    ctx.set_source_rgba(*hexc('#4caf50', 0.85))   # mos
    for (x, y, r) in ((780, 925, 40), (860, 930, 30), (700, 955, 26)):
        ellipse(ctx, x, y, r, r * 0.45)
        ctx.fill()


# ---------------------------------------------------------------- personages

def ster_pad(ctx, R, armen, t, wiebel):
    pts = []
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5 + 0.08 * math.sin(t * 2 + k) * wiebel
        L = R * armen[k]
        L = max(L, R * 0.5)
        # mollige, ronde punt: twee punten naast de tip
        for d in (-0.13, 0.13):
            pts.append((math.cos(a + d * R / L) * L * 0.97, math.sin(a + d * R / L) * L * 0.97))
        b = a + math.pi / 5
        pts.append((math.cos(b) * R * 0.58, math.sin(b) * R * 0.58))
    catmull(ctx, pts)
    return pts


def zeester(ctx, x, y, R, rot, t, armen=(1, 1, 1, 1, 1), gezicht='blij', ogen_tip=0.0, grip=0.0,
            maag=0.0, maag_dir=math.pi / 2, wiebel=1.0, zweet=0.0, kijk=(0, 0)):
    ctx.save()
    ctx.translate(x, y)
    # schaduw
    ctx.set_source_rgba(0, 0, 0, 0.15)
    ellipse(ctx, 0, R * 0.75, R * 0.95, R * 0.16)
    ctx.fill()
    ctx.save()
    ctx.rotate(rot)
    # maag (achter het lijf)
    if maag > 0.01:
        mx, my = math.cos(maag_dir - rot) * maag, math.sin(maag_dir - rot) * maag
        ctx.set_source_rgba(*hexc('#ffe28a', 0.85))
        ctx.move_to(-R * 0.18, 0)
        ctx.curve_to(-R * 0.25, my * 0.5, mx - R * 0.25, my, mx, my + R * 0.05)
        ctx.curve_to(mx + R * 0.25, my, R * 0.25, my * 0.5, R * 0.18, 0)
        ctx.close_path()
        ctx.fill()
    # buisvoetjes
    if grip > 0.01:
        for k in range(5):
            a = -math.pi / 2 + k * 2 * math.pi / 5
            for j in range(1, 7):
                rr = R * armen[k] * j / 7.5
                for s in (-1, 1):
                    px = math.cos(a) * rr + math.cos(a + math.pi / 2) * s * R * 0.13
                    py = math.sin(a) * rr + math.sin(a + math.pi / 2) * s * R * 0.13
                    w = 1 + 0.25 * math.sin(t * 8 + j + k)
                    ctx.set_source_rgba(*hexc('#fff1d6', grip))
                    ellipse(ctx, px, py, R * 0.05 * w, R * 0.05 * w)
                    ctx.fill()
    ster_pad(ctx, R, armen, t, wiebel)
    ctx.set_source(radial(ctx, 0, 0, R, hexc('#ffc2d4'), hexc('#ec5f8e')))
    ctx.fill_preserve()
    pad = ctx.copy_path()
    ctx.set_source_rgba(*hexc('#b8325f'))
    ctx.set_line_width(R * 0.045)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()
    # stippen op de armen
    ctx.set_source_rgba(1, 1, 1, 0.35)
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        for j in (0.55, 0.75):
            ellipse(ctx, math.cos(a) * R * armen[k] * j, math.sin(a) * R * armen[k] * j, R * 0.04, R * 0.04)
            ctx.fill()
    # zwembroek met bloemen (in lichaam-ruimte, geknipt op het lijf)
    ctx.save()
    ctx.new_path()
    ctx.append_path(pad)
    ctx.clip()
    ctx.rectangle(-R * 1.5, R * 0.14, R * 3, R * 0.5)
    ctx.set_source_rgba(*hexc('#2ec27e'))
    ctx.fill()
    ctx.rectangle(-R * 1.5, R * 0.14, R * 3, R * 0.07)
    ctx.set_source_rgba(*hexc('#1a8a57'))
    ctx.fill()
    for i, (fx, fy) in enumerate(((-0.55, 0.35), (-0.15, 0.48), (0.25, 0.32), (0.6, 0.47), (-0.35, 0.58), (0.05, 0.27))):
        c = ('#ffe14d', '#c06bff', '#ff7aa8')[i % 3]
        cx, cy = fx * R, fy * R
        for p in range(5):
            a = p * 2 * math.pi / 5
            ctx.set_source_rgba(*hexc(c))
            ellipse(ctx, cx + math.cos(a) * R * 0.05, cy + math.sin(a) * R * 0.05, R * 0.045, R * 0.045)
            ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 1)
        ellipse(ctx, cx, cy, R * 0.03, R * 0.03)
        ctx.fill()
    ctx.restore()
    # oogjes op de armpunten
    if ogen_tip > 0.01:
        for k in range(5):
            a = -math.pi / 2 + k * 2 * math.pi / 5
            px, py = math.cos(a) * R * armen[k] * 0.9, math.sin(a) * R * armen[k] * 0.9
            ctx.set_source_rgba(1, 0.25, 0.2, 0.35 * ogen_tip)
            ellipse(ctx, px, py, R * 0.13, R * 0.13)
            ctx.fill()
            ctx.set_source_rgba(0.9, 0.1, 0.1, ogen_tip)
            ellipse(ctx, px, py, R * 0.055, R * 0.055)
            ctx.fill()
    ctx.restore()

    # gezicht (blijft rechtop)
    fy = -R * 0.12
    ex = R * 0.14
    kx, ky = kijk
    if gezicht in ('slaap',):
        ctx.set_source_rgba(*hexc('#3b0f22'))
        ctx.set_line_width(R * 0.04)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for s in (-1, 1):
            ctx.arc(s * ex, fy - R * 0.1, R * 0.05, 0.2, math.pi - 0.2)
            ctx.stroke()
    else:
        groot = 1.7 if gezicht == 'schrik' else 1.0
        knip = 0.15 if (t * 0.7 % 3.1) < 0.12 else 1.0
        for s in (-1, 1):
            ctx.set_source_rgba(1, 1, 1, 1)
            ellipse(ctx, s * ex, fy - R * 0.1, R * 0.075 * groot, R * 0.085 * groot * knip)
            ctx.fill()
            ctx.set_source_rgba(*hexc('#1a0a12'))
            ellipse(ctx, s * ex + kx * R * 0.02, fy - R * 0.1 + ky * R * 0.02, R * 0.04 * groot, R * 0.05 * groot * knip)
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 1)
            ellipse(ctx, s * ex + R * 0.015 + kx * R * 0.02, fy - R * 0.12, R * 0.013, R * 0.013)
            ctx.fill()
    # dikke wenkbrauwen
    ctx.set_source_rgba(*hexc('#5a1532'))
    ctx.set_line_width(R * 0.07)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    hoek = {'blij': 0.15, 'schrik': -0.35, 'honger': 0.3, 'slaap': 0.05, 'focus': 0.45, 'zweet': -0.2}.get(gezicht, 0.15)
    hoog = {'schrik': -0.09}.get(gezicht, 0)
    for s in (-1, 1):
        cx, cy = s * ex, fy - R * 0.25 + hoog * R
        ctx.move_to(cx - s * R * 0.09, cy - s * 0 + hoek * R * 0.15 * 1)
        ctx.line_to(cx + s * R * 0.08, cy - hoek * R * 0.12)
        ctx.stroke()
    # mond
    my = fy + R * 0.05
    if gezicht == 'schrik':
        ctx.set_source_rgba(*hexc('#6b1027'))
        ellipse(ctx, 0, my + R * 0.04, R * 0.1, R * 0.13)
        ctx.fill()
    elif gezicht == 'slaap':
        ctx.set_source_rgba(*hexc('#6b1027'))
        ctx.set_line_width(R * 0.035)
        ctx.arc(0, my - R * 0.02, R * 0.09, 0.3, math.pi - 0.3)
        ctx.stroke()
    else:
        wijd = 0.2 if gezicht != 'focus' else 0.12
        ctx.move_to(-R * wijd, my)
        ctx.curve_to(-R * wijd * 0.8, my + R * 0.24, R * wijd * 0.8, my + R * 0.24, R * wijd, my)
        ctx.close_path()
        ctx.set_source_rgba(*hexc('#6b1027'))
        ctx.fill_preserve()
        ctx.save()
        ctx.clip()
        ctx.set_source_rgba(*hexc('#ff7d96'))
        ellipse(ctx, R * 0.03, my + R * 0.17, R * 0.1, R * 0.07)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 1)               # tandjes
        ctx.rectangle(-R * 0.055, my - 1, R * 0.05, R * 0.06)
        ctx.rectangle(R * 0.005, my - 1, R * 0.05, R * 0.06)
        ctx.fill()
        ctx.restore()
        if gezicht == 'honger':
            ctx.set_source_rgba(*hexc('#ff7d96'))
            ellipse(ctx, R * 0.1, my + R * 0.2, R * 0.06, R * 0.09)
            ctx.fill()
    if zweet > 0.01:
        for k, (dx, dy) in enumerate(((0.32, -0.35), (-0.36, -0.28))):
            yy = fy + dy * R + (t * 40 + k * 15) % 25
            ctx.set_source_rgba(0.55, 0.85, 1, zweet)
            ctx.move_to(dx * R, yy - R * 0.08)
            ctx.curve_to(dx * R + R * 0.05, yy, dx * R + R * 0.04, yy + R * 0.05, dx * R, yy + R * 0.05)
            ctx.curve_to(dx * R - R * 0.04, yy + R * 0.05, dx * R - R * 0.05, yy, dx * R, yy - R * 0.08)
            ctx.fill()
    ctx.restore()


def arm_stuk(ctx, x, y, R, rot):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.move_to(0, -R * 0.12)
    ctx.curve_to(R * 0.4, -R * 0.13, R * 0.6, -R * 0.05, R * 0.62, 0)
    ctx.curve_to(R * 0.6, R * 0.05, R * 0.4, R * 0.13, 0, R * 0.12)
    ctx.close_path()
    ctx.set_source(radial(ctx, R * 0.3, 0, R * 0.4, hexc('#ffc2d4'), hexc('#ec5f8e')))
    ctx.fill_preserve()
    ctx.set_source_rgba(*hexc('#b8325f'))
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.restore()


def krab(ctx, x, y, s, t, loop=0.0, schaar=0.3, kijk=1, met_arm=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * kijk, s)
    ctx.set_source_rgba(0, 0, 0, 0.15)
    ellipse(ctx, 0, 48, 95, 14)
    ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for side in (-1, 1):
        for k in range(3):
            fase = t * 14 * loop + k * 1.6 + (side > 0) * 0.8
            lift = max(0, math.sin(fase)) * 10 * min(loop, 1)
            bx = side * (40 + k * 14)
            ctx.set_source_rgba(*hexc('#c7381f'))
            ctx.set_line_width(13)
            ctx.move_to(bx * 0.6, 10)
            ctx.line_to(bx + side * 25, -5 - lift)
            ctx.line_to(bx + side * 35, 45 - lift)
            ctx.stroke()
    # scharen
    for side in (-1, 1):
        ox, oy = side * 70 + (25 if side > 0 else 0), -45
        ctx.set_source_rgba(*hexc('#c7381f'))
        ctx.set_line_width(14)
        ctx.move_to(side * 40, -10)
        ctx.line_to(ox, oy + 10)
        ctx.stroke()
        open_ = schaar * (1.4 if side > 0 else 0.6)
        ctx.save()
        ctx.translate(ox, oy)
        ctx.set_source(radial(ctx, 0, 0, 38, hexc('#ff8a5c'), hexc('#c7381f')))
        ctx.save()
        ctx.rotate(-0.4 - open_ * 0.6)
        ellipse(ctx, 22, -4, 32, 16)
        ctx.restore()
        ctx.fill()
        ctx.set_source(radial(ctx, 0, 0, 38, hexc('#ff8a5c'), hexc('#c7381f')))
        ctx.save()
        ctx.rotate(-0.4 + open_ * 0.6)
        ellipse(ctx, 20, 8, 26, 11)
        ctx.restore()
        ctx.fill()
        ctx.restore()
    if met_arm:
        arm_stuk(ctx, 95, -60, 120, -0.3)
    # lijf
    ellipse(ctx, 0, 0, 72, 48)
    ctx.set_source(radial(ctx, 0, 0, 72, hexc('#ff9a6b'), hexc('#d2432a')))
    ctx.fill_preserve()
    ctx.set_source_rgba(*hexc('#9e2a17'))
    ctx.set_line_width(5)
    ctx.stroke()
    # ogen op steeltjes
    for sx in (-20, 20):
        ctx.set_source_rgba(*hexc('#c7381f'))
        ctx.set_line_width(8)
        ctx.move_to(sx, -35)
        ctx.line_to(sx, -68)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 1)
        ellipse(ctx, sx, -74, 15, 15)
        ctx.fill()
        ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
        ellipse(ctx, sx + 5, -73, 7, 8)
        ctx.fill()
    # gemene grijns
    ctx.set_source_rgba(*hexc('#5e140a'))
    ctx.set_line_width(5)
    ctx.move_to(-22, 8)
    ctx.curve_to(-8, 22, 8, 22, 24, 6)
    ctx.stroke()
    ctx.restore()


def schelp(ctx, x, y, s, open_, leeg=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgba(0, 0, 0, 0.15)
    ellipse(ctx, 0, 12, 70, 10)
    ctx.fill()
    for deel, hoek in (('onder', 0), ('boven', -open_)):
        ctx.save()
        ctx.translate(-55, 0)
        ctx.rotate(hoek)
        ctx.translate(55, 0)
        if deel == 'onder':
            ctx.move_to(-60, 0)
            ctx.curve_to(-50, 26, 50, 26, 60, 0)
            ctx.close_path()
        else:
            ctx.move_to(-60, 0)
            ctx.curve_to(-50, -48, 50, -48, 60, 0)
            ctx.close_path()
        ctx.set_source(radial(ctx, 0, -10, 70, hexc('#d9c6ff'), hexc('#7d5fb8')))
        ctx.fill_preserve()
        ctx.set_source_rgba(*hexc('#4d3680'))
        ctx.set_line_width(4)
        ctx.stroke()
        if deel == 'boven':
            for k in range(-3, 4):
                ctx.move_to(k * 6, -34)
                ctx.line_to(k * 16, -2)
            ctx.set_line_width(3)
            ctx.stroke()
        ctx.restore()
    if open_ > 0.05 and not leeg:
        ctx.set_source_rgba(*hexc('#ffcf9e'))
        ellipse(ctx, 5, -6, 38 * min(1, open_ * 3), 10 * min(1, open_ * 3))
        ctx.fill()
    ctx.restore()


def meeuw(ctx, x, y, s, t, kijk=1):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * kijk, s)
    flap = math.sin(t * 7)
    for side in (-1, 1):
        ctx.save()
        ctx.scale(1, 1)
        ctx.move_to(side * 10, -5)
        ctx.curve_to(side * 60, -50 * flap - 20, side * 110, -40 * flap, side * 140, -20 * flap + 10)
        ctx.curve_to(side * 90, 0, side * 40, 10, side * 10, 8)
        ctx.close_path()
        ctx.set_source_rgba(*hexc('#e9eef2'))
        ctx.fill_preserve()
        ctx.set_source_rgba(*hexc('#7d8a96'))
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.restore()
    ellipse(ctx, 0, 0, 52, 24)
    ctx.set_source(radial(ctx, 0, 0, 52, hexc('#ffffff'), hexc('#c8d2da')))
    ctx.fill()
    ellipse(ctx, 50, -14, 22, 20)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#ffb000'))
    ctx.move_to(66, -14)
    ctx.line_to(96, -8)
    ctx.line_to(66, -4)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 1)
    ellipse(ctx, 55, -20, 4, 4)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#5e3b1a'))
    ctx.set_line_width(5)
    ctx.move_to(44, -27)
    ctx.line_to(64, -22)
    ctx.stroke()
    ctx.restore()


def glinster(ctx, x, y, r, a):
    ctx.save()
    ctx.translate(x, y)
    ctx.set_source_rgba(1, 1, 0.75, a)
    ctx.move_to(0, -r)
    for k in range(4):
        ang = k * math.pi / 2
        ctx.curve_to(0, 0, 0, 0, math.cos(ang + math.pi / 2) * r, math.sin(ang + math.pi / 2) * r)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


def zzz(ctx, x, y, t):
    for k in range(3):
        f = (t * 0.5 + k / 3) % 1
        tekst(ctx, 'z', x + f * 70 + 10 * math.sin(f * 6), y - f * 160, 30 + f * 40,
              vul=(1, 1, 1, 1 - f), rand=(0.15, 0.2, 0.4, 1 - f), rw=6)


# ---------------------------------------------------------------- film

class Film:
    def __init__(self, tijden, totaal):
        self.T = tijden
        self.totaal = totaal
        self.beat_idx = {}
        for i, r in enumerate(REGELS):
            self.beat_idx.setdefault(r[1], []).append(i)
        self.badge_tijd = []
        for i, r in enumerate(REGELS):
            if r[2]:
                self.badge_tijd.append((tijden[i][0], r[2]))
        self.slot_tijd = tijden[-1][0]

    def regel(self, t):
        for i in range(len(self.T)):
            nxt = self.T[i + 1][0] if i + 1 < len(self.T) else 1e9
            if t < nxt:
                s, e = self.T[i]
                return i, min(max((t - s) / max(e - s, 0.1), 0), 1)
        return len(self.T) - 1, 1.0

    def s(self, i):
        return self.T[i][0]

    def e(self, i):
        return self.T[i][1]

    def staat(self, t):
        """Alle animatie-parameters op tijd t (zo blijft alles continu)."""
        i, p = self.regel(t)
        s, e = self.s, self.e
        st = dict(cam=(540, 960, 1.0), water=WATER_HOOG, zon=0.0, hitte=0.0,
                  ster=dict(x=THUIS[0], y=THUIS[1], R=100, rot=0.3, armen=[1, 1, 1, 1.45, 1], gezicht='slaap'),
                  krab=None, schelp=None, meeuw=None, glinsters=[], zzz=False, armstuk=None, punch=0.0)
        ster = st['ster']

        def ease(a, b):
            return smooth((t - a) / max(b - a, 0.01))

        # camera-keyframes per regel
        cams = {
            0: (540, 1050, 1.0), 1: (760, 1150, 1.45), 2: (600, 1250, 1.9), 3: (520, 1180, 1.25),
            4: (560, 1230, 1.6), 5: (700, 1220, 1.6), 6: (650, 1150, 1.3), 7: (520, 1150, 1.25),
            8: (420, 1220, 1.75), 9: (420, 1180, 1.4), 10: (540, 960, 1.0), 11: (260, 1260, 1.9),
            12: (300, 1200, 1.45), 13: (540, 900, 1.0), 14: (420, 1000, 1.15), 15: (420, 1050, 1.2),
            16: (560, 1000, 1.0), 17: (700, 1180, 1.5)}
        c0 = cams[max(i - 1, 0)] if i > 0 else cams[0]
        c1 = cams[i]
        f = ease(s(i) - 0.35, s(i) + 0.5) if i > 0 else 1
        st['cam'] = tuple(lerp(a, b, f) for a, b in zip(c0, c1))

        # ster: positie door de tijd
        if t < s(7):
            ster.update(x=THUIS[0], y=THUIS[1])
        elif t < s(10):
            f = ease(s(7) + 0.3, e(7))
            ster.update(x=lerp(THUIS[0], CLAM[0] + 20, f), y=lerp(THUIS[1], CLAM[1] - 85, f), rot=lerp(0.3, 0.0, f))
        elif t < s(16):
            f = ease(s(11), s(11) + 1.8)
            ster.update(x=lerp(CLAM[0] + 20, POEL[0], f), y=lerp(CLAM[1] - 40, POEL[1] - 25, f), rot=0.0,
                        R=lerp(100, 85, f))
            if t < s(11):
                ster.update(x=CLAM[0] + 20, y=CLAM[1] - 40)
        else:
            f = ease(s(16) + 1.0, e(16))
            ster.update(x=lerp(POEL[0], THUIS[0], f), y=lerp(POEL[1] - 25, THUIS[1], f), rot=lerp(0, 0.3, f),
                        R=lerp(85, 100, f))
        if t >= s(8) and t < s(10):
            ster['y'] = CLAM[1] - 40

        # arm: eruit, afgeknipt, teruggegroeid
        knip_t = s(4) + 0.62 * (e(4) - s(4))
        arm = 1.45
        if t >= knip_t:
            arm = 0.3
        if t >= s(5):
            arm = lerp(0.3, 1.0, ease(s(5) + 0.2, e(5)))
        if t >= s(7):
            arm = 1.0
        ster['armen'] = [1, 1, 1, arm, 1]
        st['knip_t'] = knip_t

        # gezichten
        gz = 'slaap'
        if i in (3,):
            gz = 'slaap'
        if i == 4:
            gz = 'schrik' if t >= knip_t - 0.15 else 'slaap'
        if i in (5, 6, 9, 12, 15):
            gz = 'blij'
        if i in (7, 8):
            gz = 'honger'
        if i in (10,):
            gz = 'zweet'
        if i in (11,):
            gz = 'blij'
        if i in (13,):
            gz = 'schrik'
        if i in (14,):
            gz = 'focus'
        if i == 16:
            gz = 'blij'
        if i in (0, 1, 2, 17):
            gz = 'slaap' if i != 2 else 'blij'
        ster['gezicht'] = gz
        st['zzz'] = i in (0, 1, 17) or (i == 3 and t < s(4))

        # krab
        if s(3) - 0.2 <= t < s(5) + 1.5:
            if t < knip_t:
                f = ease(s(3), knip_t - 0.25)
                kx = lerp(-180, 505, f)
                st['krab'] = dict(x=kx, y=1262, s=1.0, loop=1.0 if f < 0.98 else 0.2, kijk=1,
                                  schaar=0.6 + 0.4 * math.sin(t * 8) if t > knip_t - 0.6 else 0.3, met_arm=False)
            else:
                f = ease(knip_t + 0.25, knip_t + 1.6)
                st['krab'] = dict(x=lerp(505, -260, f), y=1262, s=1.0, loop=1.0, kijk=-1, schaar=0.05, met_arm=True)
                st['punch'] = max(0, 1 - (t - knip_t) / 0.35)

        # glinsters bij teruggroeien
        if s(5) <= t < s(6) + 0.6:
            tip_a = -math.pi / 2 + 3 * 2 * math.pi / 5 + ster['rot']
            tx = ster['x'] + math.cos(tip_a) * ster['R'] * arm
            ty = ster['y'] + math.sin(tip_a) * ster['R'] * arm
            for k in range(6):
                ph = (t * 1.5 + k / 6) % 1
                st['glinsters'].append((tx + 50 * math.cos(k * 1.1 + t), ty - 30 + 50 * math.sin(k * 1.7 + t) - ph * 30,
                                        14 + 10 * math.sin(ph * math.pi), math.sin(ph * math.pi)))

        # schelp
        if s(7) <= t < s(10) + 1.0:
            op = 0.0
            leeg = False
            groei = back_out(ease(s(7) + 0.2, s(7) + 0.8))
            if t >= s(8):
                op = lerp(0, 0.18, ease(s(8) + 0.8, s(8) + 2.2))
            if t >= s(9):
                op = lerp(0.18, 0.9, ease(s(9), s(9) + 0.6))
                leeg = True
            st['schelp'] = dict(x=CLAM[0], y=CLAM[1], s=max(groei, 0.01), open=op, leeg=leeg)
            if s(8) <= t < s(9) + 0.3:
                ster['maag'] = 70 * ease(s(8) + 2.0, s(8) + 3.0)
                ster['maag_dir'] = math.pi / 2

        # eb en vloed
        if t >= s(10):
            st['water'] = lerp(WATER_HOOG, WATER_LAAG, ease(s(10), s(10) + 2.0))
            st['zon'] = ease(s(10), s(10) + 1.5)
            st['hitte'] = ease(s(10) + 0.8, s(10) + 2.0) * (1 - ease(s(16), s(16) + 1.5))
        if t >= s(16):
            st['water'] = lerp(WATER_LAAG, WATER_HOOG, ease(s(16), s(16) + 2.2))
            st['zon'] = 1 - ease(s(16), s(16) + 2.0)
        ster['zweet'] = 1.0 if i == 10 and t > s(10) + 1.0 else 0.0
        ster['grip'] = ease(s(11) + 1.6, s(11) + 2.3) * (1 - ease(s(13), s(13) + 0.5))
        ster['ogen_tip'] = ease(s(14) + 0.6, s(14) + 1.2) * (1 - ease(s(16), s(16) + 0.6))

        # meeuw
        if s(13) - 0.3 <= t < s(16) + 3:
            if t < s(16) + 0.8:
                f = ease(s(13) - 0.3, s(13) + 1.2)
                a = t * 1.1
                cx, cy = 480 + 240 * math.cos(a), 700 + 90 * math.sin(a)
                mx = lerp(1300, cx, f)
                my = lerp(500, cy, f)
                kijk = -1 if math.sin(a) > 0 else 1
            else:
                f = ease(s(16) + 0.8, s(16) + 2.8)
                mx, my, kijk = lerp(480, 1500, f), lerp(700, 300, f), 1
            st['meeuw'] = dict(x=mx, y=my, s=1.1, kijk=kijk)
            ster['kijk'] = ((mx - ster['x']) / 600, (my - ster['y']) / 600)

        # de beroemde 'been'-wiebel
        if i == 2:
            ster['armen'][3] = 1.45 + 0.1 * math.sin(t * 9)
        return st

    def teken(self, t):
        st = self.staat(t)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        ctx.set_antialias(cairo.ANTIALIAS_GOOD)
        cx, cy, z = st['cam']
        z *= 1 + 0.06 * st['punch']
        ctx.save()
        ctx.translate(W / 2, H / 2)
        if st['punch'] > 0:
            ctx.translate(14 * st['punch'] * math.sin(t * 90), 10 * st['punch'] * math.cos(t * 77))
        ctx.scale(z, z)
        ctx.translate(-cx, -cy)
        achtergrond(ctx, t, st['water'], st['zon'], st['hitte'])
        if st['schelp']:
            sc = st['schelp']
            schelp(ctx, sc['x'], sc['y'], sc['s'], sc['open'], sc['leeg'])
        ster = st['ster']
        args = {k: v for k, v in ster.items() if k not in ('x', 'y', 'R', 'rot')}
        zeester(ctx, ster['x'], ster['y'], ster['R'], ster['rot'], t, **args)
        if st['schelp'] and st['schelp']['open'] < 0.3 and self.s(8) <= t < self.s(9):
            pass
        # rots vóór de ster zolang hij thuis ligt
        rots(ctx)
        if st['zzz']:
            zzz(ctx, ster['x'] - 20, ster['y'] - 70, t)
        if st['krab']:
            k = st['krab']
            krab(ctx, k['x'], k['y'], k['s'], t, k['loop'], k['schaar'], k['kijk'], k['met_arm'])
        for g in st['glinsters']:
            glinster(ctx, *g)
        if st['meeuw']:
            m = st['meeuw']
            ctx.set_source_rgba(0, 0, 0, 0.12)
            ellipse(ctx, m['x'], FLOOR + 5, 80, 12)
            ctx.fill()
            meeuw(ctx, m['x'], m['y'], m['s'], t, m['kijk'])
            if ster['ogen_tip'] > 0.3:     # kijklijnen
                ctx.set_source_rgba(1, 0.3, 0.3, 0.6 * ster['ogen_tip'])
                ctx.set_line_width(4)
                ctx.set_dash([14, 12], -t * 60)
                for k in range(5):
                    a = -math.pi / 2 + k * 2 * math.pi / 5 + ster['rot']
                    px = ster['x'] + math.cos(a) * ster['R'] * 0.9
                    py = ster['y'] + math.sin(a) * ster['R'] * 0.9
                    ctx.move_to(px, py)
                    ctx.line_to(m['x'], m['y'])
                    ctx.stroke()
                ctx.set_dash([])
        ctx.restore()
        self.overlay(ctx, t)
        return bytes(surf.get_data())

    def overlay(self, ctx, t):
        # teller "LAZY GENIUS MOVES"
        klaar = sum(1 for bt, _ in self.badge_tijd if t >= bt)
        if t > 1.0:
            a = smooth((t - 1.0) / 0.5)
            ctx.save()
            ctx.translate(40, 70)
            rrect(ctx, 0, 0, 560, 92 + 70 * klaar, 30)
            ctx.set_source_rgba(0.08, 0.1, 0.2, 0.55 * a)
            ctx.fill()
            tekst(ctx, f'LAZY GENIUS MOVES  {klaar}/4', 28, 48, 40, vul=(1, 0.86, 0.2, a), rw=0, anker='links')
            for k, (bt, naam) in enumerate(self.badge_tijd[:klaar]):
                f = back_out((t - bt) / 0.4)
                y = 122 + k * 70
                ctx.save()
                ctx.translate(48, y)
                ctx.scale(max(f, 0.01), max(f, 0.01))
                ellipse(ctx, 0, 0, 20, 20)
                ctx.set_source_rgba(*hexc('#2ec27e', a))
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.set_line_width(5)
                ctx.move_to(-9, 0)
                ctx.line_to(-2, 8)
                ctx.line_to(10, -8)
                ctx.stroke()
                ctx.restore()
                tekst(ctx, naam, 82, y, 36, vul=(1, 1, 1, a * min(1, f)), rw=0, anker='links')
            ctx.restore()
        # grote badge
        for bt, naam in self.badge_tijd:
            if bt - 0.05 <= t < bt + 2.0:
                f = back_out((t - bt) / 0.45)
                uit = smooth((t - bt - 1.6) / 0.4)
                sch = f * (1 - uit * 0.3)
                ctx.save()
                ctx.translate(W / 2, 760)
                ctx.rotate(-0.06 + 0.03 * math.sin(t * 5))
                ctx.scale(max(sch, 0.01), max(sch, 0.01))
                ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                ctx.set_font_size(92)
                w = ctx.text_extents(naam)[2]
                rrect(ctx, -w / 2 - 50, -95, w + 100, 190, 40)
                ctx.set_source_rgba(*hexc('#ff3d7f', 1 - uit))
                ctx.fill_preserve()
                ctx.set_source_rgba(1, 1, 1, 1 - uit)
                ctx.set_line_width(10)
                ctx.stroke()
                tekst(ctx, "THAT'S", 0, -48, 40, vul=(1, 1, 1, 1 - uit), rw=0)
                tekst(ctx, naam, 0, 28, 92, vul=(1, 0.9, 0.2, 1 - uit), rand=(0.35, 0.02, 0.15, 1 - uit), rw=12)
                ctx.restore()
        # slot
        if t >= self.slot_tijd:
            f = back_out((t - self.slot_tijd) / 0.5)
            ctx.save()
            ctx.translate(W / 2, 640)
            ctx.scale(max(f, 0.01), max(f, 0.01))
            tekst(ctx, 'NO BRAIN.', 0, -60, 110, vul=(1, 1, 1, 1), rand=(0.1, 0.06, 0.2, 1), rw=16)
            tekst(ctx, 'NO WORRIES.', 0, 70, 110, vul=(1, 0.86, 0.2, 1), rand=(0.1, 0.06, 0.2, 1), rw=16)
            ctx.restore()


# ---------------------------------------------------------------- geluid

def toon(f, dur, decay=6.0, harm=((1, 1.0), (2, 0.35), (3, 0.12)), sr=SR):
    t = np.arange(int(dur * sr)) / sr
    s = sum(a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * decay * h) for h, a in harm)
    att = np.minimum(1, t / 0.004)
    return (s * att).astype(np.float32)


def muziek(dur):
    bpm = 116
    beat = 60 / bpm
    out = np.zeros(int(dur * SR) + SR, np.float32)
    akkoorden = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
    n_beats = int(dur / beat) + 1
    for b in range(n_beats):
        ak = akkoorden[(b // 4) % 4]
        t0 = b * beat
        # bas
        if b % 2 == 0:
            s = toon(ak[0] / 2, 0.6, decay=5, harm=((1, 1.0), (2, 0.2)))
            i = int(t0 * SR)
            out[i:i + len(s)] += s * 0.35
        # marimba-arpeggio in achtsten
        for half in (0, 1):
            noot = ak[(b * 2 + half) % 3] * (2 if (b + half) % 4 == 3 else 1)
            s = toon(noot * 2, 0.35, decay=9, harm=((1, 1.0), (4, 0.15)))
            i = int((t0 + half * beat / 2) * SR)
            out[i:i + len(s)] += s * 0.22
        # hihat op de tel-tussen
        i = int((t0 + beat / 2) * SR)
        n = int(0.03 * SR)
        hh = np.diff(np.random.default_rng(b).normal(0, 1, n + 1)).astype(np.float32) * np.exp(-np.arange(n) / (0.006 * SR))
        out[i:i + n] += hh * 0.05
    return out[:int(dur * SR)]


def sfx(soort):
    r = np.random.default_rng(len(soort))
    if soort == 'pop':
        t = np.arange(int(0.18 * SR)) / SR
        return (np.sin(2 * np.pi * (380 * t + 2600 * t * t)) * np.exp(-t * 18)).astype(np.float32) * 0.8
    if soort == 'ding':
        a = toon(1318.5, 0.9, decay=3, harm=((1, 0.6), (2.76, 0.25)))
        b = np.pad(toon(1975.5, 0.8, decay=3, harm=((1, 0.5),)), (int(0.09 * SR), 0))
        n = min(len(a), len(b))
        return a[:n] + b[:n]
    if soort == 'knip':
        out = np.zeros(int(0.3 * SR), np.float32)
        for k in (0, 0.11):
            n = int(0.035 * SR)
            klik = r.normal(0, 1, n).astype(np.float32) * np.exp(-np.arange(n) / (0.004 * SR))
            i = int(k * SR)
            out[i:i + n] += klik * 0.7
            out[i:i + int(0.08 * SR)] += toon(3200, 0.08, decay=40)[:int(0.08 * SR)] * 0.3
        return out
    if soort == 'glinster':
        out = np.zeros(int(1.0 * SR), np.float32)
        for k, f in enumerate((1568, 2093, 2637, 3136, 4186)):
            s = toon(f, 0.5, decay=8, harm=((1, 1.0),))
            i = int(k * 0.07 * SR)
            out[i:i + len(s)] += s * 0.25
        return out
    if soort == 'knor':
        t = np.arange(int(0.7 * SR)) / SR
        s = np.sign(np.sin(2 * np.pi * 70 * t)) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t))
        s = np.convolve(s, np.ones(40) / 40, 'same')
        return (s * np.sin(np.pi * t / 0.7) * 0.35).astype(np.float32)
    if soort == 'slurp':
        t = np.arange(int(0.6 * SR)) / SR
        f = 500 - 350 * t / 0.6 + 60 * np.sin(2 * np.pi * 14 * t)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.6) * 0.35).astype(np.float32)
    if soort == 'swoosh':
        n = int(1.4 * SR)
        s = r.normal(0, 1, n)
        s = np.convolve(s, np.ones(60) / 60, 'same')
        env = np.sin(np.pi * np.arange(n) / n) ** 2
        return (s * env * 1.2).astype(np.float32)
    if soort == 'meeuw':
        out = np.zeros(int(0.9 * SR), np.float32)
        for k in (0, 0.38):
            t = np.arange(int(0.3 * SR)) / SR
            f = 1100 - 500 * t / 0.3 + 120 * np.sin(2 * np.pi * 30 * t)
            s = np.sin(2 * np.pi * np.cumsum(f) / SR)
            s = np.tanh(s * 3) * np.sin(np.pi * t / 0.3)
            i = int(k * SR)
            out[i:i + len(s)] += s.astype(np.float32) * 0.25
        return out
    return np.zeros(1, np.float32)


def mix(film, stem, sr_stem, pad):
    import soundfile as sf
    dur = film.totaal
    n = int(dur * SR)
    # stem naar 48k
    x = np.interp(np.arange(int(len(stem) * SR / sr_stem)) * sr_stem / SR, np.arange(len(stem)), stem).astype(np.float32)
    stem48 = np.zeros(n, np.float32)
    stem48[:min(n, len(x))] = x[:n]
    muz = muziek(dur)
    env = np.convolve(np.abs(stem48), np.ones(int(0.25 * SR)) / int(0.25 * SR), 'same')
    duck = 1 - 0.55 * np.clip(env * 12, 0, 1)
    out = stem48 * 1.0 + muz * 0.55 * duck
    s = film.s
    plek = [(s(4) + 0.62 * (film.e(4) - s(4)), 'knip'), (s(5) + 0.2, 'glinster'), (s(7) + 0.2, 'pop'),
            (s(7) + 1.4, 'knor'), (s(8) + 2.0, 'slurp'), (s(10), 'swoosh'), (s(13), 'meeuw'),
            (s(14) + 0.6, 'glinster'), (s(16), 'swoosh'), (s(16) + 1.0, 'meeuw'), (film.slot_tijd, 'pop')]
    for bt, _ in film.badge_tijd:
        plek += [(bt, 'pop'), (bt + 0.1, 'ding')]
    for tt, soort in plek:
        e = sfx(soort)
        i = int(tt * SR)
        out[i:i + len(e)] += e[:max(0, n - i)] * 0.8
    out[-int(0.8 * SR):] *= np.linspace(1, 0, int(0.8 * SR))
    sf.write(pad, np.stack([out, out], 1), SR)


# ---------------------------------------------------------------- stem en tijden

def maak_stem(stem_naam, snelheid):
    from stem import spreek
    stukken, tijden, t = [], [], 0.3
    sr = 24000
    for i, (tekst_, beat, badge) in enumerate(REGELS):
        s, sr = spreek(tekst_.replace("inside-out", "inside out"), stem=stem_naam, snelheid=snelheid)
        # stiltes aan begin/eind wegknippen voor tempo
        nz = np.where(np.abs(s) > 0.01)[0]
        if len(nz):
            s = s[max(0, nz[0] - 600):nz[-1] + 1200]
        tijden.append((t, t + len(s) / sr))
        stukken.append((t, s))
        t += len(s) / sr + (0.35 if badge or i in (5, 8, 11, 14) else 0.18)
    totaal = t + 2.2
    audio = np.zeros(int(totaal * sr) + sr, np.float32)
    for start, s in stukken:
        i = int(start * sr)
        audio[i:i + len(s)] += s
    return audio, sr, tijden, totaal


_film = None


def _init(tijden, totaal):
    global _film
    _film = Film(tijden, totaal)


def _render(i):
    return _film.teken(i / FPS)


def main():
    import soundfile as sf
    import shorts
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--stem', default='am_michael')
    ap.add_argument('--snelheid', type=float, default=1.12)
    a = ap.parse_args()
    UIT.mkdir(exist_ok=True)
    print('Voice-over...')
    audio, sr, tijden, totaal = maak_stem(a.stem, a.snelheid)
    print(f'  lengte {totaal:.1f}s')
    film = Film(tijden, totaal)
    if a.stills:
        from PIL import Image
        for i, (t0, t1) in enumerate(tijden):
            buf = film.teken(t0 + (t1 - t0) * 0.7)
            Image.frombuffer('RGBA', (W, H), buf, 'raw', 'BGRA', 0, 1).convert('RGB').save(UIT / f'z-{i:02d}.png')
        print('stills klaar')
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stem_wav = tmp / 'stem.wav'
        sf.write(stem_wav, audio, sr)
        print('Ondertitels (woordtijden)...')
        woorden = shorts.transcribeer(stem_wav, 'en')
        # bekende woorden goed spellen
        for w in woorden:
            w['w'] = w['w'].replace('inside out', 'inside-out')
        ass = tmp / 'subs.ass'
        shorts.maak_ass(woorden, ass, per_regel=2)
        txt = ass.read_text(encoding='utf-8').replace(',Sub,,0,0,0,,', ',Sub,,0,0,0,,{\\pos(540,1640)}')
        ass.write_text(txt, encoding='utf-8')
        wav = tmp / 'mix.wav'
        mix(film, audio, sr, wav)
        uit = UIT / 'zeester.mp4'
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}',
               '-r', str(FPS), '-i', '-', '-i', str(wav),
               '-vf', f'ass={ass}', '-map', '0:v', '-map', '1:a',
               '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
               '-af', 'loudnorm=I=-14:TP=-1.5', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(uit)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = int(totaal * FPS)
        print(f'Renderen: {n} beelden...')
        import multiprocessing as mp
        with mp.get_context("spawn").Pool(4, initializer=_init, initargs=(tijden, totaal)) as pool:
            for k, buf in enumerate(pool.imap(_render, range(n), chunksize=6)):
                proc.stdin.write(buf)
                if k % (FPS * 10) == 0:
                    print(f'  {k / FPS:5.1f}s / {totaal:.0f}s', flush=True)
        proc.stdin.close()
        if proc.wait() != 0:
            sys.exit('ffmpeg mislukt')
    print(f'✓ klaar: {uit}')


if __name__ == '__main__':
    main()
