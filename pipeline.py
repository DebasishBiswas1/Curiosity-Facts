"""
Make (and upload) today's Short:   python pipeline.py
Preview without AI or upload:      python pipeline.py --demo --no-upload --voice silent
Re-use a saved plan:               python pipeline.py --plan out/2026-12-07/plan.json --no-upload
"""
import argparse
import json
import zlib
from datetime import date
from pathlib import Path

import config
from src import history
from src.assemble import assemble
from src.plan import Plan
from src.render import render_scenes
from src.voice import make_voice

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="use sample_plan.json instead of Gemini")
    ap.add_argument("--plan", help="path to an existing plan.json")
    ap.add_argument("--no-upload", action="store_true", help="make the video but don't upload")
    ap.add_argument("--voice", choices=["kokoro", "edge", "silent"], help="override config.VOICE_ENGINE")
    args = ap.parse_args()

    out = ROOT / "out" / date.today().isoformat()
    out.mkdir(parents=True, exist_ok=True)

    # 1. Idea
    if args.demo or args.plan:
        src = Path(args.plan) if args.plan else ROOT / "sample_plan.json"
        plan = Plan(**json.loads(src.read_text(encoding="utf-8")))
        print(f"[idea] loaded {src.name}: {plan.title}")
    else:
        from src.idea import make_plan
        plan = make_plan(history.recent_titles())
    (out / "plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")

    # 2. Voice
    voices, durations, timings = make_voice(plan.scenes, out / "voice", engine=args.voice)

    # 3-4. Animate + assemble
    seed = zlib.crc32(plan.title.encode()) % 10_000
    clips = render_scenes(plan.scenes, voices, durations, timings, out / "render", seed)
    video = assemble(clips, out / "short.mp4")

    # 5. Upload
    if args.no_upload:
        print(f"Done (not uploaded): {video}")
        return
    from src.upload import upload
    vid = upload(video, plan)
    history.add(plan, vid)
    print("All done.")


if __name__ == "__main__":
    main()
