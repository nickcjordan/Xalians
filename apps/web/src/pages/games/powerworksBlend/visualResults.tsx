// Tier: immersive. Experimental direct result visuals, enabled only by results=visual.
import React from "react";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import { Portrait } from "../powerworksVisuals";
import { displayHP } from "./view";
import type { PlaybackFrame } from "./playback";

export const visualResultsEnabled = () =>
  new URLSearchParams(location.search).get("results") === "visual";

export type VisualResult = {
  lines: string[];
  loss: number;
  gain: number;
  after: number;
  reach: string[];
};

/** The remaining fill and the cut share a single maximum-health scale. */
export function ResultHealth({
  unit,
  result,
}: {
  unit: Unit;
  result: VisualResult;
}) {
  const remaining = Math.max(0, unit.hp - result.loss);
  return (
    <span
      data-result-health={unit.id}
      role="img"
      aria-label={`${displayHP(unit.hp)} HP, ${displayHP(
        result.loss
      )} lost, ${displayHP(result.after)} left`}
      className="relative mt-0.5 block h-1.5 w-full border border-ink-2 bg-glass"
    >
      <span
        className="absolute inset-y-0 left-0 bg-ink"
        style={{ width: `${(100 * remaining) / unit.max}%` }}
      />
      {result.loss > 0 && (
        <span
          data-health-cut
          className="absolute inset-y-0"
          style={{
            left: `${(100 * remaining) / unit.max}%`,
            width: `${(100 * Math.min(unit.hp, result.loss)) / unit.max}%`,
            background:
              "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink) 2px 4px)",
          }}
        />
      )}
    </span>
  );
}

/** A named wind-up remains readable when crossed out. No arbitrary status icon key. */
export function WindupResult({ unit, lines }: { unit: Unit; lines: string[] }) {
  if (unit.charge === null) return null;
  const breaks = lines.includes("Breaks charge if effect lands");
  const blocks = lines.some((l) => l.startsWith("Blocks this"));
  if (!breaks && !blocks && !lines.includes("Charge stays")) return null;
  // An unchanged name did not tell cold readers whether damage preserves charge.
  if (!breaks && !blocks)
    return (
      <span data-windup-result="intact" className="block">
        Charge stays
      </span>
    );
  return (
    <span
      data-windup-result={breaks ? "broken" : blocks ? "blocked" : "intact"}
      className="block leading-none"
    >
      {(breaks || blocks) && <span className="block">If lands:</span>}
      <span
        className={`block border-b border-dashed border-ink-2 ${
          breaks || blocks ? "line-through decoration-2" : ""
        }`}
      >
        {moveAt(unit, unit.chargeMove).name}
      </span>
    </span>
  );
}

export function ResultWords({
  unit,
  result,
  enemies,
  shared = false,
  omitTiming = false,
}: {
  unit: Unit;
  result: VisualResult;
  enemies: Unit[];
  shared?: boolean;
  omitTiming?: boolean;
}) {
  const range = result.lines
    .find((l) => l.includes(" HP loss"))
    ?.replace(" HP loss", "");
  const words = result.lines.filter(
    (l) =>
      !(/^\d/.test(l) && l.endsWith(" HP loss")) &&
      !/^\d+(\.\d+)? left$/.test(l) &&
      l !== "Defeat" &&
      !l.startsWith("If slow") &&
      !l.includes(" each") &&
      !["Charge stays", "Breaks charge if effect lands"].includes(l) &&
      !(unit.charge !== null && l.startsWith("Blocks this")) &&
      !(
        omitTiming &&
        ["Wind up now; no hit", "Release next own turn"].includes(l)
      )
  );
  return (
    <>
      {!shared && <ResultHealth unit={unit} result={result} />}
      {result.loss > 0 && (
        <span
          data-exact-result
          className="block text-arena text-ink-2 leading-none"
        >
          <span className="block">−{range} HP</span>
          <span
            className={`block ${
              result.lines.includes("Defeat") ? "font-bold text-ink" : ""
            }`}
          >
            {result.lines.includes("Defeat")
              ? "Defeat"
              : `${displayHP(result.after)} left`}
          </span>
        </span>
      )}
      {result.reach.length > 0 && (
        <>
          <span className="block">
            {result.lines.find((l) => l.includes(" each"))?.split(" each")[0]}{" "}
            each
          </span>
          <span
            data-result-reach
            className="flex w-full items-end justify-center gap-px"
          >
            {result.reach.map((id) => (
              <span
                key={id}
                className="relative block h-5 min-w-0 flex-1 bg-ink/80"
              >
                <span className="block h-full [&_.pw-portrait]:block [&_.pw-portrait]:h-full [&_.pw-portrait]:w-full [&_img]:h-full [&_img]:w-full [&_img]:object-contain [&_svg]:h-full [&_svg]:w-full">
                  <Portrait u={enemies.find((u) => u.id === id)!} small />
                </span>
                {enemies.filter(
                  (u) =>
                    u.hp > 0 &&
                    u.species === enemies.find((u) => u.id === id)!.species
                ).length > 1 && (
                  <b className="absolute inset-x-0 bottom-0 bg-ink text-glass text-arena leading-none">
                    {id}
                  </b>
                )}
              </span>
            ))}
          </span>
        </>
      )}
      {words.map((l) => (
        <span key={l} className="block">
          {l.replace(" if bind lands", "")}
        </span>
      ))}
      <WindupResult unit={unit} lines={result.lines} />
    </>
  );
}

/** Only observed events enter this caption. Detailed narration stays in Record. */
export function observedCaption(frame: PlaybackFrame): string {
  const event =
    frame.events.find((f) => f.event?.moveName)?.event ?? frame.event;
  const actor = [...frame.team, ...frame.enemies].find(
    (u) => u.id === event?.actorId
  );
  if (event?.moveName)
    return `${
      actor?.enemy ? `${actor.name} ${actor.id}` : actor?.name ?? "Creature"
    }: ${event.moveName}.`;
  if (event?.kind === "tick") return "Conditions take effect.";
  return frame.impactText.split(/(?<=[.!?])\s/)[0];
}
