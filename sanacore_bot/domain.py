from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Optional


MAX_TEXT_LENGTH = 2000


class Locale(str, Enum):
    EN = "en"
    KK = "kk"
    RU = "ru"


class LeadStatus(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    CLOSED = "closed"


class LeadStep(str, Enum):
    LANGUAGE = "language"
    NAME = "name"
    NICHE = "niche"
    WEBSITE = "website"
    MAIN_NEED = "main_need"
    COMPLETE = "complete"


@dataclass
class Lead:
    platform_user_id: str
    language: Optional[str] = None
    step: str = LeadStep.LANGUAGE.value
    status: str = LeadStatus.NEW.value
    opted_out: bool = False
    name: Optional[str] = None
    niche: Optional[str] = None
    website: Optional[str] = None
    main_need: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""


def sanitize_for_storage(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    safe = "".join(char for char in normalized if unicodedata.category(char) != "Cc")
    return safe.strip()[:MAX_TEXT_LENGTH]


def normalize_inbound_text(value: str) -> str:
    return sanitize_for_storage(value).upper()


def matches_keyword(value: str, keyword: str = "STORE") -> bool:
    tokens = normalize_inbound_text(value).split()
    return bool(tokens) and tokens[0] == keyword.upper()


def requested_locale(value: str) -> Optional[Locale]:
    token = normalize_inbound_text(value).split()[0] if normalize_inbound_text(value).split() else ""
    aliases = {
        "1": Locale.EN,
        "EN": Locale.EN,
        "ENGLISH": Locale.EN,
        "АНГЛИЙСКИЙ": Locale.EN,
        "2": Locale.KK,
        "KK": Locale.KK,
        "KZ": Locale.KK,
        "ҚАЗАҚША": Locale.KK,
        "ҚАЗАҚТІЛІ": Locale.KK,
        "ҚАЗАҚ ТІЛІ": Locale.KK,
        "3": Locale.RU,
        "RU": Locale.RU,
        "RUSSIAN": Locale.RU,
        "РУССКИЙ": Locale.RU,
    }
    return aliases.get(token)


def trigger_locale(value: str) -> Optional[Locale]:
    tokens = normalize_inbound_text(value).split()
    if not tokens or tokens[0] != "STORE":
        return None
    if len(tokens) == 1:
        return None
    return requested_locale(" ".join(tokens[1:]))


def transition_status(current: LeadStatus | str, target: LeadStatus | str) -> str:
    current_value = current.value if isinstance(current, LeadStatus) else current
    target_value = target.value if isinstance(target, LeadStatus) else target
    allowed = {
        LeadStatus.NEW.value: {LeadStatus.NEW.value, LeadStatus.IN_PROGRESS.value},
        LeadStatus.IN_PROGRESS.value: {LeadStatus.IN_PROGRESS.value, LeadStatus.CLOSED.value},
        LeadStatus.CLOSED.value: {LeadStatus.CLOSED.value},
    }
    if target_value not in allowed.get(current_value, set()):
        raise ValueError(f"Invalid lead status transition: {current_value} -> {target_value}")
    return target_value
