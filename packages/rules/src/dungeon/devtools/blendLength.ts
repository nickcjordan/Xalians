/** In-memory pacing fixtures. No shipped rules, cards, or interface are modified. */
import { readFileSync, writeFileSync } from "node:fs";
import { advanceBlend, BLEND_SQUAD, blendCommand, greedyBlendPolicy,
  seatBlendEncounter, type BlendRun } from "../blend.ts";
import { command, createRun, damagePreview, readCompanion, unitIds,
  type Run, type Order } from "../index.ts";
import { DISPLACE_HARM_FACTOR, RECOVERY_STATION_HP } from "../levers.ts";
import { projectBlendAct, projectBlendPass } from "../blend-preview.ts";
import { generateXalian, getSpeciesTemplates } from "../../generator/canonicalCreatureRelease.ts";
import { choices, positionValue, previewRanking, randomSource, type Ranked } from "./blendSimulator.ts";

export type LengthFixture = {
  name: string;
  rooms?: number[];
  hp?: number;
  enemyHP?: number;
  enemyDamage?: number;
  remove?: string[];
  slow?: number;
  signatures?: boolean;
  repeatSignatures?: string[];
  reliableBind?: boolean;
  impactOnly?: boolean;
};
export type LengthPolicy = "random" | "greedy" | "lookahead";
/** The two measured options. Each has an explicit target miss in the external report. */
export const LENGTH_PACKAGES: Record<string, LengthFixture> = {
  "swarm-and-bind": { name: "swarm-and-bind", hp: 0.5, repeatSignatures: ["vespersyn"], enemyDamage: 1.35, reliableBind: true },
  "cannon-compact": { name: "cannon-compact", hp: 0.49, enemyHP: 0.96, repeatSignatures: ["hippochamp"], enemyDamage: 1.25, reliableBind: true },
};
const units = (s: Pick<Run, "team" | "enemies">) => [...s.team, ...s.enemies];
const compact = (s: BlendRun) => { s.log = []; s.trace = []; return s; };

/** Called before seating or planning. Squad scaling happens only at genesis. */
export function applyLengthFixture(s: Run, f: LengthFixture, includeTeam: boolean): Run {
  s.enemies = s.enemies.filter(u => !f.remove?.includes(u.id));
  for (const u of includeTeam ? units(s) : s.enemies) {
    const scale = (f.hp ?? 1) * (u.enemy ? f.enemyHP ?? 1 : 1);
    u.hp *= scale; u.max *= scale;
    for (const m of [...u.moves, ...u.passives]) {
      if (!u.enemy && (f.signatures === false || f.repeatSignatures?.includes(u.species))) m.signature = false;
      for (const e of m.effects) {
        if (f.reliableBind && !u.enemy && u.species === "voltish" && m === u.moves[1] && e.support === "bind")
          e.likelihood = "likely";
        if (u.enemy && (e.support === "harm" || e.support === "displace"))
          e.intensity *= f.enemyDamage ?? 1;
        if (e.status === "slowed" && f.slow !== undefined) {
          e.opportunities = f.slow;
          if (f.slow === 0) { e.support = "unsupported"; e.reason = "Length fixture without Slow."; }
        }
        if (f.impactOnly && !u.enemy && e.support === "displace") {
          (e as typeof e & { originalDisplaceIntensity: number }).originalDisplaceIntensity = e.intensity;
          e.intensity *= DISPLACE_HARM_FACTOR; e.support = "harm"; e.type = "harm";
        }
      }
    }
  }
  return s;
}

export function validateFixture(f: LengthFixture) {
  const rooms = f.rooms ?? [0, 1, 2, 3];
  if (!f.name || rooms.at(-1) !== 3 || rooms.some((r, i) => !Number.isInteger(r) || r < 0 || r > 3 || (i > 0 && r <= rooms[i - 1])) ||
      [f.hp ?? 1, f.enemyHP ?? 1, f.enemyDamage ?? 1].some(n => !Number.isFinite(n) || n <= 0) ||
      (f.slow !== undefined && (!Number.isInteger(f.slow) || f.slow < 0)))
    throw new Error("Invalid length fixture; keep the boss last and positive health/damage factors.");
}

