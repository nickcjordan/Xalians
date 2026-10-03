/*
	Expedition - the pure rules state machine.

	Framework-free per docs/design/reclamation-design.md step 2 ("Engine: world and site
	model, hold and strain, the four-phase round, the sixteen acts, conduct, judging, the
	match. Pure state machine with tests, as before."). Every action function takes a
	state and returns a NEW state, or null on illegal input - the same contract the first
	design's tributeRules.js used, so the bot/tests/a future UI reducer can use a single
	"did this work" check.

	The engine takes `worlds` as an input to createMatch rather than importing sites.ts
	itself, per the task's own guidance: the engine should not know where data lives.

	Since "The Proving" (docs/design/reclamation-design.md, 2026-09-04) a round is a
	FRAME: the Court's simulator loads WORLDS_PER_FRAME worlds side by side, each at one
	of its authored sites, chosen by the seed. A site on the table therefore carries its
	own `world` ({ planet, element, planet facts }), and every hold is computed against
	the site's world, never against a round-wide one. The engine keeps calling the
	contested unit a "site": it is one place on one world, and there are three of them
	in every frame.

	THE BASE REDESIGN (docs/design/reclamation-base-redesign.md, 2026-09-09). The round is
	Deploy, Resolve, Judge. There is no Orders phase and no per-creature order: a
	creature's act is fixed when it is sent (assumption 1), and the target is always
	derived by conduct, never named (assumption 2). Worlds are sealed, so nothing reaches
	past the site a creature stands at (assumption 3). Every creature is a hold and one
	role, strike, area, bolster or shield (assumption 4). Blows SUBTRACT from a mutable
	per-entry `currentHold` and a creature at or below zero is downed; no shrug, hurt
	or down thresholds remain (assumption 5). "Hurt" survives only as the derived
	word for a creature hit and still standing (assumption 6).

	PHASES AND THE TRANSITION. Only two phases are ever observable from outside:
	'deploy' and 'matchEnd'. Resolve and Judge are not phases a caller sits in; they run
	inside pass(), in one step, the moment the second handler passes, exactly as
	commitOrders used to run them. There is therefore no advance(state) to call: a UI
	sends and passes, and when pass() returns a state whose frameIndex has moved (or
	whose phase is 'matchEnd') the round resolved, and the new events at the tail of
	`resolutionLog` plus `lastJudgeResult` are what it narrates.
*/

import type { XalianRecord } from '@xalians/content/schema';
import {
	CONCEPT, applicationFrom, advanceStatuses, attritionBite, isHeld, tickAmount,
	powerFactor as statusPowerFactor, type StatusApplication,
} from './statusLayer.ts';
import type { StatusEffectReading } from './recordReading.ts';
import {
	prepare, magnitudeAgainst, holdAtSite, targetMatchupMultiplier, traitKeywordsOf, isFieldable,
	roleOf, round1, isSwift, speedOf, flippableRolesOf, plainOn, plainHitAgainst, plainHitOf,
} from './creatureOnTable.ts';
import {
	ROSTER_SIZE,
	SENDABLE,
	ROUND_SEND_CAP,
	ACT_FLIP,
	SUPPORT_GUARD,
	SUPPORT_STEADIES,
	SUPPORT_MEND,
	ROSTER_TRAILING_BONUS,
	WORLDS_PER_MATCH,
	FRAMES_PER_MATCH,
	WORLDS_PER_FRAME,
	clinchFor,
	SITES_TO_CLINCH,
	HOLD_FLOOR,
	HOLD_CEILING,
	MAGNITUDE_SCALE,
	SWEEP_DISCOUNT,
	CLAIM_COUNTING,
	STAKE_TIMING,
	PINNING,
	REACH_FIRST,
	BOLSTER_FLOOR,
	HIDDEN_FIRST,
	ARMORED_REDUCTION,
	KEEN_FIGHTS_HURT,
	SHIELD_CAP,
	SHIELD_OWN_SWEEPS,
	CLASH_EXCHANGES,
	FRIENDLY_FIRE,
	ELEMENT_MATCHUPS,
	WORLD_ELEMENT_PENALTY,
	HOME_GROUND_MULTIPLIER,
	WHOLE_HOLDS,
	SHIELD_CAPS,
	ROLE,
	WILLFUL_THRESHOLD,
	KEEN_INSTINCT,
	DULL_INSTINCT,
	SWIFT_SPEED,
	instinctLaneOf,
	HURT_ATTACKS_LESS,
	BOLSTER_RECOVERY,
	presenceScaleOf,
	// Pass 3 (assumptions 21 and 22): the price of hiding, and the stake
	HIDDEN_SEND_COST,
	HIDDEN_POWER,
	STAKE_ENABLED,
	STAKE_SITE_VALUE,
	STAKE_BOTH_VALUE,
	DRAFT_POOL_SIZE,
	DRAFT_DISTINCT_SPECIES,
	PLAIN_HOLD_DIVISOR,
	PLAIN_HOLD_MIN,
	PLAIN_HOLD_MAX,
	PLAIN_STRIKE,
	PLAIN_SWEEP,
	PLAIN_MEND,
	PLAIN_EXCHANGES,
	PLAIN_ELEMENT_STEP,
	PLAIN_ELEMENT_MODE,
	PLAIN_GUARD,
	PLAIN_TIE,
} from './expeditionInterpretation.ts';
import type {
	Act, Board, BoardEntry, Conduct, Frame, FrameSite, LogEvent, MatchState, PlayerState,
	PreparedCreature, PublicBoardEntry, PublicPlayerView, PublicState, Role, Rules,
	RulesInput, Seat, ShieldCap, World, ClaimCounting, StakeTiming,
} from './types.ts';

// ---------------------------------------------------------------------------
// deterministic PRNG - mulberry32, identical implementation to the first design's
// tributeRules.js (createRngState/nextRandom), reproduced here rather than imported so
// this package has no runtime dependency on ../tribute/.
// ---------------------------------------------------------------------------

export function createRngState(seed: string | number): number {
	let s: number;
	if (typeof seed === 'number') {
		s = seed >>> 0;
	} else {
		const str = String(seed);
		s = 0;
		for (let i = 0; i < str.length; i++) {
			s = (Math.imul(31, s) + str.charCodeAt(i)) >>> 0;
		}
	}
	return s >>> 0;
}

export function nextRandom(rngState: number): { value: number; nextState: number } {
	let a = rngState >>> 0;
	a |= 0;
	a = (a + 0x6d2b79f5) | 0;
	let t = a;
	t = Math.imul(t ^ (t >>> 15), t | 1);
	t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
	const value = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	return { value, nextState: a >>> 0 };
}

function nextInt(rngState: number, maxExclusive: number): { value: number; nextState: number } {
	const { value, nextState } = nextRandom(rngState);
	return { value: Math.floor(value * maxExclusive), nextState };
}

function shuffle<T>(array: T[], rngState: number): { array: T[]; nextState: number } {
	const result = array.slice();
	let state = rngState;
	for (let i = result.length - 1; i > 0; i--) {
		const { value: j, nextState } = nextInt(state, i + 1);
		state = nextState;
		const tmp = result[i];
		result[i] = result[j];
		result[j] = tmp;
	}
	return { array: result, nextState: state };
}

// ---------------------------------------------------------------------------
// errors
// ---------------------------------------------------------------------------

export class ExpeditionRuleError extends Error {
	code: string;
	constructor(code: string, message?: string) {
		super(message || code);
		this.name = 'ExpeditionRuleError';
		this.code = code;
	}
}

// the match's rules object, defaulted for any state built before the field existed
function rulesOf(state: MatchState | null | undefined): Rules {
	return (state && state.rules) || DEFAULT_RULES;
}

function otherPlayer(player: Seat): Seat {
	return player === 'A' ? 'B' : 'A';
}

// ---------------------------------------------------------------------------
// match setup
// ---------------------------------------------------------------------------

function validateRosterInput(roster: XalianRecord[], label: string): void {
	if (!roster || !Array.isArray(roster)) {
		throw new ExpeditionRuleError('INVALID_ROSTER', `${label}: roster must be an array`);
	}
	if (roster.length !== ROSTER_SIZE) {
		throw new ExpeditionRuleError('INVALID_ROSTER_SIZE', `${label}: roster must contain exactly ${ROSTER_SIZE} records, got ${roster.length}`);
	}
	const ids = new Set(roster.map((r) => r.id));
	if (ids.size !== roster.length) {
		throw new ExpeditionRuleError('DUPLICATE_RECORD_IDS', `${label}: roster contains duplicate record ids`);
	}
}

function validateWorldsInput(worlds: World[]): void {
	if (!Array.isArray(worlds) || worlds.length < WORLDS_PER_MATCH) {
		throw new ExpeditionRuleError('INVALID_WORLDS', `worlds must be an array of at least ${WORLDS_PER_MATCH} world entries`);
	}
	worlds.forEach((w, i) => {
		if (!w || !Array.isArray(w.sites) || w.sites.length === 0) {
			throw new ExpeditionRuleError('INVALID_WORLD_SITES', `world[${i}] must have at least one site`);
		}
	});
}

function emptyBoardForFrame(frame: Frame): Board {
	const board: Board = {};
	frame.sites.forEach((site) => {
		board[site.id] = { A: [], B: [] };
	});
	return board;
}

// the world as a site carries it: everything the world entry says except its site list
function worldFacts(world: World) {
	const { sites, ...facts } = world;
	return facts;
}

/*
	drawFrames(worlds, rngState) -> { frames, nextState }

	Shuffles the input worlds, takes WORLDS_PER_MATCH of them (no world repeats within a
	match), and deals them into FRAMES_PER_MATCH frames of WORLDS_PER_FRAME. For each
	world one of its authored sites is drawn, so the same nine worlds never make the same
	table twice: a frame is { index, sites: [site with .world] }, and a site on the table
	is the authored site plus the facts of the world it belongs to.
*/
function drawFrames(worlds: World[], rngState: number, worldsPerFrame: number): { frames: Frame[]; nextState: number } {
	let state = rngState;
	const { array: shuffledWorlds, nextState: afterShuffle } = shuffle(worlds, state);
	state = afterShuffle;
	// PASS 15: the frame width is a lever, so the draw is sized from the rules rather than
	// from WORLDS_PER_FRAME. A frame narrower than the shipped three needs fewer worlds.
	const drawn = shuffledWorlds.slice(0, FRAMES_PER_MATCH * worldsPerFrame);
	const frames: Frame[] = [];
	for (let f = 0; f < FRAMES_PER_MATCH; f++) {
		const sites: FrameSite[] = [];
		for (let w = 0; w < worldsPerFrame; w++) {
			const world = drawn[f * worldsPerFrame + w];
			const { value: siteIndex, nextState } = nextInt(state, world.sites.length);
			state = nextState;
			sites.push({ ...world.sites[siteIndex], world: worldFacts(world) } as FrameSite);
		}
		// `stakes` is the per-frame record of who staked which world this round
		// (docs/design/reclamation-base-redesign.md assumption 22), keyed by handler; the
		// frame is cloned by stakeWorld rather than mutated, so it stays immutable.
		frames.push({ index: f, sites, stakes: {} });
	}
	return { frames, nextState: state };
}

// ---------------------------------------------------------------------------
// the rules object: one ablation switch per lever
// ---------------------------------------------------------------------------

/*
	Every entry here is a rule or a tuning number the designer can move for one batch, so
	the simulator can measure what it is carrying (docs/design/game-validation-principles.md,
	"Ablation"; docs/design/reclamation-base-redesign.md assumption 15, which requires every
	tunable of the interpretation layer to be sweepable from here). DEFAULT_RULES is the
	game exactly as shipped, so a createMatch call that never mentions `rules` plays the
	ratified first settings.

	Ablation switches:
	- hiddenSends: false makes every creature arrive in the open, stealthy or not. Since
	  pass 4b (assumption 27) hiding is not a choice: a stealthy creature arrives hidden
	  and everyone else arrives open, so this key is the ablation that removes concealment
	  from the game rather than a permission on a send.
	- trailingBonus: the number of extra sends the trailing seat gets next round; 0
	  removes the lever without changing any other code path.
	- speed: false resolves everything in sent order (sentIndex, the same tiebreak
	  buildResolutionOrder already falls back to) instead of by speed.
	- hiddenFirst: the pass 2 combat bonus (assumption 9, a hidden creature's blow lands
	  first at its world). OFF since pass 4 (assumption 24): hiding is concealment only,
	  and the key is a lever so an ablation row can put the bonus back.
	- roles: { sweep, bolster, shield } - a role switched off degrades every creature that
	  has it. A sweep becomes a plain strike; a presence becomes a plain holder, present at
	  the world and counted in its hold and nothing more (creatureOnTable.roleOf).

	Pass 2's attribute jobs (docs/design/reclamation-base-redesign.md assumptions 17 to 20),
	each a switch so the simulator can show it carries weight:
	- willful: false stops willpower relieving a grade of strain.
	- presenceScale: false makes every presence play at charisma 50 (scale 1).
	- instinctLanes: false drops the keen and dull targeting lanes, leaving every creature
	  on its archetype's conduct line.
	- swiftMove: false removes the swift creature's move during Deploy.
	- hurtAttacksLess: false lands every attack at full power however hurt its attacker.
	- bolsterRecovery: 0 removes the recovery at the Ruling.

	Tuning numbers, all first settings from the base redesign's interpretation layer table:
	- holdFloor / holdCeiling: the hold compression (assumption 11).
	- magnitudeScale: the global rescale on every attack (assumption 12).
	- sweepDiscount: a sweep's share of a strike's power, per creature (assumption 5).
	- bolsterFloor: hold given to an ally already comfortable (assumption 8).
	- armoredReduction: the fraction taken off an attack against an armored creature.
	- shieldCap: how a cancel is priced, 'none' | 'ownHold' | 'half' (see resolveWorld's
	  shield step for what each setting does and why the lever exists).
	- willfulThreshold / keenInstinct / dullInstinct / swiftSpeed: the attribute cuts.
	- trailingBonus: 0 by default since assumption 20 cut the catch-up send; the key stays
	  so an ablation row can put it back.

	Pass 3's levers (docs/design/reclamation-base-redesign.md assumptions 21 to 23):
	- hiddenSendCost: what a hidden send costs against the round's sendable cap
	  (assumption 21, variant a). 1 since pass 4.
	- hiddenPower: the multiplier on an attack thrown from hiding (assumption 21,
	  variant c). 1 since pass 4. Both prices were patches on the hidden-first bonus and
	  went with it (assumption 24); the keys stay so the priced game can be measured.
	- stake: false removes the stake entirely (stakeWorld returns null and every world
	  counts one), which is the ablation row the stake has to beat (assumption 22).
	- draftPoolSize / draftDistinctSpecies: the draft's shape (assumption 23). Neither is
	  read by the engine itself; they travel on the rules object so one --rules flag moves
	  the draft the same way it moves every other lever, and draft.ts reads them from there.
*/
export const DEFAULT_RULES: Rules = {
	hiddenSends: true,
	trailingBonus: ROSTER_TRAILING_BONUS,
	speed: true,
	hiddenFirst: HIDDEN_FIRST,
	roles: { sweep: true, bolster: true, shield: true },
	holdFloor: HOLD_FLOOR,
	holdCeiling: HOLD_CEILING,
	magnitudeScale: MAGNITUDE_SCALE,
	sweepDiscount: SWEEP_DISCOUNT,
	bolsterFloor: BOLSTER_FLOOR,
	armoredReduction: ARMORED_REDUCTION,
	shieldCap: SHIELD_CAP as ShieldCap,
	willful: true,
	willfulThreshold: WILLFUL_THRESHOLD,
	presenceScale: true,
	instinctLanes: true,
	keenInstinct: KEEN_INSTINCT,
	dullInstinct: DULL_INSTINCT,
	keenFightsHurt: KEEN_FIGHTS_HURT,
	swiftMove: true,
	swiftSpeed: SWIFT_SPEED,
	hurtAttacksLess: HURT_ATTACKS_LESS,
	bolsterRecovery: BOLSTER_RECOVERY,
	// Pass 3 (assumptions 21 to 23)
	hiddenSendCost: HIDDEN_SEND_COST,
	hiddenPower: HIDDEN_POWER,
	stake: STAKE_ENABLED,
	draftPoolSize: DRAFT_POOL_SIZE,
	draftDistinctSpecies: DRAFT_DISTINCT_SPECIES,
	// Pass 5: what a standing creature contributes at the Ruling (types.ts ClaimCounting)
	claimCounting: CLAIM_COUNTING as ClaimCounting,
	// Pass 6: when during Deploy a stake may be declared (types.ts StakeTiming)
	stakeTiming: STAKE_TIMING as StakeTiming,
	// Pass 8: the two rules read off the record (types.ts)
	pinning: PINNING,
	reachFirst: REACH_FIRST,
	/*
		Pass 9. The two numbers that set how many creatures can meet at a world. The game
		offers WORLDS_PER_FRAME x FRAMES_PER_MATCH worlds and a budget of `sendable` sends,
		so sends per world is the ratio that decides whether stacking is ever affordable.
		Measured at the shipped settings it is 9.32 sends over 9 worlds, 1.04 per world,
		which forces one creature against one at 62 percent of contested worlds.
	*/
	sendable: SENDABLE,
	// Pass 24: the most a handler may send in ONE round; 0 is no per-round cap
	roundSendCap: ROUND_SEND_CAP,
	// Pass 25: the handler chooses a creature's act at send (lever pool: act flip)
	actFlip: ACT_FLIP,
	// Pass 55: shields cancel only the other side's attacks
	shieldOwnSweeps: SHIELD_OWN_SWEEPS,
	// Pass 56: a world fights exchange after exchange, up to this many
	clashExchanges: CLASH_EXCHANGES,
	// Pass 56: a sweep hits the other side only
	friendlyFire: FRIENDLY_FIRE,
	// Pass 57: the type chart, off (what schema 5 creatures have played since the conversion)
	elementMatchups: ELEMENT_MATCHUPS,
	// Pass 71: a world's element only where it is a bad place, and home ground a slight boost
	worldElementPenalty: WORLD_ELEMENT_PENALTY,
	homeGround: HOME_GROUND_MULTIPLIER,
	// Pass 59: whole holds, so the card's factors add up
	wholeHolds: WHOLE_HOLDS,
	// Pass 69: support that carries weight
	supportGuard: SUPPORT_GUARD,
	supportSteadies: SUPPORT_STEADIES,
	supportMend: SUPPORT_MEND,
	worldsPerFrame: WORLDS_PER_FRAME,
	// The plain variant (docs/design/reclamation-one-number.md); 'graded' is the game as shipped
	combat: 'graded',
	plainHoldDivisor: PLAIN_HOLD_DIVISOR,
	plainHoldMin: PLAIN_HOLD_MIN,
	plainHoldMax: PLAIN_HOLD_MAX,
	plainStrike: PLAIN_STRIKE,
	plainSweep: PLAIN_SWEEP,
	plainMend: PLAIN_MEND,
	plainExchanges: PLAIN_EXCHANGES,
	plainElementStep: PLAIN_ELEMENT_STEP,
	plainElementMode: PLAIN_ELEMENT_MODE,
	plainGuard: PLAIN_GUARD,
	plainTie: PLAIN_TIE,
};

