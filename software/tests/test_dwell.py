import threading
import time
import unittest
from unittest.mock import Mock
from arm_cycle_3 import ArmCycle, BOTTOM_HOLD_S, tcp_is_stationary
from robot_receiver import mock_stroke


class BottomHold(unittest.TestCase):
    def setUp(self):
        ctl = Mock()
        r = self.r = Mock()
        r.getTimestamp.side_effect = time.monotonic
        r.getRobotMode.return_value = 7
        r.getSafetyMode.return_value = 1
        r.getActualTCPSpeed.return_value = [0.]*6
        r.getActualTCPPose.return_value = [.2,.1,.4,0.,3.,0.]
        self.cycle = ArmCycle(ctl,r,.025,.1)
        r.getActualTCPPose.return_value = self.cycle.end.copy()

    def test_standalone_dwell(self):
        start = time.monotonic()
        self.cycle.hold_bottom()
        elapsed = time.monotonic()-start
        self.assertGreaterEqual(elapsed, 1.)
        self.assertLess(elapsed, 1.5)
        self.cycle.control.moveL.assert_not_called()

    def test_drift_stops_dwell(self):
        self.r.getActualTCPPose.return_value[2] += .01
        with self.assertRaisesRegex(ValueError,"位姿偏差"):
            self.cycle.hold_bottom(threading.Event())
        self.cycle.control.moveL.assert_not_called()

    def test_stationary_speed_components(self):
        self.assertTrue(tcp_is_stationary([.0005, -.0005] * 3))
        for axis in range(6):
            speed = [0.] * 6
            speed[axis] = -.00051
            self.assertFalse(tcp_is_stationary(speed))
        self.assertFalse(tcp_is_stationary([0.] * 5))
        self.assertFalse(tcp_is_stationary([float("nan")] * 6))

    def test_motion_stops_dwell(self):
        self.r.getActualTCPSpeed.return_value[2] = .001
        with self.assertRaisesRegex(ValueError, "机器人尚未静止"):
            self.cycle.hold_bottom(threading.Event())
        self.cycle.control.moveL.assert_not_called()

    def test_simulated_plateau(self):
        for i in range(3):
            start = 6.75+5*i
            self.assertLess(mock_stroke(start-.01)[1], 0)
            for offset in (0,.5,BOTTOM_HOLD_S):
                self.assertEqual(mock_stroke(start+offset),(1.,0.))
            self.assertGreater(mock_stroke(start+BOTTOM_HOLD_S+.01)[1], 0)
