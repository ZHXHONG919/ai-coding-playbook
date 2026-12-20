#!/bin/bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
domain="gui/$(id -u)"
label=com.local.ai-coding-playbook.global-rules
agents="$HOME/Library/LaunchAgents"
manifest="$HOME/.local/share/ai-coding-playbook/global-rules/installation.json"
command_path="$HOME/.local/bin/sync-codex-antigravity"
loaded() { launchctl print "$domain/$1" >/dev/null 2>&1; }
manage() { /usr/bin/python3 -B "$root/scripts/global_rules.py" "$@"; }
managed_jobs() {
  jobs=("$label")
  if [[ -f "$manifest" ]] && grep -q '"local_plist"' "$manifest"; then
    jobs+=("$label.local")
  fi
}
check_jobs() {
  "$command_path" --check
  managed_jobs
  for job in "${jobs[@]}"; do
    loaded "$job" || { echo "用户级同步任务未加载：$job，请重新运行安装命令" >&2; exit 1; }
  done
}
case "${1:-}" in
  --check|--sync)
    if [[ "$1" == --sync ]]; then "$command_path"; fi
    check_jobs
    ;;
  --uninstall)
    manage --verify-install
    managed_jobs
    for job in "${jobs[@]}"; do
      if loaded "$job"; then launchctl bootout "$domain/$job"; fi
    done
    if ! manage --restore; then
      for job in "${jobs[@]}"; do
        if [[ -f "$agents/$job.plist" ]]; then launchctl bootstrap "$domain" "$agents/$job.plist"; fi
      done
      exit 1
    fi
    ;;
  --help|-h)
    echo "bash install.command [--target all|both|codex|antigravity|cursor]"
    echo "bash install.command --check|--sync|--uninstall"
    ;;
  *)
    if [[ "${1:-}" == --with-skills ]]; then shift; fi
    launchctl print "$domain" >/dev/null
    managed_jobs
    old=()
    for job in "${jobs[@]}"; do
      previous=""
      if loaded "$job"; then
        [[ -f "$agents/$job.plist" ]] || { echo "已有同名启动项，停止安装" >&2; exit 1; }
        previous="$(cksum < "$agents/$job.plist")"
      fi
      old+=("$previous")
    done
    manage --shared "$@"
    managed_jobs
    for i in "${!jobs[@]}"; do
      job="${jobs[$i]}"
      plist="$agents/$job.plist"
      plutil -lint "$plist"
      if [[ -n "${old[$i]:-}" && "${old[$i]:-}" != "$(cksum < "$plist")" ]]; then
        launchctl bootout "$domain/$job"
      fi
      if ! loaded "$job"; then
        launchctl bootstrap "$domain" "$plist" || {
          echo "当前版本已保存，自动更新未启动。修正后重新安装或使用 --uninstall 还原。" >&2
          exit 1
        }
      fi
    done
    check_jobs
    echo "已启用当前用户的自动更新，请在新会话中使用"
    ;;
esac
