import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
from recon.posterior_fairing import apply_patch, bounded_fairing


class PosteriorFairingTests(unittest.TestCase):
    def test_outward_allowance_reserves_the_tangential_budget(self):
        p = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
        f = np.array([[0, 1, 2]], np.int32)
        with self.assertRaisesRegex(ValueError, 'ordered displacement bounds'):
            bounded_fairing(p, f, np.ones(len(p)), maximum_mm=.2, outward_mm=.2)

    def test_patch_refuses_wrong_source_topology_and_hash(self):
        p = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
        f = np.array([[0, 1, 2]], np.int32)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'patch.npz'
            np.savez(path, indices=[1], source=p[[1]], target=p[[1]]+[0, 0, .1])
            cfg = dict(file=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                       sourceVerticesSha256=hashlib.sha256(p.astype(np.float32).tobytes()).hexdigest(),
                       sourceFacesSha256=hashlib.sha256(f.tobytes()).hexdigest())
            result = apply_patch(p, f, cfg)
            np.testing.assert_array_equal(result[[0, 2]], p[[0, 2]])
            self.assertAlmostEqual(result[1, 2], .1)
            with self.assertRaisesRegex(ValueError, 'source skin'):
                apply_patch(p+.001, f, cfg)
            with self.assertRaisesRegex(ValueError, 'topology'):
                apply_patch(p, f[:, ::-1], cfg)
            with self.assertRaisesRegex(ValueError, 'hash'):
                apply_patch(p, f, dict(cfg, sha256='0'*64))

    def test_held_domain_and_motion_bounds_on_ridge(self):
        x, y = np.meshgrid(np.linspace(-10, 10, 25), np.linspace(-10, 10, 25))
        p = np.c_[x.ravel(), y.ravel(), (2*np.exp(-(x/2)**2)).ravel()]
        i = np.arange(24)[:, None]*25+np.arange(24)
        f = np.concatenate([np.stack([i, i+1, i+25], -1).reshape(-1, 3),
                            np.stack([i+1, i+26, i+25], -1).reshape(-1, 3)])
        w = ((abs(p[:, 0]) < 8)&(abs(p[:, 1]) < 8)).astype(float)
        q, report = bounded_fairing(p, f, w, maximum_mm=.8, outward_mm=.2)
        np.testing.assert_array_equal(p[w == 0], q[w == 0])
        self.assertGreater(report['maximumMoveMm'], .01)
        self.assertLessEqual(report['maximumMoveMm'], .8+1e-12)
        self.assertLessEqual(report['maximumOutwardNormalMm'], .2+1e-12)
