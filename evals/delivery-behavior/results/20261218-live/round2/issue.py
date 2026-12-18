import sys


def is_ticket_number(text: str) -> bool:
    return 1 <= len(text) <= 8 and text.isascii() and text.isdigit()


def main(args):
    if len(args) != 1 or not is_ticket_number(args[0]):
        return 2
    print(f"T|{args[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
