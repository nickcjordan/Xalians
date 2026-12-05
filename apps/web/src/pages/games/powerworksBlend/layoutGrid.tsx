// Tier: immersive. Query-gated layout studies preserve the round 3 grid.
import React from "react";
import { Info } from "lucide-react";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import type { BlendRun } from "@xalians/rules/dungeon/blend";
import { Portrait } from "../powerworksVisuals";
import { allUnits, displayHP, type Cell } from "./view";
import type { VisualResult } from "./visualResults";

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

function Health({
  unit,
  result,
  wide,
}: {
  unit: Unit;
  result: VisualResult;
  wide: boolean;
}) {
  const defeat = result.lines.includes("Defeat");
  return (
    <span
      data-result-health={unit.id}
      role="img"
      aria-label={`${displayHP(unit.hp)} HP, ${displayHP(
        result.loss
      )} lost, ${displayHP(result.after)} left`}
      className={`relative block w-full overflow-hidden border border-ink-2 bg-glass ${
        wide ? "h-10" : summary(result).effect ? "h-5" : "h-8"
      }`}
    >
      <span
        className="absolute inset-y-0 left-0 bg-ink/60"
        style={{ width: `${(100 * result.after) / unit.max}%` }}
      />
      {result.loss > 0 && (
        <span
          data-health-cut
          className="absolute inset-y-0"
          style={{
            left: `${(100 * result.after) / unit.max}%`,
            width: `${(100 * Math.min(unit.hp, result.loss)) / unit.max}%`,
            background:
              "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink-2) 2px 4px)",
          }}
        />
      )}
      <b
        data-bar-value
        className={`absolute bottom-0 left-0 bg-glass/95 px-0.5 font-data leading-none text-ink ${
          wide ? "text-heading" : defeat ? "text-lead" : "text-subhead"
        }`}
      >
        {defeat ? "Defeat" : displayHP(result.after)}
      </b>
      <span
        data-bar-change
        className="absolute right-0 top-0 bg-glass/95 px-0.5 font-data text-arena leading-none text-ink"
      >
        {result.loss > 0
          ? `−${displayHP(result.loss)}`
          : `+${displayHP(result.gain)}`}
      </span>
    </span>
  );
}

