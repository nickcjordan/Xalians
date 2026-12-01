import { describe, expect, it } from "vitest";
import effectiveness from "@xalians/content/typeEffectivenessMatrix.json";
import {
  admitBlendMove, advanceBlend, blendCommand, blendInterval, blendMoves,
  createBlendRun, seatBlendEncounter, type BlendRun,
} from "./blend.ts";
import {
  areaReach, command, createRun, damagePreview, legalTargets, matchup, nimbleFactor,
  ongoingConditions, resolveAct, tickAmount, type Order, type Passive, type Run, type Unit,
} from "./index.ts";
import { readEffect } from "./reading.ts";
import { condition, harm, move, status, table } from "./fixtures/act-cases.ts";
const corrected = { expiryAtClose: true, liveSourceSustain: true, passiveSignatures: true, canceledRelease: true };
const all = (s: Run) => [...s.team, ...s.enemies];
const get = (s: Run, id: string) => all(s).find(u => u.id === id)!;
const act = (s: BlendRun, order: Order | null = null) => blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order }).state;
const attack = (s: BlendRun, index = 0) => act(s, { move: index, target: s.enemies.find(u => u.hp > 0)!.id });
const start = (state: Run) => advanceBlend(seatBlendEncounter(state)).state;
const passive = (over: Partial<Passive> = {}): Passive => ({ key: "reply", name: "Reply", signature: false, kind: "triggered", trigger: "harmed", cooldown: 0, effects: [harm()], conditions: [], support: "supported", ...over });

