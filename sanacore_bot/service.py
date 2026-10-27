from __future__ import annotations

import logging
import uuid
from typing import Any, Callable, Iterator

from .domain import Lead, LeadStatus, LeadStep, Locale, matches_keyword, normalize_inbound_text, requested_locale, sanitize_for_storage, transition_status, trigger_locale
from .storage import SQLiteLeadStore
from .templates import text
from .observability import log_event, safe_id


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

    def process_payload(self, payload: Any, request_id: str | None = None) -> dict[str, int]:
        correlation_id = request_id or uuid.uuid4().hex[:12]
        entries = payload.get("entry", []) if isinstance(payload, dict) else []
        log_event(
            logger,
            "webhook_payload_received",
            request_id=correlation_id,
            object_type=payload.get("object") if isinstance(payload, dict) else None,
            entry_count=len(entries) if isinstance(entries, list) else 0,
        )
        processed = 0
        duplicates = 0
        for message in iter_inbound_messages(payload):
            log_event(
                logger,
                "message_received",
                request_id=correlation_id,
                message_id=safe_id(message["message_id"]),
                sender_id=safe_id(message["sender_id"]),
                text_length=len(message["text"]),
            )
            if not self.store.claim_message(message["message_id"]):
                duplicates += 1
                log_event(
                    logger,
                    "message_duplicate_ignored",
                    request_id=correlation_id,
                    message_id=safe_id(message["message_id"]),
                )
                continue
            try:
                self._process_message(message["sender_id"], message["text"], correlation_id)
            except Exception:
                self.store.release_message(message["message_id"])
                log_event(
                    logger,
                    "message_processing_failed",
                    level=logging.ERROR,
                    request_id=correlation_id,
                    message_id=safe_id(message["message_id"]),
                )
                raise
            processed += 1
        log_event(logger, "webhook_payload_processed", request_id=correlation_id, processed=processed, duplicates=duplicates)
        return {"processed": processed, "duplicates": duplicates}

    def _process_message(self, sender_id: str, raw_text: str, request_id: str) -> None:
        message_text = sanitize_for_storage(raw_text)
        normalized = normalize_inbound_text(message_text)
        lead = self.store.get_lead(sender_id)

        if normalized == "STOP":
            if lead is None:
                lead = Lead(platform_user_id=sender_id, language=Locale.EN.value, step=LeadStep.COMPLETE.value)
            lead.opted_out = True
            self.store.save_lead(lead)
            self._send(sender_id, text(lead.language, "stop"), request_id)
            log_event(logger, "lead_opted_out", request_id=request_id, sender_id=safe_id(sender_id))
            return

        if matches_keyword(message_text):
            log_event(logger, "store_keyword_matched", request_id=request_id, sender_id=safe_id(sender_id))
            self._start_flow(sender_id, lead, trigger_locale(message_text), request_id)
            return

        if normalized == "HELP":
            self._send(sender_id, text(lead.language if lead else Locale.EN.value, "help"), request_id)
            log_event(logger, "help_reply_sent", request_id=request_id, sender_id=safe_id(sender_id))
            return

        if lead is None or lead.opted_out:
            log_event(logger, "message_ignored_without_active_lead", request_id=request_id, sender_id=safe_id(sender_id))
            return

        if lead.step == LeadStep.LANGUAGE.value:
            self._select_language(lead, message_text, request_id)
            return

        self._collect_next_field(lead, message_text, request_id)

    def _start_flow(self, sender_id: str, lead: Lead | None, locale: Locale | None, request_id: str) -> None:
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
        self._send(sender_id, reply, request_id)
        self._notify(self._notification("lead_started", lead), request_id)
        log_event(logger, "lead_flow_started", request_id=request_id, sender_id=safe_id(sender_id), language=lead.language)

    def _select_language(self, lead: Lead, message_text: str, request_id: str) -> None:
        locale = requested_locale(message_text)
        if locale is None:
            self._send(lead.platform_user_id, text(None, "language_choice"), request_id)
            log_event(logger, "language_selection_invalid", request_id=request_id, sender_id=safe_id(lead.platform_user_id))
            return
        lead.language = locale.value
        lead.step = LeadStep.NAME.value
        self.store.save_lead(lead)
        self._send(lead.platform_user_id, text(lead.language, "name"), request_id)
        log_event(logger, "language_selected", request_id=request_id, sender_id=safe_id(lead.platform_user_id), language=lead.language)

    def _collect_next_field(self, lead: Lead, message_text: str, request_id: str) -> None:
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
        log_event(
            logger,
            "lead_field_collected",
            request_id=request_id,
            sender_id=safe_id(lead.platform_user_id),
            field=field,
            value_length=len(getattr(lead, field) or ""),
        )
        if next_step == LeadStep.COMPLETE.value:
            lead.status = transition_status(lead.status, LeadStatus.IN_PROGRESS)
            self.store.save_lead(lead)
            self._notify(self._notification("lead_completed", lead), request_id)
            self._send(lead.platform_user_id, text(lead.language, "complete"), request_id)
            log_event(logger, "lead_completed", request_id=request_id, sender_id=safe_id(lead.platform_user_id), status=lead.status)
            return
        self.store.save_lead(lead)
        self._send(lead.platform_user_id, text(lead.language, next_step), request_id)

    def _send(self, recipient_id: str, message: str, request_id: str) -> None:
        log_event(logger, "reply_send_started", request_id=request_id, recipient_id=safe_id(recipient_id), text_length=len(message))
        try:
            self.messenger(recipient_id, message)
        except Exception:
            log_event(logger, "reply_send_failed", level=logging.ERROR, request_id=request_id, recipient_id=safe_id(recipient_id))
            raise
        log_event(logger, "reply_send_succeeded", request_id=request_id, recipient_id=safe_id(recipient_id))

    def _notify(self, payload: dict[str, Any], request_id: str) -> None:
        log_event(logger, "admin_notification_started", request_id=request_id, notification_type=payload.get("event_type"))
        try:
            self.notifier(payload)
        except Exception:
            log_event(logger, "admin_notification_failed", level=logging.ERROR, request_id=request_id, notification_type=payload.get("event_type"))
            return
        log_event(logger, "admin_notification_succeeded", request_id=request_id, notification_type=payload.get("event_type"))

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
