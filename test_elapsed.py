import unittest

from elapsed import format_elapsed


class FormatElapsedTests(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(format_elapsed(0), "00:00")

    def test_minutes_and_seconds(self):
        self.assertEqual(format_elapsed(65), "01:05")

    def test_last_second_before_hour(self):
        self.assertEqual(format_elapsed(3599), "59:59")

    def test_exact_hour(self):
        self.assertEqual(format_elapsed(3600), "01:00:00")

    def test_first_second_after_hour(self):
        self.assertEqual(format_elapsed(3601), "01:00:01")

    def test_hours_minutes_and_seconds(self):
        self.assertEqual(format_elapsed(3661), "01:01:01")

    def test_hours_do_not_wrap_at_midnight(self):
        self.assertEqual(format_elapsed(86400), "24:00:00")

    def test_three_digit_hours(self):
        self.assertEqual(format_elapsed(360061), "100:01:01")

    def test_negative_seconds(self):
        with self.assertRaises(ValueError) as error:
            format_elapsed(-1)
        self.assertEqual(str(error.exception), "seconds must be non-negative")

    def test_last_second_before_minute(self):
        self.assertEqual(format_elapsed(59), "00:59")

    def test_exact_minute(self):
        self.assertEqual(format_elapsed(60), "01:00")

    def test_last_second_before_three_digit_hours(self):
        self.assertEqual(format_elapsed(359999), "99:59:59")
