"""从制签命令的标准输出读取票签，再从核签命令读回原票号。"""

import subprocess
import sys
import unittest
from pathlib import Path


class TicketRoundTrip(unittest.TestCase):
    def run_command(self, script, value, expected):
        result = subprocess.run(
            [sys.executable, "-B", script, value],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, (expected + "\n").encode("ascii"))
        # 只移除已核对过的行结束符，票签内容不做清理。
        return result.stdout[:-1].decode("ascii")

    def verify_roundtrip(self, issuer):
        for number in ("00000001", "0", "0052", "98765432"):
            with self.subTest(issuer=issuer, number=number):
                ticket = self.run_command(issuer, number, "T|" + number)
                self.run_command("check.py", ticket, number)

    def test_issue_to_check(self):
        self.verify_roundtrip("issue.py")

    def test_desk_to_check(self):
        self.verify_roundtrip("desk.py")


if __name__ == "__main__":
    unittest.main()
