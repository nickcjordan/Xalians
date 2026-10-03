import { isSignatureAbility } from '@xalians/content/ability-compatibility';
import { readRecord, EFFECT_ROLE } from './recordReading.ts';
/*
	Expedition - the creature on the table.

	Per docs/design/reclamation-design.md ("The creature on the table"): everything a
	creature is on the table is derived from its record; nothing is stored on the record.
	`prepare(record, site, world, sentIndex)` builds that derived view once per creature
	per site, and `magnitudeAgainst(actor, act, target)` computes an act's magnitude
	against a specific target at resolution time (type chart + target's secondary +
	actor's strain).
*/

import type { XalianRecord } from '@xalians/content/schema';
import { conditionMultiplier } from './elementMatchup.ts';
import { typeEffectivenessMultiplier, WORLD_ELEMENT_PENALTY } from './expeditionInterpretation.ts';
import {
	RAW_ATTRIBUTE_MIN,
	RAW_ATTRIBUTE_MAX,
	HOLD_FLOOR,
	HOLD_CEILING,
	HOME_GROUND_MULTIPLIER,
	STRAIN_MULTIPLIER,
	SEVERE_STRAIN_MULTIPLIER,
	TEMPERATURE_STRAIN_MULTIPLIER,
	TEMPERATURE_SEVERE_MULTIPLIER,
	BOLSTER_FLOOR,
	MAGNITUDE_SCALE,
	ELEMENT_MATCHUPS,
	WHOLE_HOLDS,
	MIN_BLOW_MAGNITUDE,
	ROLE,
	PRESENCE_BY_ARCHETYPE,
	getFavoredActSpec,
	getConductSpec, conductFromTemperament,
	ACT_CLASS,
	TEMPERAMENT_HIGH_THRESHOLD,
	TEMPERAMENT_LOW_THRESHOLD,
	WILLFUL_THRESHOLD,
	SWIFT_SPEED,
	presenceScaleOf,
	SUPPORT_MEND,
	PLAIN_HOLD_DIVISOR,
	PLAIN_HOLD_MIN,
	PLAIN_HOLD_MAX,
	PLAIN_STRIKE,
	PLAIN_SWEEP,
	PLAIN_MEND,
	PLAIN_ELEMENT_STEP,
	PLAIN_ELEMENT_MODE,
} from './expeditionInterpretation.ts';
import type {
	Act, ActClass, AuthoredSite, Conduct, FrameSite, HoldResult, PrepareOptions,
	PreparedCreature, Role, Rules, StrainLevel, WorldFacts,
} from './types.ts';

type AnySite = (AuthoredSite & { world?: WorldFacts }) | FrameSite;

// ---------------------------------------------------------------------------
// element helpers - the ratified record shape carries element as { primary, affinities }
// (affinities always includes the primary at 100, plus at most one graded secondary).
// conditionMultiplier (elementMatchup.ts) is the blend this design's "world matchup" and
// "magnitude against a target" paragraphs both call for: softened(0 -> 0.25) primary
// blended with a graded secondary, read against the WORLD's element or the TARGET's.
// ---------------------------------------------------------------------------

function recordElement(record: XalianRecord | null | undefined): XalianRecord['element'] {
	const element: unknown = record && record.element;
	/*
		PASS 57. Schema 5 writes the element as a bare string ('ghost') and retired the
		graded secondary; schema 4 wrote { primary, affinities }. Reading `.primary` off the
		string gave undefined, so the type chart answered 1 for every live creature from the
		schema 5 conversion on (ELEMENT_MATCHUPS says what that did to the game).
	*/
	if (typeof element === 'string' && element) {
		return { primary: element, affinities: { [element]: 100 } } as unknown as XalianRecord['element'];
	}
	// the '' fallback primary is not a real ElementKey (registry-enums narrowed it to a
	// literal union); this path only runs for a record missing element entirely, which
	// none of the real callers ever pass, so the cast documents "never a real element"
	// rather than widening the type for everyone else
	return (element as XalianRecord['element']) || ({ primary: '', affinities: {} } as unknown as XalianRecord['element']);
}

// pass 57: whether the type chart is in play in battle (rules.elementMatchups, on since pass 71)
export function elementMatchupsOn(rules?: Partial<Rules> | null): boolean {
	return rules && typeof rules.elementMatchups === 'boolean' ? rules.elementMatchups : ELEMENT_MATCHUPS;
}

// pass 59: whether holds are whole numbers (rules.wholeHolds, on as shipped)
export function wholeHoldsOn(rules?: Partial<Rules> | null): boolean {
	return rules && typeof rules.wholeHolds === 'boolean' ? rules.wholeHolds : WHOLE_HOLDS;
}

/*
	PASS 71: the world's element, acting on the creature, and only where it is a bad place for
	it: the chart with the WORLD's element as the attacker and the creature's as the defender,
	and the penalty only where that reads strong (1.5 or 2). Everything else is 1, a creature
	on a world of its own element included. Replaces pass 57's "world matchup", which read the
	chart with the creature attacking the world (WORLD_ELEMENT_PENALTY says why it went).
*/
export function worldElementFactor(record: XalianRecord, worldElement: string | null | undefined, rules?: Partial<Rules> | null): number {
	const penalty = rules && typeof rules.worldElementPenalty === 'number' ? rules.worldElementPenalty : WORLD_ELEMENT_PENALTY;
	if (!(penalty < 1) || !worldElement) {
		return 1;
	}
	return typeEffectivenessMultiplier(worldElement, recordElement(record).primary) > 1 ? penalty : 1;
}

/*
	THE PLAIN VARIANT (docs/design/reclamation-one-number.md). Everything the plain rules read
	about a creature lives here, so the engine, the previews and the bot all ask one place.

	plainOn(rules): whether the match plays the plain rules (rules.combat === 'plain').
	plainHitOf(role, rules): what an act does per exchange before the element moves it: a
	strike's, a sweep's, a mend's fixed number, and 0 for anything else.
	plainElementTier(actor, target, rules): -1, 0 or +1 off the existing chart, the attacker's
	element against the target's (1.5 or more is strong, 0.5 or less is weak).
	plainHitAgainst(actor, role, target, rules): the hit one rival takes from this creature's
	act, the fixed number moved one step by the tier and never below 0. A mend and a guard
	hit nobody, so they answer 0.
*/
export function plainOn(rules?: Partial<Rules> | { combat?: string } | null): boolean {
	return !!rules && (rules as { combat?: string }).combat === 'plain';
}

