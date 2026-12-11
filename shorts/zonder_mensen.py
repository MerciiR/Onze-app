#!/usr/bin/env python3
"""
"What if every human disappeared tomorrow?" — één straat, vaste camera, 10.000 jaar in tijdsprongen.
Low-poly 3D (lowpoly.py), sobere serif-teksten (EB Garamond) zoals de 'what if'-tijdlapsevideo's.

  python3 shorts/zonder_mensen.py --stills
  python3 shorts/zonder_mensen.py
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
import lowpoly as lp  # noqa: E402
import tijdmachine as tm  # noqa: E402

W, H, FPS = 1080, 1920, 30
PI = math.pi
MAP = Path(__file__).parent / 'zonder_mensen'
STILLS = Path('/tmp/claude-0/s/283160760803/zm')
SERIF = 'EB Garamond'


def cl(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def sm(x):
    x = cl(x)
    return x * x * (3 - 2 * x)


def mix(a, b, t):
    return a + (b - a) * t


def mixv(a, b, t):
    return tuple(np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t)


def hx(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def zorg_voor_font():
    doel = Path.home() / '.fonts'
    doel.mkdir(exist_ok=True)
    nieuw = False
    for f in (Path(__file__).parent / 'fonts').glob('EBGaramond*.ttf'):
        if not (doel / f.name).exists():
            shutil.copy(f, doel / f.name)
            nieuw = True
    if nieuw:
        subprocess.run(['fc-cache', '-f'], check=False)


# ------------------------------------------------------------------ tijd → toestand
J = 1.0                                     # 1 jaar
UUR = 1 / (365 * 24)
DAG = 1 / 365


def lt_van(T):
    return math.log10(max(T, 1e-6))


def ip(x, xs, ys):
    return float(np.interp(x, xs, ys))


class Toestand:
    """Alle 'hoeveel'-waarden als functie van T (jaren sinds de mensen verdwenen)."""

    def __init__(self, T, nacht=0.0, licht_uit=0.0, mensen=0.0):
        lt = lt_van(T)
        self.T, self.lt = T, lt
        self.nacht = nacht
        self.mensen = mensen
        self.val_eerste = None
        self.val_extra = {}
        self.rijden = 0.0
        self.herten = []
        self.wind = 0.0
        self.stroom = 1.0 - licht_uit if lt < -2.2 else 0.0
        self.weg_groen = ip(lt, [-1.4, -1.0, 0, 0.7, 1.3, 1.7, 2.0, 2.5], [0, 0.06, 0.2, 0.38, 0.62, 0.8, 0.94, 1.0])
        self.stoep_groen = ip(lt, [-1.4, -1.0, 0, 0.7, 1.3, 2.0], [0, 0.12, 0.35, 0.6, 0.85, 1.0])
        self.water = ip(lt, [-2.4, -2.1, -1.6, -0.5, 0.5], [0, 0.3, 0.35, 0.18, 0.0])
        self.bladeren = ip(lt, [-0.7, 0, 0.5, 1.0], [0, 0.2, 0.08, 0.0])
        self.roest = ip(lt, [-1, 0, 1.3, 2.0], [0, 0.25, 0.85, 1.0])
        self.auto_weg = ip(lt, [1.9, 2.6], [0, 1])
        self.ramen_kapot = ip(lt, [-0.4, 0, 1.3, 2.0], [0, 0.15, 0.65, 1.0])
        self.klimop = ip(lt, [0.3, 1.3, 2.0, 3.0], [0, 0.3, 0.7, 1.0])
        self.vuil = ip(lt, [-0.5, 2.0], [0, 1])
        self.natuur = ip(lt, [-2.0, -1.0, 0, 0.7, 1.3, 1.7, 2.0, 2.5, 3.0, 4.0], [0, 1, 4, 9, 22, 38, 61, 80, 93, 99.9])


# ------------------------------------------------------------------ meshhulp
def quads(P, kl, emis=None):
    """P: (n, 4, 3) hoekpunten (tegen de klok in, gezien vanaf de voorkant)."""
    P = np.asarray(P, float).reshape(-1, 4, 3)
    n = len(P)
    v = P.reshape(-1, 3)
    b = np.arange(n) * 4
    f = np.stack([np.stack([b, b + 1, b + 2], 1), np.stack([b, b + 2, b + 3], 1)], 1).reshape(-1, 3)
    kl = np.asarray(kl, float)
    if kl.ndim == 1:
        kl = np.tile(kl[:3], (n, 1))
    return lp.Mesh(v, f, np.repeat(kl[:, :3], 2, axis=0))


def ruis(x, z, s=0.0):
    return (0.5 + 0.25 * np.sin(x * 0.37 + s) * np.cos(z * 0.21 + 1.3 * s)
            + 0.25 * np.sin(x * 0.11 - z * 0.13 + 2.1 + s))


ASFALT = hx('#3a3c40')
STOEP = hx('#9d9a93')
GRAS = (hx('#5d7d3a'), hx('#4c6f31'), hx('#6e8b42'))
WATER = hx('#3f6470')
BLAD = (hx('#a5662c'), hx('#8a5426'), hx('#c08a3a'))
BETON = hx('#8d8a84')


# ------------------------------------------------------------------ de straat
RNG = np.random.default_rng(11)
X_WEG, X_STOEP = 8.0, 12.0
Z0, Z1 = 40.0, -300.0
KRUIS = (-92.0, -110.0)                         # zijstraat


def _gebouwen():
    g = []
    kleuren = ['#8c3b2e', '#a0553f', '#c8b28e', '#7b7f86', '#d2c4a4', '#6f3428', '#b9a37f', '#9a9890']
    for side in (-1, 1):
        z = Z0 - 2 if side < 0 else Z0 - 14
        k = 0 if side < 0 else 3
        while z > Z1:
            L = RNG.uniform(16, 30)
            if z - L < KRUIS[0] < z or z - L < KRUIS[1] < z:
                if z > KRUIS[0]:
                    L = z - KRUIS[0]
                else:
                    z = KRUIS[1]
                    continue
            vloeren = int(RNG.choice([6, 8, 10, 12, 14, 18, 22]))
            if abs(z) < 60:
                vloeren = int(RNG.choice([7, 9, 12, 16]))
            g.append(dict(side=side, z0=z, z1=z - L, diep=RNG.uniform(18, 26), vloeren=vloeren,
                          kl=hx(kleuren[(k * 3 + len(g)) % len(kleuren)]), seed=len(g),
                          val=float(RNG.choice([2.15, 2.25, 2.35, 2.45, 2.55, 2.65, 2.75, 2.85])),
                          rest=RNG.uniform(0.04, 0.16)))
            z -= L + RNG.uniform(0, 1.5)
            k += 1
    # één opvallend gebouw valt als eerste (jaar ~50), rechts vooraan zichtbaar
    for b in g:
        if b['side'] < 0 and -70 < b['z0'] < -20:
            b['val'] = 1.55
            b['vloeren'] = max(b['vloeren'], 14)
            break
    return g


GEBOUWEN = _gebouwen()
VH = 3.6                                        # verdiepingshoogte


def gebouw(sc, b, st, u):
    side, z0, z1, diep, n = b['side'], b['z0'], b['z1'], b['diep'], b['vloeren']
    xf = side * X_STOEP
    xa = side * (X_STOEP + diep)
    instort = sm((st.lt - b['val']) / 0.12)
    if b['val'] < 1.6 and st.val_eerste is not None:
        instort = st.val_eerste
    if b['seed'] in st.val_extra:
        instort = st.val_extra[b['seed']]
    b['_inst'] = instort
    zak = instort * (1 - b['rest']) * n * VH                          # het gebouw zakt in elkaar
    over = n
    rng = np.random.default_rng(b['seed'])
    vuil = st.vuil
    basis = mixv(b['kl'], mixv(b['kl'], (0.35, 0.34, 0.32), 0.5), vuil * 0.6)
    klim = st.klimop
    if st.lt > 3.2:
        klim = 1.0
    groen_v = []
    vloer_y = []
    for f in range(n):
        top = (f + 1) * VH - zak
        if top <= 0.05:
            continue
        y0 = max(f * VH - zak, 0.0)
        vloer_y.append((f, y0, top - y0))
    over = len(vloer_y)
    for i, (f, y0, h) in enumerate(vloer_y):
        groen = klim * rng.uniform(0.6, 1.3) * n * VH > y0 + rng.uniform(0, 6)
        kl = mixv(basis, GRAS[f % 3], 0.75) if groen else basis
        kl = tuple(np.clip(np.array(kl) * (0.97 + 0.06 * ((f * 7 + b['seed']) % 3) / 2), 0, 1))
        m = lp.doos(abs(xa - xf), h, abs(z0 - z1), kl, vari=0.03, seed=b['seed'] * 31 + f)
        straatkant = [0, 1] if side > 0 else [2, 3]                  # gevel aan de straat: zelf getegeld
        houd = np.ones(12, bool)
        houd[straatkant] = False
        m.filter(houd)
        sc.add(m, lp.T((xf + xa) / 2, y0 + h / 2, (z0 + z1) / 2))
        groen_v.append((groen, kl, h, y0, f))
    if over >= 1 and instort < 0.5:                                  # dakrand
        sc.add(lp.doos(abs(xa - xf) + 0.6, 0.6, abs(z0 - z1) + 0.6, mixv(basis, (0.2, 0.2, 0.2), 0.3), seed=b['seed']),
               lp.T((xf + xa) / 2, n * VH - zak + 0.3, (z0 + z1) / 2))
    # straatgevel: tegels (muur + raam) zodat de ramen altijd vóór de muur liggen
    kol = max(int(abs(z0 - z1) / 4.2), 2)
    if z0 < -210:
        kol = max(kol // 2, 2)
    P, K, E, BB = [], [], [], []
    xm = xf
    xr = xf - side * 0.08
    tw = abs(z0 - z1) / kol

    def quad(x, ya, yb, za, zb):
        return [(x, ya, za), (x, ya, zb), (x, yb, zb), (x, yb, za)]
    for groen, kl_muur, h, y0, f in groen_v:
        for k in range(kol):
            za = z0 - k * tw
            zb = za - tw
            P.append(quad(xm, y0, y0 + h, za, zb))
            K.append(tuple(np.clip(np.array(kl_muur) * (0.9 + 0.04 * ((k + f) % 3)), 0, 1)))
            E.append(0.0)
            BB.append(0.0)
            if groen and rng.random() < 0.7:
                continue
            if h < VH * 0.7:
                continue
            r = rng.random()
            if f == 0 and zak < 0.5:
                yb_, yt_ = 0.3, 2.9
                zza, zzb = za - 0.12 * tw, zb + 0.12 * tw
            else:
                yb_, yt_ = y0 + 0.9, y0 + 2.7
                zza, zzb = za - 0.25 * tw, zb + 0.25 * tw
            if st.stroom > 0 and st.nacht > 0 and r < 0.55 and r / 0.55 < st.stroom:
                kl = (1.0, 0.82, 0.5)
                e = 0.9
            elif r > 1 - st.ramen_kapot:
                kl, e = (0.06, 0.06, 0.07), 0.0
            else:
                kl, e = mixv((0.42, 0.5, 0.58), (0.26, 0.28, 0.3), vuil), 0.0
            P.append(quad(xr, yb_, yt_, zza, zzb))
            K.append(kl)
            E.append(e)
            BB.append(2.5)
    if P:
        m = quads(P, np.array(K))
        a_, bb, d_ = m.v[m.f[:, 0]], m.v[m.f[:, 1]], m.v[m.f[:, 2]]
        nrm = np.cross(bb - a_, d_ - a_)
        flip = nrm[:, 0] * (-side) < 0
        m.f[flip] = m.f[flip][:, [0, 2, 1]]
        sc.V.append(m.v)
        sc.F.append(m.f + sc.n)
        sc.n += len(m.v)
        sc.K.append(m.kl)
        sc.E.append(np.repeat(np.array(E), 2))
        sc.L.append(np.full(len(m.f), 1))
        sc.B.append(np.repeat(np.array(BB), 2))
    # puinhoop
    if instort > 0:
        r = lp.bol(abs(xa - xf) * 0.55, 0.5 + 7 * instort, abs(z0 - z1) * 0.55, nu=7, nv=4, jit=0.25,
                   seed=b['seed'], kl=mixv(BETON, GRAS[1], sm((st.lt - b['val'] - 0.3) / 0.6)))
        sc.add(r, lp.T((xf + xa) / 2, 0, (z0 + z1) / 2))


def boom(sc, x, z, s, seed, herfst=0.0, tt=0.0, wind=0.0):
    if s <= 0.02:
        return
    rng = np.random.default_rng(seed)
    stam = hx('#5a4130')
    sc.add(lp.cil(0.35 * s, 0.22 * s, 5 * s, n=5, kl=stam, seed=seed), lp.T(x, 0, z))
    groen = GRAS[seed % 3]
    groen = mixv(groen, BLAD[seed % 3], herfst)
    for k in range(3):
        dx, dy, dz = rng.uniform(-1.3, 1.3) * s, (4.5 + rng.uniform(0, 2.5)) * s, rng.uniform(-1.3, 1.3) * s
        r = (2.2 + rng.uniform(0, 1.0)) * s
        zw = (0.25 + wind) * s * (dy / (5 * s))
        dx += zw * math.sin(tt * 1.7 + seed * 0.7 + k)
        dz += zw * 0.5 * math.cos(tt * 1.3 + seed)
        sc.add(lp.bol(r, r * 0.85, r, nu=6, nv=4, jit=0.18, seed=seed * 7 + k, kl=mixv(groen, groen, 0),
                      vari=0.08), lp.T(x + dx, dy, z + dz))


def _bomen():
    b = []
    rng = np.random.default_rng(5)
    for k in range(150):
        x = rng.uniform(-X_STOEP + 1, X_STOEP - 1)
        z = rng.uniform(-230, 30)
        if rng.random() < 0.3:
            x = rng.choice([-1, 1]) * rng.uniform(8.5, 11.5)
        geboren = rng.uniform(-0.3, 2.2) if k < 90 else rng.uniform(1.8, 3.2)
        b.append((x, z, geboren, rng.uniform(0.8, 1.45), k))
    b.sort(key=lambda q: q[2])
    return b


BOMEN = _bomen()


def auto(sc, x, z, kl, st, seed, hoek=0.0):
    weg = st.auto_weg
    if weg >= 1:
        return
    roest = st.roest
    kl = mixv(kl, hx('#6b3f22'), roest * 0.85)
    kl = mixv(kl, GRAS[1], sm((weg - 0.3) / 0.7))
    zak = 1 - 0.55 * weg
    M = lp.T(x, 0, z) @ lp.Ry(hoek)
    banden = 0.42 if st.lt < -0.3 else 0.28
    sc.add(lp.doos(2.0, 0.9 * zak, 4.4, kl, seed=seed), M @ lp.T(0, banden + 0.45 * zak, 0))
    if weg < 0.6:
        sc.add(lp.doos(1.7, 0.7, 2.2, mixv(kl, (0.9, 0.9, 0.95), 0.1), seed=seed + 1), M @ lp.T(0, banden + 0.9 * zak + 0.35, -0.2))
        glas = (0.3, 0.38, 0.45) if st.ramen_kapot < 0.5 else (0.08, 0.08, 0.09)
        sc.add(lp.doos(1.72, 0.45, 1.8, glas, seed=seed + 2, vari=0), M @ lp.T(0, banden + 0.9 * zak + 0.38, -0.2))
    for wx in (-1.0, 1.0):
        for wz in (-1.4, 1.4):
            sc.add(lp.cil(banden, banden, 0.3, n=6, kl=(0.12, 0.12, 0.12), seed=1), M @ lp.T(wx, banden, wz) @ lp.Rz(PI / 2) @ lp.T(0, -0.15, 0))


def hert(sc, x, z, rich, u):
    kl, bk = hx('#8a5a34'), hx('#5a3a22')
    M = lp.T(x, 0, z) @ lp.Ry(rich)
    stap = u * 9 + x * 3
    sc.add(lp.doos(0.55, 0.6, 1.5, kl, seed=3), M @ lp.T(0, 1.25 + 0.04 * math.sin(stap * 2), 0))
    sc.add(lp.doos(0.28, 0.8, 0.3, kl, seed=4), M @ lp.T(0, 1.8, -0.75) @ lp.Rx(-0.35))
    sc.add(lp.doos(0.3, 0.3, 0.55, kl, seed=5), M @ lp.T(0, 2.2, -1.0))
    for sx_ in (-0.12, 0.12):
        sc.add(lp.doos(0.05, 0.5, 0.05, bk, vari=0), M @ lp.T(sx_, 2.55, -0.85) @ lp.Rz(sx_ * 3))
    for k, (lx, lz) in enumerate(((-0.18, -0.6), (0.18, -0.6), (-0.18, 0.6), (0.18, 0.6))):
        a = 0.45 * math.sin(stap + (k in (0, 3)) * PI)
        sc.add(lp.doos(0.1, 1.0, 0.1, bk, vari=0), M @ lp.T(lx, 1.0, lz) @ lp.Rx(a) @ lp.T(0, -0.5, 0))


AUTOS = [(-5.5, 12, '#e8b62a', 0.0), (-2.2, -8, '#2f4f8a', 0.0), (2.4, 4, '#e8b62a', 0.0), (5.5, -26, '#b8382e', 0.0),
         (-5.5, -40, '#d9d6cf', 0.05), (2.2, -55, '#e8b62a', 0.0), (-2.4, -75, '#3a3a3e', 0.0), (5.4, -88, '#e8b62a', 0.1),
         (-5.4, -130, '#6b8aa0', 0.0), (2.3, -150, '#e8b62a', 0.0), (-2.2, -180, '#b8382e', 0.0), (5.5, -205, '#e8b62a', 0.0)]


def mensje(sc, x, z, kl, u, seed):
    f = math.sin(u * 7 + seed) * 0.25
    sc.add(lp.cil(0.28, 0.24, 1.0, n=5, kl=kl, seed=seed), lp.T(x, 0.8, z))
    sc.add(lp.cil(0.12, 0.12, 0.8, n=4, kl=(0.2, 0.2, 0.24), seed=seed), lp.T(x + f * 0.3, 0, z))
    sc.add(lp.bol(0.24, nu=5, nv=4, kl=hx('#d9a47a'), seed=seed), lp.T(x, 2.05, z))


MENSEN = [(float(np.random.default_rng(k).uniform(-11.5, -8.6) if k % 2 else np.random.default_rng(k).uniform(8.6, 11.5)),
           float(np.random.default_rng(k + 50).uniform(-120, 30)), k) for k in range(36)]


def grond(sc, st, u):
    # rijweg: raster met vlekkerig groen / water / bladeren
    nx, nz = 8, 85
    m = lp.vlakmesh(nx, nz, 2 * X_WEG, Z0 - Z1, ASFALT, vari=0.0, seed=1)
    m.v[:, 2] += (Z0 + Z1) / 2
    c = m.centra()
    r = ruis(c[:, 0], c[:, 2])
    rnd = np.random.default_rng(3).random(len(c))
    kl = np.tile(np.array(mixv(ASFALT, (0.42, 0.42, 0.4), st.vuil * 0.6)), (len(c), 1))
    kl *= (0.96 + 0.06 * rnd)[:, None]
    nat = 0.65 * r + 0.35 * rnd
    g = nat < st.weg_groen * 1.15
    kl[g] = np.array(GRAS)[np.arange(g.sum()) % 3] * (0.92 + 0.12 * rnd[g])[:, None]
    m.kl = kl
    sc.add(m, laag=0)
    # belijning (verdwijnt onder het groen)
    if st.weg_groen < 0.7:
        P, K = [], []
        for z in np.arange(Z0, Z1, -9.0):
            if KRUIS[1] < z < KRUIS[0] + 4:
                continue
            for xx in (-4.0, 0.0, 4.0):
                n_ = ruis(xx, z)
                if n_ < st.weg_groen * 1.3:
                    continue
                kl = (0.92, 0.8, 0.3) if xx == 0 else (0.88, 0.88, 0.85)
                kl = mixv(kl, (0.45, 0.45, 0.42), st.vuil * 0.7)
                P.append([(xx - 0.12, 0.03, z), (xx + 0.12, 0.03, z), (xx + 0.12, 0.03, z - 4), (xx - 0.12, 0.03, z - 4)][::-1])
                K.append(kl)
        for k in range(9):                                            # zebrapad
            xx = -7 + k * 1.75
            if ruis(xx, KRUIS[0]) < st.weg_groen * 1.3:
                continue
            z = KRUIS[0] + 6
            P.append([(xx, 0.03, z), (xx + 0.9, 0.03, z), (xx + 0.9, 0.03, z - 4), (xx, 0.03, z - 4)][::-1])
            K.append(mixv((0.9, 0.9, 0.88), (0.45, 0.45, 0.42), st.vuil * 0.7))
        if P:
            q = quads(P, np.array(K))
            a, bb, d = q.v[q.f[:, 0]], q.v[q.f[:, 1]], q.v[q.f[:, 2]]
            flip = np.cross(bb - a, d - a)[:, 1] < 0
            q.f[flip] = q.f[flip][:, [0, 2, 1]]
            sc.add(q, laag=0.2)
    # stoepen
    for side in (-1, 1):
        s = lp.vlakmesh(2, 60, X_STOEP - X_WEG, Z0 - Z1, STOEP, vari=0.0, seed=2)
        s.v[:, 0] += side * (X_WEG + X_STOEP) / 2
        s.v[:, 1] += 0.2
        s.v[:, 2] += (Z0 + Z1) / 2
        c = s.centra()
        rnd = np.random.default_rng(4 + side).random(len(c))
        kl = np.tile(np.array(mixv(STOEP, (0.5, 0.49, 0.46), st.vuil * 0.6)), (len(c), 1)) * (0.95 + 0.07 * rnd)[:, None]
        g = (0.6 * ruis(c[:, 0], c[:, 2], 1.0) + 0.4 * rnd) < st.stoep_groen * 1.1
        kl[g] = np.array(GRAS)[np.arange(g.sum()) % 3]
        s.kl = kl
        sc.add(s, laag=0.1)
        sc.add(lp.doos(0.3, 0.2, Z0 - Z1, mixv((0.7, 0.69, 0.66), GRAS[0], st.stoep_groen * 0.8), vari=0),
               lp.T(side * X_WEG, 0.1, (Z0 + Z1) / 2))
    # zijstraat-vloer
    z = sum(KRUIS) / 2
    for side in (-1, 1):
        kl = mixv(ASFALT, GRAS[1], st.weg_groen)
        sc.add(lp.doos(40, 0.05, KRUIS[0] - KRUIS[1], kl, vari=0.0), lp.T(side * (X_STOEP + 20), 0.0, z), laag=0)


def _plassen():
    rng = np.random.default_rng(21)
    uit = []
    for k in range(46):
        if k < 6:                                                     # rond het metrogat
            x, z, r0 = rng.uniform(5.0, 7.2), 6 + rng.uniform(-6, 6), rng.uniform(1.6, 3.0)
        else:
            x, z, r0 = rng.uniform(-6.5, 6.5), rng.uniform(-200, 32), rng.uniform(1.2, 4.2)
        rek = rng.uniform(1.0, 2.2)                                   # plassen zijn langgerekt langs de weg
        fasen = rng.uniform(0, 2 * PI, 3)
        uit.append((x, z, r0, rek, fasen, rng.uniform(0.4, 1.0)))
    return uit


PLASSEN = _plassen()


def _vorm(x, z, r, rek, fasen, n=22, y=0.0):
    a = np.linspace(0, 2 * PI, n, endpoint=False)
    rr = r * (1 + 0.22 * np.sin(2 * a + fasen[0]) + 0.12 * np.sin(3 * a + fasen[1]) + 0.07 * np.sin(5 * a + fasen[2]))
    px = x + np.cos(a) * rr
    pz = z + np.sin(a) * rr * rek
    px = np.clip(px, -X_WEG + 0.2, X_WEG - 0.2)
    v = np.concatenate([[[x, y, z]], np.stack([px, np.full(n, y), pz], 1)])
    f = np.array([[0, 1 + (i + 1) % n, 1 + i] for i in range(n)])
    return v, f


def plassen(sc, st, u, cam):
    if st.water <= 0.02:
        return
    f_ = cl(st.water / 0.32) ** 0.8
    n = st.nacht
    hemel = mixv((0.72, 0.78, 0.84), (0.1, 0.12, 0.2), n)
    diep = mixv((0.2, 0.27, 0.32), (0.04, 0.05, 0.08), n)
    nat = mixv((0.2, 0.21, 0.23), (0.06, 0.06, 0.08), n)
    for (x, z, r0, rek, fasen, gew) in PLASSEN:
        r = r0 * f_ * (0.55 + 0.45 * gew)
        if r < 0.25:
            continue
        for laag, rr, kl, em, yy in ((0.21, 1.18, nat, 0.0, 0.02), (0.22, 1.0, diep, 0.45, 0.03),
                                     (0.23, 0.62, mixv(diep, hemel, 0.55), 0.55, 0.035)):
            v, f = _vorm(x + (0.3 * r if rr < 0.7 else 0), z - (0.4 * r if rr < 0.7 else 0), r * rr, rek, fasen, y=yy)
            m = lp.Mesh(v, f, np.tile(np.array(kl), (len(f), 1)))
            sc.add(m, laag=laag, emis=em * (1 - n * 0.8))
        # rimpelingen: uitdijende ringen
        for j in range(2):
            fase = ((u * 0.5 + gew * 3 + j * 0.5) % 1.0)
            rr = min(r * 0.6, 1.6) * fase
            if rr < 0.2:
                continue
            cx, cz = x + math.cos(gew * 9 + j) * r * 0.3, z + math.sin(gew * 7 + j) * r * 0.3 * rek
            v, f = _vorm(cx, cz, rr, 1.0, (0, 0, 0), n=18, y=0.04)
            v2, _ = _vorm(cx, cz, rr - 0.07, 1.0, (0, 0, 0), n=18, y=0.04)
            ring = []
            for i in range(18):
                a, b = 1 + i, 1 + (i + 1) % 18
                ring.append([v[a], v[b], v2[b], v2[a]])
            q = quads(ring, mixv(diep, hemel, 0.5 + 0.3 * (1 - fase)))
            aa, bb, dd = q.v[q.f[:, 0]], q.v[q.f[:, 1]], q.v[q.f[:, 2]]
            flip = np.cross(bb - aa, dd - aa)[:, 1] < 0
            q.f[flip] = q.f[flip][:, [0, 2, 1]]
            sc.add(q, laag=0.24, emis=(1 - fase) * 0.4 * (1 - n))


def _bladeren():
    rng = np.random.default_rng(31)
    N = 3600
    uit = np.zeros((N, 8))
    for k in range(N):
        t = rng.random()
        if t < 0.45:                                                  # in de goot langs de stoeprand
            side = rng.choice([-1, 1])
            x = side * (X_WEG - abs(rng.normal(0, 0.7)))
            y = 0.03
        elif t < 0.7:                                                 # op de stoep
            x = rng.choice([-1, 1]) * rng.uniform(X_WEG + 0.2, X_STOEP - 0.2)
            y = 0.23
        else:
            x = rng.uniform(-X_WEG, X_WEG)
            y = 0.03
        z = 32 - rng.exponential(45)
        if z < -150:
            z = rng.uniform(-150, 32)
        uit[k] = (x, y, z, rng.uniform(0, PI), rng.uniform(0.22, 0.42), rng.integers(0, 6), rng.uniform(0.75, 1.1), 0)
    return uit


BLADEREN = _bladeren()
BLADKL = [hx('#c4702a'), hx('#a64b22'), hx('#d9a03a'), hx('#8c5a2b'), hx('#b8862e'), hx('#7a3a1e')]


def bladerdek(sc, st):
    n = int(len(BLADEREN) * cl(st.bladeren / 0.2) ** 1.2)
    if n < 10:
        return
    B = BLADEREN[:n]
    x, y, z, h, s = B[:, 0], B[:, 1], B[:, 2], B[:, 3], B[:, 4]
    c, sn = np.cos(h), np.sin(h)
    # ruitvormig blad: punt, zij, punt, zij
    lx, lz = c * s, sn * s
    wx, wz = -sn * s * 0.42, c * s * 0.42
    yy = y + (np.arange(n) % 7) * 0.002
    P = np.stack([np.stack([x + lx, yy, z + lz], 1), np.stack([x + wx * 0.8 - lx * 0.2, yy, z + wz * 0.8 - lz * 0.2], 1),
                  np.stack([x - lx * 0.8, yy, z - lz * 0.8], 1), np.stack([x - wx - lx * 0.1, yy, z - wz - lz * 0.1], 1)], 1)
    kl = np.array(BLADKL)[B[:, 5].astype(int)] * B[:, 6:7]
    kl = kl * (1 - 0.35 * st.vuil) + np.array((0.3, 0.28, 0.24)) * 0.35 * st.vuil
    q = quads(P, np.clip(kl, 0, 1))
    a, b, d = q.v[q.f[:, 0]], q.v[q.f[:, 1]], q.v[q.f[:, 2]]
    flip = np.cross(b - a, d - a)[:, 1] < 0
    q.f[flip] = q.f[flip][:, [0, 2, 1]]
    sc.add(q, laag=0.3)


def lantaarns(sc, st, u):
    for side in (-1, 1):
        for z in np.arange(25, -220, -32):
            if st.lt > 2.3 and (int(z) % 3 == 0 or st.lt > 2.8):
                continue
            x = side * (X_WEG + 0.8)
            hoek = 0.0 if st.lt < 1.8 else 0.2 * side * ((int(-z) % 5) / 5)
            M = lp.T(x, 0.2, z) @ lp.Rz(hoek)
            kl = mixv((0.2, 0.22, 0.24), hx('#6b3f22'), st.roest * 0.8)
            sc.add(lp.cil(0.14, 0.1, 7.5, n=5, kl=kl), M)
            sc.add(lp.doos(1.6, 0.18, 0.25, kl), M @ lp.T(-side * 0.7, 7.5, 0))
            aan = st.stroom * st.nacht
            sc.add(lp.doos(0.6, 0.2, 0.5, mixv((0.75, 0.75, 0.7), (1, 0.9, 0.6), aan), vari=0), M @ lp.T(-side * 1.3, 7.35, 0),
                   emis=aan)
    # verkeerslichten bij de kruising
    for side in (-1, 1):
        if st.lt > 2.4:
            continue
        x, z = side * (X_WEG + 0.8), KRUIS[0] + 3 if side > 0 else KRUIS[1] - 3
        kl = mixv((0.15, 0.16, 0.18), hx('#6b3f22'), st.roest * 0.8)
        sc.add(lp.cil(0.16, 0.16, 6, n=5, kl=kl), lp.T(x, 0.2, z))
        sc.add(lp.doos(0.7, 2.0, 0.7, kl), lp.T(x, 5.4, z))
        fase = int(u / 2.2) % 3 if st.stroom > 0 else -1
        for k, kk in enumerate(((1, 0.25, 0.2), (1, 0.8, 0.2), (0.3, 0.95, 0.4))):
            aan = 1.0 if fase == k else 0.0
            sc.add(lp.doos(0.4, 0.4, 0.1, mixv((0.25, 0.25, 0.25), kk, aan * st.stroom), vari=0),
                   lp.T(x, 6.0 - k * 0.6, z + 0.36), emis=aan * st.stroom)


def metro(sc, st):
    x, z = 10.2, 6.0
    kl = mixv((0.15, 0.35, 0.22), hx('#6b3f22'), st.roest * 0.8)
    if st.lt > 2.6:
        return
    for dz in (-2.6, 2.6):
        sc.add(lp.doos(0.12, 1.1, 0.12, kl), lp.T(x - 1.2, 0.75, z + dz))
        sc.add(lp.doos(0.12, 1.1, 0.12, kl), lp.T(x + 1.2, 0.75, z + dz))
    sc.add(lp.doos(0.1, 0.1, 5.2, kl), lp.T(x - 1.2, 1.3, z))
    sc.add(lp.doos(0.1, 0.1, 5.2, kl), lp.T(x + 1.2, 1.3, z))
    gat = WATER if st.water > 0.05 else (0.06, 0.06, 0.07)
    if st.weg_groen > 0.7:
        gat = GRAS[1]
    sc.add(lp.doos(2.2, 0.05, 5.0, gat, vari=0), lp.T(x, 0.22, z), laag=0.2)


def wereld(st, u, cam):
    sc = lp.Scene()
    grond(sc, st, u)
    plassen(sc, st, u, cam)
    bladerdek(sc, st)
    for b in GEBOUWEN:
        if b['z1'] > 60:
            continue
        gebouw(sc, b, st, u)
    lantaarns(sc, st, u)
    metro(sc, st)
    for (x, z, kl, hoek) in AUTOS:
        z = z + st.rijden * (1 if x < 0 else -1) * (1.6 if abs(x) > 4 else 1.0)
        auto(sc, x, z, hx(kl), st, int(abs(z)) + 3, hoek)
    for (x, z, rich) in st.herten:
        hert(sc, x, z, rich, u)
    for (x, z, geb, mx, k) in BOMEN:
        groei = (st.lt - geb) / 1.4
        if groei <= 0:
            continue
        s = mx * mix(0.18, 1.0, sm(groei))
        if abs(x) < X_WEG and st.auto_weg < 0.8 and any(abs(x - ax) < 2.5 and abs(z - az) < 4 for ax, az, _, _ in AUTOS):
            continue
        boom(sc, x, z, s, k, herfst=st.bladeren * 1.5, tt=u, wind=st.wind)
    if st.mensen > 0:
        for (x, z, k) in MENSEN:
            zz = z + (u * 1.3 if k % 2 else -u * 1.3)
            kl = (hx('#2f4f8a'), hx('#b8382e'), hx('#3a3a3e'), hx('#c8b28e'), hx('#e98a3a'))[k % 5]
            mensje(sc, x, zz, kl, u, k)
    return sc


# ------------------------------------------------------------------ licht + lucht
def belichting(st, warm=0.0):
    n = st.nacht
    dag = lp.licht(key=(-0.45, 0.8, 0.35), keycol=mixv((0.95, 0.95, 0.95), (1.0, 0.85, 0.62), warm), kk=0.55,
                   sky=(0.68, 0.72, 0.78), gnd=(0.42, 0.4, 0.38), ambk=0.72, rimk=0.12, rimcol=(0.9, 0.92, 1.0),
                   fogcol=mixv((0.74, 0.77, 0.8), (0.93, 0.8, 0.62), warm), fogd=0.0065, fog0=30.0, fk=0.12)
    if n <= 0:
        return dag
    nacht = lp.licht(key=(-0.3, 0.7, 0.4), keycol=(0.4, 0.45, 0.65), kk=0.25, sky=(0.22, 0.26, 0.38),
                     gnd=(0.12, 0.12, 0.14), ambk=0.55, rimk=0.08, rimcol=(0.5, 0.55, 0.8), fogcol=(0.09, 0.1, 0.16),
                     fogd=0.009, fog0=20.0, fk=0.06)
    out = {}
    for k, v in dag.items():
        if isinstance(v, tuple):
            out[k] = mixv(v, nacht[k], n)
        else:
            out[k] = mix(v, nacht[k], n)
    return out


def lucht(ctx, st, warm=0.0):
    n = st.nacht
    top = mixv(mixv((0.62, 0.68, 0.76), (0.6, 0.66, 0.8), warm), (0.04, 0.05, 0.1), n)
    hor = mixv(mixv((0.83, 0.85, 0.87), (0.98, 0.84, 0.64), warm), (0.12, 0.13, 0.2), n)
    g = cairo.LinearGradient(0, 0, 0, H * 0.6)
    g.add_color_stop_rgb(0, *top)
    g.add_color_stop_rgb(1, *hor)
    ctx.set_source(g)
    ctx.paint()


BASIS = ((6.0, 27.0, 38.0), (-3.5, 2.0, -70.0))
# per shot: (pos van, doel van, pos naar, doel naar, fov)
KAM = {
    1: ((3, 46, 40), (-2, 0, -80), (6, 27, 36), (-3.5, 2, -70), 62),
    2: ((0.8, 4.5, 30), (0.5, 3, -80), (0.8, 4.0, 14), (0.5, 3.2, -80), 58),
    3: ((6, 27, 38), (-3.5, 2, -70), (3, 20, 30), (-3.5, 14, -70), 62),
    4: ((2, 13, 34), (8, 0, 0), (4, 9, 24), (9, 0.3, 2), 60),
    5: ((-1, 4.0, 26), (-1, 0, -40), (-1, 9, 20), (-1, 3, -70), 60),
    6: ((-6, 8, 26), (-2, 3, -30), (5, 8, 26), (1, 3, -30), 60),
    7: ((0, 6, 26), (0, 5, -40), (2, 32, 36), (-2, 2, -75), 62),
    8: ((6, 14, 30), (-6, 6, -50), (2, 11, 16), (-6, 7, -55), 60),
    9: ((9, 9, 18), (-22, 26, -34), (7, 8, 12), (-22, 10, -34), 62),
    10: ((0, 20, 36), (0, 4, -90), (0, 18, 0), (0, 4, -130), 62),
    11: ((0, 40, 40), (-1, 10, -110), (0, 33, 34), (-1, 6, -110), 62),
    12: ((0, 50, 38), (0, 0, -120), (0, 32, -25), (0, 0, -190), 62),
    13: ((2, 9, 14), (-2, 6, -60), (8, 40, 40), (-3.5, 2, -90), 62),
}


def camera(nr, u, d, tt):
    p0, d0, p1, d1, fov = KAM.get(nr, (BASIS[0], BASIS[1], BASIS[0], BASIS[1], 62))
    a = u / max(d, 1e-3)
    a = 0.5 - 0.5 * math.cos(PI * cl(a))                              # ease in-out over het hele shot
    pos = np.array(mixv(p0, p1, a))
    doel = np.array(mixv(d0, d1, a))
    pos += np.array((math.sin(tt * 0.9) * 0.15, math.sin(tt * 1.3 + 1) * 0.1, 0.0))   # 'handheld'
    return lp.Cam(pos, doel, fov=fov)


# ------------------------------------------------------------------ tekst
def tekst(ctx, s, x, y, size, a=1.0, italic=False, anker='links', gewicht=cairo.FONT_WEIGHT_NORMAL, sp=0.0,
          kl=(1, 1, 1)):
    if a <= 0 or not s:
        return
    ctx.select_font_face(SERIF, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL, gewicht)
    ctx.set_font_size(size)
    if sp:
        breed = sum(ctx.text_extents(ch).x_advance for ch in s) + sp * (len(s) - 1)
    else:
        breed = ctx.text_extents(s).x_advance
    x0 = x if anker == 'links' else x - breed / 2
    for dx, dy, kk, aa in ((2, 3, (0, 0, 0), 0.45 * a), (0, 0, kl, a)):
        ctx.set_source_rgba(*kk, aa)
        if sp:
            xx = x0 + dx
            for ch in s:
                ctx.move_to(xx, y + dy)
                ctx.show_text(ch)
                xx += ctx.text_extents(ch).x_advance + sp
        else:
            ctx.move_to(x0 + dx, y + dy)
            ctx.show_text(s)


def regels(ctx, s, size, maxw, italic=True):
    ctx.select_font_face(SERIF, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    woorden, uit, r = s.split(), [], ''
    for w in woorden:
        t = (r + ' ' + w).strip()
        if ctx.text_extents(t).x_advance > maxw and r:
            uit.append(r)
            r = w
        else:
            r = t
    uit.append(r)
    return uit


def tijdlabel(T, eenheid):
    if eenheid == 'uur':
        return f'Hour {max(int(round(T / UUR)), 1)}'
    if eenheid == 'dag':
        return f'Day {max(int(round(T / DAG)), 1)}'
    if eenheid == 'maand':
        return f'Month {max(int(round(T * 12)), 1)}'
    return f'Year {max(int(round(T)), 1):,}'


# ------------------------------------------------------------------ shots
# (doel-T in jaren, eenheid, onderschrift)
STAPPEN = [
    (0.0, None, None),
    (UUR, 'uur', 'The cars stay where they stopped.'),
    (2 * DAG, 'dag', 'One by one, the lights go out.'),
    (3 * DAG, 'dag', 'The tunnels fill with water.'),
    (1 / 12, 'maand', 'Weeds find every crack.'),
    (1.0, 'jaar', 'Nobody sweeps the leaves anymore.'),
    (5.0, 'jaar', 'Trees take root in the avenue.'),
    (20.0, 'jaar', 'The cars rust down to their frames.'),
    (50.0, 'jaar', 'Then, the first building falls.'),
    (100.0, 'jaar', 'The avenue is a forest now.'),
    (300.0, 'jaar', 'The skyline is coming down.'),
    (1000.0, 'jaar', 'Only broken concrete remains.'),
    (10000.0, 'jaar', 'You would never know we were here.'),
    (10000.0, None, None),
]


def _val11():
    kand = [b for b in GEBOUWEN if b['val'] >= 2.5 and -150 < b['z0'] < -20 and b['vloeren'] >= 10]
    kand.sort(key=lambda b: -b['vloeren'])
    links = [b for b in kand if b['side'] < 0][:1]
    rechts = [b for b in kand if b['side'] > 0][:1]
    return [b['seed'] for b in rechts + links]


VAL11 = _val11()


def herten(nr, u):
    if nr == 10:
        z0 = -45
    elif nr == 12:
        z0 = -70
    elif nr == 13:
        z0 = -32
    else:
        return []
    rng = np.random.default_rng(nr)
    return [(float(rng.uniform(-5, 5)), z0 + k * 3.2 + rng.uniform(-1, 1) + u * 1.5, 0.0) for k in range(5)]


def wolken(ctx, cam, st, tt, fase, warm):
    hy = cam.proj(cam.pos + np.array([cam.f[0], 0, cam.f[2]]) * 1000)[1]    # horizon op het scherm
    rng = np.random.default_rng(7)
    a = 0.55 * (1 - st.nacht * 0.7)
    kl = mixv((1, 1, 1), (1.0, 0.88, 0.75), warm)
    for k in range(7):
        x = (rng.uniform(0, W + 700) + tt * 18 + fase * 900 * rng.uniform(0.6, 1.2)) % (W + 700) - 350
        y = hy - rng.uniform(120, 700)
        w = rng.uniform(180, 340)
        for j in range(5):
            ctx.save()
            ctx.translate(x + (j - 2) * w * 0.22, y - math.sin(j * 1.3) * w * 0.08)
            ctx.scale(1, 0.42)
            ctx.arc(0, 0, w * (0.28 - abs(j - 2) * 0.04), 0, 2 * PI)
            ctx.restore()
            ctx.set_source_rgba(*kl, a * 0.5)
            ctx.fill()


def bladval(ctx, u):
    rng = np.random.default_rng(6)
    for k in range(70):
        x = (rng.uniform(0, W) + math.sin(u * 2 + k) * 60 + u * 80) % W
        y = (rng.uniform(-200, H) + u * rng.uniform(120, 260)) % (H + 100) - 50
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(u * rng.uniform(2, 5) + k)
        ctx.scale(1, 0.15 + 0.85 * abs(math.sin(u * rng.uniform(3, 6) + k)))   # draait om zijn as
        L = rng.uniform(9, 17)
        ctx.move_to(-L, 0)
        ctx.curve_to(-L * 0.4, -L * 0.55, L * 0.4, -L * 0.5, L, 0)
        ctx.curve_to(L * 0.4, L * 0.5, -L * 0.4, L * 0.55, -L, 0)
        kl = BLADKL[k % 6]
        ctx.set_source_rgba(*kl, 0.95)
        ctx.fill_preserve()
        ctx.set_source_rgba(*(np.array(kl) * 0.6), 0.9)
        ctx.set_line_width(1.2)
        ctx.stroke()
        ctx.move_to(-L * 1.25, 0)
        ctx.line_to(L * 0.85, 0)
        ctx.stroke()
        ctx.restore()


def regen(ctx, u):
    rng = np.random.default_rng(8)
    ctx.set_line_width(2)
    for k in range(260):
        x = (rng.uniform(0, W + 300) - u * 300) % (W + 300)
        y = (rng.uniform(0, H) + u * 2200) % (H + 100) - 50
        L = rng.uniform(30, 70)
        ctx.move_to(x, y)
        ctx.line_to(x - L * 0.15, y + L)
        ctx.set_source_rgba(0.85, 0.9, 1.0, 0.28)
        ctx.stroke()
    ctx.set_source_rgba(0.2, 0.25, 0.32, 0.18)
    ctx.paint()


def vogels(ctx, nr, u, d):
    rng = np.random.default_rng(nr * 3)
    x0 = -150 + (u / d) * (W + 400) if nr % 2 else W + 150 - (u / d) * (W + 400)
    rich = 1 if nr % 2 else -1
    y0 = rng.uniform(300, 560)
    ctx.set_line_width(4)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(9):
        x = x0 - rich * (abs(k - 4) * 55 + rng.uniform(-10, 10))
        y = y0 + (k - 4) * 22 + math.sin(u * 2 + k) * 8
        s = rng.uniform(12, 18)
        fl = math.sin(u * 14 + k * 1.7)
        ctx.move_to(x - s, y - fl * s * 0.6)
        ctx.line_to(x, y)
        ctx.line_to(x + s, y - fl * s * 0.6)
        ctx.set_source_rgba(0.1, 0.1, 0.12, 0.85)
        ctx.stroke()


class Shots:
    def __init__(self, duren, ev):
        self.d = duren
        self.ev = ev
        self.start = np.concatenate([[0], np.cumsum(duren)])

    def e(self, nr, woord, standaard):
        v = self.ev.get(str(nr), {}).get(woord)
        return float(v) if v is not None else standaard * self.d[nr - 1]

    def frame(self, nr, u):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(s)
        ctx.set_antialias(cairo.ANTIALIAS_GOOD)
        d = self.d[nr - 1]
        if nr == len(STAPPEN):
            self.eindkaart(ctx, u, d)
            return s
        T_doel, eenheid, onder = STAPPEN[nr - 1]
        T_van = STAPPEN[nr - 2][0] if nr > 1 else 0.0
        rol = sm(u / min(1.6, d * 0.45))
        if nr == 1:
            T = 0.0
        else:
            lo, hi = lt_van(max(T_van, UUR / 60)), lt_van(T_doel)
            T = 10 ** mix(lo, hi, rol)
            if T_doel == T_van:
                T = T_doel
        nacht = 0.0
        licht_uit = 0.0
        if nr == 3:
            nacht = sm(u / 0.6)
            licht_uit = sm((u - self.e(3, 'out', 0.75)) / 1.2)
        warm = 0.0 if nr < 12 else sm(((nr - 12) * d + u) / (d * 1.5))
        mensen = 0.0
        if nr == 1:
            tv = self.e(1, 'disappeared', 0.55)
            mensen = 1.0 if u < tv else 0.0
        st = Toestand(T, nacht, licht_uit, mensen)
        if nr == 3:
            st.stroom = 1.0 - licht_uit
        tval = self.e(9, 'falls', 0.6)
        if nr == 9:
            st.val_eerste = sm((u - tval) / 1.1) ** 1.6
        elif nr < 9:
            st.val_eerste = 0.0
        if nr == 11:
            td = self.e(11, 'down', 0.75)
            for k, sd in enumerate(VAL11):
                st.val_extra[sd] = sm((u - td - k * 0.45) / 1.2) ** 1.6
        if nr == 1:                                                   # het verkeer rijdt door tot iedereen weg is
            tv = self.e(1, 'disappeared', 0.55)
            D, v = 1.2, 9.0
            st.rijden = -(v * D / 2 + v * max(tv - u, 0)) if u < tv else -v * max(tv + D - u, 0) ** 2 / (2 * D)
        if nr == 4:
            st.water = mix(0.1, 0.42, sm(u / (d * 0.8)))
        if nr in (6, 7, 8):
            st.wind = 0.35
        st.herten = herten(nr, u)
        tt = self.start[nr - 1] + u
        cam = camera(nr, u, d, tt)
        lucht(ctx, st, warm)
        if 2 <= nr <= 13:
            wolken(ctx, cam, st, tt, nr + rol, warm)
        sc = wereld(st, tt, cam)
        sc.render(ctx, cam, belichting(st, warm), lijnbreedte=1.0)
        self.overlay(ctx, st, warm)
        if nr == 1:
            tv = self.e(1, 'disappeared', 0.55)
            if u > tv:
                ctx.set_source_rgba(1, 1, 1, cl(1 - (u - tv) / 0.35) * 0.6)
                ctx.paint()
        for b in GEBOUWEN:                                            # stofwolken bij elke instorting
            ins = b.get('_inst', 0.0)
            if not 0.01 < ins < 0.999 or b['z1'] > 60:
                continue
            v = ins * 3
            c = np.array([b['side'] * (X_STOEP + b['diep'] / 2), 6, (b['z0'] + b['z1']) / 2])
            if (c - cam.pos) @ cam.f < 5:
                continue
            p = cam.proj(c)
            sch = cam.schaal(c)
            rng = np.random.default_rng(b['seed'])
            for k in range(16):
                r = (4 + v * 6 + rng.uniform(0, 5)) * sch
                ctx.arc(p[0] + rng.uniform(-14, 14) * sch * (1 + v), p[1] - rng.uniform(-2, 10) * sch * v, r, 0, 2 * PI)
                ctx.set_source_rgba(0.72, 0.7, 0.66, 0.24 * cl(1.3 - ins))
                ctx.fill()
        if nr == 6:
            bladval(ctx, u)
        if nr == 8:
            regen(ctx, u)
        if 7 <= nr <= 13:
            vogels(ctx, nr, u, d)
        if 4 <= nr <= 12 and rol < 1:                                 # tijdlapse: dag/nacht flikkert voorbij
            fl = 0.5 - 0.5 * math.cos(u * 2 * PI * (2.5 + nr * 0.4))
            ctx.set_source_rgba(0.03, 0.04, 0.1, 0.32 * fl * (1 - rol) * cl(u / 0.15))
            ctx.paint()
        if nr >= 2 and u < 0.15:
            ctx.set_source_rgba(1, 1, 1, 0.22 * (1 - u / 0.15))
            ctx.paint()
        self.teksten(ctx, nr, u, d, T, eenheid, onder, st)
        return s

    def overlay(self, ctx, st, warm):
        g = cairo.RadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1250)
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.45)
        ctx.set_source(g)
        ctx.paint()
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()

    def teksten(self, ctx, nr, u, d, T, eenheid, onder, st):
        if nr == 1:
            a = cl(u / 0.4)
            for i, r in enumerate(regels(ctx, 'What if every human disappeared tomorrow?', 74, 820)):
                tekst(ctx, r, 540, 440 + i * 86, 74, a, italic=True, anker='mid')
            tv = self.e(1, 'disappeared', 0.55)
            if u > tv:
                tekst(ctx, 'HUMANS', 80, 860, 24, cl((u - tv) / 0.3), sp=6)
                tekst(ctx, '0', 80, 960, 104, cl((u - tv) / 0.3))
            return
        a = cl(u / 0.25)
        tekst(ctx, 'NO HUMANS', 80, 840, 24, a, sp=6)
        tr = min(1.6, d * 0.45)
        k = u - tr
        pf = 1 + (0.16 * (1 - k / 0.4) if 0 < k < 0.4 else 0)
        tekst(ctx, tijdlabel(T, eenheid), 78, 948, 108 * pf, a)
        tekst(ctx, f'NATURE HAS RECLAIMED {st.natuur:.0f}%', 82, 998, 22, a * 0.9, sp=4)
        if onder:
            ta = self.e(nr, onder.split()[0].lower().strip(','), 0.15)
            ta = min(ta, 0.6)
            b = cl((u - ta) / 0.5) * cl((d - u) / 0.3 + 0.2)
            for i, r in enumerate(regels(ctx, onder, 50, 860)):
                tekst(ctx, r, 540, 1330 + i * 60, 50, b, italic=True, anker='mid')

    def eindkaart(self, ctx, u, d):
        ctx.set_source_rgb(0.06, 0.06, 0.07)
        ctx.paint()
        a = cl(u / 0.8)
        for i, r in enumerate(regels(ctx, 'What if every human disappeared tomorrow?', 66, 820)):
            tekst(ctx, r, 540, 900 + i * 78, 66, a, italic=True, anker='mid')
        tekst(ctx, '10,000 YEARS · ONE STREET · NO HUMANS', 540, 1110, 22, cl((u - 0.6) / 0.8) * 0.75, anker='mid', sp=4)


# ------------------------------------------------------------------ pijplijn
def main():
    zorg_voor_font()
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--shot', type=int, action='append')
    ap.add_argument('--geen-montage', action='store_true')
    a = ap.parse_args()
    tm.MAP = MAP
    sj, duren, ev = tm.voorbereiden()
    tm.schrijf_script(sj, duren, ev)
    nrs = a.shot or list(range(1, len(duren) + 1))
    print('shotlengtes:', ' '.join(f'{d:.1f}' for d in duren), f'= {sum(duren):.1f}s')
    if a.stills:
        from PIL import Image
        sh = Shots(duren, ev)
        STILLS.mkdir(parents=True, exist_ok=True)
        for nr in nrs:
            d = duren[nr - 1]
            ims = []
            for fr in (0.1, 0.4, 0.7, 0.95):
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