/*
	The plain variant as a RulesInput: hold is the only number, hits are fixed, the element and
	the world each move things one step, and a fight is simultaneous exchanges. Every other
	lever stays at its default, so the frames, sends, stake, clinch and tiebreak are unchanged.
*/
export const RULES_PLAIN: RulesInput = { combat: 'plain' };

// merges a caller's partial rules over the defaults, so a batch only names what it moves
function normalizeRules(rules: RulesInput | null | undefined): Rules {
	const r = rules || {};
	const roles = r.roles || {};
	const num = (value: unknown, fallback: number) => (typeof value === 'number' ? value : fallback);
	return {
		hiddenSends: r.hiddenSends !== undefined ? !!r.hiddenSends : DEFAULT_RULES.hiddenSends,
		trailingBonus: num(r.trailingBonus, DEFAULT_RULES.trailingBonus),
		speed: r.speed !== undefined ? !!r.speed : DEFAULT_RULES.speed,
		hiddenFirst: r.hiddenFirst !== undefined ? !!r.hiddenFirst : DEFAULT_RULES.hiddenFirst,
		roles: {
			sweep: roles.sweep !== undefined ? !!roles.sweep : true,
			bolster: roles.bolster !== undefined ? !!roles.bolster : true,
			shield: roles.shield !== undefined ? !!roles.shield : true,
		},
		holdFloor: num(r.holdFloor, DEFAULT_RULES.holdFloor),
		holdCeiling: num(r.holdCeiling, DEFAULT_RULES.holdCeiling),
		magnitudeScale: num(r.magnitudeScale, DEFAULT_RULES.magnitudeScale),
		sweepDiscount: num(r.sweepDiscount, DEFAULT_RULES.sweepDiscount),
		bolsterFloor: num(r.bolsterFloor, DEFAULT_RULES.bolsterFloor),
		armoredReduction: num(r.armoredReduction, DEFAULT_RULES.armoredReduction),
		shieldCap: (SHIELD_CAPS as readonly string[]).includes(r.shieldCap as string) ? (r.shieldCap as ShieldCap) : DEFAULT_RULES.shieldCap,
		// Pass 2 (assumptions 17 to 20)
		willful: r.willful !== undefined ? !!r.willful : DEFAULT_RULES.willful,
		willfulThreshold: num(r.willfulThreshold, DEFAULT_RULES.willfulThreshold),
		presenceScale: r.presenceScale !== undefined ? !!r.presenceScale : DEFAULT_RULES.presenceScale,
		instinctLanes: r.instinctLanes !== undefined ? !!r.instinctLanes : DEFAULT_RULES.instinctLanes,
		keenInstinct: num(r.keenInstinct, DEFAULT_RULES.keenInstinct),
		dullInstinct: num(r.dullInstinct, DEFAULT_RULES.dullInstinct),
		keenFightsHurt: num(r.keenFightsHurt, DEFAULT_RULES.keenFightsHurt),
		swiftMove: r.swiftMove !== undefined ? !!r.swiftMove : DEFAULT_RULES.swiftMove,
		swiftSpeed: num(r.swiftSpeed, DEFAULT_RULES.swiftSpeed),
		hurtAttacksLess: r.hurtAttacksLess !== undefined ? !!r.hurtAttacksLess : DEFAULT_RULES.hurtAttacksLess,
		bolsterRecovery: num(r.bolsterRecovery, DEFAULT_RULES.bolsterRecovery),
		// Pass 3 (assumptions 21 to 23)
		hiddenSendCost: num(r.hiddenSendCost, DEFAULT_RULES.hiddenSendCost),
		hiddenPower: num(r.hiddenPower, DEFAULT_RULES.hiddenPower),
		stake: r.stake !== undefined ? !!r.stake : DEFAULT_RULES.stake,
		draftPoolSize: num(r.draftPoolSize, DEFAULT_RULES.draftPoolSize),
		draftDistinctSpecies: r.draftDistinctSpecies !== undefined
			? !!r.draftDistinctSpecies : DEFAULT_RULES.draftDistinctSpecies,
		// Pass 5
		claimCounting: r.claimCounting === 'standing' || r.claimCounting === 'current'
			? r.claimCounting : DEFAULT_RULES.claimCounting,
		// Pass 6
		stakeTiming: r.stakeTiming === 'any-turn' || r.stakeTiming === 'before-first-send'
			? r.stakeTiming : DEFAULT_RULES.stakeTiming,
		// Pass 8
		pinning: r.pinning !== undefined ? !!r.pinning : DEFAULT_RULES.pinning,
		reachFirst: r.reachFirst !== undefined ? !!r.reachFirst : DEFAULT_RULES.reachFirst,
		// Pass 9
		sendable: num(r.sendable, DEFAULT_RULES.sendable),
		roundSendCap: num(r.roundSendCap, DEFAULT_RULES.roundSendCap),
		actFlip: r.actFlip !== undefined ? !!r.actFlip : DEFAULT_RULES.actFlip,
		shieldOwnSweeps: r.shieldOwnSweeps !== undefined ? !!r.shieldOwnSweeps : DEFAULT_RULES.shieldOwnSweeps,
		clashExchanges: Math.max(1, Math.floor(num(r.clashExchanges, DEFAULT_RULES.clashExchanges))),
		friendlyFire: r.friendlyFire !== undefined ? !!r.friendlyFire : DEFAULT_RULES.friendlyFire,
		elementMatchups: r.elementMatchups !== undefined ? !!r.elementMatchups : DEFAULT_RULES.elementMatchups,
		worldElementPenalty: num(r.worldElementPenalty, DEFAULT_RULES.worldElementPenalty),
		homeGround: num(r.homeGround, DEFAULT_RULES.homeGround),
		wholeHolds: r.wholeHolds !== undefined ? !!r.wholeHolds : DEFAULT_RULES.wholeHolds,
		supportGuard: num(r.supportGuard, DEFAULT_RULES.supportGuard),
		supportSteadies: r.supportSteadies !== undefined ? !!r.supportSteadies : DEFAULT_RULES.supportSteadies,
		supportMend: num(r.supportMend, DEFAULT_RULES.supportMend),
		worldsPerFrame: num(r.worldsPerFrame, DEFAULT_RULES.worldsPerFrame),
		combat: r.combat === 'plain' ? 'plain' : 'graded',
		plainHoldDivisor: num(r.plainHoldDivisor, DEFAULT_RULES.plainHoldDivisor),
		plainHoldMin: num(r.plainHoldMin, DEFAULT_RULES.plainHoldMin),
		plainHoldMax: num(r.plainHoldMax, DEFAULT_RULES.plainHoldMax),
		plainStrike: num(r.plainStrike, DEFAULT_RULES.plainStrike),
		plainSweep: num(r.plainSweep, DEFAULT_RULES.plainSweep),
		plainMend: num(r.plainMend, DEFAULT_RULES.plainMend),
		plainExchanges: Math.max(1, Math.floor(num(r.plainExchanges, DEFAULT_RULES.plainExchanges))),
		plainElementStep: num(r.plainElementStep, DEFAULT_RULES.plainElementStep),
		plainElementMode: r.plainElementMode === 'strongOnly' || r.plainElementMode === 'weakOnly' || r.plainElementMode === 'both'
			? r.plainElementMode : DEFAULT_RULES.plainElementMode,
		plainGuard: r.plainGuard === 'halve' || r.plainGuard === 'first' ? r.plainGuard : DEFAULT_RULES.plainGuard,
		plainTie: r.plainTie === 'standing' || r.plainTie === 'none' ? r.plainTie : DEFAULT_RULES.plainTie,
	};
}

export interface CreateMatchArgs {
	rosterA: XalianRecord[];
	rosterB: XalianRecord[];
	worlds: World[];
	seed: string | number;
	rules?: RulesInput | null;
}

export function createMatch({ rosterA, rosterB, worlds, seed, rules }: CreateMatchArgs): MatchState {
	validateRosterInput(rosterA, 'rosterA');
	validateRosterInput(rosterB, 'rosterB');
	/*
		PASS 46. The two sides may not share a record id. The engine finds a creature by its id
		across the whole board (liveness, pins, status sources, the forecast), so a shared id
		makes one side's creature answer for the other's. The simulator's --mirror mode handed
		both sides the same array, and the proctor mirror read A 30.5 percent against B over
		1000 matches (seed 7) until it was caught; with distinct ids it reads even.
	*/
	const idsA = new Set(rosterA.map((r) => r.id));
	if (rosterB.some((r) => idsA.has(r.id))) {
		throw new ExpeditionRuleError('SHARED_RECORD_IDS', 'rosterA and rosterB share a record id; each side needs its own pieces');
	}
	validateWorldsInput(worlds);

	let rngState = createRngState(seed);

	// the rules decide the frame width, so they are normalized before the worlds are dealt
	const normalized = normalizeRules(rules);

	const { frames, nextState: afterFrames } = drawFrames(worlds, rngState, normalized.worldsPerFrame);
	rngState = afterFrames;

	const { value: starterRoll, nextState: afterStarter } = nextInt(rngState, 2);
	rngState = afterStarter;
	const starter: Seat = starterRoll === 0 ? 'A' : 'B';

	const playerState = (roster: XalianRecord[]): PlayerState => ({
		roster: roster.slice(), // records never sent; shrinks as records are sent
		sentCount: 0,
		holding: [], // record ids currently holding a won site (stay in that world's model)
		downed: [], // record ids downed out of the expedition (returned to owner post-match)
		withdrawn: [], // record ids withdrawn from lost/tied sites (out of the expedition)
		passed: false,
		firstPasser: false,
		sitesWon: 0,
		// the stake is once per Proving, not once per round (assumption 22)
		stakeUsed: false,
	});

	return {
		seed,
		rngState,
		rules: normalized,
		frames,
		frameIndex: 0,
		players: { A: playerState(rosterA), B: playerState(rosterB) },
		board: emptyBoardForFrame(frames[0]),
		// per-frame: record ids that have used their one swift move this round (assumption
		// 20 replaced the vanguard fall-back with this)
		swiftMoved: { A: [], B: [] },
		// per-frame send counts, kept apart from players[x].sentCount (which is the whole
		// Proving's sendable cap): the stake is legal only before a handler's FIRST send
		// of the round (assumption 22).
		sentThisFrame: { A: 0, B: 0 },
		trailingBonus: { A: 0, B: 0 }, // per-frame: extra sends the trailing seat gets this round only (ROSTER_TRAILING_BONUS)
		phase: 'deploy',
		starter,
		turn: starter,
		resolutionLog: [],
		winner: null,
		matchEndReason: null,
	};
}

// ---------------------------------------------------------------------------
// board helpers
// ---------------------------------------------------------------------------

function currentFrame(state: MatchState): Frame {
	return state.frames[state.frameIndex];
}

function siteById(frame: Frame, siteId: string): FrameSite | null {
	return frame.sites.find((s) => s.id === siteId) || null;
}

// every creature-on-board entry across all sites for one player
function boardEntriesFor(state: MatchState, player: Seat): BoardEntry[] {
	const frame = currentFrame(state);
	const entries: BoardEntry[] = [];
	frame.sites.forEach((site) => {
		state.board[site.id][player].forEach((entry) => entries.push(entry));
	});
	return entries;
}

function allBoardEntries(state: MatchState): BoardEntry[] {
	return [...boardEntriesFor(state, 'A'), ...boardEntriesFor(state, 'B')];
}

function findEntry(state: MatchState, recordId: string): { entry: BoardEntry; site: FrameSite; player: Seat } | null {
	const frame = currentFrame(state);
	for (const site of frame.sites) {
		for (const player of ['A', 'B'] as Seat[]) {
			const found = state.board[site.id][player].find((e) => e.recordId === recordId);
			if (found) {
				return { entry: found, site, player };
			}
		}
	}
	return null;
}

function recordById(state: MatchState, player: Seat, recordId: string): XalianRecord | null {
	return state.players[player].roster.find((r) => r.id === recordId)
		|| allBoardEntries(state).map((e) => e.record).find((r) => r.id === recordId)
		|| null;
}

// pack-bonded/solitary counts at a site: kin = same species, ally = any other creature on
// the same side at the same site. A creature still hidden is not company anyone can stand
// with, so it is left out until it reveals at Resolve.
function siteCompanions(state: MatchState, site: FrameSite, player: Seat, excludingRecordId: string): BoardEntry[] {
	return state.board[site.id][player].filter(
		(e) => e.recordId !== excludingRecordId && !e.hidden && !e.downed,
	);
}

// the role a board entry actually plays under this match's rules (a role switched off by
// rules.roles degrades, see creatureOnTable.roleOf)
function roleOfEntry(state: MatchState, entry: BoardEntry): Role {
	/*
		PASS 25 (act flip). The role the HANDLER chose at send wins over the record's natural
		one, while the lever is on and only for a role the record can support.

		This function is why the first version of act flip failed its paint check: the choice
		was stored on the entry and honoured by `prepare`, and then recomputeHoldsAtSite called
		this on every company change and wrote the natural role straight back over it. The
		picker registered the press, the send carried the choice, and the board still said
		sweep. Found by printing the board entry after the send rather than by reading the
		send path.
	*/
	const rules = rulesOf(state);
	if (rules.actFlip && entry.chosenRole) {
		const legal = flippableRolesOf(entry.record, rules);
		if (legal.includes(entry.chosenRole as Role)) {
			return entry.chosenRole as Role;
		}
	}
	return roleOf(entry.record, rules);
}

/*
	Bolster (docs/design/reclamation-base-redesign.md assumption 8): while a bolsterer
	stands at a site, every ally there, the bolsterer included, has its hold recomputed
	with one grade less strain, and an ally already comfortable gains rules.bolsterFloor.
	Bolsters never stack: one bolsterer and three bolsterers lift exactly one grade. A
	bolsterer still hidden does not bolster, for the same reason it is not company.
*/
function bolsterersAtSite(state: MatchState, site: FrameSite, player: Seat): BoardEntry[] {
	return state.board[site.id][player].filter(
		(e) => !e.hidden && !e.downed && roleOfEntry(state, e) === ROLE.BOLSTER,
	);
}

function bolsterAtSite(state: MatchState, site: FrameSite, player: Seat): boolean {
	return bolsterersAtSite(state, site, player).length > 0;
}

/*
	The bolster in force at a site: the strongest presence standing there, since bolsters
	never stack (assumption 8) and charisma prices what one restores (assumption 17). Two
	bolsterers lift exactly one grade, at the better charisma of the two.
*/
function bolsterInForce(state: MatchState, site: FrameSite, player: Seat): { recordId: string; scale: number } | null {
	const rules = rulesOf(state);
	let best: { recordId: string; scale: number } | null = null;
	bolsterersAtSite(state, site, player).forEach((e) => {
		const scale = presenceScaleOf(e.record, rules);
		if (!best || scale > best.scale) {
			best = { recordId: e.recordId, scale };
		}
	});
	return best;
}

// the hold options for one entry: pack/solitary company, bolster, and the match rules
function holdOptionsFor(state: MatchState, entry: BoardEntry, site: FrameSite) {
	const companions = siteCompanions(state, site, entry.player, entry.recordId);
	const bolster = bolsterInForce(state, site, entry.player);
	return {
		packBondedKinAtSite: companions.filter((c) => c.record.species === entry.record.species).length,
		solitaryAlliesAtSite: companions.length,
		bolstered: !!bolster,
		bolsterScale: bolster ? bolster.scale : 1,
		rules: rulesOf(state),
		/*
			PASS 25 (act flip). The role the handler named at send, carried on the board entry
			and applied here, so EVERY reading of this creature for the rest of the round uses
			the same role: its blow, its hold contribution, the board the player sees, and the
			bot's own preview. One place, so they cannot disagree.
		*/
		chosenRole: entry.chosenRole || null,
	};
}

