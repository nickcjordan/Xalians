// scratch probe: the plain rules' pillar checks (docs/design/reclamation-one-number.md)
// run: node apps/web/scripts/runNode.cjs packages/rules/src/expedition/devtools/_plainPillars.ts --n=600 --seed=7
//
// Controlled worlds, built with createMatch and the real catalog's creatures, sent to one world of
// the first frame and resolved directly. Nothing here is the bot: sends are chosen by the probe so
// that one thing varies at a time.
//   (a) acts: the same creature sent as a sweep or as a strike (act flip), against a crowd of 3
//       and against a lone rival with hold 5 or more, on the same seeds
//   (b) the map read: does the side holding more before the fight win the world
//   (c) fit and element: win rate by world fit step and by element tier, creatures of equal hold
import {
	createMatch, send, pass, currentFrame, createRngState, nextRandom,
} from '../expeditionRules.ts';
import { baseHold, plainElementTier, flippableRolesOf, roleOf } from '../creatureOnTable.ts';
import { buildExpeditionPool } from '../roster.ts';
import { getWorlds } from '../sites.ts';
import { ROLE } from '../expeditionInterpretation.ts';
import type { MatchState, RulesInput, Seat } from '../types.ts';

const arg = (name: string, fallback: string) => (process.argv.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split('=').slice(1).join('=');
const N = Number(arg('n', '600'));
const SEED = arg('seed', '7');

const parseExtra = (raw: string): Record<string, unknown> => {
	const out: Record<string, unknown> = {};
	raw.split(';').filter(Boolean).forEach((pair) => {
		const eq = pair.indexOf('=');
		const text = pair.slice(eq + 1).trim();
		out[pair.slice(0, eq).trim()] = text !== '' && !isNaN(Number(text)) ? Number(text) : text === 'true' ? true : text === 'false' ? false : text;
	});
	return out;
};
const RULES: RulesInput = { combat: 'plain', actFlip: true, ...(parseExtra(arg('rules', '')) as any) };
const POOL = buildExpeditionPool(SEED, 87);
const WORLDS = getWorlds();

let rngState = createRngState(`pillars-${SEED}`);
const rand = () => { const { value, nextState } = nextRandom(rngState); rngState = nextState; return value; };
const pick = <T>(list: T[]): T => list[Math.floor(rand() * list.length)];
const pct = (num: number, den: number) => (den ? `${(100 * num / den).toFixed(1)}%` : 'n/a');

// twelve distinct pieces for one side, the chosen creatures first
function rosterOf(side: 'A' | 'B', chosen: any[]): any[] {
	const roster = chosen.slice();
	while (roster.length < 12) {
		roster.push(pick(POOL));
	}
	return roster.map((r, i) => ({ ...r, id: `${side}${i}` }));
}

interface Trial {
	state: MatchState;
	siteId: string;
	preA: number;
	preB: number;
	fullA: number[];
	fullB: number[];
	winner: Seat | null;
	holdA: number;
	holdB: number;
}

// send A's creatures and B's creatures (index order) to one world, then both pass
function runTrial(matchSeed: string, listA: any[], listB: any[], rolesA: Array<string | null> = [], siteIndex = 0): Trial {
	let state = createMatch({ rosterA: rosterOf('A', listA), rosterB: rosterOf('B', listB), worlds: WORLDS, seed: matchSeed, rules: RULES });
	state = { ...state, starter: 'A', turn: 'A' } as MatchState;
	const siteId = currentFrame(state).sites[siteIndex].id;
	const most = Math.max(listA.length, listB.length);
	for (let i = 0; i < most; i++) {
		if (i < listA.length) {
			state = send(state, 'A', `A${i}`, siteId, false, rolesA[i] || null)!;
		} else if (!state.players.A.passed && state.turn === 'A') {
			state = pass(state, 'A')!;
		}
		if (i < listB.length) {
			state = send(state, 'B', `B${i}`, siteId)!;
		} else if (!state.players.B.passed && state.turn === 'B') {
			state = pass(state, 'B')!;
		}
	}
	const sum = (seat: Seat) => state.board[siteId][seat].reduce((total, e) => total + Math.max(0, e.currentHold), 0);
	const fullOf = (seat: Seat) => state.board[siteId][seat].map((e) => e.fullHold);
	const preA = sum('A');
	const preB = sum('B');
	const fullA = fullOf('A');
	const fullB = fullOf('B');
	if (!state.players.A.passed) state = pass(state, state.turn!)!;
	if (state.phase === 'deploy' && state.turn && !state.players[state.turn].passed) state = pass(state, state.turn)!;
	const judge = (state.resolutionLog as any[]).find((e) => e.type === 'judge');
	const result = judge.siteResults[siteId];
	return { state, siteId, preA, preB, fullA, fullB, winner: result.winner, holdA: result.holdA, holdB: result.holdB };
}

const record = (trial: Trial) => trial.winner;

// ---------------------------------------------------------------- (a) acts
const flippable = POOL.filter((r) => {
	const roles = flippableRolesOf(r, RULES as any);
	return roles.includes(ROLE.STRIKE as any) && roles.includes(ROLE.SWEEP as any);
});
const attackers = POOL.filter((r) => roleOf(r, RULES as any) === ROLE.STRIKE || roleOf(r, RULES as any) === ROLE.SWEEP);

function actsScenario(label: string, rivalCount: number, rivalFilter: (r: any) => boolean, needBigRival: boolean) {
	const tally: Record<string, { win: number; tie: number; loss: number; n: number; foeHoldLeft: number }> = {
		strike: { win: 0, tie: 0, loss: 0, n: 0, foeHoldLeft: 0 },
		sweep: { win: 0, tie: 0, loss: 0, n: 0, foeHoldLeft: 0 },
	};
	let kept = 0;
	for (let t = 0; kept < N && t < N * 20; t++) {
		const focal = pick(flippable);
		const ally = pick(attackers);
		const rivals: any[] = [];
		for (let i = 0; i < rivalCount; i++) {
			rivals.push(pick(POOL.filter(rivalFilter)));
		}
		const matchSeed = `acts-${label}-${t}`;
		const variants = (['strike', 'sweep'] as const).map((role) => runTrial(matchSeed, [focal, ally], rivals, [role, null]));
		if (needBigRival && !variants.every((v) => v.fullB.length === 1 && v.fullB[0] >= 5)) {
			continue;
		}
		kept++;
		variants.forEach((v, i) => {
			const cell = tally[i === 0 ? 'strike' : 'sweep'];
			cell.n++;
			if (v.winner === 'A') cell.win++;
			else if (v.winner === 'B') cell.loss++;
			else cell.tie++;
			cell.foeHoldLeft += v.holdB;
		});
	}
	console.log(`\n(a) ${label}: the same creature, with an ally beside it, sent as a strike or as a sweep (${kept} paired trials)`);
	(['strike', 'sweep'] as const).forEach((role) => {
		const c = tally[role];
		console.log(`  as ${role.padEnd(6)} world won ${pct(c.win, c.n).padStart(6)}  lost ${pct(c.loss, c.n).padStart(6)}  tied ${pct(c.tie, c.n).padStart(6)}  rival hold left ${(c.foeHoldLeft / c.n).toFixed(2)}`);
	});
}

console.log(`=== plain pillars probe: seed ${SEED}, n ${N}, pool ${POOL.length}, flippable ${flippable.length}, attackers ${attackers.length} ===`);
actsScenario('against a crowd of 3 rivals', 3, () => true, false);
actsScenario('against one lone rival with hold 5 or more', 1, (r) => baseHold(r, RULES as any) >= 4, true);

// ---------------------------------------------------------------- (b) the map read
{
	const bins: Array<{ label: string; test: (d: number) => boolean; n: number; leadWins: number; ties: number }> = [
		{ label: 'lead of 1', test: (d) => d === 1, n: 0, leadWins: 0, ties: 0 },
		{ label: 'lead of 2', test: (d) => d === 2, n: 0, leadWins: 0, ties: 0 },
		{ label: 'lead of 3', test: (d) => d === 3, n: 0, leadWins: 0, ties: 0 },
		{ label: 'lead of 4 to 5', test: (d) => d >= 4 && d <= 5, n: 0, leadWins: 0, ties: 0 },
		{ label: 'lead of 6 or more', test: (d) => d >= 6, n: 0, leadWins: 0, ties: 0 },
	];
	let level = 0; let levelTied = 0; let leaderTotal = 0; let leaderWon = 0; let leaderLost = 0; let leaderTie = 0;
	const trials = N * 5;
	for (let t = 0; t < trials; t++) {
		const a = Array.from({ length: 1 + Math.floor(rand() * 3) }, () => pick(POOL));
		const b = Array.from({ length: 1 + Math.floor(rand() * 3) }, () => pick(POOL));
		const trial = runTrial(`map-${t}`, a, b, [], Math.floor(rand() * 3));
		const d = trial.preA - trial.preB;
		if (d === 0) {
			level++;
			if (trial.winner === null) levelTied++;
			continue;
		}
		const lead: Seat = d > 0 ? 'A' : 'B';
		leaderTotal++;
		if (trial.winner === lead) leaderWon++;
		else if (trial.winner === null) leaderTie++;
		else leaderLost++;
		const bin = bins.find((x) => x.test(Math.abs(d)));
		if (bin) {
			bin.n++;
			if (trial.winner === lead) bin.leadWins++;
			if (trial.winner === null) bin.ties++;
		}
	}
	console.log(`\n(b) the map read: does the side holding more before the fight win the world (${trials} random 1 to 3 against 1 to 3 trials)`);
	console.log(`  side holding more before the fight: won ${pct(leaderWon, leaderTotal)}, lost ${pct(leaderLost, leaderTotal)}, tied ${pct(leaderTie, leaderTotal)} (n=${leaderTotal})`);
	bins.forEach((b) => console.log(`  ${b.label.padEnd(18)} leader won ${pct(b.leadWins, b.n).padStart(6)}  tied ${pct(b.ties, b.n).padStart(6)}  (n=${b.n})`));
	console.log(`  level before the fight (n=${level}): finished tied ${pct(levelTied, level)}`);
}

// ---------------------------------------------------------------- (c) fit and element
{
	const trials = N * 60;
	const fitBins: Record<number, { n: number; aWin: number; bWin: number; tie: number }> = {};
	const elBins: Record<number, { n: number; aWin: number; bWin: number; tie: number }> = {};
	const stepBins: Record<string, { n: number; aWin: number; bWin: number; tie: number }> = {};
	const add = (bins: Record<any, { n: number; aWin: number; bWin: number; tie: number }>, key: any, winner: Seat | null) => {
		const c = bins[key] || (bins[key] = { n: 0, aWin: 0, bWin: 0, tie: 0 });
		c.n++;
		if (winner === 'A') c.aWin++;
		else if (winner === 'B') c.bWin++;
		else c.tie++;
	};
	let kept = 0;
	for (let t = 0; t < trials; t++) {
		const a = pick(attackers);
		const b = pick(attackers);
		// equal base hold, so the world fit and the element are what differ
		if (baseHold(a, RULES as any) !== baseHold(b, RULES as any)) {
			continue;
		}
		const base = baseHold(a, RULES as any);
		// the same two creatures at each of the frame's three worlds, so the fit is what moves
		for (let siteIndex = 0; siteIndex < 3; siteIndex++) {
			const trial = runTrial(`fit-${t}`, [a], [b], [], siteIndex);
			kept++;
			const fitA = trial.fullA[0] - base;
			const fitB = trial.fullB[0] - base;
			const tierA = plainElementTier(a, b, RULES as any);
			const tierB = plainElementTier(b, a, RULES as any);
			if (tierA === tierB) {
				add(fitBins, fitA - fitB, trial.winner);
				// the fit of the creature sent, alone: its own +1, 0, -1 against a rival with no fit step
				if (fitB === 0) add(stepBins, fitA, trial.winner);
			}
			if (fitA === fitB) {
				add(elBins, tierA - tierB, trial.winner);
			}
		}
	}
	const show = (title: string, bins: Record<any, { n: number; aWin: number; bWin: number; tie: number }>, name: string) => {
		console.log(`\n${title}`);
		Object.keys(bins).map(Number).sort((x, y) => x - y).forEach((key) => {
			const c = bins[key];
			console.log(`  ${name} ${String(key >= 0 ? `+${key}` : key).padStart(3)}  A wins ${pct(c.aWin, c.n).padStart(6)}  B wins ${pct(c.bWin, c.n).padStart(6)}  tied ${pct(c.tie, c.n).padStart(6)}  (n=${c.n})`);
		});
	};
	console.log(`\n(c) fit and element, 1 against 1, strikers and sweepers of equal base hold (${kept} fights, from ${trials} pairs drawn, each equal pair at all three worlds)`);
	show('  world fit step of A, rival B having no step, element tiers equal', stepBins, 'A fit');
	show('  net world fit (A minus B), element tiers equal', fitBins, 'net fit');
	show('  net element tier (A on B minus B on A), world fit equal', elBins, 'net tier');
}
