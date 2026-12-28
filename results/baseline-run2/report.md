# Dish recognition baseline

> **These plates are synthetic (AI-generated).** The results do not show how well the app works on real school photos.
> ImageList names the generator as "nanobanana", Google's own image model, so a Gemini model may find these images easier than photos.

- Plates: 48 of 48
- Model: gemini-3.5-flash-lite (48 plates)
- Started: 2026-12-28T17:06:53+00:00; prompt SHA-256 `e510a28e7065`
- One answer per plate. The model is not deterministic, so a new run can differ.
- Dish names follow the agreed 21-dish list; see `dish_mapping.py`.

## Overall

| Measure | Result |
|---|---|
| Precision (dishes reported that are on the plate) | 95.2% (179/188) |
| Recall (dishes on the plate that were reported) | 95.7% (179/187) |
| Plates with every agreed dish right and nothing extra | 40/48 |

## Per dish

| Dish | Plates with it | Precision | Recall | Missed | Wrongly reported |
|---|---|---|---|---|---|
| Steamed Rice | 36 | 100.0% | 100.0% | 0 | 0 |
| Dal (Lentils) | 24 | 100.0% | 100.0% | 0 | 0 |
| Sweets or Payesh | 24 | 100.0% | 91.7% | 2 | 0 |
| Mixed Seasonal Vegetable Curry | 18 | 100.0% | 77.8% | 4 | 0 |
| Papad | 18 | 100.0% | 100.0% | 0 | 0 |
| Chickpea Curry | 12 | 92.3% | 100.0% | 0 | 1 |
| Egg Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Soyabean Curry | 12 | 100.0% | 83.3% | 2 | 0 |
| Chicken Curry | 6 | 85.7% | 100.0% | 0 | 1 |
| Fish Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Khichdi | 6 | 100.0% | 100.0% | 0 | 0 |
| Paneer or Chhana Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Pulao | 6 | 100.0% | 100.0% | 0 | 0 |
| Seasonal Fruit (Banana, etc.) | 1 | 100.0% | 100.0% | 0 | 0 |
| Mashed Potato | 0 | 0.0% | n/a | 0 | 2 |
| Meat Curry | 0 | 0.0% | n/a | 0 | 1 |
| Potato Curry | 0 | 0.0% | n/a | 0 | 2 |
| Sweety or Payesh | 0 | 0.0% | n/a | 0 | 2 |

## Count errors

| Count | Exact | Too few | Too many | Mean absolute error |
|---|---|---|---|---|
| Agreed dishes on the plate | 44/48 | 3 | 1 | 0.08 |
| All foods, including out-of-scope ones | 48/48 | 0 | 0 | 0.00 |

- Expected counts come from the agreed mapping. ImageList's own `expected_known_count` predates it.
- Repeat boxes for a dish already reported on the same plate: 3.

## Typical confusions

Plates where exactly one food was missed and one was wrongly reported:

| Dish on the plate | Reported instead | Plates |
|---|---|---|
| Mixed Seasonal Vegetable Curry | Potato Curry | 2 |
| Mixed Seasonal Vegetable Curry | Mashed Potato | 2 |
| Sweets or Payesh | Sweety or Payesh | 2 |
| Soyabean Curry | Meat Curry | 1 |

## Plates with errors

| Plate | Missed | Wrongly reported |
|---|---|---|
| B02 | Mixed Seasonal Vegetable Curry | Potato Curry |
| B05 | Mixed Seasonal Vegetable Curry | Potato Curry |
| B19 | Mixed Seasonal Vegetable Curry | Mashed Potato |
| B32 | Mixed Seasonal Vegetable Curry | Mashed Potato |
| B38 | Sweets or Payesh | Sweety or Payesh |
| B42 | Sweets or Payesh | Sweety or Payesh |
| B46 | Soyabean Curry | Meat Curry |
| B48 | Soyabean Curry | Chicken Curry, Chickpea Curry |

## Labels outside the app's menu

| Model label | Scored as | Times |
|---|---|---|
| Biscuit | Biscuits | 2 |
| Fried Brinjal | Beguni / Pakora | 1 |
| Luchi | Luchi | 2 |
| Meat Curry | Meat Curry | 1 |
| Suji Halwa | Suji Halwa | 1 |
| Sweety or Payesh | Sweety or Payesh | 2 |

## Out-of-scope foods

| Plate | Food | Named correctly | Wrongly reported on this plate |
|---|---|---|---|
| B43 | Luchi | yes | - |
| B45 | Biscuits | yes | - |
| B46 | Suji Halwa | yes | Meat Curry |
| B47 | Beguni / Pakora | yes | - |
| B48 | Chana Sprouts | no | Chicken Curry, Chickpea Curry |

## Agreed dishes with no test plate

Egg (Whole), Rajma Curry, Potato Curry, Potato-Peas Curry, Leafy Greens (Saag), Mashed Potato, Chutney
