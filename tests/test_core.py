import os
import tempfile
import unittest

from fastapi import HTTPException

from app import accounts, config, mcp_client, model_registry, store


class MaxAICoreTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.old_db = config.DATABASE_PATH
        self.old_secret = config.AUTH_SECRET
        config.DATABASE_PATH = os.path.join(self.tempdir.name, "test.sqlite3")
        config.AUTH_SECRET = "test-secret-for-max-ai-unit-tests-32"
        store.init_db()

    def tearDown(self):
        config.DATABASE_PATH = self.old_db
        config.AUTH_SECRET = self.old_secret
        self.tempdir.cleanup()

    def test_knowledge_search_supports_cyrillic(self):
        store.add_knowledge_document(
            "География России",
            "Москва является столицей России и крупнейшим городом страны.",
            "unit-test",
            content_hash="geo-test",
        )
        results = store.search_knowledge("столица России")
        self.assertTrue(results)
        self.assertIn("Москва", results[0]["chunk_text"])

    def test_knowledge_duplicate_is_not_indexed_twice(self):
        first = store.add_knowledge_document("Тест", "Уникальный документ для проверки.", content_hash="same-hash")
        second = store.add_knowledge_document("Дубликат", "Уникальный документ для проверки.", content_hash="same-hash")
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["id"], second["id"])

    def test_registration_login_and_email_verification(self):
        created = accounts.register("tester@example.com", "Strong-test-password-42")
        session = accounts.issue_session(created["user"]["id"], created["user"]["email"])
        verified = accounts.verify_token(session["access_token"])
        self.assertEqual(verified["email"], "tester@example.com")
        login = accounts.login("tester@example.com", "Strong-test-password-42")
        self.assertEqual(login["user"]["id"], created["user"]["id"])
        verified_result = accounts.verify_email(created["verification_token"])
        verified_user = accounts.verify_token(verified_result["access_token"])
        self.assertTrue(verified_user["email_verified"])

    def test_model_profiles_are_registered(self):
        models = model_registry.available_models()
        self.assertEqual(
            {item["id"] for item in models},
            {"max-chat", "max-code", "max-reasoner", "max-writer", "max-fast"},
        )
        self.assertEqual(model_registry.get_model("max-code")["id"], "max-code")

    def test_mcp_rejects_non_https_endpoint(self):
        with self.assertRaises(ValueError):
            mcp_client._validate_url("http://127.0.0.1:8000/mcp")

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(KeyError):
            model_registry.get_model("not-a-real-model")


if __name__ == "__main__":
    unittest.main()
