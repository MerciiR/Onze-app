#!/usr/bin/env python3
"""De loopband-video met Jay, maar in de verhaalboekstijl (zoals de Eratosthenes-video).
Hergebruikt alle shots uit loopband.py en vervangt het stripboek-gereedschap door verhaalboek-versies.

  python3 shorts/loopband_boek.py --stills
  python3 shorts/loopband_boek.py
"""
import math
import sys
from pathlib import Path

import cairo

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
import loopband as L  # noqa: E402

BRUIN = A.hexc('#4a3324')
A.OM = BRUIN
A.LW = 7.0
A.om.__defaults__ = (7.0,)
L.OM = L.ZW = BRUIN
L.FONT = 'Cinzel'
L.MAP = Path(__file__).parent / 'loopband_boek'
L.STILLS = Path('/tmp/claude-0/s/283160760803/lbb')
L.JAY = dict(A.JAY)
PAPIER = A.hexc('#efe2c0')


def demp(kl, f=0.45):
    """Felle stripkleur → warme, gedempte verhaalboekkleur."""
    k = A.hexc(kl)
    g = 0.3 * k[0] + 0.59 * k[1] + 0.11 * k[2]
    k = [A.mix(v, g, 0.35) for v in k[:3]]
    return tuple(A.mix(v, p, f) for v, p in zip(k, PAPIER[:3])) + (1.0,)


_BG = {}


def raster(c, kl, stip, ruimte=26):
    key = kl
    if key not in _BG:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, L.W, L.H)
        cc = cairo.Context(s)
        k = demp(kl)
        g = cairo.RadialGradient(540, 700, 100, 540, 960, 1400)
        g.add_color_stop_rgba(0, *[min(1, v * 1.08) for v in k[:3]], 1)
        g.add_color_stop_rgba(1, *[v * 0.82 for v in k[:3]], 1)
        cc.set_source(g)
        cc.paint()
        _BG[key] = s
    c.set_source_surface(_BG[key], 0, 0)
    c.paint()


def kader(c, s, t, x=70, y=100, size=60, maxw=820, kl='#ffe26a', hoek=-0.02):
    if t < 0 or not s:
        return
    ty = 330 if y < 500 else y + 40
    A.titel(c, s.upper(), t, y=ty, size=78 if len(s) < 34 else 68)


def klank(c, s, x, y, t, size=130, kl='#ffd23f', kl2='#e8322b', hoek=-0.12):
    if t < 0 or t > 1.8:
        return
    if y < 560:
        y += 170
    A.label(c, s, x, y, t, max(52, size * 0.62), A.KL['zon'] if kl not in ('#ffffff',) else A.KL['papier'], hoek * 0.6)


def actielijnen(c, x, y, u, kl=(1, 1, 1, 0.55), n=30, r0=420):
    g = cairo.RadialGradient(x, y, 0, x, y, 900)
    g.add_color_stop_rgba(0, 1, 0.96, 0.82, 0.35)
    g.add_color_stop_rgba(1, 1, 0.96, 0.82, 0)
    c.set_source(g)
    c.paint()


def snelheidslijnen(c, u, kl=(1, 1, 1, 0.6), richting=1):
    for k in range(10):
        y = 380 + k * 140
        x = (k * 377 - u * 1800) % (L.W + 600) - 300
        c.move_to(x, y)
        c.line_to(x + 260, y)
    c.set_source_rgba(1, 0.97, 0.88, 0.55)
    c.set_line_width(6)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()


_CEL = {}


def cel_binnen(c, tint='#9a8f84', stip='#867b70'):
    if tint not in _CEL:
        import numpy as np
        sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, L.W, L.H)
        cc = cairo.Context(sf)
        k = demp(tint, 0.3)
        cc.set_source_rgba(*k)
        cc.paint()
        rng = np.random.default_rng(2)
        for r in range(0, L.H, 90):
            off = 0 if (r // 90) % 2 else 80
            for x in range(-off, L.W, 160):
                A.rr(cc, x + 4, r + 4, 152, 82, 10)
                f = rng.uniform(0.9, 1.05)
                cc.set_source_rgba(*[min(1, v * f) for v in k[:3]], 1)
                cc.fill_preserve()
                cc.set_source_rgba(*BRUIN[:3], 0.35)
                cc.set_line_width(4)
                cc.stroke()
        A.rr(cc, 760, 620, 220, 240, 16)
        A.om(cc, A.hexc('#dfeef0'))
        for j in range(4):
            A.lijn(cc, (788 + j * 55, 620), (788 + j * 55, 860), 12, BRUIN)
        cc.move_to(760, 860)
        cc.line_to(980, 860)
        cc.line_to(640, 1700)
        cc.line_to(240, 1700)
        cc.close_path()
        cc.set_source_rgba(1, 0.97, 0.85, 0.14)
        cc.fill()
        cc.rectangle(-20, 1560, L.W + 40, L.H)
        A.om(cc, A.hexc('#6a5a4a'))
        _CEL[tint] = sf
    c.set_source_surface(_CEL[tint], 0, 0)
    c.paint()


L.cel_binnen = cel_binnen


def paneel(c):
    A.afwerking(c, 0.22, 0.5)


L.raster = raster
L.kader = kader
L.klank = klank
L.actielijnen = actielijnen
L.snelheidslijnen = snelheidslijnen
L.paneel = paneel


def _hook_titel(orig):
    """Shot 1: titelregels in verhaalboekstijl i.p.v. het gele kader."""
    def s1(self, c, u, d):
        orig(self, c, u, d)
    return s1


if __name__ == '__main__':
    L.main()