/*
	recomputeHoldsAtSite(state, site) - mutates the entries at one site in place.

	Assumption 5 makes `currentHold` a real number on the entry, set at arrival and
	reduced by blows. `fullHold` is what the creature would hold if it had taken nothing;
	`damage` is what has been taken off it this round; `currentHold` is the difference.
	Splitting it this way is what lets the site be recomputed whenever its company changes
	(an arrival, a departure, a down) without either forgetting damage already dealt or
	double-counting it, which assumption 8 requires of bolster.
*/
function recomputeHoldsAtSite(state: MatchState, site: FrameSite): void {
	(['A', 'B'] as Seat[]).forEach((player) => {
		state.board[site.id][player].forEach((entry) => {
			if (entry.downed) {
				return;
			}
			const { value } = holdAtSite(entry.record, site, site.world, holdOptionsFor(state, entry, site));
			entry.fullHold = round1(value);
			entry.damage = round1(entry.damage || 0);
			entry.currentHold = round1(entry.fullHold - entry.damage);
			entry.role = roleOfEntry(state, entry);
			entry.bolstered = !plainOn(rulesOf(state)) && bolsterAtSite(state, site, entry.player);
			// "hurt" is only the word for a creature hit and still standing
			// (assumption 6); it is derived, never stored as a status
			entry.hurt = entry.damage > 0 && entry.currentHold > 0;
		});
	});
}

// every site of the current frame, recomputed. Returns a NEW state with a cloned board,
// so the deploy-phase action functions keep their "return a new state" contract.
function withRecomputedHolds(state: MatchState): MatchState {
	const next = { ...state, board: cloneBoard(state.board) };
	currentFrame(next).sites.forEach((site) => recomputeHoldsAtSite(next, site));
	return next;
}

// ---------------------------------------------------------------------------
// legality: sendable creatures
// ---------------------------------------------------------------------------

// The sendable cap for a round: SENDABLE, plus ROSTER_TRAILING_BONUS for the round
// immediately after a round this player finished trailing on worlds held (Pass 2's
// trailing-seat compensation - see judge()'s trailingBonus computation). state.trailingBonus
// is per-frame and defaults to 0 for both sides on frame 1 and whenever the two sides are
// level, so a match that never trails plays exactly as it did before this lever shipped.
function sendableCapFor(state: MatchState, player: Seat): number {
	const bonus = (state.trailingBonus && state.trailingBonus[player]) || 0;
	// pass 9: the send budget is a lever, so the sends-per-world ratio can be swept
	const whole = rulesOf(state).sendable + bonus;
	/*
		PASS 24. The per-round cap (ROUND_SEND_CAP). `sendable` is a whole-Proving budget and
		nothing made a handler save any of it, so round three opened with 4.8 creatures in hand
		and 3.8 sends affordable and half its decisions had one dominant answer. A cap on what
		one ROUND may spend leaves something for the last one.

		It is expressed as a ceiling on the running total rather than a separate counter, so
		every guard that already reads this cap (hasLegalSend, sendableRoster, the send itself,
		the bot's remainingSends) obeys it without a second rule to keep in step.
	*/
	const perRound = rulesOf(state).roundSendCap;
	if (!perRound || perRound <= 0) {
		return whole;
	}
	const sentThisFrame = (state.sentThisFrame && state.sentThisFrame[player]) || 0;
	const alreadySent = state.players[player].sentCount;
	return Math.min(whole, alreadySent + Math.max(0, perRound - sentThisFrame));
}

/*
	Does this creature arrive hidden? The whole of concealment since pass 4b (assumption
	27): a stealthy creature arrives hidden, everyone else arrives in the open, and the
	hiddenSends ablation takes concealment out of the game for both seats. No handler
	chooses this.
*/
function arrivesHidden(record: XalianRecord, rules: Rules): boolean {
	return !!rules.hiddenSends && traitKeywordsOf(record).includes('stealthy');
}

/*
	The send cost for one record, against the round's sendable cap: rules.hiddenSendCost when
	it arrives hidden (assumption 21; 1 since pass 4, so a hidden send is priced like any
	other), 1 otherwise. The hidden flag is derived, not chosen (pass 4b, assumption 27).

	Pass 33 removed the second price that used to live here, the returned-creature cost. With
	no creature ever coming back from a lost world there is nothing to charge it to.
*/
function sendCostFor(playerState: PlayerState, recordId: string, rules: Rules = DEFAULT_RULES): number {
	const record = playerState.roster.find((r) => r.id === recordId);
	const hidden = !!record && arrivesHidden(record, rules);
	return hidden && typeof rules.hiddenSendCost === 'number' ? rules.hiddenSendCost : 1;
}

/*
	The records this handler could still send. Since pass 4b (assumption 27) concealment is
	derived rather than chosen, so a stealthy creature's send has exactly one price and
	this list can be exact: a creature the remaining cap cannot afford at its OWN cost is
	simply not sendable. Before pass 4b a stealthy creature too expensive to hide could
	still be sent in the open, so this list was deliberately priced at the open cost; that
	escape hatch is gone with the choice.
*/
function sendableRoster(playerState: PlayerState, cap: number, rules: Rules = DEFAULT_RULES): XalianRecord[] {
	if (playerState.sentCount >= cap) {
		return [];
	}
	const remaining = cap - playerState.sentCount;
	return playerState.roster.filter((r) => sendCostFor(playerState, r.id, rules) <= remaining);
}

export function hasLegalSend(state: MatchState, player: Seat): boolean {
	if (state.phase != 'deploy') {
		return false;
	}
	const p = state.players[player];
	if (p.passed) {
		return false;
	}
	return sendableRoster(p, sendableCapFor(state, player), rulesOf(state)).length > 0;
}

// ---------------------------------------------------------------------------
// Deploy phase
// ---------------------------------------------------------------------------

function isPlayersDeployTurn(state: MatchState, player: Seat): boolean {
	return state.phase === 'deploy' && state.turn === player;
}

/*
	send(state, handler, recordId, siteId, hidden?)

	Only in deploy, only on your turn, only if fewer than the round's sendable cap (SENDABLE,
	plus ROSTER_TRAILING_BONUS if this player is compensated as this round's trailing seat)
	sent so far by you. Any number of creatures may stand at a site.

	The rulebook sentence is "A stealthy creature arrives hidden". Since pass 4b
	(assumption 27) concealment is not a decision a handler makes: the hidden flag is
	derived from the creature's own traits and the hiddenSends lever, never from the
	caller. The fifth argument is IGNORED and kept only so existing callers compile; it
	will be dropped once nothing passes it. The rival learns that something was sent, not
	which creature or where, until the Clash reveals it.
*/
export function send(state: MatchState, handler: Seat, recordId: string, siteId: string, _hidden = false, chosenRole: string | null = null): MatchState | null {
	if (!isPlayersDeployTurn(state, handler)) {
		return null;
	}
	const p = state.players[handler];
	if (p.passed) {
		return null;
	}
	const record = p.roster.find((r) => r.id === recordId);
	if (!record) {
		return null;
	}
	/*
		PASS 7. Nick's ruling: a creature carrying capabilities this game cannot express is
		explicitly UNAVAILABLE here rather than silently misread as a plain strike. A record
		with no action the table can speak has no role, so it cannot be sent; the bench shows
		it unavailable with the reason (creatureOnTable.unavailabilityOf).

		No creature in the current content is unfieldable (400 records, 0 unfieldable), so
		this guard costs nothing today and is the safety the day content produces an effect
		family the table has no rule for.
	*/
	if (!isFieldable(record)) {
		return null;
	}
	const frame = currentFrame(state);
	const site = siteById(frame, siteId);
	if (!site) {
		return null;
	}
	// derived, not chosen (pass 4b): a stealthy creature arrives hidden unless the
	// hiddenSends ablation has taken concealment out of the game, in which case everyone
	// arrives in the open. A send never becomes illegal for this reason any more.
	const hidden = arrivesHidden(record, rulesOf(state));
	// the price of hiding (assumption 21) is charged against the round's cap - illegal if
	// there is not enough of it left for this send.
	const cost = sendCostFor(p, recordId, rulesOf(state));
	if (p.sentCount + cost > sendableCapFor(state, handler)) {
		return null;
	}

	return advanceDeployTurn(placeEntry(state, handler, record, siteId, hidden, cost, chosenRole), handler);
}

/*
	placeEntry: the send's effect on the board and the roster, without the turn. Shared by
	send() and forecastSend() so the forecast of a send is the send, exactly.
*/
function placeEntry(state: MatchState, handler: Seat, record: XalianRecord, siteId: string, hidden: boolean, cost: number, chosenRole: string | null): MatchState {
	const p = state.players[handler];
	const recordId = record.id;
	const sentIndex = p.sentCount;
	const entry: BoardEntry = {
		recordId,
		record,
		player: handler,
		siteId,
		hidden,
		sentIndex,
		downed: false,
		/*
			PASS 25 (act flip): the role the handler chose for this creature, honoured only
			while rules.actFlip is on and only when the record can actually support it
			(flippableRolesOf). Null is the natural role, which is every send before this pass.
		*/
		chosenRole: rulesOf(state).actFlip ? chosenRole || null : null,
		// filled in by recomputeHoldsAtSite immediately below, and again whenever the
		// company at this site changes
		fullHold: 0,
		currentHold: 0,
		damage: 0,
		role: roleOf(record, rulesOf(state)),
		hurt: false,
		bolstered: false,
	};

	const nextRoster = p.roster.filter((r) => r.id !== recordId);
	const nextPlayers = {
		...state.players,
		[handler]: { ...p, roster: nextRoster, sentCount: p.sentCount + cost },
	};

	const nextBoard = {
		...state.board,
		[siteId]: {
			...state.board[siteId],
			[handler]: [...state.board[siteId][handler], entry],
		},
	};

	const nextSentThisFrame = {
		...(state.sentThisFrame || { A: 0, B: 0 }),
		[handler]: ((state.sentThisFrame && state.sentThisFrame[handler]) || 0) + 1,
	};

	return withRecomputedHolds({
		...state, players: nextPlayers, board: nextBoard, sentThisFrame: nextSentThisFrame,
	});
}

/*
	forecastSend(state, handler, recordId, siteId, chosenRole?) -> forecast | null

	PASS 52 (the glance redesign). What the Clash would leave standing if `handler` sent
	this creature to this world now: the send placed exactly as send() places it, then
	forecastClash() on the result, so the opponent's hidden sends stay hidden. It answers
	"what would this creature do there", not "may I send it": whose turn it is, a pass and
	the send cap are not checked, because the bench shows every creature's worth at every
	world all the time, the rival's turn included. Null outside Deploy, for a creature not
	in the handler's hand, one the table cannot field, or a site not in this round.
*/
export function forecastSend(state: MatchState, handler: Seat, recordId: string, siteId: string, chosenRole: string | null = null): Record<string, ClashForecast> | null {
	if (!state || state.phase !== 'deploy') {
		return null;
	}
	const p = state.players[handler];
	const record = p.roster.find((r) => r.id === recordId);
	if (!record || !isFieldable(record)) {
		return null;
	}
	if (!siteById(currentFrame(state), siteId)) {
		return null;
	}
	const placed = placeEntry(state, handler, record, siteId, arrivesHidden(record, rulesOf(state)), sendCostFor(p, recordId, rulesOf(state)), rulesOf(state).actFlip ? chosenRole || null : null);
	return forecastClash(placed, handler);
}

/*
	pass(state, handler) - permanent for the round. When both have passed the round
	RESOLVES and is JUDGED in this one call (see the phase note in the file header), so
	the state that comes back is either the next round's deploy or 'matchEnd'.
*/
export function pass(state: MatchState, handler: Seat): MatchState | null {
	if (!isPlayersDeployTurn(state, handler)) {
		return null;
	}
	const p = state.players[handler];
	if (p.passed) {
		return null;
	}
	// the first to pass this world is recorded for the end-of-match tiebreak
	const firstPasser = !state.players[otherPlayer(handler)].passed;
	const nextPlayers = { ...state.players, [handler]: { ...p, passed: true, firstPasser } };
	let nextState = { ...state, players: nextPlayers };

	const bothPassed = nextState.players.A.passed && nextState.players.B.passed;
	if (bothPassed) {
		return runResolveAndJudge(nextState);
	}
	return advanceDeployTurnAfterPass(nextState, handler);
}

// the deploy end: Resolve then Judge, in one step, exactly as commitOrders used to run
// them before the Orders phase was removed (assumption 1).
function runResolveAndJudge(state: MatchState): MatchState {
	return judge(resolve({ ...state, phase: 'resolve', turn: null }));
}

/*
	forecastClash(state, handler) -> { [recordId]: { hold, downed, before } } | null

	PASS 38. What the Clash would leave standing if the round ended now, as `handler` can
	know it: the engine's own resolve and the Ruling's bolster recovery, run on a copy of
	the board with the opponent's hidden sends taken off, so the forecast never reveals
	what the table hides. Two blind critics watched a world read 32 and rule at 20, and a
	creature marked to fall survive because its slower attacker fell first; a forecast
	built from each attack alone could not know the order, the shields or the recovery.
	Resolve draws no randomness, so with nothing hidden the forecast is the Ruling exactly
	(forecastClash.test.ts holds it to that). Every entry on the copy is keyed, downed
	ones at hold 0. Null outside Deploy. The state passed in is not touched.

	PASS 54. `before` is the hold each creature goes into the Clash with, so a world's
	standing can draw what it holds now and what the Clash would leave of it from one call.
*/
export interface ClashForecast { hold: number; downed: boolean; before: number }
export function forecastClash(state: MatchState, handler: Seat): Record<string, ClashForecast> | null {
	const run = forecastRun(state, handler);
	if (!run) {
		return null;
	}
	const { copy, board, resolved } = run;
	const out: Record<string, ClashForecast> = {};
	currentFrame(state).sites.forEach((site) => {
		(['A', 'B'] as Seat[]).forEach((player) => {
			board[site.id][player].forEach((e) => {
				const after = resolved.board[site.id][player].find((x) => x.recordId === e.recordId);
				// resolve() works on its own clone of the board, so `e` is still the entry going in
				const before = currentHoldOf(copy, e);
				out[e.recordId] = after && !after.downed
					? { hold: currentHoldOf(resolved, after), downed: false, before }
					: { hold: 0, downed: true, before };
			});
		});
	});
	return out;
}

/*
	PASS 72, PLACEMENT STACKS (docs/design/reclamation-placement-stacks.md). Nick, 2026-09-28, on
	a forecast that said his creature "acts first" and falls: "during this placement phase,
	everything should just stack and the details that are shown should not imply that something
	will play out one way or another because we won't really know how something will play out
	until all creatures are placed and both players are passed."

	forecastStanding(state, handler) -> { [recordId]: { hold, downed: false, before } } | null

	What every creature `handler` can see holds as the board stands, stacked, with no Clash run:
	its hold at its world with its home, the world, the climate and the creatures beside it, the
	same number forecastClash() calls `before`. The opponent's hidden sends stay hidden. `hold`
	equals `before` and nothing is downed, so a table built for forecastClash() reads it as a
	board where nothing has fought yet. Null outside Deploy.
*/
export function forecastStanding(state: MatchState, handler: Seat): Record<string, ClashForecast> | null {
	const copy = forecastCopy(state, handler);
	if (!copy) {
		return null;
	}
	const out: Record<string, ClashForecast> = {};
	currentFrame(state).sites.forEach((site) => {
		(['A', 'B'] as Seat[]).forEach((player) => {
			copy.board[site.id][player].forEach((e) => {
				const before = currentHoldOf(copy, e);
				out[e.recordId] = { hold: before, downed: false, before };
			});
		});
	});
	return out;
}

// pass 72: forecastStanding() with this creature sent there, placed exactly as send() places it
export function forecastSendStanding(state: MatchState, handler: Seat, recordId: string, siteId: string, chosenRole: string | null = null): Record<string, ClashForecast> | null {
	if (!state || state.phase !== 'deploy') {
		return null;
	}
	const p = state.players[handler];
	const record = p.roster.find((r) => r.id === recordId);
	if (!record || !isFieldable(record) || !siteById(currentFrame(state), siteId)) {
		return null;
	}
	const placed = placeEntry(state, handler, record, siteId, arrivesHidden(record, rulesOf(state)), sendCostFor(p, recordId, rulesOf(state)), rulesOf(state).actFlip ? chosenRole || null : null);
	return forecastStanding(placed, handler);
}

// the forecast's resolve, on a copy of the board with the opponent's hidden sends taken off
function forecastRun(state: MatchState, handler: Seat): { copy: MatchState; board: Board; resolved: MatchState } | null {
	const copy = forecastCopy(state, handler);
	if (!copy) {
		return null;
	}
	const resolved = resolve(copy);
	applyBolsterRecovery(resolved);
	return { copy, board: copy.board, resolved };
}

// the board as `handler` can see it, ready to resolve: the opponent's hidden sends taken off
function forecastCopy(state: MatchState, handler: Seat): MatchState | null {
	if (!state || state.phase !== 'deploy') {
		return null;
	}
	const opponent = otherPlayer(handler);
	const board = cloneBoard(state.board);
	Object.keys(board).forEach((siteId) => {
		board[siteId][opponent] = board[siteId][opponent].filter((e) => !e.hidden);
		(['A', 'B'] as Seat[]).forEach((player) => {
			board[siteId][player] = board[siteId][player].map((e) => ({ ...e, statuses: (e.statuses || []).map((a) => ({ ...a })) }));
		});
	});
	const copy: MatchState = {
		...state,
		phase: 'resolve',
		turn: null,
		players: { A: { ...state.players.A }, B: { ...state.players.B } },
		board,
		resolutionLog: [],
	};
	return copy;
}

