from collections import deque
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from queue import Queue, Empty, Full
from contextlib import ExitStack
from importlib.metadata import version
import cv2
from robot_receiver import FIELDS
from replay import Replay

HEADERS = {"robot": FIELDS, "camera_frames": ["frame_id","host_time_ns","file","valid"],
           "events": ["cycle_id","phase","host_time_ns","source","note"]}


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def store_frame(root, row):
    stamp, i, frame = row
    name = f"frames/{i:08d}.png"
    ok, buf = cv2.imencode(".png", frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    if not ok:
        raise OSError("PNG 编码失败")
    (root/name).write_bytes(buf.tobytes())
    return i, stamp, name, 1


class Session:
    def __init__(self, cfg, info, fields, baseline, reference_frame=None):
        self.reference_frame = reference_frame
        now = datetime.now().astimezone()
        key = ("SIM_" if cfg["mock"] else "UR_")+now.strftime("%Y%m%d_%H%M%S_")+uuid.uuid4().hex[:6]
        fields = fields.copy()
        for field,label in (("sample","实验物品"),("notes","实验说明")):
            if not isinstance(fields.get(field),str) or not fields[field].strip():
                raise ValueError(f"请填写{label}")
        fields["name"] = (fields.get("name") or "").strip() or "实验_" + key.split("_", 1)[1]
        self.root = Path(cfg["data_dir"])/key
        self.cfg = cfg
        self.meta = dict(version="1.1", started=now.isoformat(), config=cfg.copy(), camera=info.copy(),
                         experiment=fields, reference=baseline, status="incomplete",
                         units=dict(host_time_ns="monotonic ns", controller_s="s", force="N",
                                    moment="N m", position="m", rotation="rad", speed="m/s, rad/s"),
                         packages={k:version(k) for k in ("ur_rtde","numpy","opencv-python-headless","PySide6-Essentials","pyqtgraph")})
        self.queues = {"robot": Queue(2000), "camera": Queue(32), "events": Queue(256)}
        self.drops = dict.fromkeys(self.queues, 0)
        self.written = {'robot': 0, 'camera': 0}
        self.reason = ""
        self.failure = ""
        self.closing = threading.Event()
        self.thread = threading.Thread(target=self.write, name="session-writer")
        self.meta["start_ns"] = time.perf_counter_ns()
        self.thread.start()

    def push(self, key, row):
        if self.closing.is_set() or row[0] < self.meta["start_ns"]:
            return
        try:
            self.queues[key].put_nowait(row)
        except Full:
            self.drops[key] += 1

    def close(self, reason=""):
        if not self.closing.is_set():
            self.reason = reason
            self.meta["end_ns"] = time.perf_counter_ns()
            self.closing.set()

    def check_space(self):
        if shutil.disk_usage(self.root).free < self.cfg["reserve_mb"]*2**20:
            raise OSError("磁盘空间不足，已停止记录")

    def write(self):
        try:
            self.root.mkdir(parents=True, exist_ok=False)
            (self.root/"frames").mkdir()
            save(self.root/"metadata.json", self.meta)
            self.check_space()
            if self.reference_frame is not None:
                ok, buf = cv2.imencode('.png',self.reference_frame)
                if not ok:
                    raise OSError('参考帧保存失败')
                (self.root/'reference.png').write_bytes(buf.tobytes())
            with ExitStack() as stack:
                files = {}
                writers = {}
                for key, header in HEADERS.items():
                    files[key] = stack.enter_context((self.root/(key+".csv")).open("x", newline="", encoding="utf8"))
                    writers[key] = csv.writer(files[key])
                    writers[key].writerow(header)
                    files[key].flush()
                pool = stack.enter_context(ThreadPoolExecutor(max_workers=3))
                pending = deque()
                last = time.monotonic()
                while not self.closing.is_set() or any(not q.empty() for q in self.queues.values()):
                    if time.monotonic()-last > 1:
                        self.check_space()
                        for f in files.values():
                            f.flush()
                        last = time.monotonic()
                    for key in ("events","robot"):
                        q = self.queues[key]
                        for _ in range(q.qsize()):
                            row = q.get_nowait()
                            if key=="events":
                                stamp, cycle, phase, source, note = row
                                row = cycle, phase, stamp, source, note
                            writers[key].writerow(row)
                            if key == 'robot':
                                self.written['robot'] = row[0]
                    while pending and (pending[0].done() or len(pending)>=8):
                        indexed = pending.popleft().result()
                        writers['camera_frames'].writerow(indexed)
                        self.written['camera'] = indexed[1]
                    try:
                        row = self.queues["camera"].get(timeout=.005)
                    except Empty:
                        continue
                    pending.append(pool.submit(store_frame,self.root,row))
                for future in pending:
                    writers["camera_frames"].writerow(future.result())
                for f in files.values():
                    f.flush()
                    os.fsync(f.fileno())
            qc = Replay(self.root).qc()
            if not qc["robot"]["count"] or not qc["camera"]["count"]:
                self.reason = self.reason or "缺少一路记录"
            if any(self.drops.values()):
                self.reason = self.reason or "写入队列溢出"
            qc.update(queue_drops=self.drops, interruption=self.reason,
                      duration_s=(self.meta["end_ns"]-self.meta["start_ns"])/1e9)
            save(self.root/"qc.json", qc)
            self.meta.update(status="incomplete" if self.reason else "complete", reason=self.reason)
            save(self.root/"metadata.json", self.meta)
        except Exception as exc:
            self.failure = f"写入失败：{exc}"
            self.close(self.failure)
            try:
                self.meta.update(status="incomplete", reason=self.failure)
                save(self.root/"metadata.json", self.meta)
            except OSError:
                pass
