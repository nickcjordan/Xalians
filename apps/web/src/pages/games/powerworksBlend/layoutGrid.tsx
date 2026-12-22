// Tier: immersive. Query-gated layout studies preserve the round 3 grid.
import React from "react";
import { Info } from "lucide-react";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import type { BlendRun } from "@xalians/rules/dungeon/blend";
import { Portrait } from "../powerworksVisuals";
import { allUnits, displayHP, type Cell } from "./view";
import type { VisualResult } from "./visualResults";
import { cellConcept, ResultCell } from "./resultCells";

function summary(r: VisualResult) {
  const windup = r.lines.includes("Wind up now; no hit");
  const bind = r.lines.find((s) => /% bind$/.test(s));
  const block = r.lines.find((s) => s.startsWith("Blocks this"));
  const lines = windup
    ? ["No hit now", "Release next own turn"]
    : r.lines
        .filter(
          (s) =>
            !(/^\d/.test(s) && / (HP loss|left)$/.test(s)) &&
            s !== "Defeat" &&
            !s.startsWith("If slow") &&
            s !== "Charge stays" &&
            s !== "Breaks charge if effect lands"
        )
        .filter(
          (s) =>
            !(
              bind &&
              (s === bind ||
                s.startsWith("Blocks closing") ||
                s.startsWith("Blocks this"))
            )
        )
        .map((s) =>
          s.includes(" each")
            ? `${s.split(" each")[0]} slows each`
            : s.replace(
                /^(\d+%) weaker: harm halved$/,
                "$1 halves outgoing harm"
              )
        );
  if (bind)
    lines.push(
      `${bind.split(" ")[0]} ${
        block
          ? block.replace("Blocks this ", "stops ").replace(/ if .+$/, "") +
            " if bound"
          : "binds; blocks closing"
      }`
    );
  const text = lines.join(" · ");
  const odds = text.match(/^(\d+%)\s+(.+)$/);
  return {
    odds: odds?.[1],
    effect: odds?.[2] ?? text,
    charge: r.lines.includes("Charge stays")
      ? "Charge stays"
      : r.lines.includes("Breaks charge if effect lands")
      ? "Breaks charge if lands"
      : "",
  };
}

function Face({ unit }: { unit: Unit }) {
  return (
    <span className="block h-full w-full [&_.pw-portrait]:block [&_.pw-portrait]:h-full [&_.pw-portrait]:w-full [&_img]:h-full [&_img]:w-full [&_img]:object-contain [&_svg]:h-full [&_svg]:w-full">
      <Portrait u={unit} small />
    </span>
  );
}

export function Health({
  unit,
  result,
  wide,
  scale,
}: {
  unit: Unit;
  result: VisualResult;
  wide: boolean;
  scale: number;
}) {
  const defeat = result.lines.includes("Defeat");
  const fill = (100 * result.after) / scale;
  const cut = (100 * Math.min(unit.hp, result.loss)) / scale;
  return (
    <span
      data-result-health={unit.id}
      role="img"
      aria-label={`${displayHP(unit.hp)} HP, ${displayHP(
        result.loss
      )} lost, ${displayHP(result.after)} left`}
      className={`relative block w-full shrink-0 overflow-hidden border border-ink-2 bg-glass ${
        wide ? "h-11" : "h-9"
      }`}
    >
      <span
        className="absolute inset-y-0 left-0 bg-ink/60"
        style={{ width: defeat ? 0 : `${fill}%` }}
      />
      {result.loss > 0 && !defeat && (
        <span
          data-health-cut
          className="absolute inset-y-0"
          style={{
            left: `${fill}%`,
            width: `${cut}%`,
            background:
              "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink-2) 2px 4px)",
          }}
        />
      )}
      <b
        data-bar-value
        style={
          defeat
            ? undefined
            : { left: `clamp(0px, calc(${fill}% - 2ch), calc(100% - 3ch))` }
        }
        className={`absolute bottom-0 bg-glass/95 px-0.5 font-data leading-none text-ink ${
          defeat ? "left-0" : ""
        } ${defeat ? (wide ? "text-heading" : "text-lead") : "text-arena"}`}
      >
        {defeat ? "Defeat" : displayHP(result.after)}
      </b>
      {!defeat && (
        <b
          data-bar-change
          style={{
            left: `clamp(0px, calc(${
              fill + cut / 2
            }% - 1.5ch), calc(100% - 3ch))`,
          }}
          className={`absolute top-0 bg-glass/95 px-0.5 font-data leading-none text-ink ${
            wide ? "text-heading" : "text-subhead"
          }`}
        >
          {result.loss > 0
            ? `−${displayHP(result.loss)}`
            : `+${displayHP(result.gain)}`}
        </b>
      )}
    </span>
  );
}

