// Tier: immersive. The approved arena is one rigid stage above a phase console.
import React, { useState } from "react";
import type { BlendRun, BlendFrame } from "@xalians/rules/dungeon/blend";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import { Portrait, moveDescription, conditionRule } from "../powerworksVisuals";
import { ReactComponent as VesperArt } from "@/svg/species/token/vespersyn.svg";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  allUnits,
  directChange,
  displayHP,
  movePrice,
  squadOrder,
  type Cell,
} from "./view";

export const STAGE_KEY = "xalians.powerworks.blend.stage";
export function readStage(): "camera" | "fixed" {
  const query = new URLSearchParams(location.search).get("stage");
  if (query === "fixed" || query === "camera") return query;
  try {
    return localStorage.getItem(STAGE_KEY) === "fixed" ? "fixed" : "camera";
  } catch {
    return "camera";
  }
}
export const unitName = (u: Unit) =>
  u.enemy ? `${cap(u.species)} ${u.id}` : u.name;
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** Uses current act vectors only. Never reads an enemy's order or charge target. */
export function arenaResult(run: BlendRun, cell: Cell, id = cell.target) {
  const u = allUnits(run).find((u) => u.id === id)!;
  if (!cell.legal)
    return {
      lines: [cell.reason ?? "Unavailable"],
      loss: 0,
      after: u.hp,
      reach: [] as string[],
    };
  if (!cell.projection)
    return {
      lines: ["Preview limit: inspect move"],
      loss: 0,
      after: u.hp,
      reach: [] as string[],
    };
  const recipients = cell.projection.branches.map((_, i) =>
    directChange(
      {
        move: cell.move,
        recipient: id,
        cells: [cell],
        actorId: run.active?.actorId,
        run,
      },
      cell.projection!,
      i
    )
  );
  const losses = [...new Set(recipients.map((r) => r.loss))].sort(
    (a, b) => a - b
  );
  const loss = Math.max(0, ...losses),
    after = Math.max(0, u.hp - loss);
  const effects = cell.projection.effects.filter(
    (e) =>
      e.actorId === run.active?.actorId &&
      e.targetId === id &&
      e.effect.support !== "unsupported"
  );
  const reach = [
    ...new Set(
      cell.projection.effects
        .filter(
          (e) =>
            e.actorId === run.active?.actorId &&
            e.chance !== 0 &&
            e.effect.status === "slowed"
        )
        .map((e) => e.targetId)
    ),
  ].sort(
    (a, b) =>
      run.enemies.findIndex((u) => u.id === a) -
      run.enemies.findIndex((u) => u.id === b)
  );
  const lines: string[] = [];
  if (cell.projection.branches.some((b) => b.charge === "start"))
    lines.push("Wind up now; no hit", "Release next own turn");
  if (loss)
    lines.push(
      `${losses.map(displayHP).join(" or ")} HP loss`,
      recipients.every((r) => r.after === 0)
        ? "Defeat"
        : `${displayHP(after)} left`
    );
  const removed = [
    ...new Set(
      recipients.flatMap((r) =>
        r.removed
          .filter((c) =>
            effects.some(
              (e) =>
                e.effect.support === "remove" &&
                e.effect.methods?.some((m) => c.removable.includes(m))
            )
          )
          .map((c) => cap(c.status))
      )
    ),
  ];
  if (removed.length) lines.push(`Clears ${removed.join(", ")}`);
  const gain = Math.max(0, ...recipients.map((r) => r.gain));
  if (gain) lines.push(`Restores ${displayHP(gain)} HP`);
  for (const e of effects) {
    const p = e.chance === null ? "?" : `${Math.round(e.chance * 100)}%`;
    if (e.effect.status === "slowed") {
      if (!lines.some((l) => l.includes("each")))
        lines.push(
          `${p} each · ${reach.join(" + ")}`,
          "If slow lands, delay the enemy's next turn"
        );
    } else if (e.effect.status === "frightened")
      lines.push(`${p} weaker: harm halved`);
    else if (e.effect.support === "bind")
      lines.push(
        `${p} bind`,
        u.charge !== null && moveAt(u, u.chargeMove).approach === "closing"
          ? `Blocks this ${
              moveAt(u, u.chargeMove).name.toLowerCase().includes("surge")
                ? "surge"
                : "rush"
            } if bind lands`
          : "Blocks closing if bind lands"
      );
    else if (e.effect.status === "stunned")
      lines.push(`${p} stun: skip next turn`);
    else if (e.effect.support === "protect")
      lines.push(`Protects ${u.name}: harm halved`);
    else if (e.effect.status) lines.push(`${p} ${cap(e.effect.status)}`);
  }
  if (
    u.charge !== null &&
    u.hp > 0 &&
    recipients.length &&
    effects.some(
      (e) =>
        e.effect.support === "harm" ||
        e.effect.support === "displace" ||
        e.effect.status === "stunned"
    )
  ) {
    if (recipients.every((r) => r.chargeAfter !== null && r.after > 0))
      lines.push("Charge stays");
    else if (recipients.some((r) => r.chargeAfter === null && r.after > 0))
      lines.push("Breaks charge if effect lands");
  }
  if (!lines.length)
    lines.push(cell.projection.unaffected ? "No effect" : "No HP loss");
  return { lines: [...new Set(lines)], loss, after, reach };
}

