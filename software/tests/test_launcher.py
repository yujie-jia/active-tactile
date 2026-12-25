"""Launcher tests never start a physical device process."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6 import QtCore, QtWidgets
from launcher import Launcher, ROOT


class LauncherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_modes(self):
        with patch("launcher.subprocess.Popen") as spawn:
            w = Launcher()
            self.addCleanup(w.close)
            self.addCleanup(w.timer.stop)
            w.setAttribute(QtCore.Qt.WA_DontShowOnScreen)
            w.show()
            self.app.processEvents()
            spawn.assert_not_called()
            self.assertEqual(set(w.buttons),{"demo","replay","live","cycles"})
            for mode,b in w.buttons.items():
                self.assertTrue(b.isVisible())
                b.click()
                self.assertEqual(spawn.call_args.args[0],["bash",str(ROOT/"run.sh"),mode])
                self.assertTrue(spawn.call_args.kwargs["start_new_session"])
                self.assertFalse(any(btn.isEnabled() for btn in w.buttons.values()))
                w.ready(b.accessibleName())

    def test_select_session(self):
        with tempfile.TemporaryDirectory() as folder, patch("launcher.subprocess.Popen") as spawn, \
                patch("launcher.W.QMessageBox.warning") as warning:
            w = Launcher()
            self.addCleanup(w.close)
            self.addCleanup(w.timer.stop)
            session = Path(folder)/"我的 实验"
            session.mkdir()
            with patch("launcher.W.QFileDialog.getExistingDirectory",return_value=str(session)):
                w.choose()
                warning.assert_called_once()
                spawn.assert_not_called()
                (session/"metadata.json").write_text("{}")
                w.choose()
                self.assertEqual(spawn.call_args.args[0][-2:],["replay",str(session)])
