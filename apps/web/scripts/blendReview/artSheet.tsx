// Development-only native-scale result inventory, using the exact game renderer.
import React from "react";
import { artExamples } from "./artExamples";
import {
  ArtCell,
  ArtFace,
  type ArtDirection,
} from "../../src/pages/games/powerworksBlend/resultArt";

export function ArtSheet() {
  const direction = new URLSearchParams(location.search).get(
    "cells"
  ) as ArtDirection;
  return (
    <main
      data-tier="immersive"
      className="grid w-max grid-cols-5 items-start gap-4 bg-glass p-4 text-ink"
    >
      {(direction === "pips2" || direction === "pips3" || direction === "pips4") && (
        <p className="col-span-full text-arena text-ink-2">
          6 HP per pip, fixed for every enemy. Partial fill is partial health.
        </p>
      )}
      {artExamples().map((e, i) => (
        <figure
          data-example={i + 1}
          key={i}
          className="m-0 flex w-44 flex-col items-center"
        >
          <div
            data-example-cell
            className="flex min-h-14 flex-col items-center justify-center bg-glass"
            style={{
              width: e.kind === "defeat" ? 166 : e.units[0].enemy ? 84 : 168,
            }}
          >
            {direction !== "creature2" && e.units[0].enemy && (
              <span className="flex h-5 items-center justify-center gap-1 font-legend text-arena">
                <span className="block size-4">
                  <ArtFace unit={e.units[0]} />
                </span>
                {e.units[0].species === "discharge"
                  ? "Discharge"
                  : e.units[0].species[0].toUpperCase() +
                    e.units[0].species.slice(1)}
                {e.run.enemies.filter((u) => u.species === e.units[0].species)
                  .length > 1
                  ? ` ${e.units[0].id}`
                  : ""}
              </span>
            )}
            <ArtCell
              roomy={e.kind === "defeat" || !e.units[0].enemy}
              direction={direction}
              units={e.units}
              result={e.result}
              enemies={e.run.enemies}
              cell={e.cell}
              actor={e.run.team.find((u) => u.id === e.run.active?.actorId)}
            />
          </div>
          <figcaption className="mt-3 w-full text-arena leading-tight">
            {i + 1}. {e.kind}
            <br />
            {e.result.lines.join(". ")}
          </figcaption>
        </figure>
      ))}
    </main>
  );
}
