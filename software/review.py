"""Offline MP4 player and traceable experiment notes. No device or control imports."""
from html import escape
from pathlib import Path
import sys
import yaml
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QVideoSink

from experiment_ui import DecisionBar, configure_input_method
from experiment_notes import metadata, read_notes, append_note, NOTES

HERE = Path(__file__).resolve().parent
Qt = C.Qt
NAMES = {"dashboard.mp4":"指标视频", "demo.mp4":"双画面对照", "scene.mp4":"第二机位", "phone_demo.mp4":"手机对照"}
STYLE = """
QWidget {font:14px "Noto Sans CJK SC";color:#18364c}
QWidget#review {background:#eff4f7}
QFrame#head {background:#10344b}
QLabel#brand {color:white;font-size:21px;font-weight:700}
QLabel#heading {font-size:17px;font-weight:700}
QLabel#sub {color:#537083;font-size:13px}
QLabel#status {color:#006c6e;font-size:13px}
QLabel#screen {background:#0b1926;color:#c9dce7;border-radius:7px}
QFrame#paper {background:white;border:1px solid #d5e0e6;border-radius:11px}
QPushButton,QComboBox,QLineEdit,QPlainTextEdit {background:#fff;border:1px solid #c1d2dc;border-radius:6px;padding:6px 10px}
QPushButton {font-weight:600}
QPushButton:hover {border-color:#087b75;color:#00706a}
QPushButton#primary {background:#007871;color:white;border-color:#007871}
QPushButton#primary:hover {background:#005f5b}
QPushButton:disabled,QPushButton#primary:disabled,QComboBox:disabled {color:#7a91a1;background:#e6eef2;border-color:#dbe5eb}
QPlainTextEdit:focus,QLineEdit:focus {border-color:#007871}
QTextBrowser {background:#f3f7fa;border:none;border-radius:7px;padding:6px}
QSlider::groove:horizontal {background:#c6d7e2;border-radius:3px;height:6px}
QSlider::sub-page:horizontal {background:#09887e;border-radius:3px}
QSlider::handle:horizontal {background:#00736d;width:15px;margin:-5px 0;border-radius:7px}
"""


def stamp(ms):
    m, rem = divmod(max(0,int(ms)),60000)
    return f"{m:02d}:{rem//1000:02d}.{rem%1000:03d}"


def label(text="",name="sub"):
    item = W.QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setObjectName(name)
    return item


def button(text,slot,primary=False):
    obj = W.QPushButton(text)
    obj.setCursor(Qt.PointingHandCursor)
    obj.clicked.connect(lambda: slot())
    if primary:
        obj.setObjectName("primary")
    return obj


def row(layout,*items):
    line = W.QHBoxLayout()
    line.setSpacing(8)
    for item in items:
        if item is None:
            line.addStretch(1)
        else:
            line.addWidget(item)
    layout.addLayout(line)


def panel(layout,weight):
    frame = W.QFrame()
    frame.setObjectName("paper")
    layout.addWidget(frame,weight)
    box = W.QVBoxLayout(frame)
    box.setContentsMargins(16,15,16,15)
    box.setSpacing(10)
    return box


