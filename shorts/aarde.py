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
KYRAN = dict(soort='kyran', huid=KL['huid_k'], shirt=KL['shirt_k'], broek=KL['jeans'], schoen=KL['wit'])
ERA = dict(soort='era', huid=KL['huid_e'], shirt=KL['chiton'], broek=KL['huid_e'], schoen=KL['hout2'])
TELLER = dict(soort='teller', huid=KL['huid_b'], shirt=KL['tuniek'], broek=KL['huid_b'], schoen=KL['hout2'])


def pop(c, x, y, s, st, p=None, t=0.0):
    """Verhaalboek-poppetje. y = voeten. Geeft wereldposities van handen terug."""
    q = dict(kijk=1, armen=((0.12, 0.15), (0.12, 0.15)), benen=(0.0, 0.0), mond='lach', ogen=(0.0, 0.0),
             knip=0.0, wenk=0.0, bob=0.0, hoofd=0.0, zit=False, kniel=0.0)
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
            buis(c, [(side * 38, heup), (fx, fy - 10)], 46, st['broek'] if soort == 'kyran' else st['huid'])
        ell(c, fx + 16, fy - 6, 40, 20)
        om(c, st['schoen'])
    # lijf
    c.move_to(-108, -560)
    c.line_to(108, -560)
    if soort == 'kyran':
        c.line_to(118, heup - 30)
        c.line_to(-118, heup - 30)
    else:
        zoom = -110 if lang else heup + 40
        c.line_to(140, zoom)
        c.line_to(-140, zoom)
    c.close_path()
    om(c, st['shirt'])
    if soort == 'kyran':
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
        if soort == 'kyran':
            mx, my = sx + side * math.sin(a) * 60, sy + math.cos(a) * 60
            buis(c, [(sx, sy), (ex, ey), (hx, hy)], 40, st['huid'])
            buis(c, [(sx, sy), (mx, my)], 52, mouw)
        else:
            buis(c, [(sx, sy), (ex, ey), (hx, hy)], 42, mouw)
        ell(c, hx, hy, 26, 26)
        om(c, st['huid'])
        handen.append((x + s * kijk * hx, y + s * (hy + bob)))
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
    # haar
    if soort == 'kyran':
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
        getattr(self, f's{nr}')(c, u, self.d[nr - 1])
        return s

    # 1 — de hook
    def s1(self, c, u, d):
        tw = self.e(1, 'with', 0.6)
        z = mix(1.0, 1.28, sm((u - tw) / (d - tw)))
        c.save()
        camera(c, z, 640, 1300)
        plak(c, bg('plein', _plein))
        # spookachtige aarde in de lucht
        a = sm((u - self.e(1, 'earth', 0.45) + 0.2) / 0.5) * (1 - 0.6 * sm((u - tw) / 0.5))
        if a > 0:
            c.set_source_rgba(*KL['water'][:3], 0.25 * a)
            ell(c, 540, 760, 300, 300)
            c.fill_preserve()
            c.set_source_rgba(*OM[:3], 0.6 * a)
            c.set_line_width(6)
            c.set_dash([18, 14])
            c.stroke()
            c.set_dash([])
            c.move_to(540, 760)
            c.arc(540, 760, 300, -PI / 2, -PI / 2 + 2 * PI / 50)
            c.close_path()
            c.set_source_rgba(*KL['rood'][:3], 0.8 * a)
            c.fill()
        schaduw_stok(c, 640, 1520, 150)
        stok(c, 640, 1520, 330)
        pop(c, 420, 1560, 1.0, ERA, dict(armen=((0.15, 0.2), (1.1, -0.5)), mond='grijns' if u > tw else 'lach',
                                         ogen=(1, 0), knip=1 if (u % 2.7) < 0.12 else 0, bob=math.sin(u * 3) * 3,
                                         wenk=0.4 if u > tw else 0), u)
        c.restore()
        afwerking(c)
        titel(c, 'HE MEASURED THE ENTIRE EARTH' if u < tw else '…WITH A STICK', u if u < tw else u - tw)

    # 2 — de knop
    def s2(self, c, u, d):
        ta = self.e(2, 'again', 0.6)
        druk = sm((u - ta + 0.1) / 0.15)
        plak(c, bg('schuur', _schuur))
        machine2d(c, 720, GY + 10, 1.25, u, 0.6 + 0.4 * math.sin(u * 6), druk)
        arm = mix(2.6, 2.1, druk)
        pop(c, 360, GY + 20, 1.0, KYRAN, dict(armen=((0.1, 0.2), (arm, -0.2)), mond='grijns', ogen=(1, -0.3),
                                              wenk=0.5), u)
        afwerking(c, 0.18)
        flits(c, sm((u - d + 0.3) / 0.3))
        titel(c, 'THE BUTTON. AGAIN.', u - 0.1)

    # 3 — Alexandrië
    def s3(self, c, u, d):
        z = mix(1.0, 1.08, u / d)
        c.save()
        camera(c, z, 540, 1300)
        plak(c, bg('alex', _alexandrie))
        kijk = 1 if (u % 2.2) < 1.1 else -1
        pop(c, 300, 1700, 0.9, KYRAN, dict(mond='oh', ogen=(0.4 * kijk, -0.6), kijk=1, armen=((0.5, 0.4), (0.5, 0.4)),
                                           bob=math.sin(u * 4) * 3), u)
        c.restore()
        afwerking(c)
        flits(c, 1 - u / 0.35)
        titel(c, 'ALEXANDRIA, 240 BC', u - 0.15)

    # 4 — Eratosthenes
    def s4(self, c, u, d):
        plak(c, bg('bieb', _bieb_binnen), mix(1.0, 1.06, u / d), 600, 1300)
        tr = self.e(4, 'rumor', 0.8)
        pop(c, 640, 1700, 1.0, ERA, dict(kijk=-1, armen=((0.9, -0.6), (2.6 if u > tr - 0.3 else 0.9, -0.3)),
                                         mond='oh' if u > tr - 0.3 else 'hmm', ogen=(-0.3, 0.6) if u < tr - 0.3 else (0, -0.5),
                                         wenk=0.6 if u > tr - 0.3 else 0), u)
        # boekrol in de hand
        rr(c, 470, 1180, 170, 60, 26)
        om(c, KL['papier'])
        pop(c, 160, 1760, 0.85, KYRAN, dict(mond='open', ogen=(1, 0), armen=((0.2, 0.2), (0.2, 0.2))), u)
        tekst(c, 'ERATOSTHENES', 640, 1820, 42, OM)
        afwerking(c)
        titel(c, 'A STRANGE RUMOR', u - self.e(4, 'strange', 0.6))

    # 5 — Syene, put zonder schaduw
    def s5(self, c, u, d):
        tsun = self.e(5, 'sun', 0.55)
        tno = self.e(5, 'no', 0.88)
        plak(c, bg('put', _put), mix(1.0, 1.08, u / d), 540, 1500)
        straal = sm((u - tsun) / 1.2)
        zon(c, 540, 300 + 0 * straal, 70)
        if straal > 0:
            g = cairo.LinearGradient(0, 300, 0, 1800)
            g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.5)
            g.add_color_stop_rgba(1, 1, 0.95, 0.7, 0.25)
            c.set_source(g)
            c.rectangle(470, 300, 140, (1800 - 300) * straal)
            c.fill()
            if straal > 0.95:
                for k in range(5):
                    a = 0.5 + 0.5 * math.sin(u * 8 + k)
                    ell(c, 480 + k * 30, 1830, 12, 4)
                    c.set_source_rgba(1, 1, 0.9, a)
                    c.fill()
        # man met piepkleine schaduw (alleen onder zijn voeten)
        ell(c, 800, 1415, 60, 10)
        c.set_source_rgba(0.35, 0.22, 0.1, 0.5)
        c.fill()
        pop(c, 800, 1420, 0.55, TELLER, dict(kijk=-1, mond='oh' if u > tno else 'lach', ogen=(0, 1) if u > tno else (-1, 0),
                                              armen=((0.2, 0.2), (0.2, 0.2))), u)
        afwerking(c)
        titel(c, 'SYENE, NOON, MIDSUMMER' if u < tno else 'NO SHADOW', u - 0.1 if u < tno else u - tno)
        if u < 3.0:
            titel(c, '', 0)

    # 6 — Alexandrië, wél schaduw
    def s6(self, c, u, d):
        ts = self.e(6, 'stick', 0.6)
        plak(c, bg('plein', _plein), mix(1.04, 1.0, u / d), 540, 1400)
        zx, zy = 300, 330
        zon(c, zx, zy, 60)
        L = 260 * sm((u - ts + 0.2) / 0.8)
        # zonnestraal over de top van de stok
        if u > ts - 0.2:
            c.set_source_rgba(1, 0.95, 0.7, 0.5)
            c.set_line_width(10)
            c.set_dash([24, 18])
            c.move_to(zx, zy)
            c.line_to(560 + L, 1500)
            c.stroke()
            c.set_dash([])
        schaduw_stok(c, 560, 1500, L, 0.55)
        stok(c, 560, 1500, 420)
        pop(c, 270, 1680, 0.85, KYRAN, dict(mond='oh' if u > ts else 'lach', ogen=(1, 0.6), armen=((0.2, 0.2), (1.2, -0.2))), u)
        pop(c, 860, 1700, 0.85, ERA, dict(kijk=-1, mond='grijns' if u > ts else 'hmm', ogen=(1, 0.6)), u)
        afwerking(c)
        titel(c, 'BUT IN ALEXANDRIA…' if u < ts else 'A SHADOW!', u - 0.1 if u < ts else u - ts)

    # 7 — diagram: de aarde is krom
    def s7(self, c, u, d):
        plak(c, bg('perk', _perkament))
        k = sm((u - 0.3) / (d - 0.6))
        cx, cy, R0 = 540, 1900, 1400
        # grond: van vlak (heel grote straal) naar een cirkelboog
        R = mix(6000, R0 * 0.75, k)
        cyk = 1350 + R
        c.set_source_rgba(*OM)
        c.set_line_width(10)
        c.arc(cx, cyk, R, -PI / 2 - 0.6, -PI / 2 + 0.6)
        c.stroke()
        c.arc(cx, cyk, R, -PI / 2 - 0.6, -PI / 2 + 0.6)
        c.line_to(cx, cyk)
        c.close_path()
        c.set_source_rgba(*KL['zand'][:3], 0.5)
        c.fill()
        for naam, hoekx in (('SYENE', 0.16), ('ALEXANDRIA', -0.16)):
            a = -PI / 2 + hoekx * mix(0.15, 1.0, k)
            px, py = cx + math.cos(a) * R, cyk + math.sin(a) * R
            tx, ty = px + math.cos(a) * 200, py + math.sin(a) * 200
            buis(c, [(px, py), (tx, ty)], 14, KL['hout'])
            tekst(c, naam, px, py + 70, 40, OM)
        # evenwijdige zonnestralen
        c.set_source_rgba(*KL['goud'][:3], 0.9)
        c.set_line_width(6)
        c.set_dash([20, 14])
        for x in range(160, 1000, 120):
            c.move_to(x, 560)
            c.line_to(x, 1250)
        c.stroke()
        c.set_dash([])
        zon(c, 540, 520, 50)
        afwerking(c, 0.12, 0.35)
        titel(c, 'THE EARTH IS CURVED', u - 0.05)

    # 8 — 7 graden
    def s8(self, c, u, d):
        t7 = self.e(8, 'seven', 0.3)
        t50 = self.e(8, 'fiftieth', 0.68)
        plak(c, bg('plein', _plein), 1.25, 600, 1500)
        bx, by, L = 620, 1560, 600
        tx, ty = bx, by - L
        hoek = math.radians(7.2) * 3.2                                          # zichtbaar overdreven
        sx = bx + math.tan(hoek) * L
        schaduw_stok(c, bx, by, sx - bx, 0.6)
        c.set_source_rgba(1, 0.95, 0.7, 0.7)
        c.set_line_width(9)
        c.move_to(tx - math.tan(hoek) * 700, ty - 700)
        c.line_to(sx, by)
        c.stroke()
        stok(c, bx, by, L, 0, 20)
        a = sm((u - t7 + 0.4) / 0.5)
        if a > 0:
            c.set_source_rgba(*KL['rood'][:3], a)
            c.set_line_width(8)
            c.arc(tx, ty, 220, PI / 2 - hoek * a, PI / 2)
            c.stroke()
            tekst(c, '7°', tx + 70, ty + 280, 70, (*KL['rood'][:3], a))
        pop(c, 280, 1760, 0.95, KYRAN, dict(kniel=1.0, armen=((1.3, 0.1), (1.0, -0.2)), mond='hmm',
                                            ogen=(1, -0.5), wenk=0.3), u)
        # touw van hand naar schaduwpunt
        b = sm((u - 0.2) / 0.6)
        if b > 0:
            c.set_source_rgba(*OM)
            c.set_line_width(4)
            c.move_to(bx, by + 6)
            c.line_to(mix(bx, sx, b), by + 6)
            c.stroke()
        # 1/50-taart
        p = sm((u - t50 + 0.3) / 0.4)
        if p > 0:
            c.save()
            c.translate(800, 760)
            c.scale(terug((u - t50 + 0.3) / 0.4), terug((u - t50 + 0.3) / 0.4))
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
            tekst(c, '1/50', 0, 205, 56, OM)
            c.restore()
        afwerking(c)
        titel(c, '7° = 1/50 OF A CIRCLE', u - t7)

    # 9 — lopen naar Syene
    def s9(self, c, u, d):
        scroll = (u * 260) % W
        c.save()
        plak(c, bg('nijl', _nijl), 1.0, 540, 960, -scroll)
        plak(c, bg('nijl', _nijl), 1.0, 540, 960, W - scroll)
        c.restore()
        pop(c, 640, 1720, 0.85, TELLER, dict(lopen(u), mond='plat', ogen=(1, 0)), u)
        pop(c, 330, 1760, 0.85, KYRAN, dict(lopen(u + 0.4), mond='open' if u > d * 0.6 else 'lach', ogen=(1, 0),
                                            bob=lopen(u + 0.4)['bob'] - 4 * (u > d * 0.6)), u)
        stappen = int(1300000 * sm(u / d))
        rr(c, 260, 560, 560, 110, 24)
        om(c, KL['papier'])
        tekst(c, f'STEPS: {stappen:,}', 540, 615, 52, OM)
        # kaartje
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
        titel(c, '800 KM, STEP BY STEP', u - self.e(9, 'about', 0.4))

    # 10 — de aarde in 50 stukken
    def s10(self, c, u, d):
        tt = self.e(10, 'times', 0.05)
        tf = self.e(10, '40', 0.73)
        plak(c, bg('perk', _perkament))
        cx, cy, R = 540, 1080, 360
        ell(c, cx, cy, R, R)
        om(c, KL['water'])
        rng = np.random.default_rng(2)
        for k in range(6):
            a = rng.uniform(0, 2 * PI)
            r = rng.uniform(80, 250)
            ell(c, cx + math.cos(a) * r, cy + math.sin(a) * r, rng.uniform(60, 120), rng.uniform(40, 90))
            om(c, KL['palm'], 5)
        n = int(50 * sm((u - tt) / 2.0))
        for k in range(50):
            a0 = -PI / 2 + 2 * PI * k / 50
            c.move_to(cx, cy)
            c.line_to(cx + math.cos(a0) * R, cy + math.sin(a0) * R)
            c.set_source_rgba(*OM[:3], 0.5)
            c.set_line_width(2.5)
            c.stroke()
            if k < n:
                c.move_to(cx, cy)
                c.arc(cx, cy, R, a0, a0 + 2 * PI / 50)
                c.close_path()
                c.set_source_rgba(*KL['goud'][:3], 0.55 if k else 0.9)
                c.fill()
        ell(c, cx, cy, R, R)
        c.set_source_rgba(*OM)
        c.set_line_width(8)
        c.stroke()
        tekst(c, f'× {max(n, 1)}', cx, cy + R + 90, 70, OM)
        if u > tf:
            s = terug((u - tf) / 0.35)
            c.save()
            c.translate(cx, cy)
            c.scale(s, s)
            rr(c, -330, -70, 660, 140, 30)
            om(c, KL['papier'])
            tekst(c, '≈ 40,000 KM', 0, 0, 84, KL['rood'])
            c.restore()
            tekst(c, 'REAL SIZE: 40,075 KM', cx, cy + R + 190, 40, OM)
        afwerking(c, 0.12, 0.35)
        titel(c, '50 × 800 KM' if u < tf else 'HE WAS ALMOST RIGHT', u - tt if u < tf else u - tf)

    # 11 — trots
    def s11(self, c, u, d):
        plak(c, bg('plein', _plein), mix(1.0, 1.1, u / d), 540, 1400)
        sp = math.sin(u * 10)
        h = pop(c, 680, 1720, 1.0, ERA, dict(kijk=-1, armen=((0.2, 0.2), (2.8, 0.1)), mond='grijns', ogen=(0, -0.3),
                                         bob=-abs(math.sin(u * 5)) * 10), u)
        hx, hy = h[1] if h[1][1] < h[0][1] else h[0]
        stok(c, hx - 25, hy + 60, 300, 0.12)
        pop(c, 300, 1740, 0.95, KYRAN, dict(armen=((1.4 + 0.2 * sp, -0.9), (1.4 - 0.2 * sp, -0.9)), mond='open',
                                            ogen=(1, -0.4), wenk=-0.4), u)
        afwerking(c)
        titel(c, 'OVER 2,000 YEARS AGO', u - self.e(11, 'over', 0.25))

    # 12 — GPS
    def s12(self, c, u, d):
        tit = self.e(12, 'it', 0.65)
        plak(c, bg('plein', _plein), 1.12, 540, 1400)
        pop(c, 330, 1740, 0.95, KYRAN, dict(armen=((0.2, 0.2), (1.6, -0.3)), mond='grijns' if u < tit else 'plat',
                                            ogen=(1, 0), wenk=0.3 if u > tit else 0), u)
        # telefoon in de hand
        px, py = 520, 1150
        rr(c, px - 55, py - 100, 110, 200, 18)
        om(c, hexc('#2a2a2e'))
        rr(c, px - 44, py - 86, 88, 172, 10)
        om(c, hexc('#cfe8e0') if u < tit else hexc('#3a3a40'), 3)
        if u < tit:
            ell(c, px, py - 10, 16, 16)
            om(c, KL['rood'], 4)
        else:
            tekst(c, 'NO', px, py - 20, 28, (1, 1, 1, 1))
            tekst(c, 'SIGNAL', px, py + 16, 22, (1, 1, 1, 1))
        h = pop(c, 810, 1760, 0.95, ERA, dict(kijk=-1, armen=((0.15, 0.2), (0.2, 0.2) if u < tit else (2.7, 0.1)),
                                          mond='hmm' if u < tit else 'grijns', ogen=(1, 0) if u < tit else (0, -0.3),
                                          wenk=0.7), u)
        if u > tit:
            hx, hy = min(h, key=lambda q: q[1])
            stok(c, hx + 20, hy + 60, 300, 0.12)
        if u < tit:
            ell(c, 900, 900, 50, 50)
            om(c, KL['papier'], 5)
            tekst(c, '?', 900, 905, 64, OM)
        afwerking(c)
        titel(c, '"WE HAVE GPS"' if u < tit else 'IT DID NOT GO WELL', u - 0.1 if u < tit else u - tit)

    # 13 — de vraag (sluit visueel aan op shot 1 → loop)
    def s13(self, c, u, d):
        c.save()
        camera(c, mix(1.0, 1.12, u / d), 640, 1300)
        plak(c, bg('plein', _plein))
        c.set_source_rgba(0.95, 0.55, 0.25, 0.25)
        c.paint()
        zon(c, 180, 900, 70)
        schaduw_stok(c, 640, 1520, 330, 0.6)
        stok(c, 640, 1520, 330)
        pop(c, 860, 1620, 0.9, KYRAN, dict(kijk=-1, mond='hmm', ogen=(-1, 0.4), armen=((0.3, 0.4), (2.0, -1.6)),
                                           wenk=0.4), u)
        c.restore()
        afwerking(c, 0.3)
        titel(c, 'COULD YOU HAVE FIGURED IT OUT?', u - 0.1)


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
