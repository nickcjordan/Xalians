// Tier: immersive. The approved arena is one rigid stage above a phase console.
import React, { useLayoutEffect, useRef, useState } from "react";
import type { BlendRun, BlendFrame } from "@xalians/rules/dungeon/blend";
import { moveAt, type Unit } from "@xalians/rules/dungeon";
import { Portrait, conditionRule } from "../powerworksVisuals";
import { Info, Hourglass } from "lucide-react";
import { CreatureDetails, MoveDetails } from "./arenaDetails";
import { AttachedLabel } from "./arenaLabel";
import { ResultWords, ResultHealth, visualLayout } from "./visualResults";
import { VisualGrid } from "./visualGrid";
import { LayoutGrid } from "./layoutGrid";
import { cellConcept } from "./resultCells";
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
// Subpixel reserve keeps every scaled hit region above the 44 px floor.
const STAGE_TARGET = 44.25;
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
function plateWords(text: string) {
  const breaks: Record<string, number> = {
    hippochamp: 5,
    vespersyn: 6,
    discharge: 3,
    protected: 3,
    overheated: 4,
    corroding: 5,
    concealed: 3,
    frightened: 6,
    reinforced: 4,
    restrained: 2,
    paralyzed: 4,
    disoriented: 3,
  };
  return text.split(" ").map((word, i) => (
    <React.Fragment key={i}>
      {i > 0 ? " " : ""}
      {breaks[word.toLowerCase()] ? (
        <>
          {word.slice(0, breaks[word.toLowerCase()])}
          <wbr />
          {word.slice(breaks[word.toLowerCase()])}
        </>
      ) : (
        word
      )}
    </React.Fragment>
  ));
}

