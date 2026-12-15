import json
import re
import time

import httpx

from app import models
from app.services.case_validation import parse_assertions, parse_headers

_PATH_TOKEN_RE = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


def _resolve_json_path(data, path: str):
    """Resolve a simple dotted/bracket path like 'data.items[0].status' or
    '$.data.items[0].status' against a parsed JSON value."""
    path = path.strip()
    if path.startswith("$"):
        path = path[1:].lstrip(".")

    current = data
    for match in _PATH_TOKEN_RE.finditer(path):
        key, index = match.group(1), match.group(2)
        if index is not None:
            current = current[int(index)]
        elif key:
            current = current[key]
    return current


def _run_assertion(assertion: dict, response: httpx.Response, elapsed_ms: int) -> tuple[bool, str]:
    a_type = assertion.get("type")

    if a_type == "status_code":
        expected = assertion.get("value")
        ok = response.status_code == expected
        return ok, "" if ok else f"Expected status {expected}, got {response.status_code}"

    if a_type == "max_response_ms":
        expected = assertion.get("value")
        ok = elapsed_ms <= expected
        return ok, "" if ok else f"Response took {elapsed_ms}ms, exceeding max {expected}ms"

    if a_type == "contains":
        expected = str(assertion.get("value", ""))
        ok = expected in response.text
        return ok, "" if ok else f"Response body did not contain: {expected!r}"

    if a_type == "json_path":
        try:
            body = response.json()
            actual = _resolve_json_path(body, assertion.get("path", ""))
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            return False, f"Could not resolve json_path {assertion.get('path')!r}: {exc}"
        expected = assertion.get("value")
        ok = actual == expected
        return ok, "" if ok else f"json_path {assertion.get('path')} expected {expected!r}, got {actual!r}"

    return False, f"Unknown assertion type: {a_type!r}"


def run_test_case(case: models.TestCase) -> models.TestResult:
    result = models.TestResult(case_id=case.id)

    # A misconfigured case must never pass, so report it without sending anything.
    try:
        headers = parse_headers(case.headers_json)
        assertions = parse_assertions(case.assertions_json)
        if not assertions:
            raise ValueError("No assertions defined")
    except ValueError as exc:
        result.status = models.RunStatus.ERROR
        result.error_message = f"Invalid test case: {exc}"
        return result

    body = None
    if case.body_json:
        try:
            body = json.loads(case.body_json)
        except json.JSONDecodeError:
            body = case.body_json  # send as raw text if not valid JSON

    start = time.monotonic()
    try:
        with httpx.Client(timeout=20.0) as client:
            response = client.request(
                case.method.upper(),
                case.url_template,
                headers=headers,
                json=body if isinstance(body, (dict, list)) else None,
                content=body if isinstance(body, str) else None,
            )
    except httpx.RequestError as exc:
        result.status = models.RunStatus.ERROR
        result.error_message = f"Request failed: {exc}"
        return result

    elapsed_ms = int((time.monotonic() - start) * 1000)
    result.response_code = response.status_code
    result.response_time_ms = elapsed_ms
    result.response_snippet = response.text[:1000]

    failures = []
    for assertion in assertions:
        ok, message = _run_assertion(assertion, response, elapsed_ms)
        if not ok:
            failures.append(message)

    if failures:
        result.status = models.RunStatus.FAIL
        result.error_message = "; ".join(failures)
    else:
        result.status = models.RunStatus.PASS

    return result
