"""Unit tests for the Sequenzy transactional HTTP helper."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import unittest
import urllib.error
from unittest.mock import patch

_SPEC = importlib.util.spec_from_file_location(
    "sequenzy_http",
    Path(__file__).resolve().parent.parent
    / "app"
    / "services"
    / "email"
    / "sequenzy_http.py",
)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
DEFAULT_SEQUENZY_API_URL = _MOD.DEFAULT_SEQUENZY_API_URL
post_sequenzy_transactional = _MOD.post_sequenzy_transactional


class _FakeResponse:
    def __init__(self, status: int, body: dict):
        self.status = status
        self._raw = json.dumps(body).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SequenzyHttpTests(unittest.TestCase):
    def test_posts_transactional_html_payload_and_returns_message_id(self):
        captured: dict = {}

        def fake_urlopen(req, timeout=10.0):
            captured["url"] = req.full_url
            captured["method"] = req.get_method()
            captured["auth"] = req.get_header("Authorization")
            captured["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResponse(200, {"success": True, "emailSendId": "send_123"})

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            sent, detail, message_id = post_sequenzy_transactional(
                api_key="sq_test_key",
                from_header="Ship <noreply@example.com>",
                to_email="user@example.com",
                subject="You are invited",
                html_body="<p>Join workspace</p>",
                reply_to="support@example.com",
                timeout=5.0,
            )

        self.assertTrue(sent)
        self.assertEqual(message_id, "send_123")
        self.assertIn("200", detail)
        self.assertEqual(captured["url"], DEFAULT_SEQUENZY_API_URL)
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["auth"], "Bearer sq_test_key")
        self.assertEqual(
            captured["body"],
            {
                "to": "user@example.com",
                "from": "Ship <noreply@example.com>",
                "subject": "You are invited",
                "body": "<p>Join workspace</p>",
                "replyTo": "support@example.com",
            },
        )

    def test_returns_failure_without_raising_or_leaking_key(self):
        err_stream = io.BytesIO(
            json.dumps({"success": False, "error": "Invalid key"}).encode("utf-8")
        )
        http_err = urllib.error.HTTPError(
            DEFAULT_SEQUENZY_API_URL, 401, "Unauthorized", {}, err_stream
        )

        with patch("urllib.request.urlopen", side_effect=http_err):
            sent, detail, message_id = post_sequenzy_transactional(
                api_key="sq_secret_token",
                from_header="Ship <noreply@example.com>",
                to_email="user@example.com",
                subject="Fail",
                html_body="<p>Fail</p>",
                timeout=5.0,
            )

        self.assertFalse(sent)
        self.assertIsNone(message_id)
        self.assertIn("401", detail)
        self.assertNotIn("sq_secret_token", detail)


if __name__ == "__main__":
    unittest.main()
