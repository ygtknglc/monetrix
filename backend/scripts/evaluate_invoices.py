"""Measure how many invoice fields the model reads correctly from five synthetic invoices.

Run from backend/: python -m scripts.evaluate_invoices
This calls the real model API and is billed to your key. The texts are given to the model directly, masked as in the
app, so PDF text extraction is not measured.
"""

import json
import sys
from pathlib import Path

from app.ask.llm import Analyst, get_analyst
from app.categorize.llm import LLMError
from app.categorize.masking import mask
from app.categorize.rules import normalize

CASES = Path(__file__).resolve().parents[1] / "evals" / "invoices.json"
FIELDS = ["vendor", "amount", "issued_on", "due_on"]


def load_cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))


def wrong_fields(got: dict | None, expected: dict) -> list[str]:
    """A vendor counts if it contains the expected name; everything else must be equal."""
    if got is None:
        return list(FIELDS)
    return [
        name for name in FIELDS
        if (normalize(expected[name]) not in normalize(got[name] or "") if name == "vendor"
            else got[name] != expected[name])
    ]


def score(analyst: Analyst, cases: list[dict]) -> tuple[int, list[dict]]:
    """The number of correct fields, and for every case what was wrong."""
    results = []
    for case in cases:
        got, error = None, ""
        try:
            got = analyst.read_invoice(mask(case["text"], {}))
        except LLMError as failure:
            error = str(failure)
        wrong = wrong_fields(got, case["expected"])
        results.append({"name": case["name"], "wrong": wrong, "got": got, "error": error})
    return sum(len(FIELDS) - len(r["wrong"]) for r in results), results


def main() -> None:
    analyst = get_analyst()
    if analyst is None:
        sys.exit("Set ANTHROPIC_API_KEY in .env first")
    cases = load_cases()
    correct, results = score(analyst, cases)
    for result in results:
        detail = result["error"] or ", ".join(f"{name}={(result['got'] or {}).get(name)!r}" for name in result["wrong"])
        print("PASS" if not result["wrong"] else "FAIL", result["name"], detail)
    print(f"{correct}/{len(cases) * len(FIELDS)} fields correct")


if __name__ == "__main__":
    main()
