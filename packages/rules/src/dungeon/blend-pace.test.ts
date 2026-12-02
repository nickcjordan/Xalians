import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import { createBlendRun, advanceBlendBattle, blendCommand, greedyBlendPolicy, type BlendCommand, type BlendRun } from "./blend.ts";
import { criticSectorOne } from "./fixtures/blend-critic.ts";
import baseline from "./fixtures/blend-standard.json";
import { createLengthRun, lengthCamp, LENGTH_PACKAGES, measureLength } from "./devtools/blendLength.ts";
import { simulateRun } from "./devtools/blendSimulator.ts";

const hash = (value: unknown) => createHash("sha256").update(JSON.stringify(value, (_key, v) =>
  typeof v === "number" && !Number.isFinite(v) ? { $number: String(v) } : v)).digest("hex");
const compact = (s: BlendRun) => { s.log = []; s.trace = []; return s; };
const comparable = (s: BlendRun) => { const { pace, ...rest } = s; return rest; };

describe("blend run pace", () => {
  it("replays pre-pass-8 Standard seeds with byte-identical states and observed frames", () => {
    for (const { seed, commands, hashes } of baseline.runs) {
      let s = createBlendRun(seed, { pace: "standard" });
      expect(hash(s)).toBe(hashes[0]);
      expect(createBlendRun(seed)).toEqual(s);
      for (const [i, action] of commands.entries()) {
        const result = blendCommand(s, action as BlendCommand, true);
        expect(hash(result), `seed ${seed}, command ${i}`).toBe(hashes[i + 1]);
        s = result.state;
      }
      expect(["won", "lost"]).toContain(s.phase);
    }
    const critic = criticSectorOne();
    expect(hash(critic)).toBe(baseline.critic.initial);
    expect(hash(blendCommand(critic, baseline.critic.command as BlendCommand, true))).toBe(baseline.critic.result);
  });
  it.each([
    ["challenge", "swarm-and-bind"], ["quick", "cannon-compact"],
  ] as const)("keeps every %s decision identical to its measured preset", (pace, preset) => {
    const fixture = LENGTH_PACKAGES[preset];
    for (const seed of [1, 7, 19, 1001]) {
      let live = compact(createBlendRun(seed, { pace })), study = compact(createLengthRun(seed, fixture));
      let decisions = 0;
      while (true) {
        expect(comparable(live)).toEqual(study);
        if (!["planning", "camp"].includes(live.phase)) break;
        if (live.phase === "camp") {
          const fallen = live.team.find(u => u.hp <= 0);
          if (fallen && live.revival) live = blendCommand(live, { kind: "revive", id: fallen.id }).state;
          live = compact(blendCommand(live, { kind: "continue" }).state);
          study = compact(lengthCamp(study, fixture));
        } else {
          const action = { kind: "act" as const, opportunity: live.active!.opportunity, order: greedyBlendPolicy(live) };
          live = compact(blendCommand(live, action).state);
          study = compact(blendCommand(study, action).state);
          expect(++decisions).toBeLessThan(3000);
        }
      }
    }
  });
  it.each([
    ["challenge", "swarm-and-bind"], ["quick", "cannon-compact"],
  ] as const)("matches %s preset lookahead runs with shipped rules", (pace, preset) => {
    for (const seed of [1001, 1002]) {
      const study = measureLength(seed, "lookahead", LENGTH_PACKAGES[preset]);
      const live = simulateRun(seed, "lookahead", "baseline", false, { pace });
      expect([live.end, live.decisions, live.hp]).toEqual([study.end, study.decisions, study.hp]);
      for (const [key, move] of Object.entries(study.moves))
        expect([live.moves[key].chosen, live.moves[key].available]).toEqual([move.chosen, move.legal]);
    }
  }, 180000);
  it.each(["challenge", "quick"] as const)("scales %s recovery once and keeps the squad fixed across sectors", pace => {
    let s = createBlendRun(7, { pace });
    const team = structuredClone(s.team);
    for (let room = 1; room <= 3; room++) {
      s.phase = "camp"; s.enemies.forEach(u => { u.hp = 0; });
      s.team.forEach(u => { u.hp = 1; });
      const next = advanceBlendBattle(s);
      s = blendCommand(s, { kind: "continue" }).state;
      expect(s.pace).toBe(pace);
      expect(Object.fromEntries(s.team.map(u => [u.id, [u.max, u.moves]]))).toEqual(Object.fromEntries(team.map(u => [u.id, [u.max, u.moves]])));
      if (room === 3) {
        expect(next.team.every(u => u.hp === (pace === "challenge" ? 6 : 5.9))).toBe(true);
        expect(s.log).toContain(`Recovery station: +${pace === "challenge" ? 5 : 4.9} HP to standing squad members.`);
      }
    }
  });
});
