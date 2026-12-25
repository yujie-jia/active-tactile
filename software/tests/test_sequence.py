"""Offline Qt integration: no control/receive library or hardware."""
import os
import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from dashboard import Dashboard
from cycle_run import Sequence, execute
from validate import wait
from replay import Replay


class SimRobot:
    def __init__(self,plan):
        self.operation = 0
        self.pose = plan['start'][:]
        self.expected = [(p[key] if key=='end' else plan['start'],p['speed'],p['acceleration'])
                         for p in plan['rounds'] for key in ('end','start')]
    def getTimestamp(self): return time.perf_counter()
    def isConnected(self): return True
    def getRuntimeState(self): return 1
    def isProgramRunning(self): return True
    def getRobotMode(self): return 7
    def getSafetyMode(self): return 1
    def getActualTCPSpeed(self): return [0.]*6
    def getActualTCPPose(self): return self.pose[:]
    def isPoseWithinSafetyLimits(self,pose): return True
    def getAsyncOperationProgressEx(self): return self
    def operationId(self): return self.operation
    def isAsyncOperationRunning(self): return self.operation==1 and self.hold
    def stopL(self):
        self.hold = False
        self.stopped = True
    def moveL(self,pose,speed,accel,async_mode):
        self.operation += 1
        assert async_mode and self.expected.pop(0)==(pose,speed,accel)
        self.pose = pose[:]
        return self.outcome
    def disconnect(self): pass
    def stopScript(self): pass


