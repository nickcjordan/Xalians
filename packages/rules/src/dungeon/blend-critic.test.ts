import { describe, expect, it } from "vitest";
import { criticSectorOne } from "./fixtures/blend-critic.ts";
import { projectBlendAct, replayBlendBranch } from "./blend-preview.ts";

describe("critic sector-1 regression", () => {
  it("reduces display-equivalent continuations before the 64-outcome cap, preserving every exact path", () => {
    const s = criticSectorOne(),
      before = structuredClone(s);
    expect(s.active!.actorId).toBe("B");
    expect([...s.team, ...s.enemies].map((u) => u.hp)).toEqual([
      38, 19, 46, 53, 8, 9,
    ]);
    const order = { move: 0, target: "M1" };
    const p = projectBlendAct(s, order, { maxBranches: 64 });
    expect(p.branches.length).toBeGreaterThan(64);
    expect(p.displayGroups!.length).toBeLessThanOrEqual(8);
    expect(p.displayGroups!.reduce((n, g) => n + g.probability, 0)).toBeCloseTo(
      1,
      12
    );
    expect(
      p.displayGroups!.flatMap((g) => g.branchIndexes).sort((a, b) => a - b)
    ).toEqual(p.branches.map((_, i) => i));
    const current = projectBlendAct(s, order, {
      maxBranches: 64,
      includeForecast: false,
    });
    expect(current.displayGroups).toEqual(p.displayGroups);
    expect(current.effects).toEqual(p.effects);
    expect(current.branches.map((b) => b.recipients)).toEqual(
      p.branches.map((b) => b.recipients)
    );
    expect(current.branches.every((b) => b.forecast.branchCount === 0)).toBe(
      true
    );
    expect(p.branches.reduce((n, b) => n + b.probability, 0)).toBeCloseTo(
      1,
      12
    );
    for (const b of p.branches)
      for (const path of b.paths) {
        const actual = replayBlendBranch(s, order, path.choices);
        expect(actual.state).toEqual(b.state);
        expect(actual.frames).toEqual(b.frames);
      }
    expect(s).toEqual(before);
  }, 30000);
});
