#!/usr/bin/env python3
"""
"Don't touch that": Kyran ontmoet Socrates en belandt bij Thermopylae — low-poly 3D-stijl.

  python3 shorts/sparta.py --stills          # contactvellen per shot
  python3 shorts/sparta.py --shot 11 --stills
  python3 shorts/sparta.py                   # alles renderen + monteren
"""
import argparse
import math
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import tijdmachine as tm  # noqa: E402
from cobra import FONT, hexc, rrect  # noqa: E402
from figuren3d import (ATHENER, KYRAN, PERS, SOCRATES, K, loop, machine, mens, pers, ren,  # noqa: E402
                       schild, spartaan, speer, variant)
from lowpoly import (PI, Cam, Mesh, Rx, Ry, Rz, Scene, T, bol, cil, doos, licht, norm, prisma,  # noqa: E402
                     punt, vlakmesh)

W, H, FPS = 1080, 1920, 30
MAP = Path(__file__).parent / 'kyran_sparta'
STILLS = Path('/tmp/claude-0/s/283160760803/sp')


# ------------------------------------------------------------------ hulp
def cl(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def sm(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def mix(a, b, t):
    return a + (b - a) * t


def mixv(a, b, t):
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def terug(x):
    x = cl(x)
    c = 1.9
    return max(1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2, 0.002)


def praat(u, a, b, snel=13.0):
    if a < u < b:
        return 0.15 + 0.6 * abs(math.sin(u * snel)) * (0.6 + 0.4 * math.sin(u * 4.3))
    return 0.0


def knipper(u, seed=0):
    f = (u + seed * 0.77) % 3.1
    return 1.0 if f < 0.12 else 0.0


def zweef(u, a=0.03, seed=0):
    """Handheld camerabeweging."""
    return np.array([math.sin(u * 0.9 + seed) * a, math.sin(u * 1.3 + seed * 2) * a * 0.6,
                     math.sin(u * 0.7 + seed * 3) * a * 0.5])


def lucht(ctx, cam, boven, horizon, zon=None, donker=0.0):
    p = cam.proj(cam.pos + norm((cam.f[0], 0, cam.f[2])) * 5000)
    hy = p[1]
    g = cairo.LinearGradient(0, hy - 1400, 0, hy + 200)
    g.add_color_stop_rgb(0, *mixv(boven, (0.08, 0.08, 0.12), donker))
    g.add_color_stop_rgb(1, *mixv(horizon, (0.2, 0.18, 0.2), donker))
    ctx.set_source(g)
    ctx.paint()
    if zon is not None:
        z = cam.proj(cam.pos + norm(zon) * 5000)
        if z[2] > 0:
            g = cairo.RadialGradient(z[0], z[1], 0, z[0], z[1], 700)
            g.add_color_stop_rgba(0, 1, 0.95, 0.8, 0.8 * (1 - donker))
            g.add_color_stop_rgba(0.12, 1, 0.9, 0.7, 0.45 * (1 - donker))
            g.add_color_stop_rgba(1, 1, 0.8, 0.6, 0)
            ctx.set_source(g)
            ctx.paint()


def sticker(ctx, x, y, txt, t, stijl='wit', rot=-3.0, size=50):
    if t < 0:
        return
    s = terug(t / 0.3)
    bg, fg = {'wit': ((0.98, 0.97, 0.94), (0.1, 0.1, 0.12)), 'geel': ((1, 0.82, 0.22), (0.12, 0.08, 0.02)),
              'rood': ((0.86, 0.2, 0.16), (1, 1, 1)), 'blauw': ((0.3, 0.55, 0.98), (1, 1, 1)),
              'zwart': ((0.08, 0.08, 0.1), (1, 0.85, 0.3)), 'oranje': ((1, 0.55, 0.2), (1, 1, 1))}[stijl]
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(math.radians(rot))
    ctx.scale(s, s)
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    e = ctx.text_extents(txt)
    w, h = e.width + size * 0.9, size * 1.5
    ctx.set_source_rgba(0, 0, 0, 0.35)
    rrect(ctx, -w / 2 + 5, -h / 2 + 9, w, h, h * 0.28)
    ctx.fill()
    ctx.set_source_rgb(*bg)
    rrect(ctx, -w / 2, -h / 2, w, h, h * 0.28)
    ctx.fill()
    ctx.set_source_rgb(*fg)
    ctx.move_to(-e.width / 2 - e.x_bearing, -e.height / 2 - e.y_bearing)
    ctx.show_text(txt)
    ctx.restore()


def kaart(ctx, x, y, kop, regel, t, w=860, rs=60):
    """'THE RECIPE'-achtige infokaart."""
    if t < 0:
        return
    s = terug(t / 0.35)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    h = 190
    ctx.set_source_rgba(0, 0, 0, 0.3)
    rrect(ctx, -w / 2 + 6, -h / 2 + 10, w, h, 26)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.95, 0.88)
    rrect(ctx, -w / 2, -h / 2, w, h, 26)
    ctx.fill()
    ctx.set_source_rgba(0.85, 0.78, 0.65, 0.5)
    ctx.set_line_width(2)
    for k in range(1, 4):
        ctx.move_to(-w / 2 + 20, -h / 2 + k * 47)
        ctx.line_to(w / 2 - 20, -h / 2 + k * 47)
    ctx.stroke()
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(52)
    ctx.set_source_rgb(0.78, 0.33, 0.18)
    ctx.move_to(-w / 2 + 34, -h / 2 + 70)
    ctx.show_text(kop)
    ctx.set_font_size(rs)
    ctx.set_source_rgb(0.1, 0.1, 0.12)
    ctx.move_to(-w / 2 + 34, -h / 2 + 150)
    ctx.show_text(regel)
    ctx.restore()


def flits(ctx, a, kl=(1, 1, 1)):
    if a <= 0:
        return
    ctx.set_source_rgba(*kl, cl(a))
    ctx.paint()


def stralen(ctx, x, y, t, kl=(1, 0.85, 0.4), a=0.35, n=22):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(t * 0.25)
    for k in range(n):
        a0 = 2 * PI * k / n
        ctx.move_to(0, 0)
        ctx.arc(0, 0, 2400, a0, a0 + PI / n)
        ctx.close_path()
    ctx.set_source_rgba(*kl, a)
    ctx.fill()
    ctx.restore()


def vignet(ctx, a=0.55):
    tm.vignet(ctx, a)


def kleurfilter(ctx, kl, a, op=cairo.OPERATOR_SOFT_LIGHT):
    ctx.save()
    ctx.set_operator(op)
    ctx.set_source_rgba(*kl, a)
    ctx.paint()
    ctx.restore()


def glitch(surf, ctx, sterkte, seed):
    if sterkte <= 0:
        return
    rng = np.random.default_rng(seed)
    kopie = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c2 = cairo.Context(kopie)
    c2.set_source_surface(surf, 0, 0)
    c2.paint()
    for _ in range(int(6 + 18 * sterkte)):
        y = rng.uniform(0, H)
        h = rng.uniform(10, 120) * sterkte
        dx = rng.uniform(-90, 90) * sterkte
        ctx.save()
        ctx.rectangle(0, y, W, h)
        ctx.clip()
        ctx.set_source_surface(kopie, dx, 0)
        ctx.paint()
        ctx.restore()
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_ADD)
    ctx.set_source_surface(kopie, 14 * sterkte, 0)
    ctx.paint_with_alpha(0.18 * sterkte)
    ctx.restore()
    kleurfilter(ctx, (0.3, 1, 0.9), 0.25 * sterkte, cairo.OPERATOR_OVERLAY)


def stofwolk(ctx, x, y, r, a, seed=0):
    rng = np.random.default_rng(seed)
    for _ in range(14):
        dx, dy = rng.normal(0, r * 0.5), rng.normal(0, r * 0.25)
        rr = rng.uniform(0.3, 0.7) * r
        g = cairo.RadialGradient(x + dx, y + dy, 0, x + dx, y + dy, rr)
        g.add_color_stop_rgba(0, 0.85, 0.75, 0.6, 0.5 * a)
        g.add_color_stop_rgba(1, 0.85, 0.75, 0.6, 0)
        ctx.set_source(g)
        ctx.arc(x + dx, y + dy, rr, 0, 2 * PI)
        ctx.fill()


# ------------------------------------------------------------------ omgevingen (statisch, per proces gecachet)
_CACHE = {}


def statisch(naam, fn):
    if naam not in _CACHE:
        _CACHE[naam] = fn()
    return _CACHE[naam]


def zet(sc, lijst):
    for m, emis, laag in lijst:
        sc.add(m, None, emis, laag)


def _plank_kleur(basis, as_, breedte, seed):
    rng = np.random.default_rng(seed)
    tint = rng.uniform(0.82, 1.12, 200)

    def fn(c):
        idx = np.floor(c[:, as_] / breedte).astype(int) % 200
        return np.clip(np.asarray(basis)[None, :] * tint[idx][:, None], 0, 1)
    return fn


