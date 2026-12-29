"""Offline tests for the four-parameter plate score and its AHP weights."""

from __future__ import annotations

import pytest

import ahp
import prompts
import scoring
from mock_data import MOCK_DETECTIONS

# Deliberately unequal, test-only weights. They are not proposed AHP values: they make a swapped
# or ignored weight visible, and keep these tests valid when real judgments are entered in ahp.py.
TEST_WEIGHTS = {"P1": 0.1, "P2": 0.4, "P3": 0.3, "P4": 0.2}


@pytest.fixture
def fixed_weights(monkeypatch: pytest.MonkeyPatch) -> None:
    info = {**ahp.compute_weights(), "weights": TEST_WEIGHTS}
    monkeypatch.setattr(scoring, "compute_weights", lambda: info)


def _rows(*labels: str, excluded: tuple[str, ...] = ()) -> list[dict]:
    return [
        {"Include": label not in excluded, "Food Item": label, "Group": scoring.classify_label(label)}
        for label in labels
    ]


def _scores(result: dict) -> dict[str, float | None]:
    return {p["code"]: p["score"] for p in result["params"]}


# --- Food groups ---------------------------------------------------------------------------


def test_menu_groups_match_the_menu_exactly() -> None:
    assert set(scoring.MENU_GROUPS) == {item["en"] for item in prompts.MENU} | set(prompts.ADDED_DISHES)
    assert set(scoring.MENU_GROUPS.values()) <= set(scoring.GROUPS)


def test_freeform_labels_are_classified() -> None:
    assert scoring.classify_label("Fish Curry") == "Protein"
    assert scoring.classify_label("Egg Curry") == "Protein"
    assert scoring.classify_label("Roti") == "Staple"
    assert scoring.classify_label("Fried Brinjal") == "Vegetable"
    assert scoring.classify_label("Moong Dal") == "Pulse"
    assert scoring.classify_label("Cucumber Salad") == "Vegetable"
    assert scoring.classify_label("Fruit Salad") == scoring.EXTRA_GROUP
    assert scoring.classify_label("Suji Halwa") == scoring.EXTRA_GROUP


@pytest.mark.parametrize(
    ("label", "group"),
    [
        ("Eggplant Curry", "Vegetable"),  # not "egg"
        ("Fish Curry with Eggplant", "Protein"),
        ("Dalia", "Staple"),  # not "dal"
        ("Vegetable Dalia", "Staple"),
        ("Green Peas Curry", "Vegetable"),  # same as the menu's Potato-Peas Curry
        ("Yellow Peas Curry", "Pulse"),  # dried peas, as in ghugni
        ("Chickpeas Masala", "Pulse"),
        ("Tomato Chutney", "Extra"),  # same as the menu's Chutney
    ],
)
def test_lookalike_names_get_the_right_group(label: str, group: str) -> None:
    assert scoring.classify_label(label) == group


def test_eggplant_and_brinjal_score_the_same() -> None:
    eggplant = scoring.compute_plate_score(_rows("Steamed Rice", "Dal (Lentils)", "Eggplant Curry"))
    brinjal = scoring.compute_plate_score(_rows("Steamed Rice", "Dal (Lentils)", "Fried Brinjal"))
    assert _scores(eggplant) == _scores(brinjal)
    assert eggplant["total"] == brinjal["total"]


def test_review_rows_deduplicate_labels() -> None:
    detections = [*MOCK_DETECTIONS, {"label": "Pulao", "box_2d": [0, 0, 100, 100]}]
    rows = scoring.build_review_rows(detections)
    assert rows == [
        {"Include": True, "Food Item": "Pulao", "Group": "Staple"},
        {"Include": True, "Food Item": "Sweets or Payesh", "Group": "Extra"},
        {"Include": True, "Food Item": "Mixed Seasonal Vegetable Curry", "Group": "Vegetable"},
        {"Include": True, "Food Item": "Soyabean Curry", "Group": "Protein"},
    ]


