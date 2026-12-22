"""Offline tests for cache, camera, export, playback and atlas reconstruction."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export import average, clean, export, islands, metadata, passes
from journal import records, recover, control_state, publish
from transfer import verify, table, verify_mouth
from grain import stats
from job import allocation, prepare, read, save, valid
from plan import fixed_field, FACINGS, SOCKETS, axes, canvas, extremes, include_floor, layer_path, project, samples, seed
from playback import animate, intervals, stage_sequence
from review import highlights, transition, socket_poses
from page import highest, needs_split
from halo import gain, composite, mean_emit, validate as halo_settings
from emission import valid_emit, store_emit
from export import LINEAR
from pack_product import match_timeline
from product import current_probe, schedule, verify_pages
from transfer import digest
from boards import nearest_poses


def row(name="move", n=13):
    return dict(name=name, loop=True, durationMs=round(n * 1000/24), frames24=n,
                events=[], travelMeters=0.45 if name == "move" else 0)


class ReplacementFrames(unittest.TestCase):
    def test_preview_uses_actual_odd_length_sampling_and_events(self):
        from page import preview_sources
        original = {"move":dict(fps=24, frameCount=13, durationMs=542, markers=[{"timeMs":123}])}
        dest = {"move":dict(original["move"], fps=12, frameCount=7)}
        sources = {"move":[["full-rate",i] for i in range(13)]}
        self.assertEqual(preview_sources(original, dest, sources, True)["move"], sources["move"][::2])
        with self.assertRaises(ValueError):
            preview_sources(original, dest, sources, False)
        for key, bad in [("markers", []), ("frameCount", 6), ("durationMs", 540)]:
            with self.assertRaises(ValueError):
                preview_sources(original, {"move":dict(dest["move"], **{key:bad})}, sources, True)

    def test_full_rate_must_include_final_odd_sample(self):
        from compare_rates import check_pair
        from types import SimpleNamespace
        def atlas(fps, n):
            return SimpleNamespace(clips={"guard":dict(fps=fps, frameCount=n, durationMs=917,
                                                        markers=[], loop=True, travel=None)})
        check_pair(atlas(12,11), atlas(24,22), "guard", row("guard",22))
        check_pair(atlas(24,22), atlas(24,22), "guard", row("guard",22), same_rate=True)
        with self.assertRaises(ValueError):
            check_pair(atlas(12,11), atlas(24,22), "guard", row("guard",22), same_rate=True)
        for bad in (atlas(24,21), atlas(12,11)):
            with self.assertRaises(ValueError):
                check_pair(atlas(12,11), bad, "guard", row("guard",22))

    def test_spike_needs_both_neighbors_including_loop(self):
        from compare_rates import spikes
        self.assertEqual(spikes([4, 8, 1]), [])
        self.assertEqual(spikes([3, 8.01, 4])[0]["index"], 2)
        self.assertEqual(spikes([9, 1, 3]), [])
        self.assertEqual(spikes([9, 1, 3], 4)[0]["index"], 1)
        self.assertEqual(spikes([1, 1, 1], 3)[0]["index"], 0)

    def test_affects_only_open_even_emotes_and_new_odds(self):
        from inbetweens import route
        frames = [dict(controls=dict(mouth=v), sockets={}, bounds=[], floorMm={})
                  for v in [.62, .62, .619, 1] * 7]
        matrices = np.arange(len(frames))
        for name in ("emote.happy", "emote.cheer"):
            self.assertEqual(route(name, frames, matrices, 0), (".", 0))
            self.assertEqual(route(name, frames, matrices, 2), ("full-rate", 2))
        self.assertEqual(route("move", frames, matrices, 1), ("full-rate", 1))
        self.assertEqual(route("emote.yawn", frames, matrices, 27), ("yawn", 27))
        self.assertEqual(route("emote.yawn", frames, matrices, 6), ("yawn", 6))

    def test_hold_requires_matrix_geometry_and_channel_identity(self):
        from inbetweens import route
        frames = [dict(controls=dict(mouth=1), sockets={}, bounds=[], floorMm={}) for _ in range(3)]
        matrices = np.zeros(3)
        self.assertEqual(route("faint", frames, matrices, 1), (".", 0))
        matrices[0] = .00000001
        self.assertEqual(route("faint", frames, matrices, 1), (".", 2))
        frames[2]["controls"]["blink"] = .3
        self.assertEqual(route("faint", frames, matrices, 1), ("full-rate", 1))
        matrices[0] = 0
        frames[0]["sockets"]["head"] = [1, 2, 3]
        self.assertEqual(route("faint", frames, matrices, 1), ("full-rate", 1))

    def test_split_cache_fails_missing_or_wrong_layers(self):
        with tempfile.TemporaryDirectory() as path:
            base, extra = Path(path), Path(path)/"full-rate"
            route = {0:(base,0), 1:(extra,1), 2:(base,0)}
            for view in FACINGS:
                for src, index in ((base, 0), (extra, 1)):
                    target = layer_path(src/"cache", "move", view, index, 1)
                    target.parent.mkdir(parents=True)
                    target.touch()
            self.assertEqual(passes(base/"cache", "move", range(3), False, route=route), 1)
            with self.assertRaises(ValueError):
                passes(base/"cache", "move", range(3), False)
            target.unlink()
            with self.assertRaises(ValueError):
                passes(base/"cache", "move", range(3), False, route=route)


class Sampling(unittest.TestCase):
    def test_motion_contract(self):
        happy = dict(row("emote.happy", 42), loop=False,
                     events=[dict(name="open", timeMs=250), dict(name="close", timeMs=1500)])
        source = dict(mouthException="emote.happy", rows=[row("idle", 10), happy])
        frames = {r["name"]: [dict(controls=dict(mouth=1)) for _ in range(r["frames24"])] for r in source["rows"]}
        with self.assertRaises(ValueError):
            verify_mouth(source, frames)
        frames["emote.happy"][15]["controls"]["mouth"] = 0
        verify_mouth(source, frames)
        frames["idle"][2]["controls"]["mouth"] = .9
        with self.assertRaises(ValueError):
            verify_mouth(source, frames)

    def test_emote_extension(self):
        from types import SimpleNamespace
        from plan import emote_keys
        rows = [dict(row("emote.yawn", 60), loop=False, events=[
            dict(name="open", timeMs=375), dict(name="peak", timeMs=1125), dict(name="close", timeMs=1875)]),
            dict(row("emote.cheer", 39), loop=False, events=[
                dict(name="open", timeMs=208), dict(name="apex", timeMs=500),
                dict(name="land", timeMs=708), dict(name="close", timeMs=1250)])]
        keys = list(emote_keys(rows))
        self.assertEqual([i for _, _, i in keys], [27, 27, 12, 12])
        frames = {r["name"]: [dict(controls=dict(mouth=1)) for _ in range(r["frames24"])] for r in rows}
        for name, _, i in keys:
            frames[name][i]["controls"]["mouth"] = -1
        source = dict(rows=rows, mouthException=list(frames))
        verify_mouth(source, frames)
        frames["emote.cheer"][-1]["controls"]["mouth"] = 0
        with self.assertRaises(ValueError):
            verify_mouth(source, frames)
        for stage, fps, total in [("A", 12, 100), ("B", 24, 198)]:
            clips = {r["name"]: dict(r, markers=r["events"], fps=fps,
                                    frameCount=len(samples(r, stage))) for r in rows}
            self.assertEqual(sum(c["frameCount"]*2 for c in clips.values()), total)
            ids = highlights(SimpleNamespace(clips=clips))
            self.assertEqual(ids, {"emote.yawn": round(1.125*fps), "emote.cheer": fps//2})

    def test_forecast(self):
        from cost import split_estimate
        data = [dict(seconds=7, trace=6, samples=3)]
        self.assertEqual(split_estimate(data, 10, 2), {"A1": 70, "A2": 130, "B": 38})

    def test_additional_action(self):
        from types import SimpleNamespace
        happy = row("emote.happy", 39)
        happy.update(loop=False, events=[dict(name="open", timeMs=200), dict(name="close", timeMs=800)])
        for stage, fps, count in [("A", 12, 20), ("B", 24, 39)]:
            self.assertEqual(len(samples(happy, stage)), count)
            clip = dict(loop=False, fps=fps, frameCount=count, durationMs=1625, markers=happy["events"])
            clips = {"idle": dict(clip, loop=True, markers=[]),
                     "emote.happy": clip, "other": dict(clip, markers=[])}
            self.assertEqual(highlights(SimpleNamespace(clips=clips)),
                             {"idle": 0, "emote.happy": fps//2, "other": round(fps*0.8125)})
            sequence = stage_sequence(clips)
            self.assertEqual({k for k, _, _ in sequence}, set(clips))
            self.assertEqual(sum(intervals(clip)), 1625)

    def test_schedule(self):
        self.assertEqual(samples(row(), "A"), [0, 2, 4, 6, 8, 10, 12])
        self.assertEqual(samples(row(), "B")[::2], samples(row(), "A"))
        self.assertEqual(samples(row("held", 36), "B"), list(range(0, 36, 2)))
        self.assertEqual(samples(row("idle", 120), "R"), list(range(0, 24, 2)))
        self.assertEqual(samples(row("hurt", 15), "R"), list(range(0, 15, 2)))
        self.assertEqual(samples(row(), "R"), [])
        self.assertEqual(len({seed(i) for i in range(1, 100)}), 99)

    def test_transfer(self):
        rows = [row("idle", 2)]
        entries = {"idle": [dict(frame=i+1, passed=True, floorMm=0.3, maxMatrixDelta=0,
                                 maxPropertyDelta=0, bone="spine") for i in range(3)]}
        independent = {"idle": [dict(floorMm=dict(body=0.3), poseError=0) for _ in range(2)]}
        verify(rows, entries, independent)
        with self.assertRaisesRegex(ValueError, 'Missing independent'):
            verify(rows, entries, {})
        self.assertIn("|idle|3|0|-|0|0.30000|-|", table(entries, independent))
        for key, value in [("maxPropertyDelta", 1e-5), ("maxMatrixDelta", 1.1e-6), ("floorMm", -1.01)]:
            with self.assertRaises(ValueError):
                verify(rows, {"idle": entries["idle"][:2] + [dict(entries["idle"][2], **{key: value})]})
        independent["idle"][1]["floorMm"]["body"] = -1.1
        with self.assertRaises(ValueError):
            verify(rows, entries, independent)
        with self.assertRaises(ValueError):
            verify(rows, {"idle": entries["idle"][:2]})

    def test_projection(self):
        rect = [[[-0.33, -0.04], [0.24, 0.67]], [[-0.3, -0.06], [0.37, 0.78]]]
        for angle in [(0, 5), (20, 5), (40, 15)]:
            basis = axes(*angle)
            self.assertAlmostEqual(np.linalg.det(basis), 1)
            for scale in (2, 4):
                info = canvas(rect, *angle, scale)
                self.assertTrue(all(v % 4 == 0 for v in info["canvas"]))
                origin = info["origin"]
                self.assertEqual(project([0, 0, 0], info, scale), origin)
                self.assertLess(project([0, -0.1, 0], info, scale)[0], origin[0])
                self.assertEqual(project(basis[0], info, scale), [origin[0] + scale*400, origin[1]])
                self.assertGreater(origin[0], 0.33*400*scale)
                self.assertGreater(origin[1], 0.78*400*scale)

    def test_frozen_field(self):
        bounds = np.array([[[-.3, -.04, -.35, -.07], [.24, .67, .26, .64]]])
        angles = dict(side=[20, 5], three_quarter=[45, 15])
        fields = {v: canvas(bounds[:,:,2*i:2*i+2], *angles[v], 4) for i,v in enumerate(FACINGS)}
        template = dict(scale=4, angles=angles, facings=fields)
        self.assertEqual(fixed_field(template, angles, 4, bounds), fields)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            fixed_field(template, angles, 2, bounds)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            fixed_field(template, angles, 4, bounds*1.2)

    def test_preview_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            save(Path(d) / "profile.json", dict(scales=[1,2]))
            for scale in (1, 2):
                folder = Path(d) / f"{scale}x"
                folder.mkdir()
                f = folder / "p.webp"
                f.write_bytes(b"abc")
                save(folder / "atlas.json", dict(pages=[dict(file=f.name, sha256=digest(f))]))
            verify_pages(Path(d))
            f.write_bytes(b"def")
            with self.assertRaisesRegex(ValueError, "page copy"):
                verify_pages(Path(d))

    def test_pass_a_boards(self):
        self.assertEqual(nearest_poses([0, 1, 6, 9], 10), [0, 2, 6, 8])
        self.assertEqual(nearest_poses([1, 2, 4, 11], 12), [0, 2, 4, 10])

    def test_selection(self):
        ids = extremes([[i, (i % 3)*5] for i in range(20)])
        self.assertEqual(len(set(ids)), 4)
        frames = [{"floorMm": {"body": 1-i}} for i in range(20)]
        for i, f in enumerate(frames):
            f["floorMm"]["coat"] = i - 3
        self.assertTrue({0, 19}.issubset(include_floor(frames, ids)))

    def test_socket_beat(self):
        from types import SimpleNamespace
        for fps in (12, 24):
            atlas = SimpleNamespace(clips={"act.light": dict(fps=fps, frameCount=fps)})
            self.assertEqual(socket_poses(atlas)[1], ("act.light", fps//4))

    def test_page_rate_rule(self):
        self.assertTrue(needs_split("B", {"1": "36.00", "2": "35.99"}))
        self.assertFalse(needs_split("B", {"1": "36.00", "2": "36.00"}))
        self.assertFalse(needs_split("A", {"1": "34.00", "2": "35.00"}))

    def test_gains(self):
        for coat, horn, expected in [(1, 0, 0), (0, -.5, 0), (1, .1, .1), (2, .2, .5), (4, 0, 1)]:
            self.assertEqual(gain(dict(fur_glow=coat, horn_glow=horn)), expected)
        with self.assertRaises(ValueError):
            halo_settings(dict(read(Path(__file__).with_name("halo.json")), sigmaMm=[0, 14]))

    def test_page_cannot_decimate(self):
        clip = dict(fps=24, frameCount=22, durationMs=917, loop=False)
        match_timeline({"guard": clip}, {"guard": clip})
        with self.assertRaisesRegex(ValueError, "timing"):
            match_timeline({"guard": clip}, {"guard": dict(clip, fps=12, frameCount=11)})
        with self.assertRaisesRegex(ValueError, "clip set"):
            match_timeline({"guard": clip}, {})

    def test_budget(self):
        sizes = {100: 130, 99: 100, 98: 105, 97: 90}
        self.assertEqual(highest(100, sizes.get), (99, 100))
        with self.assertRaisesRegex(ValueError, "No lossy profile"):
            highest(8, sizes.get)

    def test_loop(self):
        self.assertTrue(transition(3, [1, 1, 25])["checkSeam"])
        self.assertFalse(transition(1, [1, 1, 25])["checkSeam"])
        self.assertEqual(transition(0, [0, 0])["medianStep"], 0)

    def test_duration(self):
        clips = {"idle": dict(durationMs=1000, fps=12, frameCount=12, loop=True),
                 "hurt": dict(durationMs=625, fps=12, frameCount=8, loop=False)}
        self.assertEqual(sum(intervals(clips["hurt"])), 625)
        self.assertEqual(intervals(clips["hurt"])[-1], 42)
        self.assertIn(("hurt", 7, 42), stage_sequence(clips))

    def test_layers(self):
        red = Image.new("RGBA", (1, 1), (255, 0, 0, 255))
        blue = Image.new("RGBA", (1, 1), (0, 0, 255, 255))
        clear = Image.new("RGBA", (1, 1), (0, 255, 0, 0))
        self.assertEqual(average([red, blue]).getpixel((0, 0)), (188, 0, 188, 255))
        self.assertEqual(average([red, clear]).getpixel((0, 0)), (255, 0, 0, 128))
        self.assertEqual(average([clear]).getpixel((0, 0)), (0, 0, 0, 0))

    def test_grain(self):
        gray = Image.new("RGBA", (32, 32), (144, 144, 144, 255))
        other = Image.new("RGBA", gray.size, (146, 146, 146, 255))
        self.assertEqual(stats(gray, [gray, other])["seedMAD"], 2)
        gray.putpixel((16, 16), (174, 144, 144, 255))
        self.assertEqual(stats(gray)["specks"], 1)

    def test_specks(self):
        im = Image.new("RGBA", (100, 100))
        im.paste("orange", (10, 10, 70, 70))
        im.putpixel((70, 70), (255, 255, 255, 1))
        im.putpixel((93, 94), (255, 255, 255, 1))
        self.assertEqual(islands(im)[1], 1)
        im, stats = clean(im, 4)
        self.assertEqual(islands(im)[1], 0)
        self.assertEqual(stats[0]["pixels"], 1)
        im.paste("green", (80, 80, 90, 90))
        with self.assertRaises(ValueError):
            clean(im, 4)


class Disk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.cache = self.out / "cache"
        (self.out / "scene.blend").touch()
        save(self.out / "source.json", dict(rows=[row("idle", 6), row("move", 7)], look="test/scene.blend"))
        self.measure = dict(scale=2, stamp=(self.out / "scene.blend").stat().st_mtime_ns,
                            poses={"idle": [1, 2], "move": [2, 3]},
                            facings={v: dict(canvas=[64, 64], origin=[32, 54], azimuthDeg=0,
                                             elevationDeg=0, faces="left") for v in FACINGS},
                            frames={name: [dict(sockets={s: [0, 0, 0 if s=="ground" else i/800]
                                                    for s in SOCKETS}) for i in range(7)]
                                    for name in ("idle", "move")})
        save(self.out / "measure.json", self.measure)

    def fill(self, pending):
        for name, view, i, layer in pending:
            path = layer_path(self.cache, name, view, i, layer)
            path.parent.mkdir(parents=True, exist_ok=True)
            im = Image.new("RGBA", (64, 64))
            im.paste("orange" if layer == 1 else "blue", (10+i, 10, 40+i, 54))
            im.save(path)

    def fill_split(self, pending):
        self.fill(pending)
        with (self.cache/"times.jsonl").open("a") as log:
            for name, view, i, layer in pending:
                d = dict(clip=name, facing=view, index=i, layer=layer, seed=seed(layer),
                         samples=9 if i%2 else 3*layer)
                print(json.dumps(d), file=log)

    def test_split_sampling(self):
        from plan import layer_samples
        a = prepare(self.out, ["A"], 1, 0, samples=3, split=True)
        self.fill_split(a["pending"])
        with self.assertRaises(ValueError):
            prepare(self.out, ["B"], 1, 0)
        b = prepare(self.out, ["A"], 2, 0)
        self.assertEqual(len(b["pending"]), len(a["pending"]))
        self.assertTrue(all(k[3] == 2 for k in b["pending"]))
        self.fill_split(b["pending"])
        c = prepare(self.out, ["B"], 2, 0)
        self.assertTrue(c["pending"])
        self.assertTrue(all(k[2]%2 and k[3] == 1 for k in c["pending"]))
        self.assertEqual(layer_samples(c, 0, 2), [3, 6])
        self.assertEqual(layer_samples(c, 1, 2), [9])
        self.fill_split(c["pending"])
        self.assertFalse(prepare(self.out, ["B"], 2, 0)["pending"])
        self.assertEqual(passes(self.cache, "move", range(7), False, split=True), 2)
        key = ("move", FACINGS[0], 1, 1)
        with (self.cache/"times.jsonl").open("a") as log:
            print(json.dumps(dict(clip="move", facing=FACINGS[0], index=1, layer=1, samples=6,
                                  seed=seed(1))), file=log)
        self.assertEqual(prepare(self.out, ["B"], 2, 0)["pending"], [key])
        with self.assertRaisesRegex(ValueError, "sample count"):
            export(self.out, "B")
        layer_path(self.cache, "move", FACINGS[0], 1, 1).unlink()
        with self.assertRaises(ValueError):
            passes(self.cache, "move", range(7), False, split=True)

    def test_weighted_glow_export(self):
        from emission import read_horn
        from halo_board import glow_rows
        cfg = read(Path(__file__).with_name("halo.json"))
        info = self.measure["facings"]["side"]
        frames = self.measure["frames"]
        for seq in frames.values():
            for f in seq:
                f["controls"] = dict(fur_glow=2.0, horn_glow=.8)
        save(self.out / "measure.json", self.measure)
        source = read(self.out / "source.json")
        save(self.out / "source.json", dict(source, emit=True, hornMask=True))
        batch = prepare(self.out, ["B"], 2, 0, samples=3, split=True)
        self.fill_split(batch["pending"])
        for name, view, i, layer in batch["pending"]:
            data = np.zeros((64,64,4), np.float16)
            data[12:28,15:37] = (0.02,.8*layer,.6,1)
            store_emit(layer_path(self.cache, name, view, i, layer), data)
        export(self.out, "B")
        a, b = [layer_path(self.cache, "move", "side", 0, i) for i in (1,2)]
        self.assertTrue(valid_emit(b, (64,64), True))
        self.assertEqual(read_horn(a, (64,64))[20,17], 1)
        with Image.open(a) as first, Image.open(b) as second:
            ref = average([first, second, second])
        controls = frames["move"][0]["controls"]
        from sparkle import eye_regions
        eyes = eye_regions(frames["move"][0], info, 2, cfg["sparkleClamp"])
        expected, stats = composite(ref, [a,b,b], controls, 2, cfg, LINEAR, protected=eyes)
        self.assertIsNotNone(stats["hornHue"])
        expected = clean(expected, 2)[0]
        with Image.open(self.out / "frames/move/side/0000.png") as result:
            self.assertEqual(result.tobytes(), expected.tobytes())
        for even, index, weights in [(True, 2, [3,6]), (False, 3, [9])]:
            record = next(glow_rows(self.measure, batch, 2, {"move":[3]}, even))
            self.assertEqual((record["index"], record["weights"]), (index, weights))

    def test_sample_weighted_average(self):
        a = Image.new("RGBA", (16, 16), (26, 69, 240, 85))
        b = Image.new("RGBA", (16, 16), (250, 72, 48, 250))
        self.assertEqual(average([a,b], [3,6]).tobytes(), average([a,b,b]).tobytes())
        paths = [self.out/"1.png", self.out/"2.png"]
        for i, path in enumerate(paths):
            store_emit(path, np.full((16,16,3), 3*i, dtype=np.float16))
        self.assertTrue(np.allclose(mean_emit(paths, a.size, [3,6]), 2.0))

    def test_clamp(self):
        from sparkle import limit, neighborhoods
        cfg = dict(enabled=True, threshold=.025, gradient=.13)
        base = Image.new("RGBA", (144,128))
        base.paste((220,152,90,255), (31,21,104,99))
        for pt in [(62,61), (85,68), (32,30)]:
            base.putpixel(pt, (255,255,255,255))
        eyes = [(62,61,12)]
        regions = neighborhoods(base, LINEAR, cfg["gradient"], eyes)
        clipped = limit(base, LINEAR, cfg, protected=eyes)
        self.assertEqual(clipped.tobytes(), limit(base, LINEAR, cfg, regions).tobytes())
        self.assertEqual(clipped.getpixel((62,61)), base.getpixel((62,61)))
        self.assertEqual(clipped.getpixel((32,30)), base.getpixel((32,30)))
        self.assertLess(clipped.getpixel((85,68))[1], 165)
        self.assertEqual(clipped.getchannel("A").tobytes(), base.getchannel("A").tobytes())
        self.assertEqual(limit(base, LINEAR, dict(cfg, enabled=False)).tobytes(), base.tobytes())

    def test_rest_aura(self):
        settings = halo_settings(read(Path(__file__).with_name("halo.json")))
        self.assertEqual(settings["restAura"], 0)
        config = dict(settings, enabled=True, restAura=.2)
        for color in [(245, 163, 48), (250, 232, 206), (65, 46, 19), (138, 167, 246)]:
            base = Image.new("RGBA", (96, 96))
            base.paste((*color, 255), (24, 24, 70, 70))
            im, report = composite(base, [], dict(fur_glow=1, horn_glow=0), 2, config, LINEAR)
            self.assertEqual(im.getpixel((25, 25)), (*color, 255))
            self.assertEqual(im.getpixel((23, 36))[3] > 0, color[0] == 245)
            self.assertEqual(report["peakEmit"], 0)

    def test_glow_depth(self):
        from depth import apply_depth, depth_mask
        path = self.out / "depth.png"
        base = Image.new("RGBA", (128, 128))
        base.paste((248, 150, 58, 255), (18, 18, 110, 110))
        emit = np.zeros((128,128,4), np.float16)
        emit[18:110,18:110] = [2.5,.63,.08,0]
        emit[80,80] = [2.5,.63,.08,1]
        emit[75,75] = [1.6,1,.37,0]
        emit[50,50] = 0
        store_emit(path, emit)
        eyes = [(40,40,6)]
        self.assertIsNone(depth_mask(base, [], [], 4, 1, eyes))
        mask = depth_mask(base, [path], [3], 4, 2.7, eyes)
        self.assertIs(base, apply_depth(base, mask, 0, LINEAR))
        trial = apply_depth(base, mask, .56, LINEAR)
        self.assertEqual(trial.getchannel("A").tobytes(), base.getchannel("A").tobytes())
        for xy in ((40,40), (80,80), (75,75), (50,50), (0,0)):
            self.assertEqual(trial.getpixel(xy), base.getpixel(xy))
        fixed = apply_depth(base, mask, .56, LINEAR, 16)
        self.assertTrue(np.array_equal(np.asarray(trial)[:, :, [0,2,3]], np.asarray(fixed)[:, :, [0,2,3]]))
        mids = Image.new("RGBA", base.size, (244, 164, 75, 255))
        sample = (np.s_[:,:], np.zeros((128,128)), np.ones((128,128)))
        self.assertEqual(apply_depth(mids, sample, .56, LINEAR, 16).getpixel((6,6)), (244,148,75,255))
        self.assertLess(trial.getpixel((60,60))[0], 180)
        self.assertGreater(trial.getpixel((60,60))[1], trial.getpixel((60,60))[2])

    def test_horn_peak_requires_emission(self):
        from halo import check_horn
        cfg = halo_settings(read(Path(__file__).with_name("halo.json")))
        controls = dict(fur_glow=1, horn_glow=1)
        name = "sig.chromatic-horn-trance"
        for proof in (None, dict(hornHue=None), dict(hornHue=[1,.5,.4], coreChanges=0)):
            with self.assertRaisesRegex(ValueError, "horn"):
                check_horn(name, controls, cfg, proof)
        check_horn(name, controls, cfg, dict(hornHue=[1,.5,.4], coreChanges=50))

    def test_horn_core_and_spill(self):
        cfg = halo_settings(read(Path(__file__).with_name("halo.json")))
        path = self.out / "horn.png"
        base = Image.new("RGBA", (160, 160))
        base.paste((128, 120, 110, 255), (40, 80, 120, 119))
        base.paste((45, 160, 255, 255), (67, 50, 93, 80))
        emit = np.zeros((160,160,4), np.float16)
        emit[50:80,67:93] = [.1,1,2,1]
        store_emit(path, emit)

        def render(level, eyes=()):
            return composite(base, [path], dict(fur_glow=1, horn_glow=level),
                             4, cfg, LINEAR, protected=eyes)[0]

        lit = render(1)
        weak = render(.5)
        self.assertGreater(lit.getpixel((80,65))[1], weak.getpixel((80,65))[1])
        self.assertLess(lit.getpixel((80,65))[2], 255)
        self.assertGreater(lit.getpixel((80,81))[2], base.getpixel((80,81))[2])
        protected = render(1, [(80,83,3)])
        self.assertEqual(protected.getpixel((80,81)), base.getpixel((80,81)))
        self.assertEqual(protected.getpixel((70,81)), lit.getpixel((70,81)))
        edge = lit.getpixel((80,48))
        self.assertGreater(edge[2], edge[0])
        self.assertAlmostEqual(edge[3], 2*weak.getpixel((80,48))[3], delta=1)
        self.assertEqual(render(0).tobytes(), base.tobytes())

    def test_inner_bloom(self):
        cfg = read(Path(__file__).with_name("halo.json"))
        path = self.out / "fur.png"
        base = Image.new("RGBA", (160, 160))
        base.paste((240, 170, 40, 255), (40, 40, 120, 120))
        base.paste((45, 25, 12, 255), (63, 72, 67, 76))
        emit = np.zeros((160,160,4), np.float16)
        emit[40:120,40:120,:3] = [3,1,.1]
        store_emit(path, emit)

        def render(level, strength, horn=0):
            settings = dict(cfg, innerBloom=dict(cfg["innerBloom"], strength=strength))
            return composite(base, [path], dict(fur_glow=level, horn_glow=horn), 4,
                             halo_settings(settings), LINEAR, protected=[(80,80,6)])[0]

        with self.assertRaises(ValueError):
            render(2.7, -1)
        self.assertEqual(render(1,.5).tobytes(), base.tobytes())
        self.assertEqual(render(1,.5,1).tobytes(), render(1,0,1).tobytes())
        off, on = render(2.7,0), render(2.7,.35)
        self.assertEqual(off.getchannel("A").tobytes(), on.getchannel("A").tobytes())
        self.assertEqual(off.getpixel((64,73)), on.getpixel((64,73)))
        self.assertEqual(off.getpixel((80,80)), on.getpixel((80,80)))
        self.assertNotEqual(off.getpixel((96,90)), on.getpixel((96,90)))

    def test_halo(self):
        cfg = halo_settings(read(Path(__file__).with_name("halo.json")))
        self.assertTrue(cfg["enabled"])
        cfg["hornBloom"]["enabled"] = False
        base = Image.new("RGBA", (64, 64))
        base.paste((100, 50, 25, 255), (2, 12, 39, 35))
        emit = np.zeros((64,64,3), dtype=np.float16)
        emit[12:35,2:39] = [1,.5,0]
        paths = [self.out/"1.png", self.out/"2.png"]
        store_emit(paths[0], emit)
        store_emit(paths[1], emit/2)
        self.assertTrue(np.allclose(mean_emit(paths, base.size), emit*.75))
        at_rest = dict(fur_glow=1, horn_glow=0)
        hot = dict(fur_glow=3, horn_glow=1)
        for enabled, controls in [(False,hot), (True,at_rest)]:
            im, report = composite(base, [], controls, 2, dict(cfg, enabled=enabled), LINEAR)
            self.assertEqual(im.tobytes(), base.tobytes())
            self.assertIsNone(report)
        im, report = composite(base, paths, hot, 2, dict(cfg, enabled=True), LINEAR)
        self.assertIn("left", report["faded"])
        self.assertEqual(im.getpixel((0,20)), (0,0,0,0))
        self.assertGreater(im.getpixel((40,20))[3], 0)
        self.assertEqual(im.getpixel((40,20))[0], 255)
        self.assertGreater(im.getpixel((10,20))[0], 100)
        self.assertEqual(im.getpixel((10,20))[3], 255)
        self.assertEqual(im.getpixel((10,20))[2], 25)
        self.assertTrue(valid_emit(paths[1], im.size))
        paths[1].with_suffix(".emit.npz").write_bytes(b"broken")
        self.assertFalse(valid_emit(paths[1], im.size))

    def test_glow_cache(self):
        from plan import GLOW_POSES
        source = read(self.out / "source.json")
        source.update(emit=True, rows=[row(k, 48) for k in GLOW_POSES])
        save(self.out / "source.json", source)
        tasks = prepare(self.out, ["glow"], 3, 0, samples=3)["pending"]
        self.assertEqual(len(tasks), 60)
        self.assertEqual([t[3] for t in tasks[:6]], [1,2,3,1,2,3])
        self.fill(tasks)
        self.assertEqual(prepare(self.out, ["glow"], 3, 0)["cached"], 0)
        for task in tasks:
            store_emit(layer_path(self.cache, *task), np.zeros((64,64,3),np.float16))
        self.assertEqual(prepare(self.out, ["glow"], 3, 0)["cached"], 60)
        self.assertEqual(prepare(self.out, ["A"], 1, 0)["cached"], 4)
        self.assertEqual(prepare(self.out, ["B"], 3, 0)["cached"], 60)
        layer_path(self.cache, *tasks[3]).with_suffix(".emit.npz").unlink()
        self.assertEqual(prepare(self.out, ["glow"], 3, 0)["pending"], [tasks[3]])

    def test_grain_board_and_layer_metadata(self):
        layers = {"idle": 2}
        self.assertFalse(current_probe(self.out/"glow-depth-1.json", layers, 7))
        self.assertTrue(current_probe(self.out/"grain-clamp-7.jpg", layers, 7))
        self.assertTrue(current_probe(self.out/"clamp-test-7.json", layers, 7))
        self.assertFalse(current_probe(self.out/"clamp-test-7.json", layers, 8))
        probe = self.out/"grain-idle-1-1.json"
        save(probe, dict(clip="idle", layers=1))
        self.assertFalse(current_probe(probe, layers, 7))
        self.assertTrue(current_probe(probe, {"idle": 1}, 6))

    def test_promote_emotes(self):
        self.promote(False)

    def test_hold_yawn(self):
        self.promote(True)

    def promote(self, hold):
        from adopt import adopt, lineage
        from job import signatures
        from plan import emote_keys, jobs
        base = self.out
        extra = base/"emotes"
        extra.mkdir()
        other = extra/"cache"
        other.mkdir()
        self.cache.mkdir(exist_ok=True)
        (extra/"scene.blend").write_bytes(b"scene+emotes")
        a = dict(self.measure, angles={})
        save(base/"measure.json", a)
        old = dict(read(base/"source.json"), lookSha256=None, floorClampHeight=.3, bridgeSha256=None,
                   bones=["head"], emit=True, hornMask=True, sceneSha256=digest(base/"scene.blend"))
        yawn, cheer = row("emote.yawn", 60), row("emote.cheer", 39)
        yawn.update(events=[dict(name="peak", timeMs=1125)])
        cheer.update(events=[dict(name="apex", timeMs=500)])
        added = [yawn["name"], cheer["name"]]
        old.update(clips="v4", mouthException=None)
        save(base/"source.json", old)
        settings = signatures(base, 0, 9)
        parent = dict(scene=old["sceneSha256"], source=settings["source"], measure=settings["measure"],
                      clips="v4", added=added)
        new = dict(old, parent=parent, clips="v5", rows=[*old["rows"], yawn, cheer],
                   sceneSha256=digest(extra/"scene.blend"))
        save(extra/"source.json", new)
        b = dict(a, frames=dict(a["frames"], **{k: [] for k in added}), stamp=(extra/"scene.blend").stat().st_mtime_ns)
        save(extra/"measure.json", b)
        with self.assertRaisesRegex(ValueError, "Field"):
            lineage(old, new, a, dict(b, scale=4), settings)
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            lineage(old, new, a, b, dict(settings, source="different"))
        for folder in (base, extra):
            save(folder/"cache/settings.json", signatures(folder, 0, 9))
            save(folder/"job.json", dict(state="complete"))
            for key in ("consumer.json", "motion.npz", "transfer.md", "halo.json", "queue.json"):
                (folder/key).write_text("{}")
        before = {}
        for folder, keys in [(self.cache, jobs(old["rows"], "A", {})), (other, emote_keys(new["rows"]))]:
            with (folder/"times.jsonl").open("w") as log:
                for name, view, i in keys:
                    target = layer_path(folder, name, view, i, 1)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    Image.new("RGBA", (64,64), "red").save(target)
                    store_emit(target, np.zeros((64,64,4), np.float16))
                    before[target.relative_to(folder)] = digest(target)
                    print(json.dumps(dict(clip=name, facing=view, index=i, layer=1, samples=9, seed=654)), file=log)
        from unittest.mock import patch
        import adopt as module
        original = module.inspect
        def fail(folder):
            if folder == base and read(folder/"source.json") == new:
                raise ValueError("Injected promotion failure")
            return original(folder)
        with patch.object(module, "inspect", fail), self.assertRaisesRegex(ValueError, "Injected"):
            adopt(base, hold)
        self.assertEqual(read(base/"source.json"), old)
        self.assertFalse((base/"parent-v4").exists())
        adopt(base, hold)
        self.assertEqual(read(self.cache/"settings.json"), signatures(base, 0, 9))
        for path,h in before.items():
            folder = other if hold and path.parts[0] == yawn["name"] else self.cache
            self.assertEqual(digest(folder/path), h)
        if hold:
            self.assertEqual(read(base/"alternate.json"), {yawn["name"]: None})
            batch = prepare(base, ["A"], 1, 0, ["emote.cheer"])
            self.assertEqual((batch["cached"], batch["total"]), (2, 40))
            return
        self.assertEqual(read(base/"source.json")["rows"], new["rows"])
        batch = prepare(base, ["A"], 1, 0, added)
        self.assertEqual((batch["cached"], batch["total"]), (2, 100))

    def test_rest_depth(self):
        from rest import apply_rest, shade_map
        path = self.out/"test.png"
        a = np.zeros((80,200,4), dtype=np.uint8)
        a[:,:80] = (214,155,82,255)
        a[:,80:160] = (200,192,180,255)
        a[:,160:] = (250,242,232,255)
        a[10,12,3] = 160
        a[40,130:133,:3] = (42,17,20)
        em = np.zeros(a.shape,dtype=np.float16)
        em[:,:80,0] = .2
        em[60:64,30:34,3] = 1
        store_emit(path, em)
        image = Image.fromarray(a)
        def apply(level):
            return np.array(apply_rest(image, shade_map(image,path,4,level,[(30,25,5)]), 1, 1))
        new = apply(1)
        np.testing.assert_array_equal(new, apply(1))
        np.testing.assert_array_equal(new[:,:,3], a[:,:,3])
        for y,x in [(25,30),(61,31),(10,12),(40,131),(40,195)]:
            np.testing.assert_array_equal(new[y,x], a[y,x])
        self.assertLess(new[40,40,1], apply(1.8)[40,40,1])
        self.assertGreater(new[40,120,0], a[40,120,0])
        np.testing.assert_array_equal(a, apply(2.697))
        cfg = read(Path(__file__).with_name("run-c.json"))
        halo_settings(cfg)
        for bad in (dict(denoise="stable"),dict(restDepth={"gold":-1,"ivory":1})):
            with self.assertRaises(ValueError):
                halo_settings(dict(cfg,**bad))

    def test_reserved_yawn(self):
        from sources import roots
        from plan import jobs
        yawn = dict(row("emote.yawn",60), events=[dict(name="peak", timeMs=1125)])
        self.assertEqual(list(jobs([yawn],"yawn",{})),[("emote.yawn",v,27) for v in FACINGS])
        for dest in (None,"yawn","../escape"):
            save(self.out/"alternate.json", {"emote.yawn":dest})
            if dest == "../escape":
                with self.assertRaises(ValueError):
                    roots(self.out,[yawn])
                continue
            self.assertEqual(roots(self.out,[yawn]), {"emote.yawn":self.out/dest} if dest else {})

    def test_stable(self):
        from denoise import stable, denoise
        from stable_cache import cached, populate, verify
        from export import finish
        import os
        cfg = read(Path(__file__).parents[1]/"runner.json")
        blender = Path(os.environ.get(cfg["blenderEnv"]) or cfg["blenderDefault"])
        if sys.platform != "win32" or not (blender.parent/"blender.shared/OpenImageDenoise.dll").exists():
            self.skipTest("OIDN integration needs the studio Blender CPU DLLs")
        target = layer_path(self.cache, "idle","side",0,1)
        target.parent.mkdir(parents=True)
        data = np.zeros((64,64,4),dtype=np.uint8)
        data[5:-5,5:-5,:3] = np.random.default_rng(7).integers(158,230,(54,54,3))
        data[5:-5,5:-5,3] = 255
        data[5,5:-5,3] = 128
        data[17:25,22:30,:3] = 12
        raw = Image.fromarray(data)
        raw.save(target)
        store_emit(target,np.zeros(data.shape,dtype=np.float16))
        first = stable(raw,denoise(raw))
        self.assertEqual(first.tobytes(),stable(raw,denoise(raw)).tobytes())
        self.assertNotEqual(first.tobytes(),raw.tobytes())
        np.testing.assert_array_equal(np.array(first)[:,:,3], data[:,:,3])
        np.testing.assert_array_equal(np.array(first)[5], data[5])
        np.testing.assert_array_equal(np.array(first)[20,25], data[20,25])
        (self.out/"stop-denoise").touch()
        with self.assertRaises(ValueError):
            populate(self.out, True)
        populate(self.out, False)
        verify(self.out)
        cfg = read(Path(__file__).with_name("run-c.json"))
        self.measure["frames"]["idle"][0]["controls"] = dict(fur_glow=1, horn_glow=0)
        def output():
            return finish(raw.copy(),self.measure,"idle","side",0,self.cache,[9],cfg)[0]
        self.assertEqual(output().tobytes(), output().tobytes())
        save(self.out/"denoise-library.json", {})
        with self.assertRaises(ValueError):
            verify(self.out)
        raw.putpixel((15,15),(0,0,0,255))
        raw.save(target)
        with self.assertRaises(ValueError):
            cached(self.out,target)

    def test_coat_light(self):
        from spill import distance, maps, paint
        coords = np.zeros((4, 5), bool)
        coords[0, 0] = True
        self.assertEqual(distance(coords, 6)[3, 4], 5)
        self.assertEqual(distance(coords, 3)[3, 4], 3)
        cfg = read(Path(__file__).with_name("halo.json"))
        for value in (dict(spill=-.1, rim=0), dict(spill=1, rim=1.1), dict(spill=1)):
            with self.assertRaises(ValueError):
                halo_settings(dict(cfg, coatLight=value))
        frame = Image.new("RGBA", (64, 64), (238, 231, 205, 255))
        frame.paste((200, 134, 60, 255), (2, 0, 20, 64))
        coverage = Image.new("L", frame.size, 255)
        coverage.paste(0, (0, 0, 2, 64))
        data = np.zeros((64, 64, 4), np.float16)
        data[:, 2:20, :3] = (3, 1, .12)
        data[:, 20:, :3] = (1.6, 1, .37)
        data[16, 23, 3] = 1
        data[20, 23, :3] = 0
        path = self.out / "a.png"
        store_emit(path, data)
        def render(level):
            masks = maps(frame, coverage, [path], [9], 1, level, [(23, 10, 3)])
            return paint(frame, masks, 1, .5)
        self.assertEqual(render(1).tobytes(), frame.tobytes())
        lit = render(2.7)
        self.assertEqual(lit.getchannel("A").tobytes(), frame.getchannel("A").tobytes())
        for xy in [(23, 10), (23, 16), (23, 20), (57, 23), (10, 5)]:
            self.assertEqual(lit.getpixel(xy), frame.getpixel(xy))
        self.assertEqual(lit.getpixel((23, 30)), (251, 225, 179, 255))
        self.assertGreater(lit.getpixel((2, 30))[0], 200)
        self.assertLess(lit.getpixel((2, 30))[0], 255)

    def test_single_layer_release(self):
        save(self.out / "source.json", dict(rows=[row("move", 4)], look="test", emit=True))
        self.cache.mkdir(exist_ok=True)
        save(self.cache / "settings.json", dict(samples=9))
        self.fill([("move", v, i, 1) for v in FACINGS for i in (0, 2)])
        self.assertEqual(schedule(self.out, 1), ("A", {"move": 1}))
        prev = self.out / "products" / "1"
        prev.mkdir(parents=True)
        save(prev/"product.json", dict(number=1, files={
            f: digest(self.out / f) for f in ["source.json", "measure.json"]}))
        with self.assertRaises(ValueError):
            schedule(self.out, 2)
        self.fill([("move", v, i, 1) for v in FACINGS for i in (1, 3)])
        self.assertEqual(schedule(self.out, 2), ("B", {"move": 1}))

    def test_preflight_field(self):
        from plan import preflight
        from preflight import check
        frames = self.measure["frames"]
        for name in ("faint", "displaced", "emote.happy", "held"):
            frames[name] = [dict(bounds=[[0]*4, [12*i/800, 0, 0, 0]]) for i in range(4)]
        keys = list(preflight(self.measure))
        self.assertEqual(len(keys), 14)
        self.assertEqual(keys[6:8], [("faint", "side", 2), ("faint", "three_quarter", 0)])
        self.fill([(*k, 1) for k in keys[6:]])
        keys = keys[6:]
        self.assertEqual(min(check(self.out, self.measure, keys).values()), 10)
        im = Image.new("RGBA", (64, 64), "red")
        im.save(layer_path(self.cache, *keys[-1], 1))
        with self.assertRaisesRegex(ValueError, "BLOCKED field"):
            check(self.out, self.measure, keys)

    def test_export_only_product(self):
        from product import release_step
        with self.assertRaisesRegex(ValueError, "No product"):
            schedule(self.out, 1, True)
        save(self.out / "source.json", dict(rows=[row("idle", 2)], look="test", emit=True))
        self.cache.mkdir(exist_ok=True)
        save(self.cache / "settings.json", dict(splitSamples=True))
        self.fill([("idle",v,0,n) for v in FACINGS for n in (1,2)])
        files = {f: digest(self.out / f) for f in ["source.json", "measure.json"]}
        for n in (2,3):
            prev = self.out / "products" / str(n)
            prev.mkdir(parents=True)
            save(prev/"product.json", dict(number=n, renderStep=2, files=files))
        self.assertEqual(schedule(self.out, 3, True), ("A", {"idle":2}))
        self.assertEqual(release_step(self.out, 4), 3)
        self.assertEqual(schedule(self.out, 4), ("B", {"idle":2}))

    def test_product_sequence(self):
        rows = [row("action" + str(n), 1) for n in range(13)]
        save(self.out / "source.json", dict(rows=rows + rows[:1]))
        tasks = [(r["name"], v, 0, 1) for r in rows for v in FACINGS]
        self.fill(tasks)
        with self.assertRaisesRegex(ValueError, "unique"):
            schedule(self.out, 1)
        save(self.out / "source.json", dict(rows=rows))
        self.assertEqual(len(schedule(self.out, 1)[1]), 13)
        self.assertEqual(schedule(self.out, 1)[0], "A")
        with self.assertRaisesRegex(ValueError, "preceding"):
            schedule(self.out, 2)
        for i in (1, 2):
            prev = self.out / "products" / str(i)
            prev.mkdir(parents=True)
            save(prev / "product.json", dict(number=i, files={
                f: digest(self.out / f) for f in ["source.json", "measure.json"]}))
        self.assertEqual(schedule(self.out, 2)[0], "B")
        with self.assertRaisesRegex(ValueError, "complete layers"):
            schedule(self.out, 3)
        extra = [(k, v, 0, 2) for k, v, _, _ in tasks]
        self.fill(extra[:2])
        with self.assertRaisesRegex(ValueError, "complete layers"):
            schedule(self.out, 3)
        self.fill(extra[2:])
        self.assertEqual(set(schedule(self.out, 3)[1].values()), {2})

    def test_render_device_is_declared_once(self):
        from job import declare_device, render_device, same_device, signatures
        self.assertEqual(render_device(self.out), "CPU")
        self.assertNotIn("device", signatures(self.out, 0, 9))
        declare_device(self.out, None)
        declare_device(self.out, "CPU")
        self.assertFalse((self.out / "render-device.json").exists())
        declare_device(self.out, "OPTIX")
        self.assertEqual(render_device(self.out), "OPTIX")
        declare_device(self.out, "CPU")
        self.assertFalse((self.out / "render-device.json").exists())
        declare_device(self.out, "OPTIX")
        batch = prepare(self.out, ["motion"], 1, 0, samples=9)
        self.assertEqual(batch["device"], "OPTIX")
        self.assertEqual(read(self.out / "queue.json")["device"], "OPTIX")
        self.assertEqual(read(self.cache / "settings.json")["device"], "OPTIX")
        declare_device(self.out, "OPTIX")
        declare_device(self.out, None)
        with self.assertRaisesRegex(ValueError, "One device per product"):
            declare_device(self.out, "CPU")
        # Editing the declaration by hand does not let a CPU job into a GPU cache.
        (self.out / "render-device.json").unlink()
        with self.assertRaisesRegex(ValueError, "Cache belongs"):
            prepare(self.out, ["motion"], 1, 0)
        save(self.out / "render-device.json", dict(device="CUDA"))
        with self.assertRaisesRegex(ValueError, "Unknown render device"):
            render_device(self.out)
        other = self.out / "repair"
        other.mkdir()
        save(self.out / "render-device.json", dict(device="OPTIX"))
        with self.assertRaisesRegex(ValueError, "One device per product"):
            same_device(self.out, other)
        save(other / "render-device.json", dict(device="OPTIX"))
        same_device(self.out, other)

    def test_cpu_cache_refuses_the_gpu(self):
        from job import declare_device
        batch = prepare(self.out, ["motion"], 1, 0, samples=9)
        self.assertNotIn("device", batch)
        self.assertNotIn("device", read(self.cache / "settings.json"))
        with self.assertRaisesRegex(ValueError, "One device per product"):
            declare_device(self.out, "OPTIX")
        self.assertFalse((self.out / "render-device.json").exists())

    def test_cache_identity(self):
        source = read(self.out / "source.json")
        source.update(lookSha256="test-look", motionSha256="test-clip")
        save(self.out / "source.json", source)
        prepare(self.out, ["A"], 1, 0, samples=3)
        settings = read(self.cache / "settings.json")
        self.assertEqual(settings["inputs"]["run"], self.out.name)
        self.assertEqual(settings["inputs"]["lookSha256"], "test-look")
        self.assertEqual(settings["inputs"]["motionSha256"], "test-clip")
        self.assertEqual(settings["inputs"]["masterScale"], 2)

    def test_layer_setting(self):
        batch = prepare(self.out, ["motion"], 1, 0, samples=9)
        self.assertEqual(batch["samples"], 9)
        self.assertEqual(prepare(self.out, ["B"], 2, 0)["samples"], 9)
        with self.assertRaises(ValueError):
            prepare(self.out, ["B"], 2, 0, samples=8)

    def test_resume(self):
        first = prepare(self.out, ["motion", "A"], 1, 4)
        self.fill(first["pending"])
        next_batch = prepare(self.out, ["B"], 1, 4)
        self.assertEqual({t[2] for t in next_batch["pending"]}, {1, 5})
        self.fill(next_batch["pending"])
        key = next_batch["pending"][0]
        file = layer_path(self.cache, *key)
        file.write_bytes(file.read_bytes()[:-30])
        self.assertFalse(valid(file, (64, 64)))
        self.assertEqual(prepare(self.out, ["B"], 1, 4)["pending"], [key])
        with self.assertRaises(ValueError):
            prepare(self.out, ["B"], 1, 6)

    def test_file_integrity(self):
        batch = prepare(self.out, ["motion"], 1, 0)
        self.fill(batch["pending"])
        path = layer_path(self.cache, *batch["pending"][0])
        path.write_bytes(path.read_bytes()[:-4])
        self.assertFalse(valid(path, (64, 64)))
        save(self.out / "source.json", dict(rows=[]))
        with self.assertRaisesRegex(ValueError, "Cache belongs"):
            prepare(self.out, ["motion"], 1, 0)
        (self.cache / "settings.json").unlink()
        with self.assertRaisesRegex(ValueError, "without settings"):
            prepare(self.out, ["motion"], 1, 0)

    def test_log(self):
        path, image = self.out / "times.jsonl", self.out / "test.png"
        path.write_bytes(b'{"seconds": 3}\r\n{"secon')
        self.assertEqual(list(records(path)), [dict(seconds=3)])
        recover(path)
        with self.assertRaises(FileNotFoundError):
            publish(self.out, dict(seconds=4), image)
        self.assertFalse(image.exists())
        Image.new("RGBA", (16, 16), "gold").save(image.with_suffix(".part.png"))
        publish(self.out, dict(seconds=5), image)
        self.assertTrue(valid(image, [16, 16]))
        self.assertEqual([d["seconds"] for d in records(path)], [3, 4, 5])

    def test_allocation(self):
        self.assertEqual(allocation(self.out, None), 12)
        save(self.out / "control.json", dict(threads=24, stop=True))
        self.assertEqual(allocation(self.out, None), 24)
        self.assertEqual(allocation(self.out, 8), 8)
        with self.assertRaises(ValueError):
            allocation(self.out, 32)

    def test_control(self):
        path = self.out / "control.json"
        save(path, dict(threads=0, stop=True))
        self.assertEqual(control_state(path), 0)
        save(path, dict(threads=25, stop=False))
        with self.assertRaises(ValueError):
            control_state(path)
        save(path, dict(threads=12, pause=True))
        self.assertIsNone(control_state(path))
        save(path, dict(threads=24))
        self.assertEqual(control_state(path), 24)

    def test_export(self):
        self.fill(prepare(self.out, ["A"], 1, 4)["pending"])
        extra = prepare(self.out, ["A"], 2, 4)["pending"]
        self.fill(extra[:1])
        with self.assertRaisesRegex(ValueError, "unequal"):
            export(self.out, "A")
        export(self.out, "A", common=True)
        data = read(self.out / "frames/frames.json")
        self.assertEqual(data["clips"]["move"]["travel"]["distanceM"], 0.45)
        self.assertEqual(data["clips"]["move"]["sockets"]["side"]["head"][2], [32, 50])
        self.assertEqual(read(self.out / "export.json")["passes"]["idle"], 1)
        self.fill(extra)
        export(self.out, "A")
        self.assertEqual(read(self.out / "export.json")["passes"]["idle"], 2)
        self.fill(prepare(self.out, ["B"], 2, 4)["pending"])
        export(self.out, "B")
        self.assertEqual(read(self.out / "frames/frames.json")["clips"]["move"]["fps"], 24)

    def test_webp(self):
        path = self.out / "test.webp"
        animate(path, (Image.new("RGB", (24, 24), c) for c in ("red", "blue", "red")), [83, 84, 83])
        with Image.open(path) as im:
            self.assertEqual(im.n_frames, 3)
            im.seek(1)
            self.assertEqual(im.convert("RGB").getpixel((1, 1)), (0, 0, 255))


if __name__ == "__main__":
    unittest.main()