export function createLengthRun(seed: number, f: LengthFixture): BlendRun {
  validateFixture(f);
  const battle = createRun(seed), templates = getSpeciesTemplates();
  const ids = unitIds(BLEND_SQUAD.map(([species]) => species));
  battle.team = BLEND_SQUAD.map(([species, ordinal], i) => readCompanion(
    generateXalian(species, `blend-pass1-${species}-${ordinal}`, { serial: 1,
      origin: templates.find(t => t.key === species)!.homePlanet, profile: "full",
      generatedAt: "2026-12-01T00:00:00.000Z" }), ids[i], undefined, { blendTempo: true }));
  battle.phase = "camp"; battle.room = (f.rooms?.[0] ?? 0) - 1; battle.rng = seed >>> 0;
  return advanceBlend(seatBlendEncounter(applyLengthFixture(command(battle, { kind: "advance" }), f, true))).state;
}

/** Route and fixture are identical in live runs and every reference-policy rollout. */
export function lengthCamp(previous: BlendRun, f: LengthFixture): BlendRun {
  let s = previous;
  const fallen = s.team.find(u => u.hp <= 0);
  if (fallen && s.revival) s = blendCommand(s, { kind: "revive", id: fallen.id }).state;
  const rooms = f.rooms ?? [0, 1, 2, 3], nextRoom = rooms[rooms.indexOf(s.room) + 1];
  if (nextRoom === undefined) throw new Error("No next fixture encounter.");
  const routed = structuredClone(s); routed.room = nextRoom - 1;
  const battle = command(routed, { kind: "advance" });
  // Keep recovery proportional to the common HP scale. Revival already uses max HP.
  if (nextRoom === 3)
    for (const u of battle.team) {
      const before = s.team.find(t => t.id === u.id)!;
      if (before.hp > 0) u.hp = Math.min(u.max, before.hp + RECOVERY_STATION_HP * (f.hp ?? 1));
    }
  const next = seatBlendEncounter(applyLengthFixture(battle, f, false));
  next.stats = structuredClone(s.stats);
  next.stats.encounters.push({ room: next.room, opportunities: {} });
  next.nextOpportunity = s.nextOpportunity;
  return advanceBlend(next).state;
}
const step = (s: BlendRun, order: Order | null) => compact(blendCommand(s, {
  kind: "act", opportunity: s.active!.opportunity, order }).state);
export function lengthPositionValue(s: BlendRun, f: LengthFixture): number {
  if (["won", "lost", "retreated"].includes(s.phase)) return positionValue(s);
  const index = (f.rooms ?? [0, 1, 2, 3]).indexOf(s.room);
  if (index < 0) throw new Error("Evaluator encountered a room outside the fixture route.");
  return positionValue(s) + (index - s.room) * 300;
}
/** Same public evaluator as the baseline, with progress counted by rooms actually played. */
function lengthPreviewRanking(s: BlendRun, f: LengthFixture): Ranked[] {
  if (!f.rooms || f.rooms.join(",") === "0,1,2,3") return previewRanking(s);
  return choices(s).map(order => {
    const p = order ? projectBlendAct(s, order) : projectBlendPass(s);
    return { order, incomplete: p.branches.reduce((n, b) => n + (b.complete ? 0 : b.probability), 0),
      value: p.branches.reduce((sum, b) => {
        let value = lengthPositionValue(b.state, f);
        if (b.release?.aims.length) value += 0.5 * Math.max(...b.release.aims.map(aim =>
          aim.branches.reduce((n, r) => n + r.probability * (lengthPositionValue(r.state, f) - lengthPositionValue(b.state, f)), 0)));
        return sum + b.probability * value;
      }, 0) };
  }).sort((a, b) => b.value - a.value);
}
export function lengthRanking(s: BlendRun, f: LengthFixture): Ranked[] {
  const ranked = lengthPreviewRanking(s, f);
  return ranked.filter((x, i) => ranked.findIndex(y => y.order?.move === x.order?.move) === i).slice(0, 3)
    .map(candidate => {
      let value = 0;
      for (let sample = 0; sample < 2; sample++) {
        let future = structuredClone(s);
        future.rng = (s.seed ^ Math.imul(s.nextOpportunity, 2654435761) ^ Math.imul(sample + 1, 2246822519)) >>> 0;
        future = step(future, candidate.order);
        for (let depth = 0; depth < 3 && (future.phase === "planning" || future.phase === "camp"); depth++)
          future = future.phase === "camp" ? compact(lengthCamp(future, f)) : step(future, greedyBlendPolicy(future));
        value += lengthPositionValue(future, f) / 2;
      }
      return { ...candidate, value };
    }).sort((a, b) => b.value - a.value);
}