# --- Parameters P1 to P4 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        ((), 0),
        (("Steamed Rice",), 25),
        (("Steamed Rice", "Papad"), 50),  # extras count towards diversity
        (("Steamed Rice", "Papad", "Chutney"), 75),
        (("Steamed Rice", "Papad", "Chutney", "Egg Curry"), 100),
        (("Steamed Rice", "Papad", "Chutney", "Egg Curry", "Potato Curry"), 100),  # capped
    ],
)
def test_p1_counts_different_items_up_to_the_target(labels: tuple[str, ...], expected: float) -> None:
    assert _scores(scoring.compute_plate_score(_rows(*labels)))["P1"] == expected


@pytest.mark.parametrize(
    ("labels", "p2", "p3"),
    [
        (("Steamed Rice",), 0, 0),
        (("Dal (Lentils)",), 70, 0),  # pulses are protein sources
        (("Egg (Whole)",), 70, 0),
        (("Dal (Lentils)", "Egg (Whole)"), 100, 0),
        (("Dal (Lentils)", "Egg (Whole)", "Soyabean Curry"), 100, 0),
        (("Potato Curry",), 0, 70),
        (("Potato Curry", "Leafy Greens (Saag)"), 0, 100),
    ],
)
def test_p2_and_p3_reward_presence_then_variety(labels: tuple[str, ...], p2: float, p3: float) -> None:
    scores = _scores(scoring.compute_plate_score(_rows(*labels)))
    assert (scores["P2"], scores["P3"]) == (p2, p3)


def test_repeated_item_counts_once() -> None:
    once = scoring.compute_plate_score(_rows("Dal (Lentils)", "Potato Curry"))
    repeated = scoring.compute_plate_score(
        _rows("Dal (Lentils)", "Dal (Lentils)", "Potato Curry", "Potato Curry")
    )
    assert _scores(repeated) == _scores(once)
    assert repeated["total"] == once["total"]


def test_unticked_items_are_ignored() -> None:
    unticked = scoring.compute_plate_score(
        _rows("Steamed Rice", "Dal (Lentils)", "Egg (Whole)", "Papad", excluded=("Egg (Whole)", "Papad"))
    )
    assert unticked == scoring.compute_plate_score(_rows("Steamed Rice", "Dal (Lentils)"))


def test_reviewer_group_overrides_the_automatic_one() -> None:
    row = {"Include": True, "Food Item": "Suji Halwa", "Group": "Vegetable"}
    scores = _scores(scoring.compute_plate_score([row]))
    assert scores["P3"] == 70
    assert scores["P4"] is None


# --- Weighted total ------------------------------------------------------------------------


def test_total_is_the_weighted_sum(fixed_weights: None) -> None:
    result = scoring.compute_plate_score(_rows("Steamed Rice", "Dal (Lentils)", "Papad"))
    # P1 = 75, P2 = 70, P3 = 0, P4 = 100
    assert [p["weight"] for p in result["params"]] == pytest.approx([0.1, 0.4, 0.3, 0.2])
    assert [p["weighted"] for p in result["params"]] == [7.5, 28.0, 0.0, 20.0]
    assert result["total"] == 55.5
    assert result["renormalised"] is False


def test_unscheduled_extra_is_not_penalised(fixed_weights: None) -> None:
    result = scoring.compute_plate_score(_rows("Steamed Rice", "Dal (Lentils)", "Potato Curry", "Egg (Whole)"))
    p4 = result["params"][3]
    assert p4["applicable"] is False
    assert p4["score"] is p4["weight"] is p4["weighted"] is None
    assert result["renormalised"] is True
    # The other weights are divided by 0.8 so they still sum to 1.
    assert [p["weight"] for p in result["params"][:3]] == pytest.approx([0.125, 0.5, 0.375])
    # (0.1 * 100 + 0.4 * 100 + 0.3 * 70) / 0.8 = 88.75, shown to one decimal
    assert result["total"] == pytest.approx(88.75, abs=0.051)
    assert result["grade"] == "Good"


