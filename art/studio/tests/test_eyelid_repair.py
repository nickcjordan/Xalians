"""The repair adds rigid caps and the explicitly authorized additive fixed fold."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[1]/'blockout/hypnopet/sculpt.py'
loader = importlib.util.spec_from_file_location('hypnopet_lid_repair', path)
sculpt = importlib.util.module_from_spec(loader)
loader.loader.exec_module(sculpt)


class EyelidRepairTests(unittest.TestCase):
    def setUp(self):
        self.selection = {'parts': [{'part': 'lids', 'kind': 'eyelid', 'separate': True,
                                    'params': {'clearance': .0006}}],
                          'geometry': {'rig': {'mode': 'rigid', 'lids': []}}}

    def repair(self, spec):
        with patch.object(sculpt, 'Path') as factory:
            factory.return_value.read_text.return_value = json.dumps(self.selection)
            return sculpt.eyelids(spec)

    def test_original_parts_remain_exact_and_lids_are_independent(self):
        original = {'part': 'head', 'kind': 'grid', 'params': {'file': 'baseline.npz'}}
        result = self.repair({'parts': [original]})
        self.assertEqual(result['parts'][0], original)
        self.assertTrue(result['parts'][1]['separate'])
        self.assertEqual(result['eyelids']['rig']['mode'], 'rigid')

    def test_rejected_face_patch_cannot_be_selected(self):
        self.selection['parts'] = [{'part': 'lids', 'kind': 'grid', 'op': 'replace-after'}]
        spec = {'parts': []}
        with self.assertRaises(ValueError):
            self.repair(spec)
        self.assertEqual(spec['parts'], [])

    def test_weighted_skin_recipe_cannot_be_selected(self):
        self.selection['geometry'] = {'blink': {'mode': 'weighted'}}
        with self.assertRaises(ValueError):
            self.repair({'parts': []})

    def test_static_fold_requires_the_additive_contract(self):
        fold = {'part': 'lids', 'kind': 'grid', 'role': 'orbital-fold',
                'op': 'replace-after'}
        self.selection['parts'].insert(0, fold)
        with self.assertRaises(ValueError):
            self.repair({'parts': []})
        self.selection['geometry']['staticFold'] = {'additiveOnly': True}
        self.assertEqual(self.repair({'parts': []})['parts'][0], fold)


if __name__ == '__main__':
    unittest.main()