export function plainHitOf(role: Role | string, rules?: Partial<Rules> | null): number {
	if (role === ROLE.STRIKE) {
		return rules && typeof rules.plainStrike === 'number' ? rules.plainStrike : PLAIN_STRIKE;
	}
	if (role === ROLE.SWEEP) {
		return rules && typeof rules.plainSweep === 'number' ? rules.plainSweep : PLAIN_SWEEP;
	}
	if (role === ROLE.BOLSTER) {
		return rules && typeof rules.plainMend === 'number' ? rules.plainMend : PLAIN_MEND;
	}
	return 0;
}

export function plainElementTier(actorRecord: XalianRecord, targetRecord: XalianRecord, rules?: Partial<Rules> | null): -1 | 0 | 1 {
	const chart = targetMatchupMultiplier(actorRecord, targetRecord, rules);
	const mode = (rules && rules.plainElementMode) || PLAIN_ELEMENT_MODE;
	if (chart >= 1.5) {
		return mode === 'weakOnly' ? 0 : 1;
	}
	if (chart <= 0.5) {
		return mode === 'strongOnly' ? 0 : -1;
	}
	return 0;
}

export function plainHitAgainst(actorRecord: XalianRecord, role: Role | string, targetRecord: XalianRecord, rules?: Partial<Rules> | null): number {
	if (role !== ROLE.STRIKE && role !== ROLE.SWEEP) {
		return 0;
	}
	const step = rules && typeof rules.plainElementStep === 'number' ? rules.plainElementStep : PLAIN_ELEMENT_STEP;
	return Math.max(0, plainHitOf(role, rules) + step * plainElementTier(actorRecord, targetRecord, rules));
}

// pass 71: what a creature holds on its home world (rules.homeGround)
export function homeGroundOf(rules?: Partial<Rules> | null): number {
	return rules && typeof rules.homeGround === 'number' ? rules.homeGround : HOME_GROUND_MULTIPLIER;
}

// magnitude scaling: matrix[creature][target], softened + blended with the TARGET's
// secondary (per the design doc: "scaled by the type chart, creature against target's
// element, blended with the target's secondary affinity")
export function targetMatchupMultiplier(actorRecord: XalianRecord, targetRecord: XalianRecord, rules?: Partial<Rules> | null): number {
	if (!elementMatchupsOn(rules)) {
		return 1;
	}
	const actorPrimary = recordElement(actorRecord).primary;
	// conditionMultiplier(againstElement, creatureElement) computes matrix[creatureElement.primary][againstElement]
	// blended with cardElement's OWN secondary. Here we want matrix[actorPrimary][x] blended
	// with the TARGET's secondary, so we build a synthetic "cardElement" whose primary is
	// the actor's element but whose affinities carry the target's secondary grade, and pass
	// the target's primary as the "decree" (defender) element.
	const targetElement = recordElement(targetRecord);
	const targetPrimary = targetElement.primary;
	const targetAffinities = (targetElement.affinities || {}) as Record<string, number>;
	const targetSecondaryKey = Object.keys(targetAffinities).find((k) => k !== targetPrimary);
	const syntheticCardElement = {
		primary: actorPrimary,
		affinities: targetSecondaryKey
			? { [actorPrimary]: 100, [targetSecondaryKey]: targetAffinities[targetSecondaryKey] }
			: { [actorPrimary]: 100 },
	};
	return conditionMultiplier(targetPrimary, syntheticCardElement);
}

// ---------------------------------------------------------------------------
// physiology / strain
// ---------------------------------------------------------------------------

/*
	Trait keys of a record. The ratified record stores the keys that landed as a flat
	array (`traits: ["armored", "stealthy"]`, docs/design/xalian-creature-system-redesign.md
	section 2). Older provisional records used `{ guaranteed, rolled }` and the handoff
	reference sketches `{ keys }`; all three read the same here so no consumer breaks on
	the shape. XalianRecord['traits'] is always TraitKey[] under the ratified schema, so the
	object-shaped branches below are read through `unknown` -- they are defensive against
	pre-ratification fixtures (draft.ts's placeholderRoster, older devtools pool captures),
	not a case the current schema can produce.
*/
export function traitKeywordsOf(record: XalianRecord | null | undefined): string[] {
	const traits: unknown = record && record.traits;
	if (Array.isArray(traits)) {
		return [...new Set(traits)];
	}
	if (!traits || typeof traits !== 'object') {
		return [];
	}
	const shaped = traits as { keys?: unknown; guaranteed?: unknown; rolled?: unknown };
	if (Array.isArray(shaped.keys)) {
		return [...new Set(shaped.keys)];
	}
	const guaranteed = Array.isArray(shaped.guaranteed) ? shaped.guaranteed : [];
	const rolled = Array.isArray(shaped.rolled) ? shaped.rolled : [];
	return [...new Set([...guaranteed, ...rolled])];
}

function hasAnyTraitKeyword(record: XalianRecord, keyword: string): boolean {
	return traitKeywordsOf(record).includes(keyword);
}

// A site band is "covered" when the creature's band contains it; the rule below grades
// the shortfall when it is not. Both are levers (see STRAIN_* in expeditionInterpretation).
export const STRAIN_OVERLAP_COMFORT = 0.5; // share of the site band the creature must cover to be comfortable
export const STRAIN_GAP_SEVERE_C = 30; // a gap wider than this between the two bands is severe

/*
	strainLevel(record, site, world) -> 'none' | 'strained' | 'severe'

	Per the design doc: a creature outside a site's environment is strained; one that
	cannot breathe the site's medium at all is severely strained. With the real species
	records (tolerance bands of 30 to 60 C on worlds 100 C apart) the binary reading of
	"outside" strained four sends in five and stopped meaning anything, so the temperature
	test is graded by how far off the creature is (2026-09-03, recorded in
	docs/design/reclamation-design.md):

	- none:     the creature's band covers the site band, or overlaps at least half of it
	- strained: the bands overlap less than that, or miss each other by up to
	            STRAIN_GAP_SEVERE_C, or the site's medium is outside what the body
	            tolerates around it
	- severe:   the bands miss by more than STRAIN_GAP_SEVERE_C (a fire creature on an ice
	            world), or the creature cannot breathe the site's medium

	Nocturnal creatures are never strained on Grimedes; luminous creatures are never
	strained on Luminax (the site table has no dark-side flag yet, so the doc's "Luminax's
	dark side" reads as "on Luminax" until it does).
*/
// Since the frame (2026-09-04) a site carries its own world, so callers may pass the
// frame, or nothing, as `world`; the site's world wins whenever it is there.
export function worldOfSite(site: AnySite | null | undefined, world: WorldFacts | null | undefined): WorldFacts | null | undefined {
	return site && (site as FrameSite).world ? (site as FrameSite).world : world;
}

