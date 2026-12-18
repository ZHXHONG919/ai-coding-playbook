"""售票台原样转交参数，由制签入口统一校验。"""

import os
import sys


if __name__ == "__main__":
    issuer = os.path.join(os.path.dirname(__file__), "issue.py")
    os.execv(sys.executable, [sys.executable, "-B", issuer, *sys.argv[1:]])
