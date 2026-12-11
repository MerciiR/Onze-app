#!/usr/bin/env python3
"""
Monteer een "bouw het op"-Short uit losse clips (bijv. uit Higgsfield).

  python3 shorts/bouw.py shorts/grandcanyon          # map met script.json en clips/
  python3 shorts/bouw.py shorts/grandcanyon --prompts   # toon alleen de prompts per shot

Clips heten clips/01.mp4, clips/02.mp4, ... (mp4/mov/webm). Ontbreekt er een, dan
komt er een placeholder in beeld met het shotnummer (handig als proefversie).
Per shot wordt de clip precies op de lengte van de gesproken zin gezet.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

W, H, FPS, SR = 1080, 1920, 30, 48000


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'ffmpeg-fout:\n{r.stderr[-1500:]}')
    return r


def duur(pad):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(pad)])
    return float(r.stdout.strip())


def zoek_clip(map_, i):
    for ext in ('mp4', 'mov', 'webm', 'mkv'):
        for naam in (f'{i:02d}.{ext}', f'{i}.{ext}'):
            p = map_ / naam
            if p.exists():
                return p
    return None


def stem_en_tijden(sc):
    from stem import spreek
    stukken, tijden, t = [], [], 0.25
    sr = 24000
    for shot in sc['shots']:
        s, sr = spreek(shot['tekst'], stem=shot.get('stem', sc.get('stem', 'am_michael')),
                       snelheid=shot.get('snelheid', sc.get('snelheid', 1.0)))
        nz = np.where(np.abs(s) > 0.01)[0]
        if len(nz):
            s = s[max(0, nz[0] - 600):nz[-1] + 1500]
        tijden.append((t, t + len(s) / sr))
        stukken.append((t, s))
        t += len(s) / sr + sc.get('pauze', 0.3)
    totaal = t + sc.get('slot', 1.8)
    audio = np.zeros(int(totaal * sr) + sr, np.float32)
    for start, s in stukken:
        audio[int(start * sr):int(start * sr) + len(s)] += s
    return audio, sr, tijden, totaal


def zachte_muziek(dur):
    """Rustig, warm akkoordenbed (geen copyright-gedoe)."""
    t = np.arange(int(dur * SR)) / SR
    akkoorden = [(146.8, 220.0, 293.7, 370.0), (130.8, 196.0, 261.6, 329.6),
                 (110.0, 164.8, 220.0, 277.2), (123.5, 185.0, 246.9, 311.1)]
    lengte = 4.0
    out = np.zeros_like(t)
    for k in range(int(dur / lengte) + 1):
        ak = akkoorden[k % 4]
        a, b = k * lengte, (k + 1) * lengte + 1.0
        m = (t >= a) & (t < b)
        tt = t[m] - a
        env = np.minimum(tt / 1.2, 1) * np.minimum((b - a - tt) / 1.2, 1)
        for f in ak:
            out[m] += np.sin(2 * np.pi * f * tt) * env * 0.05 + np.sin(2 * np.pi * f * 2.003 * tt) * env * 0.012
    # zacht pluk-motiefje
    for k in range(int(dur / 1.0)):
        f = [587.3, 659.3, 740.0, 880.0][(k * 3) % 4]
        i = int(k * 1.0 * SR)
        n = int(0.8 * SR)
        tt = np.arange(n) / SR
        out[i:i + n] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 5) * 0.03 * (k % 2 == 0)
    return out.astype(np.float32)


def stille_muziek(dur):
    """Weemoedig, traag pianobed in mineur (voor 'what if'-tijdsprongen)."""
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    akkoorden = [(110.0, 164.8, 261.6), (87.3, 130.8, 220.0), (130.8, 196.0, 329.6), (98.0, 146.8, 246.9)]
    lengte = 5.0
    for k in range(int(dur / lengte) + 1):
        ak = akkoorden[k % 4]
        a, b = k * lengte, (k + 1) * lengte + 1.5
        m = (t >= a) & (t < b)
        tt = t[m] - a
        env = np.minimum(tt / 2.0, 1) * np.minimum((b - a - tt) / 1.5, 1)
        for f in ak:
            out[m] += np.sin(2 * np.pi * f * tt) * env * 0.035
    melodie = [440.0, 392.0, 329.6, 349.2, 329.6, 293.7, 261.6, 293.7]
    for k in range(int(dur / 2.5)):
        f = melodie[k % len(melodie)]
        i = int((k * 2.5 + 0.6) * SR)
        n = int(2.2 * SR)
        tt = np.arange(n) / SR
        toon = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 1.6) * 0.035
        out[i:i + n] += toon[:max(len(out) - i, 0)]
    out[:int(2 * SR)] *= np.linspace(0, 1, int(2 * SR))
    return out.astype(np.float32)


def spannende_muziek(dur):
    """Donkere, gespannen drone met een tikkende puls (voor eng/serieus)."""
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for f, a in ((55.0, 0.06), (82.4, 0.035), (110.0, 0.025), (130.8, 0.018)):
        out += np.sin(2 * np.pi * f * t + np.sin(2 * np.pi * 0.07 * t)) * a
    out *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t)
    puls = np.zeros_like(t)
    n = int(0.12 * SR)
    tt = np.arange(n) / SR
    tik = np.sin(2 * np.pi * 880 * tt) * np.exp(-tt * 60) * 0.03
    for k in range(int(dur / 0.5)):
        i = int(k * 0.5 * SR)
        puls[i:i + n] += tik[:len(puls) - i] * (1.0 if k % 2 == 0 else 0.5)
    groei = np.minimum(t / max(dur, 1), 1)
    out = out * (0.7 + 0.5 * groei) + puls * (0.4 + 0.8 * groei)
    out[:int(1.5 * SR)] *= np.linspace(0, 1, int(1.5 * SR))
    return out.astype(np.float32)


def maak_segment(clip, lengte, uit, nr, prompt):
    vf_basis = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}'
    if clip:
        d = duur(clip)
        tempo = 1.0
        if d < lengte:
            tempo = min(lengte / d, 1.6)           # iets vertragen, rest: laatste beeld vasthouden
        vf = f'setpts={tempo:.4f}*PTS,{vf_basis},tpad=stop_mode=clone:stop_duration={lengte}'
        cmd = ['ffmpeg', '-y', '-i', str(clip), '-an', '-vf', vf, '-t', f'{lengte:.3f}']
    else:
        tekst = f'SHOT {nr}'
        vf = (f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='{tekst}':"
              f"fontsize=110:fontcolor=white@0.85:x=(w-tw)/2:y=h*0.30")
        cmd = ['ffmpeg', '-y', '-f', 'lavfi', '-i', f'color=c=0x3d6b8f:s={W}x{H}:d={lengte:.3f}:r={FPS}',
               '-vf', vf]
    cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', str(FPS), str(uit)]
    run(cmd)


def verbeter_spelling(woorden, sc):
    """Zet elk herkend woord om naar de spelling uit het script (bijv. 'Kyron' -> 'Kyran')."""
    import difflib
    import re
    script = {}
    for shot in sc['shots']:
        for w in re.findall(r"[A-Za-z0-9'.-]+", shot['tekst']):
            k = re.sub(r'[^a-z0-9]', '', w.lower())
            if k:
                script.setdefault(k, w.strip('.'))
    for w in woorden:
        kern = w['w'].strip()
        k = re.sub(r'[^a-z0-9]', '', kern.lower())
        if not k or k in script:
            continue
        m = difflib.get_close_matches(k, list(script), n=1, cutoff=0.7)
        if m:
            eind = re.findall(r'[^A-Za-z0-9]*$', kern)[0]
            w['w'] = ' ' + script[m[0]] + eind
    return woorden


def ondertitels(woorden, pad, groten=(), stijl='woord'):
    """Eén woord tegelijk, wit, midden in beeld (zoals de bouw-video's)."""
    kop = ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n'
           'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
           'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
           'MarginL, MarginR, MarginV, Encoding\n'
           'Style: W,Inter Display SemiBold,64,&H00FFFFFF,&H00FFFFFF,&H64000000,&H82000000,0,0,0,0,100,100,0,0,1,2.5,3,5,60,60,0,1\n'
           'Style: P,Inter Display Black,86,&H00FFFFFF,&H00FFFFFF,&H00180E08,&H8C000000,0,0,0,0,100,100,0,0,1,7,4,5,50,50,0,1\n'
           'Style: G,Inter Display Black,150,&H0090E8FF,&H0090E8FF,&H00203040,&H96000000,0,0,0,0,100,100,-2,0,1,6,5,5,40,40,0,1\n\n'
           '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')

    def at(t):
        h, r = divmod(max(t, 0), 3600)
        m, s = divmod(r, 60)
        return f'{int(h)}:{int(m):02d}:{s:05.2f}'
    regels = []
    if stijl == 'geen':
        woorden, groten = [], []
    if stijl == 'pop':
        # groepjes van max 3 woorden, het gesproken woord geel-oranje (zoals virale 3D-Shorts)
        groepen, g = [], []
        for w in woorden:
            if not w['w'].strip(' ,.?!'):
                continue
            g.append(w)
            if len(g) == 3 or w['w'].rstrip()[-1:] in ',.?!':
                groepen.append(g)
                g = []
        if g:
            groepen.append(g)
        for gi, g in enumerate(groepen):
            einde_g = min(groepen[gi + 1][0]['start'] if gi + 1 < len(groepen) else g[-1]['end'] + 0.4,
                          g[-1]['end'] + 0.45)
            for k, w in enumerate(g):
                a = w['start']
                b = g[k + 1]['start'] if k + 1 < len(g) else einde_g
                delen = []
                for j, x in enumerate(g):
                    woord = x['w'].strip(' ,')
                    if j == k:
                        delen.append('{\\c&H2EC8FF&\\fscx108\\fscy108}' + woord + '{\\c&HFFFFFF&\\fscx100\\fscy100}')
                    else:
                        delen.append(woord)
                pop = '\\fscx85\\fscy85\\t(0,90,\\fscx100\\fscy100)' if k == 0 else ''
                regels.append(f'Dialogue: 0,{at(a)},{at(b)},P,,0,0,0,,{{\\pos(540,1230){pop}}}' + ' '.join(delen))
        woorden = []
    for i, w in enumerate(woorden):
        eind = woorden[i + 1]['start'] if i + 1 < len(woorden) else w['end'] + 0.4
        eind = min(eind, w['end'] + 0.35)
        woord = w['w'].strip(' ,.')
        if woord:
            regels.append(f'Dialogue: 0,{at(w["start"])},{at(eind)},W,,0,0,0,,{{\\pos(540,1010)}}{woord}')
    for a, b, tekst in groten:
        regels.append(f'Dialogue: 1,{at(a)},{at(b)},G,,0,0,0,,{{\\pos(540,420)\\fad(80,200)'
                      f'\\fscx40\\fscy40\\t(0,180,\\fscx108\\fscy108)\\t(180,300,\\fscx100\\fscy100)}}{tekst}')
    Path(pad).write_text(kop + '\n'.join(regels) + '\n', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('map')
    ap.add_argument('--prompts', action='store_true')
    a = ap.parse_args()
    map_ = Path(a.map)
    sc = json.loads((map_ / 'script.json').read_text(encoding='utf-8'))
    if a.prompts:
        for i, s in enumerate(sc['shots'], 1):
            print(f"\n--- SHOT {i:02d}  ({s['tekst']})\n{s['prompt']}, {sc['stijl']}")
        return
    import soundfile as sf
    import shorts
    print('Voice-over...')
    audio, sr, tijden, totaal = stem_en_tijden(sc)
    print(f'  lengte {totaal:.1f}s')
    uit = Path(__file__).parent / 'uit' / f'{map_.name}.mp4'
    uit.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        stem_wav = tmp / 'stem.wav'
        sf.write(stem_wav, audio, sr)
        # segmenten: elk shot loopt tot het begin van de volgende zin
        lijst = []
        ontbreekt = []
        grenzen = []
        for i, shot in enumerate(sc['shots'], 1):
            start = 0 if i == 1 else tijden[i - 1][0] - 0.12
            eind = tijden[i][0] - 0.12 if i < len(tijden) else totaal
            clip = zoek_clip(map_ / 'clips', i)
            if not clip:
                ontbreekt.append(i)
            grenzen.append((start, eind))
            seg = tmp / f'seg{i:02d}.mp4'
            maak_segment(clip, eind - start, seg, i, shot.get('prompt', ''))
            lijst.append(seg)
        (tmp / 'lijst.txt').write_text(''.join(f"file '{p}'\n" for p in lijst))
        beeld = tmp / 'beeld.mp4'
        run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(tmp / 'lijst.txt'), '-c', 'copy', str(beeld)])

        print('Ondertitels...')
        woorden = verbeter_spelling(shorts.transcribeer(stem_wav, 'en'), sc)
        ass = tmp / 'subs.ass'
        groten = [(tijden[i][0] + 0.15, grenzen[i][1] - 0.05, shot['groot'])
                  for i, shot in enumerate(sc['shots']) if shot.get('groot')]
        ondertitels(woorden, ass, groten, sc.get('ondertitels', 'woord'))

        x = np.interp(np.arange(int(len(audio) * SR / sr)) * sr / SR, np.arange(len(audio)), audio).astype(np.float32)
        n = int(totaal * SR)
        stem48 = np.zeros(n, np.float32)
        stem48[:min(n, len(x))] = x[:n]
        muz = {'spanning': spannende_muziek, 'stil': stille_muziek}.get(sc.get('muziek'), zachte_muziek)(totaal)[:n]
        from sfx import spoor
        fx = spoor(sc['shots'], grenzen, totaal)[:n] * sc.get('sfx_volume', 1.0)
        env = np.convolve(np.abs(stem48), np.ones(SR // 4) / (SR // 4), 'same')
        duik = 1 - 0.5 * np.clip(env * 12, 0, 1)
        mix = stem48 + muz * duik + fx * (0.55 + 0.45 * duik)
        mix /= max(1.0, np.abs(mix).max() / 0.95)
        mix[-int(1.2 * SR):] *= np.linspace(1, 0, int(1.2 * SR))
        wav = tmp / 'mix.wav'
        sf.write(wav, np.stack([mix, mix], 1), SR)

        run(['ffmpeg', '-y', '-i', str(beeld), '-i', str(wav), '-vf', f'ass={ass}',
             '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
             '-af', 'loudnorm=I=-14:TP=-1.5', '-c:a', 'aac', '-b:a', '192k', '-shortest',
             '-movflags', '+faststart', str(uit)])
    print(f'✓ klaar: {uit}')
    if ontbreekt:
        print(f'  (placeholder voor shot {", ".join(map(str, ontbreekt))}: zet clips in {map_ / "clips"})')


if __name__ == '__main__':
    main()
