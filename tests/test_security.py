import hashlib
import hmac
import unittest

from sanacore_bot.security import verify_meta_signature


class SignatureTests(unittest.TestCase):
    def test_accepts_valid_meta_signature_over_raw_body(self):
        body = b'{"object":"instagram"}'
        secret = "test-app-secret"
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_meta_signature(body, f"sha256={digest}", secret))

    def test_rejects_invalid_or_missing_signature(self):
        body = b'{"object":"instagram"}'
        self.assertFalse(verify_meta_signature(body, None, "test-app-secret"))
        self.assertFalse(verify_meta_signature(body, "sha1=abc", "test-app-secret"))
        self.assertFalse(verify_meta_signature(body, "sha256=abc", "test-app-secret"))


if __name__ == "__main__":
    unittest.main()
