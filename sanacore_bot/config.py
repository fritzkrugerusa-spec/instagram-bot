from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .meta_api import DryRunMessenger, MetaInstagramMessenger
from .notifier import ConsoleAdminNotifier, WebhookAdminNotifier
from .service import LeadAutomationService
from .storage import SQLiteLeadStore


def load_local_env(path: str = ".env") -> None:
    """Load simple KEY=value pairs locally without overriding real environment variables."""
    env_file = Path(path)
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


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
        load_local_env()
        return cls(
            verify_token=os.getenv("INSTAGRAM_VERIFY_TOKEN", ""),
            app_secret=os.getenv("META_APP_SECRET", ""),
            access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", ""),
            instagram_account_id=os.getenv("INSTAGRAM_ACCOUNT_ID", ""),
            api_version=os.getenv("META_GRAPH_API_VERSION", "v26.0"),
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
