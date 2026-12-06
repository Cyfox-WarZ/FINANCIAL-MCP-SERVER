import pytest

from backend import (
    BackendError,
    MAX_RESPONSE_BYTES,
    enforce_response_limit,
)


def test_small_response_preserved():
    result = {"answer": "Financial answer [S1]"}
    assert enforce_response_limit(result) == result


def test_oversized_response_rejected():
    result = {"answer": "X" * MAX_RESPONSE_BYTES}

    with pytest.raises(BackendError, match="size limit"):
        enforce_response_limit(result)


def test_unicode_byte_limit():
    result = {
        "answer": chr(0x20AC) * (MAX_RESPONSE_BYTES // 2)
    }

    with pytest.raises(BackendError, match="size limit"):
        enforce_response_limit(result)
