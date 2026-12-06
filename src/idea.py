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


def _models():
    env = os.environ.get("GEMINI_MODEL")
    return [env] if env else list(config.GEMINI_MODELS)


def _ask_json(client, prompt: str, temperature: float) -> dict:
    """Call Gemini asking for JSON. Tries each model, retries on rate limits."""
    last_err = None
    for model in _models():
        for attempt in range(3):
            try:
                r = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=temperature,
                    ),
                )
                text = r.text or ""
                text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
                return json.loads(text)
            except Exception as e:  # rate limit, bad JSON, model renamed...
                last_err = e
                print(f"  Gemini ({model}) attempt {attempt + 1} failed: {str(e)[:160]}")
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
- Scene 1 is a "hook" that creates curiosity in under 3 seconds. Last scene is an "outro" with a question.
- Middle scenes explain the fact step by step, each with ONE visual idea.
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
        data = _ask_json(client, _idea_prompt(recent_titles, feedback), temperature=1.0)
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
            verdict = _ask_json(client, _check_prompt(plan), temperature=0.1)
            if not verdict.get("ok", False):
                problems = "; ".join(verdict.get("problems", []))[:800]
                print(f"[idea] fact-check rejected: {problems}")
                feedback = f"\nA fact-checker rejected your previous script about '{plan.topic}' for: {problems}. Write a corrected or different script."
                continue

        print(f"[idea] OK: {plan.title} ({words} words, {len(plan.scenes)} scenes)")
        return plan
    raise RuntimeError("Could not get a valid, fact-checked plan. Nothing will be uploaded today.")
