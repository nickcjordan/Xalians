#!/usr/bin/env bash
# Hypnopet sculpt-stage grid preparation (experiment X33). Each step writes a new grid next to the reconstruction;
# sculpt.py repairs point at the results by path and pin them by sha256. Run from the repository root.
# The warp lists (board/warps-N.json under the art-data blockout folder) are copied into art/studio/blockout/hypnopet/warps/ so the record survives the data folder.
set -euo pipefail
R=C:/dev/art-data/studio/recon/hypnopet/r10-mv-oct512
B=C:/dev/art-data/studio/blockout/hypnopet
# 1. body grid with only the horn cut baked in (no face cut: the head grid takes the face by morph, step 3)
python - <<'PY'
import json
B='C:/dev/art-data/studio/blockout/hypnopet/'
s=json.load(open(B+'body-recon-5/spec.json'))
for p in s['parts']:
    if p['part']=='body': p['params']['cuts']=[c for c in p['params']['cuts'] if abs(c['center'][2]-0.62)<0.01]
json.dump(s,open(B+'board/tmp-horncut-only.json','w'),indent=1)
PY
python art/studio/recon/grid_bake.py --spec $B/board/tmp-horncut-only.json --part body --out $R/grid-body-5-horncut.npz
# 2. crown: round the horn cut's rim into the crown
python art/studio/recon/grid_soften.py --grid $R/grid-body-5-horncut.npz --out $R/grid-body-5-horncut-crown.npz --at 0,-0.155,0.53,0.06,0.006
# 3. one skin: morph the 1 mm head grid into the body inside the head ellipsoid, 1.5 mm
python - <<'PY'
import json, hashlib
B='C:/dev/art-data/studio/blockout/hypnopet/'; R='C:/dev/art-data/studio/recon/hypnopet/r10-mv-oct512/'
s=json.load(open(B+'sculpt-6/spec.json'))
for p in s['parts']:
    if p['part']=='body':
        p['params']['file']=R+'grid-body-5-horncut-crown.npz'; p['params']['sha256']=hashlib.sha256(open(p['params']['file'],'rb').read()).hexdigest(); p['params']['cuts']=[]
json.dump(s,open(B+'board/tmp-merge-src.json','w'),indent=1)
PY
python art/studio/recon/grid_merge.py --spec $B/board/tmp-merge-src.json --out $R/grid-skin-1.npz
# 4. face (critic items 3, 7, 14): fill the reconstruction's mouth slot (fill-only blur, so the fangs and the slot
#    close while convex forms stay), soften the crescent crease behind and under each eye, the outer brow and the
#    jowl fold, and soften the wide nose so an authored button can replace it. Centers come from the strongest
#    creases found on the curvature board (sculpt-7). The grid is the left half (mirrored in the spec).
python art/studio/recon/grid_soften.py --grid $R/grid-skin-1.npz --out $R/grid-skin-2.npz \
  --at 0,-0.232,0.352,0.040,0.006,1 \
  --at 0.082,-0.185,0.428,0.030,0.005 \
  --at 0.080,-0.198,0.446,0.022,0.004 \
  --at 0.070,-0.185,0.375,0.025,0.004 \
  --at 0,-0.282,0.396,0.022,0.004
# 5. proportions (critic items 4 and 5): board/warps-5.json, run by grid_warp.py on the face grid
python art/studio/recon/grid_mask.py --grid $R/grid-skin-2.npz --seed 0.23,-0.06,0.25 --box 0.0,0.4,-0.33,0.33,0.0,0.44 --out $R/mask-ear-left.npz
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3.npz --warps $B/board/warps-5.json
# 6. close-up blemishes (critic items 6, 9, 10, 11, 12, 13), positions from the critic's pixel coordinates mapped
#    through the board cameras: sole rims, head-back lobes, the thigh's front crease, the wrist lumps, the armpit
#    slits (fill), the ear pinch, and the buttock cleft under the tail (fill)
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3.npz --out $R/grid-skin-4.npz --below 0.012,0.010,0.003 \
  --at 0.085,-0.10,0.415,0.030,0.005 \
  --at 0.100,0.115,0.250,0.030,0.005 \
  --at 0.030,-0.100,0.100,0.025,0.004 \
  --at 0.030,-0.080,0.190,0.025,0.005,1 \
  --at 0.170,-0.080,0.420,0.015,0.003 \
  --at 0,0.190,0.215,0.030,0.005,1
