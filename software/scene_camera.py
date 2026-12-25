"""Opt-in second camera. Its capture/encoding never blocks the tactile recorder."""
import threading
import time
import shutil
from queue import Queue,Empty,Full
from contextlib import ExitStack
import cv2
import camera_capture
from recorder import save


def candidates(cfg):
    if cfg["mock"]:
        return []
    def other(c):
        return c[0]!=cfg["camera_index"] and (not c[2] or c[2]!=cfg.get("camera_path"))
    return [c for c in camera_capture.devices(cfg["backend"]) if other(c)]


class SceneRecording:
    def __init__(self,job,device):
        self.job,self.device=job,device
        self.pending=Queue(6)
        self.drops=0
        self.error=""
        self.done=threading.Event()
        self.thread=threading.Thread(target=self.write,name="scene-writer")
        self.thread.start()

    def push(self,stamp,frame):
        if self.job.closing.is_set() or self.done.is_set() or stamp<self.job.meta["start_ns"]:
            return
        try:
            self.pending.put_nowait((stamp,frame))
        except Full:
            self.drops+=1

    def write(self):
        try:
            from video_io import Movie
            job=self.job
            movie=None
            with ExitStack() as stack:
                while not job.closing.is_set() or not self.pending.empty():
                    try:
                        stamp,frame=self.pending.get(timeout=.05)
                    except Empty:
                        continue
                    if movie is None:
                        start=stamp
                        # Session owns creation of the experiment folder.
                        for _ in range(100):
                            if job.root.is_dir() or job.failure:
                                break
                            time.sleep(.01)
                        h,w=frame.shape[:2]
                        movie=stack.enter_context(Movie(job.root/"scene.mp4",w-w%2,h-h%2,live=True))
                    if movie.count%30==0 and shutil.disk_usage(job.root).free < job.cfg["reserve_mb"]*2**20:
                        raise OSError("磁盘空间不足")
                    movie.write(frame,(stamp-start)/1e9)
                if not movie:
                    raise RuntimeError("未收到实拍帧")
            save(job.root/"scene.json",dict(device=self.device,offset_s=(start-job.meta["start_ns"])/1e9,
                 first_ns=start,last_ns=stamp,frames=movie.count,dropped=self.drops,
                 sync="host_receive",audio=False))
        except Exception as exc:
            self.error=str(exc) or type(exc).__name__
        finally:
            self.done.set()


class SceneCamera:
    def __init__(self,cfg,device):
        self.device=device
        self.cfg=cfg.copy()
        self.stop=threading.Event()
        self.latest=None
        self.recording=None
        self.error=""
        self.thread=threading.Thread(target=self.run,daemon=True,name="scene-preview")
        self.thread.start()

    def ready(self):
        return (not self.stop.is_set() and not self.error and self.latest is not None
                and time.perf_counter_ns()-self.latest[0]<650_000_000)

    def run(self):
        cap=None
        try:
            if self.device not in candidates(self.cfg):
                raise RuntimeError("实拍设备已变更，请重新选择")
            cap=cv2.VideoCapture(self.device[0],cv2.CAP_V4L2)
            if not cap.isOpened():
                raise RuntimeError("无法打开第二机位，请检查设备权限和相机占用")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT,720)
            cap.set(cv2.CAP_PROP_FPS,30)
            while not self.stop.is_set():
                ok,frame=cap.read()
                stamp=time.perf_counter_ns()
                if not ok or frame is None:
                    raise RuntimeError("第二机位已断开")
                frame=camera_capture.bgr(frame)
                self.latest=(stamp,frame)
                recording=self.recording
                if recording:
                    recording.push(stamp,frame)
        except Exception as exc:
            self.error=str(exc)
        finally:
            if cap is not None:
                cap.release()
            self.stop.set()
