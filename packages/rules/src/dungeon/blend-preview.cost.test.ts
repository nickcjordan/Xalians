import { describe, expect, it } from "vitest";
import { writeFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { advanceBlend, createBlendRun, seatBlendEncounter } from "./blend.ts";
import { projectBlendAct, projectBlendGrid, ProjectionLimitError } from "./blend-preview.ts";
import { harm, move, status, table } from "./fixtures/act-cases.ts";

function stress() {
  const { state, actor, foe } = table();
  state.team.push(...["friend-1", "friend-2", "friend-3"].map(id => ({ ...structuredClone(actor), id })));
  state.enemies.push(...["B", "C"].map(id => ({ ...structuredClone(foe), id })));
  // Nine independent rolls per aim, across four move keys and three recipients.
  actor.moves = [0,1,2,3].map(i => move([
    status("frightened", "attention", { likelihood: "occasional", recipient: "area" }),
    status("slowed", "tempo", { likelihood: "occasional", recipient: "area" }),
    status("blinded", "senses", { likelihood: "likely", recipient: "area" }),
  ], { key: `stress-${i}`, preparation: "immediate", area: { shape: "sweep", extent: "large", anchor: "target" } }));
  actor.cooldowns = [0,0,0,0];
  for (const u of [...state.team, ...state.enemies]) { u.hp = u.max = 500; u.passives = []; u.passiveCooldowns = []; }
  for (const enemy of state.enemies) enemy.moves = [move([harm({ intensity: 10 })], { preparation: "immediate" })];
  return advanceBlend(seatBlendEncounter(state)).state;
}
function measure(s: ReturnType<typeof createBlendRun>, repetitions: number) {
  const times: number[] = []; let grid!: ReturnType<typeof projectBlendGrid>;
  for (let i = 0; i < repetitions; i++) { const start = performance.now(); grid = projectBlendGrid(s); times.push(performance.now() - start); }
  const legal = grid.cells.filter(c => c.legal);
  return { timesMs: times.map(n => +n.toFixed(3)), cells: grid.cells.length, legalCells: legal.length,
    immediatePaths: legal.reduce((n,c) => n + c.branches.reduce((n,b) => n + b.paths.length, 0), 0),
    maximumCellPaths: Math.max(...legal.map(c => c.branches.reduce((n,b) => n + b.paths.length, 0))),
    conditionalForecastPaths: legal.reduce((n,c) => n + c.branches.reduce((n,b) => n + b.forecast.branchCount, 0), 0),
    mergedBranches: legal.reduce((n,c) => n + c.branches.length, 0) };
}
describe("projection cost and exact resource guard", () => {
  it("profiles the complete typical grid and a nine-roll-per-aim stress grid", () => {
    projectBlendGrid(createBlendRun(1));
    const typical = measure(createBlendRun(1), 5), worstConstructed = measure(stress(), 1);
    expect(worstConstructed.maximumCellPaths).toBe(512);
    expect(worstConstructed.immediatePaths).toBe(6147);
    const report = { node: process.version, typical, worstConstructed };
    process.stdout.write(`BLEND_PROJECTION_COST ${JSON.stringify(report)}\n`);
    if (process.env.BLEND_COST_OUTPUT) writeFileSync(process.env.BLEND_COST_OUTPUT, JSON.stringify(report, null, 2) + "\n");
  }, 120000);
  it("never samples, drops branches or returns a partial cell when a caller supplies a cap", () => {
    const s = stress(), before = structuredClone(s);
    expect(() => projectBlendAct(s, { move: 0, target: s.enemies[0].id }, { maxBranches: 64 })).toThrow(ProjectionLimitError);
    expect(s).toEqual(before);
  });
});
