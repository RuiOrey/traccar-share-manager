import base64

import jwt

from app.traccar import TraccarClient


def make_client() -> TraccarClient:
    return TraccarClient("http://example.invalid", "", "", "https://example.com")


def test_token_user_id_from_traccar_opaque_token():
    payload = (
        b'{"i":123,"u":7,"e":"2026-11-29T19:01:00.000+00:00","p":"a"}'
    )
    token = base64.urlsafe_b64encode(b"\x00\x01\x02" + payload).decode().rstrip("=")
    assert make_client().token_user_id(token) == 7


def test_token_user_id_from_jwt():
    token = jwt.encode({"userId": 42}, "test-secret", algorithm="HS256")
    assert make_client().token_user_id(token) == 42
