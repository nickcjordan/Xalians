// Tier: immersive. Five opt-in result studies inside the unchanged layout A frame.
import React from "react";
import { Heart, Shield, X, ArrowRight, Ban } from "lucide-react";
import type { Unit } from "@xalians/rules/dungeon";
import { Portrait } from "../powerworksVisuals";
import { displayHP, type Cell } from "./view";
import type { VisualResult } from "./visualResults";
import { ArtCell, type ArtDirection } from "./resultArt";

export const cellConcepts = [
  "plate",
  "creature",
  "pips",
  "impact",
  "own",
] as const;
export type CellConcept =
  | (typeof cellConcepts)[number]
  | Extract<ArtDirection, "forecast" | "pips2" | "pips3" | "pips4">;
export function cellConcept(): CellConcept | null {
  const q = new URLSearchParams(location.search);
  const value = q.get("cells");
  return q.get("results") === "visual" &&
    q.get("layout") === "a" &&
    [...cellConcepts, "forecast", "pips2", "pips3", "pips4"].includes(value as CellConcept)
    ? (value as CellConcept)
    : null;
}

const name = (u: Unit) =>
  u.enemy
    ? `${u.species[0].toUpperCase()}${u.species.slice(1)} ${u.id}`
    : { Vo: "Volt", Ve: "Vesper", H: "Hippo", B: "Bio" }[u.id] ?? u.name;

/** Words remain wherever the shape alone would require a status legend. */
export function cellMeaning(result: VisualResult) {
  const chanceLine = result.lines.find((l) => /^\d+%/.test(l));
  const chance = chanceLine ? Number(chanceLine.match(/^\d+/)![0]) : null;
  const blocking = result.lines.find((l) => l.startsWith("Blocks this"));
  const windup = result.lines.includes("Wind up now; no hit");
  const defeat = result.lines.includes("Defeat");
  const status = chanceLine?.includes(" bind")
    ? "Bind"
    : chanceLine?.includes(" each")
    ? "Slow"
    : chanceLine?.includes("weaker")
    ? "Weaken"
    : chanceLine?.includes("stun")
    ? "Stun"
    : chanceLine?.replace(/^\d+%\s*/, "") ?? "";
  const consequence = blocking
    ? blocking.replace(/^Blocks this /, "Stops ").replace(/ if .+$/, "")
    : status === "Bind"
    ? "Blocks closing"
    : status === "Slow"
    ? "Delays turn"
    : status === "Weaken"
    ? "Harm halved"
    : status === "Stun"
    ? "Skips turn"
    : "";
  const other = result.lines.filter(
    (l) =>
      !/^\d/.test(l) &&
      l !== "Defeat" &&
      !l.startsWith("If slow") &&
      !l.startsWith("Blocks") &&
      ![
        "Charge stays",
        "Breaks charge if effect lands",
        "Wind up now; no hit",
        "Release next own turn",
      ].includes(l) &&
      !l.startsWith("Restores") &&
      !l.startsWith("Protects")
  );
  const protect = result.lines.some((l) => l.startsWith("Protects"));
  return {
    chance,
    status,
    consequence,
    windup,
    defeat,
    protect,
    other,
    charge: result.lines.includes("Charge stays")
      ? "Charge stays"
      : result.lines.includes("Breaks charge if effect lands")
      ? "May stop charge"
      : "",
  };
}

function Face({
  unit,
  defeated = false,
  mini = false,
}: {
  unit: Unit;
  defeated?: boolean;
  mini?: boolean;
}) {
  return (
    <span
      className={`relative block ${
        mini ? "h-5 w-5" : "h-6 w-8"
      } shrink-0 [&_.pw-portrait]:block [&_.pw-portrait]:size-full [&_img]:size-full [&_img]:object-contain [&_svg]:size-full ${
        defeated ? "-rotate-12 opacity-50" : ""
      }`}
    >
      <Portrait u={unit} small />
      {defeated && <X className="absolute inset-0 m-auto size-6 text-ink" />}
    </span>
  );
}

