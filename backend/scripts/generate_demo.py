"""Write a fully synthetic bank statement: python3 scripts/generate_demo.py [seed] [--anomalies] > demo.csv"""

import random
import sys
from datetime import date

MONTHS = [(2025, 12)] + [(2026, m) for m in range(1, 12)]


def _amount(value: float) -> str:
    return f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def generate(seed: int = 1, anomalies: bool = False) -> str:
    rng = random.Random(seed)
    rows: list[tuple[date, str, float, str]] = []
    for year, month in MONTHS:
        def add(day: int, description: str, amount: float, counterparty: str) -> None:
            rows.append((date(year, month, day), description, round(amount, 2), counterparty))

        add(1, "Dükkan kira ödemesi", -28000, "Örnek Gayrimenkul")
        add(5, "Maaş ödemesi", -rng.uniform(60000, 64000), "Personel Hesabı")
        add(12, "Elektrik faturası", -rng.uniform(2500, 6000), "Örnek Elektrik")
        add(15, "Muhasebe programı aboneliği", -750, "Örnek Yazılım")
        add(26, "SGK prim ödemesi", -rng.uniform(14000, 16000), "SGK")
        add(28, "Hesap işletim ücreti", -120, "")
        for _ in range(rng.randint(10, 14)):
            add(rng.randint(1, 28), "POS satış tahsilatı", rng.uniform(9000, 22000), "Banka POS")
        for _ in range(rng.randint(3, 5)):
            add(rng.randint(1, 28), "Mal alımı havalesi", -rng.uniform(9000, 24000), "Deneme Toptan Gıda")
        for _ in range(rng.randint(2, 6)):
            add(rng.randint(1, 28), "Akaryakıt", -rng.uniform(800, 2200), "Örnek Petrol")
    if anomalies:  # added after all random draws, so the other rows stay the same
        year, month = MONTHS[-1]
        for day in (17, 18):
            rows.append((date(year, month, day), "Mal alımı havalesi", -17850.0, "Deneme Toptan Gıda"))
        rows.append((date(year, month, 22), "Elektrik faturası", -28400.0, "Örnek Elektrik"))
    lines = ["Tarih;Açıklama;Tutar;Karşı Taraf"]
    lines += [f"{d:%d.%m.%Y};{text};{_amount(value)};{who}" for d, text, value, who in sorted(rows)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    arguments = [a for a in sys.argv[1:] if a != "--anomalies"]
    sys.stdout.write(generate(int(arguments[0]) if arguments else 1, anomalies="--anomalies" in sys.argv))
