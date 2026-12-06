#!/usr/bin/env python3
"""
"Don't touch that: the time machine" — Kyran drukt op de knop en reist steeds verder terug in de tijd.
Volledig zelf getekend (pycairo), zelfde stijl als de cobra-Short, met overlevingsmeter.

  python3 shorts/tijdmachine.py --stills     # contactsheet per shot
  python3 shorts/tijdmachine.py              # alle clips + eindvideo -> shorts/uit/tijdmachine.mp4
  python3 shorts/tijdmachine.py --shot 4     # alleen shot 4 opnieuw
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from cobra import (STAAN, blad, catmull, clamp, ellipse, fase, gloed, hexc, kroon, lerp, lijn,  # noqa: E402
                   loop_pose, mixc, nieuw, persoon, plak, rrect, schaduw, smooth, stofjes, stralen, tekst,
                   varen)

W, H, FPS = 1080, 1920, 30
MAP = Path(__file__).parent / 'tijdmachine'
PI = math.pi
GY = 1460                      # grondlijn in beeld

KYRAN = dict(huid=hexc('#c98f62'), huid_d=hexc('#a8714a'), shirt=hexc('#f2a23a'), shirt_d=hexc('#cf8426'),
             broek=hexc('#3f5f8f'), broek_d=hexc('#30496f'), schoen=hexc('#f0f0f0'), tas=None, hoed=None,
             tas_d=None, hoed_d=None, haar=hexc('#15110f'), lang=True)
ROMEIN = dict(KYRAN, huid=hexc('#d9a77c'), huid_d=hexc('#b8875c'), shirt=hexc('#a8262b'), shirt_d=hexc('#861c20'),
              broek=hexc('#a8262b'), broek_d=hexc('#861c20'), schoen=hexc('#6b4a2a'), haar=hexc('#2a1d14'),
              lang=False)
KS = 1.45                      # schaal van Kyran


# ------------------------------------------------------------------ algemene stukjes
def camera(ctx, fx, fy, z, schud=0.0, t=0.0):
    fx = clamp(fx, W / (2 * z), W - W / (2 * z))
    fy = clamp(fy, H / (2 * z), H - H / (2 * z))
    ctx.translate(W / 2 + schud * 14 * math.sin(t * 83), H / 2 + schud * 10 * math.cos(t * 71))
    ctx.scale(z, z)
    ctx.translate(-fx, -fy)


def lucht(ctx, stops, y0=0, y1=H):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for st, k in stops:
        g.add_color_stop_rgba(st, *hexc(k))
    ctx.set_source(g)
    ctx.rectangle(-600, -600, W + 1200, H + 1200)
    ctx.fill()


def rug(ctx, y, amp, kleur, seed, freq=1.0, tot=H + 600):
    rng = np.random.default_rng(seed)
    fz = rng.uniform(0, 6, 4)
    ctx.move_to(-600, tot)
    for x in range(-600, W + 650, 30):
        yy = y - amp * (0.5 * math.sin(x / 260 * freq + fz[0]) + 0.3 * math.sin(x / 110 * freq + fz[1])
                        + 0.2 * math.sin(x / 47 * freq + fz[2]))
        ctx.line_to(x, yy)
    ctx.line_to(W + 650, tot)
    ctx.close_path()
    ctx.set_source_rgba(*kleur)
    ctx.fill()


def grond(ctx, k1, k2, y=GY - 40):
    g = cairo.LinearGradient(0, y, 0, H + 300)
    g.add_color_stop_rgba(0, *hexc(k1))
    g.add_color_stop_rgba(1, *hexc(k2))
    ctx.set_source(g)
    ctx.rectangle(-600, y, W + 1200, H + 900)
    ctx.fill()


def machine(ctx, x, y, s, t, druk=0.0, gloei=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ellipse(ctx, 0, 4, 120, 16)
    ctx.fill()
    # buizen met licht
    for zij in (-1, 1):
        bx = zij * 78
        puls = 0.6 + 0.4 * math.sin(t * 5 + zij)
        gloed(ctx, bx, -170, 90, (0.3, 0.95, 1.0), 0.35 * gloei * puls)
        ctx.set_source_rgba(0.55, 0.95, 1, 0.55 + 0.3 * gloei * puls)
        rrect(ctx, bx - 14, -250, 28, 170, 14)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.5)
        rrect(ctx, bx - 8, -240, 7, 150, 4)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#8a5a24'))
        rrect(ctx, bx - 20, -262, 40, 18, 6)
        rrect(ctx, bx - 20, -92, 40, 18, 6)
        ctx.fill()
    # voet en zuil (messing)
    g = cairo.LinearGradient(-60, 0, 60, 0)
    g.add_color_stop_rgba(0, *hexc('#7a4f1c'))
    g.add_color_stop_rgba(0.45, *hexc('#e2b35a'))
    g.add_color_stop_rgba(1, *hexc('#7a4f1c'))
    ctx.set_source(g)
    ctx.move_to(-95, 0)
    ctx.line_to(95, 0)
    ctx.line_to(60, -40)
    ctx.line_to(-60, -40)
    ctx.close_path()
    ctx.fill()
    ctx.rectangle(-34, -230, 68, 192)
    ctx.fill()
    for yy in (-80, -140, -200):
        ctx.set_source_rgba(*hexc('#6a4116'))
        ctx.rectangle(-36, yy, 72, 8)
        ctx.fill()
    # console
    ctx.set_source(g)
    rrect(ctx, -82, -300, 164, 80, 18)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#0e1a14'))
    rrect(ctx, -62, -288, 70, 34, 6)
    ctx.fill()
    ctx.set_source_rgba(0.3, 1, 0.5, 0.9)
    for k in range(4):
        if math.sin(t * 7 + k * 2) > -0.3:
            ctx.rectangle(-56 + k * 16, -282, 10, 22)
    ctx.fill()
    # klok/wijzer
    ctx.set_source_rgba(*hexc('#f4ecd2'))
    ellipse(ctx, 45, -268, 22, 22)
    ctx.fill()
    lijn(ctx, (45, -268), (45 + 16 * math.cos(-t * 6), -268 + 16 * math.sin(-t * 6)), 4, hexc('#d23a32'))
    # grote rode knop
    ky = -300 + 10 * druk
    ctx.set_source_rgba(*hexc('#5a1210'))
    ellipse(ctx, 0, -298, 56, 16)
    ctx.fill()
    gloed(ctx, 0, ky - 18, 90, (1, 0.2, 0.15), 0.35 * (0.6 + 0.4 * math.sin(t * 4)))
    g2 = cairo.RadialGradient(-14, ky - 34, 4, 0, ky - 16, 52)
    g2.add_color_stop_rgba(0, 1, 0.55, 0.5, 1)
    g2.add_color_stop_rgba(1, 0.75, 0.05, 0.05, 1)
    ctx.set_source(g2)
    ctx.move_to(-46, ky)
    ctx.curve_to(-46, ky - 50, 46, ky - 50, 46, ky)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.6)
    ellipse(ctx, -16, ky - 28, 12, 6)
    ctx.fill()
    ctx.restore()


def knop_pos(x, y, s):
    return x, y - 320 * s


def meter(ctx, waarde, t, alarm=False):
    waarde = clamp(waarde / 100)
    x0, x1, y = 150, 930, 175
    ctx.set_source_rgba(0, 0, 0, 0.5)
    rrect(ctx, x0 - 24, y - 72, x1 - x0 + 48, 128, 28)
    ctx.fill()
    tekst(ctx, 'SURVIVAL', x0, y - 36, 34, (1, 1, 1, 0.9), anker='links')
    kl = mixc((1, 0.2, 0.2, 1), (0.35, 1, 0.45, 1), smooth(waarde * 1.3))
    if alarm and math.sin(t * 12) > 0:
        kl = (1, 0.15, 0.15, 1)
    tekst(ctx, f'{round(waarde * 100)}%', x1 - 45, y - 36, 34, kl)
    ctx.set_source_rgba(1, 1, 1, 0.15)
    rrect(ctx, x0, y, x1 - x0, 30, 15)
    ctx.fill()
    if waarde > 0.005:
        ctx.set_source_rgba(*kl)
        rrect(ctx, x0, y, max((x1 - x0) * waarde, 30), 30, 15)
        ctx.fill()


def aankomst(ctx, u, x, y):
    if u < 0.6:
        f = u / 0.6
        for k in range(4):
            r = (f + k * 0.18) * 900
            ctx.set_source_rgba(0.5, 0.95, 1, 0.5 * (1 - f))
            ctx.set_line_width(14 * (1 - f) + 2)
            ellipse(ctx, x, y, r, r * 0.9)
            ctx.stroke()
    if u < 0.3:
        ctx.set_source_rgba(0.85, 0.98, 1, 1 - u / 0.3)
        ctx.paint()


def vertrek(ctx, u, d, x, y, t):
    r = d - u
    if r < 0.45:
        f = 1 - r / 0.45
        ctx.save()
        ctx.translate(x, y)
        for k in range(28):
            a = k / 28 * 2 * PI + t * 6
            ctx.set_source_rgba(0.6, 0.97, 1, 0.5 * f)
            ctx.set_line_width(6)
            ctx.move_to(math.cos(a) * 120 * (1 - f), math.sin(a) * 120 * (1 - f))
            ctx.line_to(math.cos(a) * (200 + 900 * f), math.sin(a) * (200 + 900 * f))
            ctx.stroke()
        ctx.restore()
        ctx.set_source_rgba(0.85, 0.98, 1, f ** 2)
        ctx.paint()


def vignet(ctx, a=0.55):
    g = cairo.RadialGradient(W / 2, H / 2, 380, W / 2, H / 2, 1150)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, a)
    ctx.set_source(g)
    ctx.paint()


def tekstballon(ctx, x, y, s, a):
    if a <= 0:
        return
    ctx.set_source_rgba(1, 1, 1, a)
    ellipse(ctx, x, y, 48 * s, 48 * s)
    ctx.fill()
    tekst(ctx, '?', x, y + 2, 64 * s, (0.15, 0.1, 0.1, a))


def telefoon(ctx, x, y, s, a=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_source_rgba(0.1, 0.1, 0.12, a)
    rrect(ctx, -22, -40, 44, 80, 9)
    ctx.fill()
    ctx.set_source_rgba(0.45, 0.7, 0.95, a)
    rrect(ctx, -17, -34, 34, 66, 5)
    ctx.fill()
    ctx.restore()


# ------------------------------------------------------------------ dieren en figuren
def dodo(ctx, x, y, s, t, kijk=-1, loop=0.0):
    ctx.save()
    bob = 6 * abs(math.sin(t * 7)) * loop
    ctx.translate(x, y - bob * s)
    ctx.scale(s * kijk, s)
    stap = math.sin(t * 7) * loop
    for zij, ph in ((-1, 0), (1, PI)):
        lx = 10 * zij + 14 * math.sin(t * 7 + ph) * loop
        lijn(ctx, (lx, -60), (lx, -4), 9, hexc('#d9b23a'))
        lijn(ctx, (lx - 10, -2), (lx + 18, -2), 7, hexc('#d9b23a'))
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ellipse(ctx, 0, 0, 70, 9)
    ctx.fill()
    # staartpluim
    ctx.set_source_rgba(*hexc('#f2efe6'))
    for k in range(4):
        ellipse(ctx, -78 - k * 6, -118 - k * 10, 16, 10)
    ctx.fill()
    g = cairo.RadialGradient(-10, -140, 10, 0, -110, 110)
    g.add_color_stop_rgba(0, *hexc('#b7bcc6'))
    g.add_color_stop_rgba(1, *hexc('#6f7584'))
    ctx.set_source(g)
    ellipse(ctx, 0, -110, 82, 66)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#596070'))
    ellipse(ctx, -10, -112, 34, 22)          # vleugeltje
    ctx.fill()
    # nek en kop
    ctx.set_source_rgba(*hexc('#8f95a3'))
    ellipse(ctx, 48, -168, 30, 46)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#9aa0ad'))
    ellipse(ctx, 62, -212, 34, 30)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#e9d9b8'))
    ellipse(ctx, 76, -212, 18, 16)           # kale wang
    ctx.fill()
    # snavel
    ctx.set_source_rgba(*hexc('#c9c77a'))
    ctx.move_to(78, -226)
    ctx.curve_to(120, -232, 150, -222, 156, -196)
    ctx.curve_to(146, -182, 112, -190, 80, -196)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*hexc('#2b2b2b'))
    ctx.move_to(140, -222)
    ctx.curve_to(156, -220, 162, -204, 156, -190)
    ctx.curve_to(150, -194, 146, -200, 140, -204)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 1)
    ellipse(ctx, 70, -220, 8, 8)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
    ellipse(ctx, 72, -220, 4.5, 4.5)
    ctx.fill()
    ctx.restore()


def romein_extra(ctx, info, s, kijk, speer=None, schild=True):
    hx, hy = info['hoofd']
    px, py = info['heup']
    # borstpantser
    ctx.save()
    ctx.translate(px, py)
    sx = s * kijk
    ctx.scale(sx, s)
    ctx.set_source_rgba(*hexc('#a9b0b8'))
    rrect(ctx, -34, -128, 70, 104, 12)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#6f767e'))
    for k in range(5):
        ctx.rectangle(-34, -118 + k * 20, 70, 4)
    ctx.fill()
    ctx.restore()
    # helm
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(sx, s)
    ctx.set_source_rgba(*hexc('#9aa2aa'))
    ctx.arc(0, -4, 38, PI, 2 * PI)
    ctx.close_path()
    ctx.fill()
    ctx.rectangle(-40, -6, 18, 30)
    ctx.fill()
    lijn(ctx, (0, -40), (0, -50), 10, hexc('#7a8088'))
    ctx.set_source_rgba(*hexc('#c22a2a'))
    ctx.move_to(-46, -50)
    ctx.curve_to(-40, -92, 40, -92, 46, -50)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgba(*hexc('#8e1c1c'))
    ctx.set_line_width(3)
    for k in range(9):
        x = -38 + k * 9.5
        ctx.move_to(x, -52)
        ctx.line_to(x * 1.05, -52 - 30 * math.sqrt(max(0, 1 - (x / 46) ** 2)))
    ctx.stroke()
    ctx.restore()
    if speer is not None:
        (ax, ay), (bx, by) = speer
        lijn(ctx, (ax, ay), (bx, by), 9 * s, hexc('#7a5530'))
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1
        ux, uy = dx / L, dy / L
        ctx.set_source_rgba(*hexc('#c9ced4'))
        ctx.move_to(bx + ux * 50 * s, by + uy * 50 * s)
        ctx.line_to(bx - uy * 12 * s, by + ux * 12 * s)
        ctx.line_to(bx + uy * 12 * s, by - ux * 12 * s)
        ctx.close_path()
        ctx.fill()
    if schild:
        ctx.save()
        ctx.translate(px + kijk * 40 * s, py - 70 * s)
        ctx.scale(sx, s)
        ctx.set_source_rgba(*hexc('#a8262b'))
        rrect(ctx, -10, -90, 34, 190, 10)
        ctx.fill()
        ctx.set_source_rgba(*hexc('#e1b84a'))
        ellipse(ctx, 7, 5, 12, 12)
        ctx.fill()
        ctx.restore()


def mammoet(ctx, x, y, s, t, kijk=-1, loop=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * kijk, s)
    bruin, donker = hexc('#7a4b2a'), hexc('#4f2f1a')
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ellipse(ctx, 0, 0, 260, 26)
    ctx.fill()
    for k, (lx, ph) in enumerate(((-150, 0), (-90, PI), (90, PI / 2), (150, 3 * PI / 2))):
        sw = 22 * math.sin(t * 6 + ph) * loop
        lijn(ctx, (lx, -170), (lx + sw, -8), 64, donker if k % 2 else bruin, cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*bruin)
    ellipse(ctx, 0, -250, 230, 150)
    ctx.fill()
    ctx.set_source_rgba(*donker)
    ctx.set_line_width(5)
    rng = np.random.default_rng(1)
    for _ in range(70):
        a = rng.uniform(0, 2 * PI)
        r = rng.uniform(0.3, 1)
        px, py = math.cos(a) * 210 * r, -250 + math.sin(a) * 135 * r
        ctx.move_to(px, py)
        ctx.line_to(px + rng.uniform(-6, 6), py + rng.uniform(20, 45))
    ctx.stroke()
    # kop
    ctx.set_source_rgba(*bruin)
    ellipse(ctx, 210, -330, 95, 105)
    ctx.fill()
    ctx.set_source_rgba(*donker)
    ellipse(ctx, 200, -420, 60, 40)
    ctx.fill()
    # slurf
    zw = 20 * math.sin(t * 3)
    ctx.move_to(270, -330)
    ctx.curve_to(330, -250, 300 + zw, -120, 340 + zw, -60)
    ctx.set_source_rgba(*bruin)
    ctx.set_line_width(48)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    # slagtanden
    ctx.move_to(260, -280)
    ctx.curve_to(380, -220, 430, -320, 380, -400)
    ctx.set_source_rgba(*hexc('#f3ead4'))
    ctx.set_line_width(22)
    ctx.stroke()
    ctx.set_source_rgba(1, 1, 1, 1)
    ellipse(ctx, 250, -360, 10, 10)
    ctx.fill()
    ctx.set_source_rgba(0.1, 0.05, 0.02, 1)
    ellipse(ctx, 253, -360, 5, 6)
    ctx.fill()
    lijn(ctx, (232, -382), (268, -374), 7, donker)      # boze wenkbrauw
    ctx.restore()


def trex(ctx, x, y, s, t, kijk=1, loop=0.0, bek=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s * kijk, s)
    groen, donker, buik = hexc('#5f6f3a'), hexc('#3d4a24'), hexc('#b8b07a')
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ellipse(ctx, 0, 0, 280, 26)
    ctx.fill()
    for zij, ph in ((1, PI), (0, 0)):
        k = donker if zij else groen
        sw = math.sin(t * 4 + ph) * loop
        knie = (-20 + 60 * sw, -200)
        voet = (-10 + 90 * sw, -10 + 20 * max(0, math.sin(t * 4 + ph + PI / 2)) * loop * -1)
        lijn(ctx, (-40, -360), knie, 95, k)
        lijn(ctx, knie, voet, 50, k)
        lijn(ctx, voet, (voet[0] + 60, voet[1] + 6), 30, k)
    # staart
    ctx.move_to(-120, -380)
    ctx.curve_to(-300, -360, -420, -300, -560, -250 + 20 * math.sin(t * 2))
    ctx.line_to(-120, -310)
    ctx.close_path()
    ctx.set_source_rgba(*groen)
    ctx.fill()
    ctx.set_source_rgba(*groen)
    ellipse(ctx, -20, -380, 190, 120)
    ctx.fill()
    ctx.set_source_rgba(*buik)
    ellipse(ctx, 40, -320, 120, 50)
    ctx.fill()
    for k in range(6):
        ctx.set_source_rgba(*donker[:3], 0.5)
        ellipse(ctx, -140 + k * 45, -460, 14, 40)
        ctx.fill()
    # nek + kop
    ctx.set_source_rgba(*groen)
    ellipse(ctx, 150, -470, 80, 100)
    ctx.fill()
    ctx.save()
    ctx.translate(210, -560)
    ctx.set_source_rgba(*groen)
    rrect(ctx, -40, -70, 230, 100, 40)
    ctx.fill()
    ctx.save()
    ctx.rotate(0.45 * bek)
    ctx.set_source_rgba(*hexc('#4e5c2e'))
    rrect(ctx, -20, 10, 200, 50, 20)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 0.95, 1)
    for k in range(7):
        ctx.move_to(10 + k * 24, 12)
        ctx.line_to(20 + k * 24, -4)
        ctx.line_to(30 + k * 24, 12)
    ctx.fill()
    ctx.restore()
    if bek > 0.1:
        ctx.set_source_rgba(0.55, 0.1, 0.12, 1)
        ctx.move_to(-10, 25)
        ctx.line_to(180, 25)
        ctx.line_to(170, 25 + 80 * bek)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgba(1, 0.85, 0.2, 1)
    ellipse(ctx, 40, -36, 13, 11)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.05, 1)
    ellipse(ctx, 43, -36, 5, 9)
    ctx.fill()
    lijn(ctx, (20, -58), (66, -50), 10, donker)
    ctx.restore()
    # armpjes
    lijn(ctx, (130, -380), (175, -340), 16, donker)
    lijn(ctx, (175, -340), (190, -360), 10, donker)
    ctx.restore()


def libel(ctx, x, y, s, t, hoek=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(hoek)
    ctx.scale(s, s)
    fl = math.sin(t * 45)
    for zij in (-1, 1):
        for k, (ox, L) in enumerate(((-6, 150), (14, 140))):
            ctx.save()
            ctx.translate(ox, 0)
            ctx.scale(1, zij * (0.25 + 0.75 * abs(fl)))
            ctx.set_source_rgba(0.85, 0.95, 1, 0.45)
            ellipse(ctx, 0, -L / 2, 22, L / 2)
            ctx.fill()
            ctx.set_source_rgba(0.4, 0.5, 0.6, 0.6)
            ctx.set_line_width(2)
            ellipse(ctx, 0, -L / 2, 22, L / 2)
            ctx.stroke()
            ctx.restore()
    for k in range(9):
        ctx.set_source_rgba(*mixc(hexc('#1f8a8a'), hexc('#2a4fa8'), k / 9))
        ellipse(ctx, -40 - k * 22, 0, 13 - k * 0.6, 11 - k * 0.5)
        ctx.fill()
    ctx.set_source_rgba(*hexc('#1f8a8a'))
    ellipse(ctx, 10, 0, 30, 18)
    ctx.fill()
    ctx.set_source_rgba(*hexc('#3ad1c0'))
    ellipse(ctx, 42, -8, 16, 16)
    ellipse(ctx, 42, 8, 16, 16)
    ctx.fill()
    ctx.restore()


def vlam(ctx, x, y, h, t, seed):
    for k, (kl, f) in enumerate(((hexc('#e23a12'), 1.0), (hexc('#ff8a1a'), 0.7), (hexc('#ffd84a'), 0.4))):
        hh = h * f * (0.85 + 0.15 * math.sin(t * 11 + seed + k))
        w = h * 0.35 * f
        ctx.move_to(x - w, y)
        ctx.curve_to(x - w, y - hh * 0.5, x - w * 0.2 + 10 * math.sin(t * 9 + seed), y - hh * 0.7, x, y - hh)
        ctx.curve_to(x + w * 0.2, y - hh * 0.6, x + w, y - hh * 0.5, x + w, y)
        ctx.close_path()
        ctx.set_source_rgba(*kl[:3], 0.9)
        ctx.fill()


def palm(ctx, x, y, h, buig, t):
    pts = [(x, y), (x + buig * 0.3, y - h * 0.35), (x + buig * 0.7, y - h * 0.7), (x + buig, y - h)]
    catmull(ctx, pts, closed=False)
    ctx.set_source_rgba(*hexc('#8a6a42'))
    ctx.set_line_width(34)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()
    tx, ty = x + buig, y - h
    for k in range(8):
        a = -PI + k * PI / 7 + 0.05 * math.sin(t * 1.3 + k)
        blad(ctx, tx, ty, 230, 34, a + 0.2, hexc('#3f8f45'), hexc('#2b6a33'))


# ------------------------------------------------------------------ shots
class Shots:
    def __init__(self, duren, ev):
        self.d = duren
        self.ev = ev
        self._bg = {}
        self._foto = None

    def e(self, nr, woord, standaard):
        """Tijd (s, relatief in shot nr) waarop een woord valt, of standaard*duur."""
        v = self.ev.get(str(nr), {}).get(woord)
        return v if v is not None else standaard * self.d[nr - 1]

    def bg(self, naam, fn):
        if naam not in self._bg:
            s, c = nieuw(W, H)
            fn(c)
            self._bg[naam] = s
        return self._bg[naam]

    def frame(self, nr, u):
        surf, ctx = nieuw(W, H)
        getattr(self, f's{nr}')(ctx, u, self.d[nr - 1])
        return surf

    # ---------- garage
    def _garage(self, c):
        g = cairo.LinearGradient(0, 0, 0, GY)
        g.add_color_stop_rgba(0, *hexc('#3b2a20'))
        g.add_color_stop_rgba(1, *hexc('#6e4e36'))
        c.set_source(g)
        c.paint()
        for x in range(0, W, 90):
            c.set_source_rgba(0, 0, 0, 0.15)
            c.rectangle(x, 0, 4, GY)
            c.fill()
        c.set_source_rgba(*hexc('#5a4030'))
        for y in (560, 860):                                 # planken
            c.rectangle(40, y, 420, 20)
            c.fill()
        rng = np.random.default_rng(3)
        for y in (560, 860):
            x = 60
            while x < 420:
                w = rng.uniform(50, 110)
                h = rng.uniform(60, 130)
                c.set_source_rgba(*hexc(['#a8794a', '#8b5e36', '#c9a46a', '#7a8a5a'][rng.integers(4)]))
                rrect(c, x, y - h, w - 8, h, 6)
                c.fill()
                x += w
        c.set_source_rgba(*hexc('#4a3326'))
        rrect(c, 30, 1180, 360, 40, 6)
        c.fill()
        lijn(c, (60, 1220), (60, GY - 30), 18, hexc('#4a3326'))
        lijn(c, (360, 1220), (360, GY - 30), 18, hexc('#4a3326'))
        g = cairo.LinearGradient(0, GY - 40, 0, H)
        g.add_color_stop_rgba(0, *hexc('#8d8a86'))
        g.add_color_stop_rgba(1, *hexc('#55524f'))
        c.set_source(g)
        c.rectangle(0, GY - 40, W, H)
        c.fill()

    def garage(self, ctx, u, lamp=1.0):
        plak(ctx, self.bg('garage', self._garage), 0, 0)
        sw = 0.05 * math.sin(u * 1.6)
        lx, ly = 600 + 420 * math.sin(sw), 420
        lijn(ctx, (600, -20), (lx, ly), 4, (0.1, 0.1, 0.1, 1))
        ctx.set_source_rgba(1, 0.92, 0.6, 0.12 * lamp)
        ctx.move_to(lx - 20, ly)
        ctx.line_to(lx + 20, ly)
        ctx.line_to(lx + 420, GY + 60)
        ctx.line_to(lx - 420, GY + 60)
        ctx.close_path()
        ctx.fill()
        gloed(ctx, lx, ly + 10, 160, (1, 0.9, 0.6), 0.7 * lamp)
        ctx.set_source_rgba(1, 0.95, 0.75, 1)
        ellipse(ctx, lx, ly + 12, 20, 24)
        ctx.fill()

    # 1: Kyran vindt de machine
    def s1(self, ctx, u, d):
        f = u / d
        ctx.save()
        camera(ctx, lerp(560, 640, f), lerp(1060, 1120, f), lerp(1.0, 1.18, smooth(f)))
        self.garage(ctx, u)
        machine(ctx, 790, GY, 1.0, u)
        t_stop = self.e(1, 'finds', 0.5)
        hx = lerp(-120, 430, clamp(u / max(t_stop, 0.5)))
        loopt = u < t_stop
        schaduw(ctx, hx, GY, 110)
        p = loop_pose(u * 6) if loopt else dict(STAAN, gezicht='blij', hoofd=-0.05)
        p['gezicht'] = 'blij'
        info = persoon(ctx, hx, GY, KS, p, kijk=1, kl=KYRAN)
        tb = self.e(1, 'button', 0.85)
        tekstballon(ctx, info['hoofd'][0] + 70, info['hoofd'][1] - 120, 1.0, fase(u, tb - 0.2, tb + 0.1))
        ctx.restore()
        meter(ctx, 100, u)
        vignet(ctx)

    # 2: "Don't touch that" ... hij drukt
    def s2(self, ctx, u, d):
        tp = self.e(2, 'touches', 0.7)
        bx, by = knop_pos(790, GY, 1.0)
        z = lerp(1.7, 2.3, smooth(u / d))
        geduwd = u > tp + 0.35
        schud = math.exp(-(u - tp - 0.35) * 4) if geduwd else 0
        ctx.save()
        camera(ctx, bx - 120, by + 120, z, schud, u)
        self.garage(ctx, u)
        machine(ctx, 790, GY, 1.0, u, druk=1.0 if geduwd else 0.0, gloei=1 + 2 * schud)
        # arm aarzelt, trekt terug, drukt dan toch
        reik = lerp(0.6, 1.25, fase(u, 0, tp * 0.4)) - 0.3 * fase(u, tp * 0.4, tp * 0.8) \
            + 0.55 * fase(u, tp, tp + 0.35)
        p = dict(STAAN, arm=(reik + 0.35, 0.1), elleboog=(0.25 - 0.2 * fase(u, tp, tp + 0.35), 0.3), romp=0.12,
                 gezicht='blij' if u < tp else 'bang')
        persoon(ctx, 470, GY, KS, p, kijk=1, kl=KYRAN)
        if geduwd:
            rng = np.random.default_rng(int(u * 30))
            for _ in range(12):
                a = rng.uniform(0, 2 * PI)
                r = rng.uniform(40, 200) * (1 - schud * 0.3)
                lijn(ctx, (bx + math.cos(a) * 30, by - 20 + math.sin(a) * 30),
                     (bx + math.cos(a) * r, by - 20 + math.sin(a) * r), 4, (0.6, 0.97, 1, 0.9 * schud + 0.2))
        ctx.restore()
        if geduwd:
            ctx.set_source_rgba(0.3, 0.9, 1, 0.25 * schud)
            ctx.paint()
        meter(ctx, 100, u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    # 3: dodo en selfie
    def _strand(self, c):
        lucht(c, ((0, '#5cb6ea'), (0.55, '#bfe6f5'), (1, '#e9f6f8')), 0, 1180)
        gloed(c, 820, 360, 260, (1, 1, 0.85), 0.8)
        rug(c, 1110, 120, hexc('#4f8f6a'), 2, 0.7)
        c.set_source_rgba(*hexc('#2f9ec0'))
        c.rectangle(0, 1150, W, 200)
        c.fill()
        grond(c, '#ead9a6', '#d2b97a', 1330)

    def _dodo_wereld(self, ctx, u, d, selfie_t, foto=False):
        plak(ctx, self.bg('strand', self._strand), 0, 0)
        for k in range(6):                                        # golfjes
            y = 1170 + k * 28
            x0 = (u * 30 * (1 + k * 0.2)) % 200
            ctx.set_source_rgba(1, 1, 1, 0.35)
            ctx.set_line_width(3)
            for x in range(-200, W + 200, 200):
                ctx.move_to(x + x0, y)
                ctx.curve_to(x + x0 + 40, y - 8, x + x0 + 80, y - 8, x + x0 + 120, y)
            ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.move_to(0, 1335 + 8 * math.sin(u * 1.2))
        for x in range(0, W + 40, 40):
            ctx.line_to(x, 1335 + 8 * math.sin(u * 1.2 + x / 90))
        ctx.line_to(W, 1350)
        ctx.line_to(0, 1350)
        ctx.close_path()
        ctx.fill()
        palm(ctx, 60, GY + 40, 820, 120, u)
        palm(ctx, 1040, GY + 60, 700, -160, u + 2)
        machine(ctx, 900, GY + 10, 0.8, u)
        td = self.e(3, 'dodo', 0.4)
        dx = lerp(1300, 640, fase(u, td - 1.2, td + 0.3))
        loopt = td - 1.2 < u < td + 0.3
        schaduw(ctx, 380, GY, 110)
        p = dict(STAAN, gezicht='blij')
        if u > selfie_t - 1.0:
            k = fase(u, selfie_t - 1.0, selfie_t - 0.5)
            p = dict(STAAN, arm=(lerp(0.12, 2.5, k), -0.1), elleboog=(lerp(0.25, 0.3, k), 0.2), romp=-0.06,
                     hoofd=-0.15, gezicht='blij')
        info = persoon(ctx, 380, GY, KS, p, kijk=1, kl=KYRAN)
        if u > selfie_t - 0.6:
            hx, hy = info['hand']
            telefoon(ctx, hx, hy - 20, 1.3)
        dodo(ctx, dx, GY + 10, 1.15, u, kijk=-1, loop=1.0 if loopt else 0.0)
        if foto:
            return

    def s3(self, ctx, u, d):
        ts = self.e(3, 'selfie', 0.55)
        ctx.save()
        camera(ctx, 560, 1080, lerp(1.0, 1.12, smooth(u / d)))
        self._dodo_wereld(ctx, u, d, ts)
        ctx.restore()
        if ts <= u < ts + 0.12:
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.paint()
        if self._foto is None and u >= ts:
            self._foto = self._maak_foto(ts)
        if ts + 0.1 <= u < ts + 1.6 and self._foto is not None:
            a = fase(u, ts + 0.1, ts + 0.3) * (1 - fase(u, ts + 1.35, ts + 1.6))
            ctx.set_source_rgba(0, 0, 0, 0.45 * a)
            ctx.paint()
            self._polaroid(ctx, W / 2, 900, 0.62 + 0.04 * a, -0.06, a)
        aankomst(ctx, u, 900, GY - 200)
        meter(ctx, 100, u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    def _maak_foto(self, ts):
        s, c = nieuw(W, H)
        c.save()
        camera(c, 520, 1150, 1.5)
        self._dodo_wereld(c, ts, self.d[2], ts, foto=True)
        c.restore()
        return s

    def _polaroid(self, ctx, x, y, sc, rot, a=1.0):
        if self._foto is None:
            self._foto = self._maak_foto(self.e(3, 'selfie', 0.55))
        fw, fh = W * sc, W * sc * 1.0
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(rot)
        ctx.set_source_rgba(0, 0, 0, 0.3 * a)
        rrect(ctx, -fw / 2 - 30 + 12, -fh / 2 - 30 + 14, fw + 60, fh + 150, 10)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, a)
        rrect(ctx, -fw / 2 - 30, -fh / 2 - 30, fw + 60, fh + 150, 10)
        ctx.fill()
        ctx.save()
        ctx.rectangle(-fw / 2, -fh / 2, fw, fh)
        ctx.clip()
        ctx.translate(-fw / 2, -fh / 2)
        ctx.scale(sc, sc)
        ctx.set_source_surface(self._foto, 0, -(H - W) / 2)
        ctx.paint_with_alpha(a)
        ctx.restore()
        tekst(ctx, 'me + dodo', 0, fh / 2 + 60, 46, (0.2, 0.2, 0.25, a), font='Inter Display SemiBold')
        ctx.restore()

    # 4: Romeinen
    def _kamp(self, c):
        lucht(c, ((0, '#7fb4e0'), (0.6, '#f2dcae'), (1, '#f2dcae')), 0, 1300)
        rug(c, 1080, 90, hexc('#b9a678'), 5, 0.6)
        for k in range(5):                                          # tenten
            x = 80 + k * 220
            c.set_source_rgba(*hexc('#efe3c4'))
            c.move_to(x - 90, 1250)
            c.line_to(x, 1110)
            c.line_to(x + 90, 1250)
            c.close_path()
            c.fill()
            c.set_source_rgba(*hexc('#c9b88f'))
            c.move_to(x, 1110)
            c.line_to(x + 90, 1250)
            c.line_to(x + 20, 1250)
            c.close_path()
            c.fill()
        for x in range(0, W + 30, 30):                               # palissade
            c.set_source_rgba(*hexc('#7a5530'))
            c.move_to(x, 1300)
            c.line_to(x, 1190)
            c.line_to(x + 13, 1172)
            c.line_to(x + 26, 1190)
            c.line_to(x + 26, 1300)
            c.close_path()
            c.fill()
        grond(c, '#c9a873', '#9c7c4e', 1290)

    def s4(self, ctx, u, d):
        ts, ti, tdv = self.e(4, 'spy', 0.4), self.e(4, 'inch', 0.7), self.e(4, 'dives', 0.85)
        schud = math.exp(-(u - ti) * 5) if u > ti else 0
        ctx.save()
        camera(ctx, 560, 1070, lerp(1.0, 1.1, smooth(u / d)), schud, u)
        plak(ctx, self.bg('kamp', self._kamp), 0, 0)
        for k, x in enumerate((160, 620)):
            ctx.set_source_rgba(*hexc('#c22a2a'))
            ctx.rectangle(x + 8, 1000, 80, 110 + 6 * math.sin(u * 3 + k))
            ctx.fill()
            lijn(ctx, (x, 980), (x, 1300), 8, hexc('#5a3d24'))
            tekst(ctx, 'SPQR', x + 48, 1050, 26, hexc('#e1b84a'))
        # wachters achter
        for k, x in enumerate((250, 720)):
            kijk = 1 if (u > ts and x < 500) else -1
            i = persoon(ctx, x, GY - 120, 0.95, dict(STAAN, arm=(0.3, -0.1), elleboog=(1.2, 0.2)), kijk=kijk, kl=ROMEIN)
            romein_extra(ctx, i, 0.95, kijk, speer=((i['hand'][0], i['hand'][1] + 60), (i['hand'][0], i['hand'][1] - 240)))
        machine(ctx, 930, GY + 10, 0.85, u)
        # hoofdsoldaat stormt aan
        sx = lerp(-200, 210, fase(u, ts, ti - 0.2))
        steek = fase(u, ti - 0.35, ti) * (1 - fase(u, ti + 0.4, ti + 0.9))
        sp = dict(loop_pose(u * 8) if ts < u < ti - 0.2 else STAAN)
        sp.update(arm=(1.4, 0.4), elleboog=(0.1, 0.6), romp=0.15 + 0.2 * steek)
        schaduw(ctx, sx, GY, 110)
        info = persoon(ctx, sx, GY, KS, sp, kijk=1, kl=ROMEIN)
        hx, hy = info['hand']
        punt = (hx + 140 + 300 * steek, hy - 60 - 30 * steek)
        romein_extra(ctx, info, KS, 1, speer=((hx - 120, hy + 10), punt))
        # Kyran: kijkt rond, bukt, duikt naar de knop
        kx = 520
        if u < ti - 0.4:
            p = dict(STAAN, gezicht='normaal' if u < ts else 'bang', hoofd=0.1 * math.sin(u * 2))
            if u > ts:
                p.update(arm=(1.0, 0.8), elleboog=(1.3, 1.2), romp=-0.1)
            info_k = persoon(ctx, kx, GY, KS, p, kijk=-1 if u > ts else 1, kl=KYRAN)
        elif u < tdv:
            k = fase(u, ti - 0.4, ti - 0.1)
            p = dict(STAAN, hy=60 * k, heup=(0.9 * k, -0.3 * k), knie=(1.6 * k, 0.6 * k), romp=0.6 * k,
                     arm=(1.4, 1.2), elleboog=(1.5, 1.4), gezicht='bang')
            info_k = persoon(ctx, kx, GY, KS, p, kijk=1, kl=KYRAN)
        else:
            k = fase(u, tdv, tdv + 0.6)
            x = lerp(kx, 860, k)
            y = GY - 160 * math.sin(PI * k)
            p = dict(STAAN, arm=(2.8, 2.6), elleboog=(0.1, 0.1), heup=(-0.3, -0.5), knie=(0.4, 0.6), gezicht='bang')
            info_k = persoon(ctx, x, y, KS, p, kijk=1, kl=KYRAN, rot=1.2 * k)
        ctx.restore()
        if ti < u < ti + 0.25:
            ctx.set_source_rgba(1, 0.1, 0.1, 0.35 * (1 - (u - ti) / 0.25))
            ctx.paint()
        aankomst(ctx, u, 930, GY - 200)
        meter(ctx, lerp(100, 70, fase(u, ti, ti + 0.4)), u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    # 5: IJstijd
    def _ijs(self, c):
        lucht(c, ((0, '#8fb1cf'), (0.6, '#dfeaf2'), (1, '#f4f8fb')), 0, 1300)
        rug(c, 1000, 380, hexc('#c3d3e2'), 8, 0.5)
        rug(c, 1000, 380, hexc('#ffffff', 0.5), 8, 0.5, tot=1000)
        rug(c, 1180, 200, hexc('#a9bdd0'), 9, 0.8)
        grond(c, '#f4f8fb', '#cddbe8', 1300)

    def s5(self, ctx, u, d):
        tm = self.e(5, 'mammoth', 0.75)
        rng = np.random.default_rng(5)
        ctx.save()
        vlucht = fase(u, tm + 0.3, d - 0.2)
        camera(ctx, lerp(560, 480, vlucht), 1080, lerp(1.0, 1.08, smooth(u / d)), 0.4 * fase(u, tm, tm + 0.3) *
               (1 - vlucht), u)
        plak(ctx, self.bg('ijs', self._ijs), 0, 0)
        machine(ctx, 160, GY + 10, 0.85, u)
        mx = lerp(1500, 900, fase(u, tm - 0.6, d))
        ms = lerp(0.65, 0.95, fase(u, tm - 0.6, d))
        mammoet(ctx, mx, GY + 30, ms, u, kijk=-1, loop=1.0 if u > tm - 0.6 else 0.0)
        kx = lerp(520, 250, vlucht)
        bibber = 6 * math.sin(u * 50) * (1 - vlucht)
        if vlucht <= 0:
            p = dict(STAAN, arm=(1.35, 1.25), elleboog=(1.9, 1.9), romp=0.05, hoofd=0.1,
                     gezicht='pijn' if u > tm else 'hijg')
        else:
            p = dict(loop_pose(u * 9), gezicht='bang', romp=-0.15)
        schaduw(ctx, kx, GY, 110)
        info = persoon(ctx, kx + bibber, GY, KS, p, kijk=-1 if vlucht > 0 else 1, kl=KYRAN)
        hx, hy = info['hoofd']
        for k in range(3):                                         # adem-wolkjes
            f = ((u * 0.7 + k / 3) % 1)
            ctx.set_source_rgba(1, 1, 1, 0.5 * (1 - f))
            ellipse(ctx, hx + 50 + 60 * f, hy + 20 - 30 * f, 14 + 30 * f, 12 + 24 * f)
            ctx.fill()
        ctx.restore()
        for _ in range(160):                                       # sneeuw
            x0, y0, sp = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(80, 260)
            x = (x0 - u * sp * 0.8 + 30 * math.sin(u + y0)) % W
            y = (y0 + u * sp) % H
            r = sp / 70
            ctx.set_source_rgba(1, 1, 1, 0.85)
            ellipse(ctx, x, y, r, r)
            ctx.fill()
        ctx.set_source_rgba(0.6, 0.8, 1, 0.12 + 0.12 * u / d)
        ctx.paint()
        aankomst(ctx, u, 160, GY - 200)
        meter(ctx, lerp(70, 45, fase(u, 0.6, tm + 0.5)), u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    # 6: dinosaurussen + asteroïde
    def _krijt(self, c):
        lucht(c, ((0, '#6f8fb0'), (0.55, '#e7c99a'), (1, '#e9d3a8')), 0, 1300)
        c.set_source_rgba(*hexc('#6b5a5a'))
        c.move_to(560, 1150)
        c.line_to(780, 820)
        c.line_to(840, 820)
        c.line_to(1100, 1150)
        c.close_path()
        c.fill()
        for k in range(6):
            c.set_source_rgba(0.45, 0.42, 0.42, 0.35)
            ellipse(c, 810 + k * 30, 780 - k * 70, 60 + k * 20, 40 + k * 12)
            c.fill()
        rug(c, 1180, 120, hexc('#7f9a64'), 12, 0.8)
        rng = np.random.default_rng(6)
        for _ in range(16):
            x = rng.uniform(-50, W + 50)
            varen(c, x, 1300, rng.uniform(160, 260), rng.uniform(-0.8, 0.8), rng.uniform(-1, 1), hexc('#4d7a3a'), 12,
                  hexc('#79a55a'))
        grond(c, '#8b7a4a', '#5e5030', 1290)

    def s6(self, ctx, u, d):
        tr, ta = self.e(6, 'rex', 0.35), self.e(6, 'asteroid', 0.75)
        brul = fase(u, tr, tr + 0.3) * (1 - fase(u, tr + 1.2, tr + 1.6))
        ctx.save()
        camera(ctx, 560, 1060, lerp(1.0, 1.1, smooth(u / d)), 0.6 * brul, u)
        plak(ctx, self.bg('krijt', self._krijt), 0, 0)
        # asteroïde
        ab = 0.25 + 0.75 * fase(u, ta - 0.5, ta + 0.6)
        ax, ay = 860 - 40 * u / d, 470 + 30 * u / d
        gloed(ctx, ax, ay, 120 + 220 * ab, (1, 0.9, 0.7), 0.9 * ab)
        ctx.set_source_rgba(1, 0.85, 0.6, 0.6 * ab)
        ctx.move_to(ax, ay)
        ctx.line_to(ax + 200 * ab, ay - 120 * ab)
        ctx.set_line_width(8 * ab + 2)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 0.95, 1)
        ellipse(ctx, ax, ay, 10 + 8 * ab, 10 + 8 * ab)
        ctx.fill()
        machine(ctx, 930, GY + 10, 0.85, u)
        tx = lerp(-500, 260, fase(u, tr - 1.8, d))
        trex(ctx, tx, GY - 20, 0.85, u, kijk=1, loop=1.0, bek=brul)
        rent = fase(u, ta + 0.3, d - 0.3)
        kx = lerp(500, 840, rent)
        if rent <= 0:
            p = dict(STAAN, gezicht='blij' if u < tr else 'bang', arm=(0.12, -0.1) if u < tr else (1.0, 0.8),
                     elleboog=(0.25, 0.2) if u < tr else (1.3, 1.2))
        else:
            p = dict(loop_pose(u * 9), gezicht='bang', romp=0.15)
        schaduw(ctx, kx, GY, 110)
        persoon(ctx, kx, GY, KS, p, kijk=-1 if (tr < u and rent <= 0) else 1, kl=KYRAN)
        ctx.restore()
        ctx.set_source_rgba(1, 0.6, 0.3, 0.15 * ab)
        ctx.paint()
        aankomst(ctx, u, 930, GY - 200)
        meter(ctx, lerp(45, 25, fase(u, tr, tr + 0.5)), u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    # 7: Carboon: reuzenlibel, bliksem, bosbrand
    def _carboon(self, c):
        lucht(c, ((0, '#7aa07a'), (0.6, '#b9d0a2'), (1, '#c9d9b0')), 0, 1300)
        rng = np.random.default_rng(7)
        for laag, (kl, w) in enumerate(((hexc('#88a67c'), 40), (hexc('#5f7f52'), 70))):
            for _ in range(7):
                x = rng.uniform(0, W)
                c.set_source_rgba(*kl)
                c.rectangle(x - w / 2, 250 + laag * 150, w, 1100)
                c.fill()
                c.set_source_rgba(0, 0, 0, 0.12)
                for yy in range(300, 1300, 40):
                    for xx in range(int(x - w / 2), int(x + w / 2), 22):
                        ellipse(c, xx + 11 * ((yy // 40) % 2), yy, 7, 12)
                c.fill()
                for k in range(5):
                    a = -PI / 2 + (k - 2) * 0.5
                    lijn(c, (x, 260 + laag * 150), (x + math.cos(a) * 160, 260 + laag * 150 + math.sin(a) * 120),
                         10, kl)
                    kroon(c, x + math.cos(a) * 160, 260 + laag * 150 + math.sin(a) * 120, 60, kl,
                          mixc(kl, (1, 1, 1, 1), 0.3), rng, 4)
        for _ in range(10):
            varen(c, rng.uniform(0, W), 1320, rng.uniform(200, 300), rng.uniform(-0.8, 0.8), rng.uniform(-1, 1),
                  hexc('#3f6a3a'), 12, hexc('#6a9a55'))
        grond(c, '#3f5a3a', '#26382a', 1300)

    def s7(self, ctx, u, d):
        tl = self.e(7, 'dragonflies', 0.3)
        tb = self.e(7, 'lightning', 0.75)
        ctx.save()
        flits = math.exp(-(u - tb) * 6) if u > tb else 0
        camera(ctx, 560, 1060, lerp(1.0, 1.1, smooth(u / d)), 0.5 * flits, u)
        plak(ctx, self.bg('carboon', self._carboon), 0, 0)
        brand = fase(u, tb, d)
        if brand > 0:
            gloed(ctx, 200, 1100, 600 * brand, (1, 0.5, 0.1), 0.6 * brand)
            for k, (x, y) in enumerate(((140, 900), (120, 1200), (260, 1250), (40, 1050), (330, 1000))):
                if brand > k * 0.12:
                    vlam(ctx, x, y, 140 + 120 * brand, u, k)
            ctx.set_source_rgba(0.2, 0.15, 0.1, 0.3 * brand)
            for k in range(5):
                ellipse(ctx, 200 + k * 80, 700 - k * 60 - u * 20, 120 + k * 30, 70 + k * 20)
            ctx.fill()
        machine(ctx, 930, GY + 10, 0.85, u)
        rent = fase(u, tb + 0.3, d - 0.2)
        kx = lerp(500, 840, rent)
        if rent <= 0:
            p = dict(STAAN, gezicht='bang' if u > tl else 'blij', arm=(1.6 + 0.4 * math.sin(u * 8), 0.4),
                     elleboog=(0.6, 0.3), romp=-0.08) if u > tl else dict(STAAN, gezicht='blij')
        else:
            p = dict(loop_pose(u * 9), gezicht='bang', romp=0.15)
        schaduw(ctx, kx, GY, 110)
        info = persoon(ctx, kx, GY, KS, p, kijk=1, kl=KYRAN)
        if u > tl - 0.8:
            a = (u - tl) * 1.6
            lx = info['hoofd'][0] + 230 * math.cos(a) + lerp(700, 0, fase(u, tl - 0.8, tl))
            ly = info['hoofd'][1] - 60 + 90 * math.sin(a * 1.7)
            libel(ctx, lx, ly, 1.45, u, hoek=PI if math.sin(a) > 0 else 0)
        if tb < u < tb + 0.35:                                     # bliksem
            rng = np.random.default_rng(13)
            pts = [(260, -100)]
            while pts[-1][1] < 900:
                pts.append((pts[-1][0] + rng.uniform(-60, 50), pts[-1][1] + rng.uniform(60, 120)))
            for w, a in ((24, 0.3), (8, 1.0)):
                ctx.move_to(*pts[0])
                for q in pts[1:]:
                    ctx.line_to(*q)
                ctx.set_source_rgba(0.9, 0.95, 1, a)
                ctx.set_line_width(w)
                ctx.stroke()
        ctx.restore()
        if flits:
            ctx.set_source_rgba(1, 1, 1, 0.7 * flits)
            ctx.paint()
        ctx.set_source_rgba(1, 0.45, 0.1, 0.18 * brand)
        ctx.paint()
        aankomst(ctx, u, 930, GY - 200)
        meter(ctx, lerp(25, 15, fase(u, tb, tb + 0.8)), u)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx)

    # 8 + 9a: 2,5 miljard jaar: geen zuurstof
    def _oerzee(self, c):
        lucht(c, ((0, '#b5704a'), (0.5, '#e6a272'), (1, '#efc092')), 0, 1250)
        gloed(c, 700, 600, 200, (1, 0.9, 0.7), 0.6)
        c.set_source_rgba(1, 0.92, 0.8, 0.8)
        ellipse(c, 700, 600, 60, 60)
        c.fill()
        rug(c, 1130, 160, hexc('#8a4a32'), 14, 0.6)
        c.set_source_rgba(*hexc('#5f8a6a'))
        c.rectangle(0, 1170, W, 160)
        c.fill()
        rng = np.random.default_rng(15)
        for _ in range(9):                                         # stromatolieten
            x, r = rng.uniform(0, W), rng.uniform(30, 70)
            for k in range(4):
                c.set_source_rgba(*mixc(hexc('#7a6a4a'), hexc('#a89470'), k / 4))
                ellipse(c, x, 1240 - k * 6, r - k * 6, r * 0.55 - k * 5)
                c.fill()
        grond(c, '#9a5a3a', '#5e3220', 1300)
        for _ in range(14):
            x = rng.uniform(0, W)
            c.set_source_rgba(*hexc('#6e3a26'))
            ellipse(c, x, rng.uniform(1340, 1800), rng.uniform(30, 90), rng.uniform(14, 30))
            c.fill()

    def _stikken(self, ctx, u, f_adem, kruip=0.0):
        """Kyran zonder zuurstof: naar adem happen, op de knieën, kruipen naar de knop."""
        k = fase(f_adem, 0.3, 0.8)
        kx = lerp(480, 720, kruip)
        p = dict(STAAN, arm=(lerp(0.2, 2.2, fase(f_adem, 0.0, 0.3)), lerp(-0.1, 2.0, fase(f_adem, 0.0, 0.3))),
                 elleboog=(lerp(0.2, 2.3, fase(f_adem, 0, 0.3)), lerp(0.2, 2.3, fase(f_adem, 0, 0.3))),
                 hy=lerp(0, 120, k), heup=(lerp(0.04, 1.2, k), lerp(-0.04, 1.0, k)),
                 knie=(lerp(0.06, 2.6, k), lerp(0.06, 2.6, k)), romp=lerp(0, 0.45, k) + 0.04 * math.sin(u * 3),
                 hoofd=0.2, gezicht='hijg')
        if kruip > 0:
            p.update(arm=(1.6 + 0.3 * math.sin(u * 6), 1.2), elleboog=(0.1, 0.4), romp=1.0)
        schaduw(ctx, kx, GY, 120)
        return persoon(ctx, kx, GY, KS, p, kijk=1, kl=KYRAN)

    def s8(self, ctx, u, d):
        f = u / d
        ctx.save()
        camera(ctx, 580, 1100, lerp(1.0, 1.15, smooth(f)))
        plak(ctx, self.bg('oerzee', self._oerzee), 0, 0)
        machine(ctx, 860, GY + 10, 0.85, u)
        self._stikken(ctx, u, f, kruip=fase(f, 0.85, 1.0) * 0.3)
        ctx.restore()
        tunnel = smooth(f) * 0.75 * (0.85 + 0.15 * math.sin(u * 2 * PI * 1.4))
        g = cairo.RadialGradient(W / 2, H / 2, lerp(900, 250, tunnel), W / 2, H / 2, lerp(1300, 700, tunnel))
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0.05, 0, 0, 0.95 * tunnel + 0.3)
        ctx.set_source(g)
        ctx.paint()
        aankomst(ctx, u, 860, GY - 200)
        meter(ctx, lerp(15, 3, fase(f, 0.2, 0.95)), u, alarm=f > 0.6)
        vignet(ctx)

    # 9: laatste adem -> lava-aarde
    def _lava(self, c):
        lucht(c, ((0, '#120606'), (0.5, '#4a1208'), (1, '#8a2a0c')), 0, 1250)
        rng = np.random.default_rng(17)
        for _ in range(120):
            c.set_source_rgba(1, 0.9, 0.8, rng.uniform(0.2, 0.7))
            ellipse(c, rng.uniform(0, W), rng.uniform(0, 700), 1.6, 1.6)
            c.fill()
        g = cairo.RadialGradient(620, 700, 60, 620, 700, 400)
        g.add_color_stop_rgba(0, *hexc('#d9d2c8'))
        g.add_color_stop_rgba(1, *hexc('#8a8278'))
        c.set_source(g)
        ellipse(c, 620, 700, 340, 340)                              # reusachtige maan
        c.fill()
        for _ in range(25):
            c.set_source_rgba(0.4, 0.38, 0.35, 0.35)
            a, r = rng.uniform(0, 2 * PI), rng.uniform(0, 330)
            ellipse(c, 620 + math.cos(a) * r * 0.9, 700 + math.sin(a) * r * 0.9, rng.uniform(10, 45), rng.uniform(10, 45))
            c.fill()
        g = cairo.LinearGradient(0, 1150, 0, H)
        g.add_color_stop_rgba(0, *hexc('#ff7a1a'))
        g.add_color_stop_rgba(0.4, *hexc('#e8380c'))
        g.add_color_stop_rgba(1, *hexc('#8a1405'))
        c.set_source(g)
        c.rectangle(0, 1150, W, H)
        c.fill()
        for _ in range(26):                                        # korst
            x, y = rng.uniform(-50, W + 50), rng.uniform(1180, H)
            c.set_source_rgba(0.12, 0.06, 0.05, 0.85)
            pts = [(x + math.cos(a) * rng.uniform(40, 120), y + math.sin(a) * rng.uniform(15, 40))
                   for a in np.linspace(0, 2 * PI, 8, endpoint=False)]
            catmull(c, pts)
            c.fill()
        # rotseiland onder Kyran en machine
        c.set_source_rgba(*hexc('#1e120e'))
        catmull(c, [(240, 1440), (520, 1400), (980, 1420), (1060, 1520), (900, 1620), (300, 1620), (180, 1540)])
        c.fill()
        c.set_source_rgba(1, 0.45, 0.1, 0.8)
        c.set_line_width(4)
        for _ in range(8):
            x = rng.uniform(300, 950)
            c.move_to(x, 1450)
            c.line_to(x + rng.uniform(-40, 40), 1510)
            c.line_to(x + rng.uniform(-60, 60), 1590)
            c.stroke()

    def s9(self, ctx, u, d):
        ts, tv = self.e(9, 'slams', 0.25), self.e(9, 'four', 0.4)
        if u < tv:
            ctx.save()
            camera(ctx, 700, 1150, 1.2)
            plak(ctx, self.bg('oerzee', self._oerzee), 0, 0)
            machine(ctx, 860, GY + 10, 0.85, u, druk=1.0 if u > ts else 0.0)
            self._stikken(ctx, u, 1.0, kruip=0.3 + 0.7 * fase(u, 0, ts))
            ctx.restore()
            g = cairo.RadialGradient(W / 2, H / 2, 250, W / 2, H / 2, 700)
            g.add_color_stop_rgba(0, 0, 0, 0, 0)
            g.add_color_stop_rgba(1, 0.05, 0, 0, 0.95)
            ctx.set_source(g)
            ctx.paint()
            if u > ts:
                ctx.set_source_rgba(0.85, 0.98, 1, fase(u, ts, tv))
                ctx.paint()
            meter(ctx, 3, u, alarm=True)
            return
        v = u - tv
        schud = 0.35 + 0.2 * math.sin(u * 3)
        ctx.save()
        camera(ctx, 600, 1150, lerp(1.0, 1.1, smooth(v / max(d - tv, 0.1))), schud, u)
        plak(ctx, self.bg('lava', self._lava), 0, 0)
        for k in range(10):                                        # bubbels en spetters
            f = ((u * 0.5 + k * 0.13) % 1)
            x = (k * 137) % W
            ctx.set_source_rgba(1, 0.75, 0.2, 0.8 * (1 - f))
            ellipse(ctx, x, 1250 + (k * 53) % 600 - 40 * f, 18 * f + 4, 12 * f + 3)
            ctx.fill()
        for k in range(3):                                          # meteoren
            f = ((u * 0.35 + k * 0.33) % 1)
            x0, y0 = 1200 - k * 250, -100
            x, y = x0 - 900 * f, y0 + 1000 * f
            ctx.set_source_rgba(1, 0.8, 0.5, 0.8)
            ctx.set_line_width(6)
            ctx.move_to(x, y)
            ctx.line_to(x + 120, y - 130)
            ctx.stroke()
            gloed(ctx, x, y, 40, (1, 0.8, 0.5), 0.9)
        machine(ctx, 820, 1450, 0.8, u, druk=1.0 if u > d - 0.5 else 0.0)
        hop = abs(math.sin(u * 9))
        p = dict(STAAN, heup=(0.5 * hop, -0.5 * (1 - hop)), knie=(1.2 * hop, 1.2 * (1 - hop)),
                 arm=(2.2, 2.0), elleboog=(0.6, 0.5), gezicht='pijn', hoofd=-0.1)
        persoon(ctx, 460, 1450 - 25 * hop, KS, p, kijk=1, kl=dict(KYRAN, geen_wenkbrauw=v > 1.0))
        ctx.restore()
        ctx.set_source_rgba(1, 0.3, 0.05, 0.15 + 0.08 * math.sin(u * 7))
        ctx.paint()
        aankomst(ctx, v, 820, 1250)
        meter(ctx, lerp(3, 1, fase(v, 0, 1.5)), u, alarm=True)
        vertrek(ctx, u, d, W / 2, H * 0.45, u)
        vignet(ctx, 0.7)

    # 10: weer thuis, geen wenkbrauwen, selfie met dodo
    def s10(self, ctx, u, d):
        tb, te, ts = self.e(10, 'back', 0.25), self.e(10, 'eyebrows', 0.55), self.e(10, 'selfie', 0.8)
        zoom = fase(u, te - 0.4, te + 0.1)
        ctx.save()
        camera(ctx, lerp(560, 480, zoom), lerp(1080, 1000, zoom), lerp(1.0, 1.9, zoom))
        self.garage(ctx, u)
        machine(ctx, 790, GY, 1.0, u, gloei=0.4)
        p = dict(STAAN, gezicht='normaal', arm=(lerp(0.12, 1.9, fase(u, ts - 0.6, ts)), -0.1),
                 elleboog=(lerp(0.25, 0.8, fase(u, ts - 0.6, ts)), 0.2))
        info = persoon(ctx, 430, GY, KS, p, kijk=1, kl=dict(KYRAN, geen_wenkbrauw=True))
        hx, hy = info['hoofd']
        ctx.set_source_rgba(0.12, 0.09, 0.08, 0.4)                  # roetvegen op de wang
        for dx, dy, r in ((10, 24, 13), (32, 12, 8), (-6, 8, 7)):
            ellipse(ctx, hx + dx * KS, hy + dy * KS, r * KS, r * 0.7 * KS)
        ctx.fill()
        for k in range(4):                                          # rookpluimpjes uit het haar
            f = ((u * 0.5 + k / 4) % 1)
            ctx.set_source_rgba(0.4, 0.4, 0.4, 0.5 * (1 - f))
            ellipse(ctx, hx - 20 + k * 12 + 20 * math.sin(u * 2 + k), hy - 50 - 160 * f, 14 + 26 * f, 14 + 26 * f)
            ctx.fill()
        ctx.restore()
        if u > ts - 0.2:
            a = fase(u, ts - 0.2, ts + 0.2)
            ctx.set_source_rgba(0, 0, 0, 0.45 * a)
            ctx.paint()
            ctx.save()
            ctx.translate(W / 2, 960 + 200 * (1 - a))
            ctx.rotate(0.05)
            ctx.set_source_rgba(0.08, 0.08, 0.1, a)
            rrect(ctx, -330, -560, 660, 1120, 70)
            ctx.fill()
            ctx.restore()
            self._polaroid(ctx, W / 2 + 30, 900 + 200 * (1 - a), 0.5, 0.05, a)
        aankomst(ctx, u, 790, GY - 200)
        meter(ctx, lerp(1, 100, fase(u, tb, tb + 1.0)), u)
        vignet(ctx)

    # 11: de knop knippert weer...
    def s11(self, ctx, u, d):
        bx, by = knop_pos(790, GY, 1.0)
        ctx.save()
        camera(ctx, bx, by + 60, lerp(2.0, 2.8, smooth(u / d)))
        self.garage(ctx, u, lamp=0.6)
        machine(ctx, 790, GY, 1.0, u, gloei=1.0 + 0.8 * math.sin(u * 6))
        ctx.restore()
        if math.sin(u * 6) > 0:
            gloed(ctx, W / 2, H / 2 + 60, 500, (1, 0.1, 0.05), 0.25)
        vignet(ctx, 0.7)


# ------------------------------------------------------------------ timing, woorden en script
def norm(w):
    return re.sub(r'[^a-z0-9]', '', w.lower())


def voorbereiden():
    sj = json.loads((MAP / 'sjabloon.json').read_text(encoding='utf-8'))
    sleutel = hashlib.md5(json.dumps(sj, sort_keys=True).encode()).hexdigest()
    cache = MAP / '.tijden.json'
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get('sleutel') == sleutel:
            return sj, c['duren'], c['ev']
    import tempfile
    import soundfile as sf
    import shorts
    from bouw import stem_en_tijden
    audio, sr, tijden, totaal = stem_en_tijden(sj)
    grenzen = []
    for i in range(len(tijden)):
        a = 0 if i == 0 else tijden[i][0] - 0.12
        b = tijden[i + 1][0] - 0.12 if i + 1 < len(tijden) else totaal
        grenzen.append((a, b))
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'stem.wav'
        sf.write(wav, audio, sr)
        woorden = shorts.transcribeer(wav, 'en')
    ev = {}
    for i, (a, b) in enumerate(grenzen, 1):
        d = {}
        for w in woorden:
            if a <= w['start'] < b:
                n = norm(w['w'])
                if n and n not in d:
                    d[n] = round(w['start'] - a, 3)
                for deel in ('rex', 'dragonflies', 'eyebrows', 'selfie', 'mammoth', 'asteroid', 'lightning'):
                    if deel in n and deel not in d:
                        d[deel] = round(w['start'] - a, 3)
        ev[str(i)] = d
    duren = [b - a for a, b in grenzen]
    cache.write_text(json.dumps({'sleutel': sleutel, 'duren': duren, 'ev': ev}))
    return sj, duren, ev


def schrijf_script(sj, duren, ev):
    sc = json.loads(json.dumps(sj))
    for i, shot in enumerate(sc['shots'], 1):
        uit = []
        for s in shot.get('sfx', []):
            if '@' in s:
                naam, o = s.split('@')
                try:
                    float(o)
                except ValueError:
                    t = ev.get(str(i), {}).get(norm(o))
                    if t is None:
                        print(f'  let op: woord "{o}" niet gevonden in shot {i}')
                        t = duren[i - 1] * 0.5
                    o = f'{t:.2f}'
                s = f'{naam}@{o}'
            uit.append(s)
        shot['sfx'] = uit
    (MAP / 'script.json').write_text(json.dumps(sc, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


_shots = None


def _init(duren, ev):
    global _shots
    _shots = Shots(duren, ev)


def _render(arg):
    nr, i = arg
    return bytes(_shots.frame(nr, i / FPS).get_data())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    sj, duren, ev = voorbereiden()
    schrijf_script(sj, duren, ev)
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren))
    if a.stills:
        from PIL import Image
        sh = Shots(duren, ev)
        uit = Path('/tmp/claude-0/s/283160760803/tm')
        uit.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.15, 0.45, 0.7, 0.9):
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


if __name__ == '__main__':
    main()
