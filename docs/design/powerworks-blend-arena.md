# Powerworks blend arena

Build contract, December 3, 2026. Nick authorized implementation: "go ahead and build it ... so I can get a feel for how it plays." Styling and polish follow this playable pass.

## Context

The live `/powerworks/blend` uses the approved arena6 camera study as a behavioral and visual reference, implemented in the existing React page. The arena is the screen: a three-quarter facility floor, enemies behind the four companions, health and persistent status chips at their feet, and a floor light under the actor. The timeline runs left to right at the top.

## Assumptions & Decisions

| # | Assumption / Decision | Confidence | Supporting Evidence |
|---|---|---|---|
| 1 | Portrait phone, 390 x 844, is the default. Desktop, 1440 x 900, uses the same design with more room. Landscape phones remain playable. | Ruled | Nick, December 2-3 build brief: "Mobile first". |
| 2 | All four full move names and their effects on every living enemy are visible immediately. Identical outcomes share a wide cell; different outcomes remain separate. Damage uses current-health bars with hatched loss, Defeat and charge consequences. Area moves name their real reach per aim. Rest and duration details are in the info tap. | Ruled | Brief ruling 3; arena5 semantics. |
| 3 | A result opens aiming. The arena selects the target; Confirm names and commits the act. Back returns to the grid. Helpful moves have tappable tags on their squadmate. | Ruled | Brief rulings 3-4. |
| 4 | Enemy targets, planned moves and predicted hits stay hidden. Only a current wind-up names its move, never its target. Preview uses `includeForecast: false`. Fear describes halved outgoing harm; Slow says "If slow lands, delay the enemy's next turn". Enemy commitment rules stay unchanged. | Ruled | Brief ruling 5; hidden-intents report. |
| 5 | Rooms have one to four enemies. Reinforcements are deferred. Defeated creatures fade in place. No actor, phase or menu rearranges the cast; the squad uses the same four slots in all four sectors. | Ruled | Nick: "Creatures never rearrange." |
| 6 | Camera is the default, with a remembered Camera / Fixed menu switch and a `?stage=fixed` override. Storage access is guarded. Fixed preserves one arena and console size across phases. | Ruled | Brief rulings 8-9. |
| 7 | Watching fills the stage; the start of a companion turn automatically pulls back with the grid visible. Confirm pushes in for playback. One rigid scale and translation moves the complete stage, never individual creatures. Hold input until it settles. Reduced motion cuts instantly. | Ruled | Nick: "The arena is one stage." |
| 8 | Console phases are choosing, aiming, resolved own act and enemy act. Playback describes the observed act in one caption and offers Skip. Conditions remain independent chips until they end. | Ruled | Brief ruling 10. |
| 9 | Luminance, shape, text and position carry meaning in grayscale. Minimum displayed text is 12 px, controls 44 px. Neither reference viewport scrolls. | Ruled | Brief ruling 11. |
| 10 | Preserve rules, pace, sound, Record, Guide, Restart, analytics, saves, camp and ending. | Ruled | Approved scope. |

## Camera parameters

The stage transitions only `transform` for 300 ms with `ease-in-out`, no rotation or overshoot. Portrait playback uses scale 1.26 and translation 28 px down; choosing and aiming use scale 1 and translation 0. The act/grid commits before two paint callbacks start the camera, keeping projection work outside the transition. Input stays held through preparation and the 320 ms settling interval. `will-change: transform` applies only during movement. The console is a fixed-height tray that translates in sync with the stage, exposing a 104 px caption during playback; it never jumps over the front creatures. No filters, shadows, layout or health text animate during the move. Reduced motion removes the transform transition and hold.

Desktop uses a gentler 1.05 scale and 12 px translation because there is room for the arena and console together. Landscape gives 42% of the width to the stage and 58% to its side console, with shared outcomes beside target chips and compact row spacing so all four full move choices fit. It uses a gentle 1.02 scale about the stage center with no translation. Its existing shared fit is retained to preserve 44 px target separation; a small bottom inset on plate scroll bounds protects lower health and conditions through the camera push. The portrait console reserves 340 px; desktop uses 292 px with the shared outcome beside its target chips. Both fit the existing fifth recoil fallback. The desktop grid is capped at 680 px, leaving a larger scene above it. Fixed keeps the same stage transform and console dimensions in every phase. These framing parameters are implementation decisions within Nick's approved camera ruling.

## Polish rulings, December 3, 2026

Nick's play feedback:

