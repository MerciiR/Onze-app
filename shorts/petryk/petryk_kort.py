#!/usr/bin/env python3
"""
Korte, snelle Petryk-video (± 15 s, geen verteller, loopt naadloos rond).

  python3 shorts/petryk/petryk_kort.py --roep shorts/input/petryk-roep.wav
  python3 shorts/petryk/petryk_kort.py --stills

Ritme: "Patrick!" → ramp (goud, feest, vuur, meteoor) → zijn onbewogen kop → … → je geeft op → hij eet de kool.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER)); sys.path.insert(0, str(HIER.parent))
import petryk as P  # noqa: E402

SR, FPS = P.SR, P.FPS
UIT = P.UIT

# scène: (van, tot). Niet-gebruikte scènes van de lange versie liggen ver buiten beeld.
TIJD = {
    'roep': (0.0, 1.35),
    'goud': (1.35, 2.75), 'goud2': (2.75, 3.4),
    'feest': (3.4, 4.8), 'feest2': (4.8, 5.45),
    'vuur': (5.45, 6.85), 'vuur2': (6.85, 7.5),
    'meteoor': (7.5, 9.3), 'meteoor2': (9.3, 10.9),
    'opgeven': (10.9, 12.0),
    'eten': (12.0, 15.2),
}
TOTAAL = 15.2
TEKST = {   # (scène, tekst, stijl)
    'roep': 'Your pet is Petryk.',
    'goud': 'Golden cabbage?',
    'feest': 'Surprise party?',
    'vuur': 'House on fire?',
    'meteoor': 'METEOR???',
    'meteoor2': '…',
    'opgeven': 'Fine. I give up.',
    'eten': 'The second you stop trying:',
}
# teller "times you said Petryk": springt bij elke ramp
TELLER = [(0.15, 1), (1.4, 46), (3.45, 1288), (5.5, 31406), (7.55, 412000), (9.0, 999999)]


def tijdlijn():
    scenes = {k: {'van': a, 'tot': b} for k, (a, b) in TIJD.items()}
    for k in ('titel', 'thuis', 'negeer', 'dag30'):
        scenes[k] = {'van': -20.0, 'tot': -19.0}
    scenes['jaar10'] = {'van': 999.0, 'tot': 1000.0}
    return {'fps': FPS, 'totaal': TOTAAL, 'eind': TOTAAL, 'scenes': scenes, 'kort': True}


def maak_ass(pad):
    at = P.at
    kop = (
        '[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
        'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
        'MarginL, MarginR, MarginV, Encoding\n'
        'Style: Zin,Inter Display,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,9,4,5,70,70,0,1\n'
        'Style: Label,Inter Display,32,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,3,0,1,4,2,8,0,0,0,1\n'
        'Style: Getal,Inter Display,104,&H0040D8FF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,8,3,8,0,0,0,1\n'
        'Style: Klein,Inter Display,38,&H00F0F0F0,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,4,2,8,0,0,0,1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    r = []
    for k, tekst in TEKST.items():
        a, b = TIJD[k]
        if k == 'eten':
            b = TOTAAL
        geel = '\\1c&H0040D8FF&' if k in ('meteoor', 'eten') else ''
        r.append(f'Dialogue: 1,{at(a + 0.03)},{at(b)},Zin,,0,0,0,,'
                 f'{{\\pos(540,1380)\\fscx70\\fscy70\\t(0,110,\\fscx106\\fscy106)\\t(110,200,\\fscx100\\fscy100){geel}}}{tekst}')
    # teller
    r.append(f'Dialogue: 1,{at(0.1)},{at(TOTAAL)},Label,,0,0,0,,{{\\pos(540,140)}}TIMES YOU SAID "PETRYK"')
    for (t0, n), (t1, _) in zip(TELLER, TELLER[1:] + [(TOTAAL, None)]):
        r.append(f'Dialogue: 1,{at(t0)},{at(t1)},Getal,,0,0,0,,'
                 f'{{\\pos(540,186)\\fscx125\\fscy125\\t(0,150,\\fscx100\\fscy100)}}{n:,}')
    omslag = TIJD['eten'][0] + 0.9
    r.append(f'Dialogue: 1,{at(0.1)},{at(omslag)},Klein,,0,0,0,,{{\\pos(540,318)}}Times Petryk reacted: 0')
    r.append(f'Dialogue: 2,{at(omslag)},{at(TOTAAL)},Klein,,0,0,0,,'
             f'{{\\pos(540,318)\\1c&H0040D8FF&\\fscx125\\fscy125\\t(0,200,\\fscx100\\fscy100)}}Times Petryk reacted: 1')
    Path(pad).write_text(kop + '\n'.join(r) + '\n', encoding='utf-8')


def maak_geluid(pad, roep):
    import soundfile as sf
    n = int(TOTAAL * SR) + SR
    muz = np.zeros(n, np.float32)
    sfx = np.zeros(n, np.float32)
    stem = np.zeros(n, np.float32)
    rng = np.random.default_rng(3)
    leg, toon, nf = P.leg, P.toon, P.nootfreq

    def ruis(dur):
        return rng.normal(0, 1, int(dur * SR)).astype(np.float32)

    # 1. drijvende beat (128 bpm) van de eerste ramp tot de stilte vóór de meteoor-klap
    beat = 60 / 128
    bas = [45, 45, 48, 50]   # A, A, C, D
    t, k = TIJD['goud'][0], 0
    while t < TIJD['meteoor2'][0] - 0.05:
        tt = np.arange(int(0.25 * SR)) / SR
        kick = np.sin(2 * np.pi * (50 + 120 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 12)
        leg(muz, kick.astype(np.float32), t, 0.55)
        leg(muz, toon(nf(bas[(k // 2) % 4]), beat * 0.9, verval=3, boventonen=(1, 0.5, 0.3, 0.15)), t, 0.22)
        leg(sfx, ruis(0.04) * np.exp(-np.arange(int(0.04 * SR)) / SR * 90), t + beat / 2, 0.12)   # hihat
        t += beat
        k += 1
    # spanning: stijgende toon tijdens de meteoor
    a, b = TIJD['meteoor']
    tt = np.arange(int((b - a) * SR)) / SR
    stijg = np.sin(2 * np.pi * (110 + 220 * (tt / (b - a)) ** 2) * tt) * (tt / (b - a)) * 0.18
    leg(muz, stijg.astype(np.float32), a)

    # 2. lieflijk deuntje als hij gaat eten (contrast)
    mel = [72, 76, 79, 84, 79, 76, 77, 81, 84, 81, 77, 74]
    t, k = TIJD['eten'][0] + 0.3, 0
    while t < TOTAAL - 0.2:
        leg(muz, toon(nf(mel[k % len(mel)]), 0.35, verval=9), t, 0.15)
        t += 0.21
        k += 1

    # 3. "Patrick!" bij elke poging (bij de meteoor wanhopiger: hoger en harder)
    if roep is not None:
        r = roep / (np.abs(roep).max() + 1e-9) * 0.8
        for k, (scene, hoger, gain) in enumerate([('roep', 1.0, 0.85), ('goud', 1.0, 0.85), ('feest', 1.03, 0.9),
                                                    ('vuur', 1.06, 0.95), ('meteoor', 1.12, 1.0)]):
            x = r if hoger == 1.0 else np.interp(np.arange(0, len(r), hoger), np.arange(len(r)), r).astype(np.float32)
            leg(stem, x, TIJD[scene][0] + 0.12, gain)

    # 4. effecten per ramp
    def wiesj(t0, d=0.35, g=0.3):
        w = ruis(d) * np.sin(np.linspace(0, np.pi, int(d * SR))).astype(np.float32)
        leg(sfx, w, t0 - d * 0.7, g)
    for k in ('goud', 'feest', 'vuur', 'meteoor', 'opgeven'):
        wiesj(TIJD[k][0])
    for k, f0 in enumerate([1568, 2093, 2637, 3136]):            # gouden glinster
        leg(sfx, toon(f0, 0.9, verval=4, boventonen=(1, 0.2)), TIJD['goud'][0] + 0.1 + k * 0.06, 0.12)
    tt = np.arange(int(0.45 * SR)) / SR                          # feesttoeter + plop
    leg(sfx, (np.sign(np.sin(2 * np.pi * (330 + 80 * tt) * tt)) * np.exp(-tt * 3) * 0.14).astype(np.float32), TIJD['feest'][0] + 0.05)
    leg(sfx, ruis(0.12) * np.exp(-np.arange(int(0.12 * SR)) / SR * 30), TIJD['feest'][0], 0.35)
    v0 = TIJD['vuur'][0]                                          # vuur: woesj + geknetter tot het eind
    leg(sfx, np.convolve(ruis(0.6), np.ones(40) / 40, 'same').astype(np.float32) * np.linspace(1, 0, int(0.6 * SR)).astype(np.float32), v0, 1.4)
    kn = np.convolve(ruis(TOTAAL - v0), np.ones(30) / 30, 'same').astype(np.float32) * 0.1
    for _ in range(int((TOTAAL - v0) * 16)):
        i = rng.integers(0, len(kn) - 400)
        kn[i:i + 300] += rng.normal(0, 0.3, 300) * np.exp(-np.arange(300) / 60)
    leg(sfx, kn, v0, 0.8)
    m0, m1 = TIJD['meteoor'][0], TIJD['meteoor2'][0]               # meteoor: aanzwellend geraas, dan…
    rr = np.convolve(ruis(m1 - m0), np.ones(10) / 10, 'same').astype(np.float32)
    rr *= (np.linspace(0, 1, len(rr)) ** 2 * 0.7).astype(np.float32)
    leg(sfx, rr, m0)
    # …abrupte stilte op zijn gezicht (meteoor2): alles weg behalve wat zacht geknetter
    s0, s1 = int(TIJD['meteoor2'][0] * SR), int(TIJD['meteoor2'][1] * SR)
    muz[s0:s1] = 0
    sfx[s0:s1] *= 0.15
    e0 = TIJD['eten'][0] + 0.45                                    # knabbelen
    for k in range(int((TOTAAL - e0) / 0.16)):
        c = ruis(0.06) * np.exp(-np.arange(int(0.06 * SR)) / SR * 70)
        leg(sfx, c, e0 + k * 0.16 + rng.uniform(-0.02, 0.02), 0.45)
    for _ in range(3):
        sfx = np.convolve(sfx, np.array([0.25, 0.5, 0.25], np.float32), 'same').astype(np.float32)

    env = np.convolve(np.abs(stem), np.ones(4800) / 4800, 'same')
    mix = stem + (muz + sfx) * (1 - 0.5 * np.minimum(env / 0.03, 1))
    mix[int(TOTAAL * SR):] = 0
    ruw = Path(pad).with_name('kort-ruw.wav')
    sf.write(ruw, np.stack([mix, mix], 1), SR)
    from shorts import luidheid_filter
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(ruw), '-af',
                    luidheid_filter(ruw, compressor=False) + ',alimiter=limit=0.84:attack=1:release=50:level=false',
                    '-ar', str(SR), str(pad)], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--roep', help="eigen 'Petryk!'-opname (wav)")
    ap.add_argument('--stills', action='store_true')
    ap.add_argument('--hergebruik', action='store_true')
    a = ap.parse_args()
    UIT.mkdir(exist_ok=True)
    tl = tijdlijn()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tl_pad = tmp / 'tijdlijn.json'
        tl_pad.write_text(json.dumps(tl))
        if a.stills:
            ts = [(v[0] + v[1]) / 2 for v in TIJD.values()] + [TOTAAL - 0.5]
            P.render_beeld(tl_pad, UIT / 'kort-still', 0, stills=ts)
            return
        stil = UIT / 'petryk-kort-beeld.mp4'
        if not (a.hergebruik and stil.exists()):
            P.render_beeld(tl_pad, stil, FPS)
        ass = tmp / 'tekst.ass'
        maak_ass(ass)
        wav = tmp / 'mix.wav'
        maak_geluid(wav, P.laad_roep(a.roep) if a.roep else None)
        uit = UIT / 'petryk-kort.mp4'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(stil), '-i', str(wav),
                        '-vf', f'ass={ass}', '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'medium',
                        '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '192k',
                        '-movflags', '+faststart', '-shortest', str(uit)], check=True)
    print(f'✓ klaar: {uit}')


if __name__ == '__main__':
    main()
