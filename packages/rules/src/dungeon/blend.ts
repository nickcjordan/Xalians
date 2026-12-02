// Local Powerworks blend. Clocks are abstract simulation units, never wall time.
import {
  cleanupSustained, command, createRun, damagePreview,
  finishActWindow, legalMoves, legalTargets, moveAt, openActWindow,
  readCompanion, unitIds, aimsAtFoe, aimsAtSquadmate, usable,
  type ActOptions, type ActWindow, type BattleEvent, type Frame,
  type Move, type Order, type Run, type Unit, type EffectObservation,
} from "./index.ts";
import { advanceBlendBattle, isBlendPace, type BlendConfig } from "./blend-pace.ts";
export { BLEND_PACES, BLEND_PACE_SETTINGS, isBlendPace, advanceBlendBattle, type BlendPace, type BlendConfig } from "./blend-pace.ts";
import { readEffect } from "./reading.ts";
import { generateXalian, getSpeciesTemplates } from "../generator/canonicalCreatureRelease.ts";
import { ENCOUNTER_XP, FINAL_ENCOUNTER_XP, TARGET_SIZE_WEIGHT } from "./levers.ts";

export const BLEND_SQUAD = [
  ["bioflim", "036"], ["hippochamp", "008"], ["vespersyn", "014"], ["voltish", "098"],
] as const;
export const BLEND_CLOCK = { numerator: 1000, base: 100, slow: 0.5, haste: 1.5, sedation: 1.5, brief: 0.1, stallWindow: 10, stallCount: 6 } as const;
/** Read Haste before classic's unsupported reading would discard its metadata. */
export const readBlendEffect = (effect: Parameters<typeof readEffect>[0], ongoing = false) => readEffect(effect, ongoing, true);
export type BlendSlot = { actorId: string; due: number; interval: number };
export type BlendOpportunity = { actorId: string; opportunity: number; window: ActWindow };
type Preparation = BlendOpportunity & { due: number; order: Order | null };
export type BlendTrace = Omit<BattleEvent, "kind"> & {
  kind: BattleEvent["kind"] | "opportunity" | "execution" | "release" | "pass" | "close";
  time: number; room: number; opportunity?: number;
  originalTargetId?: string; order?: Order | null; nextDue?: number;
};
export type BlendStats = {
  opportunities: Record<string, number>; executions: Record<string, number>;
  encounters: { room: number; opportunities: Record<string, number> }[];
  charges: { started: number; released: number; broken: number };
  redirects: number; stalledWindows: number;
};
export type BlendRun = Run & BlendConfig & {
  mode: "blend"; time: number; slots: BlendSlot[]; preparing: Preparation[];
  active: BlendOpportunity | null; nextOpportunity: number;
  tieOrder: string[]; tieCursor: number;
  windowEnd: number; windowHP: Record<string, number>;
  trace: BlendTrace[]; stats: BlendStats;
};
export type BlendCommand =
  | { kind: "act"; opportunity: number; order: Order | null }
  | { kind: "continue" | "retreat" }
  | { kind: "revive"; id: string };
export type BlendRoll = { actorId: string; targetId: string; status: string; roll: number; chance: number; applied: boolean };
export type BlendRail = { slots: BlendSlot[]; orders: BlendRun['orders']; tieCursor: number };
export type BlendFrame = Frame & { time: number; originalTargetId?: string; roll?: BlendRoll; rail?: BlendRail };
export type BlendResult = { state: BlendRun; frames: BlendFrame[] };
export type BlendPolicy = (state: Readonly<BlendRun>) => Order | null;
const units = (s: Run) => [...s.team, ...s.enemies];
const actor = (s: Run, id: string) => {
  const u = units(s).find(u => u.id === id);
  if (!u) throw new Error(`Invalid blend actor ${id}.`);
  return u;
};
const hp = (s: Run) => Object.fromEntries(units(s).map(u => [u.id, u.hp]));
const has = (u: Unit, name: string) => u.conditions.some(c => c.status === name);
export function blendSpeed(u: Unit): number {
  return Math.floor(u.speed * (has(u, "slowed") ? BLEND_CLOCK.slow : 1) * (has(u, "hasted") ? BLEND_CLOCK.haste : 1));
}
export function blendInterval(u: Unit): number {
  return BLEND_CLOCK.numerator / (BLEND_CLOCK.base + Math.max(1, blendSpeed(u))) * (has(u, "sedated") ? BLEND_CLOCK.sedation : 1);
}

