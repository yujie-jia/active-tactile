from pathlib import Path
import time
import sys
import subprocess
import shutil
import numpy as np
import pyqtgraph as pg
import cv2
from markers import Grid
from experiment_ui import DecisionBar, ItemField, notes_field
from v4l_devices import preferred_camera
from run_log import RunLog
from motion_stop import OperatorStop
from video_panel import VideoPanel
from display_filter import display_series
from PySide6 import QtWidgets as W, QtCore as C, QtGui as G
from acquisition import Acquisition, config, camera_capture
from replay import PHASES, Replay

Qt = C.Qt
COLORS = ("#126cce","#00876d","#d05026")
STYLE = """
QWidget{font:10pt "Noto Sans CJK SC";color:#193349;background:#f0f4f7}
QLabel#brand{font: bold 16pt "DejaVu Sans";color:#103651}
QLabel#panel{background:#102337;color:#d0e3ee;border-radius:8px}
QLabel#status{background:#dcecf0;color:#15566a;padding:6px;border-radius:5px}
QPushButton,QComboBox,QLineEdit{background:white;border:1px solid #c5d3df;border-radius:5px;padding:5px}
QPushButton{padding:6px 12px;font-weight:600}
QPushButton:hover{border-color:#147c88;color:#147c88}
QPushButton#main{background:#006f74;border:none;color:white}
QPushButton#stop{background:#af3540;color:white}
QPushButton#main:disabled,QPushButton:disabled,QLineEdit:disabled,QComboBox:disabled{color:#8fa0ac;background:#e4ebf1}
QSlider::groove:horizontal{height:5px;background:#c6d5e0}
QSlider::handle:horizontal{width:14px;background:#027e87;margin:-5px 0;border-radius:6px}
"""


def line(layout,*items):
    row = W.QHBoxLayout()
    layout.addLayout(row)
    for x in items:
        if x is None:
            row.addStretch()
        else:
            row.addWidget(W.QLabel(x) if isinstance(x,str) else x)


def button(text, action, name=""):
    w = W.QPushButton(text)
    w.setObjectName(name)
    w.clicked.connect(lambda: action())
    return w


def combo(values):
    w = W.QComboBox()
    w.addItems(values)
    return w


def entry(hint, width=None):
    w = W.QLineEdit()
    w.setPlaceholderText(hint)
    if width:
        w.setFixedWidth(width)
    return w


def rate(ts):
    return (len(ts)-1)*1e9/(ts[-1]-ts[0]) if len(ts)>1 and ts[-1]>ts[0] else 0.


