from __future__ import annotations

import urllib.error
import unittest

from scripts.enforce_branch_name import enforce_created_ref, valid_branch_name


class BranchNameValidationTests(unittest.TestCase):
    def test_accepts_only_issue_linked_primary_and_recovery_names(self):
        for branch in (
            "main",
            "feat/issue-123",
            "fix/issue-456-recovery-1",
            "docs/issue-1005",
            "chore/issue-12",
            "test/issue-13",
        ):
            with self.subTest(branch=branch):
                self.assertTrue(valid_branch_name(branch))
        for branch in (
            "feature/add-login",
            "docs/issue-1005-automatic-rollout",
            "feat/issue-0",
            "feat/issue-123-recovery-0",
            "feat/issue-123-recovery-1-extra",
            "main/issue-123",
        ):
            with self.subTest(branch=branch):
                self.assertFalse(valid_branch_name(branch))

    def test_tags_are_ignored(self):
        self.assertEqual(
            enforce_created_ref(
                {"ref_type": "tag", "ref": "v1.0.0", "repository": {"default_branch": "main"}},
                "owner/repo",
                "token",
            ),
            0,
        )

    def test_valid_branch_is_kept_without_ref_mutation(self):
        calls = []
        def request_fn(method, path, repository, token):
            calls.append((method, path, repository, token))
            raise AssertionError("valid branches must not be mutated or queried")
        event = {
            "ref_type": "branch",
            "ref": "feat/issue-123",
            "after": "a" * 40,
            "repository": {"default_branch": "main"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 0)
        self.assertEqual(calls, [])

    def test_invalid_branch_is_reported_without_ref_mutation(self):
        branch = "docs/issue-1005-automatic-rollout"
        calls = []
        def request_fn(method, path, repository, token):
            calls.append((method, path, repository, token))
            self.assertEqual(method, "GET")
            return {"ref": f"refs/heads/{branch}", "object": {"sha": "a" * 40}}
        event = {
            "ref_type": "branch",
            "ref": branch,
            "after": "a" * 40,
            "repository": {"default_branch": "main"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 1)
        self.assertEqual(calls, [("GET", f"git/ref/heads/{branch}", "owner/repo", "token")])

    def test_invalid_branch_disappearing_before_readback_fails_closed(self):
        branch = "docs/issue-1005-automatic-rollout"
        calls = []
        def request_fn(method, path, repository, token):
            calls.append((method, path, repository, token))
            raise urllib.error.HTTPError("https://api.github.com", 404, "Not Found", {}, None)
        event = {
            "ref_type": "branch",
            "ref": branch,
            "after": "a" * 40,
            "repository": {"default_branch": "main"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 2)
        self.assertEqual(calls, [("GET", f"git/ref/heads/{branch}", "owner/repo", "token")])

    def test_invalid_branch_readback_with_any_full_sha_reports_violation(self):
        branch = "docs/issue-1005-automatic-rollout"
        calls = []
        def request_fn(method, path, repository, token):
            calls.append((method, path, repository, token))
            return {"ref": f"refs/heads/{branch}", "object": {"sha": "b" * 40}}
        event = {
            "ref_type": "branch",
            "ref": branch,
            "after": "a" * 40,
            "repository": {"default_branch": "main"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 1)
        self.assertEqual(calls, [("GET", f"git/ref/heads/{branch}", "owner/repo", "token")])

    def test_invalid_default_branch_fails_closed_without_mutation(self):
        calls = []
        def request_fn(method, path, repository, token):
            calls.append((method, path, repository, token))
            raise AssertionError("the default branch must never be mutated")
        event = {
            "ref_type": "branch",
            "ref": "master",
            "after": "a" * 40,
            "repository": {"default_branch": "master"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 2)
        self.assertEqual(calls, [])

    def test_invalid_branch_never_uses_a_write_method(self):
        branch = "docs/issue-1005-automatic-rollout"
        calls = []
        def request_fn(method, path, repository, token):
            calls.append(method)
            if method != "GET":
                raise AssertionError(f"unexpected ref mutation method: {method}")
            return {"ref": f"refs/heads/{branch}", "object": {"sha": "a" * 40}}
        event = {
            "ref_type": "branch",
            "ref": branch,
            "after": "a" * 40,
            "repository": {"default_branch": "main"},
        }
        self.assertEqual(enforce_created_ref(event, "owner/repo", "token", request_fn), 1)
        self.assertEqual(calls, ["GET"])


if __name__ == "__main__":
    unittest.main()
