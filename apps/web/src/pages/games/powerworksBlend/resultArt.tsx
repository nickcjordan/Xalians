// Tier: immersive. Original result art for the opt-in second cell study.
import React from "react";
import type { Unit } from "@xalians/rules/dungeon";
import { Portrait } from "../powerworksVisuals";
import type { VisualResult } from "./visualResults";
import type { Cell } from "./view";
import { cellMeaning } from "./resultCells";
import { ConsequenceMark, markWords, type MarkEffect } from "./resultMarks";
import { StatusPortrait, type PortraitEffect } from "./statusPortrait";

export const artDirections = ["forecast", "pips2", "creature2", "pips3", "pips4"] as const;
export type ArtDirection = (typeof artDirections)[number];
export const iconPaths = {
  bind: "M9 7a3 3 0 1 1 6 0v2M8 21v-5M16 21v-5M3 10c4-3 14-3 18 0v5c-4 3-14 3-18 0zM2 9l20 7M2 15l20-6",
  slow: "M8 3h8M12 3v3M5 14a7 7 0 1 1 14 0 7 7 0 0 1-14 0M12 9v5l-3 3M2 12h2M1 16h3",
  weaken:
    "M3 20c-1-6 1-13 5-16l-1 9 5-11 1 10 6-8-1 9 3-3v7l-5 4M4 16l5-2 2 4 3-5 6 4",
  stun: "M6 22v-5a6 6 0 0 1 12 0v5M9 18l2 2M11 18l-2 2M14 18l2 2M16 18l-2 2M12 1l2 4 5-1-3 4 1 3-5-2-4 2 1-4-4-3 5-1z",
  corrosion:
    "M3 9h18v3l-4 1 1 4-5-1-2 6H3zM8 1C4 5 5 8 8 8s4-3 0-7M18 1c-3 3-3 5 0 5s3-2 0-5M6 13h1",
  broken:
    "M3 17a9 9 0 0 1 10-13M17 5a9 9 0 0 1 4 12M4 12l-1 5 5-1M15 2l-4 8 5 1-4 10M3 3l18 18",
  charged: "M3 17a9 9 0 1 1 18 0M4 12l-1 5 5-1M14 3l-5 9h5l-3 9",
  heal: "M3 21V9h18v12zM3 16h18M12 13V2M8 6l4-4 4 4M8 13v6M5 16h6",
  protect: "M12 2 21 6v7c0 5-9 9-9 9s-9-4-9-9V6zM12 6v12",
  immune: "M10 3 19 7v7c0 3-6 7-6 7M6 5l-4 7 4 2M2 12h10l-3-3M12 4v13",
  resting: "M5 2h14M5 22h14M6 2v5l10 10v5M18 2v5L8 17v5M8 7h8M9 18h6",
  clear:
    "M4 18c-5-5 6-7 1-12M10 18c-5-5 6-7 1-12M16 18c-5-5 6-7 1-12M2 22 22 2M17 2h5v5",
  none: "M4 12h16M5 7l14 10M19 7 5 17",
  unavailable: "M3 3l18 18M20 12a8 8 0 1 1-8-8 8 8 0 0 1 8 8",
  knockout:
    "M4 8a8 8 0 0 1 16 0v6l-4 2v6H8v-6l-4-2zM7 7l3 3M10 7l-3 3M14 7l3 3M17 7l-3 3M10 18v3M14 18v3",
} as const;
export type ArtIcon = keyof typeof iconPaths;
export function ResultIcon({
  kind,
  chance,
  size = 24,
}: {
  kind: ArtIcon;
  chance?: number;
  size?: number;
}) {
  return (
    <svg
      data-art-icon={kind}
      aria-hidden
      viewBox="0 0 24 24"
      style={{ width: size, height: size }}
      className="shrink-0 overflow-visible text-ink"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {chance !== undefined && (
        <>
          <circle
            cx="12"
            cy="12"
            r="14"
            stroke="var(--color-edge-strong)"
            strokeWidth="2.5"
          />
          <circle
            cx="12"
            cy="12"
            r="14"
            transform="rotate(-90 12 12)"
            pathLength="100"
            strokeDasharray={`${chance} 100`}
            strokeWidth="2.5"
            stroke="var(--color-caution)"
          />
        </>
      )}
      <path d={iconPaths[kind]} />
    </svg>
  );
}

export function ArtFace({
  unit,
  defeated = false,
}: {
  unit: Unit;
  defeated?: boolean;
}) {
  return (
    <span
      className={`block size-full [&_.pw-portrait]:block [&_.pw-portrait]:size-full [&_img]:size-full [&_img]:object-contain [&_svg]:size-full ${
        defeated ? "rotate-[65deg] opacity-35" : ""
      }`}
    >
      <Portrait u={unit} small />
    </span>
  );
}

