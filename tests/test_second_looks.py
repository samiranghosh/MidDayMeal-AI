"""Offline tests: close-ups correct look-alike dishes, and packed ice cream is added."""

from __future__ import annotations

import json

import pytest
from PIL import Image

import models
import prompts
from test_eggs import _replies

PACK = {"box_2d": [608, 144, 844, 416], "printed": "Metro", "kind": "ice_cream"}


def _detect(monkeypatch: pytest.MonkeyPatch, label: str, *answers: str) -> list[dict]:
    _replies(monkeypatch, json.dumps([{"label": label, "box_2d": [0, 0, 500, 500]}]), *answers)
    return models.detect_food(Image.new("RGB", (400, 300)))


@pytest.mark.parametrize(("named", "answer", "label"), [
    ("Egg Curry", '{"food": "chicken"}', "Chicken Curry"),
    ("Egg Curry", '{"food": "egg"}', "Egg Curry"),
    ("Egg Curry", "not json", "Egg Curry"),
    ("Mixed Seasonal Vegetable Curry", '{"food": "salad"}', "Salad"),
    ("Mixed Seasonal Vegetable Curry", '{"food": "cooked"}', "Mixed Seasonal Vegetable Curry"),
    ("Mixed Seasonal Vegetable Curry", '{"food": "other"}', "Mixed Seasonal Vegetable Curry"),
])
def test_a_close_up_changes_only_a_clear_mistake(
    monkeypatch: pytest.MonkeyPatch, named: str, answer: str, label: str
) -> None:
    assert [item["label"] for item in _detect(monkeypatch, named, answer, "[]")] == [label]


def test_chicken_jhol_is_chicken_curry(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _detect(monkeypatch, "Chicken Jhol", "[]")[0]["label"] == "Chicken Curry"


def test_only_ice_cream_packs_are_added(monkeypatch: pytest.MonkeyPatch) -> None:
    packs = json.dumps([PACK, {**PACK, "kind": "other"}, {**PACK, "box_2d": [5, 5, 5, 5]}])
    found = _detect(monkeypatch, "Steamed Rice", packs)
    assert found[1:] == [{"label": "Ice Cream", "box_2d": PACK["box_2d"]}]


def test_an_unclear_pack_answer_keeps_the_dishes(monkeypatch: pytest.MonkeyPatch) -> None:
    assert [item["label"] for item in _detect(monkeypatch, "Steamed Rice", "not json")] == ["Steamed Rice"]


def test_ice_cream_already_named_is_not_added_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(_detect(monkeypatch, "Vanilla Ice Cream")) == 1


def test_added_dishes_stay_out_of_the_naming_prompt() -> None:
    assert not any(f"- {name}:" in prompts.build_prompt() for name in prompts.ADDED_DISHES)
