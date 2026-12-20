#!/bin/bash
# 双击安装到当前 macOS 用户，首次默认接入三个客户端。
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
exec /bin/bash "$root/scripts/install-rules.sh" "$@"
