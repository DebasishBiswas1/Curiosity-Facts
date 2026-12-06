"""
Step 4a: render each scene to its own .mp4 (animation + captions + voice).
"""
from pathlib import Path

from manim import register_font, tempconfig

import config
from src.scenes import TEMPLATES

FONT_FILE = Path(__file__).resolve().parent.parent / "fonts" / "Poppins-Bold.ttf"


def render_scenes(scenes, voice_paths, durations, out_dir: Path, seed: int):
    out_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for i, (spec, audio, dur) in enumerate(zip(scenes, voice_paths, durations)):
        base = TEMPLATES[spec.template]
        cls = type(f"S{i}_{spec.template}", (base,), {
            "spec": spec, "audio_path": str(Path(audio).resolve()), "clip_len": dur,
            "star_seed": seed, "tail_pause": config.PAUSE_AFTER_SCENE,
        })
        settings = {
            "pixel_width": config.WIDTH, "pixel_height": config.HEIGHT,
            "frame_width": 9.0, "frame_height": 16.0, "frame_rate": config.FPS,
            "media_dir": str((out_dir / "manim").resolve()),
            "output_file": f"scene_{i}", "disable_caching": True,
            "verbosity": "ERROR", "progress_bar": "none", "write_to_movie": True,
        }
        with tempconfig(settings), register_font(str(FONT_FILE)):
            scene = cls()
            scene.render()
            clip = Path(scene.renderer.file_writer.movie_file_path)
        clips.append(clip)
        print(f"[render] scene {i + 1}/{len(scenes)} '{spec.template}' {dur:.1f}s")
    return clips
