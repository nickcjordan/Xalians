// Real engine previews for the second art study, including release-locked moves.
import { cellExamples } from "./cellSheet";
import { arenaSession } from "./arena";
import { applyCommand } from "../../src/pages/games/powerworksBlend/session";
import {
  allUnits,
  comparison,
} from "../../src/pages/games/powerworksBlend/view";
import { arenaResult } from "../../src/pages/games/powerworksBlend/arena";

export function artExamples() {
  const examples = cellExamples();
  let session = arenaSession("four-Vo");
  session = applyCommand(session, {
    kind: "act",
    opportunity: session.run.active!.opportunity,
    order: { move: 3, target: "M4" },
  }).session;
  for (let i = 0; i < 30 && session.run.active?.actorId !== "Vo"; i++) {
    session = applyCommand(session, {
      kind: "act",
      opportunity: session.run.active!.opportunity,
      order: null,
    }).session;
  }
  const run = session.run;
  const cell = comparison(run, false).cells.find(
    (c) => !c.legal && !c.reason?.includes("resting")
  );
  if (!cell) throw Error("No real release-locked preview reached");
  const u = allUnits(run).find((u) => u.id === cell.target)!;
  examples.push({
    kind: "unavailable while releasing",
    state: "release-lock",
    move: cell.move,
    target: cell.target,
    width: 84,
    units: [u],
    run,
    cell,
    result: arenaResult(run, cell, u.id),
  });
  return examples;
}
