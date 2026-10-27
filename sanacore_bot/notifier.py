from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any


logger = logging.getLogger(__name__)


class ConsoleAdminNotifier:
    def __call__(self, payload: dict[str, Any]) -> None:
        logger.info("admin_notification=%s", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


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
            logger.error("admin_notification_failed status=%s", error.code)
            raise RuntimeError("Admin notification failed") from error
        except urllib.error.URLError as error:
            logger.error("admin_notification_unreachable reason=%s", error.reason)
            raise RuntimeError("Admin notification unavailable") from error
