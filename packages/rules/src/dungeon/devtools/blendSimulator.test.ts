import { describe, expect, it } from "vitest";
import {
  POLICIES,
  camp,
  certifySeededLoss,
  choices,
  createExperimentRun,
  simulateRun,
} from "./blendSimulator.ts";
import { createBlendRun, playBlendRun } from "../blend.ts";

describe("blend balance simulator", () => {
  for (const policy of POLICIES)
    it(`${policy} completes seeded whole runs deterministically`, () => {
      const a = [3, 17].map((seed) =>
        simulateRun(seed, policy, "baseline", false)
      );
      expect(
        [3, 17].map((seed) => simulateRun(seed, policy, "baseline", false))
      ).toEqual(a);
      expect(a.every((r) => ["won", "lost", "retreated"].includes(r.end))).toBe(
        true
      );
      expect(
        a.every((r) => Object.keys(r.moves).length === 16 && r.decisions > 0)
      ).toBe(true);
    }, 120000);
  it("reuses the blend driver's greedy result and includes Pass", () => {
    const result = simulateRun(7, "greedy", "baseline", true),
      existing = playBlendRun(7);
    expect(simulateRun(7, "greedy", "baseline", true)).toEqual(result);
    expect(result.gaps.length).toBeGreaterThan(0);
    expect(result.end).toBe(existing.phase);
    expect(result.hp).toBe(existing.team.reduce((n, u) => n + u.hp, 0));
    expect(choices(createBlendRun(7))).toContain(null);
  }, 120000);
  it("reports an exhausted loss proof as unknown", () => {
    expect(certifySeededLoss(createBlendRun(7), 1, 1).result).toBe("unknown");
  });
  it("seats control ablations before choosing usable enemy intents", () => {
    const state = createExperimentRun(7, "no-control");
    for (const u of [...state.team, ...state.enemies])
      for (const m of [...u.moves, ...u.passives])
        for (const e of m.effects)
          if (
            ["frightened", "slowed", "stunned"].includes(e.status ?? "") ||
            e.type === "displace"
          )
            expect(e.support).toBe("unsupported");
    expect(simulateRun(7, "greedy", "no-control", false).end).toMatch(
      /won|lost|retreated/
    );
  });
  it("applies a squad damage buff once across sectors", () => {
    let state = createExperimentRun(7, "buff-bioflim-1");
    const intensity = state.team
      .find((u) => u.species === "bioflim")!
      .moves[1].effects.map((e) => e.intensity);
    const original = createBlendRun(7)
      .team.find((u) => u.species === "bioflim")!
      .moves[1].effects.find((e) => e.support === "harm")!;
    expect(
      state.team
        .find((u) => u.species === "bioflim")!
        .moves[1].effects.find((e) => e.support === "harm")!.intensity
    ).toBe(original.intensity * 1.25);
    state.phase = "camp";
    state.enemies.forEach((u) => (u.hp = 0));
    state = camp(state, "buff-bioflim-1");
    expect(
      state.team
        .find((u) => u.species === "bioflim")!
        .moves[1].effects.map((e) => e.intensity)
    ).toEqual(intensity);
  });
});