/** Six HP keeps the 68 HP Guardian within twelve pips and phone rushes at five. */
export const HP_PER_PIP = 6;
function HealthArt({
  direction,
  unit,
  result,
  scale,
  large,
  roomy,
  chip = true,
}: {
  direction: ArtDirection;
  unit: Unit;
  result: VisualResult;
  scale: number;
  large: boolean;
  roomy: boolean;
  /** The loose fragment under the row; off where a portrait takes that space. */
  chip?: boolean;
}) {
  const id = React.useId();
  const before = (unit.hp / scale) * 132,
    after = (result.after / scale) * 132;
  const dead = result.after <= 0;
  return (
    <svg
      data-health-art={direction}
      aria-hidden
      viewBox="0 0 160 52"
      preserveAspectRatio={roomy ? "xMidYMid meet" : "none"}
      className="block w-full overflow-visible"
      style={{ height: large || roomy ? 52 : 28 }}
    >
      <path
        d="M3 18C-1 10 8 7 12 13c4-6 13-3 9 5l-9 10z"
        fill="var(--color-ink-2)"
      />
      {direction === "pips2" || direction === "pips3" ? (
        Array.from({ length: Math.ceil(unit.max / HP_PER_PIP) }, (_, i) => {
          const count = Math.ceil(unit.max / HP_PER_PIP),
            groupGaps = Math.floor((count - 1) / 4) * 6,
            w = Math.min(22, (126 - groupGaps) / count - 3),
            x = 28 + i * (w + 3) + Math.floor(i / 4) * 6;
          const kept = Math.max(
            0,
            Math.min(1, (result.after - i * HP_PER_PIP) / HP_PER_PIP)
          );
          const was = Math.max(
            0,
            Math.min(1, (unit.hp - i * HP_PER_PIP) / HP_PER_PIP)
          );
          return (
            <g key={i} data-chunky-pip={kept < was ? "broken" : "kept"}>
              <rect
                x={x}
                y="10"
                width={w}
                height="22"
                fill="none"
                stroke="var(--color-edge-strong)"
                strokeWidth="1.5"
              />
              {kept > 0 && (
                <rect
                  x={x}
                  y="10"
                  width={w * kept}
                  height="22"
                  fill="var(--color-ink)"
                />
              )}
              {kept < was && direction === "pips3" && (
                <g data-detached-chip>
                  {/* The fill stays exact; a separated fragment has a phone-visible minimum. */}
                  <path d={`M${x + w * kept} 10l-3 6 3 5-3 6 3 5`}
                    fill="none" stroke="var(--color-glass)" strokeWidth="2.5" />
                  {chip && <path d={`M0 0l${Math.max(12, w * (was - kept))} 2-2 12-5-3-3 4-3-8z`}
                    fill="var(--color-ink-2)"
                    stroke="var(--color-glass)" strokeWidth="1.5"
                    transform={`translate(${x + w * kept + 4} 36) rotate(18)`} />}
                </g>
              )}
              {kept < was && direction !== "pips3" && (
                <>
                  <path
                    d={`M${x + w * kept + 1} 14L${x + w * was} 17L${
                      x + w * was - 1
                    } 30L${x + w * kept + (w * (was - kept)) / 2} 26L${
                      x + w * kept + 1
                    } 31Z`}
                    fill="var(--color-ink-2)"
                    transform={`translate(1 ${
                      dead ? 8 : 4
                    }) rotate(12 ${x} 20)`}
                  />
                  <path
                    d={`M${x + 1} 35l${w / 2 - 1} -4 ${w / 2 - 1} 5`}
                    stroke="var(--color-ink-2)"
                    strokeWidth="2"
                  />
                </>
              )}
            </g>
          );
        })
      ) : (
        <>
          <path
            d="M28 10h132v22H28z"
            fill="none"
            stroke="var(--color-edge-strong)"
            strokeWidth="1.5"
          />
          <defs>
            <clipPath id={id}>
              <rect x="28" y="9" width={Math.max(0, after)} height="25" />
            </clipPath>
          </defs>
          <path
            d={`M28 10h${after}l-4 7 4 4-5 5 4 6H28z`}
            clipPath={`url(#${id})`}
            fill="var(--color-ink)"
          />
          {before > after && (
            <g data-torn-loss fill="var(--color-ink-2)">
              <path
                d={`M${30 + after} 16L${28 + before} 18L${26 + before} 35L${
                  28 + (after + before) / 2
                } 30L${30 + after} 36Z`}
                transform={`translate(0 ${dead ? 8 : 4}) rotate(5 ${
                  30 + after
                } 23)`}
              />
              {before - after > 12 && (
                <path
                  d={`M${32 + after} 36l8 2-3 7zM${24 + before} 36l4 6-7 2z`}
                />
              )}
            </g>
          )}
        </>
      )}
      {dead && (
        <g transform="translate(65 0) scale(1.4)">
          <path
            d={iconPaths.knockout}
            stroke="var(--color-caution)"
            fill="var(--color-glass)"
            strokeWidth="1.5"
          />
        </g>
      )}
    </svg>
  );
}

