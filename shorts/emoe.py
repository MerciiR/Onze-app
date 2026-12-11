#!/usr/bin/env python3
"""
"The Great Emu War" — West-Australië, 1932. Het leger tegen ~20.000 emoes (en de emoes wonnen).
Verhaalboekstijl + rustige kaartanimaties (gebied, emoe-tekens, tellers).

  python3 shorts/emoe.py --stills
  python3 shorts/emoe.py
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
MAP = Path(__file__).parent / 'emoe'
STILLS = Path('/tmp/claude-0/s/283160760803/em')

K = O.Kaart('australie', -27)
WA = [tuple(p) for p in max(K.extra['wa'], key=len)]
AUS_RING = K.ring_bij(134, -25)
TARWE_P = [(114.9, -28.4), (117.5, -27.9), (119.6, -29.3), (120.3, -31.4), (119.9, -33.4), (118.5, -34.3),
           (116.6, -33.9), (115.5, -31.6)]
TARWE = hexc('#e3b84a')
LEGER = hexc('#2f4c86')
EMOE_KL = hexc('#6b5644')
KAKI = hexc('#9a8a5a')
SOLDAAT = dict(soort='kyran', huid=hexc('#e6b48e'), shirt=KAKI, broek=hexc('#7d6f45'), schoen=hexc('#4a3424'))
BOER = dict(soort='kyran', huid=hexc('#e3ad86'), shirt=hexc('#5f7fa8'), broek=hexc('#6b5a3e'), schoen=hexc('#4a3424'))
Z_AUS = (134.0, -27.5, 27)
Z_WA = (118.5, -30.6, 95)
Z_TARWE = (118.6, -31.0, 190)


# ------------------------------------------------------------------ figuren
def emoe(c, x, y, s, u, kijk=1, ren=0.0, pik=0.0, oog=(0.0, 0.0), knip=False, helm=False, nek=0.0):
    """Grote verhaalboek-emoe. y = voeten. ren: 0 = staan, >0 = loopsnelheid; pik: 0..1 kop omlaag."""
    c.save()
    c.translate(x, y)
    c.scale(s * kijk, s)
    f = u * 9 * ren
    bob = -abs(math.sin(f)) * 22 * min(ren, 1)
    # poten
    for side, fase in ((-1, 0), (1, PI)):
        a = math.sin(f + fase) * 0.6 * min(ren, 1)
        hx, hy = side * 30, -330 + bob
        kx, ky = hx + math.sin(a + 0.25) * 170, hy + 170
        vx, vy = kx + math.sin(a - 0.35) * 170, ky + 160
        A.buis(c, [(hx, hy), (kx, ky), (vx, min(vy, -4))], 22, hexc('#8a8478'))
        for t in (-0.5, 0, 0.5):
            lijn(c, (vx, min(vy, -4)), (vx + 50 * math.cos(t), min(vy, -4) + 10 * math.sin(t) + 6), 10, A.OM)
    # lijf (ruige veren)
    c.save()
    c.translate(0, bob)
    c.move_to(-230, -470)
    c.curve_to(-150, -610, 120, -620, 190, -500)
    c.curve_to(230, -430, 200, -360, 150, -330)
    n = 11
    for k in range(n + 1):
        xx = 150 - k * 400 / n
        yy = -300 + 28 * math.sin(k * 1.7) + (k % 2) * 30
        c.line_to(xx, yy)
    c.curve_to(-280, -360, -290, -420, -230, -470)
    c.close_path()
    om(c, EMOE_KL)
    c.set_source_rgba(*A.OM[:3], 0.35)
    c.set_line_width(5)
    for k in range(9):
        xx = -200 + k * 45
        c.move_to(xx, -560 + (k % 3) * 20)
        c.curve_to(xx + 10, -500, xx - 10, -440, xx + 5, -380)
    c.stroke()
    # nek + kop
    kop_neer = pik
    nx, ny = 140, -540
    tx = mix(220, 330, kop_neer) + nek * 30
    ty = mix(-860, -330, kop_neer)
    for breed, kl in ((58, A.OM), (44, hexc('#7f8fa8'))):
        c.move_to(nx, ny)
        c.curve_to(nx + 70, ny - 120, tx - 40, mix(ty + 150, ty - 60, kop_neer), tx, ty)
        c.set_source_rgba(*kl)
        c.set_line_width(breed)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    c.save()
    c.translate(tx, ty)
    c.rotate(kop_neer * 1.2)
    ell(c, 0, 0, 62, 54)
    om(c, hexc('#5a4a3c'))
    ell(c, 18, 10, 44, 34)
    om(c, hexc('#8b9bb5'), 5)
    c.move_to(46, 2)
    c.curve_to(90, 0, 112, 14, 116, 24)
    c.curve_to(96, 30, 70, 30, 46, 24)
    c.close_path()
    om(c, hexc('#3d332b'), 5)
    if knip:
        lijn(c, (2, -10), (38, -10), 6, A.OM)
    else:
        ell(c, 20, -10, 20, 20)
        om(c, hexc('#f2c45a'), 4)
        ell(c, 22 + oog[0] * 6, -10 + oog[1] * 6, 9, 9)
        c.set_source_rgba(*A.OM)
        c.fill()
        ell(c, 18 + oog[0] * 6, -14 + oog[1] * 6, 3, 3)
        c.set_source_rgba(1, 1, 1, 1)
        c.fill()
    for k in range(4):                                               # kuifje
        lijn(c, (-30 + k * 12, -46), (-40 + k * 10, -76 - (k % 2) * 10), 6, A.OM)
    if helm:
        c.move_to(-70, -20)
        c.curve_to(-70, -110, 70, -110, 70, -20)
        c.close_path()
        om(c, hexc('#7d7a5a'))
        lijn(c, (-90, -20), (90, -20), 12, A.OM)
    c.restore()
    c.restore()
    c.restore()
    return (x + kijk * s * tx, y + s * (ty + bob))


def soldaat(c, x, y, s, p, u, st=SOLDAAT, snor=False):
    p = dict(p or {})
    kijk = p.get('kijk', 1)
    bob = p.get('bob', 0.0)
    h = A.pop(c, x, y, s, st, p, u)
    c.save()
    c.translate(x, y + s * (bob - 700))
    c.scale(s * kijk, s)
    if snor:
        c.move_to(-40, 34)
        c.curve_to(-20, 20, 20, 20, 40, 34)
        c.curve_to(20, 30, -20, 30, -40, 34)
        c.close_path()
        om(c, hexc('#5a3a22'), 4)
    if st is SOLDAAT or snor:                                         # slappe hoed met opgeslagen rand
        c.move_to(-150, -40)
        c.curve_to(-100, -70, 100, -70, 150, -40)
        c.curve_to(110, -20, -110, -20, -150, -40)
        c.close_path()
        om(c, KAKI)
        c.move_to(-88, -56)
        c.curve_to(-90, -150, 90, -150, 88, -56)
        c.close_path()
        om(c, KAKI)
        rr(c, -88, -78, 176, 22, 6)
        om(c, hexc('#5a4a2c'), 4)
        c.move_to(-150, -40)
        c.curve_to(-170, -110, -130, -150, -96, -120)
        c.line_to(-88, -60)
        c.close_path()
        om(c, KAKI, 5)
    else:                                                              # strohoed (boer)
        ell(c, 0, -46, 160, 34)
        om(c, hexc('#e8cf7a'))
        c.move_to(-86, -50)
        c.curve_to(-86, -150, 86, -150, 86, -50)
        c.close_path()
        om(c, hexc('#e8cf7a'))
        rr(c, -86, -76, 172, 20, 6)
        om(c, hexc('#a4462f'), 4)
    c.restore()
    return h


def lewis(c, x, y, s, u, vuur=0.0, kijk=1, hoek=0.0, kapot=False):
    """Lewis-mitrailleur op tweepoot. (x, y) = steunpunt op de grond. Loop naar rechts."""
    c.save()
    c.translate(x, y)
    c.scale(s * kijk, s)
    for side in (-1, 1):
        lijn(c, (150, -110), (150 + side * 50, 0), 12, A.OM)
    c.rotate(hoek)
    terug_ = -8 * vuur * (0.5 + 0.5 * math.sin(u * 60))
    c.translate(terug_, 0)
    rr(c, -260, -150, 170, 56, 16)                                   # kolf
    om(c, KL['hout'])
    rr(c, -110, -160, 120, 70, 10)
    om(c, hexc('#4b4b50'))
    rr(c, 0, -170, 300, 86, 30)                                     # koelmantel
    om(c, hexc('#5c5d63'))
    c.set_source_rgba(*A.OM[:3], 0.5)
    c.set_line_width(4)
    for k in range(7):
        c.move_to(20 + k * 40, -166)
        c.line_to(20 + k * 40, -88)
    c.stroke()
    rr(c, 300, -140, 70, 24, 8)
    om(c, hexc('#3b3b40'))
    ell(c, -30, -186, 92, 24)                                         # platte trommel
    om(c, hexc('#45464c'))
    ell(c, -30, -192, 30, 9)
    om(c, hexc('#2f2f33'), 3)
    if vuur > 0 and not kapot and math.sin(u * 60) > -0.2:
        c.move_to(372, -128)
        for k in range(9):
            a = -PI / 2 + k * PI / 8
            r = 90 if k % 2 == 0 else 40
            c.line_to(380 + math.cos(a + PI / 2) * r * 0.9 + 40, -128 + math.sin(a + PI / 2) * r * 0.6)
        c.close_path()
        om(c, hexc('#ffd36a'), 4)
    if kapot:
        for k in range(3):
            ph = (u * 1.2 + k * 0.33) % 1
            ell(c, 330 + ph * 60, -170 - ph * 220, 20 + ph * 40, 20 + ph * 40)
            c.set_source_rgba(0.55, 0.55, 0.55, 0.6 * (1 - ph))
            c.fill()
    c.restore()


def vrachtwagen(c, x, y, s, u, hobbel=0.0):
    c.save()
    c.translate(x, y + math.sin(u * 13) * 16 * hobbel)
    c.rotate(math.sin(u * 9) * 0.05 * hobbel)
    c.scale(s, s)
    for wx in (-230, 190):
        c.save()
        c.translate(wx, -70)
        c.rotate(u * 12)
        ell(c, 0, 0, 74, 74)
        om(c, hexc('#2f2f33'))
        ell(c, 0, 0, 34, 34)
        om(c, hexc('#a7a39a'), 5)
        lijn(c, (-30, 0), (30, 0), 6, A.OM)
        c.restore()
    rr(c, -360, -300, 400, 200, 10)                                   # laadbak
    om(c, hexc('#7d6a46'))
    for k in range(4):
        lijn(c, (-350, -270 + k * 45), (30, -270 + k * 45), 4, (*A.OM[:3], 0.4))
    c.move_to(40, -110)
    c.line_to(40, -400)
    c.line_to(200, -400)
    c.line_to(240, -260)
    c.line_to(360, -240)
    c.line_to(380, -110)
    c.close_path()
    om(c, hexc('#3f5a3a'))
    rr(c, 70, -370, 120, 100, 10)
    om(c, hexc('#cfe2e0'), 5)
    rr(c, 330, -200, 40, 30, 8)
    om(c, KL['zon'], 4)
    c.restore()


# ------------------------------------------------------------------ achtergronden
def _veld(c, droog=0.0):
    A.lucht(c, 1150, 'lucht1', 'lucht2')
    A.zon(c, 860, 360, 80)
    c.move_to(-50, 1150)
    c.curve_to(300, 1110, 700, 1140, W + 50, 1110)
    c.line_to(W + 50, H)
    c.line_to(-50, H)
    c.close_path()
    om(c, mix_kl('#e3b84a', '#c9a46a', droog))
    rng = np.random.default_rng(6)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(260):
        x = rng.uniform(-20, W + 20)
        y = rng.uniform(1160, H)
        h = 30 + (y - 1150) * 0.09
        c.set_source_rgba(*hexc('#b98a2c')[:3], 0.8)
        c.set_line_width(3 + (y - 1150) * 0.004)
        c.move_to(x, y)
        c.line_to(x + 4, y - h)
        c.stroke()
        ell(c, x + 4, y - h - 6, 4 + (y - 1150) * 0.006, 10 + (y - 1150) * 0.012)
        c.set_source_rgba(*hexc('#f0cf6a'))
        c.fill()


def _veld_tarwe(c):
    _veld(c, 0.0)


def _dam(c):
    A.lucht(c, 1100, 'lucht1', 'lucht2')
    c.rectangle(0, 1100, W, H)
    om(c, hexc('#cf9466'))
    ell(c, 560, 1420, 470, 150)
    om(c, hexc('#7aa9b0'))
    ell(c, 560, 1400, 380, 90)
    c.set_source_rgba(1, 1, 1, 0.25)
    c.fill()
    rng = np.random.default_rng(2)
    for _ in range(30):
        x, y = rng.uniform(0, W), rng.uniform(1120, H)
        ell(c, x, y, rng.uniform(10, 30), 6)
        c.set_source_rgba(*hexc('#9c6a45')[:3], 0.6)
        c.fill()
    for x in (90, 990):
        for k in range(3):
            lijn(c, (x + k * 20 - 20, 1120), (x + k * 26 - 40, 1040), 8, hexc('#7d8a4a'))


def _weg(c):
    A.lucht(c, 1050, 'lucht1', 'lucht2')
    c.rectangle(0, 1050, W, H)
    om(c, hexc('#d9a873'))
    c.move_to(0, 1450)
    c.line_to(W, 1450)
    c.line_to(W, 1720)
    c.line_to(0, 1720)
    c.close_path()
    c.set_source_rgba(*hexc('#b98a5c'))
    c.fill()


def _bord(c):
    c.set_source_rgba(*hexc('#d9c49a'))
    c.paint()
    g = cairo.RadialGradient(540, 900, 100, 540, 960, 1300)
    g.add_color_stop_rgba(0, 0.99, 0.95, 0.83, 1)
    g.add_color_stop_rgba(1, 0.85, 0.75, 0.55, 1)
    c.set_source(g)
    c.paint()


def mix_kl(a, b, t):
    ka, kb = hexc(a), hexc(b)
    return tuple(mix(x, y, t) for x, y in zip(ka[:3], kb[:3])) + (1.0,)


def hek(c, x0, x1, y, kapot_x=None, u=0.0):
    for k in range(int((x1 - x0) / 140) + 1):
        x = x0 + k * 140
        hoek = 0.0
        if kapot_x is not None and abs(x - kapot_x) < 160:
            hoek = 0.5 * (1 if x > kapot_x else -1)
        c.save()
        c.translate(x, y)
        c.rotate(hoek)
        rr(c, -12, -160, 24, 170, 6)
        om(c, KL['hout2'], 5)
        c.restore()
    c.set_source_rgba(*A.OM)
    c.set_line_width(4)
    for dy in (-130, -80):
        if kapot_x is None:
            c.move_to(x0, y + dy)
            c.line_to(x1, y + dy)
        else:
            c.move_to(x0, y + dy)
            c.line_to(kapot_x - 150, y + dy)
            c.line_to(kapot_x - 90, y + dy + 90)
            c.move_to(kapot_x + 90, y + dy + 90)
            c.line_to(kapot_x + 150, y + dy)
            c.line_to(x1, y + dy)
    c.stroke()


def kaart_wa(c, z, u, wa=1.0, tarwe=1.0):
    K.teken(c, z, u)
    if wa > 0:
        K.gebied(c, z, {AUS_RING}, hexc('#d98e5a'), 0.32 * wa, WA, rand=True)
    if tarwe > 0:
        K.gebied(c, z, {AUS_RING}, TARWE, 0.85 * tarwe, TARWE_P, rand=False)
        c.save()
        c.new_path()
        K.land_pad(c, z, {AUS_RING})
        c.clip()
        K.poly_pad(c, z, TARWE_P)
        c.clip()
        c.set_source_rgba(*hexc('#b98a2c')[:3], 0.5 * tarwe)
        c.set_line_width(3)
        for k in range(-60, 60):
            x0, y0 = K.p(z, 113 + k * 0.25, -27)
            c.move_to(x0, y0)
            c.line_to(x0 + 900, y0 + 900)
        c.stroke()
        c.restore()


def emoe_stroom(c, z, u, t0, n=60, terug_=0.0, seed=3, vlucht=0.0):
    """Emoe-tekens die vanuit het binnenland (oost) het tarwegebied in trekken."""
    rng = np.random.default_rng(seed)
    for k in range(n):
        doel = (rng.uniform(116.6, 120.0), rng.uniform(-33.2, -28.8))
        start = (doel[0] + rng.uniform(3, 6), doel[1] + rng.uniform(-1.5, 1.5))
        t = u - t0 - k * 0.025
        if t < 0:
            continue
        f = sm(t / 1.6) * (1 - terug_)
        lon, lat = mix(start[0], doel[0], f), mix(start[1], doel[1], f)
        lon += math.sin(u * 2 + k) * 0.05
        x, y = K.p(z, lon, lat)
        O.emoe_mini(c, x, y + 16, 0.8, -1, stap=u * 10 + k if f < 1 else 0)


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

    # 1 — hook
    def s1(self, c, u, d):
        tb = self.e(1, 'birds', 0.55)
        tl = self.e(1, 'lost', 0.85)
        c.save()
        if u < tb:
            O.schud(c, u % 0.2, 8, 0.2)
            A.plak(c, A.bg('em_veld', _veld_tarwe), mix(1.0, 1.06, u / tb), 540, 1400)
            lewis(c, 520, 1640, 1.15, u, 1.0)
            soldaat(c, 300, 1800, 0.7, dict(armen=((1.4, -0.4), (1.6, -0.5)), mond='open', ogen=(1, 0), kniel=1.0), u)
            c.restore()
            A.afwerking(c, 0.15)
            A.titel(c, '1932: AUSTRALIA WENT TO WAR…', u - 0.05, y=300)
            return
        v = u - tb
        O.schud(c, u - tl, 22, 0.4)
        A.stralen(c, 540, 1100, u, 18, '#f3c56a', '#eaa24c')
        sc = terug(v / 0.35)
        c.save()
        c.translate(540, 1800)
        c.scale(sc, sc)
        c.translate(-540, -1800)
        emoe(c, 460, 1840, 1.25, u, 1, oog=(1, -0.3), nek=math.sin(u * 4) * 0.5)
        c.restore()
        c.restore()
        A.afwerking(c, 0.15)
        A.flits(c, 1 - v / 0.2)
        A.titel(c, '…AGAINST BIRDS', v, y=300, size=100)
        if u > tl:
            A.label(c, 'AND LOST', 760, 820, u - tl, 80, KL['rood'], -0.12)

    # 2 — soldaat-boeren in West-Australië
    def s2(self, c, u, d):
        tw = self.e(2, 'western', 0.6)
        tt = self.e(2, 'wheat', 0.9)
        z = O.zicht(Z_AUS, Z_WA, (u - tw + 0.6) / 1.4)
        kaart_wa(c, z, u, sm((u - tw + 0.4) / 0.5), sm((u - tt + 0.3) / 0.5))
        if u < tw:
            O.naam(c, 'AUSTRALIA', *K.p(z, 134, -24), u - 0.1, 70, A.OM)
        rng = np.random.default_rng(1)
        for k in range(16):                                         # boerderijtjes
            lon, lat = rng.uniform(116.2, 119.6), rng.uniform(-33.0, -29.0)
            t = u - 0.3 - k * 0.12
            if t < 0:
                continue
            x, y = K.p(z, lon, lat)
            sc = terug(t / 0.3) * min(z[2] / 95, 1.2)
            c.save()
            c.translate(x, y)
            c.scale(sc, sc)
            c.move_to(-18, 0)
            c.line_to(-18, -22)
            c.line_to(0, -38)
            c.line_to(18, -22)
            c.line_to(18, 0)
            c.close_path()
            om(c, hexc('#c0473a'), 3.5)
            c.restore()
        if u > tw:
            O.naam(c, 'WESTERN AUSTRALIA', *K.p(z, 119.0, -26.4), u - tw, 38, hexc('#8a4a24'), sp=0.12)
            px, py = K.p(z, 115.86, -31.95)
            ell(c, px, py, 9, 9)
            om(c, A.OM, 1)
            O.naam(c, 'PERTH', px - 70, py + 40, u - tw - 0.2, 30, A.OM, sp=0.12)
        if u > tt:
            A.label(c, 'WHEAT!', 760, 1450, u - tt, 56, TARWE, -0.06)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'AFTER WORLD WAR I…', u - 0.05, y=300)

    # 3 — 20.000 emoes
    def s3(self, c, u, d):
        te = self.e(3, 'emus', 0.6)
        z = O.zicht(Z_WA, Z_TARWE, u / d)
        kaart_wa(c, z, u)
        emoe_stroom(c, z, u, 0.2, 70)
        n = 20000 * sm((u - 0.3) / (te + 0.2))
        O.teller(c, 540, 1680, 'EMUS', f'~{O.getal(n)}', u - 0.2, EMOE_KL, 600,
                 icoon=lambda c, x, y: O.emoe_mini(c, x, y + 30, 1.0))
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'THEN THEY ARRIVED', u - 0.05, y=300)

    # 4 — gewassen op, hekken kapot
    def s4(self, c, u, d):
        tf = self.e(4, 'fences', 0.65)
        c.save()
        O.schud(c, u - tf, 18, 0.4)
        A.plak(c, A.bg('em_veld', _veld_tarwe), mix(1.04, 1.0, u / d), 540, 1400)
        hek(c, -40, W + 60, 1260, 540 if u > tf else None)
        emoe(c, 250, 1560, 0.55, u, 1, pik=0.5 + 0.5 * math.sin(u * 7), oog=(1, 1))
        emoe(c, 820, 1620, 0.6, u + 1, -1, pik=0.5 + 0.5 * math.sin(u * 6 + 1), oog=(1, 1))
        if u > tf:
            emoe(c, mix(540, 640, sm((u - tf) / 0.5)), 1350, 0.42, u, 1, ren=1.0, oog=(1, -0.4))
            A.stofwolk(c, 540, 1250, u - tf, 10, 3, 0.9)
        soldaat(c, 540, 1900, 0.5, dict(armen=((2.6, 0.2), (2.6, 0.2)), mond='open', ogen=(0, -0.6),
                                        bob=-abs(math.sin(u * 8)) * 10), u, st=BOER)
        c.restore()
        A.afwerking(c, 0.15)
        A.titel(c, 'CROPS: EATEN' if u < tf else 'FENCES: SMASHED', u - 0.05 if u < tf else u - tf, y=300)

    # 5 — het leger stuurt...
    def s5(self, c, u, d):
        tm_ = self.e(5, 'major', 0.38)
        ts = self.e(5, 'soldiers', 0.52)
        tg = self.e(5, 'guns', 0.7)
        tb = self.e(5, 'bullets', 0.88)
        A.plak(c, A.bg('em_bord', _bord))
        if u < tm_ + 0.2:
            a = 1 - sm((u - tm_) / 0.2)
            c.push_group()
            telefoon(c, 540, 1350, u)
            A.label(c, 'RING RING!', 540, 820, u - 0.2, 60, KL['zon'], -0.08)
            c.pop_group_to_source()
            c.paint_with_alpha(a)
        items = [
            (tm_, 300, 820, '1 MAJOR', lambda: soldaat(c, 300, 1060, 0.38, dict(mond='hmm', ogen=(1, 0),
                                                                                  armen=((0.2, 0.2), (2.2, -1.6))), u, snor=True)),
            (ts, 780, 820, '2 SOLDIERS', lambda: [soldaat(c, 720 + k * 120, 1060, 0.34, dict(mond='lach', ogen=(0, 0),
                                                                                              armen=((0.2, 0.2), (0.2, 0.2))), u)
                                                  for k in range(2)]),
            (tg, 300, 1350, '2 MACHINE GUNS', lambda: [lewis(c, 200 + k * 60, 1440 + k * 90, 0.42, u) for k in range(2)]),
            (tb, 780, 1350, '10,000 BULLETS', lambda: _kogels(c, 780, 1440, u)),
        ]
        for t0, x, y, txt, teken in items:
            if u < t0:
                continue
            v = u - t0
            sc = terug(v / 0.3)
            c.save()
            c.translate(x, y + 60)
            c.scale(sc, sc)
            c.translate(-x, -y - 60)
            rr(c, x - 230, y - 200, 460, 470, 30)
            om(c, KL['papier'], 6)
            teken()
            c.restore()
            A.label(c, txt, x, y + 250, v - 0.1, 40, KL['zon'] if txt.startswith('10') else KL['papier'])
        A.afwerking(c, 0.15, 0.4)
        A.titel(c, 'SO THEY CALLED THE ARMY', u - 0.05, y=300)

    # 6 — eerste gevecht: ze splitsen zich op
    def s6(self, c, u, d):
        tsp = self.e(6, 'split', 0.7)
        tf = self.e(6, 'first', 0.45)
        z = O.zicht(Z_TARWE, (118.8, -31.1, 900), (u - 0.2) / 1.2)
        kaart_wa(c, z, u)
        ak = sm((u - 0.6) / 0.8)
        if ak > 0:                                                   # akkers, wegen en een kreek
            for i in range(-2, 7):
                for j in range(-2, 11):
                    x0, y0 = i * 190 + 30 + (j % 2) * 40, j * 190 - 40
                    rr(c, x0, y0, 170, 170, 10)
                    k_ = (i * 7 + j * 3) % 4
                    kl = (hexc('#e6c25a'), hexc('#d7ad44'), hexc('#c99b3c'), hexc('#d8b86a'))[k_]
                    c.set_source_rgba(*kl[:3], ak)
                    c.fill()
            c.set_source_rgba(*hexc('#a7804a')[:3], ak)
            c.set_line_width(22)
            c.move_to(-20, 1560)
            c.curve_to(300, 1500, 700, 1620, W + 20, 1540)
            c.stroke()
            c.set_source_rgba(*hexc('#7aa9b0')[:3], ak)
            c.set_line_width(14)
            c.move_to(900, -20)
            c.curve_to(820, 500, 1000, 900, 880, H + 20)
            c.stroke()
        gx, gy = 330, 1250
        O.vlag(c, gx, gy, u - 0.3, 'leger', 0.8, u)
        ex, ey = 700, 900
        rng = np.random.default_rng(9)
        weg = sm((u - tsp) / 1.4)
        for k in range(26):
            a = rng.uniform(0, 2 * PI)
            r0 = rng.uniform(0, 110)
            x = ex + math.cos(a) * (r0 + weg * 700)
            y = ey + math.sin(a) * (r0 * 0.8 + weg * 700)
            O.emoe_mini(c, x, y, 1.3, 1 if math.cos(a) > 0 else -1, stap=u * 12 + k if weg > 0 else 0)
        if tf < u < tsp + 0.6:
            for k in range(6):
                if (u * 8 + k) % 1 < 0.5:
                    lijn(c, (gx + 30, gy - 60), (ex + (k - 3) * 40, ey + 40 + (k % 2) * 30), 4, (1, 0.8, 0.3, 0.8))
        if u > tsp:
            A.label(c, 'THEY SPLIT UP', 700, 1480, u - tsp, 54, KL['papier'], -0.05)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'NOV 2, 1932', u - 0.05, y=300, size=96)

    # 7 — hinderlaag bij de dam, wapen loopt vast
    def s7(self, c, u, d):
        tj = self.e(7, 'jammed', 0.85)
        ta = self.e(7, 'after', 0.55)
        c.save()
        vuurt = ta < u < tj
        if vuurt:
            O.schud(c, u % 0.15, 6, 0.15)
        A.plak(c, A.bg('em_dam', _dam), 1.0, 540, 1300)
        rng = np.random.default_rng(4)
        vlucht = sm((u - tj - 0.3) / 1.0)
        for k in range(14):
            x0, y0 = rng.uniform(150, 950), rng.uniform(1280, 1500)
            s = 0.18 + (y0 - 1280) / 220 * 0.08
            x = x0 + vlucht * (900 if x0 > 540 else -900)
            emoe(c, x, y0, s, u + k, 1 if x0 > 540 else -1, ren=vlucht * 1.2, pik=0 if vlucht else 0.5 + 0.5 * math.sin(u * 3 + k),
                 oog=(1, 0))
        lewis(c, 300, 1830, 1.05, u, 1.0 if vuurt else 0.0, kapot=u > tj)
        soldaat(c, 140, 1930, 0.62, dict(armen=((1.4, -0.4), (1.6, -0.5)), kniel=1.0,
                                         mond='oh' if u > tj else 'grijns', ogen=(1, -0.3) if u < tj else (0, -0.8),
                                         zweet=u if u > tj else 0), u)
        c.restore()
        if u > tj:
            A.label(c, 'JAMMED!', 640, 900, u - tj, 80, KL['rood'], -0.1)
        A.afwerking(c, 0.15)
        A.titel(c, 'AMBUSH AT THE DAM' if u < ta else '~1,000 EMUS' if u < tj else '…AFTER 12 SHOTS',
                u - 0.05 if u < ta else u - ta if u < tj else u - tj, y=300)

    # 8 — mitrailleur op een vrachtwagen
    def s8(self, c, u, d):
        tf = self.e(8, 'faster', 0.55)
        tb = self.e(8, 'bumpy', 0.85)
        A.plak(c, A.bg('em_weg', _weg))
        c.set_source_rgba(*hexc('#b98a5c'))                              # bewegende struikjes
        for k in range(8):
            x = (k * 170 - u * 700) % (W + 200) - 100
            ell(c, x, 1180 + (k % 3) * 30, 40, 22)
            om(c, hexc('#8a9a5a'), 4)
        hob = 0.4 + 0.6 * sm((u - tb + 0.3) / 0.3)
        tx = mix(-200, 320, sm(u / 1.0))
        vrachtwagen(c, tx, 1700, 0.75, u, hob)
        soldaat(c, tx - 120, 1700 - 0.75 * 300 + math.sin(u * 13) * 14 * hob, 0.38,
                dict(armen=((1.4, -0.4), (1.6, -0.5)), mond='oh' if u > tb else 'open', ogen=(1, -0.3),
                     hoofd=math.sin(u * 17) * 0.2 * hob), u)
        lewis(c, tx - 60, 1700 - 0.75 * 300 + math.sin(u * 13) * 14 * hob, 0.4, u, 1.0,
              hoek=math.sin(u * 15) * 0.25 * hob - 0.05)
        voor = mix(560, 900, sm((u - tf) / 1.0))
        for k in range(3):
            emoe(c, voor + k * 90, 1640 + k * 30, 0.34, u + k * 0.3, 1, ren=1.4, oog=(-1, -0.2))
        if u > tf:
            A.label(c, 'EMUS: ~50 KM/H', 760, 1000, u - tf, 46, KL['papier'], 0.05)
        A.afwerking(c, 0.15)
        A.titel(c, 'GUN + TRUCK' if u < tb else 'TOO BUMPY TO AIM', u - 0.05 if u < tb else u - tb, y=300)

    # 9 — na zes dagen
    def s9(self, c, u, d):
        tw = self.e(9, 'winning', 0.85)
        kaart_wa(c, Z_TARWE, u)
        emoe_stroom(c, Z_TARWE, u + 10, 0, 70)
        n = 2500 * sm((u - 0.3) / (tw - 0.6))
        O.teller(c, 540, 1500, 'BULLETS FIRED', O.getal(n), u - 0.2, LEGER, 600)
        O.teller(c, 540, 1730, 'EMUS', 'STILL WINNING' if u > tw - 0.3 else '…', u - tw + 0.3, EMOE_KL, 600, size=60)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'AFTER SIX DAYS', u - 0.05, y=300)

    # 10 — "de onkwetsbaarheid van tanks"
    def s10(self, c, u, d):
        tt = self.e(10, 'tanks', 0.85)
        A.stralen(c, 540, 1150, u, 18, '#f3c56a', '#eaa24c')
        emoe(c, 470, 1820, 1.0, u, 1, oog=(1, -0.2), helm=u > tt - 0.3, nek=math.sin(u * 3) * 0.4)
        for k in range(5):                                           # kogels die afketsen
            t = (u * 1.3 + k * 0.21) % 1
            x = mix(W + 40, 560, t) if t < 0.5 else 560 + (t - 0.5) * 900
            y = 1200 + k * 60 - (0 if t < 0.5 else (t - 0.5) * 900)
            rr(c, x - 16, y - 6, 32, 12, 6)
            om(c, BRONS_KL, 3)
            if abs(t - 0.5) < 0.06:
                A.label(c, 'PING!', 640, y - 80, 0.3, 36, KL['papier'], 0.1)
        rr(c, 90, 520, 900, 270, 30)
        om(c, KL['papier'], 7)
        A.tekst(c, '"…WITH THE INVULNERABILITY', 540, 600, 44, A.OM)
        A.tekst(c, 'OF TANKS."', 540, 664, 52, KL['rood'])
        A.tekst(c, '— MAJOR MEREDITH', 540, 734, 32, A.OM)
        A.afwerking(c, 0.15, 0.4)
        A.titel(c, "THE MAJOR'S REPORT", u - 0.05, y=300)

    # 11 — ronde twee: 10 kogels per emoe
    def s11(self, c, u, d):
        te = self.e(11, 'emus', 0.45)
        tb = self.e(11, 'bullets', 0.72)
        tp = self.e(11, 'per', 0.9)
        A.plak(c, A.bg('em_bord', _bord))
        n1 = 986 * sm((u - te + 0.5) / 0.8)
        n2 = 9860 * sm((u - tb + 0.5) / 0.8)
        emoe(c, 820, 1880, 0.52, u, -1, oog=(-1, 0), nek=math.sin(u * 3) * 0.4)
        lewis(c, 330, 1800, 0.55, u, 1.0 if te - 0.3 < u < tp else 0.0)
        soldaat(c, 170, 1880, 0.45, dict(armen=((1.4, -0.4), (1.6, -0.5)), kniel=1.0, mond='grijns',
                                         ogen=(1, 0)), u, snor=True)
        O.teller(c, 540, 720, 'EMUS (CLAIMED)', O.getal(n1), u - te + 0.6, EMOE_KL, 640,
                 icoon=lambda c, x, y: O.emoe_mini(c, x, y + 30, 1.0))
        O.teller(c, 540, 950, 'BULLETS', O.getal(n2), u - tb + 0.6, LEGER, 640)
        if u > tp:
            A.label(c, '= 10 BULLETS PER EMU', 540, 1170, u - tp, 58, KL['zon'], -0.04)
            for k in range(10):
                x = 220 + k * 70
                rr(c, x - 10, 1270, 20, 60, 8)
                om(c, BRONS_KL, 3)
        A.afwerking(c, 0.15, 0.4)
        A.titel(c, 'ROUND TWO', u - 0.05, y=300, size=96)

    # 12 — de emoes winnen
    def s12(self, c, u, d):
        tw = self.e(12, 'won', 0.85)
        z = O.zicht(Z_TARWE, Z_WA, u / d)
        kaart_wa(c, z, u)
        emoe_stroom(c, z, u + 10, 0, 70)
        O.vlag(c, *K.p(z, 118.6, -31.0), u - tw + 0.2, 'emoe', 1.2, u)
        O.teller(c, 540, 1700, 'WINNER', 'THE EMUS', u - tw, EMOE_KL, 560)
        A.afwerking(c, 0.12, 0.45)
        A.titel(c, 'THE ARMY GAVE UP', u - 0.05, y=300)

    # 13 — vraag + loop
    def s13(self, c, u, d):
        c.save()
        A.camera(c, mix(1.0, 1.08, u / d), 540, 1500)
        A.plak(c, A.bg('em_veld', _veld_tarwe))
        c.set_source_rgba(0.95, 0.55, 0.25, 0.25)
        c.paint()
        emoe(c, 470, 1900, 1.0, u, 1, oog=(-1, -0.2), knip=(u % 2.2) > 2.0, nek=math.sin(u * 2) * 0.4)
        c.restore()
        A.afwerking(c, 0.3)
        A.titel(c, 'WOULD YOU HAVE BET ON THE BIRDS?', u - 0.1, y=320)
        f = sm((u - (d - 0.6)) / 0.5)
        if f > 0:
            c.push_group()
            self.s1(c, 0.0, self.d[0])
            c.pop_group_to_source()
            c.paint_with_alpha(f)



def telefoon(c, x, y, u):
    """Ouderwetse kandelaartelefoon die rinkelt."""
    c.save()
    c.translate(x, y)
    c.rotate(math.sin(u * 40) * 0.04)
    ell(c, 0, 250, 170, 50)
    om(c, hexc('#2f2f33'))
    rr(c, -34, -150, 68, 400, 20)
    om(c, hexc('#3a3a40'))
    ell(c, 0, -170, 90, 60)
    om(c, hexc('#2f2f33'))
    ell(c, 0, -176, 40, 22)
    om(c, KL['goud'], 4)
    c.save()
    c.translate(150, -30 + math.sin(u * 30) * 6)
    rr(c, -24, -150, 48, 300, 20)
    om(c, hexc('#3a3a40'))
    ell(c, 0, 160, 50, 34)
    om(c, hexc('#2f2f33'))
    c.restore()
    c.set_source_rgba(*A.OM)
    c.set_line_width(7)
    for side in (-1, 1):
        for k in range(3):
            r = 230 + k * 50
            c.arc(0, -40, r, -PI / 2 + side * 0.9 - 0.25, -PI / 2 + side * 0.9 + 0.25)
            c.new_sub_path()
    c.stroke()
    c.restore()


BRONS_KL = hexc('#c99a4a')


def _kogels(c, x, y, u):
    for r in range(4):
        for k in range(7 - r):
            bx = x - 150 + k * 46 + r * 23
            by = y - r * 34
            rr(c, bx - 12, by - 40, 24, 50, 10)
            om(c, BRONS_KL, 3)


if __name__ == '__main__':
    O.run(Shots, MAP, STILLS)
