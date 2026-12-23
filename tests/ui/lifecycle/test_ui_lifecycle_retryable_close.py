"""Regression coverage for retryable presentation lifecycle teardown."""

from __future__ import annotations

import unittest

from ui.lifecycle.ui_lifecycle import UILifecycle, UILifecyclePhase


class UILifecycleRetryableCloseTests(unittest.TestCase):
    def test_failed_document_close_is_retried_without_repeating_completed_stages(self):
        calls = {"document": 0, "workspace": 0, "cleanup": 0}

        def close_document():
            calls["document"] += 1
            if calls["document"] == 1:
                raise RuntimeError("document close failed")

        def teardown_workspace():
            calls["workspace"] += 1

        def cleanup():
            calls["cleanup"] += 1

        lifecycle = UILifecycle(
            document_close=close_document,
            workspace_teardown=teardown_workspace,
            cleanup=cleanup,
        )
        lifecycle.start()
        lifecycle.activate_document()

        with self.assertRaisesRegex(RuntimeError, "document close failed"):
            lifecycle.close()

        self.assertEqual(lifecycle.phase, UILifecyclePhase.CLOSING)
        self.assertFalse(lifecycle.closed)
        # A failed document close must not tear down the workspace or its UI.
        self.assertEqual(calls, {"document": 1, "workspace": 0, "cleanup": 0})

        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, {"document": 2, "workspace": 1, "cleanup": 1})

    def test_failed_workspace_teardown_is_retried_but_cleanup_is_not_repeated(self):
        calls = {"workspace": 0, "cleanup": 0}

        def teardown_workspace():
            calls["workspace"] += 1
            if calls["workspace"] == 1:
                raise RuntimeError("workspace teardown failed")

        def cleanup():
            calls["cleanup"] += 1

        lifecycle = UILifecycle(
            workspace_teardown=teardown_workspace,
            cleanup=cleanup,
        )
        lifecycle.start()

        with self.assertRaisesRegex(RuntimeError, "workspace teardown failed"):
            lifecycle.close()

        self.assertEqual(lifecycle.phase, UILifecyclePhase.CLOSING)
        self.assertFalse(lifecycle.closed)
        self.assertEqual(calls, {"workspace": 1, "cleanup": 0})

        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, {"workspace": 2, "cleanup": 1})

    def test_workspace_failure_blocks_dependent_presentation_cleanup(self):
        calls = []

        def teardown_workspace():
            calls.append("workspace")
            if calls.count("workspace") == 1:
                raise RuntimeError("workspace teardown failed")

        def cleanup():
            calls.append("cleanup")

        lifecycle = UILifecycle(
            workspace_teardown=teardown_workspace,
            cleanup=cleanup,
        )
        lifecycle.start()

        with self.assertRaisesRegex(RuntimeError, "workspace teardown failed"):
            lifecycle.close()

        self.assertEqual(calls, ["workspace"])
        self.assertFalse(lifecycle.closed)

        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, ["workspace", "workspace", "cleanup"])

    def test_cleanup_failure_is_retried_without_repeating_completed_stages(self):
        calls = {"document": 0, "workspace": 0, "cleanup": 0}

        def close_document():
            calls["document"] += 1

        def teardown_workspace():
            calls["workspace"] += 1

        def cleanup():
            calls["cleanup"] += 1
            if calls["cleanup"] == 1:
                raise RuntimeError("presentation cleanup failed")

        lifecycle = UILifecycle(
            document_close=close_document,
            workspace_teardown=teardown_workspace,
            cleanup=cleanup,
        )
        lifecycle.start()
        lifecycle.activate_document()

        with self.assertRaisesRegex(RuntimeError, "presentation cleanup failed"):
            lifecycle.close()

        self.assertEqual(lifecycle.phase, UILifecyclePhase.CLOSING)
        self.assertFalse(lifecycle.closed)
        self.assertEqual(calls, {"document": 1, "workspace": 1, "cleanup": 1})

        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, {"document": 1, "workspace": 1, "cleanup": 2})

    def test_close_without_start_still_releases_composed_owners(self):
        calls = []
        lifecycle = UILifecycle(
            workspace_teardown=lambda: calls.append("workspace"),
            cleanup=lambda: calls.append("cleanup"),
        )

        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, ["workspace", "cleanup"])
        self.assertEqual(lifecycle.close(), UILifecyclePhase.CLOSED)
        self.assertEqual(calls, ["workspace", "cleanup"])


if __name__ == "__main__":
    unittest.main()
