from datetime import datetime, timedelta

import httpx

# Backstop against endless paging (100 records per page).
MAX_PAGES = 1000


class BoomiClientError(Exception):
    pass


class BoomiClient:
    """Thin wrapper around the Dell Boomi AtomSphere REST API.

    Auth is HTTP Basic with whatever username/token the caller configured -
    Boomi supports both a plain account login and API-token usernames in the
    form ``BOOMI_TOKEN.<user>``, so this client stays agnostic to which one is used.
    """

    def __init__(self, base_url: str, account_id: str, username: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.account_id = account_id
        self.username = username
        self.token = token

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{self.account_id}/{path.lstrip('/')}"

    def _client(self) -> httpx.Client:
        return httpx.Client(
            auth=(self.username, self.token),
            headers={"Accept": "application/json"},
            timeout=15.0,
        )

    @staticmethod
    def _executions_since(since: datetime) -> dict:
        """Query body for executions started after ``since`` (naive UTC)."""
        return {
            "QueryFilter": {
                "expression": {
                    "operator": "GREATER_THAN",
                    "property": "executionTime",
                    "argument": [since.strftime("%Y-%m-%dT%H:%M:%SZ")],
                }
            }
        }

    def test_connection(self) -> tuple[bool, str]:
        if not (self.account_id and self.username and self.token):
            return False, "Account ID, username, and token are all required."
        try:
            with self._client() as client:
                # Same query shape as the sync, so success here means sync can work.
                resp = client.post(
                    self._url("ExecutionRecord/query"),
                    json=self._executions_since(datetime.utcnow() - timedelta(hours=1)),
                )
            if resp.status_code == 200:
                return True, "Connection successful."
            if resp.status_code == 401:
                return False, "Authentication failed - check username/token."
            if resp.status_code == 403:
                return False, "Access denied - the user needs the API and View Results privileges."
            if resp.status_code == 404:
                return False, "Account not found - check account ID and base URL."
            return False, f"Unexpected response: HTTP {resp.status_code}: {resp.text[:300]}"
        except (httpx.RequestError, httpx.InvalidURL) as exc:
            return False, f"Network error contacting Boomi: {exc}"

    def query_execution_records(self, since: datetime | None = None) -> list[dict]:
        """Return every matching record, following Boomi's 100-per-page results."""
        since = since or (datetime.utcnow() - timedelta(days=1))
        records: list[dict] = []
        try:
            with self._client() as client:
                page = self._parse_page(
                    client.post(
                        self._url("ExecutionRecord/query"), json=self._executions_since(since)
                    )
                )
                records.extend(page.get("result") or [])

                pages = 1
                while token := page.get("queryToken"):
                    if pages >= MAX_PAGES:
                        raise BoomiClientError(f"Boomi returned more than {MAX_PAGES} pages of results")
                    # queryMore takes the bare token as plain text, not JSON.
                    page = self._parse_page(
                        client.post(
                            self._url("ExecutionRecord/queryMore"),
                            content=token,
                            headers={"Content-Type": "text/plain"},
                        )
                    )
                    records.extend(page.get("result") or [])
                    pages += 1
        except (httpx.RequestError, httpx.InvalidURL) as exc:
            raise BoomiClientError(f"Network error contacting Boomi: {exc}") from exc
        return records

    @staticmethod
    def _parse_page(resp: httpx.Response) -> dict:
        if resp.status_code != 200:
            raise BoomiClientError(f"Boomi API returned HTTP {resp.status_code}: {resp.text[:300]}")
        try:
            page = resp.json()
        except ValueError as exc:
            raise BoomiClientError(f"Boomi API returned a non-JSON response: {resp.text[:300]}") from exc
        if not isinstance(page, dict):
            raise BoomiClientError(f"Boomi API returned an unexpected response: {resp.text[:300]}")
        return page
