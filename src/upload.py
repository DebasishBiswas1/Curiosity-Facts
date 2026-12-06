"""
Step 5: upload the finished Short to YouTube with the Data API (free quota: 1 upload = 1,600 of 10,000 daily units).
Credentials come from three environment variables created once with auth_once.py.
"""
import os
import time

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _creds():
    need = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"]
    missing = [k for k in need if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"Missing YouTube secrets: {', '.join(missing)}. Run auth_once.py first.")
    return Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )


def _description(plan) -> str:
    tags = " ".join("#" + t.replace(" ", "") for t in (plan.tags or [])[:5])
    return f"{plan.description}\n\n{config.DISCLOSURE}\n\n#shorts #space {tags}".strip()


def upload(video_path, plan) -> str:
    yt = build("youtube", "v3", credentials=_creds(), cache_discovery=False)
    title = plan.title if "#shorts" in plan.title.lower() else f"{plan.title} #shorts"
    tags = list(dict.fromkeys((plan.tags or []) + config.DEFAULT_TAGS))[:15]
    body = {
        "snippet": {"title": title[:100], "description": _description(plan)[:4900],
                    "tags": tags, "categoryId": config.CATEGORY_ID},
        "status": {"privacyStatus": config.PRIVACY, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True},
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    response, retries = None, 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"[upload] {int(status.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and retries < 5:
                retries += 1
                time.sleep(2 ** retries)
                continue
            raise
    vid = response["id"]
    print(f"[upload] done: https://youtube.com/shorts/{vid} (privacy: {config.PRIVACY})")
    return vid