/** U03 is checked before the classic harm-first transition can misread a graph. */
export function admitBlendMove(m: Pick<Move, "effects">, ongoing = false): void {
  const keys = new Map(m.effects.map(e => [e.key, e]));
  if (keys.size !== m.effects.length) throw new Error("U03 dependency: duplicate effect key.");
  for (const e of m.effects) if (e.requires) {
    const required = keys.get(e.requires);
    if (ongoing || e.type === "harm" || e.type === "displace" || !required || required.requires)
      throw new Error(`U03 dependency: unsupported graph at ${e.key}.`);
  }
}
function admit(u: Unit) {
  u.blendTempo = true;
  for (const m of [...u.moves, ...u.passives]) {
    admitBlendMove(m, "kind" in m && m.kind === "ongoing");
  }
}
function draw(s: Run): number {
  s.rng = (Math.imul(s.rng, 1664525) + 1013904223) >>> 0;
  return s.rng / 4294967296;
}
function nextLegal(u: Unit): Unit {
  const next = structuredClone(u);
  next.cooldowns = next.cooldowns.map(n => Math.max(0, n - 1));
  return next;
}
function branchChoice(s: BlendRun, probabilities: readonly number[], projection: ProjectionControl): number {
  const index = projection.choose!(probabilities);
  if (!Number.isInteger(index) || !probabilities[index]) throw new Error("Invalid blend planning branch.");
  s.rng = (Math.imul(s.rng, 1664525) + 1013904223) >>> 0;
  return index;
}
function plan(s: BlendRun, u: Unit, projection?: ProjectionControl) {
  if (u.hp <= 0) { delete s.orders[u.id]; return; }
  if (u.canceledRelease) { s.orders[u.id] = { move: -2, target: u.charge ?? "" }; return; }
  const future = nextLegal(u);
  const available = legalMoves(future, s);
  const charge = available.find(i => i >= 0 && u.moves[i].preparation === "prolonged");
  const guard = available.find(i => i >= 0 && u.moves[i].effects.some(e => e.support === "protect"));
  let index = charge ?? available.find(i => i !== guard) ?? available[0];
  if (guard !== undefined && available.length > 1 && charge === undefined && (projection?.choose ? branchChoice(s, [1 / 3, 2 / 3], projection) === 0 : draw(s) < 1 / 3)) index = guard;
  if (index === undefined) { s.orders[u.id] = { move: -2, target: "" }; return; }
  const targets = legalTargets(s, future, index);
  if (!targets.length) throw new Error(`Invalid blend intent: no targets for ${u.id}.`);
  let target = targets[0];
  if (u.charge !== null) target = units(s).find(t => t.id === u.charge) ?? target;
  else {
    const weights = targets.map(t => Math.pow(t.max, TARGET_SIZE_WEIGHT));
    const total = weights.reduce((a, b) => a + b, 0);
    if (projection?.choose) target = targets[branchChoice(s, weights.map(w => w / total), projection)];
    else {
      let roll = draw(s) * total;
      for (let i = 0; i < targets.length; i++) if ((roll -= weights[i]) < 0) { target = targets[i]; break; }
    }
  }
  s.orders[u.id] = { move: index, target: target.id };
}

