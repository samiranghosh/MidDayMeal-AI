"""Offline tests: plates that are not freshly served are declined instead of scored."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

import models

DISHES = [{"label": "Steamed Rice", "box_2d": [0, 0, 1000, 500]}]


def _client(text: str) -> SimpleNamespace:
    reply = SimpleNamespace(text=text, candidates=[])
    return SimpleNamespace(models=SimpleNamespace(generate_content=lambda **_: reply))


@pytest.mark.parametrize("state", ["served", "eaten", "empty"])
def test_check_plate_returns_the_state(state: str) -> None:
    assert models.check_plate(Image.new("RGB", (50, 50)), client=_client(f'{{"state": "{state}"}}')) == state


@pytest.mark.parametrize("text", ['{"state": "tasty"}', '["served"]', "{}", "not json"])
def test_an_unclear_answer_is_an_error_not_a_pass(text: str) -> None:
    with pytest.raises(models.DetectionError):
        models.check_plate(Image.new("RGB", (50, 50)), client=_client(text))


def _png(color: str) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (200, 100), color).save(buffer, format="PNG")
    return buffer.getvalue()


def _start(monkeypatch: pytest.MonkeyPatch, check) -> tuple[AppTest, list[int]]:
    named: list[int] = []
    monkeypatch.setattr("segmentation.is_available", lambda: False)
    monkeypatch.setattr("models.check_plate", check)
    monkeypatch.setattr("models.detect_food", lambda image: named.append(1) or DISHES)
    app = AppTest.from_file(str(Path(__file__).parent.parent / "app.py"), default_timeout=30).run()
    app.selectbox[0].select_index(1).run()
    app.file_uploader[0].upload("plate.png", _png("white"), "image/png").run()
    return app.button[0].click().run(), named


def _scored(app: AppTest) -> bool:
    return any("Plate Score" in str(m.value) for m in app.markdown)


@pytest.mark.parametrize(("state", "words"), [("eaten", "partly eaten"), ("empty", "no food was found")])
def test_app_declines_and_does_not_score(monkeypatch: pytest.MonkeyPatch, state: str, words: str) -> None:
    app, named = _start(monkeypatch, lambda image: state)
    assert not app.exception
    message = " ".join(str(w.value) for w in app.warning)
    assert words in message and "Only freshly served plates are evaluated" in message
    assert not named and not _scored(app)


def test_a_new_photo_clears_the_message_and_can_be_scored(monkeypatch: pytest.MonkeyPatch) -> None:
    states = iter(["eaten", "served"])
    app, named = _start(monkeypatch, lambda image: next(states))
    app.file_uploader[0].upload("fresh.png", _png("green"), "image/png").run()
    assert not app.warning
    app.button[0].click().run()
    assert not app.exception
    assert named and not app.warning and _scored(app)


def test_a_failed_check_shows_the_error_and_does_not_score(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(image: Image.Image) -> str:
        raise models.DetectionError("Gemini is busy")

    app, named = _start(monkeypatch, fail)
    assert "Gemini is busy" in app.error[0].value
    assert not named and not _scored(app)
