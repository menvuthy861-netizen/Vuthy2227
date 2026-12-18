import os
import tempfile
import subprocess
from flask import Flask, request, jsonify, send_file
from pydub import AudioSegment

app = Flask(__name__)

# កំណត់កម្រិតទំហំ upload (ឧទាហរណ៍ 100MB)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024


def adjust_audio_to_duration(audio_path: str, target_ms: int, out_path: str) -> str:
    """ពន្លឿន ឬពន្យឺតសំឡេងខ្មែរតាម FFmpeg atempo ឱ្យជិតនឹងរយៈពេលដើម"""
    audio = AudioSegment.from_file(audio_path)
    current_ms = max(len(audio), 1)
    ratio = current_ms / max(target_ms, 1)

    # កំណត់ដែន ratio ដើម្បីកុំឱ្យសំឡេងខូចខ្លាំងពេក
    ratio = max(0.75, min(1.35, ratio))

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            audio_path,
            "-filter:a",
            f"atempo={ratio:.3f}",
            out_path,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_path


def extract_audio(video_path: str, wav_path: str) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            wav_path,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def merge_audio_video(video_path: str, dubbed_audio_path: str, output_path: str) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-i",
            dubbed_audio_path,
            "-c:v",
            "copy",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-shortest",
            output_path,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def build_timeline_track(segments: list[dict], total_duration_ms: int, work_dir: str) -> str:
    """
    segments: បញ្ជី [{"start_ms": 0, "end_ms": 2500, "tts_path": "seg1.mp3"}, ...]
    បង្កើត track សំឡេងខ្មែរពេញមួយវីដេអូតាមពេលវេលា
    """
    timeline = AudioSegment.silent(duration=total_duration_ms)

    for i, seg in enumerate(segments):
        start_ms = int(seg["start_ms"])
        end_ms = int(seg["end_ms"])
        target_ms = max(300, end_ms - start_ms)

        fitted_path = os.path.join(work_dir, f"fitted_{i}.wav")
        adjust_audio_to_duration(seg["tts_path"], target_ms, fitted_path)

        fitted_audio = AudioSegment.from_file(fitted_path)
        timeline = timeline.overlay(fitted_audio, position=start_ms)

    final_audio_path = os.path.join(work_dir, "khmer_timeline.wav")
    timeline.export(final_audio_path, format="wav")
    return final_audio_path


@app.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "gemini_key_configured": bool(os.getenv("GEMINI_API_KEY")),
    })


@app.post("/merge-dub")
def merge_dub():
    """
    ទទួលវីដេអូ (video) + សំឡេងខ្មែរដែលបានផ្គុំរួច (audio)
    ដើម្បីសាកល្បង merge លើ Render ដោយមិនបាច់រត់ Whisper ធ្ងន់ក្នុង server
    """
    if "video" not in request.files or "audio" not in request.files:
        return jsonify({"error": "ត្រូវការផ្ញើទាំង video និង audio"}), 400

    with tempfile.TemporaryDirectory() as tmp:
        video_path = os.path.join(tmp, "input.mp4")
        audio_path = os.path.join(tmp, "khmer.mp3")
        out_path = os.path.join(tmp, "output_khmer.mp4")

        request.files["video"].save(video_path)
        request.files["audio"].save(audio_path)

        merge_audio_video(video_path, audio_path, out_path)
        return send_file(out_path, as_attachment=True, download_name="output_khmer.mp4")


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
