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

Desktop uses a gentler 1.05 scale and 12 px translation because there is room for the arena and console together. Landscape uses a side console and a gentle 1.08 scale with no translation, preserving playable height. The bottom console reserves 276 px at both reference sizes so the existing fifth recoil fallback fits without clipping. Fixed keeps the same stage transform and console dimensions in every phase. These framing parameters are implementation decisions within Nick's approved camera ruling.

Work records, captures, measurements and review logs live outside this design record under `C:/dev/art-data/xalians-platform/powerworks/blend/arena-build/`.
