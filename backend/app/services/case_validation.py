"""Parsing/validation of the JSON text fields on a test case.

Used both when a case is saved (to reject bad input) and when it is run (rows
may predate validation or have been written directly to the database).
"""

import json

ASSERTION_TYPES = ("status_code", "json_path", "contains", "max_response_ms")


def _load_json(text: str, label: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is not valid JSON: {exc}") from exc


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_headers(text: str | None) -> dict[str, str]:
    headers = _load_json(text or "{}", "Headers")
    if not isinstance(headers, dict):
        raise ValueError("Headers must be a JSON object")
    for name, value in headers.items():
        if not isinstance(value, str):
            raise ValueError(f"Header {name!r} must have a string value, got {value!r}")
    return headers


def parse_assertions(text: str | None) -> list[dict]:
    assertions = _load_json(text or "[]", "Assertions")
    if not isinstance(assertions, list):
        raise ValueError("Assertions must be a JSON array")
    for position, assertion in enumerate(assertions, start=1):
        _check_assertion(assertion, f"Assertion {position}")
    return assertions


def _check_assertion(assertion, label: str) -> None:
    if not isinstance(assertion, dict):
        raise ValueError(f"{label} must be a JSON object")

    a_type = assertion.get("type")
    if a_type not in ASSERTION_TYPES:
        raise ValueError(
            f"{label} has unknown type {a_type!r} (expected one of: {', '.join(ASSERTION_TYPES)})"
        )
    if "value" not in assertion:
        raise ValueError(f"{label} ({a_type}) is missing 'value'")

    value = assertion["value"]
    if a_type in ("status_code", "max_response_ms") and not _is_number(value):
        raise ValueError(f"{label} ({a_type}) needs a number for 'value', got {value!r}")
    if a_type == "json_path" and not isinstance(assertion.get("path"), str):
        raise ValueError(f"{label} (json_path) needs a string 'path'")
