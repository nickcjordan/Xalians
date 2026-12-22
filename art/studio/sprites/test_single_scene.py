"""Exercise the complete v5 schedule without loading a look or Blender."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coat_boards import previous_cell, previous_label, proof_settings, registered, swatches
from coat_review import gold, motion
from emission import read_eye, read_horn, store_emit, valid_emit
from export import check_depth_inputs, preserve_eyes, scaled
from compare_rates import depth_change
from eye_board import check_visibility
from repair_candidates import classify, ranges
from rest import apply_rest, shade_map
from sparkle import eye_pixels
from playback import stage_sequence
from crossing_board import projected
from job import mixed_look, prepare, save
from plan import FACINGS, project, samples
from single_scene import (FOLDS, MOUTHS, challenge_poses, check_contract, danger, ear_poses, margins,
                          report, routing, standard_poses, verify_plan)
from sources import roots
from snout_board import measure as patch_stats
from transfer import digest

COUNTS = dict(zip(("idle", "move", "hurt", "evade", "guard", "displaced", "held", "faint",
                   "act.light", "act.heavy", "sig.empathic-steadying", "sig.chromatic-horn-trance",
                   *MOUTHS), (120, 13, 15, 21, 22, 20, 36, 32, 22, 34, 46, 50, 42, 60, 39)))


def fixture():
    rows = []
    frames = {}
    for name, length in COUNTS.items():
        markers = {"emote.yawn": ("peak", 1125), "emote.cheer": ("apex", 500),
                   "sig.chromatic-horn-trance": ("emit", 700)}
        events = []
        if name in markers:
            event, ms = markers[name]
            events.append(dict(name=event, timeMs=ms))
        rows.append(dict(name=name, frames24=length, events=events))
        frames[name] = [dict(sockets=dict(head=[0, int(i == 6), 0]), controls=dict(
            blink=float(i == 24), fur_glow=float(i == 15)), bounds=[[-.1]*4, [.1]*4],
            floorMm=dict(body=int(i == 5))) for i in range(length)]
    source = dict(mouthException=list(MOUTHS), rows=rows, bridgeSha256="bridge", emit=True,
                  hornMask=True, floorClampHeight=0)
    measure = dict(scale=4, angles=dict(side=[20, 5], three_quarter=[45, 15]), frames=frames,
                   facings={v:dict(canvas=[600, 800], origin=[240, 580]) for v in FACINGS})
    return source, measure


class SingleScene(unittest.TestCase):
    def test_export_checks_rendered_eye_pass_and_counts_holds_once(self):
        from unittest.mock import patch
        from export import verify_lids
        from product import release_step
        name = "emote.yawn"
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertEqual(release_step(out, 1), 1)
            save(out/"single-scene.json", {"matteReference": "reference"})
            self.assertEqual(release_step(out, 1), 2)
            view = dict(canvas=[2, 2])
            measure = dict(facings=dict.fromkeys(FACINGS, view),
                           frames={name: [dict(controls=dict(mouth=.8))]})
            routes = {name: {0: (out, 0), 1: (out, 0)}}
            rows = [dict(clip=name, index=0, facing=v, eyePixels=count, faceMode=mode)
                    for v, count, mode in zip(FACINGS, [1, 0], ["lining", "closed"])]
            def matte(path, size):
                return np.array([["side" in path.parts, False], [False, False]])
            with patch("journal.records", return_value=rows), patch("emission.read_eye", matte):
                self.assertEqual(verify_lids(out, measure, routes),
                                 dict(closedMasters={name: {"three_quarter": [0]}},
                                      liningMasters={name: {"side": [0]}}))
                rows[1]["faceMode"] = "normal"
                with self.assertRaisesRegex(ValueError, "eye matte"):
                    verify_lids(out, measure, routes)

    def test_matte_reference_tracks_facing_and_held_source(self):
        from unittest.mock import patch
        from plan import lid_state
        source, m = fixture()
        source.update(eyeMask=True, motionSha256="motion", clipsSha256="clips", sceneSha256="scene")
        m.update(eyeMask=True)
        with TemporaryDirectory() as tmp, patch("single_scene.gate"), patch("builtins.print"):
            out = Path(tmp)
            old = out/"reference"
            old.mkdir()
            for folder in (out, old):
                save(folder/"source.json", source)
                save(folder/"measure.json", m)
            save(out/"halo.json", {"denoise": "Stable"})
            np.savez(out/"motion.npz", **{k: np.arange(n).clip(max=30 if k == "faint" else n)
                                         for k, n in COUNTS.items()})
            frames = {r["name"]: [[".", i] for i in samples(r, "B")] for r in source["rows"]}
            frames["faint"][-1][1] = 30
            reference = dict(stage="B", halo={"denoise": "Stable"}, frameSources=frames,
                             closedMasters={"idle": {"side": [24]}})
            save(old/"export.json", reference)
            report(out, False, True, old)
            plan = verify_plan(out, source, m)
            self.assertEqual(len(plan["poses"]), 13)
            self.assertIn(["idle", 92], plan["poses"])
            self.assertEqual(plan["poses"][plan["displayFrames"].index(["faint", 32])], ["faint", 30])
            self.assertEqual(plan["predictClosed"], reference["closedMasters"])
            frames["faint"][-1][1] = 31
            save(old/"export.json", reference)
            with self.assertRaisesRegex(ValueError, "hold mapping"):
                report(out, False, True, old)
        controls = dict(blink=1, mouth=.8)
        self.assertEqual(lid_state(1, "emote.cheer", "three_quarter", controls), "normal")
        self.assertEqual(lid_state(1, "emote.cheer", "side", controls), "lining")
        self.assertEqual(lid_state(0, "emote.cheer", "side", controls), "closed")

    def test_repair_draw_cost(self):
        from repair_export import render_cost
        rows = [dict(clip="idle", facing="side", index=i, seconds=t)
                for i, t in enumerate((11, 19, 12))]
        selected = {("idle", "side", i) for i in (0, 2)}
        lines = render_cost(rows, selected)
        self.assertIn("|All repair draws|3|42.000|14.0000|19.0000|", lines)
        self.assertIn("|Selected masters|2|23.000|11.5000|12.0000|", lines)
        self.assertEqual(lines[-3], "|idle|side|2|19.0000|discarded|")
        with self.assertRaises(ValueError):
            render_cost(rows + rows[:1], selected)
        with self.assertRaises(ValueError):
            render_cost(rows[:2], selected)

    def test_v6_matte_is_per_view(self):
        from repair_views import face_mode
        for blink in (.501, .983, 1):
            pose = dict(blink=blink, mouth=1)
            self.assertEqual(face_mode(0, "idle", "side", pose), "closed")
            self.assertEqual(face_mode(1, "idle", "three_quarter", pose), "keep")
            pose["mouth"] = .99
            self.assertEqual(face_mode(1, "emote.yawn", "side", pose), "lining")
            self.assertEqual(face_mode(1, "emote.yawn", "three_quarter", pose), "keep")
            self.assertEqual(face_mode(0, "emote.yawn", "side", pose), "closed")

    def test_v6_export_hold_mapping(self):
        from repair_export import overrides, targets
        rows = [dict(name="faint", frames24=2), dict(name="idle", frames24=4)]
        a, b = ("faint", "side", 0), ("idle", "three_quarter", 2)
        live = {a: a, ("faint", "side", 1): a, b: b}
        routes = dict(faint=[[".", 0], [".", 0]], idle=[[".", 0], [".", 2]])
        selected = targets(rows, live, routes)
        self.assertEqual(selected, {a: [(0, 0), (1, 1)], b: [(2, 1)]})
        self.assertEqual(overrides(selected), dict(faint=dict(side=[0]), idle=dict(three_quarter=[2])))
        routes["faint"][1][1] = 1
        with self.assertRaises(ValueError):
            targets(rows, live, routes)

    def test_v6_controls_and_holds(self):
        from repair_views import active, schedule
        def pose(blink, mouth=1):
            return dict(controls=dict(blink=blink, mouth=mouth))
        frames = {"idle": [pose(.49999), pose(.6), pose(.5)],
                  "emote.cheer": [pose(.2, .99999), pose(.5, .7)],
                  "faint": [pose(1), pose(1)]}
        routes = {"idle": {0: (None, 0), 2: (None, 2)},
                  "emote.cheer": {0: (None, 0), 1: (None, 1)},
                  "faint": {0: (None, 0), 1: (None, 0)}}
        source, live, masters = schedule(frames, routes)
        self.assertEqual((len(source), len(live), len(masters)), (11, 9, 7))
        self.assertNotIn(("idle", "side", 1), live)
        self.assertIn(("emote.cheer", "side", 0), live)
        self.assertNotIn(("emote.cheer", "three_quarter", 0), live)
        self.assertEqual(live["faint", "side", 1], ("faint", "side", 0))
        self.assertFalse(active("idle", "side", dict(blink=.49999, mouth=.7)))
        routes["idle"][2] = (None, 0)
        with self.assertRaises(ValueError):
            schedule(frames, routes)

    def test_depth_repeat_settings(self):
        before = dict(glowDepth=dict(strength=.67, amber=16), innerBloom=dict(strength=.26))
        after = dict(before, glowDepth=dict(strength=.25, amber=16))
        identity = {"halo.json": "new", "measure.json": "same"}
        report = dict(halo=before, stage="B", singleLook="v5",
                      finishInputs={"halo.json": "old", "measure.json": "same"})
        check_depth_inputs(report, after, identity)
        retry = dict(report, halo=after, finishInputs=identity)
        check_depth_inputs(report, after, identity, report)
        check_depth_inputs(report, after, identity, retry)
        with self.assertRaises(ValueError):
            check_depth_inputs(report, after, identity, dict(retry, singleLook="v6"))
        with self.assertRaises(ValueError):
            check_depth_inputs(report, after, identity, dict(retry, halo=before))
        for change in (dict(innerBloom=dict(strength=.27)), dict(glowDepth=dict(strength=.25, amber=0))):
            with self.assertRaises(ValueError):
                check_depth_inputs(report, dict(after, **change), identity)
        with self.assertRaises(ValueError):
            check_depth_inputs(report, after, {**identity, "measure.json": "different"})
        with self.assertRaises(ValueError):
            check_depth_inputs(dict(report, stage="A"), after, identity)

    def test_depth_repeat_comparison(self):
        old = Image.new("RGBA", (2, 3), (100, 60, 25, 255))
        new = old.copy()
        self.assertFalse(depth_change(old, new, 1))
        new.putpixel((0, 0), (101, 60, 25, 255))
        self.assertTrue(depth_change(old, new, 1.0001))
        with self.assertRaises(ValueError):
            depth_change(old, new, 1)
        new.putpixel((1, 2), (100, 60, 25, 254))
        with self.assertRaises(ValueError):
            depth_change(old, new, 2.7)

    def test_lid_and_glow_repair_boundaries(self):
        self.assertEqual(ranges([]), "none")
        self.assertEqual(ranges([4, 1, 4, 6, 5, 9]), "1, 4-6, 9")
        for blink, glow, expected in [(.49, 2, (False, False, False)),
                                      (.5, 2, (False, True, False)),
                                      (.999963, 2.0001, (False, True, True)),
                                      (1, 1, (True, False, False)),
                                      (1, 2.7, (True, False, True))]:
            self.assertEqual(classify(dict(controls=dict(blink=blink, fur_glow=glow))), expected)

    def test_parallel_preflight_checks_all_bounds_and_pins_the_measured_plan(self):
        from unittest.mock import patch
        source, m = fixture()
        source.update(sceneSha256="look-scene", eyeMask=True)
        m.update(eyeMask=True)
        with TemporaryDirectory() as tmp, patch("single_scene.gate"), patch("builtins.print"):
            out = Path(tmp)
            save(out/"source.json", source)
            save(out/"measure.json", m)
            (out/"motion.npz").write_bytes(b"motion")
            with self.assertRaisesRegex(ValueError, "Rehearsal"):
                report(out, True, plan_only=True)
            report(out, False, plan_only=True)
            plan = verify_plan(out, source, m)
            self.assertEqual(len(plan["poses"]), 15)
            self.assertFalse((out/"sweep-1.md").exists())
            (out/"cache").mkdir()
            save(out/"cache/settings.json", {})
            report(out, False, plan_only=True)
            m["frames"]["idle"][-1]["bounds"][0][0] = -.149
            save(out/"measure.json", m)
            with self.assertRaisesRegex(ValueError, "margin"):
                report(out, False, plan_only=True)
            m["frames"]["idle"][-1]["bounds"][0][0] = -.101
            save(out/"measure.json", m)
            with self.assertRaisesRegex(ValueError, "plans differ"):
                report(out, False, plan_only=True)
            with self.assertRaisesRegex(ValueError, "no longer matches"):
                verify_plan(out, source, m)

    def test_missing_far_eye_and_incomplete_blink_fail_the_board(self):
        eyes = [(24, 23), (76, 18)]
        visible = np.zeros((64, 96), bool)
        check_visibility(visible, eyes, False)
        visible[24, 25] = True
        with self.assertRaises(ValueError):
            check_visibility(visible, eyes, True)
        with self.assertRaises(ValueError):
            check_visibility(visible, eyes, False)
        visible[18, 76] = True
        check_visibility(visible, eyes, True)

    def test_visible_coverage_keeps_the_horn_and_rejects_a_missing_matte(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"001.png"
            a = np.zeros((16, 20, 5), np.float16)
            a[1, 2, 3] = .5
            a[6, 5, 4] = .001
            store_emit(path, a)
            self.assertTrue(valid_emit(path, (20, 16), True, True))
            np.testing.assert_array_equal(read_horn(path, (20, 16)), a[:, :, 3])
            np.testing.assert_array_equal(read_eye(path, (20, 16)), a[:, :, 4] > 0)
            store_emit(path, a[:, :, :4])
            self.assertTrue(valid_emit(path, (20, 16), True))
            self.assertFalse(valid_emit(path, (20, 16), True, True))
            a[1, 0, 4] = 2
            with self.assertRaises(ValueError):
                store_emit(path, a)

    def test_only_visible_eyes_block_rest_on_an_offset_crop(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"001.png"
            mask = np.zeros((104, 128), bool)
            mask[50, 58] = True
            area = np.s_[13:87, 18:116]
            np.testing.assert_array_equal(eye_pixels(mask, area, 2), mask[area])
            store_emit(path, np.zeros((*mask.shape, 4), np.float16))
            tile = Image.new("RGBA", (128, 104))
            tile.paste((200, 192, 180, 255), (18, 13, 116, 87))
            warm = apply_rest(tile, shade_map(tile, path, 4, 1, mask), 1, 1)
            self.assertEqual(warm.getpixel((58, 50)), tile.getpixel((58, 50)))
            self.assertGreater(warm.getpixel((59, 50))[0], 200)
            mask.fill(False)
            warm = apply_rest(tile, shade_map(tile, path, 4, 1, mask), 1, 1)
            self.assertGreater(warm.getpixel((58, 50))[0], 200)

    def test_partial_coverage_preserves_the_exact_eye_at_both_delivery_scales(self):
        original = Image.new("RGBA", (48, 40), (20, 30, 40, 255))
        updated = Image.new("RGBA", original.size, (192, 202, 212, 255))
        mask = np.zeros((40, 48), bool)
        mask[19, 16] = True
        preserve_eyes(updated, original, mask, 4)
        for n in (1, 2, 4):
            point = (16//n, 19//n)
            self.assertEqual(scaled(updated, n).getpixel(point), scaled(original, n).getpixel(point))
            self.assertEqual(scaled(updated, n).getpixel((20//n, 19//n)), (192, 202, 212, 255))

    def test_muzzle_statistics_keep_tone_separate_from_grain(self):
        a = np.full((40, 40, 4), 128, "uint8")
        a[:, :, 3] = 255
        box = (10, 10, 30, 30)
        plain = patch_stats(Image.fromarray(a), box)
        a[:, ::2, :3] -= 8
        a[:, 1::2, :3] += 8
        noisy = patch_stats(Image.fromarray(a), box)
        self.assertEqual(plain["mean"], noisy["mean"])
        self.assertLess(plain["detailSD"], .01)
        self.assertGreater(noisy["detailSD"], 7)
        a[10, 10, 3] = 200
        with self.assertRaises(ValueError):
            patch_stats(Image.fromarray(a), box)

    def test_final_ear_checks_deduplicate_existing_pairs(self):
        source, m = fixture()
        poses = standard_poses(source["rows"], m["frames"])
        extra = ear_poses(poses)
        self.assertEqual(extra, [("evade", 5), ("act.heavy", 16), ("emote.yawn", 12),
                                 ("emote.yawn", 13), ("emote.yawn", 16)])
        self.assertEqual(len(set(poses+extra)), 15)

    def test_mixed_look_only_applies_to_historical_run(self):
        with TemporaryDirectory() as folder:
            old = Path(folder)/"run-c"
            old.mkdir()
            self.assertTrue(mixed_look(old))
            self.assertFalse(mixed_look(old.parent/"run-d"))
            save(old/"single-scene.json", {})
            self.assertFalse(mixed_look(old))

    def test_held_release_frame_identifies_its_source(self):
        class Example:
            clips = {"idle": {"fps": 12}, "move": {"fps": 24}}
            views = {"side": {"origin": [192, 324]}}

            def cell(self, name, view, i):
                return i

        old = Example()
        self.assertEqual(previous_cell(old, "idle", "side", 55)[0], 27)
        self.assertEqual(previous_label(old, "idle", 55), "R6 held F55")
        self.assertEqual(previous_label(old, "idle", 54), "Release 6")
        self.assertEqual(previous_cell(old, "move", "side", 5)[0], 5)
        self.assertEqual(previous_label(old, "move", 5), "Release 6")

    def test_proof_options_preserve_release_settings(self):
        cfg = dict(restDepth=dict(gold=1, ivory=1), innerBloom=dict(strength=.5),
                   glowDepth=dict(strength=.56, amber=16), coatLight=dict(spill=1, rim=.5))
        variant = proof_settings(cfg, .5, "depth")
        self.assertEqual(variant["restDepth"], dict(gold=.5, ivory=.5))
        self.assertEqual(variant["glowDepth"], dict(strength=.67, amber=16))
        self.assertEqual(variant["innerBloom"]["strength"], .26)
        self.assertEqual(cfg["glowDepth"]["strength"], .56)
        self.assertEqual(cfg["innerBloom"]["strength"], .5)
        self.assertEqual(proof_settings(cfg, 1, "base"), cfg)

    def test_idle_peak_names_the_source_pose_and_packed_index(self):
        class Idle:
            title, previous = "Run E", "Release 8"
            clips = {"idle": dict(loop=True, markers=[], durationMs=250, travel=None, fps=12, frameCount=3)}

            def cell(self, name, view, index):
                return Image.new("RGBA", (16, 16), (230, 160 + index**2, 90, 255))

        stats = {2: {v: {"idle": dict(islands=0, endMAD=0, medianStep=0, largestStep=0)}
                     for v in FACINGS}}
        with TemporaryDirectory() as tmp:
            motion([None, Idle()], {2: Idle()}, stats, 1, Path(tmp))
            result = (Path(tmp)/"motion-1.md").read_text()
            self.assertIn("|Release 8|Run E|", result)
            self.assertEqual(result.count("F5, index 2 (1.0000)"), 2)

    def test_stability_excludes_background_and_pigment_edges(self):
        tile = Image.new("RGBA", (21, 15), (230, 162, 96, 255))
        tile.paste((255, 240, 209, 255), (0, 0, 4, 15))
        tile.paste((230, 162, 96, 128), (17, 0, 21, 15))
        _, mask = gold(tile)
        self.assertEqual(mask.sum(), 9*11)

    def test_stage_cuts_keep_each_shot_and_return(self):
        for stage in ("A", "B"):
            clips = {}
            for r in fixture()[0]["rows"]:
                key = r["name"]
                fps = 24 if stage == "B" and key not in ("idle", "held") else 12
                clips[key] = dict(frameCount=len(samples(r, stage)), fps=fps, markers=r["events"],
                                  durationMs=round(1000*r["frames24"]/24),
                                  loop=key in ("idle", "move", "held", "guard"))
            reel = stage_sequence(clips, excerpts=True)
            self.assertLess(abs(sum(d for _, _, d in reel)-12000), 150)
            for key in clips:
                if not clips[key]["loop"]:
                    last = max(i for i, (k, _, _) in enumerate(reel) if k == key)
                    self.assertEqual(reel[last+1][0], "idle")

    def test_authored_rates_and_exception_list(self):
        source, m = fixture()
        check_contract(source, m)
        for stage, count in [("A", 576), ("B", 988)]:
            self.assertEqual(sum(len(samples(r, stage))*2 for r in source["rows"]), count)
        for changes in [dict(mouthException=list(MOUTHS[:2])), dict(hornMask=False), dict(floorClampHeight=None)]:
            with self.assertRaises(ValueError):
                check_contract(dict(source, **changes), m)
        with self.assertRaises(ValueError):
            check_contract(source, dict(m, scale=2))

    def test_preflight_uses_motion_and_authored_beats(self):
        source, m = fixture()
        self.assertEqual([i for _, i in standard_poses(source["rows"], m["frames"])],
                         [0, 24, 5, 6, 31, 15, 15, 17, 27, 12])
        m["frames"]["idle"][24]["controls"]["blink"] = 0
        with self.assertRaises(ValueError):
            standard_poses(source["rows"], m["frames"])

    def test_fixed_fields_include_signed_offsets(self):
        _, m = fixture()
        row = m["frames"]["idle"][0]
        self.assertEqual(margins(row, m), dict(side=60, three_quarter=60))
        row["bounds"][1][2] = .225
        self.assertEqual(margins(row, m)["three_quarter"], 0)
        self.assertEqual(margins(row, m)["side"], 60)

    def test_sampling_the_worst_distinct_cases(self):
        clean = dict(eye=0, mouth=[0, 0], lid=[0, 0], below=0, skinBelow=0,
                     **{k:[0, 0] for k in FOLDS})
        rows = {i:dict(clean, knee=[10, i]) for i in range(7)}
        rows[1]["lid"] = [1, 0]
        rows[2]["ear"] = [9, 2]
        rows[3]["elbow"] = [5, 4]
        self.assertEqual(danger(rows[1]), 1)
        self.assertEqual(challenge_poses(rows, [6]), [1, 2, 3, 5, 4])
        rows[4]["fringe"] = [16, 16]
        rows[0]["upperArm"] = [7, 7]
        self.assertEqual(challenge_poses(rows, [6]), [1, 2, 3, 4, 0])

    def test_same_folder_holds_only_with_exact_matrices_and_controls(self):
        source, m = fixture()
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            bones = {name:np.arange(length) for name, length in COUNTS.items()}
            bones["emote.yawn"][1] = 0
            bones["move"][1] = 2
            m["frames"]["move"][1]["controls"]["blink"] = .25
            np.savez(out/"motion.npz", **bones)
            paths = routing(out, source["rows"], m, "B")
            self.assertEqual(paths["emote.yawn"][1], (out, 0))
            self.assertEqual(paths["move"][1], (out, 1))
            self.assertEqual(paths["emote.cheer"][13], (out, 13))
            self.assertEqual(paths["emote.yawn"][27], (out, 27))
            self.assertNotIn(1, paths["held"])
            self.assertEqual(sum(map(len, paths.values())), 494)

    def test_rehearsal_cannot_publish_or_mix_sources(self):
        source, m = fixture()
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            for file in ("scene.blend", "motion.npz"):
                (out/file).write_bytes(b"fixture")
            source.update(sceneSha256=digest(out/"scene.blend"), lookSha256="look")
            save(out/"source.json", source)
            m["stamp"] = (out/"scene.blend").stat().st_mtime_ns
            save(out/"measure.json", m)
            save(out/"single-scene.json", dict(scene=source["sceneSha256"], motion=digest(out/"motion.npz"),
                 measurement=digest(out/"measure.json"), rehearsal=True, poses=[["idle", 0]], trial=[]))
            from unittest.mock import patch
            with patch("job.gate"):
                self.assertEqual(prepare(out, ["proof"], 1, 0, samples=9)["total"], 2)
                for stage in ("A", "B", "motion"):
                    with self.assertRaises(ValueError):
                        prepare(out, [stage], 1, 0, samples=9)
            save(out/"alternate.json", {"emote.yawn": None})
            with self.assertRaises(ValueError):
                roots(out, source["rows"])
            with self.assertRaises(ValueError):
                verify_plan(out, source, m)

    def test_reference_registration_and_solid_body_windows(self):
        a = Image.new("RGBA", (600, 600), (230, 155, 120, 255))
        b = Image.new("RGBA", (680, 700))
        b.paste(a, (10, 22))
        first, second = registered([(a, (300, 500)), (b, (310, 522))])
        self.assertEqual(first.tobytes(), second.tobytes())
        self.assertEqual(swatches(a, (300, 500), "side", 2), [[230, 155, 120]]*3)
        with self.assertRaises(ValueError):
            swatches(b, (10, 22), "side", 2)

    def test_exit_projection_matches_the_camera(self):
        field = dict(azimuthDeg=45, elevationDeg=15, origin=[768, 1296])
        mm = np.array([[200., 106., 109.], [0, 0, 0]])
        expected = [np.array(project(p/1000, field, 4))/2 for p in mm]
        np.testing.assert_allclose(projected(mm, field), expected, atol=1e-5)