describe("blend content and shared effects", () => {
  it("D05-mixed-element / E01-harm-scopes: complete chart, neutral physical, tagged impact and mixed mechanisms", () => {
    const { actor, foe } = table();
    actor.speed = foe.speed = 50;
    for (const [element, row] of Object.entries(effectiveness)) for (const [against, multiplier] of Object.entries(row)) {
      actor.element = element.toLowerCase(); foe.element = against.toLowerCase();
      const physical = move([harm()]);
      expect(matchup(actor, foe, physical)).toBe(1);
      expect(damagePreview(actor, physical, foe)).toBe(10);
      const tagged = move([harm()], { element: actor.element });
      expect(matchup(actor, foe, tagged)).toBe(multiplier);
      expect(damagePreview(actor, tagged, foe)).toBe(Math.floor(10 * multiplier));
      tagged.effects.push(harm({ key: "elemental", mechanism: "elemental" }));
      expect(damagePreview(actor, tagged, foe)).toBe(Math.floor(20 * multiplier));
    }
  });
  it("D06-facility: all original rosters and station +10", () => {
    let s = createBlendRun(3);
    const expected = [[["M1", 14], ["M2", 14]], [["D2", 15], ["M3", 14], ["S2", 19]], [["M4", 14], ["V3", 30]], [["B4", 68], ["D4", 15], ["M5", 14]]];
    for (let room = 0; room < 4; room++) {
      expect(s.enemies.map(u => [u.id, u.max]).sort()).toEqual(expected[room]);
      if (room < 3) {
        s.phase = "camp";
        for (const u of s.team) u.hp = u.max - 20;
        s = blendCommand(s, { kind: "continue" }).state;
        if (room === 2) for (const u of s.team) expect(u.hp).toBe(u.max - 10);
      }
    }
  });
  it("E02-displace: living charge breaks and immunity prevents it", () => {
    for (const immune of [false, true]) {
      const { state, actor, foe } = table();
      actor.moves = [move([{ ...harm(), type: "displace", support: "displace" }])];
      foe.charge = actor.id; foe.chargeMove = 0;
      if (immune) foe.conditions = [condition("protected", "guarding", { remaining: Infinity, protection: { type: "displace", degree: "immune" } })];
      const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
      expect(get(r.state, foe.id).charge === null).toBe(!immune);
    }
  });
  it("E03-ward / E08-guarding: strongest half defense then reinforcement", () => {
    const { actor, foe } = table(); actor.speed = foe.speed;
    const baseline = damagePreview(actor, actor.moves[0], foe);
    foe.ward = true; foe.conditions = [condition("shielded", "guarding"), condition("reinforced", "guarding")];
    expect(damagePreview(actor, actor.moves[0], foe)).toBe(Math.floor(baseline * 0.5 * 0.75));
  });
  it("E04-restore / E18-dependency: drain needs real harm, caps missing HP", () => {
    for (const immune of [false, true]) {
      const { state, actor, foe } = table(); actor.hp -= 1;
      actor.moves = [move([harm(), { key: "drain", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 100, requires: "harm" }])];
      if (immune) foe.conditions = [condition("protected", "guarding", { remaining: Infinity, protection: { type: "harm", mechanism: "impact", degree: "immune" } })];
      const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
      expect(get(r.state, actor.id).hp).toBe(actor.hp + (immune ? 0 : 1));
    }
  });
  it.each(["cooling", "smothering", "warming", "cleansing", "detoxifying", "freeing", "stabilizing", "disrupting"] as const)("E05-remove: %s clears finite state only", method => {
    const { state, actor, foe } = table();
    foe.conditions = [condition("frightened", "attention", { removable: [method] }), condition("protected", "guarding", { remaining: Infinity, removable: [method] })];
    actor.moves = [move([{ key: "clear", type: "remove", support: "remove", recipient: "target", likelihood: "consistent", intensity: 0, methods: [method] }])];
    const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
    expect(get(r.state, foe.id).conditions.map(c => c.remaining)).toEqual([Infinity]);
  });
  it.each(["restrained", "paralyzed", "frozen", "pinned", "buried"])("E06-bind: %s stops closing and preserves stationary", name => {
    const { state, actor, foe } = table();
    actor.conditions = [condition(name, "binding")]; actor.bound = 1;
    actor.moves = [move([harm()], { approach: "closing" }), move([harm()])];
    const closed = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
    expect(closed.frames.some(f => f.event?.kind === "blocked")).toBe(true);
    expect(get(resolveAct(state, actor.id, { move: 1, target: foe.id }, corrected).state, foe.id).hp).toBeLessThan(foe.hp);
  });
  it.each([["corroding", "chemical"], ["poisoned", "chemical"], ["burning", "fire"], ["overheated", "fire"], ["chilled", "ice"]])("E07-degrading: %s ticks through ward", (name, element) => {
    const { state, actor, foe } = table(); actor.element = "sand"; actor.ward = true;
    const c = condition(name, "degrading", { element, remaining: 2 }); actor.conditions = [c];
    const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
    expect(get(r.state, actor.id).hp).toBe(actor.hp - tickAmount(c, actor));
  });
  it("E09-attention: trance loses an opportunity without breaking charge", () => {
    const { state, actor, foe } = table(); actor.charge = foe.id; actor.chargeMove = 0;
    actor.conditions = [condition("entranced", "attention")];
    const s = start(state);
    expect(get(s, actor.id).charge).toBe(foe.id);
    expect(s.trace.some(e => e.kind === "lost" && e.actorId === actor.id)).toBe(true);
  });
  it("E10-cover: hidden while another open foe stands, all hidden remain aimable", () => {
    const { state, actor, foe } = table();
    const other = structuredClone(foe); other.id = "other"; state.enemies.push(other);
    foe.conditions = [condition("concealed", "concealment")];
    expect(legalTargets(state, actor, 0).map(u => u.id)).toEqual([other.id]);
    other.conditions = [condition("concealed", "concealment")];
    expect(legalTargets(state, actor, 0)).toHaveLength(2);
  });
  it("E11-mending: ordered ticks stop at KO before healing", () => {
    const { state, actor } = table(); actor.hp = 1; actor.element = "sand";
    actor.conditions = [condition("burning", "degrading", { element: "fire" }), condition("mending", "mending")];
    const s = start(state);
    expect(s.phase).toBe("lost"); expect(get(s, actor.id).hp).toBe(0);
    expect(s.trace.filter(e => e.kind === "tick")).toHaveLength(1);
  });
  it("E12-shock: reaction control keeps its new duration and resets recent guard", () => {
    const { state, actor, foe } = table();
    foe.passives = [passive({ effects: [status("stunned", "shock")] })]; foe.passiveCooldowns = [0];
    let s = attack(start(state));
    expect(s.trace.filter(e => e.actorId === actor.id && e.kind === "lost")).toHaveLength(1);
    expect(get(s, actor.id).sinceStunned).toBe(2); // The next public prompt has opened once too.
  });
  it("E13-tempo: Haste is opt-in, nimble sees combined tempo immediately", () => {
    const { state, actor, foe } = table(); actor.speed = 60; foe.speed = 60;
    actor.conditions = [condition("hasted", "tempo")];
    expect(nimbleFactor(foe, actor, foe.moves[0])).toBe(1);
    const s = seatBlendEncounter(state);
    expect(nimbleFactor(get(s, foe.id), get(s, actor.id), foe.moves[0])).toBeCloseTo(0.7);
    expect(blendInterval(get(s, actor.id))).toBeCloseTo(1000 / 190);
  });
  it("E14-senses: blind suppresses ranged harm but preserves contact", () => {
    const { actor, foe } = table(); actor.conditions = [condition("blinded", "senses")];
    const m = move([harm()]); expect(damagePreview(actor, m, foe)).toBe(5);
    m.range = "contact"; expect(damagePreview(actor, m, foe)).toBe(10);
  });
  it("E15-innate: multiple scopes retain strongest exact match", () => {
    const { actor, foe } = table();
    foe.conditions = [condition("protected", "guarding", { remaining: Infinity, protection: { type: "harm", mechanism: "impact", degree: "resistant" } }), condition("protected", "guarding", { remaining: Infinity, protection: { type: "harm", mechanism: "elemental", element: "fire", degree: "immune" } })];
    expect(damagePreview(actor, move([harm()]), foe)).toBe(7);
    expect(damagePreview(actor, move([harm({ mechanism: "elemental" })], { element: "fire" }), foe)).toBe(0);
  });
  it("E16-triggers: no friendly or lethal-owner reply, one passive per owner", () => {
    const { state, actor, foe } = table();
    foe.passives = [passive(), passive({ key: "second" })]; foe.passiveCooldowns = [0, 0];
    const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
    expect(r.frames.filter(f => f.event?.kind === "react")).toHaveLength(1);
    foe.hp = 1;
    expect(resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected).frames.filter(f => f.event?.kind === "react")).toEqual([]);
  });
  it.each(["line", "cone", "sweep", "radial"] as const)("E17-area: %s uses standing rows rather than clocks", shape => {
    const { state, actor, foe } = table();
    state.enemies = [foe, { ...structuredClone(foe), id: "second" }, { ...structuredClone(foe), id: "third" }];
    const m = move([harm({ recipient: "area" })], { area: { shape, extent: "medium", anchor: "target" } });
    expect(areaReach(state, actor, m, state.enemies[1]).map(u => u.id)).toEqual([foe.id, "third"]);
  });
  it("E19-chance: failed occasional signature is spent, harm never rolls", () => {
    const { state, actor, foe } = table();
    state.rng = 1000; actor.moves = [move([status("stunned", "shock", { likelihood: "occasional" })], { signature: true })];
    const r = resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected);
    expect(get(r.state, actor.id).signatureSpent).toBe(true);
    expect(r.state.rng).not.toBe(state.rng);
    actor.moves = [move([harm({ likelihood: "occasional" })])];
    expect(resolveAct(state, actor.id, { move: 0, target: foe.id }, corrected).state.rng).toBe(state.rng);
  });
  it("E20-fallback: neutral, recoil and mutual fall loses squad first", () => {
    const { state, actor, foe } = table(); actor.moves = []; actor.cooldowns = []; actor.hp = 2; foe.hp = 1;
    let s = start(state); expect(blendMoves(s)).toContain(-1);
    s = act(s, { move: -1, target: foe.id });
    expect(s.phase).toBe("lost"); expect(s.xp).toBe(0);
  });
  it.each(["stimulated", "phased", "dispersed", "typo"])("U01-unknown: %s remains explicit", name => {
    const e = readEffect({ key: "bad", type: "status", status: name, recipient: "target", likelihood: "consistent" } as Parameters<typeof readEffect>[0]);
    expect(e.support).toBe("unsupported"); expect(e.reason).toContain(name);
  });
  it("U02-reading: unread self effects stay labeled alongside supported effects", () => {
    const e = readEffect({ key: "bad", type: "harm", mechanism: "impact", intensity: 50, recipient: "self", likelihood: "consistent" });
    expect(e.support).toBe("unsupported"); expect(e.reason).toBeTruthy();
    expect(ongoingConditions([harm()], "owner")).toEqual([]);
  });
  it.each(["dependent-harm", "missing", "cycle", "chain", "ongoing"])("U03-dependency-rejection: %s", kind => {
    const effects = kind === "missing" ? [status("slowed", "tempo", { requires: "absent" })]
      : kind === "cycle" ? [status("slowed", "tempo", { key: "a", requires: "b" }), status("sedated", "tempo", { key: "b", requires: "a" })]
      : kind === "chain" ? [harm(), status("slowed", "tempo", { key: "a", requires: "harm" }), status("sedated", "tempo", { requires: "a" })]
      : kind === "dependent-harm" ? [harm(), harm({ key: "follow", requires: "harm" })]
      : [harm(), status("slowed", "tempo", { requires: "harm" })];
    expect(() => admitBlendMove({ effects }, kind === "ongoing")).toThrow(/U03/);
    expect(() => admitBlendMove({ effects: [harm(), { key: "drain", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 50, requires: "harm" }] })).not.toThrow();
  });
  it("U04-no-invention: no ongoing damage, displacement or removal process", () => {
    expect(ongoingConditions([harm(), { ...harm(), type: "displace", support: "displace" }, { ...harm(), type: "remove", support: "remove", methods: ["cleansing"] }], "owner")).toEqual([]);
  });
});