# 5b-7 (critic 2): the ear rake bent over 12 cm (board/warps-6.json; warps-5's 7 cm bend creased the back of each
#    ear), step 6's softening repeated on it, then the tail stem flattened, the cleft's V pinch filled and the
#    creases where the ear roots meet the back of the skull softened (positions picked on sculpt-28's curvature board)
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3b.npz --warps $B/board/warps-6.json
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3b.npz --out $R/grid-skin-4b.npz --below 0.012,0.010,0.003   --at 0.085,-0.10,0.415,0.030,0.005   --at 0.100,0.115,0.250,0.030,0.005   --at 0.030,-0.100,0.100,0.025,0.004   --at 0.030,-0.080,0.190,0.025,0.005,1   --at 0.170,-0.080,0.420,0.015,0.003   --at 0,0.190,0.215,0.030,0.005,1
python art/studio/recon/grid_soften.py --grid $R/grid-skin-4b.npz --out $R/grid-skin-5.npz   --at 0,0.205,0.228,0.022,0.006   --at 0,0.185,0.205,0.018,0.005,1   --at 0.062,-0.078,0.490,0.022,0.005
# 5c-7c: as 5b-7 on board/warps-7.json (the ear blades also swing 6 degrees in, the hind lower legs and feet move 15
#    percent in below the hock: metric overlays on flesh-front and flesh-back), plus a fill at the top of the cleft
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3c.npz --warps $B/board/warps-7.json
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3c.npz --out $R/grid-skin-4c.npz --below 0.012,0.010,0.003   --at 0.085,-0.10,0.415,0.030,0.005   --at 0.100,0.115,0.250,0.030,0.005   --at 0.030,-0.100,0.100,0.025,0.004   --at 0.030,-0.080,0.190,0.025,0.005,1   --at 0.170,-0.080,0.420,0.015,0.003   --at 0,0.190,0.215,0.030,0.005,1
python art/studio/recon/grid_soften.py --grid $R/grid-skin-4c.npz --out $R/grid-skin-5c.npz   --at 0,0.205,0.228,0.022,0.006   --at 0,0.185,0.205,0.018,0.005,1   --at 0.062,-0.078,0.490,0.022,0.005   --at 0,0.215,0.240,0.020,0.006,1
# 5d-7d (critic 3): as 5c-7c on board/warps-8.json, which adds the forepaw shortened to 0.73 and the jowls narrowed
#    about the mouth corner to the sheet's heart-shaped lower face
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3d.npz --warps $B/board/warps-8.json
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3d.npz --out $R/grid-skin-4d.npz --below 0.012,0.010,0.003 \
  --at 0.085,-0.10,0.415,0.030,0.005 \
  --at 0.100,0.115,0.250,0.030,0.005 \
  --at 0.030,-0.100,0.100,0.025,0.004 \
  --at 0.030,-0.080,0.190,0.025,0.005,1 \
  --at 0.170,-0.080,0.420,0.015,0.003 \
  --at 0,0.190,0.215,0.030,0.005,1
python art/studio/recon/grid_soften.py --grid $R/grid-skin-4d.npz --out $R/grid-skin-5d.npz \
  --at 0,0.205,0.228,0.022,0.006 \
  --at 0,0.185,0.205,0.018,0.005,1 \
  --at 0.062,-0.078,0.490,0.022,0.005 \
  --at 0,0.215,0.240,0.020,0.006,1
# 8 (critic 3): the dimple on each ear's outer face filled where the swung-in ear now has it, and the inner wrist
#    bulges softened (positions picked on sculpt-35)
python art/studio/recon/grid_soften.py --grid $R/grid-skin-5d.npz --out $R/grid-skin-5e.npz \
  --at 0.184,-0.079,0.424,0.016,0.004,1 \
  --at 0.019,-0.115,0.074,0.016,0.004
