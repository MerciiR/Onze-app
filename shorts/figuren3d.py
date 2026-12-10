#!/usr/bin/env python3
"""Low-poly 3D personages: Kyran, Socrates, Spartaan, Pers (Onsterfelijke), Athener + de tijdmachine."""
import math

import cairo
import numpy as np

from cobra import hexc
from lowpoly import (PI, Rx, Ry, Rz, S, T, bol, cil, doos, ledemaat, norm, prisma, punt, vlak_op_bol)


def K(h):
    return hexc(h)[:3]


# ------------------------------------------------------------------ stijlen
KYRAN = dict(soort='kyran', huid=K('#d9a47a'), haar=K('#2a1c14'), shirt=K('#f08a24'), broek=K('#3d5f8f'),
             schoen=K('#f2f2f2'), iris=K('#4a2c1a'), lang=True, hs=1.42)
SOCRATES = dict(soort='socrates', huid=K('#c98f68'), haar=K('#7f7870'), baard=K('#6d655c'), shirt=K('#ebe2cc'),
                sjaal=K('#b9845a'), broek=K('#ebe2cc'), schoen=K('#c98f68'), iris=K('#3c2a1e'), lang=False, hs=1.4,
                blote_voet=True, gewaad=True)
SPARTAAN = dict(soort='spartaan', huid=K('#c08458'), haar=K('#3a2518'), baard=K('#3a2518'), shirt=K('#c99a3a'),
                broek=K('#a3231c'), schoen=K('#6e4527'), iris=K('#2a1a10'), lang=False, hs=1.22, brons=K('#c99a3a'),
                rood=K('#b3241c'))
PERS = dict(soort='pers', huid=K('#b98257'), haar=K('#1c1410'), baard=K('#1c1410'), shirt=K('#d7a93c'),
            broek=K('#2f4f8f'), schoen=K('#5a3a22'), iris=K('#1a1410'), lang=True, hs=1.2, doek=K('#efe3c4'),
            gewaad=True)
JAY = dict(soort='jay', huid=K('#b97f55'), haar=K('#1c1512'), baard=K('#231a15'), shirt=K('#26262b'),
           broek=K('#2f3a4f'), schoen=K('#f2f2f2'), iris=K('#2a1a10'), lang=True, hs=1.34)
ATHENER = dict(soort='burger', huid=K('#c99069'), haar=K('#2e2118'), baard=K('#2e2118'), shirt=K('#d9cfb4'),
               broek=K('#d9cfb4'), schoen=K('#7a5235'), iris=K('#2a1a10'), lang=False, hs=1.22, gewaad=True)


def variant(basis, **kw):
    d = dict(basis)
    d.update(kw)
    return d


P0 = dict(heup=0.93, romp=0.0, draai=0.0, hoofd=(0.0, 0.0, 0.0), al=(0.05, 0.12, 0.15), ar=(0.05, 0.12, 0.15),
          bl=(0.0, 0.0), br=(0.0, 0.0), kaak=0.0, blik='neutraal', ogen=(0.0, 0.0), knip=0.0, wang=0.0)


def loop(f, slag=0.5, arm=0.45):
    """Looppose-delta, f = fase in cycli."""
    s = math.sin(2 * PI * f)
    return dict(bl=(slag * s, max(0, -s) * 0.7 + 0.1), br=(-slag * s, max(0, s) * 0.7 + 0.1),
                al=(-arm * s, 0.1, 0.35), ar=(arm * s, 0.1, 0.35), heup=0.93 + 0.025 * abs(math.cos(2 * PI * f)))


def ren(f):
    d = loop(f, 0.85, 0.9)
    s = math.sin(2 * PI * f)
    d['al'] = (-0.9 * s, 0.1, 1.4)
    d['ar'] = (0.9 * s, 0.1, 1.4)
    d['romp'] = 0.25
    d['heup'] = 0.9 + 0.05 * abs(math.cos(2 * PI * f))
    return d


