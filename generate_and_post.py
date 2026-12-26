"""
Unsaidbyvir — 100% Free Shayari Auto-Generator & Dual Poster (Instagram + Facebook Page)
Supports both:
  - Image Post (1080x1350)
  - Audio Reel (1080x1920 MP4 with deep male Hindi voiceover via edge-tts + FFmpeg)

Usage:
    python generate_and_post.py --mode image --dry-run
    python generate_and_post.py --mode reel --dry-run
    python generate_and_post.py --mode auto      # Morning = image, Evening = reel
"""

import argparse
import asyncio
import datetime
import json
import os
import random
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import edge_tts
import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv()

# ========================== CONFIGURATION ==========================
WATERMARK = os.getenv("PAGE_WATERMARK", "@unsaidbyvir")
SHAYARI_THEME = os.getenv(
    "SHAYARI_THEME",
    "गहरी, दिल छू लेने वाली हिंदी शायरी (प्रेम, यादें, अधूरी कहानी, ज़िन्दगी और एहसास का मिक्स)",
)

# Deep calm Hindi male voice (Microsoft Neural via free edge-tts)
VOICE_NAME = os.getenv("TTS_VOICE", "hi-IN-MadhurNeural")
VOICE_RATE = os.getenv("TTS_RATE", "-12%")
VOICE_PITCH = os.getenv("TTS_PITCH", "-6Hz")

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

ROOT_DIR = Path(__file__).parent
ASSETS_DIR = ROOT_DIR / "assets"
FONT_PATH = ASSETS_DIR / "NotoSansDevanagari-Regular.ttf"
BANK_FILE = ROOT_DIR / "shayari_bank.json"
HISTORY_FILE = ROOT_DIR / "posted_history.json"
OUTPUT_DIR = ROOT_DIR / "output"
OUTPUT_IMAGE = OUTPUT_DIR / "latest_post.jpg"
OUTPUT_REEL_BG = OUTPUT_DIR / "reel_card.png"
OUTPUT_VOICE = OUTPUT_DIR / "voiceover.mp3"
OUTPUT_REEL = OUTPUT_DIR / "latest_reel.mp4"

# Aesthetic dark gradient themes (top_rgb, bottom_rgb, accent_rgb)
THEMES = [
    ((18, 12, 28), (58, 22, 46), (242, 184, 128)),      # Deep wine & warm gold
    ((10, 18, 30), (24, 48, 68), (224, 198, 140)),      # Midnight ocean & champagne
    ((22, 16, 16), (62, 34, 24), (245, 200, 145)),      # Charcoal espresso & amber
    ((14, 14, 26), (40, 32, 64), (235, 190, 210)),      # Starry indigo & rose gold
    ((12, 20, 18), (26, 52, 46), (232, 206, 152)),      # Dark emerald & soft gold
]


# ========================== FONT SETUP ==========================
def ensure_fonts():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if not FONT_PATH.exists():
        print("Downloading free Noto Sans Devanagari font...")
        url = "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf"
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        FONT_PATH.write_bytes(r.content)


