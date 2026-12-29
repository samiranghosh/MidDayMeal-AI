"""Offline unit tests for taxonomy, image processing, bounding boxes, and the Gemma client."""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest
import requests
from PIL import Image

import models
import prompts
import utils
from mock_data import MOCK_DETECTIONS


def _png_bytes(width: int = 400, height: int = 300, color: tuple[int, int, int] = (240, 220, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


def test_taxonomy_integrity() -> None:
    assert len(prompts.MENU) == 21
    assert len(prompts.LABELS) == 22
    assert len(set(prompts.LABELS)) == 22
    assert prompts.OTHER_LABEL in prompts.LABELS

    for label in prompts.LABELS:
        assert label in prompts.BENGALI
        assert prompts.BENGALI[label].strip() != ""

    prompt_text = prompts.build_prompt().lower()
    assert "confidence" not in prompt_text
    assert "never return 'other'" in prompt_text
    schema_props = prompts.RESPONSE_SCHEMA["items"]["properties"]
    assert "enum" not in schema_props["label"]
    assert "confidence" not in schema_props
    assert "bengali_label" not in schema_props


def test_to_pixels_conversion_and_edge_cases() -> None:
    assert utils.to_pixels([0, 0, 500, 1000], 200, 100) == (0, 0, 200, 50)
    # Inverted coordinates are ordered cleanly and clamped to bounds.
    assert utils.to_pixels([800, 900, 200, 100], 100, 100) == (10, 20, 90, 80)
    assert utils.to_pixels([-50, -10, 1500, 1200], 100, 100) == (0, 0, 100, 100)

    # Invalid or zero-area boxes return None without crashing.
    assert utils.to_pixels([0, 0, 100], 200, 100) is None
    assert utils.to_pixels([100, 100, 100, 500], 200, 100) is None
    assert utils.to_pixels([100, 200, 500, 200], 200, 100) is None
    assert utils.to_pixels([True, 0, 500, 500], 200, 100) is None
    assert utils.to_pixels("bad", 200, 100) is None


def test_load_image_exif_transpose_and_downscale() -> None:
    # Create a portrait image tagged with EXIF Orientation=6 (90 deg CW rotation -> landscape).
    img = Image.new("RGB", (200, 400), color=(255, 255, 255))
    exif = img.getexif()
    exif[274] = 6
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())

    loaded = utils.load_image(buf.getvalue())
    assert loaded.mode == "RGB"
    assert loaded.size == (400, 200)

    # Large images are downscaled so the longest side is at most MAX_IMAGE_SIDE.
    large = utils.load_image(_png_bytes(width=3200, height=1600))
    assert max(large.size) == utils.MAX_IMAGE_SIDE
    assert large.size == (1600, 800)

    with pytest.raises(utils.InvalidImageError):
        utils.load_image(b"not an image at all")


def test_draw_boxes_preserves_size_and_does_not_mutate_input() -> None:
    original = Image.new("RGB", (1600, 1200), color=(250, 250, 250))
    before_bytes = original.tobytes()

    annotated = utils.draw_boxes(original, MOCK_DETECTIONS)
    assert annotated.size == original.size
    assert original.tobytes() == before_bytes
    assert annotated.tobytes() != before_bytes

    font = utils._load_font(45)
    assert getattr(font, "size", 0) >= 40


def _answer(monkeypatch: pytest.MonkeyPatch, text: str, status: int = 200) -> list[dict]:
    """Make the Gemma server answer with this text, and record what it was sent."""
    sent: list[dict] = []

    def post(url: str, **kwargs):
        sent.append({"url": url, **kwargs})
        return SimpleNamespace(
            status_code=status, text=text, json=lambda: {"choices": [{"message": {"content": text}}]}
        )

    monkeypatch.setattr(models, "load_dotenv", lambda: None)
    monkeypatch.setattr(models.requests, "post", post)
    return sent


def test_detect_food_parsing_and_sanitization(monkeypatch: pytest.MonkeyPatch) -> None:
    _answer(
        monkeypatch,
        '[{"label": "Pulao", "box_2d": [100, 100, 500, 500]},'
        ' {"label": "Fish Curry", "box_2d": [550, 550, 800, 800]},'
        ' {"label": "Dal (Lentils)", "box_2d": [10, 20, 30]}]',
    )
    assert models.detect_food(Image.new("RGB", (500, 500))) == [
        {"label": "Pulao", "box_2d": [100, 100, 500, 500]},
        {"label": "Fish Curry", "box_2d": [550, 550, 800, 800]},
    ]


def test_photos_go_only_to_the_gemma_server(monkeypatch: pytest.MonkeyPatch) -> None:
    img = Image.new("RGB", (300, 300))
    monkeypatch.setenv("GEMINI_API_KEY", "left-over-key")
    monkeypatch.setenv("GROQ_API_KEY", "left-over-key")
    monkeypatch.delenv("GEMMA_URL", raising=False)
    sent = _answer(monkeypatch, "[]")
    assert models.detect_food(img) == []
    monkeypatch.setenv("GEMMA_URL", "http://10.0.0.5:9000/")
    models.detect_food(img)
    # Each photo is sent twice: to name the dishes, then to look for packed ice cream.
    assert [s["url"] for s in sent] == [
        *["http://127.0.0.1:8080/v1/chat/completions"] * 2, *["http://10.0.0.5:9000/v1/chat/completions"] * 2]
    assert "left-over-key" not in str(sent)
    photo, prompt = sent[0]["json"]["messages"][0]["content"]
    assert photo["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert prompt["text"] == prompts.build_prompt()


@pytest.mark.parametrize(("text", "status", "message"), [
    ("{bad json", 200, "unreadable"),
    ("   ", 200, "empty answer"),
    ("Loading model", 503, "still starting"),
    ("oops", 500, "error \\(500\\)"),
])
def test_bad_answers_become_errors(monkeypatch: pytest.MonkeyPatch, text: str, status: int, message: str) -> None:
    _answer(monkeypatch, text, status)
    with pytest.raises(models.DetectionError, match=message):
        models.detect_food(Image.new("RGB", (300, 300)))


@pytest.mark.parametrize(("error", "message"), [
    (requests.Timeout(), "too long"),
    (requests.ConnectionError(), "not running at http://127.0.0.1:8080"),
])
def test_an_unreachable_server_is_an_error(monkeypatch: pytest.MonkeyPatch, error: Exception, message: str) -> None:
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(models, "load_dotenv", lambda: None)
    monkeypatch.delenv("GEMMA_URL", raising=False)
    monkeypatch.setattr(models.requests, "post", fail)
    with pytest.raises(models.DetectionError, match=message):
        models.detect_food(Image.new("RGB", (300, 300)))


def test_parse_accepts_wrapped_json() -> None:
    fenced = '<think>reasoning</think>\n```json\n{"items": [{"label": "Pulao", "box_2d": [50, 50, 400, 400]}]}\n```'
    assert models._parse_and_validate(fenced, 400, 400) == [{"label": "Pulao", "box_2d": [50, 50, 400, 400]}]


def test_deduplicated_rows_preserves_order_and_maps_bengali() -> None:
    import app

    detections = [
        {"label": "Pulao", "box_2d": [10, 10, 100, 100]},
        {"label": "Dal (Lentils)", "box_2d": [20, 20, 120, 120]},
        {"label": "Pulao", "box_2d": [150, 150, 300, 300]},
    ]
    assert app._deduplicated_rows(detections) == [
        {"Food Item": "Pulao", "Bengali Name": "পোলাও"},
        {"Food Item": "Dal (Lentils)", "Bengali Name": "ডাল"},
    ]

    table_html = app._render_food_table(app._deduplicated_rows(detections))
    assert "Food Item" in table_html
    assert "Bengali Name" in table_html
    assert "Pulao" in table_html
    assert "ডাল" in table_html


def test_schools_list_and_resolution() -> None:
    import app
    import schools

    assert len(schools.SCHOOLS) == 25
    assert len(set(schools.SCHOOLS)) == 25

    assert app._resolve_school_name(schools.SCHOOL_PLACEHOLDER, "Custom") == ""
    assert app._resolve_school_name(schools.SCHOOLS[0], "") == schools.SCHOOLS[0]
    assert app._resolve_school_name(schools.OTHER_SCHOOL_OPTION, "   ") == ""
    assert app._resolve_school_name(schools.OTHER_SCHOOL_OPTION, "  Test School  ") == "Test School"


def test_ist_timestamp_and_app_smoke() -> None:
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import app

    ts = app._current_ist_timestamp()
    assert ts.endswith("IST")

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(app_path).run()
    assert not at.exception
    assert len(at.selectbox) == 1
    assert at.button[0].disabled is True


