// scratch probe (untracked): does a striker's instinct lane change how often its world is won?
import { runSimulationRaw } from './expeditionSimulator.ts';
import { instinctLaneOf } from '../expeditionInterpretation.ts';
const rules = process.env.RULES ? Object.fromEntries(process.env.RULES.split(';').map((kv) => { const [k, v] = kv.split('='); return [k, isNaN(Number(v)) ? v : Number(v)]; })) : null;
for (const seed of [7, 13]) {
	const results = runSimulationRaw({ matches: 500, seed, rules: rules as any });
	const by: Record<string, { n: number; won: number; choice: number; choiceWon: number; downs: number }> = {};
	for (const r of results as any[]) {
		const win: Record<string, string | null> = {};
		for (const x of r.siteRecords || []) win[`${x.frameIndex}:${x.siteId}`] = x.winner;
		const downsBy: Record<string, number> = {};
		for (const e of r.finalState?.resolutionLog || []) if (e.type === 'attack' && e.outcome === 'downed') downsBy[e.recordId] = (downsBy[e.recordId] || 0) + 1;
		const sends = r.sendRecords || [];
		for (const s of sends) {
			if (s.role !== 'strike') continue;
			const lane = instinctLaneOf(s.record);
			const b = (by[lane] = by[lane] || { n: 0, won: 0, choice: 0, choiceWon: 0, downs: 0 });
			const w = win[`${s.frameIndex}:${s.site}`];
			const foes = sends.filter((o: any) => o.frameIndex === s.frameIndex && o.site === s.site && o.side !== s.side).length;
			b.n++; if (w === s.side) b.won++;
			if (foes >= 2) { b.choice++; if (w === s.side) b.choiceWon++; }
			b.downs += downsBy[s.recordId] ? 1 : 0;
		}
	}
	const line = Object.entries(by).map(([k, b]) => `${k}: kept ${(100 * b.won / b.n).toFixed(1)} (n=${b.n}), with a choice ${(100 * b.choiceWon / Math.max(1, b.choice)).toFixed(1)} (n=${b.choice}), downed something ${(100 * b.downs / b.n).toFixed(1)}%`).join(' | ');
	console.log(`${process.env.LABEL || ''} s${seed}: ${line}`);
}
