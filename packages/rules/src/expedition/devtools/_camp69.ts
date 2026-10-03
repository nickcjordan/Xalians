// scratch probe (untracked): share of a round's worlds won, by the role of each send
import { runSimulationRaw } from './expeditionSimulator.ts';
const N = Number(process.env.N || 300);
for (const seed of [7, 13]) {
	const results = runSimulationRaw({ matches: N, seed });
	const by: Record<string, { n: number; share: number }> = {};
	let roundsWith = 0, shareWith = 0, roundsWithout = 0, shareWithout = 0;
	for (const r of results as any[]) {
		const won: Record<string, { A: number; B: number; n: number }> = {};
		for (const x of r.siteRecords || []) {
			const k = String(x.frameIndex); won[k] = won[k] || { A: 0, B: 0, n: 0 }; won[k].n++;
			if (x.winner) won[k][x.winner as 'A' | 'B']++;
		}
		const hasSupport: Record<string, boolean> = {};
		for (const s of r.sendRecords || []) {
			const w = won[String(s.frameIndex)]; if (!w || !w.n) continue;
			const share = w[s.side as 'A' | 'B'] / w.n;
			by[s.role] = by[s.role] || { n: 0, share: 0 }; by[s.role].n++; by[s.role].share += share;
			if (s.role === 'bolster') hasSupport[`${s.frameIndex}:${s.side}`] = true;
		}
		for (const k of Object.keys(won)) for (const side of ['A', 'B']) {
			const share = won[k][side as 'A' | 'B'] / won[k].n;
			if (hasSupport[`${k}:${side}`]) { roundsWith++; shareWith += share; } else { roundsWithout++; shareWithout += share; }
		}
	}
	const line = Object.entries(by).map(([k, v]) => `${k} ${(100 * v.share / v.n).toFixed(1)}`).join('  ');
	console.log(`seed ${seed} camp=${process.env.CAMP || 0}: round worlds won per send by role: ${line} | rounds with a support ${(100 * shareWith / Math.max(1, roundsWith)).toFixed(1)} (n=${roundsWith}) vs without ${(100 * shareWithout / Math.max(1, roundsWithout)).toFixed(1)}`);
}