/*
	PASS 61. forecastSendBlows(state, handler, recordId, siteId, chosenRole?) ->
	{ taken, downs, recovered } | null

	What the forecast Clash would do to the creature sent, and what it would do, read from
	the forecast's own resolution log: the blows that land on it (by whom, how much in all
	across the exchanges, and whether it falls), what its conditions cost it, what a bolster
	gives back, and the creatures it would down. Nick, 2026-09-24: "for ones where the
	creature is affected by something, we need to do a better job explaining what that
	effect is and why". The card and the ghost printed the Clash's toll as a bare "-3"; this
	names the fight behind it. Built on forecastSend's placement, so the opponent's hidden
	sends stay hidden here too. `recovered` is what a bolster or a mending condition gives
	back (a blow is summed over every exchange it lands in, `count` of them), and `unlifted`
	what it loses with no blow at all, when a bolster or kin of yours beside
	it falls and its lift goes with it (`alliesDowned`); the blows, less what is given back, plus
	that, are the toll the forecast prints. The order of the fight comes too: `first` when it
	acts before any rival there, `hurt` on a blow from an attacker already hit (a hurt attacker
	lands less), `dealt`, what it lands on each creature, and `downsBeforeActing`, the creatures
	it downs before they act at all.

	PASS 67. Who goes first, for every case. Nick, on two creatures sent against Kosanos, one
	forecast to fall and one to win: "How does one of them decide that my creature would win the
	fight and the other one decides that my creature would lose?" The words said "it acts first"
	for the winner and nothing for the loser. So: `before` on a blow that lands before the
	creature's own first attack (it never attacking counts as never), `strikes` when the creature
	attacks at all (a bolster or a shield never swings, so nothing it does weakens an attacker
	first), and `fallsBeforeActing` when it is downed before its own turn comes.
*/
export interface ForecastBlow { by: string | null; power: number; count: number; roles: string[]; downs: boolean; statuses?: string[]; hurt?: boolean; before?: boolean; matchup?: number }
export interface ForecastHit { to: string; power: number; count: number; downs: boolean; matchup?: number }
export interface ForecastBlows {
	taken: ForecastBlow[]; dealt: ForecastHit[]; downs: string[]; downsBeforeActing: string[]; recovered: number; falls: boolean;
	unlifted: number; alliesDowned: string[]; first: boolean; strikes: boolean; fallsBeforeActing: boolean;
	/** pass 69: what a support creature's guard took off the blows it takes, and whose guard */
	guardedOff: number; guardBy: string | null;
	/** pass 69: the statuses it shrugged off, and who steadied it */
	shrugged: string[]; steadiedBy: string | null;
}
export function forecastSendBlows(state: MatchState, handler: Seat, recordId: string, siteId: string, chosenRole: string | null = null): ForecastBlows | null {
	if (!state || state.phase !== 'deploy') {
		return null;
	}
	const p = state.players[handler];
	const record = p.roster.find((r) => r.id === recordId);
	if (!record || !isFieldable(record) || !siteById(currentFrame(state), siteId)) {
		return null;
	}
	const placed = placeEntry(state, handler, record, siteId, arrivesHidden(record, rulesOf(state)), sendCostFor(p, recordId, rulesOf(state)), rulesOf(state).actFlip ? chosenRole || null : null);
	const run = forecastRun(placed, handler);
	if (!run) {
		return null;
	}
	const taken: ForecastBlow[] = [];
	const byAttacker = new Map<string, ForecastBlow>();
	const dealt: ForecastHit[] = [];
	const byTarget = new Map<string, ForecastHit>();
	const downs: string[] = [];
	// fell before it acted: its turn lapsed, and it never acted in an earlier exchange either
	const lapsed = new Set<string>();
	const acted = new Set<string>();
	// who has been hit so far, so a blow from an attacker already hurt says why it lands less
	const struck = new Set<string>();
	const theirs = new Set(run.board[siteId][otherPlayer(handler)].map((e) => e.recordId));
	let ourFirst = Infinity;
	let theirFirst = Infinity;
	let recovered = 0;
	let falls = false;
	let guardedOff = 0;
	let guardBy: string | null = null;
	const shrugged: string[] = [];
	let steadiedBy: string | null = null;
	(run.resolved.resolutionLog || []).forEach((event, index) => {
		if (event.site !== siteId) {
			return;
		}
		if (event.type === 'attack' && event.target === recordId && event.guarded && typeof event.unguarded === 'number' && typeof event.power === 'number') {
			guardedOff = round1(guardedOff + (event.unguarded as number) - (event.power as number));
			guardBy = String(event.guarded);
		}
		if (event.type === 'status' && event.target === recordId && event.shrugged) {
			if (!shrugged.includes(String(event.status))) shrugged.push(String(event.status));
			steadiedBy = String(event.shrugged);
		}
		if (event.type === 'attack' && event.outcome === 'lapsed') {
			lapsed.add(String(event.recordId));
		} else if (event.type === 'attack') {
			acted.add(String(event.recordId));
			if (event.recordId === recordId) ourFirst = Math.min(ourFirst, index);
			if (theirs.has(String(event.recordId))) theirFirst = Math.min(theirFirst, index);
		}
		if (event.type === 'attack' && event.target === recordId && typeof event.power === 'number' && event.power > 0 && (event.outcome === 'hurt' || event.outcome === 'downed')) {
			const by = String(event.recordId);
			const blow = byAttacker.get(by) || { by, power: 0, count: 0, roles: [], downs: false, hurt: struck.has(by), before: index < ourFirst, matchup: typeof event.matchup === 'number' ? event.matchup as number : 1 };
			blow.power = round1(blow.power + (event.power as number));
			blow.count += 1;
			if (!blow.roles.includes(String(event.role))) blow.roles.push(String(event.role));
			if (event.outcome === 'downed') { blow.downs = true; falls = true; }
			if (!byAttacker.has(by)) { byAttacker.set(by, blow); taken.push(blow); }
		} else if (event.type === 'attrition' && event.recordId === recordId && typeof event.amount === 'number' && event.amount > 0) {
			taken.push({ by: null, power: round1(event.amount as number), count: 1, roles: [], downs: event.outcome === 'downed', statuses: (event.statuses as string[]) || [] });
			if (event.outcome === 'downed') falls = true;
		} else if (event.type === 'attack' && event.recordId === recordId && event.target && typeof event.power === 'number' && event.power > 0 && (event.outcome === 'hurt' || event.outcome === 'downed')) {
			// what it lands, on whom, across the exchanges
			const to = String(event.target);
			const hit = byTarget.get(to) || { to, power: 0, count: 0, downs: false, matchup: typeof event.matchup === 'number' ? event.matchup as number : 1 };
			hit.power = round1(hit.power + (event.power as number));
			hit.count += 1;
			if (!byTarget.has(to)) { byTarget.set(to, hit); dealt.push(hit); }
			if (event.outcome === 'downed') {
				hit.downs = true;
				if (!downs.includes(to)) downs.push(to);
			}
		} else if ((event.type === 'recover' || event.type === 'mending') && event.recordId === recordId && typeof event.amount === 'number') {
			recovered = round1(recovered + (event.amount as number));
		}
		if ((event.type === 'attack' || event.type === 'attrition') && (event.outcome === 'hurt' || event.outcome === 'downed')) {
			struck.add(String(event.type === 'attack' ? event.target : event.recordId));
		}
	});
	// what it loses with no blow at all: the lift of a bolster or of kin of yours that fall beside it
	const entry = run.board[siteId][handler].find((e) => e.recordId === recordId);
	const after = run.resolved.board[siteId][handler].find((e) => e.recordId === recordId);
	const alliesDowned = run.board[siteId][handler]
		.filter((e) => e.recordId !== recordId)
		.filter((e) => {
			const out = run.resolved.board[siteId][handler].find((x) => x.recordId === e.recordId);
			return !out || out.downed;
		})
		.map((e) => e.recordId);
	let unlifted = 0;
	if (entry && after && !after.downed) {
		const landed = taken.reduce((sum, b) => sum + b.power, 0);
		const toll = currentHoldOf(run.copy, entry) - currentHoldOf(run.resolved, after);
		unlifted = Math.max(0, round1(toll - (landed - recovered)));
	}
	const strikes = ourFirst < Infinity || lapsed.has(recordId);
	return {
		taken,
		dealt,
		downs,
		downsBeforeActing: downs.filter((id) => lapsed.has(id) && !acted.has(id)),
		recovered,
		falls,
		unlifted,
		alliesDowned,
		first: ourFirst < theirFirst,
		strikes,
		fallsBeforeActing: falls && lapsed.has(recordId) && !acted.has(recordId),
		guardedOff,
		guardBy,
		shrugged,
		steadiedBy,
	};
}

/*
	stakeWorld(state, handler, siteId) -> new state, or null

	THE STAKE (docs/design/reclamation-base-redesign.md assumption 22), the first comeback
	avenue that is a chosen risk rather than a gift. Once per Proving, before that handler's
	first send of the round, a handler may stake one of the round's three worlds: at the
	Ruling that world counts STAKE_SITE_VALUE toward the Charter for whoever holds it, and
	STAKE_BOTH_VALUE when both handlers staked the same one. A tie counts nothing, exactly
	as a tied world always has, and the clinch at SITES_TO_CLINCH is unchanged, so a stake
	can end a Proving early for EITHER side. That symmetry is the whole point: the trailing
	handler doubles a world it thinks it can hold, and doubles the loss if it cannot.

	It does NOT spend the turn and it is not gated on whose turn it is: staking is a
	declaration, not an action of the Deploy alternation, so either handler may stake at any
	point in Deploy before its own first send of that round.

	Illegal if: phase is not deploy, rules.stake is off, this handler has already staked
	this Proving, this frame already carries an entry for this handler, this handler has
	passed, this handler has already sent this round, or the site is not one of this
	frame's three.
*/
export function stakeWorld(state: MatchState, handler: Seat, siteId: string): MatchState | null {
	if (state.phase !== 'deploy') {
		return null;
	}
	const rules = rulesOf(state);
	if (!rules.stake) {
		return null;
	}
	const p = state.players[handler];
	if (!p || p.passed || p.stakeUsed) {
		return null;
	}
	// Pass 6: 'before-first-send' keeps the stake a forecast made before any creature
	// stands; 'any-turn' lets it be a read of a board the handler can already see. The
	// once-per-Proving limit and the symmetry are unchanged either way.
	if (rules.stakeTiming === 'before-first-send'
		&& ((state.sentThisFrame && state.sentThisFrame[handler]) || 0) > 0) {
		return null;
	}
	const frame = currentFrame(state);
	const stakes = frame.stakes || {};
	if (stakes[handler]) {
		return null;
	}
	if (!siteById(frame, siteId)) {
		return null;
	}

	const nextFrames = state.frames.map((f, i) => (
		i === state.frameIndex ? { ...f, stakes: { ...stakes, [handler]: siteId } } : f
	));
	return {
		...state,
		frames: nextFrames,
		players: { ...state.players, [handler]: { ...p, stakeUsed: true } },
		resolutionLog: [...state.resolutionLog, {
			type: 'stake', handler, site: siteId, round: state.frameIndex,
		}],
	};
}

// the sites this handler may still stake this round: empty once it has staked, sent, or
// passed, or where the rule is off. Own side only in spirit, though a stake is public the
// moment it is made.
export function stakeableSiteIdsFor(state: MatchState, handler: Seat): string[] {
	if (state.phase !== 'deploy' || !rulesOf(state).stake) {
		return [];
	}
	const p = state.players[handler];
	if (!p || p.passed || p.stakeUsed) {
		return [];
	}
	if (rulesOf(state).stakeTiming === 'before-first-send'
		&& ((state.sentThisFrame && state.sentThisFrame[handler]) || 0) > 0) {
		return [];
	}
	return currentFrame(state).sites.map((site) => site.id);
}

/*
	moveSwift(state, handler, recordId, siteId)

	"Swift creatures move" (docs/design/reclamation-base-redesign.md assumption 20, which
	replaced the vanguard fall-back: a rule the player could not see a reason for became a
	property of speed). On your own turn during Deploy, before sending or passing, you may
	move one of your creatures that is `swift` (speed at or above rules.swiftSpeed) and has
	not moved this round to another site of the frame. It does NOT consume the turn: the
	handler still sends or passes afterwards. A hidden creature stays hidden and keeps its
	sentIndex; hold, strain and company are recomputed at both sites, since nothing is
	stored on the entry beyond siteId.

	Once per creature per round. Illegal if: phase is not deploy, it is not the handler's
	turn, they have passed, the record is not one of this handler's creatures on the board,
	the creature is not swift (or rules.swiftMove is off), it has already moved this round,
	the target site is not in this frame, or it is the site the creature already stands on.
*/
export function moveSwift(state: MatchState, handler: Seat, recordId: string, siteId: string): MatchState | null {
	if (!isPlayersDeployTurn(state, handler)) {
		return null;
	}
	const p = state.players[handler];
	if (p.passed) {
		return null;
	}
	const rules = rulesOf(state);
	if (!rules.swiftMove) {
		return null;
	}
	const moved = (state.swiftMoved && state.swiftMoved[handler]) || [];
	if (moved.includes(recordId)) {
		return null;
	}
	const frame = currentFrame(state);
	const site = siteById(frame, siteId);
	if (!site) {
		return null;
	}
	const mover = boardEntriesFor(state, handler).find((e) => e.recordId === recordId);
	if (!mover) {
		return null;
	}
	if (!isSwift(mover.record, rules)) {
		return null;
	}
	if (mover.siteId === siteId) {
		return null;
	}

	const relocated = { ...mover, siteId };
	const nextBoard = {
		...state.board,
		[mover.siteId]: {
			...state.board[mover.siteId],
			[handler]: state.board[mover.siteId][handler].filter((e) => e.recordId !== mover.recordId),
		},
	};
	nextBoard[siteId] = {
		...nextBoard[siteId],
		[handler]: [...nextBoard[siteId][handler], relocated],
	};

	const nextSwiftMoved = { ...state.swiftMoved, [handler]: [...moved, recordId] };
	const nextResolutionLog: LogEvent[] = [...state.resolutionLog, {
		type: 'swift-move',
		recordId,
		handler,
		from: mover.siteId,
		to: siteId,
		hidden: relocated.hidden,
	}];

	// turn is deliberately NOT advanced: the handler still sends or passes on this turn
	return withRecomputedHolds({
		...state,
		board: nextBoard,
		swiftMoved: nextSwiftMoved,
		resolutionLog: nextResolutionLog,
	});
}

/*
	forecastMove(state, handler, recordId, siteId) -> { [recordId]: ClashForecast } | null

	PASS 55. What the Clash would leave if a swift creature stepped to another world now: the
	move made exactly as moveSwift() makes it, then forecastClash(). Nick: "when it gives me
	the option to move a creature, it doesn't give me the affordances to know how that
	creature would perform on a different planet". Null when moveSwift() would refuse the move.
	The state passed in is not touched.
*/
export function forecastMove(state: MatchState, handler: Seat, recordId: string, siteId: string): Record<string, ClashForecast> | null {
	const moved = moveSwift(state, handler, recordId, siteId);
	return moved ? forecastClash(moved, handler) : null;
}

// the handler's own creatures that may still move this round (assumption 20). Own side
// only: which of the opponent's creatures are swift is not something the board tells you.
export function movableRecordIdsFor(state: MatchState, handler: Seat): string[] {
	if (state.phase !== 'deploy') {
		return [];
	}
	const rules = rulesOf(state);
	if (!rules.swiftMove) {
		return [];
	}
	const moved = (state.swiftMoved && state.swiftMoved[handler]) || [];
	return boardEntriesFor(state, handler)
		.filter((e) => !e.downed && isSwift(e.record, rules) && !moved.includes(e.recordId))
		.map((e) => e.recordId);
}

function advanceDeployTurn(state: MatchState, actingPlayer: Seat): MatchState {
	let next = otherPlayer(actingPlayer);
	let s = { ...state, turn: next };
	return autoPassIfNoLegalSend(s);
}

function advanceDeployTurnAfterPass(state: MatchState, actingPlayer: Seat): MatchState {
	const next = otherPlayer(actingPlayer);
	let s = { ...state, turn: next };
	return autoPassIfNoLegalSend(s);
}

// "If a handler has no legal send they are auto-passed."
function autoPassIfNoLegalSend(state: MatchState): MatchState {
	let s = state;
	for (let i = 0; i < 2; i++) {
		if (s.phase !== 'deploy') {
			return s;
		}
		const current = s.turn as Seat;
		const p = s.players[current];
		if (p.passed) {
			const other = otherPlayer(current);
			if (s.players[other].passed) {
				return runResolveAndJudge(s);
			}
			s = { ...s, turn: other };
			continue;
		}
		if (hasLegalSend(s, current)) {
			return s;
		}
		const nextPlayers = { ...s.players, [current]: { ...p, passed: true } };
		s = { ...s, players: nextPlayers };
		const bothPassed = s.players.A.passed && s.players.B.passed;
		if (bothPassed) {
			return runResolveAndJudge(s);
		}
		s = { ...s, turn: otherPlayer(current) };
	}
	return s;
}

// ---------------------------------------------------------------------------
// conduct target selection (docs/design/reclamation-base-redesign.md assumption 2: the
// player never names a target; conduct picks it from the board as it stands at Resolve)
// ---------------------------------------------------------------------------

function isAlive(entry: BoardEntry): boolean {
	return !entry.downed;
}

// Sealed worlds (assumption 3): a blow only ever reaches creatures at its own site. The
// old contact/reach/projection distinction bought nothing once no act reached further
// than the site, so it is gone from targeting entirely.
function enemiesAtSite(entry: BoardEntry, entriesSnapshot: BoardEntry[]): BoardEntry[] {
	const opponent = otherPlayer(entry.player);
	return entriesSnapshot.filter((e) => e.player === opponent && e.siteId === entry.siteId && isAlive(e));
}

