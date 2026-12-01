import { describe, expect, it } from "vitest";
import { advanceBlend, blendCommand, resolveBlendDecision, resolveBlendRelease, resolveBlendIntents, createBlendRun, seatBlendEncounter } from "./blend.ts";
import { projectBlendAct, projectBlendGrid, projectBlendPass, projectBlendIntents, projectBlendOpenings, replayBlendBranch } from "./blend-preview.ts";
import { condition, harm, move, status, table } from "./fixtures/act-cases.ts";
import { damagePreview, type MoveEffect, type Passive, type Run, type Unit } from "./index.ts";
import { generateXalian, getSpeciesTemplates } from "../generator/canonicalCreatureRelease.ts";
import { readCompanion } from "./reading.ts";
import effectiveness from "@xalians/content/typeEffectivenessMatrix.json";

const units = (s: Run) => [...s.team, ...s.enemies];
const get = (s: Run, id: string) => units(s).find(u => u.id === id)!;
function decision(effects: MoveEffect[] = [harm()]) {
  const f = table();
  f.actor.moves = [move(effects, { preparation: "immediate" })];
  return { ...f, s: advanceBlend(seatBlendEncounter(f.state)).state };
}
function parity(s: ReturnType<typeof createBlendRun>, index = 0, target = s.enemies[0].id) {
  const before = structuredClone(s), p = projectBlendAct(s, { move: index, target });
  expect(p.legal, p.reason).toBe(true);
  expect(p.branches.reduce((n, b) => n + b.probability, 0)).toBeCloseTo(1, 12);
  for (const b of p.branches) for (const path of b.paths) {
    const real = replayBlendBranch(s, { move: index, target }, path.choices);
    expect(real.state).toEqual(b.state);
    expect(real.frames).toEqual(b.frames);
    for (const [scenarioIndex, scenario] of (b.forecast.intents[0]?.outcomes ?? []).entries()) for (const path of scenario.paths) {
      let cursor = 0;
      const actual = resolveBlendIntents(b.state, () => path.choices[cursor++]);
      expect(cursor).toBe(path.choices.length); expect(actual.state).toEqual(scenario.state);
      for (const intent of b.forecast.intents) {
        const act = actual.acts.find(a => a.actorId === intent.actorId);
        expect(act?.frames ?? []).toEqual(intent.outcomes[scenarioIndex].frames);
        expect(act?.effects ?? []).toEqual(intent.outcomes[scenarioIndex].effects);
      }
    }
    if (b.release) for (const aim of b.release.aims) for (const release of aim.branches) for (const path of release.paths) {
      let cursor = 0;
      const actual = resolveBlendRelease(b.state, s.active!.actorId, { move: index, target: aim.targetId }, () => path.choices[cursor++]);
      expect(cursor).toBe(path.choices.length);
      expect(actual.state).toEqual(release.state); expect(actual.frames).toEqual(release.frames);
    }
    expect(b.recipients.map(r => [r.id, r.before, r.after])).toEqual(units(s).map(u => [u.id, u.hp, get(b.state, u.id).hp]));
  }
  expect(s).toEqual(before);
  return p;
}
const families: [string, Parameters<typeof status>[1]][] = [
  ...["restrained", "paralyzed", "frozen", "pinned", "buried"].map(n => [n, "binding"] as [string, "binding"]),
  ...["corroding", "poisoned", "burning", "overheated", "chilled"].map(n => [n, "degrading"] as [string, "degrading"]),
  ...["shielded", "reinforced", "focused", "protected"].map(n => [n, "guarding"] as [string, "guarding"]),
  ["entranced", "attention"], ["frightened", "attention"], ["concealed", "concealment"],
  ["mending", "mending"], ["stunned", "shock"], ["slowed", "tempo"], ["sedated", "tempo"], ["hasted", "tempo"],
  ["blinded", "senses"], ["disoriented", "senses"],
];
const reply = (effects = [harm()], over: Partial<Passive> = {}): Passive => ({ key: "reply", name: "Reply", kind: "triggered", trigger: "harmed", signature: false, effects, cooldown: 0, conditions: [], support: "supported", ...over });

