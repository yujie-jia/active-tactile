"""Tactile camera selection and initial reference. Only simulated streams."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QInputMethodEvent
from motion_dialog import MotionDialog
from acquisition import config
from cycle_run import Sequence
from live import LiveDashboard
from validate import wait
from v4l_devices import preferred_camera


class CycleDefaults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_chinese_experiment_item(self):
        w = LiveDashboard(mock=True)
        self.addCleanup(w.close)
        d = MotionDialog(w,"SIM",[.2,.1,.4,0.,3.,0.],details=("","自由说明"))
        self.addCleanup(d.reject)
        for field in (w.sample, d.sample):
            self.assertEqual(field.text(),"")
            self.app.sendEvent(field,QInputMethodEvent("haimian",[]))
            self.assertEqual(field.text(),"")
            commit = QInputMethodEvent()
            commit.setCommitString("海绵")
            self.app.sendEvent(field,commit)
            self.assertEqual(field.text(),"海绵")
            field.insert(" + ")
            options = {action.text():action for action in field.words.menu().actions()}
            options["金属片"].trigger()
            self.assertEqual(field.text(),"海绵 + 金属片")
            field.selectAll()
            options["两块海绵（中间无物体）"].trigger()
            self.assertEqual(field.text(),"两块海绵（中间无物体）")
        d.code.setText("RUN")
        self.assertTrue(d.submit.isEnabled())
        d.sample.words.menu().actions()[0].trigger()
        self.assertFalse(d.submit.isEnabled())
        self.assertEqual(d.code.text(),"")

    def test_camera_renumber_and_unplug(self):
        cfg = config()
        self.assertEqual(cfg["camera_name"], "USB Camera: USB Camera")
        cameras = [(0, "RealSense", "/sys/depth"), (6, cfg["camera_name"], "/sys/other"),
                   (8, cfg["camera_name"], "/sys/tactile")]
        with tempfile.TemporaryDirectory() as directory:
            node = Path(directory)/"video8"
            node.touch()
            link = node.with_name("tactile-index0")
            link.symlink_to(node)
            cfg.update(camera_by_id=str(link), data_dir=directory)
            with patch("dashboard.config", return_value=cfg), patch("camera_capture.devices",return_value=cameras):
                window = LiveDashboard()
                self.addCleanup(window.close)
                self.assertEqual(window.device.currentData(), cameras[2])
                link.unlink()
                window.refresh()
                self.assertIsNone(window.device.currentData())
                self.assertIsNone(window.acq)
            cfg.update(camera_by_id="", camera_index=0)
            self.assertIsNone(preferred_camera(cfg,cameras))

    def test_reference_on_connect_and_reconnect(self):
        w = LiveDashboard(mock=True)
        self.addCleanup(w.close)
        w.connect_btn.click()
        self.assertTrue(w.acq.cfg["mock"])
        seq = Sequence(w)
        with patch.dict(w.cfg, mock=False):
            seq.request()
        wait(1200)
        self.assertIsNone(w.acq.reference)
        self.assertIsNone(seq.dialog)
        wait(1900)
        self.assertEqual(w.acq.reference["duration_s"],2)
        self.assertEqual(w.grid_source,"静止参考")
        self.assertTrue(w.subtract.isChecked())
        self.assertEqual(seq.phase,"prompt",w.status.text())
        self.assertEqual([row[0].text() for row in seq.dialog.fields],["75"]*3)
        self.assertFalse(seq.dialog.submit.isEnabled())
        self.assertIsNone(seq.proc)
        self.assertIsNone(w.job)
        seq.dialog.reject()
        w.connect_btn.click()
        self.assertIsNone(w.acq)
        w.cfg["baseline_s"] = .5
        w.connect_btn.click()
        self.assertIsNone(w.acq.reference)
        wait(1400)
        self.assertEqual(w.acq.reference["duration_s"],.5)
        self.assertFalse(w.reference_timer.isActive())