def test_scheduled_but_missing_extra_is_penalised(fixed_weights: None) -> None:
    result = scoring.compute_plate_score(
        _rows("Steamed Rice", "Dal (Lentils)", "Potato Curry", "Egg (Whole)"), extra_scheduled=True
    )
    assert _scores(result)["P4"] == 0
    assert result["renormalised"] is False
    assert result["total"] == 71.0
    assert result["grade"] == "Needs improvement"


def test_mock_plate_score(fixed_weights: None) -> None:
    result = scoring.compute_plate_score(scoring.build_review_rows(MOCK_DETECTIONS))
    assert _scores(result) == {"P1": 100, "P2": 70, "P3": 70, "P4": 100}
    assert result["total"] == 79.0
    assert result["grade"] == "Needs improvement"


# These two hold for any valid weights, so they run against whatever ahp.py contains.


def test_best_plate_scores_100_and_empty_plate_scores_0() -> None:
    best = scoring.compute_plate_score(
        _rows("Dal (Lentils)", "Egg (Whole)", "Potato Curry", "Leafy Greens (Saag)")
    )
    assert (best["total"], best["grade"]) == (100, "Good")
    for scheduled in (False, True):
        empty = scoring.compute_plate_score([], extra_scheduled=scheduled)
        assert (empty["total"], empty["grade"]) == (0, "Poor")


def test_serving_an_extra_never_lowers_the_score() -> None:
    plates = [("Steamed Rice",), ("Steamed Rice", "Dal (Lentils)"), tuple(d["label"] for d in MOCK_DETECTIONS)]
    for plate in plates:
        without = scoring.compute_plate_score(_rows(*plate))["total"]
        assert scoring.compute_plate_score(_rows(*plate, "Papad"))["total"] >= without


@pytest.mark.parametrize(
    ("p2_weight", "total", "grade"),
    [
        (0.850, 85.0, "Good"),
        (0.849, 84.9, "Needs improvement"),
        (0.600, 60.0, "Needs improvement"),
        (0.599, 59.9, "Poor"),
    ],
)
def test_grade_cutoffs(monkeypatch: pytest.MonkeyPatch, p2_weight: float, total: float, grade: str) -> None:
    # Only P2 scores 100 and carries the chosen weight; P3 = 0 takes the rest.
    weights = {"P1": 0.0, "P2": p2_weight, "P3": 1 - p2_weight, "P4": 0.0}
    monkeypatch.setattr(scoring, "compute_weights", lambda: {"weights": weights})
    result = scoring.compute_plate_score(_rows("Dal (Lentils)", "Egg (Whole)"))
    assert (result["total"], result["grade"]) == (total, grade)


# --- AHP weights ---------------------------------------------------------------------------


def test_configured_weights_are_valid() -> None:
    weights = ahp.compute_weights()["weights"]
    assert tuple(weights) == ahp.CODES == tuple(scoring.PARAMETER_NAMES)
    assert sum(weights.values()) == pytest.approx(1)
    assert all(w > 0 for w in weights.values())


def test_equal_judgments_are_reported_as_placeholder() -> None:
    info = ahp.compute_weights(dict.fromkeys(ahp.PAIRWISE, 1))
    assert list(info["weights"].values()) == pytest.approx([0.25] * 4)
    assert info["placeholder"] is True


def test_ahp_recovers_weights_from_consistent_judgments() -> None:
    pairwise = {(a, b): TEST_WEIGHTS[a] / TEST_WEIGHTS[b] for a, b in ahp.PAIRWISE}
    info = ahp.compute_weights(pairwise)
    assert info["weights"] == pytest.approx(TEST_WEIGHTS)
    assert info["cr"] == pytest.approx(0, abs=1e-9)
    assert info["consistent"] is True
    assert info["placeholder"] is False


def test_ahp_flags_contradictory_judgments_and_rejects_invalid_ones() -> None:
    circular = {**dict.fromkeys(ahp.PAIRWISE, 1), ("P1", "P2"): 9, ("P2", "P3"): 9, ("P1", "P3"): 1 / 9}
    assert ahp.compute_weights(circular)["consistent"] is False
    with pytest.raises(ValueError, match="must be positive"):
        ahp.compute_weights({("P1", "P2"): 0})
