import subprocess
import unittest
from pathlib import Path


class IssueTests(unittest.TestCase):
    entry = "issue.py"

    def assert_issue(self, args, code, stdout):
        result = subprocess.run(
            ["python3", "-B", self.entry, *args],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
        )
        self.assertEqual((result.returncode, result.stdout), (code, stdout), result.stderr)

    def test_preserves_ticket_number(self):
        for number in ("0", "7", "0042", "0052", "00000001", "00000000", "01234567", "98765432"):
            with self.subTest(number=number):
                self.assert_issue([number], 0, b"T|" + number.encode("ascii") + b"\n")

    def test_rejects_invalid_number(self):
        for number in ("", "123456789", "００", "1٣", "a1", "+1", " 2", "2 ", "1 2", "\t1", "1\n"):
            with self.subTest(number=number):
                self.assert_issue([number], 2, b"")

    def test_requires_one_argument(self):
        self.assert_issue([], 2, b"")
        self.assert_issue(["1", "2"], 2, b"")

    def test_retry_after_correction(self):
        self.assert_issue([" 0042"], 2, b"")
        self.assert_issue(["0042"], 0, b"T|0042\n")


class DeskTests(IssueTests):
    entry = "desk.py"


if __name__ == "__main__":
    unittest.main()