/** Seats an admitted battle at entry. Useful for synthetic fixtures and local experiments. */
export function seatBlendEncounter(battle: Run): BlendRun {
  const s = structuredClone(battle) as BlendRun;
  if (s.phase !== "planning") throw new Error("Only a planning battle can enter the blend timeline.");
  for (const u of units(s)) admit(u);
  s.mode = "blend"; s.time = 0; s.active = null; s.preparing = []; s.nextOpportunity = 1;
  s.tieOrder = units(s).map(u => u.id).sort(); s.tieCursor = 0;
  s.slots = units(s).filter(u => u.hp > 0).map(u => ({ actorId: u.id, due: blendInterval(u), interval: blendInterval(u) }));
  s.windowEnd = BLEND_CLOCK.stallWindow; s.windowHP = hp(s); s.stalled = 0;
  s.trace = []; s.stats = { opportunities: {}, executions: {}, encounters: [{ room: s.room, opportunities: {} }], charges: { started: 0, released: 0, broken: 0 }, redirects: 0, stalledWindows: 0 };
  s.orders = {};
  for (const u of s.enemies) plan(s, u);
  return s;
}
export function createBlendRun(seed = 1, config: BlendConfig = {}): BlendRun {
  if (config.pace !== undefined && !isBlendPace(config.pace)) throw new Error("Invalid blend pace.");
  const battle: Run & BlendConfig = createRun(seed);
  // Omit the default field to preserve existing Standard fingerprints.
  if (config.pace && config.pace !== "standard") battle.pace = config.pace;
  const templates = getSpeciesTemplates();
  const ids = unitIds(BLEND_SQUAD.map(([species]) => species));
  battle.team = BLEND_SQUAD.map(([species, ordinal], i) => {
    const template = templates.find(t => t.key === species)!;
    return readCompanion(generateXalian(species, `blend-pass1-${species}-${ordinal}`, { serial: 1,
      origin: template.homePlanet, profile: "full", generatedAt: "2026-12-01T00:00:00.000Z" }), ids[i], undefined, { blendTempo: true });
  });
  // Classic entry shuffles each row once; regenerate entry with the pinned team.
  battle.phase = "camp"; battle.room = -1; battle.rng = seed >>> 0;
  return advanceBlend(seatBlendEncounter(advanceBlendBattle(battle, true))).state;
}
type ProjectionControl = {
  choose?: ActOptions["choose"];
  effects?: EffectObservation[];
  opportunity: number;
  actorId?: string;
  closed: boolean;
  boundary?: string;
  remaining?: Set<string>;
  acts?: DeclaredAct[];
};
// Playback observation is local to a command, never stored in a run or used by previews.
const observations = new WeakMap<BlendRun, { pending?: { roll: number; chance: number }; rolls: BlendRoll[] }>();
function observedRail(s: BlendRun, frame?: Frame): BlendRail {
  const roster = frame ? [...frame.team, ...frame.enemies] : units(s);
  const slots = s.slots.flatMap(slot => {
    const u = roster.find(u => u.id === slot.actorId);
    if (!u || u.hp <= 0) return [];
    const interval = blendInterval(u);
    return [{ actorId: u.id, due: s.time + Math.max(0, slot.due - s.time) * interval / slot.interval, interval }];
  });
  for (const p of s.preparing) {
    const u = roster.find(u => u.id === p.actorId);
    if (u && u.hp > 0) slots.push({ actorId: u.id, due: p.due, interval: blendInterval(u) });
  }
  return { slots, orders: structuredClone(s.orders), tieCursor: s.tieCursor };
}
const observedOptions = (s: BlendRun): Partial<ActOptions> => {
  const observer = observations.get(s);
  if (!observer) return {};
  return {
    choose: probabilities => {
      const roll = ((Math.imul(s.rng, 1664525) + 1013904223) >>> 0) / 4294967296;
      observer.pending = { roll: roll * 100, chance: probabilities[0] * 100 };
      let remaining = roll;
      for (let i = 0; i < probabilities.length; i++) if ((remaining -= probabilities[i]) < 0) return i;
      return probabilities.length - 1;
    },
    onEffect: e => {
      const pending = observer.pending;
      observer.pending = undefined;
      if (e.effect.type === 'status' && e.effect.status && pending && pending.chance === ({ consistent: 100, likely: 75, occasional: 40 }[e.effect.likelihood]))
        observer.rolls.push({ actorId: e.actorId, targetId: e.targetId, status: e.effect.status, ...pending, applied: e.applied });
    },
  };
};
const options = (s: BlendRun, projection?: ProjectionControl): ActOptions => ({
  ...observedOptions(s),
  ...(projection ? { choose: projection.choose, ...(projection.effects ? { onEffect: (e: EffectObservation) => projection.effects!.push(e) } : {}) } : {}),
  expiryAtClose: true, liveSourceSustain: true, passiveSignatures: true, canceledRelease: true,
  recoveryAtOpen: true, elapsedTime: s.time,
  openWindows: [...s.preparing.map(p => p.window), ...(s.active ? [s.active.window] : [])],
});
function append(s: BlendRun, frames: BlendFrame[], next: Frame[]) {
  for (const frame of next) {
    const observer = observations.get(s), event = frame.event;
    const at = event?.status && ['status', 'bind', 'resisted', 'missed'].includes(event.kind)
      ? observer?.rolls.findIndex(r => r.actorId === event.actorId && r.targetId === event.targetId && r.status === event.status) ?? -1 : -1;
    const roll = at >= 0 ? observer!.rolls.splice(at, 1)[0] : undefined;
    frames.push({ ...frame, time: s.time, ...(roll ? { roll } : {}), ...(observer ? { rail: observedRail(s, frame) } : {}) });
    if (frame.event) {
      s.trace.push({ ...frame.event, time: s.time, room: s.room });
      if (frame.event.kind === "charge") s.stats.charges.started++;
      if (frame.event.kind === "broken" || frame.event.kind === "displace") s.stats.charges.broken++;
      if (frame.event.kind === "redirect") s.stats.redirects++;
    }
  }
}
function synchronize(s: BlendRun, frames: BlendFrame[]) {
  cleanupSustained(s, (text, event) => {
    s.log.push(text);
    append(s, frames, [{ text, event, team: structuredClone(s.team), enemies: structuredClone(s.enemies) }]);
  });
  for (const u of units(s)) if (u.hp <= 0) {
    u.charge = null; u.chargeMove = -1; delete u.canceledRelease;
    delete s.orders[u.id];
  }
  s.slots = s.slots.filter(slot => actor(s, slot.actorId).hp > 0);
  s.preparing = s.preparing.filter(p => actor(s, p.actorId).hp > 0);
  for (const slot of s.slots) {
    const interval = blendInterval(actor(s, slot.actorId));
    if (interval !== slot.interval) {
      slot.due = s.time + Math.max(0, slot.due - s.time) * interval / slot.interval;
      slot.interval = interval;
    }
  }
}
function ending(s: BlendRun, frames: BlendFrame[]): boolean {
  if (!s.team.some(u => u.hp > 0)) s.phase = "lost";
  else if (!s.enemies.some(u => u.hp > 0)) {
    s.xp += s.room === 3 ? FINAL_ENCOUNTER_XP : ENCOUNTER_XP;
    s.phase = s.room === 3 ? "won" : "camp";
  } else return false;
  s.active = null; s.preparing = []; s.slots = []; s.orders = {};
  const text = s.phase === "lost" ? "The squad has fallen. Previously earned practice XP is retained."
    : `Encounter cleared. +${s.room === 3 ? FINAL_ENCOUNTER_XP : ENCOUNTER_XP} practice XP per squad member.`;
  s.log.push(text);
  append(s, frames, [{ text, event: { kind: "result" }, team: structuredClone(s.team), enemies: structuredClone(s.enemies) }]);
  return true;
}
function windows(s: BlendRun, frames: BlendFrame[]) {
  while (s.phase === "planning" && s.time >= s.windowEnd) {
    const progress = units(s).some(u => u.hp < s.windowHP[u.id]);
    s.stalled = progress ? 0 : s.stalled + 1;
    if (!progress) s.stats.stalledWindows++;
    s.windowHP = hp(s); s.windowEnd += BLEND_CLOCK.stallWindow;
    if (s.stalled >= BLEND_CLOCK.stallCount) {
      s.phase = "retreated"; s.ended = "outlasted";
      const text = "The facility's defenses outlasted the squad: six windows without progress. Earned practice XP is retained.";
      s.log.push(text);
      append(s, frames, [{ text, event: { kind: "outlasted" }, team: structuredClone(s.team), enemies: structuredClone(s.enemies) }]);
      s.active = null; s.slots = []; s.preparing = []; s.orders = {};
    }
  }
}
function tie<T extends { actorId: string; due: number }>(s: BlendRun, entries: T[]): T | undefined {
  return [...entries].sort((a, b) => a.due - b.due ||
    ((s.tieOrder.indexOf(a.actorId) - s.tieCursor + s.tieOrder.length) % s.tieOrder.length) -
    ((s.tieOrder.indexOf(b.actorId) - s.tieCursor + s.tieOrder.length) % s.tieOrder.length))[0];
}
export type DeclaredAct = { actorId: string; before: BlendRun; after: BlendRun; frames: BlendFrame[]; effects: EffectObservation[] };
function finish(s: BlendRun, p: Preparation, frames: BlendFrame[], projection?: ProjectionControl) {
  const before = projection?.acts ? structuredClone(s) : undefined, start = frames.length, effectStart = projection?.effects?.length ?? 0;
  finishCore(s, p, frames, projection);
  if (observations.has(s) && frames.length > start) frames[frames.length - 1].rail = observedRail(s);
  if (before) projection!.acts!.push({ actorId: p.actorId, before, after: structuredClone(s), frames: frames.slice(start), effects: projection?.effects?.slice(effectStart) ?? [] });
}
function finishCore(s: BlendRun, p: Preparation, frames: BlendFrame[], projection?: ProjectionControl) {
  const u = actor(s, p.actorId), charged = u.charge !== null;
  const next = finishActWindow(s, p.window, p.order, options(s, projection));
  const traceStart = s.trace.length, frameStart = frames.length;
  append(s, frames, next);
  for (let i = traceStart; i < s.trace.length; i++) if (s.trace[i].kind === "redirect" && s.trace[i].actorId === u.id)
    s.trace[i].originalTargetId = p.order?.target;
  for (let i = frameStart; i < frames.length; i++) if (frames[i].event?.kind === "redirect" && frames[i].event?.actorId === u.id)
    frames[i].originalTargetId = p.order?.target;
  const denied = next.some(f => f.event?.actorId === u.id && ["blocked", "lost", "lapsed"].includes(f.event.kind));
  const started = next.some(f => f.event?.actorId === u.id && f.event.kind === "charge");
  if (charged && u.charge === null && u.hp > 0 && denied && !next.some(f => ["broken", "displace"].includes(f.event?.kind ?? "")))
    s.stats.charges.broken++;
  if (p.order && !denied && !started) {
    s.stats.executions[u.id] = (s.stats.executions[u.id] ?? 0) + 1;
    s.trace.push({ kind: "execution", actorId: u.id, time: s.time, room: s.room, opportunity: p.opportunity });
    if (charged) {
      s.stats.charges.released++;
      s.trace.push({ kind: "release", actorId: u.id, time: s.time, room: s.room });
    }
  }
  s.preparing = s.preparing.filter(other => other !== p);
  synchronize(s, frames);
  const close: BlendTrace = { kind: "close", actorId: u.id, time: s.time, room: s.room, opportunity: p.opportunity, order: p.order };
  s.trace.push(close);
  if (projection && (p.opportunity === projection.opportunity || (projection.actorId && actor(s, projection.actorId).hp <= 0))) projection.closed = true;
  if (projection?.remaining) {
    projection.remaining.delete(u.id);
    if (!projection.remaining.size) projection.closed = true;
  }
  if (ending(s, frames)) return;
  if (u.hp > 0) {
    const interval = blendInterval(u);
    s.slots.push({ actorId: u.id, due: s.time + interval, interval });
    close.nextDue = s.time + interval;
    if (u.enemy) {
      if (projection?.remaining) delete s.orders[u.id];
      else plan(s, u, projection);
    }
  }
}
function validateIntent(s: BlendRun, u: Unit, order: Order) {
  if (!order || !Number.isInteger(order.move) || order.move < -2 || order.move >= u.moves.length ||
      typeof order.target !== "string" || (order.move !== -2 && !units(s).some(t => t.id === order.target)))
    throw new Error(`Invalid blend intent for ${u.id}: structural move or target.`);
  if (order.move === -2) return;
  const m = moveAt(u, order.move), target = actor(s, order.target);
  if (order.move === -1 || !usable(m) || target.id === u.id ||
      (target.enemy === u.enemy ? !aimsAtSquadmate(m) : !aimsAtFoe(m)))
    throw new Error(`Invalid blend intent for ${u.id}: incompatible target lane.`);
}
/** Available choices in the already opened public decision state. Pure and RNG-free. */
export function blendMoves(s: BlendRun): number[] {
  if (!s.active) return [];
  const u = actor(s, s.active.actorId), view = { ...u, recovery: s.active.window.opened.recovering ? 1 : 0 };
  return legalMoves(view, s);
}
function pump(s: BlendRun, frames: BlendFrame[], projection?: ProjectionControl) {
  while (s.phase === "planning" && !s.active && !projection?.closed && !projection?.boundary) {
    synchronize(s, frames);
    if (projection?.remaining) {
      for (const id of projection.remaining) if (actor(s, id).hp <= 0) projection.remaining.delete(id);
      if (!projection.remaining.size) break;
    }
    if (ending(s, frames)) break;
    const execute = tie(s, s.preparing), ready = tie(s, s.slots);
    const nextTime = Math.min(execute?.due ?? Infinity, ready?.due ?? Infinity, s.windowEnd);
    s.time = Math.max(s.time, nextTime);
    if (execute && execute.due <= s.time) { finish(s, execute, frames, projection); continue; }
    if (ready && ready.due <= s.time) {
      if (projection && actor(s, ready.actorId).enemy && !s.orders[ready.actorId]) {
        projection.boundary = `Undeclared next choice for ${ready.actorId}.`;
        break;
      }
      s.slots = s.slots.filter(slot => slot !== ready);
      const u = actor(s, ready.actorId);
      const opened = openActWindow(s, u.id, { ...options(s), openWindows: undefined });
      append(s, frames, opened.frames);
      const opportunity: BlendOpportunity = { actorId: u.id, opportunity: s.nextOpportunity++, window: opened.window };
      s.tieCursor = (s.tieOrder.indexOf(u.id) + 1) % s.tieOrder.length;
      s.stats.opportunities[u.id] = (s.stats.opportunities[u.id] ?? 0) + 1;
      const encounter = s.stats.encounters.at(-1)!;
      encounter.opportunities[u.id] = (encounter.opportunities[u.id] ?? 0) + 1;
      s.trace.push({ kind: "opportunity", actorId: u.id, opportunity: opportunity.opportunity, time: s.time, room: s.room });
      synchronize(s, frames);
      if (ending(s, frames)) break;
      const lost = u.hp <= 0 || opened.window.opened.canceled || opened.window.opened.stunned || opened.window.opened.entranced;
      if (lost) finish(s, { ...opportunity, due: s.time, order: null }, frames, projection);
      else if (u.enemy) {
        const order = s.orders[u.id];
        validateIntent(s, u, order);
        s.preparing.push({ ...opportunity, due: s.time + (order.move < -1 || moveAt(u, order.move).preparation === "immediate" ? 0 : BLEND_CLOCK.brief), order: order.move === -2 ? null : structuredClone(order) });
      } else if (projection?.remaining) {
        s.trace.push({ kind: "pass", actorId: u.id, time: s.time, room: s.room });
        finish(s, { ...opportunity, due: s.time, order: null }, frames, projection);
      } else s.active = opportunity;
      if (s.active) windows(s, frames);
      continue;
    }
    windows(s, frames);
  }
}
export function advanceBlend(previous: BlendRun): BlendResult {
  const state = structuredClone(previous), frames: BlendFrame[] = [];
  pump(state, frames);
  return { state, frames };
}
/**
 * Execute a decision through its close or the first unknown intervening decision.
 * Uses the real scheduler and transition, including preparation, opening and replies.
 * Planning before this close uses the same categorical source. No live inputs are changed.
 */
