"""Linux-specific regressions. No USB, network, or robot access."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import threading
import shutil
import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
from acquisition import config
from camera_capture import camera
from dashboard import Dashboard
from replay import Replay
from validate import wait
from v4l_devices import capture_node

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "SIM_DEMO"


class LinuxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_metadata_nodes(self):
        with patch("v4l_devices.subprocess.run") as run:
            for caps, expected in [("",False),(":metadata:",False),(":capture:",True)]:
                run.return_value.stdout = f"ID_V4L_CAPABILITIES={caps}\n"
                self.assertEqual(capture_node(Path("/dev/video20")), expected)

    def test_v4l2_and_hotplug(self):
        cfg = dict(config(), camera_index=8, camera_name="Pad", camera_path="/sys/camera8")
        self.assertEqual(cfg["backend"], "V4L2")
        stop = threading.Event()
        def emit(key, data):
            self.assertEqual(data[-1].shape, (24,32,3))
            stop.set()
        with patch("camera_capture.devices") as scan, patch("camera_capture.cv2.VideoCapture") as open_cam:
            scan.return_value = [(8, "Pad", "/sys/other")]
            with self.assertRaises(RuntimeError):
                camera(cfg,stop,emit,{})
            open_cam.assert_not_called()
            scan.return_value = [(8, "Pad", "/sys/camera8")]
            open_cam.return_value.get.return_value = 30.0
            open_cam.return_value.read.return_value = True, np.zeros((24,32), np.uint8)
            camera(cfg,stop,emit,{})
            open_cam.assert_called_once_with(8, cv2.CAP_V4L2)
            open_cam.return_value.release.assert_called_once()

    def test_windows_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "中文 目录"
            (root/"frames").mkdir(parents=True)
            for f in ("metadata.json","events.csv","robot.csv","camera_frames.csv"):
                shutil.copy(SAMPLE/f,root)
            rel = Replay(SAMPLE).frames[0]["file"]
            shutil.copy(SAMPLE/rel, root/rel)
            csv = root/"camera_frames.csv"
            csv.write_text(csv.read_text().replace("frames/", "frames\\"))
            self.assertIsNotNone(Replay(root).camera_frame(0))

    def test_manual_record_without_reference(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = Dashboard(True)
        self.addCleanup(w.close)
        w.cfg["data_dir"] = tmp.name
        w.connect_btn.click()
        wait(300)
        self.assertIsNone(w.acq.reference)
        w.record(plan={"cycles": 3})
        self.assertIsNone(w.job)
        # A failed reference refresh can leave an old image behind.
        w.acq.reference_frame = w.acq.frame.copy()
        w.start_btn.click()
        self.assertIsNone(w.job)
        w.sample.setText("泡沫 / A")
        w.notes.setPlainText("　 \n  ")
        w.start_btn.click()
        self.assertIsNone(w.job)
        w.notes.setPlainText("两行\n示例")
        w.start_btn.click()
        self.assertIsNotNone(w.job, w.status.text())
        w.phase_buttons[0].click()
        wait(300)
        w.end_btn.click()
        w.job.thread.join(3)
        w.tick()
        self.assertIsNone(w.job)
        self.assertFalse(w.decision.isHidden())
        self.assertIsNone(w.decision.value)
        self.assertEqual((w.sample.text(),w.notes.toPlainText()),("",""))
        before = (w.last_path/"metadata.json").read_bytes()
        w.decision.buttons["不需要"].click()
        self.assertEqual(w.decision.value,"不需要")
        self.assertEqual((w.last_path/"metadata.json").read_bytes(),before)
        w.start_btn.click()
        self.assertIsNone(w.job)
        w.load(w.last_path)
        self.assertTrue(w.decision.buttons["不需要"].isChecked())
        self.assertEqual(w.history.meta["status"], "complete")
        self.assertIsNone(w.history.meta["reference"])
        self.assertFalse((w.last_path/"reference.png").exists())
        self.assertEqual(w.history.events[0]["phase"], "开始")
        self.assertFalse(w.subtract.isEnabled())
        self.assertEqual(w.grid_source, "首帧参考")
        self.assertIsNotNone(w.grid)

    def test_mock_views(self):
        w = Dashboard(True)
        self.addCleanup(w.close)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        with patch("camera_capture.cv2.VideoCapture") as cam, patch("motion_stop.socket.create_connection") as conn:
            w.connect_btn.click()
            wait(200)
            seen = []
            def check_dialog():
                d = QApplication.activeModalWidget()
                if d:
                    seen.append((d.submit.isVisible(), d.code.isEnabled()))
                    d.reject()
            QTimer.singleShot(50,check_dialog)
            w.preview_btn.click()
            self.assertEqual(seen,[(False,False)])
            self.assertFalse(w.operator.button.isEnabled())
            w.load(SAMPLE)
            self.assertTrue(w.history.meta["config"]["mock"])
            self.assertEqual(len(w.grid.templates),24)
            w.slider.setValue(len(w.history.times)//2)
            for i in range(3):
                w.view.setCurrentIndex(i)
                self.assertFalse(w.image.pixmap().isNull())
            w.log_btn.click()
            self.assertTrue(w.log.isVisible())
            w.log_btn.click()
            w.video.button.click()
            wait(200)
            self.assertTrue(w.video.isVisible())
            self.assertFalse(w.video.connect_btn.isEnabled())
            self.assertTrue(w.video.export_btn.isEnabled())
            self.assertTrue(w.video.chart_btn.isEnabled())
            w.video.done.click()
            w.live_btn.click()
            self.assertIsNone(w.history)
            cam.assert_not_called()
            conn.assert_not_called()
