"""The selected Hypnopet recipe compiles without historical run-folder reads."""
import builtins
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import site
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT/'art/studio/blockout/hypnopet'
loader = importlib.util.spec_from_file_location('hypnopet_recipe', FOLDER/'sculpt.py')
sculpt = importlib.util.module_from_spec(loader)
loader.loader.exec_module(sculpt)


class HypnopetRecipeTests(unittest.TestCase):
    def setUp(self):
        self.previous = Path.cwd()
        os.chdir(ROOT)
        script = (FOLDER/'build_sculpt.sh').read_text()
        self.repairs = re.search(r'REPAIRS=\$\{REPAIRS:-([^}]+)\}', script)[1].split(',')
        self.base = json.loads((FOLDER/'recipe/body-recon-5.json').read_text())

    def tearDown(self):
        os.chdir(self.previous)

    def test_default_reads_only_repo_and_pinned_stable_art_inputs(self):
        original_open, original_io_open = builtins.open, io.open
        reads = []
        entries = {Path(e['file']).resolve(): e['sha256']
                   for e in sculpt._INPUTS.values() if 'file' in e}
        stable = Path('C:/dev/art-data/studio/blockout/hypnopet/recipe-639').resolve()
        targets = stable.parent/'targets'
        stable_roots = {p.parent for p in entries
                        if p.parent.parent == stable.parent
                        and re.fullmatch(r'recipe-\d+', p.parent.name)}
        runtime = [Path(p).resolve() for p in (sys.base_prefix, site.getusersitepackages(), *site.getsitepackages())]

        def allowed(path):
            self.assertNotIn('/codex-runs/', path.as_posix().lower())
            self.assertTrue(path.is_relative_to(ROOT) or any(path.is_relative_to(r) for r in stable_roots)
                            or path.is_relative_to(targets), str(path))
            return path

        def guarded(opener):
            def read(file, *args, **kwargs):
                if isinstance(file, (str, os.PathLike)):
                    path = Path(file).resolve()
                    if any(path.is_relative_to(root) for root in runtime):
                        return opener(file, *args, **kwargs)
                    allowed(path)
                    if path.suffix in ('.json', '.npz', '.png'):
                        self.assertIn(path, entries, str(path))
                    if not path.is_relative_to(ROOT):
                        self.assertIn(path, entries)
                        with original_io_open(path, 'rb') as stream:
                            self.assertEqual(hashlib.sha256(stream.read()).hexdigest(), entries[path])
                    reads.append(path)
                return opener(file, *args, **kwargs)
            return read

        with patch.dict(os.environ, {}, clear=True), \
                patch('builtins.open', guarded(original_open)), \
                patch('io.open', guarded(original_io_open)):
            result = sculpt.build(self.base, self.repairs)
        self.assertTrue(reads)
        self.assertEqual(self.repairs[-1], 'earback')
        self.assertEqual(result['posteriorSkinPatch']['sourceVerticesSha256'],
                         '9135702634c77f31be12ee6f6f702f34c0fb416915ab4e9037723bd8787814e8')
        self.assertEqual(result['posteriorSkinPatch']['sourceFacesSha256'],
                         'f8df81e5a38d702a92e21a9f7eacdc9b052258b2eb1c0b751b7f48ea36f75a26')
        self.assertIn('skinPatch', result['orbitalVariant'])
        self.assertEqual(result['orbitalVariant']['sourceVerticesSha256'],
                         '2cf2b6d38fbdf808866f7f178489cfed49e3897d99c4f33097c0853b00823a53')

        def inspect(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in ('file', 'sourceSpec', 'profilesOverride', 'sectionReference',
                               'protection', 'reference') and isinstance(item, str):
                        path = Path(item).resolve()
                        allowed(path)
                        self.assertTrue(path.is_file(), item)
                        self.assertIn(path, entries, item)
                        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), entries[path])
                        if key == 'sourceSpec':
                            inspect(json.loads(path.read_text()))
                    else:
                        inspect(item)
            elif isinstance(value, list):
                for item in value:
                    inspect(item)
        inspect(result)
        for name in ('refs.json', 'sheet_scale.json'):
            document = json.loads((FOLDER/'recipe'/name).read_text())
            for view in document.values():
                if isinstance(view, dict):
                    source = allowed(Path(view.get('file', view.get('sheet'))).resolve())
                    self.assertIn(source, entries)
                    self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), entries[source])

    def test_recipe_size_budget(self):
        files = [p for p in (FOLDER/'recipe').rglob('*') if p.is_file()]
        self.assertLess(sum(p.stat().st_size for p in files), 10_000_000)
        for path in files:
            self.assertLess(path.stat().st_size, 2_000_000, path.name)

    def test_explicit_eye_variant_override_survives(self):
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder)/'variant.json'
            config.write_text(json.dumps({'experiment': 'custom-eye-variant'}))
            with patch.dict(os.environ, {'HYPNOPET_EYE_VARIANT_CONFIG': str(config)}):
                result = sculpt.build(self.base, self.repairs)
        self.assertEqual(result['orbitalVariant'], {'experiment': 'custom-eye-variant'})

    def test_changed_mapped_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/'changed.json'
            source.write_text('{}')
            with patch.dict(sculpt._INPUTS, {'historical-source': {
                    'file': str(source), 'sha256': '0'*64}}):
                with self.assertRaisesRegex(ValueError, 'Recipe dependency changed: .*expected SHA-256 '+ '0'*64):
                    sculpt.bind_inputs({'file': 'historical-source'})

    def test_missing_mapped_input_names_file_and_expected_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/'missing.npz'
            with patch.dict(sculpt._INPUTS, {'historical-source': {
                    'file': str(source), 'sha256': 'a'*64}}):
                with self.assertRaisesRegex(FileNotFoundError, 'missing.npz; expected SHA-256 '+ 'a'*64):
                    sculpt.build(self.base, self.repairs)

    def test_direct_config_is_hash_checked_before_reading(self):
        with patch.dict(sculpt._INPUTS, {'direct-config': {
                'file': str(FOLDER/'recipe/eyes-639.json'), 'sha256': '0'*64}}):
            with self.assertRaisesRegex(ValueError, 'eyes-639.json; expected SHA-256 '+ '0'*64):
                sculpt.build(self.base, self.repairs)

    def test_empty_eye_override_preserves_native_seat_experiment(self):
        with patch.dict(os.environ, {'HYPNOPET_EYE_VARIANT_CONFIG': ''}):
            result = sculpt.build(self.base, self.repairs)
        self.assertNotIn('orbitalVariant', result)