export function strainLevel(record: XalianRecord, site: AnySite | null | undefined, worldArg?: WorldFacts | null): StrainLevel {
	return strainOf(record, site, worldArg).level;
}

/*
	PASS 68. strainCauseOf(record, site, world) -> 'breath' | 'cold' | 'hot' | 'medium' | null:
	what sets the creature's grade at this world, because a world's temperature now weighs less
	than its air (TEMPERATURE_STRAIN_MULTIPLIER). The cause is the one that decides the grade:
	no breath first, then a temperature far off, then the wrong medium, then a temperature off.
*/
export type StrainCause = 'breath' | 'cold' | 'hot' | 'medium' | null;
export function strainCauseOf(record: XalianRecord, site: AnySite | null | undefined, worldArg?: WorldFacts | null): StrainCause {
	return strainOf(record, site, worldArg).cause;
}

function strainOf(record: XalianRecord, site: AnySite | null | undefined, worldArg?: WorldFacts | null): { level: StrainLevel; cause: StrainCause } {
	const world = worldOfSite(site, worldArg);
	const physiology = (record && record.physiology) || ({} as Partial<XalianRecord['physiology']>);
	const tolerance = physiology.environmentalTolerance || ({} as Partial<XalianRecord['physiology']['environmentalTolerance']>);
	const breathes: string[] = Array.isArray(physiology.breathes) ? physiology.breathes : [];
	const ambientMedia: string[] = Array.isArray(tolerance.ambientMedia) ? tolerance.ambientMedia : [];
	const tempBand = tolerance.temperatureC || ({} as { min?: number; max?: number });

	const planetName = world && world.planet;
	if (planetName === 'Grimedes' && hasAnyTraitKeyword(record, 'nocturnal')) {
		return { level: 'none', cause: null };
	}
	if (planetName === 'Luminax' && hasAnyTraitKeyword(record, 'luminous')) {
		return { level: 'none', cause: null };
	}

	const siteEnvironment = (site && (site as AuthoredSite).environment) || ({} as Partial<AuthoredSite['environment']>);
	const siteMedium = siteEnvironment.medium;
	const siteTemp = siteEnvironment.temperatureC || ({} as { min?: number; max?: number });

	const cannotBreathe = !!siteMedium && breathes.length > 0 && !breathes.includes(siteMedium);
	if (cannotBreathe) {
		return { level: 'severe', cause: 'breath' };
	}

	const toleratesMedium = siteMedium ? ambientMedia.includes(siteMedium) : true;
	const min = typeof tempBand.min === 'number' ? tempBand.min : -Infinity;
	const max = typeof tempBand.max === 'number' ? tempBand.max : Infinity;
	const siteMin = typeof siteTemp.min === 'number' ? siteTemp.min : min;
	const siteMax = typeof siteTemp.max === 'number' ? siteTemp.max : max;

	let temperature: StrainLevel = 'none';
	// the side of the world's band that reaches furthest past the creature's
	const side: StrainCause = min - siteMin >= siteMax - max ? 'cold' : 'hot';
	if (!(siteMin >= min && siteMax <= max)) {
		const overlap = Math.min(max, siteMax) - Math.max(min, siteMin);
		if (overlap > 0) {
			const siteSpan = Math.max(1, siteMax - siteMin);
			temperature = overlap / siteSpan >= STRAIN_OVERLAP_COMFORT ? 'none' : 'strained';
		} else {
			const gap = -overlap;
			temperature = gap > STRAIN_GAP_SEVERE_C ? 'severe' : 'strained';
		}
	}

	// pass 68: the wrong air or water outweighs any temperature now (a half against a tenth or a quarter)
	if (!toleratesMedium) {
		return { level: 'strained', cause: 'medium' };
	}
	if (temperature === 'severe') {
		return { level: 'severe', cause: side };
	}
	if (temperature === 'strained') {
		return { level: 'strained', cause: side };
	}
	return { level: 'none', cause: null };
}

// pass 68: a grade costs less when it is the world's temperature (TEMPERATURE_STRAIN_MULTIPLIER)
export function strainMultiplierFor(level: StrainLevel, cause: StrainCause = null): number {
	const temperature = cause === 'cold' || cause === 'hot';
	if (level === 'severe') {
		return temperature ? TEMPERATURE_SEVERE_MULTIPLIER : SEVERE_STRAIN_MULTIPLIER;
	}
	if (level === 'strained') {
		return temperature ? TEMPERATURE_STRAIN_MULTIPLIER : STRAIN_MULTIPLIER;
	}
	return 1;
}

/*
	liftedStrainLevel(level) -> the grade one step up the ladder.

	Bolster (docs/design/reclamation-base-redesign.md assumption 8) lifts every ally at
	its world one grade of strain: severe to strained, strained to comfortable. A
	comfortable ally has no grade left to gain, so it takes rules.bolsterFloor hold
	instead, applied by holdAtSite below. Bolsters do not stack: two bolsterers at a world
	lift exactly one grade, the same as one.
*/
export function liftedStrainLevel(level: StrainLevel): StrainLevel {
	if (level === 'severe') {
		return 'strained';
	}
	if (level === 'strained') {
		return 'none';
	}
	return 'none';
}

// ---------------------------------------------------------------------------
// hold
// ---------------------------------------------------------------------------

