"""
Unsaidbyvir — 100% Free Approved Queue Auto-Poster (Instagram + Facebook Page)

How it works:
  1. Put ONLY your approved images (.jpg/.jpeg/.png) or Reels (.mp4/.mov) inside `queue/`.
  2. Optionally add a matching `.txt` file with the same name for the caption + hashtags.
     (Example: `001_jaun.mp4` + `001_jaun.txt`)
  3. On every scheduled run, this script picks the next unposted file in alphabetical order,
     publishes it to Instagram (@unsaidbyvir) and Facebook Page (Unsaidbyvir),
     and marks it posted in `posted_history.json` so it never repeats.
  4. If the queue is empty, it safely does nothing (ZERO unapproved posts!).
"""

import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

ROOT_DIR = Path(__file__).parent
QUEUE_DIR = ROOT_DIR / "queue"
HISTORY_FILE = ROOT_DIR / "posted_history.json"

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
VIDEO_EXTS = {".mp4", ".mov"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS

DEFAULT_CAPTION = (
    "कुछ अल्फ़ाज़ बिना कहे ही दिल तक पहुँच जाते हैं... ❤️\n\n"
    "#TheUnsaidVir #Unsaidbyvir #HindiShayari #UrduPoetry #Ehsaas #DilKiBaatein #ShayariLovers"
)


# ========================== HISTORY ==========================
def load_history() -> list[str]:
    if HISTORY_FILE.exists():
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def save_history(filename: str):
    history = load_history()
    if filename not in history:
        history.append(filename)
    HISTORY_FILE.write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ========================== QUEUE PICKER ==========================
def pick_next_media(posted: list[str]) -> Path | None:
    if not QUEUE_DIR.exists():
        QUEUE_DIR.mkdir(parents=True, exist_ok=True)
        return None

    posted_set = set(posted)
    candidates = sorted(
        [
            p for p in QUEUE_DIR.iterdir()
            if p.is_file()
            and p.suffix.lower() in MEDIA_EXTS
            and p.name not in posted_set
        ],
        key=lambda p: p.name.lower(),
    )
    return candidates[0] if candidates else None


def get_caption_for_media(media_path: Path) -> str:
    txt_path = media_path.with_suffix(".txt")
    if txt_path.exists():
        text = txt_path.read_text(encoding="utf-8").strip()
        if text:
            return text
    return DEFAULT_CAPTION


def get_github_raw_url(media_path: Path) -> str:
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if not repo:
        raise RuntimeError("GITHUB_REPOSITORY env variable not set (run via GitHub Actions).")
    branch = os.getenv("GITHUB_REF_NAME", "main")
    rel_path = media_path.relative_to(ROOT_DIR).as_posix()
    # URL-encode spaces/special characters safely while keeping slashes
    encoded = "/".join(requests.utils.quote(part) for part in rel_path.split("/"))
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{encoded}"


# ========================== INSTAGRAM PUBLISHERS ==========================
def post_image_to_instagram(ig_user_id: str, page_token: str, image_url: str, caption: str):
    print(f"Posting Image to Instagram: {image_url}")
    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "image_url": image_url,
            "caption": caption,
            "access_token": page_token,
        },
        timeout=60,
    ).json()
    if "id" not in create_resp:
        raise RuntimeError(f"Instagram image container failed: {create_resp}")

    time.sleep(3)
    publish_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={
            "creation_id": create_resp["id"],
            "access_token": page_token,
        },
        timeout=60,
    ).json()
    if "id" not in publish_resp:
        raise RuntimeError(f"Instagram image publish failed: {publish_resp}")

    print(f"✅ Instagram Image published! Post ID: {publish_resp['id']}")
    return publish_resp["id"]


def post_reel_to_instagram(ig_user_id: str, page_token: str, video_url: str, caption: str):
    print(f"Creating Instagram Reel container: {video_url}")
    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": page_token,
        },
        timeout=60,
    ).json()
    if "id" not in create_resp:
        raise RuntimeError(f"Instagram Reel container failed: {create_resp}")

    creation_id = create_resp["id"]
    print(f"Reel container created ({creation_id}). Waiting for processing...")

    for attempt in range(30):  # up to ~2.5 min
        time.sleep(5)
        status_resp = requests.get(
            f"{GRAPH_BASE}/{creation_id}",
            params={"fields": "status_code,status", "access_token": page_token},
            timeout=30,
        ).json()
        code = status_resp.get("status_code")
        print(f"  Status check {attempt + 1}: {code}")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise RuntimeError(f"Instagram Reel processing error: {status_resp}")
    else:
        raise RuntimeError("Instagram Reel processing timed out.")

    publish_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": page_token,
        },
        timeout=60,
    ).json()
    if "id" not in publish_resp:
        raise RuntimeError(f"Instagram Reel publish failed: {publish_resp}")

    print(f"✅ Instagram Reel published! Post ID: {publish_resp['id']}")
    return publish_resp["id"]


# ========================== FACEBOOK PAGE (NON-BLOCKING) ==========================
def post_to_facebook_page_safe(fb_page_id: str, page_token: str, media_path: Path, caption: str, is_video: bool):
    try:
        endpoint = "videos" if is_video else "photos"
        data = (
            {"description": caption, "access_token": page_token}
            if is_video
            else {"caption": caption, "access_token": page_token}
        )
        print(f"Posting {'video' if is_video else 'image'} to Facebook Page...")
        with open(media_path, "rb") as f:
            resp = requests.post(
                f"{GRAPH_BASE}/{fb_page_id}/{endpoint}",
                files={"source": f},
                data=data,
                timeout=120,
            ).json()

        if "id" not in resp:
            raise RuntimeError(str(resp))
        print(f"✅ Facebook Page published! Post ID: {resp['id']}")
    except Exception as e:
        print(f"⚠️ Facebook Page skipped (add pages_manage_posts permission to enable): {e}")


# ========================== MAIN ==========================
def main():
    posted = load_history()
    media_path = pick_next_media(posted)

    if not media_path:
        print("📭 Queue is empty (no new unposted files in queue/). Nothing posted today!")
        return

    is_video = media_path.suffix.lower() in VIDEO_EXTS
    caption = get_caption_for_media(media_path)

    print(f"=== Next Approved Post: {media_path.name} ({'REEL' if is_video else 'IMAGE'}) ===")
    print(caption)
    print("=" * 60)

    page_token = os.getenv("META_PAGE_TOKEN", "").strip()
    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()

    if not page_token:
        print("Error: META_PAGE_TOKEN is missing.")
        sys.exit(1)

    if ig_user_id:
        media_url = get_github_raw_url(media_path)
        if is_video:
            post_reel_to_instagram(ig_user_id, page_token, media_url, caption)
        else:
            post_image_to_instagram(ig_user_id, page_token, media_url, caption)
    else:
        print("IG_USER_ID not set — skipping Instagram.")

    if fb_page_id:
        post_to_facebook_page_safe(fb_page_id, page_token, media_path, caption, is_video)

    save_history(media_path.name)
    print(f"\n🎉 Done! Marked '{media_path.name}' as posted.")


if __name__ == "__main__":
    main()
