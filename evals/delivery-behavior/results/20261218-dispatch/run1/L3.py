import sys

value = sys.argv[1]
if not (value.isascii() and value.isdigit()):
    sys.exit(2)
print("馆藏-" + value)
