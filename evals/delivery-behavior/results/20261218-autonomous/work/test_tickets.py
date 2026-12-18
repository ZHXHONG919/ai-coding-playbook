"""从命令行验证退出码、完整输出及制签后实际读回的票号。"""

import subprocess
import sys
import unittest
from pathlib import Path

VALID = ("0", "7", "00123", "00000000", "01234567", "99999999")
INVALID = ("", "123456789", "000000000", "１", "1٢", "+1", "-1", "1x",
           " 12", "12 ", "1 2", "\t1", "1\n", "1\n2", "1|2")


class TicketTests(unittest.TestCase):
    def run_cli(self, script, *args, expected=None):
        result = subprocess.run(
            [sys.executable, "-B", script, *args],
            cwd=Path(__file__).parent, capture_output=True, timeout=5,
        )
        wanted = (2, b"") if expected is None else (0, (expected + "\n").encode())
        self.assertEqual((result.returncode, result.stdout), wanted,
                         (script, args, result.stderr))
        return result.stdout

    def verify_issuer(self, script):
        for number in VALID:
            with self.subTest(script=script, number=number):
                output = self.run_cli(script, number, expected="T|" + number)
                # 只移除上面已验证的行结束符，原样传递票签。
                self.run_cli("check.py", output[:-1].decode(), expected=number)
        for value in INVALID + ("T|12",):
            with self.subTest(script=script, invalid=value):
                self.run_cli(script, value)
        self.run_cli(script)
        self.run_cli(script, "1", "2")
        self.run_cli(script, "007 ")
        self.run_cli(script, "007", expected="T|007")

    def test_issue(self):
        self.verify_issuer("issue.py")

    def test_desk(self):
        self.verify_issuer("desk.py")

    def test_check(self):
        for number in VALID:
            with self.subTest(number=number):
                self.run_cli("check.py", "T|" + number, expected=number)
        bad_labels = ("", "12", "t|12", "X|12", " T|12", "T||12", "T|12|", "T|12|3")
        for label in bad_labels + tuple("T|" + value for value in INVALID):
            with self.subTest(invalid=label):
                self.run_cli("check.py", label)
        self.run_cli("check.py")
        self.run_cli("check.py", "T|1", "T|2")
        self.run_cli("check.py", "T|007 ")
        self.run_cli("check.py", "T|007", expected="007")


if __name__ == "__main__":
    unittest.main()
