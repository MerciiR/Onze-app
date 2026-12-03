#!/usr/bin/env python3
"""
"What if the most distant black hole came to Earth?"

Volledig zelf gerenderde 3D-video: lichtbuiging rond het zwarte gat, sterrenhemel
met Melkweg, kust met zee en mensen, natuurlijke voice-over, live tellers.

  python3 shorts/uhz1.py            # volledige video  -> shorts/uit/uhz1.mp4
  python3 shorts/uhz1.py --proef    # snelle proef op lage kwaliteit

Natuurkunde (UHZ1, ~4e7 zonsmassa's): zie GETALLEN hieronder; tellers worden
live uit dezelfde afstand berekend als de beelden, zodat alles klopt.
"""
import argparse
import math
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))

W, H = 1080, 1920
RW, RH = 540, 960
FPS = 30
UIT = Path(__file__).parent / 'uit'

# ---------------- natuurkunde ----------------
G, MSUN, C, AU, LY = 6.674e-11, 1.989e30, 2.998e8, 1.496e11, 9.461e15
M = 4e7 * MSUN
GM = G * M
RS = 2 * GM / C ** 2                  # 1.18e11 m = 0.79 AU
RS_AU = RS / AU
R_EARTH, g0 = 6.371e6, 9.81
CAM_H = 3.0
D_TIDE_MOON_AU = 264                  # waar de getijden even sterk zijn als die van de maan


def schaduw_rad(d_au):                # hoekstraal van de schaduw (benadering 2.6 rs)
    return math.atan(2.6 * RS_AU / d_au)


def einstein_rad(d_au):
    return min(math.sqrt(2 * RS_AU / d_au), 1.25)


def snelheid_kms(d_au):
    return math.sqrt(2 * GM / (d_au * AU)) / 1e3


def getij_x_maan(d_au):
    return (D_TIDE_MOON_AU / d_au) ** 3


def zwaartekracht_pct(d_au):
    return max(0.0, 100 - 2 * GM * R_EARTH / (d_au * AU) ** 3 / g0 * 100)


# ---------------- tekst & stem ----------------
REGELS = [
    # (ondertitel, uitgesproken tekst)
    ("What if the most distant black hole came to Earth?", None),
    ("This is UHZ1. One of the most distant black holes ever found.",
     "This is U H Z one. One of the most distant black holes ever found."),
    ("Its light traveled over thirteen billion years to reach us.", None),
    ("It weighs as much as forty million Suns.", None),
    ("Put it where our Sun is, and it would swallow Mercury and Venus.", None),
    ("Now imagine it went quiet… and drifted toward us.", "Now imagine it went quiet... and drifted toward us."),
    ("One light-year away, the stars in one patch of sky begin to bend.", None),
    ("A ring of warped starlight, about the size of the full Moon.", None),
    ("At four hundred times the Sun's distance, the Sun loses its grip on Earth.", None),
    ("We break out of our orbit, and start to fall.", None),
    ("The tides grow stronger than the Moon's. Then a hundred times stronger.", None),
    ("The oceans rise, and swallow the coasts.", None),
    ("Three months later, its shadow covers half the sky.", None),
    ("One side of Earth is pulled so much harder than the other, that people start to float.", None),
    ("Then Earth itself is torn apart.", None),
    ("The strangest part? It's so big, that if you crossed its edge, you wouldn't feel a thing.", None),
]
EXTRA_PAUZE = {6: 0.9, 8: 0.9, 15: 1.0}   # pauze vóór scènewissels


def maak_stem(tmp, stem_naam):
    import soundfile as sf
    from stem import spreek
    stukken, tijden, t = [], [], 0.6
    sr = 24000
    for i, (tekst, uitspraak) in enumerate(REGELS):
        t += EXTRA_PAUZE.get(i, 0)
        s, sr = spreek(uitspraak or tekst, stem=stem_naam, snelheid=0.9)
        tijden.append((t, t + len(s) / sr))
        stukken.append((t, s))
        t += len(s) / sr + 0.45
    totaal = t + 1.2 + 4.2       # + eindkaart
    audio = np.zeros(int(totaal * sr) + sr, np.float32)
    for start, s in stukken:
        i = int(start * sr)
        audio[i:i + len(s)] += s
    pad = Path(tmp) / 'stem.wav'
    sf.write(pad, audio, sr)
    return pad, tijden, totaal


# ---------------- keyframes ----------------

def smooth(f):
    f = min(max(f, 0.0), 1.0)
    return f * f * (3 - 2 * f)


def kf(keys, t, log=False):
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            f = smooth((t - t0) / (t1 - t0)) if t1 > t0 else 1
            if log:
                return math.exp(math.log(v0) + (math.log(v1) - math.log(v0)) * f)
            return v0 + (v1 - v0) * f
    return keys[-1][1]


# ---------------- procedurele hemel ----------------