export function resolveBlendDecision(previous: BlendRun, order: Order | null, choose?: ActOptions["choose"]): BlendResult & { complete: boolean; boundary?: string; effects: EffectObservation[] } {
  const s = structuredClone(previous), frames: BlendFrame[] = [];
  if (s.phase !== "planning" || !s.active) throw new Error("Projection requires an open companion decision.");
  const u = actor(s, s.active.actorId);
  if (order && (!blendMoves(s).includes(order.move) || !legalTargets(s, u, order.move).some(t => t.id === order.target)))
    throw new Error(`Choose a legal blend move and target for ${u.id}.`);
  const effects: EffectObservation[] = [];
  const projection: ProjectionControl = { choose, effects, opportunity: s.active.opportunity, actorId: u.id, closed: false };
  const p: Preparation = { ...s.active, order, due: s.time + (!order || moveAt(u, order.move).preparation === "immediate" ? 0 : BLEND_CLOCK.brief) };
  s.active = null; s.preparing.push(p);
  if (!order) s.trace.push({ kind: "pass", actorId: u.id, time: s.time, room: s.room });
  pump(s, frames, projection);
  // Do not leave a callback in a public snapshot or an open preparation context.
  const current = s.active as BlendOpportunity | null;
  for (const w of [...s.preparing.map(p => p.window), ...(current ? [current.window] : [])]) {
    const { choose: _choose, onEffect: _onEffect, ...stored } = w.context.options;
    w.context.options = stored;
  }
  return { state: s, frames, effects, complete: projection.closed || s.phase !== "planning",
    ...(!projection.closed && s.phase === "planning" ? { boundary: projection.boundary ?? `Unknown intervening companion decision for ${current?.actorId}.` } : {}) };
}

