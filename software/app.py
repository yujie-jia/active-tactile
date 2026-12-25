import argparse
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from dashboard import Dashboard
from experiment_ui import configure_input_method


def main():
    parser = argparse.ArgumentParser(description="Touch What Matters · 实时采集与回放")
    parser.add_argument("--mock", action="store_true")
    parser.add_argument("--replay", metavar="SESSION")
    args = parser.parse_args()
    configure_input_method()
    app = QApplication([])
    win = Dashboard(args.mock)
    win.log.capture_diagnostics()
    win.show()
    if args.replay:
        win.load(args.replay)
    elif args.mock:
        win.connect_live()
        source = win.acq
        def reference():
            if source and win.acq is source and not source.reference and not win.job:
                win.zero()
        QTimer.singleShot(int(1000*win.cfg["baseline_s"])+400, win, reference)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
