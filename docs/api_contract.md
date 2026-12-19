# KEMET Mobile PWA API Contract

Base path: `/api`

All endpoints require the existing KEMET authenticated-session dependency.
The API obtains the owner ID from the authenticated user. Clients must never
submit an owner ID as an authorization parameter.

All request and response bodies use JSON, except error responses.

## Shared conventions

- IDs are UUID strings.
- `conversation_id` is the trusted recipient UUID.
- A conversation represents one owner-scoped connector account and recipient.
- This release displays messages represented by `kemet_connector_outbox`.
- It does not claim to display inbound messages unless an inbound-message
  repository is added later.
- Message kinds use existing values: `text`, `template`.
- Status and delivery outcome values are returned from the database without
  translating them into new persisted states.
- The API does not send directly to Telegram or WhatsApp. It creates and
  approves outbox records for the existing worker.

## Message status fields

Every message object includes:

- `id`
- `conversation_id`
- `provider`
- `message_kind`
- `text`
- `status`
- `delivery_outcome`
- `provider_message_id`
- `created_at`
- `sent_at`

`status` is the existing outbox status.
`delivery_outcome` is the existing delivery outcome.

The UI may display:
- pending/approved/queued/sending: clock icon
- sent/terminal_sent: one or two ticks depending on delivery outcome
- delivered: double ticks
- read: colored double ticks
- failed: failure mark
- uncertain/manual_review: neutral warning indicator

These are presentation rules only. They do not create new database states.

## Error format

All API errors use:

{
  "error": {
    "code": "machine_readable_code",
    "message": "Human-readable explanation"
  }
}

Common status codes:

- `400`: invalid request
- `401`: missing or invalid authentication
- `403`: authenticated user is not permitted to access the resource
- `404`: resource does not exist for this owner
- `409`: state conflict, duplicate approval, or delivery safety conflict
- `422`: request validation error
- `500`: unexpected server error

## GET /api/health

Returns API availability.

Response 200:

{
  "ok": true,
  "service": "kemet-api"
}

## GET /api/conversations

Lists conversations based on the latest outbox message for each
trusted recipient belonging to the authenticated owner.

Query parameters:

- `limit`: optional integer, default 50, maximum 100
- `before`: optional ISO-8601 timestamp

Response 200:

{
  "items": [
    {
      "id": "recipient-uuid",
      "recipient_id": "recipient-uuid",
      "connector_account_id": "account-uuid",
      "provider": "whatsapp",
      "title": "Contact display name",
      "last_message": {
        "id": "outbox-uuid",
        "text": "Hello",
        "message_kind": "text",
        "status": "sent",
        "delivery_outcome": "sent",
        "provider_message_id": "provider-id",
        "created_at": "2026-12-05T10:00:00Z"
      },
      "updated_at": "2026-12-05T10:00:00Z"
    }
  ],
  "next_before": null
}

## GET /api/conversations/{conversation_id}/messages

Returns outbox messages for one trusted recipient.

Query parameters:

- `limit`: optional integer, default 50, maximum 100
- `before`: optional ISO-8601 timestamp

Response 200:

{
  "conversation_id": "recipient-uuid",
  "items": [
    {
      "id": "outbox-uuid",
      "conversation_id": "recipient-uuid",
      "provider": "whatsapp",
      "message_kind": "text",
      "text": "Hello",
      "status": "sent",
      "delivery_outcome": "delivered",
      "provider_message_id": "provider-id",
      "created_at": "2026-12-05T10:00:00Z",
      "sent_at": "2026-12-05T10:00:02Z"
    }
  ],
  "next_before": null
}

## POST /api/messages/drafts

Creates a draft message. It does not send the message.

Request:

{
  "connector_account_id": "account-uuid",
  "recipient_id": "recipient-uuid",
  "provider": "whatsapp",
  "message_kind": "text",
  "payload": {
    "text": "Hello"
  },
  "idempotency_key": "client-generated-unique-value"
}

For `text`, payload must contain a non-empty `text` string.
For `template`, payload must be the existing provider template payload.

Response 201:

{
  "id": "outbox-uuid",
  "status": "draft",
  "delivery_outcome": "pending",
  "payload_digest": "sha256-hex"
}

## POST /api/messages/{message_id}/approve

Approves a draft using its current payload digest.

Request:

{
  "expected_payload_digest": "sha256-hex"
}

Response 200:

{
  "id": "outbox-uuid",
  "status": "approved",
  "delivery_outcome": "pending"
}

Approval does not itself prove provider delivery. The existing outbox worker
performs delivery.

## POST /api/messages

Convenience endpoint for sending a text message.

Request:

{
  "connector_account_id": "account-uuid",
  "recipient_id": "recipient-uuid",
  "provider": "whatsapp",
  "text": "Hello",
  "idempotency_key": "client-generated-unique-value"
}

The endpoint creates a `text` draft and approves it. It does not bypass
the outbox worker or call a provider directly.

Response 202:

{
  "id": "outbox-uuid",
  "status": "approved",
  "delivery_outcome": "pending"
}

## GET /api/messages/{message_id}/delivery

Returns the current delivery state of one owner-owned outbox message.

Response 200:

{
  "id": "outbox-uuid",
  "status": "sent",
  "delivery_outcome": "delivered",
  "provider_message_id": "provider-id",
  "events": [
    {
      "event_type": "delivered",
      "provider_message_id": "provider-id",
      "occurred_at": "2026-12-05T10:00:03Z"
    }
  ]
}

## Security requirements

- Owner identity always comes from the existing authentication dependency.
- Every query is scoped by `owner_id`.
- Recipient/account ownership is enforced by `OutboxRepository`.
- The PWA never receives connector credentials.
- The PWA never receives vault ciphertext keys or plaintext vault data.
- No endpoint bypasses outbox approval, safety locks, or delivery reconciliation.
- No endpoint sends messages directly to a provider.

## Complete route inventory

Every route the application registers, read from the running app's OpenAPI
schema. Anything not on this list does not exist.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness; no database access |
| GET | `/health/ready` | Readiness; runs `SELECT 1` |
| GET | `/api/health` | Same liveness answer under the API prefix |
| POST | `/auth/register` | Create an account, set session and CSRF cookies |
| POST | `/auth/login` | Sign in |
| POST | `/auth/logout` | Sign out; requires the CSRF header |
| GET | `/auth/me` | Current user, or 401 |
| GET | `/account` | Account details for the signed-in owner |
| PATCH | `/account` | Update display name |
| POST | `/connectors` | Register a provider account (Telegram or WhatsApp) |
| GET | `/connectors` | List provider accounts |
| GET | `/connectors/{account_id}` | One provider account |
| PATCH | `/connectors/{account_id}/status` | active / disabled / revoked |
| DELETE | `/connectors/{account_id}` | Remove a provider account |
| POST | `/connectors/recipients` | Add a trusted recipient |
| POST | `/connectors/recipients/{recipient_id}/verify` | Mark the address verified |
| POST | `/connectors/recipients/{recipient_id}/consent` | WhatsApp opt-in / opt-out |
| POST | `/connectors/recipients/{recipient_id}/revoke` | Revoke the recipient |
| POST | `/api/messages/drafts` | Create a draft (`text` or `template`) |
| POST | `/api/messages/{message_id}/approve` | Approve a draft; binds the digest |
| POST | `/api/messages` | Create and approve a text message in one call |
| GET | `/api/conversations` | Conversation list with last message |
| GET | `/api/conversations/{conversation_id}/messages` | Outgoing messages |
| GET | `/api/messages/{message_id}/delivery` | Status and delivery events |
| POST | `/webhooks/telegram` | Telegram updates, secret-token checked |
| GET | `/webhooks/whatsapp` | Meta callback-URL verification handshake |
| POST | `/webhooks/whatsapp` | Meta status and inbound events, signature checked |

### Webhook verification details

`GET /webhooks/whatsapp` answers Meta's handshake: it requires
`hub.mode=subscribe` and `hub.verify_token` equal to `KEMET_META_VERIFY_TOKEN`,
then returns `hub.challenge` as plain text. It answers 503 when the verify
token is not configured, and 403 on a mismatch.

`POST /webhooks/whatsapp` requires `X-Hub-Signature-256` to be
`sha256=` plus the hex HMAC-SHA256 of the raw request body keyed with
`KEMET_META_APP_SECRET`. A missing or wrong signature returns 401 before
anything is written. Inbound messages from a verified recipient record that
recipient's opt-in and open the 24-hour service window.