def bouw_schuur():
    from lowpoly import transform
    L = []
    hout = K('#8a6243')
    vloer = vlakmesh(14, 14, 7, 7, hout, seed=1)
    vloer.kleur(_plank_kleur(K('#7b5638'), 0, 0.35, 2))
    L.append((transform(vloer, T(0, 0, -0.5)), 0, 0))
    achter = vlakmesh(20, 6, 7, 3.4, hout, seed=3)
    achter.kleur(_plank_kleur(K('#6e4b31'), 0, 0.35, 4))
    L.append((transform(achter, T(0, 1.7, -2.6) @ Rx(PI / 2)), 0, 0))
    for x, s in ((-2.6, 1), (2.9, -1)):
        zij = vlakmesh(6, 20, 3.4, 7, hout, seed=5)
        zij.kleur(_plank_kleur(K('#6a472e'), 2, 0.35, 6))
        L.append((transform(zij, T(x, 1.7, -0.5) @ Rz(-s * PI / 2)), 0, 0))
    # raam (links) — gloeit
    L.append((transform(doos(0.06, 0.9, 1.1, K('#dfeeff')), T(-2.56, 1.75, -1.2)), 1.0, 0))
    for dy in (-0.5, 0.5):
        L.append((transform(doos(0.1, 0.08, 1.2, K('#5a3b24')), T(-2.53, 1.75 + dy * 0.98, -1.2)), 0, 0))
    # werkbank + plank + spullen
    L.append((transform(doos(2.4, 0.09, 0.75, K('#9b7048')), T(-1.0, 0.92, -2.15)), 0, 1))
    for x in (-2.1, 0.1):
        L.append((transform(doos(0.09, 0.9, 0.09, K('#5a3b24')), T(x, 0.45, -1.85)), 0, 1))
    L.append((transform(doos(2.0, 0.06, 0.45, K('#7a5536')), T(-1.0, 1.85, -2.35)), 0, 1))
    rng = np.random.default_rng(7)
    x = -1.9
    while x < -0.1:
        w = rng.uniform(0.2, 0.4)
        h = rng.uniform(0.2, 0.42)
        kl = K(['#c9a46a', '#a8794a', '#7a8a5a', '#b5523b'][rng.integers(4)])
        L.append((transform(doos(w * 0.9, h, 0.32, kl, seed=int(x * 100)), T(x + w / 2, 1.88 + h / 2, -2.35)), 0, 1))
        x += w
    for k, x in enumerate((-1.9, -1.6, -1.35)):
        L.append((transform(cil(0.11, 0.11, 0.28, 8, K(['#c23b2e', '#3c6fb0', '#d8b23a'][k])), T(x, 0.965, -2.1)), 0, 1))
    L.append((transform(doos(0.5, 0.35, 0.4, K('#b08a5a')), T(-0.5, 1.14, -2.15)), 0, 1))
    # lamp
    L.append((transform(cil(0.008, 0.008, 0.9, 4, K('#222222')), T(0.2, 2.35, -0.9)), 0, 1))
    L.append((transform(bol(0.07, 0.09, 0.07, 6, 4, K('#fff2c0')), T(0.2, 2.3, -0.9)), 1.0, 1))
    # dozen op de vloer
    L.append((transform(doos(0.6, 0.45, 0.5, K('#b08a5a'), seed=9), T(2.2, 0.225, -2.0) @ Ry(0.3)), 0, 1))
    L.append((transform(doos(0.45, 0.35, 0.4, K('#9b7a4e'), seed=10), T(2.25, 0.62, -2.0) @ Ry(0.1)), 0, 1))
    return L


SCHUURLICHT = licht(key=(-0.9, 0.55, 0.35), keycol=(1.0, 0.88, 0.72), kk=0.8, sky=(0.42, 0.36, 0.34),
                    gnd=(0.3, 0.22, 0.17), ambk=0.68, rimcol=(0.65, 0.8, 1.0), rimk=0.4)


def schuur(ctx, sc, cam, u, extra=None):
    ctx.set_source_rgb(0.12, 0.08, 0.06)
    ctx.paint()
    zet(sc, statisch('schuur', bouw_schuur))
    if extra:
        extra(sc)
    sc.render(ctx, cam, SCHUURLICHT)
    # lichtbundel uit het raam
    a = cam.proj(np.array([-2.5, 2.2, -1.75]))
    b = cam.proj(np.array([-2.5, 1.3, -0.65]))
    c = cam.proj(np.array([-0.6, 0.0, 0.4]))
    d = cam.proj(np.array([-1.2, 0.0, -1.8]))
    if min(a[2], b[2], c[2], d[2]) > 0.1:
        g = cairo.LinearGradient(a[0], a[1], c[0], c[1])
        g.add_color_stop_rgba(0, 1, 0.95, 0.8, 0.22)
        g.add_color_stop_rgba(1, 1, 0.95, 0.8, 0.0)
        ctx.set_source(g)
        ctx.move_to(a[0], a[1])
        ctx.line_to(b[0], b[1])
        ctx.line_to(c[0], c[1])
        ctx.line_to(d[0], d[1])
        ctx.close_path()
        ctx.fill()
    rng = np.random.default_rng(11)
    for _ in range(40):
        p = np.array([rng.uniform(-2, 1), rng.uniform(0.3, 2.3), rng.uniform(-2, 0.8)])
        p[1] += math.sin(u * 0.5 + p[0] * 3) * 0.1
        q = cam.proj(p)
        if q[2] > 0.2:
            ctx.set_source_rgba(1, 0.95, 0.8, 0.5)
            ctx.arc(q[0], q[1], max(1.0, 0.008 * cam.schaal(p)), 0, 2 * PI)
            ctx.fill()


def bouw_athene_ver():
    """Akropolis, Parthenon (2 kleurvarianten), stad en bergen."""
    from lowpoly import samen, transform
    L = []
    grond = vlakmesh(24, 24, 120, 120, K('#d9c8a4'), vari=0.07, seed=1,
                     hoogte=lambda x, z: 0.0 if abs(x) < 25 and abs(z) < 25 else 0.5 * math.sin(x * 0.2) * math.cos(z * 0.13))
    L.append((transform(grond, T(0, 0, -30)), 0, 0))
    for (x, z, rx, ry, rz, kl) in ((-260, -500, 260, 55, 120, '#8d9cb3'), (60, -560, 300, 70, 140, '#94a2b7'),
                                   (360, -420, 220, 50, 120, '#8996ad'), (-450, -250, 200, 45, 120, '#97a4b8')):
        L.append((transform(bol(rx, ry, rz, 10, 6, K(kl), jit=0.12, seed=x & 255), T(x, -20, z)), 0, -1))
    # stad
    rng = np.random.default_rng(5)
    huizen = []
    for _ in range(170):
        a = rng.uniform(-1.9, 1.9)
        r = rng.uniform(20, 85)
        x, z = math.sin(a) * r * 1.2, -math.cos(a) * r - 10
        if abs(x - 12) < 30 and z < -70:
            continue
        if abs(x) < 10 and z > -22:
            continue
        w, d, h = rng.uniform(3, 6), rng.uniform(3, 6), rng.uniform(2.5, 4.5)
        muur = K(['#efe6d2', '#e6d6b6', '#f2ead8', '#d9c49c'][rng.integers(4)])
        M = T(x, 0, z) @ Ry(rng.uniform(-0.3, 0.3))
        huizen.append(transform(doos(w, h, d, muur, seed=int(rng.integers(999))), M @ T(0, h / 2, 0)))
        dak = prisma([(-w / 2 - 0.2, 0), (w / 2 + 0.2, 0), (0, 1.1)], d + 0.3, K('#b5523b'), seed=int(rng.integers(99)))
        huizen.append(transform(dak, M @ T(0, h, 0)))
    L.append((samen(*huizen), 0, 1))
    # akropolis-rots met plat plateau
    rots = bol(34, 18, 24, 14, 8, K('#c4a274'), jit=0.16, seed=12, vari=0.08)
    rots.v[:, 1] = np.minimum(rots.v[:, 1], 13.0)
    L.append((transform(rots, T(14, -4, -95)), 0, 1))
    L.append((transform(doos(46, 7, 24, K('#b8996c'), jit=0.02, seed=2), T(14, 5.6, -96)), 0, 1))
    for k in range(10):                                                         # olijfgroen op de helling
        L.append((transform(bol(3, 2, 3, 6, 4, K('#7c8f55'), jit=0.2, seed=k),
                            T(14 + rng.uniform(-28, 28), rng.uniform(0, 4), -95 + rng.uniform(5, 18))), 0, 1))
    return L


def bouw_parthenon(kleur):
    from lowpoly import samen, transform
    marmer = K('#efe9dc')
    m = []
    px, py, pz = 14, 9.0, -97
    B = T(px, py, pz)
    m.append(transform(doos(24, 0.9, 11, K('#e4dccb')), B @ T(0, 0.45, 0)))
    for i in range(14):
        for zz in (-4.6, 4.6):
            m.append(transform(cil(0.42, 0.36, 6.2, 8, marmer, seed=i), B @ T(-10.8 + i * 1.66, 0.9, zz)))
    for j in range(1, 5):
        for xx in (-10.8, 10.8):
            m.append(transform(cil(0.42, 0.36, 6.2, 8, marmer, seed=j), B @ T(xx, 0.9, -4.6 + j * 1.84)))
    m.append(transform(doos(20, 5.5, 7, K('#e2d9c6')), B @ T(0, 3.6, 0)))           # cella
    archi = K('#c83a2c') if kleur else marmer
    fries = K('#2d5aa8') if kleur else marmer
    m.append(transform(doos(23.5, 0.7, 10.6, archi), B @ T(0, 7.45, 0)))
    m.append(transform(doos(23.7, 0.8, 10.8, fries), B @ T(0, 8.2, 0)))
    m.append(transform(doos(24, 0.25, 11.1, K('#d8b23a') if kleur else marmer), B @ T(0, 8.7, 0)))
    dak = prisma([(-5.7, 0), (5.7, 0), (0, 2.4)], 24, K('#b04a32') if kleur else K('#e6dfcf'))
    m.append(transform(dak, B @ T(0, 8.8, 0) @ Ry(PI / 2)))
    for s in (-1, 1):
        fr = prisma([(-5.3, 0), (5.3, 0), (0, 2.1)], 0.3, K('#2d5aa8') if kleur else marmer)
        m.append(transform(fr, B @ T(s * 11.95, 8.85, 0) @ Ry(PI / 2)))
    mesh = samen(*m)
    if kleur:                                                                    # triglyfen
        rng = np.random.default_rng(3)
        c = mesh.centra()
        sel = (c[:, 1] > py + 7.8) & (c[:, 1] < py + 8.6)
        idx = np.nonzero(sel)[0]
        rood = (np.floor((c[idx, 0] - px) / 1.2).astype(int) % 2) == 0
        mesh.kl[idx[rood]] = K('#c83a2c')
        del rng
    return mesh


