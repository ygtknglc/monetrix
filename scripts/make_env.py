"""Create a .env with fresh random secrets: python3 scripts/make_env.py [target]

Standard library only, so it runs before anything is installed. An existing file is never replaced
and no secret is printed.
"""

import base64
import os
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(template: str) -> str:
    # Each placeholder password also appears inside the database URLs, so replace every occurrence.
    for placeholder in set(re.findall(r"change-me-[a-z]+", template)):
        template = re.sub(rf"{placeholder}\b", secrets.token_hex(24), template)
    generated = {
        "JWT_SECRET": secrets.token_urlsafe(48),
        "FIELD_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode(),  # a Fernet key
    }
    for name, value in generated.items():
        template = re.sub(rf"(?m)^{name}=$", f"{name}={value}", template)
    return template


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".env"
    content = render((ROOT / ".env.example").read_text(encoding="utf-8"))
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        sys.exit(f"{target} already exists; it was left unchanged.")
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(content)
    print(f"Wrote {target} with new random secrets.")


if __name__ == "__main__":
    main()
