// scratch probe (untracked): how long the fights run, with and without pass 69's support rules
import { runSimulationRaw } from './expeditionSimulator.ts';
const N = Number(process.env.N || 200);
for (const [label, rules] of [['pass 69', null], ['old support', { supportMend: 0, supportGuard: 1, supportSteadies: false }]] as const) {
	for (const seed of [7, 13]) {
		const results = runSimulationRaw({ matches: N, seed, rules: rules as any });
		let worlds = 0, exchanges = 0, capped = 0, long = 0;
		const hist: Record<number, number> = {};
		for (const r of results as any[]) {
			const log = r.finalState?.resolutionLog || [];
			const most: Record<string, number> = {};
			for (const e of log) {
				if (e.type === 'attack' || e.type === 'sweep') { const k = `${e.site}`; most[k] = Math.max(most[k] || 1, 1); }
				if (e.type === 'exchange') { most[e.site] = Math.max(most[e.site] || 1, e.exchange); }
			}
			for (const n of Object.values(most)) { worlds++; exchanges += n; hist[n] = (hist[n] || 0) + 1; if (n >= 12) capped++; if (n >= 6) long++; }
		}
		console.log(`${label} seed ${seed}: exchanges per fought world ${(exchanges / worlds).toFixed(2)}, 6+ ${(100 * long / worlds).toFixed(1)}%, at the cap ${(100 * capped / worlds).toFixed(1)}%`, JSON.stringify(hist));
	}
}
