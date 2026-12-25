import threading
import time
from collections import deque
from pathlib import Path
import yaml
import numpy as np
import robot_receiver
import camera_capture
from recorder import Session

HERE = Path(__file__).resolve().parent


def config(mock=False):
    path = HERE/"config.yaml"
    if not path.is_file():
        path = HERE/"config.example.yaml"
    cfg = yaml.safe_load(path.read_text(encoding="utf8"))
    cfg["data_dir"] = str((HERE/cfg["data_dir"]).resolve())
    cfg["mock"] = mock
    if not (1 <= cfg["robot_hz"] <= 500 and .5 <= cfg["baseline_s"] <= 10):
        raise ValueError("检查 robot_hz 或 baseline_s")
    return cfg


class Acquisition:
    def __init__(self, cfg):
        self.cfg = cfg.copy()
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.rows = deque(maxlen=round(cfg["robot_hz"]*15))
        self.frames = deque(maxlen=90)
        self.frame = None
        self.info = {}
        self.session = None
        self.error = ""
        self.reference = None
        self.reference_frame = None
        self.began = time.perf_counter_ns()
        self.workers = [threading.Thread(target=self.run, args=(func,), daemon=True)
                        for func in (robot_receiver.receive, camera_capture.camera)]
        for t in self.workers:
            t.start()

    def run(self, func):
        try:
            func(self.cfg, self.stop, self.emit, self.info)
        except Exception as exc:
            self.shutdown(f"{func.__name__} · {exc}")

    def emit(self, key, row):
        with self.lock:
            if key=="robot":
                self.rows.append(row)
            else:
                self.frames.append(row[0])
                self.frame = row[2]
            if self.session:
                self.session.push(key, row)

    def preview(self):
        with self.lock:
            return list(self.rows), list(self.frames), self.frame

    def health(self):
        now = time.perf_counter_ns()
        with self.lock:
            if self.session and self.session.failure:
                return self.session.failure
            for name, data in (("UR",self.rows),("USB",self.frames)):
                if not data:
                    if now-self.began > 12e9:
                        return name+" 连接超时"
                else:
                    stamp = data[-1][0] if name=="UR" else data[-1]
                    if now-stamp > self.cfg["stale_ms"]*1e6:
                        return name+" 数据停滞"
        return self.error

    def zero(self):
        rows, frames, image = self.preview()
        if not frames or image is None:
            raise ValueError('等待相机画面')
        span = self.cfg["baseline_s"]
        if not rows or (rows[-1][0]-rows[0][0])/1e9 < span:
            raise ValueError(f"请先保持静止 {span} 秒")
        a = np.asarray([r for r in rows if rows[-1][0]-r[0] <= span*1e9])
        if len(a)<span*self.cfg["robot_hz"]*.8 or np.max(abs(a[:,14:20]))>.001:
            raise ValueError("速度或采样数量不满足静止参考要求")
        self.reference_frame = image.copy()
        self.reference = dict(frame_ns=frames[-1], force=a[:,2:8].mean(axis=0).tolist(),
                              xyz=a[:,8:11].mean(axis=0).tolist(), duration_s=span,
                              end_ns=rows[-1][0])

    def record(self, fields):
        error = self.health()
        with self.lock:
            if self.session or self.stop.is_set() or error or not self.rows or not self.frames:
                raise ValueError(error or "两路设备尚未就绪或正在写入")
            frame = self.reference_frame if self.reference is not None else None
            self.session = Session(self.cfg, self.info, fields, self.reference, frame)
            return self.session

    def mark(self, cycle, phase, note=""):
        with self.lock:
            if self.session:
                self.session.push("events",(time.perf_counter_ns(),cycle,phase,"manual",note))

    def finish(self, reason=""):
        with self.lock:
            session, self.session = self.session, None
            if session:
                session.close(reason)
            return session

    def shutdown(self, reason=""):
        if reason and not self.error:
            self.error = reason
        self.stop.set()
        self.finish(reason or "断开连接")

    def join(self):
        for t in self.workers:
            if t.ident:
                t.join(timeout=2)
