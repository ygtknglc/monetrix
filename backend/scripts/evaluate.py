"""Measure how often the model's first SQL gives the same result as a reference query.

Run from backend/ against synthetic demo data: python -m scripts.evaluate --email you@example.com
This calls the real model API and is billed to your key.
"""

import argparse
import json
import sys
import uuid
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.ask.guard import Rejected, check
from app.ask.llm import Analyst, get_analyst
from app.ask.runner import QueryFailed, run_query
from app.categorize.llm import LLMError
from app.categorize.masking import mask, pseudonyms
from app.db import session_scope, set_context
from app.deps import open_org
from app.models import Category, Membership, User

CASES = Path(__file__).resolve().parents[1] / "evals" / "questions.json"


def load_cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))


def same(got: list[list], expected: list[list]) -> bool:
    """Same rows in any order; column names do not matter and numbers are compared to two decimals."""
    return _rows(got) == _rows(expected)


def _rows(rows: list[list]) -> Counter:
    def value(item):
        if isinstance(item, (int, float, Decimal)) and not isinstance(item, bool):
            return f"{Decimal(str(item)):.2f}"
        return None if item is None else str(item)

    return Counter(tuple(value(item) for item in row) for row in rows)


def score(user_id: uuid.UUID, org_id: uuid.UUID, analyst: Analyst, cases: list[dict]) -> tuple[int, list[dict]]:
    with open_org(user_id, org_id) as context:
        names = pseudonyms(context.session, org_id)
        categories = list(context.session.scalars(
            select(Category.name).where(Category.org_id == org_id).order_by(Category.name)
        ))
    real = {pseudonym: name for name, pseudonym in names.items()}
    results = []
    for case in cases:
        detail = ""
        try:
            expected = run_query(user_id, org_id, check(case["sql"])).rows
            written = analyst.write_sql(mask(case["question"], names), categories, date.today(), None)
            if written is None:
                detail = "model said it cannot answer"
            elif not same(run_query(user_id, org_id, check(written, literals=real)).rows, expected):
                detail = f"different result: {written}"
        except Rejected as error:
            detail = f"rejected: {error.reason}"
        except (QueryFailed, LLMError) as error:
            detail = f"failed: {error}"
        results.append({"question": case["question"], "passed": not detail, "detail": detail})
    return sum(r["passed"] for r in results), results


def _find_owner(email: str) -> tuple[uuid.UUID, uuid.UUID]:
    with session_scope() as session:
        user = session.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if user is None:
            sys.exit("No user with that e-mail")
        set_context(session, user_id=user.id)
        org_id = session.scalar(select(Membership.org_id).where(Membership.user_id == user.id).limit(1))
        return user.id, org_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="account holding the synthetic demo data")
    arguments = parser.parse_args()
    analyst = get_analyst()
    if analyst is None:
        sys.exit("Set ANTHROPIC_API_KEY in .env first")
    cases = load_cases()
    passed, results = score(*_find_owner(arguments.email), analyst, cases)
    for result in results:
        print("PASS" if result["passed"] else "FAIL", result["question"], result["detail"])
    print(f"{passed}/{len(cases)} passed")


if __name__ == "__main__":
    main()
