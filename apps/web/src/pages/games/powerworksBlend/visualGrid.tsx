// Tier: immersive. One enemy header per column; the health cut carries each result.
import React from "react";
import { Info } from "lucide-react";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import type { BlendRun } from "@xalians/rules/dungeon/blend";
import { Portrait } from "../powerworksVisuals";
import { Button } from "@/components/ui/button";
import { type Cell, allUnits } from "./view";
import { ResultHealth, type VisualResult } from "./visualResults";

const amountLine = (l: string) =>
  /^\d/.test(l) && (l.endsWith(" HP loss") || l.endsWith(" left"));
const chargeLine = (l: string) =>
  l === "Charge stays" ||
  l === "Breaks charge if effect lands" ||
  l.startsWith("Blocks this");
function facts(r: VisualResult) {
  if (r.lines.includes("Wind up now; no hit")) return ["No hit now"];
  return r.lines
    .filter(
      (l) =>
        !amountLine(l) &&
        l !== "Defeat" &&
        !chargeLine(l) &&
        !l.startsWith("If slow") &&
        !(
          l.endsWith(" bind") &&
          r.lines.some((line) => line.startsWith("Blocks this"))
        ) &&
        l !== "Release next own turn"
    )
    .map((l) =>
      l.includes(" each")
        ? `${l.split(" each")[0]} slows each`
        : l
            .replace(/^(\d+%) bind$/, "$1 binds: blocks closing")
            .replace(/^(\d+%) weaker: harm halved$/, "$1 halves outgoing harm")
            .replace("Blocks closing if bind lands", "")
    )
    .filter(Boolean);
}
function Face({ unit }: { unit: Unit }) {
  return (
    <span className="block h-full w-full [&_.pw-portrait]:block [&_.pw-portrait]:h-full [&_.pw-portrait]:w-full [&_img]:h-full [&_img]:w-full [&_img]:object-contain [&_svg]:h-full [&_svg]:w-full">
      <Portrait u={unit} small />
    </span>
  );
}
export function VisualGrid({
  run,
  actor,
  cells,
  wide,
  landscape,
  blocked,
  resultFor,
  onChoose,
  onFocus,
  onInfo,
}: {
  run: BlendRun;
  actor: Unit;
  cells: Cell[];
  wide: boolean;
  landscape: boolean;
  blocked: boolean;
  resultFor: (cell: Cell, id?: string) => VisualResult;
  onChoose: (cell: Cell) => void;
  onFocus: (cell: Cell | null) => void;
  onInfo: (index: number) => void;
}) {
  const [active, setActive] = React.useState<Cell | null>(null);
  const mark = (c: Cell | null) => {
    setActive(c);
    onFocus(c);
  };
  const foes = run.enemies.filter((u) => u.hp > 0);
  const duplicate = (u: Unit) =>
    foes.filter((x) => x.species === u.species).length > 1;
  const columns = landscape ? "136px" : wide ? "188px" : "124px";
  const moves = [
    ...actor.moves.map((m, i) => ({ m, i })),
    ...(cells.some((c) => c.move === -1)
      ? [{ m: moveAt(actor, -1), i: -1 }]
      : []),
  ];
  return (
    <div
      data-visual-grid
      className={`grid text-arena ${landscape ? "gap-0.5" : "gap-1"}`}
      style={{
        gridTemplateColumns: `${columns} repeat(${foes.length},minmax(0,1fr))`,
      }}
    >
      <strong
        data-visual-actor
        className={
          landscape
            ? "sr-only"
            : "col-span-full block h-3 font-legend leading-none"
        }
      >
        {actor.name}
      </strong>
      <span className="sr-only">Choose one result to aim</span>
      <span />
      {foes.map((u) => (
        <div
          key={u.id}
          data-result-column={u.id}
          className={`relative flex items-center justify-center border-b border-edge-strong bg-glass ${
            landscape ? "h-6" : "h-10"
          }`}
        >
          <span className={`block w-12 ${landscape ? "h-5" : "h-9"}`}>
            <Face unit={u} />
          </span>
          {duplicate(u) && (
            <b className="absolute bottom-0 right-0 bg-glass px-0.5">{u.id}</b>
          )}
        </div>
      ))}
      {moves.map(({ m, i }) => {
        const local = cells.filter((c) => c.move === i),
          legal = local.filter((c) => c.legal);
        const self = m.effects.every((e) => e.recipient === "self")
          ? legal[0]
          : undefined;
        const enemyCells = foes
          .map((u) => local.find((c) => c.target === u.id))
          .filter((c): c is Cell => !!c);
        const focusRow = () => {
          const c = enemyCells.find((c) => c.legal) ?? self;
          if (c) mark(c);
        };
        return (
          <React.Fragment key={i}>
            <div
              data-move-row={i}
              className="grid gap-1 border-t border-edge-strong"
              style={{
                gridColumn: "1 / -1",
                gridTemplateColumns: `${columns} repeat(${foes.length},minmax(0,1fr))`,
              }}
            >
              <div className="flex min-h-14 flex-col justify-center border-t border-edge-strong">
                <div className="grid grid-cols-[minmax(0,1fr)_44px] items-center">
                  <button
                    data-move={i}
                    disabled={!legal.length || blocked}
                    className="min-h-11 text-left font-legend text-small leading-none focus-visible:ring-2 focus-visible:ring-viable-hi"
                    onMouseEnter={focusRow}
                    onMouseLeave={() => mark(null)}
                    onFocus={focusRow}
                    onBlur={() => mark(null)}
                    onClick={() => onChoose(self ?? legal[0])}
                  >
                    {m.name}
                  </button>
                  <Button
                    variant="ghost"
                    className="min-h-11 min-w-11 p-0"
                    aria-label={`Details for ${m.name}`}
                    onClick={() => onInfo(i)}
                  >
                    <Info aria-hidden className="size-4" />
                  </Button>
                </div>
                {enemyCells.some((c) =>
                  resultFor(c).lines.includes("Wind up now; no hit")
                ) && (
                  <span
                    data-common-windup
                    className="block text-ink leading-none"
                  >
                    Release next own turn
                  </span>
                )}
              </div>
              {(self
                ? [self]
                : !legal.length
                ? [local[0]]
                : enemyCells.length
                ? enemyCells
                : [local[0]]
              )
                .filter(Boolean)
                .map((c) => {
                  const u = self
                    ? actor
                    : allUnits(run).find((u) => u.id === c.target)!;
                  const r = resultFor(c, u.id);
                  const cellFacts = facts(r);
                  const chance = r.lines
                    .find((l) => l.includes(" bind") || l.includes(" stun"))
                    ?.split(" ")[0];
                  const blocking = r.lines.find((l) =>
                    l.startsWith("Blocks this")
                  );
                  const note = r.lines.includes("Charge stays")
                    ? "Charge stays"
                    : blocking
                    ? `${chance ?? ""}${
                        r.lines.some((l) => l.endsWith(" bind"))
                          ? " binds;"
                          : ""
                      } ${blocking
                        .replace(/^Blocks this /, "stops ")
                        .replace(/ if .+$/, "")}`.trim()
                    : r.lines.includes("Breaks charge if effect lands")
                    ? "Breaks charge if lands"
                    : "";
                  return (
                    <button
                      key={c.target}
                      data-result={`${i}-${c.target}`}
                      data-result-label
                      style={
                        self || !legal.length || !enemyCells.length
                          ? { gridColumn: `span ${foes.length}` }
                          : undefined
                      }
                      disabled={!c.legal || blocked}
                      aria-label={`${m.name} on ${u.name}: ${r.lines.join(
                        ". "
                      )}`}
                      className={`relative flex min-h-14 min-w-11 flex-col items-stretch justify-center ${
                        r.loss > 0 || r.gain > 0 ? "gap-1" : "gap-0.5"
                      } border bg-s2 px-0 py-0.5 leading-none focus-visible:ring-2 focus-visible:ring-viable-hi disabled:opacity-60 ${
                        active === c
                          ? "border-ink outline outline-1 outline-ink"
                          : "border-edge-strong"
                      }`}
                      onMouseEnter={() => mark(c)}
                      onMouseLeave={() => mark(null)}
                      onFocus={() => mark(c)}
                      onBlur={() => mark(null)}
                      onClick={() => onChoose(c)}
                    >
                      {c.legal && (r.loss > 0 || r.gain > 0) && (
                        <ResultHealth
                          unit={u}
                          result={r}
                          prominent
                          wide={wide}
                          compact={landscape}
                          values={r.loss > 0 || r.gain > 0}
                        />
                      )}
                      {r.lines.includes("Defeat") && (
                        <b className="block text-small">Defeat</b>
                      )}
                      {r.reach.length > 0 && (
                        <span data-result-reach className="flex h-6 gap-px">
                          {r.reach.map((id) => {
                            const reached = foes.find((u) => u.id === id)!;
                            return (
                              <span
                                key={id}
                                className="relative min-w-0 flex-1 bg-ink/80"
                              >
                                <Face unit={reached} />
                                {duplicate(reached) && (
                                  <b className="absolute inset-x-0 bottom-0 bg-ink text-glass">
                                    {id}
                                  </b>
                                )}
                              </span>
                            );
                          })}
                        </span>
                      )}
                      {cellFacts.map((f) => (
                        <span
                          key={f}
                          data-cell-effect
                          className="block px-0.5 text-ink"
                        >
                          {f}
                        </span>
                      ))}
                      {note && (
                        <span
                          data-windup-result={
                            note === "Charge stays" ? "intact" : "conditional"
                          }
                          className="block"
                        >
                          {note}
                        </span>
                      )}
                    </button>
                  );
                })}
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
}
