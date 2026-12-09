import unittest
from collections import Counter

from resolve_ai.monitoring import DistributionMonitor, jensen_shannon
from resolve_ai.recovery import RecoveryController, State


class MonitoringRecoveryTests(unittest.TestCase):
    def test_distribution_alarm_needs_support_and_persistence(self):
        monitor = DistributionMonitor(Counter(a=50, b=50), threshold=0.2, min_current=10, persistence=2)
        self.assertEqual(monitor.observe(Counter(a=2))["status"], "INSUFFICIENT_SUPPORT")
        self.assertEqual(monitor.observe(Counter(a=20))["status"], "WATCH")
        self.assertEqual(monitor.observe(Counter(a=20))["status"], "DISTRIBUTION_ALARM")
        self.assertEqual(monitor.observe(Counter(a=10, b=10))["status"], "NORMAL")
        self.assertEqual(jensen_shannon(Counter(a=1), Counter(a=1)), 0)

    def test_fallback_requires_validation_and_audits_version(self):
        controller = RecoveryController("index-v2")
        controller.warn("index unavailable")
        controller.degrade("query failure")
        event = controller.try_fallback("index-v1", lambda candidate: candidate == "index-v1")
        self.assertEqual(controller.state, State.MONITORING)
        self.assertEqual(controller.active_version, "index-v1")
        self.assertEqual(event["previous_version"], "index-v2")
        self.assertEqual(controller.rollback("index-v2", lambda _: False)["action"], "rollback_rejected")
        self.assertEqual(controller.active_version, "index-v1")


if __name__ == "__main__":
    unittest.main()
