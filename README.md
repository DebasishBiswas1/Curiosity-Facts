# Space Shorts: a free, automated daily YouTube Short

Every morning at 9:00 AM IST, GitHub runs this repo and:

1. **Idea**: Gemini (free tier) picks a new space fact, writes a 35–55 second script, and splits it into scenes. A second Gemini pass fact-checks the script, and it's rewritten if anything is wrong.
2. **Voice**: Kokoro, a free offline neural voice, reads each scene.
3. **Animation**: Manim (the 3Blue1Brown engine) draws each scene from a template (planet, orbit, size comparison, counting number, travel, hook, outro). Every video shares the channel look: Cosmo the astronaut mascot, a colourful nebula, word-by-word pop captions (*emphasis* words in cyan), a progress bar, and synthesised whoosh/pop/ding sound effects.
4. **Assembly**: FFmpeg joins the scenes and mixes in optional background music.
5. **Upload**: the YouTube Data API uploads the video as **private**, flagged as containing AI-generated content.
6. **Memory**: the topic is added to `history.json`, so it's never repeated.

Total cost: ₹0. Your daily part is about 30 seconds: check the video in the YouTube Studio app and make it public.

---

## 0. What you need first

| Thing | Why | Cost |
|---|---|---|
| A Google account that owns your YouTube channel | Uploading | Free |
| A GitHub account | Runs the job daily on GitHub's servers, so your PC can be off | Free |
| Python 3.10–3.13 on your laptop | Only for the one-time login step (and local previews if you want them) | Free |

---

## 1. Get a Gemini API key (2 min)

1. Open https://aistudio.google.com/apikey and click **Create API key**.
2. Copy the key and keep it for step 4.

## 2. Allow uploads to your channel (15 min, one time)

1. Go to https://console.cloud.google.com, then **New project**. Name it, for example, `space-shorts`.
2. Open **APIs & Services → Library**, search for **YouTube Data API v3**, and click **Enable**.
3. Open **APIs & Services → OAuth consent screen**:
   - User type: **External**. Fill in the app name and your email.
   - Under **Audience / Test users**, add your own Gmail address.
   - Then click **Publish app** so the status says **In production**.
     ⚠️ If you skip this, Google expires the login every 7 days and uploads stop.
     You'll see an "unverified app" warning when you log in. That's fine for your own channel: click *Advanced → Go to app*.
4. Open **APIs & Services → Credentials → Create credentials → OAuth client ID**:
   - Application type: **Desktop app**.
   - Download the JSON file and save it next to `auth_once.py` as **`client_secret.json`**.
5. On your laptop, in this folder, run:
   ```bash
   pip install google-auth-oauthlib
   python auth_once.py
   ```
   A browser opens. Choose the account that owns your channel and click **Allow**. The script prints three values.

## 3. Put the code on GitHub (5 min)

1. Create a new repository on GitHub. Public gives unlimited free Actions minutes. Private gives 2,000 minutes a month, and each run takes about 10.
2. Upload every file from this folder **except** `client_secret.json` (`.gitignore` already excludes it).

## 4. Add the secrets (3 min)

In the repo: **Settings → Secrets and variables → Actions → New repository secret**. Add four secrets:

| Name | Value |
|---|---|
| `GEMINI_API_KEY` | from step 1 |
| `YT_CLIENT_ID` | printed by `auth_once.py` |
| `YT_CLIENT_SECRET` | printed by `auth_once.py` |
| `YT_REFRESH_TOKEN` | printed by `auth_once.py` |

## 5. Test run

1. Go to **Actions → Daily space Short → Run workflow**. Untick *Upload* for a dry run.
2. When it finishes (about 8–12 minutes), open the run and download the **short-N** artifact to watch the video.
3. Run it again with *Upload* ticked, then check YouTube Studio for the private video.

From now on it runs every day by itself. 🎉

---

## Your daily 30 seconds

Open the **YouTube Studio** app, find the new **private** video, watch it, and set it to **Public** (or delete it).

Why private? YouTube locks videos uploaded through a personal API project to private until that project passes YouTube's
[API compliance audit](https://support.google.com/youtube/contact/yt_api_form). You can apply for the audit later. If it's approved,
change `PRIVACY = "public"` in `config.py`. Until then, the manual step doubles as your quality check.

---

## Preview on your own computer (optional)

```bash
# Linux: sudo apt install ffmpeg libcairo2-dev libpango1.0-dev pkg-config
# macOS: brew install ffmpeg cairo pango pkg-config
# Windows: install FFmpeg and add it to PATH; Manim's pip wheels include cairo/pango
pip install -r requirements.txt

python pipeline.py --demo --no-upload --voice silent   # animation only, ~1 min, no API keys needed
python pipeline.py --demo --no-upload                  # with the Kokoro voice
python pipeline.py --no-upload                         # real Gemini idea (needs GEMINI_API_KEY)
```

The video is saved to `out/<date>/short.mp4`, with the script in `plan.json`.
To fix a script by hand and re-render it: edit `plan.json`, then run `python pipeline.py --plan out/<date>/plan.json`.

---

## Customise

Everything lives in **`config.py`**:

- `NICHE`, `AUDIENCE`, `TONE`: what the videos are about
- `KOKORO_VOICE`, `VOICE_SPEED`: the narrator (try `af_heart` for a female voice)
- `MUSIC_VOLUME`: add tracks to `music/` (see the README there)
- `MIN_WORDS` / `MAX_WORDS`: video length
- The cron line in `.github/workflows/daily.yml` sets the time (it's in UTC; 03:30 UTC = 9:00 AM IST)

To add a new kind of animation, write a class in `src/scenes.py`, add it to `TEMPLATES` there, and describe it in `TEMPLATE_GUIDE` in `src/plan.py`. Gemini will start using it.

---

## Growing the channel (and staying monetisable)

YouTube won't monetise channels that look mass-produced or templated without original value, and reviewers judge the channel as a whole. A few habits help:

- Watch each video before publishing. Delete weak ones.
- Every week or two, write the topic yourself: run with an edited `plan.json`, or add your own angle to `NICHE`.
- Reply to comments. The outro question is there to start conversations.
- Keep the AI disclosure in the description (already automatic).

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `invalid_grant` on upload | The login expired. Make sure the OAuth app is **In production** (step 2.3), run `auth_once.py` again, and update `YT_REFRESH_TOKEN`. |
| Gemini 404 / model not found | Google renamed its models. Update `GEMINI_MODELS` in `config.py` (copy the names from AI Studio). |
| Gemini 429 | The free-tier rate limit was hit. The job retries; if it keeps failing, use `gemini-flash-lite-latest` first. |
| `quotaExceeded` | More than about 6 uploads in a day (10,000 units, 1,600 per upload). Wait until tomorrow. |
| Schedule stopped running | GitHub pauses schedules on repos with no activity for 60 days. The daily history commit normally prevents this; re-enable the workflow from the Actions tab if it happens. |
| "Fact-check rejected" 3 times | Nothing is uploaded that day, by design. It usually works on the next run. |
