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
  let pendingTickWords: string[] = [];
  let previous: Pick<BlendFrame, "team" | "enemies"> = before;
  for (const f of raw) {
    const e = f.event;
    const target = [...f.team, ...f.enemies].find((u) => u.id === e?.targetId);
    const oldTarget = [...previous.team, ...previous.enemies].find(
      (u) => u.id === e?.targetId
    );
    const targetName = target?.enemy
      ? String.fromCharCode(65 + f.enemies.findIndex((u) => u.id === target.id))
      : target?.name;
    const delta = target && oldTarget ? target.hp - oldTarget.hp : 0;
    const text =
      e && ["hit", "restore", "tick"].includes(e.kind) && target
        ? `${targetName} ${delta > 0 ? "recovers" : "loses"} ${Math.abs(
            delta
          )} health${
            e.kind === "tick"
              ? ` (${shortStatus(e.status ?? "condition")})`
              : ""
          }`
        : e?.status && ["status", "bind"].includes(e.kind)
        ? `${targetName} ${shortStatus(e.status)} ${e.remaining ?? ""}t`
        : e?.kind === "displace" || e?.kind === "broken"
        ? `${targetName} charge broken`
        : frameWords(previous, f);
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
      e?.kind === "hidden" ||
      (e?.kind === "removed" && !healthChanged);
    const noChange =
      e?.kind === "resisted" ||
      e?.kind === "missed" ||
      e?.kind === "withheld" ||
      (e?.kind === "hit" && !healthChanged);
    if (routine || noChange) {
      summary.push(text);
      if (e?.kind === "tick") pendingTickWords.push(text);
      previous = f;
      continue;
    }
    const impactText = [...pendingTickWords, text].join(" ");
    pendingTickWords = [];
    const actorId = playbackActor(f),
      actor = allUnits(before).find((u) => u.id === actorId);
    const last = frames.at(-1),
      sameMoment = last && Math.abs(last.time - f.time) < 0.00001;
    const continuation =
      sameMoment &&
      (last.events.some((x) => x.event?.actorId === actorId) ||
        ["broken", "displace", "result"].includes(e?.kind ?? ""));
    if (continuation) {
      last.team = f.team;
      last.enemies = f.enemies;
      last.rail = f.rail ?? last.rail;
      last.events.push(f);
      last.impactText += " " + impactText;
    } else {
      frames.push({
        ...f,
        events: [f],
        impactText:
          (e?.moveName && ["hit", "status", "bind", "restore"].includes(e.kind)
            ? `${actor?.name ?? ""} · ${e.moveName}: `
            : "") + impactText,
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
  const failed = raw.filter((f) =>
    ["resisted", "missed", "withheld"].includes(f.event?.kind ?? "")
  ).length;
  const other = summary.length - ticks.length - failed;
  return {
    frames,
    summary: [
      ...ticks,
      ...(failed ? [`${failed} effects did not land`] : []),
      ...(other ? [`${other} routine changes`] : []),
    ].join("; "),
  };
}
