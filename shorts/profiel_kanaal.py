#!/usr/bin/env python3
"""Profielfoto-opties voor het kanaal als geheel: overleven, 'would you…?', dieren, ruimte en geschiedenis."""
import math
import sys
from pathlib import Path

import cairo

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402

N = 1080
M = N / 2
PI = math.pi
UIT = Path(__file__).parent / 'uit' / 'profiel'
OM = A.OM
hexc = A.hexc


def nieuw():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    return s, c


def afwerk(c, warm=0.15):
    c.save()
    c.set_operator(cairo.OPERATOR_SOFT_LIGHT)
    c.set_source_rgba(0.95, 0.78, 0.5, warm)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVERLAY)
    c.scale(2, 2)
    c.set_source_surface(A.korrel(), 0, 0)
    c.paint_with_alpha(0.12)
    c.restore()


def radiaal(c, a, b):
    g = cairo.RadialGradient(M, M * 0.8, 40, M, M, N * 0.75)
    g.add_color_stop_rgba(0, *hexc(a))
    g.add_color_stop_rgba(1, *hexc(b))
    c.set_source(g)
    c.paint()


def vraagteken(c, x, y, size, kl='#e9493a'):
    c.select_font_face('Cinzel', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    e = c.text_extents('?')
    x0, y0 = x - e.width / 2 - e.x_bearing, y - e.height / 2 - e.y_bearing
    c.move_to(x0 + 10, y0 + 14)
    c.text_path('?')
    c.set_source_rgba(0.15, 0.08, 0.04, 0.4)
    c.fill()
    c.move_to(x0, y0)
    c.text_path('?')
    c.set_source_rgba(*OM)
    c.set_line_width(size * 0.07)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke_preserve()
    c.set_source_rgba(*hexc(kl))
    c.fill()


def stopwatch(c, x, y, R, rood=0.3):
    A.rr(c, x - 55, y - R - 120, 110, 70, 16)
    A.om(c, hexc('#d6a945'), 9)
    A.rr(c, x - 30, y - R - 60, 60, 70, 10)
    A.om(c, hexc('#b8862f'), 9)
    for side in (-1, 1):
        c.save()
        c.translate(x + side * R * 0.78, y - R * 0.78)
        c.rotate(side * PI / 4)
        A.rr(c, -30, -26, 60, 52, 10)
        A.om(c, hexc('#b8862f'), 8)
        c.restore()
    A.ell(c, x, y, R, R)
    A.om(c, hexc('#d6a945'), 12)
    A.ell(c, x, y, R * 0.86, R * 0.86)
    A.om(c, hexc('#f4ecd6'), 9)
    if rood:
        c.move_to(x, y)
        c.arc(x, y, R * 0.86, -PI / 2, -PI / 2 + 2 * PI * rood)
        c.close_path()
        c.set_source_rgba(*hexc('#e9493a')[:3], 0.3)
        c.fill()
    for k in range(60):
        a = 2 * PI * k / 60
        r1 = R * (0.72 if k % 5 == 0 else 0.78)
        A.lijn(c, (x + math.cos(a) * r1, y + math.sin(a) * r1),
               (x + math.cos(a) * R * 0.82, y + math.sin(a) * R * 0.82), 8 if k % 5 == 0 else 4, OM)


# ------------------------------------------------------------------ iconen
def slang(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    A.buis(c, [(-120, 120), (-40, 80), (60, 120), (110, 60), (40, 10), (0, -40)], 46, hexc('#6f8a4a'))
    c.move_to(0, -20)
    c.curve_to(-150, -20, -130, -190, 0, -210)
    c.curve_to(130, -190, 150, -20, 0, -20)
    c.close_path()
    A.om(c, hexc('#5f7a3e'), 7)
    c.move_to(0, -40)
    c.curve_to(-60, -50, -50, -150, 0, -160)
    c.curve_to(50, -150, 60, -50, 0, -40)
    c.close_path()
    A.om(c, hexc('#e8d9a0'), 5)
    A.ell(c, 0, -200, 52, 40)
    A.om(c, hexc('#7f9a52'), 7)
    for side in (-1, 1):
        A.ell(c, side * 24, -206, 10, 12)
        A.om(c, hexc('#f3d34a'), 4)
        A.ell(c, side * 24, -206, 3, 8)
        c.set_source_rgba(*OM)
        c.fill()
    A.lijn(c, (0, -165), (0, -140), 5, hexc('#c0473a'))
    A.lijn(c, (0, -140), (-10, -128), 5, hexc('#c0473a'))
    A.lijn(c, (0, -140), (10, -128), 5, hexc('#c0473a'))
    c.restore()


def zwart_gat(c, x, y, s, t=0.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    for k in range(8):
        c.save()
        c.scale(1, 0.38)
        c.arc(0, 0, 200 - k * 14, 0, 2 * PI)
        c.restore()
        c.set_source_rgba(1, 0.55 + k * 0.05, 0.2 + k * 0.05, 0.25)
        c.set_line_width(22)
        c.stroke()
    A.ell(c, 0, 0, 110, 110)
    c.set_source_rgba(1, 0.75, 0.35, 0.9)
    c.set_line_width(16)
    c.stroke()
    A.ell(c, 0, 0, 100, 100)
    A.om(c, hexc('#0b0710'), 6)
    c.save()
    c.rectangle(-260, 0, 520, 200)
    c.clip()
    c.save()
    c.scale(1, 0.38)
    c.arc(0, 0, 190, 0, 2 * PI)
    c.restore()
    c.set_source_rgba(1, 0.7, 0.3, 1)
    c.set_line_width(26)
    c.stroke()
    c.restore()
    c.restore()


def helm(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.move_to(-20, -150)
    c.curve_to(-60, -260, 160, -260, 150, -120)
    c.curve_to(120, -170, 40, -190, 20, -150)
    c.close_path()
    A.om(c, hexc('#c0473a'), 7)
    c.move_to(-120, 140)
    c.line_to(-120, -20)
    c.curve_to(-120, -170, 120, -170, 120, -20)
    c.line_to(120, 140)
    c.line_to(50, 140)
    c.line_to(50, 40)
    c.line_to(20, 0)
    c.line_to(-20, 0)
    c.line_to(-50, 40)
    c.line_to(-50, 140)
    c.close_path()
    A.om(c, hexc('#d6a945'), 8)
    A.lijn(c, (-100, -40), (100, -40), 6, hexc('#b8862f'))
    c.restore()


def snavelmasker(c, x, y, s):
    """Pestdokter (Zwarte Dood)."""
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    A.ell(c, 0, -150, 170, 34)
    A.om(c, hexc('#3a2a24'), 7)
    A.rr(c, -95, -290, 190, 150, 20)
    A.om(c, hexc('#3a2a24'), 7)
    A.ell(c, -10, -10, 110, 120)
    A.om(c, hexc('#e6d7b4'), 7)
    c.move_to(40, -40)
    c.curve_to(180, -10, 230, 80, 240, 120)
    c.curve_to(170, 90, 90, 70, 30, 50)
    c.close_path()
    A.om(c, hexc('#d9c79c'), 7)
    for ex in (-50, 30):
        A.ell(c, ex, -40, 30, 30)
        A.om(c, hexc('#2a2020'), 8)
        A.ell(c, ex - 8, -48, 8, 8)
        c.set_source_rgba(1, 1, 1, 0.7)
        c.fill()
    c.restore()


# ------------------------------------------------------------------ opties
def optie_a():
    """Overlevings-stopwatch met groot vraagteken."""
    s, c = nieuw()
    radiaal(c, '#f6d08a', '#c8642f')
    stopwatch(c, M, M + 60, 380, 0.3)
    vraagteken(c, M, M + 70, 460)
    afwerk(c)
    return s


def optie_b():
    """Vier werelden van het kanaal: dieren, ruimte, oudheid, Zwarte Dood."""
    s, c = nieuw()
    kleuren = ('#8fbf7a', '#2c2440', '#e9b25c', '#b9a68a')
    for i, kl in enumerate(kleuren):
        c.move_to(M, M)
        c.arc(M, M, N, -PI / 2 + i * PI / 2, i * PI / 2)
        c.close_path()
        c.set_source_rgba(*hexc(kl))
        c.fill()
    A.ruimte  # noqa: B018
    slang(c, M + 230, M - 150, 0.95)
    zwart_gat(c, M + 230, M + 230, 0.82)
    helm(c, M - 230, M + 230, 0.95)
    snavelmasker(c, M - 250, M - 180, 0.95)
    for a in (0, PI / 2):
        A.lijn(c, (M + math.cos(a) * -N, M + math.sin(a) * -N), (M + math.cos(a) * N, M + math.sin(a) * N), 14, OM)
    A.ell(c, M, M, 150, 150)
    A.om(c, hexc('#f4ecd6'), 12)
    vraagteken(c, M, M + 6, 230)
    afwerk(c)
    return s


def optie_c():
    """Kyran als mascotte, met vraagteken-wolkje en stopwatch."""
    s, c = nieuw()
    A.stralen(c, M, 380, 0.5, 18, '#f3c56a', '#e3923e')
    stopwatch(c, 760, 420, 150, 0.6)
    A.pop(c, 430, 1500, 1.35, A.KYRAN, dict(mond='grijns', ogen=(0.8, -0.6), wenk=0.7,
                                           armen=((0.2, 0.2), (2.4, -1.5))), 0)
    afwerk(c)
    return s


def optie_d():
    """Zandloper met de aarde: hoe lang zou jij het volhouden?"""
    s, c = nieuw()
    A.ruimte(c, 0.3, 21)
    x, y = M, M
    for side in (-1, 1):
        A.rr(c, x - 260, y + side * 420 - 30, 520, 60, 20)
        A.om(c, hexc('#9a6c45'), 9)
    for side in (-1, 1):
        A.lijn(c, (x + side * 230, y - 400), (x + side * 230, y + 400), 22, hexc('#7a5233'))
    glas = lambda: (c.move_to(x - 190, y - 390), c.curve_to(x - 190, y - 120, x - 20, y - 60, x - 20, y),  # noqa: E731
                    c.curve_to(x - 20, y + 60, x - 190, y + 120, x - 190, y + 390), c.line_to(x + 190, y + 390),
                    c.curve_to(x + 190, y + 120, x + 20, y + 60, x + 20, y), c.curve_to(x + 20, y - 60, x + 190, y - 120,
                                                                                    x + 190, y - 390), c.close_path())
    glas()
    c.set_source_rgba(0.85, 0.95, 1, 0.25)
    c.fill()
    c.save()
    glas()
    c.clip()
    A.aarde_bol(c, x, y - 215, 140, 20, 20, 0.4)
    c.move_to(x - 200, y + 390)
    c.curve_to(x - 120, y + 230, x + 120, y + 230, x + 200, y + 390)
    c.close_path()
    c.set_source_rgba(*hexc('#e2c78e'))
    c.fill()
    A.lijn(c, (x, y - 70), (x, y + 300), 10, hexc('#e2c78e'))
    c.restore()
    glas()
    c.set_source_rgba(*OM)
    c.set_line_width(10)
    c.stroke()
    c.set_source_rgba(1, 1, 1, 0.5)
    c.set_line_width(10)
    c.move_to(x - 150, y - 340)
    c.curve_to(x - 150, y - 200, x - 90, y - 130, x - 60, y - 100)
    c.stroke()
    afwerk(c)
    return s


def main():
    A.zorg_voor_font()
    UIT.mkdir(parents=True, exist_ok=True)
    for k, f in (('a', optie_a), ('b', optie_b), ('c', optie_c), ('d', optie_d)):
        f().write_to_png(str(UIT / f'kanaal_pf_{k}.png'))
    print('klaar', UIT)


if __name__ == '__main__':
    main()
