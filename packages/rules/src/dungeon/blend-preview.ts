/** Exact local blend data. No UI, expected HP, sampling, or hidden seeded choices. */
import {
  blendMoves, resolveBlendDecision, resolveBlendIntents, openBlendRelease, resolveBlendRelease,
  type BlendFrame, type BlendRun,
} from "./blend.ts";
import {
  areaReach, legalTargets, moveAt, openActWindow,
  usable, LIKELIHOOD_PERCENT, type ActOptions, type Condition,
  type Move, type MoveEffect, type Order, type EffectObservation,
} from "./index.ts";

export type ChoicePath = { choices: number[]; probability: number };
export type RecipientProjection = {
  id: string; side: "actor" | "ally" | "foe";
  before: number; after: number; delta: number; loss: number; gain: number;
  conditionsBefore: Condition[]; conditionsAfter: Condition[];
  removed: Condition[]; added: Condition[]; refreshed: { before: Condition; after: Condition }[];
  wardBefore: boolean; wardAfter: boolean;
  chargeBefore: string | null; chargeAfter: string | null;
  canceledRelease: boolean;
  dueBefore: number | null; dueAfter: number | null;
  intervalBefore: number | null; intervalAfter: number | null;
  cooldownsBefore: number[]; cooldownsAfter: number[];
  signatureSpentBefore: boolean; signatureSpentAfter: boolean;
  recoveryBefore: number; recoveryAfter: number;
  passiveCooldownsBefore: number[]; passiveCooldownsAfter: number[];
  passiveSignatureSpentBefore: boolean[]; passiveSignatureSpentAfter: boolean[];
};
export type EffectProjection = {
  actorId: string; targetId: string; moveKey: string; effect: MoveEffect;
  chance: number | null; ruleChance: number; duration: number | null; until: "instant" | "own-opportunities" | "next-own-opening" | "permanent" | "source-loss" | "conditional"; timing: "now" | "next-own-opportunity" | "later-conditional";
  reason?: string; retained?: Condition;
  outcomes: { probability: number; applied: boolean | null; reason?: string; descriptor?: Condition; appliedDescriptor?: Condition }[];
};
export type IntentOutcome = {
  probability: number; recipients: RecipientProjection[]; frames: BlendFrame[];
  state: BlendRun; paths: ChoicePath[]; effects: EffectObservation[]; resolved: boolean; boundary?: string;
};
export type IntentProjection = {
  actorId: string; order: Order; originalTargetId: string;
  outcomes: IntentOutcome[];
  effects: EffectProjection[];
};
export type DeclaredForecast = {
  assumptions: string[]; intents: IntentProjection[];
  threats: { actorId: string; recipientId: string; outcomes: IntentOutcome[] }[];
  branchCount: number;
};
export type BlendProjectionBranch = {
  probability: number; paths: ChoicePath[]; state: BlendRun; frames: BlendFrame[];
  complete: boolean; boundary?: string; effects: EffectObservation[];
  recipients: RecipientProjection[];
  charge: "start" | "release" | "cancel" | "lapse" | "none";
  forecast: DeclaredForecast;
  openings: OpeningProjection[];
  release?: NonNullable<BlendActProjection["release"]>;
};
export type BlendActProjection = {
  order: Order; legal: boolean; reason?: string; unaffected: boolean; baseline: RecipientProjection[];
  branches: BlendProjectionBranch[]; effects: EffectProjection[];
  /** Merged current-result vectors for rendering. Exact continuation snapshots
   * remain in branches for replay and conditional future forecasts. */
  displayGroups?: { probability: number; branchIndexes: number[]; recipients: RecipientProjection[] }[];
  release?: {
    timing: "next-own-opportunity"; due: number; releaseAt: number; assumptions: string[]; exposure: string[];
    opening: { id: string; before: number; after: number; frames: BlendFrame[] }[];
    aims: { targetId: string; branches: { probability: number; paths: ChoicePath[]; state: BlendRun; recipients: RecipientProjection[]; frames: BlendFrame[]; effects: EffectObservation[] }[] }[];
  };
};
export type OpeningProjection = {
  id: string; timing: "next-own-opportunity"; due: number | null;
  before: number; after: number | null; frames: BlendFrame[];
  assumption: string;
};
export type ProjectionOptions = {
  /** A four-way current-result comparison can request only its current vectors.
   * Declared incoming threats are projected separately once for the board. */
  includeForecast?: boolean;
  /** Positive distinct-outcome cap per enumeration (a cell, its forecast, or a release aim).
   * This is not a cumulative grid budget. Exceeding it throws before any grid is returned.
   * Omit to enumerate exhaustively. Never samples or changes legal moves.
   */
  maxBranches?: number;
};
export class ProjectionLimitError extends Error {
  constructor(readonly limit: number) { super(`Exact projection exceeds ${limit} distinct display outcomes. No partial result was returned.`); }
}
class NeedChoice { constructor(readonly probabilities: readonly number[]) {} }
const all = (s: BlendRun) => [...s.team, ...s.enemies];
const unit = (s: BlendRun, id: string) => all(s).find(u => u.id === id)!;

