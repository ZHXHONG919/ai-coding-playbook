"""核对整张票签并读回票号。"""

import sys

from issue import PREFIX, valid_number


def main(args):
    if len(args) != 1 or not args[0].startswith(PREFIX):
        return 2
    number = args[0][len(PREFIX):]
    if not valid_number(number):
        return 2
    print(number)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
