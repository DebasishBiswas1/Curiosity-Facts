"""
Run this ONCE on your own laptop (not on GitHub) to let the pipeline upload to your channel.

  1. Put the OAuth file you downloaded from Google Cloud next to this script as client_secret.json
  2. pip install google-auth-oauthlib
  3. python auth_once.py
  4. A browser opens -> pick your YouTube channel's Google account -> Allow
  5. Copy the three printed values into GitHub -> Settings -> Secrets and variables -> Actions

Never commit client_secret.json or the printed values to the repo.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
SECRET_FILE = Path(__file__).with_name("client_secret.json")

if not SECRET_FILE.exists():
    raise SystemExit("client_secret.json not found. Download it from Google Cloud Console > APIs & Services > Credentials.")

flow = InstalledAppFlow.from_client_secrets_file(str(SECRET_FILE), SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
info = json.loads(SECRET_FILE.read_text())["installed"]

print("\nAdd these as GitHub Actions secrets:\n")
print(f"YT_CLIENT_ID      = {info['client_id']}")
print(f"YT_CLIENT_SECRET  = {info['client_secret']}")
print(f"YT_REFRESH_TOKEN  = {creds.refresh_token}")
print("\nKeep them private. Anyone with them can upload to your channel.")