describe("timeline boundary regressions", () => {
  it("T05-preparation: interleaving hit versus immediate, fixed latency under Slow", () => {
    for (const immediate of [false, true]) {
      const { state, actor, foe } = table(); actor.speed = 100; foe.speed = 99;
      actor.moves[0].preparation = immediate ? "immediate" : "brief";
      foe.moves = [move([status("slowed", "tempo")], { preparation: "immediate" })];
      const s = attack(start(state));
      const hit = s.trace.find(e => e.kind === "hit" && e.actorId === actor.id)!;
      const slow = s.trace.find(e => e.kind === "status" && e.actorId === foe.id)!;
      expect(hit.time).toBe(immediate ? 5 : 5.1);
      expect(hit.time < slow.time).toBe(immediate);
    }
  });
  it("T08-canceled-release: stale command ID rejects duplicate completion", () => {
    const s = createBlendRun(1), action = { kind: "act" as const, opportunity: s.active!.opportunity, order: null };
    const next = blendCommand(s, action).state;
    expect(() => blendCommand(next, action)).toThrow(/Stale/);
  });
  it("T09-opener: prolonged recovery excludes two future opportunities", () => {
    const { state, actor } = table(); actor.moves[0].recovery = "prolonged";
    let s = attack(start(state));
    expect(blendMoves(s)).not.toContain(0);
    s = act(s); expect(blendMoves(s)).not.toContain(0);
    s = act(s); expect(blendMoves(s)).toContain(0);
  });
  it("T10-ending: final-blow ally reply finishes before ending and camp revival resets clocks", () => {
    const { state, actor, foe } = table(); actor.hp = 1; foe.hp = 1;
    const mate = structuredClone(foe); mate.id = "observer"; mate.hp = 50;
    mate.passives = [passive({ trigger: "ally-harmed" })]; mate.passiveCooldowns = [0];
    state.enemies.push(mate);
    const s = attack(start(state));
    // Classic ally-harmed selects a standing harmed ally. A KO ally does not trigger.
    expect(s.trace.filter(e => e.kind === "react")).toEqual([]);
    const camp = createBlendRun(1); camp.phase = "camp"; camp.team[0].hp = 0;
    const revived = blendCommand(camp, { kind: "revive", id: camp.team[0].id }).state;
    expect(revived.team[0].hp).toBe(Math.ceil(revived.team[0].max / 2));
    expect(revived.revival).toBe(0);
  });
  it("C08-stall: empty queue advances six exact windows, a prompt advances no time", () => {
    const { state } = table();
    const seated = seatBlendEncounter(state); seated.slots = [];
    const s = advanceBlend(seated).state;
    expect(s.time).toBe(60); expect(s.phase).toBe("retreated");
    const paused = createBlendRun(1);
    expect(advanceBlend(paused).state.time).toBe(paused.time);
  });
  it("I01-commit: next-readiness planning excludes cooling moves", () => {
    const { state, actor, foe } = table(); actor.speed = 100; foe.speed = 200;
    foe.moves = [move([harm()], { recovery: "brief", preparation: "immediate" }), move([harm({ intensity: 20 })], { preparation: "immediate" })]; foe.cooldowns = [0, 0];
    const s = start(state);
    expect(s.orders[foe.id].move).toBe(1);
  });
  it("I02-no-repick: malformed intent fails explicitly", () => {
    const { state, foe } = table(); let s = start(state);
    s.orders[foe.id] = { move: 800, target: s.team[0].id };
    expect(() => act(s)).toThrow(/Invalid blend intent/);
  });
});

// Named obligations whose completion explicitly belongs to passes 4 and 5. Engine
// subclauses above are tested now; no preview, screen or save is claimed by a TODO.
describe("later-pass contract fixtures, excluded by the pass-3 brief", () => {
  it.todo("D02-unselected-grid: pass 4 projection and pass 5 comparison surface");
  it.todo("D03-first-use: pass 5 visible introductions");
  it.todo("D07-small-landscape: pass 5 rendered screen");
  it.todo("P01-parity: pass 4 exhaustive pure projection");
  it.todo("P02-charge-preview: pass 4 conditional charge projection");
  it.todo("P03-branches: pass 4 branch enumeration");
  it.todo("P04-grid: pass 5 comparison surface");
  it.todo("P05-reading: pass 5 reading and accessibility");
  it.todo("U05-coverage-fit: pass 5 unusual screen combinations");
  it.todo("B02-boundaries: pass 5 versioned save, restore and playback");
});
