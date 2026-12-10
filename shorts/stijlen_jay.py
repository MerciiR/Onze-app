#!/usr/bin/env python3
"""Stijlproeven voor de loopband-video met Jay (1818, gevangenis-treadwheel). Maakt 4 stills + een overzicht."""
import math
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
from figuren3d import JAY, K, loop, mens  # noqa: E402
from lowpoly import PI, Cam, Rz, Scene, T, bol, cil, doos, licht, vlakmesh  # noqa: E402

W, H = 1080, 1920
UIT = Path(__file__).parent / 'uit' / 'stijlen_jay'
hexc = A.hexc


def nieuw():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    c.set_antialias(cairo.ANTIALIAS_GOOD)
    return s, c


# ------------------------------------------------------------------ 2D tredmolen (zijaanzicht)
def tredmolen(c, x, y, R, rot, hout='#9a6c45', hout2='#7a5233', om=None, lw=None):
    om = om or A.OM
    lw = lw or A.LW
    c.save()
    c.translate(x, y)
    A.ell(c, 0, 0, R, R)
    c.set_source_rgba(*hexc(hout2))
    c.fill_preserve()
    c.set_source_rgba(*om)
    c.set_line_width(lw)
    c.stroke()
    A.ell(c, 0, 0, R * 0.82, R * 0.82)
    c.set_source_rgba(*hexc(hout))
    c.fill()
    for k in range(8):
        a = rot + k * PI / 4
        c.move_to(0, 0)
        c.line_to(math.cos(a) * R * 0.82, math.sin(a) * R * 0.82)
    c.set_source_rgba(*om)
    c.set_line_width(lw * 1.4)
    c.stroke()
    for k in range(24):                                               # treden
        a = rot + k * 2 * PI / 24
        c.save()
        c.rotate(a)
        c.rectangle(R - 6, -16, 46, 32)
        c.set_source_rgba(*hexc(hout))
        c.fill_preserve()
        c.set_source_rgba(*om)
        c.set_line_width(lw * 0.8)
        c.stroke()
        c.restore()
    A.ell(c, 0, 0, 40, 40)
    c.set_source_rgba(*hexc('#5a5550'))
    c.fill_preserve()
    c.set_source_rgba(*om)
    c.set_line_width(lw)
    c.stroke()
    c.restore()