/*
	currentHoldOf(state, entry) -> the entry's hold right now, after strain, home ground,
	company and bolster, minus everything blows have taken off it this round
	(assumption 5). Kept as a function, rather than read off the entry everywhere, so a
	caller holding a state built before the round started still gets a number.
*/
function currentHoldOf(state: MatchState, e: BoardEntry): number {
	/*
		PASS 55. Never below nothing. A creature whose bolsterer falls loses the bolster's share of
		its full hold, and when the damage it has already taken is more than what is left, the
		recompute left it standing at a negative hold that the Ruling then subtracted from its own
		side (reproduced on seed nf225, round 1, Zolton: counted at -0.6). It counts as nothing.
	*/
	if (typeof e.currentHold === 'number') {
		return Math.max(0, e.currentHold);
	}
	const frame = currentFrame(state);
	const site = siteById(frame, e.siteId) as FrameSite;
	const { value } = holdAtSite(e.record, site, site.world, holdOptionsFor(state, e, site));
	return round1(value);
}

interface AttackCandidate extends BoardEntry {
	_hold: number;
	_magnitude: number;
	_speed: number;
	_hurt: boolean;
	_eff?: number;
}

// "menacing creatures draw attacks aimed at their site's weakest ally to themselves."
// Applied as a final redirect once a candidate target is chosen: if the chosen target is
// the weakest-held creature at its site (by its own side's holds) and a menacing
// companion stands at that same site, the blow redirects to the menacing companion.
function applyMenacingRedirect<T extends BoardEntry>(candidate: T | null, state: MatchState): T | null {
	if (!candidate) {
		return candidate;
	}
	const companions = allBoardEntries(state).filter(
		(e) => e.player === candidate.player && e.siteId === candidate.siteId && isAlive(e),
	);
	const withHold = companions.map((e) => ({ entry: e, hold: currentHoldOf(state, e), prepared: prepareEntry(state, e) }));
	const weakestHold = Math.min(...withHold.map((c) => c.hold));
	const candidateHold = currentHoldOf(state, candidate);
	if (candidateHold !== weakestHold) {
		return candidate;
	}
	const menacer = withHold.find((c) => c.entry.recordId !== candidate.recordId && c.prepared.menacing);
	return (menacer ? menacer.entry : candidate) as T;
}

function pickAttackTarget(state: MatchState, entry: BoardEntry, conduct: Conduct, entriesSnapshot: BoardEntry[]): AttackCandidate | null {
	const candidates: AttackCandidate[] = enemiesAtSite(entry, entriesSnapshot).map((e) => ({
		...e,
		_hold: currentHoldOf(state, e),
		_magnitude: prepareEntry(state, e).blowMagnitude,
		_speed: prepareEntry(state, e).speed,
		_hurt: !!e.hurt,
	}));
	if (candidates.length === 0) {
		return null;
	}

	const prepared = prepareEntry(state, entry);

	/*
		Instinct's job (docs/design/reclamation-base-redesign.md assumption 17). Above
		rules.keenInstinct the creature reads the world: it takes the enemy this attack can
		down, and failing that the enemy it takes the most off after matchup. At or below
		rules.dullInstinct it reads nothing and hits whatever was sent earliest. In between
		it follows its archetype's conduct line, exactly as it did before this pass. The
		menacing redirect and the temperament tiebreak still apply on top, at the bottom of
		this function.
	*/
	const lane = instinctLaneOf(entry.record, rulesOf(state));
	if (lane === 'keen') {
		const withPower = candidates.map((c) => ({ c, power: attackPowerAgainst(state, entry, prepared, c) }));
		const downable = withPower.filter((x) => x.power >= x.c._hold);
		const pool = downable.length > 0 ? downable : withPower;
		// among the enemies it can down, the biggest scalp; otherwise the most hold removed
		const key = downable.length > 0 ? (x: typeof withPower[number]) => x.c._hold : (x: typeof withPower[number]) => Math.min(x.power, x.c._hold);
		const keenPick = pool.reduce((best: typeof withPower[number] | null, x) => {
			if (!best) {
				return x;
			}
			if (key(x) !== key(best)) {
				return key(x) > key(best) ? x : best;
			}
			return x.c.sentIndex < best.c.sentIndex ? x : best;
		}, null);
		return applyMenacingRedirect(keenPick ? keenPick.c : null, state);
	}
	if (lane === 'dull') {
		const dullPick = candidates.reduce((best: AttackCandidate | null, c) => (!best || c.sentIndex < best.sentIndex ? c : best), null);
		return applyMenacingRedirect(dullPick, state);
	}

	let chosen: AttackCandidate | null = null;
	switch (conduct.attacking) {
		case 'weakestEnemyInReach': {
			// "hurt" is now simply "already hit and still standing" (assumption 6)
			const hurt = candidates.filter((c) => c._hurt);
			const pool = hurt.length > 0 ? hurt : candidates;
			chosen = pool.reduce((best: AttackCandidate | null, c) => (!best || c._hold < best._hold ? c : best), null);
			break;
		}
		case 'strongestEnemyInReach':
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c._hold > best._hold ? c : best), null);
			break;
		case 'enemySentEarliest':
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c.sentIndex < best.sentIndex ? c : best), null);
			break;
		case 'enemyThreateningWeakestAlly':
			// sealed worlds (assumption 3) leave only this site's allies to protect, so the
			// old "candidates at the weakest ally's site" filter collapses to "the hardest
			// enemy standing here", which is the enemy threatening every ally at once
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c._hold > best._hold ? c : best), null);
			break;
		case 'enemyWithLowestMagnitude':
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c._magnitude < best._magnitude ? c : best), null);
			break;
		case 'slowerEnemyWeakestFirst': {
			const slower = candidates.filter((c) => c._speed < prepared.speed);
			const pool = slower.length > 0 ? slower : candidates;
			chosen = pool.reduce((best: AttackCandidate | null, c) => (!best || c._hold < best._hold ? c : best), null);
			break;
		}
		case 'enemyMostVulnerableToElement':
			chosen = pickMostVulnerableToElement(state, entry, candidates);
			break;
		case 'enemyWithHighestMagnitude':
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c._magnitude > best._magnitude ? c : best), null);
			break;
		case 'enemyRoutableElseWeakest': {
			// subtraction makes "downable" exact: the blow this creature would land on
			// that target is at least the target's whole remaining hold (assumption 5)
			const downable = candidates.filter((c) => attackPowerAgainst(state, entry, prepared, c) >= c._hold);
			const pool = downable.length > 0 ? downable : candidates;
			chosen = pool.reduce((best: AttackCandidate | null, c) => (!best || c._hold < best._hold ? c : best), null);
			break;
		}
		default:
			chosen = candidates.reduce((best: AttackCandidate | null, c) => (!best || c.sentIndex < best.sentIndex ? c : best), null);
	}

	// temperament: high boldness prefers the stronger of two close candidates, low
	// boldness the weaker, high sociability prefers kin - a tiebreak nudge among
	// candidates that tie the chosen hold.
	const conductView = prepared.conduct;
	if (chosen && candidates.length > 1) {
		const tiedByHold = candidates.filter((c) => c._hold === (chosen as AttackCandidate)._hold);
		if (tiedByHold.length > 1) {
			if (conductView.isHighBoldness) {
				chosen = tiedByHold.reduce((best, c) => (c._hold > best._hold ? c : best));
			} else if (conductView.isLowBoldness) {
				chosen = tiedByHold.reduce((best, c) => (c._hold < best._hold ? c : best));
			}
		}
		if (conductView.isHighSociability) {
			const kin = tiedByHold.find((c) => c.record.species === entry.record.species);
			if (kin) {
				chosen = kin;
			}
		}
	}
	// the high-curiosity cross-site preference is gone with the sealed worlds
	// (assumption 3): there is no other site to prefer.

	chosen = applyMenacingRedirect(chosen, state);
	return chosen;
}

function pickMostVulnerableToElement(state: MatchState, entry: BoardEntry, candidates: AttackCandidate[]): AttackCandidate | null {
	const rules = rulesOf(state);
	return candidates.reduce((best: AttackCandidate | null, c) => {
		const eff = targetMatchupMultiplier(entry.record, c.record, rules);
		if (!best || eff > (best._eff as number)) {
			return { ...c, _eff: eff };
		}
		return best;
	}, null);
}

// ---------------------------------------------------------------------------
// prepared-entry view
// ---------------------------------------------------------------------------

function prepareEntry(state: MatchState, entry: BoardEntry): PreparedCreature {
	const frame = currentFrame(state);
	const site = siteById(frame, entry.siteId) as FrameSite;
	return prepare(entry.record, site, site.world, entry.sentIndex, holdOptionsFor(state, entry, site));
}

// ---------------------------------------------------------------------------
// Resolve phase
// ---------------------------------------------------------------------------

function logEvent(state: MatchState, event: LogEvent): void {
	state.resolutionLog.push(event);
}

function cloneBoard(board: Board): Board {
	const next: Board = {};
	Object.keys(board).forEach((siteId) => {
		next[siteId] = {
			A: board[siteId].A.map((e) => ({ ...e })),
			B: board[siteId].B.map((e) => ({ ...e })),
		};
	});
	return next;
}

function findLiveEntry(state: MatchState, recordId: string): BoardEntry | null {
	const found = findEntry(state, recordId);
	return found ? found.entry : null;
}

interface OrderMeta {
	entry: BoardEntry;
	speed: number;
	strained: boolean;
	hidden: boolean;
	wasHidden: boolean;
	// pass 8: true when this creature's own attack reaches past contact (reachFirst)
	reaches: boolean;
}

/*
	buildResolutionOrder(state, entries) -> entries in the order their blows land at one
	world.

	By speed, strained creatures last, ties to the earlier send. The speed ablation
	resolves purely in sent order. Since pass 4 (assumption 24) a creature sent hidden
	waits its turn like anyone else: the hidden-first bonus of assumption 9 is off, and
	the rules.hiddenFirst lever puts it back for an ablation row only (the hidden group
	lands first, in speed order among themselves).
*/
function buildResolutionOrder(state: MatchState, entries: BoardEntry[]): OrderMeta[] {
	const rules = rulesOf(state);
	const withMeta: OrderMeta[] = entries.map((e) => {
		const prepared = prepareEntry(state, e);
		return {
			entry: e,
			speed: prepared.speed,
			strained: prepared.strainLevel !== 'none',
			hidden: !!e.wasHidden,
			wasHidden: !!e.wasHidden,
			/*
				pass 8: how far this creature's own attack reaches, off the record's
				spatial.range (recordReading). 1 is contact, higher is short/medium/long.

				A creature whose attack RESTRAINS also counts as reaching, whatever its
				range: a pin that lands after its target has already swung is no pin at all,
				and measured at 600 matches it was exactly that, 280 pins producing only 67
				lost attacks. Ordering the pinners with the reachers is what gives the rule
				its teeth, and it reads the same way on the table: the creature that takes
				you off your feet gets there first.
			*/
			reaches: !!prepared.blow && (
				(rules.reachFirst && (prepared.blow.reach || 0) > 1)
				|| (rules.pinning && actHolds(prepared.blow))
			),
		};
	});

	const useSpeed = rules.speed;
	function bySpeedThenSent(x: OrderMeta, y: OrderMeta): number {
		if (!useSpeed) {
			return x.entry.sentIndex - y.entry.sentIndex;
		}
		if (x.strained !== y.strained) {
			return x.strained ? 1 : -1;
		}
		/*
			PASS 8, reachFirst: what strikes from a distance strikes first. A creature whose
			attack reaches past contact lands before the contact-only creatures at its world,
			whatever their speed, because it does not have to close. Ranked above speed and
			below strain: a strained body is still last, since it can barely act at all.
		*/
		if (x.reaches !== y.reaches) {
			return x.reaches ? -1 : 1;
		}
		if (y.speed !== x.speed) {
			return y.speed - x.speed;
		}
		return x.entry.sentIndex - y.entry.sentIndex;
	}

	if (!rules.hiddenFirst) {
		return withMeta.slice().sort(bySpeedThenSent);
	}
	const hidden = withMeta.filter((m) => m.hidden).sort(bySpeedThenSent);
	const rest = withMeta.filter((m) => !m.hidden).sort(bySpeedThenSent);
	return [...hidden, ...rest];
}

/*
	attackPowerAgainst(state, actorEntry, preparedActor, targetEntry) -> number

	One attack's power against one creature: the actor's single blow (its favored
	attacking ability, already scaled by strain and by rules.magnitudeScale in
	creatureOnTable.buildActs), times the element matchup against that target, times
	rules.sweepDiscount when the actor is a sweep, less rules.armoredReduction when the
	target is armored.
*/
function attackPowerAgainst(state: MatchState, actorEntry: BoardEntry, preparedActor: PreparedCreature, targetEntry: BoardEntry): number {
	const rules = rulesOf(state);
	const blow = preparedActor.blow;
	if (!blow) {
		return 0;
	}
	let amount = magnitudeAgainst(actorEntry.record, blow, targetEntry.record, rules);
	if (preparedActor.role === ROLE.SWEEP) {
		amount *= rules.sweepDiscount;
	}
	if (traitKeywordsOf(targetEntry.record).includes('armored')) {
		amount *= 1 - rules.armoredReduction;
	}
	return round1(Math.max(0, amount));
}

/*
	resolve(state) -> new state with the resolution log filled in and the board's holds
	moved. Called only from runResolveAndJudge once both handlers have passed.

	Every hidden creature reveals here, before holds are recomputed, so a hidden send
	counts as company and as a bolster from the moment resolution starts. Which creatures
	WERE hidden is kept on `wasHidden` for the ordering and the log.
*/
function resolve(state: MatchState): MatchState {
	const s: MatchState = {
		...state,
		resolutionLog: [...state.resolutionLog],
		board: cloneBoard(state.board),
	};

	allBoardEntries(s).forEach((e) => {
		e.wasHidden = !!e.hidden;
		e.hidden = false;
	});
	/*
		PASS 32. The status tick, before anything else in the round.

		Attrition takes its bite and mending gives its back, then every application ages and
		the expired ones fall off. This runs at the TOP of a round, so a status applied last
		round is felt this round and a brief one is gone by the round after: the creature that
		set you on fire got something for it even if it is no longer standing.

		Statuses need no clearing when the frame turns. A new frame builds a new board
		(emptyBoardForFrame), so they die with the world they were applied at, which is Nick's
		ruling: "once the round is over and we are on a new world, any statuses would be gone."
	*/
	tickStatuses(s);
	currentFrame(s).sites.forEach((site) => recomputeHoldsAtSite(s, site));

	currentFrame(s).sites.forEach((site) => (plainOn(rulesOf(s)) ? resolvePlainBattle(s, site) : resolveBattle(s, site)));

	return s;
}

/*
	PASS 56. One world's Clash, fought exchange after exchange up to rules.clashExchanges.

	Each exchange is today's declare, shield and land (resolveWorld). Between exchanges the
	world's statuses tick (attrition bites, mending gives back, applications age) and the holds
	are recomputed for the company left standing, so a creature set burning keeps burning and
	a pinned one swings again when its pin runs out. The fight stops when one side has nobody
	standing, when nobody standing can attack, or when an exchange changes nothing at all (a
	stalemate a further exchange could not break). A world is fought to its end before the next
	world begins, so the log tells each world's battle whole, which is what lets the table play
	each one as its own scene.
*/
function resolveBattle(state: MatchState, site: FrameSite): void {
	const most = Math.max(1, Math.floor(rulesOf(state).clashExchanges || 1));
	for (let exchange = 1; exchange <= most; exchange++) {
		if (exchange > 1) {
			if (!canStillFight(state, site)) {
				break;
			}
			logEvent(state, { type: 'exchange', site: site.id, exchange });
			/*
				A bolster mends its allies between exchanges, as it mends them at the Ruling: in a
				fight to the end the creature that cannot strike keeps the ones that can standing.
				Measured: without it a bolster's world was won 33 to 37 percent of the time.
			*/
			// pass 69: a support creature mends at its own turn now, so this only runs with the mend off
			if (!(rulesOf(state).supportMend > 0)) {
				applyBolsterRecovery(state, site);
			}
			tickStatuses(state, site);
			recomputeHoldsAtSite(state, site);
			if (!canStillFight(state, site)) {
				break;
			}
		}
		const before = battleFingerprint(state, site);
		resolveWorld(state, site);
		if (exchange > 1 && battleFingerprint(state, site) === before) {
			break;
		}
	}
}

/*
	THE PLAIN FIGHT (docs/design/reclamation-one-number.md). One world's Clash under
	rules.combat === 'plain'.

	Simultaneous exchanges, up to rules.plainExchanges. In each one every creature standing at
	the start declares against the board as it stood at that start, the guards cancel, every
	hit lands together, and only then do the creatures at or below nothing leave the world, so
	two creatures can down each other. The fight stops early when one side is empty or nobody
	standing can hit (strike or sweep).

	What a creature does is fixed by its act and moved one element step at most:
	- strike: plainStrike off one rival, chosen uniformly at random among those standing;
	- sweep: plainSweep off every rival (never its own side);
	- bolster (mend): plainMend back to the most hurt ally, never above its full hold;
	- shield (guard): cancels entirely the first hit aimed at its side this exchange, one hit
	  per guard. "First" is the declaration order (the earlier send, then the record id), because
	  nothing else orders a simultaneous exchange. A sweep is one hit aimed at a side, so one
	  guard cancels that sweep's whole effect on the guard's side.
	The element chart's tier, the attacker against the target, moves a strike or sweep hit up
	one for strong and down one for weak, never below 0.

	A strike's target is drawn from a stream labelled by the match seed, the frame, the world,
	the exchange and the striker, so a replay repeats it whatever else the match does.
	Statuses, armor, attrition, pins, the sweep discount, hurt-attacks-less and the bolster
	guard are all off.
*/
function plainStrikeTarget(state: MatchState, site: FrameSite, exchange: number, strikerId: string, rivals: BoardEntry[]): BoardEntry | null {
	if (rivals.length === 0) {
		return null;
	}
	// a labelled fork of the match's seed; the first draw is spent so near labels do not correlate
	const label = `${String(state.seed)}|plain|${state.frameIndex}|${site.id}|${exchange}|${strikerId}`;
	const first = nextRandom(createRngState(label));
	const { value } = nextRandom(first.nextState);
	return rivals[Math.min(rivals.length - 1, Math.floor(value * rivals.length))];
}