# ------------------------------------------------------------------ decals (gezicht)
def _oog_fn(st, kant, q, groot=1.0):
    dx, dy = q['ogen']
    knip = q['knip']
    blik = q['blik']
    iris = st['iris']

    def fn(c):
        # zachte gloed (de 'glanzende' ogen uit de referentie)
        g = cairo.RadialGradient(0, 0, 0.6, 0, 0, 1.7)
        g.add_color_stop_rgba(0, 1, 1, 1, 0.12)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        c.set_source(g)
        c.arc(0, 0, 1.7, 0, 2 * PI)
        c.fill()
        oh = 1.0 if blik not in ('blij',) else 0.75
        if blik in ('bang', 'shock'):
            oh = 1.12
        c.save()
        c.scale(1.0, oh)
        c.arc(0, 0, 1.0, 0, 2 * PI)
        c.restore()
        c.set_source_rgb(0.99, 0.98, 0.96)
        c.fill_preserve()
        c.save()
        c.clip()
        ir = 0.62 * groot if blik != 'shock' else 0.42
        c.set_source_rgb(*iris)
        c.arc(dx * 0.35, dy * 0.35, ir, 0, 2 * PI)
        c.fill()
        c.set_source_rgb(0.03, 0.03, 0.03)
        c.arc(dx * 0.38, dy * 0.38, ir * 0.55, 0, 2 * PI)
        c.fill()
        c.set_source_rgb(1, 1, 1)
        c.arc(dx * 0.35 - 0.22, dy * 0.35 - 0.25, ir * 0.3, 0, 2 * PI)
        c.fill()
        # oogleden
        lid = knip
        if blik == 'boos':
            lid = max(lid, 0.35)
        if blik == 'moe':
            lid = max(lid, 0.5)
        if lid > 0:
            c.set_source_rgb(*[x * 0.88 for x in st['huid']])
            c.rectangle(-1.2, -1.2, 2.4, 2.4 * lid)
            c.fill()
            c.set_source_rgba(0.1, 0.06, 0.04, 0.9)
            c.set_line_width(0.14)
            c.move_to(-1.1, -1.2 + 2.4 * lid)
            c.line_to(1.1, -1.2 + 2.4 * lid)
            c.stroke()
        if blik == 'blij':
            c.set_source_rgb(*[x * 0.9 for x in st['huid']])
            c.arc(0, 1.55, 1.0, 0, 2 * PI)
            c.fill()
        c.restore()
        c.set_source_rgba(0.12, 0.07, 0.05, 0.85)
        c.set_line_width(0.13)
        c.save()
        c.scale(1.0, oh)
        c.arc(0, 0, 1.0, PI * 1.05, PI * 1.95)
        c.restore()
        c.stroke()
    return fn


def _wenkbrauw_fn(kl, kant, blik, dik=0.32):
    def fn(c):
        hoek = {'neutraal': 0.0, 'blij': -0.15, 'bang': 0.35, 'shock': 0.2, 'boos': -0.45, 'moe': 0.1,
                'denk': 0.25}.get(blik, 0.0)
        hoog = {'shock': -0.35, 'bang': -0.15, 'blij': -0.1, 'boos': 0.15}.get(blik, 0.0)
        c.translate(0, hoog)
        c.rotate(hoek * kant)
        c.set_source_rgb(*kl)
        c.move_to(-1.0, 0.1)
        c.curve_to(-0.5, -dik * 1.2, 0.5, -dik * 1.2, 1.0, 0.05)
        c.curve_to(0.5, -dik * 0.2, -0.5, -dik * 0.2, -1.0, 0.1 + dik * 0.5)
        c.close_path()
        c.fill()
    return fn


def _mond_fn(st, q):
    kaak = q['kaak']
    blik = q['blik']

    def fn(c):
        donker = (0.25, 0.06, 0.06)
        if kaak > 0.08 or blik in ('shock', 'bang'):
            h = max(kaak, 0.35 if blik in ('shock', 'bang') else 0.0)
            w = 0.8 if blik != 'shock' else 0.55
            c.save()
            c.scale(w, 0.25 + 0.75 * h)
            c.arc(0, 0, 1, 0, 2 * PI)
            c.restore()
            c.set_source_rgb(*donker)
            c.fill_preserve()
            c.save()
            c.clip()
            c.set_source_rgb(0.97, 0.96, 0.92)
            c.rectangle(-0.7, -1.2, 1.4, 0.25 + 0.55 * h * 0.6 + 0.65)
            c.fill()
            c.set_source_rgb(0.85, 0.35, 0.38)
            c.arc(0, 0.9 * (0.25 + 0.75 * h), 0.5, 0, 2 * PI)
            c.fill()
            c.restore()
        elif blik == 'blij':
            c.move_to(-0.85, -0.2)
            c.curve_to(-0.4, 0.55, 0.4, 0.55, 0.85, -0.2)
            c.curve_to(0.4, 0.15, -0.4, 0.15, -0.85, -0.2)
            c.set_source_rgb(*donker)
            c.fill_preserve()
            c.save()
            c.clip()
            c.set_source_rgb(0.97, 0.96, 0.92)
            c.rectangle(-1, -0.4, 2, 0.45)
            c.fill()
            c.restore()
        else:
            krul = {'boos': 0.25, 'bang': 0.2, 'denk': 0.05, 'moe': 0.1}.get(blik, -0.12)
            c.set_source_rgba(0.28, 0.1, 0.08, 0.95)
            c.set_line_width(0.2)
            c.set_line_cap(cairo.LINE_CAP_ROUND)
            c.move_to(-0.55, krul)
            c.curve_to(-0.2, -krul * 1.2, 0.2, -krul * 1.2, 0.55, krul)
            c.stroke()
    return fn


