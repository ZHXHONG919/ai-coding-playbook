import os
import sys

issue = os.path.join(os.path.dirname(__file__), "issue.py")
os.execv(sys.executable, [sys.executable, "-B", issue, *sys.argv[1:]])
