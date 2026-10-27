from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .meta_api import DryRunMessenger, MetaInstagramMessenger
from .notifier import ConsoleAdminNotifier, WebhookAdminNotifier
from .service import LeadAutomationService
from .storage import SQLiteLeadStore


@dataclass(frozen=True)
class Settings:
    verify_token: str
    app_secret: str
    access_token: str
    instagram_account_id: str
    api_version: str
    database_path: str
    admin_notification_url: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            verify_token=os.getenv("INSTAGRAM_VERIFY_TOKEN", ""),
            app_secret=os.getenv("META_APP_SECRET", ""),
            access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            instagram_account_id=os.getenv("INSTAGRAM_ACCOUNT_ID", ""),
            api_version=os.getenv("META_GRAPH_API_VERSION", "v25.0"),
            database_path=os.getenv("DATABASE_PATH", "data/leads.sqlite3"),
            admin_notification_url=os.getenv("ADMIN_NOTIFICATION_URL", ""),
        )


def build_service(settings: Settings | None = None) -> LeadAutomationService:
    selected = settings or Settings.from_env()
    if selected.database_path != ":memory:":
        Path(selected.database_path).parent.mkdir(parents=True, exist_ok=True)
    store = SQLiteLeadStore(selected.database_path)
    if selected.access_token and selected.instagram_account_id:
        messenger = MetaInstagramMessenger(
            selected.access_token,
            selected.instagram_account_id,
            selected.api_version,
        )
    else:
        messenger = DryRunMessenger()
    notifier = WebhookAdminNotifier(selected.admin_notification_url) if selected.admin_notification_url else ConsoleAdminNotifier()
    return LeadAutomationService(store, messenger, notifier)
