import argparse
import base64
import mimetypes
import os
import sys
import urllib.error
from pathlib import Path
from typing import Dict, List, Optional

from banana_gemini.cli import (
    API_KEY_NAMES,
    DEFAULT_TIMEOUT,
    extract_images,
    extract_text,
    first_env_value,
    join_url,
    load_dotenv,
    post_json,
    prepare_output_dir,
    save_json,
    save_text,
)


DEFAULT_MODEL = "google/gemini-3.1-flash-image-preview"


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
            "Missing API key. Set one of: " + ", ".join(API_KEY_NAMES),
            file=sys.stderr,
        )
        return 1

    instruction_path = Path(args.instruction_file).resolve()
    if not instruction_path.exists():
        print(f"Instruction file not found: {instruction_path}", file=sys.stderr)
        return 1

    instruction = instruction_path.read_text(encoding="utf-8").strip()
    if not instruction:
        print(f"Instruction file is empty: {instruction_path}", file=sys.stderr)
        return 1

    input_paths = [Path(path).resolve() for path in args.input_image]
    missing = [str(path) for path in input_paths if not path.exists()]
    if missing:
        print("Missing input image(s):", file=sys.stderr)
        for path in missing:
            print(path, file=sys.stderr)
        return 1

    payload = build_payload(
        model=args.model,
        instruction=instruction,
        input_paths=input_paths,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        image_only=args.image_only,
    )

    output_dir = prepare_output_dir(Path(args.output_dir))
    save_text(output_dir / "instruction.txt", instruction)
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
        "mode": "edit",
        "model": args.model,
        "resolved_model": response.get("model"),
        "provider": response.get("provider"),
        "endpoint": join_url(base_url, "chat/completions"),
        "output_dir": str(output_dir),
        "instruction_file": str(instruction_path),
        "input_images": [str(path) for path in input_paths],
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
        description="Edit or refine an existing image with a Gemini image model via an OpenRouter-compatible endpoint."
    )
    parser.add_argument(
        "--project-root",
        default=".",
        help="Project root used to locate .env (default: current directory).",
    )
    parser.add_argument(
        "--instruction-file",
        required=True,
        help="Path to a UTF-8 instruction text file.",
    )
    parser.add_argument(
        "--input-image",
        action="append",
        required=True,
        help="Input image path. Repeat this flag to provide multiple reference images.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory where edit artifacts will be saved.",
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
        help='Optional image_config.aspect_ratio, for example "16:9".',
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
    instruction: str,
    input_paths: List[Path],
    aspect_ratio: Optional[str],
    image_size: Optional[str],
    image_only: bool,
) -> Dict[str, object]:
    content: List[Dict[str, object]] = [{"type": "text", "text": instruction}]
    for path in input_paths:
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": encode_image_as_data_url(path)},
            }
        )

    payload: Dict[str, object] = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "modalities": ["image"] if image_only else ["image", "text"],
    }

    image_config: Dict[str, str] = {}
    if aspect_ratio:
        image_config["aspect_ratio"] = aspect_ratio
    if image_size:
        image_config["image_size"] = image_size
    if image_config:
        payload["image_config"] = image_config

    return payload


def encode_image_as_data_url(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type not in {"image/png", "image/jpeg", "image/webp", "image/gif"}:
        if mime_type is None:
            mime_type = "image/png"
        else:
            raise ValueError(f"Unsupported image type for {path}: {mime_type}")

    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
