import csv
import json
from pathlib import Path
import numpy as np
import cv2

PHASES = ["开始", "接触/加载", "保持", "卸载", "复位", "结束", "失败"]


def read_rows(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def nearest(times, targets):
    i = np.clip(np.searchsorted(times, targets), 0, len(times)-1)
    j = np.maximum(i-1, 0)
    return np.where(abs(times[i]-targets) < abs(times[j]-targets), i, j)


def timing(ns, hz=None):
    result = {"count": len(ns)}
    if len(ns) < 2:
        return result
    intervals = np.diff(ns)/1e6
    period = 1000/hz if hz else float(np.median(intervals))
    result.update(hz=1000/float(intervals.mean()), jitter_std_ms=float(intervals.std()),
                  max_interval_ms=float(intervals.max()), p95_interval_ms=float(np.percentile(intervals,95)),
                  estimated_gaps=int(np.maximum(np.rint(intervals/period)-1, 0).sum()))
    return result


class Replay:
    def __init__(self, root):
        self.root = Path(root)
        self.meta = json.loads((self.root/"metadata.json").read_text(encoding="utf8"))
        self.start = self.meta["start_ns"]
        self.rows = np.loadtxt(self.root/"robot.csv", delimiter=",", skiprows=1, ndmin=2)
        self.times = self.rows[:,0].astype(np.int64)
        self.frames = [r for r in read_rows(self.root/"camera_frames.csv") if r["valid"]=="1"]
        for row in self.frames:
            row["file"] = row["file"].replace(chr(92), "/")
        self.ft = np.array([int(r["host_time_ns"]) for r in self.frames], dtype=np.int64)
        self.events = read_rows(self.root/"events.csv")
        self.limit = self.meta["config"]["match_ms"]
        self.matches = nearest(self.ft, self.times) if len(self.ft) else None

    def frame(self, index):
        if self.matches is None:
            return None, None
        j = self.matches[index]
        dt = (self.ft[j]-self.times[index])/1e6
        if abs(dt)>self.limit:
            return None, dt
        return self.camera_frame(j), dt

    def camera_frame(self, j):
        """Load a recorded frame by camera index without resampling to the robot clock."""
        path = (self.root/self.frames[j]["file"]).resolve()
        if not path.is_relative_to(self.root.resolve()/"frames") or not path.is_file():
            return None
        try:
            return cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
        except (OSError, cv2.error):
            return None

    def qc(self):
        cfg = self.meta["config"]
        robot = timing(self.times, cfg["robot_hz"])
        cam = timing(self.ft)
        out = dict(robot=robot, camera=cam)
        if self.times.size:
            t = np.diff(self.rows[:,1])
            robot.update(repeated=int((t==0).sum()), backwards=int((t<0).sum()),
                         split_reads=int((self.rows[:,1]!=self.rows[:,-1]).sum()),
                         max_abs_velocity=np.abs(self.rows[:,14:20]).max(axis=0).tolist(),
                         force_mean=self.rows[:,2:8].mean(axis=0).tolist(),
                         force_std=self.rows[:,2:8].std(axis=0).tolist(),
                         xyz_range_mm=(np.ptp(self.rows[:,8:11],axis=0)*1000).tolist())
            if len(self.ft):
                d = abs(self.ft[self.matches]-self.times)/1e6
                out["abs_camera_minus_robot_ms"] = dict(median=float(np.median(d)),
                    p95=float(np.percentile(d,95)), maximum=float(d.max()),
                    unmatched=int((d>self.limit).sum()))
        out["cycles"] = {str(n): [e["phase"] for e in self.events if e["cycle_id"]==str(n)]
                         for n in (1,2,3)}
        return out