function Art({ u }: { u: Unit }) {
  if (u.species === "vespersyn")
    return (
      <VesperArt
        aria-hidden="true"
        viewBox="3 14 58 36"
        className="h-full w-full"
        style={{ color: "var(--color-el-dark)" }}
      />
    );
  return (
    <span className="block h-full w-full [&_.pw-portrait]:block [&_.pw-portrait]:h-full [&_.pw-portrait]:w-full [&_img]:h-full [&_img]:w-full [&_img]:object-contain [&_svg]:h-full [&_svg]:w-full [&_.pw-species-art]:h-full [&_.pw-species-art]:w-full">
      <Portrait u={u} small />
    </span>
  );
}
function Loss({ hp, loss }: { hp: number; loss: number }) {
  return (
    <span
      className="relative block h-1.5 w-full border border-ink-2 bg-glass"
      aria-label={`${displayHP(loss)} of ${displayHP(hp)} current HP lost`}
    >
      <span
        className="absolute inset-y-0 left-0 bg-ink"
        style={{ width: `${(100 * Math.max(0, hp - loss)) / hp}%` }}
      />
      <span
        className="absolute inset-y-0 right-0"
        style={{
          width: `${(100 * Math.min(hp, loss)) / hp}%`,
          background:
            "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink) 2px 4px)",
        }}
      />
    </span>
  );
}

