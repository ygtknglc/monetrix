import json
from decimal import Decimal

import pytest

from app.categorize.llm import LLMError
from app.deps import Identity
from helpers import new_account, upload
from scripts.evaluate import CASES, load_cases, same, score
from scripts.generate_demo import generate


@pytest.fixture
def demo(client, owner):
    from app.security import decode_token

    account = new_account(client, owner, opening="150000")
    assert upload(client, owner, account, generate(seed=1).encode()).status_code == 201
    return Identity(decode_token(owner["Authorization"].split()[1]), owner["X-Org-Id"])


class Fake:
    def __init__(self, answers):
        self.answers = answers

    def write_sql(self, question, categories, today, failed):
        answer = self.answers(question)
        if isinstance(answer, Exception):
            raise answer
        return answer


def pseudonymized(cases, demo):
    """What a perfect model would write: it only ever sees pseudonyms."""
    from app.categorize.masking import mask, pseudonyms
    from app.deps import open_org

    with open_org(demo.user_id, demo.org_id) as context:
        names = pseudonyms(context.session, demo.org_id)
    table = {}
    for case in cases:
        sql = case["sql"]
        for name, pseudonym in names.items():
            sql = sql.replace(f"= '{name.replace(chr(39), chr(39) * 2)}'", f"= '{pseudonym}'")
        table[mask(case["question"], names)] = sql
    return table


def test_set_is_large_enough():
    assert CASES.name == "questions.json" and len(load_cases()) >= 15


def test_perfect_model_scores_full_marks(demo):
    cases = load_cases()
    passed, results = score(demo.user_id, demo.org_id, Fake(pseudonymized(cases, demo).__getitem__), cases)
    assert passed == len(cases), [r for r in results if not r["passed"]]


@pytest.mark.parametrize("answer", ["select 123456", "select * from users", "select 1/0", None, LLMError("x")])
def test_wrong_answers_score_nothing(demo, answer):
    passed, results = score(demo.user_id, demo.org_id, Fake(lambda _: answer), load_cases())
    assert passed == 0 and all(r["detail"] for r in results)


def test_reference_answers_are_not_empty(demo):
    from app.ask.guard import check
    from app.ask.runner import run_query

    for case in load_cases():
        rows = run_query(demo.user_id, demo.org_id, check(case["sql"])).rows
        assert rows and all(value is not None for value in rows[0]), case["question"]


def test_comparison_ignores_order_and_small_decimals():
    assert same([[Decimal("1.004"), "a"], [2, "b"]], [[2, "b"], [1.0, "a"]])
    assert not same([[1]], [[1], [1]])
    assert not same([[Decimal("1.02")]], [[Decimal("1.00")]])
    assert not same([["1", 2]], [[2]])
