// scratch probe (untracked): where support creatures stand, and what they do for the round
import { runSimulationRaw } from './expeditionSimulator.ts';
const N = Number(process.env.N || 500);
const rules = process.env.RULES ? Object.fromEntries(process.env.RULES.split(';').map((kv) => { const [k, v] = kv.split('='); return [k, isNaN(Number(v)) ? (v === 'true' ? true : v === 'false' ? false : v) : Number(v)]; })) : null;
for (const seed of [7, 13]) {
	const results = runSimulationRaw({ matches: N, seed, rules: rules as any });
	let bw = 0, allies = 0, arrivedFirst = 0, alone = 0, rWith = 0, sWith = 0, rWithout = 0, sWithout = 0, kept = 0, keptWon = 0;
	for (const r of results as any[]) {
		const won: Record<string, any> = {};
		const siteWinner: Record<string, string | null> = {};
		for (const x of r.siteRecords || []) { const k = String(x.frameIndex); won[k] = won[k] || { A: 0, B: 0, n: 0 }; won[k].n++; if (x.winner) won[k][x.winner]++; siteWinner[`${x.frameIndex}:${x.siteId}`] = x.winner; }
		const sends = r.sendRecords || [];
		const has: Record<string, boolean> = {};
		sends.forEach((s: any, i: number) => {
			if (s.role !== 'bolster') return;
			bw++;
			has[`${s.frameIndex}:${s.side}`] = true;
			const mates = sends.filter((o: any) => o !== s && o.side === s.side && o.site === s.site && o.frameIndex === s.frameIndex);
			allies += mates.length;
			if (!mates.length) alone++;
			if (!sends.slice(0, i).some((o: any) => o.side === s.side && o.site === s.site && o.frameIndex === s.frameIndex)) arrivedFirst++;
			const w = siteWinner[`${s.frameIndex}:${s.site}`];
			if (w !== undefined) { kept++; if (w === s.side) keptWon++; }
		});
		for (const k of Object.keys(won)) for (const side of ['A', 'B']) {
			const share = won[k][side] / won[k].n;
			if (has[`${k}:${side}`]) { rWith++; sWith += share; } else { rWithout++; sWithout += share; }
		}
	}
	const pct = (a: number, b: number) => (100 * a / Math.max(1, b)).toFixed(1);
	console.log(`${process.env.LABEL || ''} s${seed}: allies/support ${(allies / Math.max(1, bw)).toFixed(2)}, alone ${pct(alone, bw)}%, arrived first ${pct(arrivedFirst, bw)}%, keeper ${pct(keptWon, kept)} | round share with ${pct(sWith, rWith)} vs without ${pct(sWithout, rWithout)}`);
}
