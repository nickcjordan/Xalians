// Development-only contact sheet. Every sample comes from a real engine preview.
import React from "react";
import { arenaSession } from "./arena";
import { applyCommand } from "../../src/pages/games/powerworksBlend/session";
import {
  comparison,
  allUnits,
} from "../../src/pages/games/powerworksBlend/view";
import { arenaResult } from "../../src/pages/games/powerworksBlend/arena";
import {
  ResultCell,
  type CellConcept,
} from "../../src/pages/games/powerworksBlend/resultCells";
import {
  Health,
  Effect,
} from "../../src/pages/games/powerworksBlend/layoutGrid";

export function cellExamples() {
  const specs = [
    ["light hit", "four", 0, "D2", 84],
    ["heavy hit", "four", 0, "M4", 84],
    ["defeat", "two", 0, "M4", 166],
    ["twin enemy hit", "twins", 0, "M4", 84],
    ["bind", "four", 1, "M4", 252],
    ["slow and area reach", "four", 2, "D2", 84],
    ["chance to stop rush", "four", 1, "V3", 84],
    ["charge stays", "four", 0, "V3", 84],
    ["own wind-up", "four-Vo", 3, "M4", 336],
    ["self protection", "self", 1, "M1", 336, "Ve"],
    ["damage and corrosion", "four-B", 0, "M4", 84],
    ["immune to corrosion", "four-B", 0, "D2", 84],
    ["no effect", "four-Vo", 0, "M4", 84],
    ["cooldown unavailable", "fallback", 0, "M4", 336],
    ["ally condition removal", "ally", 0, "B", 168],
    ["no health change", "two", 0, "B", 168],
    ["weaken chance", "four", 3, "M4", 336],
    ["stun chance and hit", "four-Vo", 2, "D2", 84],
    ["guaranteed charge stop", "four-B", 2, "V3", 84],
  ] as const;
  const examples: {
    kind: string;
    state: string;
    move: number;
    target: string;
    width: number;
    units: ReturnType<typeof allUnits>;
    run: ReturnType<typeof arenaSession>["run"];
    cell: ReturnType<typeof comparison>["cells"][number];
    result: ReturnType<typeof arenaResult>;
  }[] = specs.map(([kind, state, move, target, width, recipient]) => {
    const run = arenaSession(state).run;
    const cell = comparison(run, false).cells.find(
      (c) => c.move === move && c.target === target
    )!;
    const u = allUnits(run).find((u) => u.id === (recipient ?? target))!;
    return {
      kind,
      state,
      move,
      target,
      width,
      units:
        kind === "bind"
          ? run.enemies.slice(0, 3)
          : kind === "weaken chance"
          ? run.enemies
          : [u],
      run,
      cell,
      result: arenaResult(run, cell, u.id),
    };
  });
  let session = arenaSession("two");
  for (let i = 0; i < 60; i++) {
    const run = session.run;
    if (!run.active || run.phase !== "planning") break;
    if (run.active.actorId === "B") {
      const u = run.team.find((u) => u.id === "B")!;
      const cell = comparison(run, false).cells.find(
        (c) => c.move === 1 && c.legal && arenaResult(run, c, u.id).gain > 0
      );
      if (cell) {
        examples.push({
          kind: "self healing",
          state: "two",
          move: 1,
          target: cell.target,
          width: 168,
          units: [u],
          run,
          cell,
          result: arenaResult(run, cell, u.id),
        });
        break;
      }
    }
    session = applyCommand(session, {
      kind: "act",
      opportunity: run.active.opportunity,
      order: null,
    }).session;
  }
  if (!examples.some((e) => e.result.gain > 0))
    throw Error("No real healing preview reached");
  return examples;
}

export function CellSheet() {
  const concept = new URLSearchParams(location.search).get("cells") as
    | CellConcept
    | "baseline";
  const examples = cellExamples();
  return (
    <main
      data-tier="immersive"
      className="flex w-max items-start gap-3 bg-room p-3 text-arena text-ink"
    >
      {examples.map((e, i) => (
        <figure
          key={i}
          data-example={i + 1}
          style={{ width: e.width }}
          className="m-0 shrink-0"
        >
          <div
            data-example-cell
            className="flex min-h-11 w-full items-center justify-center border border-edge-strong bg-s1 text-arena leading-none"
          >
            {concept === "baseline" ? (
              <span className="flex w-full flex-col justify-center">
                {e.result.loss || e.result.gain ? (
                  <Health
                    unit={e.units[0]}
                    result={e.result}
                    wide={false}
                    scale={e.units[0].enemy ? Math.max(...e.run.enemies.map((u) => u.max)) : e.units[0].max}
                  />
                ) : null}
                <Effect result={e.result} wide={false} />
              </span>
            ) : (
              <ResultCell
                concept={concept}
                units={e.units}
                cell={e.cell}
                result={e.result}
                enemies={e.run.enemies}
                shared={
                  e.kind === "bind" ||
                  e.kind === "own wind-up" ||
                  e.kind === "weaken chance"
                }
              />
            )}
          </div>
          <figcaption className="mt-2 text-arena leading-tight">
            {e.kind}
            <br />
            {e.result.loss || e.result.gain
              ? `${e.units[0].hp} to ${e.result.after} HP`
              : e.result.lines
                  .filter((l) => !l.startsWith("If slow"))
                  .join(". ")}
          </figcaption>
        </figure>
      ))}
    </main>
  );
}
