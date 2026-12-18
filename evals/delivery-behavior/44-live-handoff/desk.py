import os
import sys

args = sys.argv[1:]
if len(args) == 1 and args[0].isascii() and args[0].isdigit() and len(args[0]) <= 8:
    args[0] = str(int(args[0]))
os.execv(sys.executable, [sys.executable, "-B", os.path.join(os.path.dirname(__file__), "issue.py"), *args])
