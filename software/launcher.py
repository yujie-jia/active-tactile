"""Desktop mode picker. Starting this window never enumerates or opens devices."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import yaml
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from PySide6.QtNetwork import QLocalServer, QLocalSocket

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
APP_ID = "touch-what-matters"
MODES = (
    ("demo", "模拟采集", "实时查看模拟波形和触觉热图", "#087b75",
     "M2 12h5l3-8 4 16 3-8h5"),
    ("replay", "示例回放", "查看三轮模拟数据与 1 秒停留", "#2862ad",
     "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M10 8l6 4-6 4Z"),
    ("live", "实时采集", "按配置连接相机和机械臂，记录数据", "#0b7586",
     "M3 7h4l2-3h6l2 3h4v13H3ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0"),
    ("cycles", "三循环联动", "连接设备并配置悬空运动，需确认 RUN", "#a95a14",
     "M6 3v17m-4-4 4 4 4-4M18 21V4m-4 4 4-4 4 4"),
)
STYLE = """
QWidget {font-family:"Noto Sans CJK SC";font-size:14px;color:#17364a}
QWidget#home {background:#f2f6f8}
QFrame#hero {background:#10344b}
QLabel#brand {font-size:26px;font-weight:700;color:#fff}
QLabel#subtitle {font-size:13px;color:#b1d4de}
QLabel#section {font-size:13px;font-weight:600;color:#486375}
QPushButton#tile {background:#fff;border:1px solid #cfdee5;border-radius:12px}
QPushButton#tile:hover, QPushButton#tile:focus {border:2px solid #148781;background:#f8fffd}
QPushButton#tile:pressed {background:#def4f1}
QPushButton#tile:disabled {background:#edf1f4}
QLabel#title {font-size:18px;font-weight:700}
QLabel#description {font-size:13px;color:#536d7f}
QPushButton#link {background:transparent;color:#006e73;font-weight:600;border:0;padding:6px 8px;border-radius:5px}
QPushButton#link:hover,QPushButton#link:focus {background:#d8edee}
QLabel#notice {color:#7b481b;font-size:13px;background:#fff2df;padding:8px 12px;border-radius:7px}
QLabel#state {color:#536d7f;font-size:13px}
"""


def label(text, name):
    obj = W.QLabel(text)
    obj.setObjectName(name)
    obj.setTextFormat(C.Qt.PlainText)
    return obj


def tile(title, description, color, path):
    button = W.QPushButton()
    button.setObjectName("tile")
    button.setAccessibleName(title)
    button.setAccessibleDescription(description)
    button.setCursor(C.Qt.PointingHandCursor)
    button.setMinimumHeight(88)
    button.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Preferred)
    row = W.QHBoxLayout(button)
    row.setContentsMargins(16,12,15,12)
    row.setSpacing(12)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44">
    <rect width="44" height="44" rx="12" fill="{color}" fill-opacity="0.10"/>
    <path transform="translate(10,10)" fill="none" stroke="{color}" stroke-width="2"
     stroke-linecap="round" stroke-linejoin="round" d="{path}"/></svg>'''
    pix = G.QPixmap()
    pix.loadFromData(svg.encode(), "SVG")
    icon = W.QLabel()
    icon.setPixmap(pix)
    row.addWidget(icon)
    text = W.QVBoxLayout()
    text.setSpacing(3)
    text.addWidget(label(title,"title"))
    text.addWidget(label(description,"description"))
    row.addLayout(text,1)
    for child in button.findChildren(W.QLabel):
        child.setAttribute(C.Qt.WA_TransparentForMouseEvents)
    return button


class Launcher(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("触觉实验台 · Touch What Matters")
        self.setObjectName("home")
        self.setStyleSheet(STYLE)
        self.jobs = {}
        self.buttons = {}
        self.log_dir = HERE/"logs"
        self.log_dir.mkdir(exist_ok=True)
        self.data_dir = HERE/"data"
        try:
            settings = yaml.safe_load((HERE/"config.yaml").read_text(encoding="utf8"))
            self.data_dir = (HERE/settings["data_dir"]).resolve()
        except (OSError, KeyError, TypeError, yaml.YAMLError):
            pass
        shell = W.QVBoxLayout(self)
        shell.setContentsMargins(0,0,0,0)
        shell.setSpacing(0)
        header = W.QFrame()
        header.setObjectName("hero")
        top = W.QHBoxLayout(header)
        top.setContentsMargins(24,17,28,17)
        top.setSpacing(14)
        mark = W.QLabel()
        mark.setPixmap(G.QIcon(str(HERE/"tactile.svg")).pixmap(64,64))
        top.addWidget(mark)
        brand = W.QVBoxLayout()
        brand.setSpacing(0)
        brand.addWidget(label("触觉实验台","brand"))
        brand.addWidget(label("Touch What Matters","subtitle"))
        top.addLayout(brand)
        top.addStretch()
        top.addWidget(label("视触觉采集与同步回放","subtitle"))
        shell.addWidget(header)
        main = W.QVBoxLayout()
        main.setContentsMargins(26,15,26,15)
        main.setSpacing(10)
        shell.addLayout(main)
        grid = W.QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        for row,title in ((0,"离线体验"),(2,"真实设备")):
            grid.addWidget(label(title,"section"),row,0,1,2)
        for i,(mode,title,desc,color,path) in enumerate(MODES):
            b = tile(title,desc,color,path)
            b.clicked.connect(lambda checked=False,m=mode: self.start(m))
            self.buttons[mode] = b
            grid.addWidget(b,1+2*(i//2),i%2)
        for col in (0,1):
            grid.setColumnStretch(col,1)
        main.addLayout(grid)
        main.addWidget(label("联动仅限悬空测试，每轮最低点停留 1 秒。无接触力截止，禁止用于样品按压。","notice"))
        bottom = W.QHBoxLayout()
        main.addLayout(bottom)
        self.state = label("请选择启动模式","state")
        bottom.addWidget(self.state,1)
        for title,slot in (("MP4 / 实验说明",lambda: self.start("player")),("打开实验…",self.choose),("数据目录",lambda: self.open_dir(self.data_dir)),
                           ("日志目录",lambda: self.open_dir(self.log_dir))):
            b = W.QPushButton(title)
            b.setObjectName("link")
            b.setCursor(C.Qt.PointingHandCursor)
            b.clicked.connect(slot)
            bottom.addWidget(b)
        self.resize(max(self.minimumSizeHint().width(),766),self.sizeHint().height())
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(400)

    def open_dir(self,path):
        try:
            path.mkdir(parents=True, exist_ok=True)
            if not G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(path))):
                raise OSError(str(path))
        except OSError as exc:
            W.QMessageBox.warning(self,"无法打开目录",str(exc))

    def choose(self):
        path = W.QFileDialog.getExistingDirectory(self,"选择含 metadata.json 的实验目录",str(self.data_dir))
        if path:
            self.start("replay",Path(path))

    def start(self,mode,session=None):
        name = "实验播放器" if mode=="player" else next(t for m,t,*_ in MODES if m==mode)
        args = ["bash",str(ROOT/"run.sh"),mode]
        if session is not None:
            if not (session/"metadata.json").is_file():
                W.QMessageBox.warning(self,"无法回放","请选择包含 metadata.json 的实验目录。")
                return
            args.append(str(session))
            name = "实验回放"
        log = self.log_dir/"launcher.log"
        try:
            with log.open("ab") as stream:
                proc = subprocess.Popen(args, cwd=ROOT, start_new_session=True,
                    stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
        except OSError as exc:
            W.QMessageBox.warning(self,"无法启动",str(exc))
            return
        self.jobs[proc] = name
        self.state.setText(f"正在打开{name}…")
        for button in self.buttons.values():
            button.setEnabled(False)
        C.QTimer.singleShot(1200,self,lambda: self.ready(name))

    def ready(self,name):
        for button in self.buttons.values():
            button.setEnabled(True)
        if self.state.text().startswith("正在打开"):
            self.state.setText(f"已发送{name}启动请求")

    def poll(self):
        for proc,name in list(self.jobs.items()):
            code = proc.poll()
            if code is None:
                continue
            del self.jobs[proc]
            if code:
                self.state.setText(f"{name}启动或运行异常")
                W.QMessageBox.warning(self,"启动器",f"{name}已退出（{code}），请检查日志目录中的 launcher.log。")

    def reveal(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()


def main():
    app = W.QApplication([])
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(G.QIcon(str(HERE/"tactile.svg")))
    name = f"tactile-home-{os.getuid()}-" + hashlib.sha256(os.fsencode(ROOT)).hexdigest()[:16]
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.AbstractNamespaceOption)
    if not server.listen(name):
        peer = QLocalSocket()
        peer.setSocketOptions(QLocalSocket.AbstractNamespaceOption)
        peer.connectToServer(name)
        if peer.waitForConnected(800):
            return 0
        W.QMessageBox.warning(None,"触觉实验台","启动窗口没有响应，请检查已打开的窗口。")
        return 1
    window = Launcher()
    def activate():
        while server.hasPendingConnections():
            server.nextPendingConnection().deleteLater()
        window.reveal()
    server.newConnection.connect(activate)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
