"""Tests for retryable owned timer cleanup."""

from __future__ import annotations

import unittest

from ui.lifecycle.owned_timer_registry import OwnedTimerRegistry


class FakeTimer:
    def __init__(self, *, fail_stops: int = 0) -> None:
        self.fail_stops = fail_stops
        self.stop_calls = 0

    def stop(self) -> None:
        self.stop_calls += 1
        if self.fail_stops:
            self.fail_stops -= 1
            raise RuntimeError("timer stop failed")


class OwnedTimerRegistryTests(unittest.TestCase):
    def test_failed_timer_stop_remains_registered_for_retry(self):
        registry = OwnedTimerRegistry()
        timer = FakeTimer(fail_stops=1)
        registry.register(timer)

        with self.assertRaisesRegex(ExceptionGroup, "failed to stop"):
            registry.stop_all()

        self.assertEqual(registry.pending_count, 1)
        self.assertEqual(timer.stop_calls, 1)

        registry.stop_all()
        self.assertEqual(registry.pending_count, 0)
        self.assertEqual(timer.stop_calls, 2)

    def test_stop_all_attempts_every_timer_and_retains_only_failures(self):
        registry = OwnedTimerRegistry()
        failing = FakeTimer(fail_stops=1)
        succeeding = FakeTimer()
        registry.register(failing)
        registry.register(succeeding)

        with self.assertRaises(ExceptionGroup):
            registry.stop_all()

        self.assertEqual(failing.stop_calls, 1)
        self.assertEqual(succeeding.stop_calls, 1)
        self.assertEqual(registry.pending_count, 1)

        registry.stop_all()
        self.assertEqual(failing.stop_calls, 2)
        self.assertEqual(succeeding.stop_calls, 1)
        self.assertEqual(registry.pending_count, 0)

    def test_register_is_identity_deduplicated_and_discard_is_safe(self):
        registry = OwnedTimerRegistry()
        timer = FakeTimer()
        registry.register(timer)
        registry.register(timer)
        self.assertEqual(registry.pending_count, 1)
        registry.discard(timer)
        registry.discard(timer)
        self.assertEqual(registry.pending_count, 0)

    def test_register_rejects_objects_without_stop(self):
        with self.assertRaisesRegex(TypeError, "must expose stop"):
            OwnedTimerRegistry().register(object())


if __name__ == "__main__":
    unittest.main()
