import base64
import json
import mimetypes
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import requests
except ModuleNotFoundError:
    requests = None


API_URL = "https://api.xiaomimimo.com/v1/chat/completions"
DEFAULT_TEXT_MODEL = "mimo-v2-flash"
DEFAULT_VISION_MODEL = "mimo-v2-omni"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"

SUPPORTED_LANGUAGES = [
    {"code": "auto", "label": "自动识别", "native": "Auto Detect"},
    {"code": "zh-CN", "label": "简体中文", "native": "简体中文"},
    {"code": "zh-TW", "label": "繁体中文", "native": "繁體中文"},
    {"code": "en", "label": "英语", "native": "English"},
    {"code": "ja", "label": "日语", "native": "Japanese"},
    {"code": "ko", "label": "韩语", "native": "Korean"},
    {"code": "fr", "label": "法语", "native": "French"},
    {"code": "de", "label": "德语", "native": "German"},
    {"code": "es", "label": "西班牙语", "native": "Spanish"},
    {"code": "pt", "label": "葡萄牙语", "native": "Portuguese"},
    {"code": "it", "label": "意大利语", "native": "Italian"},
    {"code": "ru", "label": "俄语", "native": "Russian"},
    {"code": "ar", "label": "阿拉伯语", "native": "Arabic"},
    {"code": "th", "label": "泰语", "native": "Thai"},
    {"code": "vi", "label": "越南语", "native": "Vietnamese"},
    {"code": "hi", "label": "印地语", "native": "Hindi"},
]

SCENE_OPTIONS = [
    {"id": "general", "label": "通用翻译"},
    {"id": "travel", "label": "出国旅行"},
    {"id": "business", "label": "商务沟通"},
    {"id": "study", "label": "学习考试"},
    {"id": "social", "label": "聊天社交"},
]

SCENE_RULES = {
    "general": "优先输出自然、准确、易理解的通用表达。",
    "travel": "优先输出旅行场景下更地道、更直接的表达，必要时解释礼貌程度和使用情境。",
    "business": "优先输出礼貌、稳妥、专业的商务表达，避免过度口语化。",
    "study": "优先输出语法清晰、适合学习和记忆的表达，可适当指出重点词义。",
    "social": "优先输出自然、口语化、适合聊天社交的表达，保留情绪和语气。",
}

ALLOWED_IMAGE_MIME_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
}

LANGUAGE_MAP = {item["code"]: item for item in SUPPORTED_LANGUAGES}


class AppError(Exception):
    """Application-level error."""


@dataclass
class TranslationRequest:
    text: str
    source_language: str = "auto"
    target_language: str = "en"
    scene: str = "general"

    def normalized(self) -> "TranslationRequest":
        text = self.text.strip()
        if not text:
            raise AppError("请输入要翻译的内容。")
        if len(text) > 4000:
            raise AppError("单次文本翻译请控制在 4000 个字符以内，方便手机端更快返回结果。")

        source_language = normalize_language_code(self.source_language, allow_auto=True, fallback="auto")
        target_language = normalize_language_code(self.target_language, allow_auto=False, fallback="en")
        scene = self.scene if self.scene in SCENE_RULES else "general"

        if source_language != "auto" and source_language == target_language:
            raise AppError("源语言和目标语言不能相同。")

        return TranslationRequest(
            text=text,
            source_language=source_language,
            target_language=target_language,
            scene=scene,
        )


@dataclass
class ImageTranslationRequest:
    image_bytes: bytes
    filename: str
    mime_type: str
    source_language: str = "auto"
    target_language: str = "en"
    scene: str = "general"

    def normalized(self) -> "ImageTranslationRequest":
        if not self.image_bytes:
            raise AppError("请先上传或拍摄一张要翻译的图片。")
        if len(self.image_bytes) > MAX_IMAGE_BYTES:
            raise AppError("图片请控制在 8MB 以内，避免移动端上传过慢。")

        source_language = normalize_language_code(self.source_language, allow_auto=True, fallback="auto")
        target_language = normalize_language_code(self.target_language, allow_auto=False, fallback="en")
        scene = self.scene if self.scene in SCENE_RULES else "general"
        mime_type = normalize_mime_type(self.mime_type, self.filename)

        if source_language != "auto" and source_language == target_language:
            raise AppError("源语言和目标语言不能相同。")
        if mime_type not in ALLOWED_IMAGE_MIME_TYPES:
            raise AppError("当前仅支持 JPG、PNG、WebP 图片，请更换后重试。")

        return ImageTranslationRequest(
            image_bytes=self.image_bytes,
            filename=self.filename or "capture.jpg",
            mime_type=mime_type,
            source_language=source_language,
            target_language=target_language,
            scene=scene,
        )


