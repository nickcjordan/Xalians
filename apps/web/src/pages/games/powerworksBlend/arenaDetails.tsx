// Tier: immersive. Shared reading content for the fixed panel and phone sheets.
import React from "react";
import { helpful, moveAt, type Unit } from "@xalians/rules/dungeon";
import {
  conditionRule,
  ElementIcon,
  moveDescription,
} from "../powerworksVisuals";
import { allUnits, displayHP, movePrice, type Cell } from "./view";
import type { BlendRun } from "@xalians/rules/dungeon/blend";

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const name = (u: Unit) => (u.enemy ? `${cap(u.species)} ${u.id}` : u.name);

export function CreatureDetails({
  unit,
  onMove,
  compact = false,
}: {
  unit: Unit;
  onMove: (unit: Unit, index: number) => void;
  compact?: boolean;
}) {
  return (
    <section data-creature-details={unit.id} className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="font-legend text-subhead">{name(unit)}</h3>
        <span className="flex items-center gap-1 capitalize text-small [&_svg]:size-4">
          <ElementIcon element={unit.element} />
          {unit.element}
        </span>
      </div>
      <p className="font-data">
        {displayHP(unit.hp)} / {displayHP(unit.max)} HP
      </p>
      <div className="space-y-2">
        {unit.ward && (
          <div className="border border-double border-ink-2 p-2">
            <strong className="font-legend">Guard</strong>
            <p>Incoming harm halved. Until its next own turn.</p>
          </div>
        )}
        {unit.conditions.map((c, i) => (
          <div
            key={i}
            data-status-detail={c.status}
            className="border border-edge-strong p-2"
          >
            <span className="inline-block border border-ink-2 px-1 font-legend">
              {cap(c.status)}
            </span>
            <p className={compact ? "sr-only" : "mt-1"}>
              {conditionRule(c, unit)
                .replace(/opportunities/g, "turns")
                .replace(/opportunity/g, "turn")}
            </p>
            <p className={compact ? "sr-only" : "mt-1 text-ink-2"}>
              {c.sustained && !c.sustainedFallback
                ? "While its source is standing."
                : c.remaining === Infinity
                ? "Always active."
                : `${c.remaining} of its own ${
                    c.remaining === 1 ? "turn" : "turns"
                  } left.`}
            </p>
          </div>
        ))}
        {unit.charge !== null && unit.hp > 0 && (
          <p className="border border-dashed border-ink-2 p-2">
            Winding up: {moveAt(unit, unit.chargeMove).name}. Releases on its
            next own turn.
          </p>
        )}
        {!compact &&
          !unit.ward &&
          !unit.conditions.length &&
          unit.charge === null && (
            <p className="text-ink-2">No active conditions.</p>
          )}
      </div>
      {!compact && !unit.enemy && (
        <div>
          <h4 className="font-legend">Moves</h4>
          <div className="mt-1 grid grid-cols-2 gap-1">
            {unit.moves.map((m, i) => (
              <button
                key={m.key}
                className="min-h-11 border border-edge-strong bg-s2 px-2 py-1 text-left font-legend leading-tight hover:bg-s3 focus-visible:ring-2 focus-visible:ring-viable-hi"
                onClick={() => onMove(unit, i)}
              >
                {m.name}
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

export function MoveDetails({
  unit,
  index,
  cells,
  run,
  heading = true,
}: {
  unit: Unit;
  index: number;
  cells: Cell[];
  run: BlendRun;
  heading?: boolean;
}) {
  const m = moveAt(unit, index);
  const own = unit.id === run.active?.actorId;
  const legal = own ? cells.filter((c) => c.move === index && c.legal) : [];
  const self = m.effects.every((e) => e.recipient === "self");
  const mates = m.effects.some((e) => helpful(e) && e.recipient !== "self");
  const hostile = m.effects.some(
    (e) =>
      !helpful(e) &&
      e.support !== "remove" &&
      e.support !== "unsupported" &&
      e.recipient !== "self"
  );
  const targets = self
    ? "Itself"
    : [hostile ? "Living enemies" : "", mates ? "Squadmates" : ""]
        .filter(Boolean)
        .join(" or ") || "Living enemies";
  return (
    <section data-move-details={m.key} className="space-y-2">
      {heading && (
        <h3 className="font-legend text-subhead leading-tight">{m.name}</h3>
      )}
      <p>
        {moveDescription(unit, m)
          .replace(/\d+ rounds? cooldown\.?/g, "")
          .replace(/opportunities/g, "own turns")
          .replace(/opportunity/g, "own turn")}
      </p>
      <p>
        {movePrice(m, unit.charge !== null && unit.chargeMove === index).join(
          ". "
        )}
        .
      </p>
      <p>Targets: {targets}.</p>
      {own && !self && (
        <p className="text-ink-2">
          Available now:{" "}
          {legal.length
            ? [
                ...new Set(
                  legal.map((c) =>
                    name(allUnits(run).find((u) => u.id === c.target)!)
                  )
                ),
              ].join(", ")
            : "None"}
          .
        </p>
      )}
      {legal
        .flatMap((c) => c.projection?.effects ?? [])
        .filter(
          (e) =>
            e.actorId === unit.id &&
            (e.effect.support === "status" || e.effect.support === "bind")
        )
        .filter(
          (e, i, a) => a.findIndex((x) => x.effect.key === e.effect.key) === i
        )
        .map((e) => (
          <p key={e.effect.key}>
            {e.ruleChance < 1
              ? `${cap(e.effect.status ?? e.effect.support)}: ${Math.round(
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
    </section>
  );
}