def simulate(pipe,ip,plan,cancel):
    assert ip in ("success","failure","hold")
    robot = SimRobot(plan)
    robot.outcome = ip!='failure'
    robot.hold = ip=='hold'
    try:
        execute(pipe,ip,plan,lambda _:robot,lambda _:robot,cancel)
        assert not robot.expected
        pipe.send(("done",3,"完成",time.perf_counter_ns()))
    except Exception as exc:
        pipe.send(("error",0,str(exc),time.perf_counter_ns()))
    finally:
        pipe.close()


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        w = self.w = Dashboard(True)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.cfg.update(data_dir=tmp.name,baseline_s=.5)
        w.connect_live()
        self.addCleanup(w.close)
        w.sample.setText("样品 #1")
        w.notes.setPlainText("联动测试")
        self.seq = Sequence(w)
        # All device workers use a copy of the mock configuration.
        self.assertTrue(w.acq.cfg["mock"])
        w.acq.cfg["robot_ip"] = "success"
        self.addCleanup(patch.stopall)
        patch("cycle_run.worker",simulate).start()
        wait(900)
        w.zero()
        with patch.dict(w.cfg,mock=False):
            self.seq.request()
        wait(180)
        self.assertEqual(self.seq.phase,"prompt",w.status.text())
        self.assertIsNone(self.seq.proc)
        self.assertIsNone(w.job)

    def confirm(self,text="RUN"):
        self.seq.dialog.setTextValue(text)
        self.seq.dialog.accept()
        deadline = time.monotonic()+12
        while self.seq.phase!="idle" and time.monotonic()<deadline:
            wait(70)
        self.assertEqual(self.seq.phase,"idle",self.w.status.text())
        self.assertFalse(self.w.automating)

    def test_stop_manual_recording(self):
        self.seq.dialog.reject()
        w = self.w
        w.record()
        self.assertIsNotNone(w.job)
        wait(200)
        # The acquisition threads were created in mock mode. Exercise the UI
        # connection branch with a stubbed Dashboard, never a live socket.
        with patch("motion_stop.socket.create_connection") as dial, \
                patch("motion_stop.stop_program") as stop, patch.dict(w.acq.cfg,mock=False):
            w.state()
            w.operator.button.click()
            wait(900)
            stop.assert_called_once_with("success")
            dial.assert_not_called()
            self.assertFalse(w.operator.blocked)
            self.assertIsNone(w.job)
            h = Replay(w.last_path)
            self.assertEqual(h.meta["status"],"incomplete")
            self.assertIn("STOP",[r["phase"] for r in h.events])

    def test_stop_prompt(self):
        self.w.operator.button.click()
        self.assertEqual(self.seq.phase,"idle")
        self.assertIsNone(self.seq.dialog)
        self.assertIsNone(self.seq.proc)
        wait(550)
        self.assertFalse(self.w.operator.blocked)

    def test_stop_failed_feedback_blocks_new_run(self):
        w = self.w
        op = w.operator
        with patch("motion_stop.socket.create_connection") as dial:
            op.button.click()
            op.result(op.serial,"Dashboard 超时")
            self.assertTrue(op.blocked)
            self.assertIn("无法确认停止",op.banner.text())
            self.seq.request()
            self.assertEqual(self.seq.phase,"idle")
            self.assertFalse(w.start_btn.isEnabled())
            self.assertFalse(w.cycles_btn.isEnabled())
            op.button.click()
            op.result(op.serial-1,"旧请求超时")
            wait(650)
            self.assertFalse(op.blocked)
            dial.assert_not_called()

    def test_stop_baseline(self):
        self.seq.dialog.setTextValue("RUN")
        self.seq.dialog.accept()
        wait(170)
        self.w.operator.button.click()
        wait(600)
        self.assertIsNone(self.seq.proc)
        h = Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"incomplete")
        self.assertIn("STOP",[r["phase"] for r in h.events])

    def test_stop_during_bottom_hold(self):
        self.seq.dialog.setTextValue("RUN")
        self.seq.dialog.accept()
        deadline = time.monotonic()+6
        while "最低点停留" not in self.w.status.text() and time.monotonic()<deadline:
            wait(30)
        self.assertIn("最低点停留", self.w.status.text())
        self.w.operator.button.click()
        self.assertTrue(self.seq.cancel.is_set())
        wait(1300)
        self.assertEqual(self.seq.phase,"idle")
        h=Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"incomplete")
        self.assertEqual(h.qc()["cycles"]["1"],["开始","下移","到达下端","STOP"])
        self.assertFalse(h.qc()["cycles"]["2"])

    def test_stop_during_motion(self):
        self.w.acq.cfg["robot_ip"] = "hold"
        self.seq.dialog.setTextValue("RUN")
        self.seq.dialog.accept()
        deadline = time.monotonic()+6
        while not self.seq.number and time.monotonic()<deadline:
            wait(40)
        self.assertEqual(self.seq.number,1)
        self.w.log_btn.click()
        wait(300)
        self.w.operator.button.click()
        self.assertTrue(self.seq.cancel.is_set())
        self.assertTrue(self.w.operator.blocked)
        self.assertEqual(self.seq.phase,"aborting")
        wait(1100)
        self.assertEqual(self.seq.phase,"idle")
        h=Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"incomplete")
        self.assertEqual(h.qc()["cycles"]["1"],["开始","下移","STOP"])
        self.assertEqual(h.qc()["cycles"]["2"],[])

    def test_repeat_cycles(self):
        w = self.w
        btn = w.cycles_btn
        # Keep the simulated arm still past its usual 6 s mock contact.
        with patch("robot_receiver.mock_stroke",return_value=(0.,0.)), patch.dict(w.cfg,mock=False):
            self.assertTrue(w.acq.cfg["mock"])
            self.assertFalse(btn.isEnabled())
            d = self.seq.dialog
            d.shared.setChecked(False)
            for i,line in enumerate(d.fields):
                for field,value in zip(line,(10.25+i,12+i,35+i)):
                    field.setText(str(value))
            self.confirm()
            first = w.last_path
            h = Replay(first)
            self.assertEqual(h.meta["status"],"complete")
            self.assertTrue(btn.isEnabled())
            self.assertIn("再次运行",btn.text())
            btn.click()
            btn.click()
            wait(180)
            d = self.seq.dialog
            self.assertEqual(self.seq.phase,"prompt")
            self.assertIsNone(w.job)
            self.assertIsNone(self.seq.proc)
            self.assertFalse(btn.isEnabled())
            self.assertFalse(d.shared.isChecked())
            self.assertFalse(d.submit.isEnabled())
            self.assertEqual(d.code.text(),"")
            self.assertEqual(d.plan["rounds"],h.meta["experiment"]["motion"]["rounds"])
            self.assertEqual((d.sample.text(),d.notes.toPlainText()),("",""))
            d.sample.setText("下一组")
            d.notes.setPlainText("第二次")
            d.fields[0][0].setText("9.75")
            self.confirm()
            self.assertNotEqual(w.last_path,first)
            self.assertEqual(Replay(w.last_path).meta["status"],"complete")
            self.assertEqual(Replay(first).meta["experiment"]["motion"]["rounds"][0]["depth"],.01025)
            self.assertEqual(Replay(w.last_path).meta["experiment"]["motion"]["rounds"][0]["depth"],.00975)
            self.assertTrue(btn.isEnabled())
            btn.click()
            # Simulate a different start point before the new preview is built.
            with w.acq.lock:
                row = list(w.acq.rows[-1])
                row[10] = .45
                w.acq.rows[-1] = tuple(row)
                self.seq.prompt()
            d = self.seq.dialog
            self.assertAlmostEqual(d.plan["start"][2],.45)
            self.assertEqual(d.targets[0].text(),"440.250")
            d.reject()
            self.assertIsNone(w.job)
            self.assertTrue(btn.isEnabled())
            w.sample.setText("手动组")
            w.notes.setPlainText("再次记录")
            w.record()
            self.assertFalse(btn.isEnabled())
            wait(200)
            w.finish()
            wait(400)
            w.disconnect_devices()
            self.assertFalse(btn.isEnabled())
            self.assertIsNone(self.seq.previous_values)

    def test_parameters(self):
        d = self.seq.dialog
        self.assertTrue(d.shared.isChecked())
        self.assertEqual([f.text() for f in d.fields[0]],["75","10","100"])
        self.assertEqual([z.text() for z in d.targets],["325.000"]*3)
        d.fields[0][0].setText("10.5")
        self.assertEqual([z.text() for z in d.targets],["389.500"]*3)
        d.code.setText("RUN")
        d.fields[0][1].setText("0")
        self.assertFalse(d.submit.isEnabled())
        self.assertEqual(d.code.text(),"")
        self.assertIsNone(d.plan)
        d.restore()
        self.assertEqual(d.plan["speed"],.010)
        self.assertEqual(d.plan["acceleration"],.1)
        self.assertEqual(d.plan["depth"],.075)
        d.shared.setChecked(False)
        for fields,params in zip(d.fields,[(10,12,35),(15,16,60),(20,18,80)]):
            for field,value in zip(fields,params):
                field.setText(str(value))
        self.assertEqual([z.text() for z in d.targets],["390.000","385.000","380.000"])
        self.confirm()
        h = Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"complete",self.w.status.text())
        rounds = h.meta["experiment"]["motion"]["rounds"]
        self.assertEqual([(p["depth"],p["speed"],p["acceleration"]) for p in rounds],
                         [(.01,.012,.035),(.015,.016,.06),(.02,.018,.08)])

    def test_worker_rejects_bad_plan_before_connect(self):
        from unittest.mock import Mock
        factory = Mock()
        d = self.seq.dialog
        for i,bad in enumerate(["100.01","-1","501"]):
            d.fields[0][i].setText(bad)
            self.assertIsNone(d.plan)
            d.restore()
        d.plan["rounds"][2]["end"][0] += .02
        with self.assertRaises(ValueError):
            execute(None,"simulation",d.plan,factory,factory,None)
        factory.assert_not_called()
        d.reject()

    def test_required_details(self):
        d = self.seq.dialog
        d.sample.setText("   ")
        self.assertFalse(d.code.isEnabled())
        d.sample.setText("物品 / 01")
        d.notes.setPlainText("  \n  ")
        self.assertFalse(d.code.isEnabled())
        d.notes.setPlainText("自由说明")
        d.setTextValue("RUN")
        self.assertTrue(d.submit.isEnabled())
        d.notes.setPlainText("说明有修改")
        self.assertEqual(d.code.text(),"")
        d.notes.clear()
        self.confirm()
        self.assertFalse(list(self.root.iterdir()))
        self.assertIsNone(self.seq.proc)

    def test_wrong_confirmation(self):
        self.confirm("run")
        self.assertFalse(list(self.root.iterdir()))

    def test_full_recording(self):
        self.seq.dialog.sample.setText("物品 / A")
        self.seq.dialog.notes.setPlainText("自由说明\n第二行")
        self.w.log_btn.click()
        self.assertEqual(self.w.pages.currentIndex(),1)
        self.confirm()
        log = self.w.log
        text = log.path.read_text(encoding='utf8')
        sequence = ['模拟采集','起始位姿','目标位姿','等待输入 RUN','已收到 RUN','开始记录','两路基线已写入']
        for i in range(1,4):
            sequence.extend([f'开始第 {i}/3 次循环',f'第 {i}/3 次循环已到达下端',f'第 {i}/3 次循环已返回原位',f'第 {i}/3 次循环完成'])
        sequence.extend(['全部 3 次循环执行完成','保存完成'])
        indices = [text.index(message) for message in sequence]
        self.assertEqual(indices,sorted(indices))
        self.assertIn(str(self.w.last_path),text)
        log.search.setText('已到达下端')
        self.assertEqual(len([r for r in log.rows() if not r.isHidden()]),3)
        log.copy.click()
        self.assertEqual(self.app.clipboard().text().count('已到达下端'),3)
        self.w.log_btn.click()
        self.assertEqual(self.w.pages.currentIndex(),0)
        h = Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"complete",self.w.status.text())
        self.assertEqual(h.meta["experiment"]["motion"]["cycles"],3)
        self.assertEqual([r["speed"] for r in h.meta["experiment"]["motion"]["rounds"]],[.010]*3)
        self.assertEqual(h.meta["experiment"]["sample"],"物品 / A")
        self.assertEqual(h.meta["experiment"]["notes"],"自由说明\n第二行")
        self.assertFalse(self.w.decision.isHidden())
        self.assertTrue(self.w.decision.isEnabled())
        for n in ('1','2','3'):
            self.assertEqual(h.qc()["cycles"][n],["开始","下移","到达下端","停留结束","返回","复位","结束"])
            stamps = {e["phase"]: int(e["host_time_ns"]) for e in h.events if e["cycle_id"]==n}
            elapsed = (stamps["停留结束"]-stamps["到达下端"])/1e9
            self.assertGreaterEqual(elapsed,1.0)
            self.assertLess(elapsed,1.5)
            self.assertLessEqual(stamps["停留结束"],stamps["返回"])
            self.assertTrue(any(stamps["到达下端"] < t < stamps["停留结束"] for t in h.ft))
        self.assertEqual(h.meta["experiment"]["motion"]["bottom_hold_s"],1.0)
        self.assertTrue(all(row["source"]=="auto" for row in h.events))
        begin = int(h.events[2]["host_time_ns"])
        end = int(next(e["host_time_ns"] for e in h.events if e["cycle_id"]=="3" and e["phase"]=="结束"))
        self.assertGreater(min(h.ft[-1],h.times[-1])-end,800_000_000)
        self.assertLess(max(h.ft[0],h.times[0]),begin)
        self.assertGreater(min(h.ft[-1],h.times[-1]),end)
        self.assertIsNone(self.w.job)

    def test_no_disk(self):
        self.w.acq.cfg["reserve_mb"] = 10**12
        with patch.object(self.seq,"launch") as launched:
            self.confirm()
            launched.assert_not_called()
        self.assertIn("incomplete",(self.w.last_path/"metadata.json").read_text(encoding="utf8"))

    def test_motion_failure(self):
        self.w.acq.cfg["robot_ip"] = "failure"
        self.confirm()
        h = Replay(self.w.last_path)
        self.assertEqual(h.meta["status"],"incomplete")
        self.assertEqual(h.qc()["cycles"]["1"],["开始","下移","失败"])
        self.assertEqual(h.qc()["cycles"]["2"],[])
        log = self.w.log
        self.assertIn("直线运动失败",log.path.read_text(encoding="utf8"))
        log.level.setCurrentIndex(2)
        shown = [r for r in log.rows() if not r.isHidden()]
        self.assertTrue(shown)
        self.assertTrue(all(r.text(1)=="错误" for r in shown))
