import json
import pytest

from backend import (
    BackendError,
    MAX_RESPONSE_BYTES,
    enforce_response_limit,
)


def test_response_budget_is_100_kib():
    assert MAX_RESPONSE_BYTES == 100 * 1024


def test_exact_boundary_accepted():
    overhead = len(json.dumps({"text": ""}).encode("utf-8"))
    result = {"text": "x" * (MAX_RESPONSE_BYTES - overhead)}
    assert enforce_response_limit(result) == result


def test_one_byte_over_boundary_rejected():
    overhead = len(json.dumps({"text": ""}).encode("utf-8"))
    result = {"text": "x" * (MAX_RESPONSE_BYTES - overhead + 1)}

    with pytest.raises(BackendError, match="size limit"):
        enforce_response_limit(result)