export function Effect({
  result,
  wide,
}: {
  result: VisualResult;
  wide: boolean;
}) {
  const s = summary(result);
  return (
    <span
      data-shared-effect
      className="pointer-events-none flex min-w-0 flex-col items-center justify-center px-1 text-center leading-none text-ink"
    >
      {s.odds && (
        <b
          data-odds
          className={`font-data leading-none ${
            wide ? "text-heading" : "text-subhead"
          }`}
        >
          {s.odds}
        </b>
      )}
      {s.effect && (
        <span
          data-cell-effect
          className={
            wide ? "text-small leading-none" : "text-arena leading-none"
          }
        >
          {s.effect}
        </span>
      )}
      {s.charge && (
        <span
          data-windup-result={
            s.charge === "Charge stays" ? "intact" : "conditional"
          }
        >
          {s.charge}
        </span>
      )}
    </span>
  );
}

export function LayoutGrid(p: {
  layout: "a" | "b" | "c";
  run: BlendRun;
  actor: Unit;
  cells: Cell[];
  wide: boolean;
  landscape: boolean;
  rowHeight?: number;
  blocked: boolean;
  resultFor: (c: Cell, id?: string) => VisualResult;
  onChoose: (c: Cell) => void;
  onFocus: (c: Cell | null) => void;
  onInfo: (i: number) => void;
}) {
  const concept = cellConcept();
  const art = concept === "forecast" || concept === "pips2" || concept === "pips3" || concept === "pips4";
  const foes = p.run.enemies.filter((u) => u.hp > 0);
  const [active, setActive] = React.useState<Cell | null>(null);
  const mark = (c: Cell | null) => {
    setActive(c);
    p.onFocus(c);
  };
  const nameWidth = p.layout === "b" ? (p.wide ? 128 : 84) : p.wide ? 156 : 88;
  const moves = [
    ...p.actor.moves.map((m, i) => ({ m, i })),
    ...(p.cells.some((c) => c.move === -1)
      ? [{ m: moveAt(p.actor, -1), i: -1 }]
      : []),
  ];
  const headedMoves = moves
    .filter(({ m, i }) =>
      p.cells.some((c) => {
        if (c.move !== i || !c.legal) return false;
        const r = p.resultFor(
          c,
          m.effects.every((e) => e.recipient === "self") ? p.actor.id : c.target
        );
        return r.loss > 0 || r.gain > 0 || r.reach.length > 0;
      })
    )
    .slice(0, 2)
    .map(({ i }) => i);
  const duplicate = (u: Unit) =>
    foes.filter((v) => v.species === u.species).length > 1;
  const columns = `repeat(${foes.length},minmax(0,1fr))`;
  // A shared absolute scale makes a point of harm the same length in each column.
  const healthScale = Math.max(...foes.map((u) => u.max));
  // Content-sized rows share one stable budget; long notes borrow room from shorter rows.
  const gridHeight = p.rowHeight
    ? 16 + p.rowHeight * moves.length
    : p.layout === "a" && !p.landscape
    ? p.wide
      ? 336
      : art
      ? 352
      : 320
    : p.wide
    ? 320
    : p.landscape
    ? 288
    : 304;
  return (
    <div
      data-visual-grid
      data-layout={p.layout}
      data-cells={concept ?? undefined}
      className="grid text-arena text-ink"
      style={{
        height: gridHeight,
        gridTemplateRows: `16px repeat(${moves.length},auto)`,
      }}
    >
      <span className="sr-only">{p.actor.name}. Choose one result to aim.</span>
      <div
        data-layout-columns
        className="grid h-4"
        style={{
          gridTemplateColumns: columns,
          marginLeft: p.layout === "b" || p.landscape ? nameWidth : 0,
          marginRight: p.layout === "a" && !p.landscape ? 44 : 0,
        }}
      >
        {foes.map((u) => (
          <span
            data-result-column={u.id}
            key={u.id}
            className="flex min-w-0 items-center justify-center gap-1 border-l border-edge-strong font-legend leading-none"
          >
            <span className="block h-4 w-5">
              <Face unit={u} />
            </span>
            <span>
              {duplicate(u)
                ? u.id
                : u.species === "discharge"
                ? "Discharge"
                : u.species[0].toUpperCase() + u.species.slice(1)}
            </span>
          </span>
        ))}
      </div>
      {moves.map(({ m, i }) => {
        const local = p.cells.filter((c) => c.move === i);
        const legal = local.filter((c) => c.legal);
        const self = m.effects.every((e) => e.recipient === "self")
          ? legal[0]
          : undefined;
        const enemyCells = foes
          .map((u) => local.find((c) => c.target === u.id))
          .filter((c): c is Cell => !!c);
        const choices = (
          self ? [self] : enemyCells.length ? enemyCells : [local[0]]
        ).filter(Boolean);
        const rows = choices.map((c) => ({
          c,
          u: self ? p.actor : allUnits(p.run).find((u) => u.id === c.target)!,
          r: p.resultFor(c, self ? p.actor.id : c.target),
        }));
        const damage = rows.some(({ r }) => r.loss > 0 || r.gain > 0);
        const area = rows.some(({ r }) => r.reach.length > 0);
        const headed =
          !p.landscape &&
          (p.layout === "a" || (p.layout === "c" && headedMoves.includes(i)));
        // Merge adjacent equal presentations; each aim keeps its own stage brackets.
        const groups: (typeof rows)[] = [];
        for (const row of rows) {
          const key = (v: typeof row) =>
            JSON.stringify({
              legal: v.c.legal,
              summary: summary(v.r),
              after: damage ? v.r.after : null,
              hp: damage ? v.u.hp : null,
              max: damage ? v.u.max : null,
              loss: v.r.loss,
              gain: v.r.gain,
            });
          if (
            !art &&
            groups.length &&
            key(groups[groups.length - 1][0]) === key(row)
          )
            groups[groups.length - 1].push(row);
          else groups.push([row]);
        }
        return (
          <div
            key={i}
            data-move-row={i}
            data-headed={headed}
            className="relative grid before:pointer-events-none before:absolute before:inset-x-0 before:top-0 before:h-px before:bg-edge-strong"
            style={{
              gridTemplateColumns: headed
                ? "minmax(0,1fr) 44px"
                : `${nameWidth}px minmax(0,1fr)`,
              gridTemplateRows: headed
                ? "20px minmax(46px,1fr)"
                : "minmax(0,1fr)",
            }}
          >
            {headed && (
              <span
                className={`flex h-5 items-center font-legend leading-none ${
                  p.wide ? "text-small" : "text-arena"
                }`}
              >
                {m.name}
              </span>
            )}
            <button
              data-move-info={i}
              aria-label={`Details for ${m.name}`}
              className={`flex min-h-11 min-w-11 items-center justify-between gap-1 ${
                p.layout === "b" ? "pr-0" : "pr-1"
              } text-left font-legend leading-none focus-visible:ring-2 focus-visible:ring-viable-hi ${
                p.wide ? "text-small" : "text-arena"
              }`}
              style={
                headed
                  ? {
                      gridColumn: 2,
                      gridRow: "1 / 3",
                      alignSelf: "start",
                      justifyContent: "center",
                    }
                  : undefined
              }
              onClick={() => p.onInfo(i)}
            >
              {!headed && <span>{m.name}</span>}
              {headed && <Info aria-hidden className="size-4 shrink-0" />}
            </button>
            <div
              className="grid min-w-0"
              style={{
                gridTemplateColumns: columns,
                ...(headed ? { gridRow: 2, gridColumn: 1 } : {}),
              }}
            >
              {groups.map((group, g) => {
                const r = group[0].r;
                const span =
                  self || !enemyCells.length ? foes.length : group.length;
                return (
                  <div
                    key={g}
                    data-merged={group.length > 1 || undefined}
                    className={`relative grid min-w-0 ${
                      art
                        ? "border-b border-edge-strong bg-glass/95"
                        : "border border-edge-strong bg-s1"
                    }`}
                    style={{
                      gridColumn: `span ${span}`,
                      gridTemplateColumns: `repeat(${group.length},minmax(0,1fr))`,
                    }}
                  >
                    {group.map(({ c, u, r }, targetIndex) => (
                      <button
                        key={c.target}
                        data-result={`${i}-${c.target}`}
                        data-result-label
                        style={{ gridRow: 1, gridColumn: targetIndex + 1 }}
                        disabled={!c.legal || p.blocked}
                        aria-label={`${m.name} on ${u.name}: ${r.lines.join(
                          ". "
                        )}`}
                        className={`relative flex min-h-11 min-w-11 flex-col ${
                          area && !headed
                            ? "justify-end pb-1"
                            : "justify-center"
                        } bg-transparent leading-none hover:bg-s2 hover:outline hover:outline-1 hover:outline-ink focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-viable-hi active:bg-s3 active:outline active:outline-1 active:outline-ink disabled:opacity-60 ${
                          active === c
                            ? "z-10 outline outline-1 outline-ink"
                            : ""
                        }`}
                        onMouseEnter={() => mark(c)}
                        onMouseLeave={() => mark(null)}
                        onFocus={() => mark(c)}
                        onBlur={() => mark(null)}
                        onPointerDown={() => mark(c)}
                        onClick={() => p.onChoose(c)}
                      >
                        {concept && (damage || area) && (
                          <ResultCell
                            concept={concept}
                            units={[u]}
                            cell={c}
                            actor={p.actor}
                            roomy={p.wide || foes.length <= 2}
                            result={r}
                            enemies={foes}
                          />
                        )}
                        {!concept &&
                          (r.loss > 0 || r.gain > 0) &&
                          group.length === 1 && (
                            <Health
                              unit={u}
                              result={r}
                              wide={p.wide}
                              scale={self ? u.max : healthScale}
                            />
                          )}
                        {!concept &&
                          damage &&
                          group.length === 1 &&
                          summary(r).effect && (
                            <span
                              data-cell-effect
                              className="text-center text-arena leading-none"
                            >
                              {[summary(r).odds, summary(r).effect]
                                .filter(Boolean)
                                .join(" ")}
                            </span>
                          )}
                        {!concept &&
                          summary(r).charge &&
                          damage &&
                          group.length === 1 && (
                            <span
                              data-windup-result
                              className="text-center text-arena leading-none"
                            >
                              {summary(r).charge}
                            </span>
                          )}
                        {p.layout === "c" &&
                          !headed &&
                          !p.landscape &&
                          !self && (
                            <span className="pointer-events-none absolute bottom-0 left-1/2 flex h-4 -translate-x-1/2 items-center gap-0.5">
                              <span className="block h-4 w-4">
                                <Face unit={u} />
                              </span>
                              {duplicate(u) && <b>{u.id}</b>}
                            </span>
                          )}
                      </button>
                    ))}
                    {!concept && damage && group.length > 1 && (
                      <span className="pointer-events-none col-span-full row-start-1 z-20 flex flex-col justify-center">
                        <Health
                          unit={group[0].u}
                          result={r}
                          wide={p.wide}
                          scale={healthScale * span}
                        />
                        {summary(r).effect && (
                          <span
                            data-cell-effect
                            className="text-center text-arena leading-none"
                          >
                            {[summary(r).odds, summary(r).effect]
                              .filter(Boolean)
                              .join(" ")}
                          </span>
                        )}
                        {summary(r).charge && (
                          <span
                            data-windup-result
                            className="text-center text-arena leading-none"
                          >
                            {summary(r).charge}
                          </span>
                        )}
                      </span>
                    )}
                    {!damage && (!concept || !area) && (
                      <span
                        className={`pointer-events-none col-span-full row-start-1 z-20 flex justify-center ${
                          p.layout === "c" && !headed && !p.landscape
                            ? "inset-y-0 pb-4"
                            : ""
                        }`}
                      >
                        <>
                          {concept ? (
                            <ResultCell
                              concept={concept}
                              units={group.map((row) => row.u)}
                              cell={group[0].c}
                              actor={p.actor}
                              roomy={p.wide || foes.length <= 2}
                              result={r}
                              enemies={foes}
                              shared={group.length > 1}
                            />
                          ) : (
                            <Effect result={r} wide={p.wide} />
                          )}
                        </>
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
