from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any


logger = logging.getLogger(__name__)


class DryRunMessenger:
    def __call__(self, recipient_id: str, message: str) -> None:
        logger.info("dry_run_message_sent recipient=%s message_length=%d", recipient_id, len(message))


class MetaInstagramMessenger:
    def __init__(self, access_token: str, instagram_account_id: str, api_version: str = "v26.0", timeout: float = 10.0) -> None:
        self.access_token = access_token
        self.instagram_account_id = instagram_account_id
        self.api_version = api_version
        self.timeout = timeout

    def __call__(self, recipient_id: str, message: str) -> None:
        url = f"https://graph.instagram.com/{self.api_version}/{self.instagram_account_id}/messages"
        body = json.dumps({"recipient": {"id": recipient_id}, "message": {"text": message}}).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                if response.status >= 300:
                    raise RuntimeError(f"Meta send failed with HTTP {response.status}")
        except urllib.error.HTTPError as error:
            logger.error("meta_send_failed status=%s", error.code)
            raise RuntimeError("Meta send failed") from error
        except urllib.error.URLError as error:
            logger.error("meta_send_unreachable reason=%s", error.reason)
            raise RuntimeError("Meta send unavailable") from error
