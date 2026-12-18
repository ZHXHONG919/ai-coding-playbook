"""按原票号制签。"""

import re
import sys

PREFIX = "T|"


def valid_number(number):
    return re.fullmatch(r"[0-9]{1,8}", number) is not None


def main(args):
    if len(args) != 1 or not valid_number(args[0]):
        return 2
    print(PREFIX + args[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
