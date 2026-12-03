#!/usr/bin/env python3
"""
'Wat als...?'-video's: scenario (JSON) -> verticale video met live teller,
filmische ondertitels, titel- en eindkaart en sfeergeluid.

  python3 shorts/watals.py shorts/scenarios/zwart-gat.json

Achtergrond: een eigen video ("achtergrond": "pad/naar/video.mp4")
of een ingebouwde simulatie ("achtergrond": "zwartgat").
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

W, H = 1080, 1920
RW, RH = 540, 960          # interne renderresolutie voor simulaties
FPS = 30
UIT = Path(__file__).parent / 'uit'


# ---------- keyframes ----------

def kf(keys, t, log=False):
    """Interpoleer [[t, waarde], ...] op tijd t (lineair of logaritmisch)."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 1
            f = f * f * (3 - 2 * f)  # zachte overgang
            if log and v0 > 0 and v1 > 0:
                return math.exp(math.log(v0) + (math.log(v1) - math.log(v0)) * f)
            return v0 + (v1 - v0) * f
    return keys[-1][1]


# ---------- ingebouwde simulatie: zwart gat ----------

def sterrenveld(rng, w, h):
    img = np.zeros((h, w, 3), np.float32)
    # nevel: zachte gekleurde ruis (klein genereren, vloeiend opschalen en vervagen)
    from PIL import Image, ImageFilter
    for kleur, grof in (((0.30, 0.10, 0.40), 10), ((0.05, 0.14, 0.34), 6), ((0.25, 0.12, 0.05), 16)):
        klein = (rng.random((h // (grof * 6), w // (grof * 6))) * 255).astype(np.uint8)
        groot = Image.fromarray(klein).resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(grof * 3))
        ruis = np.asarray(groot, np.float32) / 255
        img += (np.clip(ruis - 0.35, 0, 1) ** 2 * 3)[..., None] * np.array(kleur, np.float32)
    n = int(w * h * 0.0025)
    ys, xs = rng.integers(0, h, n), rng.integers(0, w, n)
    helder = rng.random(n) ** 6 * 2.5 + 0.15
    tint = np.stack([1 - rng.random(n) * 0.25, np.ones(n) * 0.95, 0.8 + rng.random(n) * 0.2], 1)
    img[ys, xs] += helder[:, None] * tint
    return img


class ZwartGat:
    """Valt richting een zwart gat. 'nabijheid' 0 (ver) .. 1 (horizon)."""

    def __init__(self, scenario):
        rng = np.random.default_rng(7)
        self.bg = sterrenveld(rng, RW * 2, RH * 2)
        self.nabij = scenario.get('nabijheid', [[0, 0], [scenario['duur'], 1]])
        yy, xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
        self.cx, self.cy = RW / 2, RH * 0.40
        self.dx, self.dy = xx - self.cx, yy - self.cy
        self.d = np.sqrt(self.dx ** 2 + self.dy ** 2) + 1e-3
        self.theta = np.arctan2(self.dy, self.dx)

    def frame(self, t):
        p = kf(self.nabij, t)
        # schijnbare grootte van de schaduw groeit sneller naarmate je dichterbij komt
        rs = 6 + 330 * p ** 2.2
        # lenswerking: sterren schuiven weg van het centrum
        buig = (rs * 1.6) ** 2 / self.d
        bron_d = self.d + buig
        draai = t * 0.01
        sx = (self.cx * 2 + np.cos(self.theta + draai) * bron_d).astype(np.int64) % (RW * 2)
        sy = (self.cy * 2 + np.sin(self.theta + draai) * bron_d).astype(np.int64) % (RH * 2)
        img = self.bg[sy, sx].copy()

        # accretieschijf (gekanteld) en de 'boog' erboven door lichtbuiging
        tilt = 0.22
        rx, ry = self.dx, self.dy / tilt
        rd = np.sqrt(rx ** 2 + ry ** 2)
        ang = np.arctan2(ry, rx)
        binnen, buiten = rs * 1.5, rs * 4.2
        band = np.clip((rd - binnen) / (buiten - binnen), 0, 1)
        schijf = (rd > binnen) * (rd < buiten) * (1 - band) ** 1.6
        golf = 0.75 + 0.25 * np.sin(ang * 9 - t * 3.2 + rd * 0.05) * np.sin(ang * 4 + t * 1.7)
        doppler = 1.0 + 0.55 * np.cos(ang + 0.3)           # één kant helderder
        schijf = schijf * golf * doppler
        boog = np.exp(-((self.d - rs * 1.35) / (rs * 0.22 + 1)) ** 2) * (self.dy < rs * 0.2) * 1.4
        ring = np.exp(-((self.d - rs * 1.02) / (rs * 0.05 + 0.8)) ** 2) * 2.2
        gloed = schijf + boog * (0.6 + 0.4 * np.sin(self.theta * 6 - t * 2) ** 2) + ring
        kleur = np.array([1.0, 0.55, 0.18], np.float32)
        img += gloed[..., None] * kleur + (gloed ** 2)[..., None] * np.array([0.4, 0.4, 0.35], np.float32)

        # schaduw (alleen het deel van de schijf vóór het gat blijft zichtbaar)
        voor = (self.dy > 0) * schijf
        schaduw = self.d < rs
        img[schaduw] = (voor[schaduw, None] * kleur) * 0.9

        # vignet + filmische tonemapping
        vig = 1 - 0.45 * (self.d / (RH * 0.75)) ** 2
        img *= np.clip(vig, 0.3, 1)[..., None]
        img = 1 - np.exp(-img * 1.3)
        return (np.clip(img, 0, 1) * 255).astype(np.uint8)


SIMULATIES = {'zwartgat': ZwartGat}


# ---------- tekst (ASS) ----------

def at(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'


def fmt_getal(v, dec):
    s = f'{v:,.{dec}f}'
    return s.replace(',', 'X').replace('.', ',').replace('X', '.')  # Nederlandse notatie


def maak_ass(sc, pad):
    dur = sc['duur']
    kop = (
        '[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
        'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
        'MarginL, MarginR, MarginV, Encoding\n'
        'Style: Zin,Caladea,62,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,-1,0,0,100,100,0,0,1,6,2,5,90,90,0,1\n'
        'Style: Titel,Caladea,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,0,3,5,90,90,0,1\n'
        'Style: Label,Inter Display SemiBold,24,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,4,0,1,4,2,7,0,0,0,1\n'
        'Style: Getal,Caladea,96,&H00FFFFFF,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,0,0,1,6,2,7,0,0,0,1\n'
        'Style: Klein,Inter Display,22,&H00D8D8D8,&H00FFFFFF,&H50000000,&H96000000,0,0,0,0,100,100,3,0,1,4,2,7,0,0,0,1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    r = []
    titel_tot = sc.get('titel_tot', 2.8)
    r.append(f'Dialogue: 2,{at(0)},{at(titel_tot)},Titel,,0,0,0,,{{\\pos(540,560)\\fad(400,500)}}{sc["titel"]}')

    for b in sc['zinnen']:
        r.append(f'Dialogue: 1,{at(b["van"])},{at(b["tot"])},Zin,,0,0,0,,{{\\pos(540,1250)\\fad(350,350)\\blur8}}{b["tekst"]}')

    # tellers: elke 1/15 s een nieuwe waarde
    for tl in sc.get('tellers', []):
        x, y = 70, tl.get('y', 1000)
        stap = 1 / 15
        t = tl['van']
        r.append(f'Dialogue: 1,{at(tl["van"])},{at(tl["tot"])},Label,,0,0,0,,'
                 f'{{\\pos({x},{y})\\fad(300,300)}}{tl["label"].upper()}')
        if tl.get('sub'):
            r.append(f'Dialogue: 1,{at(tl["van"])},{at(tl["tot"])},Klein,,0,0,0,,'
                     f'{{\\pos({x},{y + 150})\\fad(300,300)}}{tl["sub"].upper()}')
        while t < tl['tot'] - 1e-6:
            v = kf(tl['waarden'], t, tl.get('log', False))
            tekst = tl.get('vast') or (fmt_getal(v, tl.get('decimalen', 0)) + tl.get('eenheid', ''))
            fad = '\\fad(300,0)' if t == tl['van'] else ''
            r.append(f'Dialogue: 1,{at(t)},{at(min(t + stap, tl["tot"]))},Getal,,0,0,0,,{{\\pos({x},{y + 34}){fad}\\blur6}}{tekst}')
            t += stap

    # eindkaart
    eind = sc.get('eindkaart_van', dur - 4)
    r.append(f'Dialogue: 3,{at(eind)},{at(dur)},Titel,,0,0,0,,{{\\pos(540,900)\\fad(600,0)}}{sc["titel"]}')
    if sc.get('slotregel'):
        r.append(f'Dialogue: 3,{at(eind + 0.6)},{at(dur)},Klein,,0,0,0,,'
                 f'{{\\an8\\pos(540,990)\\fad(600,0)}}{sc["slotregel"].upper()}')
    Path(pad).write_text(kop + '\n'.join(r) + '\n', encoding='utf-8')


# ---------- geluid ----------

def sfeergeluid(sc, pad):
    """Donkere drone die aanzwelt, met een lage rommel die groeit naar het einde."""
    d = sc['duur']
    eind = sc.get('eindkaart_van', d - 4)
    expr = (f"0.30*sin(2*PI*55*t)*(0.4+0.6*t/{eind})*lt(t,{eind})"
            f"+0.18*sin(2*PI*82.4*t+sin(2*PI*0.2*t))*(t/{eind})*lt(t,{eind})"
            f"+0.12*sin(2*PI*110*t)*0.5*(1+sin(2*PI*0.07*t))*lt(t,{eind})"
            f"+0.10*sin(2*PI*220*t)*exp(-(t-{eind})*0.6)*gte(t,{eind})")
    subprocess.run([
        'ffmpeg', '-y', '-loglevel', 'error',
        '-f', 'lavfi', '-i', f"aevalsrc='{expr}':s=48000:d={d}",
        '-f', 'lavfi', '-i', f'anoisesrc=color=brown:amplitude=0.6:d={d}:r=48000',
        '-filter_complex',
        f"[1]lowpass=f=120,volume='0.05+0.9*pow(min(t/{eind},1),3)*lt(t,{eind})':eval=frame[r];"
        f"[0][r]amix=inputs=2:normalize=0,aecho=0.8:0.7:120|260:0.35|0.2,"
        f"afade=t=in:d=1.5,afade=t=out:st={d - 1.5}:d=1.5,loudnorm=I=-16:TP=-1.5",
        '-ac', '2', str(pad)], check=True)


# ---------- samenvoegen ----------

def render(scenario_pad):
    sc = json.loads(Path(scenario_pad).read_text(encoding='utf-8'))
    d = sc['duur']
    UIT.mkdir(exist_ok=True)
    uit = UIT / (Path(scenario_pad).stem + '.mp4')
    eind = sc.get('eindkaart_van', d - 4)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ass, wav = tmp / 'tekst.ass', tmp / 'geluid.wav'
        maak_ass(sc, ass)
        sfeergeluid(sc, wav)

        ach = sc.get('achtergrond', 'zwartgat')
        # eindkaart: naar zwart; schudden naar het eind
        fx = (f"fade=t=out:st={eind - 0.8}:d=0.8,"
              f"ass={ass}")
        if ach in SIMULATIES:
            sim = SIMULATIES[ach](sc)
            beeld_in = ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{RW}x{RH}', '-r', str(FPS), '-i', '-']
            schaal = f'scale={W}:{H}:flags=lanczos,'
        else:
            sim = None
            beeld_in = ['-stream_loop', '-1', '-i', ach]
            schaal = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},'
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', *beeld_in, '-i', str(wav),
               '-filter_complex', f'[0:v]{schaal}{fx}[v]', '-map', '[v]', '-map', '1:a',
               '-t', str(d), '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
               '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(uit)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if sim else None)
        if sim:
            n = int(d * FPS)
            schud = sc.get('schudden', [[0, 0], [d, 0]])
            rng = np.random.default_rng(1)
            for i in range(n):
                t = i / FPS
                f = sim.frame(t)
                s = kf(schud, t)
                if s > 0.2:
                    f = np.roll(f, (int(rng.normal() * s), int(rng.normal() * s)), (0, 1))
                proc.stdin.write(f.tobytes())
                if i % (FPS * 5) == 0:
                    print(f'  {t:4.0f}s / {d}s', flush=True)
            proc.stdin.close()
        if proc.wait() != 0:
            sys.exit('Renderen mislukt')
    print(f'✓ klaar: {uit}')
    return uit


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    render(sys.argv[1])
