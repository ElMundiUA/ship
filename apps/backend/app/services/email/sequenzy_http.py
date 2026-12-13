"""Zero-dependency HTTP transport helper for Sequenzy transactional email."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

DEFAULT_SEQUENZY_API_URL = "https://api.sequenzy.com/api/v1/transactional/send"


def post_sequenzy_transactional(
    *,
    api_key: str,
    from_header: str,
    to_email: str,
    subject: str,
    html_body: str,
    reply_to: str | None = None,
    api_url: str | None = None,
    timeout: float = 10.0,
) -> tuple[bool, str, str | None]:
    """Send one transactional email via Sequenzy HTTP API.

    Returns ``(sent, detail, message_id)`` and never raises on HTTP errors.
    """
    endpoint = (api_url or "").strip() or DEFAULT_SEQUENZY_API_URL
    payload: dict[str, object] = {
        "to": to_email,
        "from": from_header,
        "subject": subject,
        "body": html_body,
    }
    if reply_to:
        payload["replyTo"] = reply_to

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(resp.status if getattr(resp, "status", None) is not None else resp.getcode())
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        return False, f"sequenzy http {exc.code}: {err_body[:300]}", None

    parsed: dict[str, object] = {}
    if raw:
        try:
            decoded = json.loads(raw)
            if isinstance(decoded, dict):
                parsed = decoded
        except ValueError:
            pass

    if not (200 <= status < 300) or parsed.get("success") is False:
        return (
            False,
            f"sequenzy http {status}: {parsed.get('error') or raw[:300]}",
            None,
        )

    send_id = parsed.get("emailSendId")
    return True, f"sequenzy http {status}", str(send_id) if send_id else None