// Labels are filled in only after the isolated icon legend test.
export const iconLabels: Partial<Record<ArtIcon, string>> = {
  bind: "Bind",
  slow: "Slow",
  weaken: "Weaken",
  stun: "Stun",
  corrosion: "Corrode",
  broken: "Stop",
  charged: "Charging",
  heal: "Heal",
  immune: "Immune",
  clear: "Clear",
  none: "Unharmed",
  resting: "Resting",
};
function Badge({
  kind,
  chance,
  compact = false,
  label,
  revised = false,
}: {
  kind: ArtIcon;
  chance?: number;
  compact?: boolean;
  label?: string;
  revised?: boolean;
}) {
  const newMark = revised && kind in markWords ? kind as MarkEffect : null;
  const word = newMark ? (label === "Charging" ? label : markWords[newMark]) : label || iconLabels[kind];
  return (
    <span
      data-art-effect={kind}
      className={`inline-flex items-center justify-center ${
        compact ? "gap-1" : "gap-2"
      }`}
    >
      {newMark ? <ConsequenceMark effect={newMark} chance={chance} size={compact ? 20 : 28} /> :
        <ResultIcon kind={kind} chance={chance} size={compact ? 20 : 28} />}
      <span className="flex flex-col items-start gap-0.5 text-arena leading-none">
        {word && <span>{word}</span>}
        {chance !== undefined && <span className="font-data">{chance}%</span>}
      </span>
    </span>
  );
}

/** The enemy upended under the skull: the lethal result. */
export function Knockout({ unit }: { unit: Unit }) {
  return (
    <span data-creature-knockout className="relative block size-16 shrink-0 [@media(max-height:820px)]:size-11">
      <span className="block size-full rotate-180 opacity-75 [&_.pw-portrait]:block [&_.pw-portrait]:size-full [&_img]:size-full [&_img]:object-contain [&_svg]:size-full">
        <Portrait u={unit} small />
      </span>
      <svg aria-hidden viewBox="0 0 44 44" className="absolute inset-0 size-full overflow-visible" fill="none" stroke="var(--color-ink)" strokeWidth="2" strokeLinecap="round">
        <path d="M5 28a19 19 0 1 1 34 0M8 34l4 4h7m6 0h7l4-4" stroke="var(--color-ink-2)" />
        <path d="M19 40l3-4 3 4" />
        <g transform="translate(28 0) scale(.7)">
          <path d={iconPaths.knockout} fill="var(--color-glass)" stroke="var(--color-glass)" strokeWidth="6" />
          <path d={iconPaths.knockout} fill="var(--color-glass)" stroke="var(--color-ink)" strokeWidth="2" />
        </g>
      </svg>
    </span>
  );
}

/** Which of the living enemies one aim reaches, in column order. */
function Reach({ enemies, reach, large, compact = false }: { enemies: Unit[]; reach: string[]; large: boolean; compact?: boolean }) {
  if (!reach.length) return null;
  return (
    <span
      data-art-reach
      className={`flex items-center justify-center ${
        large
          ? "gap-px border-b border-ink-2"
          : compact
          ? "gap-px"
          : "gap-1 border-x border-b border-ink-2 px-1 pb-0.5"
      }`}
    >
      {enemies.map((e) => (
        <span
          key={e.id}
          data-affected-unit={reach.includes(e.id) ? e.id : undefined}
          className={`relative flex items-center justify-center ${
            reach.includes(e.id)
              ? !large
                ? "bg-ink"
                : "opacity-100"
              : !large
              ? "border border-ink-2"
              : "opacity-20"
          }`}
          style={{
            width: large ? 38 : compact ? 6 : 8,
            height: large ? 40 : compact ? 6 : 8,
          }}
        >
          {large && <ArtFace unit={e} />}
          {large && reach.includes(e.id) && (
            <span className="absolute -bottom-3 bg-glass text-arena">
              {e.id}
            </span>
          )}
        </span>
      ))}
    </span>
  );
}

