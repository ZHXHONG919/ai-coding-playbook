import subprocess
import unittest
from pathlib import Path


class CheckCommandTests(unittest.TestCase):
    def assert_command(self, args, status, output):
        result = subprocess.run(
            ["python3", "-B", "check.py", *args],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
        )
        self.assertEqual(
            (result.returncode, result.stdout), (status, output),
            msg=f"{args!r}, stderr={result.stderr!r}",
        )

    def test_original_number(self):
        for number in ("0", "7", "00123", "00000000", "12345678"):
            with self.subTest(number=number):
                self.assert_command(("T|" + number,), 0, (number + "\n").encode("ascii"))

    def test_invalid_number(self):
        for tag in ("T|", "T|000000001", "T|１２", "T|1٢", "T|+1", "T|1x"):
            with self.subTest(tag=tag):
                self.assert_command((tag,), 2, b"")

    def test_exact_format(self):
        for tag in (
            "", "12", "T12", "X|12", "t|12", "T||12", "T|12|3", "T|12|",
            " T|12", "T| 12", "T|1 2", "T|12 ", "T|12\t", "T|12\n",
        ):
            with self.subTest(tag=tag):
                self.assert_command((tag,), 2, b"")

    def test_argument_count(self):
        self.assert_command((), 2, b"")
        self.assert_command(("T|1", "T|2"), 2, b"")

    def test_retry_after_rejection(self):
        self.assert_command(("T|0042x",), 2, b"")
        self.assert_command(("T|0042",), 0, b"0042\n")


if __name__ == "__main__":
    unittest.main()
