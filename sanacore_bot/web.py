from __future__ import annotations

import json
import logging
import uuid
from io import BytesIO
from typing import Any, Callable
from urllib.parse import parse_qs

from .config import Settings, build_service
from .security import verify_meta_signature
from .service import LeadAutomationService
from .observability import log_event


logger = logging.getLogger(__name__)
MAX_WEBHOOK_BODY = 1_000_000


def _json_response(start_response: Callable[..., Any], status: str, payload: dict[str, Any]) -> list[bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    start_response(status, [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
    return [body]


def create_application(
    verify_token: str | None = None,
    app_secret: str | None = None,
    service: LeadAutomationService | None = None,
):
    settings = Settings.from_env()
    expected_verify_token = settings.verify_token if verify_token is None else verify_token
    expected_app_secret = settings.app_secret if app_secret is None else app_secret
    automation = service or build_service(settings)

    def application(environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "")
        request_id = environ.get("HTTP_X_REQUEST_ID") or uuid.uuid4().hex[:12]
        log_event(logger, "http_request_received", request_id=request_id, method=method, path=path)
        if method in {"GET", "HEAD"} and path in {"/healthz", "/health"}:
            result = {"ok": True, "service": "sanacore-instagram-bot"}
            if method == "HEAD":
                body = json.dumps(result).encode("utf-8")
                start_response("200 OK", [("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
                return [b""]
            return _json_response(start_response, "200 OK", result)
        if path not in {"/webhook/instagram", "/instagram/webhook", "/instagram"}:
            return _json_response(start_response, "404 Not Found", {"ok": False, "error": "not_found"})
        if method == "GET":
            query = parse_qs(environ.get("QUERY_STRING", ""))
            mode = query.get("hub.mode", [""])[0]
            token = query.get("hub.verify_token", [""])[0]
            challenge = query.get("hub.challenge", [""])[0]
            if mode != "subscribe" or not expected_verify_token or token != expected_verify_token:
                log_event(
                    logger,
                    "webhook_verification_failed",
                    level=logging.WARNING,
                    request_id=request_id,
                    query_keys=sorted(query.keys()),
                    mode=mode or None,
                    has_verify_token=bool(token),
                    verify_token_matches=bool(token and token == expected_verify_token),
                    has_challenge=bool(challenge),
                )
                return _json_response(start_response, "403 Forbidden", {"ok": False, "error": "verification_failed"})
            log_event(
                logger,
                "webhook_verification_succeeded",
                request_id=request_id,
                query_keys=sorted(query.keys()),
            )
            body = challenge.encode("utf-8")
            start_response("200 OK", [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body)))])
            return [body]
        if method != "POST":
            return _json_response(start_response, "405 Method Not Allowed", {"ok": False, "error": "method_not_allowed"})

        try:
            content_length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            return _json_response(start_response, "400 Bad Request", {"ok": False, "error": "invalid_content_length"})
        if content_length <= 0 or content_length > MAX_WEBHOOK_BODY:
            return _json_response(start_response, "413 Request Entity Too Large", {"ok": False, "error": "invalid_body_size"})
        raw_body = environ["wsgi.input"].read(content_length)
        signature = environ.get("HTTP_X_HUB_SIGNATURE_256")
        logger.info("webhook_received path=%s bytes=%d signature_present=%s", path, content_length, bool(signature))
        if not verify_meta_signature(raw_body, signature, expected_app_secret):
            log_event(logger, "webhook_signature_rejected", level=logging.WARNING, request_id=request_id)
            return _json_response(start_response, "403 Forbidden", {"ok": False, "error": "invalid_signature"})
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _json_response(start_response, "400 Bad Request", {"ok": False, "error": "invalid_json"})
        if not isinstance(payload, dict):
            return _json_response(start_response, "400 Bad Request", {"ok": False, "error": "invalid_payload"})
        try:
            result = automation.process_payload(payload, request_id=request_id)
        except Exception:
            logger.exception("webhook_processing_failed")
            log_event(logger, "webhook_processing_failed", level=logging.ERROR, request_id=request_id)
            return _json_response(start_response, "500 Internal Server Error", {"ok": False, "error": "processing_failed"})
        return _json_response(start_response, "200 OK", {"ok": True, **result})

    return application
