"""Operator stop, independent of the RTDE motion worker. Not safety-rated."""
import socket
import threading
import time
from PySide6 import QtCore as C, QtWidgets as W


def stop_program(ip):
    """Request a program stop, then query program state. Never send play or reset."""
    with socket.create_connection((ip,29999), timeout=.8) as sock:
        sock.settimeout(.8)
        with sock.makefile("rb") as f:
            def reply():
                raw = f.readline(512)
                if not raw.endswith(b"\n"):
                    raise ConnectionError("控制柜未返回完整响应")
                return raw.decode("utf8","replace").strip()
            if "dashboard server" not in reply().lower():
                raise ConnectionError("Dashboard 握手失败")
            sock.sendall(b"stop\n")
            result = reply()
            if result.lower()!="stopped":
                raise RuntimeError(result or "控制柜未接受停止请求")
            deadline = time.monotonic()+1.5
            while True:
                sock.sendall(b"running\n")
                status = reply()
                if status.lower()=="program running: false":
                    return
                if status.lower()!="program running: true" or time.monotonic()>=deadline:
                    raise RuntimeError(status)
                time.sleep(.05)


def still(rows,after,now):
    # Only fresh measurements from AFTER the stop request count.
    recent = [r for r in rows if r[0]>after and now-r[0]<400_000_000]
    return (len(recent)>=3 and 0<=now-recent[-1][0]<150_000_000
            and recent[-1][0]-recent[0][0]>=200_000_000
            and recent[-1][1]-recent[0][1]>=.15
            and all(0<b[0]-a[0]<=100_000_000 and b[1]>=a[1] for a,b in zip(recent,recent[1:]))
            and all(all(abs(x)<=.0005 for x in r[14:20]) for r in recent))


class OperatorStop(C.QObject):
    response = C.Signal(int,str)

    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.sequence = None
        self.pending = False
        self.blocked = False
        self.serial = 0
        self.target = None
        self.sim = False
        self.button = W.QPushButton("■  STOP  停止程序")
        self.button.setAccessibleName("停止机械臂程序")
        self.button.setToolTip("按下即请求停止该控制柜正在运行的程序，取消本次联动。不能替代实体急停。")
        self.button.setStyleSheet("""
            QPushButton{background:#bc202b;color:white;border:2px solid #a71d27;
            padding:7px 14px;border-radius:6px;font-size:11pt;font-weight:bold}
            QPushButton:pressed{background:#82121b}
            QPushButton:disabled{background:#ead5d7;border-color:#e2c8ca;color:#865e63}
        """)
        self.button.pressed.connect(self.request)
        self.banner = W.QLabel()
        self.banner.setTextFormat(C.Qt.PlainText)
        self.banner.setWordWrap(True)
        self.banner.hide()
        self.timer = C.QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.verify)
        self.response.connect(self.result,C.Qt.QueuedConnection)

    def update(self):
        w = self.w
        self.button.setEnabled(not self.pending and not w.history and
            bool(w.automating or (w.acq and not w.acq.cfg["mock"]) or self.blocked))

    def show(self,message,level):
        self.banner.setStyleSheet(("background:#d4f1e6;color:#125942;" if level=="完成"
                                   else "background:#ffe1dd;color:#951f23;")+
                                  "padding:7px;border-radius:5px;font-weight:600")
        self.banner.setText(message)
        self.banner.show()
        self.w.log.add("STOP",message,level)

    def request(self):
        if self.pending:
            return
        w,seq = self.w,self.sequence
        linked = seq is not None and seq.phase!="idle"
        a = seq.acq if linked else w.acq
        if not linked and (w.history or not a or a.cfg["mock"]) and not self.blocked:
            return
        if linked and seq.cancel is not None:
            seq.cancel.set()
        self.serial += 1
        self.pressed_ns = time.perf_counter_ns()
        self.pending = self.blocked = True
        self.ack = False
        if a is not None:
            self.target = a.cfg["robot_ip"]
            self.sim = a.cfg["mock"]
        self.acq = a
        self.verify_since = None
        # A detached retry must retain the original target and simulation flag.
        if self.sim:
            self.ack = True
        else:
            threading.Thread(target=self.send,args=(self.serial,self.target),
                             daemon=True,name="dashboard-stop").start()
        self.timer.start()
        if linked:
            seq.operator_stop()
        elif w.job and a and a.session is w.job:
            a.mark(0,"STOP","人工停止")
            a.finish("人工 STOP")
        w.state()
        self.show(f"STOP 已请求 · {self.target} · 等待程序停止和 TCP 静止反馈。若有危险，请立即使用实体急停。","警告")

    def send(self,serial,ip):
        try:
            stop_program(ip)
        except Exception as exc:
            self.response.emit(serial,str(exc) or type(exc).__name__)
        else:
            self.response.emit(serial,"")

    def result(self,serial,error):
        if serial!=self.serial or not self.pending:
            return
        if error:
            self.finish("无法确认停止 · "+error+"。请立即核实现场，必要时使用实体急停。",False)
        else:
            self.ack = True
            self.w.log.add("STOP","控制柜确认程序未运行，等待 TCP 静止反馈")

    def verify(self):
        now = time.perf_counter_ns()
        if now-self.pressed_ns>4_000_000_000:
            self.finish("停止状态未确认，请核实示教器和现场状态。若有危险，请使用实体急停。",False)
            return
        seq = self.sequence
        if not self.ack or (seq and seq.proc and seq.proc.is_alive()):
            return
        if self.verify_since is None:
            self.verify_since = now
        a = self.acq
        if a and self.w.acq is a and not a.stop.is_set() and still(a.preview()[0],self.verify_since,now):
            self.finish(("模拟 · " if self.sim else "")+time.strftime("%H:%M:%S")+f" · {self.target} 程序已停止，TCP 反馈静止。联动不会自动恢复或回位。",True)

    def finish(self,message,ok):
        self.timer.stop()
        self.pending = False
        self.blocked = not ok
        if not ok:
            message += f" 核实后可重试 STOP（{self.target}）。"
        self.show(message,"完成" if ok else "错误")
        self.w.state()
