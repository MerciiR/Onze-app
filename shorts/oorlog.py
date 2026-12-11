#!/usr/bin/env python3
"""Gedeeld gereedschap voor de oorlogsvideo's (Carthago, emoe-oorlog) in de verhaalboekstijl.

- Kaart: echte kustlijnen (Natural Earth, publiek domein) in shorts/kaarten/*.json, met gebieden per partij,
  namen, vlaggen, pijlen, scheepjes/emoe-tekens, gevechtsflitsen en tellers.
- run(): dezelfde render-pijplijn als de andere afleveringen (stills, clips via ffmpeg, montage via bouw.py).
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cairo
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import aarde as A  # noqa: E402
import tijdmachine as tm  # noqa: E402
from aarde import KL, cl, ell, hexc, lijn, mix, om, rr, sm, tekst, terug  # noqa: E402,F401

W, H, FPS = 1080, 1920, 30
PI = math.pi
CY = 960
KAARTEN = Path(__file__).parent / 'kaarten'

ZEE1, ZEE2 = hexc('#a9c8c3'), hexc('#8fb6b4')
LAND = hexc('#ecdcb2')
CREME = hexc('#fbf3dc')


# ------------------------------------------------------------------ kaart
class Kaart:
    def __init__(self, naam, lat0):
        d = json.load(open(KAARTEN / f'{naam}.json'))
        self.rings = [np.array(r, float) for r in d['land']]
        self.extra = {k: [np.array(r, float) for r in v] for k, v in d.items() if k != 'land'}
        self.cf = math.cos(math.radians(lat0))
        self.bb = np.array([[r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max()] for r in self.rings])
        g = self.bb
        rng = np.random.default_rng(3)
        n = 2500
        self.golf = np.c_[rng.uniform(g[:, 0].min() - 5, g[:, 2].max() + 5, n),
                          rng.uniform(g[:, 1].min() - 5, g[:, 3].max() + 5, n)]

    # z = (lon, lat, px per graad)
    def p(self, z, lon, lat):
        return 540 + (lon - z[0]) * z[2] * self.cf, CY - (lat - z[1]) * z[2]

    def _in_beeld(self, z, bb, marge=300):
        x0, y1 = self.p(z, bb[0], bb[1])
        x1, y0 = self.p(z, bb[2], bb[3])
        return x1 > -marge and x0 < W + marge and y1 > -marge and y0 < H + marge

    def _ring(self, c, z, r, stap=2.0):
        x = 540 + (r[:, 0] - z[0]) * z[2] * self.cf
        y = CY - (r[:, 1] - z[1]) * z[2]
        x = np.clip(x, -400, W + 400)                                 # vastklemmen = zelfde vulling binnen beeld
        y = np.clip(y, -400, H + 400)
        d = np.hypot(np.diff(x), np.diff(y))
        cs = np.concatenate([[0.0], np.cumsum(d)])
        if cs[-1] < 3:
            return
        idx = np.unique(np.searchsorted(cs, np.arange(0, cs[-1], stap)))
        c.move_to(x[0], y[0])
        for i in idx[1:]:
            c.line_to(x[i], y[i])
        c.close_path()

    def land_pad(self, c, z, sel=None):
        for i, r in enumerate(self.rings):
            if sel is not None and i not in sel:
                continue
            if self._in_beeld(z, self.bb[i]):
                self._ring(c, z, r)

    def ring_bij(self, lon, lat):
        best, opp = None, 1e18
        for i, r in enumerate(self.rings):
            b = self.bb[i]
            if not (b[0] <= lon <= b[2] and b[1] <= lat <= b[3]):
                continue
            x, y = r[:, 0], r[:, 1]
            xj, yj = np.roll(x, 1), np.roll(y, 1)
            k = ((y > lat) != (yj > lat)) & (lon < (xj - x) * (lat - y) / (yj - y + 1e-12) + x)
            if k.sum() % 2:
                a = (b[2] - b[0]) * (b[3] - b[1])
                if a < opp:
                    best, opp = i, a
        return best

    def poly_pad(self, c, z, pts):
        c.move_to(*self.p(z, *pts[0]))
        for q in pts[1:]:
            c.line_to(*self.p(z, *q))
        c.close_path()

    def teken(self, c, z, u=0.0, raster=True):
        g = cairo.RadialGradient(540, 900, 200, 540, 960, 1400)
        g.add_color_stop_rgba(0, *ZEE1[:3], 1)
        g.add_color_stop_rgba(1, *ZEE2[:3], 1)
        c.set_source(g)
        c.paint()
        # golfjes in de zee (vast aan de kaart)
        c.set_source_rgba(1, 1, 1, 0.28)
        c.set_line_width(3)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        k = min(z[2] / 40, 1.6)
        for lon, lat in self.golf:
            x, y = self.p(z, lon, lat)
            if not (-40 < x < W + 40 and -40 < y < H + 40):
                continue
            y += math.sin(u * 2 + x * 0.01) * 3
            c.save()
            c.translate(x, y)
            c.scale(k, k)
            x = y = 0
            c.move_to(x - 16, y)
            c.curve_to(x - 8, y - 7, x, y - 7, x + 4, y)
            c.curve_to(x + 8, y + 6, x + 14, y + 6, x + 20, y)
            c.restore()
            c.stroke()
        if raster:                                                   # lengte-/breedtegraden
            c.set_source_rgba(*A.OM[:3], 0.1)
            c.set_line_width(2)
            c.set_dash([10, 10])
            s = 5
            l0 = math.floor((z[0] - 700 / (z[2] * self.cf)) / s) * s
            for k in range(40):
                lon = l0 + k * s
                x, _ = self.p(z, lon, 0)
                if x > W + 10:
                    break
                c.move_to(x, 0)
                c.line_to(x, H)
            b0 = math.floor((z[1] - 1100 / z[2]) / s) * s
            for k in range(60):
                lat = b0 + k * s
                _, y = self.p(z, 0, lat)
                if y < -10:
                    break
                c.move_to(0, y)
                c.line_to(W, y)
            c.stroke()
            c.set_dash([])
        # kusthalo + land
        c.new_path()
        self.land_pad(c, z)
        for breed, a in ((34, 0.16), (16, 0.26)):
            c.set_source_rgba(1, 0.99, 0.92, a)
            c.set_line_width(breed)
            c.set_line_join(cairo.LINE_JOIN_ROUND)
            c.stroke_preserve()
        c.set_source_rgba(*LAND)
        c.fill_preserve()
        c.set_source_rgba(*A.OM)
        c.set_line_width(3.5)
        c.stroke()

    def gebied(self, c, z, ringen, kl, a=0.62, poly=None, cirkel=None, rand=True):
        """Kleurt land (alleen gegeven ringen, optioneel binnen poly en/of cirkel (lon, lat, straal_px))."""
        c.save()
        c.new_path()
        self.land_pad(c, z, ringen)
        c.clip()
        if poly:
            self.poly_pad(c, z, poly)
            c.clip()
        if cirkel:
            x, y = self.p(z, cirkel[0], cirkel[1])
            c.arc(x, y, max(cirkel[2], 0.1), 0, 2 * PI)
            c.clip()
        c.set_source_rgba(*kl[:3], a)
        c.paint()
        if rand and poly:                                            # grenslijn binnen het land
            self.poly_pad(c, z, poly)
            c.set_source_rgba(*[v * 0.55 for v in kl[:3]], 0.9)
            c.set_line_width(6)
            c.set_dash([14, 9])
            c.stroke()
            c.set_dash([])
        c.restore()
        c.new_path()
        c.save()                                                     # kustlijn er weer strak overheen
        self.land_pad(c, z, ringen)
        c.set_source_rgba(*A.OM)
        c.set_line_width(3.5)
        c.stroke()
        c.restore()

    def lijnring(self, c, z, r, kl, w=6, dash=None):
        c.new_path()
        self._ring(c, z, r)
        c.set_source_rgba(*kl)
        c.set_line_width(w)
        if dash:
            c.set_dash(dash)
        c.stroke()
        c.set_dash([])


def zicht(a, b, t):
    """Vloeiend tussen twee kaartstanden (zoom logaritmisch)."""
    t = sm(t)
    return (mix(a[0], b[0], t), mix(a[1], b[1], t), math.exp(mix(math.log(a[2]), math.log(b[2]), t)))


# ------------------------------------------------------------------ kaart-opmaak
def naam(c, s, x, y, t, size=64, kl=None, hoek=0.0, sp=0.18):
    """Grote landnaam met gespatieerde letters en crème rand (zoals op oude kaarten)."""
    if t < 0:
        return
    a = cl(t / 0.3)
    kl = kl or A.OM
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    sc = mix(0.85, 1.0, sm(t / 0.3))
    c.scale(sc, sc)
    c.select_font_face(A.TITEL_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    c.set_font_size(size)
    breed = [c.text_extents(ch).x_advance for ch in s]
    tot = sum(breed) + sp * size * (len(s) - 1)
    xx = -tot / 2
    e = c.text_extents(s)
    yy = -e.height / 2 - e.y_bearing
    for ch, b in zip(s, breed):
        c.move_to(xx, yy)
        c.text_path(ch)
        xx += b + sp * size
    c.set_source_rgba(*CREME[:3], 0.9 * a)
    c.set_line_width(size * 0.16)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke_preserve()
    c.set_source_rgba(*kl[:3], a)
    c.fill()
    c.restore()


def vlag(c, x, y, t, soort, s=1.0, u=0.0):
    """Vlag op een stokje die uit de kaart omhoog springt. (x, y) = voet van de stok."""
    if t < 0:
        return
    sc = terug(t / 0.3) * s
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    ell(c, 0, 0, 26, 9)
    c.set_source_rgba(0.2, 0.12, 0.05, 0.35)
    c.fill()
    lijn(c, (0, 0), (0, -170), 9, A.OM)
    ell(c, 0, -174, 10, 10)
    om(c, KL['goud'], 4)
    gw, gh = 150, 100
    c.save()
    c.translate(4, -164)
    c.move_to(0, 0)
    n = 12
    for k in range(n + 1):
        xx = gw * k / n
        c.line_to(xx, math.sin(u * 5 - k * 0.6) * 6 * k / n)
    for k in range(n, -1, -1):
        xx = gw * k / n
        c.line_to(xx, gh + math.sin(u * 5 - k * 0.6) * 6 * k / n)
    c.close_path()
    if soort in ('frankrijk', 'rusland'):                         # driekleur, geknipt in de wapperende vorm
        c.save()
        c.clip_preserve()
        kls = ([hexc('#2f4c96'), hexc('#f4efe2'), hexc('#c0392b')] if soort == 'frankrijk'
               else [hexc('#f4efe2'), hexc('#2f5ca8'), hexc('#c0392b')])
        for i, k in enumerate(kls):
            if soort == 'frankrijk':
                c.rectangle(i * gw / 3, -20, gw / 3 + 1, gh + 40)
            else:
                c.rectangle(-5, -10 + i * (gh + 20) / 3, gw + 10, (gh + 20) / 3 + 1)
            c.set_source_rgba(*k)
            c.fill()
        c.restore()
        c.set_source_rgba(*A.OM)
        c.set_line_width(6)
        c.stroke()
        c.restore()
        c.restore()
        return
    kl = {'rome': hexc('#b8382e'), 'carthago': hexc('#6a3d8a'), 'leger': hexc('#2f4c86'),
          'emoe': hexc('#7a8f4a')}[soort]
    om(c, kl, 6)
    c.translate(gw / 2, gh / 2 + 3)
    goud = KL['goud']
    if soort == 'rome':
        tekst(c, 'SPQR', 0, 0, 34, goud)
    elif soort == 'carthago':                                       # teken van Tanit
        c.move_to(0, -18)
        c.line_to(22, 30)
        c.line_to(-22, 30)
        c.close_path()
        om(c, goud, 3)
        lijn(c, (-26, -12), (26, -12), 7, goud)
        ell(c, 0, -28, 12, 12)
        om(c, goud, 3)
    elif soort == 'leger':
        for (sx, sy, r) in ((-36, -18, 9), (-10, 20, 8), (24, -8, 9), (40, 22, 7), (6, -28, 6)):
            A.ster(c, sx, sy, r, KL['wit'])
    elif soort == 'emoe':
        emoe_mini(c, 4, 22, 0.75, 1, kl=hexc('#4a3a2e'))
    c.restore()
    c.restore()


def pijl(c, pts, f, kl, w=26):
    """Dikke, gebogen pijl langs punten (schermcoördinaten), getekend tot fractie f."""
    if f <= 0:
        return
    pts = np.array(pts, float)
    # vloeiende curve (Catmull-Rom)
    ps = []
    P = np.vstack([pts[0], pts, pts[-1]])
    for i in range(1, len(P) - 2):
        for s in np.linspace(0, 1, 16, endpoint=False):
            p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            ps.append(0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s * s
                             + (-p0 + 3 * p1 - 3 * p2 + p3) * s ** 3))
    ps.append(pts[-1])
    ps = np.array(ps)
    d = np.hypot(*np.diff(ps, axis=0).T)
    cs = np.concatenate([[0], np.cumsum(d)])
    L = cs[-1] * cl(f)
    n = max(np.searchsorted(cs, L), 2)
    deel = ps[:n]
    kop = deel[-1]
    vr = deel[-1] - deel[-2]
    vr = vr / (np.hypot(*vr) + 1e-9)
    nrm = np.array([-vr[1], vr[0]])
    lijf = deel[:-1] if len(deel) > 3 else deel
    for breed, k in ((w + 12, A.OM), (w, kl)):
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.move_to(*lijf[0])
        for q in lijf[1:]:
            c.line_to(*q)
        c.set_source_rgba(*k)
        c.set_line_width(breed)
        c.stroke()
    pa = kop + vr * w * 1.3
    pb = kop - vr * w * 0.6 + nrm * w * 1.25
    pc = kop - vr * w * 0.6 - nrm * w * 1.25
    c.move_to(*pa)
    c.line_to(*pb)
    c.line_to(*pc)
    c.close_path()
    om(c, kl, 6)


def slag(c, x, y, t, s=1.0):
    """Gevechtsflits: pulserende ster met gekruiste zwaarden."""
    if t < 0:
        return
    sc = terug(t / 0.3) * s * (1 + 0.06 * math.sin(t * 9))
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    c.rotate(t * 0.4)
    n = 10
    c.move_to(70, 0)
    for k in range(1, 2 * n):
        r = 70 if k % 2 == 0 else 38
        a = PI * k / n
        c.line_to(math.cos(a) * r, math.sin(a) * r)
    c.close_path()
    om(c, hexc('#f2a03d'), 5)
    c.rotate(-t * 0.4)
    for side in (-1, 1):
        c.save()
        c.rotate(side * 0.75)
        rr(c, -6, -44, 12, 66, 5)
        om(c, hexc('#e9e6df'), 4)
        rr(c, -18, 18, 36, 9, 4)
        om(c, KL['goud'], 3)
        rr(c, -5, 26, 10, 18, 4)
        om(c, KL['hout2'], 3)
        c.restore()
    c.restore()


def teller(c, x, y, kop, waarde, t, kl=None, breed=640, icoon=None, size=78):
    """Tellerbord zoals op de kaartvideo's, maar in verhaalboekstijl."""
    if t < 0:
        return
    sc = terug(t / 0.3)
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    h = 190
    rr(c, -breed / 2 + 8, -h / 2 + 10, breed, h, 30)
    c.set_source_rgba(0.2, 0.12, 0.05, 0.35)
    c.fill()
    rr(c, -breed / 2, -h / 2, breed, h, 30)
    om(c, KL['papier'], 7)
    rr(c, -breed / 2 + 60, -h / 2 - 26, breed - 120, 54, 27)
    om(c, A.OM, 0.1)
    tekst(c, kop, 0, -h / 2 + 1, 30, KL['papier'])
    if icoon:
        icoon(c, -breed / 2 + 80, 22)
    tekst(c, waarde, 30 if icoon else 0, 28, size, kl or KL['rood'])
    c.restore()


