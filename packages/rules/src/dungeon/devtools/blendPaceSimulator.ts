/** Measures the actual shipped pace rules, with the study's unchanged lookahead policy.
 * node apps/web/scripts/runNode.cjs packages/rules/src/dungeon/devtools/blendPaceSimulator.ts --pace=challenge --runs=20 --seed=1001 --out=<file>
 */
import { writeFileSync } from "node:fs";
import { isBlendPace } from "../blend.ts";
import { simulateRun } from "./blendSimulator.ts";
const arg = (key: string, fallback: string) => process.argv.find(a => a.startsWith(`--${key}=`))?.slice(key.length + 3) ?? fallback;
const pace = arg("pace", "standard"), count = Number(arg("runs", "20")), seed = Number(arg("seed", "1001"));
if (!isBlendPace(pace) || !Number.isInteger(count) || count < 1 || !Number.isInteger(seed)) throw new Error("Invalid pace measurement arguments.");
const runs = Array.from({ length: count }, (_, i) => simulateRun(seed + i, "lookahead", "baseline", false, { pace }));
const summary = { pace, count, decisions: runs.reduce((n, r) => n + r.decisions, 0) / count,
  wins: runs.filter(r => r.end === "won").length, winPercent: 100 * runs.filter(r => r.end === "won").length / count };
writeFileSync(arg("out", "pace-results.json"), JSON.stringify({ summary, runs }, null, 2) + "\n");
console.log(JSON.stringify(summary));