describe("exact blend projection contract", () => {
  it.each(families)("P01/E06-E15 parity and effective odds: %s", (name, group) => {
    const beneficial = ["guarding", "mending", "concealment"].includes(group) || name === "hasted";
    const { s } = decision([status(name, group, { likelihood: "occasional", recipient: beneficial ? "self" : "target", statusElement: group === "degrading" ? "fire" : undefined,
      ...(name === "protected" ? { protection: { degree: "resistant", type: "harm", mechanism: "impact" } } : {}) })]);
    const p = parity(s);
    expect(p.effects[0].chance).toBeCloseTo(0.4);
    expect(p.effects[0].duration).toBe(1);
    expect(p.effects[0].timing).toBe(group === "degrading" || group === "mending" ? "next-own-opportunity" : "now");
  });
  it("P03 independent 40% rolls and shared prerequisites preserve correlations", () => {
    const { s } = decision([status("frightened", "attention", { likelihood: "occasional" }), status("slowed", "tempo", { likelihood: "occasional" }),
      { key: "heal", type: "restore", support: "restore", recipient: "self", intensity: 20, likelihood: "consistent", requires: "frightened" }]);
    s.team[0].hp -= 10;
    const p = parity(s);
    expect(p.branches).toHaveLength(4);
    p.branches.map(b => b.probability).sort().forEach((p, i) => expect(p).toBeCloseTo([0.16, 0.24, 0.24, 0.36][i], 12));
    for (const b of p.branches) expect(get(b.state, s.team[0].id).hp > s.team[0].hp).toBe(get(b.state, s.enemies[0].id).conditions.some(c => c.status === "frightened"));
  });
  it.each(["immune", "resistant"] as const)("E15/E19 protection %s, no fake chance reduction", degree => {
    const { s } = decision([status("frightened", "attention", { likelihood: "occasional" })]);
    s.enemies[0].conditions = [condition("protected", "guarding", { remaining: Infinity, protection: { degree, type: "status", status: "frightened" } })];
    expect(parity(s).effects[0].chance).toBe(degree === "immune" ? 0 : 0.4);
  });
  it.each(["focused", "blinded", "recent-trance", "recent-stun", "zero-tick"])("E19 effective zero: %s", blocker => {
    const name = blocker === "recent-stun" ? "stunned" : blocker === "zero-tick" ? "burning" : "entranced";
    const { s } = decision([status(name, name === "stunned" ? "shock" : name === "burning" ? "degrading" : "attention", { likelihood: "likely", intensity: name === "burning" ? 1 : 50, statusElement: "fire" })]);
    if (blocker === "focused" || blocker === "blinded") s.enemies[0].conditions.push(condition(blocker, blocker === "focused" ? "guarding" : "senses"));
    if (blocker === "blinded") s.team[0].moves[0].reception = "visual";
    if (blocker === "recent-trance") s.enemies[0].sinceEntranced = 1;
    if (blocker === "recent-stun") s.enemies[0].sinceStunned = 1;
    expect(parity(s).effects[0].chance).toBe(0);
  });
  it("P01 Infinity and repeated full grids preserve state, RNG and intents", () => {
    const s = createBlendRun(1), before = structuredClone(s);
    expect(projectBlendGrid(s)).toEqual(projectBlendGrid(s));
    expect(s).toEqual(before);
    expect(units(s).some(u => u.conditions.some(c => c.remaining === Infinity))).toBe(true);
  });
  it("P04 every move and every living/dead/hidden/self/ally aim is present with reasons", () => {
    const { s } = decision();
    s.team[0].moves.push(move([harm()], { signature: true }), move([{ ...harm(), support: "unsupported", reason: "no effect here" }]));
    s.team[0].signatureSpent = true;
    s.team[0].cooldowns = [2, 0, 0];
    const grid = projectBlendGrid(s);
    expect(grid.cells).toHaveLength((s.team[0].moves.length + 1) * units(s).length);
    expect(grid.cells.filter(c => !c.legal).every(c => !!c.reason)).toBe(true);
    expect(grid.cells.some(c => c.reason?.includes("signature"))).toBe(true);
  });
  it("E18 drain, capped harm and self recovery", () => {
    const { s } = decision([harm(), { key: "heal", type: "restore", support: "restore", recipient: "self", intensity: 100, likelihood: "consistent", requires: "harm" }]);
    s.team[0].hp -= 2; s.enemies[0].hp = 1;
    const p = parity(s);
    expect(p.branches[0].recipients.find(r => r.id === s.enemies[0].id)?.loss).toBe(1);
    expect(get(p.branches[0].state, s.team[0].id).hp).toBe(s.team[0].max);
  });
  it("E16 a lethal reply is immediate and blocks subsequent owner replies", () => {
    const { s } = decision(); s.team[0].hp = 1;
    s.enemies[0].passives = [reply()]; s.enemies[0].passiveCooldowns = [0];
    const p = parity(s);
    expect(get(p.branches[0].state, s.team[0].id).hp).toBe(0);
    expect(p.branches[0].frames.some(f => f.event?.kind === "react")).toBe(true);
  });
  it.each(["cooling", "smothering", "warming", "cleansing", "detoxifying", "freeing", "stabilizing", "disrupting"] as const)("E05 cleanse %s respects Infinity", method => {
    const { s } = decision([{ key: "clear", type: "remove", support: "remove", recipient: "target", likelihood: "consistent", intensity: 0, methods: [method] }]);
    s.enemies[0].conditions = [condition("slowed", "tempo", { removable: [method] }), condition("focused", "guarding", { remaining: Infinity, removable: [method] })];
    expect(get(parity(s).branches[0].state, s.enemies[0].id).conditions.map(c => c.status)).toEqual(["focused"]);
  });
  it("C01/C04 expiry, refresh and retained protection metadata", () => {
    const { s } = decision([status("protected", "guarding", { recipient: "self", opportunities: 2, protection: { degree: "immune", type: "harm", mechanism: "elemental", element: "fire" } })]);
    // A post-opening snapshot must retain identity between its old map and conditions.
    const u = s.team[0], c = condition("protected", "guarding", { remaining: Infinity, protection: { degree: "resistant", type: "harm", mechanism: "impact" } });
    u.conditions.push(c); s.active!.window.context.old.set(c, Infinity);
    const p = parity(s);
    expect(get(p.branches[0].state, u.id).conditions[0].protection).toEqual(c.protection);
    expect(p.effects[0].retained?.protection).toEqual(c.protection);
  });
  it("P03 disoriented three-recipient pools and row closure", () => {
    const { s } = decision([harm()]);
    s.team[0].conditions.push(condition("disoriented", "senses"));
    s.enemies.push(...["B", "C"].map(id => ({ ...structuredClone(s.enemies[0]), id })));
    expect(parity(s).branches).toHaveLength(3);
    s.enemies[1].hp = 0;
    expect(parity(s).branches).toHaveLength(2);
  });
  it.each(["line", "cone", "sweep", "radial"] as const)("E17 complete collateral vector: %s", shape => {
    const { s } = decision([harm({ recipient: "area" })]);
    s.team[0].moves[0].area = { shape, extent: "large", anchor: "self" };
    s.team.push({ ...structuredClone(s.team[0]), id: "friend" });
    s.enemies.push({ ...structuredClone(s.enemies[0]), id: "B" });
    const p = parity(s);
    expect(p.branches[0].recipients.filter(r => r.loss > 0).length).toBeGreaterThan(1);
  });
  it("P02 charge start, release candidate aims and separate prospective tick", () => {
    const { s } = decision(); s.team[0].moves[0].preparation = "prolonged";
    s.team[0].conditions.push(condition("mending", "mending", { remaining: Infinity })); s.team[0].hp -= 1;
    const p = parity(s);
    expect(p.branches[0].charge).toBe("start");
    expect(p.release?.aims.length).toBeGreaterThan(0);
    expect(p.release?.opening.find(t => t.id === s.team[0].id)?.after).toBe(s.team[0].max);
    const released = p.branches[0].state;
    const next = advanceBlend(released).state;
    if (next.active?.actorId === s.team[0].id) expect(parity(next).branches[0].charge).toBe("release");
  });
  it("P03 declared-order next-act rows and threats use the same objects", () => {
    const { s } = decision([status("restrained", "binding", { likelihood: "occasional" })]);
    s.enemies[0].moves[0].approach = "closing";
    const p = parity(s);
    for (const b of p.branches) {
      const f = b.forecast;
      for (const intent of f.intents) for (const threat of f.threats.filter(t => t.actorId === intent.actorId)) expect(threat.outcomes).toBe(intent.outcomes);
      expect(f.assumptions.length).toBeGreaterThan(0);
    }
  });
  it("E01/D05 all 14 x 14 elements match exact resolver harm", () => {
    const elements = Object.keys(effectiveness);
    expect(elements).toHaveLength(14);
    for (const a of elements) for (const d of elements) {
      for (const mechanism of ["impact", "cutting", "piercing", "compression", "elemental"] as const) for (const neutral of [false, true]) {
        const { s } = decision([harm({ mechanism })]);
        if (!neutral) s.team[0].moves[0].element = a;
        s.team[0].element = a; s.enemies[0].element = d;
        const p = parity(s), lost = p.branches[0].recipients.find(r => r.id === s.enemies[0].id)!.loss;
        expect(lost).toBe(Math.min(s.enemies[0].hp, damagePreview(s.team[0], s.team[0].moves[0], s.enemies[0])));
      }
    }
  }, 30_000);
  it("P01 pass-1 squad plus generated species spread across all legal grid cells", () => {
    const templates = getSpeciesTemplates();
    const samples = [createBlendRun(1)];
    for (let n = 0; n < 8; n++) {
      const f = table();
      f.state.team = [0, 1, 2, 3].map(i => {
        const t = templates[(n * 17 + i * 7) % templates.length];
        return readCompanion(generateXalian(t.key, `preview-${n}-${i}`, { serial: 1, origin: t.homePlanet, profile: "full", generatedAt: "2026-12-01T00:00:00.000Z" }), `friend-${i}`, undefined, { blendTempo: true });
      });
      samples.push(advanceBlend(seatBlendEncounter(f.state)).state);
    }
    for (const first of samples) {
      const seen = new Set<string>(); let s = first;
      while (s.phase === "planning" && seen.size < first.team.length) {
        const id = s.active!.actorId;
        if (!seen.has(id)) {
          for (const c of projectBlendGrid(s).cells) if (c.legal) parity(s, c.order.move, c.order.target);
          seen.add(id);
        }
        s = blendCommand(s, { kind: "act", opportunity: s.active!.opportunity, order: null }).state;
      }
      expect(seen.size).toBe(first.team.length);
    }
  }, 60000);
  it("audit F01/F02 effect identity, random recipients, empty remove and reply metadata", () => {
    const { s } = decision([status("frightened", "attention", { likelihood: "occasional" }),
      { key: "independent", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 10 },
      { key: "dependent", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 10, requires: "frightened" },
      { key: "empty", type: "remove", support: "remove", recipient: "self", likelihood: "occasional", intensity: 0, methods: ["freeing"] }]);
    const p = parity(s);
    expect(p.effects.find(e => e.effect.key === "independent")?.chance).toBe(1);
    expect(p.effects.find(e => e.effect.key === "dependent")?.chance).toBeCloseTo(0.4);
    expect(p.effects.find(e => e.effect.key === "empty")?.chance).toBe(1);
    s.team[0].moves = [move([status("frightened", "attention")], { preparation: "immediate", range: "contact" })];
    s.team[0].conditions.push(condition("disoriented", "senses"));
    s.enemies.push(...["B", "C"].map(id => ({ ...structuredClone(s.enemies[0]), id })));
    for (const foe of s.enemies) { foe.passives = [reply([status("slowed", "tempo", { likelihood: "likely" })], { trigger: "contact" })]; foe.passiveCooldowns = [0]; }
    const random = parity(s);
    for (const foe of s.enemies) expect(random.effects.find(e => e.actorId === s.team[0].id && e.targetId === foe.id)?.chance).toBeCloseTo(1 / 3);
    expect(random.effects.filter(e => e.effect.status === "slowed")).toHaveLength(3);
  });
  it("audit F03 fear expires at charge close; release damage and cooldown use future time", () => {
    const { s } = decision(); const u = s.team[0];
    u.moves[0].preparation = "prolonged";
    const fear = condition("frightened", "attention"); u.conditions.push(fear); s.active!.window.context.old.set(fear, 1);
    s.enemies[0].passives = [reply()]; s.enemies[0].passiveCooldowns = [s.time + 2];
    const p = parity(s), b = p.branches[0];
    expect(get(b.state, u.id).conditions).toEqual([]);
    const release = b.release!;
    expect(release.due).toBeGreaterThan(b.state.time);
    expect(release.aims[0].branches[0].recipients.find(r => r.id === s.enemies[0].id)?.loss).toBe(10);
    expect(release.aims[0].branches[0].frames.some(f => f.event?.kind === "react")).toBe(true);
  });
  it("audit F04 seeded execution parity includes an enemy close inside preparation and replanning", () => {
    const { s } = decision([status("slowed", "tempo", { likelihood: "occasional" })]);
    const u = s.team[0], foe = s.enemies[0]; u.moves[0].preparation = "brief";
    foe.moves[0].preparation = "immediate";
    s.slots.find(x => x.actorId === foe.id)!.due = s.time + 0.05;
    const p = parity(s);
    for (const seed of Array.from({length: 100}, (_,i) => i * 1000003 + 1)) {
      const changed = structuredClone(s); changed.rng = seed;
      const real = resolveBlendDecision(changed, { move: 0, target: foe.id });
      const clinical = (state: typeof s) => ({ ...state, rng: 0 });
      const match = p.branches.find(b => JSON.stringify(clinical(b.state)) === JSON.stringify(clinical(real.state)));
      expect(match, "real seeded state must occur among exact branches").toBeDefined();
      expect(real.state.orders[foe.id]).toBeDefined();
      const command = blendCommand(changed, { kind: "act", opportunity: changed.active!.opportunity, order: { move: 0, target: foe.id } });
      const withoutKeys = (frames: typeof real.frames) => frames.map(f => ({ ...f, event: f.event && Object.fromEntries(Object.entries(f.event).filter(([k]) => k !== "effectKey")) }));
      expect(withoutKeys(command.frames.slice(0, real.frames.length))).toEqual(withoutKeys(real.frames));
    }
  });
  it("audit F05 zero threat stays on the original recipient when binding stops a closing intent", () => {
    const { s } = decision([status("restrained", "binding", { likelihood: "occasional" })]);
    s.enemies[0].moves[0].approach = "closing";
    const p = parity(s);
    for (const b of p.branches) {
      const tag = b.forecast.threats.find(t => t.actorId === s.enemies[0].id && t.recipientId === s.team[0].id);
      expect(tag).toBeDefined();
      expect(tag!.outcomes[0].recipients.find(r => r.id === s.team[0].id)?.loss).toBe(get(b.state, s.enemies[0].id).bound ? 0 : damagePreview(s.enemies[0], s.enemies[0].moves[0], s.team[0]));
    }
  });
  it("E20 pass is distinct, spends the own duration and opens no extra tick", () => {
    const { s } = decision(); const fear = condition("frightened", "attention");
    s.team[0].conditions.push(fear); s.active!.window.context.old.set(fear, 1);
    const p = projectBlendPass(s);
    expect(p.order).toBeNull();
    expect(p.branches[0].state.team[0].conditions).toEqual([]);
    expect(p.branches[0].frames.some(f => f.event?.kind === "tick")).toBe(false);
    expect(projectBlendGrid(s).pass.order).toBeNull();
  });
  it.each(["stunned", "entranced", "restrained"])("P01/T05 exact preparation interleaving: %s", name => {
    const { s } = decision(); const u = s.team[0], foe = s.enemies[0];
    u.moves[0].preparation = "brief"; u.moves[0].approach = "closing";
    foe.moves = [move([status(name, name === "stunned" ? "shock" : name === "entranced" ? "attention" : "binding", { likelihood: "occasional" })], { preparation: "immediate" })];
    s.slots.find(x => x.actorId === foe.id)!.due = s.time + 0.05;
    const p = parity(s);
    expect(p.branches.some(b => b.frames.some(f => f.event?.actorId === u.id && ["blocked", "lost"].includes(f.event.kind)))).toBe(true);
    expect(p.branches.every(b => get(b.state, u.id).conditions.length === 0)).toBe(true);
  });
  it("P01 unknown intervening companion decision is a labeled exact boundary", () => {
    const { s } = decision(); const u = s.team[0]; u.moves[0].preparation = "brief";
    s.team.push({ ...structuredClone(u), id: "friend" });
    s.slots.push({ actorId: "friend", due: s.time + 0.05, interval: 5 }); s.tieOrder.push("friend");
    const p = parity(s);
    expect(p.branches[0].complete).toBe(false);
    expect(p.unaffected).toBe(false);
    expect(p.effects[0].chance).toBeNull();
    expect(p.effects[0].ruleChance).toBe(1);
    expect(p.effects[0].timing).toBe("later-conditional");
    expect(p.branches[0].boundary).toContain("Unknown intervening companion");
    expect(p.branches[0].state.active?.actorId).toBe("friend");
    expect(p.branches[0].recipients.every(r => r.loss === 0)).toBe(true);
  });
  it("P02 charge release, control cancellation and ally-aim lapse are exercised unconditionally", () => {
    const { s } = decision(); const u = s.team[0], foe = s.enemies[0];
    u.moves[0].preparation = "prolonged"; u.charge = foe.id; u.chargeMove = 0;
    expect(parity(s).branches[0].charge).toBe("release");
    foe.moves = [move([status("stunned", "shock")], { preparation: "immediate" })];
    s.slots.find(x => x.actorId === foe.id)!.due = s.time + 0.05;
    expect(parity(s).branches[0].charge).toBe("cancel");
    const f = decision(); const friend = { ...structuredClone(f.s.team[0]), id: "friend", hp: 1 };
    f.s.team.push(friend); f.s.tieOrder.push(friend.id);
    f.s.team[0].moves = [move([{ key: "heal", type: "restore", support: "restore", recipient: "target", likelihood: "consistent", intensity: 100 }], { preparation: "prolonged" })];
    f.s.team[0].charge = friend.id; f.s.team[0].chargeMove = 0;
    f.s.orders[f.s.enemies[0].id] = { move: 0, target: friend.id };
    f.s.enemies[0].moves[0].preparation = "immediate";
    f.s.slots.find(x => x.actorId === f.s.enemies[0].id)!.due = f.s.time + 0.05;
    expect(parity(f.s, 0, friend.id).branches[0].charge).toBe("lapse");
  });

  it.each(["frightened", "blinded", "sedated"])("C01 final-opportunity %s stays active through execution then expires", name => {
    const { s } = decision(); const u = s.team[0], c = condition(name, name === "sedated" ? "tempo" : name === "blinded" ? "senses" : "attention");
    u.conditions.push(c); s.active!.window.context.old.set(c, 1);
    const expected = damagePreview(u, u.moves[0], s.enemies[0]);
    const p = parity(s);
    expect(p.branches[0].recipients.find(r => r.id === s.enemies[0].id)!.loss).toBe(expected);
    expect(get(p.branches[0].state, u.id).conditions).toEqual([]);
  });
  it("C01/C04 a longer old refresh retains contribution, scope, methods and element", () => {
    const { s } = decision([status("mending", "mending", { recipient: "self", opportunities: 2, removable: ["freeing"], statusElement: "fire" })]);
    const old = condition("mending", "mending", { remaining: 5, removable: ["cooling"], element: "ice" });
    s.team[0].conditions.push(old); s.active!.window.context.old.set(old, 5);
    const p = parity(s), kept = get(p.branches[0].state, s.team[0].id).conditions[0];
    expect(kept.remaining).toBe(4); expect(kept.removable).toEqual(["cooling"]); expect(kept.element).toBe("ice");
    expect(p.effects[0].outcomes[0].appliedDescriptor?.remaining).toBe(5);
    expect(p.effects[0].outcomes[0].descriptor?.remaining).toBe(4);
    expect(p.effects[0].duration).toBe(4);
  });
  it("C03 source KO removes sustained effects before any projected next opening", () => {
    const { s } = decision(); s.enemies[0].hp = 1;
    s.team[0].conditions.push(condition("burning", "degrading", { remaining: 2, source: s.enemies[0].id, sustained: true, element: "fire" }));
    const p = parity(s);
    expect(get(p.branches[0].state, s.team[0].id).conditions).toEqual([]);
    expect(p.branches[0].openings.every(o => !o.frames.some(f => f.event?.status === "burning" && f.event.kind === "tick"))).toBe(true);
  });
  it("E07/E11 prospective ticks preserve condition order, ward bypass, heal cap and KO", () => {
    const { s } = decision(); const foe = s.enemies[0]; foe.ward = true; foe.hp = 1;
    foe.conditions = [condition("burning", "degrading", { element: "fire" }), condition("mending", "mending")];
    const opening = projectBlendOpenings(s).find(o => o.id === foe.id)!;
    expect(opening.after).toBe(0); expect(opening.frames.filter(f => f.event?.kind === "tick")).toHaveLength(1);
    foe.conditions.reverse();
    expect(projectBlendOpenings(s).find(o => o.id === foe.id)!.after).toBeGreaterThan(0);
    expect(s.enemies[0].hp).toBe(1);
  });
  it("E18 immunity blocks drain while another successful area recipient enables it", () => {
    const { s } = decision([harm({ recipient: "area" }), { key: "heal", type: "restore", support: "restore", recipient: "self", intensity: 20, likelihood: "consistent", requires: "harm" }]);
    s.team[0].hp -= 20;
    s.enemies[0].conditions.push(condition("protected", "guarding", { remaining: Infinity, protection: { type: "harm", mechanism: "impact", degree: "immune" } }));
    expect(parity(s).effects.find(e => e.effect.key === "heal")!.chance).toBe(0);
    s.team[0].moves[0].area = { shape: "line", extent: "small", anchor: "target" };
    s.enemies.push({ ...structuredClone(s.enemies[0]), id: "B", conditions: [] });
    expect(parity(s).effects.find(e => e.effect.key === "heal")!.chance).toBe(1);
  });
  it.each([false, true])("E02 zero-damage displacement prerequisite and charge cancel, immunity=%s", immune => {
    const { s } = decision([{ key: "pull", type: "displace", support: "displace", recipient: "target", likelihood: "occasional", intensity: 1 },
      { key: "return", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 10, requires: "pull" }]);
    const foe = s.enemies[0]; foe.charge = s.team[0].id; foe.chargeMove = 0;
    if (immune) foe.conditions.push(condition("protected", "guarding", { remaining: Infinity, protection: { type: "displace", degree: "immune" } }));
    const p = parity(s), next = get(p.branches[0].state, foe.id);
    expect(next.hp).toBe(foe.hp);
    expect(next.charge === null).toBe(!immune);
    expect(p.effects.find(e => e.effect.key === "return")!.chance).toBe(immune ? 0 : 1);
  });
  it.each(["small", "medium", "large"] as const)("E17 mixed direct/area row closure %s", extent => {
    const { s } = decision([harm(), harm({ key: "area", recipient: "area", intensity: 20 })]);
    s.team[0].moves[0].area = { shape: "line", extent, anchor: "target" };
    s.enemies.push({ ...structuredClone(s.enemies[0]), id: "dead", hp: 0 }, { ...structuredClone(s.enemies[0]), id: "C" });
    const p = parity(s), r = p.branches[0].recipients;
    expect(r.find(r => r.id === "dead")?.loss).toBe(0);
    expect(r.find(r => r.id === "C")!.loss).toBeGreaterThan(0);
    expect(r.find(r => r.id === s.enemies[0].id)!.loss).toBeGreaterThan(r.find(r => r.id === "C")!.loss);
  });
  it("E17/E18 mixed support aim never harms an ally; self effects remain", () => {
    const { s } = decision([harm(), { key: "heal", type: "restore", support: "restore", recipient: "target", likelihood: "consistent", intensity: 100 }, status("shielded", "guarding", { recipient: "self" })]);
    const friend = { ...structuredClone(s.team[0]), id: "friend", hp: 1 }; s.team.push(friend);
    const p = parity(s, 0, friend.id);
    expect(p.branches[0].recipients.find(r => r.id === friend.id)!.loss).toBe(0);
    expect(get(p.branches[0].state, friend.id).hp).toBe(11);
    expect(p.effects.find(e => e.effect.key === "harm")!.chance).toBe(0);
    expect(get(p.branches[0].state, s.team[0].id).conditions.some(c => c.status === "shielded")).toBe(true);
  });
  it.each(["contact", "harmed", "ally-harmed"] as const)("E16 exact %s reply vector", trigger => {
    const { s } = decision(); s.team[0].moves[0].range = "contact";
    const owner = trigger === "ally-harmed" ? { ...structuredClone(s.enemies[0]), id: "observer" } : s.enemies[0];
    if (trigger === "ally-harmed") s.enemies.push(owner);
    owner.passives = [reply([harm()], { trigger }), reply([harm()], { key: "second", trigger })]; owner.passiveCooldowns = [0,0];
    const p = parity(s);
    expect(p.branches[0].frames.filter(f => f.event?.kind === "react")).toHaveLength(1);
  });
  it("C07 failed signature reply spends once and keeps its exact effective odds", () => {
    const { s } = decision(); const foe = s.enemies[0];
    foe.passives = [reply([status("stunned", "shock", { likelihood: "occasional" })], { signature: true })]; foe.passiveCooldowns = [0];
    const p = parity(s);
    expect(p.effects.find(e => e.effect.status === "stunned")!.chance).toBeCloseTo(.4);
    for (const b of p.branches) expect(get(b.state, foe.id).passiveSignatureSpent).toEqual([true]);
    foe.passiveSignatureSpent = [true];
    expect(parity(s).branches[0].frames.some(f => f.event?.kind === "react")).toBe(false);
  });
  it("E20 fallback recoil and mutual fall use exact loss and defeat precedence", () => {
    const { s } = decision(); s.team[0].moves = []; s.team[0].cooldowns = []; s.team[0].hp = 2; s.enemies[0].hp = 1;
    const p = parity(s, -1);
    expect(p.branches[0].state.phase).toBe("lost");
    expect(p.branches[0].recipients.find(r => r.id === s.team[0].id)!.loss).toBe(2);
  });
  it("P01 actual loss and gain remain separate when a heal precedes a reply", () => {
    const { s } = decision([harm(), { key: "heal", type: "restore", support: "restore", recipient: "self", likelihood: "consistent", intensity: 10 }]);
    s.team[0].hp -= 10; s.enemies[0].passives = [reply()]; s.enemies[0].passiveCooldowns = [0];
    const p = parity(s), actor = p.branches[0].recipients.find(r => r.id === s.team[0].id)!;
    expect(actor.gain).toBe(1); expect(actor.loss).toBeGreaterThan(0); expect(actor.delta).toBe(actor.gain - actor.loss);
  });
  it("P03 conditional declared circuit includes mandatory companion ticks before an enemy", () => {
    const { s } = decision(); const friend = { ...structuredClone(s.team[0]), id: "friend", hp: 1, conditions: [condition("burning", "degrading", { element: "fire" })] };
    s.team.push(friend); s.slots.push({ actorId: friend.id, due: s.time + .05, interval: 5 }); s.tieOrder.push(friend.id);
    const f = projectBlendIntents(s);
    expect(f.intents[0].outcomes.every(o => get(o.state, friend.id).hp === 0)).toBe(true);
  });
  it("P03 future undeclared enemy choice is a frontier, not invented zero harm", () => {
    const { s } = decision(); const first = s.enemies[0]; first.speed = 1000; first.moves[0].preparation = "immediate";
    s.slots[0].due = s.time + .01; s.slots[0].interval = 1000 / 1100;
    const later = { ...structuredClone(first), id: "later", speed: 1 }; s.enemies.push(later); s.tieOrder.push(later.id);
    s.orders[later.id] = { move: 0, target: s.team[0].id }; s.slots.push({ actorId: later.id, due: s.time + 9, interval: 1000/101 });
    const f = projectBlendIntents(s), row = f.intents.find(i => i.actorId === later.id)!;
    expect(row.outcomes.every(o => !o.resolved && o.boundary?.includes("Undeclared"))).toBe(true);
  });
  it("P04 unavailable cells retain exact current HP baseline, concealment and unsupported reasons", () => {
    const { s } = decision(); s.enemies.push({ ...structuredClone(s.enemies[0]), id: "B" });
    s.enemies[0].conditions.push(condition("concealed", "concealment"));
    const p = projectBlendAct(s, { move: 0, target: s.enemies[0].id });
    expect(p.legal).toBe(false); expect(p.reason).toContain("concealed"); expect(p.baseline.every(r => r.before === r.after)).toBe(true);
    s.enemies[1].conditions.push(condition("concealed", "concealment"));
    expect(parity(s).legal).toBe(true);
  });

  it("P03 area prerequisites correlate dependent healing: 16% both, 64% at least one", () => {
    const { s } = decision([status("frightened", "attention", { recipient: "area", likelihood: "occasional" }),
      { key: "heal", type: "restore", support: "restore", recipient: "self", intensity: 10, likelihood: "consistent", requires: "frightened" }]);
    s.team[0].hp -= 10;
    s.team[0].moves[0].area = { shape: "line", extent: "large", anchor: "target" };
    s.enemies.push({ ...structuredClone(s.enemies[0]), id: "B" });
    const p = parity(s);
    expect(p.effects.find(e => e.effect.key === "heal")!.chance).toBeCloseTo(.64);
    expect(p.branches.filter(b => b.state.enemies.every(u => u.conditions.some(c => c.status === "frightened"))).reduce((n,b) => n + b.probability, 0)).toBeCloseTo(.16);
  });
  it("P01 main failed signature still spends action budget and recovery", () => {
    const { s } = decision([status("stunned", "shock", { likelihood: "occasional" })]);
    s.team[0].moves[0].signature = true; s.team[0].moves[0].recovery = "prolonged";
    for (const b of parity(s).branches) { expect(b.state.team[0].signatureSpent).toBe(true); expect(b.state.team[0].cooldowns[0]).toBe(3); }
  });
  it("P01 lethal interleaving cancels a preparation before another decision", () => {
    const { s } = decision(); s.team[0].moves[0].preparation = "brief"; s.team[0].hp = 1;
    s.team.push({ ...structuredClone(s.team[0]), id: "friend", hp: 500 }); s.tieOrder.push("friend");
    s.slots.push({ actorId: "friend", due: s.time + 1, interval: 5 });
    s.enemies[0].moves[0].preparation = "immediate"; s.slots.find(x => x.actorId === s.enemies[0].id)!.due = s.time + .05;
    const p = parity(s);
    expect(p.branches.every(b => b.complete && b.state.active === null)).toBe(true);
    expect(p.effects[0].chance).toBe(0);
    expect(p.branches[0].state.time).toBeCloseTo(s.time + .05);
  });
  it("E03 ward has an explicit next-own-opening expiry boundary", () => {
    const { s } = decision([{ key: "ward", type: "protect", support: "protect", recipient: "self", likelihood: "occasional", intensity: 0 }]);
    const p = parity(s);
    expect(p.effects[0].chance).toBe(1); expect(p.effects[0].duration).toBeNull(); expect(p.effects[0].until).toBe("next-own-opening");
  });
  it("P02 conditional release synchronizes its next slot and explicitly leaves other clocks unknown", () => {
    const { s } = decision([harm(), status("slowed", "tempo", { recipient: "self" })]);
    s.team[0].moves[0].preparation = "prolonged";
    const p = parity(s), release = p.branches[0].release!;
    const actor = release.aims[0].branches[0].recipients.find(r => r.id === s.team[0].id)!;
    expect(actor.dueAfter).toBeGreaterThan(release.releaseAt);
    expect(actor.intervalAfter).toBeCloseTo(1000 / 150);
    expect(release.aims[0].branches[0].recipients.filter(r => r.id !== actor.id).every(r => r.dueAfter === null)).toBe(true);
  });

  it.each([0,1,2])("E19 recent trance and stun at exactly %i own opportunities", recent => {
    for (const name of ["entranced", "stunned"] as const) {
      const { s } = decision([status(name, name === "entranced" ? "attention" : "shock", { likelihood: "occasional" })]);
      if (name === "entranced") s.enemies[0].sinceEntranced = recent; else s.enemies[0].sinceStunned = recent;
      const p = parity(s);
      expect(p.effects[0].chance).toBeCloseTo(recent < 2 ? 0 : .4);
      const expectedRNG = (Math.imul(s.rng, 1664525) + 1013904223) >>> 0;
      expect(p.branches.every(b => b.state.rng === expectedRNG)).toBe(true);
    }
  });

});
