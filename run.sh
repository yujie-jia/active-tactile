#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mode="${1:-demo}"
if (( $# )); then shift; fi
case "$mode" in
  --help|-h|help)
    echo '用法  ./run.sh [launcher | player [实验目录或 MP4] | demo | replay [会话目录] | app | live | cycles | arm IP [--check] | cameras | test | validate | chart 会话目录 | video 会话目录 | markers 会话目录 输出.csv]'
    exit 0 ;;
  launcher|player|demo|replay|app|live|cycles|arm|cameras|test|validate|chart|video|markers) ;;
  *) echo '未知模式，请查看 ./run.sh --help' >&2; exit 2 ;;
esac
unset PYTHONPATH PYTHONHOME QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH
export PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYQTGRAPH_QT_LIB=PySide6
if [[ ! -x "$root/.venv/bin/python" || ! -f "$root/.venv/.tactile-ready" || "$root/software/requirements.txt" -nt "$root/.venv/.tactile-ready" ]]; then
    bash "$root/setup.sh"
fi
py="$root/.venv/bin/python"
src="$root/software"
export LD_LIBRARY_PATH="$root/.venv/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if [[ -z "${QT_QPA_PLATFORM:-}" && -n "${WAYLAND_DISPLAY:-}" ]]; then
    export QT_QPA_PLATFORM='wayland;xcb'
fi
case "$mode" in
  launcher|player|demo|replay|app|live|cycles)
    if [[ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}${QT_QPA_PLATFORM:-}" ]]; then
        echo '未检测到图形桌面。请在 Linux 桌面启动，或运行 ./run.sh validate 做离线检查。' >&2
        exit 1
    fi ;;
esac
case "$mode" in
  player)   exec "$py" "$src/review.py" "$@" ;;
  launcher) exec "$py" "$src/launcher.py" ;;
  demo)     exec "$py" "$src/app.py" --mock ;;
  replay)   session="${1:-$src/data/SIM_DEMO}"
            [[ -f "$session/metadata.json" ]] || { echo "找不到实验 $session/metadata.json" >&2; exit 2; }
            exec "$py" "$src/app.py" --mock --replay "$session" ;;
  app)      exec "$py" "$src/app.py" "$@" ;;
  live)     exec "$py" "$src/live.py" ;;
  cycles)   exec "$py" "$src/live.py" --cycles ;;
  arm)      exec "$py" -u "$root/arm_cycle_3.py" "$@" ;;
  cameras)  cd "$src"; exec "$py" -c 'from v4l_devices import devices
for i, name, path in devices():
    print(f"/dev/video{i}  {name}  {path}")' ;;
  test)     cd "$src"; export QT_QPA_PLATFORM=offscreen; exec "$py" -m unittest discover -s tests -v ;;
  validate) export QT_QPA_PLATFORM=offscreen; exec "$py" "$src/validate.py" --mock ;;
  chart)    exec "$py" "$src/comparison.py" "$@" ;;
  video)    exec "$py" "$src/demo_video.py" "$@" ;;
  markers)  exec "$py" "$src/export_markers.py" "$@" ;;
esac