class Review(W.QWidget):
    def __init__(self,target=None,base=None):
        super().__init__()
        self.setObjectName("review")
        self.setStyleSheet(STYLE)
        self.setWindowTitle("实验播放器 · MP4 与实验说明")
        if base is None:
            try:
                base = HERE/yaml.safe_load((HERE/"config.yaml").read_text(encoding="utf-8"))["data_dir"]
            except (OSError,KeyError,TypeError,yaml.YAMLError):
                base = HERE/"data"
        self.base = Path(base).resolve()
        self.root = self.meta = self.file = self.marked = self.pending = None
        self.pinned_file = None
        self.entries = []
        self.picture = G.QImage()
        main = W.QVBoxLayout(self)
        main.setContentsMargins(0,0,0,0)
        main.setSpacing(0)
        banner = W.QFrame()
        banner.setObjectName("head")
        head = W.QHBoxLayout(banner)
        head.setContentsMargins(21,14,21,14)
        head.setSpacing(10)
        head.addWidget(label("实验播放器","brand"))
        self.sessions = W.QComboBox()
        self.sessions.setMinimumWidth(230)
        self.sessions.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.sessions.activated.connect(self.switch)
        head.addSpacing(13)
        head.addWidget(self.sessions,1)
        head.addWidget(button("打开实验…",self.open_folder))
        head.addWidget(button("打开 MP4…",self.open_file))
        head.addWidget(button("刷新",self.reload))
        main.addWidget(banner)
        body = W.QHBoxLayout()
        body.setContentsMargins(16,16,16,16)
        body.setSpacing(14)
        main.addLayout(body,1)
        left,right = panel(body,7),panel(body,3)
        self.title = label("实验视频","heading")
        self.title.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Preferred)
        self.files = W.QComboBox()
        self.files.setMinimumWidth(175)
        self.files.setMaximumWidth(275)
        self.files.activated.connect(self.select_video)
        row(left,self.title,self.files)
        self.canvas = label("","screen")
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setMinimumSize(360,200)
        self.canvas.setWordWrap(True)
        self.canvas.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Ignored)
        self.canvas.installEventFilter(self)
        left.addWidget(self.canvas,1)
        self.slider = W.QSlider(Qt.Horizontal)
        self.slider.setRange(0,0)
        self.slider.sliderPressed.connect(self.pause)
        self.slider.valueChanged.connect(self.seek)
        left.addWidget(self.slider)
        self.play = button("播放",self.toggle,True)
        self.back = button("−5 秒",lambda:self.step(-5000))
        self.forward = button("+5 秒",lambda:self.step(5000))
        self.clock = label()
        self.speed = W.QComboBox()
        self.speed.addItems(["0.25×","0.5×","1×","1.5×","2×"])
        self.speed.setCurrentIndex(2)
        self.sound = button("静音",self.mute)
        row(left,self.play,self.back,self.forward,self.clock,None,self.speed,self.sound)
        self.source = label()
        self.source.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.source.setSizePolicy(W.QSizePolicy.Expanding,W.QSizePolicy.Preferred)
        row(left,self.source,button("所在目录",self.show_folder))
        self.badge = label("","status")
        row(right,label("实验说明","heading"),None,self.badge)
        self.summary = label()
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right.addWidget(self.summary)
        self.decision = DecisionBar()
        self.decision.saved.connect(self.decision_saved)
        self.decision.failed.connect(lambda msg: self.feedback.setText(msg))
        right.addWidget(self.decision)
        self.history = W.QTextBrowser()
        self.history.setMinimumSize(280,100)
        self.history.setOpenLinks(False)
        self.history.anchorClicked.connect(self.jump)
        right.addWidget(self.history,1)
        self.author = W.QLineEdit()
        self.author.setPlaceholderText("记录人（姓名或工号）")
        self.author.setMaxLength(80)
        self.author.setClearButtonEnabled(True)
        right.addWidget(self.author)
        self.edit = W.QPlainTextEdit()
        self.edit.setPlaceholderText("补充样品、操作条件、异常现象或结论…")
        self.edit.setMinimumHeight(86)
        self.edit.setMaximumHeight(135)
        right.addWidget(self.edit)
        self.pin = W.QCheckBox("关联当前视频时间")
        self.pin.toggled.connect(self.pin_time)
        right.addWidget(self.pin)
        self.save_btn = button("保存说明",self.save,True)
        self.save_btn.setToolTip("追加一条记录，保留原备注及历史说明（Ctrl+S）")
        right.addWidget(self.save_btn)
        self.feedback = label("","status")
        self.feedback.setWordWrap(True)
        right.addWidget(self.feedback)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.show_frame)
        self.player.durationChanged.connect(self.duration)
        self.player.positionChanged.connect(self.position)
        self.player.playbackStateChanged.connect(self.transport)
        self.player.mediaStatusChanged.connect(self.media_status)
        self.player.errorOccurred.connect(self.failed)
        self.speed.currentIndexChanged.connect(lambda i:self.player.setPlaybackRate((.25,.5,1.,1.5,2.)[i]))
        G.QShortcut(G.QKeySequence.Save,self,activated=self.save)
        bounds = self.canvas.screen().availableGeometry()
        self.resize(min(1230,bounds.width()-30),min(730,bounds.height()-54))
        self.load(Path(target).resolve() if target else next(iter(self.folders()),self.base))

    def folders(self):
        children = (p for p in self.base.glob("*") if (p/"metadata.json").is_file())
        return sorted(children,key=lambda p:(p.name.startswith("UR_"),p.name),reverse=True)

    def ask(self):
        if not self.edit.toPlainText().strip():
            return True
        answer = W.QMessageBox.question(self,"尚有未保存的说明","保存这条实验说明吗？",
                W.QMessageBox.Save|W.QMessageBox.Discard|W.QMessageBox.Cancel,W.QMessageBox.Save)
        if answer == W.QMessageBox.Save:
            return self.save()
        return answer == W.QMessageBox.Discard

    def switch(self,index):
        path = self.sessions.itemData(index)
        if path and not self.load(Path(path)):
            self.sessions.setCurrentIndex(self.sessions.findData(str(self.root)))

    def open_folder(self):
        path = W.QFileDialog.getExistingDirectory(self,"选择含 metadata.json 的实验目录",str(self.base))
        if path:
            if (Path(path)/"metadata.json").is_file():
                self.load(Path(path))
            else:
                W.QMessageBox.warning(self,"未找到实验","请选择含 metadata.json 的实验目录。")

    def open_file(self):
        name,_ = W.QFileDialog.getOpenFileName(self,"打开 MP4",str(self.root or self.base),"视频 (*.mp4 *.MP4)")
        if name:
            self.load(Path(name))

    def show_folder(self):
        G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(self.root)))

    def reload(self):
        self.load(self.file if self.file and self.file.exists() else self.root,refresh=True)

    def load(self,path,refresh=False):
        path = path.resolve()
        selected = path if path.is_file() else None
        folder = path.parent if selected else path
        if not refresh and self.root is not None and not self.ask():
            return False
        if not refresh:
            self.edit.clear()
            self.pin.setChecked(False)
        old = self.file
        position = self.player.position()
        self.root = folder
        self.meta = None
        self.entries = []
        error = ""
        try:
            if (folder/"metadata.json").is_file():
                self.meta = metadata(folder)
                self.entries = read_notes(folder,self.meta)
        except (ValueError,OSError) as exc:
            error = f"无法读取实验说明 · {exc}"
        self.sessions.clear()
        folders = self.folders()
        if folder not in folders:
            folders.insert(0,folder)
        for p in folders:
            self.sessions.addItem(p.name,str(p))
        self.sessions.setCurrentIndex(self.sessions.findData(str(folder)))
        self.sessions.setToolTip(str(folder))
        self.source.setText(folder.name)
        self.source.setToolTip(str(folder))
        exp = self.meta["experiment"] if self.meta else {}
        self.title.setText(str(exp.get("name") or (selected.name if selected else "视频预览")))
        self.title.setToolTip(self.title.text())
        if self.meta:
            self.badge.setText("记录完整" if self.meta.get("status")=="complete" else "记录不完整")
            sample = str(exp.get("sample","未编号"))
            short = self.summary.fontMetrics().elidedText(" ".join(sample.split()),Qt.ElideRight,210)
            self.summary.setText(f"实验物品  {short}   ·   {str(self.meta.get('started',''))[:19].replace('T',' ')}")
        else:
            self.badge.setText("独立视频")
            self.summary.setText("选择实验目录后可添加说明。")
        self.render_notes()
        self.editable = bool(self.meta) and not error
        self.decision.bind(folder,self.meta if self.editable else None,self.entries)
        for item in (self.edit,self.author,self.save_btn):
            item.setEnabled(self.editable)
        self.feedback.setText(error or ("说明按实验保存，原始备注保留。" if self.meta else "此目录没有实验记录。"))
        self.files.clear()
        paths = sorted((p for p in folder.glob("*") if p.is_file() and p.suffix.lower()==".mp4"
                        and not p.name.startswith(".") and not p.name.lower().endswith(".part.mp4")),
                       key=lambda p: (p.name not in NAMES,p.name))
        if selected and selected not in paths:
            paths.insert(0,selected)
        for p in paths:
            self.files.addItem((NAMES[p.name]+"  ·  " if p.name in NAMES else "")+p.name,str(p))
        self.files.setEnabled(bool(paths))
        idx = paths.index(selected) if selected in paths else 0
        self.files.setCurrentIndex(idx if paths else -1)
        self.select_video(idx,position if refresh and old==selected else None)
        return True

    def select_video(self,index,position=None):
        item = self.files.itemData(index)
        self.player.stop()
        self.player.setSource(C.QUrl())
        self.file = Path(item) if item else None
        self.pending = position
        self.picture = G.QImage()
        self.duration(0)
        if self.file:
            self.canvas.setText("正在读取视频…")
            self.player.setSource(C.QUrl.fromLocalFile(str(self.file)))
        else:
            self.canvas.setText("此实验暂无 MP4，可先在右侧填写说明。\n视频导出完成后点击「刷新」。")
        self.transport()

    def duration(self,ms):
        self.slider.setMaximum(int(ms))
        self.position(self.player.position())
        self.transport()

    def position(self,pos):
        if not self.slider.isSliderDown():
            with C.QSignalBlocker(self.slider):
                self.slider.setValue(int(pos))
        self.clock.setText(stamp(pos)+" / "+stamp(self.player.duration()))

    def seek(self,value):
        self.player.setPosition(value)
        self.clock.setText(stamp(value)+" / "+stamp(self.player.duration()))

    def step(self,delta):
        self.seek(max(0,min(self.player.duration(),self.player.position()+delta)))

    def pause(self):
        if self.player.isPlaying():
            self.player.pause()

    def toggle(self):
        if self.player.isPlaying():
            self.pause()
        else:
            if self.player.mediaStatus()==QMediaPlayer.EndOfMedia:
                self.seek(0)
            self.player.play()

    def mute(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.sound.setText("开声" if self.audio.isMuted() else "静音")

    def transport(self,*_):
        ready = self.file is not None and self.player.duration()>0 and self.player.error()==QMediaPlayer.NoError
        for b in (self.play,self.slider,self.speed,self.forward,self.back):
            b.setEnabled(ready)
        self.sound.setEnabled(ready and self.player.hasAudio())
        self.pin.setEnabled(self.editable and (ready or self.pin.isChecked()))
        self.play.setText("暂停" if self.player.isPlaying() else "播放")

    def media_status(self,status):
        if status==QMediaPlayer.LoadedMedia:
            self.player.pause()
            if self.pending is not None:
                self.seek(self.pending)
                self.pending = None
        self.transport()

    def failed(self,code,message):
        self.picture = G.QImage()
        self.canvas.setText("视频无法播放 · "+message)
        self.transport()

    def show_frame(self,frame):
        if frame.isValid() and self.file:
            self.picture = frame.toImage()
            self.paint_picture()

    def paint_picture(self):
        if not self.picture.isNull():
            pix = G.QPixmap.fromImage(self.picture)
            self.canvas.setPixmap(pix.scaled(self.canvas.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def eventFilter(self,obj,event):
        if obj is self.canvas and event.type()==C.QEvent.Resize:
            self.paint_picture()
        return super().eventFilter(obj,event)

    def pin_time(self,on):
        self.pause()
        self.marked = self.player.position() if on else None
        self.pinned_file = self.file.name if on else None
        self.pin.setText("已关联  "+stamp(self.marked)+"  ·  "+NAMES.get(self.pinned_file,"视频") if on else "关联当前视频时间")
        self.pin.setToolTip(self.pinned_file or "暂停并记下当前时间")

    def decision_saved(self, entries):
        self.entries = entries
        self.render_notes()
        self.feedback.setText("人工判断已保存，原始数据保留。")

    def render_notes(self):
        parts = []
        def text(value):
            return escape(str(value)).replace("\n","<br>")
        if self.meta:
            initial = self.meta["experiment"].get("notes","无")
            sample = self.meta["experiment"].get("sample","未编号")
            if len(str(sample)) > 14:
                parts.append(f'<b>实验物品</b><br>{text(sample)}')
            parts.append(f'<b>采集时实验说明</b><br>{text(initial)}')
        for i in range(len(self.entries)-1,-1,-1):
            e = self.entries[i]
            tag = ""
            if e.get("position_ms") is not None:
                tag = f'<br><a href="note:{i}">{text(e["video"])} · {stamp(e["position_ms"])}</a>'
            date = text(e["created_at"][:19].replace("T"," "))
            parts.append(f'<b>{text(e["author"])}</b> &nbsp; <small style="color:#567187">{date}</small>{tag}<br>{text(e["text"])}')
        if not self.entries:
            parts.append('<span style="color:#607e8f">暂无后补说明</span>')
        self.history.setHtml("".join("<p>"+p+"</p>" for p in parts))

    def jump(self,url):
        if url.scheme()!="note" or not url.path().isdigit():
            return
        index = int(url.path())
        if index>=len(self.entries):
            return
        note = self.entries[index]
        idx = self.files.findData(str(self.root/note["video"]))
        if idx<0:
            self.feedback.setText("未找到标记对应的视频，请检查实验目录。")
            return
        self.pause()
        if idx!=self.files.currentIndex():
            self.files.setCurrentIndex(idx)
            self.select_video(idx,note["position_ms"])
        else:
            self.seek(note["position_ms"])

    def save(self):
        if not self.editable:
            return False
        try:
            entries = append_note(self.root,self.meta,self.author.text(),self.edit.toPlainText(),
                        self.pinned_file,self.marked)
        except (OSError,ValueError) as exc:
            self.feedback.setText(f"未保存 · {exc}")
            return False
        self.entries = entries
        self.decision.display(entries)
        self.edit.clear()
        self.pin.setChecked(False)
        self.render_notes()
        self.feedback.setText(f"已保存第 {len(entries)} 条 · {NOTES}")
        return True

    def closeEvent(self,event):
        if not self.ask():
            event.ignore()
            return
        self.player.stop()
        self.player.setSource(C.QUrl())
        event.accept()


if __name__=="__main__":
    configure_input_method()
    app = W.QApplication([])
    app.setDesktopFileName("touch-what-matters-player")
    app.setWindowIcon(G.QIcon(str(HERE/"player.svg")))
    window = Review(sys.argv[1] if len(sys.argv)>1 else None)
    window.show()
    sys.exit(app.exec())