/** Hypothetical next own opening under frozen conditions; intervening choices remain assumptions. */
export function openBlendRelease(previous: BlendRun, actorId: string) {
  const state = structuredClone(previous), u = actor(state, actorId);
  const slot = state.slots.find(slot => slot.actorId === actorId);
  if (!slot || u.hp <= 0 || u.charge === null) throw new Error("No standing scheduled charge to project.");
  state.time = slot.due;
  state.slots = state.slots.filter(other => other !== slot);
  const opened = openActWindow(state, actorId, { ...options(state), openWindows: undefined });
  return { state, window: opened.window, opening: opened.frames.map(f => ({ ...f, time: state.time })), due: state.time };
}
/** Same close, replies, synchronization, ending and next-slot transition as a real release. */
export function resolveBlendRelease(previous: BlendRun, actorId: string, order: Order, choose?: ActOptions["choose"]) {
  const opened = openBlendRelease(previous, actorId), s = opened.state;
  const frames: BlendFrame[] = [], effects: EffectObservation[] = [];
  const p: Preparation = { actorId, window: opened.window, opportunity: s.nextOpportunity++, order, due: opened.due + BLEND_CLOCK.brief };
  s.preparing.push(p); s.time = p.due;
  finish(s, p, frames, { choose, effects, opportunity: p.opportunity, closed: false });
  return { state: s, frames, effects, opening: opened.opening, due: opened.due, releaseAt: p.due };
}