/** Uses current act vectors only. Never reads an enemy's order or charge target. */
export function arenaResult(run: BlendRun, cell: Cell, id = cell.target) {
  const u = allUnits(run).find((u) => u.id === id)!;
  if (!cell.legal)
    return {
      lines: [cell.reason ?? "Unavailable"],
      loss: 0,
      after: u.hp,
      gain: 0,
      reach: [] as string[],
    };
  if (!cell.projection)
    return {
      lines: ["Preview limit: inspect move"],
      loss: 0,
      after: u.hp,
      gain: 0,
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
  return {
    lines: [...new Set(lines)],
    loss,
    gain,
    after: Math.min(u.max, after + gain),
    reach,
  };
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

function stageSlot(u: Unit, run: BlendRun) {
  const index = u.enemy
    ? run.enemies.findIndex((x) => x.id === u.id)
    : squadOrder(run).findIndex((x) => x.id === u.id);
  const n = run.enemies.length;
  const x = u.enemy
    ? n === 4
      ? [13, 38, 63, 87][index]
      : n === 3
      ? [13, 50, 87][index]
      : n === 2
      ? [28, 72][index]
      : 50
    : [19, 24, 56, 83][index];
  const fh = u.enemy ? 74 : 80;
  const fw =
    u.enemy && n === 4 ? [70, 72, 64, 60][index] : u.id === "Ve" ? 116 : 82;
  const y = u.enemy ? 36 : [205, 384, 240, 350][index];
  return { index, n, x, y, fw, fh };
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
  log: string[];
  visualResults?: boolean;
  before?: Pick<BlendRun, "team" | "enemies">;
};
export function Arena(p: Props) {
  const recentActs = useRef<HTMLOListElement>(null);
  const newestAct = p.log.at(-1);
  useLayoutEffect(() => {
    if (recentActs.current) recentActs.current.scrollTop = 0;
  }, [newestAct, p.log.length]);
  const [info, setInfo] = useState<number | null>(null);
  const [hoverCell, setHoverCell] = useState<Cell | null>(null);
  const [creatureSheet, setCreatureSheet] = useState<string | null>(null);
  const [focus, setFocus] = useState<{ actor?: string; id: string } | null>(
    null
  );
  const [moveFocus, setMoveFocus] = useState<{
    actor?: string;
    unit: string;
    index: number;
  } | null>(null);
  const landscape = p.height <= 500,
    wide = p.width >= 1280 && !landscape;
  const panelWidth = wide ? 360 : 0;
  const playWidth = p.width - panelWidth;
  const layout = p.visualResults ? visualLayout() : null;
  const artCells = ["forecast", "pips2", "pips3", "pips4"].includes(cellConcept() ?? "");
  // Short viewports keep the cast readable by placing names beside the results.
  const fallback = p.cells.some((c) => c.move === -1);
  const compactLayout = landscape || (wide && p.height < 850) || fallback;
  const shortDesktop = wide && p.height < 850;
  const fallbackRowHeight = !fallback
    ? undefined
    : landscape
    ? 54
    : wide
    ? shortDesktop
      ? 60
      : layout === "a"
      ? 64
      : layout === "b"
      ? 60
      : 68
    : layout === "a"
    ? 60
    : layout === "b"
    ? 57
    : 64;
  // Keep one tray and rigid stage fit through every actor and playback phase.
  const consoleHeight = landscape
    ? p.height - 88
    : layout && artCells && !wide
    ? 368
    : layout
    ? wide
      ? shortDesktop
        ? 336
        : layout === "a"
        ? 352
        : layout === "b"
        ? 336
        : 376
      : layout === "a"
      ? 336
      : layout === "b"
      ? 320
      : 352
    : (wide ? 292 : 340) + (p.visualResults ? (wide ? 72 : 44) : 0);
  const stageHeight = landscape ? p.height - 88 : p.height - 88 - consoleHeight;
  const stageWidth = landscape ? playWidth * 0.42 : playWidth;
  // One 390 x 560 scene at every viewport. Only its enclosing rigid scale changes.
  const fit = Math.min(stageWidth / 390, stageHeight / 560, 1.5);
  const full = p.mode === "camera" && p.full;
  // A gentler desktop move uses the spare width without cutting off outer slots.
  // Landscape's 44 px plates leave little spare height for a camera push.
  const scale = wide ? 1.05 : landscape ? 1.02 : 1.26;
  const currentId = p.busy ? p.actingId : p.actor?.id;
  const actor = p.actor,
    move = actor && p.selected !== null ? moveAt(actor, p.selected) : undefined;
  const focused =
    allUnits(p.shown).find(
      (u) => u.id === (focus?.actor === currentId ? focus?.id : currentId)
    ) ?? actor;
  const focusedMoveUnit =
    allUnits(p.shown).find(
      (u) =>
        u.id === (moveFocus?.actor === currentId ? moveFocus?.unit : currentId)
    ) ?? actor;
  const focusedMove =
    p.selected ??
    (moveFocus && moveFocus.actor === currentId ? moveFocus.index : 0);
  const focusMove = (u: Unit, index: number) =>
    setMoveFocus({ actor: currentId, unit: u.id, index });
  const showInfo = (index: number) => {
    if (actor) focusMove(actor, index);
    if (!wide) setInfo(index);
  };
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
  const previewCell =
    selectedCell ??
    (p.visualResults && !p.busy && p.cells.includes(hoverCell!)
      ? hoverCell
      : undefined);
  const previewResult = previewCell
    ? arenaResult(p.run, previewCell)
    : undefined;
  const foes = p.run.enemies.filter((u) => u.hp > 0);
  const targets = p.cells.filter((c) => c.move === p.selected && c.legal);
  const aimIds = new Set(
    selectedCell
      ? [aimUnit!.id, ...(selectedResult?.reach ?? [])]
      : previewCell
      ? [previewCell.target, ...(previewResult?.reach ?? [])]
      : []
  );
  const chooseCell = (c: Cell) => {
    if (!p.blocked && !p.moving && c.legal) p.onAim(c.move, c.target);
  };
  const cast = [...p.shown.enemies, ...squadOrder(p.shown)];
  function figure(u: Unit) {
    const { index, n, x, y, fw, fh } = stageSlot(u, p.shown);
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
    const result = previewCell
      ? arenaResult(p.run, previewCell, u.id)
      : undefined;
    const prior =
      p.before &&
      [...p.before.team, ...p.before.enemies].find((old) => old.id === u.id);
    const delta = p.visualResults && p.busy && prior ? state.hp - prior.hp : 0;
    const removed =
      p.visualResults && p.busy && prior
        ? prior.conditions.filter(
            (c) => !state.conditions.some((now) => now.status === c.status)
          )
        : [];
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
    const notesByEffect = new Map<string, string[]>();
    for (const note of notes) {
      const split = note.indexOf(": ");
      const effect = note.slice(split + 2);
      notesByEffect.set(effect, [
        ...(notesByEffect.get(effect) ?? []),
        note.slice(0, split),
      ]);
    }
    const groupedNotes = [...notesByEffect].map(
      ([effect, names]) => `${names.join(", ")}: ${effect}`
    );
    const charge =
      u.charge !== null && u.hp > 0 ? moveAt(u, u.chargeMove).name : "";
    const isActor = u.id === currentId;
    const compactPlate =
      p.visualResults &&
      landscape &&
      ((u.enemy && n === 4 && index < 3) || (!!layout && u.id === "B"));
    const subdued = currentId !== undefined && !isActor;
    // Living targets stay opaque. Waiting is lighting, not concealment.
    const targetReady = !p.busy && u.enemy && u.hp > 0;
    const plateWidth =
      u.enemy && n === 4
        ? landscape
          ? (index === 3 ? 84 : 52) / fit
          : Math.max(
              90,
              (layout && index === 3 ? 70 : p.visualResults ? 60 : 68) / fit
            )
        : u.enemy
        ? Math.max(100, (n <= 2 ? 84 : charge ? 80 : 60) / fit)
        : landscape
        ? Math.max(
            100,
            (u.id === "H"
              ? 62
              : p.visualResults && u.id === "B"
              ? layout
                ? 80
                : 112
              : 72) / fit
          )
        : p.visualResults
        ? Math.max(100, 80 / fit)
        : 100;
    // The outer plate uses empty floor at the edge, never a different creature slot.
    const plateOffset =
      layout && !landscape && u.enemy && n === 4 && index === 3
        ? 4 / fit
        : landscape
        ? (u.enemy && n === 4 && index === 3 ? 22 : u.id === "B" ? 12 : 0) / fit
        : p.visualResults &&
          wide &&
          fit < 0.7 &&
          u.enemy &&
          n === 4 &&
          index === 3
        ? 4 / fit
        : 0;
    const plateTop = y + fh + 4;
    const limits = cast
      .filter((other) => other.id !== u.id)
      .map((other) => stageSlot(other, p.shown))
      .filter(
        (slot) =>
          Math.abs((slot.x - x) * 3.9 - plateOffset) <
          (plateWidth + Math.max(slot.fw, STAGE_TARGET / fit)) / 2
      )
      .map((slot) => slot.y - Math.max(0, STAGE_TARGET / fit - slot.fh) / 2)
      .filter((top) => top >= plateTop)
      .map((top) => top - plateTop - 4);
    const plateLimit = Math.max(
      STAGE_TARGET / Math.min(1, fit),
      Math.min(560 - plateTop - (landscape ? 10 : 0), ...limits)
    );
    return (
      <article
        key={u.id}
        data-unit={u.id}
        data-slot={index}
        className="absolute leading-tight"
        hidden={
          u.enemy &&
          u.hp <= 0 &&
          !p.events?.some(
            (f) => f.event?.targetId === u.id && f.event?.kind === "hit"
          )
        }
        style={{
          left: `${x}%`,
          top: y,
          width: fw,
          transform: "translateX(-50%)",
          fontSize: `calc(var(--text-arena) / ${Math.min(1, fit)})`,
        }}
        onMouseEnter={() => {
          if (wide) setFocus({ actor: currentId, id: u.id });
        }}
      >
        <span
          aria-hidden="true"
          data-side-shape={u.enemy ? "angular" : "round"}
          className="pointer-events-none absolute border border-ink/40 bg-glass/70"
          style={{
            left: -8,
            right: -8,
            top: fh - 11,
            height: 20,
            borderRadius: u.enemy ? 0 : "50%",
            clipPath: u.enemy
              ? "polygon(12% 0,88% 0,100% 50%,88% 100%,12% 100%,0 50%)"
              : undefined,
          }}
        />
        {aimIds.has(u.id) && (
          <svg
            aria-hidden="true"
            data-aim-outline={u.id}
            viewBox="0 0 100 24"
            className="pointer-events-none absolute overflow-visible"
            style={{ left: -12, top: fh - 13, width: fw + 24, height: 26 }}
          >
            {u.enemy ? (
              <path
                d="M12 2H88L98 12L88 22H12L2 12Z"
                fill="none"
                stroke="var(--color-ink)"
                strokeWidth={3 / fit}
                vectorEffect="non-scaling-stroke"
              />
            ) : (
              <ellipse
                cx="50"
                cy="12"
                rx="48"
                ry="10"
                fill="none"
                stroke="var(--color-ink)"
                strokeWidth={3 / fit}
                vectorEffect="non-scaling-stroke"
              />
            )}
          </svg>
        )}
        <span
          aria-hidden="true"
          data-actor-light={isActor || undefined}
          ref={(el) => {
            // Reduced motion keeps an in-place light crossfade, with no travel.
            if (el && p.reduced)
              el.style.setProperty("transition-duration", "160ms", "important");
          }}
          data-actor-side={isActor ? (u.enemy ? "enemy" : "squad") : undefined}
          className="pointer-events-none absolute border-ink bg-ink/80"
          style={{
            left: -24,
            right: -24,
            top: fh - 15,
            height: 30,
            border: `${3 / fit}px double var(--color-ink)`,
            boxShadow:
              "0 0 20px 6px color-mix(in srgb,var(--color-ink) 65%,transparent)",
            borderRadius: u.enemy ? 0 : "50%",
            clipPath: u.enemy
              ? "polygon(12% 0,88% 0,100% 50%,88% 100%,12% 100%,0 50%)"
              : undefined,
            opacity: isActor ? 1 : 0,
            transition: "opacity 200ms ease-in-out",
          }}
        />
        <span
          aria-hidden="true"
          data-actor-beam={isActor || undefined}
          className="pointer-events-none absolute"
          style={{
            left: -18,
            right: -18,
            top: -18,
            height: fh + 20,
            background:
              "linear-gradient(to top,color-mix(in srgb,var(--color-ink) 35%,transparent),transparent)",
            clipPath: "polygon(30% 0,70% 0,100% 100%,0 100%)",
            opacity: isActor ? 1 : 0,
            transition: "opacity 200ms ease-in-out",
          }}
        />
        {isActor && (
          <span
            aria-hidden="true"
            data-actor-pointer
            className="pointer-events-none absolute left-1/2 z-10 -translate-x-1/2 border-x-transparent border-t-ink"
            style={{
              top: landscape ? 0 : -16 / fit,
              borderLeftWidth: 11 / fit,
              borderRightWidth: 11 / fit,
              borderTopWidth: 12 / fit,
            }}
          />
        )}
        <div className="relative" style={{ height: fh }}>
          <button
            data-battle-figure={u.id}
            data-turn-emphasis={
              isActor ? "current" : subdued ? "waiting" : undefined
            }
            className="absolute left-1/2 top-1/2 block -translate-x-1/2 -translate-y-1/2 border-0 bg-transparent p-0 focus-visible:ring-2 focus-visible:ring-viable-hi"
            style={{
              height: Math.max(fh, STAGE_TARGET / fit),
              width: Math.max(fw, STAGE_TARGET / fit),
              opacity: u.hp > 0 ? 1 : 0.15,
              filter: isActor
                ? "brightness(1.45) drop-shadow(0 0 3px var(--color-ink))"
                : subdued && !targetReady
                ? "brightness(0.58) contrast(0.88)"
                : "none",
              transition: p.reduced ? "none" : "opacity 200ms ease-in-out",
            }}
            disabled={
              p.blocked ||
              p.moving ||
              u.hp <= 0 ||
              (!!move &&
                !(selfAim
                  ? u.id === actor?.id
                  : targets.some((c) => c.target === u.id)))
            }
            aria-label={`${move ? "Aim at" : "Details for"} ${unitName(u)}`}
            onFocus={() => {
              if (wide) setFocus({ actor: currentId, id: u.id });
            }}
            onClick={() => {
              setFocus({ actor: currentId, id: u.id });
              if (!move) {
                if (!wide) setCreatureSheet(u.id);
                return;
              }
              const c = selfAim
                ? targets[0]
                : targets.find((c) => c.target === u.id);
              if (c) chooseCell(c);
            }}
          >
            <span
              className="absolute left-1/2 top-1/2 block -translate-x-1/2 -translate-y-1/2"
              style={{ width: fw, height: fh }}
            >
              <Art u={u} />
            </span>
          </button>
        </div>
        <div
          className="relative -translate-x-1/2 mt-1 text-center leading-none"
          style={{ width: plateWidth, left: `calc(50% + ${plateOffset}px)` }}
        >
          <button
            type="button"
            data-plate={u.id}
            data-creature-info={u.id}
            aria-label={`Inspect ${unitName(u)}`}
            disabled={p.blocked || p.moving || u.hp <= 0}
            onFocus={
              p.visualResults
                ? () => setFocus({ actor: currentId, id: u.id })
                : undefined
            }
            onClick={() => {
              setFocus({ actor: currentId, id: u.id });
              if (!wide) setCreatureSheet(u.id);
            }}
            className={`block w-full border px-1 ${
              compactPlate ? "py-0" : "py-0.5"
            } focus-visible:ring-2 focus-visible:ring-viable-hi ${
              isActor
                ? "border-ink bg-ink text-glass"
                : subdued
                ? "border-edge-strong bg-glass/95 text-ink-2"
                : "border-ink-2 bg-glass/95"
            }`}
            style={{
              minHeight: STAGE_TARGET / Math.min(1, fit),
              opacity: u.hp > 0 ? 1 : 0.55,
              maxHeight: plateLimit,
              overflowY: "auto",
              outline: isActor
                ? `${3 / fit}px solid var(--color-ink)`
                : undefined,
              outlineOffset: isActor ? 2 / fit : undefined,
            }}
          >
            <strong
              data-creature-name
              className={`block font-legend ${
                compactPlate && !u.enemy
                  ? "leading-tight"
                  : p.visualResults &&
                    (u.enemy || landscape || (wide && fit < 0.7))
                  ? "leading-none"
                  : "leading-tight"
              } [overflow-wrap:normal] [word-break:normal]`}
            >
              {compactPlate ? (
                <>
                  {u.enemy ? u.id : "Bio"}{" "}
                  <span
                    data-health={u.id}
                    className={
                      layout ? "inline-block font-body leading-none" : undefined
                    }
                  >
                    {displayHP(state.hp)}
                  </span>
                </>
              ) : u.enemy ? (
                p.visualResults &&
                p.shown.enemies.filter(
                  (x) => x.hp > 0 && x.species === u.species
                ).length === 1 ? (
                  cap(u.species)
                ) : (
                  unitName(u)
                )
              ) : (
                { Vo: "Volt", Ve: "Vesper", H: "Hippo", B: "Bio" }[u.id] ??
                u.name
              )}
            </strong>
            {charge && u.enemy && (
              <span
                data-charge={u.id}
                className="block border-b border-dashed border-ink-2 pb-1 leading-tight [overflow-wrap:anywhere]"
              >
                <span
                  className={
                    landscape && !p.visualResults ? "sr-only" : undefined
                  }
                >
                  Winding up ·{" "}
                </span>
                {landscape && !p.visualResults && (
                  <Hourglass
                    aria-hidden="true"
                    className="mx-auto block"
                    style={{ width: 14 / fit, height: 14 / fit }}
                  />
                )}
                <span
                  className={
                    p.visualResults &&
                    result?.lines.some(
                      (line) =>
                        line === "Breaks charge if effect lands" ||
                        line.startsWith("Blocks this")
                    )
                      ? "line-through decoration-2"
                      : undefined
                  }
                >
                  {charge}
                </span>
              </span>
            )}
            <div
              className={`relative ${
                compactPlate ? "mt-0" : "mt-0.5"
              } border border-ink-2 bg-s1`}
              style={{
                height:
                  (compactPlate ? (u.enemy ? 6 : 4) : 14) / Math.min(1, fit),
              }}
            >
              <span
                className={`absolute inset-y-0 left-0 ${
                  subdued ? "bg-ink-2" : "bg-ink"
                }`}
                style={{
                  width: `${(100 * state.hp) / state.max}%`,
                  transition:
                    p.visualResults && p.busy && !p.moving && !p.reduced
                      ? "width 200ms ease-out"
                      : "none",
                }}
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
                data-health={compactPlate ? undefined : u.id}
                className={
                  compactPlate
                    ? "sr-only"
                    : "absolute left-0 top-0 bg-glass px-0.5 font-body text-ink leading-none"
                }
              >
                {displayHP(state.hp)}
              </b>
            </div>
            {!!delta && (
              <span
                data-landed-health={u.id}
                className="block border border-ink bg-ink text-glass font-bold"
              >
                {delta > 0 ? "+" : ""}
                {displayHP(delta)} HP{state.hp === 0 ? " · Defeat" : ""}
              </span>
            )}
            <div
              className={`flex flex-wrap justify-center gap-0.5 ${
                compactPlate ? "pt-0" : "pt-0.5"
              }`}
            >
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
                  className={`min-w-0 max-w-full border border-ink-2 px-0.5 ${
                    p.visualResults ? "leading-none" : "leading-tight"
                  } [overflow-wrap:anywhere] ${
                    p.visualResults &&
                    p.busy &&
                    prior &&
                    !prior.conditions.some((old) => old.status === c.status)
                      ? "bg-ink text-glass font-bold"
                      : ""
                  } ${c.remaining === Infinity ? "border-double" : ""}`}
                >
                  {plateWords(cap(c.status))}
                </span>
              ))}
              {removed.map((c, i) => (
                <span
                  key={`removed-${i}`}
                  data-removed-condition={c.status}
                  className="border border-dashed border-ink px-0.5 line-through decoration-2"
                >
                  {cap(c.status)}
                </span>
              ))}
              {p.visualResults &&
                p.events
                  ?.filter(
                    (f) =>
                      f.event?.targetId === u.id &&
                      ["resisted", "missed"].includes(f.event?.kind ?? "")
                  )
                  .map((f, i) => (
                    <span
                      key={`resisted-${i}`}
                      data-observed-resist
                      className="border border-dashed border-ink px-0.5"
                    >
                      {f.event?.status
                        ? `${cap(f.event.status)} resisted`
                        : "Resisted"}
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
                  {f.event?.kind === "broken"
                    ? "Charge broken"
                    : "Turn blocked"}
                </span>
              ))}
          </button>
          {groupedNotes.length > 0 && (
            <AttachedLabel owner={u.id} fit={fit}>
              <aside
                data-side-effect-for={u.id}
                className={`absolute border border-ink-2 bg-glass p-1 leading-[1.1] ${
                  landscape ? "font-legend" : ""
                }`}
                style={{
                  width: layout ? (landscape ? 92 : 96) : 100,
                  left: u.id === "B" ? -108 : u.id === "Ve" ? 108 : 0,
                  top: 2,
                }}
              >
                {groupedNotes.map((text) => (
                  <span key={text} data-side-effect className="block mt-0.5">
                    {text}
                  </span>
                ))}
              </aside>
            </AttachedLabel>
          )}
          {friendly.map((c) => (
            <AttachedLabel key={c.move} owner={u.id} fit={fit}>
              <button
                data-friendly-tag={u.id}
                disabled={p.blocked || p.moving}
                onClick={() => chooseCell(c)}
                className="absolute z-10 border border-ink bg-ink px-1 text-glass leading-tight focus-visible:ring-2 focus-visible:ring-viable-hi"
                style={{
                  minHeight: STAGE_TARGET / Math.min(1, fit),
                  minWidth: STAGE_TARGET / Math.min(1, fit),
                  width: landscape ? 76 : layout ? 96 : 100,
                  left: ["B", "H"].includes(u.id)
                    ? landscape
                      ? -78
                      : -108
                    : 108,
                  top: landscape ? 560 - (y + fh + 4) - 52 / fit : 14,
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
                    <span className="sr-only">{u.name}: </span>
                    {arenaResult(p.run, c).lines.join(". ")}
                  </>
                )}
              </button>
            </AttachedLabel>
          ))}
        </div>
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
        className="absolute left-0 top-11 z-20 flex h-11 items-end justify-center gap-1 border-b border-edge-strong bg-s0"
        style={{ right: panelWidth }}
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
                  data-turn-current={i === 0 || undefined}
                  data-turn-side={u.enemy ? "enemy" : "squad"}
                  className={`relative block border bg-glass p-0.5 ${
                    i === 0
                      ? "h-11 w-14 border-ink border-b-4 bg-ink/20"
                      : i < 3
                      ? "h-8 w-10 border-ink-2"
                      : "h-7 w-8 border-edge-strong opacity-65"
                  }`}
                  style={{ borderRadius: u.enemy ? undefined : "40% 40% 0 0" }}
                >
                  <Art u={u} />
                  <b className="absolute right-0 bottom-0 bg-glass px-0.5 leading-none">
                    {!p.visualResults ||
                    (u.enemy &&
                      p.shown.enemies.filter(
                        (x) => x.hp > 0 && x.species === u.species
                      ).length > 1)
                      ? u.id
                      : null}
                  </b>
                </span>
              </React.Fragment>
            )
          );
        })}
      </nav>
      <div
        className="absolute left-0 top-[88px] bottom-0 overflow-hidden"
        style={{ width: stageWidth }}
        aria-label="Facility battle"
        inert={p.blocked && !p.busy ? true : undefined}
      >
        <div
          className="absolute -inset-24 bg-cover bg-center"
          style={{
            backgroundImage: `url('/assets/powerworks/facility-angle-${
              p.shown.room + 1
            }.webp')`,
            transform: full
              ? `translateY(${
                  wide ? 12 : landscape ? 0 : 28
                }px) scale(${scale})`
              : "none",
            transformOrigin: "center 96px",
            transition: p.reduced ? "none" : "transform 300ms ease-in-out",
          }}
        />
        <div
          data-scene-fit
          className="absolute"
          style={{
            width: 390,
            height: 560,
            left: (stageWidth - 390 * fit) / 2,
            top: (stageHeight - 560 * fit) / 2,
            transform: `scale(${fit})`,
            transformOrigin: "top left",
          }}
        >
          <section
            data-stage
            data-moving={p.moving}
            data-camera={p.mode}
            aria-label="Arena"
            inert={p.blocked || p.moving ? true : undefined}
            className="absolute inset-0"
            style={{
              transform: full
                ? `translateY(${
                    (wide ? 12 : landscape ? 0 : 28) / fit
                  }px) scale(${scale})`
                : "translateY(0px) scale(1)",
              transition: p.reduced ? "none" : "transform 300ms ease-in-out",
              willChange: p.moving ? "transform" : "auto",
              transformOrigin: landscape ? "center center" : "center top",
            }}
          >
            {cast.map(figure)}
          </section>
        </div>
      </div>
      <section
        aria-label="Action console"
        data-console
        data-console-phase={p.busy ? "act" : move ? "aiming" : "choosing"}
        data-selected-move={p.selected ?? ""}
        data-aim-target={p.aim ?? ""}
        inert={(p.blocked && !p.busy) || p.held ? true : undefined}
        className={`absolute bottom-0 z-30 border-t border-ink-2 bg-s1/95 ${
          landscape ? "p-1" : "p-2"
        }`}
        style={{
          left: landscape ? stageWidth : 0,
          right: panelWidth,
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
          className={`relative mx-auto ${
            layout ? "max-w-[1200px]" : "max-w-[680px]"
          }`}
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
                    <span
                      data-aim-actor
                      className="mt-1 block text-arena text-ink-2"
                    >
                      {actor.name}
                    </span>
                  </h2>
                  <Button
                    variant="ghost"
                    className="min-h-11 min-w-11 shrink-0"
                    aria-label={`Details for ${move.name}`}
                    onClick={() => showInfo(p.selected!)}
                  >
                    <Info aria-hidden="true" className="size-4" />
                  </Button>
                </div>
                <p
                  data-aim-copy
                  className={
                    p.visualResults && selectedCell
                      ? "sr-only"
                      : "mt-3 leading-tight"
                  }
                >
                  {selectedCell
                    ? `${unitName(aimUnit!)}: ${selectedResult!.lines.join(
                        ". "
                      )}.`
                    : "Choose one enemy in the arena."}
                </p>
                {p.visualResults &&
                selectedCell &&
                selectedResult &&
                aimUnit ? (
                  <div
                    data-aim-visual
                    className="mt-3 flex items-center gap-3 border border-edge-strong bg-glass/80 p-3"
                    style={{ maxWidth: 440 }}
                  >
                    <span className="block h-12 w-14 shrink-0">
                      <Art u={aimUnit} />
                    </span>
                    <div className="min-w-0 flex-1 text-arena">
                      <strong>{unitName(aimUnit)}</strong>
                      <ResultWords
                        unit={aimUnit}
                        result={selectedResult}
                        enemies={p.run.enemies}
                      />
                      {selectedResult.reach.length > 0 && (
                        <span className="mt-1 block">
                          If slow lands, delay the enemy's next turn
                        </span>
                      )}
                    </div>
                  </div>
                ) : (
                  selectedCell &&
                  selectedResult &&
                  aimUnit && (
                    <div
                      data-aim-visual
                      className="mt-3 flex items-center gap-3 border border-edge-strong bg-glass/80 p-3"
                      style={{ maxWidth: 440, minHeight: landscape ? 88 : 130 }}
                    >
                      <span
                        className={
                          landscape
                            ? "block h-12 w-14 shrink-0"
                            : "block h-20 w-20 shrink-0"
                        }
                      >
                        <Art u={aimUnit} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <strong className="font-legend">
                          {unitName(aimUnit)}
                        </strong>
                        {selectedResult.loss > 0 || selectedResult.gain > 0 ? (
                          <div className="mt-2 grid grid-cols-[1fr_auto_1fr] items-center gap-2 font-data text-arena">
                            {[aimUnit.hp, selectedResult.after].map((hp, i) => (
                              <React.Fragment key={i}>
                                {i === 1 && (
                                  <span aria-hidden="true">&rarr;</span>
                                )}
                                <div>
                                  <span>{displayHP(hp)} HP</span>
                                  <span
                                    data-preview-health={
                                      i === 0 ? "before" : "after"
                                    }
                                    className="relative mt-1 block h-3 border border-ink-2 bg-s1"
                                  >
                                    <span
                                      className="absolute inset-y-0 left-0 bg-ink"
                                      style={{
                                        width: `${(100 * hp) / aimUnit.max}%`,
                                      }}
                                    />
                                  </span>
                                </div>
                              </React.Fragment>
                            ))}
                          </div>
                        ) : selectedCell.projection?.effects.some(
                            (e) =>
                              e.actorId === actor.id &&
                              e.targetId === aimUnit.id &&
                              e.effect.status === "frightened" &&
                              e.chance !== 0
                          ) ? (
                          <div data-preview-fear className="mt-2 text-arena">
                            <span>Outgoing harm if fear lands</span>
                            <div className="mt-1 grid grid-cols-[1fr_auto_1fr] items-center gap-2">
                              <span className="block h-3 border border-ink-2 bg-ink" />
                              <span aria-hidden="true">&rarr;</span>
                              <span className="block h-3 border border-ink-2 bg-s1">
                                <span className="block h-full w-1/2 bg-ink" />
                              </span>
                            </div>
                          </div>
                        ) : (
                          <div
                            data-preview-conditions
                            className="mt-2 flex flex-wrap items-center gap-1 text-arena"
                          >
                            {aimUnit.conditions.map((c, i) => (
                              <span
                                key={i}
                                className="border border-ink-2 px-1"
                              >
                                {cap(c.status)}
                              </span>
                            ))}
                            <span aria-hidden="true">&rarr;</span>
                            {selectedResult.lines
                              .filter((l) => !l.startsWith("If slow"))
                              .map((l) => (
                                <span
                                  key={l}
                                  className="border border-dashed border-ink px-1"
                                >
                                  {l}
                                </span>
                              ))}
                          </div>
                        )}
                      </div>
                    </div>
                  )
                )}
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
            ) : layout ? (
              <LayoutGrid
                layout={layout}
                run={p.run}
                actor={actor}
                cells={p.cells}
                wide={wide}
                landscape={compactLayout}
                rowHeight={fallbackRowHeight}
                blocked={p.moving || p.blocked}
                resultFor={(c, id) => arenaResult(p.run, c, id)}
                onChoose={chooseCell}
                onInfo={showInfo}
                onFocus={(c) => {
                  setHoverCell(c);
                  if (c) focusMove(actor, c.move);
                }}
              />
            ) : p.visualResults ? (
              <VisualGrid
                run={p.run}
                actor={actor}
                cells={p.cells}
                wide={wide}
                landscape={landscape}
                blocked={p.moving || p.blocked}
                resultFor={(c, id) => arenaResult(p.run, c, id)}
                onChoose={chooseCell}
                onInfo={showInfo}
                onFocus={(c) => {
                  setHoverCell(c);
                  if (c) focusMove(actor, c.move);
                }}
              />
            ) : (
              <>
                <div
                  className={`flex items-center justify-between leading-none ${
                    landscape ? "h-4 text-arena" : "h-6"
                  }`}
                >
                  <strong>{actor.name}</strong>
                  <span>Tap a result to aim</span>
                </div>
                <div className={`grid ${landscape ? "gap-0" : "gap-0.5"}`}>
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
                      !m.area &&
                      enemyCells.length > 0 &&
                      enemyCells.every(
                        (c) =>
                          JSON.stringify(arenaResult(p.run, c).lines) ===
                          JSON.stringify(
                            arenaResult(p.run, enemyCells[0]).lines
                          )
                      );
                    const shareResults =
                      same &&
                      (!p.visualResults ||
                        !arenaResult(p.run, enemyCells[0]).loss);
                    const enemyChoices = enemyCells.filter(
                      (c) => c.legal
                    ).length;
                    const preparing =
                      p.visualResults &&
                      enemyCells.some((c) =>
                        c.projection?.branches.some(
                          (branch) => branch.charge === "start"
                        )
                      );
                    const shared = self || shareResults || !legal.length;
                    const display = self
                      ? [self]
                      : !legal.length
                      ? [cells[0]]
                      : shareResults
                      ? [enemyCells[0]]
                      : enemyCells;
                    return (
                      <div
                        key={i}
                        data-move-row={i}
                        className={`grid min-h-11 gap-1 border-t border-edge-strong ${
                          landscape ? "pt-0" : "pt-0.5"
                        } ${
                          wide
                            ? "grid-cols-[188px_minmax(0,1fr)]"
                            : landscape
                            ? "grid-cols-[104px_minmax(0,1fr)]"
                            : "grid-cols-[124px_minmax(0,1fr)]"
                        }`}
                      >
                        <div className="grid grid-cols-[minmax(0,1fr)_44px] items-center">
                          <button
                            data-move={i}
                            onMouseEnter={() => {
                              p.onHover(i);
                              focusMove(actor, i);
                            }}
                            onMouseLeave={() => p.onHover(null)}
                            onFocus={() => {
                              p.onHover(i);
                              focusMove(actor, i);
                            }}
                            onBlur={() => p.onHover(null)}
                            className={`min-h-11 text-left font-legend leading-none ${
                              landscape ? "text-arena" : ""
                            }`}
                            disabled={!legal.length || p.moving}
                            onClick={() =>
                              p.onAim(
                                i,
                                self?.target ?? legal[0]?.target ?? null
                              )
                            }
                          >
                            {m.name}
                          </button>
                          <Button
                            variant="ghost"
                            className="min-h-11 min-w-11 p-0"
                            aria-label={`Details for ${m.name}`}
                            onClick={() => showInfo(i)}
                          >
                            <Info aria-hidden="true" className="size-4" />
                          </Button>
                        </div>
                        <div
                          className={`grid gap-0.5 ${
                            wide ? "text-small" : "text-arena"
                          }`}
                          style={{
                            gridTemplateColumns: `repeat(${
                              shared ? 1 : display.length
                            },minmax(0,1fr))`,
                          }}
                        >
                          {preparing && (
                            <span
                              data-common-windup
                              className="col-span-full border border-dashed border-ink-2 px-1 leading-tight"
                            >
                              Wind up now; no hit. Release next own turn.
                            </span>
                          )}
                          {display.filter(Boolean).map((c) => {
                            const result = arenaResult(
                              p.run,
                              c,
                              self ? actor.id : c.target
                            );
                            const u = allUnits(p.run).find(
                              (u) =>
                                u.id ===
                                (self && p.visualResults ? actor.id : c.target)
                            )!;
                            const content = p.visualResults ? (
                              <ResultWords
                                omitTiming={preparing}
                                unit={u}
                                result={result}
                                enemies={p.run.enemies}
                                shared={!!shared && !self && enemyChoices > 1}
                              />
                            ) : (
                              <>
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
                                </span>
                              </>
                            );
                            const choices =
                              shared && !self && enemyChoices > 1 && c.legal;
                            return choices ? (
                              <div
                                key={c.target}
                                data-shared-result={i}
                                className={`flex items-center justify-center gap-1 border border-edge-strong bg-s2 px-1 py-1 leading-none ${
                                  wide || landscape ? "flex-row" : "flex-col"
                                }`}
                              >
                                <div
                                  data-result-label
                                  className={`${
                                    wide
                                      ? "w-1/2"
                                      : landscape
                                      ? "min-w-0 flex-1"
                                      : "w-full"
                                  } text-center`}
                                >
                                  {content}
                                  {p.visualResults && (
                                    <span className="mt-0.5 block font-bold">
                                      Choose one
                                    </span>
                                  )}
                                </div>
                                <div
                                  className={`flex ${
                                    wide
                                      ? "w-1/2"
                                      : landscape
                                      ? "shrink-0"
                                      : "w-full"
                                  } justify-center gap-1`}
                                  style={
                                    landscape
                                      ? {
                                          width:
                                            enemyChoices * 44 +
                                            (enemyChoices - 1) * 4,
                                        }
                                      : undefined
                                  }
                                >
                                  {enemyCells
                                    .filter((c) => c.legal)
                                    .map((choice) => {
                                      const target = allUnits(p.run).find(
                                        (u) => u.id === choice.target
                                      )!;
                                      return (
                                        <button
                                          key={target.id}
                                          data-result={`${i}-${target.id}`}
                                          data-target-chip={target.id}
                                          className="relative flex min-h-11 min-w-11 max-w-18 flex-1 items-center justify-center border border-ink-2 bg-glass px-1 hover:bg-s3 focus-visible:ring-2 focus-visible:ring-viable-hi"
                                          disabled={p.moving}
                                          aria-label={`${m.name} on ${unitName(
                                            target
                                          )}`}
                                          onMouseEnter={() => {
                                            focusMove(actor, i);
                                            setHoverCell(choice);
                                          }}
                                          onMouseLeave={() =>
                                            setHoverCell(null)
                                          }
                                          onBlur={() => setHoverCell(null)}
                                          onFocus={() => {
                                            focusMove(actor, i);
                                            setHoverCell(choice);
                                          }}
                                          onClick={() => chooseCell(choice)}
                                        >
                                          <span className="block h-8 w-8">
                                            <Art u={target} />
                                          </span>
                                          {p.visualResults && (
                                            <span className="absolute inset-x-0 bottom-0">
                                              <ResultHealth
                                                unit={target}
                                                result={arenaResult(
                                                  p.run,
                                                  choice
                                                )}
                                              />
                                            </span>
                                          )}
                                          <b className="absolute bottom-0 right-0 bg-glass px-0.5">
                                            {target.id}
                                          </b>
                                        </button>
                                      );
                                    })}
                                </div>
                              </div>
                            ) : (
                              <button
                                key={c.target}
                                data-result={`${i}-${c.target}`}
                                data-result-label
                                className="flex min-h-11 min-w-11 flex-col items-center justify-center border border-edge-strong bg-s2 px-0.5 leading-none focus-visible:ring-2 focus-visible:ring-viable-hi disabled:opacity-60"
                                disabled={!c.legal || p.moving}
                                aria-label={
                                  p.visualResults
                                    ? `${m.name} on ${unitName(
                                        u
                                      )}: ${result.lines.join(". ")}`
                                    : undefined
                                }
                                onMouseEnter={() => {
                                  focusMove(actor, i);
                                  setHoverCell(c);
                                }}
                                onMouseLeave={() => setHoverCell(null)}
                                onBlur={() => setHoverCell(null)}
                                onFocus={() => {
                                  focusMove(actor, i);
                                  setHoverCell(c);
                                }}
                                onClick={() => chooseCell(c)}
                              >
                                {!shared &&
                                  (p.visualResults ? (
                                    <span className="flex h-3.5 w-full items-center justify-center gap-0.5">
                                      <span className="block h-3.5 w-3.5 shrink-0">
                                        <Art u={u} />
                                      </span>
                                      <b>{c.target}</b>
                                    </span>
                                  ) : (
                                    <b>{c.target}</b>
                                  ))}
                                {content}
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
      {wide && (
        <aside
          data-details-panel
          aria-label="Battle details"
          className="absolute bottom-0 right-0 top-11 flex min-h-0 flex-col border-l border-edge-strong bg-s0 p-5 text-small"
          style={{ width: panelWidth }}
        >
          <h2 className="mb-4 border-b border-edge-strong pb-2 font-legend text-ink-2">
            Battle details
          </h2>
          <div
            data-details-reading
            className="min-h-0 flex-1 overflow-y-auto pb-2"
          >
            {focused && <CreatureDetails unit={focused} onMove={focusMove} />}
            {focusedMoveUnit && !focusedMoveUnit.enemy && (
              <div className="mt-5 border-t border-edge-strong pt-4">
                <MoveDetails
                  unit={p.selected !== null ? actor! : focusedMoveUnit}
                  index={focusedMove}
                  run={p.run}
                  cells={p.cells}
                />
              </div>
            )}
          </div>
          <section
            className="mt-3 flex min-h-0 shrink-0 flex-col border-t border-edge-strong pt-3"
            style={{ height: "26%" }}
            aria-label="Recent acts"
          >
            <h3 className="mb-2 font-legend">Recent acts</h3>
            {p.log.length ? (
              <ol
                data-recent-acts
                ref={recentActs}
                className="min-h-0 overflow-y-auto space-y-2 pb-1 text-ink-2"
              >
                {p.log
                  .slice(-5)
                  .reverse()
                  .map((text, i) => (
                    <li key={i}>{text}</li>
                  ))}
              </ol>
            ) : (
              <p className="text-ink-2">No acts yet.</p>
            )}
          </section>
        </aside>
      )}
      <Dialog
        open={info !== null || creatureSheet !== null}
        onOpenChange={(open: boolean) => {
          if (!open) {
            setInfo(null);
            setCreatureSheet(null);
          }
        }}
      >
        <DialogContent
          showCloseButton={false}
          style={{ color: "var(--color-ink)" }}
          className="bottom-0 top-auto max-h-[90dvh] translate-y-0 overflow-y-auto text-small [&_button]:min-h-11 [&_button]:min-w-11"
        >
          <DialogTitle className="font-legend text-subhead">
            {creatureSheet
              ? "Creature details"
              : (focusedMoveUnit ?? actor) && info !== null
              ? moveAt((focusedMoveUnit ?? actor)!, info).name
              : "Move details"}
          </DialogTitle>
          <DialogDescription asChild>
            <div>
              {creatureSheet &&
                allUnits(p.shown).find((u) => u.id === creatureSheet) && (
                  <CreatureDetails
                    unit={
                      allUnits(p.shown).find((u) => u.id === creatureSheet)!
                    }
                    onMove={(u, index) => {
                      focusMove(u, index);
                      setInfo(index);
                      setCreatureSheet(null);
                    }}
                  />
                )}
              {!creatureSheet &&
                info !== null &&
                (focusedMoveUnit ?? actor) && (
                  <MoveDetails
                    unit={focusedMoveUnit ?? actor!}
                    index={info}
                    run={p.run}
                    cells={p.cells}
                    heading={false}
                  />
                )}
            </div>
          </DialogDescription>
          <Button
            variant="secondary"
            onClick={() => {
              setInfo(null);
              setCreatureSheet(null);
            }}
          >
            Close
          </Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
