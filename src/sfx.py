"""
Tiny sound effects, synthesised with numpy, so there's nothing to download or license.
  whoosh: scene transitions     pop: things appearing     ding: a number lands     riser: under the hook
"""
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100


def _env(n, attack=0.01, release=0.6):
    t = np.linspace(0, 1, n)
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    r = np.clip((1 - t) / max(release, 1e-4), 0, 1)
    return a * r


def _whoosh(dur=0.45):
    n = int(SR * dur)
    noise = np.random.default_rng(1).normal(0, 1, n)
    # sweep a simple low-pass filter from dark to bright and back
    cut = np.sin(np.linspace(0, np.pi, n)) * 0.25 + 0.02
    out, y = np.zeros(n), 0.0
    for i in range(n):
        y += cut[i] * (noise[i] - y)
        out[i] = y
    return out / (np.abs(out).max() + 1e-9) * _env(n, 0.35, 0.65)


def _pop(dur=0.12):
    n = int(SR * dur)
    t = np.arange(n) / SR
    freq = 900 * np.exp(-t * 18) + 300
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-t * 35)


def _ding(dur=0.9):
    n = int(SR * dur)
    t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 1318.5 * t) + 0.6 * np.sin(2 * np.pi * 1975.5 * t) + 0.3 * np.sin(2 * np.pi * 2637 * t)
    return tone / 1.9 * np.exp(-t * 5) * _env(n, 0.005, 0.9)


def _riser(dur=1.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    freq = 180 + 520 * (t / dur) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(freq) / SR)
    noise = np.random.default_rng(2).normal(0, 0.25, n)
    return (tone * 0.6 + noise * (t / dur)) * _env(n, 0.6, 0.15)


SOUNDS = {"whoosh": _whoosh, "pop": _pop, "ding": _ding, "riser": _riser}


def make_sfx(folder: Path) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, fn in SOUNDS.items():
        p = folder / f"{name}.wav"
        if not p.exists():
            sf.write(p, (fn() * 0.8).astype(np.float32), SR)
        paths[name] = str(p.resolve())
    return paths