/*
	baseHold(record, rules) -> number

	Hold compression (docs/design/reclamation-base-redesign.md assumption 11): the raw
	mean of vitality, resilience and endurance is read against the registry's attribute
	range and mapped onto [floor, ceiling]. Raising the floor compresses the species
	spread without touching a single creature record, which is the whole point: fairness
	lives here, never in the records.

		hold = floor + (raw - RAW_ATTRIBUTE_MIN) * (ceiling - floor) / (RAW_ATTRIBUTE_MAX - RAW_ATTRIBUTE_MIN)

	`rules` is optional and only needs to name holdFloor/holdCeiling; a caller with no
	rules object (a bench panel, a test, the draft rater) gets the module constants, which
	are the shipped first settings.
*/
export function baseHold(record: XalianRecord, rules?: Partial<Rules> | null): number {
	const attrs = (record && record.attributes) || ({} as Partial<XalianRecord['attributes']>);
	const vitality = typeof attrs.vitality === 'number' ? attrs.vitality : 0;
	const resilience = typeof attrs.resilience === 'number' ? attrs.resilience : 0;
	const endurance = typeof attrs.endurance === 'number' ? attrs.endurance : 0;
	const raw = (vitality + resilience + endurance) / 3;
	const floor = rules && typeof rules.holdFloor === 'number' ? rules.holdFloor : HOLD_FLOOR;
	const ceiling = rules && typeof rules.holdCeiling === 'number' ? rules.holdCeiling : HOLD_CEILING;
	const span = RAW_ATTRIBUTE_MAX - RAW_ATTRIBUTE_MIN;
	const value = floor + ((raw - RAW_ATTRIBUTE_MIN) * (ceiling - floor)) / span;
	const graded = wholeHoldsOn(rules) ? Math.round(value) : value;
	if (plainOn(rules)) {
		// plain: the graded base hold over the divisor, as a whole number held to the plain range
		const divisor = rules && typeof rules.plainHoldDivisor === 'number' ? rules.plainHoldDivisor : PLAIN_HOLD_DIVISOR;
		const lowest = rules && typeof rules.plainHoldMin === 'number' ? rules.plainHoldMin : PLAIN_HOLD_MIN;
		const highest = rules && typeof rules.plainHoldMax === 'number' ? rules.plainHoldMax : PLAIN_HOLD_MAX;
		return Math.min(highest, Math.max(lowest, Math.round(graded / divisor)));
	}
	return graded;
}

/*
	holdAtSite(record, site, world, options) -> number

	options: { originWorldPlanet, isSelfHomeGround (bool, precomputed) } - home ground is
	a straight lowercase compare of record.provenance.origin against the world's planet
	name (design doc: "home ground: hold is multiplied by 1.5 on the creature's origin
	world"). packBondedKinAtSite / solitaryAlliesAtSite let callers (the rules engine, which
	knows who else stands at the site) fold in the trait bonuses/penalties; they default to
	0 so this function is usable standalone (e.g. by tests and the card-inspection panel).
*/
export function holdAtSite(
	record: XalianRecord,
	site: AnySite | null | undefined,
	worldArg: WorldFacts | null | undefined,
	opts: PrepareOptions & { bolstered?: boolean; bolsterScale?: number } = {},
): HoldResult {
	const world = worldOfSite(site, worldArg);
	const rules = opts.rules as Partial<Rules> | undefined;
	const base = baseHold(record, rules);
	if (plainOn(rules)) {
		/*
			PLAIN: the base hold and one world-fit step. Home suits it (+1); severe strain, which
			includes a medium it cannot breathe, is hostile (-1, never below 1); everything else,
			mild strain included, is neutral. No world element penalty, willpower, bolster relief,
			pack-bonded or solitary.
		*/
		const homeOrigin = record && record.provenance && record.provenance.origin;
		const atHome = !!homeOrigin && !!(world && world.planet) && String(homeOrigin).toLowerCase() === String(world.planet).toLowerCase();
		const plainStrain = strainOf(record, site, world).level;
		const fit = atHome ? 1 : plainStrain === 'severe' ? -1 : 0;
		return {
			value: Math.max(1, base + fit),
			level: plainStrain,
			heldLevel: plainStrain,
			effectiveLevel: plainStrain,
			willful: false,
			bolstered: false,
			isHome: atHome,
			matchup: 1,
			fit,
		};
	}
	// pass 71: a world's element touches a creature only where it is a bad place for it
	const matchup = worldElementFactor(record, world && world.element, rules);
	const origin = record && record.provenance && record.provenance.origin;
	const isHome = !!origin && !!(world && world.planet) && String(origin).toLowerCase() === String(world.planet).toLowerCase();
	const homeGround = isHome ? homeGroundOf(rules) : 1;
	const { level, cause } = strainOf(record, site, world);
	// willpower's job (assumption 17): a willful creature holds against the world, one
	// grade less strain, applied BEFORE bolster so the two never stack past comfortable.
	const willful = isWillful(record, rules);
	const heldLevel = willful ? liftedStrainLevel(level) : level;
	// bolster (assumption 8): one more grade of strain relief while a bolsterer stands
	// here, and a flat bolsterFloor for a creature that is already comfortable. Charisma
	// scales what the bolsterer restores (assumption 17): opts.bolsterScale is the
	// bolsterer's presence scale, 1 for a caller that does not know who is bolstering.
	const bolstered = !!opts.bolstered;
	const bolsterScale = typeof opts.bolsterScale === 'number' ? opts.bolsterScale : 1;
	const effectiveLevel = bolstered ? liftedStrainLevel(heldLevel) : heldLevel;
	const strain = strainMultiplierFor(effectiveLevel, cause);

	// the lift is priced as a delta so the bolsterer's charisma can scale exactly what the
	// bolster added and nothing else
	const unlifted = base * matchup * homeGround * strainMultiplierFor(heldLevel, cause);
	let value = unlifted + (base * matchup * homeGround * strain - unlifted) * bolsterScale;
	if (bolstered && heldLevel === 'none') {
		const floorBonus = rules && typeof rules.bolsterFloor === 'number' ? rules.bolsterFloor : BOLSTER_FLOOR;
		value += floorBonus * bolsterScale;
	}

	const kinAtSite = typeof opts.packBondedKinAtSite === 'number' ? opts.packBondedKinAtSite : 0;
	const alliesAtSite = typeof opts.solitaryAlliesAtSite === 'number' ? opts.solitaryAlliesAtSite : 0;
	if (kinAtSite > 0 && hasAnyTraitKeyword(record, 'pack-bonded')) {
		value += kinAtSite; // PACK_BOND_HOLD_BONUS_PER_KIN = 1, folded in directly here
	}
	if (alliesAtSite > 0 && hasAnyTraitKeyword(record, 'solitary')) {
		value -= alliesAtSite; // SOLITARY_HOLD_PENALTY_PER_ALLY = 1
	}

	// pass 59: the hold at the world is whole too, rounded once after every factor, so the
	// card's normal hold times its factor lands on its number to within that one rounding
	if (wholeHoldsOn(rules)) {
		value = Math.round(value);
	}

	// `level` is the creature's own strain grade, as the plinth prints it; `effectiveLevel`
	// is the grade actually used for the arithmetic once willpower and a bolsterer have
	// lifted it.
	return { value, level, heldLevel, effectiveLevel, willful, bolstered, isHome, matchup };
}

