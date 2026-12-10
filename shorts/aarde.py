#!/usr/bin/env python3
"""
"He measured the Earth with a stick" — Kyran bij Eratosthenes (Alexandrië, 240 v.Chr.).
2D-verhaalboekstijl: vlakke vormen, bruine omlijning, warme vintage kleuren, papierkorrel,
korte serif-titels bovenin (Cinzel).

  python3 shorts/aarde.py --stills
  python3 shorts/aarde.py
"""
import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import tijdmachine as tm  # noqa: E402
from cobra import hexc  # noqa: E402

W, H, FPS = 1080, 1920, 30
PI = math.pi
MAP = Path(__file__).parent / 'aarde'
STILLS = Path('/tmp/claude-0/s/283160760803/aa')
TITEL_FONT = 'Cinzel'


def zorg_voor_font():
    doel = Path.home() / '.fonts' / 'Cinzel.ttf'
    if not doel.exists():
        doel.parent.mkdir(exist_ok=True)
        shutil.copy(Path(__file__).parent / 'fonts' / 'Cinzel.ttf', doel)
        subprocess.run(['fc-cache', '-f'], check=False)


# ------------------------------------------------------------------ hulp
def cl(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def sm(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def mix(a, b, t):
    return a + (b - a) * t


def terug(x):
    x = cl(x)
    c = 1.7
    return max(1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2, 0.002)


OM = hexc('#4a3324')
LW = 7.0
KL = {k: hexc(v) for k, v in dict(
    lucht1='#bcd3d2', lucht2='#efe2c0', zand='#e2c78e', zand2='#cfae72', zand3='#b8955c', steen='#eadfc4',
    steen2='#d5c5a0', water='#7aa9b0', water2='#5f8f98', palm='#6f8a4a', palm2='#56703a', stam='#8a6a44',
    hout='#9a6c45', hout2='#7a5233', zon='#f6d77a', rood='#c0473a', blauw='#4f6fa3', goud='#d6a945',
    papier='#efe2c2', papier2='#e2d0a6', inkt='#5a3e2b', huid_k='#d9a47a', huid_e='#c98f68', huid_b='#b97e56',
    shirt_k='#e98a3a', jeans='#3f5f8f', wit='#f4efe2', chiton='#ece3cc', grijs='#9a948a', haar_k='#3a2518',
    kap='#8a6b4a', tuniek='#7d8f5a', wang='#e58f80').items()}


def om(c, kl, lw=LW):
    c.set_source_rgba(*kl)
    c.fill_preserve()
    c.set_source_rgba(*OM)
    c.set_line_width(lw)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()


def ell(c, x, y, rx, ry):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    c.new_sub_path()
    c.arc(0, 0, 1, 0, 2 * PI)
    c.restore()


def rr(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -PI / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, PI / 2)
    c.arc(x + r, y + h - r, r, PI / 2, PI)
    c.arc(x + r, y + r, r, PI, 1.5 * PI)
    c.close_path()


def buis(c, pts, w, kl):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for breed, k in ((w + 2 * LW, OM), (w, kl)):
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.set_source_rgba(*k)
        c.set_line_width(breed)
        c.stroke()


def lijn(c, a, b, w, kl):
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(*a)
    c.line_to(*b)
    c.set_source_rgba(*kl)
    c.set_line_width(w)
    c.stroke()


def tekst(c, s, x, y, size, kl=OM, font=TITEL_FONT, anker='mid', gewicht=cairo.FONT_WEIGHT_BOLD):
    c.select_font_face(font, cairo.FONT_SLANT_NORMAL, gewicht)
    c.set_font_size(size)
    e = c.text_extents(s)
    x0 = x - e.width / 2 - e.x_bearing if anker == 'mid' else x
    c.move_to(x0, y - e.height / 2 - e.y_bearing)
    c.set_source_rgba(*kl)
    c.show_text(s)


# ------------------------------------------------------------------ titels (zoals de referentie)
def _regels(c, s, size, maxw):
    c.select_font_face(TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    woorden = s.split()
    regels, huidig = [], ''
    for w in woorden:
        test = (huidig + ' ' + w).strip()
        if c.text_extents(test).x_advance > maxw and huidig:
            regels.append(huidig)
            huidig = w
        else:
            huidig = test
    regels.append(huidig)
    if len(regels) == 2:
        best = None
        for i in range(1, len(woorden)):
            a, b = ' '.join(woorden[:i]), ' '.join(woorden[i:])
            m = max(c.text_extents(a).x_advance, c.text_extents(b).x_advance)
            if m <= maxw and (best is None or m < best[0]):
                best = (m, [a, b])
        if best:
            regels = best[1]
    return regels


def titel(c, s, t, y=330, size=88):
    """Crèmekleurige serif-titel met donkerbruine rand en schaduw; korte pop-in."""
    if t < 0 or not s:
        return
    sc = 0.9 + 0.1 * terug(t / 0.25)
    a = cl(t / 0.12)
    c.save()
    c.translate(540, y)
    c.scale(sc, sc)
    regels = _regels(c, s, size, 940)
    for i, r in enumerate(regels):
        ry = (i - (len(regels) - 1) / 2) * size * 1.08
        e = c.text_extents(r)
        x0 = -e.width / 2 - e.x_bearing
        y0 = ry - e.height / 2 - e.y_bearing
        c.move_to(x0 + 5, y0 + 7)
        c.text_path(r)
        c.set_source_rgba(0.18, 0.1, 0.05, 0.45 * a)
        c.fill()
        c.move_to(x0, y0)
        c.text_path(r)
        c.set_source_rgba(*OM[:3], a)
        c.set_line_width(14)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke_preserve()
        g = cairo.LinearGradient(0, ry - size / 2, 0, ry + size / 2)
        g.add_color_stop_rgba(0, 1.0, 0.96, 0.84, a)
        g.add_color_stop_rgba(1, 0.95, 0.84, 0.62, a)
        c.set_source(g)
        c.fill()
    c.restore()


# ------------------------------------------------------------------ afwerking
_KORREL = None


def korrel():
    global _KORREL
    if _KORREL is None:
        rng = np.random.default_rng(1)
        n = rng.normal(0, 1, (H // 2, W // 2))
        a = np.clip(128 + n * 22, 0, 255).astype(np.uint8)
        buf = np.zeros((H // 2, W // 2, 4), np.uint8)
        buf[..., 0] = buf[..., 1] = buf[..., 2] = a
        buf[..., 3] = 255
        s = cairo.ImageSurface.create_for_data(memoryview(buf).cast('B'), cairo.FORMAT_ARGB32, W // 2, H // 2)
        _KORREL = (s, buf)
    return _KORREL[0]


def afwerking(c, warm=0.22, vignet=0.5):
    c.save()
    c.set_operator(cairo.OPERATOR_SOFT_LIGHT)
    c.set_source_rgba(0.95, 0.78, 0.5, warm)
    c.paint()
    c.set_operator(cairo.OPERATOR_OVERLAY)
    c.scale(2, 2)
    c.set_source_surface(korrel(), 0, 0)
    c.paint_with_alpha(0.16)
    c.restore()
    g = cairo.RadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1200)
    g.add_color_stop_rgba(0, 0.2, 0.12, 0.05, 0)
    g.add_color_stop_rgba(1, 0.2, 0.12, 0.05, vignet)
    c.set_source(g)
    c.paint()


def flits(c, a):
    if a > 0:
        c.set_source_rgba(1, 0.98, 0.9, cl(a))
        c.paint()


# ------------------------------------------------------------------ personages
JAY = dict(soort='jay', huid=hexc('#b97f55'), shirt=hexc('#2c2c31'), broek=hexc('#34405a'), schoen=hexc('#f4efe2'))
KYRAN = dict(soort='kyran', huid=KL['huid_k'], shirt=KL['shirt_k'], broek=KL['jeans'], schoen=KL['wit'])
ERA = dict(soort='era', huid=KL['huid_e'], shirt=KL['chiton'], broek=KL['huid_e'], schoen=KL['hout2'])
TELLER = dict(soort='teller', huid=KL['huid_b'], shirt=KL['tuniek'], broek=KL['huid_b'], schoen=KL['hout2'])


def pop(c, x, y, s, st, p=None, t=0.0):
    """Verhaalboek-poppetje. y = voeten. Geeft wereldposities van handen terug."""
    q = dict(kijk=1, armen=((0.12, 0.15), (0.12, 0.15)), benen=(0.0, 0.0), mond='lach', ogen=(0.0, 0.0),
             knip=0.0, wenk=0.0, bob=0.0, hoofd=0.0, zit=False, kniel=0.0, krans=0.0, zweet=0.0, sterren=0.0)
    if p:
        q.update(p)
    kijk = q['kijk']
    c.save()
    c.translate(x, y)
    c.scale(s * kijk, s)
    soort = st['soort']
    lang = soort in ('era',)
    bob = q['bob']
    c.translate(0, bob)
    handen = []
    # benen
    heup = -300 + (110 * q['kniel'])
    for i, side in enumerate((-1, 1)):
        a = q['benen'][i]
        L = 260 - 90 * q['kniel']
        fx, fy = side * 38 + math.sin(a) * L, heup + math.cos(a) * L
        if q['kniel'] and side == 1:
            buis(c, [(side * 38, heup), (side * 38 + 120, heup + 20), (side * 38 + 120, 0)], 46, st['broek'])
            fx, fy = side * 38 + 120, -6
        else:
            buis(c, [(side * 38, heup), (fx, fy - 10)], 46, st['broek'] if soort in ('kyran', 'jay') else st['huid'])
        ell(c, fx + 16, fy - 6, 40, 20)
        om(c, st['schoen'])
    # lijf
    c.move_to(-108, -560)
    c.line_to(108, -560)
    if soort in ('kyran', 'jay'):
        c.line_to(118, heup - 30)
        c.line_to(-118, heup - 30)
    else:
        zoom = -110 if lang else heup + 40
        c.line_to(140, zoom)
        c.line_to(-140, zoom)
    c.close_path()
    om(c, st['shirt'])
    if soort in ('kyran', 'jay'):
        rr(c, -112, heup - 40, 224, 60, 10)
        om(c, st['broek'])
    else:
        rr(c, -116, -420, 232, 28, 6)
        om(c, KL['hout2'])
        rr(c, -16, -424, 32, 36, 4)
        om(c, KL['goud'])
    if soort == 'era':
        c.move_to(-100, -560)
        c.line_to(-40, -560)
        c.line_to(120, -230)
        c.line_to(70, -200)
        c.close_path()
        om(c, KL['blauw'])
    # armen
    for i, side in enumerate((-1, 1)):
        a, b = q['armen'][i]
        sx, sy = side * 100, -540
        ex, ey = sx + side * math.sin(a) * 140, sy + math.cos(a) * 140
        a2 = a + b
        hx, hy = ex + side * math.sin(a2) * 130, ey + math.cos(a2) * 130
        mouw = st['shirt']
        if soort in ('kyran', 'jay'):
            mx, my = sx + side * math.sin(a) * 60, sy + math.cos(a) * 60
            buis(c, [(sx, sy), (ex, ey), (hx, hy)], 40, st['huid'])
            buis(c, [(sx, sy), (mx, my)], 52, mouw)
        else:
            buis(c, [(sx, sy), (ex, ey), (hx, hy)], 42, mouw)
        ell(c, hx, hy, 26, 26)
        om(c, st['huid'])
        handen.append((x + s * kijk * hx, y + s * (hy + bob)))
    if soort == 'jay':                                               # gouden ketting
        c.set_source_rgba(*KL['goud'])
        c.set_line_width(6)
        c.move_to(-40, -556)
        c.curve_to(-30, -480, 30, -480, 40, -556)
        c.stroke()
    # nek + hoofd
    rr(c, -24, -620, 48, 70, 10)
    om(c, st['huid'])
    c.save()
    c.translate(0, -700)
    c.rotate(q['hoofd'])
    _gezicht(c, st, q)
    c.restore()
    c.restore()
    return handen


def _gezicht(c, st, q):
    soort = st['soort']
    if soort == 'era':                                              # grijze baard achter de kin
        c.move_to(-88, -10)
        c.curve_to(-90, 90, -30, 125, 0, 128)
        c.curve_to(30, 125, 90, 90, 88, -10)
        c.close_path()
        om(c, KL['grijs'])
    ell(c, 0, 0, 95, 95)
    om(c, st['huid'])
    if soort == 'jay':                                               # korte, getrimde baard langs de kaak + snor
        c.move_to(-95, -10)
        c.curve_to(-94, 70, -50, 116, 0, 117)
        c.curve_to(50, 116, 94, 70, 95, -10)
        c.curve_to(84, 30, 66, 60, 40, 76)
        c.curve_to(22, 86, -22, 86, -40, 76)
        c.curve_to(-66, 60, -84, 30, -95, -10)
        c.close_path()
        om(c, hexc('#2a1f19'), 5)
        c.move_to(-34, 36)
        c.curve_to(-16, 28, 16, 28, 34, 36)
        c.curve_to(16, 33, -16, 33, -34, 36)
        c.close_path()
        om(c, hexc('#2a1f19'), 3)
    # haar
    if soort == 'jay':
        c.move_to(-98, -10)
        c.curve_to(-104, -60, -90, -100, -60, -112)
        for k in range(7):
            x0 = -60 + k * 20
            c.curve_to(x0 + 4, -140 - 8 * (k % 2), x0 + 16, -138, x0 + 20, -118 + 4 * (k % 3))
        c.curve_to(96, -100, 106, -60, 98, -10)
        c.curve_to(92, -40, 80, -60, 50, -66)
        c.curve_to(20, -60, -20, -70, -50, -64)
        c.curve_to(-80, -60, -92, -40, -98, -10)
        c.close_path()
        om(c, hexc('#1c1512'))
    elif soort == 'kyran':
        c.move_to(-100, 10)
        c.curve_to(-112, -80, -60, -112, 0, -112)
        c.curve_to(60, -112, 112, -80, 100, 10)
        c.curve_to(94, -20, 80, -40, 60, -46)
        c.curve_to(36, -52, 14, -66, 4, -86)
        c.line_to(-4, -86)
        c.curve_to(-14, -66, -36, -52, -60, -46)
        c.curve_to(-80, -40, -94, -20, -100, 10)
        c.close_path()
        om(c, KL['haar_k'])
    elif soort == 'era':
        for side in (-1, 1):
            ell(c, side * 86, -18, 26, 40)
            om(c, KL['grijs'])
        c.set_source_rgba(1, 1, 1, 0.35)
        ell(c, -30, -62, 24, 12)
        c.fill()
        c.move_to(-46, 52)
        c.curve_to(-20, 38, 20, 38, 46, 52)
        c.curve_to(20, 62, -20, 62, -46, 52)
        c.close_path()
        om(c, KL['grijs'], 5)
    elif soort == 'teller':
        c.move_to(-98, -10)
        c.curve_to(-100, -110, 100, -110, 98, -10)
        c.close_path()
        om(c, KL['kap'])
    # ogen
    dx, dy = q['ogen']
    for side in (-1, 1):
        ex, ey = side * 34, -8
        if q['knip'] > 0.5:
            lijn(c, (ex - 16, ey), (ex + 16, ey), 6, OM)
            continue
        r = 22 if q['mond'] != 'oh' else 25
        ell(c, ex, ey, r, r)
        om(c, KL['wit'], 5)
        c.set_source_rgba(*OM)
        ell(c, ex + dx * 8, ey + dy * 8, 10, 10)
        c.fill()
        c.set_source_rgba(1, 1, 1, 1)
        ell(c, ex + dx * 8 - 3, ey + dy * 8 - 4, 3.5, 3.5)
        c.fill()
        w = q['wenk']
        if w:
            lijn(c, (ex - 18, ey - 34 + side * w * 8), (ex + 18, ey - 34 - side * w * 8), 7, OM)
    # wangen
    c.set_source_rgba(*KL['wang'][:3], 0.5)
    for side in (-1, 1):
        ell(c, side * 58, 28, 16, 11)
        c.fill()
    # mond
    m = q['mond']
    my = 50 if soort != 'era' else 66
    c.set_source_rgba(*OM)
    if m == 'lach':
        c.set_line_width(6)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.arc(0, my - 22, 26, 0.25 * PI, 0.75 * PI)
        c.stroke()
    elif m == 'grijns':
        c.move_to(-30, my - 6)
        c.curve_to(-20, my + 26, 20, my + 26, 30, my - 6)
        c.close_path()
        om(c, hexc('#7a2a22'), 5)
        c.rectangle(-22, my - 6, 44, 9)
        c.set_source_rgba(1, 1, 1, 1)
        c.fill()
    elif m in ('open', 'oh'):
        h = 18 if m == 'open' else 13
        ell(c, 0, my, 14 if m == 'oh' else 18, h)
        om(c, hexc('#7a2a22'), 5)
    elif m == 'plat':
        lijn(c, (-18, my), (18, my), 6, OM)
    elif m == 'hmm':
        c.set_line_width(6)
        c.move_to(-18, my + 4)
        c.curve_to(-6, my - 6, 6, my + 8, 18, my - 2)
        c.stroke()
    if q['krans']:                                                   # lauwerkrans (held-intro)
        for side in (-1, 1):
            for k in range(6):
                a = -PI / 2 + side * (0.35 + k * 0.28)
                lx, ly = math.cos(a) * 100, math.sin(a) * 100 - 6
                c.save()
                c.translate(lx, ly)
                c.rotate(a + side * 0.9)
                ell(c, 0, 0, 26 * q['krans'], 11 * q['krans'])
                om(c, KL['goud'] if k % 2 else hexc('#c99a30'), 4)
                c.restore()
    if q['zweet']:
        z = q['zweet']
        c.move_to(104, -60)
        c.curve_to(96, -40, 92, -24, 104, -18)
        c.curve_to(116, -24, 112, -40, 104, -60)
        c.close_path()
        c.save()
        c.translate(0, 30 * (z % 1))
        c.restore()
        om(c, hexc('#9fd6ee'), 4)
    if q['sterren']:
        for k in range(4):
            a = q['sterren'] * 4 + k * PI / 2
            ster(c, math.cos(a) * 120, -120 + math.sin(a) * 34, 22)


def ster(c, x, y, r, kl=None):
    c.move_to(x, y - r)
    for k in range(1, 10):
        a = -PI / 2 + k * PI / 5
        rr_ = r if k % 2 == 0 else r * 0.45
        c.line_to(x + math.cos(a) * rr_, y + math.sin(a) * rr_)
    c.close_path()
    om(c, kl or KL['zon'], 4)


def lopen(t, snel=1.0):
    f = math.sin(t * 7 * snel)
    return dict(benen=(0.35 * f, -0.35 * f), armen=((0.25 - 0.3 * f, 0.2), (0.25 + 0.3 * f, 0.2)),
                bob=-abs(math.cos(t * 7 * snel)) * 10)


# ------------------------------------------------------------------ rekwisieten
def stok(c, x, y, L, hoek=0.0, w=16):
    """Stok van (x,y) (onderkant) omhoog."""
    tx, ty = x + math.sin(hoek) * L, y - math.cos(hoek) * L
    buis(c, [(x, y), (tx, ty)], w, KL['hout'])
    return tx, ty


def schaduw_stok(c, x, y, L, a=0.45):
    if L <= 0:
        return
    c.move_to(x - 6, y)
    c.line_to(x + L, y + 6)
    c.line_to(x + L, y + 18)
    c.line_to(x - 6, y + 12)
    c.close_path()
    c.set_source_rgba(0.35, 0.22, 0.1, a)
    c.fill()


def machine2d(c, x, y, s, t, gloei=1.0, druk=0.0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    rr(c, -110, -40, 220, 40, 10)
    om(c, hexc('#a77a35'))
    rr(c, -40, -330, 80, 290, 10)
    om(c, hexc('#c9973f'))
    for yy in (-120, -220):
        rr(c, -56, yy, 112, 22, 8)
        om(c, hexc('#a77a35'))
    for side in (-1, 1):
        rr(c, side * 120 - 14, -300, 28, 240, 12)
        om(c, hexc('#8fe3e8'))
        c.set_source_rgba(0.6, 1, 1, 0.25 * gloei)
        ell(c, side * 120, -180, 50, 140)
        c.fill()
    rr(c, -100, -420, 200, 100, 14)
    om(c, hexc('#c9973f'))
    rr(c, -76, -400, 80, 50, 6)
    om(c, hexc('#203a28'), 5)
    for k in range(3):
        h = 12 + 16 * abs(math.sin(t * 3 + k))
        c.rectangle(-66 + k * 22, -358 - h, 14, h)
        c.set_source_rgba(0.4, 1, 0.5, 1)
        c.fill()
    ell(c, 50, -375, 22, 22)
    om(c, KL['wit'], 5)
    g = cairo.RadialGradient(0, -440, 10, 0, -440, 160)
    g.add_color_stop_rgba(0, 1, 0.3, 0.2, 0.5 * gloei)
    g.add_color_stop_rgba(1, 1, 0.3, 0.2, 0)
    c.set_source(g)
    c.arc(0, -440, 160, 0, 2 * PI)
    c.fill()
    c.move_to(-70, -420 + 10 * druk)
    c.curve_to(-70, -490 + 30 * druk, 70, -490 + 30 * druk, 70, -420 + 10 * druk)
    c.close_path()
    om(c, hexc('#d6382c'))
    c.restore()


def palm(c, x, y, s, t=0.0, seed=0):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.move_to(-14, 0)
    c.curve_to(-20, -200, 10, -350, 30, -440)
    c.line_to(50, -440)
    c.curve_to(30, -350, 14, -200, 14, 0)
    c.close_path()
    om(c, KL['stam'])
    for k in range(7):
        a = -PI / 2 + (k - 3) * 0.45 + 0.04 * math.sin(t * 1.5 + k + seed)
        L = 190 - abs(k - 3) * 12
        ex, ey = 40 + math.cos(a) * L, -440 + math.sin(a) * L * 0.75 + abs(k - 3) * 22
        c.move_to(40, -440)
        c.curve_to(40 + math.cos(a) * L * 0.5, -470 + math.sin(a) * L * 0.4, ex - math.cos(a) * 10, ey - 30, ex, ey)
        c.curve_to(ex - math.cos(a) * 40, ey - 10, 40 + math.cos(a) * L * 0.4, -430 + math.sin(a) * L * 0.3, 40, -440)
        c.close_path()
        om(c, KL['palm'] if k % 2 else KL['palm2'], 5)
    c.restore()


def zon(c, x, y, r, a=1.0):
    g = cairo.RadialGradient(x, y, r * 0.5, x, y, r * 3)
    g.add_color_stop_rgba(0, 1, 0.95, 0.75, 0.6 * a)
    g.add_color_stop_rgba(1, 1, 0.95, 0.75, 0)
    c.set_source(g)
    c.arc(x, y, r * 3, 0, 2 * PI)
    c.fill()
    ell(c, x, y, r, r)
    c.set_source_rgba(*KL['zon'][:3], a)
    c.fill()


def lucht(c, y1=1300, a='lucht1', b='lucht2'):
    g = cairo.LinearGradient(0, 0, 0, y1)
    g.add_color_stop_rgba(0, *KL[a])
    g.add_color_stop_rgba(1, *KL[b])
    c.set_source(g)
    c.paint()


def wolk(c, x, y, s):
    for dx, dy, r in ((0, 0, 50), (55, -20, 60), (115, 0, 48), (60, 18, 52)):
        ell(c, x + dx * s, y + dy * s, r * s, r * s * 0.8)
    c.set_source_rgba(1, 0.99, 0.95, 0.85)
    c.fill()


# ------------------------------------------------------------------ achtergronden (gecachet)
_BG = {}


def bg(naam, fn):
    if naam not in _BG:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        c = cairo.Context(s)
        c.set_antialias(cairo.ANTIALIAS_GOOD)
        fn(c)
        _BG[naam] = s
    return _BG[naam]


def plak(c, s, zoom=1.0, fx=540, fy=960, dx=0.0, dy=0.0):
    c.save()
    c.translate(fx + dx, fy + dy)
    c.scale(zoom, zoom)
    c.translate(-fx, -fy)
    c.set_source_surface(s, 0, 0)
    c.paint()
    c.restore()


def camera(c, zoom=1.0, fx=540, fy=960, dx=0.0, dy=0.0):
    c.translate(fx + dx, fy + dy)
    c.scale(zoom, zoom)
    c.translate(-fx, -fy)


GY = 1540


def _schuur(c):
    c.set_source_rgba(*hexc('#7a5536'))
    c.paint()
    for k in range(0, W, 120):
        rr(c, k, -20, 120, GY + 20, 4)
        om(c, hexc('#8d6442') if (k // 120) % 2 else hexc('#82603f'), 5)
    rr(c, 60, 520, 300, 260, 10)
    om(c, hexc('#cfe3e6'))
    lijn(c, (210, 520), (210, 780), 7, OM)
    lijn(c, (60, 650), (360, 650), 7, OM)
    rr(c, 600, 700, 420, 26, 6)
    om(c, KL['hout2'])
    for k, kl in enumerate(('#c0473a', '#4f6fa3', '#d6a945', '#6f8a4a')):
        rr(c, 630 + k * 95, 600, 70, 100, 8)
        om(c, hexc(kl))
    c.rectangle(0, GY, W, H - GY)
    om(c, hexc('#6a4a30'))
    for k in range(6):
        lijn(c, (0, GY + 60 + k * 70), (W, GY + 60 + k * 70), 5, OM)


def _pharos(c, x, y, s):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    for (w, h, y0) in ((140, 200, 0), (100, 160, -200), (70, 120, -360)):
        c.rectangle(-w / 2, y0 - h, w, h)
        om(c, KL['steen'], 5)
    zon(c, 0, -500, 20, 0.9)
    c.restore()


def _alexandrie(c):
    lucht(c, 1350)
    zon(c, 860, 240, 60, 0.9)
    wolk(c, 120, 520, 1.0)
    wolk(c, 760, 400, 0.8)
    c.rectangle(0, 1250, W, 200)
    om(c, KL['water'], 5)
    for k in range(8):
        lijn(c, (40 + k * 130, 1300 + (k % 3) * 30), (100 + k * 130, 1300 + (k % 3) * 30), 5, KL['water2'])
    _pharos(c, 160, 1270, 0.9)
    # bibliotheek
    bx, by = 560, 1380
    c.rectangle(bx - 330, by - 420, 660, 420)
    om(c, KL['steen'])
    c.move_to(bx - 370, by - 420)
    c.line_to(bx, by - 600)
    c.line_to(bx + 370, by - 420)
    c.close_path()
    om(c, KL['steen2'])
    c.move_to(bx - 250, by - 440)
    c.line_to(bx, by - 560)
    c.line_to(bx + 250, by - 440)
    c.close_path()
    om(c, hexc('#d9c89e'), 5)
    rr(c, bx - 360, by - 440, 720, 34, 4)
    om(c, KL['steen2'])
    for k in range(7):
        x = bx - 290 + k * 97
        rr(c, x - 24, by - 400, 48, 360, 6)
        om(c, KL['wit'], 5)
        for j in range(3):
            lijn(c, (x - 10 + j * 10, by - 390), (x - 10 + j * 10, by - 50), 3, KL['steen2'])
    rr(c, bx - 60, by - 260, 120, 220, 50)
    om(c, hexc('#5a3e2b'))
    for k in range(3):
        c.rectangle(bx - 380 + k * 15, by - 40 + k * 20, 760 - k * 30, 20)
        om(c, KL['steen2'], 5)
    tekst(c, 'ΒΙΒΛΙΟΘΗΚΗ', bx, by - 465, 26, OM)
    # grond
    c.rectangle(-20, 1430, W + 40, H)
    om(c, KL['zand'])
    rng = np.random.default_rng(3)
    for _ in range(40):
        x, y = rng.uniform(0, W), rng.uniform(1480, H)
        ell(c, x, y, rng.uniform(30, 60), rng.uniform(8, 14))
        c.set_source_rgba(*KL['zand2'][:3], 0.6)
        c.fill()
    palm(c, 940, 1460, 1.1, 0, 1)
    palm(c, 70, 1470, 0.9, 0, 2)


def _plein(c):
    """Zanderig plein in Alexandrië (voor de stok-scènes)."""
    lucht(c, 1300)
    wolk(c, 680, 520, 0.9)
    c.rectangle(0, 1150, W, 120)
    om(c, KL['water'], 5)
    _pharos(c, 900, 1170, 0.55)
    for k, x in enumerate((60, 260, 420)):
        c.rectangle(x, 1000 - k * 40, 150, 200 + k * 40)
        om(c, KL['steen'], 5)
        c.rectangle(x + 50, 1080 - k * 40, 40, 50)
        om(c, hexc('#5a3e2b'), 5)
    c.rectangle(-20, 1200, W + 40, H)
    om(c, KL['zand'])
    rng = np.random.default_rng(5)
    for _ in range(45):
        x, y = rng.uniform(0, W), rng.uniform(1260, H)
        ell(c, x, y, rng.uniform(30, 70), rng.uniform(8, 16))
        c.set_source_rgba(*KL['zand2'][:3], 0.55)
        c.fill()
    palm(c, 1000, 1240, 0.8, 0, 3)
    # marktkraampje met gestreepte luifel + potten
    c.rectangle(640, 1080, 26, 150)
    om(c, KL['hout2'], 5)
    c.rectangle(860, 1080, 26, 150)
    om(c, KL['hout2'], 5)
    for k in range(5):
        c.move_to(620 + k * 54, 1060)
        c.line_to(674 + k * 54, 1060)
        c.line_to(674 + k * 54, 1110)
        c.curve_to(660 + k * 54, 1125, 634 + k * 54, 1125, 620 + k * 54, 1110)
        c.close_path()
        om(c, KL['rood'] if k % 2 else KL['wit'], 5)
    rr(c, 630, 1170, 270, 50, 8)
    om(c, KL['hout'], 5)
    for k, kl in enumerate((KL['goud'], KL['palm'], KL['rood'])):
        ell(c, 690 + k * 70, 1160, 26, 18)
        om(c, kl, 4)
    for x, s_ in ((90, 1.0), (180, 0.8)):
        c.move_to(x - 40 * s_, 1290)
        c.curve_to(x - 60 * s_, 1220, x - 30 * s_, 1190, x - 20 * s_, 1180)
        c.line_to(x + 20 * s_, 1180)
        c.curve_to(x + 30 * s_, 1190, x + 60 * s_, 1220, x + 40 * s_, 1290)
        c.close_path()
        om(c, hexc('#c27a4a'), 5)


def _bieb_binnen(c):
    c.set_source_rgba(*hexc('#c9a978'))
    c.paint()
    for col in range(5):
        x = 40 + col * 205
        rr(c, x, 300, 190, 1050, 8)
        om(c, hexc('#8a6440'))
        for row in range(9):
            for j in range(3):
                cx, cy = x + 35 + j * 60, 350 + row * 110
                ell(c, cx, cy, 24, 24)
                om(c, hexc('#efe0bd') if (row + j + col) % 3 else hexc('#d9c08a'), 4)
                ell(c, cx, cy, 8, 8)
                c.set_source_rgba(*hexc('#a07a4a'))
                c.fill()
    c.rectangle(-20, 1400, W + 40, H)
    om(c, hexc('#b08a5a'))
    rr(c, 300, 1300, 600, 40, 8)
    om(c, KL['hout'])
    for x in (340, 840):
        c.rectangle(x, 1340, 26, 200)
        om(c, KL['hout2'])


def _woestijn(c):
    lucht(c, 1250, 'lucht1', 'lucht2')
    for k, (y, kl) in enumerate(((1150, KL['zand2']), (1230, KL['zand']))):
        c.move_to(-20, H)
        c.line_to(-20, y)
        for x in range(0, W + 80, 80):
            c.line_to(x, y + math.sin(x * 0.006 + k * 2) * 40)
        c.line_to(W + 20, H)
        c.close_path()
        om(c, kl)
    palm(c, 120, 1220, 0.6, 0, 4)
    palm(c, 960, 1250, 0.7, 0, 5)


def _put(c):
    """Doorsnede van de put in Syene."""
    _woestijn(c)
    # dwarsdoorsnede grond
    c.rectangle(-20, 1420, W + 40, H)
    om(c, KL['zand2'])
    for k in range(5):
        lijn(c, (0, 1520 + k * 90), (W, 1520 + k * 90 + (k % 2) * 20), 5, KL['zand3'])
    c.rectangle(440, 1380, 200, 560)
    om(c, hexc('#5a4430'))
    c.rectangle(450, 1800, 180, 140)
    om(c, KL['water'], 5)
    for side in (-1, 1):
        rr(c, 540 + side * 125 - 32, 1300, 64, 140, 8)
        om(c, KL['steen'])
    lijn(c, (440, 1300), (440, 1200), 12, KL['hout2'])
    lijn(c, (640, 1300), (640, 1200), 12, KL['hout2'])
    lijn(c, (420, 1200), (660, 1200), 14, KL['hout2'])


def _perkament(c):
    c.set_source_rgba(*KL['papier'])
    c.paint()
    rng = np.random.default_rng(9)
    for _ in range(30):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(80, 260)
        g = cairo.RadialGradient(x, y, 0, x, y, r)
        g.add_color_stop_rgba(0, *KL['papier2'][:3], 0.45)
        g.add_color_stop_rgba(1, *KL['papier2'][:3], 0)
        c.set_source(g)
        c.arc(x, y, r, 0, 2 * PI)
        c.fill()
    rr(c, 40, 40, W - 80, H - 80, 30)
    c.set_source_rgba(*OM)
    c.set_line_width(6)
    c.stroke()


def _nijl(c):
    lucht(c, 1100)
    wolk(c, 200, 420, 0.8)
    c.rectangle(-20, 1050, W + 40, H)
    om(c, KL['zand'])
    c.move_to(-20, 1100)
    c.curve_to(300, 1080, 700, 1130, W + 20, 1090)
    c.line_to(W + 20, 1180)
    c.curve_to(700, 1220, 300, 1170, -20, 1190)
    c.close_path()
    om(c, KL['water'])
    for k in range(6):
        palm(c, 80 + k * 190, 1100 + (k % 2) * 20, 0.45, 0, k)


# ------------------------------------------------------------------ wereldbol & effecten
CONTINENTEN = [
    ('#c8b26a', [(-17, 21), (-10, 30), (-5, 36), (10, 37), (20, 32), (32, 31), (35, 28), (43, 12), (51, 12), (42, -1),
                 (40, -15), (35, -25), (20, -35), (18, -30), (12, -17), (9, -1), (9, 4), (-8, 4), (-15, 10)]),
    ('#86a85a', [(-10, 36), (-9, 43), (-2, 44), (-5, 48), (2, 51), (8, 54), (10, 58), (5, 62), (15, 69), (28, 71),
                 (40, 67), (45, 60), (40, 45), (28, 41), (26, 38), (22, 37), (15, 38), (12, 44), (8, 44), (3, 42),
                 (-5, 36)]),
    ('#9aa85e', [(28, 41), (36, 36), (35, 30), (44, 13), (52, 17), (60, 22), (67, 25), (73, 20), (77, 8), (80, 15),
                 (88, 22), (92, 21), (98, 16), (103, 1), (105, 10), (109, 20), (121, 30), (122, 40), (130, 43),
                 (141, 52), (160, 60), (180, 66), (170, 70), (140, 73), (100, 78), (70, 73), (60, 68), (45, 67),
                 (40, 45)]),
    ('#86a85a', [(-168, 66), (-160, 59), (-140, 60), (-125, 49), (-124, 40), (-117, 33), (-110, 23), (-105, 20),
                 (-95, 16), (-87, 13), (-83, 9), (-77, 8), (-82, 10), (-87, 21), (-90, 21), (-97, 25), (-97, 28),
                 (-90, 30), (-82, 25), (-80, 32), (-76, 38), (-70, 42), (-66, 45), (-60, 47), (-56, 52), (-62, 58),
                 (-75, 62), (-80, 70), (-95, 72), (-120, 70), (-140, 70), (-160, 71)]),
    ('#7fa356', [(-77, 8), (-72, 12), (-62, 10), (-50, 0), (-35, -6), (-39, -14), (-48, -26), (-58, -38), (-65, -41),
                 (-68, -52), (-73, -50), (-71, -30), (-71, -18), (-81, -6), (-80, 0)]),
    ('#c8a86a', [(114, -22), (122, -17), (130, -12), (137, -12), (142, -11), (146, -19), (153, -26), (150, -37),
                 (141, -38), (130, -31), (115, -34)]),
    ('#eef3ee', [(-55, 60), (-45, 60), (-20, 70), (-20, 80), (-60, 82), (-70, 76), (-55, 68)]),
]
WOLKEN = [(-30, 45), (10, 55), (60, 50), (95, 35), (150, 40), (-120, 45), (-60, -35), (20, -45), (80, -40),
          (140, -10), (-150, 10), (-20, 5), (110, 5)]


def _proj(lon, lat, lon0, lat0):
    l, p = math.radians(lon), math.radians(lat)
    l0, p0 = math.radians(lon0), math.radians(lat0)
    x = math.cos(p) * math.sin(l - l0)
    y = math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(l - l0)
    z = math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(l - l0)
    return x, -y, z


def aarde_punt(lon, lat, cx, cy, R, lon0, lat0):
    x, y, z = _proj(lon, lat, lon0, lat0)
    return cx + x * R, cy + y * R, z


def aarde_bol(c, cx, cy, R, lon0=25.0, lat0=18.0, gloed=1.0):
    """Mooie, ronde aarde: oceaan-verloop, continenten (orthografisch), wolken, nachtkant, glans, atmosfeer."""
    g = cairo.RadialGradient(cx, cy, R * 0.92, cx, cy, R * 1.32)
    g.add_color_stop_rgba(0, 0.6, 0.85, 1.0, 0.65 * gloed)
    g.add_color_stop_rgba(1, 0.6, 0.85, 1.0, 0)
    c.set_source(g)
    c.arc(cx, cy, R * 1.32, 0, 2 * PI)
    c.fill()
    g = cairo.RadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.05, cx, cy, R)
    g.add_color_stop_rgba(0, *hexc('#8fd0dc')[:3], 1)
    g.add_color_stop_rgba(0.6, *hexc('#4d97b4')[:3], 1)
    g.add_color_stop_rgba(1, *hexc('#2c6386')[:3], 1)
    c.set_source(g)
    c.arc(cx, cy, R, 0, 2 * PI)
    c.fill()
    c.save()
    c.arc(cx, cy, R, 0, 2 * PI)
    c.clip()
    for kl, pts in CONTINENTEN:
        dicht = []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            for k in range(4):
                f = k / 4
                dicht.append((mix(a[0], b[0], f), mix(a[1], b[1], f)))
        pr = [_proj(lo, la, lon0, lat0) for lo, la in dicht]
        if max(p[2] for p in pr) < 0:
            continue
        for i, (x, y, z) in enumerate(pr):
            if z < 0:
                n = math.hypot(x, y) or 1
                x, y = x / n, y / n
            (c.move_to if i == 0 else c.line_to)(cx + x * R, cy + y * R)
        c.close_path()
        c.set_source_rgba(*hexc(kl))
        c.fill_preserve()
        c.set_source_rgba(*OM[:3], 0.8)
        c.set_line_width(max(2.0, R / 110))
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.stroke()
    for k, (lo, la) in enumerate(WOLKEN):
        x, y, z = _proj(lo + 8 * math.sin(k), la, lon0 - 6, lat0)
        if z > 0.05:
            c.save()
            c.translate(cx + x * R, cy + y * R)
            c.scale(1, max(0.25, z))
            ell(c, 0, 0, R * 0.16, R * 0.05)
            ell(c, R * 0.08, -R * 0.03, R * 0.09, R * 0.045)
            c.set_source_rgba(1, 1, 1, 0.55 * z)
            c.fill()
            c.restore()
    g = cairo.LinearGradient(cx - R * 0.7, cy - R * 0.7, cx + R * 0.9, cy + R * 0.9)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(0.55, 0.05, 0.05, 0.2, 0.0)
    g.add_color_stop_rgba(1, 0.05, 0.04, 0.18, 0.6)
    c.set_source(g)
    c.paint()
    g = cairo.RadialGradient(cx - R * 0.4, cy - R * 0.45, 0, cx - R * 0.4, cy - R * 0.45, R * 0.6)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.35)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(g)
    c.paint()
    c.restore()
    c.arc(cx, cy, R, 0, 2 * PI)
    c.set_source_rgba(*OM)
    c.set_line_width(max(4.0, R / 50))
    c.stroke()


def ruimte(c, u, seed=4):
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgba(0, *hexc('#1b1730')[:3], 1)
    g.add_color_stop_rgba(1, *hexc('#3a2a3e')[:3], 1)
    c.set_source(g)
    c.paint()
    rng = np.random.default_rng(seed)
    for k in range(140):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(1.2, 3.6)
        a = 0.45 + 0.55 * abs(math.sin(u * rng.uniform(1, 4) + k))
        c.set_source_rgba(1, 0.96, 0.85, a)
        c.arc(x, y, r, 0, 2 * PI)
        c.fill()
    for k in range(5):
        ster(c, rng.uniform(60, W - 60), rng.uniform(100, H - 100), 9 + 4 * abs(math.sin(u * 2 + k)),
             (1, 0.95, 0.8, 1))


def stralen(c, x, y, u, n=16, kl1='#f2b450', kl2='#e98a3a', snel=0.25):
    """Draaiende zonnestralen (held-intro / triomf)."""
    c.save()
    c.set_source_rgba(*hexc(kl2))
    c.paint()
    c.translate(x, y)
    c.rotate(u * snel)
    for k in range(n):
        a = 2 * PI * k / n
        c.move_to(0, 0)
        c.arc(0, 0, 2400, a, a + PI / n)
        c.close_path()
    c.set_source_rgba(*hexc(kl1))
    c.fill()
    c.restore()
    g = cairo.RadialGradient(x, y, 0, x, y, 700)
    g.add_color_stop_rgba(0, 1, 0.97, 0.85, 0.9)
    g.add_color_stop_rgba(1, 1, 0.97, 0.85, 0)
    c.set_source(g)
    c.paint()


def stof(c, u, n=40, x0=0, y0=0, w=W, h=H, a=0.6, seed=7, op=1.0):
    rng = np.random.default_rng(seed)
    for k in range(n):
        x = (rng.uniform(x0, x0 + w) + u * rng.uniform(-20, 20)) % W
        y = (rng.uniform(y0, y0 + h) - u * rng.uniform(10, 40) * op) % H
        r = rng.uniform(2, 6)
        c.set_source_rgba(1, 0.95, 0.8, a * (0.4 + 0.6 * abs(math.sin(u * 2 + k))))
        c.arc(x, y, r, 0, 2 * PI)
        c.fill()


def stofwolk(c, x, y, t, n=10, seed=3, groot=1.0):
    """Stofexplosie bij een klap (t = tijd sinds klap)."""
    if t < 0 or t > 1.2:
        return
    rng = np.random.default_rng(seed)
    for k in range(n):
        a = PI + rng.uniform(-0.1, PI + 0.1)
        v = rng.uniform(150, 420) * groot
        f = 1 - math.exp(-t * 5)
        px, py = x + math.cos(a) * v * f, y + math.sin(a) * v * f * 0.45
        r = rng.uniform(30, 60) * groot * (0.6 + f)
        ell(c, px, py, r, r * 0.8)
        c.set_source_rgba(*KL['zand2'][:3], 0.85 * (1 - t / 1.2))
        c.fill()


def schud(c, t, sterkte=18, duur=0.35):
    if 0 <= t < duur:
        k = (1 - t / duur) * sterkte
        c.translate(math.sin(t * 90) * k, math.cos(t * 77) * k)


def boot(c, x, y, s, t):
    c.save()
    c.translate(x, y + math.sin(t * 2) * 4)
    c.scale(s, s)
    c.move_to(-90, 0)
    c.line_to(90, 0)
    c.line_to(60, 34)
    c.line_to(-60, 34)
    c.close_path()
    om(c, KL['hout'], 5)
    lijn(c, (0, 0), (0, -150), 7, OM)
    c.move_to(6, -140)
    c.curve_to(70, -110, 70, -40, 6, -16)
    c.close_path()
    om(c, KL['wit'], 5)
    c.restore()


def vogels(c, u, x, y, n=3):
    c.set_source_rgba(*OM)
    c.set_line_width(5)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(n):
        bx, by = x + u * 60 + k * 70, y + k * 30 + math.sin(u * 2 + k) * 10
        f = math.sin(u * 9 + k * 2) * 12
        c.move_to(bx - 22, by - f)
        c.curve_to(bx - 10, by - 14, bx - 4, by - 6, bx, by)
        c.curve_to(bx + 4, by - 6, bx + 10, by - 14, bx + 22, by - f)
        c.stroke()


def ballon(c, s, x, y, t, staart=(0, 0), size=50, maxw=640):
    """Spraakballon voor Kyrans eigen zinnen."""
    if t < 0:
        return
    sc = terug(t / 0.25)
    regels = _regels(c, s, size, maxw)
    c.select_font_face(TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    bw = max(c.text_extents(r).x_advance for r in regels) + 80
    bh = len(regels) * size * 1.15 + 60
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    c.move_to(-30, bh / 2 - 6)
    c.line_to(staart[0], staart[1])
    c.line_to(30, bh / 2 - 6)
    c.close_path()
    om(c, KL['wit'], 6)
    rr(c, -bw / 2, -bh / 2, bw, bh, 40)
    om(c, KL['wit'], 6)
    c.move_to(-30, bh / 2 - 6)
    c.line_to(30, bh / 2 - 6)
    c.set_source_rgba(*KL['wit'])
    c.set_line_width(10)
    c.stroke()
    for i, r in enumerate(regels):
        ry = (i - (len(regels) - 1) / 2) * size * 1.15
        tekst(c, r, 0, ry, size, OM)
    c.restore()


def portaal(c, x, y, t, R=520):
    """Tijdmachine-draaikolk."""
    if t <= 0:
        return
    a = sm(t / 0.5)
    c.save()
    c.translate(x, y)
    c.rotate(t * 6)
    for k in range(14):
        r = R * a * (1 - k / 14)
        c.arc(0, 0, max(r, 1), k * 0.6, k * 0.6 + PI * 1.3)
        c.set_source_rgba(*(hexc('#8fe3e8')[:3] if k % 2 else hexc('#f6d77a')[:3]), 0.85)
        c.set_line_width(26)
        c.stroke()
    c.restore()


def label(c, s, x, y, t, size=40, kl=None, hoek=0.0):
    """Etiket/sticker dat inplopt."""
    if t < 0:
        return
    sc = terug(t / 0.25)
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.scale(sc, sc)
    c.select_font_face(TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    w = c.text_extents(s).x_advance + 50
    h = size + 34
    rr(c, -w / 2 + 6, -h / 2 + 8, w, h, h / 2)
    c.set_source_rgba(0.2, 0.12, 0.05, 0.35)
    c.fill()
    rr(c, -w / 2, -h / 2, w, h, h / 2)
    om(c, kl or KL['papier'], 6)
    tekst(c, s, 0, 0, size, OM)
    c.restore()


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
        if nr > 1:                                                   # korte 'punch-in' bij elke knip
            camera(c, 1 + 0.07 * (1 - sm(u / 0.22)))
        getattr(self, f's{nr}')(c, u, self.d[nr - 1])
        c.restore()
        return s

    # 1 — de hook: ruimte → inzoomen op Egypte → BAM, stok in het zand
    def s1(self, c, u, d):
        tp = self.e(1, 'planet', 0.38)
        tw = self.e(1, 'with', 0.55)
        ts = self.e(1, 'stick', 0.77)
        lon0 = 5 + u * 9
        if u < tw:
            ruimte(c, u)
            duik = sm((u - (tw - 0.45)) / 0.45)
            z = mix(1.0, 1.1, u / tw) * (1 + 7 * duik ** 2)
            ax, ay, _ = aarde_punt(30, 31, 540, 1000, 430, lon0, 18)
            c.save()
            camera(c, z, mix(540, ax, duik), mix(1000, ay, duik))
            aarde_bol(c, 540, 1000, 430, lon0, 18)
            if u > tp - 0.2:                                         # pulserende stip: Alexandrië
                f = (u - tp + 0.2) % 0.9
                c.set_source_rgba(*KL['rood'][:3], 1)
                c.arc(ax, ay, 12, 0, 2 * PI)
                c.fill()
                c.set_source_rgba(*KL['rood'][:3], 1 - f / 0.9)
                c.set_line_width(5)
                c.arc(ax, ay, 12 + f * 70, 0, 2 * PI)
                c.stroke()
            c.restore()
            afwerking(c, 0.12, 0.4)
            flits(c, sm((u - tw + 0.12) / 0.12))
            titel(c, 'HE MEASURED THE ENTIRE PLANET', u - 0.15, y=300)
            return
        v = u - tw
        c.save()
        schud(c, u - ts, 24, 0.4)
        camera(c, mix(1.12, 1.0, sm(v / 0.6)), 540, 1300)
        stralen(c, 540, 1050, u, 18, '#f3c56a', '#eaa24c')
        c.save()
        c.set_source_rgba(1, 1, 1, 0)
        c.restore()
        # zandduin onder hem
        c.move_to(-50, H)
        c.line_to(-50, 1420)
        c.curve_to(300, 1340, 780, 1340, W + 50, 1420)
        c.line_to(W + 50, H)
        c.close_path()
        om(c, KL['zand'])
        val = sm((u - ts + 0.18) / 0.18)                             # stok valt uit de lucht
        sy = mix(-600, 1520, val)
        if u > ts:
            schaduw_stok(c, 660, 1520, 220, 0.5)
        stok(c, 660, sy, 360, 0, 20)
        stofwolk(c, 660, 1520, u - ts, 12, 3, 1.1)
        h = pop(c, 400, 1560, 1.05, ERA, dict(armen=((0.2, 0.2), (2.4 if u < ts else 1.3, -0.4 if u < ts else -0.6)),
                                              mond='grijns', ogen=(0.6, -0.3), wenk=0.6, krans=1.0,
                                              bob=math.sin(u * 3) * 3), u)
        c.restore()
        afwerking(c, 0.18)
        flits(c, 1 - v / 0.2)
        titel(c, '…WITH A STICK', u - ts, y=300, size=100)

    # 2 — eerste keer bij de knop
    def s2(self, c, u, d):
        tu = self.e(2, 'until', 0.62)
        z = mix(1.0, 1.25, sm(u / d))
        c.save()
        camera(c, z, 560, 1250)
        plak(c, bg('schuur', _schuur))
        machine2d(c, 720, GY + 10, 1.25, u, 0.6 + 0.4 * math.sin(u * 6), 0)
        # waarschuwingsbord
        c.save()
        c.translate(760, GY - 790)
        c.rotate(0.06 * math.sin(u * 3))
        lijn(c, (-90, -50), (0, -110), 5, OM)
        lijn(c, (90, -50), (0, -110), 5, OM)
        rr(c, -190, -50, 380, 100, 14)
        om(c, hexc('#f3d34a'), 6)
        tekst(c, "DON'T TOUCH", 0, 2, 44, OM)
        c.restore()
        tril = math.sin(u * 40) * 4
        arm = mix(1.2, 2.0, sm(u / d)) + 0.03 * math.sin(u * 30)
        pop(c, 360, GY + 20, 1.0, KYRAN, dict(armen=((0.1, 0.2), (arm, -0.5)), mond='hmm' if u < tu else 'grijns',
                                              ogen=(1, -0.6) if (u % 1.4) < 0.9 else (-0.6, 0), wenk=-0.5 if u < tu else 0.6,
                                              zweet=u * 1.3, bob=tril * 0.3), u)
        c.restore()
        afwerking(c, 0.18, 0.65)
        titel(c, 'HE HAD NEVER PRESSED IT' if u < tu else '…UNTIL TODAY', u - 0.1 if u < tu else u - tu)

    # 3 — "What's the worst that could happen?" → druk → draaikolk
    def s3(self, c, u, d):
        tdruk = d * 0.68
        druk = sm((u - tdruk) / 0.1)
        c.save()
        schud(c, u - tdruk, 22, 0.6)
        plak(c, bg('schuur', _schuur), 1.25, 560, 1250)
        c.save()
        camera(c, 1.25, 560, 1250)
        machine2d(c, 720, GY + 10, 1.25, u, 1.0, druk)
        pop(c, 360, GY + 20, 1.0, KYRAN, dict(armen=((0.1, 0.2), (mix(2.0, 2.15, druk), mix(-0.5, -0.2, druk))),
                                              mond='grijns' if u < tdruk else 'oh', ogen=(-1, -0.2) if u < tdruk else (0, -0.8),
                                              wenk=0.6), u)
        c.restore()
        portaal(c, 640, 1000, u - tdruk, 900)
        c.restore()
        afwerking(c, 0.18)
        ballon(c, "WHAT'S THE WORST THAT COULD HAPPEN?", 560, 520, u - 0.05, (-120, 230), 50, 760)
        flits(c, sm((u - d + 0.18) / 0.18))

    # 4 — Alexandrië: Kyran valt uit de lucht
    def s4(self, c, u, d):
        z = mix(1.0, 1.08, u / d)
        land = 0.45
        c.save()
        schud(c, u - land, 16, 0.3)
        camera(c, z, 540, 1300)
        plak(c, bg('alex', _alexandrie))
        boot(c, 820 - u * 30, 1300, 0.55, u)
        boot(c, 420 + u * 20, 1330, 0.4, u + 1)
        vogels(c, u, 560, 520)
        f = cl(u / land)
        ky = mix(-300, 1720, f * f) if u < land else 1720
        stofwolk(c, 300, 1720, u - land, 8, 5, 0.7)
        kijk = 1 if (u % 1.6) < 0.8 else -1
        pop(c, 300, ky, 0.9, KYRAN, dict(mond='oh', ogen=(0.6 * kijk, -0.6), armen=((2.6, 0.2), (2.6, 0.2)) if u < land
                                         else ((0.5, 0.4), (0.5, 0.4)), sterren=u if u > land and u < land + 1.2 else 0), u)
        c.restore()
        afwerking(c)
        flits(c, 1 - u / 0.25)
        titel(c, 'ALEXANDRIA, 240 BC', u - 0.15)

    # 5 — de deuren gaan open
    def s5(self, c, u, d):
        to = self.e(5, 'doors', 0.3)
        o = sm((u - to) / 0.9)
        z = mix(1.0, 1.15, sm(u / d))
        c.save()
        camera(c, z, 540, 1150)
        c.set_source_rgba(*hexc('#3b2a1e'))
        c.paint()
        # muur + boog
        for k in range(0, W, 140):
            rr(c, k, 0, 140, 1500, 4)
            om(c, hexc('#5a4030') if (k // 140) % 2 else hexc('#523a2b'), 5)
        dx, dy, dw, dh = 540, 1500, 460, 900
        c.move_to(dx - dw / 2 - 40, dy)
        c.line_to(dx - dw / 2 - 40, dy - dh + 150)
        c.curve_to(dx - dw / 2 - 40, dy - dh - 90, dx + dw / 2 + 40, dy - dh - 90, dx + dw / 2 + 40, dy - dh + 150)
        c.line_to(dx + dw / 2 + 40, dy)
        c.close_path()
        om(c, KL['steen2'])
        # licht achter de deur
        c.save()
        c.rectangle(dx - dw / 2, dy - dh, dw, dh)
        c.clip()
        g = cairo.RadialGradient(dx, dy - dh / 2, 10, dx, dy - dh / 2, 600)
        g.add_color_stop_rgba(0, 1, 0.98, 0.88, 1)
        g.add_color_stop_rgba(1, 1, 0.85, 0.55, 1)
        c.set_source(g)
        c.paint()
        # silhouet
        if o > 0.1:
            c.push_group()
            pop(c, dx, dy - 10, 0.95, ERA, dict(armen=((0.3, 0.1), (0.3, 0.1))), u)
            ptn = c.pop_group()
            c.set_source_rgba(0.18, 0.1, 0.06, 0.95 * cl((o - 0.1) * 2))
            c.mask(ptn)
        # deuren
        for side in (-1, 1):
            bw = dw / 2 * (1 - 0.92 * o)
            x0 = dx - dw / 2 if side < 0 else dx + dw / 2 - bw
            c.rectangle(x0, dy - dh, bw, dh)
            om(c, KL['hout2'])
            for k in range(4):
                c.rectangle(x0 + 16, dy - dh + 30 + k * 220, max(bw - 32, 1), 180)
                c.set_source_rgba(*OM[:3], 0.4)
                c.set_line_width(5)
                c.stroke()
        c.restore()
        # lichtbundels naar buiten
        if o > 0:
            c.save()
            c.set_operator(cairo.OPERATOR_ADD)
            for k in range(7):
                a = -0.9 + k * 0.3
                c.move_to(dx - dw / 2 * o, dy)
                c.line_to(dx + math.sin(a) * 1800, dy + math.cos(a) * 900)
                c.line_to(dx + math.sin(a + 0.12) * 1800, dy + math.cos(a + 0.12) * 900)
                c.line_to(dx + dw / 2 * o, dy)
                c.close_path()
                c.set_source_rgba(0.5, 0.4, 0.2, 0.12 * o)
                c.fill()
            c.restore()
        c.rectangle(-20, dy, W + 40, H)
        om(c, hexc('#6a4c34'))
        stof(c, u, 50, 200, 500, 700, 1100, 0.7 * o, 11)
        pop(c, 180, 1880, 1.1, KYRAN, dict(kijk=1, mond='oh', ogen=(1, -0.4), armen=((0.4, 0.4), (0.4, 0.4))), u)
        c.restore()
        afwerking(c, 0.15, 0.7)

    # 6 — held-intro: ERATOSTHENES
    def s6(self, c, u, d):
        th = self.e(6, 'head', 0.36)
        c.save()
        schud(c, u - 0.05, 20, 0.35)
        stralen(c, 540, 1000, u, 20, '#f3c56a', '#e3923e', 0.35)
        s = terug(u / 0.35)
        c.save()
        c.translate(540, 1640)
        c.scale(s, s)
        c.translate(-540, -1640)
        ell(c, 540, 1650, 300, 46)
        c.set_source_rgba(0.35, 0.18, 0.05, 0.35)
        c.fill()
        h = pop(c, 540, 1640, 1.3, ERA, dict(armen=((0.4, 0.3), (2.7, 0.15)), mond='grijns', ogen=(0, -0.1),
                                            wenk=0.7, krans=1.0, bob=math.sin(u * 4) * 4), u)
        hx, hy = min(h, key=lambda q: q[1])
        stok(c, hx - 20, hy + 90, 420, 0.1, 22)
        c.restore()
        c.restore()
        # naambanner
        b = sm((u - 0.1) / 0.25)
        c.save()
        c.translate(mix(-900, 540, b), 1760)
        c.rotate(-0.05)
        rr(c, -470, -80, 940, 160, 20)
        om(c, KL['rood'], 8)
        tekst(c, 'ERATOSTHENES', 0, 4, 92, KL['papier'])
        c.restore()
        for i, (s_, x, y, hk) in enumerate((('MATHEMATICIAN', 250, 1080, -0.1), ('POET', 880, 1020, 0.1),
                                            ('MAPMAKER', 860, 1260, -0.08), ('NICKNAME: "BETA"', 270, 1330, 0.08))):
            label(c, s_, x, y, u - (0.7 + i * 0.45), 38, KL['papier'] if i < 3 else KL['zon'], hk)
        afwerking(c, 0.15, 0.4)
        flits(c, 1 - u / 0.15)
        titel(c, 'HEAD OF THE LIBRARY', u - th, y=300)

    # 7 — het gerucht → Syene, put zonder schaduw
    def s7(self, c, u, d):
        tin = self.e(7, 'in', 0.28)
        tsun = self.e(7, 'sun', 0.58)
        tno = self.e(7, 'no', 0.88)
        if u < tin:
            plak(c, bg('bieb', _bieb_binnen), mix(1.05, 1.12, u / tin), 600, 1300)
            pop(c, 650, 1700, 1.0, ERA, dict(kijk=-1, armen=((0.9, -0.6), (1.6, -1.4)), mond='oh', ogen=(-1, 0),
                                             wenk=0.6), u)
            rr(c, 470, 1180, 170, 60, 26)
            om(c, KL['papier'])
            pop(c, 240, 1760, 0.85, KYRAN, dict(mond='open', ogen=(1, 0), armen=((0.2, 0.2), (0.2, 0.2))), u)
            stof(c, u, 30, a=0.4)
            afwerking(c)
            titel(c, 'A CRAZY RUMOR…', u - 0.1)
            return
        v = u - tin
        plak(c, bg('put', _put), mix(1.0, 1.08, v / (d - tin)), 540, 1500)
        straal = sm((u - tsun) / 0.8)
        zon(c, 540, 300, 70)
        if straal > 0:
            g = cairo.LinearGradient(0, 300, 0, 1800)
            g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.55)
            g.add_color_stop_rgba(1, 1, 0.95, 0.7, 0.3)
            c.set_source(g)
            c.rectangle(470, 300, 140, (1800 - 300) * straal)
            c.fill()
            if straal > 0.95:
                for k in range(5):
                    a = 0.5 + 0.5 * math.sin(u * 8 + k)
                    ell(c, 480 + k * 30, 1830, 12, 4)
                    c.set_source_rgba(1, 1, 0.9, a)
                    c.fill()
        ell(c, 800, 1415, 60, 10)
        c.set_source_rgba(0.35, 0.22, 0.1, 0.5)
        c.fill()
        pop(c, 800, 1420, 0.55, TELLER, dict(kijk=-1, mond='oh' if u > tno else 'lach', ogen=(0, 1) if u > tno else (-1, 0),
                                              armen=((0.2, 0.2), (0.2, 0.2))), u)
        vogels(c, u, 100, 500)
        afwerking(c)
        flits(c, 1 - v / 0.15)
        titel(c, 'SYENE, NOON, MIDSUMMER' if u < tno else 'NO SHADOW!', v if u < tno else u - tno)

    # 8 — Alexandrië, wél schaduw
    def s8(self, c, u, d):
        ts = self.e(8, 'stick', 0.4)
        plak(c, bg('plein', _plein), mix(1.06, 1.0, u / d), 540, 1400)
        vogels(c, u, 500, 450)
        zx, zy = 300, 330
        zon(c, zx, zy, 60)
        L = 260 * sm((u - ts + 0.2) / 0.6)
        if u > ts - 0.2:
            c.set_source_rgba(1, 0.95, 0.7, 0.6)
            c.set_line_width(10)
            c.set_dash([24, 18])
            c.move_to(zx, zy)
            c.line_to(560 + L, 1500)
            c.stroke()
            c.set_dash([])
        schaduw_stok(c, 560, 1500, L, 0.6)
        stok(c, 560, 1500, 420)
        pop(c, 270, 1680, 0.85, KYRAN, dict(mond='oh' if u > ts else 'lach', ogen=(1, 0.6), armen=((0.2, 0.2), (1.2, -0.2))), u)
        pop(c, 860, 1700, 0.85, ERA, dict(kijk=-1, mond='grijns' if u > ts else 'hmm', ogen=(1, 0.6), wenk=0.5), u)
        afwerking(c)
        titel(c, 'BUT IN ALEXANDRIA…' if u < ts else 'A SHADOW!', u - 0.05 if u < ts else u - ts)

    # 9 — "Wait… so the ground is curved?"
    def s9(self, c, u, d):
        tc = self.e(9, 'curved', 0.62)
        plak(c, bg('perk', _perkament))
        k = sm((u - 0.1) / (d - 0.3))
        cx = 540
        R = mix(6000, 1050, k)
        cyk = 1250 + R
        c.arc(cx, cyk, R, -PI / 2 - 0.6, -PI / 2 + 0.6)
        c.line_to(cx, cyk)
        c.close_path()
        c.set_source_rgba(*KL['zand'][:3], 0.55)
        c.fill()
        c.set_source_rgba(*OM)
        c.set_line_width(10)
        c.arc(cx, cyk, R, -PI / 2 - 0.6, -PI / 2 + 0.6)
        c.stroke()
        for naam, hoekx in (('SYENE', 0.2), ('ALEXANDRIA', -0.2)):
            a = -PI / 2 + hoekx * mix(0.18, 1.0, k)
            px, py = cx + math.cos(a) * R, cyk + math.sin(a) * R
            tx, ty = px + math.cos(a) * 200, py + math.sin(a) * 200
            buis(c, [(px, py), (tx, ty)], 14, KL['hout'])
            tekst(c, naam, px, py + 70, 40, OM)
        c.set_source_rgba(*KL['goud'][:3], 0.9)
        c.set_line_width(6)
        c.set_dash([20, 14])
        for x in range(160, 1000, 120):
            c.move_to(x, 760)
            c.line_to(x, 1150)
        c.stroke()
        c.set_dash([])
        zon(c, 540, 700, 50)
        pop(c, 960, 2110, 0.9, KYRAN, dict(kijk=-1, mond='oh', ogen=(-1, -0.8), wenk=-0.4, armen=((0.3, 0.3), (0.3, 0.3))), u)
        afwerking(c, 0.12, 0.35)
        ballon(c, 'WAIT… SO THE GROUND IS CURVED?', 600, 440, u - 0.02, (300, 230), 50, 760)

    # 10 — 7 graden
    def s10(self, c, u, d):
        t7 = 0.05
        t50 = min(self.e(10, 'of', 0.55), d - 1.2)
        plak(c, bg('plein', _plein), 1.25, 600, 1500)
        bx, by, L = 620, 1560, 600
        tx, ty = bx, by - L
        hoek = math.radians(7.2) * 3.2                                          # zichtbaar overdreven
        sx = bx + math.tan(hoek) * L
        schaduw_stok(c, bx, by, sx - bx, 0.6)
        c.set_source_rgba(1, 0.95, 0.7, 0.75)
        c.set_line_width(9)
        c.move_to(tx - math.tan(hoek) * 700, ty - 700)
        c.line_to(sx, by)
        c.stroke()
        stok(c, bx, by, L, 0, 20)
        a = sm((u - t7) / 0.4)
        if a > 0:
            c.set_source_rgba(*KL['rood'][:3], a)
            c.set_line_width(8)
            c.arc(tx, ty, 220, PI / 2 - hoek * a, PI / 2)
            c.stroke()
            label(c, '7°', tx + 90, ty + 290, u - t7 - 0.2, 70, KL['papier'])
        pop(c, 280, 1760, 0.95, KYRAN, dict(kniel=1.0, armen=((1.3, 0.1), (1.0, -0.2)), mond='hmm',
                                            ogen=(1, -0.5), wenk=0.3), u)
        p = u - t50
        if p > 0:
            c.save()
            c.translate(800, 760)
            sc = terug(p / 0.35)
            c.scale(sc, sc)
            c.rotate(p * 0.8)
            ell(c, 0, 0, 150, 150)
            om(c, KL['papier'])
            for k in range(50):
                a0 = -PI / 2 + 2 * PI * k / 50
                c.move_to(0, 0)
                c.line_to(math.cos(a0) * 150, math.sin(a0) * 150)
            c.set_source_rgba(*OM[:3], 0.35)
            c.set_line_width(2)
            c.stroke()
            c.move_to(0, 0)
            c.arc(0, 0, 150, -PI / 2, -PI / 2 + 2 * PI / 50)
            c.close_path()
            om(c, KL['rood'], 4)
            c.restore()
            label(c, '1/50', 800, 980, p - 0.15, 56, KL['zon'])
        afwerking(c)
        titel(c, '7° = 1/50 OF A CIRCLE', u - t7)

    # 11 — lopen naar Syene
    def s11(self, c, u, d):
        tc = self.e(11, 'counted', 0.6)
        scroll = (u * 300) % W
        plak(c, bg('nijl', _nijl), 1.0, 540, 960, -scroll)
        plak(c, bg('nijl', _nijl), 1.0, 540, 960, W - scroll)
        boot(c, 900 - u * 120, 1130, 0.4, u)
        pop(c, 640, 1720, 0.85, TELLER, dict(lopen(u, 1.3), mond='plat', ogen=(1, 0)), u)
        pop(c, 330, 1760, 0.85, KYRAN, dict(lopen(u + 0.4, 1.3), mond='open' if u > tc else 'lach', ogen=(1, 0),
                                            zweet=u if u > tc else 0), u)
        stappen = int(1100000 * sm(u / d) ** 1.4)
        rr(c, 220, 560, 640, 120, 30)
        om(c, KL['papier'])
        tekst(c, f'STEPS: {stappen:,}', 540, 620, 60, OM)
        rr(c, 780, 1260, 240, 420, 20)
        om(c, KL['papier'])
        c.move_to(900, 1300)
        c.curve_to(880, 1420, 920, 1520, 900, 1640)
        c.set_source_rgba(*KL['water'])
        c.set_line_width(10)
        c.stroke()
        tekst(c, 'ALEXANDRIA', 900, 1290, 22, OM)
        tekst(c, 'SYENE', 900, 1660, 22, OM)
        py = mix(1300, 1640, sm(u / d))
        ell(c, 900, py, 14, 14)
        om(c, KL['rood'], 4)
        afwerking(c)
        titel(c, '800 KM AWAY' if u < tc else 'EVERY. SINGLE. STEP.', u - 0.1 if u < tc else u - tc)

    # 12 — de aarde in 50 stukken
    def s12(self, c, u, d):
        tf = self.e(12, '40', 0.25)
        tr = self.e(12, 'real', 0.51)
        ruimte(c, u, 6)
        cx, cy, R = 540, 1060, 380
        lon0 = 10 + u * 8
        aarde_bol(c, cx, cy, R, lon0, 15)
        n = int(50 * sm(u / max(tf, 0.5)))
        c.save()
        c.translate(cx, cy)
        for k in range(n):
            a0 = -PI / 2 + 2 * PI * k / 50
            c.arc(0, 0, R + 30, a0 + 0.015, a0 + 2 * PI / 50 - 0.015)
            c.arc_negative(0, 0, R + 70, a0 + 2 * PI / 50 - 0.015, a0 + 0.015)
            c.close_path()
            om(c, KL['rood'] if k == 0 else KL['zon'], 3)
        c.restore()
        c.save()
        c.arc(cx, cy, R, 0, 2 * PI)
        c.clip()
        if n:
            c.move_to(cx, cy)
            c.arc(cx, cy, R, -PI / 2, -PI / 2 + 2 * PI / 50)
            c.close_path()
            c.set_source_rgba(*KL['rood'][:3], 0.45)
            c.fill()
        c.restore()
        km = n * 800
        rr(c, 190, 1540, 700, 120, 30)
        om(c, KL['papier'])
        tekst(c, f'{max(n, 1)} × 800 = {km:,} KM', 540, 1600, 56, OM)
        if u > tf:
            label(c, '≈ 40,000 KM', cx, cy, u - tf, 84, KL['papier'], -0.06)
        if u > tr:
            label(c, 'REAL: 40,075 KM', cx, 1760, u - tr, 60, KL['zon'], 0.05)
        afwerking(c, 0.1, 0.4)
        titel(c, '50 × 800 KM' if u < tr else 'SO. CLOSE.', u - 0.05 if u < tr else u - tr, y=330)

    # 13 — triomf
    def s13(self, c, u, d):
        stralen(c, 540, 1100, u, 18, '#f3c56a', '#eaa24c', 0.3)
        c.move_to(-50, H)
        c.line_to(-50, 1560)
        c.curve_to(300, 1500, 780, 1500, W + 50, 1560)
        c.line_to(W + 50, H)
        c.close_path()
        om(c, KL['zand'])
        sp = math.sin(u * 10)
        h = pop(c, 680, 1720, 1.05, ERA, dict(kijk=-1, armen=((0.2, 0.2), (2.8, 0.1)), mond='grijns', ogen=(0, -0.3),
                                              krans=1.0, bob=-abs(math.sin(u * 5)) * 14), u)
        hx, hy = min(h, key=lambda q: q[1])
        stok(c, hx - 25, hy + 60, 320, 0.12)
        pop(c, 300, 1760, 0.95, KYRAN, dict(armen=((2.6 + 0.2 * sp, -0.2), (2.6 - 0.2 * sp, -0.2)), mond='grijns',
                                            ogen=(1, -0.4), wenk=0.5, bob=-abs(math.sin(u * 5 + 1)) * 14), u)
        rng = np.random.default_rng(8)                                 # confetti van papyrus
        for k in range(36):
            x = rng.uniform(0, W) + math.sin(u * 3 + k) * 30
            y = (rng.uniform(-400, 0) + u * rng.uniform(400, 700)) % (H + 200) - 100
            c.save()
            c.translate(x, y)
            c.rotate(u * 4 + k)
            c.rectangle(-14, -8, 28, 16)
            c.set_source_rgba(*(KL['papier'] if k % 3 else KL['rood'] if k % 2 else KL['blauw']))
            c.fill()
            c.restore()
        afwerking(c)
        titel(c, 'OVER 2,000 YEARS AGO', u - self.e(13, 'over', 0.25))

    # 14 — "So, uh… we have GPS now."
    def s14(self, c, u, d):
        plak(c, bg('plein', _plein), 1.12, 540, 1400)
        pop(c, 330, 1740, 0.95, KYRAN, dict(armen=((0.2, 0.2), (1.6, -0.3)), mond='grijns', ogen=(1, 0), wenk=0.3), u)
        px, py = 520, 1150
        rr(c, px - 55, py - 100, 110, 200, 18)
        om(c, hexc('#2a2a2e'))
        rr(c, px - 44, py - 86, 88, 172, 10)
        om(c, hexc('#cfe8e0'), 3)
        ell(c, px, py - 10, 16, 16)
        om(c, KL['rood'], 4)
        pop(c, 810, 1760, 0.95, ERA, dict(kijk=-1, armen=((0.15, 0.2), (0.2, 0.2)), mond='hmm', ogen=(-1, 0.2),
                                          wenk=-0.7), u)
        label(c, '?', 900, 880, u - 0.6, 64, KL['papier'])
        afwerking(c)
        ballon(c, 'SO, UH… WE HAVE GPS NOW.', 470, 560, u - 0.02, (-60, 200), 52, 700)

    # 15 — BONK
    def s15(self, c, u, d):
        tw = self.e(15, 'well', 0.5)
        c.save()
        schud(c, u - tw, 26, 0.4)
        plak(c, bg('plein', _plein), 1.12, 540, 1400)
        raak = u > tw
        pop(c, 330, 1740, 0.95, KYRAN, dict(armen=((0.4, 0.3), (0.5, 0.3)), mond='oh' if raak else 'plat',
                                            ogen=(0, -0.8) if raak else (1, 0), knip=0, sterren=u if raak else 0,
                                            hoofd=0.15 * math.sin(u * 8) if raak else 0), u)
        zwaai = sm((u - tw + 0.25) / 0.25)
        h = pop(c, 760, 1760, 0.95, ERA, dict(kijk=-1, armen=((0.15, 0.2), (mix(2.9, 1.9, zwaai), -0.3)),
                                              mond='grijns', ogen=(1, 0), wenk=0.8), u)
        hx, hy = min(h, key=lambda q: q[1])
        stok(c, hx, hy + 40, 330, mix(0.3, -1.0, zwaai), 18)
        if raak and u - tw < 0.6:
            label(c, 'BONK!', 330, 820, u - tw, 80, KL['zon'], -0.15)
        c.restore()
        afwerking(c)
        titel(c, 'IT DID NOT GO WELL', u - 0.05)

    # 16 — de vraag; laatste halve seconde loopt terug naar de ruimte (loop naar shot 1)
    def s16(self, c, u, d):
        c.save()
        camera(c, mix(1.0, 1.12, u / d), 640, 1300)
        plak(c, bg('plein', _plein))
        c.set_source_rgba(0.95, 0.55, 0.25, 0.28)
        c.paint()
        zon(c, 180, 900, 70)
        schaduw_stok(c, 640, 1520, 330, 0.6)
        stok(c, 640, 1520, 330)
        pop(c, 860, 1620, 0.9, KYRAN, dict(kijk=-1, mond='hmm', ogen=(-1, 0.4), armen=((0.3, 0.4), (2.0, -1.6)),
                                           wenk=0.4), u)
        c.restore()
        afwerking(c, 0.3)
        titel(c, 'COULD YOU HAVE FIGURED IT OUT?', u - 0.1)
        f = sm((u - (d - 0.6)) / 0.5)
        if f > 0:
            c.push_group()
            ruimte(c, 0)
            aarde_bol(c, 540, 1000, 430, 5, 18)
            c.pop_group_to_source()
            c.paint_with_alpha(f)


# ------------------------------------------------------------------ pipeline
def voorbereiden():
    tm.MAP = MAP
    sj, duren, ev = tm.voorbereiden()
    tm.schrijf_script(sj, duren, ev)
    return sj, duren, ev


def main():
    zorg_voor_font()
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    sj, duren, ev = voorbereiden()
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren), f'= {sum(duren):.1f}s')
    if a.stills:
        from PIL import Image
        sh = Shots(duren, ev)
        STILLS.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.15, 0.45, 0.7, 0.95):
                s = sh.frame(nr, d * fr)
                ims.append(Image.frombuffer('RGBA', (W, H), bytes(s.get_data()), 'raw', 'BGRA', 0, 1)
                           .convert('RGB').resize((360, 640)))
            vel = Image.new('RGB', (360 * 4, 640))
            for k, im in enumerate(ims):
                vel.paste(im, (360 * k, 0))
            vel.save(STILLS / f'shot{nr:02d}.png')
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