interface PlainHit {
	victim: BoardEntry;
	amount: number;
	matchup: number;
	guarded: boolean;
}

interface PlainAttack {
	attacker: BoardEntry;
	role: Role;
	// one entry per rival it hits: a strike has one, a sweep every rival standing
	hits: PlainHit[];
	cancelled: boolean;
	// under plainGuard 'halve': one guard has already halved this attack on that side
	halvedFor?: Seat[];
}

function resolvePlainBattle(state: MatchState, site: FrameSite): void {
	const rules = rulesOf(state);
	const most = Math.max(1, Math.floor(rules.plainExchanges || 1));
	for (let exchange = 1; exchange <= most; exchange++) {
		if (exchange > 1) {
			if (!canStillFight(state, site)) {
				break;
			}
			logEvent(state, { type: 'exchange', site: site.id, exchange });
		}
		plainExchange(state, site, exchange);
	}
}

function plainExchange(state: MatchState, site: FrameSite, exchange: number): void {
	const rules = rulesOf(state);
	const standing = (['A', 'B'] as Seat[]).reduce<BoardEntry[]>((all, seat) => all.concat(state.board[site.id][seat].filter(isAlive)), []);
	if (standing.length === 0) {
		return;
	}
	// the declaration order: the earlier send first, then the record id
	const declared = standing.slice().sort((x, y) => (x.sentIndex - y.sentIndex) || (x.recordId < y.recordId ? -1 : x.recordId > y.recordId ? 1 : 0));
	const attacks: PlainAttack[] = [];
	const menders: BoardEntry[] = [];
	const guards: BoardEntry[] = [];
	declared.forEach((entry) => {
		const role = prepareEntry(state, entry).role;
		const rivals = standing.filter((e) => e.player !== entry.player);
		if (role === ROLE.STRIKE) {
			const target = plainStrikeTarget(state, site, exchange, entry.recordId, rivals);
			attacks.push({
				attacker: entry,
				role,
				hits: target
					? [{ victim: target, amount: plainHitAgainst(entry.record, role, target.record, rules), matchup: targetMatchupMultiplier(entry.record, target.record, rules), guarded: false }]
					: [],
				cancelled: false,
			});
		} else if (role === ROLE.SWEEP) {
			attacks.push({
				attacker: entry,
				role,
				hits: rivals.map((victim) => ({ victim, amount: plainHitAgainst(entry.record, role, victim.record, rules), matchup: targetMatchupMultiplier(entry.record, victim.record, rules), guarded: false })),
				cancelled: false,
			});
		} else if (role === ROLE.BOLSTER) {
			menders.push(entry);
		} else if (role === ROLE.SHIELD) {
			guards.push(entry);
		}
	});

	// ---- guard: each guard cancels the first uncancelled hit aimed at its side ----
	const halving = rules.plainGuard === 'halve';
	guards.forEach((guard) => {
		if (halving) {
			// halve: the first hit aimed at the guard's side takes half, rounded down
			const aimedAt = attacks.find((a) => !(a.halvedFor || []).includes(guard.player) && a.hits.some((h) => h.victim.player === guard.player && h.amount > 0));
			if (!aimedAt) {
				logEvent(state, { type: 'shield', recordId: guard.recordId, site: site.id, cancelled: null, amount: 0, fraction: 0, selfDamage: 0 });
				return;
			}
			aimedAt.halvedFor = [...(aimedAt.halvedFor || []), guard.player];
			let saved = 0;
			aimedAt.hits.forEach((h) => {
				if (h.victim.player === guard.player) {
					const reduced = Math.floor(h.amount / 2);
					saved = Math.max(saved, h.amount - reduced);
					h.amount = reduced;
				}
			});
			logEvent(state, {
				type: 'shield', recordId: guard.recordId, site: site.id, cancelled: aimedAt.attacker.recordId,
				amount: saved, fraction: 0.5, selfDamage: 0,
			});
			return;
		}
		const aimed = attacks.find((a) => !a.cancelled && a.hits.some((h) => h.victim.player === guard.player && h.amount > 0));
		if (!aimed) {
			logEvent(state, { type: 'shield', recordId: guard.recordId, site: site.id, cancelled: null, amount: 0, fraction: 0, selfDamage: 0 });
			return;
		}
		aimed.cancelled = true;
		// a sweep is cancelled on the guard's own side only; the other side still takes it
		aimed.hits.forEach((h) => {
			if (h.victim.player === guard.player) {
				h.guarded = true;
			}
		});
		logEvent(state, {
			type: 'shield', recordId: guard.recordId, site: site.id, cancelled: aimed.attacker.recordId,
			amount: plainHitOf(aimed.role, rules), fraction: 1, selfDamage: 0,
		});
	});

	// ---- mends: the most hurt ally as the exchange began, never above its full hold ----
	const mended = new Map<string, { amount: number; by: string }>();
	menders.forEach((mender) => {
		const pending = (e: BoardEntry) => (mended.get(e.recordId)?.amount || 0);
		const hurt = standing.filter((e) => e.player === mender.player && (e.damage || 0) - pending(e) > 0);
		if (!hurt.length) {
			return;
		}
		const target = hurt.reduce((best, e) => {
			const hold = (e.currentHold ?? 0) + pending(e);
			const bestHold = (best.currentHold ?? 0) + pending(best);
			if (hold !== bestHold) {
				return hold < bestHold ? e : best;
			}
			return (e.damage || 0) > (best.damage || 0) ? e : best;
		});
		const amount = Math.min(plainHitOf(ROLE.BOLSTER, rules), (target.damage || 0) - pending(target));
		if (amount > 0) {
			mended.set(target.recordId, { amount: pending(target) + amount, by: mender.recordId });
		}
	});

	// ---- land: every hit together, then the fallen leave ----
	const lastHit = new Map<string, LogEvent>();
	attacks.forEach((attack) => {
		if (attack.role === ROLE.SWEEP) {
			logEvent(state, {
				type: 'sweep', recordId: attack.attacker.recordId, role: ROLE.SWEEP, site: site.id,
				power: attack.hits.reduce((most, h) => Math.max(most, h.amount), 0),
				hitCount: attack.hits.length, hidden: false, cancelled: attack.cancelled,
				cancelledAgainst: attack.cancelled
					? Array.from(new Set(attack.hits.filter((h) => h.guarded).map((h) => h.victim.player)))
					: [],
			});
		}
		if (attack.role === ROLE.STRIKE && attack.hits.length === 0) {
			logEvent(state, { type: 'attack', recordId: attack.attacker.recordId, role: ROLE.STRIKE, site: site.id, target: null, power: 0, remaining: null, outcome: 'no-target', hidden: false, cancelled: false });
			return;
		}
		attack.hits.forEach((hit) => {
			const victim = hit.victim;
			const matchup = hit.matchup !== 1 ? { matchup: hit.matchup } : {};
			if (hit.guarded || hit.amount <= 0) {
				logEvent(state, {
					type: 'attack', recordId: attack.attacker.recordId, role: attack.role, site: site.id, target: victim.recordId,
					power: 0, remaining: null, outcome: hit.guarded ? 'cancelled' : 'glanced', hidden: false, cancelled: hit.guarded, ...matchup,
				});
				return;
			}
			victim.damage = round1((victim.damage || 0) + hit.amount);
			victim.currentHold = round1(victim.fullHold - victim.damage);
			victim.hurt = true;
			const event: LogEvent = {
				type: 'attack', recordId: attack.attacker.recordId, role: attack.role, site: site.id, target: victim.recordId,
				power: hit.amount, remaining: Math.max(0, victim.currentHold), outcome: 'hurt', hidden: false, cancelled: false, ...matchup,
			};
			logEvent(state, event);
			lastHit.set(victim.recordId, event);
		});
	});
	mended.forEach(({ amount, by }, recordId) => {
		const target = standing.find((e) => e.recordId === recordId);
		if (!target) {
			return;
		}
		target.damage = round1(Math.max(0, (target.damage || 0) - amount));
		target.currentHold = round1(target.fullHold - target.damage);
		target.hurt = target.damage > 0 && target.currentHold > 0;
		logEvent(state, { type: 'recover', recordId, site: site.id, bolster: by, amount, remaining: Math.max(0, target.currentHold), mend: true });
	});
	// the fallen leave together, after every hit has landed
	standing.forEach((entry) => {
		if (entry.downed || entry.currentHold > 0) {
			return;
		}
		const event = lastHit.get(entry.recordId);
		if (event) {
			event.outcome = 'downed';
			event.remaining = 0;
		}
		downEntry(state, entry);
	});
	recomputeHoldsAtSite(state, site);
}

// both sides have someone standing, and someone standing can attack
function canStillFight(state: MatchState, site: FrameSite): boolean {
	const alive = (seat: Seat) => state.board[site.id][seat].filter(isAlive);
	const a = alive('A');
	const b = alive('B');
	if (a.length === 0 || b.length === 0) {
		return false;
	}
	return [...a, ...b].some((entry) => {
		const role = prepareEntry(state, entry).role;
		return role === ROLE.STRIKE || role === ROLE.SWEEP;
	});
}

// what an exchange can change at a world: who stands, and what each has taken
function battleFingerprint(state: MatchState, site: FrameSite): string {
	return (['A', 'B'] as Seat[])
		.map((seat) => state.board[site.id][seat].map((e) => `${e.recordId}:${e.downed ? 'x' : round1(e.damage || 0)}`).join(','))
		.join('|');
}

/*
	One round's worth of status upkeep, over the whole board.

	ORDER MATTERS: hold changes first, then ageing. A brief application that was going to
	expire this round still gets its last tick, because it was riding the creature through
	the round it is expiring at the end of.

	A maintained hold survives only while its source does, which `advanceStatuses` decides
	from the live board. That is the thing that makes a hold worth breaking: down the holder
	and its captive swings again next round.
*/
function tickStatuses(state: MatchState, onlySite?: FrameSite): void {
	// plain: statuses are off, so nothing bites, mends or ages
	if (plainOn(rulesOf(state))) {
		return;
	}
	const standing = new Set(allBoardEntries(state).filter(isAlive).map((e) => e.recordId));
	// pass 56: between exchanges only the world still fighting ticks
	allBoardEntries(state).filter((entry) => !onlySite || entry.siteId === onlySite.id).forEach((entry) => {
		const applications = entry.statuses || [];
		if (!applications.length) {
			return;
		}
		if (entry.downed) {
			entry.statuses = [];
			return;
		}
		const change = tickAmount(applications);
		if (change < 0) {
			const { remaining, outcome } = applyBlow(state, siteOfEntry(state, entry), entry, -change);
			logEvent(state, {
				type: 'attrition',
				recordId: entry.recordId,
				site: entry.siteId,
				amount: -change,
				remaining,
				outcome,
				statuses: applications.filter((a) => a.concept === CONCEPT.ATTRITION).map((a) => a.status),
			});
		} else if (change > 0) {
			const before = entry.damage || 0;
			entry.damage = round1(Math.max(0, before - change));
			entry.hurt = (entry.damage || 0) > 0;
			logEvent(state, {
				type: 'mending',
				recordId: entry.recordId,
				site: entry.siteId,
				amount: round1(before - (entry.damage || 0)),
			});
		}
		entry.statuses = advanceStatuses(applications, (sourceId) => standing.has(sourceId));
	});
}

/** the frame site an entry is standing at, which applyBlow needs for its own logging */
function siteOfEntry(state: MatchState, entry: BoardEntry): FrameSite {
	const found = currentFrame(state).sites.find((site) => site.id === entry.siteId);
	if (!found) {
		throw new Error(`entry ${entry.recordId} is at site ${entry.siteId}, which is not in this frame`);
	}
	return found;
}

interface Declaration {
	entry: BoardEntry;
	role: Role;
	hidden: boolean;
	first: boolean;
	target?: AttackCandidate | null;
	victims?: Array<{ victim: BoardEntry; amount: number; matchup?: number }>;
	/** pass 71: the element chart, this attacker against its target (1 for neutral) */
	matchup?: number;
	amount: number;
	cancelledAgainst: Partial<Record<Seat, { recordId: string; fraction: number }>>;
	/*
		PASS 32: true when this creature's act applies a HELD status, so landing it keeps its
		target out of the exchange. Replaces pass 8's `restrains`, which read a v4 effect type
		that schema 5 retired.
	*/
	holds?: boolean;
	/** the statuses this act leaves on what it touches */
	applies?: StatusEffectReading[];
	/** pass 69: a support creature's mend, landed at its turn like a blow */
	mend?: boolean;
}

