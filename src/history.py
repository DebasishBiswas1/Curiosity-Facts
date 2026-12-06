"""
Keeps history.json: every video made so far, so Gemini never repeats a topic.
GitHub Actions commits this file back to the repo after each run.
"""
import json
from datetime import date
from pathlib import Path

import config

FILE = Path(__file__).resolve().parent.parent / "history.json"


def load():
    if FILE.exists():
        return json.loads(FILE.read_text(encoding="utf-8") or "[]")
    return []


def recent_titles():
    return [f"{h['topic']} — {h['title']}" for h in load()[-config.HISTORY_WINDOW:]]


def add(plan, video_id):
    items = load()
    items.append({"date": date.today().isoformat(), "topic": plan.topic,
                  "title": plan.title, "video_id": video_id})
    FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
