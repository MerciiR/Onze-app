#!/usr/bin/env python3
"""Profielfoto-opties met Kyran in de verhaalboekstijl (1080x1080, veilig voor ronde uitsnede)."""
import math
import sys
from pathlib import Path

import cairo

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402

N = 1080
UIT = Path(__file__).parent / 'uit' / 'profiel'


def nieuw():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, N, N)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    return s, c


def afwerk(c):
    c.save()
    c.set_operator(cairo.OPERATOR_SOFT_LIGHT)
    c.set_source_rgba(0.95, 0.78, 0.5, 0.18)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVERLAY)
    c.scale(2, 2)
    c.set_source_surface(A.korrel(), 0, 0)
    c.paint_with_alpha(0.12)
    c.restore()


def optie1():  # draaikolk
    s, c = nieuw()
    c.set_source_rgba(*A.hexc('#3b2a4a'))
    c.paint()
    A.portaal(c, 540, 540, 1.3, 760)
    A.pop(c, 540, 1500, 1.45, A.KYRAN, dict(mond='grijns', ogen=(0.3, -0.3), wenk=0.6,
                                           armen=((0.3, 0.3), (0.3, 0.3))), 0)
    afwerk(c)
    return s


def optie2():  # de knop
    s, c = nieuw()
    c.set_source_rgba(*A.hexc('#7a5536'))
    c.paint()
    for k in range(0, N, 120):
        A.rr(c, k, -20, 120, N + 40, 4)
        A.om(c, A.hexc('#8d6442') if (k // 120) % 2 else A.hexc('#82603f'), 5)
    A.machine2d(c, 690, 1060, 1.05, 0.4, 1.0, 0)
    c.save()
    c.translate(690, 420)
    c.rotate(-0.05)
    A.rr(c, -200, -52, 400, 104, 14)
    A.om(c, A.hexc('#f3d34a'), 6)
    A.tekst(c, "DON'T TOUCH", 0, 2, 50, A.OM)
    c.restore()
    A.pop(c, 330, 1250, 1.05, A.KYRAN, dict(mond='grijns', ogen=(1, -0.4), wenk=0.7,
                                           armen=((0.1, 0.2), (1.75, -0.4)), zweet=0.3), 0)
    afwerk(c)
    return s


def optie3():  # op de aarde
    s, c = nieuw()
    A.ruimte(c, 0.7, 12)
    A.aarde_bol(c, 540, 1220, 570, 20, 25)
    A.pop(c, 540, 665, 0.62, A.KYRAN, dict(mond='grijns', ogen=(0.4, -0.4), wenk=0.5,
                                          armen=((2.6, 0.1), (2.6, 0.1))), 0)
    afwerk(c)
    return s


def optie4():  # held met stok
    s, c = nieuw()
    A.stralen(c, 540, 520, 0.6, 18, '#f3c56a', '#e3923e')
    h = A.pop(c, 540, 1320, 1.2, A.KYRAN, dict(mond='grijns', ogen=(0, -0.2), wenk=0.6, krans=1.0,
                                              armen=((0.4, 0.3), (2.7, 0.15))), 0)
    hx, hy = min(h, key=lambda q: q[1])
    A.stok(c, hx - 20, hy + 90, 420, 0.1, 22)
    afwerk(c)
    return s


def main():
    A.zorg_voor_font()
    UIT.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate((optie1, optie2, optie3, optie4), 1):
        f().write_to_png(str(UIT / f'kyran_pf_{i}.png'))
    print('klaar', UIT)


if __name__ == '__main__':
    main()
