import logging
import os
from typing import Optional

import requests
import google.generativeai as genai
from flask import Flask, Blueprint, jsonify, request, Response, send_file
from werkzeug.middleware.proxy_fix import ProxyFix

# Get URL prefix from environment variable (e.g., /talk)
URL_PREFIX = os.getenv("URL_PREFIX", "").rstrip("/")

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Create Blueprint with URL prefix
bp = Blueprint('main', __name__, url_prefix=URL_PREFIX if URL_PREFIX else None)

def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is required and must be set in the environment.")
    return value

HUME_API_URL = _require_env("HUME_API_URL")

GEMINI_API_KEY = _require_env("GEMINI_API_KEY").strip()
GEMINI_MODEL = None
genai.configure(api_key=GEMINI_API_KEY)
# Pre-initialize model with optimized settings for speed
generation_config = {
    "temperature": 0.3,  # Lower temperature for more consistent, faster translation
    "max_output_tokens": 1024,  # Limit output length
}
GEMINI_MODEL = genai.GenerativeModel(
    'gemini-2.0-flash-lite',  # Faster, lighter model
    generation_config=generation_config
)

HUME_API_KEY = _require_env("HUME_API_KEY").strip()


def normalize_lang(code: str) -> Optional[str]:
    """
    Convert incoming language codes (e.g., ja-JP/en-US) to full language names for Gemini.
    """
    if not code:
        return None
    base = code.split("-")[0].upper()
    lang_map = {
        "JA": "Japanese",
        "EN": "English",
        "ES": "Spanish",
        "FR": "French",
        "DE": "German",
        "ZH": "Chinese",
        "KO": "Korean",
        "PT": "Portuguese",
        "IT": "Italian",
        "RU": "Russian",
    }
    return lang_map.get(base)


@bp.route("/translate", methods=["POST"])
def translate() -> tuple:
    if not GEMINI_MODEL:
        return jsonify({"error": "Gemini API key not configured"}), 500

    payload = request.get_json(force=True, silent=True) or {}
    text = payload.get("q") or payload.get("text")
    source_lang = normalize_lang(payload.get("source", ""))
    target_lang = normalize_lang(payload.get("target", ""))

    if not text:
        return jsonify({"error": "Missing text to translate"}), 400
    if not target_lang:
        return jsonify({"error": "Missing or unsupported target language"}), 400

    # Log the request
    app.logger.info(f"Translating {len(text)} chars from {source_lang or 'auto'} to {target_lang}")

    try:
        # Simplified, faster prompt
        if source_lang:
            prompt = f"{source_lang}→{target_lang}: {text}"
        else:
            prompt = f"→{target_lang}: {text}"

        # Use cached model instance
        response = GEMINI_MODEL.generate_content(prompt)
        translation = response.text.strip()

        if not translation:
            app.logger.error("Gemini returned empty translation")
            return jsonify({"error": "No translation returned"}), 502

        # Log success
        app.logger.info(f"Translation successful: {len(translation)} chars returned")

        return jsonify({"translatedText": translation})

    except Exception as exc:
        app.logger.error("Gemini translation failed: %s", exc)
        return jsonify({"error": f"Translation failed: {str(exc)}"}), 502


@bp.route("/tts/voices", methods=["GET"])
def hume_voices() -> tuple:
    """Fetch cloned voices from Hume library."""
    api_key = HUME_API_KEY or find_hume_api_key()
    if not api_key:
        return jsonify({"error": "Hume API key not configured"}), 500

    try:
        # Fetch custom voices (cloned voices from user's library)
        headers = {"X-Hume-Api-Key": api_key}
        resp = requests.get(
            f"{HUME_API_URL}/tts/voices",
            headers=headers,
            params={"provider": "CUSTOM_VOICE", "page_size": 100},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:  # pragma: no cover
        app.logger.error("Hume voices fetch failed: %s", exc)
        return jsonify({"error": "Hume API unavailable"}), 502

    voices = data.get("voices_page", [])
    flattened = []
    for voice in voices:
        flattened.append(
            {
                "id": voice.get("id"),
                "name": voice.get("name"),
                "provider": voice.get("provider"),
            }
        )
    return jsonify({"speakers": flattened})


def fetch_hume_audio(text: str, voice_id: str) -> Optional[bytes]:
    """Synthesize audio using Hume TTS API."""
    if not text or not voice_id:
        return None

    api_key = HUME_API_KEY or find_hume_api_key()
    if not api_key:
        return None

    try:
        headers = {
            "X-Hume-Api-Key": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "utterances": [
                {
                    "text": text,
                    "voice": {"id": voice_id, "provider": "CUSTOM_VOICE"},
                }
            ],
            "format": {"type": "mp3"},
        }

        synth_resp = requests.post(
            f"{HUME_API_URL}/tts/file",
            headers=headers,
            json=payload,
            timeout=30,
        )
        synth_resp.raise_for_status()
        return synth_resp.content
    except Exception as exc:  # pragma: no cover
        app.logger.error("Hume TTS synthesis failed: %s", exc)
        return None


@bp.route("/tts", methods=["POST"])
def tts() -> Response:
    """Synthesize speech using Hume TTS."""
    payload = request.get_json(force=True, silent=True) or {}
    text = payload.get("text")
    speaker = payload.get("speaker")

    if text is None or speaker is None:
        return jsonify({"error": "text and speaker are required"}), 400

    audio = fetch_hume_audio(text, speaker)
    if audio is None:
        return jsonify({"error": "Hume TTS synthesis failed"}), 502

    resp = Response(audio, mimetype="audio/mpeg")
    resp.headers["Content-Disposition"] = "inline; filename=tts.mp3"
    return resp


@bp.route("/", methods=["GET"])
def index():
    """Serve the main HTML page."""
    return send_file("test.html")


@bp.route("/health", methods=["GET"])
def health() -> dict:
    return {"status": "ok"}


# Register Blueprint
app.register_blueprint(bp)


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    app.run(host="0.0.0.0", port=5000)
