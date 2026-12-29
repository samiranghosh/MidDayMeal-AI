"""Offline tests: eggs are counted in halves, and a fried egg taken for a sweet is corrected."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

import models
import scoring


def _replies(monkeypatch: pytest.MonkeyPatch, *texts: str) -> None:
    answers = iter(texts)
    monkeypatch.setattr(models, "load_dotenv", lambda: None)
    monkeypatch.setattr(models.requests, "post", lambda *args, **kwargs: SimpleNamespace(
        status_code=200, json=lambda text=next(answers): {"choices": [{"message": {"content": text}}]}))


@pytest.mark.parametrize(("pieces", "expected"), [
    ('["half"]', 0.5),
    ('["whole"]', 1),
    ('["half", "half"]', 1),
    ('["half", "half", "half"]', 1.5),
    ('["whole", "half"]', 1.5),
    ("[]", 0),
])
def test_halves_add_up(monkeypatch: pytest.MonkeyPatch, pieces: str, expected: float) -> None:
    _replies(monkeypatch, f'{{"pieces": {pieces}}}')
    assert models.count_eggs(Image.new("RGB", (50, 50))) == expected


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"pieces": ["quarter"]}'])
def test_an_unclear_count_is_an_error(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    _replies(monkeypatch, text)
    with pytest.raises(models.DetectionError):
        models.count_eggs(Image.new("RGB", (50, 50)))


@pytest.mark.parametrize(("count", "text"), [
    (0.5, "1/2 egg"), (1, "1 egg"), (1.0, "1 egg"), (1.5, "1 1/2 eggs"), (2.0, "2 eggs"),
])
def test_format_eggs(count: float, text: str) -> None:
    assert scoring.format_eggs(count) == text


@pytest.mark.parametrize(("label", "expected"), [
    ("Egg (Whole)", True), ("Egg Curry", True), ("Fried Eggs", True), ("Eggplant Fry", False), ("Veggie Curry", False),
])
def test_is_egg(label: str, expected: bool) -> None:
    assert scoring.is_egg(label) is expected


@pytest.mark.parametrize(("answer", "label"), [
    ('{"food": "egg"}', "Egg (Whole)"),
    ('{"food": "sweet"}', "Sweets or Payesh"),
    ('{"food": "other"}', "Sweets or Payesh"),
    ("not json", "Sweets or Payesh"),
])
def test_only_a_clear_egg_replaces_a_sweet(monkeypatch: pytest.MonkeyPatch, answer: str, label: str) -> None:
    named = ('[{"label": "Steamed Rice", "box_2d": [0, 0, 500, 500]},'
             ' {"label": "Sweets or Payesh", "box_2d": [600, 600, 1000, 1000]}]')
    _replies(monkeypatch, named, answer, "[]")
    found = models.detect_food(Image.new("RGB", (400, 300)))
    assert [item["label"] for item in found] == ["Steamed Rice", label]


@pytest.mark.parametrize(("label", "count", "shown"), [
    ("Egg Curry", 0.5, "1/2 egg"),
    ("Egg (Whole)", 0.0, "could not be counted"),
    ("Egg Curry", None, "could not be counted"),  # the count failed, but the dishes still show
    ("Dal (Lentils)", 1.0, None),  # no egg named, so Gemma is not asked for a count
])
def test_app_shows_the_egg_count(monkeypatch: pytest.MonkeyPatch, label: str, count: float | None, shown: str | None) -> None:
    asked: list[int] = []

    def counted(image: Image.Image) -> float:
        asked.append(1)
        if count is None:
            raise models.DetectionError("No answer")
        return count

    monkeypatch.setattr("segmentation.is_available", lambda: False)
    monkeypatch.setattr("photo_check.check_photo", lambda image: None)
    monkeypatch.setattr("models.check_plate", lambda image: "served")
    monkeypatch.setattr("models.detect_food", lambda image: [{"label": label, "box_2d": [0, 0, 1000, 500]}])
    monkeypatch.setattr("models.count_eggs", counted)
    photo = io.BytesIO()
    Image.new("RGB", (200, 100), "white").save(photo, format="PNG")
    app = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=30).run()
    app.selectbox[0].select_index(1).run()
    app.file_uploader[0].upload("plate.png", photo.getvalue(), "image/png").run()
    app.button[0].click().run()
    assert not app.exception
    lines = [str(m.value) for m in app.markdown if "Eggs on the plate" in str(m.value)]
    assert bool(asked) == (shown is not None)
    assert (shown in lines[0]) if shown else not lines