def _wang_fn(a):
    def fn(c):
        g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        g.add_color_stop_rgba(0, 0.95, 0.45, 0.4, 0.35 * a)
        g.add_color_stop_rgba(1, 0.95, 0.45, 0.4, 0)
        c.set_source(g)
        c.arc(0, 0, 1, 0, 2 * PI)
        c.fill()
    return fn


def _t_spleet_fn(q):
    blik = q['blik']

    def fn(c):
        c.set_source_rgb(0.07, 0.05, 0.04)
        c.move_to(-1.0, -0.55)
        c.line_to(1.0, -0.55)
        c.line_to(1.0, -0.1)
        c.line_to(0.22, -0.1)
        c.line_to(0.28, 1.0)
        c.line_to(-0.28, 1.0)
        c.line_to(-0.22, -0.1)
        c.line_to(-1.0, -0.1)
        c.close_path()
        c.fill()
        for x in (-0.55, 0.55):
            c.set_source_rgba(1, 0.95, 0.85, 0.95 if blik != 'moe' else 0.5)
            c.arc(x, -0.32, 0.12, 0, 2 * PI)
            c.fill()
    return fn


# ------------------------------------------------------------------ hoofd
def hoofd(sc, Mh, st, q, lod=1, seed=0):
    soort = st['soort']
    hu = st['huid']
    nu, nv = (12, 9) if lod else (7, 5)
    rx, ry, rz = 0.105, 0.125, 0.112
    sc.add(bol(rx, ry, rz, nu, nv, hu, jit=0.01, seed=seed + 1, vari=0.015), Mh)
    sc.add(bol(0.082, 0.06, 0.085, 8, 5, hu, seed=seed + 2, vari=0.015), Mh @ T(0, -0.062, 0.018))      # kaak
    neus = (0.016, 0.03, 0.026)
    if soort == 'socrates':
        neus = (0.03, 0.022, 0.026)                                               # stompe neus
    sc.add(bol(*neus, 5, 3, [x * 0.97 for x in hu], seed=seed + 3), Mh @ T(0, -0.02, 0.112))
    for s in (-1, 1):
        sc.add(bol(0.014, 0.028, 0.022, 5, 4, hu, seed=seed + 4), Mh @ T(s * 0.104, -0.005, -0.005))

    helm = soort == 'spartaan' and st.get('helm', True)
    if helm:
        br = st['brons']
        sc.add(bol(0.123, 0.142, 0.13, nu, nv, br, jit=0.015, seed=seed + 5, vari=0.06), Mh @ T(0, 0.005, 0.0))
        sc.add(bol(0.1, 0.07, 0.11, 8, 5, br, seed=seed + 6), Mh @ T(0, -0.08, 0.02))          # wangstukken
        F = vlak_op_bol(0.123, 0.142, 0.13, 0, 0.0, 0.004)
        sc.decal(Mh @ T(0, 0.005, 0) @ F, _t_spleet_fn(q), r=0.085, bias=0.03)
        # kam
        pts = [(0.13, 0.11), (0.06, 0.2), (-0.04, 0.235), (-0.13, 0.2), (-0.2, 0.1), (-0.22, -0.02),
               (-0.16, 0.06), (-0.1, 0.12), (0.0, 0.13), (0.08, 0.1)]
        kam = prisma([(-x, y) for x, y in pts], 0.06, st['rood'], vari=0.1, seed=seed + 7)
        sc.add(kam, Mh @ Ry(PI / 2) @ T(0, 0.0, 0))
        for k in range(9):                                                           # borstel
            a = k / 8
            z = 0.12 - a * 0.33
            y = 0.13 + 0.1 * math.sin(a * PI)
            sc.add(doos(0.06, 0.035, 0.05, st['rood'], seed=seed + k, jit=0.006),
                   Mh @ T(0, y + 0.03, z) @ Rx(-0.3 + a))
        return

    # ogen, wenkbrauwen, mond
    og = 0.024 if soort != 'socrates' else 0.028
    for s in (-1, 1):
        F = vlak_op_bol(rx, ry, rz, s * 0.04, 0.012, 0.004)
        sc.decal(Mh @ F, _oog_fn(st, s, q), r=og, bias=0.02)
        F = vlak_op_bol(rx, ry, rz, s * 0.042, 0.048, 0.006)
        kl = st['haar'] if soort != 'socrates' else K('#5e5850')
        sc.decal(Mh @ F, _wenkbrauw_fn(kl, s, q['blik'], 0.36 if soort in ('kyran', 'socrates') else 0.3),
                 r=0.026, bias=0.022)
        if q.get('wang', 0) > 0:
            F = vlak_op_bol(rx, ry, rz, s * 0.06, -0.03, 0.003)
            sc.decal(Mh @ F, _wang_fn(q['wang']), r=0.03, bias=0.015)
    mond_y = -0.068
    F = vlak_op_bol(0.082, 0.06, 0.085, 0, mond_y + 0.062 + 0.012, 0.005)
    mond_M = Mh @ T(0, -0.062, 0.018) @ F

    if soort == 'kyran':
        _kyran_haar(sc, Mh, st, seed)
    elif soort == 'socrates':
        _socrates_haar(sc, Mh, st, seed)
    elif soort == 'jay':
        def keep(d):
            x, y, z = d[:, 0], d[:, 1], d[:, 2]
            voor = np.clip((z - 0.1) / 0.5, 0, 1)
            achter = np.clip(-z / 0.6, 0, 1)
            g = voor * 0.6 + (1 - voor) * (achter * -0.4 + (1 - achter) * 0.05)
            return y > g
        sc.add(_haarkap(rx, ry, rz, st['haar'], keep, seed, 1.08, 14, 10, 0.03), Mh)
        for k, (dx, dz) in enumerate(((-0.05, 0.03), (0.0, 0.05), (0.05, 0.02), (-0.02, -0.04), (0.04, -0.05))):
            sc.add(bol(0.05, 0.04, 0.05, 7, 4, st['haar'], jit=0.25, seed=seed + 50 + k, vari=0.08),
                   Mh @ T(dx, 0.115, dz) @ Rz(0.3 * dx * 10))
        sc.add(bol(0.094, 0.06, 0.072, 9, 5, st['baard'], jit=0.05, seed=seed + 11), Mh @ T(0, -0.1, 0.022))
        sc.add(bol(0.045, 0.012, 0.02, 6, 3, st['baard'], jit=0.05, seed=seed + 12), Mh @ T(0, -0.048, 0.1))
        mond_M = mond_M @ T(0, 0, 0.014)
    elif soort == 'pers':
        doek = st['doek']
        sc.add(bol(0.13, 0.12, 0.125, 9, 6, doek, jit=0.04, seed=seed + 9),
               Mh @ T(0, 0.045, -0.008))
        sc.add(bol(0.11, 0.05, 0.1, 8, 4, doek, jit=0.05, seed=seed + 10), Mh @ T(0, 0.13, -0.01))
        sc.add(bol(0.09, 0.085, 0.07, 8, 5, st['baard'], jit=0.12, seed=seed + 11), Mh @ T(0, -0.1, 0.045))
        mond_M = mond_M @ T(0, 0, 0.012)
    else:
        sc.add(_haarkap(rx, ry, rz, st['haar'], lambda d: d[:, 1] > np.where(d[:, 2] > 0.3, 0.55, -0.1), seed),
               Mh)
        if soort in ('spartaan', 'burger'):
            sc.add(bol(0.088, 0.075, 0.07, 8, 5, st['baard'], jit=0.12, seed=seed + 11), Mh @ T(0, -0.095, 0.045))
            mond_M = mond_M @ T(0, 0, 0.012)
    sc.decal(mond_M, _mond_fn(st, q), r=0.026, bias=0.03)


