// Development-only large art boards, rendered before the game integration.
import React from "react";
import { artExamples } from "./artExamples";
import {
  ArtCell,
  ArtFace,
  ResultIcon,
  iconPaths,
  type ArtDirection,
  type ArtIcon,
} from "../../src/pages/games/powerworksBlend/resultArt";

export function ArtBoard() {
  const q = new URLSearchParams(location.search);
  if (q.get("state") === "icons")
    return (
      <main
        data-tier="immersive"
        className="grid w-max grid-cols-5 gap-6 bg-glass p-8 text-ink"
      >
        {Object.keys(iconPaths).map((kind, i) => (
          <figure
            key={kind}
            className="m-0 flex w-28 flex-col items-center gap-5 border-b border-edge-strong py-4"
          >
            <span className="text-arena">{i + 1}</span>
            <ResultIcon kind={kind as ArtIcon} size={48} />
            <ResultIcon kind={kind as ArtIcon} size={20} />
          </figure>
        ))}
      </main>
    );
  const direction = q.get("cells") as ArtDirection;
  return (
    <main data-tier="immersive" className="w-max bg-glass p-6 text-ink">
      <h1 className="mb-6 font-legend text-heading">
        {direction === "forecast"
          ? "Forecast"
          : direction === "pips2"
          ? "Chunky pips"
          : "The creature takes it"}
      </h1>
      {direction === "pips2" && (
        <p className="mb-5 text-arena text-ink-2">
          6 HP per pip, fixed for every enemy. Five pips for the rush enemy;
          twelve for the 68 HP Guardian.
        </p>
      )}
      <div className="grid grid-cols-5 gap-5">
        {artExamples().map((e, i) => (
          <figure
            data-example={i + 1}
            key={i}
            style={{ width: 170 }}
            className="m-0"
          >
            <div
              data-example-cell
              className="flex h-44 flex-col items-center justify-center border-b border-edge-strong bg-glass"
            >
              {direction !== "creature2" &&
                e.units[0].enemy &&
                !e.result.lines.includes("Wind up now; no hit") && (
                  <span className="mb-2 flex items-center gap-2">
                    <span className="block size-9">
                      <ArtFace unit={e.units[0]} />
                    </span>
                    <span className="font-legend text-arena">
                      {e.units[0].species} {e.units[0].id}
                    </span>
                  </span>
                )}
              <ArtCell
                direction={direction}
                units={e.units}
                enemies={e.run.enemies}
                result={e.result}
                cell={e.cell}
                actor={e.run.team.find((u) => u.id === e.run.active?.actorId)}
                large
              />
            </div>
            <figcaption className="mt-3 text-arena text-ink-2">
              {i + 1}. {e.kind}
            </figcaption>
          </figure>
        ))}
      </div>
    </main>
  );
}
