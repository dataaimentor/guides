"""Safety tests for the workflow self-healing agent."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import self_heal  # noqa: E402


class SelfHealSafetyTest(unittest.TestCase):
    def test_only_confident_code_defects_are_patchable(self):
        self.assertTrue(self_heal.patch_is_eligible({
            "category": "code_bug", "confidence": 0.9, "patch_required": True,
        }))
        for diagnosis in (
            {"category": "rate_limit", "confidence": 1.0, "patch_required": True},
            {"category": "code_bug", "confidence": 0.7, "patch_required": True},
            {"category": "code_bug", "confidence": 0.99, "patch_required": False},
        ):
            self.assertFalse(self_heal.patch_is_eligible(diagnosis))

    def test_patch_path_guard_accepts_only_allowlisted_paths(self):
        diff = (
            "--- a/src/generate.py\n+++ b/src/generate.py\n"
            "@@ -1 +1 @@\n-old\n+new\n"
        )
        self.assertEqual(self_heal.patch_paths(diff), {"src/generate.py"})

    def test_patch_path_guard_rejects_workflow_and_traversal(self):
        for path in (".github/workflows/instagram-morning.yml", "../../secrets.txt"):
            diff = f"--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-a\n+b\n"
            with self.subTest(path=path), self.assertRaises(RuntimeError):
                self_heal.patch_paths(diff)

    def test_patch_path_guard_rejects_binary_and_rename_changes(self):
        with self.assertRaises(RuntimeError):
            self_heal.patch_paths("GIT binary patch\n")
        with self.assertRaises(RuntimeError):
            self_heal.patch_paths("rename from src/generate.py\nrename to src/llm_router.py\n")

    def test_deterministic_diagnosis_identifies_quota_and_never_patches(self):
        result = self_heal.deterministic_diagnosis(
            "HTTP 429 resource_exhausted: rate limit exceeded"
        )
        self.assertEqual(result["category"], "rate_limit")
        self.assertFalse(result["patch_required"])

    def test_deterministic_diagnosis_identifies_render_overflow(self):
        result = self_heal.deterministic_diagnosis(
            "ValueError: section does not fit on one page"
        )
        self.assertEqual(result["category"], "rendering")
        self.assertFalse(result["patch_required"])

    def test_redaction_removes_secret_values_and_bearer_tokens(self):
        with mock.patch.dict(os.environ, {"GROQ_API_KEY": "test-secret-key-12345"}, clear=True):
            value = self_heal.redact(
                "GROQ_API_KEY=test-secret-key-12345 Authorization: Bearer abcdefghijklmnop"
            )
        self.assertNotIn("test-secret-key-12345", value)
        self.assertNotIn("abcdefghijklmnop", value)


if __name__ == "__main__":
    unittest.main()