/** One pip is one HP. SVG keeps subpixel segments inside narrow, high-HP cells. */
function Pips({ unit, result }: { unit: Unit; result: VisualResult }) {
  const id = React.useId();
  const extent = Math.max(unit.hp, result.after);
  const count = Math.ceil(extent);
  return (
    <svg
      data-health-pips
      role="img"
      aria-label="Each pip is 1 HP; slashes are lost, taller bright pips are gained"
      viewBox={`0 0 ${count * 8} 12`}
      preserveAspectRatio="none"
      className="mx-auto block h-2 w-full min-w-0"
      style={{ maxWidth: count * 7 }}
    >
      {Array.from({ length: count }, (_, i) => {
        const capacity = Math.min(1, extent - i),
          left = Math.max(0, Math.min(capacity, result.after - i));
        const gained = Math.max(
          0,
          left - Math.max(0, Math.min(capacity, unit.hp - i))
        );
        const x = i * 8 + 0.5,
          y = gained > 0 ? 0.5 : 4.5,
          width = 7 * capacity,
          height = gained > 0 ? 11 : 7;
        const kept = (width * left) / capacity,
          clip = `${id}-${i}`;
        return (
          <g
            key={i}
            data-health-pip={
              gained > 0 ? "gained" : left < capacity ? "lost" : "kept"
            }
          >
            <defs>
              <clipPath id={clip}>
                <rect x={x} y={y} width={width} height={height} />
              </clipPath>
            </defs>
            <rect
              x={x}
              y={y}
              width={width}
              height={height}
              fill="none"
              stroke={gained > 0 ? "var(--color-ink)" : "var(--color-ink-2)"}
              strokeWidth="1"
            />
            <rect
              x={x}
              y={y}
              width={kept}
              height={height}
              fill={gained > 0 ? "var(--color-ink)" : "var(--color-ink-2)"}
            />
            {left < capacity && (
              <path
                clipPath={`url(#${clip})`}
                d={`M${x + kept} ${y + height}L${x + width} ${y}`}
                fill="none"
                stroke="var(--color-ink-2)"
                strokeWidth="1"
              />
            )}
          </g>
        );
      })}
    </svg>
  );
}

function Bar({
  unit,
  after,
  before = unit.hp,
  short = false,
}: {
  unit: Unit;
  after: number;
  before?: number;
  short?: boolean;
}) {
  return (
    <span className="relative block h-4 w-full overflow-hidden border border-ink-2 bg-s1">
      <span
        className="absolute inset-y-0 left-0 bg-ink-2"
        style={{ width: `${(100 * after) / unit.max}%` }}
      />
      {before > after && (
        <span
          data-drained
          className="absolute inset-y-0 border-b-2 border-dotted border-ink-2"
          style={{
            left: `${(100 * after) / unit.max}%`,
            width: `${(100 * (before - after)) / unit.max}%`,
          }}
        />
      )}
      <b className="absolute inset-0 flex items-center justify-center text-center font-data text-arena leading-none text-ink">
        <span className="whitespace-nowrap bg-glass/95">
          {displayHP(after)}
          {short ? "" : " HP"}
        </span>
      </b>
    </span>
  );
}

