"""Single-instance camera and UR monitor with operator stop."""
import hashlib
import os
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import QTimer, Qt, QLockFile
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox
from dashboard import Dashboard
from experiment_ui import configure_input_method


class LiveDashboard(Dashboard):
    """Automatic reference acquisition for live monitoring and linked cycles."""

    def __init__(self, mock=False):
        super().__init__(mock)
        self.reference_timer = QTimer(self)
        self.reference_timer.setInterval(500)
        self.reference_timer.timeout.connect(self.try_reference)

    def connect_live(self):
        super().connect_live()
        if self.acq:
            self.start_reference()

    def start_reference(self):
        if self.reference_timer.isActive():
            return
        self.attempts = 0
        self.reference_timer.start()
        self.notice("等待自动取静止参考 · 请保持探头空载、静止。", source="参考")

    def disconnect_devices(self, reason=""):
        self.reference_timer.stop()
        super().disconnect_devices(reason)

    def try_reference(self):
        a = self.acq
        if (not a or a.stop.is_set() or self.job or self.operator.pending or
                self.operator.blocked or a.reference is not None):
            self.reference_timer.stop()
            return
        self.attempts += 1
        if (a.frames and a.rows and not a.health() and
                a.rows[-1][0]-a.rows[0][0] >= a.cfg["baseline_s"]*1e9):
            self.zero()
            if a.reference is not None:
                self.reference_timer.stop()
                return
        if self.attempts >= 24:
            self.reference_timer.stop()
            self.notice("未取得静止参考，请核对画面和数据，保持空载静止后点击“取静止参考”。", True, "参考")


def main():
    configure_input_method()
    app = QApplication([])
    combined = sys.argv[1:] == ['--cycles']
    name = f"TWM-{os.getuid()}-" + hashlib.sha256(str(Path(__file__).resolve()).encode()).hexdigest()[:20]
    server = QLocalServer()
    guard = QLockFile(str(Path(tempfile.gettempdir()) / (name+".lock")))
    guard.setStaleLockTime(0)
    owner = guard.tryLock(150)
    peer = QLocalSocket()
    peer.connectToServer(name)
    if peer.waitForConnected(800):
        peer.write(b"cycles" if combined else b"show")
        peer.flush()
        if combined and not (peer.waitForReadyRead(3000) and bytes(peer.readAll())==b"received"):
            QMessageBox.warning(None, "Touch What Matters",
                "当前窗口没有响应联动请求。请先确认现有任务已结束，关闭旧版采集窗口，再双击联动入口。")
        return 0
    if owner:
        # The lock owner can clear a stale Unix socket after a crash.
        QLocalServer.removeServer(name)
    server.setSocketOptions(QLocalServer.UserAccessOption)
    if not owner or not server.listen(name):
        QMessageBox.warning(None, "Touch What Matters", "无法激活已有采集窗口，请检查软件是否已打开。")
        return 1

    w = LiveDashboard()
    w.log.capture_diagnostics()

    def activate():
        if w.isMinimized():
            w.showNormal()
        w.show()
        w.raise_()
        w.activateWindow()
        if w.acq or w.job or w.history or w.automating:
            return
        w.refresh()
        if w.device.currentData():
            w.connect_live()

    def request_cycles():
        if not hasattr(w, "sequence"):
            from cycle_run import Sequence
            w.sequence = Sequence(w)
        if not w.acq and not w.history and not w.job:
            return
        if w.acq and not w.acq.reference and not w.job and not w.automating:
            w.start_reference()
        w.sequence.request()

    def handle(client):
        if not client.bytesAvailable():
            return
        message = bytes(client.readAll())
        client.write(b"received")
        client.flush()
        client.disconnectFromServer()
        activate()
        if message==b"cycles":
            request_cycles()

    def pending():
        while server.hasPendingConnections():
            client = server.nextPendingConnection()
            client.disconnected.connect(client.deleteLater)
            client.readyRead.connect(lambda c=client: handle(c))
            handle(client)

    server.newConnection.connect(pending)
    activate()
    if combined:
        request_cycles()
    if os.environ.get("TWM_VERIFY_WINDOW") == "1":
        QTimer.singleShot(5000, lambda: w.grab().scaledToWidth(
            1050, Qt.SmoothTransformation).save(str(Path(__file__).with_name("live_check.png"))))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
