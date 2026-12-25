"""Stop protocol and cancellation checks. No real sockets or drives."""
from io import BytesIO
from threading import Event
from unittest import TestCase
from unittest.mock import MagicMock, patch

from cycle_run import interruptible_move
from motion_stop import still, stop_program


class StopTests(TestCase):
    def request(self, replies):
        self.sock = MagicMock()
        self.sock.__enter__.return_value = self.sock
        self.sock.makefile.return_value = BytesIO(replies)
        with patch("motion_stop.socket.create_connection",return_value=self.sock) as dial:
            stop_program("simulated")
            dial.assert_called_once_with(("simulated",29999),timeout=.8)

    def test_stop_protocol(self):
        self.request(b"Connected: Universal Robots Dashboard Server\nStopped\n"
                     b"Program running: true\nProgram running: false\n")
        self.assertEqual([c.args[0] for c in self.sock.sendall.call_args_list],
                         [b"stop\n", b"running\n", b"running\n"])

    def test_stop_refused_or_no_feedback(self):
        for reply in (b"Failed to execute: stop\n",b"Stopped\n",b"Stopped\nUnknown\n"):
            with self.assertRaises((RuntimeError,ConnectionError)):
                self.request(b"Connected: Universal Robots Dashboard Server\n"+reply)
            self.assertEqual(self.sock.sendall.call_args_list[0].args,(b"stop\n",))
        with self.assertRaises(ConnectionError):
            self.request(b"other server\n")
        self.sock.sendall.assert_not_called()

    def test_stop_feedback_requires_recent_continuous_stillness(self):
        rows = [[i*10_000_000,i*.01]+[0.]*18 for i in range(1,32)]
        now = 320_000_000
        self.assertTrue(still(rows,0,now))
        self.assertFalse(still(rows,200_000_000,now))
        self.assertFalse(still(rows,0,now+200_000_000))
        self.assertFalse(still(rows[:5]+rows[-5:],0,now))
        self.assertFalse(still([[r[0],1]+r[2:] for r in rows],0,now))
        rows[-2][19] = .02
        self.assertFalse(still(rows,0,now))

    def test_stop_interrupts_active_segment(self):
        cycle = MagicMock()
        ctl = cycle.control
        ctl.getAsyncOperationProgressEx.return_value.isAsyncOperationRunning.return_value = False
        cancel = Event()
        ctl.moveL.side_effect = lambda *args: cancel.set() or True
        with self.assertRaisesRegex(ValueError,"STOP"):
            interruptible_move(cycle,[],cancel)
        ctl.moveL.assert_called_once_with([],cycle.speed,cycle.acceleration,True)
        ctl.stopL.assert_called_once_with()
        cycle.check.assert_not_called()
        with self.assertRaisesRegex(ValueError,"STOP"):
            interruptible_move(cycle,[],cancel)
        self.assertEqual(ctl.moveL.call_count,1)
