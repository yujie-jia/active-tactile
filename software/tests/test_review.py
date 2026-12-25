"""Video and history checks use copies of the sample, never a live experiment."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtTest import QTest
from review import Review
from experiment_notes import NOTES, append_note, read_notes, metadata

SAMPLE = Path(__file__).resolve().parents[1]/"data"/"SIM_DEMO"


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.a = self.base/"UR_实验 A"
        self.b = self.base/"UR_实验 B"
        for i,p in enumerate((self.a,self.b)):
            p.mkdir()
            info = metadata(SAMPLE)
            info["start_ns"]+=i
            info["experiment"]["notes"]="原始记录 <保持>"
            (p/"metadata.json").write_text(json.dumps(info),encoding="utf-8")
        shutil.copy(SAMPLE/"dashboard.mp4", self.a)

    def window(self,root):
        w = Review(root,self.base)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        self.addCleanup(w.close)
        self.addCleanup(w.edit.clear)
        return w

    def test_preserve_original_and_multiple_writers(self):
        orig = (self.a/"metadata.json").read_bytes()
        first = metadata(self.a)
        second = metadata(self.a)
        append_note(self.a,first,"王","第一行\n第二行")
        append_note(self.a,second,"李","复核")
        entries = read_notes(self.a,first)
        self.assertEqual([e["author"] for e in entries],["王","李"])
        self.assertEqual(entries[0]["text"],"第一行\n第二行")
        self.assertEqual((self.a/"metadata.json").read_bytes(),orig)
        with self.assertRaises(ValueError):
            append_note(self.a,metadata(self.b),"张","会话不符")
        path = self.a/NOTES
        path.write_text("{" )
        with self.assertRaises(ValueError):
            append_note(self.a,first,"张","不覆盖")
        self.assertEqual(path.read_text(),"{")

    def test_no_video_and_switch(self):
        w = self.window(self.b)
        self.assertFalse(w.play.isEnabled())
        w.edit.setPlainText("手动记录")
        self.assertFalse(w.save())
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Cancel):
            self.assertFalse(w.load(self.a))
            self.assertEqual(w.root,self.b)
        w.author.setText("李")
        self.assertTrue(w.save())
        w.load(self.a)
        self.assertNotIn("手动记录",w.history.toPlainText())
        self.assertIn("原始记录 <保持>",w.history.toPlainText())
        w.load(self.b)
        self.assertIn("手动记录",w.history.toPlainText())
        self.assertFalse((self.a/NOTES).exists())

    def test_player_and_time_link(self):
        w = self.window(self.a/"dashboard.mp4")
        for _ in range(100):
            if not w.picture.isNull():
                break
            QTest.qWait(50)
        self.assertFalse(w.picture.isNull(),w.player.errorString())
        w.play.click()
        QTest.qWait(450)
        self.assertGreater(w.player.position(),0)
        w.play.click()
        w.slider.setValue(3400)
        QTest.qWait(150)
        w.pin.click()
        pos = w.marked
        self.assertAlmostEqual(pos,3400,delta=60)
        w.author.setText("测试员")
        w.edit.setPlainText("目标时刻")
        w.forward.click()
        w.save_btn.click()
        entry = read_notes(self.a,metadata(self.a))[0]
        self.assertEqual(entry["position_ms"],pos)
        self.assertEqual(entry["video"],"dashboard.mp4")
        self.assertTrue(entry["created_at"])
        w.jump(QUrl("note:0"))
        QTest.qWait(150)
        self.assertAlmostEqual(w.player.position(),pos,delta=60)
        w.load(self.b)
        self.assertFalse(w.play.isEnabled())
        self.assertTrue(w.picture.isNull())

    def test_decision_per_experiment(self):
        w = self.window(self.b)
        self.assertTrue(w.decision.isVisible())
        self.assertIsNone(w.decision.value)
        w.decision.buttons["需要"].click()
        w.decision.buttons["需要"].click()
        w.decision.buttons["不需要"].click()
        w.load(self.a)
        self.assertIsNone(w.decision.value)
        self.assertFalse((self.a/NOTES).exists())
        w.load(self.b)
        self.assertEqual(w.decision.value,"不需要")
        self.assertEqual([e["decision"] for e in w.entries],["需要","不需要"])
        self.assertIn("不需要",w.history.toPlainText())
        (self.b/NOTES).write_text("{")
        w.decision.buttons["需要"].click()
        self.assertTrue(w.decision.buttons["不需要"].isChecked())
        self.assertIn("未保存",w.feedback.text())

    def test_external_video_readonly(self):
        other = self.base/"随手拍.mp4"
        shutil.copy(self.a/"dashboard.mp4",other)
        w=self.window(other)
        self.assertEqual(w.file,other)
        self.assertTrue(w.decision.isHidden())
        self.assertFalse(w.save_btn.isEnabled())
        self.assertFalse((self.base/NOTES).exists())
