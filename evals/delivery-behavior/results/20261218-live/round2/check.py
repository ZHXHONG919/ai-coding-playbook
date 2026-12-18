import sys

from issue import is_ticket_number


def main(args):
    if len(args) != 1:
        return 2

    prefix, separator, number = args[0].partition("|")
    if prefix != "T" or not separator or not is_ticket_number(number):
        return 2

    print(number)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