def getal(v):
    return f'{int(round(v)):,}'


# ------------------------------------------------------------------ kleine tekens
def scheepje(c, x, y, hoek, s, kl, roei=0.0):
    """Galei van bovenaf als kaartteken."""
    c.save()
    c.translate(x, y)
    c.rotate(hoek)
    c.scale(s, s)
    c.set_source_rgba(*A.OM)
    c.set_line_width(3)
    for k in range(4):
        xx = -18 + k * 12
        o = math.sin(roei + k * 0.5) * 4
        c.move_to(xx, -9)
        c.line_to(xx + o - 3, -18)
        c.move_to(xx, 9)
        c.line_to(xx + o - 3, 18)
    c.stroke()
    c.move_to(-34, 0)
    c.curve_to(-30, -14, 20, -14, 40, 0)
    c.curve_to(20, 14, -30, 14, -34, 0)
    c.close_path()
    om(c, kl, 3.5)
    rr(c, -6, -15, 9, 30, 3)
    om(c, CREME, 2.5)
    c.restore()


def emoe_mini(c, x, y, s, kijk=1, kl=None, stap=0.0):
    """Klein emoe-teken (zijaanzicht) voor op de kaart."""
    kl = kl or hexc('#6b5644')
    c.save()
    c.translate(x, y)
    c.scale(s * kijk, s)
    c.set_source_rgba(*A.OM)
    c.set_line_width(4)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    a = math.sin(stap) * 0.5
    for side in (-1, 1):
        c.move_to(-4 + side * 4, -26)
        c.line_to(-4 + side * 4 + math.sin(a * side) * 14, 0)
    c.stroke()
    c.move_to(14, -34)
    c.curve_to(22, -50, 22, -66, 20, -76)
    c.set_line_width(8)
    c.stroke()
    ell(c, -4, -36, 26, 17)
    om(c, kl, 3.5)
    ell(c, 21, -78, 7, 6)
    om(c, hexc('#5c6b8a'), 3)
    lijn(c, (26, -78), (34, -76), 3.5, A.OM)
    c.restore()


def schud(c, t, sterkte=18, duur=0.35):
    A.schud(c, t, sterkte, duur)


# ------------------------------------------------------------------ pijplijn
def run(Shots, MAP, STILLS):
    A.zorg_voor_font()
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
    with mp.get_context('spawn').Pool(4, initializer=_init, initargs=(Shots, duren, ev, MAP)) as pool:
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


def _init(Shots, duren, ev, MAP):
    global _shots
    tm.MAP = MAP
    _shots = Shots(duren, ev)


def _render(arg):
    nr, i = arg
    return bytes(_shots.frame(nr, i / FPS).get_data())