/*
	resolveWorld(state, site) - one world's resolution, in three steps.

	1. DECLARE. With every creature present and its hold settled, each attacking creature
	   picks its conduct target (or, for a sweep, its victims) and its power. Assumption
	   7 requires this: shields cancel an attack that has been DECLARED, so the declaration
	   has to happen before anything lands.
	2. SHIELD. For each side, each shielder standing there cancels the largest attack
	   declared against its own side, one attack per shielder. Against a sweep it cancels
	   the sweep's effect on its own side only, so the other side still takes it.
	3. LAND. The attacks land in resolution order (speed, strained last; hidden first only
	   under the rules.hiddenFirst lever), each scaled by how much hold its attacker has left (assumption 18). An attack
	   whose attacker has already been downed does not land, which is what makes speed matter.
*/
function resolveWorld(state: MatchState, site: FrameSite): void {
	const rules = rulesOf(state);
	const present = (['A', 'B'] as Seat[]).reduce<BoardEntry[]>((all, player) => all.concat(state.board[site.id][player].filter(isAlive)), []);
	if (present.length === 0) {
		return;
	}
	const order = buildResolutionOrder(state, present);

	// ---- 1. declare ----
	/*
		rules.hiddenPower (assumption 21, variant c; 1 since pass 4): an attack thrown from
		hiding lands at this share of its power. Applied at DECLARATION, not at landing, so
		a shielder reads the attack it will actually have to cancel rather than the one
		the striker would have thrown in the open.
	*/
	const hiddenPower = typeof rules.hiddenPower === 'number' ? rules.hiddenPower : 1;
	const declarations: Declaration[] = [];
	order.forEach((item) => {
		const entry = item.entry;
		const prepared = prepareEntry(state, entry);
		// pass 69: a support creature takes its turn in the order too, to mend
		if (prepared.role === ROLE.BOLSTER && rules.supportMend > 0 && prepared.mendMagnitude > 0) {
			declarations.push({
				entry, role: ROLE.BOLSTER, hidden: !!item.wasHidden, first: item.hidden, amount: 0, cancelledAgainst: {}, mend: true,
			});
			return;
		}
		if (prepared.role !== ROLE.STRIKE && prepared.role !== ROLE.SWEEP) {
			return;
		}
		const fromHiding = !!item.wasHidden;
		/*
			PASS 34. A blow that leaves a harmful status on its target lands for more than one
			that does not: the fire or the acid is part of what the blow does. Folded in at
			DECLARATION for the same reason hiddenPower is, so a shielder reads the attack it
			will actually have to cancel.

			Only `corroding` can take this in the current pool, because it is the only harmful
			status carried by an act that already harms; `burning` and `poisoned` are
			status-only acts that already land for their full magnitude.
		*/
		const bite = prepared.blow ? attritionBite(prepared.blow.statusEffects || []) : 0;
		const powerFactor = (fromHiding ? hiddenPower : 1) * (1 + bite);
		if (prepared.role === ROLE.STRIKE) {
			const target = pickAttackTarget(state, entry, prepared.conduct, present);
			declarations.push({
				entry,
				role: ROLE.STRIKE,
				hidden: fromHiding,
				first: item.hidden,
				target: target || null,
				amount: target ? round1(attackPowerAgainst(state, entry, prepared, target) * powerFactor) : 0,
				matchup: target ? targetMatchupMultiplier(entry.record, target.record, rules) : 1,
				cancelledAgainst: {},
				/*
					PASS 32. Was `prepared.blow.effectKind === 'restrain'`, which schema 5
					retired: `restrain` is not an effect type any more, so this read false for
					every creature in the pool and the pinning rule was silently inert from the
					v5 conversion until now. It reads the act's own statuses instead.
				*/
				holds: !!prepared.blow && actHolds(prepared.blow),
				applies: prepared.blow ? (prepared.blow.statusEffects || []) : [],
			});
			return;
		}
		// a sweep removes a reduced power from every creature of the other side at the world;
		// pass 56: with rules.friendlyFire (off since pass 56) it also caught its own side
		const victims = present
			.filter((e) => e.recordId !== entry.recordId && (rules.friendlyFire || e.player !== entry.player))
			.map((victim) => ({ victim, amount: round1(attackPowerAgainst(state, entry, prepared, victim) * powerFactor), matchup: targetMatchupMultiplier(entry.record, victim.record, rules) }));
		declarations.push({
			entry,
			role: ROLE.SWEEP,
			hidden: fromHiding,
			first: item.hidden,
			victims,
			amount: round1(prepared.blowMagnitude * rules.sweepDiscount * powerFactor),
			cancelledAgainst: {},
		});
	});

	// ---- 2. shield ----
	/*
		A shielder cancels the largest attack declared against its own side, once per round
		(assumption 7). rules.shieldCap prices that cancel, since a free cancel of any size
		measured as the strongest thing a creature can be (shield keeper win rate 67.7
		percent against the 40 to 60 band, validation 2026-09-09):

		- 'none':    the whole attack is cancelled, whatever its size. The first setting.
		- 'ownHold': the shielder cancels at most its OWN current hold of the attack; the
		             remainder lands on the original target. A small creature can only
		             absorb a small attack.
		- 'half':    the whole attack is cancelled, but the shielder takes half the
		             cancelled amount itself, and can be downed by it.

		Charisma prices what the shielder can actually stop (assumption 17): the cancelled
		fraction is multiplied by the shielder's presence scale and clamped at 1, so a
		charismatic shielder cancels the whole attack and a charmless one lets part of it
		through. The 'half' semantics are unchanged: the shielder takes half of what it
		actually cancels, not half of what was declared.

		Cancellation is stored as a FRACTION per side, so a sweep caught by an 'ownHold'
		shield is reduced proportionally across that side's victims rather than being all
		or nothing.
	*/
	function amountAgainstSide(declaration: Declaration, side: Seat): number {
		// a mend is nothing a shield could cancel
		if (declaration.mend) {
			return 0;
		}
		if (declaration.cancelledAgainst[side]) {
			return 0;
		}
		// pass 55: a shield stands against the other side, never its own side's sweep
		if (!rules.shieldOwnSweeps && declaration.entry.player === side) {
			return 0;
		}
		if (declaration.role === ROLE.STRIKE) {
			return declaration.target && declaration.target.player === side ? declaration.amount : 0;
		}
		return (declaration.victims || [])
			.filter((v) => v.victim.player === side)
			.reduce((sum, v) => sum + v.amount, 0);
	}

	(['A', 'B'] as Seat[]).forEach((side) => {
		const shielders = order
			.map((item) => item.entry)
			.filter((e) => e.player === side && prepareEntry(state, e).role === ROLE.SHIELD);
		shielders.forEach((shielderEntry) => {
			const shielder = findLiveEntry(state, shielderEntry.recordId);
			if (!shielder || shielder.downed) {
				return; // downed by an earlier shielder's own half-share
			}
			let best: Declaration | null = null;
			let bestAmount = 0;
			declarations.forEach((declaration) => {
				const amount = amountAgainstSide(declaration, side);
				if (amount > bestAmount) {
					bestAmount = amount;
					best = declaration;
				}
			});
			if (!best) {
				logEvent(state, {
					type: 'shield', recordId: shielder.recordId, site: site.id, cancelled: null,
					amount: 0, fraction: 0, selfDamage: 0,
				});
				return;
			}

			const cap = rules.shieldCap;
			const scale = presenceScaleOf(shielder.record, rules);
			let fraction = 1;
			if (cap === 'ownHold') {
				fraction = Math.min(1, shielder.currentHold / bestAmount);
			}
			// charisma scales the cancel and can never take it past the whole attack
			fraction = Math.min(1, fraction * scale);
			const cancelledAmount = round1(bestAmount * fraction);
			(best as Declaration).cancelledAgainst[side] = { recordId: shielder.recordId, fraction };

			let selfDamage = 0;
			let selfOutcome: string | null = null;
			if (cap === 'half' && cancelledAmount > 0) {
				selfDamage = round1(cancelledAmount / 2);
				const result = applyBlow(state, site, shielder, selfDamage);
				selfOutcome = result.outcome;
			}

			logEvent(state, {
				type: 'shield',
				recordId: shielder.recordId,
				site: site.id,
				cancelled: (best as Declaration).entry.recordId,
				amount: cancelledAmount,
				fraction: round1(fraction),
				selfDamage,
				selfOutcome,
			});
		});
	});

	// ---- 3. land ----
	/*
		PASS 8, pinning. An attack whose primary effect is `restrain` PINS its target: the
		target does not land its own attack this Clash, if it had not landed already. 171 of
		the pool's 1384 actions restrain and 11 percent of attacking creatures lead with one;
		before pass 7 read the record they were all plain damage, and before pass 8 they were
		damage with a name.

		Why this and not something else: at a sealed world, with one Clash and no movement
		between worlds, "restrained" has exactly one meaning the table can show, and it is
		"you do not get to swing". It costs no new number on the plinth, it is one sentence,
		and it makes landing first worth something beyond the hurt factor.

		A pin does not stop a creature HOLDING its world, only attacking: a pinned creature
		still counts its whole hold at the Ruling, which keeps the rule from being a second
		way to remove a creature.
	*/
	const held = new Set<string>();
	declarations.forEach((declaration) => {
		const striker = findLiveEntry(state, declaration.entry.recordId);
		if (declaration.mend) {
			if (striker && !striker.downed && !(rules.pinning && held.has(declaration.entry.recordId))) {
				landMend(state, site, striker);
			}
			return;
		}
		if (!striker || striker.downed) {
			logEvent(state, {
				type: 'attack',
				recordId: declaration.entry.recordId,
				role: declaration.role,
				site: site.id,
				target: declaration.role === ROLE.STRIKE && declaration.target ? declaration.target.recordId : null,
				power: 0,
				remaining: null,
				outcome: 'lapsed',
				hidden: declaration.hidden,
				cancelled: false,
			});
			return;
		}
		if (rules.pinning && held.has(declaration.entry.recordId)) {
			logEvent(state, {
				type: 'attack',
				recordId: declaration.entry.recordId,
				role: declaration.role,
				site: site.id,
				target: declaration.role === ROLE.STRIKE && declaration.target ? declaration.target.recordId : null,
				power: 0,
				remaining: null,
				outcome: 'pinned',
				hidden: declaration.hidden,
				cancelled: false,
			});
			return;
		}
		if (declaration.role === ROLE.STRIKE) {
			const landed = landStrike(state, site, declaration, blowFactorOf(state, striker));
			if (landed && declaration.target) {
				applyActStatuses(state, site, declaration, [declaration.target.recordId], held, rules);
			}
			return;
		}
		const victims = landSweep(state, site, declaration, blowFactorOf(state, striker));
		if (victims.length) {
			applyActStatuses(state, site, declaration, victims, held, rules);
		}
	});
}

/*
	hurtFactorOf(state, attackerEntry) -> the share of its power this attacker still lands.

	A hurt creature attacks for less (docs/design/reclamation-base-redesign.md assumption
	18): an attack lands scaled by its attacker's currentHold over its fullHold AT THE
	MOMENT IT LANDS, which is what makes hitting first shape an exchange rather than only
	deciding who is standing at the end. Declaration is unscaled, so a shield still reads
	the attack the striker meant to throw.
*/
/*
	PASS 32, THE STATUS LAYER. These three functions are the whole engine-side surface of it.
	What each status DOES is decided in statusLayer.ts; this is only where the Clash asks.

	Design and the ruling record: docs/design/reclamation-status-layer.md.
*/

/** true when an act leaves a HELD status on what it touches, so landing it stops a swing */
function actHolds(act: Act): boolean {
	return (act.statusEffects || []).some(
		(effect) => effect.concept === CONCEPT.HELD && effect.recipient !== 'self',
	);
}

/*
	The factor a creature's blows land at: how hurt it is, times how diminished it is.

	Both are multipliers on the same quantity and they compose, because being half dead and
	being blinded are different problems. A creature that is both lands a quarter of what it
	meant to, which is the floor this rule can produce: DIMINISHED does not stack with itself
	(statusLayer.ts, powerFactor), so nothing drives it lower than hurt alone can.
*/
function blowFactorOf(state: MatchState, entry: BoardEntry): number {
	return hurtFactorOf(state, entry) * statusPowerFactor(entry.statuses || []);
}

/*
	Leave an act's statuses on the creatures it landed on.

	SELF-AIMED EFFECTS GO TO THE ACTOR, not the victim. 50 of the pool's status-only actions
	are self-aimed and most of them are boons, so an act that shields its performer while it
	burns its target has to put each half in the right place; `recipient` says which.

	A landed HELD status also registers in this Clash's `held` set, which is what takes the
	victim's own swing away if it has not swung yet. That is the pass 8 pinning rule, now
	driven by the record's own statuses rather than by a retired effect type.
*/
function applyActStatuses(
	state: MatchState,
	site: FrameSite,
	declaration: Declaration,
	targetIds: readonly string[],
	held: Set<string>,
	rules: Rules,
): void {
	const applies = declaration.applies || [];
	if (!applies.length) {
		return;
	}
	const sourceId = declaration.entry.recordId;
	for (const effect of applies) {
		const recipients = effect.recipient === 'self' ? [sourceId] : targetIds;
		for (const recipientId of recipients) {
			const live = findLiveEntry(state, recipientId);
			if (!live || live.downed) {
				continue;
			}
			const application = applicationFrom(effect, sourceId);
			if (!application) {
				continue;
			}
			// pass 69: a creature a support creature covers shrugs off weakened and held
			const steadier = recipientId !== sourceId && rules.supportSteadies
				&& (application.concept === CONCEPT.DIMINISHED || application.concept === CONCEPT.HELD)
				? supportAt(state, live) : null;
			if (steadier) {
				logEvent(state, {
					type: 'status',
					recordId: sourceId,
					target: recipientId,
					site: site.id,
					status: application.status,
					concept: application.concept,
					rounds: 0,
					shrugged: steadier.recordId,
				});
				continue;
			}
			live.statuses = [...(live.statuses || []), application];
			logEvent(state, {
				type: 'status',
				recordId: sourceId,
				target: recipientId,
				site: site.id,
				status: application.status,
				concept: application.concept,
				rounds: application.rounds,
			});
			if (rules.pinning && application.concept === CONCEPT.HELD && recipientId !== sourceId) {
				held.add(recipientId);
			}
		}
	}
}

/*
	PASS 69. THE SUPPORT CREATURE'S REACH, decided here and only here.

	A support creature covers its own side at its own world, itself included, while it
	stands. Nick asked for the reach to be rethought (support from a distance rather than
	from one world), so every rule that asks "is this creature covered?" asks this function,
	and changing the answer is one edit. When two support creatures stand together the one
	with the greater presence covers, since guards do not stack.
*/
function supportAt(state: MatchState, entry: { recordId: string; siteId?: string; player?: Seat }): BoardEntry | null {
	const live = findLiveEntry(state, entry.recordId);
	if (!live || live.downed || !live.siteId || !state.board[live.siteId]) {
		return null;
	}
	const rules = rulesOf(state);
	let best: BoardEntry | null = null;
	let bestScale = -Infinity;
	state.board[live.siteId][live.player].forEach((e) => {
		if (e.hidden || e.downed || roleOfEntry(state, e) !== ROLE.BOLSTER) {
			return;
		}
		const scale = presenceScaleOf(e.record, rules);
		if (scale > bestScale) {
			best = e;
			bestScale = scale;
		}
	});
	return best;
}

/** the guard on a creature about to be struck: who gives it and the share a blow lands at */
function guardOn(state: MatchState, target: { recordId: string }): { by: string; share: number } | null {
	const share = rulesOf(state).supportGuard;
	if (!(share < 1)) {
		return null;
	}
	const support = supportAt(state, target);
	return support ? { by: support.recordId, share: Math.max(0, share) } : null;
}

/*
	PASS 69. A support creature's mend, at its own turn in the exchange.

	It mends the creature it covers that is closest to falling (the least hold left among the
	hurt, itself included), for its mend times rules.supportMend, times its charisma, and
	never more than that creature has lost. A hurt mender mends at full strength: priced like
	a blow (hurt lands less) it spiralled, and support creatures won 26 to 30 percent of their
	worlds against 39 to 44 without it (300 matches, seeds 7 and 13). It is a `recover` event, the same event the Ruling's
	recovery writes, with `mend: true`, so the table plays it where it happened.
*/
function landMend(state: MatchState, site: FrameSite, mender: BoardEntry): void {
	const rules = rulesOf(state);
	const prepared = prepareEntry(state, mender);
	const hurt = state.board[site.id][mender.player].filter((e) => isAlive(e) && (e.damage || 0) > 0);
	if (!hurt.length) {
		return;
	}
	const target = hurt.reduce((best, e) => {
		const hold = e.currentHold ?? 0;
		const bestHold = best.currentHold ?? 0;
		if (hold !== bestHold) {
			return hold < bestHold ? e : best;
		}
		return (e.damage || 0) > (best.damage || 0) ? e : best;
	});
	const amount = round1(Math.min(prepared.mendMagnitude, target.damage || 0));
	if (amount <= 0) {
		return;
	}
	target.damage = round1((target.damage || 0) - amount);
	target.currentHold = round1(target.fullHold - target.damage);
	target.hurt = target.damage > 0;
	logEvent(state, {
		type: 'recover',
		recordId: target.recordId,
		site: site.id,
		bolster: mender.recordId,
		amount,
		remaining: target.currentHold,
		mend: true,
	});
}

function hurtFactorOf(state: MatchState, entry: BoardEntry): number {
	if (!rulesOf(state).hurtAttacksLess) {
		return 1;
	}
	const full = typeof entry.fullHold === 'number' ? entry.fullHold : 0;
	if (!(full > 0)) {
		return 1;
	}
	const current = typeof entry.currentHold === 'number' ? entry.currentHold : full;
	const factor = Math.max(0, Math.min(1, current / full));
	// pass 51, instinct's second job: a keen creature fights on through its hurt (KEEN_FIGHTS_HURT)
	const rules = rulesOf(state);
	if (rules.keenFightsHurt > 0 && instinctLaneOf(entry.record, rules) === 'keen') {
		return 1 - (1 - factor) * (1 - Math.min(1, rules.keenFightsHurt));
	}
	return factor;
}

function landStrike(state: MatchState, site: FrameSite, declaration: Declaration, hurtFactor = 1): boolean {
	const base = {
		type: 'attack',
		recordId: declaration.entry.recordId,
		role: ROLE.STRIKE,
		site: site.id,
		hidden: declaration.hidden,
	};
	if (!declaration.target) {
		logEvent(state, { ...base, target: null, power: 0, remaining: null, outcome: 'no-target', cancelled: false });
		return false;
	}
	const targetSide = declaration.target.player;
	const cut = declaration.cancelledAgainst[targetSide];
	// a partial cancel (rules.shieldCap 'ownHold', or a charmless shielder) leaves a
	// remainder that still lands; a hurt attacker lands less of it (assumption 18)
	const unguarded = round1(declaration.amount * (1 - (cut ? cut.fraction : 0)) * hurtFactor);
	const guard = guardOn(state, declaration.target);
	const landing = guard ? round1(unguarded * guard.share) : unguarded;
	if (cut && landing <= 0) {
		logEvent(state, {
			...base,
			target: declaration.target.recordId,
			power: declaration.amount,
			remaining: null,
			outcome: 'cancelled',
			cancelled: true,
		});
		return false;
	}
	const live = findLiveEntry(state, declaration.target.recordId);
	if (!live || live.downed) {
		logEvent(state, {
			...base, target: declaration.target.recordId, power: 0, remaining: null, outcome: 'no-target', cancelled: false,
		});
		return false;
	}
	const { remaining, outcome } = applyBlow(state, site, live, landing);
	logEvent(state, {
		...base, target: live.recordId, power: landing, remaining, outcome, cancelled: !!cut,
		// pass 71: the element chart behind this blow, where it is not neutral
		...(typeof declaration.matchup === 'number' && declaration.matchup !== 1 ? { matchup: declaration.matchup } : {}),
		// pass 69: a support creature's guard took its share off this blow
		...(guard && landing < unguarded ? { guarded: guard.by, unguarded } : {}),
	});
	// pass 8: a strike that reached a standing creature is one that can pin it
	return outcome !== 'downed';
}

/** returns the recordIds a sweep actually landed on, so pass 32 can leave statuses there */
function landSweep(state: MatchState, site: FrameSite, declaration: Declaration, hurtFactor = 1): string[] {
	const cancelledSides = Object.keys(declaration.cancelledAgainst);
	logEvent(state, {
		type: 'sweep',
		recordId: declaration.entry.recordId,
		role: ROLE.SWEEP,
		site: site.id,
		power: round1(declaration.amount * hurtFactor),
		hitCount: (declaration.victims || []).length,
		hidden: declaration.hidden,
		cancelled: cancelledSides.length > 0,
		cancelledAgainst: cancelledSides,
	});
	const struck: string[] = [];
	(declaration.victims || []).forEach(({ victim, amount, matchup }) => {
		const base = {
			type: 'attack',
			recordId: declaration.entry.recordId,
			role: ROLE.SWEEP,
			site: site.id,
			target: victim.recordId,
			hidden: declaration.hidden,
		};
		const cut = declaration.cancelledAgainst[victim.player];
		const unguarded = round1(amount * (1 - (cut ? cut.fraction : 0)) * hurtFactor);
		const guard = guardOn(state, victim);
		const landing = guard ? round1(unguarded * guard.share) : unguarded;
		if (cut && landing <= 0) {
			logEvent(state, { ...base, power: amount, remaining: null, outcome: 'cancelled', cancelled: true });
			return;
		}
		const live = findLiveEntry(state, victim.recordId);
		if (!live || live.downed) {
			logEvent(state, { ...base, power: 0, remaining: null, outcome: 'no-target', cancelled: false });
			return;
		}
		const { remaining, outcome } = applyBlow(state, site, live, landing);
		logEvent(state, {
			...base, power: landing, remaining, outcome, cancelled: !!cut,
			...(typeof matchup === 'number' && matchup !== 1 ? { matchup } : {}),
			...(guard && landing < unguarded ? { guarded: guard.by, unguarded } : {}),
		});
		if (outcome !== 'downed') {
			struck.push(victim.recordId);
		}
	});
	return struck;
}

/*
	applyBlow(state, site, targetEntry, amount) -> { remaining, outcome }

	Blows subtract (assumption 5). A creature at or below zero is downed: off the world,
	out of the Proving. Anything else that took a hit and is still standing is hurt,
	which is a word for the narration and nothing more (assumption 6).
*/
function applyBlow(state: MatchState, site: FrameSite, targetEntry: BoardEntry, amount: number): { remaining: number; outcome: string } {
	targetEntry.damage = round1((targetEntry.damage || 0) + amount);
	targetEntry.currentHold = round1(targetEntry.fullHold - targetEntry.damage);
	if (targetEntry.currentHold <= 0) {
		downEntry(state, targetEntry);
		// a departure changes the company at the world, so every hold here is recomputed
		recomputeHoldsAtSite(state, site);
		return { remaining: 0, outcome: 'downed' };
	}
	targetEntry.hurt = true;
	return { remaining: targetEntry.currentHold, outcome: 'hurt' };
}

