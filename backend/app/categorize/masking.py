"""Remove personal data from free text before it leaves the system.

Structured identifiers are matched by shape. Names can only be replaced when they are known
counterparties; unknown personal names in a description are not detected.
"""

import re

from app.categorize.rules import fold, normalize

_PATTERNS = [
    ("[EMAIL]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("[IBAN]", re.compile(r"TR(?:[\s.-]*[0-9]){24}", re.IGNORECASE)),
    ("[CARD]", re.compile(r"(?<![0-9])(?:[0-9]{4}[ -]?){3}[0-9]{1,7}(?![0-9])")),
    ("[PHONE]", re.compile(
        # with a country or trunk prefix: mobile or landline; without one: mobile only
        r"(?<![0-9])(?:(?:\+?90[\s.-]?\(?|\(?0)\)?[\s.-]?\(?[2-5][0-9]{2}|\(?5[0-9]{2})"
        r"\)?[\s.-]?[0-9]{3}[\s.-]?[0-9]{2}[\s.-]?[0-9]{2}(?![0-9])"
    )),
    ("[TCKN]", re.compile(r"(?<![0-9])[1-9][0-9]{10}(?![0-9])")),
    ("[NUMBER]", re.compile(r"[0-9]{7,}")),
]


def mask(text: str, counterparties: dict[str, str]) -> str:
    """`counterparties` maps a name to its pseudonym."""
    text = _replace_names(text, counterparties)
    for placeholder, pattern in _PATTERNS:
        text = pattern.sub(placeholder, text)
    return text


def _replace_names(text: str, counterparties: dict[str, str]) -> str:
    for name, pseudonym in sorted(counterparties.items(), key=lambda item: -len(item[0])):
        words = normalize(name).split()
        length = len(" ".join(words))
        if length < 3:
            continue
        pattern = r"\s+".join(map(re.escape, words))
        if length < 5:  # short names would otherwise match inside ordinary words
            pattern = rf"(?<!\w){pattern}(?!\w)"
        # fold() keeps the length, so match positions are valid in the original text.
        for match in reversed(list(re.finditer(pattern, fold(text)))):
            text = text[: match.start()] + pseudonym + text[match.end() :]
    return text
