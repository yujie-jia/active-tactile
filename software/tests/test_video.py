"""Dual capture and rendering checks using generated frames only."""
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import av
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from dashboard import Dashboard
from scene_camera import candidates
from validate import wait
from video_io import Movie,SceneReader


class VideoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_skip_primary(self):
        cfg=dict(mock=False,camera_index=1,camera_path="a",backend="V4L2")
        with patch("camera_capture.devices",return_value=[(1,"USB","a"),(2,"clone","a"),(3,"iVCam","b")]):
            self.assertEqual(candidates(cfg),[(3,"iVCam","b")])

    def test_scene_timestamps(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"scene.mp4"
            with Movie(path,160,90,live=True) as out:
                for sec,value in [(0.,20),(.13,100),(.65,210)]:
                    out.write(np.full((90,160,3),value,np.uint8),sec)
            r=SceneReader(path)
            try:
                self.assertIsNone(r.read(-.1))
                self.assertAlmostEqual(float(r.read(.13).mean()),100,delta=5)
                self.assertAlmostEqual(float(r.read(.65).mean()),210,delta=5)
                self.assertIsNone(r.read(1.))
            finally:
                r.close()

    def test_automatic_dual(self):
        class Fake:
            def isOpened(self): return True
            def set(self,*a): pass
            def read(self):
                time.sleep(.035)
                return True,np.full((180,320,3),(27,190,52),np.uint8)
            def release(self): pass
        with tempfile.TemporaryDirectory() as folder:
            w=Dashboard(True)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.cfg.update(data_dir=folder,baseline_s=.5)
            w.connect_live()
            wait(950)
            w.zero()
            p=w.video
            p.auto.setChecked(True)
            try:
                with patch("scene_camera.candidates",return_value=[(5,"iVCam","b")]), \
                     patch("scene_camera.cv2.VideoCapture",return_value=Fake()):
                    p.devices.addItem("iVCam",(5,"iVCam","b"))
                    p.toggle()
                    wait(150)
                    self.assertTrue(p.camera.ready())
                    w.sample.setText("模拟物品")
                    w.notes.setPlainText("模拟实验")
                    w.record()
                    wait(750)
                    root=w.last_path
                    w.finish()
                    end=time.monotonic()+20
                    while (w.job or p.waiting or p.exports or p.charts) and time.monotonic()<end:
                        wait(100)
                    self.assertFalse(w.job or p.waiting or p.exports or p.charts)
                    self.assertTrue((root/"实验数据对照.png").is_file(),(root/"comparison.log").read_text(encoding="utf8"))
                    self.assertTrue((root/"scene.json").is_file())
                    self.assertTrue((root/"video_report.json").is_file(),(root/"video_export.log").read_text(encoding="utf8"))
                    info=json.loads((root/"video_report.json").read_text())
                    self.assertEqual(info["files"],["dashboard.mp4","demo.mp4"])
                    self.assertLess(info["scene_missing"],6)
                    for name in info["files"]:
                        with av.open(str(root/name)) as video:
                            self.assertEqual(video.streams.video[0].frames,info["frames"])
                            self.assertFalse(video.streams.audio)
                            pic=list(video.decode(video=0))[6].to_ndarray(format="bgr24")
                            self.assertEqual(pic.shape,(900,1600,3))
                            if name=="demo.mp4":
                                self.assertGreater(pic[300,300,1],160)
            finally:
                w.close()
