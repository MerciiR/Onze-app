"""Gesynthetiseerde geluidseffecten (geen copyright). Alles mono float32 op 48 kHz."""
import numpy as np

SR = 48000
_rng = np.random.default_rng(7)


def _t(d):
    return np.arange(int(d * SR)) / SR


def _ruis(d):
    return _rng.standard_normal(int(d * SR)).astype(np.float32)


def _lp(x, a):
    """Simpele eenpolige laagdoorlaat (a dicht bij 1 = donkerder)."""
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x).astype(np.float32)


def _bp(x, lo, hi):
    from scipy.signal import butter, sosfilt
    sos = butter(2, [lo, hi], 'bandpass', fs=SR, output='sos')
    return sosfilt(sos, x).astype(np.float32)


def _fade(x, a=0.3, b=0.5):
    n = len(x)
    e = np.ones(n, np.float32)
    na, nb = min(int(a * SR), n // 2), min(int(b * SR), n // 2)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nb:
        e[-nb:] = np.linspace(1, 0, nb)
    return x * e


def wind(d):
    x = _lp(_ruis(d), 0.995)
    mod = 0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * _t(d) + 1.3)
    return _fade(x / (np.abs(x).max() + 1e-9) * mod * 0.25, 1.0, 1.0)


def jungle(d):
    t = _t(d)
    bed = _bp(_ruis(d), 2500, 7000) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t) ** 2)   # insecten
    bed = bed / (np.abs(bed).max() + 1e-9) * 0.06
    out = bed + wind(d) * 0.4
    for _ in range(int(d * 1.5)):                                                     # vogeltjes
        s = _rng.uniform(0, max(d - 0.5, 0.01))
        f0 = _rng.uniform(1800, 3800)
        n = int(_rng.uniform(0.08, 0.2) * SR)
        tt = np.arange(n) / SR
        f = f0 * (1 + 0.25 * np.sin(2 * np.pi * _rng.uniform(15, 40) * tt))
        tjilp = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / tt[-1]) * 0.07
        i = int(s * SR)
        out[i:i + n] += tjilp[:len(out) - i]
    return _fade(out.astype(np.float32), 0.8, 0.8)


def ritsel(d=1.2):
    x = _bp(_ruis(d), 1500, 6000)
    e = np.zeros(len(x), np.float32)
    for _ in range(14):
        i = int(_rng.uniform(0, d - 0.1) * SR)
        n = int(0.06 * SR)
        e[i:i + n] += np.exp(-np.arange(n) / (0.015 * SR))
    return (x * e / (np.abs(x).max() + 1e-9) * 0.5).astype(np.float32)


def sis(d=1.6):
    x = _bp(_ruis(d), 3000, 9000)
    t = _t(d)
    env = np.minimum(t / 0.15, 1) * np.clip((d - t) / 0.5, 0, 1)
    return (x / (np.abs(x).max() + 1e-9) * env * 0.45).astype(np.float32)


def woosh(d=0.45):
    t = _t(d)
    x = _ruis(d)
    lo = _bp(x, 300, 1200)
    hi = _bp(x, 1200, 5000)
    m = t / d
    y = lo * (1 - m) + hi * m
    env = np.sin(np.pi * m) ** 2
    return (y / (np.abs(y).max() + 1e-9) * env * 0.35).astype(np.float32)


def klap(d=0.5):
    t = _t(d)
    boem = np.sin(2 * np.pi * (90 - 50 * t / d) * t) * np.exp(-t * 14)
    tik = _lp(_ruis(d), 0.6) * np.exp(-t * 60)
    return ((boem * 0.7 + tik * 0.3) * 0.8).astype(np.float32)


def _klop(sterkte=1.0):
    d = 0.18
    t = _t(d)
    return (np.sin(2 * np.pi * 55 * t) * np.exp(-t * 28) * sterkte).astype(np.float32)


def hart(d, bpm=110, eind_bpm=None, stop=False):
    out = np.zeros(int(d * SR), np.float32)
    t, k = 0.1, 0
    while t < d - 0.3:
        frac = t / d
        b = bpm if eind_bpm is None else bpm + (eind_bpm - bpm) * frac
        sterkte = 0.9 * (1 - 0.7 * frac) if stop else 0.8
        for dt, s in ((0, 1.0), (0.16, 0.6)):
            i = int((t + dt) * SR)
            kl = _klop(s * sterkte)
            out[i:i + len(kl)] += kl[:max(0, len(out) - i)]
        t += 60 / b
        k += 1
    return out


def hart_stop(d):
    return hart(d, bpm=80, eind_bpm=34, stop=True)


def adem(d):
    t = _t(d)
    x = _bp(_ruis(d), 400, 2500)
    # ademhalingen worden korter en zachter
    fase = np.sin(2 * np.pi * np.cumsum(0.55 - 0.35 * t / d) / SR)
    env = np.clip(fase, 0, 1) ** 2 * (1 - 0.85 * t / d)
    return (x / (np.abs(x).max() + 1e-9) * env * 0.3).astype(np.float32)