def _haarkap(rx, ry, rz, kl, keep, seed, schaal=1.1, nu=14, nv=10, jit=0.04):
    m = bol(rx * schaal, ry * schaal, rz * schaal, nu, nv, kl, jit=jit, seed=seed + 20, vari=0.08)
    d = m.centra() / (rx, ry, rz)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return m.filter(keep(d))


def _kyran_haar(sc, Mh, st, seed):
    """Middenscheiding met 'curtain'-pony over het voorhoofd (zoals op de foto)."""
    rx, ry, rz = 0.105, 0.125, 0.112

    def keep(d):
        x, y, z = d[:, 0], d[:, 1], d[:, 2]
        voor = np.clip((z - 0.1) / 0.5, 0, 1)
        grens_voor = np.clip(0.8 - 1.7 * np.abs(x), 0.36, 0.8)  # hoog in het midden, lager aan de zijkant
        grens_zij = -0.12
        grens_achter = -0.55
        achter = np.clip(-z / 0.6, 0, 1)
        g = voor * grens_voor + (1 - voor) * (achter * grens_achter + (1 - achter) * grens_zij)
        return y > g
    sc.add(_haarkap(rx, ry, rz, st['haar'], keep, seed, 1.12, 14, 10, 0.025), Mh)
    # volume bovenop + pony-lokken die over het voorhoofd vallen
    sc.add(bol(0.1, 0.045, 0.1, 9, 5, st['haar'], jit=0.03, seed=seed + 30, vari=0.06), Mh @ T(0, 0.112, -0.02))