# 5f-7f (critic 4): as 5d-7d plus step 8 on board/warps-9.json, which rakes the ears 15 degrees and swings them in 3
#    (6 hung them against the body), and narrows the hind feet 18 percent about their own center line (x 0.10)
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3f.npz --warps $B/board/warps-9.json
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3f.npz --out $R/grid-skin-4f.npz --below 0.012,0.010,0.003 \
  --at 0.085,-0.10,0.415,0.030,0.005 \
  --at 0.100,0.115,0.250,0.030,0.005 \
  --at 0.030,-0.100,0.100,0.025,0.004 \
  --at 0.030,-0.080,0.190,0.025,0.005,1 \
  --at 0.170,-0.080,0.420,0.015,0.003 \
  --at 0,0.190,0.215,0.030,0.005,1
python art/studio/recon/grid_soften.py --grid $R/grid-skin-4f.npz --out $R/grid-skin-5f.npz \
  --at 0,0.205,0.228,0.022,0.006 \
  --at 0,0.185,0.205,0.018,0.005,1 \
  --at 0.062,-0.078,0.490,0.022,0.005 \
  --at 0,0.215,0.240,0.020,0.006,1 \
  --at 0.184,-0.079,0.424,0.016,0.004,1 \
  --at 0.019,-0.115,0.074,0.016,0.004
# 5g-7g (critic 5): as 5f-7f on board/warps-10.json, which also shortens the lower face 12 percent about z 0.40
#    (the authored mouth, tongue and chin parts are moved by the same map in sculpt.py's lowerface repair)
python art/studio/recon/grid_warp.py --grid $R/grid-skin-2.npz --out $R/grid-skin-3g.npz --warps $B/board/warps-10.json
python art/studio/recon/grid_soften.py --grid $R/grid-skin-3g.npz --out $R/grid-skin-4g.npz --below 0.012,0.010,0.003 \
  --at 0.085,-0.10,0.415,0.030,0.005 \
  --at 0.100,0.115,0.250,0.030,0.005 \
  --at 0.030,-0.100,0.100,0.025,0.004 \
  --at 0.030,-0.080,0.190,0.025,0.005,1 \
  --at 0.170,-0.080,0.420,0.015,0.003 \
  --at 0,0.190,0.215,0.030,0.005,1
python art/studio/recon/grid_soften.py --grid $R/grid-skin-4g.npz --out $R/grid-skin-5g.npz \
  --at 0,0.205,0.228,0.022,0.006 \
  --at 0,0.185,0.205,0.018,0.005,1 \
  --at 0.062,-0.078,0.490,0.022,0.005 \
  --at 0,0.215,0.240,0.020,0.006,1 \
  --at 0.184,-0.079,0.424,0.016,0.004,1 \
  --at 0.019,-0.115,0.074,0.016,0.004

# 6h (head rebuild, 2026-11-11; Nick: "sure" to rebuilding the head below the horn): the reconstruction's head is
# cleared inside an ellipsoid (the ears kept by a connectivity mask cut at x 0.095) and sculpt.py's headrebuild
# authors a cranium, face, lower face, neck join and ear roots in its place
python art/studio/recon/grid_mask.py --grid $R/grid-skin-5g.npz --seed 0.168,-0.065,0.42 \
    --box 0.095,0.30,-0.20,0.10,0.0,0.60 --out $R/mask-ear-5g.npz --dilate 0.006 --smooth 0.003
python art/studio/recon/grid_clear.py --grid $R/grid-skin-5g.npz --out $R/grid-skin-6h.npz \
    --ellipsoid 0,-0.178,0.445,0.115,0.125,0.125 --fade 0.18 --protect $R/mask-ear-5g.npz

# 7a (sculpt-97, side1): soften the brow ridge, temple and cheek folds on the retained reconstruction.
python art/studio/recon/grid_soften.py --grid $R/grid-skin-5g.npz --out $R/grid-skin-7a.npz \
    --at 0.075,-0.15,0.445,0.09,0.010 --at 0.060,-0.19,0.395,0.060,0.008

