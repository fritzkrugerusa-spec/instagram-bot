import unittest

from sanacore_bot.domain import (
    LeadStatus,
    Locale,
    matches_keyword,
    normalize_inbound_text,
    requested_locale,
    sanitize_for_storage,
    transition_status,
)


class DomainTests(unittest.TestCase):
    def test_store_keyword_is_case_and_unicode_normalized(self):
        self.assertTrue(matches_keyword("  store  "))
        self.assertTrue(matches_keyword("ＳＴＯＲＥ please"))
        self.assertFalse(matches_keyword("storefront"))

    def test_locale_selection_supports_english_kazakh_and_russian(self):
        self.assertEqual(requested_locale("1"), Locale.EN)
        self.assertEqual(requested_locale("Қазақша"), Locale.KK)
        self.assertEqual(requested_locale("русский"), Locale.RU)

    def test_untrusted_text_is_bounded_and_control_characters_are_removed(self):
        value = sanitize_for_storage("hello\x00\x07" + "x" * 3000)
        self.assertNotIn("\x00", value)
        self.assertNotIn("\x07", value)
        self.assertEqual(len(value), 2000)
        self.assertEqual(normalize_inbound_text("  Store\n"), "STORE")

    def test_status_transitions_are_explicit(self):
        self.assertEqual(transition_status(LeadStatus.NEW, LeadStatus.IN_PROGRESS), LeadStatus.IN_PROGRESS)
        self.assertEqual(transition_status(LeadStatus.IN_PROGRESS, LeadStatus.CLOSED), LeadStatus.CLOSED)
        with self.assertRaises(ValueError):
            transition_status(LeadStatus.CLOSED, LeadStatus.IN_PROGRESS)


if __name__ == "__main__":
    unittest.main()
