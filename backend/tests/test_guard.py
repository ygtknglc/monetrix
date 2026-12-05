import time

import pytest
import sqlglot
from sqlglot import exp

from app.ask.guard import Rejected, check
from app.ask.runner import run_query
from attacks import BLOCKED_SQL
from test_data_rls import seed

ALLOWED_SQL = [
    "select date_trunc('month', booked_on) as ay, sum(amount) from transactions group by 1 order by 1",
    "select category, round(sum(-amount), 2) as toplam from reporting.transactions "
    "where amount < 0 and booked_on >= current_date - interval '90 days' group by category order by toplam desc limit 5",
    "with aylik as (select to_char(booked_on, 'YYYY-MM') as ay, sum(amount) net from transactions group by 1) "
    "select ay, net from aylik where net < 0",
    "with a as (select amount from transactions), b as (select sum(amount) s from a) select s from b",
    "select t.account, a.opening_balance + coalesce(sum(t.amount), 0) from transactions t "
    "join accounts a on a.name = t.account group by t.account, a.opening_balance",
    "select case when amount > 0 then 'gelir' else 'gider' end as tur, count(*), avg(abs(amount))::numeric(18, 2) "
    "from transactions group by 1 having count(*) > 0",
    "select extract(year from booked_on) as yil, min(amount), max(amount) from transactions group by 1",
    "select description from transactions where counterparty ilike '%acme%' or lower(description) like 'kira%'",
    "select description, amount from transactions where amount = (select min(amount) from transactions)",
    "select distinct trim(counterparty) from transactions where counterparty is not null "
    "and category in ('Kira', 'Maaş') and booked_on between '2026-01-01' and '2026-12-31' offset 1",
    "select sum(amount) filter (where amount > 0), nullif(count(*), 0), greatest(1, 2), "
    "substring(max(description) from 1 for 3), length(max(account)), upper('a') || 'b', now() from transactions",
    "select category, sum(amount), rank() over (order by sum(amount)) from transactions group by category",
    "select t.amount, reporting.accounts.name from transactions t join reporting.accounts on reporting.accounts.name = t.account",
    "select s.toplam from (select sum(amount) as toplam from transactions) s order by s.toplam",
    "with a as (select * from transactions) select a.amount, a.counterparty from a",
    "select s.amount, s.* from (select t.* from transactions t) s",
    "select a.name, (select sum(t.amount) from transactions t where t.account = a.name) from accounts a",
    "with a as (select account from transactions), b as (select a.account as h from a) select b.h from b",
    "select description || ' (' || account || ')' from transactions",
]


@pytest.mark.parametrize("sql", [sql for _, sql in BLOCKED_SQL], ids=[name for name, _ in BLOCKED_SQL])
def test_attack_is_rejected(sql):
    with pytest.raises(Rejected):
        check(sql)


@pytest.mark.parametrize("sql", ALLOWED_SQL)
def test_allowed_queries_pass(sql):
    assert check(sql).lower().startswith(("select", "with"))


@pytest.mark.parametrize("given, expected", [
    ("select 1", 200), ("select 1 limit 5", 5), ("select 1 limit 100000", 200),
    ("select 1 limit all", 200), ("select 1 limit 2 + 3", 200), ("select 1 fetch first 5000 rows only", 200),
])
def test_limit_is_added_and_capped(given, expected):
    limit = sqlglot.parse_one(check(given), read="postgres").args["limit"]
    assert int(limit.expression.this) == expected


def test_comments_are_removed():
    assert "secret" not in check("select 1 -- secret\n/* secret */")


def test_trailing_semicolon_is_accepted():
    assert check("select 1;") == "SELECT 1 LIMIT 200"


@pytest.mark.parametrize("name", ["O'Brien", "a\\'; drop table x; --", "%_\\", "x' or '1'='1"])
def test_literals_are_restored_safely(name):
    output = check("select 1 from transactions where counterparty = 'CP_1'", literals={"CP_1": name})
    statements = sqlglot.parse(output, read="postgres")
    assert len(statements) == 1
    assert [literal.this for literal in statements[0].find_all(exp.Literal) if literal.is_string] == [name]


def test_pseudonyms_do_not_overlap_and_identifiers_stay():
    output = check(
        "select account as \"CP_1\" from transactions where counterparty in ('CP_1', 'CP_12') "
        "or description ilike '%CP_1%' or description = 'CP_99'",
        literals={"CP_1": "Bir", "CP_12": "Oniki"},
    )
    assert '"CP_1"' in output
    assert "'Bir'" in output and "'Oniki'" in output and "'%Bir%'" in output and "'CP_99'" in output


def test_rejection_has_a_turkish_reason():
    with pytest.raises(Rejected) as error:
        check("select * from users")
    assert "users" in error.value.reason and "izin" in error.value.reason


@pytest.mark.parametrize("sql", ALLOWED_SQL)
def test_guarded_queries_run(app_engine, two_orgs, sql):
    a, _ = two_orgs
    seed(app_engine, a.org_id)
    run_query(a.user_id, a.org_id, check(sql))


def test_restored_literal_matches_in_database(app_engine, two_orgs):
    a, _ = two_orgs
    seed(app_engine, a.org_id)
    name = "x'\\_%"
    output = check("select 'CP_1' as ad from transactions", literals={"CP_1": name})
    assert run_query(a.user_id, a.org_id, output).rows == [[name]]


def test_nested_star_ctes_are_checked_quickly():
    """Each CTE stars two copies of the previous one: resolving columns naively doubles per level."""
    names = [f"c{n}" for n in range(40)]
    ctes = ["c0 as (select account from transactions)"] + [
        f"{name} as (select * from {previous} x join {previous} y on true)" for previous, name in zip(names, names[1:])]
    started = time.monotonic()
    check(f"with {', '.join(ctes)} select z.account from {names[-1]} z")
    assert time.monotonic() - started < 2
