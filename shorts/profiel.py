#!/usr/bin/env python3
"""Profielfoto: cartoon king cobra met open kap in een stopwatch-ring (stijl van de cobra-Short)."""
import math
import sys
from pathlib import Path

import cairo

sys.path.insert(0, str(Path(__file__).parent))
from cobra import BUIK, COBRA, COBRA_D, ellipse, hexc, kroon  # noqa: E402

N = 1024
PI = math.pi


def teken(pad):
    import numpy as np
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    m = N / 2
    # achtergrond: jungle-groen met lichtbundel
    g = cairo.RadialGradient(m, m * 0.7, 50, m, m, N * 0.75)
    g.add_color_stop_rgba(0, *hexc('#bfe6a0'))
    g.add_color_stop_rgba(0.5, *hexc('#4f9a5c'))
    g.add_color_stop_rgba(1, *hexc('#1d4a2e'))
    c.set_source(g)
    c.paint()
    rng = np.random.default_rng(4)
    for _ in range(30):
        a = rng.uniform(0, 2 * PI)
        r = rng.uniform(N * 0.42, N * 0.62)
        kroon(c, m + math.cos(a) * r, m + math.sin(a) * r, rng.uniform(60, 120), hexc('#2f6b3a'), hexc('#7fbf6a'), rng, 6)

    # stopwatch-ring
    R = N * 0.39
    c.set_source_rgba(*hexc('#f4ecd2'))
    c.set_line_width(34)
    c.arc(m, m + 20, R, 0, 2 * PI)
    c.stroke()
    c.set_source_rgba(*hexc('#3a2a17'))
    for k in range(60):
        a = k / 60 * 2 * PI
        L = 22 if k % 5 == 0 else 10
        c.set_line_width(6 if k % 5 == 0 else 3)
        c.move_to(m + math.cos(a) * (R - 8), m + 20 + math.sin(a) * (R - 8))
        c.line_to(m + math.cos(a) * (R - 8 - L), m + 20 + math.sin(a) * (R - 8 - L))
        c.stroke()
    # knop bovenop
    c.set_source_rgba(*hexc('#f4ecd2'))
    c.rectangle(m - 40, m + 20 - R - 75, 80, 50)
    c.fill()
    c.rectangle(m - 14, m + 20 - R - 30, 28, 20)
    c.fill()
    # rode wijzer (net voorbij "15 minuten")
    a = -PI / 2 + 2 * PI * 0.27
    c.set_source_rgba(*hexc('#d23a32'))
    c.set_line_width(10)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(m, m + 20)
    c.line_to(m + math.cos(a) * (R - 50), m + 20 + math.sin(a) * (R - 50))
    c.stroke()

    # lijf (komt van onderen omhoog, S-vorm)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for w, kl in ((150, COBRA_D), (136, COBRA)):
        c.move_to(m + 120, N + 40)
        c.curve_to(m + 220, N * 0.86, m - 170, N * 0.8, m, N * 0.58)
        c.set_source_rgba(*kl)
        c.set_line_width(w)
        c.stroke()
    c.move_to(m + 120, N + 40)
    c.curve_to(m + 220, N * 0.86, m - 170, N * 0.8, m, N * 0.58)
    c.set_source_rgba(*BUIK[:3], 0.9)
    c.set_line_width(56)
    c.stroke()
    for k in range(6):
        y = N * 0.84 + k * 26
        c.set_source_rgba(*hexc('#a99a5e', 0.8))
        c.set_line_width(4)
        c.move_to(m + 40 - 60, y - 280 + k * 6)
        c.line_to(m + 40 + 60, y - 280 + k * 6)
    # kap
    kx, ky = m, N * 0.47
    for sc_, kl in ((1.0, COBRA_D), (0.95, COBRA)):
        c.save()
        c.translate(kx, ky)
        c.scale(sc_, sc_)
        c.move_to(0, -175)
        c.curve_to(170, -185, 290, -90, 285, 20)
        c.curve_to(280, 120, 150, 190, 70, 270)
        c.line_to(-70, 270)
        c.curve_to(-150, 190, -280, 120, -285, 20)
        c.curve_to(-290, -90, -170, -185, 0, -175)
        c.close_path()
        c.set_source_rgba(*kl)
        c.fill()
        c.restore()
    # lichte binnenkant met kaptekening
    c.save()
    c.translate(kx, ky + 40)
    c.move_to(0, -120)
    c.curve_to(95, -115, 150, -20, 130, 80)
    c.curve_to(110, 170, 50, 200, 0, 205)
    c.curve_to(-50, 200, -110, 170, -130, 80)
    c.curve_to(-150, -20, -95, -115, 0, -120)
    c.close_path()
    c.set_source_rgba(*BUIK)
    c.fill()
    c.set_source_rgba(*hexc('#a99a5e'))
    c.set_line_width(5)
    for k in range(5):
        y = -40 + k * 45
        c.move_to(-110 + k * 8, y)
        c.curve_to(-40, y + 15, 40, y + 15, 110 - k * 8, y)
        c.stroke()
    c.restore()
    # kop
    hx, hy = m, N * 0.33
    c.set_source_rgba(*COBRA_D)
    ellipse(c, hx, hy + 4, 128, 108)
    c.fill()
    g = cairo.RadialGradient(hx - 40, hy - 50, 10, hx, hy, 150)
    g.add_color_stop_rgba(0, *hexc('#7d7a3e'))
    g.add_color_stop_rgba(1, *COBRA)
    c.set_source(g)
    ellipse(c, hx, hy, 122, 102)
    c.fill()
    # snuit
    c.set_source_rgba(*hexc('#6e6b35'))
    ellipse(c, hx, hy + 55, 78, 42)
    c.fill()
    c.set_source_rgba(*COBRA_D)
    ellipse(c, hx - 22, hy + 45, 7, 5)
    ellipse(c, hx + 22, hy + 45, 7, 5)
    c.fill()
    # ogen (groot, cartoon, één wenkbrauw omhoog)
    for zij, wb in ((-1, 0), (1, 1)):
        ex, ey = hx + zij * 52, hy - 22
        c.set_source_rgba(1, 1, 1, 1)
        ellipse(c, ex, ey, 34, 38)
        c.fill()
        c.set_source_rgba(*hexc('#f0b829'))
        ellipse(c, ex + 4, ey + 4, 22, 25)
        c.fill()
        c.set_source_rgba(0.05, 0.05, 0.05, 1)
        ellipse(c, ex + 5, ey + 5, 9, 20)
        c.fill()
        c.set_source_rgba(1, 1, 1, 1)
        ellipse(c, ex - 6, ey - 10, 7, 7)
        c.fill()
        c.set_source_rgba(*hexc('#2a2812'))
        c.set_line_width(13)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        if wb:
            c.move_to(ex - 30, ey - 52)
            c.curve_to(ex - 10, ey - 72, ex + 15, ey - 72, ex + 32, ey - 60)
        else:
            c.move_to(ex - 30, ey - 44)
            c.line_to(ex + 30, ey - 40)
        c.stroke()
    # grijns
    c.set_source_rgba(*hexc('#2a2812'))
    c.set_line_width(9)
    c.move_to(hx - 55, hy + 72)
    c.curve_to(hx - 20, hy + 98, hx + 30, hy + 96, hx + 62, hy + 64)
    c.stroke()
    # tong
    c.set_source_rgba(*hexc('#d0203a'))
    c.set_line_width(11)
    c.move_to(hx + 10, hy + 92)
    c.line_to(hx + 18, hy + 160)
    c.line_to(hx - 2, hy + 192)
    c.move_to(hx + 18, hy + 160)
    c.line_to(hx + 42, hy + 188)
    c.stroke()
    s.write_to_png(pad)


if __name__ == '__main__':
    uit = sys.argv[1] if len(sys.argv) > 1 else 'profiel.png'
    teken(uit)
    print(uit)