> "I also don't like the fact that I have to select individually the creature I'm attacking when it's a move that has the same effect on either enemy. Whereas when the two effects are different, when I click on one of the boxes, it's one less click. So you should make that consistent. It also looks like the position of the creatures changes pretty drastically. Position and arrangement between mobile and desktop. I think I would prefer desktop to not have any shift for the most part or have minimal shift and instead use that extra space to provide more of a comprehensive experience with maybe an extra panel for details or something like that."

- **One tap per choice.** Every result choice sets both move and target and opens aiming with Confirm enabled. A shared result appears once with one face and ID chip for each valid enemy, each at least 44 px. An area move keeps a separate cell for each aim point even if its effects match. Self and single-target results are one cell tap; squadmate help tags are one tap. Arena taps still retarget. Confirm remains the commitment.
- **One arrangement at every size.** The cast occupies a single 390 x 560 coordinate system, fitted with one uniform scale and centered in the available stage area. Screen size never changes individual coordinates or stretches the formation. Enemy slots depend on the encounter's original enemy count and remain empty after defeat. All four companions keep their fixed formation in every sector. Labels have a displayed 12 px floor and creature hit regions retain a 44 px floor even at the smallest scale.
- **Desktop's extra room goes to details.** At 1280 px and wider, a stationary 360 px panel beside the stage and console shows the focused creature, element, health, conditions with meanings and duration, companion moves, focused move rules and recent observed acts. The actor is the default focus; pointer hover, keyboard focus and taps can focus another creature. The panel stays put during camera movement. On smaller screens, creature taps and the real Info icon open a sheet. On phones, Guide and Record remain in Menu so the turn header fits on one line.
- **Labels belong to their creatures.** Wind-ups live inside their enemy's plate. Helpful side effects and squadmate choices attach directly to the affected plate with a visible connector. They never migrate to another creature with a breakpoint.
- **Defeat clears the slot.** The defeat beat may show the fading figure and zero health; later beats remove both figure and plate while retaining the original slot.

The 12 px displayed label floor can require extra wrapping at the smallest fit. One- and two-enemy plates keep a readable width; a named wind-up remains inside its own plate. A long condition list can scroll within its plate to stay clear of the next creature or screen edge. In landscape, companion plates retain 62 to 72 px displayed widths; the outer four-enemy plate uses the empty floor toward the edge for its complete name and wind-up words. The creature sheet always exposes the complete condition list and meanings. These label bounds do not change any creature coordinates.

The original build evidence lives under `C:/dev/art-data/xalians-platform/powerworks/blend/arena-build/`. This polish pass, its work record and completion audit live under `C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish1/`.


## Turn readability ruling, December 4, 2026

Nick's feedback:

> "I think these adjustments you made are good. I still think this obviously needs a lot of work, but we're on the right track. Go ahead and tackle the known issues... One area that I can tell needs work is that it feels like it's hard to tell whose turn it is currently. I think a lot of things are text-based right now and we should be leaning heavier into visual affordances over textual labels."

- **Whose turn it is reads from the arena at a glance.** Visual affordances carry turn ownership before textual labels: the current creature has a bright floor pool, a spotlight, a pointer and an emphasized plate. Inactive figures step back in luminance. Front squad positions and round footing differ from the back enemies' angular footing, reinforced by matching portrait shapes. The current portrait is largest; the next two are intermediate and the later turns recede. No figure or slot moves.
- **Turn changes are a visible lighting beat.** The old light fades and the new light appears within the existing camera timing. Reduced motion uses an in-place crossfade with no travel. Actor emphasis never reads an enemy's target, plan or predicted hit.
- **Round 2 contrast hierarchy, December 4.** The current creature keeps full figure strength, a solid bright plate, a wider floor light and a larger pointer. Waiting figures use 40% opacity; waiting plates use quieter text, borders and bar fills. Health numbers retain full ink on opaque glass, and all plate text retains the contrast floor. These changes affect paint, never slots or hit regions. The camera still animates only transform and opacity; no filter or shadow transition is added. The existing target-label data already used Volt, Vesper, Hippo and Bio before this pass. They are compact interface labels, not new canonical creature names; the full unit names remain in details, sheets and console headings.
- **Known presentation fixes.** Help tags have a high-contrast connector at least 3 displayed pixels wide and remain nearest their own plate. Rule lines use sentence capitalization and punctuation. The stationary desktop panel has independently scrollable details and recent acts, newest first. Aiming uses the reserved tray for a target portrait and before/after health; Fixed keeps its existing stage and console dimensions. Creature names wrap only between words. Companion plates consistently use the game's existing short names (Volt, Vesper, Hippo, Bio) at every size; inspection and console headings retain full names. Plate width preserves the 12 px displayed minimum.

The complete word audit is proposal only in `C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish2/text-audit.md`. It does not ratify or implement any additional text removals. Earlier arena rulings remain in force.
