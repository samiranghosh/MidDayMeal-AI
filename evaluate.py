"""Measure dish recognition (models.detect_food) on synthetic plates B01-B48.

    python evaluate.py --data samples      # calls Gemini, then writes the report
    python evaluate.py --rescore           # rebuilds the report from saved predictions, no key

--data is a folder holding ImageList.xlsx and the plate images (directly or in images/).
GEMINI_API_KEY is read from the environment or .env. An interrupted run resumes: plates
already saved are not sent again unless --fresh is given.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import models
from dish_mapping import AGREED, OUT_OF_SCOPE, expected_dishes, map_label
from prompts import build_prompt
from utils import load_image

DEFAULT_OUT = Path(__file__).parent / "results" / "baseline"
PLATES = [f"B{n:02d}" for n in range(1, 49)]


# ---------------------------------------------------------------- inputs

def load_truth(data: Path) -> dict[str, dict[str, Any]]:
    """Read B01-B48 from ImageList.xlsx and check each image against its listed SHA-256."""
    from openpyxl import load_workbook

    rows = load_workbook(data / "ImageList.xlsx", read_only=True, data_only=True).active.iter_rows(values_only=True)
    header = next(rows)
    truth: dict[str, dict[str, Any]] = {}
    for values in rows:
        row = dict(zip(header, values))
        if row["bench_id"] not in PLATES:
            continue
        name = Path(row["file_name"]).name
        path = next((p for p in (data / name, data / "images" / name) if p.exists()), None)
        if path is None:
            sys.exit(f"Missing image: {name} in {data}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            sys.exit(f"{name} does not match the SHA-256 in ImageList.xlsx")
        truth[row["bench_id"]] = {
            "path": path,
            "dishes_on_plate": row["dishes_on_plate"],
        }
    missing = set(PLATES) - truth.keys()
    if missing:
        sys.exit(f"ImageList.xlsx has no row for: {sorted(missing)}")
    return truth


# ---------------------------------------------------------------- model calls

class _RecordingClient:
    """Pass-through Gemini client that remembers which model answered last."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self.models = self
        self.last_model: str | None = None

    def generate_content(self, *, model: str, **kwargs: Any) -> Any:
        self.last_model = model
        return self._client.models.generate_content(model=model, **kwargs)


def make_client() -> _RecordingClient:
    models.load_dotenv()
    key = models._get_secret("GEMINI_API_KEY")
    if not key:
        sys.exit("GEMINI_API_KEY is not set. Add it to the environment or .env (never commit it).")
    options = models.types.HttpOptions(
        timeout=models.REQUEST_TIMEOUT_MS, retry_options=models.types.HttpRetryOptions(attempts=1)
    )
    return _RecordingClient(models.genai.Client(api_key=key, http_options=options))


