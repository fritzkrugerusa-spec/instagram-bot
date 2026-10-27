from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Optional

from .domain import Lead


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteLeadStore:
    """Small replaceable storage adapter; SQLite keeps local and Render setup simple."""

    def __init__(self, path: str = "data/leads.sqlite3") -> None:
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS leads (
                platform_user_id TEXT PRIMARY KEY,
                language TEXT,
                step TEXT NOT NULL,
                status TEXT NOT NULL,
                opted_out INTEGER NOT NULL DEFAULT 0,
                name TEXT,
                niche TEXT,
                website TEXT,
                main_need TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS processed_messages (
                message_id TEXT PRIMARY KEY,
                processed_at TEXT NOT NULL
            );
            """
        )

    def get_lead(self, platform_user_id: str) -> Optional[Lead]:
        row = self.connection.execute(
            "SELECT * FROM leads WHERE platform_user_id = ?", (platform_user_id,)
        ).fetchone()
        if row is None:
            return None
        return Lead(
            platform_user_id=row["platform_user_id"],
            language=row["language"],
            step=row["step"],
            status=row["status"],
            opted_out=bool(row["opted_out"]),
            name=row["name"],
            niche=row["niche"],
            website=row["website"],
            main_need=row["main_need"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save_lead(self, lead: Lead) -> None:
        now = utc_now()
        if not lead.created_at:
            lead.created_at = now
        lead.updated_at = now
        self.connection.execute(
            """
            INSERT INTO leads (
                platform_user_id, language, step, status, opted_out,
                name, niche, website, main_need, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(platform_user_id) DO UPDATE SET
                language=excluded.language,
                step=excluded.step,
                status=excluded.status,
                opted_out=excluded.opted_out,
                name=excluded.name,
                niche=excluded.niche,
                website=excluded.website,
                main_need=excluded.main_need,
                updated_at=excluded.updated_at
            """,
            (
                lead.platform_user_id,
                lead.language,
                lead.step,
                lead.status,
                int(lead.opted_out),
                lead.name,
                lead.niche,
                lead.website,
                lead.main_need,
                lead.created_at,
                lead.updated_at,
            ),
        )
        self.connection.commit()

    def claim_message(self, message_id: str) -> bool:
        cursor = self.connection.execute(
            "INSERT OR IGNORE INTO processed_messages(message_id, processed_at) VALUES (?, ?)",
            (message_id, utc_now()),
        )
        self.connection.commit()
        return cursor.rowcount == 1

    def release_message(self, message_id: str) -> None:
        self.connection.execute("DELETE FROM processed_messages WHERE message_id = ?", (message_id,))
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()
