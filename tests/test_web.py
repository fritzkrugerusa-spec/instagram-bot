import hashlib
import hmac
import json
import unittest

from sanacore_bot.web import create_application


class WebTests(unittest.TestCase):
    def setUp(self):
        self.application = create_application(
            verify_token="verify-me",
            app_secret="app-secret",
            service=None,
        )

    def request(self, method, path, body=b"", headers=None):
        captured = {}
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": __import__("io").BytesIO(body),
            "HTTP_X_HUB_SIGNATURE_256": (headers or {}).get("X-Hub-Signature-256", ""),
        }

        def start_response(status, response_headers):
            captured["status"] = status
            captured["headers"] = response_headers

        response = b"".join(self.application(environ, start_response))
        return captured["status"], response

    def test_meta_verification_returns_challenge(self):
        self.application = create_application("verify-me", "app-secret", service=None)
        self.application.query_verification = lambda query: None
        # WSGI query parameters are checked in the application itself.
        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/webhook/instagram",
            "QUERY_STRING": "hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=abc123",
            "CONTENT_LENGTH": "0",
            "wsgi.input": __import__("io").BytesIO(),
        }
        result = {}
        body = b"".join(self.application(environ, lambda status, headers: result.update(status=status)))
        self.assertEqual(result["status"], "200 OK")
        self.assertEqual(body, b"abc123")

    def test_legacy_instagram_path_is_accepted_for_meta_verification(self):
        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/instagram",
            "QUERY_STRING": "hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=legacy123",
            "CONTENT_LENGTH": "0",
            "wsgi.input": __import__("io").BytesIO(),
        }
        result = {}
        body = b"".join(self.application(environ, lambda status, headers: result.update(status=status)))
        self.assertEqual(result["status"], "200 OK")
        self.assertEqual(body, b"legacy123")

    def test_verification_failure_does_not_echo_the_verify_token(self):
        environ = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/webhook/instagram",
            "QUERY_STRING": "hub.mode=subscribe&hub.verify_token=wrong-secret&hub.challenge=abc",
            "CONTENT_LENGTH": "0",
            "wsgi.input": __import__("io").BytesIO(),
        }
        result = {}
        body = b"".join(self.application(environ, lambda status, headers: result.update(status=status)))
        self.assertEqual(result["status"], "403 Forbidden")
        self.assertNotIn(b"wrong-secret", body)

    def test_post_rejects_invalid_signature(self):
        payload = json.dumps({"object": "instagram"}).encode()
        status, _ = self.request("POST", "/webhook/instagram", payload, {"X-Hub-Signature-256": "sha256=bad"})
        self.assertEqual(status, "403 Forbidden")

    def test_post_accepts_valid_signature(self):
        payload = json.dumps({"object": "instagram", "entry": []}).encode()
        digest = hmac.new(b"app-secret", payload, hashlib.sha256).hexdigest()
        status, body = self.request("POST", "/webhook/instagram", payload, {"X-Hub-Signature-256": f"sha256={digest}"})
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body), {"ok": True, "processed": 0, "duplicates": 0})

    def test_health_supports_get_head_and_legacy_health_path(self):
        status, body = self.request("HEAD", "/healthz")
        self.assertEqual(status, "200 OK")
        self.assertEqual(body, b"")
        status, body = self.request("GET", "/health")
        self.assertEqual(status, "200 OK")
        self.assertIn(b"sanacore-instagram-bot", body)


if __name__ == "__main__":
    unittest.main()
