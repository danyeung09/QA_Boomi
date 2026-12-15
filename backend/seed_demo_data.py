"""Seeds a demo Environment + Test Suite that runs against the app's own
/mock/echo endpoint, so the UI is fully demoable without real Boomi credentials.
Run with the backend server already started (it hits the mock endpoint via HTTP).
"""

import json

from app.database import SessionLocal, init_db
from app.models import Environment, Schedule, TestCase, TestSuite

MOCK_BASE = "http://127.0.0.1:8000/mock"


def main():
    init_db()
    db = SessionLocal()
    try:
        if db.query(TestSuite).count() > 0:
            print("Demo data already present, skipping.")
            return

        demo_env = Environment(
            name="Demo (no real Boomi account)",
            account_id="demo-account",
            username="demo-user",
            encrypted_token="",
            base_url="https://api.boomi.com/api/rest/v1",
        )
        db.add(demo_env)
        db.commit()
        db.refresh(demo_env)

        suite = TestSuite(
            name="Smoke Test Suite",
            description="Demo suite hitting the built-in /mock/echo endpoint.",
            environment_id=demo_env.id,
        )
        db.add(suite)
        db.commit()
        db.refresh(suite)

        cases = [
            TestCase(
                suite_id=suite.id,
                name="Echo returns 200",
                order=1,
                method="GET",
                url_template=f"{MOCK_BASE}/echo?status=200&message=hello",
                headers_json="{}",
                body_json="",
                assertions_json=json.dumps(
                    [
                        {"type": "status_code", "value": 200},
                        {"type": "json_path", "path": "message", "value": "hello"},
                        {"type": "max_response_ms", "value": 2000},
                    ]
                ),
            ),
            TestCase(
                suite_id=suite.id,
                name="Echo POST payload",
                order=2,
                method="POST",
                url_template=f"{MOCK_BASE}/echo",
                headers_json=json.dumps({"Content-Type": "application/json"}),
                body_json=json.dumps({"ping": "pong"}),
                assertions_json=json.dumps(
                    [
                        {"type": "status_code", "value": 200},
                        {"type": "json_path", "path": "received.ping", "value": "pong"},
                    ]
                ),
            ),
            TestCase(
                suite_id=suite.id,
                name="Intentional failure (expects 200, gets 500)",
                order=3,
                method="GET",
                url_template=f"{MOCK_BASE}/echo?status=500&message=boom",
                headers_json="{}",
                body_json="",
                assertions_json=json.dumps([{"type": "status_code", "value": 200}]),
            ),
        ]
        db.add_all(cases)

        schedule = Schedule(suite_id=suite.id, cron_expression="0 */6 * * *", enabled=True)
        db.add(schedule)

        db.commit()
        print(f"Seeded environment '{demo_env.name}', suite '{suite.name}' with {len(cases)} cases.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