ATHLICHT = licht(key=(-0.45, 0.75, 0.5), fk=0.38, keycol=(1.0, 0.9, 0.75), kk=0.72, sky=(0.62, 0.72, 0.9),
                 gnd=(0.62, 0.52, 0.4), ambk=0.62, rimcol=(1.0, 0.85, 0.65), rimk=0.4,
                 fogcol=(0.82, 0.86, 0.92), fogd=0.0045, fog0=20)


def athene(ctx, sc, cam, u, kleur=0.0, extra=None, L=ATHLICHT, donker=0.0):
    lucht(ctx, cam, (0.42, 0.62, 0.9), (0.98, 0.88, 0.72), zon=(-0.4, 0.35, -1), donker=donker)
    zet(sc, statisch('athene', bouw_athene_ver))
    wit = statisch('parth_wit', lambda: bouw_parthenon(False))
    kl = statisch('parth_kl', lambda: bouw_parthenon(True))
    m = Mesh(wit.v, wit.f, wit.kl * (1 - kleur) + kl.kl * kleur)
    sc.add(m, None, 0, 1)
    zet(sc, statisch('agora', bouw_agora))
    if extra:
        extra(sc)
    sc.render(ctx, cam, L)


def bouw_agora():
    from lowpoly import samen, transform
    L = []
    tegels = vlakmesh(14, 14, 28, 28, K('#dccaa6'), vari=0.06, seed=4)
    tegels.kleur(lambda c: np.clip(K('#dccaa6') * (0.9 + 0.12 * (((np.floor(c[:, 0] / 2) + np.floor(c[:, 2] / 2)) % 2)[:, None])), 0, 1))
    L.append((transform(tegels, T(0, 0.01, -4)), 0, 0))
    st = []
    for i in range(13):
        z = 5 - i * 2.2
        st.append(transform(cil(0.24, 0.21, 4.2, 8, K('#efe8d8'), seed=i), T(-6.5, 0, z)))
    st.append(transform(doos(3.6, 0.5, 29, K('#e9e0cc')), T(-7.6, 4.45, -8)))
    st.append(transform(doos(0.4, 4.4, 29, K('#c9b48c')), T(-9.3, 2.2, -8)))
    st.append(transform(prisma([(-2.0, 0), (2.0, 0), (0.3, 1.3)], 29.5, K('#b5523b')), T(-7.6, 4.7, -8)))
    st.append(transform(doos(4, 0.25, 29, K('#d6c6a4')), T(-7.6, 0.12, -8)))
    L.append((samen(*st), 0, 1))
    rng = np.random.default_rng(8)
    for k, (x, z) in enumerate(((-8.5, -6), (-3.8, -11), (9.5, -18), (-4.5, 6))):
        L.append((transform(cil(0.15, 0.1, 1.8, 6, K('#6b5236'), seed=k), T(x, 0, z) @ Rz(0.1)), 0, 1))
        for j in range(3):
            L.append((transform(bol(1.0, 0.7, 1.0, 7, 4, K('#8a9a62'), jit=0.2, seed=k * 3 + j),
                                T(x + rng.uniform(-0.6, 0.6), 2.0 + rng.uniform(0, 0.6), z + rng.uniform(-0.6, 0.6))), 0, 1))
    return L


BURGERS = [(-2.4, -2.2, '#d9cfb4'), (2.6, -2.8, '#b0563f'), (-3.6, 1.0, '#8aa1c9'), (3.3, 0.4, '#c9b27c'),
           (-1.2, -4.6, '#7d9a6a'), (1.4, -5.6, '#e9e1cc'), (4.6, -3.8, '#8aa1c9'), (-4.8, -3.2, '#b0563f'),
           (-0.4, -7.5, '#c9b27c'), (5.2, -8.0, '#d9cfb4')]


def burgers(sc, u, doel=(0, 1.6, 0), staren=1.0, lod=0):
    for k, (x, z, kl) in enumerate(BURGERS):
        dx, dz = doel[0] - x, doel[2] - z
        ya = math.atan2(dx, dz)
        basis = ya * staren + (1 - staren) * (k * 1.3)
        st = variant(ATHENER, shirt=K(kl), broek=K(kl), baard=K('#2e2118') if k % 2 else K('#5a4a3a'))
        p = dict(hoofd=(0.0, -0.05, 0.0), blik='bang' if staren > 0.5 and k % 3 == 0 else 'neutraal',
                 knip=knipper(u, k), al=(0.05, 0.1, 0.3 + 0.2 * math.sin(u + k)))
        mens(sc, T(x, 0, z) @ Ry(basis), p, st, lod=lod, seed=k)


# ------------------------------------------------------------------ Thermopylae
def bouw_thermo():
    from lowpoly import samen, transform
    L = []
    grond = vlakmesh(30, 50, 40, 240, K('#cdb184'), vari=0.08, seed=2,
                     hoogte=lambda x, z: 0.0 if abs(z) < 8 and abs(x) < 6 else 0.25 * math.sin(x * 0.7 + z * 0.3))
    L.append((transform(grond, T(0, 0, -90)), 0, 0))
    zee = vlakmesh(16, 40, 300, 600, K('#3f7fa8'), vari=0.05, seed=3)
    L.append((transform(zee, T(160, -0.4, -150)), 0.1, -1))
    for (x, z, rx, ry, kl) in ((260, -200, 120, 60, '#7d8fa8'), (320, -40, 150, 70, '#8597ae'),
                               (220, -420, 160, 90, '#7a8ca5')):
        L.append((transform(bol(rx, ry, 120, 10, 6, K(kl), jit=0.15, seed=int(z) & 255), T(x, -10, z)), 0, -1))
    rng = np.random.default_rng(4)
    rots = []
    for k, z in enumerate(np.arange(30, -260, -9)):
        h = rng.uniform(26, 44)
        rots.append(transform(bol(rng.uniform(6, 9), h, rng.uniform(6, 8), 8, 6, K('#8f7a5f'), jit=0.2,
                                  seed=k, vari=0.1), T(-13 - rng.uniform(0, 4), 0, z)))
        rots.append(transform(bol(4, 3, 4, 6, 4, K('#6f7f4a'), jit=0.3, seed=k + 50),
                              T(-8.5 - rng.uniform(0, 2), rng.uniform(2, 14), z + rng.uniform(-3, 3))))
    L.append((samen(*rots), 0, 1))
    muur = []
    for x in np.arange(-6.5, 7, 0.9):                                             # Phocische muur
        muur.append(transform(doos(0.95, rng.uniform(1.0, 1.4), 0.9, K('#a99a82'), seed=int(x * 10) & 255, jit=0.04),
                              T(x, 0.6, 7.0)))
    L.append((samen(*muur), 0, 1))
    return L


THLICHT = licht(key=(0.3, 0.55, -0.75), fk=0.4, keycol=(1.0, 0.82, 0.6), kk=0.78, sky=(0.6, 0.66, 0.82),
                gnd=(0.6, 0.48, 0.36), ambk=0.6, rimcol=(1.0, 0.75, 0.5), rimk=0.5,
                fogcol=(0.86, 0.8, 0.72), fogd=0.008, fog0=12)


def thlicht(donker):
    return licht(**{**THLICHT, 'kk': THLICHT['kk'] * (1 - 0.7 * donker), 'ambk': THLICHT['ambk'] * (1 - 0.45 * donker),
                    'fogcol': tuple(mixv(THLICHT['fogcol'], (0.3, 0.28, 0.3), donker)),
                    'rimk': THLICHT['rimk'] * (1 - 0.5 * donker)})


LEGER_KL = [K(k) for k in ('#d7a93c', '#2f4f8f', '#a3352a', '#e2d3a8', '#5a7a3a', '#3a3a6a')]


