"""Dish masks from SAM 3, prompted with boxes from any detector.

Input is the app's own detection format, a list of {"label", "box_2d"} dicts, so this module does
not care which model found the dishes. torch and transformers are optional (requirements-sam3.txt)
and are imported only when masks are first requested.
"""

from __future__ import annotations

from functools import lru_cache
import importlib.util
import logging
import threading
from typing import Any

import numpy as np
from PIL import Image

from utils import to_pixels

MODEL_ID = "facebook/sam3"
# Pinned so that a later upload to the model page cannot change results.
MODEL_REVISION = "3c879f39826c281e95690f02c7821c4de09afae7"

_LOGGER = logging.getLogger(__name__)
_LOAD_LOCK = threading.Lock()


class SegmentationError(RuntimeError):
    """Raised with a user-facing message when masks cannot be produced."""


def is_available() -> bool:
    """Return True when the optional SAM 3 packages are installed."""
    return all(importlib.util.find_spec(name) is not None for name in ("torch", "transformers"))


@lru_cache(maxsize=1)
def _load_model() -> tuple[Any, Any]:
    """Load the SAM 3 processor and model once per server process.

    The weights are gated. huggingface_hub reads the access token from the HF_TOKEN environment
    variable, which Streamlit also fills from a top-level HF_TOKEN in secrets.toml.
    """
    from transformers import Sam3TrackerModel, Sam3TrackerProcessor

    processor = Sam3TrackerProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    model = Sam3TrackerModel.from_pretrained(MODEL_ID, revision=MODEL_REVISION).eval()
    return processor, model


def _predict(image: Image.Image, boxes: list[tuple[int, int, int, int]]) -> np.ndarray:
    """Return one boolean mask per (x1, y1, x2, y2) box, shaped (boxes, height, width)."""
    import torch

    try:
        with _LOAD_LOCK:
            processor, model = _load_model()
    except OSError as exc:  # missing token, access not approved, no network, disk full
        _LOGGER.warning("SAM 3 could not be loaded: %s", type(exc).__name__)
        raise SegmentationError(
            "Dish masks are unavailable: the SAM 3 model could not be downloaded. "
            "Check that HF_TOKEN is set and that its account has access to facebook/sam3."
        ) from exc

    inputs = processor(
        images=image,
        input_boxes=[[[float(v) for v in box] for box in boxes]],
        return_tensors="pt",
    )
    with torch.inference_mode():
        outputs = model(**inputs, multimask_output=False)
    masks = processor.post_process_masks(outputs.pred_masks, inputs["original_sizes"])[0]
    return masks[:, 0].numpy().astype(bool)


def segment_dishes(image: Image.Image, detections: list[dict[str, Any]]) -> list[np.ndarray | None]:
    """Return one boolean (height, width) mask per detection, in the same order.

    A detection whose box is invalid gets None.
    """
    pixel_boxes = [to_pixels(item.get("box_2d"), *image.size) for item in detections]
    usable = [box for box in pixel_boxes if box is not None]
    if not usable:
        return [None] * len(detections)

    try:
        masks = iter(_predict(image, usable))
    except SegmentationError:
        raise
    except Exception as exc:
        _LOGGER.exception("SAM 3 failed")
        raise SegmentationError("Dish masks could not be created for this photo.") from exc
    return [None if box is None else next(masks) for box in pixel_boxes]
