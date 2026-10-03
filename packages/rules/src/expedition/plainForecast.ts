/*
	The bot's read of a plain fight (docs/design/reclamation-one-number.md).

	Under rules.combat === 'plain' hold is the only number and every hit is a small fixed
	one, so the way to value a send is to play the world's fight forward and read the hold
	that is left. This module does that from public information: the visible creatures at a
	world, their current holds and acts, the fixed hits the rules give them, and a handful of
	seeded samples for the strike's random pick. It mirrors resolvePlainBattle in
	expeditionRules.ts (simultaneous exchanges, guards in declaration order, mends before the
	fallen leave) without logging or touching state, so the bot and the engine price a world
	the same way. Hidden creatures are not here: they are priced by the bot's hidden read.

	Samples use common random numbers: sample i draws the same stream with and without the
	creature being scored, so the difference between the two forecasts is the creature's own
	effect and not noise.
*/
import type { XalianRecord } from '@xalians/content/schema';
import { plainHitAgainst, plainHitOf } from './creatureOnTable.ts';
import { ROLE } from './expeditionInterpretation.ts';
import type { PublicState, Rules, Seat } from './types.ts';

export const FORECAST_SAMPLES = 12;

export interface ForecastEntry {
	side: 0 | 1;
	hold: number;
	full: number;
	role: string;
	order: number;
	record: XalianRecord;
}

// a small deterministic hash in [0, 1): one draw per (sample, exchange, creature)
function draw(sample: number, exchange: number, key: number): number {
	let h = (sample * 73856093) ^ (exchange * 19349663) ^ (key * 83492791) ^ 0x9e3779b9;
	h = Math.imul(h ^ (h >>> 16), 0x85ebca6b);
	h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
	h ^= h >>> 16;
	return (h >>> 0) / 4294967296;
}

interface Aim { attacker: ForecastEntry; sweep: boolean; hits: Array<{ victim: ForecastEntry; amount: number }>; halvedFor: number[]; cancelled: boolean }

// plays one fight forward and returns each side's total hold and creatures standing
export function playForecastFight(entries: ForecastEntry[], rules: Rules, sample: number): { hold: [number, number]; standing: [number, number] } {
	const live = entries.map((e) => ({ ...e }));
	const most = Math.max(1, Math.floor(rules.plainExchanges || 1));
	const alive = () => live.filter((e) => e.hold > 0);
	const halving = rules.plainGuard === 'halve';
	for (let exchange = 1; exchange <= most; exchange++) {
		const standing = alive();
		const a = standing.filter((e) => e.side === 0);
		const b = standing.filter((e) => e.side === 1);
		if (exchange > 1) {
			if (a.length === 0 || b.length === 0) {
				break;
			}
			if (!standing.some((e) => e.role === ROLE.STRIKE || e.role === ROLE.SWEEP)) {
				break;
			}
		}
		if (standing.length === 0) {
			break;
		}
		const declared = standing.slice().sort((x, y) => x.order - y.order);
		const aims: Aim[] = [];
		const menders: typeof live = [];
		const guards: typeof live = [];
		declared.forEach((entry) => {
			const rivals = standing.filter((e) => e.side !== entry.side);
			if (entry.role === ROLE.STRIKE) {
				if (rivals.length === 0) {
					return;
				}
				const victim = rivals[Math.min(rivals.length - 1, Math.floor(draw(sample, exchange, entry.order) * rivals.length))];
				aims.push({ attacker: entry, sweep: false, hits: [{ victim, amount: plainHitAgainst(entry.record, ROLE.STRIKE, victim.record, rules) }], halvedFor: [], cancelled: false });
			} else if (entry.role === ROLE.SWEEP) {
				aims.push({ attacker: entry, sweep: true, hits: rivals.map((victim) => ({ victim, amount: plainHitAgainst(entry.record, ROLE.SWEEP, victim.record, rules) })), halvedFor: [], cancelled: false });
			} else if (entry.role === ROLE.BOLSTER) {
				menders.push(entry);
			} else if (entry.role === ROLE.SHIELD) {
				guards.push(entry);
			}
		});
		guards.forEach((guard) => {
			if (halving) {
				const aimed = aims.find((x) => !x.halvedFor.includes(guard.side) && x.hits.some((h) => h.victim.side === guard.side && h.amount > 0));
				if (aimed) {
					aimed.halvedFor.push(guard.side);
					aimed.hits.forEach((h) => {
						if (h.victim.side === guard.side) {
							h.amount = Math.floor(h.amount / 2);
						}
					});
				}
				return;
			}
			const aimed = aims.find((x) => !x.cancelled && x.hits.some((h) => h.victim.side === guard.side && h.amount > 0));
			if (aimed) {
				aimed.cancelled = true;
				aimed.hits.forEach((h) => {
					if (h.victim.side === guard.side) {
						h.amount = 0;
					}
				});
			}
		});
		const mended = new Map<ForecastEntry, number>();
		menders.forEach((mender) => {
			const pending = (e: ForecastEntry) => mended.get(e) || 0;
			const hurt = standing.filter((e) => e.side === mender.side && e.full - e.hold - pending(e) > 0);
			if (!hurt.length) {
				return;
			}
			const target = hurt.reduce((best, e) => {
				const h1 = e.hold + pending(e);
				const h2 = best.hold + pending(best);
				if (h1 !== h2) {
					return h1 < h2 ? e : best;
				}
				return e.full - e.hold > best.full - best.hold ? e : best;
			});
			const amount = Math.min(plainHitOf(ROLE.BOLSTER, rules), target.full - target.hold - pending(target));
			if (amount > 0) {
				mended.set(target, pending(target) + amount);
			}
		});
		aims.forEach((x) => x.hits.forEach((h) => { h.victim.hold -= h.amount; }));
		mended.forEach((amount, target) => { target.hold = Math.min(target.full, target.hold + amount); });
	}
	const hold: [number, number] = [0, 0];
	const standing: [number, number] = [0, 0];
	live.forEach((e) => {
		if (e.hold > 0) {
			hold[e.side] += e.hold;
			standing[e.side] += 1;
		}
	});
	return { hold, standing };
}

// the world's visible creatures, side 0 being `handler`
export function forecastEntriesAt(publicState: PublicState, siteId: string, handler: Seat): ForecastEntry[] {
	const out: ForecastEntry[] = [];
	(['A', 'B'] as Seat[]).forEach((seat) => {
		(publicState.board[siteId][seat] || []).forEach((e) => {
			if (!e.record || e.hidden || e.downed || !(e.currentHold > 0)) {
				return;
			}
			out.push({
				side: seat === handler ? 0 : 1,
				hold: e.currentHold,
				full: e.fullHold,
				role: e.role,
				order: e.sentIndex * 1000 + (seat === 'A' ? 0 : 500) + out.length,
				record: e.record,
			});
		});
	});
	return out;
}

// the margin (handler minus rival) the fight leaves, one number per sample
export function forecastMargins(entries: ForecastEntry[], rules: Rules, samples = FORECAST_SAMPLES): number[] {
	const out: number[] = [];
	for (let i = 0; i < samples; i++) {
		const { hold, standing } = playForecastFight(entries, rules, i);
		let margin = hold[0] - hold[1];
		if (margin === 0 && rules.plainTie === 'standing' && standing[0] !== standing[1]) {
			margin = standing[0] > standing[1] ? 0.5 : -0.5;
		}
		out.push(margin);
	}
	return out;
}