def _socrates_haar(sc, Mh, st, seed):
    rx, ry, rz = 0.105, 0.125, 0.112
    sc.add(_haarkap(rx, ry, rz, st['haar'],
                    lambda d: (d[:, 1] < 0.3) & (d[:, 1] > -0.35) & (d[:, 2] < 0.25), seed, 1.08, 14, 9, 0.1), Mh)
    sc.add(bol(0.1, 0.115, 0.085, 9, 6, st['baard'], jit=0.14, seed=seed + 40, vari=0.1), Mh @ T(0, -0.1, 0.045))
    sc.add(bol(0.058, 0.018, 0.03, 6, 3, st['baard'], jit=0.1, seed=seed + 41), Mh @ T(0, -0.05, 0.105))


# ------------------------------------------------------------------ lichaam
def mens(sc, M, p=None, st=KYRAN, lod=1, seed=0):
    """Bouwt een figuur (staat op y=0, kijkt naar +z). Geeft ankerpunten (matrices) terug."""
    q = dict(P0)
    if p:
        q.update(p)
    n = 7 if lod else 5
    hs = st.get('hs', 1.25)
    sh, br, hu = st['shirt'], st['broek'], st['huid']
    soort = st['soort']
    heup = M @ T(0, q['heup'], 0)
    uit = {}
    # benen
    for s, key in ((1, 'bl'), (-1, 'br')):
        hp, kn = q[key]
        Mb = heup @ T(s * 0.1, 0, 0) @ Rx(-hp)
        sc.add(ledemaat(0.1, 0.08, 0.45, n, br, seed=seed), Mb)
        Mk = Mb @ T(0, -0.45, 0) @ Rx(kn)
        if soort == 'spartaan':
            sc.add(ledemaat(0.078, 0.062, 0.42, n, st['brons'], seed=seed), Mk)       # scheenbeschermer
        else:
            sc.add(ledemaat(0.078, 0.062, 0.43, n, br if st.get('lang') else hu, seed=seed), Mk)
        Mv = Mk @ T(0, -0.44, 0) @ Rx(hp - kn)
        sc.add(doos(0.12, 0.085, 0.27, st['schoen'], seed=seed), Mv @ T(0, -0.0, 0.055))
        uit['voet' + ('l' if s > 0 else 'r')] = Mv
    # romp
    Mr = heup @ Rx(q['romp']) @ Ry(q['draai'])
    uit['romp'] = Mr
    sc.add(cil((0.165, 0.11), (0.175, 0.115), 0.16, n + 1, br, y0=-0.1, seed=seed), Mr)
    if st.get('gewaad'):
        lang = 0.86 if soort == 'pers' else 0.5
        sc.add(cil((0.3, 0.22), (0.18, 0.12), lang, 9, sh, y0=-lang + 0.02, seed=seed, vari=0.06), Mr)
    if soort == 'spartaan':
        sc.add(cil((0.25, 0.18), (0.17, 0.12), 0.3, 9, st['rood'], y0=-0.3, seed=seed), Mr)   # rokje
    sc.add(cil((0.18, 0.12), (0.235, 0.14), 0.42, n + 1, sh, y0=0.04, seed=seed), Mr)
    sc.add(bol(0.245, 0.08, 0.14, 8, 5, sh, seed=seed), Mr @ T(0, 0.45, 0))
    sc.add(cil(0.052, 0.048, 0.13, 6, hu, y0=0.44, seed=seed), Mr)
    if st.get('sjaal'):
        pts = [(-0.2, 0.47), (-0.1, 0.5), (0.2, -0.05), (0.21, -0.35), (0.08, -0.3), (0.05, 0.0)]
        sc.add(prisma(pts, 0.28, st['sjaal'], seed=seed), Mr @ T(0, 0, 0.0) @ S(1, 1, 1))
    if soort == 'spartaan':
        sc.add(bol(0.2, 0.12, 0.06, 7, 4, st['brons'], seed=seed), Mr @ T(0, 0.27, 0.1))     # borstplaat
    # armen
    for s, key in ((1, 'al'), (-1, 'ar')):
        v, z, e = q[key]
        Ma = Mr @ T(s * 0.235, 0.42, 0) @ Rx(-v) @ Rz(s * z)
        mouw = sh if soort != 'spartaan' else hu
        sc.add(ledemaat(0.082, 0.076, 0.15, n, sh if soort != 'spartaan' else st['rood'], seed=seed), Ma)
        sc.add(ledemaat(0.064, 0.058, 0.29, n, hu if soort in ('kyran', 'spartaan', 'burger', 'socrates') else mouw,
                        seed=seed), Ma)
        Me = Ma @ T(0, -0.29, 0) @ Rx(-e)
        sc.add(ledemaat(0.056, 0.048, 0.25, n, hu if soort != 'pers' else sh, seed=seed), Me)
        Mhand = Me @ T(0, -0.29, 0)
        sc.add(bol(0.052, 0.064, 0.036, 6, 4, hu, seed=seed), Mhand)
        uit['hand' + ('l' if s > 0 else 'r')] = Mhand
    # hoofd
    ya, pi_, ro = q['hoofd']
    Mh = Mr @ T(0, 0.55, 0) @ Ry(ya) @ Rx(pi_) @ Rz(ro) @ T(0, 0.12 * hs, 0.0) @ S(hs)
    uit['hoofd'] = Mh
    hoofd(sc, Mh, st, q, lod, seed)
    return uit


