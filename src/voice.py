"""
Step 2: turn each scene's narration into a .wav file.
Returns the duration of each clip, which decides how long each animation runs.
"""
import asyncio
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

import config
from src.plan import spoken

SR = 24000  # sample rate used for every clip


def _pad(audio: np.ndarray) -> np.ndarray:
    return np.concatenate([audio, np.zeros(int(SR * config.PAUSE_AFTER_SCENE), dtype=np.float32)])


# ---------- engines ----------
MODELS = Path(__file__).resolve().parent.parent / "models"
KOKORO_FILES = {
    "kokoro-v1.0.int8.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}
_kokoro = None


def _kokoro_tts(text: str) -> np.ndarray:
    """Kokoro voice via ONNX: free, offline, no GPU or torch needed (~120 MB model, downloaded once)."""
    global _kokoro
    if _kokoro is None:
        import urllib.request
        from kokoro_onnx import Kokoro
        MODELS.mkdir(exist_ok=True)
        for name, url in KOKORO_FILES.items():
            if not (MODELS / name).exists():
                print(f"[voice] downloading {name} (one time)")
                urllib.request.urlretrieve(url, MODELS / name)
        _kokoro = Kokoro(str(MODELS / "kokoro-v1.0.int8.onnx"), str(MODELS / "voices-v1.0.bin"))
    audio, sr = _kokoro.create(text, voice=config.KOKORO_VOICE, speed=config.VOICE_SPEED, lang="en-us")
    assert sr == SR, f"unexpected sample rate {sr}"
    return np.asarray(audio, dtype=np.float32)


def _edge_tts(text: str, tmp: Path) -> np.ndarray:
    import edge_tts
    mp3 = tmp.with_suffix(".mp3")
    asyncio.run(edge_tts.Communicate(text, config.EDGE_VOICE).save(str(mp3)))
    wav = tmp.with_suffix(".edge.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(SR), str(wav)], check=True)
    audio, _ = sf.read(wav, dtype="float32")
    return audio


def _silent_tts(text: str) -> np.ndarray:
    seconds = max(1.5, len(text.split()) / 2.5)
    return np.zeros(int(SR * seconds), dtype=np.float32)


def _syllables(word: str) -> int:
    import re
    w = re.sub(r"[^a-z]", "", word.lower())
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups) - (1 if w.endswith("e") and len(groups) > 1 else 0)
    if any(ch.isdigit() for ch in word):
        n = 2 * len(re.sub(r"\D", "", word))      # digits are spoken slowly
    return max(1, n)


def word_times(narration: str, wav: Path):
    """Estimate when each word is spoken (start, end in seconds).
    Kokoro doesn't report timestamps, so: find where speech starts/ends,
    then share that time between words by syllable count, with pauses at punctuation."""
    audio, sr = sf.read(wav, dtype="float32")
    env = np.abs(audio)
    win = int(sr * 0.02)
    if len(env) > win:
        env = np.convolve(env, np.ones(win) / win, mode="same")
    voiced = np.where(env > max(env.max() * 0.06, 1e-4))[0]
    t0, t1 = (voiced[0] / sr, voiced[-1] / sr) if len(voiced) else (0.0, len(audio) / sr)

    words = narration.split()
    pauses = [0.25 if w.rstrip("*\"'").endswith((".", "!", "?")) else 0.1 if w.rstrip("*\"'").endswith((",", ";", ":")) else 0.0
              for w in words]
    pauses[-1] = 0.0
    weights = [_syllables(w) + 0.4 for w in words]
    talk = max(0.2, (t1 - t0) - sum(pauses))
    unit = talk / sum(weights)
    times, t = [], t0
    for w, p in zip(weights, pauses):
        times.append((round(t, 3), round(t + w * unit, 3)))
        t += w * unit + p
    return times


def _speed_up(path: Path, factor: float):
    tmp = path.with_suffix(".fast.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
                    "-filter:a", f"atempo={factor:.3f}", str(tmp)], check=True)
    tmp.replace(path)


# ---------- public ----------
def make_voice(scenes, out_dir: Path, engine: str = None):
    engine = engine or config.VOICE_ENGINE
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, s in enumerate(scenes):
        p = out_dir / f"voice_{i}.wav"
        text = spoken(s.narration)
        if engine == "kokoro":
            audio = _kokoro_tts(text)
        elif engine == "edge":
            audio = _edge_tts(text, p)
        else:
            audio = _silent_tts(text)
        sf.write(p, _pad(audio), SR)
        paths.append(p)
        print(f"[voice] scene {i + 1}/{len(scenes)} ({engine})")

    durations = [sf.info(p).duration for p in paths]
    total = sum(durations)
    if total > config.MAX_SECONDS:
        factor = min(total / config.MAX_SECONDS, 1.2)
        print(f"[voice] {total:.1f}s is too long, speeding up x{factor:.2f}")
        for p in paths:
            _speed_up(p, factor)
        durations = [sf.info(p).duration for p in paths]
    print(f"[voice] total {sum(durations):.1f}s")
    timings = [word_times(s.narration, p) for s, p in zip(scenes, paths)]
    return paths, durations, timings
