// Tier: immersive. Experimental direct result visuals, enabled only by results=visual.
import React from "react";
import { type Unit } from "@xalians/rules/dungeon";
import { Portrait } from "../powerworksVisuals";
import { displayHP } from "./view";
import type { PlaybackFrame } from "./playback";

export const visualResultsEnabled = () =>
  new URLSearchParams(location.search).get("results") === "visual";

export function visualLayout(): "a" | "b" | "c" | null {
  const value = new URLSearchParams(location.search).get("layout");
  return visualResultsEnabled() &&
    (value === "a" || value === "b" || value === "c")
    ? value
    : null;
}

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
  prominent = false,
  wide = false,
  compact = false,
  values = false,
}: {
  unit: Unit;
  result: VisualResult;
  prominent?: boolean;
  wide?: boolean;
  compact?: boolean;
  values?: boolean;
}) {
  const remaining = result.after;
  return (
    <span
      data-result-health={unit.id}
      role="img"
      aria-label={`${displayHP(unit.hp)} HP, ${displayHP(
        result.loss
      )} lost, ${displayHP(result.after)} left`}
      className={`relative block w-full border border-ink-2 bg-glass ${
        prominent ? (compact ? "h-4" : wide ? "h-10" : "h-8") : "mt-0.5 h-1.5"
      }`}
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
      {values && (
        <>
          <b
            data-bar-value
            style={{
              left: `clamp(9px,${
                (50 * remaining) / unit.max
              }%,calc(100% - 9px))`,
            }}
            className={`absolute -translate-x-1/2 whitespace-nowrap bg-glass/95 px-0.5 font-data text-arena text-ink leading-none ${
              compact ? "top-1/2 -translate-y-1/2" : "bottom-0"
            }`}
          >
            {displayHP(result.after)}
          </b>
          {!compact && (result.loss > 0 || result.gain > 0) && (
            <b
              data-bar-change
              style={{
                left: `clamp(12px,${
                  (100 * (unit.hp - result.loss / 2)) / unit.max
                }%,calc(100% - 12px))`,
              }}
              className="absolute top-0 -translate-x-1/2 whitespace-nowrap bg-glass/95 px-0.5 font-data text-arena text-ink leading-none"
            >
              {result.loss > 0
                ? `\u2212${displayHP(result.loss)}`
                : `+${displayHP(result.gain)}`}
              <span
                aria-hidden
                className="absolute left-1/2 top-full h-1.5 border-l border-ink"
              />
            </b>
          )}
        </>
      )}
    </span>
  );
}

/** Short conditional words explain interruption without a status-icon key. */
export function WindupResult({ unit, lines }: { unit: Unit; lines: string[] }) {
  if (unit.charge === null) return null;
  const breaks = lines.includes("Breaks charge if effect lands");
  const blocks = lines.some((l) => l.startsWith("Blocks this"));
  const blockedEffect = lines.find((l) => l.startsWith("Blocks this"));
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
      {breaks
        ? "Breaks charge if lands"
        : blockedEffect!.replace(/^Blocks this /, "Stops ")}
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
      {!shared && (result.loss > 0 || result.gain > 0) && (
        <ResultHealth
          unit={unit}
          result={result}
          prominent
          values={result.loss > 0 || result.gain > 0}
        />
      )}
      {result.lines.includes("Defeat") && (
        <b className="block text-small">Defeat</b>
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
