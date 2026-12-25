import tempfile
import unittest
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from acquisition import config
from replay import Replay, nearest, timing
from recorder import Session
from robot_receiver import FIELDS


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = dict(config(True),data_dir=tmp.name,reserve_mb=0)

    def test_nearest_and_gap(self):
        indices = nearest(np.array([10,20]), np.array([0,12,15,17,37]))
        self.assertEqual(list(indices),[0,0,0,1,1])
        self.assertEqual(timing(np.array([0,10,30])*1000000,100)["estimated_gaps"],1)

    def test_round_trip(self):
        s = Session(self.cfg,{},{"sample":"测试","notes":"测试"},None)
        now = perf_counter_ns()
        img = np.full((12,20,3),200,dtype=np.uint8)
        s.push("camera",(now,12,img))
        for dt in [0,100_000_000]:
            s.push("robot",(now+dt,3,*([0]*(len(FIELDS)-3)),3))
        s.push("events",(now,1,"失败","manual","a,b"))
        s.close("窗口关闭")
        s.thread.join()
        self.assertFalse(s.failure)
        h = Replay(s.root)
        self.assertEqual(h.meta["status"],"incomplete")
        self.assertEqual(h.events[0]["note"],"a,b")
        np.testing.assert_array_equal(h.frame(0)[0],img)
        self.assertIsNone(h.frame(1)[0])
        self.assertEqual(h.qc()["robot"]["repeated"],1)
        self.assertEqual(h.qc()["abs_camera_minus_robot_ms"]["unmatched"],1)
        (s.root/h.frames[0]["file"]).unlink()
        self.assertIsNone(h.frame(0)[0])

    def test_required_experiment_fields(self):
        for fields in ({}, {"sample":" ", "notes":"测试"}, {"sample":"A", "notes":"　\n"}):
            with self.assertRaises(ValueError):
                Session(self.cfg,{},fields,None)
        self.assertFalse(list(Path(self.cfg["data_dir"]).iterdir()))

    def test_optional_name(self):
        names = set()
        for fields in ({"sample":"样品","notes":"一\n二"}, {"name":"  ", "sample":"样品","notes":"一\n二"}, {"name":"实验A","sample":"S1","notes":"软垫"}):
            s = Session(self.cfg,{},fields,None)
            stamp = perf_counter_ns()
            s.push("robot",(stamp,1,*([0]*(len(FIELDS)-3)),1))
            s.push("camera",(stamp,0,np.zeros((8,8,3),dtype=np.uint8)))
            s.close()
            s.thread.join()
            info = Replay(s.root).meta["experiment"]
            if fields.get("name")=="实验A":
                self.assertEqual(info,fields)
            else:
                self.assertTrue(info["name"].startswith("实验_"))
                self.assertEqual((info["sample"],info["notes"]),("样品","一\n二"))
                names.add(info["name"])
        self.assertEqual(len(names),2)

    def test_low_space(self):
        s = Session(dict(self.cfg,reserve_mb=10**12),{}, {"sample":"A","notes":"低空间"},None)
        s.thread.join(3)
        self.assertIn("磁盘",s.failure)
        self.assertIn("incomplete",(s.root/"metadata.json").read_text(encoding="utf8"))

    def test_interruption(self):
        from acquisition import Acquisition
        import time
        a = Acquisition(self.cfg)
        try:
            deadline = time.perf_counter()+2
            while (not a.frames or not a.rows) and time.perf_counter()<deadline:
                time.sleep(.02)
            s = a.record({"sample":"A","notes":"中断"})
            time.sleep(.15)
            a.shutdown("模拟断开")
            s.thread.join(3)
            self.assertFalse(s.failure)
            h = Replay(s.root)
            self.assertEqual(h.meta["status"],"incomplete")
            self.assertEqual(h.meta["reason"],"模拟断开")
            self.assertTrue(len(h.frames))
        finally:
            a.shutdown()
            a.join()

    def test_no_control_imports(self):
        for name in ("app","acquisition","robot_receiver","dashboard","validate","recorder","camera_capture"):
            source = (Path(__file__).resolve().parents[1]/(name+".py")).read_text(encoding="utf8")
            for forbidden in ("rtde_control","arm_cycle_3","moveL(","moveJ("):
                self.assertNotIn(forbidden,source)
