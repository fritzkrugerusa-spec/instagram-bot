from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from .observability import log_event, safe_id


logger = logging.getLogger(__name__)


class ConsoleAdminNotifier:
    def __call__(self, payload: dict[str, Any]) -> None:
        present_fields = [
            field for field in ("name", "niche", "website", "main_need")
            if payload.get(field)
        ]
        log_event(
            logger,
            "console_admin_notification",
            notification_type=payload.get("event_type"),
            platform_user_id=safe_id(str(payload.get("platform_user_id", ""))),
            language=payload.get("language"),
            status=payload.get("status"),
            present_fields=present_fields,
        )


class WebhookAdminNotifier:
    def __init__(self, url: str, timeout: float = 10.0) -> None:
        self.url = url
        self.timeout = timeout

    def __call__(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.url,
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                if response.status >= 300:
                    raise RuntimeError(f"Admin notification failed with HTTP {response.status}")
        except urllib.error.HTTPError as error:
            log_event(logger, "admin_notification_http_error", level=logging.ERROR, status=error.code)
            raise RuntimeError("Admin notification failed") from error
        except urllib.error.URLError as error:
            log_event(logger, "admin_notification_unreachable", level=logging.ERROR)
            raise RuntimeError("Admin notification unavailable") from error
