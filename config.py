"""
All the knobs for your channel live here.
Change these values instead of editing the pipeline code.
"""

# ---------- Channel / content ----------
NICHE = "Mind-blowing space and astronomy facts"
AUDIENCE = "everyone from 8 to 80, no science background needed"
TONE = "playful, awe-struck and accurate, like a fun science teacher; short punchy sentences"

# Target narration length. ~2.5 words/sec -> 110 words is about 45 seconds.
MIN_WORDS = 90
MAX_WORDS = 125
MAX_SECONDS = 58          # YouTube Shorts sweet spot; audio is sped up slightly if over

# How many past titles to show Gemini so it doesn't repeat topics
HISTORY_WINDOW = 80

# ---------- Gemini (free tier) ----------
# The pipeline asks Google which Flash models your key can use and picks the newest automatically.
# These are only a fallback. To force one model, set a GEMINI_MODEL secret/env var (e.g. gemini-3.6-flash).
GEMINI_MODELS = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.1-flash-lite"]
FACT_CHECK = True          # second Gemini pass that rejects wrong facts
MAX_IDEA_ATTEMPTS = 3

# ---------- Voice ----------
# "kokoro" = free offline neural voice (best, default; model downloads once from GitHub)
# "edge"   = free Microsoft Edge online voice (lighter install, unofficial service)
# "silent" = no voice, for testing the animation only
VOICE_ENGINE = "kokoro"
KOKORO_VOICE = "am_michael"     # male: am_michael, am_fenrir, bm_george | female: af_heart, af_bella, bf_emma
VOICE_SPEED = 1.08              # 1.0 = normal; Shorts feel better slightly quick
EDGE_VOICE = "en-US-GuyNeural"
PAUSE_AFTER_SCENE = 0.35        # seconds of breathing room after each scene

# ---------- Video ----------
WIDTH, HEIGHT = 1080, 1920      # vertical Short
FPS = 30
MUSIC_VOLUME = 0.10             # background music level (0 = off). Put .mp3 files in music/

# ---------- YouTube ----------
# Unverified API projects get uploads locked to "private" anyway.
# Keep "private" and flip videos to public in YouTube Studio, until your project passes the audit.
PRIVACY = "private"
CATEGORY_ID = "28"              # 28 = Science & Technology, 27 = Education
DEFAULT_TAGS = ["space", "astronomy", "space facts", "science", "universe", "shorts"]
DISCLOSURE = "Animated with code. Narration voice is AI-generated."
