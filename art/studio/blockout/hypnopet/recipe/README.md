# Selected Hypnopet recipe

2026-12-10: Nick approved build 639, combining the 620 eyes (B2, A2, C1) with the retained 603 skin and the smoothed orbital ring.

Build 654 adds the requested posterior ear-root rounding through `earback`. It is a builder selection on the approved 639 base, pending the owner's visual judgment. The hash-bound native patch runs after the orbital recipe and rejects any different source skin or source triangulation. It holds the anterior root half and the front-visible joint. The eyes, lids, blink, mouth, horn, body, and lower blades retain 639's geometry.

Run from the repository root:

```sh
bash art/studio/blockout/hypnopet/build_sculpt.sh 655 sculpt-460 head-front,head-threequarter-left,head-threequarter-right,back,side-left
```

The full named repair chain still runs. `REPAIRS`, `VOXEL`, and `HYPNOPET_EYE_VARIANT_CONFIG` remain experiment overrides. The default eye config is `eyes-639.json`; an explicitly empty override retains the native seat for experiments.

`earback-selected.json` binds the posterior patch at `C:/dev/art-data/studio/blockout/hypnopet/recipe-654/posterior-root.npz`. `HYPNOPET_POSTERIOR_CONFIG` selects an experimental patch. For experiments that change the approved skin or its topology, omit `earback` from `REPAIRS`; its exact source guard deliberately refuses an incompatible eye or skin variant.

Small configs, source selections, profile overrides, the 1,784,209-byte `639-skin-patch.npz`, and the anatomy mask stay here. The repository recipe has a 10 MB total budget and a 2 MB per-file budget, enforced by tests. Existing mouth/feet warp inputs outside this folder remain in place and are hash-pinned too; this change does not remove historical tracked warps.

The six historical fields live at `C:/dev/art-data/studio/blockout/hypnopet/recipe-639/`: `ear-362.npz`, `eye-394-patch.npz`, `final-ear-420.npz`, `floor603-patch.npz`, `tail-carried-7.npz`, and `tail-carried-41.npz`. The two `pick-*.png` references also live there. Other reference PNGs reuse byte-identical originals in `C:/dev/art-data/studio/blockout/hypnopet/targets/` without another copy.

`inputs.json` maps historical identifiers to actual files and SHA-256 hashes. Historical `codex-runs` keys are identifiers only: the default recipe never reads those paths. Hash-only entries describe superseded fields that are never sampled. Every active geometry, selection, review config and reference input is pinned, including nested oral sources. Before compiling a build, `verify_inputs()` checks them all. Missing or changed dependencies fail with the exact path and expected SHA-256, and changed files also report their actual hash. Restore the matching source file to that location; do not refresh a hash merely to bypass a failed check.

Default-read tests allow only repository inputs, manifest-pinned `recipe-<n>` folders under this Hypnopet art-data directory, and the explicitly reused, hash-pinned `targets` originals. Python runtime packages are excluded from the art-input boundary. Tests inspect both compilation reads and recursively emitted geometry and review dependencies. Build outputs, comparison scenes and run records remain in art-data. No recipe input is read from `codex-runs`.
