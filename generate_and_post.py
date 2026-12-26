"""
Unsaidbyvir — 100% Free Shayari Auto-Generator & Dual Poster (Instagram + Facebook Page)

Usage:
    # Preview generated image locally (no posting)
    python generate_and_post.py --dry-run

    # Full run (generate + post to Instagram & Facebook Page)
    python generate_and_post.py
"""

import argparse
import datetime
import json
import os
import random
import subprocess
import sys
import textwrap
import time
from pathlib import Path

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
GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

# Image dimensions (Instagram portrait 4:5 gets best reach)
IMG_WIDTH = 1080
IMG_HEIGHT = 1350

ROOT_DIR = Path(__file__).parent
ASSETS_DIR = ROOT_DIR / "assets"
FONT_PATH = ASSETS_DIR / "NotoSansDevanagari-Regular.ttf"
BOLD_FONT_PATH = ASSETS_DIR / "NotoSansDevanagari-Bold.ttf"
HISTORY_FILE = ROOT_DIR / "posted_history.json"
OUTPUT_IMAGE = ROOT_DIR / "output" / "latest_post.jpg"

# Aesthetic dark gradient themes (top_rgb, bottom_rgb, accent_rgb)
THEMES = [
    ((18, 12, 28), (58, 22, 46), (242, 184, 128)),      # Deep wine & warm gold
    ((10, 18, 30), (24, 48, 68), (224, 198, 140)),      # Midnight ocean & champagne
    ((22, 16, 16), (62, 34, 24), (245, 200, 145)),      # Charcoal espresso & amber
    ((14, 14, 26), (40, 32, 64), (235, 190, 210)),      # Starry indigo & rose gold
    ((12, 20, 18), (26, 52, 46), (232, 206, 152)),      # Dark emerald & soft gold
]

FALLBACK_SHAYARIS = [
    {
        "lines": [
            "कुछ बातें अधूरी रह जाएं तो ही अच्छी हैं,",
            "पूरे होकर अक्सर लोग बदल जाया करते हैं।",
        ],
        "caption": "हर अधूरी कहानी का अंत बुरा नहीं होता... कुछ यादें अधूरी रहकर ही ज़िन्दगी भर महकती हैं।",
        "hashtags": "#TheUnsaidVir #Unsaidbyvir #HindiShayari #DilKiBaatein #Ehsaas #DeepLines",
    },
    {
        "lines": [
            "ख़ामोशियाँ भी बहुत कुछ कह जाती हैं,",
            "बस सुनने वाला अपना होना चाहिए।",
        ],
        "caption": "जो बिना कहे समझ जाए, वही सच में अपना होता है। क्या आप सहमत हैं?",
        "hashtags": "#TheUnsaidVir #Unsaidbyvir #Khamoshi #HindiQuotes #EmotionalShayari #ShayariLovers",
    },
    {
        "lines": [
            "वक़्त ने सिखा दिया हमें ख़ुद में जीना,",
            "वरना हम भी कभी किसी की आदत हुआ करते थे।",
        ],
        "caption": "वक़्त के साथ इंसान नहीं, बस प्राथमिकताएँ बदल जाती हैं।",
        "hashtags": "#TheUnsaidVir #Unsaidbyvir #Waqt #ZindagiShayari #HindiShayari #DeepThoughts",
    },
    {
        "lines": [
            "चेहरे पर मुस्कान रखना आदत है मेरी,",
            "दिल का हाल तो सिर्फ़ मेरी शायरी जानती है।",
        ],
        "caption": "हर मुस्कुराता चेहरा खुश हो, ये ज़रूरी नहीं।",
        "hashtags": "#TheUnsaidVir #Unsaidbyvir #SadShayari #HindiPoetry #DilSe #PoetryCommunity",
    },
]