type Props = {
  run: BlendRun;
  shown: BlendRun;
  cells: Cell[];
  actor?: Unit;
  actingId?: string;
  selected: number | null;
  aim: string | null;
  blocked: boolean;
  moving: boolean;
  held: boolean;
  mode: "camera" | "fixed";
  full: boolean;
  reduced: boolean;
  width: number;
  height: number;
  onAim: (move: number, id: string | null) => void;
  onBack: () => void;
  onConfirm: () => void;
  onPass: () => void;
  onHover: (move: number | null) => void;
  playback: React.ReactNode;
  busy: boolean;
  events?: BlendFrame[];
};
export function Arena(p: Props) {
  const [info, setInfo] = useState<number | null>(null);
  const landscape = p.height <= 500,
    wide = p.width >= 800 && !landscape;
  const consoleHeight = landscape ? p.height - 88 : 276;
  const stageHeight = landscape ? p.height - 88 : p.height - 88 - consoleHeight;
  const full = p.mode === "camera" && p.full;
  // A gentler desktop move uses the spare width without cutting off outer slots.
  const scale = wide ? 1.05 : landscape ? 1.08 : 1.26;
  const actor = p.actor,
    move = actor && p.selected !== null ? moveAt(actor, p.selected) : undefined;
  const selectedCell = p.cells.find(
    (c) => c.move === p.selected && c.target === p.aim && c.legal
  );
  const selfAim = !!move && move.effects.every((e) => e.recipient === "self");
  const aimUnit = selectedCell
    ? selfAim
      ? actor!
      : allUnits(p.run).find((u) => u.id === selectedCell.target)!
    : undefined;
  const selectedResult = selectedCell
    ? arenaResult(p.run, selectedCell, aimUnit!.id)
    : undefined;
  const foes = p.run.enemies.filter((u) => u.hp > 0);
  const targets = p.cells.filter((c) => c.move === p.selected && c.legal);
  const aimIds = new Set(
    selectedCell ? [aimUnit!.id, ...(selectedResult?.reach ?? [])] : []
  );
  const chooseCell = (c: Cell) => {
    if (!p.blocked && !p.moving && c.legal) p.onAim(c.move, c.target);
  };
  const cast = [...p.shown.enemies, ...squadOrder(p.shown)];
  function figure(u: Unit) {
    const index = u.enemy
      ? p.shown.enemies.findIndex((x) => x.id === u.id)
      : squadOrder(p.shown).findIndex((x) => x.id === u.id);
    const n = p.shown.enemies.length;
    const x = wide
      ? u.enemy
        ? ((index + 0.5) / n) * 84 + 8
        : [16, 39, 62, 85][index]
      : landscape
      ? u.enemy
        ? ((index + 0.5) / n) * 90 + 5
        : [16, 39, 62, 85][index]
      : u.enemy
      ? n === 4
        ? [20.5, 40.5, 60.5, 79.5][index]
        : n === 3
        ? [22, 50, 78][index]
        : n === 2
        ? [28, 72][index]
        : 50
      : [22, 25.3, 52, 78][index];
    const fh = wide
      ? 144
      : landscape
      ? 44
      : u.enemy
      ? 80
      : u.id === "Ve"
      ? 80
      : 74;
    const fw = wide
      ? u.id === "Ve"
        ? 192
        : 160
      : landscape
      ? 74
      : u.enemy && n === 4
      ? [70, 80, 64, 54][index]
      : u.id === "Ve"
      ? 116
      : 82;
    const y = wide
      ? u.enemy
        ? 58 + [0, 12, 0, 28][index]
        : stageHeight - 244 + [0, 18, 0, 18][index]
      : landscape
      ? u.enemy
        ? 34
        : 132 + (index % 2) * 12
      : u.enemy
      ? n === 1
        ? 54
        : [30, 54, 26, 78][index]
      : [178, 330, 200, 298][index];
    const state = p.shown.enemies
      .concat(p.shown.team)
      .find((t) => t.id === u.id)!;
    const friendly =
      !p.busy && !u.enemy && u.id !== actor?.id
        ? p.cells.filter(
            (c) =>
              c.legal &&
              c.target === u.id &&
              c.projection?.effects.some(
                (e) =>
                  e.actorId === actor?.id &&
                  e.targetId === u.id &&
                  e.chance !== 0 &&
                  ["remove", "restore", "protect"].includes(e.effect.support)
              ) &&
              c.projection?.branches.some((b) =>
                b.recipients.some(
                  (r) =>
                    r.id === u.id &&
                    (r.removed.length || r.gain || r.wardAfter !== r.wardBefore)
                )
              )
          )
        : [];
    const result = selectedCell
      ? arenaResult(p.run, selectedCell, u.id)
      : undefined;
    const notes =
      !p.busy && !u.enemy && actor
        ? actor.moves.flatMap((m, i) => {
            const cells = p.cells.filter(
              (c) =>
                c.move === i &&
                c.legal &&
                p.run.enemies.some((e) => e.id === c.target)
            );
            const changed = cells.flatMap((c) => {
              if (!c.projection) return [];
              const vectors = c.projection.branches.map((b, j) => ({
                r: directChange(
                  {
                    move: i,
                    recipient: u.id,
                    cells: [c],
                    actorId: actor.id,
                    run: p.run,
                  },
                  c.projection!,
                  j
                ),
                p: b.probability,
              }));
              const loss = Math.max(0, ...vectors.map((v) => v.r.loss)),
                gain = Math.max(0, ...vectors.map((v) => v.r.gain));
              const chance = vectors
                .filter((v) => v.r.loss > 0)
                .reduce((n, v) => n + v.p, 0);
              return loss || gain
                ? [
                    {
                      aim: c.target,
                      text: loss
                        ? `${
                            chance < 0.999
                              ? `${Math.round(chance * 100)}%: `
                              : ""
                          }lose ${displayHP(loss)} HP`
                        : `+${displayHP(gain)} HP`,
                    },
                  ]
                : [];
            });
            return [...new Set(changed.map((c) => c.text))].map(
              (text) =>
                `${m.name}: ${text}${
                  changed.length < cells.length
                    ? ` on ${changed
                        .filter((c) => c.text === text)
                        .map((c) => c.aim)
                        .join("/")}`
                    : ""
                }`
            );
          })
        : [];
    const charge =
      u.charge !== null && u.hp > 0 ? moveAt(u, u.chargeMove).name : "";
    const isActor = u.id === (p.busy ? p.actingId : actor?.id);
    return (
      <article
        key={u.id}
        data-unit={u.id}
        data-slot={index}
        className="absolute text-arena"
        style={{
          left: `${x}%`,
          top: y,
          width: fw,
          transform: "translateX(-50%)",
        }}
      >
        <span
          className={`absolute inset-x-2 rounded-full border-2 ${
            isActor ? "border-ink bg-ink/30" : "border-transparent bg-glass/70"
          } ${
            aimIds.has(u.id) ? "outline-2 outline-offset-4 outline-ink" : ""
          }`}
          style={{ top: fh - 8, height: 16 }}
          data-actor-light={isActor || undefined}
        />
        <button
          data-battle-figure={u.id}
          className="relative block w-full border-0 bg-transparent p-0 focus-visible:ring-2 focus-visible:ring-viable-hi"
          style={{
            height: fh,
            opacity: u.hp > 0 ? 1 : 0.15,
            transition: p.reduced ? "none" : "opacity 200ms ease-in-out",
          }}
          disabled={
            p.blocked ||
            p.moving ||
            !(selfAim
              ? u.id === actor?.id
              : targets.some((c) => c.target === u.id))
          }
          aria-label={`Aim at ${unitName(u)}`}
          onClick={() => {
            const c = selfAim
              ? targets[0]
              : targets.find((c) => c.target === u.id);
            if (c) chooseCell(c);
          }}
        >
          <Art u={u} />
        </button>
        {charge && u.enemy && (
          <div
            data-charge={u.id}
            style={{
              width: !wide && !landscape && n === 4 ? 76 : landscape ? 120 : 96,
            }}
            className="absolute bottom-full left-1/2 -translate-x-1/2 border border-dashed border-ink bg-glass px-1 text-center leading-tight"
          >
            Winding up · {charge}
          </div>
        )}
        <div
          data-plate={u.id}
          className="relative left-1/2 -translate-x-1/2 mt-1 border border-ink-2 bg-glass/95 px-1 py-0.5 text-center leading-none"
          style={{
            width: wide ? 124 : landscape ? 88 : u.enemy && n === 4 ? 76 : 90,
            opacity: u.hp > 0 ? 1 : 0.55,
            maxHeight: landscape ? p.height - 88 - y - fh - 4 : undefined,
            overflowY: landscape ? "auto" : undefined,
          }}
        >
          <strong
            data-creature-name
            className="block font-legend leading-tight"
          >
            {unitName(u)}
          </strong>
          <div className="relative mt-0.5 h-3.5 border border-ink-2 bg-s1">
            <span
              className="absolute inset-y-0 left-0 bg-ink"
              style={{ width: `${(100 * state.hp) / state.max}%` }}
            />
            {result && result.loss > 0 && (
              <span
                data-aim-outcome
                className="absolute inset-y-0"
                style={{
                  left: `${(100 * result.after) / state.max}%`,
                  width: `${
                    (100 * Math.min(state.hp, result.loss)) / state.max
                  }%`,
                  background:
                    "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink) 2px 4px)",
                }}
              />
            )}
            <b
              data-health={u.id}
              className="absolute left-0 top-0 bg-glass px-0.5 font-body leading-none"
            >
              {displayHP(state.hp)}
            </b>
          </div>
          <div className="flex flex-wrap justify-center gap-0.5 pt-0.5">
            {charge && !u.enemy && (
              <span
                className="border border-dashed border-ink px-0.5"
                title={charge}
              >
                Charging
              </span>
            )}
            {u.ward && (
              <span className="border border-double border-ink px-0.5">
                Guard
              </span>
            )}
            {u.conditions.map((c, i) => (
              <span
                key={i}
                data-condition={c.status}
                title={conditionRule(c, u)}
                className={`border border-ink-2 px-0.5 leading-tight ${
                  c.remaining === Infinity ? "border-double" : ""
                }`}
              >
                {cap(c.status)}
              </span>
            ))}
          </div>
          {p.events
            ?.filter(
              (f) =>
                (f.event?.targetId ?? f.event?.actorId) === u.id &&
                ["broken", "blocked"].includes(f.event?.kind ?? "")
            )
            .map((f, i) => (
              <span
                key={i}
                data-observed-break
                className="block border border-dashed border-ink leading-tight"
              >
                {f.event?.kind === "broken" ? "Charge broken" : "Turn blocked"}
              </span>
            ))}
          {(landscape || !["B", "Ve"].includes(u.id)) &&
            notes.map((text) => (
              <span key={text} data-side-effect className="block leading-tight">
                {text}
              </span>
            ))}
        </div>
        {!landscape && ["B", "Ve"].includes(u.id) && notes.length > 0 && (
          <aside
            data-side-effect-for={u.id}
            className="absolute border border-ink-2 bg-glass/95 p-0.5 leading-none"
            style={
              wide
                ? {
                    left: u.id === "B" ? -164 : -152,
                    top: 0,
                    width: u.id === "B" ? 156 : 144,
                  }
                : { left: u.id === "B" ? -105 : 118, top: 56, width: 100 }
            }
          >
            <b>{u.name}</b>
            {notes.map((text) => (
              <span key={text} data-side-effect className="block mt-0.5">
                {text}
              </span>
            ))}
          </aside>
        )}
        {friendly.map((c) => (
          <button
            key={c.move}
            data-friendly-tag={u.id}
            disabled={p.blocked || p.moving}
            onClick={() => chooseCell(c)}
            className="absolute z-10 min-h-11 border border-ink bg-ink px-1 text-glass leading-tight"
            style={{
              left: wide ? -184 : landscape ? -7 : -118,
              top: landscape ? 110 : wide ? fh + 24 : fh + 40,
              width: wide ? 176 : landscape ? 88 : 112,
            }}
            aria-label={`${actor && moveAt(actor, c.move).name} on ${
              u.name
            }: ${arenaResult(p.run, c).lines.join(". ")}`}
          >
            {landscape ? (
              `Help ${u.name}`
            ) : (
              <>
                {actor && moveAt(actor, c.move).name}
                <br />
                {u.name}: {arenaResult(p.run, c).lines.join(". ")}
              </>
            )}
          </button>
        ))}
      </article>
    );
  }
  const rank = (id: string) =>
    (p.shown.tieOrder.indexOf(id) -
      p.shown.tieCursor +
      p.shown.tieOrder.length) %
    p.shown.tieOrder.length;
  const rail = [...p.shown.slots, ...p.shown.preparing]
    .filter((s) => cast.some((u) => u.id === s.actorId && u.hp > 0))
    .sort((a, b) => a.due - b.due || rank(a.actorId) - rank(b.actorId));
  const ids = [
    ...new Set([
      p.busy ? p.actingId : actor?.id,
      ...rail.map((s) => s.actorId),
    ]),
  ]
    .filter(Boolean)
    .slice(0, 6);
  return (
    <>
      <nav
        aria-label="Timeline"
        className="absolute inset-x-0 top-11 z-20 flex h-11 items-center justify-center gap-2 border-b border-edge-strong bg-s0"
      >
        {ids.map((id, i) => {
          const u = cast.find((u) => u.id === id);
          return (
            u && (
              <React.Fragment key={id}>
                {i > 0 && <span aria-hidden>›</span>}
                <span
                  title={unitName(u)}
                  data-turn={id}
                  className={`relative block h-9 w-11 border bg-glass p-0.5 ${
                    i === 0
                      ? "border-ink outline-1 outline-offset-1 outline-ink"
                      : "border-edge-strong"
                  }`}
                >
                  <Art u={u} />
                  <b className="absolute right-0 bottom-0 bg-glass px-0.5 leading-none">
                    {u.id}
                  </b>
                </span>
              </React.Fragment>
            )
          );
        })}
      </nav>
      <div
        className="absolute left-0 top-[88px] bottom-0 overflow-hidden"
        style={{ right: landscape ? "52%" : 0 }}
        aria-label="Facility battle"
        inert={p.blocked && !p.busy ? true : undefined}
      >
        <section
          data-stage
          data-moving={p.moving}
          data-camera={p.mode}
          aria-label="Arena"
          inert={p.blocked || p.moving ? true : undefined}
          className="absolute inset-0 origin-top"
          style={{
            transform: full
              ? `translateY(${
                  wide ? 12 : landscape ? 0 : 28
                }px) scale(${scale})`
              : "translateY(0px) scale(1)",
            transition: p.reduced ? "none" : "transform 300ms ease-in-out",
            willChange: p.moving ? "transform" : "auto",
          }}
        >
          <div
            className="absolute -inset-24 -z-10 bg-cover bg-center"
            style={{
              backgroundImage: `url('/assets/powerworks/facility-angle-${
                p.shown.room + 1
              }.webp')`,
            }}
          />
          {cast.map(figure)}
        </section>
      </div>
      <section
        aria-label="Action console"
        data-console
        data-console-phase={p.busy ? "act" : move ? "aiming" : "choosing"}
        inert={(p.blocked && !p.busy) || p.held ? true : undefined}
        className="absolute right-0 bottom-0 z-30 border-t border-ink-2 bg-s1/95 p-2"
        style={{
          left: landscape ? "48%" : 0,
          height: consoleHeight,
          transform:
            full && !landscape
              ? `translateY(${consoleHeight - 104}px)`
              : "translateY(0px)",
          transition: p.reduced ? "none" : "transform 300ms ease-in-out",
          willChange: p.moving && !landscape ? "transform" : "auto",
        }}
      >
        <div
          className="relative mx-auto max-w-6xl"
          style={{ height: (full && !landscape ? 104 : consoleHeight) - 17 }}
        >
          {p.busy ? (
            p.playback
          ) : actor && p.run.phase === "planning" ? (
            move ? (
              <>
                <div className="flex items-start justify-between border-b border-edge-strong">
                  <h2 className="font-legend text-subhead leading-tight">
                    {move.name}
                  </h2>
                  <Button
                    variant="ghost"
                    className="min-h-11 min-w-11 shrink-0"
                    aria-label={`Details for ${move.name}`}
                    onClick={() => setInfo(p.selected)}
                  >
                    i
                  </Button>
                </div>
                <p data-aim-copy className="mt-3 leading-tight">
                  {selectedCell
                    ? `${unitName(aimUnit!)}: ${selectedResult!.lines.join(
                        ". "
                      )}.`
                    : "Choose one enemy in the arena."}
                </p>
                <div className="absolute inset-x-0 bottom-1 grid grid-cols-[100px_1fr] gap-2">
                  <Button
                    variant="secondary"
                    className="min-h-14 whitespace-normal leading-tight"
                    onClick={p.onBack}
                  >
                    Back to moves
                  </Button>
                  <Button
                    data-confirm
                    className="min-h-14 whitespace-normal leading-tight"
                    disabled={!selectedCell || p.moving}
                    onClick={p.onConfirm}
                  >
                    Confirm {move.name}
                    {selectedCell ? ` on ${unitName(aimUnit!)}` : ""}
                  </Button>
                </div>
              </>
            ) : (
              <>
                <div className="flex h-6 items-center justify-between leading-none">
                  <strong>{actor.name}</strong>
                  <span>Tap a result to aim</span>
                </div>
                <div className="grid gap-0.5">
                  {[
                    ...actor.moves.map((m, i) => ({ m, i })),
                    ...(p.cells.some((c) => c.move === -1)
                      ? [{ m: moveAt(actor, -1), i: -1 }]
                      : []),
                  ].map(({ m, i }) => {
                    const cells = p.cells.filter((c) => c.move === i),
                      legal = cells.filter((c) => c.legal);
                    const enemyCells = foes
                      .map((u) => cells.find((c) => c.target === u.id))
                      .filter((c): c is Cell => !!c);
                    const self = m.effects.every((e) => e.recipient === "self")
                      ? legal[0]
                      : undefined;
                    const same =
                      enemyCells.length > 0 &&
                      enemyCells.every(
                        (c) =>
                          JSON.stringify(arenaResult(p.run, c).lines) ===
                          JSON.stringify(
                            arenaResult(p.run, enemyCells[0]).lines
                          )
                      );
                    const enemyChoices = enemyCells.filter(
                      (c) => c.legal
                    ).length;
                    const shared = self || same || !legal.length;
                    const display = self
                      ? [self]
                      : !legal.length
                      ? [cells[0]]
                      : same
                      ? [enemyCells[0]]
                      : enemyCells;
                    return (
                      <div
                        key={i}
                        data-move-row={i}
                        className="grid min-h-11 grid-cols-[124px_minmax(0,1fr)] gap-1 border-t border-edge-strong pt-0.5 lg:grid-cols-[260px_minmax(0,1fr)]"
                      >
                        <div className="grid grid-cols-[minmax(0,1fr)_44px] items-center">
                          <button
                            data-move={i}
                            onMouseEnter={() => p.onHover(i)}
                            onMouseLeave={() => p.onHover(null)}
                            onFocus={() => p.onHover(i)}
                            onBlur={() => p.onHover(null)}
                            className="min-h-11 text-left font-legend leading-none"
                            disabled={!legal.length || p.moving}
                            onClick={() =>
                              p.onAim(
                                i,
                                self?.target ??
                                  (legal.length === 1 ? legal[0].target : null)
                              )
                            }
                          >
                            {m.name}
                          </button>
                          <Button
                            variant="ghost"
                            className="min-h-11 min-w-11 p-0"
                            aria-label={`Details for ${m.name}`}
                            onClick={() => setInfo(i)}
                          >
                            i
                          </Button>
                        </div>
                        <div
                          className="grid gap-0.5 text-arena"
                          style={{
                            gridTemplateColumns: `repeat(${
                              shared ? 1 : display.length
                            },minmax(0,1fr))`,
                          }}
                        >
                          {display.filter(Boolean).map((c) => {
                            const result = arenaResult(
                              p.run,
                              c,
                              self ? actor.id : c.target
                            );
                            const u = allUnits(p.run).find(
                              (u) => u.id === c.target
                            )!;
                            return (
                              <button
                                key={c.target}
                                data-result={`${i}-${c.target}`}
                                data-result-label
                                className="flex min-h-11 min-w-11 flex-col items-center justify-center border border-edge-strong bg-s2 px-0.5 leading-none focus-visible:ring-2 focus-visible:ring-viable-hi disabled:opacity-60"
                                disabled={!c.legal || p.moving}
                                onClick={() =>
                                  p.onAim(
                                    i,
                                    shared &&
                                      !self &&
                                      enemyChoices > 1 &&
                                      !m.area
                                      ? null
                                      : c.target
                                  )
                                }
                              >
                                {!shared && <b>{c.target}</b>}
                                {result.loss > 0 && (
                                  <Loss hp={u.hp} loss={result.loss} />
                                )}
                                <span>
                                  {result.lines
                                    .filter((l) => !l.startsWith("If slow"))
                                    .map((l, j) => (
                                      <span className="block" key={j}>
                                        {l.replace(" if bind lands", "")}
                                      </span>
                                    ))}
                                  {shared &&
                                  !self &&
                                  enemyChoices > 1 &&
                                  !m.area &&
                                  c.legal ? (
                                    <span className="block">
                                      Choose 1 enemy
                                    </span>
                                  ) : null}
                                </span>
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </>
            )
          ) : (
            <p>{p.run.phase === "camp" ? "Sector cleared" : "Run complete"}</p>
          )}
        </div>
      </section>
      <Dialog
        open={info !== null}
        onOpenChange={(open: boolean) => {
          if (!open) setInfo(null);
        }}
      >
        <DialogContent
          showCloseButton={false}
          className="max-h-[90dvh] overflow-y-auto text-small [&_button]:min-h-11 [&_button]:min-w-11"
        >
          <DialogTitle>
            {actor && info !== null ? moveAt(actor, info).name : "Move details"}
          </DialogTitle>
          <DialogDescription asChild>
            <div>
              {actor && info !== null && (
                <>
                  <p>
                    {moveDescription(actor, moveAt(actor, info))
                      .replace(/\d+ rounds? cooldown\.?/g, "")
                      .replace(/rounds/g, "own turns")
                      .replace(/round/g, "own turn")}
                  </p>
                  <p className="mt-2">
                    {movePrice(
                      moveAt(actor, info),
                      actor.charge !== null && actor.chargeMove === info
                    ).join(". ")}
                  </p>
                  {p.cells
                    .filter((c) => c.move === info && c.legal)
                    .flatMap((c) => c.projection?.effects ?? [])
                    .filter(
                      (e) =>
                        e.actorId === actor.id &&
                        (e.effect.support === "status" ||
                          e.effect.support === "bind")
                    )
                    .filter(
                      (e, i, a) =>
                        a.findIndex((x) => x.effect.key === e.effect.key) === i
                    )
                    .map((e) => (
                      <p key={e.effect.key}>
                        {e.ruleChance < 1
                          ? `${cap(
                              e.effect.status ?? e.effect.support
                            )}: ${Math.round(
                              e.ruleChance * 100
                            )}% chance before immunity; ${Math.round(
                              (1 - e.ruleChance) * 100
                            )}% no effect. `
                          : ""}
                        {e.duration
                          ? `Lasts ${e.duration} of the affected creature's own turns. `
                          : ""}
                        {e.effect.status === "slowed"
                          ? "If slow lands, delay the enemy's next turn."
                          : e.effect.status === "frightened"
                          ? "If fear lands, halve outgoing harm through the next own turn, even without an attack."
                          : ""}
                      </p>
                    ))}
                </>
              )}
            </div>
          </DialogDescription>
          <Button variant="secondary" onClick={() => setInfo(null)}>
            Close
          </Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