# 7b (sculpt-100, side1): shorten only upper-muzzle depth; compact_muzzle applies the same map to authored parts.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-7a.npz --out $R/grid-skin-7b.npz \
    --warps art/studio/blockout/hypnopet/warps/side1-muzzle-100.json

# 7c (sculpt-103, side1): soften only the reconstructed lower-jaw surface, preserving the chin undercut.
python art/studio/recon/grid_soften.py --grid $R/grid-skin-7b.npz --out $R/grid-skin-7c.npz \
    --at 0,-0.213,0.342,0.053,0.006

# 8a (sculpt-117, side2): open the retained jaw downward with a soft vertical warp. The chin undercut stays;
# open_jaw maps every authored lower-face part and cavity together instead of carving away the cheek walls.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-7c.npz --out $R/grid-skin-8a.npz \
    --warps art/studio/blockout/hypnopet/warps/side2-jaw-117.json

# 9a (sculpt-143, face2): narrow the mouth and retained lower face together, preserving the chin undercut.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-8a.npz --out $R/grid-skin-9a.npz \
    --warps art/studio/blockout/hypnopet/warps/face2-smile-143.json

# 9b (sculpt-147, face2): deepen the upper muzzle and carry authored roof, pads and button with it.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-8a.npz --out $R/grid-skin-9b.npz \
    --warps art/studio/blockout/hypnopet/warps/face2-muzzle-147.json

# 9c (sculpt-148, face2): gentler upper-muzzle depth with a longer transition below the pads.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-8a.npz --out $R/grid-skin-9c.npz \
    --warps art/studio/blockout/hypnopet/warps/face2-muzzle-148.json

# 9d (sculpt-150, face2): soften forehead bumps without moving eyes, ears or the authored horn.
python art/studio/recon/grid_soften.py --grid $R/grid-skin-8a.npz --out $R/grid-skin-9d.npz \
    --at 0,-0.18,0.500,0.060,0.008

# 9e (sculpt-151, face2): taper only the lower jaw below the eye band after forehead softening.
python art/studio/recon/grid_warp.py --grid $R/grid-skin-9d.npz --out $R/grid-skin-9e.npz \
    --warps art/studio/blockout/hypnopet/warps/face2-jaw-151.json

# 10a (depth1, sculpt-171): fit the approved clay depth to the actual retained skin and transfer its mid-face.
python art/studio/runner.py blender --log depth1-probe art/studio/recon/sheet_depth.py -- probe \
    --blend $B/sculpt-152/build/blockout.blend --out $B/codex-runs/depth1/front-probe.npz
python art/studio/recon/sheet_depth.py calibrate --probe $B/codex-runs/depth1/front-probe.npz \
    --depth $B/targets/depth/depth-front.npy --scale art/studio/blockout/hypnopet/sheet_scale.json \
    --height-bias --out $B/codex-runs/depth1/front-fit-height.json
python art/studio/recon/sheet_depth.py transfer --config art/studio/blockout/hypnopet/warps/depth1-171.json \
    --out $R/grid-skin-10a

# 10c (sculpt-172): restore the retained cheek only at the two relief-edge punctures.
python art/studio/recon/sheet_depth.py refine --config art/studio/blockout/hypnopet/warps/depth1-172.json --out $R/grid-skin-10c

# 10d (sculpt-173): close the residual cheek tears with a wider local restoration.
python art/studio/recon/sheet_depth.py refine --config art/studio/blockout/hypnopet/warps/depth1-173.json --out $R/grid-skin-10d

# 10f (sculpt-175): add-only fill of the narrow chin valley.
python art/studio/recon/sheet_depth.py refine --config art/studio/blockout/hypnopet/warps/depth1-175.json --out $R/grid-skin-10f

# 11a (depth2, sculpt-185): intersect calibrated front and side reliefs inside a soft muzzle volume.
# The side probe uses positive x as half-width. Side sheet columns increase with world y.
python art/studio/runner.py blender --log depth2-side-probe art/studio/recon/sheet_depth.py -- probe \
    --view side --blend $B/sculpt-152/build/blockout.blend --out $B/codex-runs/depth2/side-probe.npz
