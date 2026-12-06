from unittest.mock import Mock

import pytest
import requests

from ru.hse.OperationResponse import OperationResponse as R
from ru.hse.client.ApiClient import ApiClient


@pytest.mark.parametrize("body", [None, "message|with|pipes", 25, 16.25])
def test_local_response_round_trip(body):
    response = R.from_string(R(R.SUCCEED, body).to_result_string())
    assert response.code == R.SUCCEED
    assert response.body == body


def test_nested_response_and_string_representation():
    response = R(R.INCORRECT_RESPONSE, R(R.UNDEFINED_ERROR, "missing field"))
    decoded = R.from_string(response.to_result_string())
    assert isinstance(decoded.body, R)
    assert decoded.body.code == R.UNDEFINED_ERROR
    assert str(decoded).endswith("[UNDEFINED ERROR[missing field]]")


def test_deposit_uses_a_timeout_and_default_tls(monkeypatch):
    reply = Mock(text="0")
    post = Mock(return_value=reply)
    monkeypatch.setattr(requests, "post", post)
    assert (
        ApiClient("https://example.invalid").deposit("test-user", 10, 5).code
        == R.SUCCEED
    )
    post.assert_called_once_with(
        "https://example.invalid/account/deposit",
        json={"login": "test-user", "session": 10, "amount": 5},
        timeout=5,
    )


def test_empty_java_response_returns_regular_error(monkeypatch):
    monkeypatch.setattr(requests, "post", Mock(return_value=Mock(text="0|2|")))
    response = ApiClient("https://example.invalid").get_balance("test-user", 10)
    assert response.code == R.UNDEFINED_ERROR
