import {
  blendInterval,
  blendMoves,
  type BlendRun,
  type BlendFrame,
} from "@xalians/rules/dungeon/blend";
import {
  projectBlendAct,
  projectBlendIntents,
  ProjectionLimitError,
  type BlendActProjection,
  type EffectProjection,
  type DeclaredForecast,
} from "@xalians/rules/dungeon/blend-preview";
import {
  moveAt,
  tickAmount,
  type Unit,
  type Condition,
} from "@xalians/rules/dungeon";

export const allUnits = (s: BlendRun) => [...s.team, ...s.enemies];
export const playbackActor = (frame?: BlendFrame) =>
  frame?.event?.actorId ??
  (frame?.event?.kind === "tick" ? frame.event.targetId : undefined);
export function statusMark(frame:BlendFrame) {
  const e=frame.event;
  if(!e)return '';
  if(e.kind==='resisted'||e.kind==='missed')return `Failed ${e.status??'effect'}`;
  if(e.kind==='removed')return e.status?`Cleared ${e.status}`:'No change';
  if(e.kind==='expired')return `Ended ${e.status??'effect'}`;
  if(e.kind==='broken')return 'Charge broken';
  return e.status??e.kind;
}
export function frameWords(
  before: Pick<BlendFrame, "team" | "enemies">,
  frame: BlendFrame
) {
  const e = frame.event;
  if (
    !e?.targetId ||
    e.amount === undefined ||
    !["hit", "tick", "restore"].includes(e.kind)
  )
    return frame.text;
  const units = [...frame.team, ...frame.enemies],
    target = units.find((u) => u.id === e.targetId),
    old = [...before.team, ...before.enemies].find((u) => u.id === e.targetId);
  if (!target || !old) return frame.text;
  const name = (u: Unit) =>
    u.name +
    (u.enemy
      ? " " +
        String.fromCharCode(65 + frame.enemies.findIndex((x) => x.id === u.id))
      : "");
  const delta = target.hp - old.hp,
    healing = e.kind === "restore" || e.group === "mending" || delta > 0;
  const outcome = `${name(target)} ${healing ? "recovers" : "loses"} ${Math.abs(
    delta
  )} health`;
  const actor = units.find((u) => u.id === e.actorId);
  return (
    (e.kind === "tick"
      ? `${outcome} from ${e.status ?? "its condition"}.`
      : `${
          actor ? name(actor) + " uses " + (e.moveName ?? "a move") + ": " : ""
        }${outcome}.`) + (old.hp > 0 && target.hp === 0 ? " Knocked out." : "")
  );
}
export const letter = (s: BlendRun, id: string) => {
  const enemy = s.enemies.findIndex((u) => u.id === id);
  return enemy >= 0 ? String.fromCharCode(65 + enemy) : "";
};
export type Cell = {
  move: number;
  target: string;
  legal: boolean;
  capped: boolean;
  reason?: string;
  projection?: BlendActProjection;
};
export type ResultRow = {
  move: number;
  recipient: string;
  cells: Cell[];
  area?: boolean;
  allAims?: string[];
};
export function comparison(s: BlendRun) {
  if (s.phase !== "planning" || !s.active)
    return { cells: [] as Cell[], rows: [] as ResultRow[] };
  const actor = allUnits(s).find((u) => u.id === s.active!.actorId)!;
  const moves = [
    ...actor.moves.map((_, i) => i),
    ...(blendMoves(s).includes(-1) ? [-1] : []),
  ];
  const cells: Cell[] = moves.flatMap((move) =>
    allUnits(s).map((u) => {
      try {
        const projection = projectBlendAct(
          s,
          { move, target: u.id },
          { maxBranches: 64 }
        );
        return {
          move,
          target: u.id,
          legal: projection.legal,
          capped: false,
          reason: projection.reason,
          projection,
        };
      } catch (error) {
        if (!(error instanceof ProjectionLimitError)) throw error;
        return {
          move,
          target: u.id,
          legal: true,
          capped: true,
          reason: "Too many outcomes to show",
        };
      }
    })
  );
  return {
    cells,
    rows: allUnits(s).flatMap((u) =>
      moves.map((move) => ({
        move,
        recipient: u.id,
        area: !!moveAt(actor, move).area,
        allAims: cells
          .filter((c) => c.move === move && c.legal)
          .map((c) => c.target),
        cells: cells.filter(
          (c) =>
            c.move === move &&
            (c.capped ||
              c.target === u.id ||
              c.projection?.effects.some(
                (e) => e.targetId === u.id && e.effect.support !== "unsupported"
              ) ||
              c.projection?.branches.some((b) =>
                b.recipients.some(
                  (r) =>
                    r.id === u.id &&
                    (r.loss ||
                      r.gain ||
                      r.added.length ||
                      r.removed.length ||
                      r.refreshed.length ||
                      r.wardBefore !== r.wardAfter)
                )
              ))
        ),
      }))
    ),
  };
}
export const percent = (p: number | null) =>
  p === null ? "?" : `${Math.round(p * 100)}%`;
