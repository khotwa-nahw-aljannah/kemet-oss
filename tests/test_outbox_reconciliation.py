from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from app.delivery_reconciliation import DeliveryReconciliation
from app.outbox_repository import OutboxConflict


class FakeMappings:
    def __init__(self, row=None, rows=None):
        self._row = row
        self._rows = rows or []

    def first(self):
        return self._row

    def all(self):
        return self._rows


class FakeResult:
    def __init__(self, row=None, rows=None, scalar_value=None):
        self._row = row
        self._rows = rows or []
        self._scalar_value = scalar_value

    @property
    def mappings(self):
        return lambda: FakeMappings(self._row, self._rows)

    def first(self):
        return self._row

    def scalar(self):
        return self._scalar_value


class FakeSession:
    def __init__(self, *, safety_locked=False, message=None, events=None):
        self.safety_locked = safety_locked
        self.message = message or {}
        self.events = events or []
        self.executed = []

    async def execute(self, statement, params=None):
        sql = str(statement)
        self.executed.append((sql, params or {}))

        if "FROM kemet_delivery_safety" in sql:
            return FakeResult(row=(self.safety_locked,))

        if "FROM kemet_connector_outbox" in sql:
            return FakeResult(row=self.message)

        if "FROM kemet_delivery_events" in sql:
            return FakeResult(rows=self.events)

        return FakeResult()


class FakeWhatsAppStatus:
    def __init__(self, response):
        self.response = response
        self.calls = []

    async def get_message_status(self, *, provider_message_id):
        self.calls.append(provider_message_id)
        return self.response


class FakeTelegramStatus:
    async def get_message_status(self, **kwargs):
        raise AssertionError("Telegram status lookup must not be assumed available.")


def make_message(provider="whatsapp"):
    return {
        "id": uuid4(),
        "owner_id": uuid4(),
        "provider": provider,
        "provider_message_id": "wamid.test-123" if provider == "whatsapp" else None,
        "status": "uncertain",
        "delivery_outcome": "uncertain",
    }


class OutboxReconciliationTests(unittest.IsolatedAsyncioTestCase):
    async def test_uncertain_message_is_never_automatically_resent(self):
        message = make_message()
        session = FakeSession(message=message)
        whatsapp = FakeWhatsAppStatus({
            "provider_message_id": message["provider_message_id"],
            "status": "processing",
        })

        service = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=whatsapp,
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=[]),
        ), patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "unknown")
        self.assertFalse(result["resend"])
        self.assertEqual(whatsapp.calls, [message["provider_message_id"]])

    async def test_telegram_without_persisted_evidence_stays_unknown(self):
        message = make_message(provider="telegram")
        session = FakeSession(message=message)
        service = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus({}),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=[]),
        ), patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "unknown")
        self.assertFalse(result["resend"])

    async def test_whatsapp_delivered_confirms_delivery(self):
        message = make_message()
        session = FakeSession(message=message)
        response = {
            "provider_message_id": message["provider_message_id"],
            "status": "delivered",
            "timestamp": "2026-12-05T00:00:00Z",
        }
        service = DeliveryReconciliation(
            session,
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus(response),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=[]),
        ), patch.object(
            service,
            "_apply_confirmed",
            new=AsyncMock(return_value="delivered"),
        ) as apply, patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "delivered")
        self.assertFalse(result["resend"])
        apply.assert_awaited_once()

    async def test_whatsapp_failed_is_recorded_without_resend(self):
        message = make_message()
        response = {
            "provider_message_id": message["provider_message_id"],
            "status": "failed",
            "error_code": "131026",
        }
        service = DeliveryReconciliation(
            FakeSession(message=message),
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus(response),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=[]),
        ), patch.object(
            service,
            "_apply_confirmed",
            new=AsyncMock(return_value="failed"),
        ) as apply, patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "failed")
        self.assertFalse(result["resend"])
        apply.assert_awaited_once()

    async def test_conflicting_persisted_evidence_goes_to_manual_review(self):
        message = make_message()
        events = [
            {"event_type": "sent"},
            {"event_type": "failed"},
        ]
        service = DeliveryReconciliation(
            FakeSession(message=message),
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus({}),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=events),
        ), patch.object(
            service.repo,
            "mark_manual_review",
            new=AsyncMock(),
        ) as manual, patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "manual_review")
        manual.assert_awaited_once()

    async def test_final_safety_lock_blocks_reconciliation(self):
        message = make_message()
        service = DeliveryReconciliation(
            FakeSession(safety_locked=True, message=message),
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus({}),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": True, "reason": "incident"}),
        ):
            with self.assertRaises(OutboxConflict):
                await service.reconcile(message["id"])

    async def test_provider_message_id_mismatch_requires_manual_review(self):
        message = make_message()
        response = {
            "provider_message_id": "wamid.different",
            "status": "delivered",
        }
        service = DeliveryReconciliation(
            FakeSession(message=message),
            telegram_status_client=FakeTelegramStatus(),
            whatsapp_status_client=FakeWhatsAppStatus(response),
        )

        with patch.object(
            service.repo,
            "get_safety_lock",
            new=AsyncMock(return_value={"locked": False}),
        ), patch.object(
            service,
            "_get_message",
            new=AsyncMock(return_value=message),
        ), patch.object(
            service,
            "_get_prior_evidence",
            new=AsyncMock(return_value=[]),
        ), patch.object(
            service.repo,
            "mark_manual_review",
            new=AsyncMock(),
        ) as manual, patch.object(
            service,
            "_record_reconciliation",
            new=AsyncMock(),
        ):
            result = await service.reconcile(message["id"])

        self.assertEqual(result["result"], "manual_review")
        manual.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()