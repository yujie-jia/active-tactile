import time
import cv2
import numpy as np
from v4l_devices import devices


def bgr(frame):
    if frame.dtype != np.uint8:
        raise ValueError("需要 8 位彩色或灰度相机，请检查 /dev/video 编号")
    if frame.ndim == 2:
        return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    if frame.ndim == 3 and frame.shape[2] == 3:
        return frame
    raise ValueError("不支持此视频格式，请选择彩色相机节点")


def camera(cfg, stop, emit, info):
    cap = None
    try:
        if not cfg["mock"]:
            idx = cfg["camera_index"]
            candidates = devices(cfg["backend"])
            if (idx, cfg["camera_name"], cfg["camera_path"]) not in candidates:
                raise RuntimeError("设备已变更，请刷新并重新选择")
            cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
            if not cap.isOpened():
                raise RuntimeError("相机无法打开，请检查设备权限、编号和占用情况")
            for key, prop in (("width", 3), ("height", 4), ("fps", 5)):
                if cfg[key]:
                    cap.set(prop, cfg[key])
        i = 0
        while not stop.is_set():
            if cap is None:
                if stop.wait(1/30):
                    return
                frame = np.full((360, 480, 3), (210, 192, 130), np.uint8)
                for x in range(135, 360, 70):
                    for y in range(70, 340, 45):
                        amount = np.exp(-((x-220-65*np.sin(i/20))**2+(y-180)**2)/7800)
                        dx = round(6*amount*np.sin(i/13))
                        cv2.circle(frame, (x+dx, y), 6, (32,35,42), -1)
                cv2.putText(frame, f"SIM  {i}", (15, 32), 0, .7, (10,30,40), 2)
                stamp = time.perf_counter_ns()
            else:
                ok, frame = cap.read()
                stamp = time.perf_counter_ns()
                if not ok or frame is None:
                    raise ConnectionError("读取失败或相机断开")
                frame = bgr(frame)
            if not i:
                info.update(width=frame.shape[1], height=frame.shape[0])
                if cap is not None:
                    for key, prop in (("driver_fps", 5), ("exposure", 15), ("auto_exposure", 21), ("gain", 14)):
                        value = cap.get(prop)
                        info[key] = value if np.isfinite(value) else None
            emit("camera", (stamp, i, frame))
            i += 1
    finally:
        if cap is not None:
            cap.release()