/** Stable equality includes Maps, Infinity and undefined, unlike JSON cloning. */
function key(value: unknown): string {
  return JSON.stringify(value, (_name, v: unknown) => {
    if (v === undefined) return ["$undefined"];
    if (typeof v === "number" && !Number.isFinite(v)) return ["$number", String(v)];
    if (v instanceof Map) return ["$map", [...v]];
    if (v instanceof Set) return ["$set", [...v]];
    return v;
  });
}
/** History and random cursors do not create a new displayed outcome. Preserve the
 * underlying snapshots and paths for exact replay, grouped under one cap entry.
 * Conditions, costs, clocks and executed effect observations remain significant.
 * Fresh orders chosen after a close are continuation alternatives, not another
 * result of the current act. Their forecasts still retain their exact paths.
 */
function displayOutcome(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(displayOutcome);
  if (!value || typeof value !== "object" || value instanceof Map || value instanceof Set) return value;
  return Object.fromEntries(Object.entries(value).filter(([name]) => !["rng", "log", "trace", "stats", "text", "roll", "orders"].includes(name))
    .map(([name, entry]) => [name, displayOutcome(entry)]));
}
/** Re-run only at categorical decision boundaries; never inspect seeded outcomes. */
function enumerate<T>(run: (choose: NonNullable<ActOptions["choose"]>) => T, options: ProjectionOptions = {}, fingerprint: (value: T) => unknown = value => value): { value: T; probability: number; paths: ChoicePath[] }[] {
  if (options.maxBranches !== undefined && (!Number.isInteger(options.maxBranches) || options.maxBranches < 1))
    throw new Error("maxBranches must be a positive integer.");
  const pending: ChoicePath[] = [{ choices: [], probability: 1 }], merged = new Map<string, { value: T; probability: number; paths: ChoicePath[] }>();
  let displayed: Set<string> | undefined;
  while (pending.length) {
    const path = pending.pop()!;
    let cursor = 0;
    try {
      const value = run(probabilities => {
        if (cursor === path.choices.length) throw new NeedChoice(probabilities);
        return path.choices[cursor++];
      });
      const encoded = key(fingerprint(value)), previous = merged.get(encoded);
      if (previous) { previous.probability += path.probability; previous.paths.push(path); }
      else merged.set(encoded, { value, probability: path.probability, paths: [path] });
      if (options.maxBranches !== undefined && merged.size > options.maxBranches) {
        displayed ??= new Set([...merged.values()].map(b => key(displayOutcome(fingerprint(b.value)))));
        displayed.add(key(displayOutcome(fingerprint(value))));
        if (displayed.size > options.maxBranches) throw new ProjectionLimitError(options.maxBranches);
      }
    } catch (error) {
      if (!(error instanceof NeedChoice)) throw error;
      for (let i = error.probabilities.length - 1; i >= 0; i--) if (error.probabilities[i] > 0)
        pending.push({ choices: [...path.choices, i], probability: path.probability * error.probabilities[i] });
    }
  }
  return [...merged.values()];
}
function recipients(before: BlendRun, after: BlendRun, actorId: string, frames: BlendFrame[] = []): RecipientProjection[] {
  const performer = unit(before, actorId);
  return all(before).map(u => {
    const next = unit(after, u.id);
    let previousHP = u.hp, loss = 0, gain = 0;
    for (const health of [...frames.map(f => [...f.team, ...f.enemies].find(t => t.id === u.id)!.hp), next.hp]) {
      loss += Math.max(0, previousHP - health); gain += Math.max(0, health - previousHP); previousHP = health;
    }
    const identity = (c: Condition) => key([c.status, c.group, c.protection, c.removable, c.element, c.sustained]);
    return {
      id: u.id, side: u.id === actorId ? "actor" : u.enemy === performer.enemy ? "ally" : "foe",
      before: u.hp, after: next.hp, delta: next.hp - u.hp, loss, gain,
      conditionsBefore: structuredClone(u.conditions), conditionsAfter: structuredClone(next.conditions),
      removed: u.conditions.filter(c => !next.conditions.some(n => identity(c) === identity(n))).map(c => structuredClone(c)),
      added: next.conditions.filter(c => !u.conditions.some(n => identity(c) === identity(n))).map(c => structuredClone(c)),
      refreshed: u.conditions.flatMap(c => { const n = next.conditions.find(n => identity(c) === identity(n)); return n && key(c) !== key(n) ? [{ before: structuredClone(c), after: structuredClone(n) }] : []; }),
      wardBefore: u.ward, wardAfter: next.ward, chargeBefore: u.charge, chargeAfter: next.charge,
      canceledRelease: !!next.canceledRelease,
      dueBefore: before.slots.find(slot => slot.actorId === u.id)?.due ?? null,
      dueAfter: after.slots.find(slot => slot.actorId === u.id)?.due ?? null,
      intervalBefore: before.slots.find(slot => slot.actorId === u.id)?.interval ?? null,
      intervalAfter: after.slots.find(slot => slot.actorId === u.id)?.interval ?? null,
      cooldownsBefore: [...u.cooldowns], cooldownsAfter: [...next.cooldowns],
      signatureSpentBefore: u.signatureSpent, signatureSpentAfter: next.signatureSpent,
      recoveryBefore: u.recovery, recoveryAfter: next.recovery,
      passiveCooldownsBefore: [...u.passiveCooldowns], passiveCooldownsAfter: [...next.passiveCooldowns],
      passiveSignatureSpentBefore: [...(u.passiveSignatureSpent ?? [])], passiveSignatureSpentAfter: [...(next.passiveSignatureSpent ?? [])],
    };
  });
}
function illegal(s: BlendRun, order: Order): string | undefined {
  if (s.phase !== "planning" || !s.active) return "No open companion opportunity.";
  const u = unit(s, s.active.actorId), m = moveAt(u, order.move);
  if (order.move < -1 || order.move >= u.moves.length || !Number.isInteger(order.move)) return "Unknown move.";
  if (u.hp <= 0) return "Actor has fallen.";
  if (u.charge !== null && order.move !== u.chargeMove) return "Only the charging move can release.";
  if (!blendMoves(s).includes(order.move)) {
    if (m.signature && u.signatureSpent) return "Action signature already spent.";
    if (!usable(m)) return "No supported effect here.";
    if (u.cooldowns[order.move] > 0) return `Move is resting for ${u.cooldowns[order.move]} own opportunities.`;
    if (u.bound && m.approach === "closing") return "Binding blocks a closing move.";
    if (s.active.window.opened.recovering && m.preparation === "prolonged") return "Charge recovery blocks a new start.";
    if (order.move === -1) return "Desperate strike is unavailable while a damaging move is legal or actor is bound.";
    return "No legal aim or unavailable move.";
  }
  const target = all(s).find(t => t.id === order.target);
  if (!target) return "Unknown aim.";
  if (target.hp <= 0) return "Aim has fallen; combat moves cannot revive.";
  if (!legalTargets(s, u, order.move).some(t => t.id === target.id)) {
    if (target.id === u.id) return "Self effects are automatic; self is not a selectable aim.";
    if (target.enemy !== u.enemy && target.conditions.some(c => c.group === "concealment")) return "Aim is concealed while another open foe stands.";
    return "Move has no effect in this aim lane.";
  }
}
/** Force an enumerated path through the actual bounded scheduler and resolver. */
export function replayBlendBranch(s: BlendRun, order: Order | null, choices: readonly number[]) {
  let cursor = 0;
  const result = resolveBlendDecision(s, order, () => {
    if (cursor >= choices.length) throw new Error("Branch path ended before resolution.");
    return choices[cursor++];
  });
  if (cursor !== choices.length) throw new Error("Unused forced branch choices.");
  return result;
}