/** Conditional forecast: existing orders execute, intervening companions pass, new enemy choices stay unknown. */
export function resolveBlendIntents(previous: BlendRun, choose: NonNullable<ActOptions["choose"]>): BlendResult & { acts: DeclaredAct[]; effects: EffectObservation[]; boundary?: string } {
  const s = structuredClone(previous), frames: BlendFrame[] = [];
  const remaining = new Set([...s.enemies.filter(u => u.hp > 0 && s.orders[u.id]).map(u => u.id), ...s.preparing.map(p => p.actorId)]);
  const current = s.active;
  s.active = null;
  const acts: DeclaredAct[] = [], effects: EffectObservation[] = [];
  const projection: ProjectionControl = { choose, opportunity: -1, closed: false, remaining, acts, effects };
  if (remaining.size && s.phase === "planning") {
    if (current) {
      s.trace.push({ kind: "pass", actorId: current.actorId, time: s.time, room: s.room });
      finish(s, { ...current, due: s.time, order: null }, frames, projection);
    }
    pump(s, frames, projection);
  }
  return { state: s, frames, acts, effects, ...(projection.boundary ? { boundary: projection.boundary } : {}) };
}

function commandResult(state: BlendRun, frames: BlendFrame[]): BlendResult {
  for (const window of [...state.preparing.map(p => p.window), ...(state.active ? [state.active.window] : [])]) {
    const { choose: _choose, onEffect: _onEffect, ...stored } = window.context.options;
    window.context.options = stored;
  }
  observations.delete(state);
  return { state, frames };
}
export function blendCommand(previous: BlendRun, action: BlendCommand, observeRolls = false): BlendResult {
  const s = structuredClone(previous), frames: BlendFrame[] = [];
  if (observeRolls) observations.set(s, { rolls: [] });
  if (action.kind === "act") {
    if (s.phase !== "planning" || !s.active || action.opportunity !== s.active.opportunity)
      throw new Error("Stale or unavailable blend opportunity.");
    const u = actor(s, s.active.actorId), order = action.order;
    if (order && (!blendMoves(s).includes(order.move) || !legalTargets(s, u, order.move).some(t => t.id === order.target)))
      throw new Error(`Choose a legal blend move and target for ${u.id}.`);
    const p: Preparation = { ...s.active, order, due: s.time + (!order || moveAt(u, order.move).preparation === "immediate" ? 0 : BLEND_CLOCK.brief) };
    s.active = null; s.preparing.push(p);
    if (!order) s.trace.push({ kind: "pass", actorId: u.id, time: s.time, room: s.room });
    pump(s, frames);
    return commandResult(s, frames);
  }
  if (s.phase !== "camp") throw new Error("Blend camp action outside camp.");
  const battle = action.kind === "continue" ? advanceBlendBattle(s) : command(s, action as { kind: "revive"; id: string } | { kind: "retreat" });
  if (action.kind !== "continue") return commandResult(Object.assign(s, battle), frames);
  const next = seatBlendEncounter(battle);
  next.stats = s.stats;
  next.stats.encounters.push({ room: next.room, opportunities: {} });
  next.trace = s.trace;
  next.nextOpportunity = s.nextOpportunity;
  if (observeRolls) observations.set(next, { rolls: [] });
  pump(next, frames);
  return commandResult(next, frames);
}

