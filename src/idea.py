"""
Step 1: ask Gemini (free tier) for today's video plan, then fact-check it.
"""
import json
import os
import re
import time

from google import genai
from google.genai import types

import config
from src.plan import Plan, TEMPLATE_GUIDE


def _client():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY is not set. Get a free key at https://aistudio.google.com/apikey")
    return genai.Client(api_key=key)


def _version(name: str) -> float:
    """'models/gemini-3.6-flash' -> 3.6 (used to prefer the newest model)."""
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else 0.0


def _models(client):
    """Which models to try, best first.
    1. GEMINI_MODEL env var, if set.
    2. Otherwise ask Google which models this key can use, and pick text Flash models, newest first
       (full Flash before Flash-Lite, stable before preview). So renamed models never break the pipeline.
    """
    env = os.environ.get("GEMINI_MODEL")
    if env:
        return [env]
    skip = ("image", "tts", "audio", "live", "embedding", "robotics", "computer", "thinking-exp", "learnlm")
    found = []
    try:
        for m in client.models.list():
            name = m.name.split("/")[-1]
            actions = getattr(m, "supported_actions", None) or []
            if "flash" not in name or any(k in name for k in skip):
                continue
            if actions and "generateContent" not in actions:
                continue
            found.append(name)
    except Exception as e:
        print(f"  could not list models ({str(e)[:120]}), using config.GEMINI_MODELS")
    found.sort(key=lambda n: ("preview" in n or "exp" in n, "lite" in n, -_version(n), len(n)))
    chosen = found[:4] + [m for m in config.GEMINI_MODELS if m not in found]
    print(f"  models to try: {chosen}")
    return chosen


_MODEL_CACHE = []


def _ask_json(client, prompt: str) -> dict:
    """Call Gemini asking for JSON. Tries each model, retries on rate limits, skips models that don't exist."""
    if not _MODEL_CACHE:
        _MODEL_CACHE.extend(_models(client))
    last_err = None
    for model in list(_MODEL_CACHE):
        for attempt in range(3):
            try:
                r = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                text = r.text or ""
                text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
                return json.loads(text)
            except Exception as e:  # rate limit, bad JSON, model renamed...
                last_err = e
                msg = str(e)
                print(f"  Gemini ({model}) attempt {attempt + 1} failed: {msg[:160]}")
                not_free = "RESOURCE_EXHAUSTED" in msg and "limit: 0" in msg   # model not in the free tier
                if not_free or "404" in msg or "NOT_FOUND" in msg or msg.startswith("400"):
                    if model in _MODEL_CACHE:
                        _MODEL_CACHE.remove(model)   # skip this model for the rest of the run
                    break
                time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"All Gemini models failed: {last_err}")


def _idea_prompt(recent_titles, feedback: str) -> str:
    recent = "\n".join(f"- {t}" for t in recent_titles) or "- (none yet)"
    return f"""You write scripts for a YouTube Shorts channel.
Niche: {config.NICHE}
Audience: {config.AUDIENCE}
Tone: {config.TONE}

Pick ONE specific, surprising, TRUE fact or mini-story for today's Short.
Do NOT repeat or closely resemble these past videos:
{recent}

Rules:
- Total narration {config.MIN_WORDS}-{config.MAX_WORDS} words, 5 to 7 scenes.
- Must work for ALL ages (kids to grandparents): simple words, vivid everyday comparisons
  (buses, football fields, bathtubs, popcorn), a sense of wonder. No jargon without a quick explanation.
- Scene 1 is a "hook": one jaw-dropping line under 12 words that makes people NEED the answer.
  Use a pattern like a shocking claim ("There is a planet where it rains glass."), a "what if" question,
  or a myth to bust. Its headline is the 3-5 word version of the hook.
- Middle scenes explain step by step, each with ONE visual idea, each line adding a new surprise.
  Short punchy sentences. Talk to the viewer as "you".
- Last scene is an "outro" asking a fun, easy question viewers can answer in one word in the comments.
- Mark the 1-2 most important words in each narration line with asterisks, like *glass* or *nine times*.
  Also use asterisks for key words in headlines.
- Only state well-established facts. Use round, widely-cited numbers. No speculation stated as fact.
- No "Did you know". No emojis. Write numbers the way they should be spoken ("about 300 thousand").
- Title: under 60 characters, curiosity-driven, no clickbait lies.
{TEMPLATE_GUIDE}
{feedback}
Return ONLY JSON in this shape:
{{"topic": "short topic name",
  "title": "...",
  "description": "2 sentence description of the video",
  "tags": ["5 to 10 tags"],
  "scenes": [{{"template": "hook", "narration": "...", "headline": "...",
              "label_a": "", "label_b": "", "color_a": "", "color_b": "",
              "value": 0, "unit": "", "ratio": 1, "rings": false}}]}}"""


def _check_prompt(plan: Plan) -> str:
    lines = "\n".join(f"{i + 1}. {s.narration}" for i, s in enumerate(plan.scenes))
    return f"""You are a strict astronomy fact-checker for a science channel.
Check every factual claim in this script (topic: {plan.topic}).
Approximations are fine if they are the commonly cited value. Flag anything false, misleading,
outdated, or stated with false certainty.

{lines}

Return ONLY JSON: {{"ok": true or false, "problems": ["line N: what is wrong and the correct fact"]}}"""


def make_plan(recent_titles) -> Plan:
    client = _client()
    feedback = ""
    for attempt in range(1, config.MAX_IDEA_ATTEMPTS + 1):
        print(f"[idea] generating plan (attempt {attempt})")
        data = _ask_json(client, _idea_prompt(recent_titles, feedback))
        try:
            plan = Plan(**data)
        except Exception as e:
            feedback = f"\nYour previous answer had an invalid structure ({str(e)[:200]}). Follow the JSON shape exactly."
            continue

        words = plan.word_count()
        if not (config.MIN_WORDS - 15 <= words <= config.MAX_WORDS + 20) or len(plan.scenes) < 4:
            feedback = f"\nYour previous script had {words} words and {len(plan.scenes)} scenes. Fix the length."
            continue

        if config.FACT_CHECK:
            print("[idea] fact-checking")
            verdict = _ask_json(client, _check_prompt(plan))
            if not verdict.get("ok", False):
                problems = "; ".join(verdict.get("problems", []))[:800]
                print(f"[idea] fact-check rejected: {problems}")
                feedback = f"\nA fact-checker rejected your previous script about '{plan.topic}' for: {problems}. Write a corrected or different script."
                continue

        print(f"[idea] OK: {plan.title} ({words} words, {len(plan.scenes)} scenes)")
        return plan
    raise RuntimeError("Could not get a valid, fact-checked plan. Nothing will be uploaded today.")