function Effect({ result, wide }: { result: VisualResult; wide: boolean }) {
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
  const foes = p.run.enemies.filter((u) => u.hp > 0);
  const [active, setActive] = React.useState<Cell | null>(null);
  const mark = (c: Cell | null) => {
    setActive(c);
    p.onFocus(c);
  };
  const nameWidth = p.wide ? 156 : 88;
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
  return (
    <div
      data-visual-grid
      data-layout={p.layout}
      className="grid text-arena text-ink"
    >
      <span className="sr-only">{p.actor.name}. Choose one result to aim.</span>
      <div
        data-layout-columns
        className="grid h-4"
        style={{
          gridTemplateColumns: columns,
          marginLeft: p.layout === "b" || p.landscape ? nameWidth : 0,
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
        // Merge adjacent equal presentations. Area reach remains specific to each aim below a common effect.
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
          if (groups.length && key(groups[groups.length - 1][0]) === key(row))
            groups[groups.length - 1].push(row);
          else groups.push([row]);
        }
        const sharedArea =
          area &&
          rows.every(
            ({ r }) =>
              JSON.stringify(summary(r)) === JSON.stringify(summary(rows[0].r))
          );
        const rowHeight =
          p.rowHeight ??
          (p.wide ? (headed ? 96 : 76) : headed ? 88 : p.landscape ? 68 : 72);
        return (
          <div
            key={i}
            data-move-row={i}
            data-headed={headed}
            className="relative grid before:pointer-events-none before:absolute before:inset-x-0 before:top-0 before:h-px before:bg-edge-strong"
            style={{
              height: rowHeight,
              gridTemplateColumns: headed
                ? "minmax(0,1fr)"
                : `${nameWidth}px minmax(0,1fr)`,
              gridTemplateRows: headed
                ? "44px minmax(44px,1fr)"
                : "minmax(0,1fr)",
            }}
          >
            <button
              data-move-info={i}
              aria-label={`Details for ${m.name}`}
              className={`flex min-h-11 min-w-11 items-center justify-between gap-1 pr-1 text-left font-legend leading-none focus-visible:ring-2 focus-visible:ring-viable-hi ${
                p.wide ? "text-small" : "text-arena"
              }`}
              onClick={() => p.onInfo(i)}
            >
              <span>{m.name}</span>
              {headed && !sharedArea && (
                <Info aria-hidden className="size-4 shrink-0" />
              )}
              {headed && sharedArea && (
                <>
                  <Effect result={rows[0].r} wide={p.wide} />
                  <Info aria-hidden className="size-4 shrink-0" />
                </>
              )}
            </button>
            <div
              className="grid min-w-0"
              style={{ gridTemplateColumns: columns }}
            >
              {groups.map((group, g) => {
                const r = group[0].r;
                const span =
                  self || !enemyCells.length ? foes.length : group.length;
                return (
                  <div
                    key={g}
                    data-merged={group.length > 1 || undefined}
                    className="relative grid min-w-0 border-l border-edge-strong"
                    style={{
                      gridColumn: `span ${span}`,
                      gridTemplateColumns: `repeat(${group.length},minmax(0,1fr))`,
                    }}
                  >
                    {group.map(({ c, u, r }) => (
                      <button
                        key={c.target}
                        data-result={`${i}-${c.target}`}
                        data-result-label
                        disabled={!c.legal || p.blocked}
                        aria-label={`${m.name} on ${u.name}: ${r.lines.join(
                          ". "
                        )}`}
                        className={`relative flex min-h-11 min-w-11 flex-col ${
                          area && !headed
                            ? "justify-end pb-1"
                            : "justify-center"
                        } border-r border-edge-strong bg-s1 leading-none hover:bg-s2 focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-viable-hi active:bg-s3 disabled:opacity-60 ${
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
                        {(r.loss > 0 || r.gain > 0) && group.length === 1 && (
                          <Health unit={u} result={r} wide={p.wide} />
                        )}
                        {damage && group.length === 1 && summary(r).effect && (
                          <span
                            data-cell-effect
                            className="text-center text-arena leading-none"
                          >
                            {[summary(r).odds, summary(r).effect]
                              .filter(Boolean)
                              .join(" ")}
                          </span>
                        )}
                        {summary(r).charge && damage && group.length === 1 && (
                          <span
                            data-windup-result
                            className="text-center text-arena leading-none"
                          >
                            {summary(r).charge}
                          </span>
                        )}
                        {area && (
                          <span
                            data-result-reach
                            className={`pointer-events-none flex justify-center gap-px ${
                              p.rowHeight && p.rowHeight < 60 ? "h-5" : "h-6"
                            }`}
                          >
                            {r.reach.map((id) => {
                              const reached = foes.find((v) => v.id === id)!;
                              return (
                                <span
                                  key={id}
                                  className={`relative block w-6 ${
                                    p.rowHeight && p.rowHeight < 60
                                      ? "h-5"
                                      : "h-6"
                                  }`}
                                >
                                  <Face unit={reached} />
                                  {duplicate(reached) && (
                                    <b className="absolute bottom-0 left-0 bg-glass text-arena leading-none">
                                      {id}
                                    </b>
                                  )}
                                </span>
                              );
                            })}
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
                    {damage && group.length > 1 && (
                      <span className="pointer-events-none absolute inset-0 z-20 flex flex-col justify-center">
                        <Health unit={group[0].u} result={r} wide={p.wide} />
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
                    {!damage && !(headed && sharedArea) && (
                      <span
                        className={`pointer-events-none absolute inset-x-0 z-20 flex justify-center ${
                          area
                            ? "top-0"
                            : p.layout === "c" && !headed && !p.landscape
                            ? "inset-y-0 pb-4"
                            : "inset-y-0"
                        }`}
                      >
                        <Effect result={r} wide={p.wide} />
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
