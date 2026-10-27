import unittest

from sanacore_bot.service import LeadAutomationService
from sanacore_bot.storage import SQLiteLeadStore


def webhook(message_id: str, text: str, sender: str = "ig-user-1") -> dict:
    return {
        "object": "instagram",
        "entry": [{
            "id": "ig-business-1",
            "time": 1700000000000,
            "messaging": [{
                "sender": {"id": sender},
                "recipient": {"id": "ig-business-1"},
                "timestamp": 1700000000000,
                "message": {"mid": message_id, "text": text},
            }],
        }],
    }


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteLeadStore(":memory:")
        self.sent = []
        self.notifications = []
        self.service = LeadAutomationService(
            self.store,
            messenger=lambda recipient_id, text: self.sent.append((recipient_id, text)),
            notifier=lambda payload: self.notifications.append(payload),
        )

    def tearDown(self):
        self.store.close()

    def test_store_starts_with_language_choice_and_notifies_admin(self):
        result = self.service.process_payload(webhook("m-1", "STORE"))
        self.assertEqual(result["processed"], 1)
        self.assertEqual(result["duplicates"], 0)
        self.assertEqual(len(self.sent), 1)
        self.assertIn("English", self.sent[0][1])
        self.assertIn("Қазақша", self.sent[0][1])
        self.assertEqual(len(self.notifications), 1)
        self.assertEqual(self.store.get_lead("ig-user-1").status, "new")

    def test_duplicate_meta_delivery_is_idempotent(self):
        self.service.process_payload(webhook("m-duplicate", "STORE"))
        result = self.service.process_payload(webhook("m-duplicate", "STORE"))
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(result["duplicates"], 1)

    def test_collects_kazakh_lead_fields_and_marks_in_progress(self):
        messages = [
            ("m-2", "STORE KK"),
            ("m-3", "Aruzhan"),
            ("m-4", "Онлайн киім дүкені"),
            ("m-5", "https://example.kz"),
            ("m-6", "Жылдамырақ дүкен керек"),
        ]
        for message_id, text in messages:
            self.service.process_payload(webhook(message_id, text))

        lead = self.store.get_lead("ig-user-1")
        self.assertEqual(lead.language, "kk")
        self.assertEqual(lead.name, "Aruzhan")
        self.assertEqual(lead.niche, "Онлайн киім дүкені")
        self.assertEqual(lead.website, "https://example.kz")
        self.assertEqual(lead.main_need, "Жылдамырақ дүкен керек")
        self.assertEqual(lead.status, "in_progress")
        self.assertIn("байланысады", self.sent[-1][1])

    def test_safe_handling_of_untrusted_message_text(self):
        self.service.process_payload(webhook("m-7", "STORE EN"))
        self.service.process_payload(webhook("m-8", "<script>alert(1)</script>"))
        lead = self.store.get_lead("ig-user-1")
        self.assertEqual(lead.name, "<script>alert(1)</script>")
        self.assertIsInstance(lead.name, str)

    def test_malformed_message_shapes_are_ignored(self):
        result = self.service.process_payload({"object": "instagram", "entry": [{"messaging": [{"message": "not-an-object"}]}]})
        self.assertEqual(result, {"processed": 0, "duplicates": 0})


if __name__ == "__main__":
    unittest.main()
