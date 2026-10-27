from __future__ import annotations

import logging
from typing import Any, Callable, Iterator

from .domain import Lead, LeadStatus, LeadStep, Locale, matches_keyword, normalize_inbound_text, requested_locale, sanitize_for_storage, transition_status, trigger_locale
from .storage import SQLiteLeadStore
from .templates import text


logger = logging.getLogger(__name__)
Messenger = Callable[[str, str], None]
Notifier = Callable[[dict[str, Any]], None]


def iter_inbound_messages(payload: Any) -> Iterator[dict[str, str]]:
    if not isinstance(payload, dict) or payload.get("object") != "instagram":
        return
    for entry in payload.get("entry", []):
        if not isinstance(entry, dict):
            continue
        for event in entry.get("messaging", []):
            if not isinstance(event, dict):
                continue
            message = event.get("message")
            sender = event.get("sender")
            if not isinstance(message, dict) or message.get("is_echo") or not isinstance(sender, dict):
                continue
            message_id = message.get("mid")
            sender_id = sender.get("id")
            raw_text = message.get("text")
            if not all(isinstance(value, str) and value for value in (message_id, sender_id, raw_text)):
                continue
            yield {
                "message_id": message_id,
                "sender_id": sender_id,
                "text": sanitize_for_storage(raw_text),
            }


class LeadAutomationService:
    def __init__(self, store: SQLiteLeadStore, messenger: Messenger, notifier: Notifier) -> None:
        self.store = store
        self.messenger = messenger
        self.notifier = notifier

    def process_payload(self, payload: Any) -> dict[str, int]:
        processed = 0
        duplicates = 0
        for message in iter_inbound_messages(payload):
            if not self.store.claim_message(message["message_id"]):
                duplicates += 1
                continue
            try:
                self._process_message(message["sender_id"], message["text"])
            except Exception:
                self.store.release_message(message["message_id"])
                raise
            processed += 1
        return {"processed": processed, "duplicates": duplicates}

    def _process_message(self, sender_id: str, raw_text: str) -> None:
        message_text = sanitize_for_storage(raw_text)
        normalized = normalize_inbound_text(message_text)
        lead = self.store.get_lead(sender_id)

        if normalized == "STOP":
            if lead is None:
                lead = Lead(platform_user_id=sender_id, language=Locale.EN.value, step=LeadStep.COMPLETE.value)
            lead.opted_out = True
            self.store.save_lead(lead)
            self.messenger(sender_id, text(lead.language, "stop"))
            return

        if matches_keyword(message_text):
            self._start_flow(sender_id, lead, trigger_locale(message_text))
            return

        if normalized == "HELP":
            self.messenger(sender_id, text(lead.language if lead else Locale.EN.value, "help"))
            return

        if lead is None or lead.opted_out:
            return

        if lead.step == LeadStep.LANGUAGE.value:
            self._select_language(lead, message_text)
            return

        self._collect_next_field(lead, message_text)

    def _start_flow(self, sender_id: str, lead: Lead | None, locale: Locale | None) -> None:
        if lead is None:
            lead = Lead(platform_user_id=sender_id)
        lead.opted_out = False
        if locale is None:
            lead.language = None
            lead.step = LeadStep.LANGUAGE.value
            reply = text(None, "language_choice")
        else:
            lead.language = locale.value
            lead.step = LeadStep.NAME.value
            reply = text(lead.language, "name")
        self.store.save_lead(lead)
        self.messenger(sender_id, reply)
        self.notifier(self._notification("lead_started", lead))

    def _select_language(self, lead: Lead, message_text: str) -> None:
        locale = requested_locale(message_text)
        if locale is None:
            self.messenger(lead.platform_user_id, text(None, "language_choice"))
            return
        lead.language = locale.value
        lead.step = LeadStep.NAME.value
        self.store.save_lead(lead)
        self.messenger(lead.platform_user_id, text(lead.language, "name"))

    def _collect_next_field(self, lead: Lead, message_text: str) -> None:
        fields = {
            LeadStep.NAME.value: ("name", LeadStep.NICHE.value),
            LeadStep.NICHE.value: ("niche", LeadStep.WEBSITE.value),
            LeadStep.WEBSITE.value: ("website", LeadStep.MAIN_NEED.value),
            LeadStep.MAIN_NEED.value: ("main_need", LeadStep.COMPLETE.value),
        }
        field_info = fields.get(lead.step)
        if field_info is None:
            return
        field, next_step = field_info
        setattr(lead, field, sanitize_for_storage(message_text))
        lead.step = next_step
        if next_step == LeadStep.COMPLETE.value:
            lead.status = transition_status(lead.status, LeadStatus.IN_PROGRESS)
            self.store.save_lead(lead)
            self.notifier(self._notification("lead_completed", lead))
            self.messenger(lead.platform_user_id, text(lead.language, "complete"))
            return
        self.store.save_lead(lead)
        self.messenger(lead.platform_user_id, text(lead.language, next_step))

    @staticmethod
    def _notification(event_type: str, lead: Lead) -> dict[str, Any]:
        return {
            "event_type": event_type,
            "platform": "instagram",
            "platform_user_id": lead.platform_user_id,
            "language": lead.language,
            "status": lead.status,
            "name": lead.name,
            "niche": lead.niche,
            "website": lead.website,
            "main_need": lead.main_need,
        }