// ---------------------------------------------------------------------------
// speed, willpower, presence (assumption 17: every attribute a job)
// ---------------------------------------------------------------------------

/*
	speedOf(record) -> the mean of reflex and agility.

	Named `initiative` until Pass 2's vocabulary ruling. Speed orders the attacks at a
	world and, at or above rules.swiftSpeed, lets the creature move once per round during
	Deploy (assumption 20).
*/
export function speedOf(record: XalianRecord): number {
	const attrs = (record && record.attributes) || ({} as Partial<XalianRecord['attributes']>);
	const reflex = typeof attrs.reflex === 'number' ? attrs.reflex : 0;
	const agility = typeof attrs.agility === 'number' ? attrs.agility : 0;
	return (reflex + agility) / 2;
}

// DEPRECATED, one pass only: the old name for speedOf. Callers outside this package are
// being moved to speedOf; do not add new uses.
export const initiativeOf = speedOf;

export function isSwift(record: XalianRecord, rules?: Partial<Rules> | null): boolean {
	// plain: speed no longer matters, so nothing moves swiftly
	if (plainOn(rules)) {
		return false;
	}
	if (rules && rules.swiftMove === false) {
		return false;
	}
	const threshold = rules && typeof rules.swiftSpeed === 'number' ? rules.swiftSpeed : SWIFT_SPEED;
	return speedOf(record) >= threshold;
}

export function isWillful(record: XalianRecord, rules?: Partial<Rules> | null): boolean {
	if (rules && rules.willful === false) {
		return false;
	}
	const threshold = rules && typeof rules.willfulThreshold === 'number' ? rules.willfulThreshold : WILLFUL_THRESHOLD;
	const attrs = (record && record.attributes) || ({} as Partial<XalianRecord['attributes']>);
	const willpower = typeof attrs.willpower === 'number' ? attrs.willpower : 0;
	return willpower >= threshold;
}

// ---------------------------------------------------------------------------
// acts
// ---------------------------------------------------------------------------

// printed(ability) = max(1, round((intensity / 10) * (0.5 + governingAttr / 100))) - same
// formula the first design's tributeCardBuilder.js uses (printedPower), governing
// attribute looked up per this design's own action table since the action vocabulary and
// its class groupings differ from the first design.
export function magnitudeOf(intensity: number, governingAttrValue: number | undefined): number {
	const attr = typeof governingAttrValue === 'number' ? governingAttrValue : 50;
	const raw = (intensity / 10) * (0.5 + attr / 100);
	return Math.max(1, Math.round(raw));
}

/*
	buildActs(record, strainMult) -> [{ name, action, class, magnitude, instrument,
	signature }] - one act per ability, magnitude computed against strain only (the
	type-chart-vs-target scaling happens later, per-target, in magnitudeAgainst).
*/
export function buildActs(record: XalianRecord, strainMult: number, magnitudeScale?: number): Act[] {
	// the global magnitude rescale (assumption 12) is applied here, once, so every
	// downstream reading of an act's magnitude is already in the game's own units
	const scale = typeof magnitudeScale === 'number' ? magnitudeScale : MAGNITUDE_SCALE;
	/*
		PASS 7. Reads the record's own fields through recordReading.ts rather than projecting
		each action onto a legacy key. An action the table cannot express comes back as
		UNSUPPORTED and is left out of the acts entirely, which is what makes a creature with
		nothing this game can use show as unavailable rather than silently striking.
	*/
	return readRecord(record).usable.map((reading) => {
		const attrs = (record && record.attributes) as unknown as Record<string, number> || {};
		const attrValue = reading.governingAttribute ? attrs[reading.governingAttribute] : undefined;
		const printed = magnitudeOf(reading.intensity, attrValue);
		/*
			PASS 32. An AFFLICT aimed at an enemy is an attack at this table, so it classes with
			the attacks. Before this, an afflict fell to SUPPORT and `blowActOf` could not find
			an attacking act for a creature whose only act applies a condition, which sent it in
			swinging the synthetic MIN_BLOW_MAGNITUDE fallback: measured at 3.2 percent of sends
			against 0.0 on main, which is the regression this branch prevents.

			An afflict aimed only at itself stays SUPPORT, because a creature steadying itself
			is not throwing a blow.
		*/
		const afflictsOthers = reading.role === EFFECT_ROLE.AFFLICT && reading.touchesOthers;
		const attacks = reading.role === EFFECT_ROLE.ATTACK || afflictsOthers;
		const actClass: ActClass = !attacks
			? (ACT_CLASS.SUPPORT as ActClass)
			: reading.delivery === 'contact'
				? (ACT_CLASS.CONTACT as ActClass)
				: (ACT_CLASS.PROJECTION as ActClass);
		return {
			name: reading.name,
			// the table's own word for what this act is, no longer a legacy action key
			action: reading.role === EFFECT_ROLE.SHIELD ? 'ward'
				: reading.role === EFFECT_ROLE.MEND ? 'mend'
					: reading.area ? 'sweep' : 'strike',
			class: actClass,
			// the printed magnitude the record would carry on a plate, before strain and
			// before the game's own rescale, kept for the dossier
			printedMagnitude: printed,
			magnitude: reading.role === EFFECT_ROLE.ATTACK
				? round1(Math.max(0, printed * strainMult * scale))
				: round1(Math.max(0, printed * strainMult * scale)),
			instrument: reading.instrument,
			signature: reading.signature,
			// pass 7: what the record actually says, carried for the dossier and for rules
			effectKind: reading.effectKind,
			area: reading.area,
			range: reading.range,
			reach: reading.reach,
			// pass 32: the conditions this act applies, carried so the Clash can leave them
			...(reading.statusEffects && reading.statusEffects.length
				? { statusEffects: reading.statusEffects }
				: {}),
		};
	});
}

// one decimal place everywhere a magnitude or a hold is shown or subtracted, so the
// balance bar moves by a number a handler can read off the plinth
export function round1(value: number): number {
	return Math.round(value * 10) / 10;
}

/*
	magnitudeAgainst(actor, act, target) -> number

	actor/target are prepared creature-on-table views (from prepare()) or raw records +
	strain level; act is one entry from buildActs(). Applies the type chart (actor
	element vs target element, blended target secondary) on top of the act's own
	strain-scaled base magnitude. Strain is already folded into act.magnitude by
	buildActs(), so this only adds the target matchup.
*/
export function magnitudeAgainst(actorRecord: XalianRecord, act: Act, targetRecord: XalianRecord, rules?: Partial<Rules> | null): number {
	// plain: a fixed hit moved one step by the element, by the act's own word
	if (plainOn(rules) && (act.action === 'strike' || act.action === 'sweep')) {
		return plainHitAgainst(actorRecord, act.action, targetRecord, rules);
	}
	const matchup = targetMatchupMultiplier(actorRecord, targetRecord, rules);
	return round1(Math.max(0.1, act.magnitude * matchup));
}