export function effectWords(e: EffectProjection) {
  const name = e.retained?.status ?? e.effect.status ?? e.effect.support;
  const duration =
    e.until === "permanent"
      ? "∞"
      : e.until === "source-loss"
      ? "while source lives"
      : e.until === "next-own-opening"
      ? "until own turn"
      : e.duration
      ? `${e.duration}t`
      : "";
  return `${name} ${percent(e.chance)} ${duration}${
    e.timing === "next-own-opportunity"
      ? " next turn"
      : e.timing === "later-conditional"
      ? " later, conditional"
      : ""
  }`.trim();
}
export function rowFacts(row: ResultRow, aim?: string | null) {
  const cells = row.cells.filter((c) => c.legal && (!aim || c.target === aim));
  if (cells.some((c) => c.capped))
    return {
      label: "Too many outcomes to show",
      hp: [] as number[],
      effects: [] as EffectProjection[],
      conditional: false,
      reason: "",
      canceled: false,
    };
  const projections = cells.flatMap((c) =>
    c.projection ? [c.projection] : []
  );
  const values = projections.flatMap((p) =>
    p.branches.flatMap((b) => {
      const r = b.recipients.find((r) => r.id === row.recipient)!;
      const change =
        `${r.loss ? `−${r.loss}` : ""}${r.gain ? `+${r.gain}` : ""}` || "0";
      return [
        {
          hp: r.after,
          label: change,
          probability: b.probability,
          target: p.order.target,
        },
      ];
    })
  );
  const removed = [
    ...new Set(
      projections.flatMap((p) =>
        p.branches.flatMap((b) =>
          b.recipients
            .filter((r) => r.id === row.recipient)
            .flatMap((r) => r.removed.map((c) => c.status))
        )
      )
    ),
  ];
  const effects = [
    ...new Map(
      projections
        .flatMap((p) =>
          p.effects.filter(
            (e) =>
              e.targetId === row.recipient &&
              !["harm", "displace", "restore"].includes(e.effect.support) &&
              (e.effect.support !== "remove" || removed.length > 0)
          )
        )
        .map((e) => [effectWords(e), e])
    ).values(),
  ];
  const charge = projections.some((p) => p.release);
  const release = projections.flatMap(
    (p) =>
      p.release?.aims.flatMap((a) =>
        a.branches.flatMap((b) =>
          b.recipients.filter((r) => r.id === row.recipient).map((r) => r.loss)
        )
      ) ?? []
  );
  const unresolved = projections.some((p) =>
    p.branches.some((b) => !b.complete)
  );
  const changed =
    values.some((v) => v.label !== "0") ||
    effects.length ||
    charge ||
    unresolved;
  const distinct = [...new Set(values.map((v) => v.label))],
    conditional = distinct.length > 1 || unresolved;
  const oneAim = [...new Set(values.map((v) => v.target))].length === 1;
  const branches = distinct.map(
    (label) =>
      `${label}${
        conditional && oneAim
          ? ` ${percent(
              values
                .filter((v) => v.label === label)
                .reduce((n, v) => n + v.probability, 0)
            )}`
          : ""
      }`
  );
  return {
    label: changed
      ? `${branches.join("/")}${unresolved ? "; ? later" : ""}${
          charge && release.some(Boolean)
            ? `; next −${[...new Set(release)].join("/")}?`
            : ""
        }`
      : "–",
    hp: values.map((v) => v.hp),
    effects,
    conditional,
    reason:
      row.cells.find((c) => !c.legal)?.reason ??
      projections.find((p) => p.reason)?.reason ??
      "",
    canceled: projections.some((p) =>
      p.branches.some((b) =>
        b.recipients.some(
          (r) =>
            r.id === row.recipient &&
            ((r.chargeBefore !== null && r.chargeAfter === null) ||
              r.after === 0)
        )
      )
    ),
  };
}
export type TimelineSlot = {
  key: string;
  id: string;
  due: number;
  x: number;
  ghost: boolean;
  charging: boolean;
  unit: Unit;
  intent: string;
};
/** Minimum spacing preserves near ties; extra spacing represents elapsed waiting time. */
export function timeline(
  s: BlendRun,
  width: number,
  portrait = 32,
  nowActor?: string
): TimelineSlot[] {
  const units = allUnits(s).filter((u) => u.hp > 0);
  const base = units.map((u) => ({
    id: u.id,
    due:
      (nowActor ?? s.active?.actorId) === u.id
        ? s.time
        : s.preparing.find((p) => p.actorId === u.id)?.due ??
          s.slots.find((p) => p.actorId === u.id)?.due ??
          s.time,
    unit: u,
  }));
  const rank = (id: string) =>
    (s.tieOrder.indexOf(id) - s.tieCursor + s.tieOrder.length) %
    s.tieOrder.length;
  const raw = [
    ...base.map((x) => ({ ...x, ghost: false })),
    ...base.map((x) => ({
      ...x,
      due: x.due + blendInterval(x.unit),
      ghost: true,
    })),
  ].sort(
    (a, b) =>
      a.due - b.due ||
      Number(b.id === nowActor && !b.ghost) -
        Number(a.id === nowActor && !a.ghost) ||
      rank(a.id) - rank(b.id)
  );
  const gap = 6,
    left = 48,
    available = Math.max(0, width - left - portrait - 12);
  const horizon = Math.max(1, ...raw.map((x) => x.due - s.time));
  const scale =
    Math.max(0, available - (raw.length - 1) * (portrait + gap)) / horizon;
  return raw.map((x, i) => ({
    ...x,
    key: `${x.id}-${x.ghost ? "repeat" : "next"}`,
    x: left + i * (portrait + gap) + scale * (x.due - s.time),
    charging: x.unit.charge !== null,
    intent:
      !x.ghost && s.orders[x.id]
        ? `${
            s.orders[x.id].move === -2
              ? "Canceled release"
              : moveAt(x.unit, s.orders[x.id].move).name
          }`
        : "",
  }));
}

