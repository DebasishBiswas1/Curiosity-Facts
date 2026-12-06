"""
Step 4a: render each scene to its own .mp4 (animation + captions + voice + sound effects).
"""
from pathlib import Path

from manim import register_font, tempconfig

import config
from src.scenes import TEMPLATES
from src.sfx import make_sfx

FONT_FILE = Path(__file__).resolve().parent.parent / "fonts" / "Poppins-Bold.ttf"


def render_scenes(scenes, voice_paths, durations, timings, out_dir: Path, seed: int):
    out_dir.mkdir(parents=True, exist_ok=True)
    sfx = make_sfx(out_dir / "sfx")
    total = sum(durations)
    offset = 0.0
    clips = []
    for i, (spec, audio, dur, words) in enumerate(zip(scenes, voice_paths, durations, timings)):
        base = TEMPLATES[spec.template]
        cls = type(f"S{i}_{spec.template}", (base,), {
            "spec": spec, "audio_path": str(Path(audio).resolve()), "clip_len": dur,
            "star_seed": seed, "tail_pause": config.PAUSE_AFTER_SCENE,
            "word_times": words, "video_offset": offset, "video_total": total,
            "scene_index": i, "scene_count": len(scenes), "sfx": sfx,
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
        offset += dur
        print(f"[render] scene {i + 1}/{len(scenes)} '{spec.template}' {dur:.1f}s")
    return clips