def hash2(i, j, seed):
    x = (i.astype(np.int64) * 73856093) ^ (j.astype(np.int64) * 19349663) ^ (seed * 83492791)
    x = (x & 0xFFFFFFFF).astype(np.uint64)
    x ^= x >> np.uint64(13)
    x = (x * np.uint64(0x5BD1E995)) & np.uint64(0xFFFFFFFF)
    x ^= x >> np.uint64(15)
    return (x & np.uint64(0xFFFFFF)).astype(np.float32) / float(0xFFFFFF)


def _ruistextuur(seed, n=512, m=256, blur=6):
    rng = np.random.default_rng(seed)
    img = Image.fromarray((rng.random((m // 8, n // 8)) * 255).astype(np.uint8)).resize((n, m), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(blur))
    a = np.asarray(img, np.float32) / 255
    fijn = Image.fromarray((rng.random((m // 2, n // 2)) * 255).astype(np.uint8)).resize((n, m), Image.BICUBIC)
    b = np.asarray(fijn.filter(ImageFilter.GaussianBlur(1.5)), np.float32) / 255
    return (a * 0.7 + b * 0.3)


RUIS1, RUIS2 = _ruistextuur(3), _ruistextuur(11, blur=3)
_b = np.array([0, math.sin(math.radians(35)), math.cos(math.radians(35))])
GAL_POOL = np.cross(_b, [0.45, 0, 1.0]); GAL_POOL /= np.linalg.norm(GAL_POOL)
GAL_X = np.cross(GAL_POOL, [0, 1, 0]); GAL_X /= np.linalg.norm(GAL_X)
GAL_Y = np.cross(GAL_POOL, GAL_X)


def sample_tex(tex, u, v):
    h, w = tex.shape
    return tex[(np.clip(v, 0, 0.9999) * h).astype(np.int32), ((u % 1.0) * w).astype(np.int32)]


def sterren(S, pix_rad, dicht_x=1.0, helder_x=1.0, mw_x=1.0):
    """Sterrenhemel + Melkweg voor bron-richtingen S (…,3). pix_rad: pixelgrootte in radialen."""
    x, y, z = S[..., 0], S[..., 1], S[..., 2]
    lat = np.arcsin(np.clip(y, -1, 1))
    lon = np.arctan2(x, z)
    # Melkweg in galactische coördinaten
    glat = np.arcsin(np.clip(S @ GAL_POOL, -1, 1))
    glon = np.arctan2(S @ GAL_Y, S @ GAL_X)
    gu = glon / (2 * np.pi) + 0.5
    band = np.exp(-(glat / 0.17) ** 2)
    n1 = sample_tex(RUIS1, gu * 3, glat / 0.8 + 0.5)
    n2 = sample_tex(RUIS2, gu * 6 + 0.3, glat / 0.5 + 0.5)
    stof = np.exp(-((glat - 0.015 * np.sin(glon * 3)) / 0.035) ** 2) * (0.5 + 0.5 * n2)
    mw = band * (0.35 + 0.9 * n1 ** 2) * (1 - 0.75 * stof) + 0.25 * np.exp(-(glat / 0.5) ** 2) * n1
    kleur_mw = np.array([0.55, 0.50, 0.45], np.float32)
    img = mw[..., None] * kleur_mw * 0.55 * mw_x
    # gloed van de kern van de Melkweg
    kern = np.exp(-(((glon - 0.0) / 0.5) ** 2 + (glat / 0.12) ** 2))
    img += kern[..., None] * np.array([0.35, 0.25, 0.15], np.float32) * 0.5

    # puntsterren in drie lagen, celgrootte afgestemd op de pixelgrootte
    cosl = np.cos(lat)
    for laag, (mult, dicht, helder, seed) in enumerate(((3.0, 0.55, 0.9, 1), (7.0, 0.5, 1.8, 2), (18.0, 0.45, 4.0, 3))):
        cel = pix_rad * mult
        u = lon * cosl / cel
        v = lat / cel
        i, j = np.floor(u), np.floor(v)
        fu, fv = u - i, v - j
        h = hash2(i, j, seed)
        dichtheid = dicht * dicht_x * (1 + 1.5 * band * mw_x)
        aanwezig = h < dichtheid
        px, py = hash2(i, j, seed + 7), hash2(i, j, seed + 13)
        afst = np.sqrt((fu - px) ** 2 + (fv - py) ** 2) * mult       # in pixels
        b = hash2(i, j, seed + 21) ** 5 * helder * helder_x
        prof = np.exp(-(afst / 0.75) ** 2) * aanwezig * b
        t = hash2(i, j, seed + 33)
        tint = np.stack([0.85 + 0.15 * t, 0.9 + 0.05 * t, 1.1 - 0.25 * t], -1)
        img += prof[..., None] * tint
    return img


# ---------------- camera & lensing ----------------

def richting(az, el):
    return np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])


class Camera:
    def __init__(self, az, el, fov_v, w=RW, h=RH):
        self.f = richting(az, el)
        self.r = np.cross([0, 1, 0], self.f); self.r /= np.linalg.norm(self.r)
        self.u = np.cross(self.f, self.r)
        self.tv = math.tan(fov_v / 2)
        self.th = self.tv * w / h
        self.w, self.h = w, h
        xs = ((np.arange(w) + 0.5) / w * 2 - 1) * self.th
        ys = (1 - (np.arange(h) + 0.5) / h * 2) * self.tv
        X, Y = np.meshgrid(xs, ys)
        D = self.f + X[..., None] * self.r + Y[..., None] * self.u
        self.D = D / np.linalg.norm(D, axis=-1, keepdims=True)
        self.pix = 2 * self.tv / h

    def projecteer(self, P):
        """Wereldpunt (relatief aan camera) -> schermpixel (x, y) of None."""
        z = P @ self.f
        if z <= 0.05:
            return None
        return ((P @ self.r) / z / self.th + 1) / 2 * self.w, (1 - (P @ self.u) / z / self.tv) / 2 * self.h


def hemel(D, b, d_au, pix, t, schijf=0.0, puin=0.0, nacht=True, ster=(1.0, 1.0, 1.0)):
    """Kleur van de hemel in richtingen D, met zwart gat in richting b op afstand d_au."""
    a_sh = schaduw_rad(d_au)
    th_e = einstein_rad(d_au)
    cb = np.clip(D @ b, -1, 1)
    beta = np.arccos(cb) + 1e-7
    e = D - cb[..., None] * b
    e /= np.linalg.norm(e, axis=-1, keepdims=True) + 1e-9
    bs = beta - th_e ** 2 / beta
    S = np.cos(bs)[..., None] * b + np.sin(bs)[..., None] * e
    img = sterren(S, pix, *ster)

    if nacht:   # luchtgloed bij de horizon
        el = np.arcsin(np.clip(D[..., 1], -1, 1))
        img += (np.exp(-np.abs(el) / 0.12)[..., None] * np.array([0.03, 0.05, 0.10], np.float32))

    # fotonring
    ring = np.exp(-((beta - a_sh) / (pix * 1.6 + a_sh * 0.015)) ** 2)
    img += ring[..., None] * np.array([0.9, 0.85, 0.8], np.float32) * (0.35 + schijf + puin)

    # accretieschijf / puinschijf in raakvlak-coördinaten rond b
    gloed_k = schijf + puin
    if gloed_k > 0.01:
        up = np.array([0, 1, 0]) - b[1] * b; up /= np.linalg.norm(up)
        rt = np.cross(up, b)
        x = beta * (e @ rt) / a_sh
        y = beta * (e @ up) / a_sh
        tilt = 0.2
        rd = np.sqrt(x ** 2 + (y / tilt) ** 2)
        ang = np.arctan2(y / tilt, x)
        band = np.clip((rd - 1.5) / 3.2, 0, 1)
        disk = (rd > 1.5) * (rd < 4.7) * (1 - band) ** 1.7
        golf = 0.7 + 0.3 * np.sin(ang * 9 - t * 2.5 + rd * 2) * np.sin(ang * 4 + t * 1.3)
        disk *= golf * (1 + 0.5 * np.cos(ang + 0.3))
        r = beta / a_sh
        boog = np.exp(-((r - 1.32) / 0.2) ** 2) * (y > -0.25) * (0.7 + 0.3 * np.sin(np.arctan2(y, x) * 6 - t * 2) ** 2)
        gl = (disk + boog * 1.2) * gloed_k
        kleur = np.array([1.0, 0.55, 0.2], np.float32)
        img += gl[..., None] * kleur + (gl ** 2)[..., None] * 0.35
        voor = disk * (y < 0) * gloed_k
    else:
        voor = 0
    schaduw = beta < a_sh
    img = np.where(schaduw[..., None], (voor * np.ones_like(beta))[..., None] * np.array([0.9, 0.45, 0.15], np.float32), img)
    return img


def tonemap(img, belichting=1.0):
    img = 1 - np.exp(-np.maximum(img, 0) * belichting)
    return (np.clip(img, 0, 1) ** (1 / 1.1) * 255).astype(np.uint8)


# ---------------- mensen ----------------
rng_m = np.random.default_rng(5)
MENSEN = []
for k in range(9):
    MENSEN.append(dict(
        x=float(rng_m.uniform(-6, 6)), z=float(rng_m.uniform(6.0, 13.0)),
        h=float(rng_m.choice([1.62, 1.70, 1.78, 1.85, 1.15])),
        pose=str(rng_m.choice(['wijs', 'staan', 'telefoon', 'armen', 'wijs', 'telefoon'])),
        fase=float(rng_m.uniform(0, 6.28)), zweef=float(rng_m.uniform(0.6, 1.4)),
        draai=float(rng_m.uniform(-1, 1))))
MENSEN.sort(key=lambda m: -m['z'])


SS = 3   # supersampling voor zachte randen


def _capsule(dr, a, b, w):
    dr.line([a, b], fill=255, width=max(1, int(w)))
    r = w / 2
    for (x, y) in (a, b):
        dr.ellipse([x - r, y - r, x + r, y + r], fill=255)


def _figuur(dr, fx, fy, h, tilt, pose, naar_gat, groei=0.0, kind=False):
    """Tekent één silhouet (wit op masker). groei: extra dikte voor de randlicht-laag."""
    U = np.array([math.sin(tilt), -math.cos(tilt)])
    Sd = np.array([math.cos(tilt), math.sin(tilt)])
    voet = np.array([fx, fy])

    def p(a, s):
        q = voet + U * a * h + Sd * s * h
        return (float(q[0]), float(q[1]))
    g = groei
    hoofd = 0.075 if not kind else 0.095
    # benen (licht uit elkaar, iets taps)
    _capsule(dr, p(0.02, -0.05), p(0.27, -0.045), 0.085 * h + g)
    _capsule(dr, p(0.27, -0.045), p(0.50, -0.06), 0.105 * h + g)
    _capsule(dr, p(0.02, 0.05), p(0.27, 0.05), 0.085 * h + g)
    _capsule(dr, p(0.27, 0.05), p(0.50, 0.06), 0.105 * h + g)
    # romp
    dr.polygon([p(0.48, -0.105), p(0.48, 0.105), p(0.62, 0.115), p(0.79, 0.135), p(0.82, 0.10),
                p(0.84, 0.0), p(0.82, -0.10), p(0.79, -0.135), p(0.62, -0.115)], fill=255)
    if g:
        dr.line([p(0.48, -0.105), p(0.79, -0.135), p(0.84, 0), p(0.79, 0.135), p(0.48, 0.105)], fill=255, width=int(g))
    # nek en hoofd
    _capsule(dr, p(0.82, 0), p(0.87, 0), 0.06 * h + g)
    cx, cy = p(0.92, 0)
    r = hoofd * h + g / 2
    dr.ellipse([cx - r * 0.88, cy - r, cx + r * 0.88, cy + r], fill=255)
    # armen
    sl, sr = p(0.79, -0.125), p(0.79, 0.125)
    aw = 0.062 * h + g
    _capsule(dr, sl, p(0.61, -0.16), aw)
    _capsule(dr, p(0.61, -0.16), p(0.46, -0.15), aw * 0.9)
    if pose == 'wijs':
        el = (sr[0] + naar_gat[0] * 0.2 * h, sr[1] + naar_gat[1] * 0.2 * h)
        hand = (sr[0] + naar_gat[0] * 0.4 * h, sr[1] + naar_gat[1] * 0.4 * h)
    elif pose == 'telefoon':
        el = p(0.84, 0.21)
        hand = p(1.0, 0.13)
    elif pose == 'armen':
        el = p(0.66, 0.30)
        hand = p(0.62, 0.48)
        _capsule(dr, sl, p(0.66, -0.30), aw)
    else:
        el = p(0.61, 0.16)
        hand = p(0.46, 0.15)
    _capsule(dr, sr, el, aw)
    _capsule(dr, el, hand, aw * 0.9)
    return hand


def teken_mensen(beeld, lijst, randkleur, gat_xy):
    """beeld: uint8 HxWx3. lijst: [(fx, fy, h, tilt, pose, naar_gat, kind)]. Geeft nieuw beeld."""
    hh, ww = beeld.shape[:2]
    m = Image.new('L', (ww * SS, hh * SS))
    rim = Image.new('L', (ww * SS, hh * SS))
    dm, dr_ = ImageDraw.Draw(m), ImageDraw.Draw(rim)
    schermen = []
    for fx, fy, h, tilt, pose, naar, kind in lijst:
        ox, oy = naar[0] * 1.3 * SS, naar[1] * 1.3 * SS
        _figuur(dr_, fx * SS + ox, fy * SS + oy, h * SS, tilt, pose, naar, groei=2.2 * SS, kind=kind)
        hand = _figuur(dm, fx * SS, fy * SS, h * SS, tilt, pose, naar, kind=kind)
        if pose == 'telefoon':
            schermen.append((hand[0] / SS, hand[1] / SS, h))
    m = np.asarray(m.resize((ww, hh), Image.LANCZOS), np.float32)[..., None] / 255
    rim = np.asarray(rim.resize((ww, hh), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8)),
                     np.float32)[..., None] / 255
    out = beeld.astype(np.float32)
    out = out * (1 - rim * 0.85) + np.array(randkleur, np.float32) * rim * 0.85
    out = out * (1 - m) + np.array([5, 6, 9], np.float32) * m
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    if schermen:   # oplichtende telefoonschermen
        gl = Image.new('RGB', im.size)
        dg = ImageDraw.Draw(gl)
        for x, y, h in schermen:
            r = 0.05 * h
            dg.rectangle([x - r * 0.6, y - r, x + r * 0.6, y + r * 0.3], fill=(200, 220, 255))
        glow = gl.filter(ImageFilter.GaussianBlur(6))
        out = np.asarray(im, np.float32) + np.asarray(glow, np.float32) * 1.2 + np.asarray(gl, np.float32) * 0.8
        im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return np.asarray(im)


_PR = np.random.default_rng(9)
PUIN = dict(x=_PR.uniform(-0.2, 1.2, 420), fase=_PR.uniform(0, 1, 420), v=_PR.uniform(0.15, 0.45, 420),
            l=_PR.uniform(0.01, 0.05, 420), b=_PR.uniform(0.3, 1.0, 420))


def puinstromen(beeld, t, sterkte, doel):
    """Gloeiende brokstukken die van de horizon richting het zwarte gat worden getrokken."""
    gl = Image.new('RGB', (RW, RH))
    dr = ImageDraw.Draw(gl)
    hor_y = RH * 0.64
    for k in range(len(PUIN['x'])):
        if PUIN['b'][k] > sterkte:
            continue
        f = (PUIN['fase'][k] + t * PUIN['v'][k]) % 1.0
        sx = PUIN['x'][k] * RW
        tx, ty = sx * 0.55 + doel[0] * 0.45, hor_y - RH * (0.30 + 0.12 * PUIN['l'][k] * 20)
        x = sx + (tx - sx) * f ** 1.4
        y = hor_y + (ty - hor_y) * f
        dx, dy = (tx - sx) * PUIN['l'][k], (ty - hor_y) * PUIN['l'][k]
        a = (1 - f) ** 0.7
        c = (int(255 * a), int((150 + 60 * PUIN['b'][k]) * a), int(70 * a))
        dr.line([(x, y), (x - dx, y - dy)], fill=c, width=1 if PUIN['b'][k] > 0.6 else 2)
    glow = gl.filter(ImageFilter.GaussianBlur(3))
    out = beeld.astype(np.float32) + np.asarray(gl, np.float32) * 0.9 + np.asarray(glow, np.float32) * 1.5
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------- scènes ----------------

class Film:
    def __init__(self, tijden, totaal):
        self.T = tijden
        self.totaal = totaal
        s = lambda i: tijden[i][0]
        e = lambda i: tijden[i][1]
        self.cut1 = s(6) - 0.5           # ruimte -> telescoop
        self.cut2 = s(8) - 0.5           # telescoop -> kust
        self.cut3 = s(15) - 0.55         # kust -> ruimte (persoon)
        self.eind = e(15) + 1.2          # eindkaart
        # afstand (AU) op de kust; alles hiervan afgeleid
        self.d_kust = [[self.cut2, 700], [e(8), 431], [e(9), 280], [e(10), 57], [e(11), 21],
                       [e(12), 2.0], [e(13), 1.3], [e(14), 1.0], [self.cut3 + 1, 1.0]]
        self.d_tele = [[self.cut1, 63241], [self.cut2, 48000]]
        self.d_held = [[0, 26], [e(4), 9], [s(5) + 0.4, 9], [self.cut1 + 0.6, 45]]
        self.schijf = [[0, 1.0], [s(5), 1.0], [e(5) - 0.4, 0.0], [99, 0]]
        self.getij = [[0, 55], [s(10), 55], [e(10), 40], [e(11), 14.5], [99, 14.5]]
        self.zweef = [[0, 0], [s(13) + 0.8, 0], [e(13) + 0.4, 1], [99, 1.4]]
        self.puin = [[0, 0], [s(13), 0], [e(13), 0.15], [e(14), 1.6], [99, 1.6]]
        self.flits = [[0, 0], [e(14) - 0.6, 0], [e(14) + 0.1, 1], [self.cut3, 1]]
        self.schud = [[0, 0], [s(13), 0], [e(13), 1.5], [e(14), 7], [self.cut3, 0]]
        self.cams = {}

    def cam(self, key, *args):
        if key not in self.cams:
            self.cams[key] = Camera(*args)
        return self.cams[key]

    def afstand(self, t):
        if t < self.cut2:
            return kf(self.d_tele, t, True)
        return kf(self.d_kust, t, True)

    # --- scène 0: heldenshot in de ruimte
    def ruimte(self, t, d_au, schijf, persoon=None):
        yaw = 0.05 * math.sin(t * 0.08)
        cam = Camera(yaw, 0.12, math.radians(60))
        b = richting(0.0, 0.12)
        img = hemel(cam.D, b, d_au, cam.pix, t, schijf=schijf, nacht=False)
        out = tonemap(img, 1.25)
        if persoon is not None:
            px, py, hpx, tilt = persoon
            out = teken_mensen(out, [(px, py, hpx, tilt, 'armen', np.array([0.0, -1.0]), False)],
                               (200, 150, 110), None)
        return out

    # --- scène 1: telescoopblik vanaf aarde
    def telescoop(self, t):
        d = kf(self.d_tele, t, True)
        b = richting(0.0, math.radians(34))
        cam = self.cam('tele', 0.0, math.radians(34), math.radians(2.3))
        img = hemel(cam.D, b, d, cam.pix, t, ster=(0.12, 3.0, 0.35))
        yy, xx = np.mgrid[0:RH, 0:RW]
        vig = 1 - 0.55 * (((xx - RW / 2) / RW) ** 2 + ((yy - RH / 2) / RH) ** 2) * 2
        return tonemap(img * vig[..., None], 1.6)

    # --- scène 2: de kust
    def kust(self, t):
        d = kf(self.d_kust, t, True)
        yaw = math.radians(2.0) * math.sin(t * 0.07)
        cam = Camera(yaw, math.radians(12), math.radians(80))
        b = richting(0.0, math.radians(36))
        D = cam.D
        onder = D[..., 1] < 0
        Dm = D.copy()
        Dm[..., 1] = np.abs(Dm[..., 1])
        # golfjes in de reflectie
        afst = CAM_H / np.maximum(-D[..., 1], 1e-3)
        Dm[..., 0] += onder * 0.012 * np.sin(afst * 0.9 + t * 1.6 + D[..., 0] * 30) / (1 + afst * 0.05)
        Dm[..., 1] += onder * 0.006 * np.sin(afst * 1.7 - t * 1.1)
        Dm /= np.linalg.norm(Dm, axis=-1, keepdims=True)
        puin = kf(self.puin, t)
        img = hemel(Dm, b, d, cam.pix, t, puin=puin)

        # omgevingslicht uit de lucht (wordt oranje bij puin)
        omg = np.array([0.03, 0.04, 0.07]) + puin * np.array([0.10, 0.045, 0.015])

        # zee
        fres = 0.25 + 0.55 * np.exp(-np.maximum(-D[..., 1], 0) * 8)
        zee = img * fres[..., None] * np.array([0.8, 0.9, 1.0]) + omg * 0.3
        # strand dichtbij, zeelijn schuift op met het getij
        kustlijn = kf(self.getij, t) + 0.8 * np.sin(D[..., 0] * 12 + t * 1.3)
        land = onder & (afst < kustlijn)
        nat = onder & (np.abs(afst - kustlijn) < 0.25 + 0.02 * kustlijn)
        zand = (0.035 + 0.03 * sample_tex(RUIS2, D[..., 0] * 3, np.clip(-D[..., 1] * 4, 0, 1)))[..., None] * \
            np.array([1.0, 0.9, 0.75]) + omg * 0.5
        img = np.where(onder[..., None], zee, img)
        img = np.where(land[..., None], zand, img)
        img = np.where(nat[..., None], img * 0.4 + np.array([0.22, 0.25, 0.3]) * (0.5 + puin), img)
        # landtong aan de horizon
        az = np.arctan2(D[..., 0], D[..., 2])
        el = np.arcsin(np.clip(D[..., 1], -1, 1))
        profiel = (0.035 * np.clip(-az * 2.5 - 0.15, 0, 1) * (0.7 + 0.3 * np.sin(az * 23))
                   + 0.012 * np.clip(az * 3 - 0.6, 0, 1))
        heuvel = (el >= 0) & (el < profiel)
        img = np.where(heuvel[..., None], np.array([0.012, 0.014, 0.022]) + omg * 0.15, img)

        if puin > 0.01:
            hor = np.exp(-np.abs(el) / 0.10) * (D[..., 1] > -0.02)
            img += (hor * puin * 0.9)[..., None] * np.array([1.0, 0.45, 0.12])
        flits = kf(self.flits, t)
        img = img * (1 + flits * 3) + flits * np.array([1.0, 0.85, 0.7]) * 2.5
        out = tonemap(img, 1.35)

        # mensen
        bx, by = cam.projecteer(b * 1e6)
        zweef = kf(self.zweef, t)
        rand = tuple(float(c) for c in np.clip((np.array([90, 105, 140]) + puin * np.array([170, 80, 10])), 0, 255))
        lijst = []
        for m in MENSEN:
            hoog = zweef * m['zweef'] * 2.2 + zweef * 0.15 * math.sin(t * 1.5 + m['fase'])
            P = np.array([m['x'], hoog - CAM_H, m['z']])
            voet = cam.projecteer(P)
            kop = cam.projecteer(P + np.array([0, m['h'], 0]))
            if not voet or not kop:
                continue
            hpx = voet[1] - kop[1]
            v = np.array([bx - voet[0], by - kop[1]]); v /= np.linalg.norm(v) + 1e-9
            tilt = zweef * m['draai'] * 0.9 + 0.025 * math.sin(t * 0.7 + m['fase'])
            lijst.append((voet[0], voet[1], hpx, tilt, m['pose'], v, m['h'] < 1.3))
        out = teken_mensen(out, lijst, rand, (bx, by))
        if puin > 0.05:
            out = puinstromen(out, t, puin, (bx, by))
        return out

    def frame(self, i):
        t = i / FPS
        if t >= self.eind:
            return np.zeros((RH, RW, 3), np.uint8)
        if t < self.cut1:
            f = self.ruimte(t, kf(self.d_held, t, True), kf(self.schijf, t))
        elif t < self.cut2:
            f = self.telescoop(t)
        elif t < self.cut3:
            f = self.kust(t)
        else:
            # scène 3: iemand die de rand van het gat nadert
            p = (t - self.cut3) / (self.eind - self.cut3)
            hpx = 150 - 70 * p
            f = self.ruimte(t, 7.0, 0.0, persoon=(RW * 0.5 + 50 * (1 - p), RH * 0.88 - 230 * p, hpx, 0.25 + 0.15 * p))
        # zachte overgangen bij scènewissels
        for c in (self.cut1, self.cut2, self.cut3, self.eind):
            if abs(t - c) < 0.35:
                f = (f.astype(np.float32) * (abs(t - c) / 0.35)).astype(np.uint8)
        s = kf(self.schud, t)
        if s > 0.2 and self.cut2 <= t < self.cut3:
            r = np.random.default_rng(i)
            f = np.roll(f, (int(r.normal() * s), int(r.normal() * s)), (0, 1))
        return f


# ---------------- tekst (ASS) ----------------

def at(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'


def getal(v, dec=0):
    return f'{v:,.{dec}f}'


def maak_ass(film, pad):
    T = film.T
    s = lambda i: T[i][0]
    e = lambda i: T[i][1]
    kop = (
        '[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
        'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
        'MarginL, MarginR, MarginV, Encoding\n'
        'Style: Zin,Caladea,58,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,-1,0,0,100,100,0,0,1,6,2,5,110,110,0,1\n'
        'Style: Titel,Caladea,80,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,0,0,1,6,2,5,100,100,0,1\n'
        'Style: Label,Inter Display SemiBold,24,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,4,0,1,4,2,7,0,0,0,1\n'
        'Style: Getal,Caladea,88,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,0,0,1,6,2,7,0,0,0,1\n'
        'Style: Klein,Inter Display,22,&H00D8D8D8,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,3,0,1,4,2,7,0,0,0,1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    r = [f'Dialogue: 2,{at(0.2)},{at(e(0) + 0.6)},Titel,,0,0,0,,{{\\pos(540,560)\\fad(500,400)\\blur6}}{REGELS[0][0]}']
    for i in range(1, len(REGELS)):
        r.append(f'Dialogue: 1,{at(s(i) - 0.05)},{at(e(i) + 0.3)},Zin,,0,0,0,,'
                 f'{{\\pos(540,1290)\\fad(250,250)\\blur7}}{REGELS[i][0]}')

    def teller(van, tot, label, sub, fn):
        x, y = 74, 1040
        r.append(f'Dialogue: 1,{at(van)},{at(tot)},Label,,0,0,0,,{{\\pos({x},{y})\\fad(300,300)}}{label.upper()}')
        if sub:
            r.append(f'Dialogue: 1,{at(van)},{at(tot)},Klein,,0,0,0,,{{\\pos({x},{y + 140})\\fad(300,300)}}{sub.upper()}')
        t, stap = van, 1 / 15
        while t < tot - 1e-6:
            fad = '\\fad(300,0)' if t == van else ''
            r.append(f'Dialogue: 1,{at(t)},{at(min(t + stap, tot))},Getal,,0,0,0,,{{\\pos({x},{y + 32}){fad}\\blur5}}{fn(t)}')
            t += stap

    lin = lambda a, b, t0, t1: (lambda t: a + (b - a) * smooth((t - t0) / (t1 - t0)))
    logi = lambda a, b, t0, t1: (lambda t: math.exp(math.log(a) + (math.log(b) - math.log(a)) * smooth((t - t0) / (t1 - t0))))
    d = film.afstand

    teller(s(2), e(2) + 0.4, 'Light travel time', 'to reach Earth', lambda t: '13,200,000,000 years')
    m = logi(1, 4e7, s(3), s(3) + 1.6)
    teller(s(3), e(3) + 0.4, 'Mass', 'compared to our Sun', lambda t: getal(m(t)) + ' Suns')
    teller(s(4), e(4) + 0.4, 'Event horizon', 'radius', lambda t: '118,000,000 km')
    ly = logi(3.2e10, 1, s(5) + 0.3, film.cut1)
    teller(s(5), film.cut1 + 0.1, 'Distance', 'from Earth', lambda t: getal(ly(t)) + (' light-year' if ly(t) < 1.5 else ' light-years'))
    teller(s(6), e(7) + 0.4, 'Distance', 'from Earth', lambda t: '1 light-year')
    teller(s(8), e(8) + 0.4, 'Distance', 'from Earth', lambda t: getal(d(t) * AU / 1e3) + ' km')
    teller(s(9), e(9) + 0.4, 'Our speed', 'toward the black hole', lambda t: getal(snelheid_kms(d(t))) + ' km/s')
    teller(s(10), e(11) + 0.4, 'Tides', "compared to the Moon's", lambda t: getal(getij_x_maan(d(t)), 1 if getij_x_maan(d(t)) < 10 else 0) + '×')
    teller(s(12), e(12) + 0.4, 'Shadow width', 'in our sky', lambda t: f'{math.degrees(2 * schaduw_rad(d(t))):.0f}°')
    teller(s(13), e(13) + 0.3, 'Gravity', 'on the near side of Earth', lambda t: f'{zwaartekracht_pct(d(t)):.0f}%')
    teller(s(15), e(15) + 0.4, 'Stretch on your body', 'at the event horizon', lambda t: '0.0000012 g')

    eind = film.eind
    r.append(f'Dialogue: 3,{at(eind)},{at(film.totaal)},Titel,,0,0,0,,{{\\pos(540,900)\\fad(700,0)}}{REGELS[0][0]}')
    r.append(f'Dialogue: 3,{at(eind + 0.7)},{at(film.totaal)},Klein,,0,0,0,,{{\\an8\\pos(540,1010)\\fad(700,0)}}'
             'UHZ1 · ~40 MILLION SOLAR MASSES · VALUES ARE ESTIMATES')
    Path(pad).write_text(kop + '\n'.join(r) + '\n', encoding='utf-8')


# ---------------- geluid ----------------

def geluid(film, stem_wav, pad):
    ruw = Path(pad).with_name('mix-ruw.wav')
    d = film.totaal
    e14 = film.T[14][1]
    eind = film.eind
    drone = (f"0.22*sin(2*PI*55*t)*(0.5+0.5*min(t/{eind},1))*lt(t,{eind})"
             f"+0.12*sin(2*PI*82.4*t+sin(2*PI*0.2*t))*min(t/{eind},1)*lt(t,{eind})"
             f"+0.07*sin(2*PI*164.8*t)*(0.5+0.5*sin(2*PI*0.05*t))*lt(t,{eind})"
             f"+0.5*sin(2*PI*(38-8*(t-{e14 - 1.2}))*t)*exp(-abs(t-{e14 - 0.2})*1.3)"
             f"+0.08*sin(2*PI*220*t)*exp(-(t-{eind})*0.5)*gte(t,{eind})")
    subprocess.run([
        'ffmpeg', '-y', '-loglevel', 'error',
        '-f', 'lavfi', '-i', f"aevalsrc='{drone}':s=48000:d={d}",
        '-f', 'lavfi', '-i', f'anoisesrc=color=brown:amplitude=0.5:d={d}:r=48000',
        '-i', str(stem_wav),
        '-filter_complex',
        f"[1]lowpass=f=140,volume='0.04+0.8*pow(min(t/{e14},1),4)*lt(t,{e14 + 1})':eval=frame[r];"
        f"[0][r]amix=inputs=2:normalize=0,aecho=0.8:0.6:140|300:0.3|0.18,volume=0.45[muz];"
        f"[2]aresample=48000,highpass=f=70,acompressor=threshold=0.1:ratio=3,aecho=0.8:0.4:40:0.08,volume=1.6[stem];"
        f"[muz][stem]amix=inputs=2:normalize=0,afade=t=in:d=1,afade=t=out:st={d - 1.2}:d=1.2",
        '-ac', '2', '-t', str(d), str(ruw)], check=True)
    # Twee-pass normaliseren naar -14 LUFS (in één pass kwam dit uit op -15)
    from shorts import luidheid_filter
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(ruw),
                    '-af', luidheid_filter(ruw, compressor=False), '-ar', '48000', str(pad)], check=True)


# ---------------- render ----------------
_film = None


def _init(tijden, totaal):
    global _film
    _film = Film(tijden, totaal)


def _render(i):
    return _film.frame(i).tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proef', action='store_true', help='snel: 12 fps, alleen beeld-check')
    ap.add_argument('--stem', default='af_heart')
    ap.add_argument('--stills', action='store_true', help='alleen losse beelden per regel')
    a = ap.parse_args()
    UIT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        print('Voice-over maken...')
        stem_wav, tijden, totaal = maak_stem(tmp, a.stem)
        film = Film(tijden, totaal)
        print(f'  lengte: {totaal:.1f}s')
        if a.stills:
            for i, (t0, t1) in enumerate(tijden):
                tm = (t0 + t1) / 2
                Image.fromarray(film.frame(int(tm * FPS))).save(UIT / f'still-{i:02d}.png')
            print('stills klaar')
            return
        ass = Path(tmp) / 'tekst.ass'
        maak_ass(film, ass)
        wav = Path(tmp) / 'mix.wav'
        geluid(film, stem_wav, wav)
        fps = 12 if a.proef else FPS
        n = int(totaal * FPS)
        idx = list(range(0, n, FPS // fps))
        uit = UIT / ('uhz1-proef.mp4' if a.proef else 'uhz1.mp4')
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{RW}x{RH}',
               '-r', str(fps), '-i', '-', '-i', str(wav),
               '-filter_complex', f'[0:v]scale={W}:{H}:flags=lanczos,ass={ass}[v]', '-map', '[v]', '-map', '1:a',
               '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS),
               '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', str(uit)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        print(f'Renderen: {len(idx)} beelden...')
        with Pool(4, initializer=_init, initargs=(tijden, totaal)) as pool:
            for k, buf in enumerate(pool.imap(_render, idx, chunksize=4)):
                proc.stdin.write(buf)
                if k % (fps * 5) == 0:
                    print(f'  {k / fps:5.1f}s / {totaal:.0f}s', flush=True)
        proc.stdin.close()
        if proc.wait() != 0:
            sys.exit('ffmpeg mislukt')
    print(f'✓ klaar: {uit}')


if __name__ == '__main__':
    main()