// Marks an entry downed (removed from the site, out of the expedition for the rest of
// the match, returned to its owner's roster only after the match ends - the design doc:
// "Downed creatures are out of the expedition but are yours again after the match").
function downEntry(state: MatchState, entry: BoardEntry): void {
	entry.downed = true;
	entry.currentHold = 0;
	state.board[entry.siteId][entry.player] = state.board[entry.siteId][entry.player].filter(
		(e) => e.recordId !== entry.recordId,
	);
	const p = state.players[entry.player];
	state.players[entry.player] = { ...p, downed: [...p.downed, entry.recordId] };
}

// ---------------------------------------------------------------------------
// Judge phase
// ---------------------------------------------------------------------------

/*
	applyBolsterRecovery(state) - the Ruling's first step (docs/design/
	reclamation-base-redesign.md assumption 19).

	Bolster measured inert by ablation in the first measurements: lifting a grade of strain
	only ever gave a creature more hold, which is what hold already does. Recovery is the
	one thing hold cannot do. Every ally standing at a world where a bolsterer stands gets
	back rules.bolsterRecovery of the damage it took this round, times the bolsterer's
	presence scale (assumption 17's charisma job), never above its own fullHold. A downed
	creature is off the world and recovers nothing. One `recover` event per creature that
	recovered, logged before the judge event so the table can tell that part of the Ruling
	before the worlds are read.
*/
function applyBolsterRecovery(state: MatchState, onlySite?: FrameSite): void {
	const rules = rulesOf(state);
	// plain: a mend is the act's own hit in the exchange; nothing recovers at the Ruling
	if (plainOn(rules)) {
		return;
	}
	const share = typeof rules.bolsterRecovery === 'number' ? rules.bolsterRecovery : 0;
	if (share <= 0) {
		return;
	}
	// pass 56: between exchanges of a fight only the world still fighting mends
	currentFrame(state).sites.filter((site) => !onlySite || site.id === onlySite.id).forEach((site) => {
		(['A', 'B'] as Seat[]).forEach((player) => {
			const bolster = bolsterInForce(state, site, player);
			if (!bolster) {
				return;
			}
			state.board[site.id][player].forEach((entry) => {
				if (entry.downed || !(entry.damage > 0)) {
					return;
				}
				const wanted = round1(entry.damage * share * (bolster as { scale: number }).scale);
				const amount = round1(Math.min(wanted, entry.damage));
				if (amount <= 0) {
					return;
				}
				entry.damage = round1(entry.damage - amount);
				entry.currentHold = round1(entry.fullHold - entry.damage);
				entry.hurt = entry.damage > 0;
				logEvent(state, {
					type: 'recover',
					recordId: entry.recordId,
					site: site.id,
					bolster: (bolster as { recordId: string }).recordId,
					amount,
					remaining: entry.currentHold,
				});
			});
		});
	});
}

interface SiteResult {
	holdA: number;
	holdB: number;
	winner: Seat | null;
	entries: Record<Seat, PublicBoardEntry[]>;
	staked: Seat[];
	countedValue: number;
}

function judge(state: MatchState): MatchState {
	const frame = currentFrame(state);
	let s: MatchState = { ...state, players: { ...state.players }, board: cloneBoard(state.board), resolutionLog: [...state.resolutionLog] };

	// assumption 19: allies recover under a bolster before the Court reads the world
	applyBolsterRecovery(s);

	// The Court reads one number per side: the total hold still standing at the world
	// (assumption 5 makes that number the whole outcome model). `resilient` recovered a
	// creature from the hurt STATUS, and there is no such status any more, so the
	// trait is no longer read here; see the base redesign's "Traits that remain".
	/*
		The stake (assumption 22): a world staked by one handler counts STAKE_SITE_VALUE
		toward the Charter for whoever HOLDS it, and STAKE_BOTH_VALUE when both staked the
		same world. It is not "worth double to the staker": staking doubles the world for
		either side, which is what makes it a chosen risk. A tie counts nothing, as a tied
		world always has.
	*/
	const stakes = frame.stakes || {};
	const stakedBy = (siteId: string): Seat[] => (['A', 'B'] as Seat[]).filter((who) => stakes[who] === siteId);
	const countedValueOf = (siteId: string): number => {
		const by = stakedBy(siteId);
		if (by.length >= 2) {
			return STAKE_BOTH_VALUE;
		}
		return by.length === 1 ? STAKE_SITE_VALUE : 1;
	};

	const siteResults: Record<string, SiteResult> = {};
	frame.sites.forEach((site) => {
		const entryView = (e: BoardEntry) => ({
			recordId: e.recordId,
			record: e.record,
			hold: currentHoldOf(s, e),
			fullHold: e.fullHold,
			damage: e.damage || 0,
			role: e.role,
			hurt: !!e.hurt,
			sentIndex: e.sentIndex,
			hidden: e.hidden,
			currentHold: e.currentHold,
			downed: e.downed,
			speed: speedOf(e.record),
			bolstered: e.bolstered,
			// pass 32: the conditions on this creature, for the plinth and the animation
			statuses: e.statuses || [],
			held: isHeld(e.statuses || []),
			powerFactor: statusPowerFactor(e.statuses || []),
		}) as unknown as PublicBoardEntry & { hold: number };
		const entriesA = s.board[site.id].A.map(entryView);
		const entriesB = s.board[site.id].B.map(entryView);
		// Pass 5: what a standing creature contributes to the claim. Under 'current' it is
		// the hold it has left, so every point of damage moves the world. Under 'standing'
		// it is the whole claim it arrived with, so only being downed takes a creature's
		// contribution off the world and the Clash moves worlds by whole creatures.
		// Downed creatures are already off s.board, so both readings count only survivors.
		const counted = (e: { hold: number; fullHold: number }) => (
			rulesOf(s).claimCounting === 'standing' ? e.fullHold : e.hold
		);
		const holdA = round1(entriesA.reduce((sum, e) => sum + counted(e), 0));
		const holdB = round1(entriesB.reduce((sum, e) => sum + counted(e), 0));
		let winner: Seat | null = null;
		if (holdA > holdB) {
			winner = 'A';
		} else if (holdB > holdA) {
			winner = 'B';
		} else if (plainOn(rulesOf(s)) && rulesOf(s).plainTie === 'standing' && entriesA.length !== entriesB.length) {
			// plain: a level world goes to whoever has more creatures standing there
			winner = entriesA.length > entriesB.length ? 'A' : 'B';
		}
		siteResults[site.id] = {
			holdA, holdB, winner, entries: { A: entriesA, B: entriesB },
			// the Ruling's own arithmetic, so the report and the table never recompute it
			staked: stakedBy(site.id),
			countedValue: countedValueOf(site.id),
		};
	});

	(['A', 'B'] as Seat[]).forEach((player) => {
		const opponent = otherPlayer(player);
		frame.sites.forEach((site) => {
			const result = siteResults[site.id];
			const entries = s.board[site.id][player];
			if (result.winner === player) {
				s.players[player] = { ...s.players[player], holding: [...s.players[player].holding, ...entries.map((e) => e.recordId)], sitesWon: s.players[player].sitesWon + result.countedValue };
			} else {
				/*
					LOST OR TIED: withdrawn, out of the Proving. A creature sent to a world is
					committed to it.

					PASS 33 removed the return-to-roster that used to sit on the lost branch
					(Nick, 2026-09-22: "I don't think that creatures from lost worlds should be
					returned to be playable again"). It was borrowed from another game's meta,
					it fired 0.06 times per match, and its own ablation row only ever showed it
					changing how often it fired rather than moving the comeback gauge it was
					added to serve.
				*/
				s.players[player] = { ...s.players[player], withdrawn: [...s.players[player].withdrawn, ...entries.map((e) => e.recordId)] };
			}
		});
	});

	const bannerLog = { round: state.frameIndex, siteResults, stakes: { ...stakes } };
	s.resolutionLog = [...s.resolutionLog, { type: 'judge', ...bannerLog }];

	const sitesWonA = s.players.A.sitesWon;
	const sitesWonB = s.players.B.sitesWon;

	// PASS 15: the bar is a majority of the worlds this match offers, so a narrower frame
	// clinches sooner rather than making the Charter unreachable.
	const toClinch = clinchFor(rulesOf(s).worldsPerFrame, FRAMES_PER_MATCH);
	const clinched = sitesWonA >= toClinch || sitesWonB >= toClinch;
	const framesExhausted = s.frameIndex >= FRAMES_PER_MATCH - 1;

	if (clinched || framesExhausted) {
		const winner = decideMatchWinner(s);
		return { ...s, phase: 'matchEnd', winner, turn: null, matchEndReason: clinched ? 'clinched' : 'frames-exhausted' };
	}

	const nextFrameIndex = s.frameIndex + 1;
	const nextFrame = s.frames[nextFrameIndex];
	// Trailing-seat compensation (docs/design/reclamation-play-enhancements.md "Pass 2
	// levers"): the side holding fewer worlds after this round gets ROSTER_TRAILING_BONUS
	// extra sends for the next round only (see sendableCapFor in board helpers), rather
	// than the earlier rule of moving first. Starter simply alternates every round now;
	// equal sites also alternates, same as before.
	const nextStarter = otherPlayer(s.starter);
	// the trailingBonus lever is a number, not a switch: rules.trailingBonus replaces the
	// ROSTER_TRAILING_BONUS constant, so 0 removes the compensation entirely.
	const trailingBonus: Record<Seat, number> = { A: 0, B: 0 };
	if (sitesWonA !== sitesWonB) {
		trailingBonus[sitesWonA < sitesWonB ? 'A' : 'B'] = rulesOf(s).trailingBonus;
	}

	return {
		...s,
		frameIndex: nextFrameIndex,
		board: emptyBoardForFrame(nextFrame),
		swiftMoved: { A: [], B: [] },
		// the stake is once per Proving, but "before your first send of the round" is a
		// per-round condition, so this counter resets with the frame (assumption 22)
		sentThisFrame: { A: 0, B: 0 },
		players: {
			A: { ...s.players.A, passed: false, firstPasser: false },
			B: { ...s.players.B, passed: false, firstPasser: false },
		},
		trailingBonus,
		phase: 'deploy',
		starter: nextStarter,
		turn: nextStarter,
		lastJudgeResult: bannerLog,
	};
}

/*
	Match end tiebreak, per the design doc: "Equal sites held: the handler with more
	creatures still unsent wins; then the one who passed first in the final round; then
	the non-starter of the final round."
*/
function decideMatchWinner(state: MatchState): Seat {
	const sitesA = state.players.A.sitesWon;
	const sitesB = state.players.B.sitesWon;
	if (sitesA !== sitesB) {
		return sitesA > sitesB ? 'A' : 'B';
	}
	const rosterA = state.players.A.roster.length;
	const rosterB = state.players.B.roster.length;
	if (rosterA !== rosterB) {
		return rosterA > rosterB ? 'A' : 'B';
	}
	const firstPasserA = state.players.A.firstPasser;
	const firstPasserB = state.players.B.firstPasser;
	if (firstPasserA !== firstPasserB) {
		return firstPasserA ? 'A' : 'B';
	}
	return state.starter === 'A' ? 'B' : 'A';
}

// ---------------------------------------------------------------------------
// public state selector
// ---------------------------------------------------------------------------

/*
	getPublicState(state, handler) - hides the opponent's unsent roster contents (count
	only) and hidden creatures' identity and site
	(shows that a hidden send happened this round and how many). Never exposes the seed.
*/
export function getPublicState(state: MatchState, handler: Seat): PublicState {
	const opponent = otherPlayer(handler);
	const frame = currentFrame(state);

	function sanitizeBoardSite(siteId: string): Record<Seat, PublicBoardEntry[]> {
		const view: Record<Seat, PublicBoardEntry[]> = { A: [], B: [] };
		(['A', 'B'] as Seat[]).forEach((player) => {
			state.board[siteId][player].forEach((e) => {
				if (e.hidden && player === opponent) {
					return; // identity and site both hidden
				}
				view[player].push({
					recordId: e.recordId,
					record: e.record,
					sentIndex: e.sentIndex,
					hidden: e.hidden,
					// the base redesign's readable board (assumption 14): the hold this
					// creature has right now, the hold it would have untouched, the role
					// glyph beside the bulb, and whether it has been hit and is still
					// standing
					currentHold: e.currentHold,
					fullHold: e.fullHold,
					damage: e.damage || 0,
					role: e.role,
					// Pass 2 vocabulary (assumption 17): hit and standing is `hurt`, driven
					// to zero is `downed`. Speed rides along so the plinth can print it.
					hurt: !!e.hurt,
					downed: !!e.downed,
					speed: speedOf(e.record),
					bolstered: !!e.bolstered,
					// pass 32: the conditions on this creature, for the plinth and the animation
					statuses: e.statuses || [],
					held: isHeld(e.statuses || []),
					powerFactor: statusPowerFactor(e.statuses || []),
				});
			});
		});
		return view;
	}

	const board: Record<string, Record<Seat, PublicBoardEntry[]>> = {};
	frame.sites.forEach((site) => {
		board[site.id] = sanitizeBoardSite(site.id);
	});

	const hiddenCountThisRound = (player: Seat): number => {
		let count = 0;
		Object.values(state.board).forEach((siteBoard) => {
			count += siteBoard[player].filter((e) => e.hidden).length;
		});
		return count;
	};

	function viewOf(who: Seat, isSelf: boolean): PublicPlayerView {
		const p = state.players[who];
		const base: PublicPlayerView = {
			rosterCount: p.roster.length,
			sentCount: p.sentCount,
			holding: p.holding,
			withdrawn: p.withdrawn,
			downed: p.downed,
			passed: p.passed,
			sitesWon: p.sitesWon,
			hiddenSentThisRound: hiddenCountThisRound(who),
			// the stake is once per Proving and is public the moment it is made
			// (assumption 22), so both seats read it
			stakeUsed: !!p.stakeUsed,
			// SENDABLE plus this round's trailing-seat bonus, if any (Pass 2's roster-economy
			// lever); sitesWon is already public, so this reveals nothing the opponent
			// couldn't derive themselves.
			sendableCap: sendableCapFor(state, who),
		};
		if (isSelf) {
			return {
				...base,
				roster: p.roster,
				// assumption 20: the handler's own creatures that may still move this round.
				// Own side only, like the roster itself: which of the opponent's creatures
				// are swift is not something the board tells you.
				movableRecordIds: movableRecordIdsFor(state, who),
				// the three worlds this handler may still stake this round, empty once it
				// has staked, sent or passed (assumption 22)
				stakeableSiteIds: stakeableSiteIdsFor(state, who),
			};
		}
		return base;
	}

	return {
		frameIndex: state.frameIndex,
		// the match's rules object travels to the view: the bot must never propose a
		// hidden send the engine would reject under an ablation, and the preview needs
		// the same magnitude scale and role toggles the engine is playing under.
		rules: rulesOf(state),
		// the whole frame travels to the view: three sites, each carrying its world's
		// facts (planet, element, terrain, band, hazards) so the table can show the real
		// worlds side by side
		frame: { ...frame },
		// the next frame is revealed as its worlds and sites, so passing early is informed
		nextFrame: state.frameIndex + 1 < state.frames.length
			? state.frames[state.frameIndex + 1].sites.map((site) => ({ planet: site.world.planet, element: site.world.element, siteId: site.id, siteName: site.name }))
			: null,
		phase: state.phase,
		turn: state.turn,
		starter: state.starter,
		board,
		/*
			The stake, per site (assumption 22): { [siteId]: ['A'] } names who has staked
			this round's worlds, and `countedValue` is what each world is worth toward the
			Charter, so the table can print "this world counts two" without doing the
			arithmetic itself. Both are public: a stake is a declaration, never a hidden one.
		*/
		stakes: (() => {
			const view: Record<string, { by: Seat[]; countedValue: number }> = {};
			const stakes = (frame && frame.stakes) || {};
			frame.sites.forEach((site) => {
				const by = (['A', 'B'] as Seat[]).filter((who) => stakes[who] === site.id);
				view[site.id] = {
					by,
					countedValue: by.length >= 2 ? STAKE_BOTH_VALUE : (by.length === 1 ? STAKE_SITE_VALUE : 1),
				};
			});
			return view;
		})(),
		// what a hidden send costs against the sendable cap this match (assumption 21), so
		// the table can price the pips before the handler commits to hiding
		hiddenSendCost: rulesOf(state).hiddenSendCost,
		// the whole log travels: with Orders gone there is nothing in it a handler is not
		// allowed to have seen, and the table narrates from its tail
		resolutionLog: state.resolutionLog,
		lastJudgeResult: state.lastJudgeResult || null,
		winner: state.winner,
		you: handler,
		opponent,
		players: {
			[handler]: viewOf(handler, true),
			[opponent]: viewOf(opponent, false),
		} as Record<Seat, PublicPlayerView>,
	};
}

/*
	attackPowerAgainst is exported alongside the board helpers so the table's send preview
	can read the engine's own arithmetic rather than keeping a second copy of it in the
	UI (docs/design/reclamation-base-redesign.md, "Interface consequences": the preview
	shows "the likely target and the number it would lose").
*/
export {
	prepareEntry, currentFrame, siteById, allBoardEntries, boardEntriesFor, findEntry,
	currentHoldOf, attackPowerAgainst, sendCostFor,
};