def zoem(d):
    t = _t(d)
    y = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((55, 0.5), (110.4, 0.25), (220.9, 0.08)))
    y *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.5 * t)
    return _fade((y * 0.18).astype(np.float32), 0.5, 0.8)


def heli(d):
    t = _t(d)
    x = _lp(_ruis(d), 0.97)
    puls = (0.5 + 0.5 * np.sin(2 * np.pi * 11 * t)) ** 4
    y = x / (np.abs(x).max() + 1e-9) * (0.25 + 0.75 * puls)
    return _fade((y * 0.35).astype(np.float32), 1.0, 1.5)


def onthulling(d=2.5):
    """Riser naar een reveal."""
    t = _t(d)
    f = 120 * (1 + 3 * (t / d) ** 2)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.15 + _bp(_ruis(d), 2000, 8000) * 0.05 * (t / d)
    return (y * (t / d) ** 1.5).astype(np.float32)


def finale(d=2.5):
    t = _t(d)
    y = np.zeros_like(t)
    for i, f in enumerate((523.3, 659.3, 784.0, 1046.5)):
        s = i * 0.09
        m = t >= s
        tt = t[m] - s
        y[m] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.6) * 0.09
    return y.astype(np.float32)


def hoeven(d):
    out = np.zeros(int(d * SR), np.float32)
    t = 0.05
    while t < d - 0.2:
        for dt in (0, 0.09, 0.2):
            i = int((t + dt) * SR)
            n = int(0.06 * SR)
            klik = _bp(_ruis(0.06), 300, 2500) * np.exp(-np.arange(n) / (0.01 * SR)) * 0.25
            out[i:i + n] += klik[:max(0, len(out) - i)]
        t += 0.42
    return _fade(out, 0.4, 0.4)


def fluit(d=1.8):
    t = _t(d)
    y = sum(np.sin(2 * np.pi * f * t) for f in (440, 554, 659)) / 3
    env = np.minimum(t / 0.1, 1) * np.clip((d - t) / 0.4, 0, 1)
    return (y * env * 0.18 + _bp(_ruis(d), 1500, 4000) * env * 0.03).astype(np.float32)


def mensen(d):
    x = _bp(_ruis(d), 250, 1800)
    t = _t(d)
    mod = 0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 3.1 * t) * np.sin(2 * np.pi * 1.7 * t + 0.6))
    return _fade((x / (np.abs(x).max() + 1e-9) * mod * 0.12).astype(np.float32), 0.6, 0.6)


def zap(d=1.1):
    """Tijdsprong: oplopende zoem + elektrische knetter + boem."""
    t = _t(d)
    f = 80 * (1 + 25 * (t / d) ** 2)
    sweep = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.18 * np.minimum(t / 0.05, 1)
    knetter = _bp(_ruis(d), 2000, 9000) * (_rng.random(len(t)) > 0.97) * 0.6
    y = sweep + knetter * 0.4
    y *= np.clip((d - t) / 0.15, 0, 1)
    return (y + np.pad(klap(0.5), (int((d - 0.35) * SR), 0))[:len(t)] * 0.9).astype(np.float32)


def golven(d):
    t = _t(d)
    x = _lp(_ruis(d), 0.985)
    golf = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * t / 4.5)) ** 3
    y = x / (np.abs(x).max() + 1e-9) * golf * 0.3
    return _fade((y + jungle(d) * 0.3).astype(np.float32), 0.6, 0.6)


def klik(d=0.35):
    t = _t(d)
    a = _bp(_ruis(d), 2000, 8000) * np.exp(-t * 120)
    b = np.roll(_bp(_ruis(d), 1500, 6000) * np.exp(-t * 90), int(0.07 * SR))
    return ((a + b * 0.8) * 0.6).astype(np.float32)


def brul(d=1.8):
    t = _t(d)
    f0 = 70 + 25 * np.sin(2 * np.pi * 3 * t)
    toon = np.sign(np.sin(2 * np.pi * np.cumsum(f0) / SR)) * 0.5
    ruw = _lp(_ruis(d), 0.9)
    y = _lp((toon * 0.6 + ruw * 0.8).astype(np.float32), 0.8)
    env = np.minimum(t / 0.2, 1) * np.clip((d - t) / 0.7, 0, 1)
    return (y / (np.abs(y).max() + 1e-9) * env * 0.55).astype(np.float32)


def vuur(d):
    x = _lp(_ruis(d), 0.97) * 0.5
    kn = np.zeros(int(d * SR), np.float32)
    for _ in range(int(d * 25)):
        i = _rng.integers(0, max(len(kn) - 600, 1))
        n = 400
        kn[i:i + n] += _bp(_ruis(n / SR), 1500, 7000) * np.exp(-np.arange(n) / 60) * _rng.uniform(0.2, 0.6)
    y = x / (np.abs(x).max() + 1e-9) * 0.25 + kn
    return _fade(y.astype(np.float32), 0.8, 0.5)


