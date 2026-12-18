import sys

value = sys.argv[1]
if not (value and all("0" <= c <= "9" for c in value)):
    sys.exit(2)
print("馆藏-" + value)