export function ArtCell({
  direction,
  units,
  result,
  enemies,
  cell,
  actor,
  large = false,
  roomy = false,
}: {
  direction: ArtDirection;
  units: Unit[];
  result: VisualResult;
  enemies: Unit[];
  cell?: Cell;
  actor?: Unit;
  large?: boolean;
  roomy?: boolean;
}) {
  const u = units[0],
    m = cellMeaning(result),
    health = result.loss > 0 || result.gain > 0;
  const scale = u.enemy ? Math.max(...enemies.map((e) => e.max)) : u.max;
  const status: ArtIcon | undefined =
    m.status === "Bind"
      ? "bind"
      : m.status === "Slow"
      ? "slow"
      : m.status === "Weaken"
      ? "weaken"
      : m.status === "Stun"
      ? "stun"
      : m.status.toLowerCase().includes("corrod")
      ? "corrosion"
      : undefined;
  const lines = result.lines.join(" ");
  const charge = m.windup
    ? undefined
    : m.charge === "Charge stays"
    ? "charged"
    : /Blocks this|Breaks charge/.test(lines)
    ? "broken"
    : undefined;
  const stop = cell?.projection
    ? Math.round(
        cell.projection.branches.reduce((n, b) => {
          const r = b.recipients.find((r) => r.id === u.id);
          return (
            n +
            (r && (r.after === 0 || r.chargeAfter === null) ? b.probability : 0)
          );
        }, 0) * 100
      )
    : 100;
  const special: ArtIcon | undefined = m.windup
    ? "charged"
    : m.protect
    ? "protect"
    : /Clears/.test(lines)
    ? "clear"
    : /resting/.test(lines)
    ? "resting"
    : (cell && !cell.legal) ||
      /Unavailable|Cannot|can't|Preview limit/i.test(lines)
    ? "unavailable"
    : !health && m.chance === null
    ? "none"
    : undefined;
  const restingActor = direction === "pips4" && (special === "resting" || special === "unavailable") && actor;
  const subject = (m.windup || restingActor) && actor ? actor : u;
  const creature = direction === "creature2" || !u.enemy || m.windup || !!restingActor;
  const amount = result.loss ? `−${result.loss}` : `+${result.gain}`;
  const knockout = (direction === "pips3" || direction === "pips4") && u.enemy && result.loss > 0 && result.after === 0;
  const portraitEffect: PortraitEffect | undefined = direction === "pips4" && u.enemy && !creature && !knockout && m.chance !== 0
    ? charge === "broken" ? "broken" : (status as PortraitEffect | undefined) ?? charge
    : undefined;
  // In a small grid cell the reach marks join the odds beside the portrait, so the picture keeps the row height.
  const compactReach = !!portraitEffect && !large;
  const hitAndStatus = !!portraitEffect && health && !large && !roomy;
  return (
    <span
      data-art-cell={direction}
      className={`pointer-events-none relative flex w-full min-w-0 items-center justify-center ${portraitEffect && !large ? "" : "gap-1 px-1"} text-ink text-arena leading-none ${
        !large && roomy && health && portraitEffect ? "flex-row" : !large && (creature || roomy) ? "flex-row flex-wrap" : "flex-col"
      }`}
      style={{ minHeight: large ? 110 : 44 }}
    >
      {knockout && <Knockout unit={u} />}
      {creature && !knockout && (
        <span
          className="relative block shrink-0"
          style={{
            width: large ? 76 : 40,
            height: large ? 76 : 40,
            marginRight: !large && health ? 16 : 0,
          }}
        >
          <ArtFace unit={subject} defeated={health && result.after === 0} />
          {health && (
            <svg
              aria-hidden
              viewBox="0 0 80 80"
              className="absolute inset-0 size-full overflow-visible -rotate-90"
              fill="none"
              strokeWidth="6"
            >
              <circle
                cx="40"
                cy="40"
                r="36"
                stroke="var(--color-edge-strong)"
              />
              <circle
                cx="40"
                cy="40"
                r="36"
                pathLength="100"
                stroke="var(--color-ink)"
                strokeDasharray={`${(100 * result.after) / u.max} 100`}
              />
              <circle
                cx="40"
                cy="40"
                r="36"
                pathLength="100"
                stroke="var(--color-caution)"
                strokeDasharray={`${(100 * result.loss) / u.max} 100`}
                strokeDashoffset={(-100 * result.after) / u.max}
                strokeWidth="3"
              />
              {result.gain > 0 && (
                <circle
                  cx="40"
                  cy="40"
                  r="36"
                  pathLength="100"
                  stroke="var(--color-caution)"
                  strokeDasharray={`${(100 * result.gain) / u.max} 100`}
                  strokeDashoffset={(-100 * u.hp) / u.max}
                />
              )}
            </svg>
          )}
          {result.loss > 0 && (
            <svg
              aria-hidden
              viewBox="0 0 80 80"
              className="absolute inset-0 size-full"
              stroke="var(--color-ink)"
              strokeWidth="3"
              fill="none"
            >
              <path
                d={`M${40 - Math.min(34, result.loss * 3)} ${
                  40 + Math.min(34, result.loss * 3)
                }L${40 + Math.min(34, result.loss * 3)} ${
                  40 - Math.min(34, result.loss * 3)
                }M${44 - Math.min(30, result.loss * 3)} ${
                  44 + Math.min(30, result.loss * 3)
                }L${44 + Math.min(30, result.loss * 3)} ${
                  44 - Math.min(30, result.loss * 3)
                }`}
              />
            </svg>
          )}
          {health && result.after === 0 && (
            <span className="absolute inset-0 flex items-center justify-center">
              <ResultIcon kind="knockout" size={large ? 32 : 24} />
            </span>
          )}
          {!large && health && (
            <span className="absolute bottom-0 -right-4 bg-glass font-data text-arena">
              {amount}
            </span>
          )}
          {(large ||
            enemies.filter((e) => e.species === subject.species).length > 1 ||
            !subject.enemy) && (
            <span className="absolute bottom-0 left-1/2 -translate-x-1/2 whitespace-nowrap bg-glass px-1 font-legend">
              {subject.enemy
                ? subject.id
                : { Vo: "Volt", Ve: "Vesper", H: "Hippo", B: "Bio" }[
                    subject.id
                  ] ?? subject.name}
            </span>
          )}
        </span>
      )}
      {health && !creature && !knockout && (
        <span
          className={
            hitAndStatus ? "relative block w-full px-1" : roomy ? "relative block min-w-0 shrink-0" : "relative block w-full"
          }
          style={
            roomy && portraitEffect && !large ? { width: "min(160px, calc(100% - 92px))", flexShrink: 0 } : roomy ? { width: 160, maxWidth: "100%", flexShrink: 0 } : undefined
          }
        >
          <HealthArt
            direction={direction === "pips4" ? "pips3" : direction}
            unit={u}
            result={result}
            scale={scale}
            large={large}
            roomy={roomy}
            chip={!hitAndStatus}
          />
          {!large && (
            <span className={`absolute ${hitAndStatus ? "-bottom-1" : "bottom-0"} right-0 bg-glass px-0.5 font-data text-arena`}>
              {amount}
            </span>
          )}
        </span>
      )}
      {health && large && !knockout && (
        <span className="font-data text-arena">{amount}</span>
      )}
      {portraitEffect && (
        <span className={hitAndStatus ? "-mt-2.5 flex" : "flex"}>
          <StatusPortrait
            unit={u}
            effect={portraitEffect}
            size={large ? 112 : undefined}
            small={hitAndStatus}
            chance={
              portraitEffect === "broken"
                ? stop < 100
                  ? m.chance ?? stop
                  : undefined
                : status
                ? m.chance ?? undefined
                : undefined
            }
          >
            {compactReach && <Reach enemies={enemies} reach={result.reach} large={false} compact />}
          </StatusPortrait>
        </span>
      )}
      <span
        className={`flex flex-wrap items-center justify-center ${
          !large && (creature || roomy) ? "w-auto" : "w-full"
        } ${large ? "gap-3" : "gap-1.5"}`}
      >
        {result.gain > 0 && <Badge kind="heal" compact={!large} />}
        {status && charge !== "broken" && !portraitEffect && (
          <Badge
            kind={status}
            chance={m.chance ?? undefined}
            compact={!large}
            revised={direction === "pips3" || direction === "pips4"}
          />
        )}
        {m.chance === 0 && <Badge kind="immune" compact={!large} />}
        {charge && !portraitEffect && (
          <Badge
            kind={charge}
            label={charge === "charged" ? "Stays" : undefined}
            chance={
              charge === "broken" && stop < 100 ? m.chance ?? stop : undefined
            }
            compact={!large}
            revised={direction === "pips3" || direction === "pips4"}
          />
        )}
        {special && <Badge kind={special} label={special === "charged" ? "Charging" : undefined} revised={direction === "pips3" || direction === "pips4"} compact={!large} />}
      </span>
      {!compactReach && <Reach enemies={enemies} reach={result.reach} large={large} />}
    </span>
  );
}
