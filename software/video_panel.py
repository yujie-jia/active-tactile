"""Scene preview and independent post-recording chart and video exports."""
import subprocess
import sys
from pathlib import Path
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from scene_camera import SceneCamera, SceneRecording, candidates


class VideoPanel(W.QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle("视频与实拍  ·  Touch What Matters")
        self.camera=None
        self.recording=None
        self.waiting=[]
        self.exports={}
        self.charts={}
        self.button=W.QPushButton("视频 / 实拍")
        self.button.clicked.connect(self.open_panel)
        box=W.QVBoxLayout(self)
        box.setContentsMargins(18,16,18,16)
        box.setSpacing(10)
        self.auto=W.QCheckBox("每组保存后自动生成指标视频，已连接实拍时同时生成对照视频")
        self.auto.setChecked(not w.cfg["mock"])
        box.addWidget(self.auto)
        tip=W.QLabel("第二机位  ·  接入 V4L2 摄像头或虚拟视频设备后刷新列表。")
        if w.cfg["mock"]:
            tip.setText("模拟模式  ·  仅预览触觉画面，不连接第二机位。")
        box.addWidget(tip)
        row=W.QHBoxLayout()
        box.addLayout(row)
        self.devices=W.QComboBox()
        self.devices.setMinimumWidth(266)
        self.devices.setMaximumWidth(340)
        self.devices.currentTextChanged.connect(self.devices.setToolTip)
        row.addWidget(self.devices,1)
        self.scan=W.QPushButton("刷新")
        self.scan.clicked.connect(self.refresh)
        row.addWidget(self.scan)
        self.connect_btn=W.QPushButton("连接实拍")
        self.connect_btn.setObjectName("main")
        self.connect_btn.clicked.connect(self.toggle)
        row.addWidget(self.connect_btn)
        self.preview=W.QLabel("先连接视触觉设备，再选择第二机位")
        self.preview.setObjectName("panel")
        self.preview.setFixedSize(528,297)
        self.preview.setAlignment(C.Qt.AlignCenter)
        box.addWidget(self.preview)
        self.message=W.QLabel("实拍默认关闭。关闭本面板后，已连接的实拍仍会随实验录制。")
        self.message.setWordWrap(True)
        self.message.setFixedWidth(528)
        box.addWidget(self.message)
        row=W.QHBoxLayout()
        box.addLayout(row)
        self.export_btn=W.QPushButton("导出当前实验视频")
        self.export_btn.clicked.connect(self.export_current)
        row.addWidget(self.export_btn)
        self.chart_btn=W.QPushButton("生成对照图")
        self.chart_btn.setToolTip("重新计算当前实验的三条曲线，保存到实验数据对照.png")
        self.chart_btn.clicked.connect(lambda: self.launch_chart(self.w.last_path))
        row.addWidget(self.chart_btn)
        self.folder=W.QPushButton("打开数据目录")
        self.folder.clicked.connect(w.show_folder)
        row.addWidget(self.folder)
        self.done=W.QPushButton("返回")
        self.done.clicked.connect(self.hide)
        row.addWidget(self.done)
        for b in self.findChildren(W.QPushButton):
            b.setAutoDefault(False)
        self.timer=C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(150)

    def open_panel(self):
        if not self.camera and not self.w.job:
            self.refresh()
        self.tick()
        self.controls()
        self.show()
        self.raise_()

    def refresh(self):
        self.devices.clear()
        if self.w.cfg["mock"]:
            self.devices.addItem("模拟预览 · 第二机位已关闭", None)
            return
        if not self.w.acq:
            self.preview.setText("已打开实验，可导出视频和对照图" if self.w.history else "请先连接视触觉设备")
            return
        try:
            devices=candidates(self.w.acq.cfg)
            self.devices.addItem("选择实拍摄像头…",None)
            for device in devices:
                i,name,_=device
                self.devices.addItem(f"/dev/video{i}   {name}",device)
                if "ivcam" in name.lower():
                    self.devices.setCurrentIndex(self.devices.count()-1)
            self.preview.setText("选择第二机位后点击「连接实拍」")
        except Exception as exc:
            self.message.setText(f"相机枚举失败 · {exc}")

    def toggle(self):
        if self.camera:
            self.release()
        elif self.w.acq and not self.w.job and self.devices.currentData():
            self.camera=SceneCamera(self.w.acq.cfg,tuple(self.devices.currentData()))
            self.preview.setText("正在打开第二机位…")
            self.message.setText("确认画面来自第二机位且持续更新。建议横屏，720p、30 fps。")
        self.tick()

    def release(self):
        if self.camera:
            self.camera.stop.set()
            self.camera=None
        self.devices.clear()
        self.preview.setText("实拍已断开，请刷新设备列表")
        self.button.setText("视频 / 实拍")

    def begin(self,job):
        self.recording=None
        self.auto_for_job=self.auto.isChecked()
        if self.camera and self.camera.ready():
            try:
                self.recording=SceneRecording(job,self.camera.device[1])
            except Exception as exc:
                self.tell(f"第二机位无法启动录制 · {exc}","错误")
                return
            self.camera.recording=self.recording
            self.w.log.add("视频","同步录制实拍 · "+self.camera.device[1])
        elif self.camera:
            self.w.log.add("视频","第二机位尚未就绪，本组仅保存触觉和机械臂指标","警告")

    def end(self,job):
        # Raw files are closed. A chart does not require a scene camera or video export.
        if not job.failure:
            self.launch_chart(job.root)
        else:
            self.w.log.add("对照图","原始数据写入失败，未启动自动绘图","警告")
        if self.camera:
            self.camera.recording=None
        if self.recording or getattr(self,"auto_for_job",False):
            self.waiting.append((job,self.recording,self.auto_for_job))
        self.recording=None
        self.tick()

    def tell(self,msg,level="信息"):
        self.message.setText(msg)
        self.w.log.add("视频",msg,level)

    def export_current(self):
        self.launch(self.w.last_path)

    @staticmethod
    def start_worker(root,script,log):
        with (root/log).open("wb") as out:
            return subprocess.Popen([sys.executable,"-X","utf8",str(Path(__file__).with_name(script)),str(root)],
                                    stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,start_new_session=True)

    def launch_chart(self,root):
        if root in self.charts or not (root/"metadata.json").is_file():
            return
        try:
            self.charts[root]=self.start_worker(root,"comparison.py","comparison.log")
            self.w.log.add("对照图",f"正在后台生成实验数据对照图 · {root.name}")
        except OSError as exc:
            self.w.log.add("对照图",f"未能启动绘图 · {exc}","错误")

    def check_charts(self):
        for root,proc in list(self.charts.items()):
            code=proc.poll()
            if code is None:
                continue
            del self.charts[root]
            if code or not (root/"实验数据对照.png").is_file():
                self.w.log.add("对照图",f"生成失败 · 请查看 {root.name} 下的 comparison.log","错误")
            else:
                self.w.log.add("对照图",f"已生成实验数据对照.png · {root.name}","完成")

    def launch(self,root):
        if root in self.exports or not (root/"metadata.json").is_file():
            return
        try:
            self.exports[root]=self.start_worker(root,"demo_video.py","video_export.log")
            self.tell(f"正在后台生成视频 · {root.name}")
        except OSError as exc:
            self.tell(f"导出未启动 · {exc}","错误")

    def tick(self):
        w=self.w
        self.check_charts()
        cam=self.camera
        if cam and cam.error:
            self.tell(f"实拍连接失败 · {cam.error}。触觉采集继续。","警告")
            self.release()
            cam=None
        if w.cfg["mock"] and not cam and self.isVisible():
            picture = w.image.pixmap()
            if picture and not picture.isNull():
                self.preview.setPixmap(picture.scaled(
                    self.preview.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation))
            else:
                self.preview.setText("等待模拟采集或回放画面")
        if cam:
            ready=cam.ready()
            self.button.setText(("实拍录制中" if self.recording else "实拍已连接") if ready else "实拍无信号")
            if self.isVisible():
                if ready:
                    frame=cam.latest[1]
                    h,b=frame.shape[:2]
                    im=G.QImage(frame.data,b,h,frame.strides[0],G.QImage.Format_BGR888)
                    self.preview.setPixmap(G.QPixmap.fromImage(im).scaled(
                        self.preview.size(),C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
                else:
                    self.preview.setText("等待实拍画面，请检查视频设备连接")
        elif self.exports:
            self.button.setText("视频生成中")
        else:
            self.button.setText("视频 / 实拍")
        for item in self.waiting[:]:
            job,recording,auto=item
            if recording and not recording.done.is_set():
                continue
            self.waiting.remove(item)
            if recording and recording.error:
                self.tell("实拍保存失败 · "+recording.error,"警告")
            elif recording:
                self.tell(f"已保存 scene.mp4 · 队列丢帧 {recording.drops}","警告" if recording.drops else "完成")
            if auto and not job.failure:
                self.launch(job.root)
        for root,proc in list(self.exports.items()):
            code=proc.poll()
            if code is None:
                continue
            del self.exports[root]
            if code:
                self.tell(f"导出失败 · 请查看 {root.name} 下的 video_export.log","错误")
            else:
                names="dashboard.mp4"+(" 和 demo.mp4" if (root/"demo.mp4").is_file() else "")
                self.tell(f"已生成 {names} · {root.name}","完成")
        if self.isVisible():
            self.controls()

    def controls(self):
        w=self.w
        idle=not w.job and not w.operator.pending
        live=idle and w.acq is not None and not w.history and not w.acq.cfg["mock"]
        self.devices.setEnabled(live and not self.camera)
        self.scan.setEnabled(live and not self.camera)
        self.connect_btn.setEnabled(live and bool(self.camera or self.devices.currentData()))
        self.connect_btn.setText("断开实拍" if self.camera else "连接实拍")
        self.auto.setEnabled(idle)
        self.chart_btn.setText("绘图中…" if w.last_path in self.charts else "生成对照图")
        self.chart_btn.setEnabled(idle and not w.automating and w.last_path not in self.charts
                                  and (w.last_path/"metadata.json").is_file())
        self.export_btn.setEnabled(idle and not w.automating and w.last_path not in self.exports
            and not any(j.root==w.last_path for j,_,_ in self.waiting)
            and (w.last_path/"metadata.json").is_file())

    def shutdown(self):
        self.release()
        self.timer.stop()
        for _,rec,_ in self.waiting:
            if rec:
                rec.thread.join()
        self.tick()
        # Simulated sessions can live in temporary folders removed on window exit.
        if self.w.cfg["mock"]:
            for process in self.charts.values():
                process.wait()
            self.check_charts()
