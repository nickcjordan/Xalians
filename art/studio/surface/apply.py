"""Apply the full Hypnopet look to a fresh rig. Invoke via surface/run.py."""

import argparse
import gc
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from recon.nose_material import nose_weights

from surface import V4_BODY_SHAG, V4_RUFF_BOOST, binding, coat, light, materials, strands
from surface.binding import array, attr
from surface.tufts import K2_TRIM, PRESETS, gather

VIEWS = {
    "side": (70, 5),
    "yaw10": (80, 5),
    "yaw20": (70, 5),
    "three_quarter": (45, 15),
    "front": (0, 0),
    "quarter": (41, 3),
    "profile": (90, 0),
    "back": (180, 0),
}
NAMES = (
    "ear",
    "upperarm forearm hand paw",
    "thigh shin ankle foot toes",
    "head skull jaw occiput tongue",
    "tail",
)


def families(body):
    groups = [
        next(
            (
                j
                for j, names in enumerate(NAMES)
                if g.name.startswith(tuple(names.split()))
            ),
            -1,
        )
        for g in body.vertex_groups
    ]
    fam = np.zeros((len(body.data.vertices), 5), "f")
    for i, v in enumerate(body.data.vertices):
        for g in v.groups:
            j = groups[g.group]
            if j >= 0:
                fam[i, j] += g.weight
    return fam


