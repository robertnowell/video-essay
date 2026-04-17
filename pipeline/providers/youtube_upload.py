"""YouTube Data API v3 upload wrapper.

First-run setup: just run publish_youtube.py — it opens a browser, you
sign in with the Google account that owns your YouTube channel, click
Allow, done. Token is cached for future runs.

No GCP project, no console steps, no client_secrets.json download needed.
The OAuth client credentials are embedded (Google's docs: desktop app
client IDs are not secret — they ship in the installed binary).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    # Read-only analytics — required by analyze_shorts.py for avg_view_duration
    # and avg_percent_viewed pulls. If you're upgrading from an older token that
    # lacks this scope, delete pipeline/.youtube_token.json and re-auth.
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

PIPELINE_DIR = Path(__file__).resolve().parents[1]


def _token_path() -> Path:
    """Resolve where the YouTube OAuth token is cached.

    Plugin install: $CLAUDE_PLUGIN_DATA/.youtube_token.json (survives plugin updates).
    Standalone dev: ~/.youtube_token.json (matches doctor.py).
    Legacy:         pipeline/.youtube_token.json — used only if already present
                    and neither of the above exists yet.
    """
    import os as _os
    plugin_data = _os.environ.get("CLAUDE_PLUGIN_DATA")
    if plugin_data:
        return Path(plugin_data) / ".youtube_token.json"
    home_token = Path.home() / ".youtube_token.json"
    legacy_token = PIPELINE_DIR / ".youtube_token.json"
    if legacy_token.exists() and not home_token.exists():
        return legacy_token
    return home_token


TOKEN_PATH = _token_path()

# OAuth client config — user-provided via plugin userConfig → keychain.
# Each user brings their own GCP project. See references/env_setup.md#google_client_id.
def _client_config() -> dict:
    import os as _os
    client_id = _os.environ.get("GOOGLE_CLIENT_ID", "")
    client_secret = _os.environ.get("GOOGLE_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        print(
            "error: GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET must be set.\n"
            "  Create an OAuth 2.0 desktop-app client at https://console.cloud.google.com/apis/credentials\n"
            "  (project must have YouTube Data API v3 + YouTube Analytics API enabled).\n"
            "  Then re-run `/plugin` to update the userConfig values, or export both vars in ~/.zshrc for standalone use.",
            file=sys.stderr,
        )
        sys.exit(2)
    return {
        "installed": {
            "client_id": client_id,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "client_secret": client_secret,
            "redirect_uris": ["http://localhost"],
        }
    }


def _token_has_all_scopes() -> bool:
    """Check the cached token against the SCOPES constant. Returns False if
    any required scope is missing — caller should force re-auth."""
    if not TOKEN_PATH.exists():
        return False
    try:
        import json as _json
        cached = _json.loads(TOKEN_PATH.read_text())
        cached_scopes = set(cached.get("scopes") or [])
        return set(SCOPES).issubset(cached_scopes)
    except Exception:
        return False


def get_authenticated_service():
    """Build an authenticated YouTube API service. First run opens browser.

    Auto-detects scope drift: if the cached token was issued with fewer scopes
    than SCOPES requires (e.g., we added yt-analytics.readonly later), the
    token is invalidated and a fresh OAuth flow is triggered.
    """
    creds = None

    # Scope-drift detection: delete stale token before attempting to load it.
    if TOKEN_PATH.exists() and not _token_has_all_scopes():
        print(
            "  notice: cached YouTube token is missing one or more required scopes; "
            f"re-authenticating to add {set(SCOPES) - set(__import__('json').loads(TOKEN_PATH.read_text()).get('scopes') or [])}",
            file=__import__("sys").stderr,
        )
        TOKEN_PATH.unlink()

    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_config(_client_config(), SCOPES)
            creds = flow.run_local_server(port=0)

        TOKEN_PATH.write_text(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def upload_video(
    youtube,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "27",
    privacy: str = "private",
    language: str = "en",
    publish_at: str | None = None,
) -> str:
    """Upload a video via resumable upload. Returns the video ID."""
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": language,
            "defaultAudioLanguage": language,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    if publish_at and privacy == "private":
        body["status"]["publishAt"] = publish_at

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        resumable=True,
        chunksize=10 * 1024 * 1024,
    )

    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            pct = int(status.progress() * 100)
            print(f"  uploading... {pct}%", end="\r", flush=True)

    video_id = response["id"]
    print(f"  uploaded: https://youtu.be/{video_id}")
    return video_id


def set_thumbnail(youtube, video_id: str, thumbnail_path: Path) -> None:
    """Upload a custom thumbnail for an existing video."""
    media = MediaFileUpload(str(thumbnail_path), mimetype="image/png")
    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
    print(f"  thumbnail set for {video_id}")


def update_video_metadata(
    youtube,
    video_id: str,
    title: str | None = None,
    description: str | None = None,
) -> dict:
    """Update an existing video's title/description. Requires the full snippet
    on PUT, so we read-modify-write categoryId and other required fields."""
    current = youtube.videos().list(part="snippet", id=video_id).execute()
    items = current.get("items", [])
    if not items:
        raise RuntimeError(f"video {video_id} not found")
    snippet = items[0]["snippet"]
    if title is not None:
        snippet["title"] = title
    if description is not None:
        snippet["description"] = description
    resp = youtube.videos().update(
        part="snippet",
        body={"id": video_id, "snippet": snippet},
    ).execute()
    return resp
