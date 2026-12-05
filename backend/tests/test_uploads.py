import pytest
from helpers import MAPPING, add_viewer, new_account, statement, upload
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import set_context

A = ("01.01.2026", "Kira ödemesi", "-1.000,00", "ACME LTD")
B = ("02.01.2026", "Satış", "500,00", "Acme  Ltd")


def scalar(app_engine, headers, sql):
    with Session(app_engine) as s, s.begin():
        set_context(s, org_id=headers["X-Org-Id"])
        return s.execute(text(sql)).scalar_one()


@pytest.fixture
def account(client, owner):
    return new_account(client, owner)


def counts(response):
    body = response.json()
    return body["imported"], body["skipped"], body["failed"]


def test_import_reports_counts(client, owner, account):
    response = upload(client, owner, account, statement(A, B))
    assert response.status_code == 201
    assert counts(response) == (2, 0, 0)


def test_reupload_skips_all(client, owner, account):
    upload(client, owner, account, statement(A, B))
    assert counts(upload(client, owner, account, statement(A, B))) == (0, 2, 0)


def test_identical_rows_in_one_file_kept(client, owner, account):
    assert counts(upload(client, owner, account, statement(A, A))) == (2, 0, 0)
    assert counts(upload(client, owner, account, statement(A, A))) == (0, 2, 0)


def test_overlapping_statement_imports_only_new(client, owner, account):
    upload(client, owner, account, statement(A))
    assert counts(upload(client, owner, account, statement(A, B))) == (1, 1, 0)


def test_bad_rows_reported_good_rows_imported(client, owner, account):
    response = upload(client, owner, account, statement(A, ("xx", "y", "1,00", "")))
    assert counts(response) == (1, 0, 1)
    assert response.json()["errors"] == [{"line": 3, "reason": "Tarih okunamadı"}]


def test_oversize_413(client, owner, account):
    assert upload(client, owner, account, b"a" * (5 * 1024 * 1024 + 1)).status_code == 413


@pytest.mark.parametrize("data,mapping", [
    (b"\x00", MAPPING), (statement(A), {**MAPPING, "amount": "Yok"}), (statement(A), {"header_row": 1}),
])
def test_unreadable_or_bad_mapping_422(client, owner, account, data, mapping):
    assert upload(client, owner, account, data, mapping=mapping).status_code == 422


def test_viewer_cannot_upload_403(client, owner, account):
    viewer = add_viewer(client, owner)
    assert upload(client, viewer, account, statement(A)).status_code == 403


def test_other_orgs_account_404(client, owner, other, account, app_engine):
    assert upload(client, other, account, statement(A)).status_code == 404
    assert scalar(app_engine, owner, "select count(*) from transactions") == 0


def test_counterparty_reused_across_spellings(client, owner, account, app_engine):
    upload(client, owner, account, statement(A, B))
    upload(client, owner, account, statement(("03.01.2026", "z", "1,00", "acme ltd")))
    assert scalar(app_engine, owner, "select count(*) from counterparties") == 1


def test_preview(client, owner):
    data = b"Banka\n" + statement(*[A] * 12)
    response = client.post("/uploads/preview", headers=owner, files={"file": ("s.csv", data)}, data={"header_row": 2})
    assert response.json()["columns"] == ["Tarih", "Açıklama", "Tutar", "Karşı Taraf"]
    assert len(response.json()["rows"]) == 10


def test_patch_opening_balance(client, owner, other, account):
    response = client.patch(f"/accounts/{account}", headers=owner, json={"opening_balance": "250.00"})
    assert response.json()["opening_balance"] == "250.00"
    assert client.patch(f"/accounts/{account}", headers=other, json={"name": "x"}).status_code == 404
    assert client.patch(f"/accounts/{account}", headers=add_viewer(client, owner), json={"name": "x"}).status_code == 403
    assert client.patch(f"/accounts/{account}", headers=owner, json={"opening_balance": None}).status_code == 422