def lava(d):
    t = _t(d)
    rommel = _lp(_ruis(d), 0.997)
    rommel = rommel / (np.abs(rommel).max() + 1e-9) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.3 * t))
    bubbels = np.zeros_like(t)
    for _ in range(int(d * 3)):
        i = _rng.integers(0, max(len(t) - 9000, 1))
        n = 9000
        tt = np.arange(n) / SR
        bubbels[i:i + n] += np.sin(2 * np.pi * (60 + 200 * tt) * tt) * np.exp(-tt * 12) * 0.4
    return _fade(((rommel * 0.4 + bubbels) * 0.6).astype(np.float32), 0.5, 0.8)


def storm(d):
    x = _bp(_ruis(d), 300, 3000)
    t = _t(d)
    mod = 0.5 + 0.5 * np.sin(2 * np.pi * 0.23 * t) * np.sin(2 * np.pi * 0.11 * t + 1)
    return _fade((x / (np.abs(x).max() + 1e-9) * (0.15 + 0.2 * mod)).astype(np.float32), 0.8, 0.8)


def hamer(d):
    """Timmerwerf: houten klopjes op een onregelmatig ritme."""
    out = np.zeros(int(d * SR), np.float32)
    rng = np.random.default_rng(5)
    t = 0.05
    while t < d - 0.2:
        i = int(t * SR)
        k = _t(0.12)
        tik = (_bp(_ruis(0.12), 300, 1800) * np.exp(-k * 45) + np.sin(2 * np.pi * rng.uniform(180, 260) * k) * np.exp(-k * 35)) * 0.35
        out[i:i + len(tik)] += tik[:len(out) - i]
        t += rng.uniform(0.18, 0.42)
    return out


def salvo(d=1.2):
    """Mitrailleur-salvo (kort ratelen)."""
    out = np.zeros(int(d * SR), np.float32)
    t = 0.0
    while t < d - 0.1:
        i = int(t * SR)
        k = _t(0.09)
        knal = (_lp(_ruis(0.09), 0.3) * np.exp(-k * 70) + np.sin(2 * np.pi * 70 * k) * np.exp(-k * 40) * 0.8) * 0.55
        out[i:i + len(knal)] += knal[:len(out) - i]
        t += 0.085
    return _fade(out, 0.0, 0.15)


# effecten die de hele shot duren vs. korte accenten aan het begin
DOORLOPEND = {'wind': wind, 'jungle': jungle, 'hart': hart, 'hart_stop': hart_stop, 'adem': adem,
              'zoem': zoem, 'heli': heli, 'hoeven': hoeven, 'mensen': mensen,
              'golven': golven, 'vuur': vuur, 'lava': lava, 'storm': storm, 'hamer': hamer}
ACCENT = {'ritsel': (ritsel, 0.6), 'sis': (sis, 0.2), 'woosh': (woosh, 0.1), 'klap': (klap, 0.55),
          'onthulling': (onthulling, -1.6), 'finale': (finale, -0.4), 'fluit': (fluit, 0.3),
          'zap': (zap, 0.0), 'klik': (klik, 0.0), 'brul': (brul, 0.0), 'salvo': (salvo, 0.0)}


def spoor(shots, grenzen, totaal):
    """grenzen: [(start, eind)] per shot in seconden. Geeft een sfx-spoor + woosh bij elke cut."""
    out = np.zeros(int(totaal * SR) + SR, np.float32)

    def leg(x, start):
        i = max(int(start * SR), 0)
        n = min(len(x), len(out) - i)
        if n > 0:
            out[i:i + n] += x[:n]

    for k, (shot, (a, b)) in enumerate(zip(shots, grenzen)):
        for naam in shot.get('sfx', []):
            if '@' in naam:                      # naam@sec: vanaf begin (>=0) of vanaf eind (<0)
                naam, o = naam.split('@')
                o = float(o)
                start = a + o if o >= 0 else b + o
                if naam in DOORLOPEND:
                    leg(_fade(DOORLOPEND[naam](max(b - start + 0.4, 0.3)), 0.1, 0.4), start)
                elif naam in ACCENT:
                    leg(ACCENT[naam][0](), start)
                continue
            if naam in DOORLOPEND:
                leg(_fade(DOORLOPEND[naam](b - a + 0.4), 0.15, 0.4), a)
            elif naam in ACCENT:
                f, off = ACCENT[naam]
                if naam == 'finale':
                    leg(f(), b + off)
                else:
                    leg(f(), a + off if off >= 0 else a + off)
        if k:
            leg(woosh(), a - 0.22)
    return out[:int(totaal * SR)]
