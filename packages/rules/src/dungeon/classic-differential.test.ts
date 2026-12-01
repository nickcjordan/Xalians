import { describe, expect, it } from "vitest";
import baseline from "./fixtures/classic-baseline.json";
import { classicRuns } from "./fixtures/classic-runs.ts";

describe("B01-classic-differential", () => {
  it("retains complete states, frames/logs, RNG, projections and replay saves from origin/main", () => {
    const actual = classicRuns();
    expect(actual).toEqual(baseline.outputs);
    for (const kind of ["charge", "bind", "react", "area", "displace", "lost", "tick"])
      expect(actual.coverage[kind], kind).toBeGreaterThan(0);
  }, 120_000);
});