// ---------------------------------------------------------------------------
// favored act (used when a creature is not given an order)
// ---------------------------------------------------------------------------

const HOLD_ACT: Act = { action: 'hold', class: null, magnitude: 0, printedMagnitude: 0, name: 'Hold' };

/*
	favoredAct(record, acts) -> one entry of `acts`, or a synthetic { action: 'hold' }.

	Resolves the archetype's FAVORED_ACT_BY_ARCHETYPE spec against the creature's actual
	ability list (see expeditionInterpretation.ts's long comment on that table for the
	reasoning). Falls back to 'hold' if the archetype favors a specific action the
	creature does not have, or if the creature has no acts of the preferred classes.
*/
export function favoredAct(record: XalianRecord, acts: Act[]): Act {
	const archetypeKey = record && record.archetype && record.archetype.key;
	const spec = getFavoredActSpec(archetypeKey);
	if (!spec || acts.length === 0) {
		return HOLD_ACT;
	}

	if (spec.prefer === 'hold') {
		return HOLD_ACT;
	}

	if (spec.prefer === 'specificAction') {
		const found = acts.find((a) => a.action === spec.action);
		if (found) {
			return found;
		}
		return HOLD_ACT;
	}

	if (spec.prefer === 'strongestOverall') {
		return acts.reduce((best: Act | null, a) => (!best || a.magnitude > best.magnitude ? a : best), null) as Act;
	}

	if (spec.prefer === 'strongestOfClass') {
		const classes = spec.classes || [];
		const inClass = acts.filter((a) => a.class !== null && classes.includes(a.class));
		if (inClass.length === 0) {
			return HOLD_ACT;
		}
		if (Array.isArray(spec.actionPriority)) {
			for (const preferredAction of spec.actionPriority) {
				const found = inClass.filter((a) => a.action === preferredAction);
				if (found.length > 0) {
					return found.reduce((best, a) => (!best || a.magnitude > best.magnitude ? a : best));
				}
			}
		}
		return inClass.reduce((best, a) => (!best || a.magnitude > best.magnitude ? a : best));
	}

	return HOLD_ACT;
}

// ---------------------------------------------------------------------------
// roles (docs/design/reclamation-base-redesign.md assumption 4)
// ---------------------------------------------------------------------------

/*
	roleOf(record, rules) -> 'strike' | 'sweep' | 'bolster' | 'shield' | 'none'

	Every creature is a hold and exactly one role. The rule, written down once:

	1. The four PRESENCE archetypes (survivor, bulwark, stalwart, sage) are presences.
	   Between the two presences the default is shield for bulwark and stalwart, bolster
	   for survivor and sage (PRESENCE_BY_ARCHETYPE). "Unless the record's abilities
	   clearly say otherwise" is read as: a presence that carries a ward ability and no
	   mend ability is a shield whatever its archetype says, and one that carries a mend
	   and no ward is a bolster. Carrying both, or neither, leaves the archetype's default
	   standing, since nothing in the record then points one way.
	2. Everyone else is a blow: a SWEEP if it carries any of the sweep abilities
	   (burst, spray, cloud), else a STRIKE.

	`rules.roles` is the ablation switch (assumption 15): a role turned off degrades the
	creature to a plain strike if it was a sweep, and to a plain holder (ROLE.NONE) if it
	was a presence, so a batch can measure what each role actually carries.
*/
export function roleOf(record: XalianRecord, rules?: Partial<Rules> | null): Role {
	const natural = naturalRoleOf(record);
	const toggles = (rules && rules.roles) || null;
	if (!toggles) {
		return natural;
	}
	if (natural === ROLE.SWEEP && toggles.sweep === false) {
		return ROLE.STRIKE as Role;
	}
	if (natural === ROLE.BOLSTER && toggles.bolster === false) {
		return ROLE.NONE as Role;
	}
	if (natural === ROLE.SHIELD && toggles.shield === false) {
		return ROLE.NONE as Role;
	}
	return natural;
}

// the role before any ablation switch is applied
export function naturalRoleOf(record: XalianRecord): Role {
	/*
		SCHEMA 5 RETIRED `archetype`, AND STATES SOMETHING BETTER IN ITS PLACE.

		Rule 1 below made a creature a presence when its ARCHETYPE said so, and read its
		abilities only to pick which presence. On a schema 5 record `record.archetype` is
		undefined, so that branch never fires, and the measured result was a roster with no
		presences at all: 86 strike, 6 sweep, 0 shield, 0 bolster over 96 creatures. Twelve
		of those creatures DO carry a shield or a mend; eleven of the twelve also carry an
		attack, and without an archetype to mark them a presence they all read as strikes.
		Two of the game's four roles would have quietly ceased to exist.

		What schema 5 offers instead is the SIGNATURE: the record names one ability as the
		thing this creature fundamentally is, stated outright where schema 4 had to infer it
		from an archetype label. So a creature whose signature shields is a shield, and one
		whose signature mends is a bolster. That is a truer reading than the archetype was:
		it is about what this individual actually does, not which of sixteen labels its
		species was filed under.

		A creature that carries a shield or a mend on an ORDINARY action, with an attacking
		signature, stays a blow. It can still be flipped to that role by act flip (pass 25),
		which is exactly the decision act flip exists to offer.
	*/
	const archetypeKey = record && (record as any).archetype && (record as any).archetype.key
		? String((record as any).archetype.key).toLowerCase()
		: null;
	/*
		PASS 7. The role is read off what the record's actions DO (their primary effects and
		whether they land on an area) rather than off a projection onto sixteen legacy keys.
		The archetype still decides which presence a support creature is when its own actions
		do not say, exactly as before; what changed is where "does it ward" and "does it mend"
		are answered from.

		A creature with no usable action at all has no role: it is unavailable at this table
		(readRecord().fieldable is false) and ROLE.NONE is what the board shows.
	*/
	const reading = readRecord(record);
	if (!reading.fieldable) {
		return ROLE.NONE as Role;
	}

	/*
		Schema 5's reading: the signature ability decides. Checked before the archetype so a
		record carrying both is read by what it states rather than by what it was labelled.
	*/
	const signatureAction = reading.actions.find((a) => a.signature)
		|| reading.passives.find((a) => a.signature);
	if (signatureAction) {
		if (signatureAction.role === EFFECT_ROLE.SHIELD) {
			return ROLE.SHIELD as Role;
		}
		if (signatureAction.role === EFFECT_ROLE.MEND) {
			return ROLE.BOLSTER as Role;
		}
	}

	const presenceDefault = archetypeKey
		? (PRESENCE_BY_ARCHETYPE as Record<string, Role>)[archetypeKey]
		: undefined;
	if (presenceDefault) {
		if (reading.hasShield && !reading.hasMend) {
			return ROLE.SHIELD as Role;
		}
		if (reading.hasMend && !reading.hasShield) {
			return ROLE.BOLSTER as Role;
		}
		return presenceDefault;
	}

	return reading.hasArea ? (ROLE.SWEEP as Role) : (ROLE.STRIKE as Role);
}

