"""Food identification with Gemma 4, an open model served by llama.cpp on the organisation's own machine.

Photos are sent to no outside service. See README.md for how to start the server.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import os
import re
from collections.abc import Callable
from typing import Any

import requests
from dotenv import load_dotenv
from PIL import Image

from prompts import (
    EGG_COUNT_PROMPT, EGG_COUNT_SCHEMA, ICE_CREAM_LABEL, PACK_PROMPT, PACK_SCHEMA, PLATE_STATE_PROMPT,
    PLATE_STATE_SCHEMA, PLATE_STATES, RESPONSE_SCHEMA, SAME_DISH, SECOND_LOOKS, build_prompt,
)
from utils import to_pixels

logger = logging.getLogger(__name__)

# The exact build that was measured on the test plates. Another build or size can score differently.
MODEL_NAME = "gemma-4-26B-A4B-it-UD-Q3_K_M"

# Address of llama-server. Set GEMMA_URL when it runs on another machine of the organisation.
DEFAULT_GEMMA_URL = "http://127.0.0.1:8080"

MAX_DETECTIONS = 25
MAX_ANSWER_TOKENS = 900
CLOSE_UP_SIDE = 448
# Without a GPU one answer took up to about 100 seconds.
REQUEST_TIMEOUT_SECONDS = 300


class DetectionError(Exception):
    """Plain-language error raised when food detection cannot complete."""


def _strip_json_wrappers(raw_text: str) -> str:
    """Remove optional <think> blocks or markdown ```json fences around JSON output."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return cleaned


def _parse_and_validate(raw_text: str, width: int, height: int) -> list[dict[str, Any]]:
    """Parse JSON detections (list or {'items': [...]}) and validate labels & boxes."""
    cleaned_text = _strip_json_wrappers(raw_text)
    try:
        payload = json.loads(cleaned_text)
    except json.JSONDecodeError as exc:
        logger.error("Invalid JSON returned by model: %s", exc)
        raise DetectionError(
            "Received an unreadable response from the AI service. Please try again."
        ) from exc

    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        payload = payload["items"]

    if not isinstance(payload, list):
        logger.error("Expected JSON list from model, got %s", type(payload).__name__)
        raise DetectionError(
            "Received an unexpected response format from the AI service. Please try again."
        )

    validated: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        raw_label = str(item.get("label", "")).strip()
        if not raw_label:
            continue
        # Preserve specific food names for dishes outside the 21-item menu
        # rather than collapsing them to "Other Food Item".
        label = SAME_DISH.get(raw_label.lower(), raw_label)

        box_2d = item.get("box_2d")
        if to_pixels(box_2d, width, height) is None:
            continue

        ymin, xmin, ymax, xmax = (
            max(0, min(1000, round(float(v)))) for v in box_2d
        )
        validated.append(
            {
                "label": label,
                "box_2d": [min(ymin, ymax), min(xmin, xmax), max(ymin, ymax), max(xmin, xmax)],
            }
        )

        if len(validated) >= MAX_DETECTIONS:
            break

    return validated


def _parse_plate_state(raw_text: str) -> str:
    """Return the plate state, one of PLATE_STATES, from the model's JSON."""
    try:
        payload = json.loads(_strip_json_wrappers(raw_text))
    except json.JSONDecodeError:
        payload = None
    state = payload.get("state") if isinstance(payload, dict) else None
    if state not in PLATE_STATES:
        raise DetectionError("Received an unreadable response from the AI service. Please try again.")
    if state == "served" and payload.get("cut_edges"):
        return "cropped"
    return state


def _parse_egg_count(raw_text: str) -> float:
    """Add up the egg pieces in the model's JSON. Each half counts as 0.5, so two halves are one egg."""
    try:
        payload = json.loads(_strip_json_wrappers(raw_text))
    except json.JSONDecodeError:
        payload = None
    pieces = payload.get("pieces") if isinstance(payload, dict) else None
    if not isinstance(pieces, list) or any(piece not in ("whole", "half") for piece in pieces):
        raise DetectionError("Received an unreadable response from the AI service. Please try again.")
    return pieces.count("whole") + 0.5 * pieces.count("half")


def _parse_food(raw_text: str) -> str | None:
    """Return the food named in a second look, or None when the answer is unclear."""
    try:
        payload = json.loads(_strip_json_wrappers(raw_text))
    except json.JSONDecodeError:
        return None
    return payload.get("food") if isinstance(payload, dict) else None


def _parse_ice_creams(raw_text: str) -> list[dict[str, Any]]:
    """Return a detection for each pack of ice cream. An unclear answer adds nothing."""
    try:
        packs = json.loads(_strip_json_wrappers(raw_text))
    except json.JSONDecodeError:
        return []
    return [
        {"label": ICE_CREAM_LABEL, "box_2d": pack["box_2d"]}
        for pack in (packs if isinstance(packs, list) else [])
        if isinstance(pack, dict) and pack.get("kind") == "ice_cream" and to_pixels(pack.get("box_2d"), 1000, 1000)
    ]


def _close_up(image: Image.Image, box_2d: list[int]) -> Image.Image:
    """Cut one dish out of the photo with a quarter of its size around it."""
    x1, y1, x2, y2 = to_pixels(box_2d, *image.size)
    pad_x, pad_y = (x2 - x1) // 4, (y2 - y1) // 4
    crop = image.crop((max(0, x1 - pad_x), max(0, y1 - pad_y), min(image.width, x2 + pad_x), min(image.height, y2 + pad_y)))
    crop.thumbnail((CLOSE_UP_SIDE, CLOSE_UP_SIDE))
    return crop


def _encode_jpeg_bytes(image: Image.Image) -> bytes:
    """Encode a PIL image as compact JPEG bytes."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue()


def _get_secret(name: str, default: str = "") -> str:
    """Read a secret from environment variables (.env) or Streamlit st.secrets."""
    env_val = os.getenv(name, "").strip()
    if env_val:
        return env_val

    try:
        import streamlit as st

        secret_val = st.secrets.get(name, "")
        if secret_val:
            return str(secret_val).strip()
    except Exception:  # noqa: BLE001 - st.secrets may be unconfigured in local/test runs
        pass

    return default


def _ask_gemma(image: Image.Image, task: str, prompt_text: str, schema: dict, parse: Callable[[str], Any]) -> Any:
    """Send the photo and the prompt to the local Gemma server and return the parsed answer."""
    load_dotenv()
    url = _get_secret("GEMMA_URL", DEFAULT_GEMMA_URL).rstrip("/")
    photo = base64.b64encode(_encode_jpeg_bytes(image)).decode("ascii")
    body = {
        "temperature": 0,
        "max_tokens": MAX_ANSWER_TOKENS,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{photo}"}},
                    {"type": "text", "text": prompt_text},
                ],
            }
        ],
    }
    try:
        response = requests.post(f"{url}/v1/chat/completions", json=body, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.Timeout as exc:
        raise DetectionError("Gemma took too long to answer. Please try again in a moment.") from exc
    except requests.RequestException as exc:
        logger.warning("Gemma request failed: %s", type(exc).__name__)
        raise DetectionError(f"Gemma is not running at {url}. Start llama-server and try again.") from exc

    if response.status_code == 503:
        raise DetectionError("Gemma is still starting. Please wait a minute and try again.")
    if response.status_code != 200:
        logger.warning("Gemma server error (%s): %s", response.status_code, response.text[:250])
        raise DetectionError(f"The Gemma server returned an error ({response.status_code}). Please try again.")

    try:
        text = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise DetectionError("Received an unexpected response from Gemma. Please try again.") from exc
    if not str(text or "").strip():
        raise DetectionError("Gemma returned an empty answer. Please try again with a clearer photo.")

    result = parse(str(text))
    logger.info("%s succeeded with Gemma", task)
    return result


def detect_food(image: Image.Image) -> list[dict[str, Any]]:
    """Name the dishes on a plate photo and box them.

    Args:
        image: RGB Pillow Image already oriented and sized by utils.load_image.

    Returns:
        A validated list of {"label": str, "box_2d": [ymin, xmin, ymax, xmax]} dicts.
        Returns [] when no food is detected.

    Raises:
        DetectionError: When Gemma cannot be reached or its answer cannot be read.
    """
    detections = _ask_gemma(
        image,
        "Food detection",
        build_prompt(),
        RESPONSE_SCHEMA,
        lambda raw_text: _parse_and_validate(raw_text, *image.size),
    )
    for item in detections:
        if item["label"] not in SECOND_LOOKS:
            continue
        question, answers, changes_name, new_label = SECOND_LOOKS[item["label"]]
        schema = {"type": "object", "properties": {"food": {"type": "string", "enum": list(answers)}}, "required": ["food"]}
        if _ask_gemma(_close_up(image, item["box_2d"]), "Second look", question, schema, _parse_food) == changes_name:
            item["label"] = new_label
    if not any("ice cream" in item["label"].lower() for item in detections):
        detections += _ask_gemma(image, "Pack check", PACK_PROMPT, PACK_SCHEMA, _parse_ice_creams)
    return detections


def check_plate(image: Image.Image) -> str:
    """Return one of PLATE_STATES for a plate photo. Only "served" may be scored.

    Raises DetectionError when Gemma cannot answer, so that an unchecked plate is never scored.
    """
    return _ask_gemma(image, "Plate check", PLATE_STATE_PROMPT, PLATE_STATE_SCHEMA, _parse_plate_state)


def count_eggs(image: Image.Image) -> float:
    """Return how many eggs are on the plate, in steps of 0.5. 0 means that none could be counted."""
    return _ask_gemma(image, "Egg count", EGG_COUNT_PROMPT, EGG_COUNT_SCHEMA, _parse_egg_count)
