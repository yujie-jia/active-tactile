"""Offline chart checks. No physical devices are opened."""
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from comparison import OUTPUT, intervals, peaks, scale, series
from dashboard import Dashboard
from replay import Replay
from validate import wait


class ComparisonTests(unittest.TestCase):
    def test_partial_cycle_and_missing_samples(self):
        events=[dict(cycle_id=n,phase=s,host_time_ns=str(int(t*1e9)))
                for t,n,s in [(0,"0","基线开始"),(1,"1","开始"),(3,"1","结束"),
                              (4,"2","开始"),(6,"2","STOP")]]
        spans=intervals(SimpleNamespace(start=0,events=events),8)
        self.assertEqual(spans,[("1",1,3,True),("2",4,6,False)])
        v=np.array([99.,.2,1.,.4,np.nan,4.,3.,100.])
        self.assertEqual(list(peaks(np.arange(8),v,spans)),[2,5])
        v[4:7]=np.nan
        self.assertEqual(list(peaks(np.arange(8),v,spans)),[2])
        self.assertEqual(intervals(SimpleNamespace(start=0,events=[]),5),[])
        for data in ([0.],[-18.,-.3],[.001,10.],[-.13,.15]):
            low,high,_=scale(np.array(data))
            self.assertLessEqual(low,min(data))
            self.assertGreaterEqual(high,max(data))
            self.assertGreater(high,low)

    def test_auto_chart_without_video_and_manual_regeneration(self):
        app=QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            w=Dashboard(True)
            w.setAttribute(Qt.WA_DontShowOnScreen)
            w.cfg.update(data_dir=directory,baseline_s=.5)
            try:
                w.connect_live()
                wait(950)
                w.zero()
                w.video.auto.setChecked(False)
                w.sample.setText("模拟物品")
                w.notes.setPlainText("模拟实验")
                w.record()
                wait(350)
                root=w.last_path
                w.acq.mark(1,"开始","")
                wait(200)
                w.acq.mark(1,"STOP","人工停止")
                w.acq.finish("人工 STOP")
                deadline=time.monotonic()+15
                while (w.job or w.video.charts) and time.monotonic()<deadline:
                    wait(80)
                self.assertFalse(w.job or w.video.charts)
                self.assertFalse((root/"dashboard.mp4").exists())
                self.assertTrue((root/OUTPUT).is_file(),(root/"comparison.log").read_text(encoding="utf8"))
                with Image.open(root/OUTPUT) as png:
                    self.assertEqual(png.size,(1440,810))
                    png.verify()
                h=Replay(root)
                self.assertEqual(h.meta["status"],"incomplete")
                (root/h.frames[1]["file"]).unlink()
                _,spans,traces,_=series(h)
                self.assertFalse(spans[0][3])
                self.assertTrue(np.isnan(traces[2][3][1]))
                self.assertEqual(len(traces[2][3]),len(h.ft))
                self.assertEqual(len(traces[0][3]),len(h.times))
                (root/OUTPUT).unlink()
                w.load(root)
                w.video.controls()
                w.video.chart_btn.click()
                self.assertIn(root,w.video.charts)
                deadline=time.monotonic()+15
                while w.video.charts and time.monotonic()<deadline:
                    wait(80)
                self.assertTrue((root/OUTPUT).is_file())
            finally:
                w.close()