/** Every standing enemy's existing commitment, in shared declared execution order. */
export function projectBlendIntents(s: BlendRun, options: ProjectionOptions = {}): DeclaredForecast {
  const declared = s.enemies.filter(u => u.hp > 0 && s.orders[u.id]);
  const outcomes = enumerate(choose => resolveBlendIntents(s, choose), options, value => ({ state: value.state, frames: value.frames, effects: value.effects, boundary: value.boundary }));
  const intents: IntentProjection[] = declared.map(u => {
    const observed = outcomes.map(b => {
      const act = b.value.acts.find(a => a.actorId === u.id), fallen = unit(b.value.state, u.id).hp <= 0;
      return { probability: b.probability, state: act?.after ?? s, effects: act?.effects ?? [], complete: !!act || fallen,
        boundary: !act && !fallen ? b.value.boundary ?? "A prior ending prevents this declared opportunity." : undefined };
    });
    const move = s.orders[u.id].move >= -1 ? moveAt(u, s.orders[u.id].move) : undefined;
    const target = all(s).find(t => t.id === s.orders[u.id].target);
    const authored = move && target ? move.effects.flatMap(e => (e.recipient === "self" ? [u] : e.recipient === "area" ? [target, ...areaReach(s, u, move, target)] : [target])
      .map(t => ({ actorId: u.id, targetId: t.id, move, effect: e }))) : [];
    return { actorId: u.id, order: structuredClone(s.orders[u.id]), originalTargetId: s.orders[u.id].target,
    effects: summarizeEffects(authored, observed, u.id, () => false, true),
    outcomes: outcomes.map(b => {
      const act = b.value.acts.find(a => a.actorId === u.id);
      const fallen = unit(b.value.state, u.id).hp <= 0;
      return { probability: b.probability, recipients: recipients(act?.before ?? s, act?.after ?? s, u.id, act?.frames),
        frames: act?.frames ?? [], effects: act?.effects ?? [], resolved: !!act || fallen,
        ...(!act && !fallen ? { boundary: b.value.boundary ?? "A prior ending prevents this declared opportunity." } : {}),
        state: b.value.state, paths: b.paths };
    }),
  }; });
  // The same conditional vectors back both enemy rows and recipient threat tags.
  // Each vector is this intent's act, including its synchronous replies. Shared
  // path probabilities preserve correlations across the complete declared circuit.
  const threats = intents.flatMap(intent => all(s).filter(u => u.id === intent.order.target || intent.outcomes.some(b => b.frames.some(f => f.event?.targetId === u.id) || b.recipients.some(r => r.id === u.id && (r.loss > 0 || r.gain > 0 || key(r.conditionsBefore) !== key(r.conditionsAfter) || r.wardBefore !== r.wardAfter))))
    .map(u => ({ actorId: intent.actorId, recipientId: u.id, outcomes: intent.outcomes })));
  return {
    assumptions: ["Only already declared orders execute, in scheduler order; no new enemy choices are selected.", "Every intervening companion passes after its mandatory opening, ticks and any forced control loss; this is an explicit conditional choice.", "Durations, opening ticks, redirects, preparation, replies and source cleanup execute on the declared circuit. Stop at an undeclared enemy choice frontier; unresolved rows are unknown, never zero."],
    intents, threats, branchCount: outcomes.reduce((n,b) => n + b.paths.length, 0),
  };
}
type EffectIdentity = Pick<EffectObservation, "actorId" | "targetId" | "move" | "effect">;
type ObservedBranch = Pick<BlendProjectionBranch, "effects" | "probability" | "state" | "complete" | "boundary">;
function summarizeEffects(authored: EffectIdentity[], branches: ObservedBranch[], pendingActorId: string, startsCharge: (row: EffectIdentity) => boolean, later = false): EffectProjection[] {
  const identities = new Map<string, EffectIdentity>();
  const id = (o: EffectIdentity) => key([o.actorId, o.move.key, o.effect.key, o.targetId]);
  for (const row of authored) identities.set(id(row), row);
  for (const b of branches) for (const o of b.effects) identities.set(id(o), o);
  return [...identities.values()].map(row => {
    const outcomes = branches.map(b => {
      const actual = b.effects.find(o => id(o) === id(row));
      const unresolved = !actual && !b.complete && row.actorId === pendingActorId;
      const finalDescriptor = actual?.applied && actual.effect.status ? unit(b.state, actual.targetId).conditions.find(c => c.status === actual.effect.status) : undefined;
      return { probability: b.probability, applied: unresolved ? null : actual?.applied ?? false,
        ...(actual?.descriptor ? { appliedDescriptor: structuredClone(actual.descriptor) } : {}),
        ...(finalDescriptor ? { descriptor: structuredClone(finalDescriptor) } : {}),
        ...(actual?.reason ? { reason: actual.reason } : !actual ? { reason: b.complete ? "This effect does not reach this recipient on this branch." : b.boundary } : {}) };
    });
    const applied = outcomes.filter(o => o.applied), descriptors = applied.map(o => o.descriptor).filter((c): c is Condition => !!c);
    const sameDescriptor = descriptors.length > 0 && descriptors.every(c => key(c) === key(descriptors[0]));
    const retained = sameDescriptor ? descriptors[0] : undefined;
    const unresolved = outcomes.some(o => o.applied === null);
    const chance = unresolved ? null : outcomes.reduce((n,o) => n + (o.applied ? o.probability : 0), 0);
    const duration = row.effect.support === "protect" ? null : descriptors.length ? descriptors.every(c => c.remaining === descriptors[0].remaining) ? descriptors[0].remaining : null : row.effect.status && applied.length ? 0 : row.effect.opportunities ?? 0;
    const starts = startsCharge(row);
    const boundaries = new Set(descriptors.map(c => c.remaining === Infinity ? "permanent" : c.sustained ? "source-loss" : "own-opportunities"));
    const until = row.effect.support === "protect" ? "next-own-opening" : boundaries.size > 1 ? "conditional"
      : boundaries.size === 1 ? [...boundaries][0] : row.effect.sustained ? "source-loss" : row.effect.status ? "own-opportunities" : "instant";
    return { actorId: row.actorId, targetId: row.targetId, moveKey: row.move.key, effect: structuredClone(row.effect), chance,
      ruleChance: row.effect.support === "status" || row.effect.support === "bind" ? LIKELIHOOD_PERCENT[row.effect.likelihood] / 100 : 1,
      duration, until: until as EffectProjection["until"],
      timing: later || starts || unresolved ? "later-conditional" : row.effect.group === "degrading" || row.effect.group === "mending" ? "next-own-opportunity" : "now",
      ...(chance === 0 || unresolved ? { reason: unresolved ? outcomes.find(o => o.applied === null)?.reason ?? "Unresolved intervening choice." : starts ? "Charge starts now; this effect is conditional on release." : outcomes.find(o => o.reason)?.reason ?? "No immediate effect on this recipient." } : {}),
      ...(retained ? { retained } : {}), outcomes };
  });
}
function effectRows(s: BlendRun, order: Order | null, branches: BlendProjectionBranch[]): EffectProjection[] {
  const u = unit(s, s.active!.actorId), m = order ? moveAt(u, order.move) : undefined, target = order ? unit(s, order.target) : undefined;
  const authored = m && target ? m.effects.flatMap(e => (e.recipient === "self" ? [u] : e.recipient === "area" ? [target, ...areaReach(s, u, m, target)] : [target])
    .map(t => ({ actorId: u.id, targetId: t.id, move: m, effect: e }))) : [];
  return summarizeEffects(authored, branches, u.id, row => row.actorId === u.id && m?.preparation === "prolonged" && u.charge === null);
}
const localOptions = (s: BlendRun, choose: NonNullable<ActOptions["choose"]>): ActOptions => ({
  choose, expiryAtClose: true, liveSourceSustain: true, passiveSignatures: true, canceledRelease: true,
  recoveryAtOpen: true, elapsedTime: s.time, openWindows: s.preparing.map(p => p.window),
});
/** Prospective ticks are separate facts, conditional on no intervening changes. */
export function projectBlendOpenings(s: BlendRun): OpeningProjection[] {
  return all(s).filter(u => u.hp > 0).map(u => {
    const slot = s.slots.find(slot => slot.actorId === u.id);
    if (!slot) return { id: u.id, timing: "next-own-opportunity", due: null, before: u.hp, after: null, frames: [],
      assumption: "An opportunity is already open or no next slot exists; its close and intervening choices are unresolved." };
    const copy = structuredClone(s), target = unit(copy, u.id);
    copy.time = slot.due;
    const opened = openActWindow(copy, u.id, { ...localOptions(copy, () => 0), choose: undefined });
    return { id: u.id, timing: "next-own-opportunity", due: slot.due, before: u.hp, after: target.hp,
      frames: opened.frames.map(f => ({ ...f, time: slot.due })),
      assumption: "Next own opening under current conditions and source survival, with no intervening changes; this is not immediate move damage." };
  });
}
function releasePreview(s: BlendRun, actorId: string, order: Order, options: ProjectionOptions): NonNullable<BlendActProjection["release"]> {
  const opened = openBlendRelease(s, actorId), future = opened.state, u = unit(future, actorId);
  const opening = [{ id: u.id, before: unit(s, actorId).hp, after: u.hp, frames: opened.opening }];
  const aims = u.hp > 0 ? legalTargets(future, u, order.move).map(target => ({ targetId: target.id,
    branches: enumerate(choose => resolveBlendRelease(s, actorId, { move: order.move, target: target.id }, choose), options)
      .map(b => ({ probability: b.probability, paths: b.paths, state: b.value.state, effects: b.value.effects, frames: b.value.frames,
        recipients: recipients(future, b.value.state, actorId, b.value.frames).map(r => r.id === actorId ? r : { ...r, dueBefore: null, dueAfter: null, intervalBefore: null, intervalAfter: null }) })),
  })) : [];
  return { timing: "next-own-opportunity", due: opened.due, releaseAt: opened.due + 0.1,
    assumptions: ["Release under frozen current conditions with no intervening changes; all unknown choices, source loss and interference remain conditional.", "Companion chooses a fresh legal release aim; start does not lock the target.", "Prospective opening ticks are separate from current HP loss and occur only once at that opening.", "Other creatures' future waiting clocks are unresolved beyond unknown intervening choices; their release-vector clock fields are null."],
    exposure: ["Stun or displacement cancels a living charge; displacement immunity blocks that interruption.", "Trance delays release; binding stops a closing release; stationary releases remain possible.", "Defeat removes the charge and every future opportunity."], opening, aims };
}
function projectBranches(s: BlendRun, order: Order | null, options: ProjectionOptions): BlendProjectionBranch[] {
  const actorId = s.active!.actorId, u = unit(s, actorId);
  const outcomes = enumerate(choose => resolveBlendDecision(s, order, choose), options);
  const branches: BlendProjectionBranch[] = outcomes.map(b => {
    const after = unit(b.value.state, actorId), events = b.value.frames.map(f => f.event);
    const charge = events.some(e => e?.kind === "lapsed" && e.actorId === actorId) ? "lapse"
      : events.some(e => e?.kind === "charge" && e.actorId === actorId) ? "start"
      : u.charge !== null && after.charge === null ? (events.some(e => e?.actorId === actorId && ["blocked", "lost", "broken"].includes(e.kind)) || after.hp <= 0 ? "cancel" : "release") : "none";
    return { ...b.value, probability: b.probability, paths: b.paths, recipients: recipients(s, b.value.state, actorId, b.value.frames), charge, forecast: options.includeForecast === false
      ? { assumptions: ["Conditional continuation forecast was not requested for this current-result vector."], intents: [], threats: [], branchCount: 0 }
      : projectBlendIntents(b.value.state, options), openings: projectBlendOpenings(b.value.state),
      ...(charge === "start" && b.value.complete ? { release: releasePreview(b.value.state, actorId, order!, options) } : {}) };
  });
  return branches;
}
const noChange = (branches: BlendProjectionBranch[]) => branches.every(b => b.complete && b.recipients.every(r => r.before === r.after && key(r.conditionsBefore) === key(r.conditionsAfter) && r.wardBefore === r.wardAfter && r.chargeBefore === r.chargeAfter));
function displayGroups(branches: BlendProjectionBranch[]): NonNullable<BlendActProjection["displayGroups"]> {
  const groups = new Map<string, NonNullable<BlendActProjection["displayGroups"]>[number]>();
  branches.forEach((b, i) => {
    const encoded = key(displayOutcome({ recipients: b.recipients, effects: b.effects,
      complete: b.complete, boundary: b.boundary, charge: b.charge, release: b.release }));
    const group = groups.get(encoded);
    if (group) { group.probability += b.probability; group.branchIndexes.push(i); }
    else groups.set(encoded, { probability: b.probability, branchIndexes: [i], recipients: b.recipients });
  });
  return [...groups.values()];
}
/** Post-opening decision -> exact current transaction branches plus explicitly conditional future facts.
 * complete:false stops at a real intervening prompt; chance:null means unresolved, not 0%.
 * State/frames include full actor costs, own-side consequences and synchronous replies.
 */
