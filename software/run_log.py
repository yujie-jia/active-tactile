"""Human-readable run history, independent of experiment recording."""
from datetime import datetime
from pathlib import Path
import os
import time
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W

Qt = C.Qt
COLORS = {"信息":"#28567a","完成":"#00746a","警告":"#a55b05","错误":"#ba3139"}


class RunLog(W.QWidget):
    changed = C.Signal()
    diagnostic = C.Signal(str,str,str)

    def capture_diagnostics(self):
        # Forward Python warnings and callback failures through the GUI event loop.
        import sys
        import warnings
        import traceback
        import threading
        old_error,old_warn,old_thread = sys.excepthook,warnings.showwarning,threading.excepthook
        self.diagnostic.connect(self.add,Qt.QueuedConnection)

        def exception(kind,value,tb):
            origin = traceback.extract_tb(tb)[-1:] if tb else []
            where = f"{Path(origin[0].filename).name}:{origin[0].lineno} · " if origin else ""
            self.diagnostic.emit("程序",f"{where}{kind.__name__} · {value}","错误")
            if sys.stderr is not None:
                old_error(kind,value,tb)

        def warning(message,category,filename,lineno,file=None,line=None):
            self.diagnostic.emit("程序",f"{Path(filename).name}:{lineno} · {category.__name__} · {message}","警告")
            if sys.stderr is not None:
                old_warn(message,category,filename,lineno,file,line)

        def restore():
            sys.excepthook,warnings.showwarning,threading.excepthook = old_error,old_warn,old_thread

        sys.excepthook = exception
        threading.excepthook = lambda args: exception(args.exc_type,args.exc_value,args.exc_traceback)
        warnings.showwarning = warning
        W.QApplication.instance().aboutToQuit.connect(restore)

    def __init__(self, directory):
        super().__init__()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.path = Path(directory)/f"{stamp}_{os.getpid()}.log"
        self.unread = 0
        self.failed = False
        self.last = None
        self.counts = dict.fromkeys(COLORS,0)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(0,3,0,0)
        head = W.QHBoxLayout()
        layout.addLayout(head)
        title = W.QLabel("运行日志")
        title.setStyleSheet("font-size:13pt;font-weight:600")
        head.addWidget(title)
        self.level = W.QComboBox()
        self.level.addItems(["全部级别","警告与错误","仅错误"])
        self.search = W.QLineEdit()
        self.search.setPlaceholderText("搜索设备、循环或报错内容")
        self.search.setClearButtonEnabled(True)
        self.follow = W.QCheckBox("跟随最新")
        self.follow.setChecked(True)
        self.copy = W.QPushButton("复制日志")
        folder = W.QPushButton("日志目录")
        for item in (self.level,self.search,self.follow,self.copy,folder):
            head.addWidget(item)
        self.table = table = W.QTreeWidget()
        table.setHeaderLabels(["本地时间","级别","来源","运行详情"])
        table.setRootIsDecorated(False)
        table.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        table.setAlternatingRowColors(True)
        table.setHorizontalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        table.setWordWrap(True)
        table.setTextElideMode(Qt.ElideNone)
        table.setStyleSheet("""
            QTreeWidget {background:white; alternate-background-color:#f6f9fc;
              border:1px solid #d6e1e9;border-radius:5px;outline:none}
            QTreeWidget::item {padding:6px 5px}
            QTreeWidget::item:selected {background:#cfe7ee;color:#123347}
            QHeaderView::section {background:#e1ebf1;color:#324e62;
              border:0;padding:7px;font-weight:600}
        """)
        for col,width in enumerate([142,80,104]):
            table.setColumnWidth(col,width)
        layout.addWidget(table,1)
        foot = W.QHBoxLayout()
        layout.addLayout(foot)
        self.summary = W.QLabel()
        self.file_label = W.QLabel(self.path.name)
        self.file_label.setToolTip(str(self.path))
        self.file_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        foot.addWidget(self.summary)
        foot.addStretch()
        foot.addWidget(self.file_label)
        self.level.currentIndexChanged.connect(self.refilter)
        self.search.textChanged.connect(self.refilter)
        self.follow.toggled.connect(self.scroll)
        self.copy.clicked.connect(self.copy_rows)
        self.copy.setToolTip("复制选中行，未选中时复制当前筛选结果")
        self.shortcut = G.QShortcut(G.QKeySequence.Copy,table)
        self.shortcut.setContext(Qt.WidgetShortcut)
        self.shortcut.activated.connect(self.copy_rows)
        folder.clicked.connect(lambda: G.QDesktopServices.openUrl(
            C.QUrl.fromLocalFile(str(self.path.parent))))

    def rows(self):
        return (self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount()))

    @staticmethod
    def line(item):
        return "  ".join(item.text(i) for i in range(4))

    def matches(self,item):
        levels = (COLORS,("警告","错误"),("错误",))[self.level.currentIndex()]
        return (item.text(1) in levels and
                self.search.text().strip().casefold() in self.line(item).casefold())

    def refilter(self):
        for item in self.rows():
            item.setHidden(not self.matches(item))
        self.scroll()

    def scroll(self):
        if self.follow.isChecked():
            self.table.scrollToBottom()

    def copy_rows(self):
        visible = [r for r in self.rows() if not r.isHidden()]
        selected = [r for r in visible if r.isSelected()]
        if visible:
            W.QApplication.clipboard().setText("\n".join(self.line(r) for r in selected or visible))
            self.copy.setText("已复制")
            C.QTimer.singleShot(1300,self,lambda: self.copy.setText("复制日志"))

    def add(self,source,message,level="信息"):
        message = " ".join(str(message).splitlines()).strip()
        now = time.monotonic()
        key = (source,message,level)
        if self.last and self.last[0]==key and now-self.last[1]<5:
            return
        self.last = key,now
        stamp = datetime.now().isoformat(sep=" ",timespec="milliseconds")
        item = W.QTreeWidgetItem([stamp[11:],level,source,message])
        item.setForeground(0,G.QColor("#597082"))
        item.setForeground(1,G.QColor(COLORS[level]))
        item.setForeground(2,G.QColor("#476075"))
        if level in ("错误","警告"):
            item.setForeground(3,G.QColor(COLORS[level]))
            if not self.isVisible():
                self.unread += 1
        item.setToolTip(3,message)
        font = G.QFont("DejaVu Sans Mono",10)
        item.setFont(0,font)
        self.table.addTopLevelItem(item)
        item.setHidden(not self.matches(item))
        if self.table.topLevelItemCount()>1500:
            self.table.takeTopLevelItem(0)
        self.counts[level]+=1
        self.summary.setText(f"本次启动   {sum(self.counts.values())} 条     警告 {self.counts['警告']}     错误 {self.counts['错误']}")
        self.scroll()
        if not self.failed:
            try:
                self.path.parent.mkdir(parents=True,exist_ok=True)
                with self.path.open("a",encoding="utf8") as stream:
                    stream.write(f"{stamp}  [{level}]  [{source}]  {message}\n")
            except OSError as exc:
                self.failed = True
                self.file_label.setText("写入失败，仅保留窗口日志")
                self.file_label.setStyleSheet("color:#ba3139")
                self.add("日志",str(exc),"错误")
        self.changed.emit()