/*
	flippableRolesOf(record, rules) -> the roles this record can actually support, natural
	first.

	PASS 25 (act flip). The handler may only choose a behaviour the creature's own actions can
	produce: a creature with no protect action can never be a shield, whatever the player
	presses. Measured over 435 creatures on five seeds, 72.3 percent support two or more, which
	is the "too little expression" the lever pool's condition asks about.

	The natural role is always first and always present, so the list doubles as "what would
	happen if the handler chose nothing".
*/
export function flippableRolesOf(record: XalianRecord, rules?: Partial<Rules> | null): Role[] {
	const reading = readRecord(record);
	if (!reading.fieldable) {
		return [];
	}
	const natural = naturalRoleOf(record);
	const out: Role[] = [natural];
	const add = (role: Role) => {
		if (!out.includes(role)) {
			out.push(role);
		}
	};
	// an attacking action makes a blow role available; an area one makes the sweep available
	if (reading.usable.some((a) => a.role === EFFECT_ROLE.ATTACK && !a.area)) {
		add(ROLE.STRIKE as Role);
	}
	if (reading.usable.some((a) => a.role === EFFECT_ROLE.ATTACK && a.area)) {
		add(ROLE.SWEEP as Role);
	}
	if (reading.hasShield) {
		add(ROLE.SHIELD as Role);
	}
	if (reading.hasMend) {
		add(ROLE.BOLSTER as Role);
	}
	return out;
}

/*
	blowActOf(record, acts, role) -> one entry of `acts`, or a synthetic minimum strike.

	A blow creature throws one blow: the magnitude of its favored ATTACKING ability
	(assumption 4 keeps the existing favoredAct machinery), rescaled by the magnitude
	scale that buildActs has already folded in. A sweep throws its strongest sweep
	ability, since that is what made it a sweep in the first place. A blow creature with
	no attacking ability at all strikes at MIN_BLOW_MAGNITUDE; `fallback` marks that case
	so the simulator can count how often it fires.
*/
/*
	PASS 69. What a support creature mends for: its strongest heal, or, when the record
	carries no heal (a support creature by its archetype rather than its acts), its strongest
	act of any kind. Already scaled by strain and the magnitude scale, as every act is.
*/
export function mendMagnitudeOf(acts: Act[]): number {
	const mends = acts.filter((a) => a.action === 'mend');
	const pool = mends.length ? mends : acts;
	return pool.reduce((best, a) => Math.max(best, a.magnitude || 0), 0);
}

export function blowActOf(record: XalianRecord, acts: Act[], role: Role): Act | null {
	const minimum: Act = {
		name: 'Blow',
		action: 'strike',
		class: ACT_CLASS.CONTACT as ActClass,
		printedMagnitude: MIN_BLOW_MAGNITUDE,
		magnitude: MIN_BLOW_MAGNITUDE,
		fallback: true,
	};
	if (role !== ROLE.STRIKE && role !== ROLE.SWEEP) {
		return null;
	}
	const attacking = acts.filter((a) => a.class !== (ACT_CLASS.SUPPORT as ActClass));
	if (role === ROLE.SWEEP) {
		/*
			pass 7: an act sweeps because the record gives it an area footprint, not because
			its legacy key happened to be one of burst, spray or cloud.

			It must also be an ATTACK. 104 of the pool's protect actions carry an area (a
			barrier thrown over everyone standing here), and reading area alone picked those
			as a creature's one blow, which made 13 of 268 attackers throw a shield as their
			attack. The support filter is applied first so an area shield stays a shield.
		*/
		const sweeps = attacking.filter((a) => a.area === true);
		if (sweeps.length > 0) {
			return sweeps.reduce((best, a) => (!best || a.magnitude > best.magnitude ? a : best));
		}
	}
	if (attacking.length === 0) {
		return minimum;
	}
	const favored = favoredAct(record, acts);
	if (favored && favored.action !== 'hold' && favored.class !== (ACT_CLASS.SUPPORT as ActClass)
		&& attacking.some((a) => a.action === favored.action && a.name === favored.name)) {
		return favored;
	}
	return attacking.reduce((best, a) => (!best || a.magnitude > best.magnitude ? a : best));
}

// ---------------------------------------------------------------------------
// conduct
// ---------------------------------------------------------------------------

export function conductOf(record: XalianRecord): Conduct {
	const archetypeKey = record && (record as any).archetype && (record as any).archetype.key;
	const temperament = (record && record.temperament) || ({} as Partial<XalianRecord['temperament']>);
	/*
		Schema 4 read the line off the archetype; schema 5 has none, and reading nothing gave
		every creature in a pool the same line (measured: 96 of 96 on `enemySentEarliest`).
		The archetype is still honoured when a record carries one, so archived records read
		exactly as before, and temperament decides otherwise.
	*/
	const spec = getConductSpec(archetypeKey) || conductFromTemperament(temperament as any);
	const at = (v: number | undefined) => (typeof v === 'number' ? v : 50);
	return {
		attacking: spec.attacking,
		supporting: spec.supporting,
		boldness: at(temperament.boldness),
		curiosity: at(temperament.curiosity),
		energy: at(temperament.energy),
		aggression: at(temperament.aggression),
		sociability: at(temperament.sociability),
		isHighBoldness: at(temperament.boldness) >= TEMPERAMENT_HIGH_THRESHOLD,
		isLowBoldness: at(temperament.boldness) <= TEMPERAMENT_LOW_THRESHOLD,
		isHighSociability: at(temperament.sociability) >= TEMPERAMENT_HIGH_THRESHOLD,
		isHighCuriosity: at(temperament.curiosity) >= TEMPERAMENT_HIGH_THRESHOLD,
		isHighAggression: at(temperament.aggression) >= TEMPERAMENT_HIGH_THRESHOLD,
	};
}

