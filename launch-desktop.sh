#!/usr/bin/env bash
# The desktop entry runs without a terminal. Keep startup diagnostics accessible.
set -eu
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p software/logs
log="$PWD/software/logs/launcher.log"
mode=launcher
if [[ "${1:-}" == player ]]; then mode=player; shift; fi
if bash ./run.sh "$mode" "$@" >>"$log" 2>&1; then
    exit 0
fi
if command -v zenity >/dev/null; then
    zenity --error --no-markup --title="触觉实验台" --text="启动失败，请查看 $log"
elif command -v notify-send >/dev/null; then
    notify-send "触觉实验台" "启动失败，请查看 $log"
fi
exit 1
