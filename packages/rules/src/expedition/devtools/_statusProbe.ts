// scratch probe (untracked): what statuses and bolsters actually do across simulated matches
import { runSimulationRaw } from './expeditionSimulator.ts';
import { roleOf } from '../creatureOnTable.ts';

const N = Number(process.env.N || 150);
const seeds = [7, 13];
for (const seed of seeds) {
	const results = runSimulationRaw({ matches: N, seed, mirror: true });
	const byConcept: Record<string, number> = {};
	const byStatus: Record<string, number> = {};
	let selfApplied = 0, otherApplied = 0, pinned = 0, attacks = 0, landed = 0, recoverAmt = 0, recovers = 0;
	let bolsterSends = 0, shieldSends = 0, strikeSends = 0, sweepSends = 0, sends = 0;
	let diminishedLandedOnAlly = 0;
	for (const r of results) {
		if (!r.finalState) continue;
		const log = r.finalState.resolutionLog || [];
		for (const ev of log) {
			if (ev.type === 'status') {
				byConcept[ev.concept] = (byConcept[ev.concept] || 0) + 1;
				byStatus[ev.status] = (byStatus[ev.status] || 0) + 1;
				if (ev.recordId === ev.target) selfApplied++; else otherApplied++;
			}
			if (ev.type === 'attack') {
				attacks++;
				if (ev.outcome === 'pinned') pinned++;
				if (typeof ev.power === 'number' && ev.power > 0) landed++;
			}
			if (ev.type === 'recover') { recovers++; recoverAmt += ev.amount || 0; }
		}
		for (const s of r.sendRecords || []) {
			sends++;
			const role = s.role || (s.record ? roleOf(s.record) : null);
			if (role === 'bolster') bolsterSends++;
			else if (role === 'shield') shieldSends++;
			else if (role === 'strike') strikeSends++;
			else if (role === 'sweep') sweepSends++;
		}
	}
	const m = results.filter((r: any) => r.finalState).length;
	const per = (x: number) => (x / m).toFixed(2);
	console.log(`\n=== seed ${seed}, ${m} matches ===`);
	console.log('sends/match', per(sends), 'strike', per(strikeSends), 'sweep', per(sweepSends), 'shield', per(shieldSends), 'bolster', per(bolsterSends));
	console.log('attacks/match', per(attacks), 'landed', per(landed), 'pinned', per(pinned));
	console.log('status events/match', per(selfApplied + otherApplied), 'on others', per(otherApplied), 'on self', per(selfApplied));
	console.log('by concept/match', Object.fromEntries(Object.entries(byConcept).map(([k, v]) => [k, per(v)])));
	console.log('by status/match', Object.fromEntries(Object.entries(byStatus).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, per(v)])));
	console.log('recover events/match', per(recovers), 'hold recovered/match', per(recoverAmt));
	// how often could a bolster have caught a falling ally, or cleared a status from one?
	let bolsterWorlds = 0, alliesDownedThere = 0, worldsWithADown = 0, statusesOnAlliesThere = 0, damageTakenThere = 0, alliesThere = 0;
	for (const r of results) {
		if (!r.finalState) continue;
		const sideOf: Record<string, string> = {};
		const bolsterAt = new Set<string>();
		const alliesAt: Record<string, number> = {};
		for (const s2 of r.sendRecords || []) {
			sideOf[s2.recordId] = s2.side;
			const k = `${s2.site}:${s2.side}`;
			if (s2.role === 'bolster') bolsterAt.add(k); else alliesAt[k] = (alliesAt[k] || 0) + 1;
		}
		bolsterWorlds += bolsterAt.size;
		const downsAt: Record<string, number> = {};
		for (const ev of r.finalState.resolutionLog || []) {
			if (ev.type === 'attack' && ev.target && typeof ev.power === 'number' && ev.power > 0) {
				const k = `${ev.site}:${sideOf[ev.target]}`;
				if (bolsterAt.has(k)) { damageTakenThere += ev.power; if (ev.outcome === 'downed') { alliesDownedThere++; downsAt[k] = 1; } }
			}
			if (ev.type === 'status' && ev.recordId !== ev.target) {
				const k = `${ev.site}:${sideOf[ev.target]}`;
				if (bolsterAt.has(k)) statusesOnAlliesThere++;
			}
		}
		worldsWithADown += Object.keys(downsAt).length;
		for (const k of bolsterAt) alliesThere += alliesAt[k] || 0;
	}
	console.log('bolster worlds/match', per(bolsterWorlds), 'allies there per bolster world', (alliesThere / Math.max(1, bolsterWorlds)).toFixed(2),
		'allies downed there per bolster world', (alliesDownedThere / Math.max(1, bolsterWorlds)).toFixed(2),
		'share of bolster worlds with an ally down', (worldsWithADown / Math.max(1, bolsterWorlds)).toFixed(2),
		'statuses on allies per bolster world', (statusesOnAlliesThere / Math.max(1, bolsterWorlds)).toFixed(2),
		'blow damage taken by the side per bolster world', (damageTakenThere / Math.max(1, bolsterWorlds)).toFixed(2));
	{
		// for comparison: how many other creatures of the same side share a world with any send
		let n = 0, others = 0, alone = 0;
		for (const r of results) {
			const at: Record<string, number> = {};
			for (const s2 of r.sendRecords || []) { const k = `${s2.site}:${s2.side}`; at[k] = (at[k] || 0) + 1; }
			for (const s2 of r.sendRecords || []) { const o = at[`${s2.site}:${s2.side}`] - 1; n++; others += o; if (o === 0) alone++; }
		}
		console.log('any send: others of its side at its world', (others / n).toFixed(2), 'stands alone', (alone / n).toFixed(2));
	}
	if (seed === 7) {
		const sample = results[0];
		console.log('send record keys', Object.keys((sample.sendRecords || [])[0] || {}));
	}
}
