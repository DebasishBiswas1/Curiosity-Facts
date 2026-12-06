"""
Step 4b: join the scene clips into one Short and mix in background music (optional).
"""
import random
import subprocess
from pathlib import Path

import config

MUSIC_DIR = Path(__file__).resolve().parent.parent / "music"


def _pick_music():
    tracks = [p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")]
    return random.choice(tracks) if tracks and config.MUSIC_VOLUME > 0 else None


def assemble(clips, out_file: Path) -> Path:
    music = _pick_music()
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for c in clips:
        cmd += ["-i", str(c)]
    n = len(clips)
    parts = "".join(f"[{i}:v][{i}:a]" for i in range(n))
    graph = f"{parts}concat=n={n}:v=1:a=1[v][voice]"
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        graph += (f";[{n}:a]volume={config.MUSIC_VOLUME},afade=t=in:d=1[bg]"
                  f";[voice][bg]amix=inputs=2:duration=first:normalize=0[a]")
        audio_label = "[a]"
        print(f"[assemble] music: {music.name}")
    else:
        audio_label = "[voice]"
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", audio_label,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-r", str(config.FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", str(out_file)]
    subprocess.run(cmd, check=True)
    print(f"[assemble] wrote {out_file}")
    return out_file