# ========================== HISTORY ==========================
def load_history() -> list:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_history(entry: str):
    history = load_history()
    history.append(entry)
    HISTORY_FILE.write_text(
        json.dumps(history[-300:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ========================== SHAYARI PICKER / GENERATOR ==========================
def get_shayari() -> dict:
    """
    1. Prefer unused shayari from curated shayari_bank.json (with poet credit).
    2. If all bank entries are posted (or bank missing), generate a fresh one via Gemini Free API.
    """
    recent = set(load_history())

    if BANK_FILE.exists():
        try:
            bank = json.loads(BANK_FILE.read_text(encoding="utf-8"))
            unused = [item for item in bank if " ".join(item.get("lines", [])) not in recent]
            if unused:
                picked = random.choice(unused)
                print(f"Picked curated shayari from shayari_bank.json ({len(unused)} unused remaining).")
                return {
                    "lines": [str(l).strip() for l in picked["lines"] if str(l).strip()],
                    "author": str(picked.get("author", "")).strip(),
                    "caption": str(picked.get("caption", "")).strip(),
                    "hashtags": str(picked.get("hashtags", "#TheUnsaidVir #Unsaidbyvir #HindiShayari")).strip(),
                }
        except Exception as e:
            print(f"Could not read shayari_bank.json ({e}), falling back to Gemini.")

    # Fallback: Gemini Free API
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        avoid_text = "\n".join(f"- {h}" for h in list(recent)[-15:]) or "None"
        prompt = f"""
तुम एक मशहूर हिंदी शायर हो जो Instagram पेज "{WATERMARK}" के लिए शायरी लिखते हो।
थीम: {SHAYARI_THEME}

एक बिल्कुल नई, ओरिजिनल, दिल छू लेने वाली 2 लाइन की हिंदी (देवनागरी लिपि में) शायरी लिखो।
नीचे दी गई पिछली शायरियों जैसी या रिपीट न हो:
{avoid_text}

सिर्फ valid JSON में जवाब दो, कोई extra text या markdown नहीं:
{{
  "lines": ["लाइन 1", "लाइन 2"],
  "author": "The Unsaid Vir",
  "caption": "एक छोटा, इमोशनल हिंदी कैप्शन जो लोगों को कमेंट करने पर मजबूर करे।",
  "hashtags": "#TheUnsaidVir #Unsaidbyvir #HindiShayari #DilKiBaatein #Ehsaas #ShayariLovers"
}}
""".strip()

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.95,
                "responseMimeType": "application/json",
            },
        }
        try:
            resp = requests.post(url, json=payload, timeout=45)
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(text)
            if data.get("lines"):
                return {
                    "lines": [str(l).strip() for l in data["lines"] if str(l).strip()],
                    "author": str(data.get("author", "")).strip(),
                    "caption": str(data.get("caption", "")).strip(),
                    "hashtags": str(data.get("hashtags", "#TheUnsaidVir #Unsaidbyvir #HindiShayari")).strip(),
                }
        except Exception as e:
            print(f"Gemini generation failed ({e}).")

    # Last resort: reuse a random item from shayari_bank.json
    if BANK_FILE.exists():
        bank = json.loads(BANK_FILE.read_text(encoding="utf-8"))
        if bank:
            return random.choice(bank)

    return {
        "lines": [
            "कुछ बातें अधूरी रह जाएं तो ही अच्छी हैं,",
            "पूरे होकर अक्सर लोग बदल जाया करते हैं।",
        ],
        "author": "The Unsaid Vir",
        "caption": "हर अधूरी कहानी का अंत बुरा नहीं होता...",
        "hashtags": "#TheUnsaidVir #Unsaidbyvir #HindiShayari #Ehsaas",
    }


# ========================== IMAGE / CARD RENDERER ==========================
def create_gradient(width: int, height: int, top_color, bottom_color) -> Image.Image:
    base = Image.new("RGB", (width, height), top_color)
    draw = ImageDraw.Draw(base)
    for y in range(height):
        ratio = y / max(height - 1, 1)
        r = int(top_color[0] + (bottom_color[0] - top_color[0]) * ratio)
        g = int(top_color[1] + (bottom_color[1] - top_color[1]) * ratio)
        b = int(top_color[2] + (bottom_color[2] - top_color[2]) * ratio)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return base


def render_card(
    lines: list[str],
    author: str,
    width: int,
    height: int,
    output_path: Path,
    fmt: str = "JPEG",
) -> Path:
    ensure_fonts()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    top_rgb, bottom_rgb, accent_rgb = random.choice(THEMES)
    img = create_gradient(width, height, top_rgb, bottom_rgb)

    # Subtle radial glow in the center
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    max_r = min(width, height) // 2 - 40
    for radius in range(max_r, 40, -35):
        alpha = max(1, int(9 * (1 - radius / max_r)))
        od.ellipse(
            [width // 2 - radius, height // 2 - radius, width // 2 + radius, height // 2 + radius],
            fill=(*accent_rgb, alpha),
        )
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Elegant double border
    pad = 60
    draw.rectangle([pad, pad, width - pad, height - pad], outline=accent_rgb, width=2)
    inner_pad = 76
    draw.rectangle(
        [inner_pad, inner_pad, width - inner_pad, height - inner_pad],
        outline=(accent_rgb[0] // 2, accent_rgb[1] // 2, accent_rgb[2] // 2),
        width=1,
    )

    is_reel = height > 1500
    font_size = 56 if len(lines) <= 2 else 46
    quote_y = 420 if is_reel else 260
    author_gap = 65

    try:
        main_font = ImageFont.truetype(str(FONT_PATH), font_size)
        author_font = ImageFont.truetype(str(FONT_PATH), 34)
        quote_font = ImageFont.truetype(str(FONT_PATH), 135)
        mark_font = ImageFont.truetype(str(FONT_PATH), 36)
    except Exception:
        main_font = author_font = quote_font = mark_font = ImageFont.load_default()

    # Opening quote mark
    draw.text((width // 2, quote_y), "“", font=quote_font, fill=accent_rgb, anchor="mm")

    # Wrap long lines nicely
    wrapped_lines = []
    for line in lines:
        wrapped = textwrap.wrap(line, width=32)
        wrapped_lines.extend(wrapped if wrapped else [line])

    line_spacing = int(font_size * 1.75)
    total_text_h = len(wrapped_lines) * line_spacing
    start_y = (height - total_text_h) // 2 - (20 if author else 0)

    for idx, line in enumerate(wrapped_lines):
        y = start_y + idx * line_spacing + line_spacing // 2
        draw.text((width // 2, y), line, font=main_font, fill=(248, 245, 240), anchor="mm")

    # Poet credit (— शायर का नाम)
    if author:
        author_y = start_y + total_text_h + author_gap
        draw.text(
            (width // 2, author_y),
            f"— {author}",
            font=author_font,
            fill=accent_rgb,
            anchor="mm",
        )

    # Bottom divider & watermark
    div_y = height - (280 if is_reel else 195)
    wm_y = height - (210 if is_reel else 135)
    draw.line([(width // 2 - 90, div_y), (width // 2 + 90, div_y)], fill=accent_rgb, width=2)
    draw.text((width // 2, wm_y), WATERMARK, font=mark_font, fill=accent_rgb, anchor="mm")

    if fmt == "JPEG":
        img.save(output_path, "JPEG", quality=95)
    else:
        img.save(output_path, "PNG")
    print(f"Card saved to: {output_path}")
    return output_path


# ========================== VOICEOVER & REEL VIDEO ==========================
async def _synthesize_voice(text: str, output_mp3: Path):
    last_err = None
    for attempt in range(3):
        try:
            communicate = edge_tts.Communicate(text=text, voice=VOICE_NAME)
            await communicate.save(str(output_mp3))
            if output_mp3.exists() and output_mp3.stat().st_size > 1000:
                return
        except Exception as e:
            last_err = e
            print(f"TTS attempt {attempt + 1} failed ({e}), retrying...")
            await asyncio.sleep(2)
    raise RuntimeError(f"TTS failed after 3 attempts: {last_err}")


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def build_shayari_reel(lines: list[str], author: str, output_mp4: Path = OUTPUT_REEL) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Render vertical 1080x1920 card
    render_card(lines, author, 1080, 1920, OUTPUT_REEL_BG, fmt="PNG")

    # 2. Generate calm Hindi male voiceover
    spoken_text = "। ".join(l.rstrip("।,.") for l in lines) + "।"
    if author and author not in ("अज्ञात", "The Unsaid Vir"):
        spoken_text += f" {author}।"

    print(f"Generating deep male Hindi voiceover ({VOICE_NAME})...")
    asyncio.run(_synthesize_voice(spoken_text, OUTPUT_VOICE))

    raw_dur = get_audio_duration(OUTPUT_VOICE)
    # Deepen slightly with FFmpeg (0.93 pitch + calm 0.97 pace -> warm baritone without distortion)
    deep_dur = raw_dur / (0.93 * 0.97)
    total_dur = max(6.0, deep_dur + 2.2)
    fade_out_start = max(0.5, total_dur - 0.8)

    # 3. Render smooth fade-in / gentle zoom Reel MP4 with FFmpeg
    print(f"Rendering 1080x1920 Reel MP4 ({total_dur:.1f}s)...")
    frames = int(total_dur * 30)
    vf = (
        f"scale=1080:1920,"
        f"zoompan=z='min(zoom+0.0005,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
        f"fade=t=in:st=0:d=0.6,"
        f"fade=t=out:st={fade_out_start:.2f}:d=0.8,"
        f"format=yuv420p"
    )
    af = (
        f"asetrate=24000*0.93,aresample=44100,atempo=0.97,"
        f"adelay=700|700,apad=pad_dur=2.5,atrim=0:{total_dur:.2f}"
    )

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(OUTPUT_REEL_BG),
        "-i", str(OUTPUT_VOICE),
        "-vf", vf,
        "-af", af,
        "-t", f"{total_dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(output_mp4),
    ]
    subprocess.run(cmd, check=True)
    print(f"Reel saved to: {output_mp4}")
    return output_mp4


# ========================== PUBLIC MEDIA URL (GITHUB RAW) ==========================
def get_public_media_url(file_path: Path) -> str:
    custom_url = os.getenv("PUBLIC_MEDIA_URL", "").strip()
    if custom_url:
        return custom_url

    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if not repo:
        raise RuntimeError(
            "No public media host configured! Run via GitHub Actions (public repo) "
            "or set PUBLIC_MEDIA_URL."
        )

    rel_path = file_path.relative_to(ROOT_DIR).as_posix()
    branch = os.getenv("GITHUB_REF_NAME", "main")

    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
    subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], check=True)
    subprocess.run(["git", "add", "-f", rel_path], check=True)
    commit_msg = f"Auto-post media {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
    subprocess.run(["git", "commit", "-m", commit_msg], check=False)
    subprocess.run(["git", "push", "origin", branch], check=True)

    time.sleep(5)
    raw_url = f"https://raw.githubusercontent.com/{repo}/{branch}/{rel_path}?t={int(time.time())}"
    print("GitHub raw media URL:", raw_url)
    return raw_url


# ========================== META PUBLISHERS ==========================
def post_image_to_instagram(ig_user_id: str, page_token: str, image_url: str, full_caption: str):
    print("Posting Image to Instagram...")
    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={"image_url": image_url, "caption": full_caption, "access_token": page_token},
        timeout=60,
    ).json()
    if "id" not in create_resp:
        raise RuntimeError(f"Instagram image container failed: {create_resp}")

    time.sleep(3)
    publish_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": create_resp["id"], "access_token": page_token},
        timeout=60,
    ).json()
    if "id" not in publish_resp:
        raise RuntimeError(f"Instagram image publish failed: {publish_resp}")

    print(f"✅ Instagram Image published! Post ID: {publish_resp['id']}")
    return publish_resp["id"]


def post_reel_to_instagram(ig_user_id: str, page_token: str, video_url: str, full_caption: str):
    print("Creating Instagram Reel container...")
    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": video_url,
            "caption": full_caption,
            "share_to_feed": "true",
            "access_token": page_token,
        },
        timeout=60,
    ).json()
    if "id" not in create_resp:
        raise RuntimeError(f"Instagram Reel container failed: {create_resp}")

    creation_id = create_resp["id"]
    print(f"Reel container created ({creation_id}). Waiting for processing...")

    for attempt in range(24):  # up to ~2 minutes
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
        data={"creation_id": creation_id, "access_token": page_token},
        timeout=60,
    ).json()
    if "id" not in publish_resp:
        raise RuntimeError(f"Instagram Reel publish failed: {publish_resp}")

    print(f"✅ Instagram Reel published! Post ID: {publish_resp['id']}")
    return publish_resp["id"]


def post_to_facebook_page_safe(fb_page_id: str, page_token: str, media_path: Path, full_caption: str, mode: str):
    """Non-blocking Facebook Page publish (won't fail the workflow if pages_manage_posts isn't added yet)."""
    try:
        print(f"Posting {mode} to Facebook Page...")
        endpoint = "videos" if mode == "reel" else "photos"
        data = (
            {"description": full_caption, "access_token": page_token}
            if mode == "reel"
            else {"caption": full_caption, "access_token": page_token}
        )
        with open(media_path, "rb") as f:
            resp = requests.post(
                f"{GRAPH_BASE}/{fb_page_id}/{endpoint}",
                files={"source": f},
                data=data,
                timeout=120,
            ).json()

        if "id" not in resp:
            raise RuntimeError(str(resp))
        print(f"✅ Facebook Page {mode} published! Post ID: {resp['id']}")
    except Exception as e:
        print(f"⚠️ Facebook Page skipped (add pages_manage_posts permission to enable): {e}")


# ========================== MAIN ==========================
def main():
    parser = argparse.ArgumentParser(description="Unsaidbyvir Shayari Auto-Poster (Image + Reel)")
    parser.add_argument(
        "--mode",
        choices=["auto", "image", "reel"],
        default="auto",
        help="auto = morning image / evening reel (based on UTC hour)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Generate media locally without posting")
    args = parser.parse_args()

    mode = args.mode
    if mode == "auto":
        utc_hour = datetime.datetime.utcnow().hour
        # 03:30 UTC (9:00 AM IST) -> image, 14:30 UTC (8:00 PM IST) -> reel
        mode = "image" if utc_hour < 10 else "reel"

    print(f"=== Mode: {mode.upper()} ===")
    shayari = get_shayari()
    author = shayari.get("author", "").strip()
    full_caption = f"{shayari['caption']}\n\n{shayari['hashtags']}".strip()

    print("\n--- Selected Shayari ---")
    for line in shayari["lines"]:
        print(line)
    if author:
        print(f"— {author}")
    print("\n--- Caption ---")
    print(full_caption)
    print("------------------------\n")

    if mode == "reel":
        media_path = build_shayari_reel(shayari["lines"], author, OUTPUT_REEL)
    else:
        media_path = render_card(shayari["lines"], author, 1080, 1350, OUTPUT_IMAGE, fmt="JPEG")

    if args.dry_run:
        print(f"\n🎉 Dry run complete! Check your file at: {media_path}")
        return

    page_token = os.getenv("META_PAGE_TOKEN", "").strip()
    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()

    if not page_token:
        print("Error: META_PAGE_TOKEN is missing.")
        sys.exit(1)

    if ig_user_id:
        media_url = get_public_media_url(media_path)
        if mode == "reel":
            post_reel_to_instagram(ig_user_id, page_token, media_url, full_caption)
        else:
            post_image_to_instagram(ig_user_id, page_token, media_url, full_caption)
    else:
        print("IG_USER_ID not set — skipping Instagram.")

    if fb_page_id:
        post_to_facebook_page_safe(fb_page_id, page_token, media_path, full_caption, mode)

    save_history(" ".join(shayari["lines"]))
    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