export function measureLength(seed: number, policy: LengthPolicy, fixture: LengthFixture) {
  let s = createLengthRun(seed, fixture), decisions = 0, pullBreaks = 0, mismatches = 0;
  const moves = Object.fromEntries(s.team.flatMap(u => u.moves.map((m, i) =>
    [`${u.id}:${i}`, { name: `${u.species}: ${m.name}`, chosen: 0, legal: 0 }])));
  const draw = randomSource(seed ^ 0xa5a5f00d), rooms: number[] = [s.room];
  const observe = (state: BlendRun) => {
    pullBreaks += state.trace.filter(e => e.kind === "displace" && state.enemies.some(u => u.id === e.targetId)).length;
    return compact(state);
  };
  observe(s);
  while (s.phase === "planning" || s.phase === "camp") {
    if (s.phase === "camp") { s = observe(lengthCamp(s, fixture)); rooms.push(s.room); continue; }
    if (++decisions > 3000) throw new Error("Length fixture exceeded safety limit; partial runs are rejected.");
    const orders = choices(s), actor = s.active!.actorId;
    for (const index of new Set(orders.flatMap(o => o ? [o.move] : [])))
      if (moves[`${actor}:${index}`]) moves[`${actor}:${index}`].legal++;
    if (fixture.impactOnly)
      for (const u of units(s)) for (const m of u.moves) {
        const original = structuredClone(m);
        for (const e of original.effects) {
          const intensity = (e as typeof e & { originalDisplaceIntensity?: number }).originalDisplaceIntensity;
          if (intensity !== undefined) { e.intensity = intensity; e.support = "displace"; e.type = "displace"; }
        }
        for (const t of units(s).filter(t => t.hp > 0 && t.enemy !== u.enemy))
          if (damagePreview(u, m, t) !== damagePreview(u, original, t)) mismatches++;
      }
    const order = policy === "random" ? orders[Math.floor(draw() * orders.length)] :
      policy === "greedy" ? greedyBlendPolicy(s) : lengthRanking(s, fixture)[0].order;
    if (order && moves[`${actor}:${order.move}`]) moves[`${actor}:${order.move}`].chosen++;
    s = observe(blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order }).state);
  }
  return { seed, policy, fixture: fixture.name, end: s.phase, decisions, minutes: decisions / 6,
    rooms, hp: s.team.reduce((n, u) => n + u.hp, 0), moves, pullBreaks, mismatches };
}

// Processes, rather than worker threads, avoid importing the balance simulator's worker listener.
if (process.argv.includes("--length-cli")) {
  const arg = (name: string, fallback: string) => process.argv.find(a => a.startsWith(`--${name}=`))?.slice(name.length + 3) ?? fallback;
  const preset = arg("package", "");
  if (preset && !LENGTH_PACKAGES[preset]) throw new Error("Unknown length package.");
  const fixture = preset ? structuredClone(LENGTH_PACKAGES[preset]) : JSON.parse(readFileSync(arg("fixture", ""), "utf8")) as LengthFixture;
  if (process.argv.includes("--impact-only")) { fixture.name += "-impact"; fixture.impactOnly = true; }
  const policy = arg("policy", "lookahead") as LengthPolicy, count = Number(arg("runs", "100")), seed = Number(arg("seed", "1"));
  if (!["greedy", "lookahead", "random"].includes(policy) || !Number.isInteger(count) || count < 1 || !Number.isInteger(seed)) throw new Error("Invalid measurement arguments.");
  const runs = Array.from({ length: count }, (_, i) => measureLength(seed + i, policy, fixture));
  writeFileSync(arg("out", ""), JSON.stringify({ fixture, policy, runs }, null, 2) + "\n");
}
