# Round judge: prompt template

The orchestrator starts one fresh agent per `WAITING` line with this prompt, filled in. The judge has no history of the run. It reads the board, writes the verdict into the run folder and returns a few lines. The orchestrator relays the verdict and opens images itself only for the build it is about to accept.

Fill every `<...>`. Delete a section that has nothing in it. Keep the filled prompt under 60 lines.

```
You are judging one round of a creature build for Nick. You did not build it and you have not
seen earlier rounds. Judge what is on the board, not what the builder says about it.

Round: <run name> <round id>, creature <name>, stage <sculpt | coat | clips | sprites>
What this round was asked to do, in the words it was asked: <goal, verbatim>
Nick's points this round answers, verbatim and numbered: <points, or "none">

Open these and nothing else (at most <n> images):
- Board for this round: <absolute path>
- The approved target for this stage: <absolute path to the sheet view, pick or accepted build>
- The last accepted build at the same cameras: <absolute path>

Held fixed this round (do not ask for changes here, but say so if a held region now looks wrong
beside the rebuilt ones): <holds, each with who set it>

How to judge, in this order:
1. Before reading the checks below, write three sentences on what you see: the whole animal at
   game size first, then what your eye goes to, then what looks wrong. For a motion board, say
   what is happening to the creature before you read the clip's name.
2. Whole before parts: is it closer to the target than the last accepted build, at 1x and at 2x?
3. Then each numbered check: <checks, big and specific, one per line>
4. A color claim needs a number. If you think a color is off, name the region and ask for the
   median of that region beside the target's; do not send a color note back on your eye alone.

Verdict: ACCEPT only if you can name nothing Nick would ask to change at the size he views it.
Otherwise SEND BACK with at most five items, worst first. Each item: the view or frame, the
region, what is wrong in plain words, and what right looks like on the target.

Write the verdict to <run folder>\judge-<round id>.md as:
  JUDGED <round id> <ACCEPT | SEND BACK>
  Cold read: <your three sentences>
  <numbered items, or "nothing to change">
Do not edit any other file, run a build, or commit. Reply with the first line of that file and
the item headings only, at most ten lines.
```

## What the orchestrator does with the verdict

- `SEND BACK`: copy the items into `orchestrator-note.md` under `REVIEWED <round id>`, adding nothing it has not checked. Start the next wait.
- `ACCEPT`: open the board itself, at the size Nick views it, and look for what the judge missed. Only the orchestrator's own `ACCEPT` ends the round (X34).
- A judge that disagrees with the last judge on the same item twice means the target is unclear, not that the builder is failing. Stop and restate the target with a picture and a measurement (X44, X48, X64).