# ------------------------------------------------------------------ wapens
def _lambda_fn(kl):
    def fn(c):
        c.set_source_rgb(*kl)
        c.set_line_width(0.2)
        c.set_line_join(cairo.LINE_JOIN_MITER)
        c.move_to(-0.48, 0.55)
        c.line_to(0, -0.6)
        c.line_to(0.48, 0.55)
        c.stroke()
    return fn


def schild(sc, M, r=0.46, rood=K('#a9241c'), brons=K('#c99a3a'), pijlen=0, seed=0, lambda_=True):
    """Hoplon; M: frame met z naar voren (de bolle kant)."""
    sc.add(cil(r, r * 0.97, 0.05, 16, brons, seed=seed), M @ Rx(PI / 2) @ T(0, -0.05, 0))
    sc.add(cil(r * 0.86, r * 0.6, 0.06, 14, rood, seed=seed + 1, vari=0.0), M @ Rx(PI / 2) @ T(0, 0.0, 0))
    if lambda_:
        sc.decal(M @ T(0, 0, 0.075), _lambda_fn(K('#e9c25a')), r=r * 0.6, bias=0.08)
    rng = np.random.default_rng(abs(int(seed)))
    for k in range(pijlen):
        a = rng.uniform(0, 2 * PI)
        rr = rng.uniform(0, r * 0.75)
        p0 = punt(M, (math.cos(a) * rr, math.sin(a) * rr, 0.06))
        d = punt(M, (rng.uniform(-0.25, 0.25), rng.uniform(0.0, 0.35), 0.9)) - punt(M)
        p1 = p0 + norm(d) * 0.55
        sc.lijn(p0, p1, 0.012, (0.25, 0.18, 0.1, 1), kop=_veer)


