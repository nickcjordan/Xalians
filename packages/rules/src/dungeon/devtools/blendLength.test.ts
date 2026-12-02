import { describe, expect, it } from "vitest";
import { createBlendRun } from "../blend.ts";
import { MACHINE_HP_FACTOR } from "../levers.ts";
import { lookaheadRanking, simulateRun } from "./blendSimulator.ts";
import { createLengthRun, lengthCamp, lengthRanking, lengthPositionValue, measureLength, validateFixture } from "./blendLength.ts";

describe("blend length fixtures", () => {
  it("reproduces the shipped initial state and reference policy without levers", () => {
    const f = { name: "baseline" }, s = createLengthRun(7, f);
    expect(s).toEqual(createBlendRun(7));
    expect(lengthRanking(s, f)).toEqual(lookaheadRanking(s));
    for (const policy of ["greedy", "random", "lookahead"] as const) {
      const actual = measureLength(7, policy, f), prior = simulateRun(7, policy, "baseline", false);
      expect([actual.end, actual.decisions, actual.hp]).toEqual([prior.end, prior.decisions, prior.hp]);
    }
  }, 120000);
  it("keeps scaling and squad move edits across a skipped sector and heals proportionally", () => {
    const f = { name: "short", rooms: [0, 2, 3], hp: 0.6, enemyHP: 1.2, slow: 1, signatures: false };
    let s = createLengthRun(11, f);
    const team = structuredClone(s.team);
    s.phase = "camp"; s.enemies.forEach(u => u.hp = 0);
    s = lengthCamp(s, f);
    expect(s.room).toBe(2);
    for (const u of s.team) {
      const prior = team.find(t => t.id === u.id)!;
      expect(u.max).toBe(prior.max);
      expect(u.moves).toEqual(prior.moves);
    }
    expect(s.enemies.find(u => u.id === "V3")!.max).toBe(Math.round(Math.round(48 * MACHINE_HP_FACTOR) * 0.6 * 1.2));
    s.phase = "camp"; s.enemies.forEach(u => u.hp = 0);
    s.team.forEach(u => { u.hp = u.max / 4; });
    const before = structuredClone(s);
    s = lengthCamp(s, f);
    expect(s.room).toBe(3);
    for (const u of s.team) {
      const prior = before.team.find(t => t.id === u.id)!;
      expect(u.max).toBe(prior.max);
      expect(u.hp).toBeCloseTo(Math.min(u.max, prior.hp + 6));
    }
    expect(before.room).toBe(2);
  });
  it("removes selected enemies before seating intents and leaves all four squad moves", () => {
    const s = createLengthRun(5, { name: "sparse", remove: ["M2"] });
    expect(s.enemies.map(u => u.id)).toEqual(["M1"]);
    expect(Object.keys(s.orders)).not.toContain("M2");
    expect(s.team.every(u => u.moves.length === 4)).toBe(true);
  });
  it("can release one species signature while preserving the other encounter budgets", () => {
    const baseline = createLengthRun(7, { name: "baseline" });
    const s = createLengthRun(7, { name: "swarm", repeatSignatures: ["vespersyn"] });
    for (const u of s.team) {
      const expected = structuredClone(baseline.team.find(t => t.id === u.id)!.moves);
      if (u.species === "vespersyn") expected.forEach(m => { m.signature = false; });
      expect(u.moves).toEqual(expected);
    }
  });
  it("limits reliability relief to Voltish Binding Lash", () => {
    const baseline = createLengthRun(7, { name: "baseline" });
    const s = createLengthRun(7, { name: "bind", reliableBind: true });
    for (const u of s.team) {
      const expected = structuredClone(baseline.team.find(t => t.id === u.id)!.moves);
      if (u.species === "voltish") expected[1].effects.filter(e => e.support === "bind").forEach(e => { e.likelihood = "likely"; });
      expect(u.moves).toEqual(expected);
    }
  });
  it("rejects a missing final boss, duplicate or unordered rooms and invalid factors", () => {
    for (const f of [{ rooms: [0, 2] }, { rooms: [0, 0, 3] }, { rooms: [2, 1, 3] }, { hp: 0 }])
      expect(() => validateFixture({ name: "invalid", ...f })).toThrow();
  });
  it("counts only played rooms as evaluator progress", () => {
    const s = createBlendRun(7), f = { name: "short", rooms: [0, 2, 3] };
    const first = lengthPositionValue(s, f);
    s.room = 2;
    expect(lengthPositionValue(s, f) - first).toBe(300);
    s.phase = "camp";
    expect(lengthPositionValue(s, f) - first).toBe(600);
    s.phase = "won";
    expect(lengthPositionValue(s, f)).toBe(10000);
  });
  it("replans whole fixture runs deterministically with interruption disabled", () => {
    const f = { name: "impact", rooms: [0, 2, 3], hp: 0.6, impactOnly: true };
    const result = measureLength(19, "greedy", f);
    expect(measureLength(19, "greedy", f)).toEqual(result);
    expect(result.mismatches).toBe(0);
    expect(result.pullBreaks).toBe(0);
    expect(Object.keys(result.moves)).toHaveLength(16);
  });
});
