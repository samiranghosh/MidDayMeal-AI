"""Map ImageList.xlsx dish names and model labels onto the agreed dish list.

The list (the app's 19 labels plus Fish Curry and Chicken Curry) and the ImageList mapping
were agreed by SamG on 2026-12-28: https://claude.ai/artifact/8L41fnNFBNJGFNZryRs3MP
Salad and Ice Cream were added on 2026-12-29 after a real plate had both.

ALIASES is not part of that agreement. It decides which free-text names from the model count
as an agreed dish. After changing it, run `python evaluate.py --rescore` (no API calls).
"""

from __future__ import annotations

import re

from prompts import ADDED_DISHES, MENU

AGREED: tuple[str, ...] = tuple(dict.fromkeys([*(item["en"] for item in MENU), "Fish Curry", "Chicken Curry", *ADDED_DISHES]))

# Code in ImageList.xlsx -> agreed name.
CODES: dict[str, str] = {
    "01": "Steamed Rice",
    "02": "Dal (Lentils)",
    "03": "Mixed Seasonal Vegetable Curry",
    "04": "Egg Curry",  # every egg on the test plates sits in gravy
    "05": "Chickpea Curry",
    "06": "Chicken Curry",
    "07": "Fish Curry",
    "08": "Sweets or Payesh",
    "09": "Papad",
    "10": "Sweets or Payesh",
    "11": "Paneer or Chhana Curry",
    "12": "Khichdi",
    "13": "Pulao",
    "C1": "Soyabean Curry",
}

# "U0" foods on B43-B48: start of the ImageList name -> name used here.
UNFAMILIAR: dict[str, str] = {
    "Ripe banana": "Seasonal Fruit (Banana, etc.)",
    "Luchi": "Luchi",
    "Cream biscuits": "Biscuits",
    "Suji halwa": "Suji Halwa",
    "Fried beguni": "Beguni / Pakora",
    "Boiled chana": "Chana Sprouts",
}
OUT_OF_SCOPE: frozenset[str] = frozenset(UNFAMILIAR.values()) - set(AGREED)

# Free-text model names (whole name, any case) -> name used here; first match wins.
ALIASES: tuple[tuple[str, str], ...] = (
    (r"(plain |white |boiled )?rice", "Steamed Rice"),
    (r"dal|daal|lentils?", "Dal (Lentils)"),
    (r"mixed veg.*|labra|chorchori|ghonto|(pumpkin|vegetable) (curry|mash)", "Mixed Seasonal Vegetable Curry"),
    (r"ghugni|(chana|chole|chickpea|yellow pea)( masala| curry)?", "Chickpea Curry"),
    (r".*\bchicken\b.*", "Chicken Curry"),
    (r".*\bfish\b.*", "Fish Curry"),
    (r"payesh|kheer|rice pudding|ras[ao]?gull?a|rosogolla|sandesh|laddu|ladoo|pantua|gulab jamun|mishti",
     "Sweets or Payesh"),
    (r"papadu?m", "Papad"),
    (r".*\bpaneer\b.*", "Paneer or Chhana Curry"),
    (r"khichuri", "Khichdi"),
    (r"(?!.*fruit).*\bsalad", "Salad"),
    (r".*\bice cream\b.*", "Ice Cream"),
    (r"pol[ao]o|pulav|pilaf", "Pulao"),
    (r".*\bsoya?\b.*", "Soyabean Curry"),
    (r"bananas?", "Seasonal Fruit (Banana, etc.)"),
    (r"luchis?|puris?|pooris?", "Luchi"),
    (r".*\b(biscuits?|cookies?)\b.*", "Biscuits"),
    (r".*\bhalwa\b.*|sheera", "Suji Halwa"),
    (r"beguni|.*\b(brinjal|eggplant) (fry|fritters?)|fried (brinjal|eggplant)|pakoras?", "Beguni / Pakora"),
    (r".*\bsprouts?\b.*|(boiled|mixed) (chana|chickpeas?|peas|gram).*", "Chana Sprouts"),
)

_ITEM = re.compile(r"\((?P<code>\d{2}|C\d|U0)(?::\s*(?P<food>.+))?\)$")


def expected_dishes(text: str) -> list[str]:
    """Parse an ImageList 'dishes_on_plate' cell into agreed (or out-of-scope) names."""
    names: list[str] = []
    for part in text.split(" + "):
        match = _ITEM.search(part.strip())
        name = None
        if match and match["code"] == "U0":
            food = (match["food"] or "").lower()
            name = next((n for key, n in UNFAMILIAR.items() if food.startswith(key.lower())), None)
        elif match:
            name = CODES.get(match["code"])
        if name is None:
            raise ValueError(f"No mapping for dish: {part!r}")
        names.append(name)
    return names


def map_label(label: str) -> str:
    """Return the agreed or out-of-scope name for a model label, or the label itself if unmapped."""
    label = label.strip()
    if label in AGREED:
        return label
    return next((name for pattern, name in ALIASES if re.fullmatch(pattern, label, re.IGNORECASE)), label)
