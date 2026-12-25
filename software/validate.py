"""Opt-in read-only stationary test. No robot commands."""
import sys
import json
import time
import tempfile
from pathlib import Path
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop, QTimer
from dashboard import Dashboard
from recorder import save


def wait(ms):
    loop = QEventLoop()
    timer = QTimer()
    from PySide6.QtCore import Qt
    timer.setTimerType(Qt.PreciseTimer)
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(ms)
    loop.exec()


def run(mock):
    app = QApplication([])
    w = Dashboard(mock)
    with tempfile.TemporaryDirectory() as tmp:
        if mock:
            w.cfg["data_dir"] = tmp
        try:
            from PySide6.QtCore import Qt
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.show()
            if not mock and not w.device.currentData():
                raise RuntimeError("未找到配置的触觉相机，请先核对 config.yaml")
            w.connect_live()
            wait(4200)
            w.zero()
            print(w.status.text(),w.stats.text(),flush=True)
            assert w.acq and w.acq.reference
            w.title.setText("模拟三循环" if mock else "静止采集 5 s")
            w.sample.setText("SIM" if mock else "STATIC-01")
            w.notes.setPlainText("模拟数据" if mock else "只读验证 · 未运行运动程序，未核验空载及工具参数")
            assert w.grid and len(w.grid.templates)==24
            w.record()
            s = w.job
            assert s,w.status.text()
            print(s.root,flush=True)
            w.ticks.clear()
            if mock:
                for _ in range(3):
                    for phase in ("开始","接触/加载","保持","卸载","复位","结束"):
                        w.mark(phase)
                        wait(830)
            else:
                wait(5000)
            ticks = np.diff(w.ticks)/1e6
            print(w.status.text(),w.stats.text(),flush=True)
            assert w.acq and w.job
            w.finish()
            while w.job:
                wait(100)
            print(w.status.text(),flush=True)
            w.load(s.root)
            h = w.history
            assert h is not None,w.status.text()
            w.slider.setValue(len(h.times)//2)
            w.smooth.setCurrentIndex(0)
            w.smooth.setCurrentIndex(2)
            w.axis.setCurrentIndex(3)
            w.smooth.setCurrentIndex(1)
            w.axis.setCurrentIndex(0)
            w.channel.setCurrentIndex(1)
            w.toggle()
            wait(400)
            w.pause()
            w.channel.setCurrentIndex(0)
            assert not w.image.pixmap().isNull()
            assert w.grid and len(w.grid.templates)==24
            assert (s.root/'reference.png').is_file()
            if mock:
                assert len(h.events)==18
                w.jump(13)
                assert w.event_list.currentIndex()==13
            else:
                w.grab().save("preview.png")
            print((s.root/"qc.json").read_text(),flush=True)
            indexed = {r["file"] for r in h.frames}
            assert len(indexed)==len(h.frames) and indexed=={f"frames/{p.name}" for p in (s.root/"frames").glob("*.png")}
            import cv2
            for name in indexed:
                img = cv2.imdecode(np.fromfile(s.root/name,np.uint8),1)
                assert img.shape[:2]==(h.meta["camera"]["height"],h.meta["camera"]["width"])
            result = dict(ui_ticks=len(ticks)+1, ui_p95_ms=float(np.percentile(ticks,95)),
                          ui_max_ms=float(max(ticks)),decoded=len(indexed),replay=True)
            print(result)
            save(s.root/"validation.json",result)
            assert h.meta["status"]=="complete"
        finally:
            w.close()


if __name__=="__main__":
    if sys.argv[1:] not in (["--mock"],["--stationary"]):
        raise SystemExit("choose --mock or --stationary")
    run(sys.argv[1]=="--mock")
