import unittest

from scripts.check_local_ai_hardware import classify_hardware_headroom


class HardwareHeadroomTests(unittest.TestCase):
    def test_ready_means_only_read_only_diagnostic(self):
        self.assertEqual(
            classify_hardware_headroom(8, 40, True),
            "READ_ONLY_DIAGNOSTIC_READY",
        )

    def test_insufficient_available_ram_holds(self):
        self.assertEqual(
            classify_hardware_headroom(7.99, 100, True),
            "HOLD_FOR_MORE_HEADROOM",
        )

    def test_insufficient_disk_holds(self):
        self.assertEqual(
            classify_hardware_headroom(12, 39.99, True),
            "HOLD_FOR_MORE_HEADROOM",
        )

    def test_missing_nvidia_tools_holds(self):
        self.assertEqual(
            classify_hardware_headroom(12, 100, False),
            "HOLD_FOR_MORE_HEADROOM",
        )

    def test_missing_measurement_is_incomplete(self):
        self.assertEqual(
            classify_hardware_headroom(None, 100, True),
            "INCOMPLETE_DIAGNOSTIC",
        )


if __name__ == "__main__":
    unittest.main()