export function projectBlendAct(s: BlendRun, order: Order, options: ProjectionOptions = {}): BlendActProjection {
  const reason = illegal(s, order);
  if (reason) return { order: structuredClone(order), legal: false, reason, unaffected: true,
    baseline: s.active ? recipients(s, s, s.active.actorId) : [], branches: [], effects: [] };
  const branches = projectBranches(s, order, options), effects = effectRows(s, order, branches), unaffected = noChange(branches);
  return { order: structuredClone(order), legal: true, unaffected, baseline: recipients(s, s, s.active!.actorId), ...(unaffected ? { reason: effects.find(e => e.reason)?.reason ?? "No immediate recipient change." } : {}), branches, effects, displayGroups: displayGroups(branches),
    ...(branches.length === 1 && branches[0].release ? { release: branches[0].release } : {}) };
}
export function projectBlendPass(s: BlendRun, options: ProjectionOptions = {}): Omit<BlendActProjection, "order"> & { order: null } {
  if (!s.active || s.phase !== "planning") throw new Error("Projection requires an open companion decision.");
  const branches = projectBranches(s, null, options);
  return { order: null, legal: true, unaffected: noChange(branches), baseline: recipients(s, s, s.active!.actorId), branches, displayGroups: displayGroups(branches), effects: effectRows(s, null, branches) };
}
/** All authored move/aim cells, including disabled lanes, plus fallback and distinct Pass.
 * Decisions are already open: no current opening tick is re-applied to any cell.
 * Inputs, RNG, intentions and Record remain untouched. Infinity and window identity survive.
 */
export function projectBlendGrid(s: BlendRun, options: ProjectionOptions = {}) {
  if (!s.active || s.phase !== "planning") throw new Error("Projection requires an open companion decision.");
  const u = unit(s, s.active.actorId);
  return { actorId: u.id, opportunity: s.active.opportunity, openingAlreadyApplied: true as const,
    cells: [...u.moves.map((_,i) => i), -1].flatMap(move => all(s).map(t => projectBlendAct(s, { move, target: t.id }, options))),
    pass: projectBlendPass(s, options), openings: projectBlendOpenings(s), forecast: projectBlendIntents(s, options) };
}
