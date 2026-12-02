"""Check fitted source isolation, compositing order and eye protection."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from recon.side_profile import apply, fitted_source


class SideProfileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)/'source.json'
        self.source = {'parts': [
            {'part': 'body', 'kind': 'mass', 'params': {'center': [0, 0, 0]}},
            {'part': 'eyes', 'kind': 'mass', 'params': {'center': [.04, -.2, .44]}},
            {'part': 'mouth', 'kind': 'mass', 'params': {'center': [0, -.25, .39]}}]}
        self.path.write_text(json.dumps(self.source))

    def test_replacement_drops_old_cut_pair_and_preserves_held_parts(self):
        previous = {'parts': self.source['parts']+[
            {'part': 'mouth', 'kind': 'grid', 'op': 'add-after', 'params': {'file': 'old-add.npz'}},
            {'part': 'mouth', 'kind': 'grid', 'op': 'carve-after', 'params': {'file': 'old-cut.npz'}}]}
        config = {'assemblySource': str(self.path), 'snout': {
            'sourceSha256': hashlib.sha256(self.path.read_bytes()).hexdigest(),
            'grids': {'add': {'file': 'new-add.npz'}, 'cut': {'file': 'new-cut.npz'}}}}
        result = apply(previous, config)
        self.assertEqual(result['parts'][:3], self.source['parts'])
        self.assertEqual([p['params']['file'] for p in result['parts'] if p['kind'] == 'grid'],
                         ['new-add.npz', 'new-cut.npz'])
        self.assertEqual(previous['parts'][-1]['params']['file'], 'old-cut.npz')
        self.assertEqual([p['op'] for p in result['parts'][-2:]], ['add-after', 'carve-after'])

    def test_fitted_edit_preserves_source_and_rejects_held_anatomy_edits(self):
        replacement = {'part': 'mouth', 'kind': 'mass', 'params': {'center': [0, -.26, .39]}}
        config = {'materialSource': str(self.path), 'partEdits': [{'index': 2, 'part': replacement}]}
        result = fitted_source(config)
        self.assertEqual(result['parts'][:2], self.source['parts'][:2])
        self.assertEqual(json.loads(self.path.read_text()), self.source)
        config['partEdits'][0]['index'] = 1
        with self.assertRaisesRegex(ValueError, 'fitted facial'):
            fitted_source(config)

    def test_changed_fitted_source_is_rejected_before_build(self):
        config = {'assemblySource': str(self.path), 'snout': {'sourceSha256': '0'*64}}
        with self.assertRaisesRegex(ValueError, 'source changed'):
            apply({}, config)

    def test_coupled_tongue_edit_preserves_anatomical_group(self):
        tongue = {'part': 'tongue', 'kind': 'mass', 'params': {'center': [0, -.25, .35]}}
        self.path.write_text(json.dumps({'parts': self.source['parts']+[tongue]}))
        moved = {'part': 'tongue', 'kind': 'mass', 'params': {'center': [0, -.244, .35]}}
        config = {'materialSource': str(self.path), 'partEdits': [{'index': 3, 'part': moved}]}
        self.assertEqual(fitted_source(config)['parts'][-1], moved)
        config['partEdits'][0]['part'] = {'part': 'mouth'}
        with self.assertRaisesRegex(ValueError, 'anatomical group'):
            fitted_source(config)

    def test_closing_side_mouth_preserves_front_aperture(self):
        front = {'part': 'mouth', 'kind': 'stencil', 'op': 'carve',
                 'params': {'plane': 'xz'}}
        side = {'part': 'mouth', 'kind': 'stencil', 'op': 'carve',
                'params': {'plane': 'yz'}}
        source = {'parts': self.source['parts']+[front, side]}
        self.path.write_text(json.dumps(source))
        result = fitted_source({'materialSource': str(self.path), 'removeParts': [4]})
        self.assertEqual(result['parts'], self.source['parts']+[front])
        with self.assertRaisesRegex(ValueError, 'side mouth'):
            fitted_source({'materialSource': str(self.path), 'removeParts': [3]})

