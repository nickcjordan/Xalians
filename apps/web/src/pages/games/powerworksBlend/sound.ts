import type { BlendRun } from "@xalians/rules/dungeon/blend";
import { matchup, moveAt } from "@xalians/rules/dungeon";
import type { SoundEvent } from "@/lib/sfx/powerworksSound";
import type { PlaybackFrame } from "./playback";
import { allUnits } from "./view";

/** One result cue for a simultaneous area impact, plus distinct lifecycle marks. */
export function frameSounds(
  before: Pick<BlendRun, "team" | "enemies" | "orders">,
  frame: PlaybackFrame
): SoundEvent[] {
  const cues: SoundEvent[] = [];
  const results: SoundEvent[] = [];
  let previous = before;
  for (const f of frame.events) {
    const e = f.event;
    if (!e) continue;
    const old = allUnits(previous),
      next = allUnits(f);
    const actor = old.find((u) => u.id === e.actorId);
    const target = old.find((u) => u.id === e.targetId);
    const after = next.find((u) => u.id === e.targetId);
    const moveIndex =
      actor?.moves.findIndex((m) => m.name === e.moveName) ?? -1;
    const move = actor && e.moveName ? moveAt(actor, moveIndex) : undefined;
    if (e.kind === "charge") cues.push({ kind: "chargeStart" });
    if (e.kind === "redirect" || e.kind === "stumble")
      cues.push({ kind: "intentChanged" });
    if (
      actor?.charge !== null &&
      actor?.charge !== undefined &&
      next.find((u) => u.id === actor.id)?.charge === null &&
      [
        "hit",
        "restore",
        "status",
        "bind",
        "resisted",
        "missed",
        "ward",
      ].includes(e.kind)
    )
      cues.push({ kind: "chargeRelease" });
    if (
      next.some(
        (u) =>
          old.find((p) => p.id === u.id)?.charge != null &&
          u.charge === null &&
          (e.kind === "broken" || e.kind === "displace")
      )
    )
      cues.push({ kind: "chargeBroken" });
    if (
      next.some(
        (u) => (old.find((p) => p.id === u.id)?.hp ?? 0) > 0 && u.hp === 0
      )
    )
      cues.push({ kind: "knockout" });
    if ((e.kind === "hit" || e.kind === "displace") && target && after) {
      const amount = Math.max(0, target.hp - after.hp);
      const step = actor && move ? matchup(actor, target, move) : 1;
      const weakened = actor?.conditions.some(
        (c) =>
          c.status === "frightened" ||
          (c.status === "blinded" && move?.approach !== "closing")
      );
      results.push(
        amount === 0 || step < 1 || weakened
          ? { kind: "weakHit" }
          : { kind: "hit", size: Math.min(1, amount / 60), strong: step > 1 }
      );
    } else if (e.kind === "restore" || e.kind === "tick") {
      results.push({
        kind:
          target && after && after.hp > target.hp
            ? "heal"
            : e.kind === "tick"
            ? "weakHit"
            : "statusResisted",
      });
    } else if (e.kind === "ward") results.push({ kind: "guard" });
    else if (["status", "bind", "removed"].includes(e.kind))
      results.push({ kind: "statusApplied" });
    else if (
      [
        "resisted",
        "missed",
        "withheld",
        "blocked",
        "lapsed",
        "hidden",
      ].includes(e.kind)
    )
      results.push({ kind: "statusResisted" });
    previous = { ...previous, team: f.team, enemies: f.enemies };
  }
  const hits = results.filter((r) => r.kind === "hit");
  const primary =
    hits.sort(
      (a, b) =>
        (b.kind === "hit" ? b.size ?? 0 : 0) -
        (a.kind === "hit" ? a.size ?? 0 : 0)
    )[0] ??
    ["heal", "guard", "statusApplied", "weakHit", "statusResisted"]
      .map((kind) => results.find((r) => r.kind === kind))
      .find(Boolean);
  const rail = frame.rail;
  if (
    rail &&
    frame.enemies.some(
      (u) =>
        u.hp > 0 &&
        JSON.stringify(before.orders[u.id]) !==
          JSON.stringify(rail.orders[u.id])
    )
  )
    cues.push({ kind: "intentChanged" });
  return [
    ...new Map(
      [...(primary ? [primary] : []), ...cues].map((cue) => [cue.kind, cue])
    ).values(),
  ];
}

export function arrivalSounds(before: BlendRun, after: BlendRun): SoundEvent[] {
  const cues: SoundEvent[] = [];
  if (after.room !== before.room && after.room === 3)
    cues.push({ kind: "bossArrives" });
  if (after.phase !== before.phase) {
    if (after.phase === "camp") cues.push({ kind: "sectorCleared" });
    if (after.phase === "won") cues.push({ kind: "victory" });
    if (after.phase === "lost" || after.ended === "outlasted")
      cues.push({ kind: "defeat" });
  }
  if (after.phase === "planning") cues.push({ kind: "yourTurn" });
  return cues;
}
