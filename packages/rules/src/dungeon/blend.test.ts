import { describe, expect, it } from "vitest";
import {
  advanceBlend, blendCommand, blendInterval, blendSpeed, createBlendRun,
  greedyBlendPolicy, playBlendRun, seatBlendEncounter, blendMoves,
} from "./blend.ts";
import { damagePreview, type Passive, type Run, type Unit } from "./index.ts";
import { condition, harm, move, status, table } from "./fixtures/act-cases.ts";

const all = (s: Run) => [...s.team, ...s.enemies];
const get = (s: Run, id: string) => all(s).find(u => u.id === id)!;
function arena(speed = 80, enemySpeed = 40) {
  const { state, actor, foe } = table();
  actor.speed = speed; foe.speed = enemySpeed;
  for (const u of all(state)) {
    u.hp = u.max = 10000;
    u.moves = [move([harm({ intensity: 10 })], { preparation: "immediate" })];
  }
  return { state, actor, foe };
}
const choose = (s: ReturnType<typeof createBlendRun>, index = 0) => blendCommand(s, {
  kind: "act", opportunity: s.active!.opportunity,
  order: { move: index, target: s.enemies.find(u => u.hp > 0)!.id },
}).state;
const reply = (over: Partial<Passive> = {}): Passive => ({
  key: "reply", name: "Reply", signature: false, kind: "triggered", trigger: "harmed",
  effects: [harm()], cooldown: 1, conditions: [], support: "supported", ...over,
});