def predict(truth: dict[str, dict[str, Any]], saved: dict[str, Any], out: Path, tries: int) -> None:
    """Fill saved['plates'] by calling the app's own detect_food; saves after every plate."""
    client = make_client()
    for plate, row in truth.items():
        if plate in saved["plates"]:
            continue
        image = load_image(row["path"].read_bytes())
        for attempt in range(1, tries + 1):
            try:
                detections = models.detect_food(image, client=client)
                break
            except models.DetectionError as exc:
                if "API_KEY" in str(exc) or "rejected the model" in str(exc) or attempt == tries:
                    sys.exit(f"{plate} failed after {attempt} tries: {exc} Run the same command again to resume.")
                time.sleep(min(60, 5 * 2**attempt))
        saved["plates"][plate] = {
            "dishes_on_plate": row["dishes_on_plate"],
            "model": client.last_model,
            "detections": detections,
        }
        out.mkdir(parents=True, exist_ok=True)
        (out / "predictions.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- scoring

def ratio(top: int, bottom: int) -> float | None:
    return top / bottom if bottom else None


def score(plates: dict[str, Any]) -> dict[str, Any]:
    """Compare distinct dishes per plate. Boxes are not scored: ImageList has no reference boxes.

    Precision and recall cover the 21 agreed dishes. An out-of-scope food (e.g. luchi) is listed
    apart: naming it correctly is neither a hit nor an error, any other wrong name is an error.
    """
    tp, fp, fn = Counter(), Counter(), Counter()
    pairs: Counter = Counter()
    free_text: dict[str, Counter] = defaultdict(Counter)
    rows, unfamiliar = [], []
    for plate, data in sorted(plates.items()):
        on_plate = set(expected_dishes(data["dishes_on_plate"]))
        off_list = on_plate & OUT_OF_SCOPE
        expected = on_plate - off_list
        labels = [d["label"].strip() for d in data["detections"]]
        for label in labels:
            if label not in AGREED:
                free_text[label][map_label(label)] += 1
        names = {map_label(label) for label in labels}
        predicted = names - off_list
        missed, extra = sorted(expected - predicted), sorted(predicted - expected)
        tp.update(expected & predicted)
        fn.update(missed)
        fp.update(extra)
        # With no reference boxes, a swap is only certain when one dish is missed and one is extra.
        unseen = missed + sorted(off_list - names)
        if len(unseen) == 1 and len(extra) == 1:
            pairs[(unseen[0], extra[0])] += 1
        unfamiliar += [[plate, food, "yes" if food in names else "no", ", ".join(extra) or "-"] for food in sorted(off_list)]
        rows.append({
            "plate": plate, "missed": missed, "extra": extra,
            "all_error": len(names) - len(on_plate),
            "agreed_error": len(names & set(AGREED)) - len(expected),
            "repeat_boxes": len(labels) - len(names),
        })
    dishes = [{
        "dish": name, "plates": tp[name] + fn[name], "fp": fp[name], "fn": fn[name],
        "precision": ratio(tp[name], tp[name] + fp[name]), "recall": ratio(tp[name], tp[name] + fn[name]),
    } for name in sorted(set(tp) | set(fp) | set(fn), key=lambda n: (-(tp[n] + fn[n]), n))]
    total_tp, total_fp, total_fn = sum(tp.values()), sum(fp.values()), sum(fn.values())
    return {
        "rows": rows, "dishes": dishes, "pairs": pairs, "free_text": free_text, "unfamiliar": unfamiliar,
        "precision": ratio(total_tp, total_tp + total_fp), "recall": ratio(total_tp, total_tp + total_fn),
        "tp": total_tp, "fp": total_fp, "fn": total_fn,
        "exact": sum(not r["missed"] and not r["extra"] for r in rows),
        "untested": [name for name in AGREED if not tp[name] + fn[name]],
    }


# ---------------------------------------------------------------- report

def pct(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.1f}%"


def table(header: list[str], rows: list[list[Any]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(c) for c in row) + " |" for row in rows] + [""]


def count_row(name: str, errors: list[int]) -> list[Any]:
    return [name, f"{sum(e == 0 for e in errors)}/{len(errors)}", sum(e < 0 for e in errors),
            sum(e > 0 for e in errors), f"{sum(map(abs, errors)) / len(errors):.2f}"]


def render(saved: dict[str, Any], result: dict[str, Any]) -> str:
    rows, n = result["rows"], len(result["rows"])
    answered = Counter(p["model"] for p in saved["plates"].values())
    lines = [
        "# Dish recognition baseline", "",
        "> **These plates are synthetic (AI-generated).** The results do not show how well the app "
        "works on real school photos.",
        "> ImageList names the generator as \"nanobanana\", Google's own image model, so a Gemini model may find "
        "these images easier than photos.", "",
        f"- Plates: {n} of {len(PLATES)}" + ("" if n == len(PLATES) else " (**incomplete run**)"),
        f"- Model: {', '.join(f'{m} ({c} plates)' for m, c in answered.items())}",
        f"- Started: {saved['started']}; prompt SHA-256 `{saved['prompt_sha256'][:12]}`",
        "- One answer per plate. The model is not deterministic, so a new run can differ.",
        "- Dish names follow the agreed 21-dish list; see `dish_mapping.py`.", "",
        "## Overall", "",
        *table(["Measure", "Result"], [
            ["Precision (dishes reported that are on the plate)", f"{pct(result['precision'])} ({result['tp']}/{result['tp'] + result['fp']})"],
            ["Recall (dishes on the plate that were reported)", f"{pct(result['recall'])} ({result['tp']}/{result['tp'] + result['fn']})"],
            ["Plates with every agreed dish right and nothing extra", f"{result['exact']}/{n}"],
        ]),
        "## Per dish", "",
        *table(["Dish", "Plates with it", "Precision", "Recall", "Missed", "Wrongly reported"],
               [[d["dish"], d["plates"], pct(d["precision"]), pct(d["recall"]), d["fn"], d["fp"]] for d in result["dishes"]]),
        "## Count errors", "",
        *table(["Count", "Exact", "Too few", "Too many", "Mean absolute error"], [
            count_row("Agreed dishes on the plate", [r["agreed_error"] for r in rows]),
            count_row("All foods, including out-of-scope ones", [r["all_error"] for r in rows]),
        ]),
        "- Expected counts come from the agreed mapping. ImageList's own `expected_known_count` predates it.",
        f"- Repeat boxes for a dish already reported on the same plate: {sum(r['repeat_boxes'] for r in rows)}.", "",
        "## Typical confusions", "",
        "Plates where exactly one food was missed and one was wrongly reported:", "",
        *table(["Dish on the plate", "Reported instead", "Plates"], [[a, b, c] for (a, b), c in result["pairs"].most_common()]),
        "## Plates with errors", "",
        *table(["Plate", "Missed", "Wrongly reported"],
               [[r["plate"], ", ".join(r["missed"]) or "-", ", ".join(r["extra"]) or "-"] for r in rows if r["missed"] or r["extra"]]),
        "## Labels outside the app's menu", "",
        *table(["Model label", "Scored as", "Times"],
               [[label, name, c] for label, names in sorted(result["free_text"].items()) for name, c in names.items()]),
        "## Out-of-scope foods", "",
        *table(["Plate", "Food", "Named correctly", "Wrongly reported on this plate"], result["unfamiliar"]),
        "## Agreed dishes with no test plate", "",
        ", ".join(result["untested"]) or "None.", "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=Path("samples"), help="folder with ImageList.xlsx and the images")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="folder for predictions.json and report.md")
    parser.add_argument("--model", default=models.MODEL_NAME, choices=[m for m, _ in models.GEMINI_MODELS],
                        help="the one Gemini model to measure; the app's fallbacks are off so results are not mixed")
    parser.add_argument("--rescore", action="store_true", help="only rebuild the report from saved predictions")
    parser.add_argument("--fresh", action="store_true", help="discard saved predictions and call the model again")
    parser.add_argument("--tries", type=int, default=5, help="tries per plate on temporary API errors")
    args = parser.parse_args()

    path = args.out / "predictions.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() and not args.fresh else None
    if args.rescore:
        if saved is None:
            sys.exit(f"No saved predictions at {path}")
    else:
        prompt_hash = hashlib.sha256(build_prompt().encode()).hexdigest()
        if saved and (saved["model"], saved["prompt_sha256"]) != (args.model, prompt_hash):
            sys.exit("Saved predictions used another model or prompt. Use --fresh, or --out for a new folder.")
        saved = saved or {"model": args.model, "prompt_sha256": prompt_hash,
                          "started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "plates": {}}
        models.GEMINI_MODELS = tuple(m for m in models.GEMINI_MODELS if m[0] == args.model)
        predict(load_truth(args.data), saved, args.out, args.tries)

    report = render(saved, score(saved["plates"]))
    (args.out / "report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
