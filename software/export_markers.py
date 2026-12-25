"""Recompute per-frame relative marker shifts without accessing devices."""
import argparse
import csv
from pathlib import Path
import cv2
import numpy as np
from markers import Grid
from replay import Replay


def export(root, output):
    h = Replay(root)
    cfg = h.meta["config"]
    def read(path):
        if not path.resolve().is_relative_to(h.root.resolve()):
            raise ValueError("invalid file path")
        return cv2.imdecode(np.fromfile(path,np.uint8),1)
    ref = h.root/"reference.png"
    if not ref.exists():
        ref = h.root/h.frames[0]["file"]
    grid = Grid(read(ref),cfg.get("markers"),cfg["mock"])
    with Path(output).open("x",encoding="utf8",newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["frame_id","host_time_ns","row","column","dx_px","dy_px","shift_px","score","valid"])
        for record in h.frames:
            frame = read(h.root/record["file"])
            shifts,scores = grid.track(frame)
            for k,((x,y),score) in enumerate(zip(shifts,scores)):
                wr.writerow([record["frame_id"],record["host_time_ns"],k//4+1,k%4+1,x,y,
                             np.hypot(x,y),score,int(np.isfinite(x))])


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("session")
    p.add_argument("output")
    a = p.parse_args()
    export(a.session,a.output)
