import { describe, expect, it } from "vitest";
import {
  advanceBlend, blendCommand, createBlendRun, readBlendEffect, seatBlendEncounter,
  type BlendRun,
} from "./blend.ts";
import {
  finishActWindow, openActWindow, moveAt, type ActOptions, type ActWindow, type Run,
} from "./index.ts";
import { readEffect, ongoingConditions } from "./reading.ts";
import { condition, harm, move, status, table } from "./fixtures/act-cases.ts";
const options: ActOptions = { expiryAtClose: true, liveSourceSustain: true, passiveSignatures: true, canceledRelease: true, recoveryAtOpen: true };
const start = (s: Run) => advanceBlend(seatBlendEncounter(s)).state;
const choose = (s: BlendRun, index: number | null = 0) => blendCommand(s, { kind: "act", opportunity: s.active!.opportunity,
  order: index === null ? null : { move: index, target: s.enemies.find(u => u.hp > 0)!.id },
}).state;
function stage() {
  const { state, actor, foe } = table();
  actor.moves = [move([harm()], { approach: "closing" })];
  const apply = (window: ActWindow, effects: ReturnType<typeof status>[]) => {
    foe.moves = [move(effects)];
    const helper = openActWindow(state, foe.id, options).window;
    finishActWindow(state, helper, { move: 0, target: actor.id }, { ...options, openWindows: [window] });
  };
  return { state, actor, foe, apply };
}
describe("preparation audit regressions", () => {
  it("T05-preparation / C01-expiry-at-close: a cleansed opening bind does not block execution", () => {
    const { state, actor, foe } = stage();
    actor.conditions = [condition("restrained", "binding")]; actor.bound = 1;
    const window = openActWindow(state, actor.id, options).window;
    // A shared remove transition during the fixed preparation wait.
    foe.moves = [move([{ key: "free", type: "remove", support: "remove", recipient: "target", likelihood: "consistent", intensity: 0, methods: ["cleansing"] }])];
    const helper = openActWindow(state, foe.id, options).window;
    finishActWindow(state, helper, { move: 0, target: actor.id }, { ...options, openWindows: [window] });
    const frames = finishActWindow(state, window, { move: 0, target: foe.id }, options);
    expect(frames.some(f => f.event?.kind === "blocked")).toBe(false);
    expect(foe.hp).toBe(490);
  });
  it("C01-expiry-at-close: remove then new bind consumes only the new preparation denial", () => {
    const { state, actor, foe, apply } = stage();
    actor.conditions = [condition("restrained", "binding")]; actor.bound = 1;
    const window = openActWindow(state, actor.id, options).window;
    apply(window, [{ key: "free", type: "remove", support: "remove", recipient: "target", likelihood: "consistent", intensity: 0, methods: ["cleansing"] }, status("restrained", "binding")]);
    const frames = finishActWindow(state, window, { move: 0, target: foe.id }, options);
    expect(frames.some(f => f.event?.kind === "blocked")).toBe(true);
    expect(actor.conditions).toEqual([]);
  });
  it.each([[1, 2, 2], [5, 2, 4]])("C01-expiry-at-close: cross-window refresh %i with %i leaves %i", (old, fresh, expected) => {
    const { state, actor, foe, apply } = stage();
    actor.conditions = [condition("frightened", "attention", { remaining: old })];
    const window = openActWindow(state, actor.id, options).window;
    apply(window, [status("frightened", "attention", { opportunities: fresh })]);
    finishActWindow(state, window, { move: 0, target: foe.id }, options);
    expect(actor.conditions[0].remaining).toBe(expected);
  });
  it("T02-tempo / C02-duration: Haste keeps full raw metadata and classic remains unsupported", () => {
    const raw = { key: "haste", type: "status" as const, status: "hasted", recipient: "target" as const,
      likelihood: "likely" as const, persistence: "lingering" as const, duration: "prolonged" as const, removable: ["cleansing" as const] };
    expect(readEffect(raw).support).toBe("unsupported");
    const read = readBlendEffect(raw);
    expect(read.support).toBe("status"); expect(read.opportunities).toBe(4);
    expect(read.removable).toEqual(["cleansing"]);
    expect(readBlendEffect({ ...raw, persistence: "sustained" }).sustained).toBe(true);
    const ongoing = readBlendEffect({ ...raw, recipient: "self" }, true);
    expect(ongoingConditions([ongoing], "owner")[0].remaining).toBe(Infinity);
    expect(readBlendEffect({ ...raw, recipient: "self" }).support).toBe("unsupported");
  });
  it("C06-passive-clock: brief reply fires at the exact 10-unit boundary", () => {
    const { state, actor, foe } = table();
    foe.passives = [{ key: "reply", name: "Reply", signature: false, kind: "triggered", trigger: "harmed", cooldown: 1, effects: [harm()], conditions: [], support: "supported" }];
    foe.passiveCooldowns = [0];
    const fire = (time: number) => {
      const current = { ...options, elapsedTime: time };
      const window = openActWindow(state, actor.id, current).window;
      return finishActWindow(state, window, { move: 0, target: foe.id }, current).some(f => f.event?.kind === "react");
    };
    expect(fire(0)).toBe(true); expect(fire(9.999)).toBe(false); expect(fire(10)).toBe(true);
  });
  it("T08-canceled-release: binding dispersion is counted once as a living interruption", () => {
    const { state, actor, foe } = table(); actor.speed = 100; foe.speed = 60;
    actor.moves = [move([harm()], { preparation: "prolonged", approach: "closing" })];
    foe.moves = [move([status("restrained", "binding")], { preparation: "immediate", recovery: "prolonged" })];
    let s = choose(start(state));
    expect(s.stats.charges).toEqual({ started: 1, released: 0, broken: 0 });
    s = choose(s);
    expect(s.stats.charges).toEqual({ started: 1, released: 0, broken: 1 });
  });
  it("I02-no-repick: cooling enemy rests without a false binding report", () => {
    const { state, actor, foe } = table(); actor.speed = 100; foe.speed = 90;
    foe.moves[0].recovery = "prolonged";
    let s = choose(start(state), null); s = choose(s, null);
    expect(s.trace.filter(e => e.actorId === foe.id && e.kind === "blocked" && e.cause === "binding")).toEqual([]);
    expect(s.log.some(line => line.includes("passes"))).toBe(true);
  });
  it.each(["self", "ally-hostile", "enemy-fallback"])("I02-no-repick: malformed %s intent is an explicit error", kind => {
    const { state, foe } = table(); let s = start(state);
    if (kind === "ally-hostile") {
      const mate = structuredClone(s.enemies[0]); mate.id = "mate"; s.enemies.push(mate);
      s.orders[foe.id] = { move: 0, target: mate.id };
    } else s.orders[foe.id] = { move: kind === "enemy-fallback" ? -1 : 0, target: kind === "self" ? foe.id : s.team[0].id };
    expect(() => choose(s, null)).toThrow(/Invalid blend intent/);
  });
  it("B03-circuit: lists first opportunities and executions without a synchronized round", () => {
    let s = createBlendRun(1); s.phase = "camp";
    s = blendCommand(s, { kind: "continue" }).state;
    for (const u of [...s.team, ...s.enemies]) u.hp = u.max = 10000;
    const ids = [...s.team, ...s.enemies].map(u => u.id).sort();
    while (new Set(s.trace.filter(e => e.room === 1 && e.kind === "close").map(e => e.actorId)).size < ids.length) s = choose(s);
    const first = s.trace.filter(e => e.room === 1 && e.kind === "opportunity").filter((event, index, events) => events.findIndex(e => e.actorId === event.actorId) === index);
    expect(first.map(e => e.actorId).sort()).toEqual(ids);
    expect(first.map(e => e.time)).toEqual([...first.map(e => e.time)].sort((a, b) => a - b));
    expect(s.round).toBe(1);
    const closes = s.trace.filter(e => e.room === 1 && e.kind === "close");
    for (const ready of first) {
      const closed = closes.find(e => e.opportunity === ready.opportunity)!;
      expect(closed).toBeDefined(); expect(closed.order).not.toBeNull();
      const u = [...s.team, ...s.enemies].find(u => u.id === ready.actorId)!;
      const m = moveAt(u, closed.order!.move);
      expect(closed.time).toBeCloseTo(ready.time + (m.preparation === "immediate" ? 0 : 0.1));
      expect(closed.nextDue).toBeCloseTo(closed.time + 1000 / (100 + u.speed));
      expect(s.trace.some(e => e.room === 1 && e.actorId === ready.actorId && e.time === closed.time && ["hit", "ward", "charge"].includes(e.kind))).toBe(true);
    }
  });
  it.each([false, true])("C08-stall: full healing stalls, partial healing makes progress, partial=%s", partial => {
    const { state, actor, foe } = table(); actor.speed = foe.speed = 100;
    actor.moves = [move([harm()], { preparation: "immediate" })];
    foe.moves = [move([{ key: "heal", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: partial ? 20 : 1000 }], { preparation: "immediate" })];
    let s = start(state);
    while (s.phase === "planning" && s.time < 65) s = choose(s);
    if (partial) { expect(s.phase).toBe("planning"); expect(s.stalled).toBe(0); }
    else { expect(s.phase).toBe("retreated"); expect(s.time).toBe(60); }
  });
  it("C08-stall / T06-ties: lethal execution at a window boundary precedes forced retreat and readiness", () => {
    const { state, actor, foe } = table(); foe.hp = 1;
    const seated = seatBlendEncounter(state); seated.stalled = 5;
    seated.slots.find(slot => slot.actorId === actor.id)!.due = 9.9;
    seated.slots.find(slot => slot.actorId === foe.id)!.due = 10;
    const s = choose(advanceBlend(seated).state);
    expect(s.time).toBe(10); expect(s.phase).toBe("camp");
    expect(s.trace.some(e => e.actorId === foe.id && e.kind === "opportunity")).toBe(false);
  });
  it("T06-ties: an immediate execution precedes the other equal-time readiness", () => {
    const { state, actor, foe } = table(); actor.speed = foe.speed = 100;
    actor.moves[0].preparation = "immediate";
    const s = choose(start(state));
    const hit = s.trace.findIndex(e => e.actorId === actor.id && e.kind === "hit");
    const ready = s.trace.findIndex(e => e.actorId === foe.id && e.kind === "opportunity");
    expect(hit).toBeLessThan(ready);
    expect(s.trace[hit].time).toBe(5); expect(s.trace[ready].time).toBe(5);
  });
  it("T03-progress: same-time Slow and cleanse compose without refunding elapsed progress", () => {
    const { state, actor, foe } = table(); actor.speed = 60; foe.speed = 400;
    foe.moves = [move([status("slowed", "tempo", { opportunities: 2 })], { preparation: "immediate", recovery: "prolonged" })];
    const helper = structuredClone(foe); helper.id = "ZZ";
    helper.moves = [move([{ key: "clear", type: "remove", support: "remove", recipient: "target", likelihood: "consistent", intensity: 0, methods: ["cleansing"] }], { preparation: "immediate", recovery: "prolonged" })];
    state.enemies.push(helper);
    const seated = seatBlendEncounter(state);
    seated.orders[helper.id] = { move: 0, target: actor.id };
    const s = advanceBlend(seated).state;
    expect(s.time).toBeCloseTo(6.25, 12);
    expect(s.active!.actorId).toBe(actor.id);
    expect(s.team[0].conditions).toEqual([]);
  });
  it("T07-charge: release can choose a fresh aim and stationary release survives binding", () => {
    const { state, actor, foe } = table();
    const other = structuredClone(foe); other.id = "other"; state.enemies.push(other);
    actor.moves = [move([harm()], { preparation: "prolonged", approach: "stationary" })];
    let s = choose(start(state));
    const performer = s.team.find(u => u.id === actor.id)!;
    performer.conditions.push(condition("restrained", "binding")); performer.bound = 1;
    s = blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order: { move: 0, target: other.id } }).state;
    expect(s.stats.charges.released).toBe(1);
    expect(s.trace.some(e => e.kind === "hit" && e.actorId === actor.id && e.targetId === other.id)).toBe(true);
  });
});