def camera(scene, name, az, el, scale=0.8, center=(0, -0.015, 0.32)):
    a, e = math.radians(az), math.radians(el)
    direction = Vector(
        (math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
    )
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    cam.location = Vector(center) + direction * 2.5
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    return cam


def setup(sc, samples):
    s = 0.7
    settings = {
        k: v * s ** (2 if k.endswith("_power_w") else 1)
        for k, v in light.STUDIO.items()
        if k.endswith(("_size_m", "_dist_m", "_power_w"))
    }
    settings.update(
        key_size_m=5.4 * s, fill_size_m=5.4 * s, fill_ratio=0.52, fill_temp_k=5100.0
    )
    light.apply(sc, (0, -0.015, 0.32), overrides=settings)
    sc.render.engine = "CYCLES"
    sc.render.film_transparent = True
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = sc.render.resolution_y = 1280
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 12
    sc.view_layers[0].use_pass_emit = True
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles_curves.shape = "RIBBONS"
    sc.cycles_curves.subdivisions = 0
    sc.render.hair_type = "STRIP"
    sc.render.hair_subdiv = 0
    sc.cycles.sample_clamp_indirect = 3.0
    sc.cycles.use_light_tree = True
    sc.cycles.sample_clamp_direct = 7.5
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.render.use_persistent_data = True
    for view, params in VIEWS.items():
        camera(sc, view, *params)
    sc.camera = sc.objects["side"]


def build(sc, out, seed, quality, ruff_boost=V4_RUFF_BOOST, body_shag=V4_BODY_SHAG,
          tufts=(), *, double_coat=False, pile_poses=None):
    if double_coat and tufts:
        raise ValueError("The double coat includes its own trim and body groom")
    body = sc.objects["body"]
    rig = sc.objects["rig"]
    mesh = body.data
    if len(mesh.vertices) != 1455040 or len(mesh.polygons) != 1455038:
        raise ValueError("Expected sculpt-654 topology")
    for k, desc in [
        ("fur_glow", "Inner light through the coat"),
        ("horn_glow", "Intensity of the lit horn"),
        ("horn_phase", "Cyclic spiral hue"),
    ]:
        if k not in rig:
            rig[k] = 1.0 if k == "fur_glow" else 0.0
        rig.id_properties_ui(k).update(
            min=0.0,
            max=1.0 if k == "horn_phase" else 3.0,
            soft_max=1.0 if k == "horn_phase" else 3.0,
            description=desc,
            default=1.0 if k == "fur_glow" else 0.0,
        )
    for ob in sc.objects:
        if ob.get("gaze") is not None:
            materials.eye(ob)
        if ob.get("lidRig"):
            materials.lid(ob, rig, double_coat=double_coat)
    v = array(mesh.vertices, "co") * 1000
    n = array(mesh.vertices, "normal")
    part = array(mesh.attributes["part_id"].data, "value", 1, np.int32)
    oral = array(mesh.attributes["_oral_mask"].data, "value", 1)
    source = {
        "file": str(HERE.parent / "blockout/hypnopet/warps/fit2-nose-236.npz"),
        "sha256": "534da5ce5a0ef7e0026b8323e443af3115ec177e8d83d1b1ad0c54ba5506d40d",
    }
    nose = nose_weights(v * 0.001, {"params": source}, 0.00065).astype("f")
    print("Reading skin weights", flush=True)
    fields, zid, color, flow, eye = coat.regions(v, n, families(body), part, oral, nose)
    for name, values in fields.items():
        attr(mesh, "look_" + name, values)
    attr(mesh, "root_color", np.c_[color, np.ones(len(v), "f")], "FLOAT_COLOR")
    attr(mesh, "coat_zone", zid, "INT")
    attr(
        mesh,
        "spiral",
        v[:, 2] / 39
        + np.arctan2(v[:, 1] + 168 + 0.26 * (v[:, 2] - 520), v[:, 0]) / (2 * np.pi),
    )
    if double_coat:
        # Blend into the close mask just beyond the bare periorbital ring.
        attr(mesh, "orbital_mask", coat.smooth(eye, 45, 40))
    skin = materials.skin(rig, double_coat=double_coat)
    for i in range(len(mesh.materials)):
        mesh.materials[i] = skin
    pale = np.maximum.reduce(
        [
            fields[k]
            for k in (
                "mask",
                "inner_ear",
                "bib",
                "belly",
                "sock",
                "sole",
                "rump_patch",
                "tail_tip",
            )
        ]
    )
    pale = np.maximum(
        pale, coat.smooth(color[:, 2] / np.maximum(0.005, color[:, 0]), 0.49, 0.68)
    )
    del fields
    mesh.calc_loop_triangles()
    rng = np.random.default_rng(seed)
    tri = array(mesh.loop_triangles, "vertices", 3, np.int32)
    ids, w, zones, area = strands.sample(v, tri, zid, eye, rng, quality)
    del tri
    print(len(ids), "strands", flush=True)
    points, tint, radii = strands.strands(
        v, n, ids, w, zones, color, flow, rng, quality
    )
    from surface.contact import clearance
    from surface.fringe import tuft_pass

    groups = tuft_pass(points, zones, tint, ruff_boost=ruff_boost, radii=radii)
    (out / "guides.json").write_text(json.dumps(groups, indent=2))
    # Three control points describe the shallow arc of the short nap. Test the
    # actual reduced curves for contact before thinning the roots.
    short = strands.point_counts(points) == 3
    points[short, 1::2] = (points[short, 0:4:2] + points[short, 2:5:2]) * 0.5
    keep = clearance(sc, v, ids, w, zones, points)
    removed = int((~keep).sum())
    ids, w, zones, points, tint, radii = (
        a[keep] for a in (ids, w, zones, points, tint, radii)
    )
    rates = np.array([strands.RETAIN.get(k, 0.5) for k in coat.GROOM], dtype="f")[zones]
    chosen = np.random.default_rng(seed).random(len(rates)) < rates
    ids, w, zones, points, tint, radii = (
        a[chosen] for a in (ids, w, zones, points, tint, radii)
    )
    radii /= np.sqrt(rates[chosen, None])
    pom = zones >= coat.ZONES.index("tail_root")
    radii[pom] *= np.array([1.1, 1.4, 1.84, 2.4, 2.8], "f")
    from surface.guards import coat as guard_coat, fluff_pom
    from surface.smile import groom

    band = groom(sc, v, ids, w, zones, points, zid)
    if body_shag:
        fluff_pom(points, radii, pom, body_shag)
    original_count = len(ids)
    layer, guard_cream, guard_stats = guard_coat(
        v, n, ids, w, zones, color, flow, pale, seed, quality, body_shag=body_shag
    )
    print("Guard locks", guard_stats, flush=True)
    ids, w, zones, points, tint, radii = (
        np.concatenate([a, b])
        for a, b in zip((ids, w, zones, points, tint, radii), layer, strict=True)
    )
    pom = zones >= coat.ZONES.index("tail_root")
    tuft_stats = {}
    if tufts or double_coat:
        def interpolate(field):
            return np.einsum("ij,ijk->ik", w, field[ids])

        tip_gain = np.zeros(len(ids), "f")
        cream = np.einsum("ij,ij->i", pale[ids], w)
        cream[original_count:] = guard_cream
        if double_coat:
            pom_points, pom_radii = points[pom], radii[pom]

        depth, tuft_stats = gather(
            points, radii, zones, coat.unit(interpolate(n)), interpolate(flow),
            np.arange(len(ids)) >= original_count, seed,
            (K2_TRIM,) if double_coat else tufts, tip_gain, cream,
            max(6, round(32 * quality)),
        )
    if double_coat:
        from surface.pile import density_mask, double_groom, eligible as pile_zone, extend_edges, ear_pelt, jaw_ruff, crest_locks

        # The thicker rump needs the full radial pom behind the K2 tips.
        points[pom], radii[pom] = pom_points, pom_radii
        normal = coat.unit(interpolate(n))
        pile_stats, shade = double_groom(
            v, zid, points, radii, tint, zones, normal,
            interpolate(flow), original_count, seed, quality, interpolate(color),
        )
        chin, foot = extend_edges(points, radii, tint, normal, zones, cream, seed)
        pile_stats.update(chin=int(chin.sum()), hind_foot=int(foot.sum()))
        crest_locks(points, radii, zones, seed)
        throat = jaw_ruff(points, radii, normal, zones, seed)
        pile_stats['throat'] = int(throat.sum())
        ear_keep = ear_pelt(points, radii, tint, normal, zones, seed)
        outer = np.isin(zones, [coat.ZONES.index(k) for k in ("outer_ear", "ear_tip")])
        pile_stats.update(ear_retained=int((outer & ear_keep).sum()), ear_thinned=int((~ear_keep).sum()))
        if pile_poses:
            from surface.contact import trim_folds

            pile_stats["fold_trim"] = trim_folds(
                pile_poses, mesh, v, zid, ids, w, zones, points
            )
            pile_stats["sampled_actions"] = list(pile_poses)
        near = np.flatnonzero((pile_zone(zones) | chin | throat | (outer & ear_keep))
                              & (points[:, 0, 1] < -112) & (points[:, 0, 2] > 261))
        keep = clearance(sc, v, ids[near], w[near], zones[near], points[near], pile=True)
        cut = near[~keep]
        if len(cut):
            points[cut, 1:] = points[cut, :1] + .02 * (points[cut, 1:] - points[cut, :1])
            if not clearance(sc, v, ids[cut], w[cut], zones[cut], points[cut], pile=True).all():
                raise ValueError("Pile inside an eye, lid or oral surface after clipping")
        pile_stats["clipped"] = len(cut)
        shade[np.linalg.norm(points[:, -1] - points[:, 0], axis=1) <= 25] = 0
        keep = density_mask(zones, strands.point_counts(points), original_count, seed)
        pile_stats["thinned"] = int((~keep).sum())
        keep &= ear_keep
        band = band[keep[:original_count]]
        guard_cream = guard_cream[keep[original_count:]]
        original_count = int(keep[:original_count].sum())
        ids, w, zones, points, tint, radii, shade, pom = (
            a[keep] for a in (ids, w, zones, points, tint, radii, shade, pom)
        )
        # Shape the upper layer after thinning. The packing cutoff must
        # not change which body or crown roots are retained.
        from surface.pile import high_crest
        from surface.contact import trim_crest

        crest = high_crest(points, radii, zones, seed)
        pile_stats["high_crest"] = trim_crest(
            pile_poses, mesh, v, zid, ids, w, points, crest
        )
        if len(crest) and not clearance(
            sc, v, ids[crest], w[crest], zones[crest], points[crest], pile=True
        ).all():
            raise ValueError("Raised crest touches the eyes, lids or mouth")
    stats = strands.statistics(points, zones, area, n, ids, w)
    (out / "groom.json").write_text(
        json.dumps(
            {
                "seed": seed,
                "quality": quality,
                "ruff_boost": ruff_boost,
                "body_shag": body_shag,
                "count": len(ids),
                "trimmed": removed,
                "undercoat_count": original_count,
                ("source_guard_locks" if double_coat else "guard_locks"): guard_stats,
                **({"tufts": tufts, "tuft_stats": tuft_stats} if tufts else {}),
                **({"double_coat": pile_stats} if double_coat else {}),
                "control_points": int(strands.point_counts(points).sum()),
                "five_point_curves": int((strands.point_counts(points) == 5).sum()),
                "regions": stats,
            },
            indent=2,
        )
    )
    hair = binding.attach(
        body, materials.fiber(rig, tufts=tufts, double_coat=double_coat),
        v, ids, w, points, tint, radii, zones
    )
    if double_coat:
        attr(hair.data, "pile_shade", shade, "FLOAT", "CURVE")
        attr(hair.data, "pile_root_height", points[:, 0, 2] * .001, "FLOAT", "CURVE")
        cast = np.zeros(len(ids), "f")
        eligible = (zones <= coat.ZONES.index("foreleg")) & (points[:, 0, 2] > 117)
        cast[np.flatnonzero(eligible)[::20]] = 1
        cast[np.flatnonzero(shade > 0)[::11]] = 1
        ear = np.isin(zones, [coat.ZONES.index(k) for k in ("outer_ear", "ear_tip")])
        cast[np.flatnonzero(ear)[::17]] = 1
        binding.tuft_shadows(hair, cast)
    if tufts:
        attr(hair.data, "tuft_depth", depth, "FLOAT", "CURVE")
        attr(hair.data, "tuft_tip", tip_gain, "FLOAT", "CURVE")
        cast = np.zeros(len(ids), "f")
        eligible = (depth > 0) & (zones <= coat.ZONES.index("bib"))
        eligible &= (strands.point_counts(points) == 5) & (points[:, 0, 2] > 113)
        cast[np.flatnonzero(eligible)[::68]] = 1
        binding.tuft_shadows(hair, cast)
    fraction = np.einsum("ij,ij->i", pale[ids], w)
    attr(
        hair.data,
        "smile_band",
        np.pad(band, (0, len(ids) - original_count)),
        "FLOAT",
        "CURVE",
    )
    fraction[original_count:] = guard_cream
    attr(
        hair.data,
        "guard_lock",
        (np.arange(len(ids)) >= original_count).astype("f"),
        "FLOAT",
        "CURVE",
    )
    legs = np.isin(
        zones, [coat.ZONES.index(k) for k in ("haunch", "foreleg", "hind_foot", "sock")]
    )
    attr(
        hair.data,
        "limb_side",
        np.where(legs, np.sign(points[:, 0, 0]), 0),
        "FLOAT",
        "CURVE",
    )
    fraction[pom] = coat.smooth(tint[pom, 2], 0.49, 1.13)
    attr(
        hair.data,
        "cream_fraction",
        fraction,
        "FLOAT",
        "CURVE",
    )


def render(sc, out, views, px, samples, prefix=""):
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.cycles.samples = samples
    for view in views:
        sc.camera = sc.objects[view]
        sc.render.filepath = str(out / (prefix + view + ".png"))
        start = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print(
            "RENDER",
            view,
            px,
            samples,
            round(time.perf_counter() - start, 3),
            flush=True,
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cycles-print-stats", action="store_true")
    p.add_argument("rig", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--seed", type=int, default=654)
    p.add_argument("--quality", type=float, default=1.0)
    p.add_argument("--views", default="")
    p.add_argument("--px", type=int, default=1280)
    p.add_argument("--samples", type=int, default=9)
    p.add_argument("--threads", type=int, default=12)
    p.add_argument("--ruff-boost", type=int, choices=(0, 1), default=int(V4_RUFF_BOOST))
    p.add_argument("--body-shag", type=int, choices=(0, 1, 2), default=V4_BODY_SHAG)
    p.add_argument("--double-coat", action="store_true", help="Standing pile with split tips and K2 trim")
    p.add_argument("--pile-clips", type=Path, help="V5 motion library for double coat fold clearance")
    p.add_argument(
        "--tufts", choices=PRESETS, action="append", default=[],
        help="Optional trial preset. Repeat to combine K2 trim with the rejected K3 body.",
    )
    p.add_argument("--diagnostic", action="store_true")
    p.add_argument("--draft", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not 0 < args.quality <= 1.0:
        p.error("quality must be greater than zero and at most one")
    out = args.out.resolve()
    if (out / "furred.blend") == args.rig.resolve():
        p.error("output may not overwrite the source rig")
    out.mkdir(exist_ok=True, parents=True)
    poses = None
    if args.pile_clips:
        if not args.double_coat:
            p.error("--pile-clips requires --double-coat")
        from surface.contact import pile_samples

        poses = pile_samples(args.rig.resolve(), args.pile_clips.resolve())
    bpy.ops.wm.open_mainfile(filepath=str(args.rig.resolve()))
    sc = bpy.context.scene
    setup(sc, args.samples)
    sc.render.threads = args.threads
    sc.view_settings.exposure = -2.22
    build(sc, out, args.seed, args.quality, bool(args.ruff_boost), args.body_shag,
          args.tufts, double_coat=args.double_coat, pile_poses=poses)
    gc.collect()
    print("View", sc.view_settings.look, flush=True)
    bpy.context.view_layer.update()
    if not args.draft:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(out / "furred.blend"), compress=True)
    rig = sc.objects["rig"]
    rig["fur_glow"] = 0.0
    rig["horn_glow"] = 0.0
    rig.update_tag()
    bpy.context.view_layer.update()
    if args.views:
        render(sc, out, args.views.split(","), args.px, args.samples)
    if args.diagnostic:
        from surface.coverage import diagnostic

        diagnostic(sc, out, 1280)


if __name__ == "__main__":
    main()