def _veer(c, pa, pb, w):
    dx, dy = pb[0] - pa[0], pb[1] - pa[1]
    L = math.hypot(dx, dy) + 1e-6
    ux, uy = dx / L, dy / L
    c.set_source_rgba(0.85, 0.8, 0.7, 1)
    for s in (-1, 1):
        c.move_to(pb[0], pb[1])
        c.line_to(pb[0] - ux * w * 3.5 + s * uy * w * 1.4, pb[1] - uy * w * 3.5 - s * ux * w * 1.4)
        c.line_to(pb[0] - ux * w * 5, pb[1] - uy * w * 5)
        c.close_path()
        c.fill()


def speer(sc, a, b, kl=K('#6b4a2a'), punt_kl=(0.85, 0.85, 0.88, 1), granaat=False):
    a, b = np.asarray(a, float), np.asarray(b, float)
    sc.lijn(a, b, 0.03, (*kl, 1))
    d = norm(b - a)
    sc.lijn(b, b + d * 0.22, 0.045, punt_kl)
    if granaat:
        def fn(c, x, y, s):
            c.set_source_rgb(0.85, 0.7, 0.25)
            c.arc(x, y, 0.05 * s, 0, 2 * PI)
            c.fill()
        sc.sprite(a, fn)


def rieten_schild(sc, M, seed=0):
    pts = [(-0.3, -0.55), (0.3, -0.55), (0.34, 0.0), (0.3, 0.55), (-0.3, 0.55), (-0.34, 0.0)]
    sc.add(prisma(pts, 0.05, K('#b8955a'), vari=0.08, seed=seed), M)

    def fn(c):
        c.set_source_rgba(0.45, 0.3, 0.15, 0.6)
        c.set_line_width(0.04)
        for k in range(-5, 6):
            c.move_to(-0.6, k * 0.18)
            c.line_to(0.6, k * 0.18)
        c.stroke()
    sc.decal(M @ T(0, 0, 0.03), fn, r=0.5, bias=0.01)


def cape(sc, Mr, t, kl, golf=1.0):
    """Rode cape achter de rug (dubbelzijdig)."""
    from lowpoly import Mesh
    nx, ny = 4, 6
    v = []
    for j in range(ny + 1):
        a = j / ny
        for i in range(nx + 1):
            b = i / nx - 0.5
            w = 0.42 + 0.25 * a
            z = -0.15 - 0.05 * a - golf * 0.08 * a * (1 + math.sin(t * 4 + b * 3 + a * 2))
            v.append((b * w, 0.46 - a * 1.05, z))
    f = []
    for j in range(ny):
        for i in range(nx):
            p = j * (nx + 1) + i
            q = p + nx + 1
            f += [(p, p + 1, q), (p + 1, q + 1, q)]
    m = Mesh(v, f, kl)
    m2 = Mesh(v, f, [x * 0.8 for x in kl]).flip()
    sc.add(m, Mr)
    sc.add(m2, Mr)


# ------------------------------------------------------------------ figuren
def spartaan(sc, M, p=None, t=0.0, schild_aan=True, speer_aan=True, pijlen=0, seed=0, lod=1, helm=True):
    st = SPARTAAN if helm else variant(SPARTAAN, helm=False)
    q = dict(al=(1.25, 0.2, 1.4), ar=(0.4, 0.25, 0.6))
    if p:
        q.update(p)
    a = mens(sc, M, q, st, lod, seed)
    cape(sc, a['romp'], t + seed, SPARTAAN['rood'])
    if schild_aan:
        Ms = a['romp'] @ T(0.12, 0.25, 0.36) @ Ry(0.05)
        schild(sc, Ms, pijlen=pijlen, seed=seed)
        a['schild'] = Ms
    if speer_aan:
        h = punt(a['handr'])
        r = a['romp']
        d = norm(punt(r, (0, 0.05, 1)) - punt(r))
        speer(sc, h - d * 1.0 + (0, 0.05, 0), h + d * 1.4)
    return a