function Odds({ concept, chance }: { concept: CellConcept; chance: number }) {
  const dial = concept === "plate" || concept === "creature";
  return (
    <span data-chance-visual className="flex shrink-0 items-center gap-1">
      {dial ? (
        <svg aria-hidden viewBox="0 0 24 24" className="size-4 -rotate-90">
          <circle
            cx="12"
            cy="12"
            r="9"
            fill="none"
            stroke="var(--color-edge-strong)"
            strokeWidth="4"
          />
          <circle
            cx="12"
            cy="12"
            r="9"
            fill="none"
            stroke="var(--color-ink-2)"
            strokeWidth="4"
            pathLength="100"
            strokeDasharray={`${chance} 100`}
          />
        </svg>
      ) : (
        <span
          aria-hidden
          className={`flex gap-px ${concept === "impact" ? "-skew-x-12" : ""}`}
        >
          {Array.from({ length: 4 }, (_, i) => (
            <span
              key={i}
              className="relative block h-3 w-1 border border-ink-2"
            >
              <span
                className="absolute inset-y-0 left-0 bg-ink-2"
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(0, (chance - i * 25) * 4)
                  )}%`,
                }}
              />
            </span>
          ))}
        </span>
      )}
      <span data-odds className="font-data text-arena">
        {chance}%
      </span>
    </span>
  );
}

export function ResultCell({
  concept,
  units,
  result,
  enemies,
  shared = false,
  cell,
  actor,
  roomy = false,
}: {
  concept: CellConcept;
  units: Unit[];
  result: VisualResult;
  enemies: Unit[];
  shared?: boolean;
  cell?: Cell;
  actor?: Unit;
  roomy?: boolean;
}) {
  if (concept === "forecast" || concept === "pips2" || concept === "pips3" || concept === "pips4")
    return (
      <ArtCell
        direction={concept}
        units={units}
        result={result}
        enemies={enemies}
        cell={cell}
        actor={actor}
        roomy={roomy}
      />
    );
  const u = units[0],
    m = cellMeaning(result);
  const health = result.loss > 0 || result.gain > 0;
  const help = result.gain > 0 || m.protect;

  const healthText = `${displayHP(u.hp)} → ${displayHP(result.after)} HP`;
  const single = !shared && result.reach.length === 0;
  const stopChance = cell?.projection
    ? Math.round(
        100 *
          cell.projection.branches.reduce((total, branch) => {
            const recipient = branch.recipients.find((r) => r.id === u.id);
            return (
              total +
              (recipient &&
              (recipient.after === 0 || recipient.chargeAfter === null)
                ? branch.probability
                : 0)
            );
          }, 0)
      )
    : null;
  return (
    <span
      data-cell-concept={concept}
      className="@container pointer-events-none flex w-full min-w-0 flex-col justify-center px-0.5 text-center text-arena leading-none text-ink"
    >
      {health ? (
        <>
          {concept === "plate" && (
            <span className="block border border-edge-strong bg-glass/95 px-1 py-0.5">
              <b className="flex items-center justify-center gap-0.5 font-legend">
                <span>
                  {u.enemy
                    ? u.species === "discharge"
                      ? "Discharge"
                      : name(u).replace(` ${u.id}`, "")
                    : name(u)}
                  {enemies.filter((e) => e.species === u.species).length > 1
                    ? ` ${u.id}`
                    : ""}
                </span>
                <span>
                  {m.defeat
                    ? ""
                    : `${result.loss ? "−" : "+"}${displayHP(
                        result.loss || result.gain
                      )}`}
                </span>
              </b>
              <Bar unit={u} after={result.after} />
              {m.defeat && <b className="block">Defeat</b>}
            </span>
          )}
          {concept === "creature" && (
            <span
              data-creature-preview
              className="flex h-10 w-full items-center justify-center gap-0.5"
            >
              <span className="relative flex size-8 @[64px]:size-10 shrink-0 items-center justify-center">
                <svg
                  aria-hidden
                  viewBox="0 0 44 44"
                  className="absolute inset-0 size-full -rotate-90"
                >
                  <circle
                    cx="22"
                    cy="22"
                    r="19"
                    fill="none"
                    stroke="var(--color-edge-strong)"
                    strokeWidth="3"
                  />
                  <circle
                    cx="22"
                    cy="22"
                    r="19"
                    fill="none"
                    stroke="var(--color-ink-2)"
                    strokeWidth="3"
                    pathLength="100"
                    strokeDasharray={`${(100 * result.after) / u.max} 100`}
                  />
                </svg>
                <span className="scale-125">
                  <Face unit={u} defeated={m.defeat} />
                </span>
                {(m.status ||
                  enemies.filter((e) => e.species === u.species).length >
                    1) && (
                  <b className="absolute inset-x-0 bottom-1 bg-glass/95 font-legend">
                    {m.status === "Corroding" ? "Corrode" : m.status || u.id}
                  </b>
                )}
              </span>
              <span className="flex min-w-0 flex-col items-center justify-center">
                <b className="hidden @[75px]:flex items-center gap-0.5">
                  <Heart className="size-3.5" />
                  <span data-after-health className="font-data">
                    {displayHP(result.after)}
                  </span>
                </b>
                <b className="flex flex-col @[75px]:hidden">
                  <span>{displayHP(result.after)}</span>
                  <span>HP</span>
                </b>
                <span className="whitespace-nowrap">
                  {m.defeat
                    ? "Defeat"
                    : `${result.loss ? "−" : "+"}${displayHP(
                        result.loss || result.gain
                      )}`}
                  <span className="hidden @[75px]:inline">
                    {m.defeat ? "" : " HP"}
                  </span>
                </span>
              </span>
            </span>
          )}
          {concept === "pips" && (
            <>
              <span className="flex items-center justify-center gap-0.5">
                <Heart className="size-3.5" />
                <span>
                  {m.defeat ? "Defeat" : "Health"}
                  {enemies.filter((e) => e.species === u.species).length > 1
                    ? ` ${u.id}`
                    : ""}
                </span>
              </span>
              <Pips unit={u} result={result} />
              <span>{m.defeat ? "0 HP" : `${healthText}`}</span>
            </>
          )}
          {concept === "impact" && (
            <>
              <span className="flex h-5 items-center justify-center gap-0.5">
                <span
                  className="relative flex items-center justify-center"
                  style={{
                    width: Math.min(36, 18 + result.loss),
                    height: Math.min(20, 12 + result.loss),
                  }}
                >
                  <svg
                    aria-hidden
                    viewBox="0 0 40 32"
                    className="absolute size-full text-ink-2"
                  >
                    <path
                      d={
                        m.defeat
                          ? "M3 3L37 29M37 3L3 29"
                          : "M20 1L24 10L35 4L30 15L39 20L28 23L29 31L19 26L9 31L11 21L1 17L12 12L9 3Z"
                      }
                      fill={m.defeat ? "none" : "var(--color-s3)"}
                      stroke="currentColor"
                      strokeWidth="2"
                    />
                  </svg>
                  <b className="relative font-data">
                    {m.defeat
                      ? "KO"
                      : `${help ? "+" : "−"}${displayHP(
                          result.loss || result.gain
                        )}`}
                  </b>
                </span>
                <span>
                  {m.defeat ? "Defeat" : help ? "Heal" : "Hit"}
                  {enemies.filter((e) => e.species === u.species).length > 1
                    ? ` ${u.id}`
                    : ""}
                </span>
              </span>
              <span>{healthText}</span>
            </>
          )}
          {concept === "own" && (
            <>
              <span className="flex items-center justify-center gap-1">
                <Heart className="size-3.5" />
                <b>
                  {m.defeat
                    ? "Defeat"
                    : enemies.filter((e) => e.species === u.species).length > 1
                    ? `Health ${u.id}`
                    : `Health ${result.loss ? "−" : "+"}${displayHP(
                        result.loss || result.gain
                      )}`}
                </b>
              </span>
              <span className="flex w-full items-center gap-0.5">
                <span className="min-w-0 flex-1">
                  <Bar unit={u} after={u.hp} before={u.hp} short />
                </span>
                <ArrowRight className="size-3.5 shrink-0" />
                <span className="min-w-0 flex-1">
                  <Bar
                    unit={u}
                    after={result.after}
                    before={result.after}
                    short
                  />
                </span>
              </span>
            </>
          )}
        </>
      ) : null}
      {m.chance !== null && concept === "creature" && (
        <span
          className={`flex min-w-0 flex-col ${
            m.chance === 0 ? "" : "@[75px]:flex-row"
          } items-center justify-center gap-0.5`}
        >
          {!health && (
            <span className="relative flex shrink-0 justify-center">
              {(shared ? units : [u]).map((unit) => (
                <Face key={unit.id} unit={unit} />
              ))}
              <b className="absolute inset-x-0 bottom-0 bg-glass/95 font-legend">
                {m.status === "Corroding" ? "Corrode" : m.status}
                {shared ? " one" : ""}
              </b>
            </span>
          )}
          <span className="flex min-w-0 flex-col items-center">
            <Odds concept={concept} chance={m.chance} />
            {m.consequence && <span>{m.consequence}</span>}
          </span>
        </span>
      )}
      {m.chance !== null && concept !== "creature" && (
        <span
          className={`flex min-w-0 items-center justify-center gap-1 ${
            single || health || result.reach.length ? "flex-col" : ""
          }`}
        >
          {!health &&
            concept === "plate" &&
            !result.reach.length &&
            !single && (
              <span className="border border-edge-strong bg-glass px-1 py-0.5 font-legend">
                {shared ? "One enemy" : "Enemy"}
                <span className="block border-t border-ink-2">{m.status}</span>
              </span>
            )}
          <span className="flex min-w-0 max-w-full flex-col items-center gap-0.5">
            <span className="flex max-w-full flex-wrap items-center justify-center gap-0.5">
              <Odds concept={concept} chance={m.chance} />
              {!(
                ["plate", "creature"].includes(concept) &&
                !health &&
                !result.reach.length &&
                !single
              ) && (
                <b>
                  {m.status}
                  {shared && !result.reach.length ? " one" : ""}
                </b>
              )}
            </span>
            {m.consequence && <span>{m.consequence}</span>}
          </span>
        </span>
      )}
      {result.reach.length > 0 && (
        <span
          data-result-reach
          className="flex items-center justify-center border-t border-edge-strong"
        >
          {result.reach.map((id) => {
            const reached = enemies.find((e) => e.id === id)!;
            return (
              <span
                key={id}
                data-affected-unit={id}
                className="flex flex-col items-center"
                aria-label={name(reached)}
              >
                <Face unit={reached} mini />
                {enemies.filter((e) => e.species === reached.species).length >
                  1 && <b>{id}</b>}
              </span>
            );
          })}
        </span>
      )}
      {m.protect && (
        <span className="flex items-center justify-center gap-1">
          <Shield className="size-6" />
          <span>
            <b className="block">Protect {name(u)}</b>Harm halved
          </span>
        </span>
      )}
      {m.windup && (
        <span className="block">
          <b className="block">Wind up</b>No hit now
          <span className="block">Next own turn</span>
        </span>
      )}
      {m.other.map((l) => (
        <span key={l} className="flex items-center justify-center gap-1">
          {l === "No effect" && <Ban className="size-4" />}
          {l}
        </span>
      ))}
      {m.charge && (
        <span
          data-windup-result
          className="flex flex-wrap items-center justify-center gap-0.5"
        >
          {m.charge === "May stop charge" && stopChance !== null ? (
            <>
              {stopChance < 100 && (
                <Odds concept={concept} chance={stopChance} />
              )}
              <span>Stops charge</span>
            </>
          ) : (
            m.charge
          )}
        </span>
      )}
    </span>
  );
}
