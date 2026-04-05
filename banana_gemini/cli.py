import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


DEFAULT_MODEL = "google/gemini-3-pro-image-preview"
DEFAULT_TIMEOUT = 300
API_KEY_NAMES = (
    "OPENROUTER_API_KEY",
    "HAOXIANG_OPENAI_API_KEY",
    "OPENAI_API_KEY",
)


@dataclass
class GeneratedImage:
    data_url: str
    mime_type: str
    extension: str
    bytes_data: bytes


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    project_root = Path(args.project_root).resolve()
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    base_url = args.base_url or os.environ.get("OPENROUTER_BASE_URL")
    if not base_url:
        print("Missing OPENROUTER_BASE_URL.", file=sys.stderr)
        return 1

    api_key = args.api_key or first_env_value(API_KEY_NAMES)
    if not api_key:
        print(
            "Missing API key. Set one of: "
            + ", ".join(API_KEY_NAMES),
            file=sys.stderr,
        )
        return 1

    prompt_path = Path(args.prompt_file).resolve()
    if not prompt_path.exists():
        print(f"Prompt file not found: {prompt_path}", file=sys.stderr)
        return 1

    prompt = prompt_path.read_text(encoding="utf-8").strip()
    if not prompt:
        print(f"Prompt file is empty: {prompt_path}", file=sys.stderr)
        return 1

    payload = build_payload(
        model=args.model,
        prompt=prompt,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        image_only=args.image_only,
    )

    output_dir = prepare_output_dir(Path(args.output_dir))
    save_text(output_dir / "prompt.txt", prompt)
    save_json(output_dir / "request.json", payload)

    try:
        response = post_json(
            url=join_url(base_url, "chat/completions"),
            api_key=api_key,
            payload=payload,
            timeout=args.timeout,
        )
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        print(f"HTTP {exc.code} {exc.reason}", file=sys.stderr)
        print(error_body, file=sys.stderr)
        return 2
    except urllib.error.URLError as exc:
        print(f"Request failed: {exc}", file=sys.stderr)
        return 2

    save_json(output_dir / "response.json", response)

    assistant_text = extract_text(response)
    images = extract_images(response)
    if not images:
        print("The response did not contain any images.", file=sys.stderr)
        return 3

    image_paths = []
    for index, image in enumerate(images, start=1):
        image_path = output_dir / f"image_{index:02d}{image.extension}"
        image_path.write_bytes(image.bytes_data)
        image_paths.append(str(image_path))

    summary = {
        "model": args.model,
        "resolved_model": response.get("model"),
        "provider": response.get("provider"),
        "endpoint": join_url(base_url, "chat/completions"),
        "output_dir": str(output_dir),
        "prompt_file": str(prompt_path),
        "aspect_ratio": args.aspect_ratio,
        "image_size": args.image_size,
        "image_only": args.image_only,
        "image_count": len(images),
        "image_paths": image_paths,
        "assistant_text": assistant_text,
        "usage": response.get("usage"),
    }
    save_json(output_dir / "summary.json", summary)

    print(f"Saved {len(images)} image(s) to {output_dir}")
    for path in image_paths:
        print(path)
    if assistant_text:
        print("\nAssistant text:\n")
        print(assistant_text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate images with google/gemini-3-pro-image-preview via an OpenRouter-compatible endpoint."
    )
    parser.add_argument(
        "--project-root",
        default=".",
        help="Project root used to locate .env (default: current directory).",
    )
    parser.add_argument(
        "--prompt-file",
        required=True,
        help="Path to a UTF-8 prompt text file.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory where generation artifacts will be saved.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Model name (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--base-url",
        help="Override OPENROUTER_BASE_URL.",
    )
    parser.add_argument(
        "--api-key",
        help="Override API key from environment variables.",
    )
    parser.add_argument(
        "--aspect-ratio",
        help='Optional image_config.aspect_ratio, for example "4:1" or "16:9".',
    )
    parser.add_argument(
        "--image-size",
        help='Optional image_config.image_size, for example "1K", "2K", or "4K".',
    )
    parser.add_argument(
        "--image-only",
        action="store_true",
        help='Request only image output by sending modalities=["image"].',
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds (default: {DEFAULT_TIMEOUT}).",
    )
    return parser


def build_payload(
    model: str,
    prompt: str,
    aspect_ratio: Optional[str],
    image_size: Optional[str],
    image_only: bool,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "modalities": ["image"] if image_only else ["image", "text"],
    }

    image_config: Dict[str, Any] = {}
    if aspect_ratio:
        image_config["aspect_ratio"] = aspect_ratio
    if image_size:
        image_config["image_size"] = image_size
    if image_config:
        payload["image_config"] = image_config

    return payload


def load_dotenv(path: Path) -> None:
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if value and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)


def first_env_value(names: Iterable[str]) -> Optional[str]:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return None


def join_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def post_json(url: str, api_key: str, payload: Dict[str, Any], timeout: int) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url=url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8")
    return json.loads(body)


def extract_text(response: Dict[str, Any]) -> str:
    try:
        message = response["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return ""

    content = message.get("content")
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        texts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
                texts.append(str(item["text"]).strip())
        return "\n\n".join(part for part in texts if part)

    if isinstance(message.get("text"), str):
        return message["text"].strip()

    return ""


def extract_images(response: Dict[str, Any]) -> List[GeneratedImage]:
    try:
        message = response["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return []

    data_urls: List[str] = []

    images = message.get("images")
    if isinstance(images, list):
        for image in images:
            if not isinstance(image, dict):
                continue
            data_url = nested_get(image, "image_url", "url")
            if isinstance(data_url, str):
                data_urls.append(data_url)

    content = message.get("content")
    if isinstance(content, list):
        for item in content:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "image_url":
                data_url = nested_get(item, "image_url", "url")
                if isinstance(data_url, str):
                    data_urls.append(data_url)

    unique_data_urls = list(dict.fromkeys(data_urls))
    return [decode_data_url(data_url) for data_url in unique_data_urls]


def nested_get(data: Dict[str, Any], *keys: str) -> Any:
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def decode_data_url(data_url: str) -> GeneratedImage:
    if not data_url.startswith("data:") or "," not in data_url:
        raise ValueError("Unsupported image payload: expected a base64 data URL.")

    header, encoded = data_url.split(",", 1)
    mime_type = header[5:].split(";", 1)[0] or "application/octet-stream"
    extension = mimetypes.guess_extension(mime_type) or ".bin"
    bytes_data = base64.b64decode(encoded)
    return GeneratedImage(
        data_url=data_url,
        mime_type=mime_type,
        extension=extension,
        bytes_data=bytes_data,
    )


def prepare_output_dir(base_dir: Path) -> Path:
    base_dir = base_dir.resolve()
    for attempt in range(100):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        suffix = f"_{attempt:02d}" if attempt else ""
        output_dir = base_dir / f"{timestamp}{suffix}"
        try:
            output_dir.mkdir(parents=True, exist_ok=False)
            return output_dir
        except FileExistsError:
            continue
    raise RuntimeError(f"Could not allocate a unique output directory under {base_dir}")


def save_json(path: Path, payload: Dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def save_text(path: Path, text: str) -> None:
    path.write_text(text + "\n", encoding="utf-8")
