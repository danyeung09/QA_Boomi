"""Run from backend/ with: python -m unittest discover tests -t .

Points the app at a temporary database before any test module imports it.
Don't use bare `python -m unittest`: discovery also imports app modules named
test_*.py, which binds the app to the real database first. The guard below
refuses to run in that case.
"""

import atexit
import os
import sys
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet

if "app.database" in sys.modules:
    raise RuntimeError("app already loaded; run: python -m unittest discover tests -t .")

_tmp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp.name, 'test.db').as_posix()}"
os.environ["FERNET_KEY"] = Fernet.generate_key().decode()
os.environ["APP_PASSWORD"] = ""


def make_client(client_ip="127.0.0.1", host="127.0.0.1:8000"):
    from fastapi.testclient import TestClient

    from app.main import app

    # Host is sent as a header because TestClient can't parse IPv6 base URLs.
    return TestClient(
        app, base_url="http://127.0.0.1:8000", headers={"Host": host}, client=(client_ip, 50000)
    )


@atexit.register
def _cleanup():
    from app.database import engine

    engine.dispose()
    _tmp.cleanup()