@dataclass
class AppConfig:
    api_key: str
    text_model: str = DEFAULT_TEXT_MODEL
    vision_model: str = DEFAULT_VISION_MODEL
    temperature: float = 0.15
    top_p: float = 0.9
    timeout: int = 60


@dataclass
class TranslationMetadata:
    generated_at: str
    model: str
    request_id: str
    duration_seconds: float
    output_files: dict[str, str]


def normalize_language_code(code: str, allow_auto: bool, fallback: str) -> str:
    code = (code or "").strip()
    if code == "auto" and allow_auto:
        return "auto"
    if code in LANGUAGE_MAP and code != "auto":
        return code
    return fallback


def normalize_mime_type(mime_type: str, filename: str) -> str:
    resolved = (mime_type or "").strip().lower()
    if resolved == "image/jpg":
        return "image/jpeg"
    if resolved:
        return resolved

    guessed, _ = mimetypes.guess_type(filename or "")
    if guessed == "image/jpg":
        return "image/jpeg"
    return guessed or "image/jpeg"


def language_name(code: str) -> str:
    return LANGUAGE_MAP.get(code, {}).get("label", code)


def clean_response_text(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^```\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def extract_json_text(text: str) -> str:
    cleaned = clean_response_text(text)
    if cleaned.startswith("{") and cleaned.endswith("}"):
        return cleaned
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        return match.group(0).strip()
    return cleaned


def safe_list(value: Any, limit: int = 3) -> list[str]:
    if not isinstance(value, list):
        return []
    items = [str(item).strip() for item in value if str(item).strip()]
    return items[:limit]


def safe_str(value: Any, fallback: str = "") -> str:
    text = str(value).strip() if value is not None else ""
    return text or fallback


def normalize_confidence(value: str) -> str:
    normalized = (value or "").strip().lower()
    if normalized in {"low", "medium", "high"}:
        return normalized
    return "medium"


def serialize_text_request(translation_request: TranslationRequest) -> dict[str, Any]:
    payload = asdict(translation_request)
    payload["mode"] = "text"
    return payload


def serialize_image_request(translation_request: ImageTranslationRequest) -> dict[str, Any]:
    return {
        "mode": "image",
        "filename": translation_request.filename,
        "mime_type": translation_request.mime_type,
        "source_language": translation_request.source_language,
        "target_language": translation_request.target_language,
        "scene": translation_request.scene,
    }


def sanitize_result(
    raw: dict[str, Any],
    source_language: str,
    target_language: str,
    recognized_text_fallback: str,
) -> dict[str, Any]:
    detected = raw.get("detected_source_language") if isinstance(raw.get("detected_source_language"), dict) else {}
    target = raw.get("target_language") if isinstance(raw.get("target_language"), dict) else {}

    detected_code = safe_str(detected.get("code"), source_language)
    if detected_code == "auto":
        detected_code = "unknown"

    target_code = safe_str(target.get("code"), target_language)
    recognized_text = safe_str(raw.get("recognized_text"), recognized_text_fallback)
    translation = safe_str(raw.get("translation"))

    if not translation:
        raise AppError("模型没有返回可用的翻译结果，请稍后重试。")

    return {
        "detected_source_language": {
            "code": detected_code,
            "name": safe_str(detected.get("name"), language_name(detected_code)),
        },
        "target_language": {
            "code": target_code,
            "name": safe_str(target.get("name"), language_name(target_code)),
        },
        "recognized_text": recognized_text,
        "translation": translation,
        "meaning_in_chinese": safe_str(raw.get("meaning_in_chinese"), "这段内容的大意与语气已按场景做了语义化处理。"),
        "tone": safe_str(raw.get("tone"), "自然"),
        "romanization": safe_str(raw.get("romanization")),
        "alternatives": safe_list(raw.get("alternatives"), 3),
        "usage_notes": safe_list(raw.get("usage_notes"), 3),
        "ambiguity_alerts": safe_list(raw.get("ambiguity_alerts"), 3),
        "confidence": normalize_confidence(safe_str(raw.get("confidence"), "medium")),
    }


def build_text_prompt(translation_request: TranslationRequest) -> str:
    source_name = "自动识别" if translation_request.source_language == "auto" else language_name(translation_request.source_language)
    target_name = language_name(translation_request.target_language)
    scene_rule = SCENE_RULES.get(translation_request.scene, SCENE_RULES["general"])

    return f"""
你是一名专业 AI 翻译助手。请在保证意思准确的前提下，优先输出自然、易懂、符合语境的翻译，而不是机械逐字直译。

翻译要求：
1. 只返回 JSON，不要解释，不要使用 Markdown 代码块。
2. 如果源语言设置为自动识别，请先判断语言，再翻译到目标语言。
3. translation 必须是目标语言下自然、可直接使用的表达。
4. meaning_in_chinese 用简洁中文解释这句话真正想表达的意思，帮助用户避免只看字面造成误解。
5. 如果原文存在俚语、缩写、礼貌程度差异、文化语境差异或多重含义，请写入 ambiguity_alerts；如果没有明显歧义，返回空数组。
6. alternatives 提供 1 到 3 个同目标语言下的自然替代表达。
7. usage_notes 提供 1 到 3 条简短说明，帮助用户理解适用场景、礼貌程度或语气。
8. tone 用简短词语概括语气，例如“正式”“礼貌”“口语”“直接”等。
9. confidence 仅返回 low、medium、high 三选一。
10. recognized_text 保留原文即可。

场景要求：
{scene_rule}

输入信息：
- 源语言：{source_name}
- 目标语言：{target_name}
- 场景：{translation_request.scene}
- 原文：{translation_request.text}

请严格返回以下 JSON 结构：
{{
  "detected_source_language": {{
    "code": "zh-CN",
    "name": "简体中文"
  }},
  "target_language": {{
    "code": "{translation_request.target_language}",
    "name": "{target_name}"
  }},
  "recognized_text": "{translation_request.text}",
  "translation": "自然、可直接使用的目标语言翻译",
  "meaning_in_chinese": "用中文解释它真正想表达的意思",
  "tone": "礼貌",
  "romanization": "如目标语言适合读音提示则填写，否则返回空字符串",
  "alternatives": ["表达1", "表达2", "表达3"],
  "usage_notes": ["说明1", "说明2", "说明3"],
  "ambiguity_alerts": ["提醒1", "提醒2"],
  "confidence": "high"
}}
""".strip()


def build_image_prompt(translation_request: ImageTranslationRequest) -> str:
    source_name = "自动识别" if translation_request.source_language == "auto" else language_name(translation_request.source_language)
    target_name = language_name(translation_request.target_language)
    scene_rule = SCENE_RULES.get(translation_request.scene, SCENE_RULES["general"])

    return f"""
你是一名专业 AI 图片翻译助手。请先仔细识别图片中的主要文字，再基于语义完成翻译，避免只按字面硬翻导致用户难以理解。

识别与翻译要求：
1. 只返回 JSON，不要解释，不要使用 Markdown 代码块。
2. 先读取图片中的主要可见文字，忽略装饰性图案、纯图标、无意义水印和无关背景。
3. 如果图片中有多行文本，请按自然阅读顺序整理 recognized_text。
4. 如果文字模糊、遮挡、断行或混合多语言，请尽量推断最合理的原文，并把不确定点写入 ambiguity_alerts。
5. translation 必须是目标语言中自然、顺畅、符合当前场景的表达。
6. meaning_in_chinese 用中文解释这段内容真正想表达的意思，帮助用户理解，而不是只看字面。
7. alternatives 提供 1 到 3 个同目标语言下的候选表达。
8. usage_notes 提供 1 到 3 条说明，帮助用户理解场景、礼貌程度或可能的省略信息。
9. tone 用简短词语概括整体语气。
10. confidence 仅返回 low、medium、high 三选一。

场景要求：
{scene_rule}

输入信息：
- 图片源语言：{source_name}
- 目标语言：{target_name}
- 场景：{translation_request.scene}

请严格返回以下 JSON 结构：
{{
  "detected_source_language": {{
    "code": "en",
    "name": "英语"
  }},
  "target_language": {{
    "code": "{translation_request.target_language}",
    "name": "{target_name}"
  }},
  "recognized_text": "图片中识别出的原文",
  "translation": "语义自然的目标语言翻译",
  "meaning_in_chinese": "用中文解释图片原文的真正含义",
  "tone": "提示性",
  "romanization": "如目标语言适合读音提示则填写，否则返回空字符串",
  "alternatives": ["表达1", "表达2", "表达3"],
  "usage_notes": ["说明1", "说明2", "说明3"],
  "ambiguity_alerts": ["提醒1", "提醒2"],
  "confidence": "high"
}}
""".strip()


def build_image_data_url(translation_request: ImageTranslationRequest) -> str:
    encoded = base64.b64encode(translation_request.image_bytes).decode("ascii")
    return f"data:{translation_request.mime_type};base64,{encoded}"


class MimoClient:
    def __init__(self, config: AppConfig):
        self.config = config

    def call_messages(
        self,
        messages: list[dict[str, Any]],
        model: str,
        max_completion_tokens: int,
    ) -> tuple[dict[str, Any], float]:
        if requests is None:
            raise AppError("当前环境未安装 requests，请先执行 pip install -r requirements.txt。")

        payload = {
            "model": model,
            "messages": messages,
            "max_completion_tokens": max_completion_tokens,
            "temperature": self.config.temperature,
            "top_p": self.config.top_p,
            "stream": False,
            "thinking": {"type": "disabled"},
        }
        headers = {
            "api-key": self.config.api_key,
            "Content-Type": "application/json",
        }

        start_time = datetime.now()
        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=self.config.timeout)
        except requests.RequestException as exc:
            raise AppError(f"请求 MiMo 接口失败：{exc}") from exc

        duration = (datetime.now() - start_time).total_seconds()

        if response.status_code != 200:
            raise AppError(f"接口调用失败，状态码 {response.status_code}，响应内容：{response.text}")

        try:
            return response.json(), duration
        except json.JSONDecodeError as exc:
            raise AppError(f"接口返回的内容不是合法 JSON：{response.text}") from exc


def extract_assistant_content(response_json: dict[str, Any]) -> str:
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AppError("接口返回结构异常，未找到 choices[0].message.content。") from exc

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        text_chunks = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_chunks.append(str(item.get("text", "")))
        joined = "\n".join(chunk for chunk in text_chunks if chunk.strip()).strip()
        if joined:
            return joined

    return str(content)


def parse_model_result(
    response_json: dict[str, Any],
    source_language: str,
    target_language: str,
    recognized_text_fallback: str,
) -> dict[str, Any]:
    raw_text = extract_assistant_content(response_json)
    json_text = extract_json_text(raw_text)

    try:
        parsed = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise AppError(f"模型返回内容不是标准 JSON：{json_text}") from exc

    if not isinstance(parsed, dict):
        raise AppError("模型返回的 JSON 不是对象结构，无法继续处理。")

    return sanitize_result(parsed, source_language, target_language, recognized_text_fallback)


def create_request_id() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S")


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def build_report_text(
    mode: str,
    request_payload: dict[str, Any],
    result_dict: dict[str, Any],
    metadata: TranslationMetadata,
) -> str:
    mode_label = "图片翻译" if mode == "image" else "文本翻译"

    lines = [
        "=== 口袋译桥输出结果 ===",
        f"生成时间：{metadata.generated_at}",
        f"请求编号：{metadata.request_id}",
        f"调用模型：{metadata.model}",
        f"耗时：{metadata.duration_seconds:.2f} 秒",
        f"翻译模式：{mode_label}",
        "",
        "【翻译请求】",
        f"源语言：{request_payload.get('source_language', 'auto')}",
        f"目标语言：{request_payload.get('target_language', 'en')}",
        f"场景：{request_payload.get('scene', 'general')}",
    ]

    if mode == "image":
        lines.extend(
            [
                f"文件名：{request_payload.get('filename', 'capture.jpg')}",
                f"文件类型：{request_payload.get('mime_type', 'image/jpeg')}",
            ]
        )
    else:
        lines.append(f"原文：{request_payload.get('text', '')}")

    lines.extend(
        [
            "",
            "【识别与翻译】",
            f"识别语言：{result_dict['detected_source_language']['name']}",
            f"目标语言：{result_dict['target_language']['name']}",
            f"识别原文：{result_dict['recognized_text'] or '无'}",
            f"主翻译：{result_dict['translation']}",
            f"中文释义：{result_dict['meaning_in_chinese']}",
            f"语气判断：{result_dict['tone']}",
            f"读音提示：{result_dict['romanization'] or '无'}",
            f"可信度：{result_dict['confidence']}",
            "",
            "【候选表达】",
        ]
    )

    alternatives = result_dict["alternatives"] or ["无"]
    for index, item in enumerate(alternatives, start=1):
        lines.append(f"{index}. {item}")

    lines.extend(["", "【使用说明】"])
    usage_notes = result_dict["usage_notes"] or ["无"]
    for index, item in enumerate(usage_notes, start=1):
        lines.append(f"{index}. {item}")

    lines.extend(["", "【歧义提醒】"])
    ambiguity_alerts = result_dict["ambiguity_alerts"] or ["未发现明显歧义。"]
    for index, item in enumerate(ambiguity_alerts, start=1):
        lines.append(f"{index}. {item}")

    lines.extend(
        [
            "",
            "【输出文件】",
            f"TXT：{metadata.output_files['txt']}",
            f"JSON：{metadata.output_files['json']}",
        ]
    )
    return "\n".join(lines)


def save_outputs(
    mode: str,
    request_payload: dict[str, Any],
    result_dict: dict[str, Any],
    model_name: str,
    duration_seconds: float,
) -> TranslationMetadata:
    output_dir = ensure_output_dir()
    request_id = create_request_id()
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    txt_path = output_dir / f"{mode}_translation_result_{request_id}.txt"
    json_path = output_dir / f"{mode}_translation_result_{request_id}.json"

    metadata = TranslationMetadata(
        generated_at=generated_at,
        model=model_name,
        request_id=request_id,
        duration_seconds=duration_seconds,
        output_files={
            "txt": str(txt_path.resolve()),
            "json": str(json_path.resolve()),
        },
    )

    full_payload = {
        "mode": mode,
        "metadata": asdict(metadata),
        "request": request_payload,
        "result": result_dict,
    }

    txt_path.write_text(build_report_text(mode, request_payload, result_dict, metadata), encoding="utf-8")
    json_path.write_text(json.dumps(full_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def load_config(
    api_key: str = "",
    text_model: str = DEFAULT_TEXT_MODEL,
    vision_model: str = DEFAULT_VISION_MODEL,
    temperature: float = 0.15,
    top_p: float = 0.9,
    timeout: int = 60,
) -> AppConfig:
    resolved_key = api_key or os.getenv("MIMO_API_KEY", "")
    if not resolved_key:
        raise AppError("未检测到 API Key，请通过页面输入或环境变量 MIMO_API_KEY 提供。")

    return AppConfig(
        api_key=resolved_key.strip(),
        text_model=text_model,
        vision_model=vision_model,
        temperature=temperature,
        top_p=top_p,
        timeout=timeout,
    )


def run_text_translation(translation_request: TranslationRequest, config: AppConfig) -> dict[str, Any]:
    normalized_request = translation_request.normalized()
    client = MimoClient(config)
    prompt = build_text_prompt(normalized_request)
    messages = [{"role": "user", "content": prompt}]
    response_json, duration_seconds = client.call_messages(messages, config.text_model, max_completion_tokens=1400)
    result_dict = parse_model_result(
        response_json=response_json,
        source_language=normalized_request.source_language,
        target_language=normalized_request.target_language,
        recognized_text_fallback=normalized_request.text,
    )
    request_payload = serialize_text_request(normalized_request)
    metadata = save_outputs("text", request_payload, result_dict, config.text_model, duration_seconds)

    return {
        "mode": "text",
        "metadata": asdict(metadata),
        "request": request_payload,
        "result": result_dict,
    }


def run_image_translation(translation_request: ImageTranslationRequest, config: AppConfig) -> dict[str, Any]:
    normalized_request = translation_request.normalized()
    client = MimoClient(config)
    prompt = build_image_prompt(normalized_request)
    data_url = build_image_data_url(normalized_request)
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        }
    ]
    response_json, duration_seconds = client.call_messages(messages, config.vision_model, max_completion_tokens=1800)
    result_dict = parse_model_result(
        response_json=response_json,
        source_language=normalized_request.source_language,
        target_language=normalized_request.target_language,
        recognized_text_fallback="",
    )
    request_payload = serialize_image_request(normalized_request)
    metadata = save_outputs("image", request_payload, result_dict, config.vision_model, duration_seconds)

    return {
        "mode": "image",
        "metadata": asdict(metadata),
        "request": request_payload,
        "result": result_dict,
    }


SAMPLE_TEXT_TRANSLATION = {
    "mode": "text",
    "metadata": {
        "generated_at": "2026-04-21 16:10:08",
        "model": "mimo-v2-flash",
        "request_id": "20260421161008",
        "duration_seconds": 2.18,
        "output_files": {
            "txt": "outputs/text_translation_result_20260421161008.txt",
            "json": "outputs/text_translation_result_20260421161008.json",
        },
    },
    "request": {
        "mode": "text",
        "text": "你好，请问附近有地铁站吗？",
        "source_language": "auto",
        "target_language": "en",
        "scene": "travel",
    },
    "result": {
        "detected_source_language": {
            "code": "zh-CN",
            "name": "简体中文",
        },
        "target_language": {
            "code": "en",
            "name": "英语",
        },
        "recognized_text": "你好，请问附近有地铁站吗？",
        "translation": "Excuse me, is there a subway station nearby?",
        "meaning_in_chinese": "这句话是在礼貌地向路人或工作人员询问附近有没有地铁站，不是生硬的直译问法。",
        "tone": "礼貌",
        "romanization": "",
        "alternatives": [
            "Hi, is there a metro station nearby?",
            "Could you tell me if there is a subway station close to here?",
            "Is there a subway station around here?",
        ],
        "usage_notes": [
            "第一句最适合旅行问路场景。",
            "第二句更礼貌，适合问工作人员。",
            "第三句更口语，适合随口询问。",
        ],
        "ambiguity_alerts": [],
        "confidence": "high",
    },
}


SAMPLE_IMAGE_TRANSLATION = {
    "mode": "image",
    "metadata": {
        "generated_at": "2026-04-21 16:12:34",
        "model": "mimo-v2-omni",
        "request_id": "20260421161234",
        "duration_seconds": 3.06,
        "output_files": {
            "txt": "outputs/image_translation_result_20260421161234.txt",
            "json": "outputs/image_translation_result_20260421161234.json",
        },
    },
    "request": {
        "mode": "image",
        "filename": "airport-sign.jpg",
        "mime_type": "image/jpeg",
        "source_language": "auto",
        "target_language": "zh-CN",
        "scene": "travel",
    },
    "result": {
        "detected_source_language": {
            "code": "en",
            "name": "英语",
        },
        "target_language": {
            "code": "zh-CN",
            "name": "简体中文",
        },
        "recognized_text": "Gate A12 this way. Boarding starts at 7:30 PM.",
        "translation": "A12 登机口请往这边走，晚上 7:30 开始登机。",
        "meaning_in_chinese": "这是机场指示牌，前半句是在指路，后半句是在提醒这趟航班的登机开始时间。",
        "tone": "提示性",
        "romanization": "",
        "alternatives": [
            "A12 登机口在这边，19:30 开始登机。",
            "请往这边前往 A12 登机口，登机时间为晚上 7:30。",
            "A12 登机口方向在此，7:30 PM 开始登机。",
        ],
        "usage_notes": [
            "第一句适合直接显示给中文用户看。",
            "第二句语气更完整，适合播报或说明。",
            "第三句保留了 PM 写法，更接近原始机场标识。",
        ],
        "ambiguity_alerts": [],
        "confidence": "high",
    },
}