/** A diagnostic greedy policy, not a preview or a balance target. */
export const greedyBlendPolicy: BlendPolicy = s => {
  const u = actor(s, s.active!.actorId);
  let best: Order | null = null, score = -Infinity;
  for (const index of blendMoves(s as BlendRun)) for (const target of legalTargets(s, u, index)) {
    const m = moveAt(u, index);
    let value = target.enemy !== u.enemy ? Math.min(target.hp, damagePreview(u, m, target)) : 0;
    if (m.preparation === "prolonged" && u.charge === null) value /= 2;
    if (index === -1) value -= 2;
    if (value > score) { score = value; best = { move: index, target: target.id }; }
  }
  return best;
};
/** Plays all encounters and camp transitions without a UI or an event-count cap. */
export function playBlendRun(seed: number, policy: BlendPolicy = greedyBlendPolicy): BlendRun {
  let s = createBlendRun(seed);
  while (s.phase === "planning" || s.phase === "camp") {
    if (s.phase === "camp") {
      const fallen = s.team.find(u => u.hp <= 0);
      if (fallen && s.revival) s = blendCommand(s, { kind: "revive", id: fallen.id }).state;
      s = blendCommand(s, { kind: "continue" }).state;
    } else s = blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order: policy(s) }).state;
  }
  return s;
}