def leger(sc, u, z0=-30, z1=-200, n=650, voor=0.0, seed=1):
    """Het Perzische leger als goedkope sprites."""
    rng = np.random.default_rng(seed)
    for k in range(n):
        z = rng.uniform(z1, z0) + voor
        breed = 6.0 if z > -90 else 6 + (-90 - z) * 0.5
        x = rng.uniform(-5.0, min(breed, 40))
        kl = LEGER_KL[rng.integers(len(LEGER_KL))]
        fase = rng.uniform(0, 6)
        vlag = rng.random() < 0.03

        def fn(c, sx, sy, s, kl=kl, fase=fase, vlag=vlag):
            if s < 0.4:
                return
            b = s * 0.5
            hh = s * 1.75
            dy = math.sin(u * 6 + fase) * s * 0.03
            c.set_source_rgb(*kl)
            c.rectangle(sx - b / 2, sy - hh * 0.8 + dy, b, hh * 0.8)
            c.fill()
            c.set_source_rgb(0.9, 0.85, 0.7)
            c.arc(sx, sy - hh * 0.88 + dy, s * 0.13, 0, 2 * PI)
            c.fill()
            c.set_source_rgb(0.35, 0.25, 0.15)
            c.set_line_width(max(0.6, s * 0.03))
            c.move_to(sx + b * 0.6, sy + dy)
            c.line_to(sx + b * 0.8, sy - hh * 1.35 + dy)
            c.stroke()
            if vlag:
                c.set_source_rgb(0.75, 0.15, 0.12)
                c.rectangle(sx + b * 0.8, sy - hh * 2.2, s * 0.9, s * 0.55)
                c.fill()
                c.move_to(sx + b * 0.8, sy)
                c.line_to(sx + b * 0.8, sy - hh * 2.2)
                c.stroke()
        sc.sprite((x, 0, z), fn, laag=1)


def pijlen(sc, u, start, n=900, seed=2, duur=1.6, doel_z=0.0, spreiding=7.0):
    """Pijlenregen: parabolen van het leger naar de Griekse linie."""
    rng = np.random.default_rng(seed)
    for k in range(n):
        ts = start + rng.uniform(0, 2.4)
        s = (u - ts) / duur
        if s < 0 or s > 1.02:
            continue
        x0 = rng.uniform(-4, 8)
        a = np.array([x0, 1.5, -60 - rng.uniform(0, 40)])
        b = np.array([rng.uniform(-spreiding, spreiding), 0.2, doel_z + rng.uniform(-3, 6)])
        top = rng.uniform(28, 40)

        def p(s):
            q = a + (b - a) * s
            q[1] += top * 4 * s * (1 - s)
            return q
        s = min(s, 1.0)
        kop = p(s)
        rich = norm(kop - p(max(s - 0.01, 0)))
        sc.lijn(kop - rich * 0.85, kop, 0.03, (0.15, 0.1, 0.07, 0.95), laag=1)


def thermo(ctx, sc, cam, u, extra=None, donker=0.0, leger_aan=True, voor=0.0):
    lucht(ctx, cam, (0.45, 0.58, 0.82), (1.0, 0.82, 0.6), zon=(0.3, 0.12, -1), donker=donker)
    zet(sc, statisch('thermo', bouw_thermo))
    if leger_aan:
        leger(sc, u, voor=voor)
    if extra:
        extra(sc)
    sc.render(ctx, cam, thlicht(donker))


FALANX_X = [-4.4, -3.55, -2.7, -1.85, -1.0, -0.15, 0.7, 1.55, 2.4, 3.25, 4.1]
KYRAN_SLOT = 5


def falanx(sc, u, kyran=None, pijl_n=0, lod_ver=True, schilden_op=0.0, z=0.0, skip=()):
    for k, x in enumerate(FALANX_X):
        if k == KYRAN_SLOT or k in skip:
            continue
        sway = math.sin(u * 1.5 + k) * 0.02
        p = dict(al=(1.25 + 0.6 * schilden_op, 0.2, 1.4 - 0.5 * schilden_op), ar=(0.4, 0.25, 0.6),
                 hoofd=(0.0, -0.1 * schilden_op, 0.0), heup=0.93 - 0.08 * schilden_op, romp=0.15 * schilden_op,
                 bl=(0.25, 0.3), br=(-0.15, 0.25))
        lod = 1 if (not lod_ver or abs(x - FALANX_X[KYRAN_SLOT]) < 2) else 0
        a = spartaan(sc, T(x, 0, z + sway) @ Ry(PI), p, t=u, schild_aan=False, pijlen=0, seed=k, lod=lod)
        Ms = a['romp'] @ T(0.12, 0.25 + 0.35 * schilden_op, 0.38) @ Rx(-0.5 * schilden_op)
        schild(sc, Ms, pijlen=pijl_n, seed=k)
    if kyran:
        kyran(sc)