python art/studio/recon/two_view_depth.py --config art/studio/blockout/hypnopet/warps/depth2-185.json \
    --out $R/grid-skin-11a

# 11b-11f (sculpt-186 through190): local registration, complete-solid distances and a kept175 base.
# Rejected trials remain reproducible through the source snapshots in the depth2 run directory.
for pair in 186:b 187:c 188:d 189:e 190:f; do
    N=${pair%:*}; SUFFIX=${pair#*:}
    python art/studio/recon/two_view_depth.py --config art/studio/blockout/hypnopet/warps/depth2-$N.json \
        --out $R/grid-skin-11$SUFFIX
done

# 11g (sculpt-191): orchestrator method change. Keep175 and add only tapered missing profile nose material.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth2-191.json \
    --out $R/grid-skin-11g

# 11h-11j (sculpt-192 through194): excess-beak trim, curved nose difference, complete fitted nose volume.
for pair in 192:h 193:i 194:j; do
    N=${pair%:*}; SUFFIX=${pair#*:}
    python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth2-$N.json \
        --out $R/grid-skin-11$SUFFIX
done

# 11k-11m (sculpt-195 through197): preserve194 nose, fit the open mouth/lip, then merge the redundant chin rim.
for pair in 195:k 196:l 197:m; do
    N=${pair%:*}; SUFFIX=${pair#*:}
    python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth2-$N.json \
        --out $R/grid-skin-11$SUFFIX
done

# 11n (sculpt-198): a tapered chin cap and local side/jaw smoothing, keeping nose, pads and lip edges.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth2-198.json \
    --out $R/grid-skin-11n

# 12a (depth3, sculpt-199): calibrate the front relief gain against the side material envelope.
# The front aperture stays open because the side outline is not a hidden midline cavity measurement.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-199.json \
    --out $R/grid-skin-12a

# 12b-12c (sculpt-200 through201): preserve relief detail with smooth source warping, then skin-only additive shifts.
for pair in 200:b 201:c; do
    N=${pair%:*}; SUFFIX=${pair#*:}
    python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-$N.json \
        --out $R/grid-skin-12$SUFFIX
done

# 12d (sculpt-202): test a whole-nose exclusion during source-surface profile deformation.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-202.json --out $R/grid-skin-12d

# 12e (sculpt-203): retain196 mouth, shift muzzle12mm without the fitted ball, then restore the complete ball.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-source-mouth.json --out $R/grid-skin-12-mouth
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-203-core.json --out $R/grid-skin-12e-core
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-203.json --out $R/grid-skin-12e

# 12f (sculpt-204): rejected local distance smoothing; its support leaves paired lower-lip hollows.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-204.json --out $R/grid-skin-12f

# 12g (sculpt-205): register pad undersides6mm lower while preserving nose, lip and eyes.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-205.json --out $R/grid-skin-12g

# 12h (sculpt-206): smooth lateral cheek noise using the actual203 aperture, retaining all central features.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-206.json --out $R/grid-skin-12h

# 12i (sculpt-207): rejected short upper-bridge fade, which leaves a brow crease.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-207.json --out $R/grid-skin-12i

# 12j (sculpt-208): add-only loft joining measured chin and rolled-lip contours.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-208.json --out $R/grid-skin-12j

# 12k (sculpt-209): Claude note after207 requests a long forehead fade with projected sockets/lids protected.
# The upper field comes from the retained152 analytic skin, beyond the original muzzle cache.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-209.json --out $R/grid-skin-12k

# 12l (sculpt-210): rejected connected loft union, which makes under-lip straps.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-210.json --out $R/grid-skin-12l

# 12m (sculpt-211): move only existing valley surfaces, preserving the source topology.
python art/studio/recon/profile_calibration.py --config art/studio/blockout/hypnopet/warps/depth3-211.json --out $R/grid-skin-12m

# 12n (sculpt-212): last authorized trial, rounding only the old low jaw shelf below the retained lip.
python art/studio/recon/profile_delta.py --config art/studio/blockout/hypnopet/warps/depth3-212.json --out $R/grid-skin-12n
