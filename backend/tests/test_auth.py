import unittest
from unittest import mock

from pydantic import ValidationError

from app import models
from app.config import Settings, get_settings
from app.database import SessionLocal
from app.main import app
from tests import make_client

PASSWORD = "correct-horse-battery"


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = cls.enterClassContext(make_client())

    def use_password(self):
        patcher = mock.patch.object(get_settings(), "app_password", PASSWORD)
        patcher.start()
        self.addCleanup(patcher.stop)

    def status(self, client=None, password=None, path="/environments"):
        headers = {"Authorization": f"Bearer {password}"} if password else {}
        return (client or self.client).get(path, headers=headers).status_code

    def test_without_password_only_local_requests_are_accepted(self):
        for ip, host, expected in [
            ("127.0.0.1", "localhost:8000", 200),
            ("::1", "[::1]:8000", 200),
            ("::ffff:127.0.0.1", "127.0.0.1:8000", 200),
            ("10.0.0.5", "qa-server:8000", 403),
            ("10.0.0.5", "localhost:8000", 403),
            ("127.0.0.1", "evil.example:8000", 403),  # DNS rebinding
        ]:
            with self.subTest(ip=ip, host=host):
                self.assertEqual(self.status(make_client(ip, host)), expected)

    def test_with_password_everyone_must_send_it(self):
        self.use_password()
        for client in (self.client, make_client("10.0.0.5", "qa-server:8000")):
            self.assertEqual(self.status(client), 401)
            self.assertEqual(self.status(client, "wrong-password-here"), 401)
            self.assertEqual(self.status(client, PASSWORD), 200)

    def test_every_route_is_protected_except_known_public_ones(self):
        self.use_password()
        checked = 0
        for path, methods in app.openapi()["paths"].items():
            if path == "/health" or path.startswith("/mock/"):
                continue
            for method in methods:
                with self.subTest(method=method, path=path):
                    url = path
                    for name in ("env_id", "suite_id", "case_id", "run_id", "schedule_id"):
                        url = url.replace(f"{{{name}}}", "1")
                    self.assertEqual(self.client.request(method, url).status_code, 401)
                    checked += 1
        self.assertGreater(checked, 20)

    def test_weak_or_unusable_passwords_are_refused(self):
        for value in ("short", " padded-password ", "pässword-long-enough"):
            with self.subTest(value), self.assertRaises(ValidationError):
                Settings(app_password=value)


class TokenProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = cls.enterClassContext(make_client())

    def stored(self, env_id):
        with SessionLocal() as db:
            env = db.get(models.Environment, env_id)
            return env.base_url, env.encrypted_token

    def test_changing_url_requires_the_token(self):
        payload = {"name": "e", "token": "secret", "base_url": "https://boomi.example/v1"}
        env_id = self.client.post("/environments", json=payload).json()["id"]
        before = self.stored(env_id)

        def update(**fields):
            return self.client.put(f"/environments/{env_id}", json=fields).status_code

        for fields in ({}, {"token": ""}, {"token": None}):
            self.assertEqual(update(base_url="https://evil.example", **fields), 400)
        self.assertEqual(self.stored(env_id), before)

        self.assertEqual(update(name="renamed", base_url="https://boomi.example/v1/"), 200)
        self.assertEqual(update(base_url="https://new.example", token="secret2"), 200)
        self.assertEqual(self.stored(env_id)[0], "https://new.example")


if __name__ == "__main__":
    unittest.main()