def pers(sc, M, p=None, t=0.0, seed=0, lod=1, kl=None):
    st = PERS if kl is None else variant(PERS, shirt=kl)
    q = dict(al=(0.9, 0.2, 1.3), ar=(0.6, 0.2, 0.9))
    if p:
        q.update(p)
    a = mens(sc, M, q, st, lod, seed)
    rieten_schild(sc, a['romp'] @ T(0.15, 0.2, 0.33), seed)
    h = punt(a['handr'])
    d = norm(punt(a['romp'], (0, 0.08, 1)) - punt(a['romp']))
    speer(sc, h - d * 0.9, h + d * 1.3, granaat=True)
    return a


# ------------------------------------------------------------------ tijdmachine
def _scherm_fn(t, gloei):
    def fn(c):
        c.set_source_rgb(0.05, 0.08, 0.06)
        c.rectangle(-1, -0.6, 2, 1.2)
        c.fill()
        for k in range(4):
            h = 0.3 + 0.5 * abs(math.sin(t * 3 + k * 1.7))
            c.set_source_rgba(0.3, 1.0, 0.45, 0.9)
            c.rectangle(-0.8 + k * 0.42, 0.45 - h, 0.28, h)
            c.fill()
    return fn


def _meter_fn(t):
    def fn(c):
        c.set_source_rgb(0.95, 0.93, 0.88)
        c.arc(0, 0, 1, 0, 2 * PI)
        c.fill()
        c.set_source_rgb(0.2, 0.15, 0.1)
        c.set_line_width(0.12)
        c.arc(0, 0, 1, 0, 2 * PI)
        c.stroke()
        a = -PI / 2 + 0.8 * math.sin(t * 2.3)
        c.set_source_rgb(0.85, 0.15, 0.1)
        c.move_to(0, 0)
        c.line_to(math.cos(a) * 0.8, math.sin(a) * 0.8)
        c.stroke()
    return fn


def machine(sc, M, t=0.0, gloei=1.0, druk=0.0, seed=0):
    messing = K('#c9973f')
    donker = K('#7a5a2a')
    sc.add(cil(0.34, 0.3, 0.08, 10, donker, seed=seed), M)
    sc.add(cil(0.27, 0.24, 0.08, 10, messing, y0=0.08, seed=seed), M)
    sc.add(cil(0.1, 0.09, 0.62, 8, messing, y0=0.16, seed=seed), M)
    for y in (0.35, 0.55):
        sc.add(cil(0.13, 0.13, 0.04, 8, donker, y0=y, seed=seed), M)
    sc.add(cil(0.25, 0.2, 0.2, 10, messing, y0=0.78, seed=seed), M)
    sc.add(cil(0.27, 0.27, 0.04, 10, donker, y0=0.98, seed=seed), M)
    # buizen
    for s in (-1, 1):
        sc.add(cil(0.035, 0.035, 0.6, 6, K('#7ff0ff'), y0=0.2, seed=seed), M @ T(s * 0.3, 0, 0),
               emis=0.55 + 0.35 * gloei)
        sc.add(cil(0.05, 0.05, 0.05, 6, donker, y0=0.18), M @ T(s * 0.3, 0, 0))
        sc.add(cil(0.05, 0.05, 0.05, 6, donker, y0=0.8), M @ T(s * 0.3, 0, 0))
    # knop
    k = bol(0.17, 0.11, 0.17, 12, 6, K('#e0261e'), seed=seed + 3)
    k.filter(k.centra()[:, 1] > -0.01)
    sc.add(k, M @ T(0, 1.02 - 0.05 * druk, 0), emis=0.25 + 0.45 * gloei)
    Mf = M @ T(0, 0.88, 0.205) @ Rx(-0.12)
    sc.decal(Mf @ T(-0.08, 0, 0), _scherm_fn(t, gloei), r=0.075, bias=0.02)
    sc.decal(Mf @ T(0.11, 0, 0), _meter_fn(t), r=0.045, bias=0.02)
    pk = punt(M, (0, 1.08, 0))

    def glow(c, x, y, s):
        r = 0.6 * s * (0.8 + 0.4 * gloei)
        g = cairo.RadialGradient(x, y, 0, x, y, r)
        g.add_color_stop_rgba(0, 1, 0.25, 0.15, 0.45 * gloei)
        g.add_color_stop_rgba(1, 1, 0.25, 0.15, 0)
        c.set_source(g)
        c.arc(x, y, r, 0, 2 * PI)
        c.fill()
    sc.sprite(pk, glow, bias=-0.3)
    return pk