export function conditionWords(c: Condition, u: Unit) {
  if (c.status === "protected" && c.protection) {
    const p = c.protection;
    return `${
      "mechanism" in p ? p.mechanism : "status" in p ? p.status : p.type
    }${"element" in p && p.element ? ` ${p.element}` : ""} ${
      p.degree === "immune" ? "immune" : "−25%"
    } ${c.remaining === Infinity ? "∞" : c.remaining + "t"}`;
  }
  if (c.group === "mending" || c.group === "degrading")
    return `${c.group === "mending" ? "+" : "−"}${tickAmount(c, u)} ◷ ${
      c.remaining === Infinity ? "∞" : c.remaining + "t"
    }`;
  return `${c.status} ${c.remaining === Infinity ? "∞" : c.remaining + "t"}`;
}
export function forecast(s: BlendRun): {
  data?: DeclaredForecast;
  capped: boolean;
} {
  if (s.phase !== "planning") return { capped: false };
  try {
    return { data: projectBlendIntents(s, { maxBranches: 64 }), capped: false };
  } catch (e) {
    if (e instanceof ProjectionLimitError) return { capped: true };
    throw e;
  }
}
export function threatWords(
  data: DeclaredForecast | undefined,
  actorId: string,
  recipient: string
) {
  const intent = data?.intents.find((i) => i.actorId === actorId);
  if (!intent) return "";
  if (intent.outcomes.some((o) => !o.resolved)) return "? later";
  const groups = new Map<string, number>();
  for (const b of intent.outcomes) {
    const r = b.recipients.find((r) => r.id === recipient)!;
    const text =
      [
        r.loss ? `−${r.loss}` : "",
        r.gain ? `+${r.gain}` : "",
        r.wardAfter && !r.wardBefore ? "½ ◷" : "",
      ]
        .filter(Boolean)
        .join(" ") || "0";
    groups.set(text, (groups.get(text) ?? 0) + b.probability);
  }
  const status = intent.effects
    .filter((e) => e.targetId === recipient && e.effect.status)
    .map(effectWords)
    .join(" ");
  return (
    [...groups]
      .map(([text, p]) => text + (groups.size > 1 ? ` ${percent(p)}` : ""))
      .join(" / ") + (status ? ` ${status}` : "")
  );
}
export function threatHP(
  data: DeclaredForecast | undefined,
  actorId: string,
  recipient: string
) {
  const intent = data?.intents.find((i) => i.actorId === actorId);
  if (!intent || intent.outcomes.some((o) => !o.resolved)) return "?";
  const values = new Map<string, number>();
  for (const b of intent.outcomes) {
    const r = b.recipients.find((r) => r.id === recipient)!;
    const text =
      `${r.loss ? "−" + r.loss : ""}${r.gain ? "+" + r.gain : ""}${
        r.wardAfter && !r.wardBefore ? "½" : ""
      }` || "0";
    values.set(text, (values.get(text) ?? 0) + b.probability);
  }
  return [...values]
    .map(([text, p]) => `${text}${values.size > 1 ? " " + percent(p) : ""}`)
    .join("/");
}
export const effectIntro: Record<string, string> = {
  harm: "Harm removes health now; the exact loss is capped by remaining health.",
  displacement:
    "Displacement harms and immediately breaks a living charge unless displacement immunity blocks it.",
  ward: "Ward halves incoming harm until the recipient’s next own opening.",
  restoration:
    "Restoration adds health now, capped by missing health; combat moves cannot revive.",
  clearing:
    "The circular arrow clears only matching finite conditions; cooling clears heat. Empty clears cause no health or status change.",
  reaction:
    "A triggered reply resolves immediately after the provoking move; its full costs are included in the result rows.",
  corroding:
    "Corrosion deals chemical harm at each own opening; the mark shows chance and own-turn duration.",
  burning: "Burning deals fire harm at each own opening.",
  overheated: "Overheating deals fire harm at each own opening.",
  chilled: "Chill deals ice harm at each own opening.",
  focused:
    "Focus blocks attention effects, including fear and trance; it does not block stun.",
  frightened: "Fear halves outgoing harm through the recipient’s own turn.",
  concealed:
    "Concealed creatures cannot be aimed at while an open ally stands; harm or displacement reveals them.",
  slowed: "Slow stretches unfinished waiting time; it halves effective speed.",
  hasted:
    "Haste shortens unfinished waiting time; it increases effective speed by half.",
  sedated: "Sedation stretches waiting time and suppresses replies.",
  stunned: "Stun cancels a charge and costs an own opportunity.",
  entranced: "Trance costs an own opportunity and preserves a charge.",
  restrained:
    "Binding blocks closing moves; stationary moves remain available.",
  shielded: "Shielded halves incoming harm.",
  reinforced: "Reinforced reduces incoming harm by 25%.",
  protected:
    "Protection applies only to its named scope; permanent protection cannot be cleared.",
  mending: "Mending restores health at each own opening.",
  poisoned:
    "Poison harms at each own opening, separately from immediate move damage.",
  blinded: "Blind halves non-contact harm and blocks visual statuses.",
  disoriented:
    "Disorientation randomly chooses an eligible aim within the original side.",
};
export function exposedEffects(s: BlendRun) {
  const active = allUnits(s).find((u) => u.id === s.active?.actorId);
  const moves = allUnits(s)
    .filter((u) => u.hp > 0)
    .flatMap((u) => [
      ...(u.id === active?.id ? u.moves : []),
      ...(s.orders[u.id]?.move >= 0 ? [moveAt(u, s.orders[u.id].move)] : []),
      ...u.passives,
    ]);
  const family: Record<string, string> = {
    harm: "harm",
    displace: "displacement",
    protect: "ward",
    restore: "restoration",
    remove: "clearing",
  };
  return [
    ...new Set([
      ...allUnits(s)
        .filter((u) => u.hp > 0)
        .flatMap((u) => u.conditions.map((c) => c.status)),
      ...moves.flatMap((m) =>
        m.effects.flatMap((e) =>
          e.status ? [e.status] : family[e.support] ? [family[e.support]] : []
        )
      ),
      ...(allUnits(s).some(
        (u) => u.hp > 0 && u.passives.some((p) => p.kind === "triggered")
      )
        ? ["reaction"]
        : []),
    ]),
  ];
}
/** Reconstruct each shown waiting clock from actual frame state and command trace. */
export function frameState(
  before: BlendRun,
  frame: BlendFrame,
  settled: BlendRun
): BlendRun {
  const s = structuredClone(before);
  s.team = frame.team;
  s.enemies = frame.enemies;
  s.time = frame.time;
  s.active = null;
  if (frame.rail) {
    s.slots = frame.rail.slots;
    s.orders = frame.rail.orders;
    s.tieCursor = frame.rail.tieCursor;
    s.preparing = [];
    return s;
  }
  s.slots = allUnits(s)
    .filter((u) => u.hp > 0)
    .map((u) => {
      const close = settled.trace
        .filter(
          (t) =>
            t.room === before.room &&
            t.kind === "close" &&
            t.actorId === u.id &&
            t.time <= frame.time &&
            t.time >= before.time
        )
        .at(-1);
      const old = before.slots.find((x) => x.actorId === u.id),
        interval = blendInterval(u);
      return {
        actorId: u.id,
        due:
          close?.nextDue ??
          (old
            ? frame.time +
              (Math.max(0, old.due - frame.time) * interval) / old.interval
            : frame.time + interval),
        interval,
      };
    });
  return s;
}
