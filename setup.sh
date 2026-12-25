#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
unset PYTHONPATH PYTHONHOME
export PYTHONNOUSERSITE=1
if [[ ! -x .venv/bin/python ]]; then
    candidates=(python3.12 python3.11 python3.10 python3 "$HOME/miniconda3/bin/python" "$HOME/anaconda3/bin/python")
    if [[ -n "${PYTHON:-}" ]]; then candidates=("$PYTHON"); fi
    for py in "${candidates[@]}"; do
        if "$py" -c 'import sys, venv, ensurepip; assert (3,10)<=sys.version_info[:2]<=(3,13)' 2>/dev/null; then
            "$py" -m venv .venv
            break
        fi
    done
fi
if [[ ! -x .venv/bin/python ]]; then
    echo '需要 Python 3.10–3.13 及 venv。Ubuntu 可安装 python3-venv，或用 PYTHON=/path/to/python bash setup.sh 指定解释器。' >&2
    exit 1
fi
.venv/bin/python -m pip install --disable-pip-version-check --only-binary=:all: -r software/requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -c 'import PySide6.QtMultimedia, PySide6.QtWidgets, cv2, pyqtgraph, yaml, rtde_receive, rtde_control, av, PIL; av.codec.Codec("libx264", "w")'
mkdir -p software/data software/logs
if [[ ! -e software/config.yaml ]]; then
    cp -n software/config.example.yaml software/config.yaml
fi
touch .venv/.tactile-ready
echo '环境就绪。执行 ./run.sh 即可打开模拟采集。'
