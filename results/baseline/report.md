# Dish recognition baseline

> **These plates are synthetic (AI-generated).** The results do not show how well the app works on real school photos.
> ImageList names the generator as "nanobanana", Google's own image model, so a Gemini model may find these images easier than photos.

- Plates: 48 of 48
- Model: gemini-3.5-flash-lite (48 plates)
- Started: 2026-12-28T16:56:00+00:00; prompt SHA-256 `e510a28e7065`
- One answer per plate. The model is not deterministic, so a new run can differ.
- Dish names follow the agreed 21-dish list; see `dish_mapping.py`.

## Overall

| Measure | Result |
|---|---|
| Precision (dishes reported that are on the plate) | 96.8% (181/187) |
| Recall (dishes on the plate that were reported) | 96.8% (181/187) |
| Plates with every agreed dish right and nothing extra | 41/48 |

## Per dish

| Dish | Plates with it | Precision | Recall | Missed | Wrongly reported |
|---|---|---|---|---|---|
| Steamed Rice | 36 | 100.0% | 100.0% | 0 | 0 |
| Dal (Lentils) | 24 | 100.0% | 95.8% | 1 | 0 |
| Sweets or Payesh | 24 | 100.0% | 95.8% | 1 | 0 |
| Mixed Seasonal Vegetable Curry | 18 | 100.0% | 83.3% | 3 | 0 |
| Papad | 18 | 100.0% | 100.0% | 0 | 0 |
| Chickpea Curry | 12 | 92.3% | 100.0% | 0 | 1 |
| Egg Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Soyabean Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Chicken Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Fish Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Khichdi | 6 | 100.0% | 100.0% | 0 | 0 |
| Paneer or Chhana Curry | 6 | 100.0% | 83.3% | 1 | 0 |
| Pulao | 6 | 100.0% | 100.0% | 0 | 0 |
| Seasonal Fruit (Banana, etc.) | 1 | 100.0% | 100.0% | 0 | 0 |
| Mashed Potato | 0 | 0.0% | n/a | 0 | 1 |
| Potato Curry | 0 | 0.0% | n/a | 0 | 3 |
| Sweety or Payesh | 0 | 0.0% | n/a | 0 | 1 |

## Count errors

| Count | Exact | Too few | Too many | Mean absolute error |
|---|---|---|---|---|
| Agreed dishes on the plate | 45/48 | 2 | 1 | 0.06 |
| All foods, including out-of-scope ones | 47/48 | 1 | 0 | 0.02 |

- Expected counts come from the agreed mapping. ImageList's own `expected_known_count` predates it.
- Repeat boxes for a dish already reported on the same plate: 2.

## Typical confusions

Plates where exactly one food was missed and one was wrongly reported:

| Dish on the plate | Reported instead | Plates |
|---|---|---|
| Mixed Seasonal Vegetable Curry | Potato Curry | 2 |
| Mixed Seasonal Vegetable Curry | Mashed Potato | 1 |
| Sweets or Payesh | Sweety or Payesh | 1 |
| Paneer or Chhana Curry | Potato Curry | 1 |
| Chana Sprouts | Chickpea Curry | 1 |

## Plates with errors

| Plate | Missed | Wrongly reported |
|---|---|---|
| B03 | Dal (Lentils) | - |
| B05 | Mixed Seasonal Vegetable Curry | Potato Curry |
| B32 | Mixed Seasonal Vegetable Curry | Mashed Potato |
| B35 | Mixed Seasonal Vegetable Curry | Potato Curry |
| B38 | Sweets or Payesh | Sweety or Payesh |
| B39 | Paneer or Chhana Curry | Potato Curry |
| B48 | - | Chickpea Curry |

## Labels outside the app's menu

| Model label | Scored as | Times |
|---|---|---|
| Biscuits | Biscuits | 2 |
| Fried Brinjal | Beguni / Pakora | 1 |
| Luchi | Luchi | 2 |
| Suji Halwa | Suji Halwa | 1 |
| Sweety or Payesh | Sweety or Payesh | 1 |

## Out-of-scope foods

| Plate | Food | Named correctly | Wrongly reported on this plate |
|---|---|---|---|
| B43 | Luchi | yes | - |
| B45 | Biscuits | yes | - |
| B46 | Suji Halwa | yes | - |
| B47 | Beguni / Pakora | yes | - |
| B48 | Chana Sprouts | no | Chickpea Curry |

## Agreed dishes with no test plate

Egg (Whole), Rajma Curry, Potato Curry, Potato-Peas Curry, Leafy Greens (Saag), Mashed Potato, Chutney
