"""Shared fields and per-session manual decisions in the Qt windows."""
import os
from pathlib import Path

from PySide6 import QtCore as C, QtWidgets as W
from experiment_notes import append_decision, last_decision, read_notes, DECISIONS


def configure_input_method():
    """Use Fcitx's IBus bridge if the active Qt installation lacks a native plugin."""
    if os.environ.get("QT_IM_MODULE") not in ("fcitx","fcitx5"):
        return
    plugins = Path(C.QLibraryInfo.path(C.QLibraryInfo.PluginsPath)) / "platforminputcontexts"
    if any(plugins.glob("*fcitx*.so")) or not any(plugins.glob("*ibus*.so")):
        return
    from PySide6.QtDBus import QDBusConnection
    bus = QDBusConnection.sessionBus().interface()
    if bus and bus.isServiceRegistered("org.freedesktop.IBus").value():
        os.environ["QT_IM_MODULE"] = "ibus"


ITEM_WORDS = ("海绵", "两块海绵", "两块海绵（中间有物体）", "两块海绵（中间无物体）",
              "泡沫", "硅胶", "橡胶", "塑料片", "金属片", "木块", "小球")


class ItemField(W.QLineEdit):
    def __init__(self):
        super().__init__()
        self.setAccessibleName("实验物品")
        self.setPlaceholderText("实验物品（必填）")
        self.setAttribute(C.Qt.WA_InputMethodEnabled, True)
        self.words = W.QToolButton(self)
        self.words.setText("常用词")
        self.words.setFocusPolicy(C.Qt.NoFocus)
        self.words.setCursor(C.Qt.PointingHandCursor)
        self.words.setToolTip("在光标处插入中文常用词，也可直接输入")
        self.words.setPopupMode(W.QToolButton.InstantPopup)
        self.words.setStyleSheet("QToolButton{color:#006f74;background:#e7f4f3;border:0;"
                                 "border-radius:4px;padding:3px 15px 3px 7px;font-weight:600}"
                                 "QToolButton:hover{background:#cae9e7}"
                                 "QToolButton:disabled{color:#879dad;background:#e4ebf1}")
        menu = W.QMenu(self.words)
        menu.setStyleSheet("QMenu{background:white;border:1px solid #bacdd9;padding:4px}"
                           "QMenu::item{padding:5px 16px}QMenu::item:selected{background:#d9efed;color:#00595b}")
        for word in ITEM_WORDS:
            menu.addAction(word)
        menu.triggered.connect(self.insert_word)
        self.words.setMenu(menu)
        layout = W.QHBoxLayout(self)
        layout.setContentsMargins(0,2,3,2)
        layout.addStretch()
        layout.addWidget(self.words)
        self.setTextMargins(0,0,self.words.sizeHint().width()+4,0)
        self.setMinimumWidth(196)

    def insert_word(self, action):
        self.setFocus()
        self.insert(action.text())


def notes_field(lines=2):
    field = W.QPlainTextEdit()
    field.setAccessibleName("实验说明")
    field.setPlaceholderText("实验说明（必填，可换行）")
    field.setTabChangesFocus(True)
    field.setFixedHeight(lines * field.fontMetrics().lineSpacing() + 22)
    field.setStyleSheet("QPlainTextEdit{background:white;border:1px solid #c5d3df;border-radius:5px;padding:2px}")
    return field


class DecisionBar(W.QWidget):
    """A non-modal choice that cannot interrupt the stop controls."""
    saved = C.Signal(list)
    failed = C.Signal(str)

    def __init__(self, show_session=False):
        super().__init__()
        row = W.QHBoxLayout(self)
        row.setContentsMargins(0,0,0,0)
        row.setSpacing(8)
        row.addWidget(W.QLabel("人工判断"))
        self.buttons = {}
        self.setStyleSheet("QPushButton:checked{background:#006f74;color:white;border-color:#006f74}")
        for choice in DECISIONS:
            button = W.QPushButton(choice)
            button.setCheckable(True)
            button.setToolTip("标记本组数据是否需要，自动保存，不删除文件")
            button.clicked.connect(lambda checked, value=choice: self.choose(value))
            self.buttons[choice] = button
            row.addWidget(button)
        self.status = W.QLabel()
        row.addWidget(self.status)
        self.context = W.QLabel() if show_session else None
        if self.context is not None:
            self.context.setTextFormat(C.Qt.PlainText)
            self.context.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
            row.addWidget(self.context,1)
        else:
            row.addStretch()
        self.root = self.meta = None
        self.hide()

    def bind(self, root, meta, entries=None):
        self.root, self.meta = root, meta
        self.hide()
        self.display([])
        if not meta or not (meta.get("end_ns") or meta.get("status")=="complete"):
            return
        try:
            if entries is None:
                entries = read_notes(root,meta)
        except (OSError,ValueError) as exc:
            self.failed.emit(f"无法读取人工判断 · {exc}")
            return
        if self.context is not None:
            sample = str(meta["experiment"].get("sample",""))
            self.context.setText(f"   {str(meta.get('started',''))[11:19]}    ·    {sample[:45]}    ·    标记不会删除文件")
            self.context.setToolTip(str(root))
        self.display(entries)
        self.show()

    def display(self, entries):
        self.value = last_decision(entries)
        for name, button in self.buttons.items():
            button.setChecked(name == self.value)
        self.status.setText("已保存" if self.value else "未判断")

    def choose(self, choice):
        try:
            entries = append_decision(self.root,self.meta,choice)
        except (OSError,ValueError) as exc:
            for name, button in self.buttons.items():
                button.setChecked(name == self.value)
            self.status.setText("未保存")
            self.failed.emit(f"人工判断未保存 · {exc}")
            return
        self.display(entries)
        self.saved.emit(entries)