# ------------------------------------------------------------------ shots
class Shots:
    def __init__(self, duren, ev):
        self.d = duren
        self.ev = ev

    def e(self, nr, woord, standaard):
        v = self.ev.get(str(nr), {}).get(woord)
        return float(v) if v is not None else standaard * self.d[nr - 1]

    def frame(self, nr, u):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        ctx.set_antialias(cairo.ANTIALIAS_GOOD)
        getattr(self, f's{nr}')(surf, ctx, u, self.d[nr - 1])
        return surf

    # ---------- schuur
    MACH = (0.45, 0, -0.9)

    def s1(self, surf, ctx, u, d):
        tm_ = self.e(1, 'machine', 0.6)
        k = sm((u - tm_ + 0.2) / 0.9)
        yaw = 0.9 * sm((u - tm_ + 0.4) / 0.6)
        p = dict(blik='blij', knip=knipper(u), hoofd=(yaw * 0.9, -0.03, 0.04 * math.sin(u * 2)),
                 ogen=(0.6 * yaw, 0), al=(0.1, 0.1, 0.2), ar=(0.15, 0.12, 0.6 + 0.3 * math.sin(u * 3)), wang=0.3)
        pos = mixv((-0.22, 1.74, 0.62), (0.25, 1.55, 3.2), k) + zweef(u, 0.02)
        doel = mixv((-0.35, 1.7, -0.4), (0.2, 1.1, -0.7), k)
        cam = Cam(pos, doel, mix(34, 44, k))
        sc = Scene()

        def extra(sc):
            mens(sc, T(-0.35, 0, -0.4) @ Ry(0.15), p, KYRAN)
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, 0.6 + 0.4 * math.sin(u * 4))
        schuur(ctx, sc, cam, u, extra)
        vignet(ctx, 0.5)
        tm.meter(ctx, 100, u)
        sticker(ctx, 330, 470, 'KYRAN', u - self.e(1, 'kyran', 0.1), 'oranje', -4, 62)
        sticker(ctx, 720, 610, '1 RULE', u - self.e(1, 'rule', 0.9), 'geel', 4, 56)

    def s2(self, surf, ctx, u, d):
        p = dict(blik='bang', knip=0, hoofd=(0.75, -0.12, 0), ogen=(0.8, 0.3), al=(0.1, 0.1, 0.2), ar=(0.2, 0.1, 0.4))
        pos = np.array((0.05, 1.5, 1.75)) + zweef(u, 0.01) + (0, 0, -0.3 * sm(u / d))
        cam = Cam(pos, (0.05, 1.28, -0.65), 40)
        sc = Scene()

        def extra(sc):
            mens(sc, T(-0.35, 0, -0.4) @ Ry(0.15), p, KYRAN)
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, 1.0)
        schuur(ctx, sc, cam, u, extra)
        vignet(ctx, 0.6)
        tm.meter(ctx, 100, u)
        sticker(ctx, 540, 560, "RULE #1: DON'T TOUCH THAT", u - 0.1, 'rood', -3, 56)

    def s3(self, surf, ctx, u, d):
        tp = max(self.e(3, 'it', 0.6), 0.5)
        druk = sm((u - tp + 0.15) / 0.15)
        arm = mix(2.7, 1.1, sm((u - tp + 0.35) / 0.3))
        p = dict(blik='shock' if u < tp else 'bang', hoofd=(0.2, 0.2, 0), ogen=(0.3, 0.6),
                 al=(arm, 0.05, 0.25), ar=(0.2, 0.1, 0.4), romp=0.25)
        schud = np.array([math.sin(u * 70), math.cos(u * 60), 0]) * 0.02 * druk
        cam = Cam(np.array((0.1, 1.6, 1.5)) + schud, (0.25, 1.1, -0.8), 42)
        sc = Scene()

        def extra(sc):
            mens(sc, T(-0.05, 0, -0.68) @ Ry(1.98), p, KYRAN)
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, 1.0, druk)
        schuur(ctx, sc, cam, u, extra)
        if druk > 0:
            stralen(ctx, 560, 1000, u * 3, (1, 1, 1), 0.25 * druk)
        flits(ctx, sm((u - tp) / (d - tp + 1e-3)) * 1.0)
        tm.meter(ctx, 100, u)

    # ---------- Athene
    def kyran_ath(self, sc, u, p=None, pos=(0, 0, 0), yaw=0.0):
        q = dict(knip=knipper(u))
        if p:
            q.update(p)
        return mens(sc, T(*pos) @ Ry(yaw), q, KYRAN)

    def s4(self, surf, ctx, u, d):
        tpaint = self.e(4, 'painted', 0.78)
        kleur = sm((u - tpaint + 0.2) / 0.6)
        k = sm((u - 1.3) / 2.4)
        k2 = sm((u - 3.7) / (d - 3.7))
        pos = mixv((0.5, 1.75, -2.0), (3.5, 5.5, 9), k) + mixv((0, 0, 0), (2.5, 1.5, -12), k2)
        doel = mixv((0, 1.5, 0), (12, 10, -95), sm((u - 1.3) / 1.8))
        cam = Cam(pos, doel, mix(40, 32, k2))
        sc = Scene()

        def extra(sc):
            self.kyran_ath(sc, u, dict(blik='shock' if u < 2.5 else 'blij', hoofd=(0.0, -0.2 * k, 0),
                                       ogen=(0, -0.6 * k), al=(0.4, 0.3, 1.0), ar=(0.4, 0.3, 1.0)), yaw=PI)
            machine(sc, T(-1.3, 0, 0.4) @ Ry(0.5), u, 0.4)
            burgers(sc, u, staren=0.3)
        athene(ctx, sc, cam, u, kleur, extra)
        if u < 0.5:
            flits(ctx, 1 - u / 0.5)
        vignet(ctx, 0.35)
        tm.meter(ctx, 100, u)
        sticker(ctx, 300, 640, 'BRAND NEW', u - self.e(4, 'brand', 0.45), 'wit', -5, 52)
        sticker(ctx, 760, 760, 'IT WAS PAINTED!', u - tpaint, 'geel', 4, 56)

    def s5(self, surf, ctx, u, d):
        tsoc = self.e(5, 'barefoot', 0.5)
        wk = sm((u - tsoc + 0.3) / 2.2)
        soc_pos = mixv((5.5, 0, -2.5), (0.95, 0, -0.15), wk)
        soc_yaw = math.atan2(-soc_pos[0], -soc_pos[2] + 0.0001)
        k = sm((u - tsoc) / 1.5)
        pos = mixv((-0.25, 1.75, 1.6), (-1.6, 1.85, 2.4), k) + zweef(u, 0.02)
        doel = mixv((0.0, 1.62, 0.0), (0.5, 1.5, -0.3), k)
        cam = Cam(pos, doel, mix(34, 42, k))
        sc = Scene()

        def extra(sc):
            kijk = math.atan2(soc_pos[0], soc_pos[2]) if u > tsoc + 0.6 else 0.25 * math.sin(u * 2.2)
            self.kyran_ath(sc, u, dict(blik='bang', wang=0.6, hoofd=(kijk * 0.8, 0, 0), ogen=(0.5 * math.sin(u * 2.2), 0),
                                       al=(0.1, 0.1, 0.9), ar=(0.1, 0.1, 0.9)))
            machine(sc, T(-1.3, 0, 0.4) @ Ry(0.5), u, 0.4)
            burgers(sc, u, staren=1.0)
            st = loop(u * 0.9) if wk < 0.98 else {}
            mens(sc, T(*soc_pos) @ Ry(soc_yaw), dict(st, blik='denk', knip=knipper(u, 2)), SOCRATES, seed=7)
        athene(ctx, sc, cam, u, 1.0, extra)
        vignet(ctx, 0.4)
        tm.meter(ctx, 100, u)
        sticker(ctx, 760, 520, 'STARING...', u - self.e(5, 'stares', 0.1), 'wit', 5, 50)
        sticker(ctx, 300, 640, 'BAREFOOT?!', u - tsoc, 'geel', -4, 54)

    # dialoog: Kyran op (0,0,0) kijkt naar Socrates op (0.95,0,-0.15)
    SOC = (0.95, 0, -0.15)

    def dialoog(self, ctx, u, d, spreker, kp, sp, sticker_fn=None, schild_soc=False, schild_ky=0.0, nabij=0.0):
        ky_yaw = math.atan2(self.SOC[0], self.SOC[2])
        so_yaw = math.atan2(-self.SOC[0], -self.SOC[2])
        if spreker == 'soc':
            pos = np.array((-1.0, 1.82, 0.8)) + zweef(u, 0.012, 1) + (0.25 * nabij, -0.03 * nabij, -0.15 * nabij)
            cam = Cam(pos, (0.95, 1.66, -0.15), 30 - 4 * nabij)
        elif spreker == 'ky':
            pos = np.array((2.0, 1.82, -0.75)) + zweef(u, 0.012, 2)
            cam = Cam(pos, (0.0, 1.64, 0.0), 30)
        else:
            pos = np.array((0.5, 1.55, 4.3)) + zweef(u, 0.015, 3)
            cam = Cam(pos, (0.47, 1.3, -0.1), 36)
        sc = Scene()

        def extra(sc):
            q = dict(knip=knipper(u))
            q.update(kp)
            a = mens(sc, Ry(ky_yaw), q, KYRAN)
            q = dict(knip=knipper(u, 3))
            q.update(sp)
            b = mens(sc, T(*self.SOC) @ Ry(so_yaw), q, SOCRATES, seed=7)
            burgers(sc, u, staren=0.5)
            machine(sc, T(-1.3, 0, 0.4) @ Ry(0.5), u, 0.4)
            if schild_soc or schild_ky > 0:
                ms = b['romp'] @ T(0.32, 0.0, 0.25) @ Ry(0.6)
                mk = a['romp'] @ T(0.33, -0.05, 0.2) @ Ry(0.7)
                M = ms if schild_ky <= 0 else mixv(ms, mk, sm(schild_ky))
                schild(sc, np.asarray(M), seed=3)
        athene(ctx, sc, cam, u, 1.0, extra)
        vignet(ctx, 0.45)
        tm.meter(ctx, 100, u)
        if sticker_fn:
            sticker_fn(ctx)

    def s6(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'soc', dict(blik='bang'),
                     dict(blik='denk', kaak=praat(u, 0.1, d - 0.25), hoofd=(0.15 * math.sin(u), 0.05, 0.1)))

    def s7(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'ky', dict(blik='bang', wang=0.8, kaak=praat(u, 0.05, d - 0.15),
                                          hoofd=(0, 0.05, -0.12)), dict(blik='denk'),
                     lambda c: sticker(c, 760, 520, 'TECHNICALLY TRUE', u - 0.5, 'wit', 5, 46))

    def s8(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'soc', dict(blik='neutraal'),
                     dict(blik='denk', kaak=praat(u, 0.05, d - 0.2), hoofd=(0.1, 0.12, -0.08), romp=0.12), nabij=sm(u / d))

    def s9(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'ky', dict(blik='neutraal', kaak=praat(u, 0.05, d - 0.3), hoofd=(0, 0, 0.1),
                                          al=(0.5, 0.6, 1.3), ar=(0.5, 0.6, 1.3)), dict(blik='denk'))

    def s10(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'soc', dict(blik='blij'),
                     dict(blik='blij', kaak=praat(u, 0.05, d - 0.25), hoofd=(0.05, -0.05, 0.1)),
                     lambda c: kaart(c, 540, 470, "SOCRATES' WHOLE THING:", '"I KNOW THAT I KNOW NOTHING"',
                                     u - self.e(10, 'wiser', 0.4), 960, 50))

    def s11(self, surf, ctx, u, d):
        """BOOM — dat is Socrates."""
        tboom = self.e(11, 'socrates', 0.08)
        tw = self.e(11, 'wrote', 0.4)
        tb = self.e(11, 'barefoot', 0.6)
        tbat = self.e(11, 'battle', 0.8)
        boom = u >= tboom
        hoek = 0.9 * sm((u - tboom) / (d - tboom)) - 0.45
        if not boom:
            pos = np.array((-0.72, 1.8, 0.42)) + (0.25 * u, -0.05 * u, -0.15 * u)
            cam = Cam(pos, (0.95, 1.7, -0.15), 30 - 12 * sm(u / tboom))
        else:
            c = np.array((0.95, 1.45, -0.15))
            r = 2.4 - 0.3 * sm((u - tboom) / 1.5)
            pos = c + np.array((math.sin(hoek) * r, 0.25, math.cos(hoek) * r))
            cam = Cam(pos, c + (0, 0.15, 0), 40)
        sc = Scene()
        strijd = sm((u - tbat) / 0.35)

        def extra(sc):
            ky_yaw = math.atan2(self.SOC[0], self.SOC[2])
            so_yaw = math.atan2(-self.SOC[0], -self.SOC[2])
            if not boom:
                mens(sc, Ry(ky_yaw), dict(blik='blij', knip=knipper(u)), KYRAN)
            yaw = so_yaw if not boom else 0.3 * hoek
            p = dict(blik='blij', knip=knipper(u, 4), hoofd=(0.0, -0.12, 0.08), al=(0.05, 0.12, 0.25),
                     ar=(2.5, 0.15, 0.5), wang=0.2)
            if u > tb and u < tbat:
                p.update(blik='denk', hoofd=(0.2, 0.0, -0.1))
            if strijd > 0:
                p.update(blik='boos', al=(1.25, 0.2, 1.4), ar=(0.5, 0.3, 0.8), bl=(0.3, 0.3), br=(-0.25, 0.3))
            a = mens(sc, T(*self.SOC) @ Ry(yaw), p, SOCRATES, seed=7)
            if strijd > 0:
                schild(sc, a['romp'] @ T(0.45, 0.15 + 0.3 * (1 - strijd), 0.12) @ Ry(1.0), seed=4)
                h = punt(a['handr'])
                dd = norm(punt(a['romp'], (0, 0.08, 1)) - punt(a['romp']))
                speer(sc, h - dd * 0.9, h + dd * 1.3)
        if boom:
            ctx.set_source_rgb(0.12, 0.08, 0.2)
            ctx.paint()
            g = cairo.RadialGradient(540, 800, 50, 540, 900, 1200)
            g.add_color_stop_rgb(0, 0.95, 0.55, 0.25)
            g.add_color_stop_rgb(1, 0.35, 0.12, 0.25)
            ctx.set_source(g)
            ctx.paint()
            stralen(ctx, 540, 820, u, (1, 0.85, 0.5), 0.18)
            extra(sc)
            sc.render(ctx, cam, licht(key=(0.4, 0.6, 0.8), keycol=(1, 0.88, 0.7), kk=0.75, sky=(0.75, 0.6, 0.7),
                                      gnd=(0.5, 0.3, 0.3), ambk=0.62, rimcol=(1.0, 0.6, 0.35), rimk=0.9))
        else:
            athene(ctx, sc, cam, u, 1.0, extra)
        vignet(ctx, 0.45)
        tm.meter(ctx, 100, u)
        if boom:
            tt = u - tboom
            flits(ctx, 1 - tt / 0.25)
            # naamkaart
            s = terug(tt / 0.35)
            ctx.save()
            ctx.translate(540, 1560)
            ctx.scale(s, s)
            ctx.rotate(math.radians(-3))
            ctx.set_source_rgba(0, 0, 0, 0.4)
            rrect(ctx, -430 + 8, -105 + 12, 860, 210, 30)
            ctx.fill()
            ctx.set_source_rgb(0.98, 0.96, 0.9)
            rrect(ctx, -430, -105, 860, 210, 30)
            ctx.fill()
            ctx.set_source_rgb(0.86, 0.2, 0.16)
            rrect(ctx, -430, -105, 860, 26, 13)
            ctx.fill()
            ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(118)
            e = ctx.text_extents('SOCRATES')
            ctx.set_source_rgb(0.1, 0.1, 0.12)
            ctx.move_to(-e.width / 2 - e.x_bearing, 30)
            ctx.show_text('SOCRATES')
            ctx.set_font_size(40)
            e = ctx.text_extents('PHILOSOPHER  ·  ATHENS  ·  470–399 BC')
            ctx.set_source_rgb(0.78, 0.33, 0.18)
            ctx.move_to(-e.width / 2 - e.x_bearing, 85)
            ctx.show_text('PHILOSOPHER  ·  ATHENS  ·  470–399 BC')
            ctx.restore()
            sticker(ctx, 300, 340, '#1 PHILOSOPHER EVER', u - self.e(11, 'famous', 0.2), 'geel', -6, 46)
            sticker(ctx, 770, 450, 'NEVER WROTE A BOOK', u - tw, 'wit', 5, 44)
            sticker(ctx, 210, 760, 'BAREFOOT ON ICE', u - tb, 'blauw', -4, 42)
            sticker(ctx, 890, 880, 'WAR HERO', u - tbat, 'rood', 6, 54)
            sticker(ctx, 210, 1010, 'SAVED HIS FRIEND', u - self.e(11, 'saved', 0.9), 'wit', -3, 38)
        else:
            sticker(ctx, 540, 600, 'WAIT...', u - 0.0, 'zwart', -3, 70)

    def s12(self, surf, ctx, u, d):
        tsh = self.e(12, 'shield', 0.2)
        tbe = self.e(12, 'beside', 0.68)
        tnev = self.e(12, 'never', 0.84)
        geef = sm((u - tnev) / 0.6)
        p_s = dict(blik='denk' if u < tnev else 'blij', kaak=praat(u, 0.1, d - 0.3),
                   al=(1.2 - 0.3 * geef, 0.25, 1.3), ar=(0.5 + 0.4 * math.sin(u * 2) * (u < tbe), 0.4, 1.2),
                   hoofd=(0.0, 0.05, 0.05 * math.sin(u * 1.7)))
        p_k = dict(blik='neutraal' if u < tnev else 'blij', al=(0.3 + 0.9 * geef, 0.2, 1.2 * geef + 0.2))
        spreker = 'twee'
        self.dialoog(ctx, u, d, spreker, p_k, p_s, schild_soc=True, schild_ky=geef)
        # infokaart: bovenaanzicht van overlappende schilden
        t = u - tsh
        if t > 0:
            s = terug(t / 0.35)
            ctx.save()
            ctx.translate(540, 520)
            ctx.scale(s, s)
            ctx.set_source_rgba(0, 0, 0, 0.3)
            rrect(ctx, -400 + 6, -150 + 10, 800, 300, 28)
            ctx.fill()
            ctx.set_source_rgb(0.98, 0.95, 0.88)
            rrect(ctx, -400, -150, 800, 300, 28)
            ctx.fill()
            ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(44)
            ctx.set_source_rgb(0.78, 0.33, 0.18)
            ctx.move_to(-370, -95)
            ctx.show_text('THE SHIELD WALL')
            for k in range(5):
                x = -260 + k * 130
                actief = k == 2 and u > tbe
                ctx.set_source_rgb(*((0.86, 0.2, 0.16) if not actief else (1, 0.75, 0.15)))
                ctx.arc(x, 30, 72, 0, 2 * PI)
                ctx.fill()
                ctx.set_source_rgb(0.79, 0.6, 0.23)
                ctx.set_line_width(8)
                ctx.arc(x, 30, 72, 0, 2 * PI)
                ctx.stroke()
                ctx.set_source_rgb(0.15, 0.12, 0.1)
                ctx.arc(x + 30, 30, 16, 0, 2 * PI)
                ctx.fill()
            if u > tbe:
                ctx.set_source_rgb(1, 1, 1)
                ctx.set_font_size(34)
                ctx.move_to(-110, 135)
                ctx.show_text('covers HIM ->')
            ctx.restore()

    def s13(self, surf, ctx, u, d):
        self.dialoog(ctx, u, d, 'ky', dict(blik='blij', kaak=praat(u, 0.05, d - 0.3), al=(1.3, 0.2, 1.4), wang=0.4),
                     dict(blik='blij', hoofd=(0, 0.15 * math.sin(u * 6), 0)), schild_ky=1.0)

    def s14(self, surf, ctx, u, d):
        tg = self.e(14, 'glitches', 0.25)
        g = sm((u - tg) / 0.4) * (0.6 + 0.4 * math.sin(u * 23))
        pos = np.array((-0.6, 1.4, 2.6)) + zweef(u, 0.03)
        cam = Cam(pos, (-0.6, 1.0, 0.0), 40)
        sc = Scene()

        def extra(sc):
            mens(sc, T(-0.1, 0, 0.1) @ Ry(-0.9), dict(blik='shock' if u > tg else 'bang', al=(1.0, 0.2, 0.4)), KYRAN)
            machine(sc, T(-1.3, 0, 0.4) @ Ry(0.5), u, 1.0 if u > tg else 0.4)
            burgers(sc, u, staren=1.0)
        athene(ctx, sc, cam, u, 1.0, extra)
        if u > tg:
            tm_ = (u * 30) % 5
            if tm_ < 3:
                ctx.set_source_rgba(0.5, 1, 1, 0.12)
                ctx.paint()
        glitch(surf, ctx, g, int(u * 30))
        flits(ctx, sm((u - d + 0.3) / 0.3))
        vignet(ctx, 0.5)
        tm.meter(ctx, 100, u)
        sticker(ctx, 540, 1500, 'SOCRATES IN 480 BC: 10 YEARS OLD', u - self.e(14, '50', 0.55), 'wit', -3, 40)

    # ---------- Thermopylae
    def kyran_falanx(self, u, p=None, schild_op=0.0, pijl_n=0, z=0.0):
        def fn(sc):
            q = dict(knip=knipper(u), al=(1.25 + 0.6 * schild_op, 0.2, 1.4 - 0.5 * schild_op),
                     bl=(0.25, 0.3), br=(-0.15, 0.25), heup=0.93 - 0.08 * schild_op)
            if p:
                q.update(p)
            a = mens(sc, T(FALANX_X[KYRAN_SLOT], 0, z) @ Ry(PI), q, KYRAN)
            Ms = a['romp'] @ T(0.12, 0.25 + 0.35 * schild_op, 0.38) @ Rx(-0.5 * schild_op)
            schild(sc, Ms, pijlen=pijl_n, seed=99)
            return a
        return fn

    def s15(self, surf, ctx, u, d):
        k = sm(u / d)
        pos = mixv((14, 16, 30), (3.5, 3.2, 9.5), k)
        doel = mixv((0, 0, -60), (0, 1.2, -12), k)
        cam = Cam(pos, doel, 42)
        sc = Scene()

        def extra(sc):
            falanx(sc, u, self.kyran_falanx(u, dict(blik='shock', hoofd=(0.4, 0, 0))))
            machine(sc, T(2.0, 0, 3.5) @ Ry(0.4), u, 0.5)
        thermo(ctx, sc, cam, u, extra)
        if u < 0.45:
            flits(ctx, 1 - u / 0.45)
        vignet(ctx, 0.4)
        tm.meter(ctx, 100, u)
        sticker(ctx, 300, 650, '300 SPARTANS', u - self.e(15, 'greeks', 0.5), 'geel', -5, 52)
        sticker(ctx, 720, 760, '~7,000 GREEKS', u - self.e(15, '7', 0.38), 'blauw', 4, 50)
        sticker(ctx, 600, 880, 'PERSIANS: 100,000+', u - self.e(15, 'biggest', 0.75), 'rood', -3, 52)

    def s16(self, surf, ctx, u, d):
        """Spartaan: 'You. New guy. Get in line.'"""
        sp = (FALANX_X[KYRAN_SLOT] + 0.85, 0, 0)
        kaak = praat(u, 0.05, d - 0.15)
        pos = np.array((sp[0] - 0.5, 1.5, -2.2)) + zweef(u, 0.01)
        cam = Cam(pos, (sp[0], 1.65, 0.0), 36, roll=0.05)
        sc = Scene()

        def extra(sc):
            spartaan(sc, T(*sp) @ Ry(PI + 0.5), dict(ar=(1.35, 0.4, 0.2), al=(0.6, 0.2, 1.2), hoofd=(0.2, 0.05, 0),
                                                       blik='boos', kaak=kaak), t=u, speer_aan=False, seed=3)
            falanx(sc, u, None, skip=(KYRAN_SLOT + 1,))
        thermo(ctx, sc, cam, u, extra)
        vignet(ctx, 0.5)
        tm.meter(ctx, 100, u)

    def s17(self, surf, ctx, u, d):
        pos = np.array((FALANX_X[KYRAN_SLOT] + 0.3, 1.75, -1.0)) + zweef(u, 0.01)
        cam = Cam(pos, (FALANX_X[KYRAN_SLOT], 1.67, 0.0), 30)
        sc = Scene()

        def extra(sc):
            a = mens(sc, T(FALANX_X[KYRAN_SLOT], 0, 0.3) @ Ry(PI), dict(blik='shock', kaak=praat(u, 0.02, d - 0.15),
                                                                      al=(0.6, 0.6, 1.4), ar=(0.6, 0.6, 1.4),
                                                                      hoofd=(-0.1, -0.05, 0.1)), KYRAN)
            del a
            falanx(sc, u, None)
        thermo(ctx, sc, cam, u, extra)
        vignet(ctx, 0.5)
        tm.meter(ctx, 100, u)
        sticker(ctx, 540, 520, 'NO CHOICE', u - 0.4, 'zwart', 4, 60)

    def s18(self, surf, ctx, u, d):
        ta = self.e(18, 'fire', 0.18)
        donker = sm((u - self.e(18, 'block', 0.7) + 0.3) / 1.0) * 0.75
        k = sm(u / d)
        pos = np.array((FALANX_X[KYRAN_SLOT] + 0.7, 1.3, 2.0)) + (0, 0, -0.4 * k)
        doel = mixv((FALANX_X[KYRAN_SLOT], 1.7, 0), (-1, 22, -40), sm((u - ta) / 1.2))
        cam = Cam(pos, doel, 48)
        sc = Scene()

        def extra(sc):
            falanx(sc, u, self.kyran_falanx(u, dict(blik='shock', hoofd=(0, -0.6, 0), ogen=(0, -0.8))))
            pijlen(sc, u, ta - 0.6, n=1100, duur=2.2, doel_z=-8)
        thermo(ctx, sc, cam, u, extra, donker=donker)
        vignet(ctx, 0.55 + 0.3 * donker)
        tm.meter(ctx, 100 - 10 * sm((u - 2.0) / 1.5), u)
        sticker(ctx, 540, 600, 'LITERALLY', u - self.e(18, 'block', 0.7), 'wit', -4, 50)

    def s19(self, surf, ctx, u, d):
        sp = (FALANX_X[KYRAN_SLOT] - 0.85, 0, 0)
        pos = np.array((sp[0] + 0.3, 1.45, -2.1)) + zweef(u, 0.01)
        cam = Cam(pos, (sp[0], 1.75, 0.0), 36, roll=-0.04)
        sc = Scene()

        def extra(sc):
            spartaan(sc, T(*sp) @ Ry(PI - 0.25), dict(blik='blij', kaak=praat(u, 0.05, d - 0.2), hoofd=(-0.15, -0.25, 0)),
                     t=u, seed=4)
            pijlen(sc, u + 2.5, 0, n=700, duur=2.2, doel_z=-6)
        thermo(ctx, sc, cam, u, extra, donker=0.75)
        vignet(ctx, 0.75)
        tm.meter(ctx, 90, u)
        sticker(ctx, 540, 560, 'REAL QUOTE  (HERODOTUS)', u - self.e(19, 'shade', 0.6), 'geel', -3, 46)

    def s20(self, surf, ctx, u, d):
        tsh = self.e(20, 'shield', 0.45)
        tco = self.e(20, 'cover', 0.7)
        op = sm((u - tsh) / 0.3)
        treffers = [tsh + 0.35 + k * 0.23 for k in range(12)]
        n_pijl = sum(1 for t in treffers if u > t)
        schok = sum(math.exp(-(u - t) * 14) for t in treffers if u > t)
        schud = np.array([math.sin(u * 80), math.cos(u * 70), 0]) * 0.025 * min(schok, 1.5)
        if u < tsh:
            pos = np.array((FALANX_X[KYRAN_SLOT] + 0.2, 1.72, -1.0))
            cam = Cam(pos + zweef(u, 0.01), (FALANX_X[KYRAN_SLOT], 1.65, 0.0), 32)
        else:
            pos = np.array((FALANX_X[KYRAN_SLOT] + 0.9, 1.35, -3.6)) + (0, 0, 0.6 * sm((u - tsh) / 2))
            cam = Cam(pos + schud, (FALANX_X[KYRAN_SLOT] + 0.1, 1.45, 0.0), 40)
        sc = Scene()

        def extra(sc):
            blik = 'denk' if u < tsh else ('boos' if u < tco else 'bang')
            falanx(sc, u, self.kyran_falanx(u, dict(blik=blik, hoofd=(0.3 * sm((u - tco) / 0.3), -0.15 * op, 0)),
                                            schild_op=op, pijl_n=n_pijl), schilden_op=op, pijl_n=n_pijl // 2)
            pijlen(sc, u + 3, 0, n=500, duur=2.0, doel_z=-1)
        thermo(ctx, sc, cam, u, extra, donker=0.7)
        if u < tsh:
            ctx.save()
            ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT)
            ctx.set_source_rgba(0.6, 0.75, 1.0, 0.5)
            ctx.paint()
            ctx.restore()
            kaart(ctx, 540, 520, 'SOCRATES SAID:', '"NEVER DROP IT."', u - 0.5, 760)
        vignet(ctx, 0.7)
        tm.meter(ctx, 90 - 20 * sm((u - tsh) / 2.5), u)
        sticker(ctx, 540, 1500, 'SHIELD UP!', u - tsh, 'geel', -4, 60)
        sticker(ctx, 540, 1640, 'COVER THE MAN NEXT TO YOU', u - tco, 'wit', 3, 42)

    def s21(self, surf, ctx, u, d):
        ti = self.e(21, 'immortals', 0.4)
        aanval = sm(u / d)
        schud = np.array([math.sin(u * 50), math.cos(u * 40), 0]) * 0.02 * aanval
        pos = np.array((FALANX_X[KYRAN_SLOT] + 0.45, 2.35, 1.3)) + schud
        cam = Cam(pos, (0.3, 0.9, -12), 46, roll=0.04 * math.sin(u * 1.3))
        sc = Scene()
        rng = np.random.default_rng(21)
        posities = [(rng.uniform(-4.5, 5.5), rng.uniform(0, 14)) for _ in range(22)]

        def extra(sc):
            falanx(sc, u, self.kyran_falanx(u, dict(blik='bang'), schild_op=0.3, pijl_n=8), schilden_op=0.3,
                   pijl_n=4)
            for k, (x, dz) in enumerate(posities):
                z = -22 - dz + 20 * u / d
                if z > -1.6:
                    z = -1.6
                kl = K(['#d7a93c', '#2f4f8f', '#e2d3a8'][k % 3])
                pers(sc, T(x, 0, z), dict(ren(u * 1.6 + k * 0.37), blik='boos', knip=0), t=u, seed=k,
                     lod=1 if z > -9 else 0, kl=kl)
        thermo(ctx, sc, cam, u, extra, donker=0.45, voor=10 * aanval)
        stofwolk(ctx, 540, 1150, 420, 0.5 * aanval, 3)
        vignet(ctx, 0.65)
        tm.meter(ctx, 70 - 10 * aanval, u, alarm=u > ti)
        sticker(ctx, 300, 560, '10,000 ELITE SOLDIERS', u - self.e(21, '10', 0.6), 'rood', -5, 44)
        sticker(ctx, 720, 690, 'ALWAYS EXACTLY 10,000', u - self.e(21, 'never', 0.85), 'wit', 4, 44)

    def s22(self, surf, ctx, u, d):
        th = self.e(22, 'hit', 0.1)
        tsurv = self.e(22, 'survival', 0.6)
        tt = u - th
        traag = 0.35 if tt < 1.4 else 1.0
        f = sm(tt * traag / 0.9) if tt > 0 else 0.0
        val = sm((tt - 0.2) / 1.1)
        kx = FALANX_X[KYRAN_SLOT]
        z = 0.0 + 1.3 * f
        y = 0.6 * math.sin(PI * cl(tt / 1.3)) if tt > 0 else 0
        hoek = PI / 2 * val
        schok = math.exp(-max(tt, 0) * 6) if tt > 0 else 0
        schud = np.array([math.sin(u * 80), math.cos(u * 70), 0]) * 0.05 * schok
        pos = np.array((kx + 1.5, 1.7, 5.4)) + schud
        cam = Cam(pos, (kx, 0.6, 0.8 + 1.6 * f), 44, roll=0.12 * val)
        sc = Scene()

        def extra(sc):
            a = mens(sc, T(kx, y + 0.12 * val, z) @ Rx(hoek) @ Ry(PI),
                     dict(blik='shock' if tt < 1.2 else 'moe', al=(1.6, 0.5, 0.3), ar=(1.8, 0.4, 0.3),
                          bl=(0.6 * f, 0.4), br=(0.3 * f, 0.6)), KYRAN)
            del a
            # schild vliegt weg
            sp = np.array((kx + 0.4 + 1.6 * f, 1.3 + 1.2 * math.sin(PI * cl(tt / 1.6)), -0.2 + 3.5 * f))
            schild(sc, T(*sp) @ Rx(-u * 7 * (tt > 0)) @ Ry(0.8), pijlen=6, seed=99)
            pers(sc, T(kx + 0.2, 0, -1.2) @ Ry(0.15), dict(al=(1.2 - 0.6 * f, 0.3, 0.6), romp=0.25 + 0.1 * f,
                                                         blik='boos', bl=(0.4, 0.3), br=(-0.4, 0.4)), t=u, seed=5)
            falanx(sc, u, None, skip=(KYRAN_SLOT,), schilden_op=0.3, pijl_n=4)
        thermo(ctx, sc, cam, u, extra, donker=0.5, voor=12)
        if tt > 0:
            flits(ctx, 1 - tt / 0.2)
            kleurfilter(ctx, (1, 0.1, 0.05), 0.35 * (0.5 + 0.5 * math.sin(u * 7)) * val)
            stofwolk(ctx, 540, 1350, 380, val * 0.7, 7)
        vignet(ctx, 0.6 + 0.3 * val)
        w = mix(60, 5, sm((u - th) / 1.5))
        tm.meter(ctx, w, u, alarm=True)
        if u > tsurv:
            s = terug((u - tsurv) / 0.3)
            ctx.save()
            ctx.translate(540, 560)
            ctx.scale(s, s)
            ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(200)
            e = ctx.text_extents('5%')
            ctx.move_to(-e.width / 2 - e.x_bearing, e.height / 2)
            ctx.text_path('5%')
            ctx.set_source_rgb(0.1, 0.02, 0.02)
            ctx.set_line_width(18)
            ctx.stroke_preserve()
            ctx.set_source_rgb(1, 0.2, 0.15)
            ctx.fill()
            ctx.restore()

    def s23(self, surf, ctx, u, d):
        tb = self.e(23, 'button', 0.8)
        slam = sm((u - tb - 0.1) / 0.25)
        rk = sm(u / (tb + 0.1))
        kx = 0.0
        pos = np.array((kx + 0.35, 0.95, -4.9)) + zweef(u, 0.01)
        cam = Cam(pos, (kx, 0.25, -2.0), 40, roll=0.05)
        sc = Scene()
        arm = mix(2.4, 3.0, rk) - 0.9 * math.sin(PI * slam)

        def extra(sc):
            mens(sc, T(kx, 0.16, 0.3) @ Rx(-PI / 2) @ Ry(PI),
                 dict(blik='moe', hoofd=(0.0, -1.0, 0), al=(arm, 0.15, 0.1), ar=(0.6, 0.6, 1.2), knip=knipper(u),
                      ogen=(0.0, -0.3)), KYRAN)
            machine(sc, T(kx + 0.05, -0.45, -2.75) @ Rz(0.3) @ Rx(-0.2), u, 0.7 + 0.3 * math.sin(u * 8), slam)
            hoop = bol(0.55, 0.22, 0.5, 10, 5, K('#cdb184'), jit=0.15, seed=3)
            sc.add(hoop, T(kx + 0.05, -0.02, -2.75))
        thermo(ctx, sc, cam, u, extra, donker=0.5, voor=12)
        stofwolk(ctx, 540, 1250, 500, 0.8, 11)
        kleurfilter(ctx, (1, 0.1, 0.05), 0.25 * (0.5 + 0.5 * math.sin(u * 6)))
        ctx.save()
        g = cairo.RadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 1100)
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.85)
        ctx.set_source(g)
        ctx.paint()
        ctx.restore()
        tm.meter(ctx, 5, u, alarm=True)
        if slam > 0:
            stralen(ctx, 540, 900, u * 3, (0.6, 1, 1), 0.3 * slam)
        flits(ctx, sm((u - tb - 0.15) / max(d - tb - 0.15, 0.05)))

    # ---------- terug thuis
    STOF = variant(KYRAN, shirt=K('#c98a4a'))

    def s24(self, surf, ctx, u, d):
        ta = self.e(24, 'alive', 0.35)
        pos = np.array((-0.1, 1.55, 2.0)) + zweef(u, 0.015)
        cam = Cam(pos, (-0.3, 1.45, -0.4), 40)
        sc = Scene()

        def extra(sc):
            a = mens(sc, T(-0.35, 0, -0.4) @ Ry(0.1),
                     dict(blik='moe' if u < ta else 'blij', kaak=0.4 * (u < ta) * abs(math.sin(u * 5)),
                          al=(0.2, 0.25, 0.5), romp=0.12 * (u < ta), knip=knipper(u), wang=0.5), self.STOF)
            schild(sc, a['romp'] @ T(0.34, -0.05, 0.2) @ Ry(0.7), pijlen=9, seed=99)
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, 0.3)
        schuur(ctx, sc, cam, u, extra)
        flits(ctx, 1 - u / 0.4)
        vignet(ctx, 0.5)
        tm.meter(ctx, 5 + 95 * sm((u - ta) / 0.6), u, alarm=u < ta)
        sticker(ctx, 300, 560, 'ALIVE', u - ta, 'geel', -5, 64)
        sticker(ctx, 740, 680, 'REAL SPARTAN SHIELD', u - self.e(24, 'spartan', 0.7), 'wit', 4, 44)

    def s25(self, surf, ctx, u, d):
        pos = np.array((-0.25, 1.72, 0.55)) + zweef(u, 0.01)
        cam = Cam(pos, (-0.35, 1.68, -0.4), 32)
        oog = sm((u - d + 0.45) / 0.3)
        sc = Scene()

        def extra(sc):
            a = mens(sc, T(-0.35, 0, -0.4) @ Ry(0.1),
                     dict(blik='boos' if oog < 0.5 else 'denk', kaak=praat(u, 0.05, d - 0.4), al=(0.2, 0.25, 0.5),
                          ogen=(1.0 * oog, 0.1 * oog), knip=knipper(u), hoofd=(0.0, 0.0, 0.1 * math.sin(u * 3))),
                     self.STOF)
            schild(sc, a['romp'] @ T(0.34, -0.05, 0.2) @ Ry(0.7), pijlen=9, seed=99)
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, 0.5 + 0.5 * oog)
        schuur(ctx, sc, cam, u, extra)
        vignet(ctx, 0.5)
        tm.meter(ctx, 100, u)
        sticker(ctx, 540, 540, 'NEVER AGAIN', u - 0.3, 'zwart', -3, 64)

    def s26(self, surf, ctx, u, d):
        k = sm(u / d)
        pos = mixv((0.3, 1.5, 2.6), (0.6, 1.35, 0.3), k) + zweef(u, 0.01)
        cam = Cam(pos, mixv((0.2, 1.2, -0.7), (0.75, 1.05, -1.0), k), mix(42, 38, k))
        sc = Scene()
        knipperen = 0.5 + 0.5 * math.sin(u * 7)

        def extra(sc):
            a = mens(sc, T(-0.35, 0, -0.4) @ Ry(0.75),
                     dict(blik='denk', al=(0.2 + 1.1 * sm((u - 2.0) / 2.5), 0.1, 0.3), ar=(0.15, 0.15, 0.3),
                          ogen=(0.8, 0.3), knip=knipper(u), hoofd=(0.3, -0.15, 0)), self.STOF)
            del a
            machine(sc, T(*self.MACH) @ Ry(-0.4), u, knipperen)
        schuur(ctx, sc, cam, u, extra)
        vignet(ctx, 0.6)
        tm.meter(ctx, 100, u)
        sticker(ctx, 540, 1520, 'WOULD YOU HAVE STAYED?', u - self.e(26, 'would', 0.45), 'geel', -3, 54)
        sticker(ctx, 540, 1660, 'COMMENT BELOW', u - self.e(26, 'stayed', 0.6) - 0.3, 'wit', 3, 42)


# ------------------------------------------------------------------ pipeline
def voorbereiden():
    tm.MAP = MAP
    sj, duren, ev = tm.voorbereiden()
    ev = {k: dict(v) for k, v in ev.items()}
    ev['22'].setdefault('hit', 0.33)
    ev['15'].setdefault('pass', ev['15'].get('past', 1.34))
    tm.schrijf_script(sj, duren, ev)
    return sj, duren, ev


def main():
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
            for fr in (0.15, 0.45, 0.7, 0.92):
                s = sh.frame(nr, d * fr)
                ims.append(Image.frombuffer('RGBA', (W, H), bytes(s.get_data()), 'raw', 'BGRA', 0, 1)
                           .convert('RGB').resize((360, 640)))
            vel = Image.new('RGB', (360 * 4, 640))
            for k, im in enumerate(ims):
                vel.paste(im, (360 * k, 0))
            vel.save(STILLS / f'shot{nr:02d}.png')
            print('  still', nr, flush=True)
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
            for buf in pool.imap(_render, [(nr, i) for i in range(n)], chunksize=2):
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
