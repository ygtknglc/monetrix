import re

from cryptography.fernet import Fernet

from app.config import get_settings

_TR_IBAN = re.compile(r"TR[0-9]{24}")


def _fernet() -> Fernet:
    return Fernet(get_settings().field_key)


def encrypt(s: str) -> str:
    return _fernet().encrypt(s.encode()).decode()


def decrypt(s: str) -> str:
    return _fernet().decrypt(s.encode()).decode()


def normalize_iban(s: str) -> str:
    iban = "".join(s.split()).upper()
    if not _TR_IBAN.fullmatch(iban):
        raise ValueError("IBAN must be TR followed by 24 digits")
    # ISO 13616: move the first four characters to the end, letters become numbers, mod 97 == 1.
    digits = "".join(str(int(char, 36)) for char in iban[4:] + iban[:4])
    if int(digits) % 97 != 1:
        raise ValueError("IBAN checksum is invalid")
    return iban


def mask_iban(s: str) -> str:
    return s[:4] + "*" * (len(s) - 8) + s[-4:]
