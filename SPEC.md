# SanaCore Instagram DM Bot — starter specification

## Objective

Provide a local, testable Python service for an official Instagram Professional account. When a person sends `STORE`, the service asks for a language, collects name, store niche, current website, and main need, sends a short confirmation, notifies an administrator, and stores a lead with status `new`, `in_progress`, or `closed`.

The default language is English. Kazakh (`kk`) and Russian (`ru`) templates are included and can be expanded without changing the webhook logic.

## Webhook contract

- `GET /webhook/instagram` and `GET /instagram/webhook`: Meta verification query `hub.mode`, `hub.verify_token`, `hub.challenge`; successful response is the raw challenge text. `/instagram` remains as a legacy-compatible alias.
- `POST /webhook/instagram` and `POST /instagram/webhook`: raw JSON body, `X-Hub-Signature-256: sha256=<hex>`, and an Instagram webhook payload with `object: "instagram"` and `entry[].messaging[].message`.
- Successful POST response: `{"ok": true, "processed": n, "duplicates": n}`.
- Errors use a generic JSON shape: `{"ok": false, "error": "..."}`; secrets, stack traces, and raw message text are not returned.

## Data model

`leads` stores the Instagram-scoped user id, locale, collection step, lead fields, opt-out state, status, and timestamps. `processed_messages` stores message ids for retry-safe idempotency. SQLite is the starter adapter; the service depends on a small store interface and can be replaced with PostgreSQL or another shared store before multi-instance deployment.

## Security and abuse controls

- Verify Meta's HMAC signature against the exact raw request bytes before parsing JSON.
- Bound the request body and inbound text length; remove control characters.
- Use parameterized SQLite statements.
- Never commit `.env`, access tokens, or app secrets.
- `STOP` opts a user out; `HELP` gives a short command hint.
- Do not log full inbound message text. Admin notifications contain lead fields only after collection.

## Scope boundary

This is a local starter. It does not claim that the Meta app is configured, reviewed, published, connected, or live. Without access-token variables it runs in dry-run mode and logs message lengths instead of calling Meta.
