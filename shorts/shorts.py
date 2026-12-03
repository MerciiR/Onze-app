#!/usr/bin/env python3
"""
Shorts-straat: van stream-opname naar kant-en-klare YouTube Short.

  python3 shorts/shorts.py momenten stream.mp4             # zoek de leukste momenten
  python3 shorts/shorts.py maak stream.mp4 --van 12:30 --tot 13:05 --titel "Dit ging mis"
  python3 shorts/shorts.py batch shorts/clips.csv          # veel clips in één keer

Benodigd: ffmpeg, en voor ondertitels: pip install faster-whisper
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

W, H = 1080, 1920
FPS = 30
UIT = Path(__file__).parent / 'uit'

# ---------- hulpjes ----------

def tijd(s):
    """'1:02:03.5', '12:30' of '750' -> seconden."""
    if s is None or s == '':
        return None
    parts = [float(p) for p in str(s).split(':')]
    sec = 0.0
    for p in parts:
        sec = sec * 60 + p
    return sec


def hms(sec):
    sec = max(0, sec)
    h, rest = divmod(int(sec), 3600)
    m, s = divmod(rest, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f'Fout bij: {" ".join(map(str, cmd[:6]))} ...\n{r.stderr[-2000:]}')
    return r


def probe(path):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height',
             '-of', 'json', str(path)])
    info = json.loads(r.stdout)
    v = next((s for s in info['streams'] if s['codec_type'] == 'video'), None)
    has_audio = any(s['codec_type'] == 'audio' for s in info['streams'])
    return float(info['format']['duration']), (v['width'], v['height']) if v else (0, 0), has_audio


def slug(text):
    s = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return s[:50] or 'short'


# ---------- spraak naar tekst ----------

_model = None

def transcribeer(path, taal=None):
    """Geeft een lijst woorden: [{'w': str, 'start': s, 'end': s}]"""
    global _model
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print('! faster-whisper niet geïnstalleerd, ga verder zonder ondertitels')
        return None
    if _model is None:
        naam = os.environ.get('WHISPER_MODEL', 'small')
        print(f'  spraakmodel laden ({naam})...')
        _model = WhisperModel(naam, device='cpu', compute_type='int8')
    import numpy as np
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vn', '-ac', '1', '-ar', '16000',
                          '-f', 's16le', '-'], capture_output=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
    segs, info = _model.transcribe(audio, language=taal, word_timestamps=True, vad_filter=True)
    woorden = []
    for seg in segs:
        for w in seg.words or []:
            t = w.word.strip()
            if t:
                woorden.append({'w': t, 'start': w.start, 'end': w.end})
    print(f'  {len(woorden)} woorden herkend (taal: {info.language})')
    return woorden


# ---------- momenten zoeken ----------

def luidheid_per_seconde(path):
    """Gemiddelde luidheid (dB) per seconde, via ffmpeg astats."""
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(path), '-vn', '-ac', '1',
                        '-af', 'aresample=8000,asetnsamples=8000,astats=metadata=1:reset=1,'
                               'ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-',
                        '-f', 'null', '-'], capture_output=True, text=True)
    levels = []
    for line in r.stdout.splitlines():
        if 'RMS_level=' in line:
            v = line.split('=')[1]
            levels.append(-90.0 if v in ('-inf', 'inf', 'nan') else float(v))
    return levels


TRIGGERS = re.compile(r"\b(wat|nee+|ja+|omg|holy|wtf|hoe dan|echt waar|kijk|let op|wist je|tip|haha+|what|no+|yes+)\b", re.I)

def cmd_momenten(a):
    dur, _, has_audio = probe(a.video)
    if not has_audio:
        sys.exit('Deze video heeft geen geluid; momenten zoeken werkt op audio.')
    print(f'Video: {hms(dur)} lang. Luidheid analyseren...')
    lv = luidheid_per_seconde(a.video)
    if not lv:
        sys.exit('Kon geen audio analyseren.')
    gemiddeld = sorted(lv)[len(lv) // 2]

    woorden = None if a.geen_tekst else transcribeer(a.video, a.taal)

    # score per venster van `lengte` seconden
    L = a.lengte
    kandidaten = []
    for start in range(0, max(1, len(lv) - L), 5):
        venster = lv[start:start + L]
        piek = max(venster) - gemiddeld
        energie = sum(max(0, x - gemiddeld) for x in venster) / L
        tekst = ''
        trig = 0
        if woorden:
            ws = [w['w'] for w in woorden if start <= w['start'] < start + L]
            tekst = ' '.join(ws)
            trig = len(TRIGGERS.findall(tekst))
            spraak = len(ws) / L  # woorden per seconde: levendig praten
        else:
            spraak = 0
        score = piek * 1.0 + energie * 2.0 + trig * 3.0 + spraak * 2.0
        kandidaten.append((score, start, tekst))

    kandidaten.sort(reverse=True)
    gekozen = []
    for k in kandidaten:
        if all(abs(k[1] - g[1]) >= L for g in gekozen):
            gekozen.append(k)
        if len(gekozen) >= a.aantal:
            break
    gekozen.sort(key=lambda k: k[1])

    UIT.mkdir(exist_ok=True)
    naam = Path(a.video).stem
    csv_pad = UIT / f'{naam}-momenten.csv'
    with open(csv_pad, 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(['video', 'van', 'tot', 'titel', 'layout', 'score', 'tekst'])
        for score, start, tekst in gekozen:
            wr.writerow([a.video, hms(start), hms(start + L), '', 'blur', f'{score:.1f}', tekst[:300]])
    if woorden:
        (UIT / f'{naam}-transcript.json').write_text(json.dumps(woorden, ensure_ascii=False))

    print(f'\nTop {len(gekozen)} momenten:')
    for score, start, tekst in gekozen:
        print(f'  {hms(start)}–{hms(start + L)}  score {score:5.1f}  {tekst[:90]}')
    print(f'\nOpgeslagen in {csv_pad}\nVul een titel in, verwijder wat niks is, en draai: shorts.py batch {csv_pad}')


# ---------- stiltes weghalen ----------

def spraak_stukken(path, drempel_db=-35, min_stilte=0.45, marge=0.12):
    """Delen met geluid (start, eind) na weghalen van stiltes langer dan min_stilte."""
    dur, _, has_audio = probe(path)
    if not has_audio:
        return [(0, dur)]
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(path), '-vn',
                        '-af', f'silencedetect=noise={drempel_db}dB:d={min_stilte}', '-f', 'null', '-'],
                       capture_output=True, text=True)
    stiltes, s0 = [], None
    for line in r.stderr.splitlines():
        if m := re.search(r'silence_start: ([\d.]+)', line):
            s0 = float(m.group(1))
        elif (m := re.search(r'silence_end: ([\d.]+)', line)) and s0 is not None:
            stiltes.append((s0 + marge, float(m.group(1)) - marge))
            s0 = None
    if s0 is not None:
        stiltes.append((s0 + marge, dur))
    stukken, t = [], 0.0
    for a, b in stiltes:
        if a > t + 0.05:
            stukken.append((t, a))
        t = max(t, b)
    if t < dur - 0.05:
        stukken.append((t, dur))
    return stukken or [(0, dur)]


# ---------- ondertitels (ASS) ----------

def ass_tijd(t):
    t = max(0, t)
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f'{int(h)}:{int(m):02d}:{s:05.2f}'


def ass_escape(t):
    # emoji's kan het lettertype niet tekenen: weglaten
    t = re.sub(r'[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]', '', t).strip()
    return t.replace('\\', '').replace('{', '(').replace('}', ')').replace('\n', ' ')


def maak_ass(woorden, pad, titel=None, titel_duur=None, per_regel=3, kleur='&H0000E5FF', hoofdletters=True):
    """Grote ondertitels, woord-voor-woord oplichtend; optioneel een hook-titel bovenin."""
    stijl = (
        '[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n'
        '[V4+ Styles]\n'
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
        'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, '
        'MarginL, MarginR, MarginV, Encoding\n'
        'Style: Sub,Inter Display Black,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,5,80,80,0,1\n'
        'Style: Titel,Inter Display Black,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&HD0000000,-1,0,0,0,100,100,0,0,3,18,0,8,70,70,170,1\n\n'
        '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    )
    regels = []
    if titel:
        eind = titel_duur if titel_duur else 9999
        regels.append(f'Dialogue: 1,{ass_tijd(0)},{ass_tijd(eind)},Titel,,0,0,0,,{ass_escape(titel)}')
    if woorden:
        # groepeer per `per_regel` woorden, breek ook bij pauzes en zinseinden
        groepen, huidig = [], []
        for w in woorden:
            if huidig and (len(huidig) >= per_regel or w['start'] - huidig[-1]['end'] > 0.6
                           or re.search(r'[.!?]$', huidig[-1]['w'])):
                groepen.append(huidig)
                huidig = []
            huidig.append(w)
        if huidig:
            groepen.append(huidig)
        for gi, g in enumerate(groepen):
            einde_groep = g[-1]['end']
            if gi + 1 < len(groepen):
                einde_groep = min(groepen[gi + 1][0]['start'], einde_groep + 0.4)
            for i, w in enumerate(g):
                start = w['start']
                eind = g[i + 1]['start'] if i + 1 < len(g) else einde_groep
                delen = []
                for j, x in enumerate(g):
                    t = ass_escape(x['w'].upper() if hoofdletters else x['w'])
                    delen.append(f'{{\\c{kleur}}}{t}{{\\c&H00FFFFFF&}}' if j == i else t)
                pop = '{\\fscx108\\fscy108\\t(0,90,\\fscx100\\fscy100)}' if i == 0 else ''
                regels.append(f'Dialogue: 0,{ass_tijd(start)},{ass_tijd(eind)},Sub,,0,0,0,,{pop}{" ".join(delen)}')
    Path(pad).write_text(stijl + '\n'.join(regels) + '\n', encoding='utf-8')


# ---------- de montage ----------

def layout_filter(layout, bron_wh, facecam=None):
    """Filtergraph van [0:v] naar [v] in 1080x1920."""
    bw, bh = bron_wh
    if layout == 'midden':
        # middenuitsnede 9:16 (goed voor praatvideo's / gezicht in beeld)
        return f'[0:v]crop=ih*9/16:ih,scale={W}:{H},setsar=1[v]'
    if layout == 'stream' and facecam:
        # facecam bovenin (40%), gameplay onderin (60%)
        x, y, w, h = facecam
        top_h = int(H * 0.4)
        bot_h = H - top_h
        return (f'[0:v]split=2[a][b];'
                f'[a]crop={w}:{h}:{x}:{y},scale={W}:{top_h}:force_original_aspect_ratio=increase,'
                f'crop={W}:{top_h},setsar=1[cam];'
                f'[b]crop=ih*{W}/{bot_h}:ih,scale={W}:{bot_h},setsar=1[game];'
                f'[cam][game]vstack[v]')
    # 'blur': volledige beeld in het midden, geblurde versie als achtergrond
    return (f'[0:v]split=2[a][b];'
            f'[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.12[bg];'
            f'[b]scale={W}:-2,setsar=1[fg];'
            f'[bg][fg]overlay=0:(H-h)/2[v]')


def maak(video, van=None, tot=None, titel='', layout='blur', facecam=None, stiltes=True,
         ondertitels=True, taal=None, uit=None, titel_duur=None):
    video = Path(video)
    if not video.exists():
        sys.exit(f'Video niet gevonden: {video}')
    dur, wh, has_audio = probe(video)
    van = tijd(van) or 0.0
    tot = tijd(tot) or dur
    if tot <= van:
        sys.exit(f'"tot" ({tot}) moet na "van" ({van}) liggen.')
    if tot - van > 180:
        print('! Let op: Shorts mogen maximaal 3 minuten zijn; beter onder de 60 seconden.')

    UIT.mkdir(exist_ok=True)
    if uit:
        uit = Path(uit)
        if uit.parent == Path('.'):  # alleen een naam opgegeven: ook in shorts/uit/ zetten
            uit = UIT / uit
        if uit.suffix.lower() != '.mp4':
            uit = uit.with_suffix(uit.suffix + '.mp4') if uit.suffix else uit.with_suffix('.mp4')
    else:
        uit = UIT / f'{slug(titel or video.stem)}-{int(van)}.mp4'
    print(f'▶ {video.name} {hms(van)}–{hms(tot)} → {uit.name}')

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 1. uitknippen (opnieuw encoderen voor frame-exacte knip)
        knip = tmp / 'knip.mp4'
        run(['ffmpeg', '-y', '-ss', str(van), '-to', str(tot), '-i', str(video),
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-r', str(FPS),
             '-c:a', 'aac', '-b:a', '192k', str(knip)])

        # 2. stiltes eruit (jump-cuts)
        bron = knip
        if stiltes and has_audio:
            stukken = spraak_stukken(knip)
            weg = (tot - van) - sum(b - a for a, b in stukken)
            if len(stukken) > 1 and weg > 0.3:
                sel = '+'.join(f'between(t,{a:.3f},{b:.3f})' for a, b in stukken)
                strak = tmp / 'strak.mp4'
                run(['ffmpeg', '-y', '-i', str(knip),
                     '-vf', f"select='{sel}',setpts=N/FRAME_RATE/TB",
                     '-af', f"aselect='{sel}',asetpts=N/SR/TB",
                     '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-c:a', 'aac', '-b:a', '192k', str(strak)])
                bron = strak
                print(f'  {weg:.1f}s stilte weggeknipt ({len(stukken)} stukken)')

        # 3. ondertitels
        woorden = transcribeer(bron, taal) if (ondertitels and has_audio) else None
        ass = tmp / 'subs.ass'
        maak_ass(woorden, ass, titel=titel or None, titel_duur=titel_duur)

        # 4. verticaal maken + ondertitels + geluid normaliseren
        fc = layout_filter(layout, wh, facecam) + f';[v]ass={ass}[out]'
        cmd = ['ffmpeg', '-y', '-i', str(bron), '-filter_complex', fc, '-map', '[out]']
        if has_audio:
            cmd += ['-map', '0:a', '-af', luidheid_filter(bron), '-c:a', 'aac', '-b:a', '192k', '-ar', '48000']
        cmd += ['-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                '-r', str(FPS), '-movflags', '+faststart', str(uit)]
        run(cmd)

        if woorden:
            Path(str(uit) + '.txt').write_text(' '.join(w['w'] for w in woorden), encoding='utf-8')

    eind_dur, _, _ = probe(uit)
    print(f'  ✓ klaar: {uit} ({eind_dur:.1f}s)')
    return uit


def luidheid_filter(path, doel=-14.0, piek=-1.5, lra=11, compressor=True):
    """Twee-pass loudnorm: eerst meten, dan precies corrigeren.
    In één pass schiet loudnorm bij korte clips er een paar dB naast (gemeten: -16 i.p.v. -14)."""
    # Lichte compressor eerst: spraak klinkt voller en pieken (schreeuwen) houden het niveau niet meer omlaag.
    comp = 'acompressor=threshold=-20dB:ratio=3:attack=5:release=150:makeup=2'
    basis = (comp + ',' if compressor else '') + f'loudnorm=I={doel}:TP={piek}:LRA={lra}'
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-vn',
                        '-af', basis + ':print_format=json', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr)
    if not m:
        return basis  # meten mislukt: val terug op één pass
    g = json.loads(m.group(0))
    if any(g.get(k) in (None, '-inf', 'inf') for k in ('input_i', 'input_tp', 'input_lra', 'input_thresh')):
        return basis  # (bijna) stil fragment
    return (basis + f":measured_I={g['input_i']}:measured_TP={g['input_tp']}:measured_LRA={g['input_lra']}"
            f":measured_thresh={g['input_thresh']}:offset={g['target_offset']}:linear=true")


def facecam_arg(s):
    if not s:
        return None
    p = [int(x) for x in re.split(r'[ ,x:]+', s.strip()) if x]
    if len(p) != 4:
        raise argparse.ArgumentTypeError('facecam als x,y,breedte,hoogte (bijv. 0,0,480,270)')
    return p


def cmd_maak(a):
    maak(a.video, a.van, a.tot, a.titel, a.layout, a.facecam, not a.met_stiltes,
         not a.geen_ondertitels, a.taal, a.uit, a.titel_duur)


def zoek_video(naam, csv_pad):
    """Pad uit een CSV: zoals opgegeven, of naast de CSV, of in de map shorts/."""
    p = Path(naam)
    for kandidaat in (p, Path(csv_pad).parent / p, Path(__file__).parent / p):
        if kandidaat.exists():
            return kandidaat
    sys.exit(f'Video niet gevonden: {naam}\n  (gezocht vanaf hier, naast {csv_pad} en in {Path(__file__).parent})')


def cmd_batch(a):
    with open(a.csv, newline='', encoding='utf-8') as f:
        rijen = [r for r in csv.DictReader(f) if (r.get('video') or '').strip()]
    print(f'{len(rijen)} clips in de wachtrij\n')
    klaar = []
    for i, r in enumerate(rijen, 1):
        print(f'[{i}/{len(rijen)}]', end=' ')
        klaar.append(maak(
            zoek_video(r['video'].strip(), a.csv), r.get('van'), r.get('tot'), (r.get('titel') or '').strip(),
            (r.get('layout') or 'blur').strip(), facecam_arg(r.get('facecam') or ''),
            (r.get('stiltes') or 'weg').strip() != 'laten',
            (r.get('ondertitels') or 'ja').strip() != 'nee', a.taal))
    print(f'\n{len(klaar)} Shorts klaar in {UIT}/')


def main():
    if not shutil.which('ffmpeg'):
        sys.exit('ffmpeg is niet geïnstalleerd.')
    p = argparse.ArgumentParser(description='Van stream naar YouTube Short.')
    sub = p.add_subparsers(required=True)

    m = sub.add_parser('momenten', help='zoek de leukste momenten in een lange stream')
    m.add_argument('video')
    m.add_argument('--aantal', type=int, default=10)
    m.add_argument('--lengte', type=int, default=35, help='lengte per clip in seconden')
    m.add_argument('--taal', default=None, help='nl, en, ... (standaard: automatisch)')
    m.add_argument('--geen-tekst', action='store_true', help='alleen op geluid, zonder transcriptie (sneller)')
    m.set_defaults(fn=cmd_momenten)

    k = sub.add_parser('maak', help='maak één Short')
    k.add_argument('video')
    k.add_argument('--van', help='begintijd, bijv. 12:30')
    k.add_argument('--tot', help='eindtijd, bijv. 13:05')
    k.add_argument('--titel', default='', help='hook-tekst bovenin beeld')
    k.add_argument('--titel-duur', type=float, default=None, help='hoe lang de titel in beeld blijft (s)')
    k.add_argument('--layout', choices=['blur', 'midden', 'stream'], default='blur')
    k.add_argument('--facecam', type=facecam_arg, help='bij layout stream: x,y,breedte,hoogte van de facecam')
    k.add_argument('--met-stiltes', action='store_true', help='stiltes NIET wegknippen')
    k.add_argument('--geen-ondertitels', action='store_true')
    k.add_argument('--taal', default=None)
    k.add_argument('--uit', help='bestandsnaam van het resultaat')
    k.set_defaults(fn=cmd_maak)

    b = sub.add_parser('batch', help='maak alle clips uit een CSV')
    b.add_argument('csv')
    b.add_argument('--taal', default=None)
    b.set_defaults(fn=cmd_batch)

    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
