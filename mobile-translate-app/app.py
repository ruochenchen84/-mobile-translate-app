import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from translation_engine import (
    MAX_IMAGE_BYTES,
    SAMPLE_IMAGE_TRANSLATION,
    SAMPLE_TEXT_TRANSLATION,
    SCENE_OPTIONS,
    SUPPORTED_LANGUAGES,
    AppError,
    ImageTranslationRequest,
    TranslationRequest,
    load_config,
    run_image_translation,
    run_text_translation,
)


BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, template_folder=str(BASE_DIR / "templates"), static_folder=str(BASE_DIR / "static"))
app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGE_BYTES


@app.after_request
def add_common_headers(response):
    # Allow the deployable API to be called from a separate mobile wrapper or mini program gateway.
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.get("/")
def index():
    return render_template(
        "index.html",
        languages=SUPPORTED_LANGUAGES,
        scenes=SCENE_OPTIONS,
        sample_text_translation=SAMPLE_TEXT_TRANSLATION,
        sample_image_translation=SAMPLE_IMAGE_TRANSLATION,
    )


@app.get("/api/languages")
def languages():
    return jsonify({"languages": SUPPORTED_LANGUAGES, "scenes": SCENE_OPTIONS})


@app.get("/api/demo")
def demo():
    return jsonify({"text": SAMPLE_TEXT_TRANSLATION, "image": SAMPLE_IMAGE_TRANSLATION})


@app.get("/health")
def health():
    return jsonify({"status": "ok", "modes": ["text", "image"]})


@app.post("/api/translate")
def translate():
    data = request.get_json(silent=True) or {}
    try:
        translation_request = TranslationRequest(
            text=str(data.get("text", "")),
            source_language=str(data.get("source_language", "auto")),
            target_language=str(data.get("target_language", "en")),
            scene=str(data.get("scene", "general")),
        ).normalized()

        config = load_config(api_key=str(data.get("api_key", "")))
        payload = run_text_translation(translation_request, config)
        return jsonify(payload)
    except AppError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "服务端处理失败，请检查依赖安装和 API Key 配置。"}), 500


@app.post("/api/translate-image")
def translate_image():
    image = request.files.get("image")
    try:
        if image is None or not image.filename:
            raise AppError("请先上传或拍摄一张图片。")

        translation_request = ImageTranslationRequest(
            image_bytes=image.read(),
            filename=image.filename,
            mime_type=image.mimetype or "",
            source_language=str(request.form.get("source_language", "auto")),
            target_language=str(request.form.get("target_language", "en")),
            scene=str(request.form.get("scene", "general")),
        ).normalized()

        config = load_config(api_key=str(request.form.get("api_key", "")))
        payload = run_image_translation(translation_request, config)
        return jsonify(payload)
    except AppError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "图片翻译失败，请检查图片格式、网络和 API Key 配置。"}), 500


@app.get("/sw.js")
def service_worker():
    return send_from_directory(app.static_folder, "sw.js")


@app.get("/manifest.webmanifest")
def manifest():
    return send_from_directory(app.static_folder, "manifest.webmanifest")


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() == "true"
    app.run(host=host, port=port, debug=debug)
