import os
from flask import Flask, jsonify, request

app = Flask(__name__)


def get_gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or "").strip()


@app.get("/")
def index():
    key = get_gemini_api_key()
    return jsonify({
        "service": "vuthy-dubbing",
        "status": "ok",
        "gemini_api_key_configured": bool(key),
        "endpoints": ["/health", "/api/config", "/api/dub-job"],
    })


@app.get("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.get("/api/config")
def api_config():
    key = get_gemini_api_key()
    return jsonify({
        "gemini_api_key_configured": bool(key),
        "key_prefix": key[:6] + "..." if len(key) >= 6 else "",
    })


@app.post("/api/dub-job")
def create_dub_job():
    key = get_gemini_api_key()
    if not key:
        return jsonify({
            "ok": False,
            "error": "GEMINI_API_KEY is missing in Render Environment Variables.",
        }), 400

    data = request.get_json(silent=True) or {}
    video_name = (data.get("video_name") or "").strip()
    target_lang = (data.get("target_lang") or "km").strip()
    mode = (data.get("mode") or "dub").strip()

    if not video_name and "file" not in request.files:
        return jsonify({
            "ok": False,
            "error": "Provide video_name in JSON or upload a file.",
        }), 400

    if "file" in request.files:
        uploaded = request.files["file"]
        video_name = uploaded.filename or "uploaded_video.mp4"

    return jsonify({
        "ok": True,
        "message": "Job accepted by backend.",
        "video_name": video_name,
        "target_lang": target_lang,
        "mode": mode,
        "note": "Connect your Gemini / TTS / FFmpeg worker logic here.",
    }), 202


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
