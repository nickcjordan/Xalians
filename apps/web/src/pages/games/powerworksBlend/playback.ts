import type { BlendFrame, BlendRun } from "@xalians/rules/dungeon/blend";
import { allUnits, frameWords, playbackActor, shortStatus } from "./view";

export type PlaybackFrame = BlendFrame & {
  events: BlendFrame[];
  impactText: string;
  anticipationText: string;
};
/** Presentation beats only. The transaction and the full Record stay untouched. */
export function paceFrames(before: BlendRun, raw: BlendFrame[]) {
  const frames: PlaybackFrame[] = [],
    summary: string[] = [],
    ticks: string[] = [];
  let pendingTicks: BlendFrame[] = [];
  let previous: Pick<BlendFrame, "team" | "enemies"> = before;
  for (const f of raw) {
    const e = f.event;
    const text = frameWords(previous, f);
    const healthChanged = allUnits(before).some(
      (u) =>
        [...previous.team, ...previous.enemies].find((x) => x.id === u.id)
          ?.hp !== [...f.team, ...f.enemies].find((x) => x.id === u.id)?.hp
    );
    const lethal =
      e?.kind === "tick" &&
      [...f.team, ...f.enemies].some((u) => u.id === e.targetId && u.hp === 0);
    if (e?.kind === "tick") {
      const u = [...f.team, ...f.enemies].find((u) => u.id === e.targetId)!;
      const old = [...previous.team, ...previous.enemies].find(
        (u) => u.id === e.targetId
      )!;
      ticks.push(
        `${u.name} ${u.hp >= old.hp ? "+" : "−"}${Math.abs(
          u.hp - old.hp
        )} ${shortStatus(e.status ?? "")}`
      );
    }
    const routine =
      (e?.kind === "tick" && !lethal) ||
      e?.kind === "expired" ||
      (e?.kind === "removed" && !healthChanged);
    if (routine) {
      summary.push(text);
      if (e?.kind === "tick") pendingTicks.push(f);
      previous = f;
      continue;
    }
    const impactText = text;
    const events = [...pendingTicks, f];
    pendingTicks = [];
    const actorId = playbackActor(f),
      actor = allUnits(before).find((u) => u.id === actorId);
    const last = frames.at(-1),
      sameMoment = last && Math.abs(last.time - f.time) < 0.00001;
    const continuation =
      sameMoment &&
      (last.events.some((x) => x.event?.actorId === actorId) ||
        ["broken", "displace", "result"].includes(e?.kind ?? "") ||
        (e?.kind === "tick" &&
          last.events.some((x) => x.event?.kind === "tick")));
    if (continuation) {
      last.team = f.team;
      last.enemies = f.enemies;
      last.rail = f.rail ?? last.rail;
      last.events.push(...events);
      last.impactText += " " + impactText;
    } else {
      frames.push({
        ...f,
        events,
        impactText,
        anticipationText: e?.moveName
          ? `${actor?.name ?? "A creature"} prepares ${e.moveName}.`
          : e?.kind === "lost"
          ? `${actor?.name ?? "A creature"} reaches its turn.`
          : "Resolving the next act.",
      });
    }
    previous = f;
  }
  // Routine state changes appear together at handoff, with their short summary.
  if (pendingTicks.length) {
    const f = pendingTicks.at(-1)!;
    frames.push({
      ...f,
      events: pendingTicks,
      impactText: ticks.join("; "),
      anticipationText: "Conditions take effect.",
    });
  }
  const other = summary.length - ticks.length;
  return {
    frames,
    summary: [...ticks, ...(other ? [`${other} routine changes`] : [])].join(
      "; "
    ),
  };
}
