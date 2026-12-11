"""Geometric invariants of the standalone animal closed-mouth chart."""
import unittest
import numpy as np
from recon.animal_closed_face import construct, round_chin, fit_lining, OPTIONS


class AnimalClosedFaceTests(unittest.TestCase):
    def test_chart_preserves_order_and_never_pushes_forward_or_sideways(self):
        z = np.linspace(.28, .415, 1000)
        for name, config in OPTIONS.items():
            for x in [0., .01, .025, .04, .06]:
                for y in [-.28, -.25, -.22, -.18]:
                    p = np.column_stack([np.full(len(z), x), np.full(len(z), y), z])
                    q = construct(p, np.zeros(len(p),int), ['skin','nose'], config)
                    with self.subTest(option=name,x=x,y=y):
                        self.assertTrue(np.all(np.diff(q[:,2])>0))
                        np.testing.assert_array_equal(q[:,0],p[:,0])
                        self.assertTrue(np.all(q[:,1]>=p[:,1]))

    def test_nose_and_distant_anatomy_are_exact(self):
        p = np.array([[0,-.28,.398],[.09,-.24,.37],[0,-.16,.35],
                      [0,-.25,.42],[0,-.25,.27]])
        for config in OPTIONS.values():
            np.testing.assert_array_equal(construct(p,[1,0,0,0,0],['skin','nose'],config),p)

    def test_lower_lip_sits_behind_retained_upper_pad(self):
        p=np.array([[.01,-.270,.374],[.01,-.254,.349]])
        for config in OPTIONS.values():
            q=construct(p,[0,0],['skin','nose'],config)
            self.assertGreater(q[1,1]-q[0,1],.015)
            self.assertGreater(q[1,2],.365)

    def test_chin_guide_has_exact_pad_and_remote_collar(self):
        p=np.array([[0,-.27,.380],[.08,-.24,.340],[0,-.25,.299],
                    [0,-.25,.340]])
        q=round_chin(p,p)
        np.testing.assert_array_equal(q[:3],p[:3])
        self.assertLess(q[3,1],p[3,1])
        self.assertGreater(q[3,2],p[3,2])
        np.testing.assert_array_equal(q[:,0],p[:,0])

    def test_internal_transfer_holds_nose_upper_root_and_chin(self):
        p=np.array([[0,-.28,.399],[.025,-.24,.392],[0,-.25,.340],
                    [.08,-.23,.370],[0,-.22,.370]])
        reference=p+[0.,.001,0.]
        q=fit_lining(p,p,reference)
        np.testing.assert_array_equal(q[:4],p[:4])
        self.assertGreater(q[4,1],p[4,1])
        self.assertGreater(q[4,2],p[4,2])


if __name__=='__main__':
    unittest.main()
