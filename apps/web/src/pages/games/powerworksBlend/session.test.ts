import { describe, expect, it } from "vitest";
import { blendCommand, greedyBlendPolicy } from "@xalians/rules/dungeon/blend";
import {
  freshSession,
  applyCommand,
  saveSession,
  restoreSession,
  claim,
  encode,
} from "./session";

describe("blend local replay and Record", () => {
  it("restores exact open decisions, charge states, camp, revive and endings with permanent conditions", () => {
    let s = freshSession(1),
      checkpoints = 0;
    while (s.run.phase === "planning" || s.run.phase === "camp") {
      const command =
        s.run.phase === "camp"
          ? s.run.team.some((u) => u.hp <= 0) && s.run.revival
            ? {
                kind: "revive" as const,
                id: s.run.team.find((u) => u.hp <= 0)!.id,
              }
            : { kind: "continue" as const }
          : {
              kind: "act" as const,
              opportunity: s.run.active!.opportunity,
              order: greedyBlendPolicy(s.run),
            };
      s = applyCommand(s, command).session;
      if (checkpoints++ % 7 === 0 || s.run.phase !== "planning")
        expect(restoreSession(saveSession(s))).toEqual(s);
      expect(new Set(s.record.map((r) => r.id)).size).toBe(s.record.length);
    }
    expect(["won", "lost"]).toContain(s.run.phase);
    expect(checkpoints).toBeGreaterThan(10);
  });
  it("rejects incompatible, stale and edited command histories", () => {
    const s = freshSession(1),
      data = JSON.parse(saveSession(s));
    expect(() =>
      restoreSession(JSON.stringify({ ...data, version: 99 }))
    ).toThrow();
    expect(() =>
      restoreSession(
        JSON.stringify({
          ...data,
          commands: [{ kind: "act", opportunity: 99, order: null }],
        })
      )
    ).toThrow();
    expect(() =>
      restoreSession(JSON.stringify({ ...data, fingerprint: "tampered" }))
    ).toThrow();
  });
  it("roll observation preserves every engine state, RNG and event across a whole run", () => {
    let s = freshSession(1),
      rolls = 0;
    while (s.run.phase === "planning" || s.run.phase === "camp") {
      const command =
        s.run.phase === "camp"
          ? { kind: "continue" as const }
          : {
              kind: "act" as const,
              opportunity: s.run.active!.opportunity,
              order: greedyBlendPolicy(s.run),
            };
      const plain = blendCommand(s.run, command),
        observed = blendCommand(s.run, command, true);
      expect(encode(observed.state)).toBe(encode(plain.state));
      expect(observed.frames.map(({ roll, rail, ...f }) => f)).toEqual(
        plain.frames
      );
      for (const f of observed.frames)
        if (f.roll) {
          rolls++;
          expect(f.roll.roll).toBeGreaterThanOrEqual(0);
          expect(f.roll.roll).toBeLessThan(100);
          if (f.roll.roll >= f.roll.chance) expect(f.roll.applied).toBe(false);
        }
      s = applyCommand(s, command).session;
    }
    expect(rolls).toBeGreaterThan(0);
  });
  it("claims a completion once, preserving legitimate repeated sentences", () => {
    const s = applyCommand(freshSession(), {
      kind: "act",
      opportunity: freshSession().run.active!.opportunity,
      order: null,
    }).session;
    const pending = { current: s as typeof s | null };
    expect(claim(pending)).toBe(s);
    expect(claim(pending)).toBeNull();
  });
});
