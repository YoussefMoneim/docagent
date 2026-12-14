"""Paired diagnostic for label recovery, not an invoice accuracy benchmark."""

import csv
from pathlib import Path
from statistics import median
from time import perf_counter

from app.local_llm import predict_label
from app.recovery import predict


def score(rows, model):
    wrong = [row for row in rows if row[model] != row["expected"]]
    missed = sum(row[model] == "unknown" for row in wrong)
    return {
        "correct": len(rows) - len(wrong),
        "wrong_suggestions": len(wrong) - missed,
        "missed": missed,
    }


def main():
    folder = Path(__file__).parent
    with (folder / "labels.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for model, fn in [("knn", predict), ("qwen", predict_label)]:
        for row in rows:
            start = perf_counter()
            row[model] = fn(row["label"]) or "unknown"
            row[model + "_ms"] = round((perf_counter() - start) * 1000, 3)
        for lang in ("en", "ar", "all"):
            subset = [r for r in rows if lang == "all" or r["lang"] == lang]
            print(
                model,
                lang,
                len(subset),
                score(subset, model),
                "median ms",
                median(float(r[model + "_ms"]) for r in subset),
            )
    with (folder / "results.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


if __name__ == "__main__":
    main()
