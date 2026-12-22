import uuid
from datetime import date
from decimal import Decimal

from app.invoices.match import Invoice, Payment, match

TODAY = date(2026, 12, 20)


def invoice(vendor="Deneme Toptan", amount="8400.00", issued="2026-12-01", due="2026-12-15", **extra):
    return Invoice(uuid.uuid4(), vendor, Decimal(amount), date.fromisoformat(issued),
                   date.fromisoformat(due) if due else None, **extra)


def paid_out(description="DENEME TOPTAN FATURA", amount="-8400.00", on="2026-12-10", counterparty=None):
    return Payment(uuid.uuid4(), date.fromisoformat(on), Decimal(amount), description, counterparty)


def only(one, *payments, today=TODAY):
    return match([one], list(payments), today)[one.id]


def test_one_payment_with_the_amount_and_the_vendor_is_paid():
    payment = paid_out()
    result = only(invoice(), payment)
    assert (result.status, result.confirmed, result.candidates) == ("paid", False, [payment])


def test_turkish_letters_and_case_do_not_hide_the_vendor():
    payment = paid_out("EFT", counterparty="ŞAHİN KIRTASİYE")
    assert only(invoice("Sahin Kirtasiye Ltd."), payment).status == "paid"


def test_amount_without_the_vendor_is_only_possible():
    assert only(invoice(), paid_out("HAVALE 12345")).status == "possible"


def test_vendor_word_inside_another_word_does_not_count():
    assert only(invoice("Ada Gida"), paid_out("ADANA ODEMESI")).status == "possible"


def test_another_amount_or_money_in_is_no_candidate():
    result = only(invoice(), paid_out(amount="-8400.01"), paid_out(amount="8400.00"))
    assert (result.status, result.candidates) == ("overdue", [])


def test_date_window():
    assert only(invoice(), paid_out(on="2026-11-28")).status == "paid"
    assert only(invoice(), paid_out(on="2026-11-27")).candidates == []
    assert only(invoice(), paid_out(on="2027-02-13")).status == "paid"
    assert only(invoice(), paid_out(on="2027-02-14")).candidates == []
    assert only(invoice(due=None), paid_out(on="2027-03-01")).status == "paid"  # due 31 Dec
    assert only(invoice(due=None), paid_out(on="2027-03-02")).candidates == []


def test_open_until_the_due_date_has_passed():
    assert only(invoice(), today=date(2026, 12, 15)).status == "open"
    assert only(invoice(), today=date(2026, 12, 16)).status == "overdue"
    assert only(invoice(due=None), today=date(2026, 12, 31)).status == "open"


def test_two_payments_need_the_owner():
    assert only(invoice(), paid_out(), paid_out(on="2026-12-11")).status == "possible"


def test_the_same_payment_is_not_given_to_two_invoices():
    november, december = invoice(issued="2026-11-01", due="2026-11-15"), invoice()
    result = match([november, december], [paid_out(on="2026-12-02")], TODAY)
    assert [result[november.id].status, result[december.id].status] == ["possible", "possible"]


def test_a_confirmed_payment_is_not_offered_again():
    payment = paid_out()
    first, second = invoice(confirmed=payment.id), invoice()
    result = match([first, second], [payment], TODAY)
    assert (result[first.id].status, result[first.id].confirmed) == ("paid", True)
    assert result[second.id].candidates == []


def test_a_rejected_payment_is_not_offered():
    payment = paid_out()
    assert only(invoice(rejected=frozenset({payment.id})), payment).candidates == []
