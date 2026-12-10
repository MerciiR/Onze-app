"""Natuurlijke voice-over met Kokoro (lokaal, gratis). Model wordt bij eerste gebruik gedownload."""
from pathlib import Path

import numpy as np

MAP = Path(__file__).parent / 'modellen' / 'kokoro'
REPO = 'onnx-community/Kokoro-82M-v1.0-ONNX'
STEMMEN = ['af_heart', 'af_bella', 'bm_george', 'bm_fable', 'am_michael', 'am_fenrir', 'am_puck', 'bf_emma',
           'am_onyx', 'am_adam', 'am_eric', 'am_liam', 'bm_lewis', 'bm_daniel', 'af_nicole', 'bf_isabella']

_k = None


def _laad():
    global _k
    if _k:
        return _k
    from huggingface_hub import hf_hub_download
    from kokoro_onnx import Kokoro
    MAP.mkdir(parents=True, exist_ok=True)
    model = hf_hub_download(REPO, 'onnx/model.onnx', local_dir=MAP)
    vpad = MAP / 'voices.npz'
    if vpad.exists() and set(np.load(vpad).files) != set(STEMMEN):
        vpad.unlink()
    if not vpad.exists():
        v = {n: np.fromfile(hf_hub_download(REPO, f'voices/{n}.bin', local_dir=MAP), np.float32).reshape(-1, 1, 256)
             for n in STEMMEN}
        np.savez(vpad, **v)
    _k = Kokoro(model, str(vpad))
    return _k


def spreek(tekst, stem='af_heart', snelheid=0.92, taal='en-us'):
    """Geeft (samples float32 mono, samplerate)."""
    s, sr = _laad().create(tekst, voice=stem, speed=snelheid, lang=taal)
    return np.asarray(s, np.float32), sr
