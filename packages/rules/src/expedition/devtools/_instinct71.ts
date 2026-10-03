// scratch probe (untracked): who picks targets how, and how often there is a choice to make
import { buildRosters } from '../roster.ts';
import { roleOf, conductOf } from '../creatureOnTable.ts';
import { instinctLaneOf } from '../expeditionInterpretation.ts';
import { runSimulationRaw } from './expeditionSimulator.ts';
const seen = new Set<string>();
const lanes: Record<string, number> = {};
const lines: Record<string, number> = {};
let strikers = 0;
for (let i = 0; i < 40; i++) {
	const { rosterA, rosterB } = buildRosters(`in${i}`);
	for (const r of [...rosterA, ...rosterB] as any[]) {
		if (seen.has(r.id)) continue; seen.add(r.id);
		if (roleOf(r) !== 'strike') continue;
		strikers++;
		const lane = instinctLaneOf(r);
		lanes[lane] = (lanes[lane] || 0) + 1;
		if (lane === 'conduct') { const c = conductOf(r).attacking; lines[c] = (lines[c] || 0) + 1; }
	}
}
const pct = (n: number) => `${(100 * n / strikers).toFixed(1)}%`;
console.log('strikers', strikers, 'lanes', Object.fromEntries(Object.entries(lanes).map(([k, v]) => [k, pct(v)])));
console.log('conduct lines (middle lane)', Object.fromEntries(Object.entries(lines).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, pct(v)])));
for (const seed of [7, 13]) {
	const results = runSimulationRaw({ matches: 300, seed });
	let strikes = 0, choice = 0;
	for (const r of results as any[]) {
		const sends = r.sendRecords || [];
		for (const s of sends) {
			if (s.role !== 'strike') continue;
			strikes++;
			const foes = sends.filter((o: any) => o.frameIndex === s.frameIndex && o.site === s.site && o.side !== s.side).length;
			if (foes >= 2) choice++;
		}
	}
	console.log(`seed ${seed}: strike sends facing 2+ rivals at their world ${(100 * choice / strikes).toFixed(1)}%`);
}
