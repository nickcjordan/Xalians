// scratch probe (untracked): what support creatures carry
import { buildRosters } from '../roster.ts';
import { roleOf, buildActs, blowActOf } from '../creatureOnTable.ts';
const stats: Record<string, number> = {};
let bolsters = 0, withMend = 0, withWard = 0, mendMag = 0, blowMag = 0, strikers = 0;
const boons: Record<string, number> = {};
const seen = new Set<string>();
for (let i = 0; i < 40; i++) {
	const { rosterA, rosterB } = buildRosters(`bp${i}`);
	for (const r of [...rosterA, ...rosterB] as any[]) {
		if (seen.has(r.id)) continue; seen.add(r.id);
		const role = roleOf(r);
		stats[role] = (stats[role] || 0) + 1;
		const acts = buildActs(r, 1);
		if (role === 'strike') { const b = blowActOf(r, acts, role as any); if (b) { blowMag += b.magnitude; strikers++; } }
		if (role !== 'bolster') continue;
		bolsters++;
		const mends = acts.filter((a) => a.action === 'mend');
		if (mends.length) { withMend++; mendMag += Math.max(...mends.map((a) => a.magnitude)); }
		const wards = acts.filter((a) => a.action === 'ward' || (a.statusEffects || []).some((s) => s.concept === 'boon'));
		if (wards.length) withWard++;
		for (const a of acts) for (const s of a.statusEffects || []) if (s.concept === 'boon') boons[`${s.status}/${s.recipient}`] = (boons[`${s.status}/${s.recipient}`] || 0) + 1;
		if (bolsters <= 4) console.log(r.species, acts.map((a) => `${a.action}:${a.name}:${a.magnitude}:${(a.statusEffects || []).map((s) => s.status + '/' + s.recipient).join('+')}`).join(' | '));
	}
}
console.log('roles', stats, 'distinct records', seen.size);
console.log('bolsters', bolsters, 'with a mend act', withMend, 'mean mend magnitude', (mendMag / Math.max(1, withMend)).toFixed(2), 'with a ward/boon act', withWard);
console.log('strikers mean blow magnitude', (blowMag / Math.max(1, strikers)).toFixed(2));
console.log('boons carried by bolsters', boons);
