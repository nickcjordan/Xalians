// scratch probe (untracked): how much the element chart weighs in battle
import { runSimulationRaw } from './expeditionSimulator.ts';
for (const seed of [7, 13]) {
	const results = runSimulationRaw({ matches: 500, seed });
	const dist: Record<string, number> = {};
	let blows = 0, edgeWorlds = 0, edgeWon = 0;
	for (const r of results as any[]) {
		const sideOf: Record<string, string> = {};
		for (const s of r.sendRecords || []) sideOf[s.recordId] = s.side;
		const win: Record<string, string | null> = {};
		for (const x of r.siteRecords || []) win[x.siteId] = x.winner;
		const edge: Record<string, { A: number; B: number }> = {};
		for (const e of r.finalState?.resolutionLog || []) {
			if (e.type !== 'attack' || !(e.power > 0)) continue;
			blows++;
			const m = typeof e.matchup === 'number' ? e.matchup : 1;
			dist[String(m)] = (dist[String(m)] || 0) + 1;
			const side = sideOf[e.recordId];
			if (!side) continue;
			const k = e.site; edge[k] = edge[k] || { A: 0, B: 0 };
			edge[k][side as 'A' | 'B'] += Math.log2(Math.max(0.25, m));
		}
		for (const [site, v] of Object.entries(edge)) {
			if (v.A === v.B || win[site] == null) continue;
			edgeWorlds++;
			const better = v.A > v.B ? 'A' : 'B';
			if (win[site] === better) edgeWon++;
		}
	}
	const pct = (n: number) => (100 * n / blows).toFixed(1);
	console.log(`seed ${seed}: blows by chart ${Object.entries(dist).sort((a, b) => Number(a[0]) - Number(b[0])).map(([k, v]) => `x${k} ${pct(v)}%`).join(', ')} | worlds where one side had the element edge: that side won ${(100 * edgeWon / edgeWorlds).toFixed(1)}% (n=${edgeWorlds})`);
}
