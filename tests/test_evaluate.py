"""Offline tests for the evaluation script: dish mapping, metrics and the predict loop."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from PIL import Image

import evaluate
import models
from dish_mapping import AGREED, ALIASES, CODES, OUT_OF_SCOPE, expected_dishes, map_label


def _plate(dishes: str, labels: list[str]) -> dict:
    return {"dishes_on_plate": dishes, "model": "m",
            "detections": [{"label": label, "box_2d": [0, 0, 9, 9]} for label in labels]}


def test_mapping_only_uses_agreed_or_out_of_scope_names() -> None:
    assert len(AGREED) == 21
    assert set(CODES.values()) <= set(AGREED)
    assert {name for _, name in ALIASES} <= set(AGREED) | OUT_OF_SCOPE


def test_expected_dishes_parses_codes_and_unfamiliar_items() -> None:
    assert expected_dishes("Rice (01) + Aloo-soyabean (C1) + Unfamiliar (U0: Luchi (2 pcs))") == [
        "Steamed Rice", "Soyabean Curry", "Luchi"]
    assert expected_dishes("Unfamiliar (U0: Ripe banana (whole))") == ["Seasonal Fruit (Banana, etc.)"]
    with pytest.raises(ValueError):
        expected_dishes("Mystery (99)")


@pytest.mark.parametrize(("label", "name"), [
    ("Egg Curry", "Egg Curry"),
    ("Egg (Whole)", "Egg (Whole)"),
    ("Fried Fish", "Fish Curry"),
    ("chicken kosha", "Chicken Curry"),
    ("Puri", "Luchi"),
    ("Potato Curry", "Potato Curry"),          # an app label that ImageList never uses
    ("Fried Rice", "Fried Rice"),   # must not pass as Steamed Rice
    ("Eggplant Fry", "Beguni / Pakora"),       # must not pass as egg
])
def test_map_label(label: str, name: str) -> None:
    assert map_label(label) == name


def test_score_counts_errors_and_confusions() -> None:
    result = evaluate.score({
        "B01": _plate("Rice (01) + Dal (02)", ["Steamed Rice", "Steamed Rice", "Dal (Lentils)"]),
        "B02": _plate("Rice (01) + Egg (04)", ["Steamed Rice", "Egg (Whole)"]),
        "B03": _plate("Khichuri (12) + Papad (09)", []),
    })
    assert (result["tp"], result["fp"], result["fn"], result["exact"]) == (3, 1, 3, 1)
    assert result["pairs"] == {("Egg Curry", "Egg (Whole)"): 1}
    assert [r["agreed_error"] for r in result["rows"]] == [0, 0, -2]
    assert result["rows"][0]["repeat_boxes"] == 1
    whole = next(d for d in result["dishes"] if d["dish"] == "Egg (Whole)")
    assert whole["precision"] == 0 and whole["recall"] is None


def test_out_of_scope_food_is_scored_apart() -> None:
    dishes = "Rice (01) + Unfamiliar (U0: Luchi (2 pcs))"
    right = evaluate.score({"B43": _plate(dishes, ["Steamed Rice", "Puri"])})
    wrong = evaluate.score({"B43": _plate(dishes, ["Steamed Rice", "Papad"])})
    assert (right["tp"], right["fp"], right["fn"], right["exact"]) == (1, 0, 0, 1)
    assert (wrong["tp"], wrong["fp"], wrong["fn"]) == (1, 1, 0)
    assert wrong["pairs"] == {("Luchi", "Papad"): 1}
    # Off-list names count as errors on plates where that food is absent.
    assert evaluate.score({"B01": _plate("Rice (01)", ["Steamed Rice", "Puri"])})["fp"] == 1


def test_predict_uses_app_code_saves_and_resumes(tmp_path, monkeypatch) -> None:
    image = tmp_path / "p.jpg"
    Image.new("RGB", (40, 30)).save(image)
    calls = []

    def generate_content(**kwargs):
        calls.append(kwargs["model"])
        return SimpleNamespace(candidates=None, text='[{"label": "Papad", "box_2d": [0, 0, 500, 500]}]')

    fake = evaluate._RecordingClient(SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    monkeypatch.setattr(evaluate, "make_client", lambda: fake)
    row = {"path": image, "dishes_on_plate": "Papad (09)", }
    saved = {"model": "m", "prompt_sha256": "0" * 64, "started": "now", "plates": {}}
    evaluate.predict({"B01": row}, saved, tmp_path / "out", tries=1)
    evaluate.predict({"B01": row, "B02": row}, saved, tmp_path / "out", tries=1)

    on_disk = json.loads((tmp_path / "out" / "predictions.json").read_text())
    assert calls == [models.MODEL_NAME] * 2  # B01 was not sent twice
    assert on_disk["plates"]["B02"]["detections"][0]["label"] == "Papad"
    assert "synthetic" in evaluate.render(saved, evaluate.score(saved["plates"]))
