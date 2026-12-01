// node apps/web/scripts/runNode.cjs packages/rules/src/dungeon/devtools/powerworksBlend.ts <output-directory> [count]
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { BLEND_SQUAD, playBlendRun, greedyBlendPolicy } from "../blend.ts";
import { unitIds } from "../index.ts";

const output = process.argv[2];
if (!output) throw new Error("Supply an explicit diagnostic output directory.");
const count = Number(process.argv[3] ?? 200);
if (!Number.isInteger(count) || count < 1) throw new Error("Run count must be a positive integer.");
const ids = unitIds(BLEND_SQUAD.map(([species]) => species));
const totals = { won: 0, lost: 0, retreated: 0, started: 0, released: 0, broken: 0, enemyRedirects: 0, enemyExecutions: 0, stalledWindows: 0, forcedRetreats: 0 };
const rooms = Array.from({ length: 4 }, (_, room) => ({ room, runs: 0, opportunities: {} as Record<string, number> }));
const runs = [];
for (let seed = 1; seed <= count; seed++) {
  const s = playBlendRun(seed, greedyBlendPolicy);
  if (s.phase !== "won" && s.phase !== "lost" && s.phase !== "retreated") throw new Error(`Unfinished seed ${seed}.`);
  totals[s.phase]++;
  totals.started += s.stats.charges.started; totals.released += s.stats.charges.released; totals.broken += s.stats.charges.broken;
  const enemyRedirects = s.trace.filter(e => e.kind === "redirect" && !ids.includes(e.actorId ?? "")).length;
  const enemyExecutions = s.trace.filter(e => e.kind === "execution" && !ids.includes(e.actorId ?? "")).length;
  totals.enemyRedirects += enemyRedirects; totals.enemyExecutions += enemyExecutions;
  totals.stalledWindows += s.stats.stalledWindows;
  if (s.ended === "outlasted") totals.forcedRetreats++;
  for (const encounter of s.stats.encounters) {
    const room = rooms[encounter.room]; room.runs++;
    for (const [id, n] of Object.entries(encounter.opportunities)) room.opportunities[id] = (room.opportunities[id] ?? 0) + n;
  }
  runs.push({ seed, ending: s.phase, xp: s.xp, stats: s.stats, enemyRedirects, enemyExecutions });
  if (seed % 25 === 0) process.stdout.write(`Completed ${seed}/${count} blend runs\n`);
}
const rate = (n: number) => `${(100 * n / count).toFixed(1)}%`;
const report = [
  "# Powerworks blend pass 3 driver", "", `Seeds: 1 through ${count}. Policy: greedyBlendPolicy. Pinned pass-1 squad, original classic four-room facility, automatic camp revival and continuation.`, "",
  "The policy ranks capped direct harm, halves charge-start value, and subtracts fallback recoil. It does not project reactions, status value or future choices. These are diagnostics, not balance targets.", "",
  `- Win: ${totals.won}/${count} (${rate(totals.won)}).`,
  `- Retreat: ${totals.retreated}/${count} (${rate(totals.retreated)}).`,
  `- Defeat: ${totals.lost}/${count} (${rate(totals.lost)}).`,
  `- Charges: ${totals.started} started, ${totals.released} released, ${totals.broken} broken by living-target interruption. Defeat prunes charges without a broken event.`,
  `- Enemy intent redirects: ${totals.enemyRedirects} across ${totals.enemyExecutions} enemy executions (${totals.enemyExecutions ? (100 * totals.enemyRedirects / totals.enemyExecutions).toFixed(2) : "0.00"}%). Disorientation is separately traced as stumble, not a repick.`,
  `- Stalled 10-unit windows: ${totals.stalledWindows}; forced retreats: ${totals.forcedRetreats}.`, "",
  "## Opportunities per creature per encounter", "",
  "Counts include the opening opportunity even when lost to control or ticks. Means divide by runs reaching the room, including zero opportunities for fallen companions. Encounter duration, casualties, and preparation affect counts; the equal-duration D01 fixture separately proves fast actors repeat more often.", "",
  "| Room | Runs | Creature | Base speed | Total opportunities | Mean |", "|---|---:|---|---:|---:|---:|",
];
const speeds = [13, 47, 61, 55];
for (const room of rooms) for (let i = 0; i < ids.length; i++) report.push(`| ${room.room + 1} | ${room.runs} | ${BLEND_SQUAD[i][0]} | ${speeds[i]} | ${room.opportunities[ids[i]] ?? 0} | ${((room.opportunities[ids[i]] ?? 0) / (room.runs || 1)).toFixed(3)} |`);
report.push("", "Enemy opportunities (means per reached encounter):", "", "| Room | Enemy ID | Total | Mean |", "|---|---|---:|---:|");
for (const room of rooms) for (const [id, n] of Object.entries(room.opportunities)) if (!ids.includes(id)) report.push(`| ${room.room + 1} | ${id} | ${n} | ${(n / room.runs).toFixed(3)} |`);
report.push("", "Reproduce:", "", "```text", `node apps/web/scripts/runNode.cjs packages/rules/src/dungeon/devtools/powerworksBlend.ts ${resolve(output)} ${count}`, "```", "", "Per-seed results and encounter counters: driver-results.json.", "");
mkdirSync(output, { recursive: true });
writeFileSync(join(output, "driver-results.json"), JSON.stringify({ count, totals, rooms, runs }, null, 2) + "\n");
writeFileSync(join(output, "driver-report.md"), report.join("\n"));
process.stdout.write(JSON.stringify(totals) + "\n");
