import pytest

from app.categorize.masking import mask


@pytest.mark.parametrize("text,secret,placeholder", [
    ("EFT TR33 0006 1005 1978 6457 8413 26 kira", "6457", "[IBAN]"),
    ("EFT TR330006100519786457841326", "TR330006", "[IBAN]"),
    ("iban tr33-0006-1005-1978-6457-8413-26", "6457", "[IBAN]"),
    ("TC 10000000146 ödeme", "10000000146", "[TCKN]"),
    ("ara +90 532 123 45 67", "123 45", "[PHONE]"),
    ("tel:05321234567", "5321234567", "[PHONE]"),
    ("(0532) 123-45-67", "123-45", "[PHONE]"),
    ("REF05321234567X", "5321234567", "[PHONE]"),
    ("0532.123.45.67", "123.45", "[PHONE]"),
    ("sabit 0212 123 45 67", "123 45", "[PHONE]"),
    ("+90 (212) 123-4567", "123-4567", "[PHONE]"),
    ("TR33.0006.1005.1978.6457.8413.26", "6457", "[IBAN]"),
    ("kart 4111 1111 1111 1111", "1111 1111", "[CARD]"),
    ("ali.veli+x@example.com.tr yazdı", "ali.veli", "[EMAIL]"),
    ("fatura no 123456789", "123456789", "[NUMBER]"),
])
def test_masks(text, secret, placeholder):
    result = mask(text, {})
    assert secret not in result and placeholder in result, result


def test_dates_and_amounts_kept():
    assert mask("05.12.2026 tutar 1.234,56", {}) == "05.12.2026 tutar 1.234,56"


@pytest.mark.parametrize("text", ["ŞİŞLİ YAPI LTD ödemesi", "sisli  yapi ltd ödemesi", "XŞişli Yapı Ltd'ye ödemesi"])
def test_counterparty_pseudonym_case_insensitive(text):
    result = mask(text, {"Şişli Yapı Ltd": "CP_1"})
    assert "CP_1" in result and "yap" not in result.lower() and result.endswith("ödemesi")


def test_short_names_need_word_boundaries_and_longest_wins():
    names = {"Ali": "CP_1", "Ali Veli": "CP_2"}
    assert mask("kalite Ali Veli ve ali", names) == "kalite CP_2 ve CP_1"