def cel(c, om=None, lw=None, steen='#8f857a', steen2='#7d7368', vloer='#6a5f55'):
    om = om or A.OM
    lw = lw or A.LW
    c.set_source_rgba(*hexc(steen))
    c.paint()
    rng = np.random.default_rng(2)
    for r in range(0, H, 90):
        off = 0 if (r // 90) % 2 else 80
        for x in range(-off, W, 160):
            A.rr(c, x + 4, r + 4, 152, 82, 10)
            c.set_source_rgba(*hexc(steen2 if rng.random() < 0.5 else steen))
            c.fill_preserve()
            c.set_source_rgba(*om[:3], 0.5)
            c.set_line_width(lw * 0.6)
            c.stroke()
    # raam met tralies + lichtbundel
    A.rr(c, 700, 300, 240, 260, 20)
    c.set_source_rgba(*hexc('#dfeef0'))
    c.fill_preserve()
    c.set_source_rgba(*om)
    c.set_line_width(lw)
    c.stroke()
    for k in range(4):
        x = 730 + k * 60
        c.move_to(x, 300)
        c.line_to(x, 560)
    c.set_line_width(lw * 1.6)
    c.stroke()
    c.move_to(700, 560)
    c.line_to(940, 560)
    c.line_to(560, 1500)
    c.line_to(100, 1500)
    c.close_path()
    c.set_source_rgba(1, 0.97, 0.85, 0.16)
    c.fill()
    c.rectangle(-20, 1500, W + 40, H)
    c.set_source_rgba(*hexc(vloer))
    c.fill_preserve()
    c.set_source_rgba(*om)
    c.set_line_width(lw)
    c.stroke()


# ------------------------------------------------------------------ 1: verhaalboek
def stijl_verhaalboek():
    s, c = nieuw()
    cel(c)
    tredmolen(c, 540, 1560, 430, 0.2)
    A.lijn(c, (140, 880), (940, 880), 22, A.OM)
    A.lijn(c, (140, 880), (940, 880), 12, hexc('#9a6c45'))
    for x in (160, 920):
        A.lijn(c, (x, 880), (x, 1500), 18, hexc('#7a5233'))
    p = dict(A.lopen(0.3), mond='grijns', ogen=(1, -0.4), wenk=0.4, zweet=0.4)
    p['armen'] = ((2.3, 0.5), (2.2, 0.6))
    A.pop(c, 560, 1135, 0.85, A.JAY, p, 0.3)
    A.afwerking(c, 0.2, 0.55)
    A.titel(c, '1818: THE FIRST TREADMILL', 1.0, y=300)
    return s


# ------------------------------------------------------------------ 2: low-poly 3D
def stijl_3d():
    s, c = nieuw()
    sc = Scene()
    steen = K('#8a8076')
    sc.add(vlakmesh(8, 8, 12, 12, K('#6c625a'), seed=3), T(0, 0, -2), laag=-1)
    for i in range(7):
        for j in range(5):
            sc.add(doos(0.95, 0.55, 0.3, steen if (i + j) % 2 else K('#7c7268'), seed=i * 7 + j, jit=0.03),
                   T(-3 + i * 1.0 + (0.5 if j % 2 else 0), 0.3 + j * 0.58, -2.2), laag=-1)
    sc.add(doos(1.0, 0.9, 0.12, K('#e9f3f2'), seed=40), T(1.2, 2.3, -2.0), emis=0.9, laag=0)
    for k in range(4):
        sc.add(cil(0.03, 0.03, 0.9, 5, K('#2a2a2e')), T(0.82 + k * 0.25, 1.85, -1.93), laag=1)
    trommel = cil(1.0, 1.0, 3.2, 16, K('#9a6c45'), y0=-1.6, seed=5)
    sc.add(trommel, T(0, 0.75, -0.6) @ Rz(PI / 2))
    for k in range(16):
        a = k * 2 * PI / 16 + 0.1
        sc.add(doos(3.0, 0.07, 0.2, K('#7a5233'), seed=60 + k), T(0, 0.75 + math.sin(a) * 1.02, -0.6 + math.cos(a) * 1.02)
               @ Rx_(-a))
    sc.add(doos(3.2, 0.08, 0.08, K('#7a5233'), seed=80), T(0, 2.75, 0.05))
    for x in (-1.5, 1.5):
        sc.add(doos(0.12, 2.8, 0.12, K('#6a4a30'), seed=81), T(x, 1.4, 0.05))
    p = dict(loop(0.15, 0.45, 0.2))
    p.update(kaak=0.15, ogen=(0, 0.1))
    mens(sc, T(0, 1.66, -0.15), p, JAY, 1, 3)
    cam = Cam(np.array((1.3, 3.1, 3.4)), (0.0, 2.75, -0.2), 38)
    c.set_source_rgb(0.16, 0.13, 0.12)
    c.paint()
    L = licht(key=(0.5, 0.65, 0.6), fk=0.4, keycol=(1.0, 0.9, 0.75), kk=0.75, sky=(0.5, 0.52, 0.6),
              gnd=(0.3, 0.25, 0.22), ambk=0.6, rimcol=(0.7, 0.85, 1.0), rimk=0.45)
    sc.render(c, cam, L)
    A.titel(c, '1818: THE FIRST TREADMILL', 1.0, y=1680)
    return s


def Rx_(a):
    from lowpoly import Rx
    return Rx(a)


# ------------------------------------------------------------------ 3: stripboek
def halftoon(c, kl, stip, ruimte=26):
    c.set_source_rgba(*hexc(kl))
    c.paint()
    c.set_source_rgba(*hexc(stip))
    for y in range(0, H, ruimte):
        for x in range(0, W, ruimte):
            xo = x + (ruimte / 2 if (y // ruimte) % 2 else 0)
            r = 3 + 5 * (1 - y / H)
            c.arc(xo, y, r, 0, 2 * PI)
            c.fill()


def knal(c, x, y, r, tekst_, kl='#ffd23f', size=110):
    c.move_to(x + r, y)
    for k in range(1, 25):
        a = k * PI / 12
        rr_ = r if k % 2 == 0 else r * 0.68
        c.line_to(x + math.cos(a) * rr_ * 1.25, y + math.sin(a) * rr_)
    c.close_path()
    c.set_source_rgba(*hexc(kl))
    c.fill_preserve()
    c.set_source_rgba(0, 0, 0, 1)
    c.set_line_width(12)
    c.stroke()
    c.select_font_face('Inter Display Black', cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    e = c.text_extents(tekst_)
    c.move_to(x - e.width / 2 - e.x_bearing, y - e.height / 2 - e.y_bearing)
    c.text_path(tekst_)
    c.set_source_rgba(0, 0, 0, 1)
    c.set_line_width(14)
    c.stroke_preserve()
    c.set_source_rgba(*hexc('#e8322b'))
    c.fill()


def stijl_strip():
    s, c = nieuw()
    om_oud, lw_oud = A.OM, A.LW
    A.OM, A.LW = (0.02, 0.02, 0.03, 1.0), 11.0
    try:
        halftoon(c, '#4fa3d9', '#3a86bd')
        for k in range(26):                                           # actielijnen
            a = k * 2 * PI / 26
            c.move_to(540 + math.cos(a) * 380, 1150 + math.sin(a) * 380)
            c.line_to(540 + math.cos(a) * 1500, 1150 + math.sin(a) * 1500)
        c.set_source_rgba(1, 1, 1, 0.55)
        c.set_line_width(8)
        c.stroke()
        tredmolen(c, 540, 1600, 430, 0.5, '#c98a4a', '#9a6130', A.OM, A.LW)
        st = dict(A.JAY, shirt=hexc('#1e1e24'), broek=hexc('#2f4f8f'), huid=hexc('#c0855a'))
        p = dict(A.lopen(0.5, 1.6), mond='grijns', ogen=(1, -0.6), wenk=-0.6, zweet=0.4)
        p['armen'] = ((1.6, -0.4), (1.2, -0.9))
        A.pop(c, 660, 1175, 0.85, st, p, 0.5)
        knal(c, 270, 660, 190, '1818?!', size=96)
        # paneelrand
        c.rectangle(30, 30, W - 60, H - 60)
        c.set_source_rgba(0, 0, 0, 1)
        c.set_line_width(22)
        c.stroke()
        A.rr(c, 560, 220, 460, 150, 10)
        c.set_source_rgba(*hexc('#fff3c4'))
        c.fill_preserve()
        c.set_source_rgba(0, 0, 0, 1)
        c.set_line_width(8)
        c.stroke()
        c.select_font_face('Inter Display Black', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        c.set_font_size(40)
        for i, r in enumerate(('MEANWHILE, IN AN', 'ENGLISH PRISON…')):
            c.move_to(590, 285 + i * 50)
            c.show_text(r)
    finally:
        A.OM, A.LW = om_oud, lw_oud
    return s


# ------------------------------------------------------------------ 4: chibi / modern
def chibi(c, x, y, s, p):
    """Groot hoofd, klein lijf: hergebruikt het gezicht uit de verhaalboekstijl."""
    q = dict(kijk=1, armen=((0.12, 0.15), (0.12, 0.15)), benen=(0.0, 0.0), mond='grijns', ogen=(0.0, 0.0),
             knip=0.0, wenk=0.0, bob=0.0, hoofd=0.0, zit=False, kniel=0.0, krans=0.0, zweet=0.0, sterren=0.0)
    q.update(p)
    st = A.JAY
    c.save()
    c.translate(x, y + q['bob'])
    c.scale(s, s)
    for i, side in enumerate((-1, 1)):
        a = q['benen'][i]
        A.buis(c, [(side * 30, -170), (side * 30 + math.sin(a) * 150, -10)], 52, st['broek'])
        A.ell(c, side * 30 + math.sin(a) * 150 + 14, -12, 40, 22)
        A.om(c, st['schoen'])
    A.rr(c, -105, -360, 210, 210, 60)
    A.om(c, st['shirt'])
    c.set_source_rgba(*A.KL['goud'])
    c.set_line_width(7)
    c.move_to(-40, -356)
    c.curve_to(-30, -290, 30, -290, 40, -356)
    c.stroke()
    for i, side in enumerate((-1, 1)):
        a, b = q['armen'][i]
        sx, sy = side * 95, -330
        ex, ey = sx + side * math.sin(a) * 100, sy + math.cos(a) * 100
        hx, hy = ex + side * math.sin(a + b) * 90, ey + math.cos(a + b) * 90
        A.buis(c, [(sx, sy), (ex, ey), (hx, hy)], 44, st['huid'])
        A.buis(c, [(sx, sy), ((sx + ex) / 2, (sy + ey) / 2)], 56, st['shirt'])
        A.ell(c, hx, hy, 28, 28)
        A.om(c, st['huid'])
    c.save()
    c.translate(0, -560)
    c.scale(2.1, 2.1)
    A._gezicht(c, st, q)
    c.restore()
    c.restore()


def stijl_chibi():
    s, c = nieuw()
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, *hexc('#ffb36b'))
    g.add_color_stop_rgba(1, *hexc('#ff6f61'))
    c.set_source(g)
    c.paint()
    for k in range(9):
        A.ell(c, (k * 173) % W, 200 + (k * 397) % 1300, 60 + 20 * (k % 3), 60 + 20 * (k % 3))
        c.set_source_rgba(1, 1, 1, 0.12)
        c.fill()
    A.rr(c, 120, 1360, 840, 360, 60)
    c.set_source_rgba(1, 1, 1, 0.25)
    c.fill()
    om_oud = A.OM
    A.OM = hexc('#3a2230')
    try:
        tredmolen(c, 540, 1640, 330, 0.8, '#ffd27a', '#f0a64a', A.OM, 7)
        p = dict(A.lopen(0.7, 1.4), mond='grijns', ogen=(1, -0.5), wenk=0.4, zweet=0.5)
        p['armen'] = ((2.4, 0.3), (2.3, 0.4))
        chibi(c, 560, 1360, 0.85, p)
    finally:
        A.OM = om_oud
    c.select_font_face('Inter Display Black', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    for i, (r, size, kl) in enumerate((('THE FIRST', 70, (1, 1, 1, 1)), ('TREADMILL', 130, hexc('#3a2230')),
                                       ('WAS A PUNISHMENT', 64, (1, 1, 1, 1)))):
        c.set_font_size(size)
        e = c.text_extents(r)
        c.move_to(540 - e.width / 2 - e.x_bearing, 230 + i * 120)
        c.set_source_rgba(*kl)
        c.show_text(r)
    return s


def main():
    A.zorg_voor_font()
    UIT.mkdir(parents=True, exist_ok=True)
    namen = []
    for k, f in (('1_verhaalboek', stijl_verhaalboek), ('2_lowpoly3d', stijl_3d), ('3_stripboek', stijl_strip),
                 ('4_chibi', stijl_chibi)):
        pad = UIT / f'stijl_{k}.png'
        f().write_to_png(str(pad))
        namen.append(pad)
    from PIL import Image, ImageDraw, ImageFont
    v = Image.new('RGB', (4 * 540 + 5 * 30, 960 + 140), (250, 246, 238))
    d = ImageDraw.Draw(v)
    try:
        f = ImageFont.truetype(str(Path.home() / '.fonts' / 'Cinzel.ttf'), 44)
    except OSError:
        f = ImageFont.load_default()
    for i, (pad, naam) in enumerate(zip(namen, ('1. STORYBOOK', '2. 3D', '3. COMIC', '4. CHIBI'))):
        v.paste(Image.open(pad).convert('RGB').resize((540, 960)), (30 + i * 570, 110))
        d.text((30 + i * 570 + 270, 55), naam, fill=(74, 51, 36), font=f, anchor='mm')
    v.save(UIT / 'overzicht.png')
    print('klaar', UIT)


if __name__ == '__main__':
    main()