describe("charge-time blend contract", () => {
  it("D01-fast-repeats", () => {
    const { state, actor, foe } = arena();
    let s = advanceBlend(seatBlendEncounter(state)).state;
    while (s.time < 40) s = choose(s);
    const completed = (id: string) => s.trace.filter(e => e.actorId === id && e.kind === "close" && e.time <= 40).length;
    expect(completed(actor.id)).toBeGreaterThan(completed(foe.id));
  });
  it("D04-pinned-squad", () => {
    const s = createBlendRun(1);
    expect(s.team.map(u => [u.species, u.max, u.speed]).sort()).toEqual([
      ["bioflim", 71, 13], ["hippochamp", 63, 47], ["vespersyn", 35, 61], ["voltish", 65, 55],
    ]);
  });
  it("T01-clock", () => {
    expect(blendInterval({ speed: 80, conditions: [] } as unknown as Unit)).toBeCloseTo(5.555555556);
    expect(blendInterval({ speed: 40, conditions: [] } as unknown as Unit)).toBeCloseTo(7.142857143);
    const s = createBlendRun(1), before = structuredClone(s);
    expect(advanceBlend(s).state).toEqual(before);
  });
  it("T02-tempo", () => {
    const { actor } = arena(60);
    expect(blendSpeed(actor)).toBe(60);
    actor.conditions.push(condition("slowed", "tempo"));
    expect(blendSpeed(actor)).toBe(30);
    actor.conditions.push(condition("hasted", "tempo"));
    expect(blendSpeed(actor)).toBe(45);
    actor.conditions.shift();
    expect(blendSpeed(actor)).toBe(90);
    actor.conditions.push(condition("hasted", "tempo"));
    expect(blendSpeed(actor)).toBe(90);
  });
  it("T03-progress", () => {
    const { state, actor, foe } = arena(60, 221);
    foe.moves = [move([status("slowed", "tempo", { opportunities: 2 })], { preparation: "immediate" })];
    const s = advanceBlend(seatBlendEncounter(state)).state;
    const t = 1000 / 321;
    expect(s.time).toBeCloseTo(t + (6.25 - t) * (1000 / 130) / 6.25);
    expect(s.active!.actorId).toBe(actor.id);
  });
  it("T04-sedation", () => {
    const { state, actor } = arena();
    actor.conditions = [condition("sedated", "tempo", { remaining: 3 })];
    expect(blendInterval(actor)).toBeCloseTo(1000 / 180 * 1.5);
    const s = advanceBlend(seatBlendEncounter(state)).state;
    expect(s.active!.actorId).toBe(actor.id);
    expect(s.time).toBeLessThan(10);
  });
  it.each(["restrained", "stunned", "entranced"])("T05-preparation: new %s denies exactly once", name => {
    const { state, actor, foe } = arena(100, 99);
    actor.moves = [move([harm()], { approach: "closing" })];
    foe.moves = [move([status(name, name === "restrained" ? "binding" : name === "stunned" ? "shock" : "attention")], { preparation: "immediate", recovery: "prolonged" })];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    s = choose(s);
    expect(s.stats.executions[actor.id] ?? 0).toBe(0);
    expect(get(s, actor.id).conditions.some(c => c.status === name)).toBe(false);
    s = choose(s);
    expect(s.stats.executions[actor.id]).toBe(1);
  });
  it("T06-ties", () => {
    const { state, actor, foe } = arena(100, 100);
    const s = advanceBlend(seatBlendEncounter(state)).state;
    expect(s.tieOrder).toEqual([actor.id, foe.id].sort());
    const next = choose(s);
    expect(next.trace.filter(e => e.kind === "opportunity" && e.time === 5).map(e => e.actorId)).toEqual(s.tieOrder);
  });
  it("T07-charge", () => {
    const { state, actor } = arena();
    actor.moves = [move([harm()], { preparation: "prolonged", signature: true })];
    let s = choose(advanceBlend(seatBlendEncounter(state)).state);
    expect(get(s, actor.id).charge).not.toBeNull();
    expect(get(s, actor.id).signatureSpent).toBe(false);
    s = choose(s);
    expect(get(s, actor.id).charge).toBeNull();
    expect(get(s, actor.id).signatureSpent).toBe(true);
    expect(s.stats.charges).toEqual({ started: 1, released: 1, broken: 0 });
  });
  it("T08-canceled-release", () => {
    const { state, actor, foe } = arena(100, 60);
    actor.conditions = []; // The source fixture can select an innately anchored companion.
    actor.moves = [move([harm()], { preparation: "prolonged" })];
    foe.moves = [move([{ key: "pull", type: "displace", support: "displace", recipient: "target", likelihood: "consistent", intensity: 1 }], { preparation: "immediate" })];
    const s = choose(advanceBlend(seatBlendEncounter(state)).state);
    expect(s.stats.charges).toEqual({ started: 1, released: 0, broken: 1 });
    expect(s.trace.some(e => e.kind === "blocked" && e.actorId === actor.id)).toBe(true);
    expect(s.active!.actorId).toBe(actor.id);
    expect(get(s, actor.id).charge).toBeNull();
  });
  it("T09-opener", () => {
    const { state, actor } = arena();
    actor.ward = true;
    actor.moves[0].recovery = "brief";
    let s = advanceBlend(seatBlendEncounter(state)).state;
    expect(get(s, actor.id).ward).toBe(false);
    s = choose(s);
    expect(blendMoves(s)).not.toContain(0);
    s = blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order: null }).state;
    expect(blendMoves(s)).toContain(0);
  });
  it("T10-ending", () => {
    const { state, actor, foe } = arena();
    foe.hp = 1; actor.hp = 1;
    foe.passives = [reply({ trigger: "ally-harmed" })];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    s = choose(s);
    expect(s.phase).toBe("camp");
    expect(s.xp).toBeGreaterThan(0);
    s = blendCommand(s, { kind: "continue" }).state;
    expect(s.time).toBeGreaterThan(0);
    expect(s.room).toBe(1);
  });
  it("C01-expiry-at-close", () => {
    const { state, actor, foe } = arena();
    actor.conditions = [condition("frightened", "attention")];
    actor.moves[0].effects = [harm()];
    const expected = damagePreview(actor, actor.moves[0], foe);
    const s = choose(advanceBlend(seatBlendEncounter(state)).state);
    expect(s.trace.find(e => e.kind === "hit" && e.actorId === actor.id)?.amount).toBe(expected);
    expect(get(s, actor.id).conditions).toEqual([]);
  });
  it("C02-duration", () => {
    const { state, actor, foe } = arena(200, 10);
    for (const u of [actor, foe]) u.conditions = [condition("mending", "mending", { remaining: 4 })];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    while ((s.stats.opportunities[actor.id] ?? 0) < 3) s = choose(s);
    expect(get(s, actor.id).conditions[0].remaining).toBeLessThan(get(s, foe.id).conditions[0].remaining);
  });
  it("C03-live-source", () => {
    const { state, actor, foe } = arena();
    actor.conditions = [condition("mending", "mending", { source: foe.id, sustained: true })];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    for (let i = 0; i < 3; i++) s = choose(s);
    expect(get(s, actor.id).conditions[0].remaining).toBe(1);
  });
  it("C04-refresh-merge", () => {
    const { state, actor } = arena();
    actor.conditions = [condition("protected", "guarding", { remaining: Infinity, protection: { type: "harm", mechanism: "impact", degree: "resistant" } })];
    actor.moves = [move([status("protected", "guarding", { recipient: "self", protection: { type: "harm", mechanism: "elemental", element: "fire", degree: "immune" } })])];
    const s = choose(advanceBlend(seatBlendEncounter(state)).state);
    expect(get(s, actor.id).conditions[0].protection).toEqual(actor.conditions[0].protection);
  });
  it("C05-ongoing", () => {
    const s = createBlendRun(1);
    expect(s.team.find(u => u.species === "bioflim")!.conditions.some(c => c.group === "mending" && c.remaining === Infinity)).toBe(true);
    expect(s.team.find(u => u.species === "vespersyn")!.conditions.some(c => c.status === "concealed" && c.remaining === Infinity)).toBe(true);
  });
  it("C06-passive-clock", () => {
    const { state, foe } = arena(100, 90);
    foe.passives = [reply()]; foe.passiveCooldowns = [0];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    for (let i = 0; i < 4; i++) s = choose(s);
    const times = s.trace.filter(e => e.kind === "react").map(e => e.time);
    expect(times.length).toBeGreaterThan(1);
    expect(times[1] - times[0]).toBeGreaterThanOrEqual(10);
  });
  it("C07-passive-signature", () => {
    const { state, foe } = arena();
    foe.passives = [reply({ signature: true, cooldown: 0 })]; foe.passiveCooldowns = [0];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    for (let i = 0; i < 4; i++) s = choose(s);
    expect(s.trace.filter(e => e.kind === "react")).toHaveLength(1);
  });
  it("C08-stall", () => {
    const { state } = arena();
    for (const u of all(state)) u.moves = [move([{ key: "guard", type: "protect", support: "protect", recipient: "self", likelihood: "consistent", intensity: 0 }], { preparation: "immediate" })];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    while (s.phase === "planning") s = choose(s);
    expect(s.phase).toBe("retreated");
    expect(s.time).toBe(60);
    expect(s.stalled).toBe(6);
  });
  it("I01-commit", () => {
    const s = createBlendRun(1), before = structuredClone(s);
    expect(Object.keys(s.orders)).toHaveLength(s.enemies.filter(u => u.hp > 0).length);
    for (let i = 0; i < 3; i++) blendMoves(s);
    expect(s).toEqual(before);
  });
  it("I02-no-repick", () => {
    const { state, foe } = arena();
    foe.moves = [move([harm()], { preparation: "prolonged" }), move([harm({ intensity: 1000 })])];
    let s = advanceBlend(seatBlendEncounter(state)).state;
    expect(s.orders[foe.id].move).toBe(0);
    s = choose(s);
    expect(s.trace.find(e => e.kind === "charge" && e.actorId === foe.id)).toBeDefined();
  });
  it("headless seeded full-run policy is pluggable and repeatable", () => {
    const a = playBlendRun(1, greedyBlendPolicy);
    expect(["won", "lost", "retreated"]).toContain(a.phase);
    expect(playBlendRun(1, greedyBlendPolicy)).toEqual(a);
  });
});