# ========================== FONT SETUP ==========================
def ensure_fonts():
    """Download free Noto Sans Devanagari fonts if not present locally."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    font_urls = {
        FONT_PATH: "https://github.com/google/fonts/raw/main/ofl/notosansdevanagari/NotoSansDevanagari%5Bwdth%2Cwght%5D.ttf",
    }
    if not FONT_PATH.exists():
        print("Downloading free Noto Sans Devanagari font...")
        r = requests.get(font_urls[FONT_PATH], timeout=30)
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
    # Keep last 200 entries
    HISTORY_FILE.write_text(
        json.dumps(history[-200:], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


# ========================== SHAYARI GENERATOR ==========================
def generate_shayari() -> dict:
    """Generate a fresh, original Hindi shayari using Google Gemini Free API."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    recent = load_history()[-15:]

    if not api_key:
        print("GEMINI_API_KEY not set — picking a fallback shayari.")
        unused = [s for s in FALLBACK_SHAYARIS if " ".join(s["lines"]) not in recent]
        return random.choice(unused or FALLBACK_SHAYARIS)

    avoid_text = "\n".join(f"- {h}" for h in recent) if recent else "None"
    prompt = f"""
तुम एक मशहूर हिंदी शायर हो जो Instagram पेज "{WATERMARK}" के लिए शायरी लिखते हो।
थीम: {SHAYARI_THEME}

एक बिल्कुल नई, ओरिजिनल, दिल छू लेने वाली 2 से 4 लाइन की हिंदी (देवनागरी लिपि में) शायरी लिखो।
नीचे दी गई पिछली शायरियों जैसी या रिपीट न हो:
{avoid_text}

सिर्फ valid JSON में जवाब दो, कोई extra text या markdown नहीं:
{{
  "lines": ["लाइन 1", "लाइन 2"],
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
        if not data.get("lines") or not isinstance(data["lines"], list):
            raise ValueError("Invalid JSON structure from Gemini")
        return {
            "lines": [str(l).strip() for l in data["lines"] if str(l).strip()],
            "caption": str(data.get("caption", "")).strip(),
            "hashtags": str(data.get("hashtags", f"#TheUnsaidVir #Unsaidbyvir #HindiShayari")).strip(),
        }
    except Exception as e:
        print(f"Gemini generation failed ({e}), using fallback shayari.")
        unused = [s for s in FALLBACK_SHAYARIS if " ".join(s["lines"]) not in recent]
        return random.choice(unused or FALLBACK_SHAYARIS)


# ========================== IMAGE RENDERER ==========================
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


def render_shayari_card(lines: list[str], output_path: Path = OUTPUT_IMAGE) -> Path:
    ensure_fonts()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    top_rgb, bottom_rgb, accent_rgb = random.choice(THEMES)
    img = create_gradient(IMG_WIDTH, IMG_HEIGHT, top_rgb, bottom_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle radial glow in the center
    overlay = Image.new("RGBA", (IMG_WIDTH, IMG_HEIGHT), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for radius in range(420, 40, -30):
        alpha = max(1, int(8 * (1 - radius / 420)))
        od.ellipse(
            [
                IMG_WIDTH // 2 - radius,
                IMG_HEIGHT // 2 - radius,
                IMG_WIDTH // 2 + radius,
                IMG_HEIGHT // 2 + radius,
            ],
            fill=(*accent_rgb, alpha),
        )
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Minimal elegant frame border
    pad = 58
    draw.rectangle(
        [pad, pad, IMG_WIDTH - pad, IMG_HEIGHT - pad],
        outline=accent_rgb,
        width=2,
    )
    inner_pad = 72
    draw.rectangle(
        [inner_pad, inner_pad, IMG_WIDTH - inner_pad, IMG_HEIGHT - inner_pad],
        outline=(accent_rgb[0] // 2, accent_rgb[1] // 2, accent_rgb[2] // 2),
        width=1,
    )

    # Load fonts
    font_size = 54 if len(lines) <= 2 else 46
    try:
        main_font = ImageFont.truetype(str(FONT_PATH), font_size)
        quote_font = ImageFont.truetype(str(FONT_PATH), 130)
        mark_font = ImageFont.truetype(str(FONT_PATH), 34)
    except Exception:
        main_font = ImageFont.load_default()
        quote_font = ImageFont.load_default()
        mark_font = ImageFont.load_default()

    # Decorative opening quote mark
    draw.text((IMG_WIDTH // 2, 270), "“", font=quote_font, fill=accent_rgb, anchor="mm")

    # Wrap long lines cleanly
    wrapped_lines = []
    for line in lines:
        wrapped = textwrap.wrap(line, width=34)
        wrapped_lines.extend(wrapped if wrapped else [line])

    line_spacing = int(font_size * 1.75)
    total_text_h = len(wrapped_lines) * line_spacing
    start_y = (IMG_HEIGHT - total_text_h) // 2 + 10

    for idx, line in enumerate(wrapped_lines):
        y = start_y + idx * line_spacing + line_spacing // 2
        draw.text(
            (IMG_WIDTH // 2, y),
            line,
            font=main_font,
            fill=(248, 245, 240),
            anchor="mm",
        )

    # Decorative divider line above watermark
    div_y = IMG_HEIGHT - 195
    draw.line([(IMG_WIDTH // 2 - 90, div_y), (IMG_WIDTH // 2 + 90, div_y)], fill=accent_rgb, width=2)

    # Watermark
    draw.text(
        (IMG_WIDTH // 2, IMG_HEIGHT - 135),
        WATERMARK,
        font=mark_font,
        fill=accent_rgb,
        anchor="mm",
    )

    img.save(output_path, "JPEG", quality=95)
    print(f"Image saved to: {output_path}")
    return output_path


# ========================== PUBLIC IMAGE URL (GITHUB RAW) ==========================
def get_public_image_url(image_path: Path) -> str:
    """
    If running in GitHub Actions, commit output/latest_post.jpg to the repo
    and return its public raw URL. Alternatively, use CLOUDINARY_URL / PUBLIC_IMAGE_URL.
    """
    custom_url = os.getenv("PUBLIC_IMAGE_URL", "").strip()
    if custom_url:
        return custom_url

    # Optional: Cloudinary Free upload if configured
    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    upload_preset = os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip()
    if cloud_name and upload_preset:
        print("Uploading image to Cloudinary...")
        with open(image_path, "rb") as f:
            r = requests.post(
                f"https://api.cloudinary.com/v1_1/{cloud_name}/image/upload",
                files={"file": f},
                data={"upload_preset": upload_preset},
                timeout=60,
            )
        r.raise_for_status()
        url = r.json()["secure_url"]
        print("Cloudinary URL:", url)
        return url

    # Default 100% zero-extra-account method: GitHub raw URL (requires public repo)
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    if not repo:
        raise RuntimeError(
            "No public image host configured! Either run via GitHub Actions (public repo) "
            "or set CLOUDINARY_CLOUD_NAME & CLOUDINARY_UPLOAD_PRESET."
        )

    rel_path = image_path.relative_to(ROOT_DIR).as_posix()
    branch = os.getenv("GITHUB_REF_NAME", "main")

    # Push latest image to repo so Instagram API can fetch it
    subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
    subprocess.run(["git", "config", "user.email", "github-actions[bot]@users.noreply.github.com"], check=True)
    subprocess.run(["git", "add", "-f", rel_path], check=True)
    commit_msg = f"Auto-post image {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
    subprocess.run(["git", "commit", "-m", commit_msg], check=False)
    subprocess.run(["git", "push", "origin", branch], check=True)

    # Give GitHub CDN a moment to update
    time.sleep(5)
    raw_url = f"https://raw.githubusercontent.com/{repo}/{branch}/{rel_path}?t={int(time.time())}"
    print("GitHub raw image URL:", raw_url)
    return raw_url


# ========================== META PUBLISHERS ==========================
def post_to_instagram(ig_user_id: str, page_token: str, image_url: str, full_caption: str):
    print("Posting to Instagram...")
    create_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "image_url": image_url,
            "caption": full_caption,
            "access_token": page_token,
        },
        timeout=60,
    ).json()

    if "id" not in create_resp:
        raise RuntimeError(f"Instagram container creation failed: {create_resp}")

    creation_id = create_resp["id"]
    time.sleep(3)

    publish_resp = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={
            "creation_id": creation_id,
            "access_token": page_token,
        },
        timeout=60,
    ).json()

    if "id" not in publish_resp:
        raise RuntimeError(f"Instagram publish failed: {publish_resp}")

    print(f"✅ Instagram post published! Post ID: {publish_resp['id']}")
    return publish_resp["id"]


def post_to_facebook_page(fb_page_id: str, page_token: str, image_path: Path, full_caption: str):
    print("Posting to Facebook Page...")
    with open(image_path, "rb") as img_file:
        resp = requests.post(
            f"{GRAPH_BASE}/{fb_page_id}/photos",
            files={"source": img_file},
            data={
                "caption": full_caption,
                "access_token": page_token,
            },
            timeout=60,
        ).json()

    if "id" not in resp:
        raise RuntimeError(f"Facebook Page publish failed: {resp}")

    print(f"✅ Facebook Page post published! Post ID: {resp['id']}")
    return resp["id"]


# ========================== MAIN ==========================
def main():
    parser = argparse.ArgumentParser(description="Unsaidbyvir Shayari Auto-Poster")
    parser.add_argument("--dry-run", action="store_true", help="Only generate image locally without posting")
    args = parser.parse_args()

    shayari = generate_shayari()
    full_caption = f"{shayari['caption']}\n\n{shayari['hashtags']}".strip()

    print("\n--- Generated Shayari ---")
    for line in shayari["lines"]:
        print(line)
    print("\n--- Caption ---")
    print(full_caption)
    print("-------------------------\n")

    image_path = render_shayari_card(shayari["lines"])

    if args.dry_run:
        print(f"Dry run complete! Check your image at: {image_path}")
        return

    page_token = os.getenv("META_PAGE_TOKEN", "").strip()
    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()

    if not page_token:
        print("Error: META_PAGE_TOKEN is missing.")
        sys.exit(1)

    if ig_user_id:
        image_url = get_public_image_url(image_path)
        post_to_instagram(ig_user_id, page_token, image_url, full_caption)
    else:
        print("IG_USER_ID not set — skipping Instagram.")

    if fb_page_id:
        post_to_facebook_page(fb_page_id, page_token, image_path, full_caption)
    else:
        print("FB_PAGE_ID not set — skipping Facebook Page.")

    save_history(" ".join(shayari["lines"]))
    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
