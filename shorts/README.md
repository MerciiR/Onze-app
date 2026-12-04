# Shorts-straat 🎬

Van lange stream naar kant-en-klare YouTube Short, in één commando.

**Wat het automatisch doet:**
- Knipt het stuk dat je wilt uit de stream
- Haalt stiltes en pauzes weg (strakke jump-cuts)
- Maakt staand beeld (1080×1920) in een van drie layouts:
  - `blur`: hele beeld in het midden met een wazige achtergrond (werkt altijd)
  - `stream`: facecam bovenin, gameplay onderin
  - `midden`: uitsnede uit het midden (praatvideo's)
- Zet grote ondertitels in beeld die woord voor woord oplichten (automatisch herkend, Nederlands of Engels)
- Zet een hook-titel bovenin
- Brengt het geluid op YouTube-niveau (-14 LUFS, met lichte compressor zodat spraak vol klinkt)

## Gebruik

```bash
pip install faster-whisper            # eenmalig, voor de ondertitels

# 1. Leukste momenten vinden in een lange stream
python3 shorts/shorts.py momenten shorts/input/stream-01.mp4

# 2. Eén Short maken
python3 shorts/shorts.py maak shorts/input/stream-01.mp4 --van 12:30 --tot 13:05 --titel "Dit had niemand verwacht"

# 3. Veel Shorts tegelijk (zie clips-voorbeeld.csv).
#    Videopaden in de CSV mogen relatief zijn aan waar je staat, aan de CSV, of aan de map shorts/.
python3 shorts/shorts.py batch shorts/clips-voorbeeld.csv
```

Resultaten komen in `shorts/uit/` (ook als je met `--uit naam` een eigen naam kiest). Naast elke video staat een `.txt` met de uitgeschreven tekst, handig voor titel en beschrijving.

**Facecam-positie** voor de `stream`-layout: `x,y,breedte,hoogte` in pixels van de originele opname. Bijvoorbeeld `0,0,480,270` als de cam linksboven zit in een 1920×1080-stream.

Tip: emoji's in de titel zet je beter in de YouTube-titel zelf. In beeld worden ze weggelaten.

## "Wat als…?"-video's

Informatieve video's met een live teller, filmische zinnen in beeld, sfeergeluid en een titel- en eindkaart. Je schrijft een scenario in JSON (zie `scenarios/zwart-gat.json`) en draait:

```bash
python3 shorts/watals.py shorts/scenarios/zwart-gat.json
```

Als achtergrond kan een ingebouwde simulatie dienen (`"achtergrond": "zwartgat"`) of je eigen video (`"achtergrond": "input/beelden.mp4"`), bijvoorbeeld gameplay of AI-gegenereerde beelden.

## 3D-video: "What if the most distant black hole came to Earth?"

`uhz1.py` rendert een volledige Engelstalige Short (± 72 s) zelf in 3D: lichtbuiging rond het zwarte gat, sterrenhemel met Melkweg, een kust met zee en mensen, natuurlijke voice-over (Kokoro, `stem.py`) en live tellers die uit dezelfde natuurkunde worden berekend als het beeld.

```bash
pip install faster-whisper kokoro-onnx soundfile
python3 shorts/uhz1.py --stills   # snelle controle: één beeld per zin
python3 shorts/uhz1.py            # volledige video (± 6 min renderen)
python3 shorts/uhz1.py --stem bm_george   # andere stem (af_heart, bm_george, am_michael, bf_emma)
```

## 3D-video: "What if Petryk was your pet?"

`petryk/` maakt een Engelstalige 3D-Short (± 59 s) over de konijn-meme: Petryk negeert alles. Een gouden kool, een verrassingsfeest, brand en een meteoor laten hem koud, tot je je omdraait. Het beeld wordt gerenderd met three.js in een headless browser, de stem komt van Kokoro (`stem.py`) en muziek en geluidseffecten worden in het script zelf gemaakt.

```bash
cd shorts/petryk && npm install && cd ../..   # eenmalig (three.js)
pip install kokoro-onnx soundfile huggingface_hub
python3 shorts/petryk/petryk.py --stills      # snelle controle: één beeld per scène
python3 shorts/petryk/petryk.py               # volledige video
```

Je hebt Node.js nodig. Op je eigen computer installeer je in `shorts/petryk` ook de browser-aansturing: `npm install playwright` en daarna `npx playwright install chromium`. Met `--roep shorts/input/petryk-roep.wav` gebruik je je eigen "Petryk!"-opname in plaats van de fluisterende verteller. Die opname gaat niet mee in git. De tekst staat in `REGELS` bovenin `petryk.py`. Pas die aan, dan schuift de hele timing mee.

**Korte versie (± 15 s, geen verteller):** `python3 shorts/petryk/petryk_kort.py --roep shorts/input/petryk-roep.wav`. Elke 1,5 seconde een grotere ramp en daartussen zijn onbewogen kop. Hij eindigt met eten, zodat de video naadloos rondloopt.
