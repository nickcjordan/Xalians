import { writeFileSync } from "node:fs";
import { createBlendRun, blendCommand, greedyBlendPolicy } from "../blend.ts";
import { projectBlendAct, ProjectionLimitError } from "../blend-preview.ts";
const count = Number(process.argv[3] ?? 200),
  output = process.argv[2],
  firstSeed = Number(process.argv[4] ?? 1);
if (!output) throw new Error("Supply an output file.");
let cells = 0,
  capped = 0,
  decisions = 0;
const failures: any[] = [];
for (let seed = firstSeed; seed <= count; seed++) {
  let s = createBlendRun(seed);
  while (s.phase === "planning" || s.phase === "camp") {
    if (s.phase === "camp") {
      const down = s.team.find((u) => u.hp <= 0);
      if (down && s.revival > 0)
        s = blendCommand(s, { kind: "revive", id: down.id }).state;
      s = blendCommand(s, { kind: "continue" }).state;
      continue;
    }
    decisions++;
    for (let move = 0; move < 4; move++)
      for (const target of [...s.team, ...s.enemies]) {
        cells++;
        try {
          projectBlendAct(s, { move, target: target.id }, { maxBranches: 64 });
        } catch (e) {
          if (!(e instanceof ProjectionLimitError)) throw e;
          capped++;
          failures.push({
            seed,
            room: s.room,
            actor: s.active!.actorId,
            move,
            target: target.id,
          });
        }
      }
    s = blendCommand(s, {
      kind: "act",
      opportunity: s.active!.opportunity,
      order: greedyBlendPolicy(s),
    }).state;
  }
  if (seed % 10 === 0)
    process.stdout.write(
      JSON.stringify({ runs: seed, decisions, cells, capped }) + "\n"
    );
  writeFileSync(
    output,
    JSON.stringify(
      {
        firstSeed,
        lastSeed: count,
        completed: seed,
        policy: "greedyBlendPolicy with camp revival",
        decisions,
        cells,
        capped,
        cappedCellRate: capped / cells,
        failures,
      },
      null,
      2
    ) + "\n"
  );
}
if (capped) process.exitCode = 1;
