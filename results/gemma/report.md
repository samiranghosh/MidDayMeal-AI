# Dish recognition results

> **These plates are synthetic (AI-generated).** The results do not show how well the app works on real school photos.
> ImageList names the generator as "nanobanana", Google's own image model, so Google's Gemma and Gemini may find these images easier than photos.

- Plates: 48 of 48
- Model: gemma-4-26B-A4B-it-UD-Q3_K_M (48 plates)
- Started: 2026-12-28T20:33:18+00:00; prompt SHA-256 `e510a28e7065`
- One answer per plate. A new run can differ.
- Dish names follow the agreed 21-dish list; see `dish_mapping.py`.

## Overall

| Measure | Result |
|---|---|
| Precision (dishes reported that are on the plate) | 96.3% (181/188) |
| Recall (dishes on the plate that were reported) | 96.8% (181/187) |
| Plates with every agreed dish right and nothing extra | 42/48 |

## Per dish

| Dish | Plates with it | Precision | Recall | Missed | Wrongly reported |
|---|---|---|---|---|---|
| Steamed Rice | 36 | 100.0% | 97.2% | 1 | 0 |
| Dal (Lentils) | 24 | 95.8% | 95.8% | 1 | 1 |
| Sweets or Payesh | 24 | 100.0% | 95.8% | 1 | 0 |
| Mixed Seasonal Vegetable Curry | 18 | 100.0% | 88.9% | 2 | 0 |
| Papad | 18 | 94.4% | 94.4% | 1 | 1 |
| Chickpea Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Egg Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Soyabean Curry | 12 | 100.0% | 100.0% | 0 | 0 |
| Chicken Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Fish Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Khichdi | 6 | 85.7% | 100.0% | 0 | 1 |
| Paneer or Chhana Curry | 6 | 100.0% | 100.0% | 0 | 0 |
| Pulao | 6 | 100.0% | 100.0% | 0 | 0 |
| Seasonal Fruit (Banana, etc.) | 1 | 100.0% | 100.0% | 0 | 0 |
| Mashed Potato | 0 | 0.0% | n/a | 0 | 1 |
| Potato Curry | 0 | 0.0% | n/a | 0 | 1 |
| Roti | 0 | 0.0% | n/a | 0 | 1 |
| Sprouted Chickpeas | 0 | 0.0% | n/a | 0 | 1 |

## Count errors

| Count | Exact | Too few | Too many | Mean absolute error |
|---|---|---|---|---|
| Agreed dishes on the plate | 45/48 | 2 | 1 | 0.06 |
| All foods, including out-of-scope ones | 46/48 | 1 | 1 | 0.04 |

- Expected counts come from the agreed mapping. ImageList's own `expected_known_count` predates it.
- Repeat boxes for a dish already reported on the same plate: 2.

## Typical confusions

Plates where exactly one food was missed and one was wrongly reported:

| Dish on the plate | Reported instead | Plates |
|---|---|---|
| Mixed Seasonal Vegetable Curry | Potato Curry | 1 |
| Sweets or Payesh | Papad | 1 |
| Chana Sprouts | Sprouted Chickpeas | 1 |

## Plates with errors

| Plate | Missed | Wrongly reported |
|---|---|---|
| B03 | Dal (Lentils), Steamed Rice | Khichdi |
| B05 | Mixed Seasonal Vegetable Curry | Potato Curry |
| B16 | Sweets or Payesh | Papad |
| B21 | - | Dal (Lentils) |
| B32 | Mixed Seasonal Vegetable Curry, Papad | Mashed Potato, Roti |
| B48 | - | Sprouted Chickpeas |

## Labels outside the app's menu

| Model label | Scored as | Times |
|---|---|---|
| Biscuits | Biscuits | 1 |
| Fried Brinjal | Beguni / Pakora | 1 |
| Gulab Jamun | Sweets or Payesh | 4 |
| Luchi | Luchi | 2 |
| Roti | Roti | 1 |
| Sprouted Chickpeas | Sprouted Chickpeas | 1 |
| Suji Halwa | Suji Halwa | 1 |

## Out-of-scope foods

| Plate | Food | Named correctly | Wrongly reported on this plate |
|---|---|---|---|
| B43 | Luchi | yes | - |
| B45 | Biscuits | yes | - |
| B46 | Suji Halwa | yes | - |
| B47 | Beguni / Pakora | yes | - |
| B48 | Chana Sprouts | no | Sprouted Chickpeas |

## Agreed dishes with no test plate

Egg (Whole), Rajma Curry, Potato Curry, Potato-Peas Curry, Leafy Greens (Saag), Mashed Potato, Chutney
