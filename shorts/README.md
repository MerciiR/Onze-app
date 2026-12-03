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
- Brengt het geluid op YouTube-niveau (-14 LUFS)

## Gebruik

```bash
pip install faster-whisper            # eenmalig, voor de ondertitels

# 1. Leukste momenten vinden in een lange stream
python3 shorts/shorts.py momenten shorts/input/stream-01.mp4

# 2. Eén Short maken
python3 shorts/shorts.py maak shorts/input/stream-01.mp4 --van 12:30 --tot 13:05 --titel "Dit had niemand verwacht"

# 3. Veel Shorts tegelijk (zie clips-voorbeeld.csv)
python3 shorts/shorts.py batch shorts/clips-voorbeeld.csv
```

Resultaten komen in `shorts/uit/`. Naast elke video staat een `.txt` met de uitgeschreven tekst, handig voor titel en beschrijving.

**Facecam-positie** voor de `stream`-layout: `x,y,breedte,hoogte` in pixels van de originele opname. Bijvoorbeeld `0,0,480,270` als de cam linksboven zit in een 1920×1080-stream.

Tip: emoji's in de titel zet je beter in de YouTube-titel zelf. In beeld worden ze weggelaten.

## "Wat als…?"-video's

Informatieve video's met een live teller, filmische zinnen in beeld, sfeergeluid en een titel- en eindkaart. Je schrijft een scenario in JSON (zie `scenarios/zwart-gat.json`) en draait:

```bash
python3 shorts/watals.py shorts/scenarios/zwart-gat.json
```

Als achtergrond kan een ingebouwde simulatie dienen (`"achtergrond": "zwartgat"`) of je eigen video (`"achtergrond": "input/beelden.mp4"`), bijvoorbeeld gameplay of AI-gegenereerde beelden.
