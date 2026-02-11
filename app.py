import json
from pathlib import Path

import requests as http_requests
from flask import Flask, jsonify, render_template, request
from openai import OpenAI
from PIL import Image

app = Flask(__name__)

IMAGES_DIR = Path(__file__).parent / "static" / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920


def get_keys():
    """Extract API keys from request headers."""
    openai_key = request.headers.get("X-OpenAI-Key", "").strip()
    unsplash_key = request.headers.get("X-Unsplash-Key", "").strip()
    return openai_key, unsplash_key


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/verify-keys", methods=["POST"])
def verify_keys():
    openai_key, unsplash_key = get_keys()
    results = {"openai": False, "unsplash": False}

    # Verify OpenAI key
    if openai_key:
        try:
            client = OpenAI(api_key=openai_key)
            client.models.list()
            results["openai"] = True
        except Exception:  # noqa: S110  # nosec B110
            pass

    # Verify Unsplash key
    if unsplash_key:
        try:
            resp = http_requests.get(
                "https://api.unsplash.com/photos/random",
                headers={"Authorization": f"Client-ID {unsplash_key}"},
                timeout=10,
            )
            results["unsplash"] = resp.status_code == 200
        except Exception:  # noqa: S110  # nosec B110
            pass

    return jsonify(results)


@app.route("/generate", methods=["POST"])
def generate():
    openai_key, _ = get_keys()
    if not openai_key:
        return jsonify({"error": "Missing OpenAI API key"}), 401

    client = OpenAI(api_key=openai_key)

    prompt = (
        "You are a thoughtful observer of daily life. Generate a list of 15 things "
        "that are extremely common in everyday life but most people tend to overlook, "
        "take for granted, or never consciously notice.\n\n"
        "Think about: textures, sounds, micro-moments, infrastructure, natural phenomena, "
        "human behaviors, design details, and silent systems that keep life running.\n\n"
        "For each item, provide:\n"
        '- "name": a short evocative title (2-5 words)\n'
        '- "description": a poetic 1-2 sentence reflection on why we overlook it '
        "and why it matters\n"
        '- "search_keyword": a 1-3 word photography-friendly search term that would '
        "find a beautiful, evocative photo of this thing on Unsplash (be specific and "
        "visual, avoid abstract terms)\n\n"
        "Return ONLY valid JSON array. No markdown, no code fences."
    )

    response = client.responses.create(
        model="gpt-5",
        input=prompt,
        reasoning={"effort": "low"},
    )

    raw = response.output_text.strip()
    items = json.loads(raw)
    return jsonify(items)


@app.route("/fetch-images", methods=["POST"])
def fetch_images():
    _, unsplash_key = get_keys()
    if not unsplash_key:
        return jsonify({"error": "Missing Unsplash API key"}), 401

    items = request.get_json()
    results = []

    for i, item in enumerate(items):
        keyword = item["search_keyword"]
        resp = http_requests.get(
            "https://api.unsplash.com/search/photos",
            params={
                "query": keyword,
                "per_page": 1,
                "orientation": "portrait",
            },
            headers={"Authorization": f"Client-ID {unsplash_key}"},
            timeout=10,
        )
        data = resp.json()

        if not data.get("results"):
            results.append({**item, "image_url": None})
            continue

        photo = data["results"][0]
        image_url_remote = photo["urls"]["regular"]

        # Download
        img_resp = http_requests.get(image_url_remote, timeout=15)
        tmp_path = IMAGES_DIR / f"{i}_orig.jpg"
        tmp_path.write_bytes(img_resp.content)

        # Resize with cover-crop
        out_path = IMAGES_DIR / f"{i}.jpg"
        cover_crop(tmp_path, out_path, TARGET_WIDTH, TARGET_HEIGHT)
        tmp_path.unlink()

        results.append(
            {
                **item,
                "image_url": f"/static/images/{i}.jpg",
                "credit": photo["user"]["name"],
                "credit_link": photo["user"]["links"]["html"],
            }
        )

    return jsonify(results)


def cover_crop(src_path, dst_path, target_w, target_h):
    """Resize image to cover target dimensions, then center-crop."""
    img = Image.open(src_path)
    img = img.convert("RGB")

    src_w, src_h = img.size
    target_ratio = target_w / target_h
    src_ratio = src_w / src_h

    if src_ratio > target_ratio:
        new_h = target_h
        new_w = int(src_w * (target_h / src_h))
    else:
        new_w = target_w
        new_h = int(src_h * (target_w / src_w))

    img = img.resize((new_w, new_h), Image.LANCZOS)

    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    img = img.crop((left, top, left + target_w, top + target_h))
    img.save(dst_path, "JPEG", quality=85)


if __name__ == "__main__":
    app.run(debug=True, port=5000)  # noqa: S201  # nosec B201
