_FOLD = str.maketrans("İIıŞşĞğÜüÖöÇçÂâÎîÛû", "iiissgguuooccaaiiuu")


def fold(s: str) -> str:
    """Case- and Turkish-diacritic-insensitive form with the same length as the input."""
    return "".join(c.lower()[0] for c in s.translate(_FOLD))


def normalize(s: str) -> str:
    return " ".join(fold(s).split())
