import unittest
import cv2
import numpy as np
from markers import Grid
from display_filter import display_series


class Tracking(unittest.TestCase):
    def test_displacement_and_missing(self):
        img = np.full((480,640,3),155,np.uint8)
        for j in range(6):
            for i in range(4):
                cv2.circle(img,(232+i*61,103+j*62),6,(36,36,36),-1)
        grid = Grid(img)
        self.assertEqual(len(grid.templates),24)
        moved = img.copy()
        moved[83:124,212:315] = 155
        cv2.circle(moved,(235,107),6,(36,36,36),-1)
        shift,_ = grid.track(moved)
        np.testing.assert_allclose(shift[0],[3,4],atol=.1)
        self.assertTrue(np.isnan(shift[1]).all())
        self.assertLess(np.max(np.abs(shift[2:])),.1)
        for smooth in [True,False]:
            _,mag,_ = grid.render(moved,smooth)
            self.assertAlmostEqual(mag[0],5.,places=1)

    def test_smoothing_does_not_modify_inputs(self):
        t = np.arange(6000)/100
        data = np.random.default_rng(42).normal(size=(6000,6))
        before = data.copy()
        x,y = display_series(t,data,1)
        self.assertLessEqual(len(x),241)
        self.assertLess(np.std(y),np.std(data)*.25)
        np.testing.assert_array_equal(before,data)
        np.testing.assert_array_equal(display_series(t,data,0)[1],before)
