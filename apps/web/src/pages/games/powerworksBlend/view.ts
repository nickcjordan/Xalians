import {
  advanceBlendBattle,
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
  damagePreview,
  matchup,
  protectionDegree,
  tickAmount,
  COOLDOWN_ROUNDS,
  DESPERATE_STRIKE_RECOIL,
  type Move,
  type Unit,
  type Condition,
} from "@xalians/rules/dungeon";

/** Keep fractional pace health readable without changing engine precision. */
export const displayHP = (value: number) => Math.round(value * 10000) / 10000;

export const allUnits = (s: Pick<BlendRun, "team" | "enemies">) => [
  ...s.team,
  ...s.enemies,
];
export const playbackActor = (frame?: BlendFrame) =>
  frame?.event?.actorId ??
  (frame?.event?.kind === "tick" ? frame.event.targetId : undefined);
export function statusMark(frame: BlendFrame) {
  const e = frame.event;
  if (!e) return "";
  if (e.kind === "resisted" || e.kind === "missed")
    return `${shortStatus(e.status ?? "Effect")} resisted`;
  if (e.kind === "removed")
    return e.status ? `Cleared ${shortStatus(e.status)}` : "No change";
  if (e.kind === "expired") return `${shortStatus(e.status ?? "Effect")} ended`;
  if (e.kind === "broken") return "Charge broken";
  return e.status ?? e.kind;
}
export function frameWords(
  before: Pick<BlendFrame, "team" | "enemies">,
  frame: BlendFrame
) {
  const e = frame.event;
  const units = [...frame.team, ...frame.enemies];
  const named = (id?: string) => {
    const u = units.find((u) => u.id === id);
    return u
      ? u.enemy
        ? `${u.species.charAt(0).toUpperCase() + u.species.slice(1)} ${u.id}`
        : u.name
      : "The creature";
  };
  const source = `${named(e?.actorId)}'s ${e?.moveName ?? "move"}`;
  const turns =
    e?.remaining === Infinity
      ? "permanently"
      : `for ${e?.remaining ?? 1} ${
          (e?.remaining ?? 1) === 1 ? "turn" : "turns"
        }`;
  if (e?.kind === "result") return frame.text.replace(/\bXP\b/g, "experience");
  if (e?.kind === "outlasted")
    return "The facility outlasted the squad; earned practice experience is retained.";
  if (e?.kind === "hidden")
    return `${named(e.targetId)} is hidden from ${source}.`;
  if (e?.kind === "lapsed") return `${source} has no valid target.`;
  if (e?.kind === "displace") {
    const old = [...before.team, ...before.enemies].find(
      (u) => u.id === e.targetId
    );
    return old?.charge != null
      ? `${source} breaks ${named(e.targetId)}'s charge.`
      : `${source} pushes back ${named(e.targetId)}.`;
  }
  if (e?.kind === "status" || e?.kind === "bind") {
    const verb = (
      {
        slowed: "slows",
        frightened: "frightens",
        stunned: "stuns",
        entranced: "entrances",
        restrained: "binds",
        hasted: "hastens",
        corroding: "corrodes",
        mending: "heals",
        blinded: "blinds",
        concealed: "conceals",
        poisoned: "poisons",
        burning: "burns",
        sedated: "sedates",
        disoriented: "confuses",
      } as Record<string, string>
    )[e.status ?? ""];
    return verb
      ? `${source} ${verb} ${named(e.targetId)} ${turns}.`
      : `${source} gives ${named(e.targetId)} ${shortStatus(
          e.status ?? "the effect"
        )} ${turns}.`;
  }
  if (e?.kind === "withheld")
    return `${source} does not apply ${shortStatus(e.effect ?? "the effect")}${
      e.reason === "requires"
        ? " because its required effect did not land"
        : " to an opponent"
    }.`;
  if (e && ["resisted", "missed"].includes(e.kind))
    return `${named(e.targetId)} resists ${
      e.status ? shortStatus(e.status) : e.moveName ?? "the effect"
    }.`;
  if (e?.kind === "charge")
    return `${named(e.actorId)} begins charging ${e.moveName ?? "a move"}.`;
  if (e?.kind === "ward")
    return `${named(
      e.targetId ?? e.actorId
    )} takes half harm until its next turn.`;
  if (e?.kind === "broken")
    return `${named(e.targetId ?? e.actorId)}'s charge breaks.`;
  if (e?.kind === "redirect" || e?.kind === "stumble")
    return `${source} now targets ${named(e.targetId)}.`;
  if (e?.kind === "lost" || e?.kind === "blocked")
    return `${named(e.actorId)} cannot act${
      e.status ? " because of " + shortStatus(e.status) : ""
    }.`;
  if (e?.kind === "expired")
    return `${named(e.targetId)}'s ${shortStatus(e.status ?? "effect")} ends.`;
  if (e?.kind === "removed")
    return `${source} clears ${shortStatus(
      e.status ?? "the effect"
    )} from ${named(e.targetId)}.`;
  if (
    !e?.targetId ||
    e.amount === undefined ||
    !["hit", "tick", "restore"].includes(e.kind)
  )
    return frame.text;
  const target = units.find((u) => u.id === e.targetId),
    old = [...before.team, ...before.enemies].find((u) => u.id === e.targetId);
  if (!target || !old) return frame.text;
  const name = (u: Unit) =>
    u.enemy
      ? `${u.species.charAt(0).toUpperCase() + u.species.slice(1)} ${u.id}`
      : u.name;
  const delta = target.hp - old.hp,
    healing = e.kind === "restore" || e.group === "mending" || delta > 0;
  const outcome = `${name(target)} ${
    healing ? "recovers" : "loses"
  } ${displayHP(Math.abs(delta))} health`;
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
/** Presentation order is independent of the encounter's shuffled targeting array. */
export function squadOrder(s: Pick<BlendRun, "team">) {
  const order = ["Vo", "Ve", "H", "B"];
  return [...s.team].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
}

export function intentWords(
  s: BlendRun,
  u: Unit,
  data?: DeclaredForecast,
  compact = false
) {
  const order = s.orders[u.id];
  if (!order) return "";
  if (order.move === -2 || u.canceledRelease) return "Release interrupted";
  const m = moveAt(u, order.move);
  const target = allUnits(s).find((x) => x.id === order.target);
  const intent = data?.intents.find((i) => i.actorId === u.id);
  const blocked =
    intent?.outcomes.length &&
    intent.outcomes.every((o) =>
      o.frames.some(
        (f) =>
          f.event?.actorId === u.id &&
          ["lost", "blocked", "lapsed"].includes(f.event.kind)
      )
    );
  const blockCause = intent?.outcomes
    .flatMap((o) => o.frames)
    .find(
      (f) =>
        f.event?.actorId === u.id && ["lost", "blocked"].includes(f.event.kind)
    )?.event?.status;
  if (blocked)
    return `${shortAct(m.name)} blocked${
      blockCause ? ": " + shortStatus(blockCause) : ""
    }`;
  if (m.preparation === "prolonged" && target) {
    const damage = damagePreview(u, m, target),
      capped = Math.min(target.hp, damage);
    const hit = `${displayHP(damage)} on ${target.name}${
      capped < damage ? ` (${displayHP(capped)} HP left)` : ""
    }`;
    return u.charge !== null
      ? `Release ${shortAct(m.name)} · ${hit}`
      : compact
      ? `Charging ${shortAct(m.name)}; 0 now; release ${displayHP(damage)} on ${
          target.name
        }`
      : `Preparing ${shortAct(m.name)} · no hit now; releases ${hit}`;
  }
  return "";
}

/** A reply is conditional on an aim, not a random choice between aim totals. */
export function replyCauses(row: ResultRow, aim?: string | null) {
  if (!row.run || !row.actorId) return [];
  const s = row.run,
    labels = new Set<string>();
  for (const c of row.cells.filter(
    (c) => c.legal && (!aim || c.target === aim)
  )) {
    const p = c.projection;
    if (!p) continue;
    const replies = replyEffects(row, p);
    for (const key of replies) {
      const [id, passiveKey] = key.split(":");
      const source = allUnits(s).find((u) => u.id === id)!;
      const passive = source.passives.find((p) => p.key === passiveKey);
      const losses = [
        ...new Set(
          p.branches.flatMap((b) =>
            b.frames.flatMap((f, i) => {
              if (
                f.event?.kind !== "hit" ||
                f.event.actorId !== id ||
                f.event.targetId !== row.recipient
              )
                return [];
              const previous = i ? b.frames[i - 1] : s;
              const before = [...previous.team, ...previous.enemies].find(
                (u) => u.id === row.recipient
              )!.hp;
              const after = [...f.team, ...f.enemies].find(
                (u) => u.id === row.recipient
              )!.hp;
              return [Math.max(0, before - after)];
            })
          )
        ),
      ].filter(Boolean);
      if (!losses.length) continue;
      const aimed =
        letter(s, c.target) || allUnits(s).find((u) => u.id === c.target)?.name;
      labels.add(
        `${letter(s, id) || source.name} replies −${losses
          .map(displayHP)
          .join("/")} if aimed at ${aimed} (${passive?.name ?? "reply"})`
      );
    }
  }
  return [...labels];
}

export function rollWords(frame: BlendFrame) {
  const r = frame.roll;
  if (!r) return "";
  const target = [...frame.team, ...frame.enemies].find(
    (u) => u.id === r.targetId
  );
  const name = target?.enemy
    ? String.fromCharCode(65 + frame.enemies.indexOf(target))
    : target?.name;
  return `${name}: ${shortStatus(r.status)}. Roll ${r.roll.toFixed(1)} / ${
    r.chance
  }%, ${r.applied ? "landed" : "resisted"}.`;
}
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
  actorId?: string;
  run?: BlendRun;
  declared?: DeclaredForecast;
};
export function comparison(s: BlendRun, includeForecast = true) {
  if (s.phase !== "planning" || !s.active)
    return { cells: [] as Cell[], rows: [] as ResultRow[] };
  const actor = allUnits(s).find((u) => u.id === s.active!.actorId)!;
  const declared = includeForecast ? forecast(s).data : undefined;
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
          { maxBranches: 64, includeForecast: false }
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
        actorId: actor.id,
        run: s,
        declared,
        area: !!moveAt(actor, move).area,
        allAims: cells
          .filter((c) => c.move === move && c.legal)
          .map((c) => c.target),
        cells: cells.filter(
          (c) =>
            c.move === move &&
            (c.target === u.id ||
              c.projection?.branches.some((b) =>
                b.recipients.some(
                  (r) =>
                    s.orders[r.id]?.target === u.id &&
                    (r.after === 0 ||
                      (r.chargeBefore !== null && r.chargeAfter === null) ||
                      r.added.some((c) =>
                        [
                          "frightened",
                          "stunned",
                          "entranced",
                          "slowed",
                        ].includes(c.status)
                      ))
                )
              ) ||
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
export const shortStatus = (name: string) =>
  ({
    paralyzed: "Paralyzed",
    frozen: "Frozen",
    pinned: "Pinned",
    buried: "Buried",
    shielded: "Shield",
    reinforced: "Reinforced",
    focused: "Focus",
    poisoned: "Poison",
    burning: "Burning",
    overheated: "Overheating",
    chilled: "Chill",
    frightened: "Fear",
    slowed: "Slow",
    stunned: "Stun",
    restrained: "Bind",
    concealed: "Hidden",
    corroding: "Corrosion",
    mending: "Mend",
    protected: "Protection",
    entranced: "Trance",
    sedated: "Sedation",
    hasted: "Haste",
    blinded: "Blind",
    disoriented: "Confused",
  }[name] ?? name);
export const shortAct = (name: string) =>
  ({
    "Tool strike": "Strike",
    "Security beam": "Beam",
    "Capacitor rush": "Rush",
    "Core surge": "Core surge",
    "Emergency Water Cannon": "Water Cannon",
  }[name] ?? name.split(" (")[0]);

/** Stable before/after wording, read from the same move and recovery levers. */
export function movePrice(m: Move, releasing = false) {
  const rest = COOLDOWN_ROUNDS[m.recovery];
  return [
    ...(m.preparation === "prolonged"
      ? [
          releasing ? "Release now" : "0 now; release next own turn",
          "Locks other keys till release",
        ]
      : []),
    ...(rest
      ? [
          `${
            m.preparation === "prolonged" ? "Then rests" : "Rests"
          } ${rest} own ${rest === 1 ? "turn" : "turns"}`,
        ]
      : []),
    ...(m.fallback ? [`Self recoil ${DESPERATE_STRIKE_RECOIL}`] : []),
    m.effects.some((e) => e.support === "harm" || e.support === "displace")
      ? "Reveals concealment"
      : "Keeps concealment",
  ];
}

/** Each option describes a complete aim group, including zero-damage recipients. */
export function aimGroups(s: BlendRun, cells: Cell[]) {
  return cells
    .filter((c) => c.legal && c.projection)
    .map((c) => ({
      target: c.target,
      label:
        letter(s, c.target) || allUnits(s).find((u) => u.id === c.target)!.name,
      recipients: s.enemies
        .filter((u) =>
          c.projection!.effects.some(
            (e) => e.targetId === u.id && e.effect.support !== "unsupported"
          )
        )
        .map((u) => u.id),
    }));
}

/** Raw move damage is not a live commitment. Use its actual declared execution. */
function committedLoss(row: ResultRow, enemy: Unit, victim: Unit) {
  if (
    enemy.hp <= 0 ||
    enemy.canceledRelease ||
    row.run?.orders[enemy.id]?.move === -2
  )
    return 0;
  const intent = row.declared?.intents.find((i) => i.actorId === enemy.id);
  if (!intent || intent.outcomes.some((o) => !o.resolved)) return 0;
  return Math.max(
    0,
    ...intent.outcomes.map(
      (o) => o.recipients.find((r) => r.id === victim.id)?.loss ?? 0
    )
  );
}
export const introLine = (name: string) =>
  ({
    paralyzed: "Paralyzed: closing moves blocked; stationary moves work.",
    frozen: "Frozen: closing moves blocked; stationary moves work.",
    pinned: "Pinned: closing moves blocked; stationary moves work.",
    buried: "Buried: closing moves blocked; stationary moves work.",
    harm: "Harm removes health now.",
    displacement: "Displace cancels a living charge.",
    ward: "Ward halves harm until the next own turn.",
    restoration: "Restore adds missing health.",
    clearing: "Clear removes matching finite conditions.",
    protected: "Protection limits its named kind of harm.",
    focused: "Focus blocks Fear and Trance.",
    blinded: "Blind weakens ranged harm and visual effects.",
    shielded: "Shield halves incoming harm.",
    reinforced: "Reinforced reduces incoming harm by one quarter.",
    entranced: "Trance skips a turn but preserves a charge.",
    hasted: "Haste brings the next turn forward.",
    sedated: "Sedation delays a turn and suppresses replies.",
    poisoned: "Poison harms at each own opening.",
    burning: "Burning harms at each own opening.",
    overheated: "Overheating harms at each own opening.",
    chilled: "Chill harms at each own opening.",
    disoriented: "Confused creatures randomly aim within the intended side.",
    reaction: "Replies follow the move that triggered them.",
    frightened: "Fear halves outgoing harm.",
    slowed: "Slow delays the next turn.",
    stunned: "Stun cancels a charge and blocks one turn.",
    restrained:
      "Bind blocks moves that approach a target; stationary moves still work.",
    concealed: "Hidden creatures cannot be aimed at.",
    corroding: "Corrosion harms at each own opening.",
    mending: "Mend heals at each own opening.",
  }[name] ?? `${shortStatus(name)} lasts for the marked own turns.`);

/** Separate the chosen move and its synchronous replies from already declared
 * enemy acts and routine opening ticks. Those threats have their own line. */
export function directChange(
  row: ResultRow,
  p: BlendActProjection,
  branchIndex: number
) {
  const b = p.branches[branchIndex],
    r = b.recipients.find((r) => r.id === row.recipient)!;
  if (!row.run || !row.actorId) return r;
  let previous = row.run,
    rootActor: string | undefined,
    replyActor: string | undefined,
    loss = 0,
    gain = 0;
  for (const f of b.frames) {
    const e = f.event,
      performer =
        e?.actorId && allUnits(row.run).find((u) => u.id === e.actorId);
    if (
      e?.moveName &&
      performer &&
      performer.moves.some((m) => m.name === e.moveName)
    ) {
      rootActor = e.actorId;
      replyActor = undefined;
    }
    if (e?.kind === "react" && rootActor === row.actorId)
      replyActor = e.actorId;
    if (
      e &&
      e.kind !== "tick" &&
      (e.actorId === row.actorId || e.actorId === replyActor)
    ) {
      const old = allUnits(previous).find((u) => u.id === row.recipient)!.hp;
      const hp = [...f.team, ...f.enemies].find(
        (u) => u.id === row.recipient
      )!.hp;
      loss += Math.max(0, old - hp);
      gain += Math.max(0, hp - old);
    }
    previous = { ...row.run, team: f.team, enemies: f.enemies };
  }
  return { ...r, loss, gain, after: r.before - loss + gain };
}
function replyEffects(row: ResultRow, projection: BlendActProjection) {
  const keys = new Set<string>();
  if (!row.run || !row.actorId) return keys;
  for (const b of projection.branches) {
    let rootActor: string | undefined;
    for (const f of b.frames) {
      const e = f.event,
        u = e?.actorId && allUnits(row.run).find((u) => u.id === e.actorId);
      if (e?.moveName && u && u.moves.some((m) => m.name === e.moveName))
        rootActor = e.actorId;
      if (e?.kind === "react" && rootActor === row.actorId && u) {
        const passive = u.passives.find((p) => p.name === e.moveName);
        if (passive) keys.add(`${u.id}:${passive.key}`);
      }
    }
  }
  return keys;
}
export function tacticalPayoff(row: ResultRow, aim?: string | null): string {
  const s = row.run,
    actor = s && allUnits(s).find((u) => u.id === row.actorId),
    enemy = s && allUnits(s).find((u) => u.id === row.recipient);
  if (!s || !actor || !enemy?.enemy) return "";
  const order = s.orders[enemy.id],
    move = order && order.move >= -1 ? moveAt(enemy, order.move) : undefined;
  const victim = order && allUnits(s).find((u) => u.id === order.target);
  const cells = row.cells.filter((c) => c.legal && (!aim || c.target === aim));
  const effects = cells.flatMap(
    (c) =>
      c.projection?.effects.filter(
        (e) =>
          e.actorId === actor.id &&
          e.targetId === enemy.id &&
          (e.chance === null || e.chance > 0)
      ) ?? []
  );
  const landed = (status: string) =>
    effects.some((e) => e.effect.status === status);
  if (
    enemy.charge !== null &&
    !!move &&
    !!victim &&
    committedLoss(row, enemy, victim) > 0 &&
    cells.some((c) =>
      c.projection?.branches.some((b) =>
        b.recipients.some(
          (r) =>
            r.id === enemy.id && r.chargeBefore !== null && r.canceledRelease
        )
      )
    )
  )
    return "release canceled if it lands";
  if (landed("stunned") || landed("entranced")) return "skips a turn";
  if (
    landed("frightened") &&
    move &&
    victim &&
    committedLoss(row, enemy, victim)
  ) {
    const after = cells
      .flatMap((c) => c.projection?.branches ?? [])
      .map((b) => allUnits(b.state).find((u) => u.id === enemy.id)!)
      .find((u) => u.conditions.some((c) => c.status === "frightened"));
    if (after) {
      const before = committedLoss(row, enemy, victim),
        next = Math.min(victim.hp, damagePreview(after, move, victim));
      if (before !== next) return `hit ${before} → ${next} if it lands`;
    }
    return "halves harm";
  }
  if (effects.some((e) => e.effect.support === "bind"))
    return "blocks approach";
  if (landed("slowed")) return "acts later";
  if (
    cells.some((c) =>
      c.projection?.branches.every(
        (b) => b.recipients.find((r) => r.id === enemy.id)!.after === 0
      )
    )
  )
    return move && victim && committedLoss(row, enemy, victim)
      ? "next hit canceled"
      : "";
  return "";
}
function incomingPayoff(row: ResultRow, aim?: string | null) {
  const s = row.run,
    actor = s && allUnits(s).find((u) => u.id === row.actorId),
    victim = s && allUnits(s).find((u) => u.id === row.recipient);
  if (!s || !actor || !victim || victim.enemy) return "";
  const cells = row.cells.filter((c) => c.legal && (!aim || c.target === aim));
  return s.enemies
    .flatMap((enemy) => {
      const order = s.orders[enemy.id];
      if (!order || order.target !== victim.id || order.move < -1) return [];
      const move = moveAt(enemy, order.move),
        before = committedLoss(row, enemy, victim);
      if (!before) return [];
      const branches = cells.flatMap((c) => c.projection?.branches ?? []);
      const alreadyActs = branches.some((b) => {
        const own = b.frames.findIndex((f) => f.event?.actorId === actor.id);
        return b.frames.some(
          (f, i) =>
            f.event?.actorId === enemy.id &&
            f.event.moveName === move.name &&
            (own < 0 || i < own)
        );
      });
      if (alreadyActs) return [];
      const effects = cells.flatMap(
        (c) =>
          c.projection?.effects.filter(
            (e) =>
              e.actorId === actor.id &&
              e.targetId === enemy.id &&
              (e.chance === null || e.chance > 0)
          ) ?? []
      );
      let next = before,
        cause = "";
      if (
        branches.length &&
        branches.every(
          (b) => allUnits(b.state).find((u) => u.id === enemy.id)!.hp === 0
        )
      ) {
        next = 0;
        cause = "knockout";
      } else if (
        enemy.charge !== null &&
        branches.some((b) =>
          b.recipients.some((r) => r.id === enemy.id && r.canceledRelease)
        )
      ) {
        next = 0;
        cause = "interrupt lands";
      } else if (
        effects.some(
          (e) =>
            e.effect.status === "stunned" || e.effect.status === "entranced"
        )
      ) {
        next = 0;
        cause = "Stun lands";
      } else if (
        move.approach === "closing" &&
        effects.some((e) => e.effect.support === "bind")
      ) {
        next = 0;
        cause = "Bind lands";
      } else if (effects.some((e) => e.effect.status === "frightened")) {
        const after = branches
          .map((b) => allUnits(b.state).find((u) => u.id === enemy.id)!)
          .find((u) => u.conditions.some((c) => c.status === "frightened"));
        if (after) {
          next = Math.min(victim.hp, damagePreview(after, move, victim));
          cause = "Fear lands";
        }
      }
      return next !== before
        ? [
            `${letter(s, enemy.id)} ${before} → ${next} ${
              cause === "knockout" ? "on knockout" : `if ${cause}`
            }`,
          ]
        : [];
    })
    .join("; ")
    .replace(/ if Fear lands; /g, "; ");
}
export function effectWords(e: EffectProjection) {
  const name = shortStatus(
    e.retained?.status ?? e.effect.status ?? e.effect.support
  );
  const duration =
    e.until === "permanent"
      ? "∞"
      : e.until === "source-loss"
      ? "while source lives"
      : e.until === "next-own-opening"
      ? "until own turn"
      : e.duration
      ? `${e.duration} ${e.duration === 1 ? "turn" : "turns"}`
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
      zeroReason: "",
      element: undefined as string | undefined,
      payoff: "",
    };
  const projections = cells.flatMap((c) =>
    c.projection ? [c.projection] : []
  );
  const values = projections.flatMap((p) =>
    (
      p.displayGroups ??
      p.branches.map((b, i) => ({ ...b, branchIndexes: [i] }))
    ).flatMap((b) => {
      const r = directChange(row, p, b.branchIndexes[0]);
      const change =
        `${r.loss ? `−${displayHP(r.loss)}` : ""}${
          r.gain ? `+${displayHP(r.gain)}` : ""
        }` || "0";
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
        .flatMap((p) => {
          const replies = replyEffects(row, p);
          return p.effects.filter(
            (e) =>
              e.targetId === row.recipient &&
              (!row.actorId ||
                e.actorId === row.actorId ||
                replies.has(`${e.actorId}:${e.moveKey}`)) &&
              !["harm", "displace", "restore"].includes(e.effect.support) &&
              (e.effect.support !== "remove" || removed.length > 0)
          );
        })
        .map((e) => [effectWords(e), e])
    ).values(),
  ];
  const charge =
    projections.some(
      (p) => p.release || p.branches.some((b) => b.charge === "start")
    ) &&
    !!row.run &&
    allUnits(row.run).find((u) => u.id === row.recipient)?.enemy;
  const release = projections.flatMap((p) =>
    (p.release
      ? [p.release]
      : p.branches.flatMap((b) => (b.release ? [b.release] : []))
    ).flatMap((release) =>
      release.aims
        .filter((a) => row.area || a.targetId === row.recipient)
        .flatMap((a) =>
          a.branches.flatMap((b) =>
            b.recipients
              .filter((r) => r.id === row.recipient)
              .map((r) => r.loss)
          )
        )
    )
  );
  const unresolved = projections.some((p) =>
    p.branches.some((b) => !b.complete)
  );
  const payoff = tacticalPayoff(row, aim) || incomingPayoff(row, aim);
  const changed =
    values.some((v) => v.label !== "0") ||
    effects.length ||
    charge ||
    unresolved ||
    payoff.length > 0;
  const actor = row.run && allUnits(row.run).find((u) => u.id === row.actorId),
    recipient =
      row.run && allUnits(row.run).find((u) => u.id === row.recipient);
  const chosen = actor ? moveAt(actor, row.move) : undefined;
  const conditionalSelf =
    recipient?.id === actor?.id &&
    projections.some((p) =>
      p.effects.some(
        (e) => e.targetId === actor?.id && e.effect.support === "restore"
      )
    );
  const elemental = chosen?.effects.some(
    (e) => e.support === "harm" || e.support === "displace"
  )
    ? chosen.element ?? actor?.element
    : undefined;
  const legalZero = !!(
    !charge &&
    elemental &&
    recipient?.enemy &&
    cells.some((c) => c.target === row.recipient) &&
    values.length &&
    !values.some((v) => v.label !== "0")
  );
  const zeroReason =
    legalZero && recipient && actor && chosen
      ? matchup(actor, recipient, chosen) === 0
        ? "matchup"
        : chosen.effects.some(
            (e) =>
              (e.support === "harm" || e.support === "displace") &&
              protectionDegree(recipient, {
                kind: "harm",
                mechanism: e.mechanism ?? "impact",
                element: elemental,
              }) === "immune"
          )
        ? "immunity"
        : "rounded down"
      : "";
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
  // Different aims are player choices. Only branches within one aim have odds.
  const aimDependent = !oneAim && distinct.length > 1;
  const aimWords = aimDependent
    ? [...new Set(values.map((v) => v.target))]
        .map((target) => {
          const local = values.filter((v) => v.target === target);
          const outcomes = [...new Set(local.map((v) => v.label))];
          const text = outcomes
            .map(
              (label) =>
                `${label}${
                  outcomes.length > 1
                    ? ` ${percent(
                        local
                          .filter((v) => v.label === label)
                          .reduce((n, v) => n + v.probability, 0)
                      )}`
                    : ""
                }`
            )
            .join(" or ");
          return `${text} if aimed at ${
            row.run
              ? letter(row.run, target) ||
                allUnits(row.run).find((u) => u.id === target)?.name
              : target
          }`;
        })
        .join("; ")
    : "";
  const deterministicAims =
    aimDependent &&
    [...new Set(values.map((v) => v.target))].every(
      (target) =>
        new Set(values.filter((v) => v.target === target).map((v) => v.label))
          .size === 1
    );
  const groupedAimWords = deterministicAims
    ? distinct
        .map((label) => {
          const targets = [
            ...new Set(
              values.filter((v) => v.label === label).map((v) => v.target)
            ),
          ];
          return `aim ${targets
            .map((target) =>
              row.run
                ? letter(row.run, target) ||
                  allUnits(row.run).find((u) => u.id === target)?.name
                : target
            )
            .join("/")}: ${label}`;
        })
        .join("; ")
    : aimWords;
  return {
    label: charge
      ? `charge → ${
          [...new Set(release)]
            .map((n) => (n ? `−${displayHP(n)}` : "0"))
            .join(" or ") || "?"
        } if released`
      : changed
      ? `${groupedAimWords || branches.join(" or ")}${
          unresolved ? "; ? later" : ""
        }${
          charge && release.some(Boolean)
            ? `; then ${[...new Set(release)]
                .map((n) => `−${displayHP(n)}`)
                .join(" or ")} on release`
            : ""
        }`
      : conditionalSelf && aim
      ? `aim ${
          row.run
            ? letter(row.run, aim) ||
              allUnits(row.run).find((u) => u.id === aim)?.name
            : aim
        }: 0`
      : legalZero
      ? "0"
      : "–",
    zeroReason,
    element: legalZero ? elemental : undefined,
    payoff,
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
      "mechanism" in p
        ? p.mechanism
        : "status" in p
        ? shortStatus(p.status)
        : p.type
    }${"element" in p && p.element ? ` ${p.element}` : ""} ${
      p.degree === "immune" ? "immune" : "−25%"
    } ${c.remaining === Infinity ? "permanent" : c.remaining + "↻"}`;
  }
  if (c.group === "mending" || c.group === "degrading")
    return `${shortStatus(c.status)} ${
      c.group === "mending" ? "+" : "−"
    }${tickAmount(c, u)} per turn ${
      c.remaining === Infinity ? "permanent" : c.remaining + "↻"
    }`;
  return `${shortStatus(c.status)} ${
    c.remaining === Infinity ? "permanent" : c.remaining + "↻"
  }`;
}
export function recoveryAmounts(s: BlendRun) {
  if (s.phase !== "camp") return [];
  const next = advanceBlendBattle(s);
  if (
    !next.log.slice(s.log.length).some((t) => t.startsWith("Recovery station:"))
  )
    return [];
  return s.team.map((u) => ({
    id: u.id,
    name: u.name,
    before: u.hp,
    after: next.team.find((t) => t.id === u.id)!.hp,
    amount: next.team.find((t) => t.id === u.id)!.hp - u.hp,
  }));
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
        r.loss ? `−${displayHP(r.loss)}` : "",
        r.gain ? `+${displayHP(r.gain)}` : "",
        r.wardAfter && !r.wardBefore ? "half harm until next turn" : "",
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
      `${r.loss ? "−" + displayHP(r.loss) : ""}${
        r.gain ? "+" + displayHP(r.gain) : ""
      }${r.wardAfter && !r.wardBefore ? "half harm" : ""}` || "0";
    values.set(text, (values.get(text) ?? 0) + b.probability);
  }
  return [...values]
    .map(([text, p]) => `${text}${values.size > 1 ? " " + percent(p) : ""}`)
    .join("/");
}
export const effectIntro: Record<string, string> = {
  paralyzed: "Closing moves blocked; stationary moves work.",
  frozen: "Closing moves blocked; stationary moves work.",
  pinned: "Closing moves blocked; stationary moves work.",
  buried: "Closing moves blocked; stationary moves work.",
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
    "Hidden creatures cannot be aimed at while an open ally stands; harm or displacement reveals them.",
  slowed: "Slow stretches unfinished waiting time; it halves effective speed.",
  hasted:
    "Haste shortens unfinished waiting time; it increases effective speed by half.",
  sedated: "Sedation stretches waiting time and suppresses replies.",
  stunned: "Stun cancels a charge and costs an own opportunity.",
  entranced: "Trance costs an own opportunity and preserves a charge.",
  restrained: "Bind blocks closing moves; stationary moves remain available.",
  shielded: "Shield halves incoming harm.",
  reinforced: "Reinforced reduces incoming harm by 25%.",
  protected:
    "Protection applies only to its named scope; permanent protection cannot be cleared.",
  mending: "Mend restores health at each own opening.",
  poisoned:
    "Poison harms at each own opening, separately from immediate move damage.",
  blinded: "Blind halves non-contact harm and blocks visual statuses.",
  disoriented:
    "Confused creatures randomly choose an eligible aim within the original side.",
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
  if (
    settled.room !== before.room &&
    frame.enemies.some((u) => !before.enemies.some((old) => old.id === u.id))
  )
    s.room = settled.room;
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
