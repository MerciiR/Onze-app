#!/usr/bin/env python3
"""
"What if Petryk was your pet?" – 3D-Short over de konijn-meme.

  python3 shorts/petryk/petryk.py            # volledige video (enkele minuten renderen)
  python3 shorts/petryk/petryk.py --stills   # één beeld per scène, snel controleren
  python3 shorts/petryk/petryk.py --proef    # hele video op 10 fps, sneller

Beeld: three.js in een headless browser (scene.html + render.js).
Stem: Kokoro (stem.py). Muziek en geluidseffecten: zelf gesynthetiseerd hieronder.
Benodigd: ffmpeg, node + playwright, npm install (in deze map), pip install kokoro-onnx soundfile huggingface_hub
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
UIT = HIER.parent / 'uit'
W, H, FPS = 1080, 1920, 30
SR = 48000

# (scène, ondertitel, uitgesproken tekst of None = zelfde als ondertitel)
REGELS = [
    ('titel',   'What if Petryk was your pet?', 'What if Petrik was your pet?'),
    ('thuis',   'Day one. You bring him home and offer him a cabbage.', None),
    ('roep',    'Petryk.', 'Petrik.'),
    ('negeer',  "He doesn't even blink.", None),
    ('dag30',   "Day thirty. You've said his name four thousand times.", None),
    ('goud',    'So you buy him a cabbage made of solid gold.', None),
    ('goud2',   'He stares at the wall instead.', None),
    ('feest',   'You throw him a surprise birthday party.', None),
    ('feest2',  'Zero reaction. Not even for the hat.', None),
    ('vuur',    'The kitchen catches fire.', None),
    ('vuur2',   'Petryk does not care about the kitchen.', 'Petrik does not care about the kitchen.'),
    ('meteoor', 'A meteor is about to hit your house.', None),
    ('meteoor2', 'Petryk has seen worse.', 'Petrik has seen worse.'),
    ('jaar10',  'Year ten. One million Petryks later…', 'Year ten. One million Petriks later...'),
    ('opgeven', 'You finally give up, and turn around.', None),
    ('eten',    "That's when he eats the cabbage.", None),
]
PAUZE_VOOR = {'roep': 0.5, 'negeer': 0.9, 'dag30': 0.4, 'goud2': 0.5, 'feest2': 0.6, 'vuur2': 0.5,
              'meteoor2': 0.8, 'jaar10': 0.9, 'eten': 1.1}
EIND_KAART = 4.0   # seconden eindkaart
NA_ETEN = 3.2      # knabbelen na de laatste zin, voor de eindkaart


def laad_roep(pad):
    """Eigen 'Petryk!'-opname (wav), mono 48 kHz."""
    import soundfile as sf
    x, sr = sf.read(pad, dtype='float32')
    if x.ndim > 1:
        x = x.mean(1)
    if sr != SR:
        x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x).astype(np.float32)
    return x


def maak_stem(tmp, stem_naam, roep=None):
    import soundfile as sf
    from stem import spreek
    stukken, tijden, t = [], [], 0.5
    for scene, tekst, uitspraak in REGELS:
        t += PAUZE_VOOR.get(scene, 0)
        # "Petryk." fluisterend en langzaam, zoals in de meme
        snel = 0.8 if scene == 'roep' else 0.95
        s, sr = spreek(uitspraak or tekst, stem=stem_naam, snelheid=snel)
        s = np.interp(np.arange(0, len(s), sr / SR), np.arange(len(s)), s).astype(np.float32)  # → 48 kHz
        if scene == 'roep':
            s *= 0.55
        tijden.append((t, t + len(s) / SR))   # timing blijft die van de stem, ook met eigen opname
        if scene == 'roep' and roep is not None:
            doel = np.sqrt(np.mean(s ** 2)) / 0.55   # zo hard als de verteller
            r = roep * (doel / (np.sqrt(np.mean(roep[np.abs(roep) > 0.02] ** 2)) + 1e-9))
            stukken.append((t, r))
            stukken.append((t + len(s) / SR + 0.25, r))   # en nog een keer, zoals in de meme
        else:
            stukken.append((t, s))
        t += len(s) / SR + 0.35
    eind = tijden[-1][1] + NA_ETEN
    totaal = eind + EIND_KAART
    audio = np.zeros(int(totaal * SR) + SR, np.float32)
    for start, s in stukken:
        i = int(start * SR)
        audio[i:i + len(s)] += s
    pad = Path(tmp) / 'stem.wav'
    sf.write(pad, audio, SR)
    return pad, tijden, eind, totaal


def tijdlijn(tijden, eind, totaal):
    scenes = {REGELS[i][0]: {'van': a, 'tot': b} for i, (a, b) in enumerate(tijden)}
    return {'fps': FPS, 'totaal': totaal, 'eind': eind, 'scenes': scenes}


# ---------------- tekst in beeld ----------------

def at(t):
    t = max(0, t)
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def petryk_teller(tl):
    """Hoe vaak je 'Petryk' hebt gezegd, als functie van de tijd."""
    S = tl['scenes']
    punten = [(S['roep']['van'], 0), (S['roep']['tot'], 1), (S['dag30']['van'], 1), (S['dag30']['van'] + 1.6, 4000),
              (S['goud']['van'], 4000), (S['jaar10']['van'], 180000), (S['jaar10']['van'] + 2.2, 1000000)]

    def f(t):
        if t <= punten[0][0]:
            return 0
        for (t0, a), (t1, b) in zip(punten, punten[1:]):
            if t <= t1:
                x = smooth((t - t0) / max(t1 - t0, 1e-6))
                if a > 0 and b > a * 2:   # grote sprongen: logaritmisch, voelt als optellen
                    return int(round(math.exp(math.log(a) + (math.log(b) - math.log(a)) * x)))
                return int(round(a + (b - a) * x))
        return punten[-1][1]
    return f


def maak_ass(tl, pad):
    S = tl['scenes']
    kop = (
        '[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
        'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
        'MarginL, MarginR, MarginV, Encoding\n'
        'Style: Zin,Inter Display,64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,5,90,90,0,1\n'
        'Style: Titel,Inter Display,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,4,5,80,80,0,1\n'
        'Style: Label,Inter Display,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,3,0,1,4,2,8,0,0,0,1\n'
        'Style: Getal,Inter Display,96,&H0040D8FF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,8,0,0,0,1\n'
        'Style: Klein,Inter Display,34,&H00E0E0E0,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,4,2,8,0,0,0,1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    r = []
    titel = REGELS[0][1]
    r.append(f'Dialogue: 2,{at(0.15)},{at(S["titel"]["tot"] + 0.7)},Titel,,0,0,0,,'
             f'{{\\pos(540,520)\\fad(300,300)\\t(0,350,\\fscx108\\fscy108)\\t(350,700,\\fscx100\\fscy100)}}{titel}')
    for scene, tekst, _ in REGELS[1:]:
        a, b = S[scene]['van'], S[scene]['tot']
        pop = '\\fscx85\\fscy85\\t(0,120,\\fscx100\\fscy100)'
        groot = '\\fs110' if scene == 'roep' else ''
        r.append(f'Dialogue: 1,{at(a - 0.05)},{at(b + 0.3)},Zin,,0,0,0,,{{\\pos(540,1430)\\fad(80,200){pop}{groot}}}{tekst}')

    # de teller loopt mee vanaf het eerste "Petryk" tot de eindkaart
    f = petryk_teller(tl)
    van, tot = S['roep']['van'], tl['eind']
    r.append(f'Dialogue: 1,{at(van)},{at(tot)},Label,,0,0,0,,{{\\pos(540,150)\\fad(300,300)}}TIMES YOU SAID "PETRYK"')
    t, stap, vorige = van, 1 / 15, None
    while t < tot - 1e-6:
        n = f'{f(t):,}'
        if n != vorige or True:
            r.append(f'Dialogue: 1,{at(t)},{at(min(t + stap, tot))},Getal,,0,0,0,,{{\\pos(540,196)}}{n}')
        vorige = n
        t += stap
    # kleine reactie-meter onder de teller
    omslag = S['eten']['van'] + 0.6
    r.append(f'Dialogue: 1,{at(van)},{at(omslag)},Klein,,0,0,0,,{{\\pos(540,318)\\fad(300,0)}}Times Petryk reacted:  0')
    r.append(f'Dialogue: 2,{at(omslag)},{at(tot)},Klein,,0,0,0,,'
             f'{{\\pos(540,318)\\1c&H0040D8FF&}}Times Petryk reacted:  1 (for the cabbage)')

    eind, tot_all = tl['eind'], tl['totaal']
    r.append(f'Dialogue: 3,{at(eind)},{at(tot_all)},Titel,,0,0,0,,{{\\pos(540,820)\\fad(500,0)}}Petryk.')
    r.append(f'Dialogue: 3,{at(eind + 0.6)},{at(tot_all)},Zin,,0,0,0,,{{\\pos(540,960)\\fad(400,0)\\fs52}}'
             'Tag someone who ignores you like this.')
    Path(pad).write_text(kop + '\n'.join(r) + '\n', encoding='utf-8')


# ---------------- muziek en geluid ----------------

def toon(freq, dur, sr=SR, verval=6.0, boventonen=(1, 0.5, 0.25)):
    t = np.arange(int(dur * sr)) / sr
    golf = sum(a * np.sin(2 * np.pi * freq * (k + 1) * t) for k, a in enumerate(boventonen))
    env = np.exp(-t * verval) * np.minimum(t / 0.004, 1)
    return (golf * env).astype(np.float32)


def leg(buf, s, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    n = min(len(s), len(buf) - i)
    buf[i:i + n] += s[:n] * gain


def nootfreq(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def maak_geluid(tl, stem_wav, pad, roep=None):
    import soundfile as sf
    S, totaal = tl['scenes'], tl['totaal']
    n = int(totaal * SR) + SR
    muz = np.zeros(n, np.float32)
    sfx = np.zeros(n, np.float32)
    rng = np.random.default_rng(7)

    # 1. Luchtig pizzicato-deuntje (C-groot), stopt bij het vuur, komt terug op het eind
    bpm = 112
    tel = 60 / bpm / 2
    melodie = [72, 76, 79, 76, 74, 77, 81, 77, 72, 76, 79, 84, 83, 79, 74, 71]
    bas = [48, 48, 53, 53, 48, 48, 55, 55]

    def deuntje(t0, t1, gain=1.0):
        k, t = 0, t0
        while t < t1:
            leg(muz, toon(nootfreq(melodie[k % 16]), 0.35, verval=9), t, 0.16 * gain)
            if k % 2 == 0:
                leg(muz, toon(nootfreq(bas[(k // 2) % 8]), 0.5, verval=5, boventonen=(1, 0.3)), t, 0.22 * gain)
            k += 1
            t += tel
    deuntje(0.0, S['vuur']['van'])
    # verjaardagsdeuntje (vrij, Happy Birthday is publiek domein) zachtjes tijdens het feest
    hb = [(67, 1), (67, 1), (69, 2), (67, 2), (72, 2), (71, 4)]
    t = S['feest']['van'] + 0.2
    for noot, lengte in hb:
        leg(muz, toon(nootfreq(noot + 12), 0.5, verval=4), t, 0.10)
        t += lengte * 0.17

    # 2. Dramatische drone vanaf het vuur tot na de meteoor
    a, b = S['vuur']['van'], S['meteoor2']['tot'] + 0.4
    t = np.arange(int((b - a) * SR)) / SR
    groei = np.minimum(t / (b - a), 1) ** 1.5
    drone = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 82.4 * t) + 0.4 * np.sin(2 * np.pi * 110.5 * t)) * (0.08 + 0.25 * groei)
    drone *= np.minimum(t / 0.4, 1) * np.minimum((b - a - t) / 0.15, 1)
    leg(muz, drone.astype(np.float32), a)

    # 3. Effecten
    def ruis(dur, laag=0.0):
        x = rng.normal(0, 1, int(dur * SR)).astype(np.float32)
        if laag:
            x = np.convolve(x, np.ones(int(laag)) / laag, 'same').astype(np.float32)
        return x
    # knetterend vuur
    v0, v1 = S['vuur']['van'], S['meteoor']['van'] + 0.5
    kn = ruis(v1 - v0, 30) * 0.12
    for _ in range(int((v1 - v0) * 18)):
        i = rng.integers(0, len(kn) - 2000)
        kn[i:i + 300] += rng.normal(0, 0.35, 300) * np.exp(-np.arange(300) / 60)
    kn *= np.minimum(np.arange(len(kn)) / SR / 0.5, 1)
    leg(sfx, kn, v0)
    # feest: toeter + confetti-plop
    tt = np.arange(int(0.5 * SR)) / SR
    toeter = (np.sign(np.sin(2 * np.pi * (330 + 60 * tt) * tt)) * np.exp(-tt * 3) * 0.12).astype(np.float32)
    leg(sfx, toeter, S['feest']['van'] + 0.05)
    leg(sfx, ruis(0.15) * np.exp(-np.arange(int(0.15 * SR)) / SR * 30) * 0.4, S['feest']['van'])
    # gouden kool: belletje
    for k, f0 in enumerate([1568, 2093, 2637]):
        leg(sfx, toon(f0, 1.2, verval=3, boventonen=(1, 0.2)), S['goud']['van'] + 0.9 + k * 0.08, 0.10)
    # meteoor: aanzwellend geraas, abrupt stil vóór "has seen worse"
    m0, m1 = S['meteoor']['van'], S['meteoor2']['van'] - 0.15
    r_ = ruis(m1 - m0, 8)
    r_ *= (np.linspace(0, 1, len(r_)) ** 2 * 0.5).astype(np.float32)
    leg(sfx, r_, m0)
    # "wiesj" naar jaar tien
    w0 = S['jaar10']['van'] - 0.7
    ww = ruis(0.7, 4) * np.sin(np.linspace(0, np.pi, int(0.7 * SR))).astype(np.float32) * 0.25
    leg(sfx, ww, w0)
    # knabbelen: korte krokante ruisjes, ritmisch
    e0 = S['eten']['van'] + 0.5
    for k in range(int((tl['eind'] - e0) / 0.16)):
        c = ruis(0.06) * np.exp(-np.arange(int(0.06 * SR)) / SR * 70)
        leg(sfx, c.astype(np.float32), e0 + k * 0.16 + rng.uniform(-0.02, 0.02), 0.35)

    # de roep komt terug op de eindkaart
    if roep is not None:
        leg(sfx, roep * (0.35 / (np.abs(roep).max() + 1e-9)), tl['eind'] + 0.25)

    # deuntje terug op de eindkaart
    deuntje(tl['eind'] - 0.3, totaal - 0.3, gain=0.9)

    # effecten zijn ruis: scherpste hoogtes eraf, anders schiet de AAC-encoder over (+4 dB pieken gemeten)
    for _ in range(3):
        sfx = np.convolve(sfx, np.array([0.25, 0.5, 0.25], np.float32), 'same').astype(np.float32)

    stem, sr = sf.read(stem_wav, dtype='float32')
    m = np.zeros(n, np.float32)
    m[:len(stem)] += stem * 1.0
    # muziek duiken onder de stem
    env = np.convolve(np.abs(m), np.ones(4800) / 4800, 'same')
    duik = 1 - 0.55 * np.minimum(env / 0.03, 1)
    mix = m + muz * duik + sfx
    fade = np.ones(n, np.float32)
    fl = int(0.8 * SR)
    eind_i = int(totaal * SR)
    fade[eind_i - fl:eind_i] = np.linspace(1, 0, fl)
    fade[eind_i:] = 0
    mix *= fade
    ruw = Path(pad).with_name('mix-ruw.wav')
    sf.write(ruw, np.stack([mix, mix], 1), SR)
    from shorts import luidheid_filter
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(ruw), '-af',
                    luidheid_filter(ruw, compressor=False) + ',alimiter=limit=0.84:attack=1:release=50:level=false',
                    '-ar', str(SR), str(pad)], check=True)


# ---------------- alles samen ----------------

def render_beeld(tl_pad, uit, fps, stills=None):
    cmd = ['node', str(HIER / 'render.js'), str(tl_pad), str(uit), str(fps)]
    if stills:
        cmd += ['--stills', ','.join(f'{t:.3f}' for t in stills)]
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--proef', action='store_true')
    ap.add_argument('--stem', default='bm_george')
    ap.add_argument('--roep', help="eigen 'Petryk!'-opname (wav) in plaats van de fluisterende verteller")
    ap.add_argument('--hergebruik', action='store_true', help='beeld niet opnieuw renderen, alleen tekst en geluid')
    a = ap.parse_args()
    UIT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        print('Voice-over maken...')
        roep = laad_roep(a.roep) if a.roep else None
        stem_wav, tijden, eind, totaal = maak_stem(tmp, a.stem, roep)
        tl = tijdlijn(tijden, eind, totaal)
        tl_pad = tmp / 'tijdlijn.json'
        tl_pad.write_text(json.dumps(tl))
        print(f'  lengte: {totaal:.1f}s')
        if a.stills:
            momenten = [(v['van'] + v['tot']) / 2 for v in tl['scenes'].values()] + [eind - 1, totaal - 1.5]
            render_beeld(tl_pad, UIT / 'petryk-still', 0, stills=momenten)
            print('stills klaar in', UIT)
            return
        fps = 10 if a.proef else FPS
        stil = UIT / ('petryk-beeld-proef.mp4' if a.proef else 'petryk-beeld.mp4')
        if a.hergebruik and stil.exists():
            print('  bestaand beeld hergebruiken:', stil.name)
        else:
            render_beeld(tl_pad, stil, fps)
        ass = tmp / 'tekst.ass'
        maak_ass(tl, ass)
        wav = tmp / 'mix.wav'
        maak_geluid(tl, stem_wav, wav, roep)
        uit = UIT / ('petryk-proef.mp4' if a.proef else 'petryk.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(stil), '-i', str(wav),
                        '-vf', f'ass={ass}', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium',
                        '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k',
                        '-movflags', '+faststart', '-shortest', str(uit)], check=True)
    print(f'✓ klaar: {uit}')


if __name__ == '__main__':
    main()
