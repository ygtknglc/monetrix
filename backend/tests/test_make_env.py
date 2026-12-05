import stat
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from dotenv import dotenv_values

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "make_env.py"


def make(target):
    return subprocess.run([sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True)


def test_writes_a_usable_private_file(tmp_path):
    target = tmp_path / "env"
    result = make(target)
    assert result.returncode == 0, result.stderr
    text, values = target.read_text(), dotenv_values(target)
    assert "change-me" not in text
    users = {"finance_owner": "FINANCE_OWNER_PASSWORD", "finance_app": "FINANCE_APP_PASSWORD",
             "finance_query": "FINANCE_QUERY_PASSWORD"}
    urls = [v for k, v in values.items() if k.endswith("_URL")]
    assert len(urls) == 6
    for url in map(urlsplit, urls):
        assert url.password == values[users[url.username]]
    passwords = [v for k, v in values.items() if k.endswith("_PASSWORD")]
    assert len(set(passwords)) == 4 and all(len(p) >= 24 for p in passwords)
    Fernet(values["FIELD_KEY"])
    assert len(values["JWT_SECRET"]) >= 32 and values["ANTHROPIC_API_KEY"] == ""
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    for secret in [*passwords, values["JWT_SECRET"], values["FIELD_KEY"]]:
        assert secret not in result.stdout + result.stderr


def test_never_overwrites(tmp_path):
    target = tmp_path / "env"
    target.write_text("KEEP=1\n")
    result = make(target)
    assert result.returncode != 0 and "exists" in result.stderr
    assert target.read_text() == "KEEP=1\n"