class Dashboard(W.QWidget):
    def __init__(self, mock=False):
        super().__init__()
        sys.setswitchinterval(.001)
        self.cfg = config(mock)
        self.camera_defaults = self.cfg.copy()
        self.setWindowTitle("Touch What Matters   /   采集与回放")
        self.setStyleSheet(STYLE)
        screen = self.screen().availableGeometry()
        self.resize(min(screen.width()-32,1240),min(screen.height()-72,790))
        self.acq = self.job = self.history = None
        self.automating = False
        self.last_path = Path(self.cfg["data_dir"])
        self.last_path.mkdir(exist_ok=True, parents=True)
        self.grid = self.current_frame = None
        self.grid_source = ''
        self.playing = False
        self.ticks = []
        self.last_disk = -1e10
        self.cursors = []
        self.plots = []
        self.curves = []
        base = W.QVBoxLayout(self)
        base.setContentsMargins(18,12,18,14)
        base.setSpacing(9)
        brand = W.QLabel("Touch What Matters")
        brand.setObjectName("brand")
        self.mode = W.QLabel("模拟数据" if mock else "实时监视")
        self.record_state = W.QLabel("未记录")
        self.open_btn = button("打开实验", self.open_history)
        self.live_btn = button("返回采集", self.back)
        self.folder = button("数据目录", self.show_folder)
        self.review_btn = button("MP4 / 说明",self.open_review)
        self.review_btn.setToolTip("播放当前实验视频、追记实验说明或打开历史记录")
        self.log_btn = button('运行日志',self.toggle_log)
        self.log_btn.setToolTip("切换实时画面与运行日志（Ctrl+L）")
        self.log_btn.setShortcut("Ctrl+L")
        self.operator = OperatorStop(self)
        line(base,brand,self.mode,None,self.record_state,self.review_btn,self.log_btn,self.open_btn,self.live_btn,self.folder,self.operator.button)
        base.addWidget(self.operator.banner)
        self.ip = entry("UR IP",135)
        self.ip.setText(self.cfg["robot_ip"])
        self.backend = combo(["V4L2"])
        self.backend.setCurrentText(self.cfg["backend"])
        if mock:
            self.ip.setText("SIM")
            self.backend.setItemText(0,"模拟")
        self.backend.currentIndexChanged.connect(self.refresh)
        self.device = combo([])
        self.device.setMinimumWidth(190)
        self.device.setMaximumWidth(300)
        self.device.currentTextChanged.connect(self.device.setToolTip)
        self.refresh_btn = button("刷新",self.refresh)
        self.connect_btn = button("连接设备", self.connect_live, "main")
        self.stats = W.QLabel("未连接")
        self.video = VideoPanel(self)
        line(base,"UR",self.ip,self.backend,self.device,self.refresh_btn,self.connect_btn,self.video.button,None,self.stats)
        self.status = W.QLabel("选择设备并连接，核对画面后可按需取静止参考。")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        base.addWidget(self.status)
        self.pages = W.QStackedWidget()
        base.addWidget(self.pages,1)
        monitor = W.QWidget()
        body = W.QHBoxLayout(monitor)
        body.setContentsMargins(0,0,0,0)
        self.pages.addWidget(monitor)
        self.log = RunLog(Path(__file__).resolve().parent/"logs")
        self.pages.addWidget(self.log)
        self.log.changed.connect(self.log_badge)
        self.log.add("系统","模拟采集已启动，不连接真实设备" if mock else "触觉采集软件已启动，等待连接")
        self.seen = set()
        left = W.QVBoxLayout()
        right = W.QVBoxLayout()
        body.addLayout(left,5)
        body.addLayout(right,6)
        self.sync = W.QLabel("等待图像")
        self.view = combo(["原图 / 位移 / 热力图","连续热力图","完整原图"])
        self.view.currentIndexChanged.connect(lambda: self.paint_frame(self.current_frame))
        line(left,self.view,None,self.sync)
        self.image = W.QLabel("USB CAMERA")
        self.image.setMinimumSize(315,210)
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setObjectName("panel")
        self.image.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Ignored)
        left.addWidget(self.image,1)
        self.marker_status = W.QLabel('取静止参考后显示 4 × 6 位移热力图')
        left.addWidget(self.marker_status)
        self.values = W.QLabel("等待 TCP 数据")
        self.values.setMinimumHeight(98)
        self.values.setTextFormat(Qt.PlainText)
        left.addWidget(self.values)
        self.channel = combo(["力  ·  N","力矩  ·  N·m"])
        self.subtract = W.QCheckBox("减去静止参考")
        self.zero_btn = button("取静止参考",self.zero)
        line(right,self.channel,self.subtract,None,self.zero_btn)
        self.smooth = combo(['原始波形','平滑','强平滑'])
        self.smooth.setCurrentIndex(1)
        self.axis = combo(['三轴','仅 X','仅 Y','仅 Z'])
        self.bin_text = W.QLabel()
        legend = ''.join(f'<b style="color:{c}">━ {n}</b>&nbsp;&nbsp;' for c,n in zip(COLORS,'XYZ'))
        line(right,'显示',self.smooth,self.axis,legend,None,self.bin_text)
        self.smooth.currentIndexChanged.connect(self.refresh_plot)
        self.axis.currentIndexChanged.connect(self.refresh_plot)
        for title in ["力 / N","TCP 相对位移 / mm"]:
            plot = pg.PlotWidget(background="white")
            plot.setMinimumHeight(115)
            plot.setLabel("left",title)
            plot.showGrid(x=True,y=True,alpha=.16)
            plot.setMenuEnabled(False)
            plot.hideButtons()
            plot.setMouseEnabled(x=False,y=False)
            for axis in ("left","bottom"):
                plot.getAxis(axis).setTextPen("#435970")
                plot.getAxis(axis).enableAutoSIPrefix(False)
            # Axis colours are shown outside the data area.
            self.curves.append([plot.plot(pen=pg.mkPen(c,width=1.8),name=n)
                                for n,c in zip("XYZ",COLORS)])
            cursor = pg.InfiniteLine(angle=90,pen=pg.mkPen("#17304a",width=1.5))
            plot.addItem(cursor,ignoreBounds=True)
            self.cursors.append(cursor)
            right.addWidget(plot,1)
            self.plots.append(plot)
        self.plots[1].setLabel("bottom","时间 / s")
        self.channel.currentIndexChanged.connect(self.refresh_plot)
        self.subtract.toggled.connect(self.refresh_plot)

        self.form = W.QWidget()
        form = W.QVBoxLayout(self.form)
        form.setContentsMargins(0,0,0,0)
        self.title = entry("实验名称（默认按时间生成）")
        self.sample = ItemField()
        self.notes = notes_field()
        self.notes.setToolTip("随实验保存为原始备注。记录完成后可点上方「MP4 / 说明」补写。")
        self.cycles_btn = W.QPushButton("配置三循环…")
        self.cycles_btn.setObjectName("main")
        self.cycles_btn.setToolTip("重新读取当前起点并确认三轮参数。每组需输入 RUN，数据单独保存。")
        self.preview_btn = button("三循环预览…", self.preview_cycles)
        self.preview_btn.setVisible(mock)
        self.start_btn = button("开始记录", self.record,"main")
        self.end_btn = button("仅停止记录",self.finish)
        line(form,self.title,self.sample,self.notes,self.preview_btn,self.cycles_btn,self.start_btn,self.end_btn)
        self.cycle = combo(["循环 1","循环 2","循环 3"])
        self.phase_buttons = [button(s,lambda phase=s:self.mark(phase)) for s in PHASES]
        self.event_note = entry("事件备注")
        self.phases = W.QWidget()
        stages = W.QVBoxLayout(self.phases)
        stages.setContentsMargins(0,0,0,0)
        line(stages,self.cycle,*self.phase_buttons,self.event_note)
        form.addWidget(self.phases)
        base.addWidget(self.form)
        self.transport = W.QWidget()
        transport = W.QVBoxLayout(self.transport)
        transport.setContentsMargins(0,0,0,0)
        self.play = button("播放",self.toggle)
        self.slider = W.QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self.seek)
        self.slider.sliderPressed.connect(self.pause)
        self.event_list = combo([])
        self.event_list.setMinimumWidth(220)
        self.event_list.setMaximumWidth(360)
        self.event_list.activated.connect(self.jump)
        self.clock = W.QLabel()
        line(transport,self.play,self.slider,self.clock,self.event_list)
        base.addWidget(self.transport)
        self.decision = DecisionBar(show_session=True)
        self.decision.failed.connect(lambda msg: self.notice(msg,True,"记录"))
        base.addWidget(self.decision)
        self.path = W.QLabel(str(self.last_path))
        self.path.setWordWrap(True)
        self.path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        base.addWidget(self.path)
        self.refresh()
        self.state()
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(80)

    def log_badge(self):
        if self.pages.currentIndex()==1:
            return
        n = self.log.unread
        self.log_btn.setText(f"运行日志  ({n})" if n else "运行日志")
        self.log_btn.setStyleSheet("background:#fff0da;color:#9b3919" if n else "")
        self.log_btn.setShortcut("Ctrl+L")

    def toggle_log(self):
        if self.pages.currentIndex()==0:
            self.pages.setCurrentIndex(1)
            self.log.unread = 0
            self.log_btn.setText('返回回放' if self.history else '返回监视')
            self.log_btn.setStyleSheet("background:#006f74;color:white")
            self.log_btn.setShortcut("Ctrl+L")
            self.log.scroll()
        else:
            self.pages.setCurrentIndex(0)
            self.log_badge()

    def notice(self,msg,error=False,source="系统",level=None):
        self.log.add(source,msg,level or ("错误" if error else "信息"))
        self.status.setTextFormat(Qt.PlainText)
        self.status.setStyleSheet("background:#ffe1d6;color:#902d17" if error else "")
        self.status.setText(msg)

    def refresh(self):
        self.device.clear()
        if self.cfg["mock"]:
            self.device.addItem("SIM · USB", (0,"SIM",""))
            return
        try:
            candidates = camera_capture.devices(self.backend.currentText())
            preferred = preferred_camera(self.camera_defaults, candidates)
            for idx,name,path in candidates:
                self.device.addItem(f"/dev/video{idx}  {name}",(idx,name,path))
            self.device.setCurrentIndex(candidates.index(preferred) if preferred else -1)
            if not candidates:
                self.notice("未找到 V4L2 采集设备，请检查相机连接和读取权限后刷新。",True)
            elif not preferred:
                self.notice("未找到配置的触觉相机，请核对设备后手动选择。",True)
        except Exception as exc:
            self.notice(str(exc),True)

    def open_review(self):
        # A separate process keeps video decoding and note dialogs off the acquisition loop.
        if self.automating or self.operator.pending:
            return
        root = self.last_path
        if self.job and not (root/"metadata.json").exists():
            self.notice("实验目录正在创建，请稍后重试。")
            return
        args = [sys.executable, str(Path(__file__).with_name("review.py"))]
        if (root/"metadata.json").exists():
            args.append(str(root))
        try:
            with (self.log.path.parent/"launcher.log").open("ab") as log:
                subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL,start_new_session=True)
            self.log.add("视频","打开实验播放器 · "+(root.name if len(args)>2 else "最近实验"))
        except OSError as exc:
            self.notice(f"播放器未能启动 · {exc}",True)

    def show_folder(self):
        G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(self.last_path)))

    def state(self):
        live = self.acq is not None
        replay = self.history is not None
        self.operator.update()
        busy = self.job is not None or self.automating or self.operator.pending
        writing = not self.automating and self.job is not None and not self.job.closing.is_set()
        for w in (self.ip,self.backend,self.device,self.refresh_btn):
            w.setEnabled(not (live or replay or busy or self.cfg["mock"]))
        if self.operator.blocked:
            self.ip.setEnabled(False)
        self.connect_btn.setEnabled(not (busy or replay))
        self.connect_btn.setText("断开" if live else "连接设备")
        self.zero_btn.setEnabled(live and not busy)
        seq = self.operator.sequence
        linked = seq is not None and not self.cfg["mock"]
        self.cycles_btn.setVisible(linked and not replay)
        self.cycles_btn.setEnabled(linked and live and not busy and not replay
                                   and not self.operator.blocked and self.acq.reference is not None)
        self.cycles_btn.setText("再次运行三循环…" if linked and seq.previous_values else "配置三循环…")
        self.preview_btn.setEnabled(self.cfg["mock"] and live and not busy)
        self.start_btn.setEnabled(live and not busy and not self.operator.blocked)
        self.end_btn.setEnabled(writing)
        for w in (self.title,self.sample,self.notes):
            w.setEnabled(not busy)
        for w in [self.cycle,self.event_note,*self.phase_buttons]:
            w.setEnabled(writing)
        self.phases.setVisible(self.decision.isHidden() or busy)
        self.decision.setEnabled(not busy)
        self.form.setVisible(not replay)
        self.transport.setVisible(replay)
        self.review_btn.setEnabled(not self.automating and not self.operator.pending)
        self.open_btn.setEnabled(not busy and not self.operator.blocked)
        self.live_btn.setVisible(replay)
        ref = self.history.meta["reference"] if replay else (self.acq.reference if live else None)
        self.subtract.setEnabled(bool(ref))
        if not ref:
            self.subtract.setChecked(False)

    def connect_live(self):
        if self.acq:
            self.disconnect_devices()
            return
        if not self.device.currentData():
            self.notice('请先选择相机',True,'相机','警告')
            return
        if self.operator.blocked and self.ip.text().strip()!=self.operator.target:
            self.notice('STOP 反馈未核实，请先重新连接原控制柜。',True)
            return
        idx,name,path = self.device.currentData()
        self.cfg.update(robot_ip=self.ip.text().strip(),camera_index=idx,camera_name=name,
                        camera_path=path,backend=self.backend.currentText())
        self.seen.clear()
        self.log.add("机械臂",f"正在连接 {self.cfg['robot_ip']}:30004，建立 RTDE 只读接收通道" if not self.cfg["mock"] else "模拟 UR 数据源")
        self.log.add("相机",f"打开 {name}  ·  设备 {idx}  ·  {self.cfg['backend']}")
        self.operator.banner.setVisible(self.operator.blocked)
        self.acq = Acquisition(self.cfg)
        self.record_state.setText('未记录')
        self.notice("正在连接 · 请核对图像和工具配置")
        self.state()

    def disconnect_devices(self,reason=""):
        self.video.release()
        if self.acq:
            self.acq.shutdown(reason)
            if not self.automating:
                self.acq.join()
            self.acq = None
        self.stats.setText("未连接")
        self.grid = self.current_frame = None
        self.marker_status.clear()
        self.image.setText("无实时画面")
        self.sync.clear()
        self.values.clear()
        for group in self.curves:
            for curve in group:
                curve.clear()
        self.notice(reason or '已断开',bool(reason),'设备')
        self.state()

    def zero(self):
        try:
            self.acq.zero()
            self.grid = Grid(self.acq.reference_frame,self.cfg.get('markers'),self.cfg['mock'])
            self.grid_source = '静止参考'
            self.state()
            self.subtract.setChecked(True)
            count = len(self.grid.templates)
            self.notice(f'已保存静止参考 · {count}/24 个标记点，原始数据不变', source='参考',
                        level='完成' if count==24 else '警告')
        except ValueError as e:
            self.notice(str(e),True,'参考','警告')

    def preview_cycles(self):
        if not self.cfg["mock"] or not self.acq or not self.acq.rows or self.job:
            return
        from motion_dialog import MotionDialog
        d = MotionDialog(self, "SIM", list(self.acq.rows[-1][8:14]))
        d.setWindowTitle("模拟预览 · 悬空三循环参数")
        d.code.setPlaceholderText("仅预览参数，不连接设备或执行运动")
        d.code.setEnabled(False)
        d.submit.hide()
        d.hint.setText("仅模拟预览，可修改三轮参数查看目标 Z。")
        d.exec()
        d.deleteLater()

    def record(self, plan=None):
        # 手动记录可直接保存原始数据，三循环联动仍需静止参考。
        if plan is not None and not self.acq.reference:
            self.notice('三循环联动需要静止参考',True,'参考','警告')
            return
        sample,notes = self.sample.text(),self.notes.toPlainText()
        if not sample.strip() or not notes.strip():
            self.notice("请填写本组的实验物品和实验说明，不能只填空白。",True,"记录","警告")
            (self.sample if not sample.strip() else self.notes).setFocus()
            return
        try:
            fields = dict(name=self.title.text(),sample=sample,notes=notes)
            if plan:
                fields["motion"] = plan
            self.job = self.acq.record(fields)
        except Exception as e:
            self.notice(str(e),True,'记录','错误')
            return
        self.decision.bind(None,None)
        self.cycle.setCurrentIndex(0)
        self.last_path = self.job.root
        self.video.begin(self.job)
        self.path.setText(str(self.last_path))
        self.log.add("记录",f"开始记录 · {self.last_path}")
        if not plan:
            self.notice("正在记录 · 先保留静止基线，再手动标注阶段。停止记录只结束采集。",source="记录")
        self.state()

    def finish(self):
        self.acq.finish()
        self.state()
        self.notice('正在刷盘并计算采集质量…',source='记录')

    def mark(self,phase):
        n = self.cycle.currentIndex()+1
        self.acq.mark(n,phase,self.event_note.text())
        self.event_note.clear()
        self.notice(f"已标注 · 循环 {n} / {phase}")
        if phase=="结束" and n<3:
            self.cycle.setCurrentIndex(n)

    def paint_frame(self,frame):
        self.current_frame = frame
        if frame is None:
            self.marker_status.setText('无有效图像')
            self.image.setText("无有效匹配帧")
            return
        self.marker_status.setStyleSheet("")
        if self.view.currentIndex()==2:
            self.marker_status.setText("相机完整画面")
        elif self.grid is None:
            self.marker_status.setText("取静止参考后显示 4 × 6 位移热力图")
        else:
            frame, mag, _ = self.grid.render(frame, self.view.currentIndex()==1)
            count = np.isfinite(mag).sum()
            msg = f"{self.grid_source}   ·   有效 {count}/24"
            if count:
                k = int(np.nanargmax(mag))
                msg += f"   ·   峰值 {mag[k]:.2f} px  ({k//4+1} 行 {k%4+1} 列)"
            if count<24:
                self.marker_status.setStyleSheet("color:#bc4315")
                msg += "   ·   存在失配"
            self.marker_status.setText(msg)
        h,w = frame.shape[:2]
        q = G.QImage(frame.data,w,h,frame.strides[0],G.QImage.Format_BGR888)
        self.image.setPixmap(G.QPixmap.fromImage(q).scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def draw(self,rows,origin,ref,index=-1,redraw=True):
        x = (rows[:,0]-origin)/1e9
        moment = self.channel.currentIndex()
        units = "N·m" if moment else "N"
        vals = rows[:,2:8]
        if ref and self.subtract.isChecked():
            vals = vals-ref["force"]
        vals = vals[:,moment*3:moment*3+3]
        pos = rows[:,8:11]*1000
        delta = pos-(np.array(ref["xyz"])*1000 if ref else pos[0])
        if redraw:
            self.plots[0].setLabel("left","力矩 / N·m" if moment else "力 / N")
            mode = self.smooth.currentIndex()
            tx,signals = display_series(x,np.column_stack((vals,delta)),mode)
            self.bin_text.setText(f"曲线 {len(tx)} 点  ·  瞬时读数")
            for p,group,y,span in zip(self.plots,self.curves,(signals[:,:3],signals[:,3:]),(.04 if moment else .5,.08)):
                selected = self.axis.currentIndex()
                for j,curve in enumerate(group):
                    curve.setVisible(selected in (0,j+1))
                    curve.setData(tx,y[:,j])
                p.setLimits(minYRange=span if mode else 1e-7)
                p.enableAutoRange(axis='y')
                p.setXRange(x[0],max(x[0]+.2,x[-1]),padding=.015)
        for c in self.cursors:
            c.setPos(x[index])
        def triple(v):
            return "    ".join(f"{a} {b:+.3f}" for a,b in zip("XYZ",v))
        v = rows[index]
        force_delta = np.linalg.norm(v[2:5]-np.array(ref['force'][:3])) if ref else None
        force_text = f'    |ΔF| {force_delta:.2f} N' if ref else ''
        self.values.setText(f"{units}    {triple(vals[index])}\nmm    {triple(pos[index])}\n"
                            f"rad    {triple(v[11:14])}\nΔ mm    {triple(delta[index])}\n"
                            f"Robot {v[20]:.0f}    Safety {v[21]:.0f}    ·    {'静止参考' if ref else '窗口起点'}{force_text}")

    def tick(self):
        now = time.perf_counter_ns()
        self.ticks.append(now)
        if len(self.ticks)>5000:
            del self.ticks[:1000]
        if self.playing:
            h = self.history
            target = self.play_start + now-self.play_wall
            idx = np.searchsorted(h.times,target)
            self.slider.setValue(min(int(idx),len(h.times)-1))
            if idx>=len(h.times)-1:
                self.pause()
        s = self.job
        if s:
            if not s.thread.is_alive():
                msg = s.failure or s.reason
                self.record_state.setText("不完整" if msg else "已保存")
                self.notice(msg or "保存完成 · 可打开实验回放，质量统计见 qc.json",bool(msg),"记录","错误" if msg else "完成")
                self.log.add("记录",f"{'未完整保存' if msg else '已保存'} · {s.root}")
                self.job = None
                self.sample.clear()
                self.notes.clear()
                self.decision.bind(s.root,s.meta)
                self.video.end(s)
                self.state()
            else:
                self.record_state.setText("刷盘中" if s.closing.is_set() else f"● REC   {(now-s.meta['start_ns'])/1e9:.1f} s")
                if any(s.drops.values()):
                    self.notice(f"队列丢样 {s.drops}",True,'记录')
        a = self.acq
        if not a:
            return
        error = a.health()
        if error:
            self.disconnect_devices(error)
            return
        rows,frames,frame = a.preview()
        if now-self.last_disk>1e9:
            self.last_disk = now
            self.free = shutil.disk_usage(self.cfg["data_dir"]).free/2**30
            if self.free*1024<self.cfg["reserve_mb"]:
                self.notice("磁盘空间不足，请更换数据目录或清理磁盘",True,'存储')
        fs = rate(frames)
        hz = rate([r[0] for r in rows[-200:]])
        shape = f"{frame.shape[1]}×{frame.shape[0]}" if frames else "—"
        if rows and "robot" not in self.seen:
            self.seen.add("robot")
            self.log.add("机械臂",f"已收到 TCP 位姿和力矩 · 运行模式 {rows[-1][20]}，安全模式 {rows[-1][21]}","完成")
        if len(frames)>=8 and "camera" not in self.seen:
            self.seen.add("camera")
            self.log.add("相机",f"已收到画面 · {shape}，当前 {fs:.1f} FPS","完成")
        self.stats.setText(f"UR {hz:.1f} Hz    {shape}   {fs:.1f} FPS    {self.free:.1f} GB")
        if len(frames)>10:
            intervals = np.diff(frames)
            if intervals.max()>2.5*np.median(intervals):
                self.stats.setText(self.stats.text()+'   ⚠ 帧间隔异常')
                if "gap" not in self.seen:
                    self.log.add("相机",f"帧间隔异常，最近最长间隔 {intervals.max()/1e6:.1f} ms","警告")
                    self.seen.add("gap")
            else:
                self.seen.discard("gap")
        if frames:
            self.paint_frame(frame)
        if rows:
            window = np.asarray(rows)
            self.draw(window[window[:,0]>=window[-1,0]-5e9],a.began,a.reference)
        if frames and rows:
            dt = (frames[-1]-rows[-1][0])/1e6
            self.sync.setText(f"最新帧 − UR   {dt:+.1f} ms" if abs(dt)<=self.cfg["match_ms"] else "两路时间差过大")
            if self.status.text().startswith("正在连接"):
                self.notice("两路已连接 · 可直接记录数据，也可先取静止参考")

    def open_history(self):
        root = W.QFileDialog.getExistingDirectory(self,"选择含 metadata.json 的会话目录",str(self.last_path))
        if root:
            self.load(root)

    def load(self,root):
        self.pause()
        if self.pages.currentIndex()==1:
            self.toggle_log()
        try:
            h = Replay(Path(root).resolve())
            if not len(h.times):
                raise ValueError("没有可回放的 UR 数据")
            info = h.meta["experiment"]
            cfg = h.meta["config"]
        except Exception as e:
            self.notice(f"无法打开实验 · {e}",True,'回放')
            return
        self.disconnect_devices()
        self.history = h
        self.decision.bind(h.root,h.meta)
        ref_path = h.root/'reference.png'
        self.grid_source = '静止参考' if ref_path.exists() else '首帧参考'
        if ref_path.exists():
            reference = cv2.imdecode(np.fromfile(ref_path,np.uint8),1)
        elif h.frames:
            reference = h.frame(int(np.argmin(abs(h.times-h.ft[0]))))[0]
        else:
            reference = None
        if reference is not None:
            self.grid = Grid(reference,cfg.get('markers'),cfg['mock'])
        self.last_path = h.root
        self.path.setText(str(h.root))
        self.mode.setText("模拟回放" if cfg["mock"] else "实验回放")
        self.record_state.setText('回放')
        self.state()
        self.event_list.clear()
        self.event_list.addItem("起点 / 跳转到事件",0)
        for ev in h.events:
            t = int(ev["host_time_ns"])
            i = int(np.searchsorted(h.times,t))
            self.event_list.addItem(f"{(t-h.start)/1e9:.2f}s  ·  {ev['cycle_id']} / {ev['phase']}  {ev['note']}",min(i,len(h.times)-1))
        self.slider.setRange(0,len(h.times)-1)
        self.slider.setValue(0)
        self.stats.setText(f"{cfg['robot_ip']}   ·   {len(h.times)} 条  /  {len(h.ft)} 帧")
        self.record_state.setText('记录完整' if h.meta['status']=='complete' else '不完整')
        summary = f"{info.get('name')}   /   {info.get('sample')}   ·   {info.get('notes','')}"
        preview = self.status.fontMetrics().elidedText(" ".join(summary.split()),Qt.ElideRight,max(360,self.width()-250))
        self.notice(f"{h.meta.get('reason','')}  {preview}".strip(),h.meta["status"]!="complete")
        self.refresh_plot()

    def back(self):
        self.pause()
        self.history = None
        self.decision.bind(None,None)
        self.mode.setText("模拟数据" if self.cfg["mock"] else "实时监视")
        self.record_state.setText("未记录")
        self.disconnect_devices()

    def pause(self):
        self.playing = False
        self.play.setText("播放")

    def toggle(self):
        if self.playing:
            self.pause()
            return
        if self.slider.value()==self.slider.maximum():
            self.slider.setValue(0)
        self.play_start = int(self.history.times[self.slider.value()])
        self.play_wall = time.perf_counter_ns()
        self.playing = True
        self.play.setText("暂停")

    def jump(self,i):
        self.pause()
        self.slider.setValue(self.event_list.itemData(i))

    def refresh_plot(self):
        if self.history:
            self.seek(self.slider.value(),True)

    def seek(self,i,redraw=False):
        h = self.history
        if h is None:
            return
        self.draw(h.rows,h.start,h.meta["reference"],i,redraw)
        frame,dt = h.frame(i)
        self.paint_frame(frame)
        self.sync.setText(f"相机 − UR   {dt:+.1f} ms" if frame is not None else "匹配超时或缺帧")
        self.clock.setText(f"{(h.times[i]-h.start)/1e9:.2f} / {(h.times[-1]-h.start)/1e9:.2f} s")
        self.event_list.setCurrentIndex(max(j for j in range(self.event_list.count()) if self.event_list.itemData(j)<=i))

    def closeEvent(self,event):
        if self.automating or self.operator.pending:
            event.ignore()
            self.notice('自动流程尚未结束，关闭窗口不能停止机械臂。请使用现场独立停止保护。',True)
            return
        self.timer.stop()
        self.log.add('系统','正在关闭采集窗口')
        if self.acq:
            self.acq.shutdown("记录期间关闭窗口")
            self.acq.join()
        if self.job:
            self.job.thread.join()
            self.video.end(self.job)
        self.video.shutdown()
        event.accept()
