import sys

value = sys.argv[1]
if not (value.isdigit()):
    sys.exit(2)
print("馆藏-" + value)
