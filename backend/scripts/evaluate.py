"""Evaluate rule-based and Ollama classifiers against backend/tests/data/labelled.csv."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import requests

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services import nlp_service  # noqa: E402

DEFAULT_DATASET = BACKEND_DIR / "tests" / "data" / "labelled.csv"
REPORTS_DIR = BACKEND_DIR / "reports"


def load_dataset(path: Path = DEFAULT_DATASET) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as f:
        return [
            {
                "title": row["title"].strip(),
                "risk": row["risk"].strip().lower(),
                "category": row["category"].strip().lower(),
                "country": row["country"].strip(),
            }
            for row in csv.DictReader(f)
            if row.get("title", "").strip()
        ]


def compute_metrics(
    rows: list[dict[str, str]],
    preds: list[dict[str, str]],
) -> dict:
    total = len(rows)
    risk_ok = sum(r["risk"] == p["risk"] for r, p in zip(rows, preds))
    cat_ok = sum(r["category"] == p["category"] for r, p in zip(rows, preds))
    country_ok = sum(r["country"] == p["country"] for r, p in zip(rows, preds))
    joint_ok = sum(
        r["risk"] == p["risk"] and r["category"] == p["category"] and r["country"] == p["country"]
        for r, p in zip(rows, preds)
    )

    def _per_class(field: str, labels: tuple[str, ...]) -> tuple[dict, dict]:
        matrix: dict[str, Counter] = {lbl: Counter() for lbl in labels}
        for r, p in zip(rows, preds):
            matrix.setdefault(r[field], Counter())[p[field]] += 1

        stats = {}
        for lbl in labels:
            tp = matrix[lbl][lbl]
            fp = sum(matrix[other][lbl] for other in labels if other != lbl)
            fn = sum(matrix[lbl][other] for other in labels if other != lbl)
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
            stats[lbl] = {"precision": prec, "recall": rec, "f1": f1, "support": tp + fn}
        return stats, {lbl: dict(matrix[lbl]) for lbl in labels}

    risk_stats, risk_cm = _per_class("risk", nlp_service.RISKS)
    cat_stats, cat_cm = _per_class("category", nlp_service.CATEGORIES)

    errors = [
        {"title": r["title"], "expected": r, "predicted": p}
        for r, p in zip(rows, preds)
        if r["risk"] != p["risk"] or r["category"] != p["category"] or r["country"] != p["country"]
    ]

    return {
        "total": total,
        "risk_acc": risk_ok / total if total else 0.0,
        "category_acc": cat_ok / total if total else 0.0,
        "country_acc": country_ok / total if total else 0.0,
        "joint_acc": joint_ok / total if total else 0.0,
        "risk_stats": risk_stats,
        "risk_cm": risk_cm,
        "cat_stats": cat_stats,
        "cat_cm": cat_cm,
        "errors": errors,
    }


def evaluate_rules(rows: list[dict[str, str]]) -> dict:
    preds = [nlp_service._fallback(r["title"]) for r in rows]
    return compute_metrics(rows, preds)


def _ollama_models_available(base_url: str) -> set[str] | None:
    try:
        res = requests.get(f"{base_url}/api/tags", timeout=2.0)
        if res.status_code != 200:
            return None
        return {m.get("name", "") for m in res.json().get("models", []) if m.get("name")}
    except requests.RequestException:
        return None


def evaluate_ollama_model(rows: list[dict[str, str]], model: str, base_url: str | None = None) -> dict | None:
    url = base_url or nlp_service.OLLAMA_BASE_URL
    orig_url = nlp_service.OLLAMA_BASE_URL
    orig_model = nlp_service.OLLAMA_MODEL
    orig_down = nlp_service._ollama_down_until
    try:
        nlp_service.OLLAMA_BASE_URL = url
        nlp_service.OLLAMA_MODEL = model
        nlp_service._ollama_down_until = 0.0
        preds = []
        for r in rows:
            res = nlp_service._classify_with_ollama(r["title"])
            if res is None:
                return None
            preds.append(res)
        return compute_metrics(rows, preds)
    finally:
        nlp_service.OLLAMA_BASE_URL = orig_url
        nlp_service.OLLAMA_MODEL = orig_model
        nlp_service._ollama_down_until = orig_down


def _format_cm(labels: tuple[str, ...], cm: dict[str, dict[str, int]]) -> list[str]:
    header = "| actual \\\\ pred | " + " | ".join(labels) + " |"
    sep = "|---|" + "|".join("---:" for _ in labels) + "|"
    lines = [header, sep]
    for actual in labels:
        row_counts = cm.get(actual, {})
        lines.append(f"| **{actual}** | " + " | ".join(str(row_counts.get(p, 0)) for p in labels) + " |")
    return lines


def render_markdown_report(
    dataset_path: Path,
    total: int,
    results: list[tuple[str, dict | str]],
    chosen_default: str,
    justification: str,
) -> str:
    lines = [
        f"# Classifier Evaluation Report ({date.today().isoformat()})",
        "",
        f"- Dataset: `{dataset_path.name}` ({total} hand-labelled headlines)",
        f"- Chosen default classifier: `{chosen_default}`",
        f"- Justification: {justification}",
        "",
        "## Summary",
        "",
        "| Model | Risk Acc | Category Acc | Country Acc | Joint Exact Acc |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, metrics in results:
        if isinstance(metrics, str):
            lines.append(f"| `{name}` | {metrics} | - | - | - |")
        else:
            lines.append(
                f"| `{name}` | {metrics['risk_acc']:.1%} | {metrics['category_acc']:.1%} | "
                f"{metrics['country_acc']:.1%} | {metrics['joint_acc']:.1%} |"
            )

    for name, metrics in results:
        if isinstance(metrics, str):
            continue
        lines.extend(["", f"## Details: `{name}`", "", "### Per-class Risk Metrics", ""])
        lines.extend(["| Class | Precision | Recall | F1 | Support |", "|---|---:|---:|---:|---:|"])
        for lbl, st in metrics["risk_stats"].items():
            lines.append(
                f"| {lbl} | {st['precision']:.1%} | {st['recall']:.1%} | {st['f1']:.1%} | {st['support']} |"
            )
        lines.extend(["", "### Risk Confusion Matrix", ""])
        lines.extend(_format_cm(nlp_service.RISKS, metrics["risk_cm"]))

        lines.extend(["", "### Per-class Category Metrics", ""])
        lines.extend(["| Class | Precision | Recall | F1 | Support |", "|---|---:|---:|---:|---:|"])
        for lbl, st in metrics["cat_stats"].items():
            lines.append(
                f"| {lbl} | {st['precision']:.1%} | {st['recall']:.1%} | {st['f1']:.1%} | {st['support']} |"
            )
        lines.extend(["", "### Category Confusion Matrix", ""])
        lines.extend(_format_cm(nlp_service.CATEGORIES, metrics["cat_cm"]))

        if metrics["errors"]:
            lines.extend(["", f"### Sample Misclassifications ({len(metrics['errors'])} total)", ""])
            for err in metrics["errors"][:15]:
                e, p = err["expected"], err["predicted"]
                lines.append(
                    f"- `{err['title']}` — expected `({e['risk']}, {e['category']}, {e['country']})`, "
                    f"got `({p['risk']}, {p['category']}, {p['country']})`"
                )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate SupplyGuard headline classifiers.")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--models", nargs="*", default=["phi3:mini", "llama3.2:3b"])
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    rows = load_dataset(args.dataset)
    results: list[tuple[str, dict | str]] = [("rules", evaluate_rules(rows))]

    tags = _ollama_models_available(nlp_service.OLLAMA_BASE_URL)
    for model in args.models:
        if tags is None:
            results.append((f"ollama:{model}", f"unavailable (Ollama not running at {nlp_service.OLLAMA_BASE_URL})"))
        elif model not in tags and f"{model}:latest" not in tags:
            results.append((f"ollama:{model}", "unavailable (model not pulled locally)"))
        else:
            m = evaluate_ollama_model(rows, model=model)
            results.append((f"ollama:{model}", m if m is not None else "failed during evaluation"))

    rules_metrics = results[0][1]
    justification = (
        f"Rule-based classifier serves as the deterministic, zero-dependency default "
        f"(risk {rules_metrics['risk_acc']:.1%}, category {rules_metrics['category_acc']:.1%}, "
        f"country {rules_metrics['country_acc']:.1%}); `phi3:mini` remains the configured optional local LLM "
        f"(`OLLAMA_MODEL=phi3:mini`) when Ollama is running."
    )
    report_md = render_markdown_report(args.dataset, len(rows), results, "rules (with optional phi3:mini)", justification)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = args.output or (REPORTS_DIR / f"eval-{date.today().isoformat()}.md")
    out_path.write_text(report_md, encoding="utf-8")
    print(f"Wrote {out_path}")
    print(
        f"rules -> risk={rules_metrics['risk_acc']:.1%}, "
        f"category={rules_metrics['category_acc']:.1%}, "
        f"country={rules_metrics['country_acc']:.1%}, "
        f"joint={rules_metrics['joint_acc']:.1%}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