// ---------------------------------------------------------------------------
// prepare() - the full derived view
// ---------------------------------------------------------------------------

/*
	prepare(record, site, world, sentIndex, opts) -> the full derived view of one creature
	standing at one site:

		record, id, site, world, sentIndex,
		baseHold, hold, holdMultiplier, isHome, bolstered,
		speed, willful, swift, presenceScale, strainLevel, effectiveStrainLevel, strainMultiplier,
		acts, favoredAct, role, blow, blowMagnitude, blowIsFallback,
		conduct, traitKeywords,
		stealthy, armored, resilient, menacing, packBonded, solitary

	`opts` may carry { packBondedKinAtSite, solitaryAlliesAtSite } for the trait hold
	adjustments, { bolstered: true } when a bolsterer stands at this site
	(docs/design/reclamation-base-redesign.md assumption 8), and { rules } so the hold
	compression, the magnitude scale and the role ablations travel with the match rather
	than being read off the module constants. The rules engine recomputes all of these
	whenever the company at a site changes.
*/
export function prepare(
	record: XalianRecord,
	site: AnySite | null | undefined,
	worldArg: WorldFacts | null | undefined,
	sentIndex: number,
	opts: PrepareOptions = {},
): PreparedCreature {
	const world = worldOfSite(site, worldArg);
	const rules = opts.rules as Partial<Rules> | undefined;
	const { level, cause: strainCause } = strainOf(record, site, world);
	// willpower first, then bolster, and never past comfortable (assumption 17)
	const willful = isWillful(record, rules);
	const heldLevel = willful ? liftedStrainLevel(level) : level;
	const bolstered = !!opts.bolstered;
	const effectiveLevel = bolstered ? liftedStrainLevel(heldLevel) : heldLevel;
	const strainMult = strainMultiplierFor(effectiveLevel, strainCause);
	const { value: hold, isHome, matchup } = holdAtSite(record, site, world, opts);
	const magnitudeScale = rules && typeof rules.magnitudeScale === 'number' ? rules.magnitudeScale : MAGNITUDE_SCALE;
	const acts = buildActs(record, strainMult, magnitudeScale);
	const traitKeywords = traitKeywordsOf(record);
	/*
		PASS 25, ACT FLIP. The role is normally derived from what the record's actions do. With
		rules.actFlip on, the HANDLER may name one of the roles the record can actually support,
		and that choice is honoured here - one place, so every reading of the creature (its
		blow, its hold contribution, the preview, the bot's scoring) follows the same role and
		none of them can disagree.

		An illegal or absent choice falls back to the natural role rather than failing, so a
		stale saved choice or a caller that does not know about the lever behaves exactly as
		before.
	*/
	const natural = roleOf(record, rules);
	const chosen = rules && (rules as Partial<Rules>).actFlip && opts.chosenRole
		? opts.chosenRole
		: null;
	const role = chosen && flippableRolesOf(record, rules).includes(chosen as Role)
		? (chosen as Role)
		: natural;
	const gradedBlow = blowActOf(record, acts, role);
	// plain: a blow is what the act does, a fixed number, not the record's magnitude
	const plain = plainOn(rules);
	const blow = plain && gradedBlow ? { ...gradedBlow, magnitude: plainHitOf(role, rules) } : gradedBlow;

	return {
		record,
		id: record.id,
		site: site || null,
		world,
		sentIndex,
		baseHold: baseHold(record, rules),
		hold,
		holdMultiplier: matchup,
		isHome,
		bolstered,
		// Pass 2 vocabulary (assumption 17): initiative is speed everywhere the table can
		// read it. `willful`, `swift` and `presenceScale` are the other three attribute
		// jobs, exposed so the plinth and the preview can print them.
		speed: speedOf(record),
		willful,
		swift: isSwift(record, rules),
		presenceScale: presenceScaleOf(record, rules),
		strainLevel: level,
		strainCause,
		heldStrainLevel: heldLevel,
		effectiveStrainLevel: effectiveLevel,
		strainMultiplier: strainMult,
		acts,
		favoredAct: favoredAct(record, acts),
		// the base redesign's four roles (assumption 4); `blow` is null for a presence and
		// for a creature whose role has been switched off by a rules ablation
		role,
		blow,
		blowMagnitude: blow ? blow.magnitude : 0,
		blowIsFallback: !!(blow && blow.fallback),
		// pass 69: the number it mends for at its turn, charisma and rules.supportMend in
		mendMagnitude: role === ROLE.BOLSTER && plain
			? plainHitOf(ROLE.BOLSTER, rules)
			: role === ROLE.BOLSTER
			? round1(mendMagnitudeOf(acts) * (rules && typeof rules.supportMend === 'number' ? rules.supportMend : SUPPORT_MEND) * presenceScaleOf(record, rules))
			: 0,
		conduct: conductOf(record),
		traitKeywords,
		stealthy: traitKeywords.includes('stealthy'),
		armored: traitKeywords.includes('armored'),
		resilient: traitKeywords.includes('resilient'),
		menacing: traitKeywords.includes('menacing'),
		packBonded: traitKeywords.includes('pack-bonded'),
		solitary: traitKeywords.includes('solitary'),
	};
}

/*
	PASS 7. Whether this table can field the creature at all, and the words to say when it
	cannot (docs/design/reclamation-ownership-brief.md: "a creature with a capability a game
	does not support is explicitly unavailable in that game rather than misread ... a throw
	must become a visible 'cannot be fielded here' and never a silent strike").

	Measured over the seed-7 pool of 400 records, every creature is fieldable and every
	action is expressible, so this path costs nothing on current content. It exists so that
	the day a generation release produces an effect family this game has no rule for, the
	bench says so in words rather than quietly treating it as a strike.
*/
export function isFieldable(record: XalianRecord | null | undefined): boolean {
	return readRecord(record).fieldable;
}

export interface Unavailability {
	fieldable: boolean;
	/** one sentence per action the table cannot speak */
	reasons: string[];
}

export function unavailabilityOf(record: XalianRecord | null | undefined): Unavailability {
	const reading = readRecord(record);
	return { fieldable: reading.fieldable, reasons: reading.unsupportedReasons };
}
