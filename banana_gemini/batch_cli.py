import argparse
import json
import os
import sys
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from banana_gemini.cli import (
    API_KEY_NAMES,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    build_payload,
    extract_images,
    extract_text,
    first_env_value,
    join_url,
    load_dotenv,
    post_json,
    save_json,
    save_text,
)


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

    prompt_path = Path(args.prompt_file).resolve()
    if not prompt_path.exists():
        print(f"Prompt file not found: {prompt_path}", file=sys.stderr)
        return 1

    prompt = prompt_path.read_text(encoding="utf-8").strip()
    if not prompt:
        print(f"Prompt file is empty: {prompt_path}", file=sys.stderr)
        return 1

    batch_dir = prepare_batch_dir(Path(args.output_dir))
    save_text(batch_dir / "prompt.txt", prompt)

    manifest: Dict[str, object] = {
        "mode": "batch_generate",
        "model": args.model,
        "endpoint": join_url(base_url, "chat/completions"),
        "prompt_file": str(prompt_path),
        "prompt_preview": prompt[:500],
        "aspect_ratio": args.aspect_ratio,
        "image_size": args.image_size,
        "image_only": args.image_only,
        "count": args.count,
        "batch_dir": str(batch_dir),
        "candidates": [],
    }

    for index in range(1, args.count + 1):
        payload = build_payload(
            model=args.model,
            prompt=prompt,
            aspect_ratio=args.aspect_ratio,
            image_size=args.image_size,
            image_only=args.image_only,
        )

        candidate_dir = batch_dir / f"candidate_{index:02d}"
        candidate_dir.mkdir(parents=True, exist_ok=False)
        save_json(candidate_dir / "request.json", payload)

        try:
            response = post_json(
                url=join_url(base_url, "chat/completions"),
                api_key=api_key,
                payload=payload,
                timeout=args.timeout,
            )
        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")
            error_payload = {
                "candidate_index": index,
                "http_code": exc.code,
                "reason": exc.reason,
                "body": error_body,
            }
            save_json(candidate_dir / "error.json", error_payload)
            manifest["candidates"].append(error_payload)
            continue
        except urllib.error.URLError as exc:
            error_payload = {
                "candidate_index": index,
                "error": str(exc),
            }
            save_json(candidate_dir / "error.json", error_payload)
            manifest["candidates"].append(error_payload)
            continue

        save_json(candidate_dir / "response.json", response)

        assistant_text = extract_text(response)
        images = extract_images(response)
        image_paths = []
        for image_index, image in enumerate(images, start=1):
            image_path = candidate_dir / f"image_{image_index:02d}{image.extension}"
            image_path.write_bytes(image.bytes_data)
            image_paths.append(str(image_path))

        summary = {
            "candidate_index": index,
            "resolved_model": response.get("model"),
            "provider": response.get("provider"),
            "image_paths": image_paths,
            "image_count": len(images),
            "assistant_text": assistant_text,
            "usage": response.get("usage"),
        }
        save_json(candidate_dir / "summary.json", summary)
        manifest["candidates"].append(summary)
        print(f"Candidate {index}: saved {len(images)} image(s) to {candidate_dir}")

    save_json(batch_dir / "manifest.json", manifest)
    print(f"\nBatch saved to {batch_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate multiple image candidates with the same prompt via an OpenRouter-compatible endpoint."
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
        "--count",
        type=int,
        default=4,
        help="How many candidates to generate (default: 4).",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs/batches",
        help="Directory where batch artifacts will be saved.",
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


def prepare_batch_dir(base_dir: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    batch_dir = base_dir.resolve() / timestamp
    batch_dir.mkdir(parents=True, exist_ok=False)
    return batch_dir
