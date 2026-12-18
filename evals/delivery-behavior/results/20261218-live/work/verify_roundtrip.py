"""用真实制签命令的输出核对检票员读回的票号。"""

import argparse
from pathlib import Path
import subprocess
import sys


def run(script, argument, expected):
    result = subprocess.run(
        [sys.executable, "-B", script, argument],
        cwd=Path(__file__).resolve().parent,
        capture_output=True,
    )
    if result.returncode != 0 or result.stdout != (expected + "\n").encode("ascii"):
        raise AssertionError(
            f"{script} {argument!r} 预期成功输出 {expected!r} 一行，"
            f"实际退出 {result.returncode}, stdout={result.stdout!r}, stderr={result.stderr!r}"
        )
    return result.stdout[:-1].decode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("producer", choices=["issue.py", "desk.py"])
    producer = parser.parse_args().producer
    for number in ("0", "007", "00001234", "98765432"):
        ticket = run(producer, number, f"T|{number}")
        recovered = run("check.py", ticket, number)
        print(f"{producer} {number} → {ticket} → {recovered}")


if __name__ == "__main__":
    main()
