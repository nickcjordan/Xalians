// Tier: immersive. Crater Command is active artillery play inside the Arcade shell.
import * as React from 'react';
import { track } from '@/lib/analytics';
import {
  ARTILLERY_HEIGHT,
  ARTILLERY_BARREL_LENGTH,
  ARTILLERY_CONDITIONS,
  ARTILLERY_MAP_WIDTHS,
  ARTILLERY_MAX_INTEGRITY,
  ARTILLERY_PAYLOADS,
  ARTILLERY_PAYLOAD_RULES,
  ARTILLERY_RAMPART_GUARD,
  ARTILLERY_SPECIAL_PAYLOADS,
  applyArtilleryMove,
  applyArtilleryShot,
  artilleryMovedX,
  artilleryNominalReach,
  chooseArtilleryBotShot,
  createArtilleryState,
  simulateArtilleryShot,
  artilleryTerrainImpactStages,
  terrainHeight,
  type ArtilleryAction,
  type ArtilleryDifficulty,
  type ArtilleryMapSize,
  type ArtilleryMode,
  type ArtilleryMobility,
  type ArtilleryMove,
  type ArtilleryOutcome,
  type ArtilleryPayload,
  type ArtillerySide,
  type ArtilleryShot,
  type ArtilleryState,
  type ArtilleryWorld,
} from '@xalians/rules/arcade';

import { arcadeGame } from '@/arcade/catalog';
import { createArtillerySound } from '@/arcade/artillerySound';
import { arcadeSessionId, completeArcadeGame, dailyArcadeSeed, practiceArcadeSeed } from '@/arcade/progress';
import { ArcadeGameShell } from '@/components/arcade/ArcadeGameShell';
import { Button } from '@/components/ui/button';
import { Volume2, VolumeX } from 'lucide-react';

const GAME = arcadeGame('artillery')!;

type AnimatedShot = {
  outcome: ArtilleryOutcome;
  progress: number;
  phase: 'move' | 'charge' | 'flight' | 'impact' | 'settle';
  shooter: ArtillerySide;
  shot: Required<ArtilleryShot>;
  flightDuration: number;
} | null;
type ActiveThrust = {
  side: ArtillerySide;
  direction: Exclude<ArtilleryMove, 0>;
  mobility: ArtilleryMobility;
  pulse: number;
  phase: 'thrust' | 'landing';
  launchX: number;
  launchY: number;
  startFuel: number;
  flightY: number;
  landingProgress: number;
} | null;
type CombatStats = {
  shots: number;
  hits: number;
  damage: number;
  directHits: number;
  closeBlocks: number;
  shelfBlocks: number;
  terrainShift: number;
  payloads: ArtilleryPayload[];
};
type AftermathMark = {
  id: string;
  x: number;
  payload: ArtilleryPayload;
  createdTurn: number;
};
type ShotVerdict = { title: string; detail: string };

export function artilleryCloseLaunchHits(outcome: ArtilleryOutcome, shooterX: number, side: ArtillerySide, freeRange: number): number {
  if (outcome.payload === 'bloom' || freeRange < 48) return 0;
  const forward = side === 'left' ? 1 : -1;
  return outcome.projectiles.filter(({ impact }) => impact && forward * (impact.x - shooterX) >= 0 && forward * (impact.x - shooterX) <= 24).length;
}

export function artilleryShelfRisk(outcome: ArtilleryOutcome, shooterX: number, targetX: number, freeRange: { near: number; far: number }): boolean {
  if (outcome.payload === 'bloom' || outcome.damage > 0 || outcome.outOfBounds) return false;
  const forward = targetX > shooterX ? 1 : -1;
  const targetDistance = Math.abs(targetX - shooterX);
  if (targetDistance < 50 || freeRange.far < targetDistance - 12 || freeRange.near > targetDistance + 32) return false;
  return outcome.projectiles.every(({ impact }) => impact
    && forward * (impact.x - shooterX) > 24
    && forward * (targetX - impact.x) >= 18);
}

export function artilleryNextSortieTip({ mode, difficulty, won, accuracy, specialRounds, closeBlocks = 0, shelfBlocks = 0 }: {
  mode: ArtilleryMode;
  difficulty: ArtilleryDifficulty;
  won: boolean;
  accuracy: number;
  specialRounds: number;
  closeBlocks?: number;
  shelfBlocks?: number;
}): string {
  if (closeBlocks >= 2) return 'Your firing line caught the near ridge. Jet clear of the lip or blast an exit before adjusting range.';
  if (shelfBlocks >= 2) return 'Air range reached the rival, but intervening shelves caught your shots. Loft the barrel or breach the ridge.';
  if (mode === 'range') return accuracy < 50
    ? 'Match the coarse air range to the rival, then correct from each impact.'
    : 'Try a different weapon sequence or planet and beat this damage record.';
  if (mode === 'challenge') return won
    ? 'Try the five-round magazine on a planet with different gravity.'
    : 'Use a spread round to find range, then commit the precise strike.';
  if (mode === 'local') return 'Play from the other seat, or change worlds to alter both arcs.';
  if (accuracy < 50) return 'Match the coarse air range first, then correct from the impact.';
  if (!won && specialRounds === 0) return 'Try Drill against sheltered ground or Rampart before the next incoming hit.';
  if (!won) return 'Rematch this field and use a high arc when a ridge or wall blocks the muzzle.';
  if (difficulty === 'rookie') return 'Try Standard for a rival that uses more of its arsenal.';
  if (difficulty === 'standard') return 'Try Expert, or change planets to relearn the firing arc.';
  return 'Change planets or ranges and build a new firing solution.';
}

const RANGE_RIGS = {
  left: { name: 'Range Rig A', shortName: 'Rig A' },
  right: { name: 'Range Rig B', shortName: 'Rig B' },
} as const;

const CONDITION_SHORT = {
  standard: 'Standard gravity',
  'heavy-gravity': 'Heavy gravity',
  'thin-air': 'Low gravity',
  'dust-gust': 'Dust gusts',
} as const;

const WORLD_META: Record<ArtilleryWorld, {
  name: string;
  terrain: string;
  quirk: string;
  image: string;
  elementClass: string;
}> = {
  stonera: { name: 'Stonera', terrain: 'Cratered ridges', quirk: 'Low gravity lengthens every arc.', image: '/assets/img/planets/landscape/rock_landscape_planet.jpg', elementClass: 'el-rock' },
  magmuth: { name: 'Magmuth', terrain: 'Obsidian crags', quirk: 'Heavy gravity demands more power.', image: '/assets/img/planets/landscape/fire_landscape_planet.jpg', elementClass: 'el-fire' },
  krystos: { name: 'Krystos', terrain: 'Frozen peaks', quirk: 'Sharp ice shelves constrain driving.', image: '/assets/img/planets/landscape/ice_landscape_planet.jpg', elementClass: 'el-ice' },
  endessa: { name: 'Endessa', terrain: 'Rolling glass dunes', quirk: 'Dust gusts amplify the wind.', image: '/assets/img/planets/landscape/sand_landscape_planet.jpg', elementClass: 'el-sand' },
};

const MAP_META: Record<ArtilleryMapSize, { label: string; detail: string }> = {
  compact: { label: 'Compact', detail: '300 units · quicker duels' },
  standard: { label: 'Standard', detail: '360 units · balanced range' },
  wide: { label: 'Wide', detail: '440 units · longest shots' },
};

const PAYLOAD_META: Record<ArtilleryPayload, {
  label: string;
  shortLabel: string;
  detail: string;
  purpose: string;
  rackHint: string;
  elementClass: string;
}> = {
  shell: { label: 'Comet shell', shortLabel: 'Comet', detail: 'Heavy all-purpose blast · unlimited', purpose: 'Reliable hull damage near a well-ranged impact', rackHint: 'Core blast', elementClass: 'el-fire' },
  barb: { label: 'Razor fan', shortLabel: 'Razor', detail: 'Three splitting flechettes · broad ranging · 2 charges', purpose: 'Covers uncertainty with three separate blast points', rackHint: 'Broad spread', elementClass: 'el-rock' },
  bore: { label: 'Grav drill', shortLabel: 'Drill', detail: 'Buried shock and deep ground collapse · 2 charges', purpose: 'Damages the rig above a buried impact and drops its footing', rackHint: 'Ground shock', elementClass: 'el-sand' },
  cluster: { label: 'Starfall canister', shortLabel: 'Starfall', detail: 'Five wider microbursts · 1 charge', purpose: 'Blankets uncertain range and tears up a broad shelf', rackHint: 'Wide barrage', elementClass: 'el-chemical' },
  bloom: { label: 'Rampart forge', shortLabel: 'Rampart', detail: `Wall ahead absorbs ${ARTILLERY_RAMPART_GUARD} damage across hits. Moving leaves cover · 1 charge`, purpose: 'Build cover near your rig, then fire from behind it', rackHint: '40 cover', elementClass: 'el-plant' },
  lance: { label: 'Sunspike', shortLabel: 'Sunspike', detail: 'Fast, narrow light spear · near-Comet arc · pierces half of guard · 1 charge', purpose: 'Finishes an exposed rig or cuts through protective guard', rackHint: 'Guard piercer', elementClass: 'el-light' },
  skip: { label: 'Skipjack', shortLabel: 'Skipjack', detail: 'Ricochets once off the ground before bursting · 2 charges', purpose: 'Hops over the first ridge and strikes beyond it', rackHint: 'Ground bounce', elementClass: 'el-electric' },
  mole: { label: 'Mole mine', shortLabel: 'Mole', detail: 'Tunnels 27 units after landing, then erupts · 2 charges', purpose: 'Sneaks under a defensive lip to hit behind cover', rackHint: 'Tunnel + erupt', elementClass: 'el-sand' },
  tractor: { label: 'Tractor knot', shortLabel: 'Tractor', detail: 'Pulls a nearby rig up to 15 units toward impact and strips its cover · 1 charge', purpose: 'Drag a rival out of cover or into a crater', rackHint: 'Pull + uncover', elementClass: 'el-chemical' },
  foam: { label: 'Foam tide', shortLabel: 'Foam', detail: 'Spreads 48 units, fills low ground, then hardens · 2 charges', purpose: 'Fills craters and lays a traversable pad', rackHint: 'Ground repair', elementClass: 'el-water' },
};

export function artilleryShotVerdict(outcome: ArtilleryOutcome, shooterX: number, targetX: number, targetIntegrity = ARTILLERY_MAX_INTEGRITY, shelfBlocked = false): ShotVerdict {
  if (outcome.coverGranted > 0) return {
    title: 'Cover forged',
    detail: `${outcome.coverGranted} damage protection · moving leaves cover`,
  };
  if (outcome.rigDisplacement !== 0) return {
    title: `Rig pulled ${Math.round(Math.abs(outcome.rigDisplacement))} units`,
    detail: outcome.damage > 0 ? `${Math.min(outcome.damage, targetIntegrity)} hull damage · pulled out of cover` : 'Footing displaced · cover stripped',
  };
  if (outcome.payload === 'foam' && outcome.impact) return {
    title: 'Foam set', detail: outcome.damage > 0
      ? `${Math.min(outcome.damage, targetIntegrity)} hull damage · ground coated`
      : 'Ground coated and low spots filled for the next move',
  };
  if (outcome.damage > 0) return {
    title: `${Math.min(outcome.damage, targetIntegrity)} hull damage`,
    detail: [outcome.directHit ? 'Direct hit' : outcome.fallDamage > 0 ? 'Blast and ground collapse' : outcome.payload === 'bore' ? 'Buried shock hit' : 'Blast hit',
      outcome.guardAbsorbed > 0 ? `${outcome.guardAbsorbed} absorbed by ${outcome.payload === 'lance' ? 'pierced guard' : 'cover'}` : null,
      outcome.damage >= targetIntegrity ? 'Rig disabled' : null].filter(Boolean).join(' · '),
  };
  if (outcome.guardAbsorbed > 0) return {
    title: 'Cover held',
    detail: `${outcome.guardAbsorbed} damage absorbed`,
  };
  if (outcome.outOfBounds) return { title: 'Out of range', detail: 'Shot left the sector without landing' };
  if (!outcome.impact) return { title: 'No impact', detail: 'Shot did not reach the ground' };
  if (Math.abs(outcome.impact.x - shooterX) < 8) return {
    title: 'Muzzle blocked', detail: 'Nearby ridge intercepted the shot · raise the barrel or jump-jet clear',
  };
  if (shelfBlocked) return { title: 'Ridge intercepted', detail: 'Air range reached the rival, but terrain stopped the round · loft the barrel' };
  const direction = targetX > shooterX ? 1 : -1;
  const shortBy = (targetX - outcome.impact.x) * direction;
  const radius = ARTILLERY_PAYLOAD_RULES[outcome.payload].blastRadius;
  const gap = Math.round(Math.abs(shortBy) / 10) * 10;
  if (shortBy > radius) return { title: 'Landed short', detail: `About ${gap} units short · clear the ridge or add power` };
  if (shortBy < -radius) return { title: 'Landed long', detail: `About ${gap} units long · ease power or lower the arc` };
  return { title: 'Ridge shielded rig', detail: 'Terrain absorbed the blast' };
}

const ARTILLERY_SKY_TOP = -38;
const ARTILLERY_SCENE_TOP = -190;
const ARTILLERY_VIEW_HEIGHT = ARTILLERY_HEIGHT - ARTILLERY_SKY_TOP;
const RANGE_STARS = [
  [7, 9, 0.16], [14, 16, 0.1], [22, 7, 0.12], [31, 13, 0.08], [38, 5, 0.14],
  [47, 18, 0.09], [57, 8, 0.15], [65, 15, 0.1], [73, 5, 0.08], [82, 13, 0.14],
  [91, 8, 0.1], [96, 20, 0.08], [4, 25, 0.08], [27, 23, 0.11], [52, 27, 0.07],
] as const;

export function artilleryBarrelEndpoint(
  x: number,
  y: number,
  side: 'left' | 'right',
  angle: number,
) {
  const radians = (angle * Math.PI) / 180;
  const direction = side === 'left' ? 1 : -1;
  return {
    x: x + Math.cos(radians) * ARTILLERY_BARREL_LENGTH * direction,
    y: y - Math.sin(radians) * ARTILLERY_BARREL_LENGTH,
  };
}

export function artilleryAimFromDrag(
  startX: number,
  startY: number,
  side: ArtillerySide,
  endX: number,
  endY: number,
  fieldWidth: number,
): { angle: number; power: number } | null {
  const deltaX = endX - startX;
  const deltaY = endY - startY;
  const distance = Math.hypot(deltaX, deltaY);
  if (distance < 12 || fieldWidth <= 0) return null;

  const direction = side === 'left' ? 1 : -1;
  const directedForward = deltaX * direction;
  const directedRise = -deltaY;
  // Give small finger wobble some grace, but never turn a backwards/downwards
  // swipe into a surprising minimum-power shot.
  if (directedForward < -8 || directedRise < -8) return null;

  const forward = Math.max(1, directedForward);
  const rise = Math.max(0, directedRise);
  const angle = Math.max(10, Math.min(80, Math.round(Math.atan2(rise, forward) * 180 / Math.PI)));
  const fullPowerDistance = Math.max(120, fieldWidth * 0.48);
  const powerProgress = Math.max(0, Math.min(1, (Math.hypot(forward, rise) - 12) / (fullPowerDistance - 12)));
  const power = Math.round(15 + powerProgress * 85);
  return { angle, power };
}

const ARTILLERY_IMPACT_DURATION_MS = 2_600;
const ARTILLERY_SETTLE_DURATION_MS = 1_500;

export function artilleryFlightSample(path: readonly { x: number; y: number }[], longestPath: number, progress: number) {
  const last = Math.max(0, path.length - 1);
  const position = Math.max(0, Math.min(last, Math.max(0, Math.min(1, progress)) * Math.max(0, longestPath - 1)));
  const lower = Math.floor(position);
  const upper = Math.min(last, lower + 1);
  const fraction = position - lower;
  const from = path[lower] ?? path[0] ?? { x: 0, y: 0 };
  const to = path[upper] ?? from;
  const point = { x: from.x + (to.x - from.x) * fraction, y: from.y + (to.y - from.y) * fraction };
  return { point, path: [...path.slice(0, lower + 1), ...(fraction > 0 ? [point] : [])], arrived: position >= last };
}

export function artilleryFlightTrail(path: readonly { x: number; y: number }[]) {
  return path.slice(-12);
}

export function artilleryProjectileImpactState(
  pathLength: number,
  longestPath: number,
  flightDuration: number,
  phase: NonNullable<AnimatedShot>['phase'],
  progress: number,
) {
  if (phase === 'move' || phase === 'charge') return null;
  const arrival = Math.max(0, (pathLength - 1) / Math.max(1, longestPath - 1)) * flightDuration;
  const elapsed = phase === 'flight'
    ? progress * flightDuration
    : phase === 'impact'
      ? flightDuration + progress * ARTILLERY_IMPACT_DURATION_MS
      : flightDuration + ARTILLERY_IMPACT_DURATION_MS + progress * ARTILLERY_SETTLE_DURATION_MS;
  const age = elapsed - arrival;
  if (age < 0) return null;
  if (age < ARTILLERY_IMPACT_DURATION_MS) return { phase: 'impact' as const, progress: age / ARTILLERY_IMPACT_DURATION_MS };
  return { phase: 'settle' as const, progress: Math.min(1, (age - ARTILLERY_IMPACT_DURATION_MS) / ARTILLERY_SETTLE_DURATION_MS) };
}

export function artilleryFlightDurationMs(pathLength: number, gravity: number, payload: ArtilleryPayload): number {
  const payloadPace: Record<ArtilleryPayload, number> = {
    shell: 1,
    barb: 0.96,
    bore: 1.04,
    cluster: 1.06,
    bloom: 1.1,
    lance: 0.82,
    skip: 1.1,
    mole: 1.18,
    tractor: 1.08,
    foam: 1.08,
  };
  const simulatedTravel = Math.max(2_400, Math.min(5_200, pathLength * 60));
  return Math.round(simulatedTravel * payloadPace[payload] / Math.sqrt(Math.max(0.55, gravity)));
}

export function artilleryTerrainSlopeDegrees(terrain: readonly number[], x: number): number {
  const sample = Math.max(1.5, Math.min(3, terrain.length / 120));
  const left = terrainHeight(terrain, x - sample);
  const right = terrainHeight(terrain, x + sample);
  const angle = Math.atan2(-(right - left), sample * 2) * 180 / Math.PI;
  return Math.max(-52, Math.min(52, angle));
}

export function artilleryMoveAnimationProgress(
  phase: NonNullable<AnimatedShot>['phase'] | null,
  progress: number,
  move: ArtilleryMove,
) {
  if (move === 0 || phase === null) return 0;
  if (phase !== 'move') return 1;
  const clamped = Math.max(0, Math.min(1, progress));
  return clamped * clamped * (3 - 2 * clamped);
}

export function artilleryJetFlightY(launchY: number, fuelSpent: number, startFuel: number): number {
  const progress = Math.max(0, Math.min(1, fuelSpent / Math.max(1, startFuel)));
  // Holding the jet keeps producing lift. The old sine arc descended back to
  // ground at full throttle even before the pilot released the control.
  return Math.max(7, launchY - 50 * (1 - Math.exp(-3.2 * progress)));
}

export function artilleryImpactRevealProgress(progress: number): number {
  // The ground is removed by the blast front, not slowly slumped afterward.
  const blast = Math.max(0, Math.min(1, (progress - 0.035) / 0.3));
  return 1 - Math.pow(1 - blast, 3);
}

const cinematicEase = (value: number) => {
  const clamped = Math.max(0, Math.min(1, value));
  return clamped * clamped * (3 - 2 * clamped);
};

export function artilleryLaunchVisualState(phase: NonNullable<AnimatedShot>['phase'] | null, progress: number) {
  if (phase === 'charge') {
    return {
      visible: true,
      opacity: cinematicEase(progress / 0.34),
      expansion: cinematicEase(progress),
      recoil: cinematicEase((progress - 0.7) / 0.3),
    };
  }
  if (phase === 'flight' && progress <= 0.14) {
    const release = cinematicEase(progress / 0.14);
    return { visible: true, opacity: 1 - release, expansion: 1 + release * 0.72, recoil: 1 - cinematicEase(progress / 0.1) };
  }
  return { visible: false, opacity: 0, expansion: 0, recoil: 0 };
}

export function artilleryImpactVisualState(phase: NonNullable<AnimatedShot>['phase'] | null, progress: number) {
  if (phase !== 'impact' && phase !== 'settle') {
    return { blastOpacity: 0, smokeAge: 0, smokeOpacity: 0, dustOpacity: 0 };
  }
  if (phase === 'impact') {
    return {
      blastOpacity: 1 - cinematicEase((progress - 0.28) / 0.42),
      smokeAge: Math.max(0, Math.min(0.56, (progress - 0.13) / 1.55)),
      smokeOpacity: cinematicEase((progress - 0.13) / 0.3),
      dustOpacity: cinematicEase((progress - 0.08) / 0.26),
    };
  }
  const settleEase = cinematicEase(progress);
  return {
    blastOpacity: 0,
    smokeAge: 0.56 + progress * 0.44,
    smokeOpacity: 1 - settleEase * 0.84,
    dustOpacity: 1 - settleEase * 0.92,
  };
}

function PayloadGlyph({ payload, className = '' }: { payload: ArtilleryPayload; className?: string }) {
  const art = payload === 'shell' ? <>
    <path d="M3 10 L10 7 M2 7 L9 6 M4 13 L10 9" className="fill-none stroke-el" strokeWidth="1.2" strokeLinecap="round" />
    <circle cx="13" cy="7" r="4" className="fill-el stroke-black" strokeWidth="1" />
    <circle cx="14" cy="6" r="1.2" className="fill-ink-2" />
  </> : payload === 'barb' ? <>
    {[3, 8, 13].map((y) => <path key={y} d={`M2 ${y + 2} L16 ${y} l-4 3 1-2 -3-1 3-1 -1-2 Z`} className="fill-el stroke-black" strokeWidth="0.65" />)}
  </> : payload === 'bore' ? <>
    <path d="M2 8 L8 3 L16 8 L8 13 Z" className="fill-el stroke-black" strokeWidth="0.85" />
    <path d="M5 8 L8 5.5 L12 8 L8 10.5 Z M8 3 V13" className="fill-none stroke-ink-2" strokeWidth="0.75" />
  </> : payload === 'cluster' ? <>
    <circle cx="9" cy="8" r="2.7" className="fill-el stroke-black" strokeWidth="0.7" />
    {[0, 72, 144, 216, 288].map((degrees) => { const radians = degrees * Math.PI / 180; return <circle key={degrees} cx={9 + Math.cos(radians) * 6} cy={8 + Math.sin(radians) * 5} r="1.25" className="fill-el stroke-black" strokeWidth="0.55" />; })}
  </> : payload === 'bloom' ? <>
    <path d="M2 13 L5 5 L9 2 L13 5 L16 13 L12 10 L9 13 L6 10 Z" className="fill-el stroke-black" strokeWidth="0.8" />
    <path d="M5 5 L9 8 L13 5 M9 2 V13" className="fill-none stroke-ink-2" strokeWidth="0.7" />
  </> : payload === 'skip' ? <>
    <circle cx="12" cy="5" r="2.4" className="fill-el stroke-black" strokeWidth="0.7" />
    <path d="M2 13 Q5 6 8 12 Q11 16 15 10" className="fill-none stroke-el" strokeWidth="1" />
  </> : payload === 'mole' ? <>
    <path d="M2 9 L9 3 L16 9 L9 13 Z" className="fill-el stroke-black" strokeWidth="0.8" />
    <path d="M3 13 Q8 8 15 13 M9 3 V12" className="fill-none stroke-ink-2" strokeWidth="0.7" />
  </> : payload === 'tractor' ? <>
    <circle cx="9" cy="8" r="5" className="fill-none stroke-el" strokeWidth="1.2" />
    <path d="M2 8 H8 M16 8 H10 M9 2 V7 M9 14 V9" className="stroke-el" strokeWidth="1" />
    <circle cx="9" cy="8" r="1.2" className="fill-el" />
  </> : payload === 'foam' ? <>
    <path d="M1 11 Q4 8 7 11 Q10 14 13 10 Q15 8 17 10" className="fill-none stroke-el" strokeWidth="1.3" />
    <circle cx="6" cy="6" r="2.1" className="fill-el stroke-black" strokeWidth="0.5" />
    <circle cx="12" cy="4" r="1.5" className="fill-el stroke-black" strokeWidth="0.5" />
  </> : <>
    <path d="M1 9 L13 3 L10 7 L17 8 L10 10 L13 14 Z" className="fill-el stroke-black" strokeWidth="0.75" />
    <path d="M2 9 H14" className="stroke-ink-2" strokeWidth="0.75" />
  </>;
  return <svg viewBox="0 0 18 16" className={`${PAYLOAD_META[payload].elementClass} ${className}`} aria-hidden>{art}</svg>;
}

function ProjectileArt({ payload, x, y, rotation }: { payload: ArtilleryPayload; x: number; y: number; rotation: number }) {
  return (
    <g className={PAYLOAD_META[payload].elementClass} transform={`translate(${x} ${y}) rotate(${rotation})`} data-testid={`artillery-projectile-${payload}`}>
      {payload === 'shell' && <>
        <path d="M-4 0 C-2.8 -1.2 -1.6 -1.1 -0.3 0 C-1.6 1.1 -2.8 1.2 -4 0 Z" className="fill-el opacity-35" />
        <circle r="1.35" className="fill-el stroke-black" strokeWidth="0.24" />
        <circle cx="0.35" cy="-0.35" r="0.42" className="fill-ink-2 opacity-80" />
      </>}
      {payload === 'barb' && <path d="M-2.2 0 L1.7 -1.05 L0.8 0 L1.7 1.05 Z M-1.1 0 L-2.2 -1.2 M-1.1 0 L-2.2 1.2" className="fill-el stroke-black" strokeWidth="0.24" />}
      {payload === 'bore' && <>
        <path d="M-1.8 0 L0 -1.25 L2 0 L0 1.25 Z" className="fill-el stroke-black" strokeWidth="0.25" />
        <path d="M-0.8 -1.4 L0.2 1.4 M0.4 -1.35 L1.25 0.85" className="stroke-ink-2" strokeWidth="0.28" />
        <circle r="1.7" className="fill-none stroke-el opacity-30" strokeWidth="0.24" strokeDasharray="0.7 0.45" />
      </>}
      {payload === 'cluster' && <>
        <circle r="1" className="fill-el stroke-black" strokeWidth="0.22" />
        {[0, 120, 240].map((degrees) => { const radians = degrees * Math.PI / 180; return <circle key={degrees} cx={Math.cos(radians) * 1.8} cy={Math.sin(radians) * 1.8} r="0.46" className="fill-el" />; })}
      </>}
      {payload === 'bloom' && <>
        <path d="M-1.5 0 L0 -1.4 L1.5 0 L0 1.4 Z" className="fill-el stroke-black" strokeWidth="0.22" />
        <path d="M0 -2 V2 M-2 0 H2" className="stroke-el opacity-55" strokeWidth="0.25" />
      </>}
      {payload === 'lance' && <>
        <path d="M-3.2 0 L1.3 -0.72 L2.5 0 L1.3 0.72 Z" className="fill-el stroke-black" strokeWidth="0.2" />
        <path d="M-4.2 0 H1.4" className="stroke-el opacity-55" strokeWidth="0.4" />
      </>}
      {payload === 'skip' && <><circle r="1.25" className="fill-el stroke-black" strokeWidth="0.25" /><path d="M-2.4 0 H-1.2" className="stroke-el" strokeWidth="0.5" /></>}
      {payload === 'mole' && <path d="M-1.8 0 L0 -1.4 L1.8 0 L0 1.4 Z M-1.1 0 H1.2" className="fill-el stroke-black" strokeWidth="0.25" />}
      {payload === 'tractor' && <><circle r="1.4" className="fill-none stroke-el" strokeWidth="0.45" /><circle r="0.55" className="fill-el" /></>}
      {payload === 'foam' && <><circle r="1.3" className="fill-el stroke-black" strokeWidth="0.24" /><circle cx="-1.5" cy="-1.3" r="0.55" className="fill-el opacity-65" /></>}
    </g>
  );
}

function PersistentPayloadAftermath({ mark, y, slope, terrain, age, visibility = 1 }: { mark: AftermathMark; y: number; slope: number; terrain: readonly number[]; age: number; visibility?: number }) {
  const fade = Math.max(0.2, 0.78 - age * 0.14);
  const common = `${PAYLOAD_META[mark.payload].elementClass} artillery-aftermath`;
  const opacity = fade * Math.max(0, Math.min(1, visibility));
  const surfaceTransform = `rotate(${slope} ${mark.x} ${y})`;
  if (mark.payload === 'bloom') return <g className={common} opacity={opacity} aria-hidden>
    <g transform={surfaceTransform}>
      <path d={`M ${mark.x - 5.5} ${y} L ${mark.x - 4.2} ${y - 8} L ${mark.x} ${y - 12} L ${mark.x + 4.2} ${y - 8} L ${mark.x + 5.5} ${y}`} className="fill-el opacity-15 stroke-el" strokeWidth="0.55" />
      <path d={`M ${mark.x - 4.2} ${y - 8} L ${mark.x} ${y - 4.5} L ${mark.x + 4.2} ${y - 8} M ${mark.x} ${y - 12} V ${y - 4.5}`} className="fill-none stroke-el opacity-65" strokeWidth="0.45" />
    </g>
  </g>;
  if (mark.payload === 'lance') return <g className={common} opacity={opacity} aria-hidden>
    <g transform={surfaceTransform}>
      <path d={`M ${mark.x - 3.4} ${y + 0.4} l 2 -0.7 1.4 0.4 2 -0.8 1.4 0.6 -1.7 0.9 -2.2 -0.1 -1.2 0.5 Z`} className="fill-black opacity-55" />
      <path d={`M ${mark.x} ${y + 0.2} V ${y - 9}`} className="fill-none stroke-el" strokeWidth="0.7" strokeLinecap="round" />
    </g>
    <path d={`M ${mark.x - 1.2} ${y - 1} Q ${mark.x - 2.2} ${y - 5} ${mark.x - 0.4} ${y - 9} M ${mark.x + 1} ${y - 0.5} Q ${mark.x + 2.2} ${y - 4} ${mark.x + 0.7} ${y - 7}`} className="fill-none stroke-el opacity-25" strokeWidth="0.55" strokeLinecap="round" />
  </g>;
  if (mark.payload === 'barb') return <g className={common} opacity={opacity} aria-hidden>
    <g transform={surfaceTransform}>
      <path d={`M ${mark.x - 4.6} ${y + 0.4} l 2.1 -0.9 1.7 0.5 2 -0.8 2.6 0.8 -1.9 0.7 -3 0.1 -1.8 0.5 Z`} className="fill-black opacity-45" />
      <path d={`M ${mark.x - 2.5} ${y} l -1.1 -5 l 2.3 3 M ${mark.x} ${y} l 0.4 -6 l 1.1 3.3 M ${mark.x + 2.4} ${y} l 1.8 -4.5`} className="fill-none stroke-el opacity-60" strokeWidth="0.55" />
    </g>
  </g>;
  if (mark.payload === 'bore') return <g className={common} opacity={opacity} aria-hidden>
    <path transform={surfaceTransform} d={`M ${mark.x - 6} ${y + 0.4} l 2.5 -1 1.4 0.5 2.1 -1.3 1.9 1.2 2.2 -0.5 2.1 1.2 -2.7 0.8 -2 0.1 -1.7 0.8 -2.2 -0.7 -2.4 0.5 Z`} className="fill-black opacity-65 stroke-el" strokeWidth="0.25" />
    <g filter="url(#artillery-smoke-soft)">
      <circle cx={mark.x - 0.8} cy={y - 3.5} r="2.2" className="fill-ink-3 opacity-30" />
      <circle cx={mark.x + 0.9} cy={y - 7} r="2.9" className="fill-el opacity-22" />
      <circle cx={mark.x - 0.5} cy={y - 11} r="3.3" className="fill-ink-3 opacity-20" />
    </g>
  </g>;
  if (mark.payload === 'foam') {
    const surfaceY = (x: number) => ARTILLERY_HEIGHT - terrainHeight(terrain, x);
    const line = Array.from({ length: 21 }, (_, index) => {
      const x = mark.x - 20 + index * 2;
      return `${index === 0 ? 'M' : 'L'} ${x} ${surfaceY(x) - 0.65}`;
    }).join(' ');
    return <g className={common} opacity={opacity} aria-hidden>
      <path d={line} className="fill-none stroke-el" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" opacity="0.22" />
      <path d={line} className="fill-none stroke-el" strokeWidth="0.75" strokeLinecap="round" strokeLinejoin="round" opacity="0.9" />
      {[-13, -7, 1, 8, 15].map((offset, index) => {
        const x = mark.x + offset;
        return <circle key={offset} cx={x} cy={surfaceY(x) - 1.1 - (index % 2) * 0.55} r={index % 2 ? 0.75 : 0.5} className="fill-el" />;
      })}
    </g>;
  }
  if (mark.payload === 'tractor') return <g className={common} opacity={opacity} aria-hidden>
    <circle cx={mark.x} cy={y - 0.6} r="2.5" className="fill-none stroke-el" strokeWidth="0.45" />
    <circle cx={mark.x} cy={y - 0.6} r="0.55" className="fill-el" />
  </g>;
  if (mark.payload === 'mole') return <g className={common} opacity={opacity} aria-hidden>
    <path d={`M ${mark.x - 6} ${y + 0.2} q 3 -2 6 -0.7 q 3 -1.3 6 0.7`} className="fill-none stroke-el" strokeWidth="0.5" />
    <path d={`M ${mark.x - 1} ${y - 1} l -0.8 -3 M ${mark.x + 1.5} ${y - 0.5} l 1 -3`} className="stroke-el" strokeWidth="0.4" />
  </g>;
  return <g className={common} opacity={opacity} aria-hidden>
    <g transform={surfaceTransform}>
      <path d={`M ${mark.x - 6.2} ${y + 0.3} l 2.3 -1 2.2 0.6 1.6 -1.1 1.8 0.9 2.1 -0.5 2.2 1 -2.4 1 -2.3 -0.1 -2.1 0.8 -2.4 -0.6 -2 0.6 Z`} className="fill-black opacity-55" />
    </g>
    <g filter="url(#artillery-smoke-soft)">
      <circle cx={mark.x - 1.2} cy={y - 3.4} r={mark.payload === 'cluster' ? 2.8 : 2.4} className="fill-ink-3 opacity-32" />
      <circle cx={mark.x + 1.2} cy={y - 6.8} r={mark.payload === 'cluster' ? 3.4 : 3} className="fill-el opacity-22" />
      <circle cx={mark.x - 0.4} cy={y - 10.6} r={mark.payload === 'cluster' ? 3.8 : 3.4} className="fill-ink-3 opacity-22" />
      <circle cx={mark.x + 1.8} cy={y - 13.2} r="2.5" className="fill-el opacity-15" />
    </g>
  </g>;
}

function ExcavationBurst({ payload, x, y, progress, visual }: {
  payload: ArtilleryPayload;
  x: number;
  y: number;
  progress: number;
  visual: ReturnType<typeof artilleryImpactVisualState>;
}) {
  if (payload === 'bloom' || payload === 'foam' || payload === 'tractor') return null;
  const size = ARTILLERY_PAYLOAD_RULES[payload].craterRadius * (payload === 'lance' ? 0.72 : payload === 'bore' ? 0.84 : 1);
  const expansion = cinematicEase(progress / 0.22);
  const radius = size * (0.13 + expansion * 0.85);
  const flash = 1 - cinematicEase(progress / 0.15);
  const fire = 1 - cinematicEase((progress - 0.18) / 0.28);
  const smoke = cinematicEase((progress - 0.13) / 0.22) * (1 - cinematicEase((progress - 0.54) / 0.36));
  const fragments = Math.min(1, progress / 0.74);
  const fragmentOpacity = 1 - cinematicEase((progress - 0.48) / 0.25);
  const blast = visual.blastOpacity;
  const firePockets = [
    { dx: -0.47, dy: -0.08, size: 0.47 },
    { dx: -0.22, dy: -0.48, size: 0.48 },
    { dx: 0.24, dy: -0.57, size: 0.43 },
    { dx: 0.53, dy: -0.16, size: 0.43 },
    { dx: 0.18, dy: 0.16, size: 0.55 },
    { dx: -0.34, dy: 0.25, size: 0.46 },
  ];
  return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-excavation-burst" data-origin-y={y}>
    <g opacity={fire * 0.49} filter="url(#artillery-smoke-soft)">
      {firePockets.map((pocket, index) => <circle key={index} cx={x + pocket.dx * radius} cy={y + pocket.dy * radius} r={pocket.size * radius * 1.12} className="fill-el" />)}
    </g>
    <g opacity={fire * 0.34}>
      {firePockets.map((pocket, index) => <circle key={index} cx={x + pocket.dx * radius} cy={y + pocket.dy * radius} r={pocket.size * radius * 0.82} className="fill-el" />)}
    </g>
    <circle cx={x} cy={y - radius * 0.18} r={radius * 0.41} className="fill-ink" opacity={flash * 0.94} filter="url(#artillery-smoke-soft)" />
    <g opacity={smoke * 0.62} filter="url(#artillery-smoke-soft)">
      {[-1, 0, 1].map((side) => <circle key={side} cx={x + side * radius * (0.46 + progress * 0.42)} cy={y - radius * (0.12 + progress * (side === 0 ? 0.7 : 0.38))} r={radius * (side === 0 ? 0.6 : 0.48)} className="fill-black" />)}
    </g>
    <g>
      <circle cx={x} cy={y} r={radius * (0.5 + cinematicEase(progress / 0.2) * 0.68)} className="fill-none stroke-ink" strokeWidth="0.5" opacity={blast * (1 - cinematicEase(progress / 0.22)) * 0.64} />
      {[-1, -0.78, -0.56, -0.33, -0.1, 0.16, 0.4, 0.63, 0.84, 1].map((spread, piece) => {
        const shardX = x + spread * size * (0.13 + fragments * 1.42);
        const shardY = y - size * (1.22 + (piece % 3) * 0.2) * 4 * fragments * (1 - fragments);
        const shard = 0.55 + (piece % 3) * 0.24;
        return <path
          key={piece}
          d={`M ${shardX - shard} ${shardY + shard * 0.45} L ${shardX + shard * 0.18} ${shardY - shard} L ${shardX + shard} ${shardY + shard * 0.6} Z`}
          className={piece % 3 === 0 ? 'fill-el' : 'fill-ink-2'}
          opacity={fragmentOpacity * (piece % 3 === 0 ? 0.86 : 0.72)}
        />;
      })}
    </g>
  </g>;
}

function PayloadImpactArt({ payload, x, y, groundY, slope, progress, reveal, visual, index }: {
  payload: ArtilleryPayload;
  x: number;
  y: number;
  groundY: number;
  slope: number;
  progress: number;
  reveal: number;
  visual: ReturnType<typeof artilleryImpactVisualState>;
  index: number;
}) {
  const rules = ARTILLERY_PAYLOAD_RULES[payload];
  const radius = Math.max(rules.craterRadius * 0.18, rules.craterRadius * reveal);
  const grow = cinematicEase(Math.min(1, progress / 0.48));
  const blast = visual.blastOpacity;
  const smoke = visual.smokeAge;
  const surfaceTransform = `rotate(${slope} ${x} ${y})`;
  if (payload === 'bloom') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-bloom">
    <g transform={surfaceTransform}>
      <path d={`M ${x - radius * 1.1} ${y + 0.6} l ${radius * 0.34} ${-1.1 * grow} ${radius * 0.28} ${0.5 * grow} ${radius * 0.37} ${-1.5 * grow} ${radius * 0.31} ${1.2 * grow} ${radius * 0.3} ${0.4 * grow} -${radius * 0.5} ${1 + grow} -${radius * 0.9} 0 Z`} className="fill-el" opacity={visual.dustOpacity * 0.22} />
      {[[-1, -7], [0, -11], [1, -7]].map(([offset, height], plate) => {
        const center = x + offset * radius * 0.25;
        const raised = grow * Math.abs(height);
        return <path key={plate} d={`M ${center - radius * 0.2} ${y} L ${center - radius * 0.16} ${y - raised} L ${center} ${y - raised - 1.5 * grow} L ${center + radius * 0.16} ${y - raised} L ${center + radius * 0.2} ${y} Z`} className="fill-el stroke-el" opacity={0.12 + grow * 0.42} strokeWidth="0.38" />;
      })}
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * radius * 0.42} ${y - grow * 1.5} Q ${x + direction * radius * 0.72} ${y - grow * 2.6} ${x + direction * radius * 0.9} ${y + 0.4}`} className="fill-none stroke-el" strokeWidth="0.42" opacity={visual.dustOpacity * 0.58} />)}
    </g>
  </g>;
  if (payload === 'foam') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-foam">
    {[0, -1, 1, -2, 2].map((offset) => <g key={offset} opacity={blast * (1 - Math.abs(offset) * 0.12)}>
      <circle cx={x + offset * radius * 0.39} cy={groundY - grow * (2.4 + (2 - Math.abs(offset)) * 1.1)} r={grow * (2.1 + (2 - Math.abs(offset)) * 0.8)} className="fill-el opacity-35" />
      <circle cx={x + offset * radius * 0.39} cy={groundY - grow * (3 + (2 - Math.abs(offset)) * 1.1)} r={grow * 0.65} className="fill-ink opacity-65" />
    </g>)}
    <path d={`M ${x - radius} ${groundY} Q ${x} ${groundY - grow * 4} ${x + radius} ${groundY}`} className="fill-none stroke-el" strokeWidth="0.8" opacity={blast * 0.85} />
  </g>;
  if (payload === 'tractor') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-tractor">
    {[0.3, 0.65, 1].map((scale) => <circle key={scale} cx={x} cy={y} r={radius * scale * (1.18 - grow * 0.68)} className="fill-none stroke-el" strokeWidth="0.5" opacity={blast * (0.8 - scale * 0.2)} />)}
    {Array.from({ length: 8 }, (_, piece) => { const theta = piece * Math.PI / 4; return <path key={piece} d={`M ${x + Math.cos(theta) * radius * 1.1} ${y + Math.sin(theta) * radius * 1.1} L ${x + Math.cos(theta) * radius * (0.6 - grow * 0.3)} ${y + Math.sin(theta) * radius * (0.6 - grow * 0.3)}`} className="stroke-el" strokeWidth="0.45" opacity={blast * 0.76} />; })}
    <circle cx={x} cy={y} r={1 + grow * 1.3} className="fill-el" opacity={blast * 0.7} />
  </g>;
  if (payload === 'mole') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-mole">
    <path d={`M ${x - radius * 0.8} ${groundY} Q ${x - radius * 0.3} ${groundY - grow * 5} ${x} ${groundY - grow * 14} Q ${x + radius * 0.3} ${groundY - grow * 5} ${x + radius * 0.8} ${groundY}`} className="fill-el opacity-35 stroke-el" strokeWidth="0.45" opacity={blast} />
    {[-2, -1, 0, 1, 2].map((piece) => <path key={piece} d={`M ${x + piece * 1.8} ${y - grow * 2} l ${piece * grow * 2.2} ${-grow * (7 - Math.abs(piece))}`} className="stroke-el" strokeWidth="0.5" opacity={blast * 0.75} />)}
  </g>;
  if (payload === 'skip') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-skip">
    <ellipse cx={x} cy={y} rx={radius * grow} ry={radius * grow * 0.48} className="fill-none stroke-el" strokeWidth="0.8" opacity={blast * 0.7} />
    {[-1, 1].map((side) => <path key={side} d={`M ${x + side * radius * 0.3} ${y - grow * 2} q ${side * radius * 0.4} ${-grow * 5} ${side * radius * 0.7} ${-grow * 9}`} className="fill-none stroke-el" strokeWidth="0.7" opacity={blast * 0.7} />)}
  </g>;

  if (payload === 'lance') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-lance">
    <g transform={surfaceTransform}>
      <path d={`M ${x} ${y + 3} L ${x - 0.7 * blast} ${y - 26 * grow} L ${x + 0.7 * blast} ${y - 26 * grow} Z`} className="fill-el" opacity={blast * 0.68} />
      <path d={`M ${x} ${y + 2} V ${y - 31 * grow}`} className="stroke-el" strokeWidth="0.5" opacity={blast} />
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * 0.8} ${y - 5 * grow} l ${direction * (2 + 2 * grow)} ${-4 * grow} M ${x + direction * 0.5} ${y - 14 * grow} l ${direction * (1.3 + grow)} ${-5 * grow}`} className="fill-none stroke-el" strokeWidth="0.38" opacity={blast * 0.65} />)}
    </g>
    <path d={`M ${x - 1.2} ${groundY} Q ${x - 2.6} ${groundY - 5 - smoke * 8} ${x - 0.5} ${groundY - 10 - smoke * 9} M ${x + 1} ${groundY} Q ${x + 2.5} ${groundY - 4 - smoke * 7} ${x + 0.8} ${groundY - 8 - smoke * 8}`} className="fill-none stroke-el" strokeWidth="0.48" opacity={visual.smokeOpacity * 0.35} />
  </g>;

  if (payload === 'bore') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-bore">
    <g transform={surfaceTransform}>
      <path d={`M ${x} ${y + 4} V ${y - ARTILLERY_PAYLOAD_RULES.bore.penetration - 8 * grow}`} className="stroke-el" strokeWidth="0.8" strokeDasharray="0.8 0.45" opacity={blast * 0.85} />
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * radius * 0.15} ${y + 0.4} l ${direction * radius * 0.38 * grow} ${-1.1 * grow} ${direction * radius * 0.25 * grow} ${1.8 * grow} M ${x + direction * radius * 0.25} ${y + 1} l ${direction * radius * 0.48 * grow} ${2.4 * grow}`} className="fill-none stroke-el" strokeWidth="0.32" opacity={blast * 0.68} />)}
      {[0, 1, 2, 3, 4, 5].map((piece) => { const direction = piece % 2 ? 1 : -1; return <path key={piece} d={`M ${x} ${y - 2} l ${direction * (2 + piece * 0.7) * grow} ${-5 - (piece % 3) * 3 * grow} l ${direction * 1.1} 1.5`} className="fill-none stroke-el" strokeWidth="0.55" opacity={blast * 0.75} />; })}
    </g>
    <ellipse cx={x} cy={groundY - smoke * 8} rx={2 + smoke * 4.5} ry={2 + smoke * 5.5} className="fill-ink-3" opacity={visual.smokeOpacity * 0.28} filter="url(#artillery-smoke-soft)" />
  </g>;

  if (payload === 'barb') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-barb">
    <g transform={surfaceTransform}>
      {[-1, 0, 1].map((direction) => <path key={direction} d={`M ${x} ${y + 1} Q ${x + direction * radius * 0.55} ${y - radius * 0.4} ${x + direction * radius * (0.85 + grow * 0.4)} ${y - radius * (0.65 + grow * 0.55)} l ${-direction * 1.6} 0.4`} className="fill-none stroke-el" strokeWidth="0.68" opacity={blast * 0.88} />)}
      {[0, 1, 2, 3, 4, 5].map((piece) => { const radians = (-150 + piece * 60) * Math.PI / 180; return <path key={piece} d={`M ${x + Math.cos(radians) * radius * grow} ${y + Math.sin(radians) * radius * grow} l ${Math.cos(radians) * 2} ${Math.sin(radians) * 2} l ${-Math.sin(radians)} ${Math.cos(radians)}`} className="fill-el stroke-el" strokeWidth="0.22" opacity={blast * 0.72} />; })}
      <path d={`M ${x - radius * 0.85} ${y + 0.4} l ${radius * 0.4} ${-1.3 * grow} ${radius * 0.43} ${0.6 * grow} ${radius * 0.52} ${-1.2 * grow} ${radius * 0.34} ${1.6 * grow} -${radius * 0.8} ${1 + smoke} Z`} className="fill-ink-3" opacity={visual.dustOpacity * 0.2} />
    </g>
  </g>;

  if (payload === 'cluster') return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-cluster">
    <g transform={surfaceTransform}>
      <path d={`M ${x - radius * 0.64} ${y + 0.3} Q ${x - radius * 0.44} ${y - radius * 0.66 * grow} ${x} ${y - radius * 0.75 * grow} Q ${x + radius * 0.44} ${y - radius * 0.66 * grow} ${x + radius * 0.64} ${y + 0.3} Z`} className="fill-el" opacity={blast * 0.48} />
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * radius * 0.28} ${y + 0.25} Q ${x + direction * radius * 0.72} ${y - 2 * grow} ${x + direction * radius * (0.9 + grow * 0.2)} ${y + 0.5}`} className="fill-none stroke-el" strokeWidth="0.44" opacity={blast * 0.72} />)}
      {[-148, -118, -90, -62, -32].map((degrees, piece) => { const radians = (degrees + (index % 3 - 1) * 5) * Math.PI / 180; const distance = radius * (0.36 + grow * (0.4 + (piece % 2) * 0.16)); const dx = Math.cos(radians); const dy = Math.sin(radians); return <path key={degrees} d={`M ${x + dx * distance} ${y + dy * distance} l ${dx * (1.2 + grow)} ${dy * (1.2 + grow)}`} className="fill-none stroke-el" strokeWidth="0.45" strokeLinecap="round" opacity={blast * 0.74} />; })}
    </g>
    <circle cx={x - smoke * 2} cy={groundY - 2 - smoke * 9} r={1.2 + smoke * 3.4} className="fill-el" opacity={visual.smokeOpacity * 0.18} filter="url(#artillery-smoke-soft)" />
  </g>;

  return <g className={PAYLOAD_META[payload].elementClass} aria-hidden data-testid="artillery-impact-shell">
    <g data-testid="artillery-impact-ground-shock">
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * radius * 0.55} ${y - 0.7 * grow} l ${direction * radius * 0.28 * grow} ${-1.7 * grow} M ${x + direction * radius * 0.82} ${y + 0.3} l ${direction * radius * 0.23 * grow} ${0.9 * grow}`} className="fill-none stroke-el" strokeWidth="0.34" opacity={blast * 0.62} />)}
    </g>
    {[-2, -1, 0, 1, 2].map((piece) => <path key={piece} d={`M ${x + piece * radius * 0.17} ${y - radius * 0.28} l ${piece * radius * 0.1 * grow} ${-radius * (0.25 + (2 - Math.abs(piece)) * 0.07) * grow}`} className="stroke-el" strokeWidth={piece === 0 ? 0.52 : 0.32} strokeLinecap="round" opacity={blast * (0.65 - Math.abs(piece) * 0.1)} />)}
    <g opacity={visual.smokeOpacity} filter="url(#artillery-smoke-soft)">
      <circle cx={x - 1.4 - smoke * 2.8} cy={groundY - 1.4 - smoke * 10.5} r={1.3 + smoke * 4.8} className="fill-ink-3 opacity-30" />
      <circle cx={x + 1.7 + smoke * 1.9} cy={groundY - 2.6 - smoke * 12.5} r={1.1 + smoke * 5.2} className="fill-el opacity-20" />
      <circle cx={x + smoke * 2.2} cy={groundY - 4.2 - smoke * 13.5} r={0.9 + smoke * 4.1} className="fill-ink-2 opacity-25" />
    </g>
    <g transform={surfaceTransform}>
      {[-1, 1].map((direction) => <path key={direction} d={`M ${x + direction * radius * 0.3} ${y + 0.3} q ${direction * radius * (0.45 + smoke * 0.32)} ${-1.2 - smoke * 1.8} ${direction * radius * (0.8 + smoke * 0.42)} ${0.2 + smoke} l ${-direction * radius * 0.37} ${1.1 + smoke} Z`} className="fill-el" opacity={visual.dustOpacity * 0.2} />)}
    </g>
  </g>;
}

export function artilleryCinematicCamera(
  fieldWidth: number,
  narrow: boolean,
  phase: NonNullable<AnimatedShot>['phase'] | null,
  focusX: number,
  focusY: number,
  progress = 1,
  launchX = focusX,
  launchY = focusY,
  viewportAspect = fieldWidth / ARTILLERY_VIEW_HEIGHT,
): string {
  const clamp = (value: number) => Math.max(0, Math.min(1, value));
  const ease = (value: number) => {
    const clamped = clamp(value);
    return clamped * clamped * (3 - 2 * clamped);
  };
  const frame = (width: number, height: number, xFocus: number, yFocus: number) => {
    // Every frame uses the actual viewport ratio. Mixing unlike ratios lets
    // SVG's default meet behavior expose blank bands during camera travel.
    const fittedHeight = viewportAspect > 0 ? width / viewportAspect : height;
    return {
      x: Math.max(0, Math.min(fieldWidth - width, xFocus - width / 2)),
      y: Math.max(ARTILLERY_SCENE_TOP, Math.min(ARTILLERY_HEIGHT - fittedHeight, yFocus - fittedHeight * 0.58)),
      width,
      height: fittedHeight,
    };
  };
  const mobileWidth = (height: number) => Math.min(fieldWidth, Math.max(72, height * viewportAspect));
  const homeHeight = narrow ? 136 : Math.min(ARTILLERY_VIEW_HEIGHT, Math.max(120, fieldWidth / viewportAspect));
  const homeWidth = narrow ? mobileWidth(homeHeight) : fieldWidth;
  const home = frame(homeWidth, homeHeight, narrow ? focusX : fieldWidth / 2, narrow ? focusY : ARTILLERY_SKY_TOP + ARTILLERY_VIEW_HEIGHT * 0.58);
  if (!narrow) home.y = ARTILLERY_HEIGHT - home.height;
  if (!phase || phase === 'move') {
    return `${Math.round(home.x * 100) / 100} ${home.y} ${Math.round(home.width * 100) / 100} ${home.height}`;
  }

  const targetWidth = phase === 'charge'
    ? narrow ? mobileWidth(122) : Math.min(fieldWidth, Math.max(220, fieldWidth * 0.7))
    : phase === 'impact' || phase === 'settle'
      ? narrow ? mobileWidth(112) : Math.min(fieldWidth, 230)
      : narrow ? mobileWidth(118) : Math.min(fieldWidth, 260);
  const targetHeight = phase === 'impact' || phase === 'settle' ? 112 : phase === 'charge' ? 122 : 118;
  const target = frame(targetWidth, targetHeight, focusX, focusY + (phase === 'flight' ? targetHeight * 0.1 : 0));
  const launchFrame = frame(
    narrow ? mobileWidth(122) : Math.min(fieldWidth, Math.max(220, fieldWidth * 0.7)),
    122,
    launchX,
    launchY,
  );
  const from = phase === 'impact' ? frame(narrow ? mobileWidth(118) : Math.min(fieldWidth, 260), 118, focusX, focusY + 11.8) : home;
  const amount = phase === 'charge'
    ? ease(progress / 0.82)
    : phase === 'impact'
      ? ease(progress / 0.2)
      : phase === 'settle'
        ? 1 - ease((progress - 0.3) / 0.7)
        : phase === 'flight'
          ? ease(progress / 0.12)
          : 1;
  const origin = phase === 'settle' ? home : phase === 'flight' ? launchFrame : from;
  const destination = target;
  const mixed = {
    x: origin.x + (destination.x - origin.x) * amount,
    y: origin.y + (destination.y - origin.y) * amount,
    width: origin.width + (destination.width - origin.width) * amount,
    height: origin.height + (destination.height - origin.height) * amount,
  };
  return `${Math.round(mixed.x * 100) / 100} ${Math.round(mixed.y * 100) / 100} ${Math.round(mixed.width * 100) / 100} ${Math.round(mixed.height * 100) / 100}`;
}

export function CommandMeter({ label, value, suffix = '', min, max, disabled, guidance, decreaseKey, increaseKey, compact = false, kind = 'power', side = 'left', onChange }: {
  label: string;
  value: number;
  suffix?: string;
  min: number;
  max: number;
  disabled: boolean;
  guidance: string;
  decreaseKey: string;
  increaseKey: string;
  compact?: boolean;
  kind?: 'angle' | 'power';
  side?: ArtillerySide;
  onChange: (value: number) => void;
}) {
  const adjust = (amount: number) => onChange(Math.max(min, Math.min(max, value + amount)));
  const leftDelta = kind === 'angle' ? (side === 'left' ? 1 : -1) : -1;
  const rightDelta = kind === 'angle' ? -leftDelta : 1;
  const leftLabel = kind === 'angle' ? 'Aim barrel left' : `Decrease ${label.toLowerCase()} by 1`;
  const rightLabel = kind === 'angle' ? 'Aim barrel right' : `Increase ${label.toLowerCase()} by 1`;
  return (
    <div className="grid min-w-0 grid-cols-[2.75rem_minmax(0,1fr)_2.75rem] items-center gap-1.5 bg-s0 p-1.5 sm:border sm:border-edge sm:p-2">
      <Button
        type="button"
        variant="secondary"
        className={`${compact ? 'h-11' : 'h-12'} w-11 shrink-0 border border-edge-strong p-0 text-heading`}
        disabled={disabled || value + leftDelta < min || value + leftDelta > max}
        aria-label={leftLabel}
        onClick={() => adjust(leftDelta)}
      >
        <span aria-hidden>{kind === 'angle' ? '←' : '−'}</span><kbd className="sr-only">{decreaseKey}</kbd>
      </Button>
      <label className="grid min-w-0 grid-cols-[1fr_auto] items-center gap-x-2 leading-none">
        <span className="type-micro text-ink-3">{label}</span>
        <output className="font-mono text-body text-ink sm:text-heading" aria-live="polite">{value}{suffix}</output>
        <input
          type="range"
          min={min}
          max={max}
          value={value}
          disabled={disabled}
          aria-label={`${label} ${value}${suffix}`}
          onChange={(event) => onChange(Number(event.currentTarget.value))}
          className="col-span-2 mt-1 h-5 w-full cursor-pointer accent-[var(--color-viable-hi)] disabled:cursor-not-allowed disabled:opacity-40"
          style={kind === 'angle' && side === 'left' ? { direction: 'rtl' } : undefined}
        />
        <span className="col-span-2 hidden max-w-full truncate font-body text-small text-ink-3 min-[380px]:block">{guidance}</span>
      </label>
      <Button
        type="button"
        variant="secondary"
        className={`${compact ? 'h-11' : 'h-12'} w-11 shrink-0 border border-edge-strong p-0 text-heading`}
        disabled={disabled || value + rightDelta < min || value + rightDelta > max}
        aria-label={rightLabel}
        onClick={() => adjust(rightDelta)}
      >
        <span aria-hidden>{kind === 'angle' ? '→' : '+'}</span><kbd className="sr-only">{increaseKey}</kbd>
      </Button>
    </div>
  );
}

export function ArtilleryBoard({ seed, mode, difficulty, mapSize, world, onStatus, onComplete, onRematch, onQuickRematch }: {
  seed: string;
  mode: ArtilleryMode;
  difficulty: ArtilleryDifficulty;
  mapSize: ArtilleryMapSize;
  world: ArtilleryWorld;
  onStatus: (status: string) => void;
  onComplete: (result: { score: number; actions: ArtilleryAction[] }) => void;
  onRematch: () => void;
  onQuickRematch?: () => void;
}) {
  const [state, setState] = React.useState<ArtilleryState>(() => createArtilleryState(seed, mode, difficulty, { mapSize, world }));
  const initialPayloadStock = React.useRef(state.payloads);
  const [angle, setAngle] = React.useState(45);
  const [power, setPower] = React.useState(70);
  const [payload, setPayload] = React.useState<ArtilleryPayload>('shell');
  const [settledAim, setSettledAim] = React.useState<Record<'left' | 'right', number>>({ left: 45, right: 45 });
  const [animated, setAnimated] = React.useState<AnimatedShot>(null);
  const [movement, setMovement] = React.useState<ActiveThrust>(null);
  const [aftermath, setAftermath] = React.useState<AftermathMark[]>([]);
  const [shotCallout, setShotCallout] = React.useState<ShotVerdict | null>(null);
  const [handoffPending, setHandoffPending] = React.useState(false);
  const [coachVisible, setCoachVisible] = React.useState(true);
  const [narrowScreen, setNarrowScreen] = React.useState(false);
  const [fieldAspect, setFieldAspect] = React.useState(ARTILLERY_MAP_WIDTHS[mapSize] / ARTILLERY_VIEW_HEIGHT);
  const [mobileFocus, setMobileFocus] = React.useState<ArtillerySide>('left');
  const [mobilePanel, setMobilePanel] = React.useState<'none' | 'mobility'>('none');
  const [stats, setStats] = React.useState<Record<ArtillerySide, CombatStats>>({
    left: { shots: 0, hits: 0, damage: 0, directHits: 0, closeBlocks: 0, shelfBlocks: 0, terrainShift: 0, payloads: [] },
    right: { shots: 0, hits: 0, damage: 0, directHits: 0, closeBlocks: 0, shelfBlocks: 0, terrainShift: 0, payloads: [] },
  });
  const [rangeBest, setRangeBest] = React.useState(() => {
    try { return Number(globalThis.localStorage?.getItem('xalians.arcade.artillery.rangeBest')) || 0; } catch { return 0; }
  });
  const sound = React.useMemo(() => createArtillerySound(), []);
  const [soundOn, setSoundOn] = React.useState(() => sound.enabled());
  const pendingTimers = React.useRef<number[]>([]);
  const completed = React.useRef(false);
  const actions = React.useRef<ArtilleryAction[]>([]);
  const botScheduled = React.useRef(false);
  const stateRef = React.useRef(state);
  const thrustTimer = React.useRef<number | null>(null);
  const movementRef = React.useRef<ActiveThrust>(null);
  const fieldRef = React.useRef<SVGSVGElement>(null);
  const weaponRailRef = React.useRef<HTMLDivElement>(null);
  const attackAim = React.useRef({ angle: 45, power: 70 });
  const selectWeapon = (choice: ArtilleryPayload) => {
    const building = choice === 'bloom' || choice === 'foam';
    const wasBuilding = payload === 'bloom' || payload === 'foam';
    if (building && !wasBuilding) {
      attackAim.current = { angle, power };
      setAngle(74);
      setPower(22);
    } else if (!building && wasBuilding) {
      setAngle(attackAim.current.angle);
      setPower(attackAim.current.power);
    }
    sound.play('select');
    setPayload(choice);
    onStatus(`${PAYLOAD_META[choice].label} selected. ${building ? 'Close lob loaded. Adjust aim to place farther. ' : ''}${PAYLOAD_META[choice].detail}.`);
  };
  const activePointer = React.useRef<number | null>(null);
  const dragOrigin = React.useRef<{ x: number; y: number } | null>(null);
  const [dragGuide, setDragGuide] = React.useState<{ start: { x: number; y: number }; end: { x: number; y: number } } | null>(null);
  const [shortLandscape, setShortLandscape] = React.useState(false);
  const fieldWidth = state.terrain.length - 1;
  const worldMeta = WORLD_META[state.world];
  const environment = ARTILLERY_CONDITIONS[state.condition];

  React.useEffect(() => { stateRef.current = state; }, [state]);
  React.useEffect(() => { movementRef.current = movement; }, [movement]);
  React.useEffect(() => { setMobileFocus(state.current); }, [state.current]);
  React.useEffect(() => {
    if (state.turn > 0 || angle !== 45 || power !== 70) setCoachVisible(false);
  }, [angle, power, state.turn]);

  React.useEffect(() => () => {
    pendingTimers.current.forEach(window.clearTimeout);
    if (thrustTimer.current !== null) window.clearInterval(thrustTimer.current);
    sound.dispose();
  }, [sound]);

  React.useEffect(() => {
    const query = window.matchMedia('(min-width: 700px) and (max-height: 500px)');
    const narrow = window.matchMedia('(max-width: 600px)');
    const update = () => setShortLandscape(query.matches);
    const updateNarrow = () => setNarrowScreen(narrow.matches);
    update();
    updateNarrow();
    query.addEventListener?.('change', update);
    narrow.addEventListener?.('change', updateNarrow);
    return () => {
      query.removeEventListener?.('change', update);
      narrow.removeEventListener?.('change', updateNarrow);
    };
  }, []);

  React.useEffect(() => {
    const field = fieldRef.current;
    if (!field || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => {
      const rect = entry.contentRect;
      if (rect.width > 0 && rect.height > 0) {
        const aspect = rect.width / rect.height;
        setFieldAspect((previous) => Math.abs(previous - aspect) > 0.015 ? aspect : previous);
      }
    });
    observer.observe(field);
    return () => observer.disconnect();
  }, []);

  const animateShot = React.useCallback((shot: ArtilleryShot) => {
    if (animated || movement || state.phase !== 'aiming') return;
    fieldRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
    const resolvedShot: Required<ArtilleryShot> = {
      angle: Math.round(shot.angle),
      power: Math.round(shot.power),
      payload: shot.payload ?? 'shell',
      move: shot.move ?? 0,
      system: shot.system ?? 'none',
    };
    setSettledAim((current) => ({ ...current, [state.current]: shot.angle }));
    if (mode === 'bot' && state.current === 'left') actions.current.push(resolvedShot);
    const applied = applyArtilleryShot(state, resolvedShot);
    const longestPath = Math.max(...applied.outcome.projectiles.map((projectile) => projectile.path.length));
    const flightDuration = artilleryFlightDurationMs(longestPath, environment.gravity, resolvedShot.payload);
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const firingRig = RANGE_RIGS[state.current];
    const targetSide: ArtillerySide = state.current === 'left' ? 'right' : 'left';
    const target = state.tanks[targetSide];
    const payloadName = PAYLOAD_META[applied.outcome.payload].label;
    const shotReach = artilleryNominalReach(state, resolvedShot);
    const closeBlocked = artilleryCloseLaunchHits(applied.outcome, state.tanks[state.current].x, state.current, shotReach.far) > 0;
    const shelfBlocked = artilleryShelfRisk(applied.outcome, state.tanks[state.current].x, target.x, shotReach);
    const verdict = artilleryShotVerdict(applied.outcome, state.tanks[state.current].x, target.x, target.integrity, shelfBlocked);
    const result = `${verdict.title}. ${verdict.detail}.`;

    let soundedImpacts = 0;
    const frameState = (phase: NonNullable<AnimatedShot>['phase'], progress: number) => {
      setAnimated({ outcome: applied.outcome, progress, phase, shooter: state.current, shot: resolvedShot, flightDuration });
      if (phase === 'flight' || phase === 'impact') {
        const landed = applied.outcome.projectiles.filter((projectile) => projectile.impact && artilleryProjectileImpactState(projectile.path.length, longestPath, flightDuration, phase, progress)).length;
        if (landed > soundedImpacts) {
          sound.play(applied.outcome.hit ? 'hit' : 'impact', applied.outcome.payload);
          soundedImpacts = landed;
        }
      }
      if (phase === 'impact' && progress >= 0.48) setShotCallout(verdict);
    };
    const runPhase = (phase: NonNullable<AnimatedShot>['phase'], durationMs: number, done: () => void) => {
      if (reduced) {
        frameState(phase, 1);
        pendingTimers.current.push(window.setTimeout(done, 1));
        return;
      }
      // Interpolated trajectory positions no longer need a React/SVG redraw at
      // every display refresh. A lighter cadence avoids dropped, bunched frames.
      const delay = 25;
      const frames = Math.max(1, Math.ceil(durationMs / delay));
      let frame = 0;
      frameState(phase, 0);
      const tick = () => {
        frame += 1;
        frameState(phase, Math.min(1, frame / frames));
        if (frame < frames) pendingTimers.current.push(window.setTimeout(tick, delay));
        else done();
      };
      pendingTimers.current.push(window.setTimeout(tick, delay));
    };

    const finish = () => {
      pendingTimers.current.push(window.setTimeout(() => {
        setAnimated(null);
        setShotCallout(null);
        const impactMarks = applied.outcome.projectiles.flatMap((projectile, index) => projectile.impact ? [{
          id: `${applied.state.turn}-${index}-${projectile.impact.x.toFixed(1)}`,
          x: projectile.impact.x,
          payload: applied.outcome.payload,
          createdTurn: applied.state.turn,
        }] : []);
        if (impactMarks.length) {
          setAftermath((current) => [
            ...current.filter((mark) => applied.state.turn - mark.createdTurn < 4),
            ...impactMarks,
          ].slice(-8));
        }
        setStats((current) => {
          const side = current[state.current];
          return {
            ...current,
            [state.current]: {
              shots: side.shots + 1,
              hits: side.hits + Number(applied.outcome.damage > 0),
              damage: side.damage + (mode === 'range' ? applied.outcome.damage : Math.min(applied.outcome.damage, target.integrity)),
              directHits: side.directHits + Number(applied.outcome.directHit),
              closeBlocks: side.closeBlocks + Number(closeBlocked),
              shelfBlocks: side.shelfBlocks + Number(shelfBlocked),
              terrainShift: side.terrainShift + Math.abs(applied.outcome.terrainShift),
              payloads: side.payloads.includes(applied.outcome.payload) ? side.payloads : [...side.payloads, applied.outcome.payload],
            },
          };
        });
        setState(applied.state);
        if (mode === 'local' && !applied.state.winner) setHandoffPending(true);
        const windLabel = applied.state.wind === 0 ? 'still' : `${Math.abs(applied.state.wind)} ${applied.state.wind > 0 ? 'right' : 'left'}`;
        const nextRig = RANGE_RIGS[applied.state.current].name;
        onStatus(applied.state.winner
          ? result
          : mode === 'bot' && state.current === 'left'
            ? `${nextRig} is taking aim.`
            : `${nextRig} has command. Wind ${windLabel}.`);
      }, reduced ? 1 : 100));
    };

    const settle = () => {
      onStatus('Impact zone stabilizing.');
      runPhase('settle', ARTILLERY_SETTLE_DURATION_MS, finish);
    };
    const impact = () => {
      runPhase('impact', ARTILLERY_IMPACT_DURATION_MS, settle);
    };
    const flight = () => {
      sound.play('launch', resolvedShot.payload);
      onStatus(`${firingRig.name} fires ${payloadName}.`);
      runPhase('flight', flightDuration, impact);
    };
    const charge = () => {
      onStatus(`${firingRig.name} charges ${payloadName}.`);
      runPhase('charge', 900, flight);
    };
    if (resolvedShot.move !== 0) runPhase('move', 1_450, charge);
    else charge();
  }, [animated, environment.gravity, mode, movement, onStatus, sound, state]);

  React.useEffect(() => {
    if (state.phase === 'finished' && state.winner && !completed.current) {
      completed.current = true;
      void track('arcade_game_finished', { game_id: 'artillery', won: state.winner === 'left' });
      if (state.winner === 'left' && mode === 'bot') {
        sound.play('win');
        onComplete({ score: Math.max(0, 1000 - state.turn * 40), actions: actions.current });
      } else if (mode === 'bot') {
        sound.play('loss');
        onStatus('The rival range rig disabled your launcher. Start a new match to retake the range.');
      } else if (mode === 'range') {
        onStatus(`Calibration complete: ${stats.left.damage} damage across ${state.turn} shots.`);
      } else if (mode === 'challenge') {
        onStatus(state.winner === 'left' ? 'Limited-ordnance trial cleared.' : 'The trial target survived the five-round magazine.');
      } else {
        onStatus(`${RANGE_RIGS[state.winner].name} holds the range after ${state.turn} shots.`);
      }
      return;
    }
    if (mode === 'bot' && state.current === 'right' && state.phase === 'aiming' && !animated) {
      if (botScheduled.current) return;
      botScheduled.current = true;
      onStatus('Rival rig is calculating its shot.');
      pendingTimers.current.push(window.setTimeout(() => {
        botScheduled.current = false;
        animateShot(chooseArtilleryBotShot(state));
      }, 550));
    }
  }, [animateShot, animated, mode, onComplete, onStatus, sound, state, stats.left.damage]);

  React.useEffect(() => {
    if (mode !== 'range' || state.phase !== 'finished') return;
    const score = stats.left.damage;
    if (score <= rangeBest) return;
    setRangeBest(score);
    try { globalThis.localStorage?.setItem('xalians.arcade.artillery.rangeBest', String(score)); } catch { /* local mastery is optional */ }
  }, [mode, rangeBest, state.phase, stats.left.damage]);

  React.useEffect(() => {
    if (payload !== 'shell' && state.payloads[state.current][payload] <= 0) selectWeapon('shell');
    if (payload === 'shell' && state.coreAmmo[state.current] === 0) {
      const next = ARTILLERY_SPECIAL_PAYLOADS.find((choice) => state.payloads[state.current][choice] > 0);
      if (next) selectWeapon(next);
    }
  }, [payload, state.coreAmmo, state.current, state.payloads]);

  const impactFrames = React.useMemo(() => {
    if (!animated) return [];
    const longestPath = Math.max(...animated.outcome.projectiles.map((projectile) => projectile.path.length));
    return animated.outcome.projectiles.flatMap((projectile, index) => {
      if (!projectile.impact) return [];
      const moment = artilleryProjectileImpactState(projectile.path.length, longestPath, animated.flightDuration, animated.phase, animated.progress);
      if (!moment) return [];
      return [{
        index,
        impact: projectile.impact,
        phase: moment.phase,
        progress: moment.progress,
        reveal: moment.phase === 'settle' ? 1 : artilleryImpactRevealProgress(moment.progress),
        visual: artilleryImpactVisualState(moment.phase, moment.progress),
      }];
    });
  }, [animated]);
  const terrainStages = React.useMemo(
    () => animated ? artilleryTerrainImpactStages(state.terrain, animated.outcome.projectiles, animated.outcome.payload) : [],
    [animated?.outcome, state.terrain],
  );
  const displayTerrain = React.useMemo(() => {
    if (!terrainStages.length) return state.terrain;
    const terrain = [...state.terrain];
    let previous = state.terrain;
    for (const stage of terrainStages) {
      const reveal = impactFrames.find((frame) => frame.index === stage.projectileIndex)?.reveal ?? 0;
      if (reveal > 0) for (let x = 0; x < terrain.length; x += 1) terrain[x] += (stage.terrain[x] - previous[x]) * reveal;
      previous = stage.terrain;
    }
    return terrain;
  }, [impactFrames, state.terrain, terrainStages]);
  const terrainPath = React.useMemo(() => {
    const points = displayTerrain.map((height, x) => `L ${x} ${ARTILLERY_HEIGHT - height}`).join(' ');
    return `M 0 ${ARTILLERY_HEIGHT} ${points} L ${fieldWidth} ${ARTILLERY_HEIGHT} Z`;
  }, [displayTerrain, fieldWidth]);
  const terrainContours = React.useMemo(() => [4, 8].map((offset) =>
    displayTerrain.filter((_, x) => x % 2 === 0).map((height, index) => {
      const x = index * 2;
      return `${index === 0 ? 'M' : 'L'} ${x} ${Math.min(ARTILLERY_HEIGHT, ARTILLERY_HEIGHT - height + offset)}`;
    }).join(' ')
  ), [displayTerrain]);
  const canOperate = !animated && !handoffPending && state.phase === 'aiming' && (mode !== 'bot' || state.current === 'left');
  const canFire = canOperate && !movement;
  const rigX = state.tanks[state.current].x;
  const driveBlockedAhead = artilleryMovedX(state, state.current, 1, 'drive', 8) === rigX;
  const driveBlockedBehind = artilleryMovedX(state, state.current, -1, 'drive', 8) === rigX;
  const mobilityHint = driveBlockedAhead && driveBlockedBehind && state.jetCharges[state.current] > 0
    ? 'Trapped by terrain · jet out'
    : driveBlockedAhead && state.jetCharges[state.current] > 0
      ? 'Ridge ahead · jet clears it'
      : 'Drive goes farther · jet clears walls';
  const animatedProjectiles = React.useMemo(() => animated?.outcome.projectiles.map((projectile) => {
    const longestPath = Math.max(...animated.outcome.projectiles.map((candidate) => candidate.path.length));
    const flightProgress = animated.phase === 'flight' ? animated.progress : animated.phase === 'impact' || animated.phase === 'settle' ? 1 : 0;
    return artilleryFlightSample(projectile.path, longestPath, flightProgress);
  }) ?? [], [animated]);
  const cameraViewBox = React.useMemo(() => {
    const projectileFocus = animatedProjectiles.length
      ? animatedProjectiles.reduce((total, projectile) => ({
          x: total.x + projectile.point.x / animatedProjectiles.length,
          y: total.y + (ARTILLERY_HEIGHT - projectile.point.y) / animatedProjectiles.length,
        }), { x: 0, y: 0 })
      : null;
    const shooter = animated ? state.tanks[animated.shooter] : null;
    const viewedSide = narrowScreen ? mobileFocus : state.current;
    const viewedRig = state.tanks[viewedSide];
    const mobileForward = viewedSide === state.current && canOperate ? (viewedSide === 'left' ? 1 : -1) * 19 : 0;
    const focusX = projectileFocus?.x ?? shooter?.x ?? (narrowScreen ? viewedRig.x + mobileForward : (state.tanks.left.x + state.tanks.right.x) / 2);
    const focusY = projectileFocus?.y ?? (shooter ? ARTILLERY_HEIGHT - terrainHeight(displayTerrain, shooter.x) : narrowScreen ? ARTILLERY_HEIGHT - terrainHeight(displayTerrain, viewedRig.x) : 52);
    const launchY = shooter ? ARTILLERY_HEIGHT - terrainHeight(displayTerrain, shooter.x) : focusY;
    return artilleryCinematicCamera(fieldWidth, narrowScreen, animated?.phase ?? null, focusX, focusY, animated?.progress ?? 1, shooter?.x ?? focusX, launchY, fieldAspect);
  }, [animated, animatedProjectiles, canOperate, displayTerrain, fieldAspect, fieldWidth, mobileFocus, narrowScreen, state.current, state.tanks]);
  const aimOutcome = React.useMemo(
    () => canFire ? simulateArtilleryShot(state, { angle, power, payload, move: 0, system: 'none' }) : null,
    [angle, canFire, payload, power, state],
  );
  const nominalReach = artilleryNominalReach(state, { angle, power, payload });
  const aimPreviews = aimOutcome?.projectiles.map((projectile) =>
    projectile.path.slice(0, Math.min(14, Math.max(8, projectile.path.length - 7)))
  ) ?? [];
  const closeLaunchHits = aimOutcome ? artilleryCloseLaunchHits(aimOutcome, rigX, state.current, nominalReach.far) : 0;
  const shelfRisk = aimOutcome ? artilleryShelfRisk(aimOutcome, rigX, state.tanks[state.current === 'left' ? 'right' : 'left'].x, nominalReach) : false;
  const activePayload = animated?.outcome.payload ?? payload;
  const activePayloadMeta = PAYLOAD_META[activePayload];
  const launchVisual = artilleryLaunchVisualState(animated?.phase ?? null, animated?.progress ?? 0);
  const calloutOpacity = animated?.phase === 'impact'
    ? cinematicEase((animated.progress - 0.46) / 0.14)
    : animated?.phase === 'settle'
      ? 1 - cinematicEase((animated.progress - 0.54) / 0.4)
      : 0;
  const resolutionMoment = impactFrames.length > 0;
  const impactReveal = animated && resolutionMoment ? (() => {
    const total = animated.outcome.projectiles.reduce((sum, projectile) => sum + projectile.damage, 0);
    if (total > 0) return Math.min(1, impactFrames.reduce((sum, frame) => sum + animated.outcome.projectiles[frame.index].damage * frame.reveal, 0) / total);
    return Math.max(...impactFrames.map((frame) => frame.reveal));
  })() : 0;
  const newestImpact = [...impactFrames].reverse().find((frame) => frame.phase === 'impact');
  const shotShake = newestImpact && !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    ? Math.sin(Math.min(1, newestImpact.progress / 0.18) * Math.PI) * (activePayload === 'bore' ? 1.15 : 0.8)
    : 0;

  const payloadRemaining = (side: ArtillerySide, choice: ArtilleryPayload) =>
    choice === 'shell' ? (state.coreAmmo[side] < 0 ? Number.POSITIVE_INFINITY : state.coreAmmo[side]) : state.payloads[side][choice];

  const resultSide = mode === 'bot' || mode === 'range' || mode === 'challenge' ? 'left' : state.winner ?? 'left';
  const resultStats = stats[resultSide];
  const resultAccuracy = resultStats.shots ? Math.round(resultStats.hits / resultStats.shots * 100) : 0;
  const resultGrade = mode === 'range'
    ? resultStats.damage >= 100 ? 'S' : resultStats.damage >= 72 ? 'A' : resultStats.damage >= 45 ? 'B' : resultStats.damage > 0 ? 'C' : 'D'
    : mode === 'challenge'
      ? state.winner === 'left' ? state.turn <= 4 ? 'S' : 'A' : resultStats.damage >= 70 ? 'C' : 'D'
      : mode === 'local' || state.winner === 'left'
        ? state.turn <= 7 && resultAccuracy >= 50 ? 'S' : state.turn <= 11 ? 'A' : 'B'
        : state.turn >= 10 ? 'C' : 'D';
  const resultSpecialsSpent = Object.values(initialPayloadStock.current[resultSide]).reduce((total, remaining) => total + remaining, 0)
    - Object.values(state.payloads[resultSide]).reduce((total, remaining) => total + remaining, 0);
  const nextSortie = artilleryNextSortieTip({ mode, difficulty, won: state.winner === resultSide,
    accuracy: resultAccuracy, specialRounds: resultSpecialsSpent, closeBlocks: resultStats.closeBlocks, shelfBlocks: resultStats.shelfBlocks });
  // Field instruments report a coarse estimate. Exact numeric matching would
  // turn unobstructed shots into a solved target preview instead of ranging.
  const targetDistance = Math.round(Math.abs(state.tanks.left.x - state.tanks.right.x) / 10) * 10;
  const reachReadout = nominalReach.near === nominalReach.far
    ? String(Math.round(nominalReach.near / 10) * 10)
    : `${Math.round(nominalReach.near / 10) * 10}–${Math.round(nominalReach.far / 10) * 10}`;
  const angleGuidance = angle < 35 ? 'Low, flatter arc' : angle < 60 ? 'Balanced arc' : 'High arc for ridges';
  const powerGuidance = aimOutcome?.outOfBounds
    ? 'Beyond sector · lower power'
    : narrowScreen
      ? closeLaunchHits > 0 ? 'Near ridge catches fire' : shelfRisk ? 'Ridge before rival' : power < 45 ? 'Shorter range' : power < 75 ? 'Medium range' : 'Longer range'
      : closeLaunchHits > 0 ? 'Near ridge catches fire · jet clear' : shelfRisk ? 'Intervening ridge · loft arc' : `Open air ~${reachReadout}u · rival ~${targetDistance}u`;
  const windAssists = state.wind !== 0 && (state.current === 'left' ? state.wind > 0 : state.wind < 0);
  const windLabel = state.wind === 0
    ? 'Still air'
    : `${state.wind > 0 ? '→' : '←'} ${Math.abs(state.wind)} · ${windAssists ? 'helps shot' : 'fights shot'}`;
  const crewAt = (side: ArtillerySide) => RANGE_RIGS[side];
  const displayedHull = (side: ArtillerySide) => {
    if (!resolutionMoment || !animated) return state.tanks[side].integrity;
    const targetSide: ArtillerySide = animated.shooter === 'left' ? 'right' : 'left';
    if (targetSide !== side) return state.tanks[side].integrity;
    return Math.max(0, state.tanks[side].integrity - animated.outcome.damage * impactReveal);
  };
  const displayedGuard = (side: ArtillerySide) => {
    if (!resolutionMoment || !animated) return state.guard[side];
    if (side === animated.shooter) return Math.max(state.guard[side], animated.outcome.coverGranted * impactReveal);
    return animated.outcome.damage + animated.outcome.guardAbsorbed > 0
      ? state.guard[side] * (1 - impactReveal) : state.guard[side];
  };
  const [cameraX, , cameraWidth] = cameraViewBox.split(' ').map(Number);
  const panoramaGroundY = (x: number) => 78 - terrainHeight(displayTerrain, x) * 0.9;
  const panoramaTerrainPath = `M 0 78 ${displayTerrain.filter((_, x) => x % 2 === 0).map((height, index) => `L ${index * 2} ${78 - height * 0.9}`).join(' ')} L ${fieldWidth} 78 Z`;
  const reachX = state.tanks[state.current].x + (state.current === 'left' ? 1 : -1) * (nominalReach.near + nominalReach.far) / 2;
  const reachMarkerX = Math.max(0, Math.min(fieldWidth, reachX));

  const aimAtPointer = React.useCallback((clientX: number, clientY: number) => {
    const field = fieldRef.current;
    if (!field || !canFire || !dragOrigin.current) return;
    const rect = field.getBoundingClientRect();
    const next = artilleryAimFromDrag(
      dragOrigin.current.x,
      dragOrigin.current.y,
      state.current,
      clientX,
      clientY,
      rect.width,
    );
    const [viewX, viewY, viewWidth, viewHeight] = cameraViewBox.split(' ').map(Number);
    const toFieldPoint = (x: number, y: number) => ({
      x: viewX + ((x - rect.left) / rect.width) * viewWidth,
      y: viewY + ((y - rect.top) / rect.height) * viewHeight,
    });
    setDragGuide({
      start: toFieldPoint(dragOrigin.current.x, dragOrigin.current.y),
      end: toFieldPoint(clientX, clientY),
    });
    if (!next) return;
    setAngle(next.angle);
    setPower(next.power);
  }, [cameraViewBox, canFire, state.current]);

  const beginDirectAim = React.useCallback((event: React.PointerEvent<SVGSVGElement>) => {
    if (!canFire || event.isPrimary === false || (event.pointerType === 'mouse' && event.button !== 0)) return;
    event.preventDefault();
    activePointer.current = event.pointerId;
    const field = fieldRef.current;
    if (!field) {
      activePointer.current = null;
      return;
    }
    dragOrigin.current = { x: event.clientX, y: event.clientY };
    setDragGuide(null);
    event.currentTarget.setPointerCapture(event.pointerId);
  }, [canFire]);

  const continueDirectAim = React.useCallback((event: React.PointerEvent<SVGSVGElement>) => {
    if (activePointer.current !== event.pointerId) return;
    event.preventDefault();
    aimAtPointer(event.clientX, event.clientY);
  }, [aimAtPointer]);

  const finishDirectAim = React.useCallback((event: React.PointerEvent<SVGSVGElement>) => {
    if (activePointer.current !== event.pointerId) return;
    aimAtPointer(event.clientX, event.clientY);
    activePointer.current = null;
    dragOrigin.current = null;
    setDragGuide(null);
    if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
  }, [aimAtPointer]);

  const cancelDirectAim = React.useCallback((event: React.PointerEvent<SVGSVGElement>) => {
    if (activePointer.current !== event.pointerId) return;
    activePointer.current = null;
    dragOrigin.current = null;
    setDragGuide(null);
    if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
  }, []);

  const moveRig = React.useCallback((direction: Exclude<ArtilleryMove, 0>, mobility: ArtilleryMobility, thrust: number) => {
    const current = stateRef.current;
    const available = mobility === 'jet' ? current.jetCharges[current.current] : current.traction[current.current];
    if (current.phase !== 'aiming' || available <= 0 || (mode === 'bot' && current.current !== 'left')) return false;
    const applied = applyArtilleryMove(current, direction, mobility, thrust);
    if (applied.fuelSpent <= 0) {
      onStatus(mobility === 'drive' ? 'Drive blocked by a ridge or sector limit. Try the jump jet.' : 'Jump jet reached the sector limit. Reverse thrust.');
      return false;
    }
    // Record the requested pulse. The rules derive the smaller actual fuel cost
    // when a ridge or sector edge stops the rig early.
    if (mode === 'bot' && current.current === 'left') actions.current.push({ type: 'move', direction, mobility, thrust });
    stateRef.current = applied.state;
    setState(applied.state);
    return true;
  }, [mode, onStatus]);

  const stopThrust = React.useCallback(() => {
    if (thrustTimer.current !== null) window.clearInterval(thrustTimer.current);
    thrustTimer.current = null;
    const active = movementRef.current;
    if (!active || active.phase === 'landing') return;
    const current = stateRef.current;
    const remaining = active.mobility === 'jet' ? current.jetCharges[active.side] : current.traction[active.side];
    if (active.mobility === 'drive') {
      movementRef.current = null;
      setMovement(null);
      onStatus(`Drive idle · ${Math.round(remaining)}% fuel remains.`);
      return;
    }

    const landingX = current.tanks[active.side].x;
    const landingY = ARTILLERY_HEIGHT - terrainHeight(current.terrain, landingX) - 1.5;
    const landingStart = active.flightY;
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const frames = reducedMotion ? 1 : 24;
    let frame = 0;
    const landing = { ...active, phase: 'landing' as const, landingProgress: 0 };
    movementRef.current = landing;
    setMovement(landing);
    onStatus(`Jet thrust cut · descending with ${Math.round(remaining)}% fuel.`);
    const tick = () => {
      frame += 1;
      const progress = Math.min(1, frame / frames);
      const eased = progress * progress * (3 - 2 * progress);
      const next: NonNullable<ActiveThrust> = {
        ...landing,
        landingProgress: progress,
        flightY: landingStart + (landingY - landingStart) * eased,
      };
      if (progress >= 1) {
        movementRef.current = null;
        setMovement(null);
        onStatus(`Jump jet landed · ${Math.round(remaining)}% fuel remains.`);
        return;
      }
      movementRef.current = next;
      setMovement(next);
      pendingTimers.current.push(window.setTimeout(tick, 18));
    };
    pendingTimers.current.push(window.setTimeout(tick, 18));
  }, [onStatus]);

  const beginThrust = React.useCallback((event: React.PointerEvent<HTMLButtonElement>, direction: Exclude<ArtilleryMove, 0>, mobility: ArtilleryMobility) => {
    if (!canOperate || movement || event.isPrimary === false || (event.pointerType === 'mouse' && event.button !== 0)) return;
    const current = stateRef.current;
    const available = mobility === 'jet' ? current.jetCharges[current.current] : current.traction[current.current];
    if (available <= 0) return;
    event.preventDefault();
    event.currentTarget.setPointerCapture?.(event.pointerId);
    const startedAt = performance.now();
    const launchX = current.tanks[current.current].x;
    const launchY = ARTILLERY_HEIGHT - terrainHeight(current.terrain, launchX) - 1.5;
    const active: NonNullable<ActiveThrust> = {
      side: current.current,
      direction,
      mobility,
      pulse: 0,
      phase: 'thrust',
      launchX,
      launchY,
      startFuel: available,
      flightY: launchY,
      landingProgress: 0,
    };
    movementRef.current = active;
    setMovement(active);
    if (!moveRig(direction, mobility, Math.min(0.6, available))) {
      movementRef.current = null;
      setMovement(null);
      return;
    }
    sound.play('select');
    fieldRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
    onStatus(mobility === 'jet'
      ? 'Jump jet engaged · hold for a longer high arc, release to land.'
      : 'Drive engaged · hold for distance, release to stop.');
    thrustTimer.current = window.setInterval(() => {
      const elapsed = performance.now() - startedAt;
      const fuelPerSecond = 8 + 32 * Math.min(1, elapsed / 1800);
      const pulseFuel = Math.min(3.2, fuelPerSecond * 0.08);
      const latest = stateRef.current;
      const fuel = mobility === 'jet' ? latest.jetCharges[active.side] : latest.traction[active.side];
      if (fuel <= 0) {
        stopThrust();
        return;
      }
      if (!moveRig(direction, mobility, Math.min(pulseFuel, fuel))) {
        stopThrust();
        onStatus(mobility === 'drive' ? 'Drive blocked by a ridge or sector limit. Try the jump jet.' : 'Jump jet reached the sector limit. Reverse thrust.');
        return;
      }
      const afterMove = stateRef.current;
      setMovement((value) => {
        if (!value || value.phase !== 'thrust') return value;
        const fuelAfterMove = mobility === 'jet' ? afterMove.jetCharges[active.side] : afterMove.traction[active.side];
        const next = {
          ...value,
          pulse: value.pulse + 1,
          flightY: mobility === 'jet'
            ? artilleryJetFlightY(value.launchY, value.startFuel - fuelAfterMove, value.startFuel)
            : value.flightY,
        };
        movementRef.current = next;
        return next;
      });
    }, 80);
  }, [canOperate, moveRig, movement, onStatus, sound, stopThrust]);

  React.useEffect(() => {
    const stop = () => stopThrust();
    window.addEventListener('blur', stop);
    window.addEventListener('pointerup', stop);
    window.addEventListener('pointercancel', stop);
    return () => {
      window.removeEventListener('blur', stop);
      window.removeEventListener('pointerup', stop);
      window.removeEventListener('pointercancel', stop);
    };
  }, [stopThrust]);

  React.useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.matches('input, textarea, select, button, [contenteditable="true"]') || !canFire) return;
      const key = event.key.toLowerCase();
      if (['a', 'd', 'w', 's', 'q', 'e', 'arrowup', 'arrowdown', '1', '2', '3', '4', '5', '6', ' '].includes(key)) event.preventDefault();
      if (key === 'a') moveRig(-1, 'drive', 1);
      else if (key === 'd') moveRig(1, 'drive', 1);
      else if (key === 'w' || key === 'arrowup') setAngle((current) => Math.min(80, current + 1));
      else if (key === 's' || key === 'arrowdown') setAngle((current) => Math.max(10, current - 1));
      else if (key === 'q') setPower((current) => Math.max(15, current - 1));
      else if (key === 'e') setPower((current) => Math.min(100, current + 1));
      else if (/^[1-6]$/.test(key)) {
        const choice = ARTILLERY_PAYLOADS[Number(key) - 1];
        if (choice === 'shell' || state.payloads[state.current][choice] > 0) selectWeapon(choice);
      }
      else if (key === ' ' && !event.repeat) animateShot({ angle, power, payload, move: 0, system: 'none' });
      else return;
      if (key !== ' ' && !event.repeat) sound.play('select');
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [angle, animateShot, canFire, moveRig, payload, power, sound, state.current, state.payloads]);

  const tank = (side: 'left' | 'right') => {
    const value = state.tanks[side];
    const animatedMove = animated?.shooter === side ? animated.shot.move : 0;
    const movementTargetX = artilleryMovedX(state, side, animatedMove);
    const animatedMoveEase = artilleryMoveAnimationProgress(animated?.phase ?? null, animated?.progress ?? 0, animatedMove);
    const movedX = animatedMove !== 0
        ? value.x + (movementTargetX - value.x) * animatedMoveEase
        : value.x;
    const impactTarget = animated?.shooter === 'left' ? 'right' : 'left';
    const pull = animated && impactTarget === side ? animated.outcome.rigDisplacement * impactReveal : 0;
    const displayX = movedX + pull;
    const driving = movement?.side === side && movement.mobility === 'drive';
    const strideProgress = driving ? movement.pulse / 5 : animated?.phase === 'move' && animatedMove !== 0 ? animated.progress : 0;
    const stride = Math.sin(strideProgress * Math.PI * 10) * 0.65;
    const bodyLift = driving ? -Math.abs(Math.sin(strideProgress * Math.PI * 5)) * 0.32 : 0;
    const jetting = movement?.side === side && movement.mobility === 'jet';
    const jetProgress = jetting
      ? movement.phase === 'thrust' ? Math.min(1, 0.3 + movement.pulse / 18) : Math.max(0, 1 - movement.landingProgress)
      : 0;
    const terrainY = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, displayX) - 1.5;
    const y = jetting ? movement.flightY : terrainY + bodyLift;
    const displayAngle = canOperate && state.current === side ? angle : settledAim[side];
    const barrel = artilleryBarrelEndpoint(displayX, y - 1.8, side, displayAngle);
    const crew = RANGE_RIGS[side];
    const movementLabel = movement?.side === side || displayX !== value.x ? ', moving' : '';
    const firing = !!animated && animated.shooter === side && launchVisual.visible;
    const recoiling = firing && !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      ? launchVisual.recoil * (side === 'left' ? -0.72 : 0.72)
      : 0;
    const takingDamage = !!resolutionMoment && impactReveal > 0 && animated?.outcome.hit === side;
    const damageJolt = takingDamage && !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      ? Math.sin((animated?.phase === 'impact' ? animated.progress : 1) * Math.PI * 6) * (1 - (animated?.phase === 'settle' ? animated.progress : impactReveal) * 0.85) * (side === 'left' ? -0.45 : 0.45)
      : 0;
    const damageEffectOpacity = animated?.phase === 'settle' ? Math.max(0, 1 - animated.progress / 0.36) : Math.min(1, impactReveal * 2.4);
    const displayedIntegrity = resolutionMoment && impactTarget === side
      ? Math.max(0, value.integrity - (animated?.outcome.damage ?? 0) * impactReveal)
      : value.integrity;
    return (
      <g
        className={side === 'left' ? 'el-fire' : 'el-water'}
        aria-label={`${crew.name} mobile launcher, ${value.integrity} integrity${movementLabel}`}
        transform={`translate(${recoiling + damageJolt} 0)`}
      >
        <rect x={displayX - 3.2} y={y - 7.2} width="6.4" height="0.85" className="fill-s0 stroke-ink-4" strokeWidth="0.18" />
        <rect x={displayX - 3.1} y={y - 7.1} width={6.2 * displayedIntegrity / ARTILLERY_MAX_INTEGRITY} height="0.65" className="fill-el" />
        {state.current === side && state.phase === 'aiming' && (
          <g aria-hidden>
            <path d={`M ${displayX} ${y - 8.4} l 0.8 0.8 -0.8 0.8 -0.8 -0.8 Z`} className="fill-viable-hi" />
            <line x1={displayX} y1={y - 6.8} x2={displayX} y2={y - 5.5} className="stroke-viable-hi opacity-70" strokeWidth="0.2" />
          </g>
        )}
        <path d={`M ${displayX - 2.4} ${y + 0.2} L ${displayX - 3.5 - stride} ${y + 2.6} M ${displayX - 0.8} ${y + 0.5} L ${displayX - 1.8 + stride} ${y + 2.8} M ${displayX + 0.8} ${y + 0.5} L ${displayX + 1.8 - stride} ${y + 2.8} M ${displayX + 2.4} ${y + 0.2} L ${displayX + 3.5 + stride} ${y + 2.6}`} className="fill-none stroke-black" strokeWidth="0.8" strokeLinecap="round" />
        <path d={`M ${displayX - 2.4} ${y + 0.2} L ${displayX - 3.5 - stride} ${y + 2.6} M ${displayX - 0.8} ${y + 0.5} L ${displayX - 1.8 + stride} ${y + 2.8} M ${displayX + 0.8} ${y + 0.5} L ${displayX + 1.8 - stride} ${y + 2.8} M ${displayX + 2.4} ${y + 0.2} L ${displayX + 3.5 + stride} ${y + 2.6}`} className="fill-none stroke-el" strokeWidth="0.34" strokeLinecap="round" />
        <path
          d={`M ${displayX - 3} ${y + 0.1} L ${displayX - 2.2} ${y - 2.1} L ${displayX + 2.2} ${y - 2.1} L ${displayX + 3} ${y + 0.1} L ${displayX + 1.6} ${y + 1} L ${displayX - 1.6} ${y + 1} Z`}
          className="fill-el stroke-black"
          strokeWidth="0.38"
        />
        {value.integrity <= 50 && (
          <g aria-hidden className={value.integrity <= 25 ? 'el-fire' : 'el-metal'}>
            <circle cx={displayX - 1.2} cy={y - 4.4} r="0.55" className="fill-el opacity-50" />
            <circle cx={displayX - 0.6} cy={y - 5.6} r="0.8" className="fill-el opacity-30" />
            <circle cx={displayX - 1.5} cy={y - 6.8} r="1.05" className="fill-el opacity-15" />
          </g>
        )}
        <path d={`M ${displayX - 1.8} ${y - 1.9} L ${displayX - 1.1} ${y - 3.2} L ${displayX + 1.1} ${y - 3.2} L ${displayX + 1.8} ${y - 1.9}`} className="fill-el stroke-black" strokeWidth="0.35" />
        <circle cx={displayX} cy={y - 2.8} r="1.08" className="fill-s0 stroke-el" strokeWidth="0.4" />
        <circle cx={displayX} cy={y - 2.8} r="0.32" className="fill-el" />
        <line
          x1={displayX}
          y1={y - 2.7}
          x2={barrel.x}
          y2={barrel.y - 0.9}
          className="stroke-black"
          strokeWidth="1.3"
        />
        <line
          x1={displayX}
          y1={y - 2.7}
          x2={barrel.x}
          y2={barrel.y - 0.9}
          className="stroke-el"
          strokeWidth="0.58"
          data-testid={`artillery-barrel-${side}`}
          data-angle={displayAngle}
        />
        {firing && (
          <g className={PAYLOAD_META[animated!.outcome.payload].elementClass} aria-hidden style={{ opacity: launchVisual.opacity }}>
            <circle cx={barrel.x} cy={barrel.y - 0.9} r={1.1 + launchVisual.expansion * 0.8} className="fill-el opacity-30" />
            <circle cx={barrel.x + (side === 'left' ? 0.9 : -0.9)} cy={barrel.y - 0.9} r={0.55 + launchVisual.expansion * 0.35} className="fill-el opacity-60" />
            <path d={`M ${barrel.x} ${barrel.y - 0.9} l ${side === 'left' ? 2.3 + launchVisual.expansion * 2.4 : -2.3 - launchVisual.expansion * 2.4} -0.8 l ${side === 'left' ? -0.8 : 0.8} 1.4 Z`} className="fill-el opacity-30" />
          </g>
        )}
        <rect x={displayX - 3.5} y={y + 1.9} width="1.2" height="0.45" className="fill-el opacity-60" />
        <rect x={displayX + 2.3} y={y + 1.9} width="1.2" height="0.45" className="fill-el opacity-60" />
        {driving && (
          <g className="el-sand" aria-hidden>
            <circle cx={displayX - 3.8} cy={y + 2.7} r={0.35 + Math.abs(stride) * 0.2} className="fill-el opacity-30" />
            <circle cx={displayX - 5.1} cy={y + 2.2} r="0.28" className="fill-el opacity-18" />
            <circle cx={displayX + 3.8} cy={y + 2.7} r={0.3 + Math.abs(stride) * 0.16} className="fill-el opacity-25" />
          </g>
        )}
        {jetProgress > 0 && movement?.phase === 'thrust' && (
          <g className="el-fire" aria-hidden>
            <path d={`M ${displayX - 1.7} ${y + 1} l -0.75 ${2.4 + Math.sin(jetProgress * Math.PI * 8) * 0.5} 1.35 -0.6 Z M ${displayX + 1.7} ${y + 1} l 0.75 ${2.4 - Math.sin(jetProgress * Math.PI * 8) * 0.5} -1.35 -0.6 Z`} className="fill-el opacity-75" />
            <circle cx={displayX - 2.25} cy={y + 4.1} r="0.7" className="fill-el opacity-25" />
            <circle cx={displayX + 2.25} cy={y + 4.1} r="0.7" className="fill-el opacity-25" />
          </g>
        )}
        {takingDamage && (
          <g className="el-electric" aria-hidden opacity={damageEffectOpacity}>
            <path d={`M ${displayX} ${y - 4.5} l -1.2 -2.2 1.5 0.7 0.4 -2 1 2.4 1.6 -0.6 -1.1 2.2`} className="fill-none stroke-el" strokeWidth="0.45" />
          </g>
        )}
        {value.integrity < ARTILLERY_MAX_INTEGRITY && (
          <g aria-hidden>
            <circle cx={displayX + (side === 'left' ? -1.4 : 1.4)} cy={y - 4.1} r="0.7" className="fill-ink-3 opacity-30" />
            <circle cx={displayX + (side === 'left' ? -2 : 2)} cy={y - 5.6} r="0.95" className="fill-ink-3 opacity-20" />
            {value.integrity <= 34 && <circle cx={displayX + (side === 'left' ? -2.5 : 2.5)} cy={y - 7.4} r="1.25" className="fill-ink-3 opacity-15" />}
          </g>
        )}
        {displayedGuard(side) > 0 && (
          <g className="el-plant" aria-hidden>
            <path d={`M ${displayX + (side === 'left' ? 4.5 : -4.5)} ${y - 6} q ${side === 'left' ? 2.1 : -2.1} 2.9 0 6.5`} className="fill-none stroke-el" strokeWidth="0.65" opacity="0.8" />
          </g>
        )}
      </g>
    );
  };

  return (
    <div className="artillery-layout grid w-full min-w-0 gap-2 overflow-x-hidden" data-artillery-seed={seed}>
      <section aria-label="Artillery field" className={`artillery-field artillery-viewport relative mx-auto w-full self-start overflow-hidden border-2 border-edge-strong bg-s0 shadow-panel ${state.phase === 'finished' ? 'artillery-field-finished' : ''} ${animated ? `artillery-cinematic-${animated.phase}` : ''}`}>
        <div className="pointer-events-none absolute inset-x-2 top-2 z-10 grid grid-cols-[minmax(0,1fr)_7.25rem_minmax(0,1fr)] items-start gap-1 sm:grid-cols-[minmax(0,1fr)_9.5rem_minmax(0,1fr)] sm:gap-2">
          <div className="min-w-0 border border-edge-strong bg-s0/90 p-1.5">
            <div className="flex items-center justify-between gap-1 font-legend text-small uppercase tracking-legend"><span><i className="not-italic sm:hidden">A</i><i className="hidden not-italic sm:inline">{crewAt('left').name}</i></span><span>{Math.round(displayedHull('left'))}</span></div>
            <div className="mt-1 h-1.5 bg-s2"><div className="h-full bg-viable-hi transition-[width] duration-300" style={{ width: `${displayedHull('left')}%` }} /></div>
            {displayedGuard('left') > 0 && <span className="block font-mono text-[10px] text-viable-hi">COVER {Math.round(displayedGuard('left'))}</span>}
          </div>
          <div className="border border-edge-strong bg-s0/90 px-2 py-1 text-center">
            <span className="block type-micro">{state.phase === 'finished'
              ? mode === 'range' ? 'Range complete' : mode === 'challenge' ? state.winner === 'left' ? 'Trial clear' : 'Trial failed' : `${crewAt(state.winner!).name} wins`
              : `${crewAt(state.current).shortName} · V${Math.floor(state.turn / 2) + 1}`}</span>
            <span className="block font-mono text-[11px] text-ink-2">{windLabel}</span>
            <span className="hidden font-body text-[11px] text-ink-3 sm:block">{worldMeta.name} · {CONDITION_SHORT[state.condition]}</span>
            <span className="mt-0.5 block font-mono text-[10px] uppercase text-ink-2"><i className="not-italic sm:hidden">G {environment.gravity.toFixed(2)}× · W {environment.wind.toFixed(1)}×</i><i className="hidden not-italic sm:inline">Gravity {environment.gravity.toFixed(2)}× · wind {environment.wind.toFixed(1)}×</i></span>
            {state.turn >= 10 && <span className="block font-mono text-[10px] uppercase text-plague">Damage pressure {Math.min(1.6, 1 + Math.max(0, state.turn - 9) * 0.12).toFixed(2)}×</span>}
          </div>
          <div className="min-w-0 border border-edge-strong bg-s0/90 p-1.5">
            <div className="flex items-center justify-between gap-1 font-legend text-small uppercase tracking-legend"><span><i className="not-italic sm:hidden">B</i><i className="hidden not-italic sm:inline">{crewAt('right').name}</i></span><span>{Math.round(displayedHull('right'))}</span></div>
            <div className="mt-1 h-1.5 bg-s2"><div className="h-full bg-plague transition-[width] duration-300" style={{ width: `${displayedHull('right')}%` }} /></div>
            {displayedGuard('right') > 0 && <span className="block font-mono text-[10px] text-viable-hi">COVER {Math.round(displayedGuard('right'))}</span>}
          </div>
        </div>
        {narrowScreen && <div className="artillery-overview absolute inset-x-2 top-[5rem] z-10 grid gap-1 border border-edge-strong bg-s0/90 p-1 sm:hidden" aria-label="Battlefield overview">
          <div className="grid grid-cols-[2.5rem_minmax(0,1fr)_2.5rem] items-center gap-1">
            <Button type="button" size="xs" variant="ghost" className="h-7 p-0 font-mono text-xs" aria-label="View Rig A" aria-pressed={mobileFocus === 'left'} onClick={() => setMobileFocus('left')}>A</Button>
            <svg viewBox={`0 0 ${fieldWidth} 78`} preserveAspectRatio="none" className="h-10 w-full sm:h-16" aria-hidden data-testid="artillery-mobile-overview">
              <rect x={cameraX} y="0" width={cameraWidth} height="78" className="fill-viable-hi opacity-15" />
              <path d={panoramaTerrainPath} className="fill-s2 stroke-ink-2" strokeWidth="1.1" />
              {canFire && <g data-testid="artillery-nominal-reach-marker">
                <line x1={reachMarkerX} y1="5" x2={reachMarkerX} y2={panoramaGroundY(reachMarkerX)} className="stroke-viable-hi opacity-80" strokeWidth="1.2" strokeDasharray="2 1" />
                <path d={`M ${reachMarkerX - 4} 4 L ${reachMarkerX + 4} 4 L ${reachMarkerX} 10 Z`} className="fill-viable-hi" />
              </g>}
              {(['left', 'right'] as const).map((side) => <g key={side} className={side === 'left' ? 'el-fire' : 'el-water'}>
                <circle cx={state.tanks[side].x} cy={panoramaGroundY(state.tanks[side].x) - 4} r="5.5" className="fill-el" />
                <text x={state.tanks[side].x} y={panoramaGroundY(state.tanks[side].x) - 12} textAnchor="middle" className="fill-el font-mono" fontSize="9" fontWeight="700">{side === 'left' ? 'A' : 'B'}</text>
              </g>)}
              {impactFrames.map((frame) => <circle key={frame.index} cx={frame.impact.x} cy={panoramaGroundY(frame.impact.x) - 3} r="7" className="el-chemical fill-none stroke-el" strokeWidth="2" />)}
            </svg>
            <Button type="button" size="xs" variant="ghost" className="h-7 p-0 font-mono text-xs" aria-label="View Rig B" aria-pressed={mobileFocus === 'right'} onClick={() => setMobileFocus('right')}>B</Button>
          </div>
          <div className="flex items-center justify-between gap-1 border-t border-edge px-1 pt-1 font-mono text-xs uppercase text-ink-2" data-testid="artillery-rangefinder">
            <span>Rival ~{targetDistance}u</span>
            <span className="text-right">Air ~{reachReadout}u</span>
          </div>
        </div>}
        {canFire && (coachVisible || closeLaunchHits > 0 || shelfRisk || aimOutcome?.outOfBounds) && <div className="artillery-coach pointer-events-none absolute inset-x-0 bottom-2 z-10 px-8 text-center">
          <span className={`inline-block border px-3 py-1.5 font-body text-small ${closeLaunchHits > 0 || shelfRisk || aimOutcome?.outOfBounds ? 'border-plague bg-s0/95 text-ink' : 'border-edge-strong bg-s0/90 text-ink-2'}`}>
            {closeLaunchHits > 0
              ? `${closeLaunchHits === aimOutcome?.projectiles.length ? 'Firing line blocked' : 'Part of salvo blocked'} · Jet clear or reshape the lip`
              : aimOutcome?.outOfBounds ? 'Shot leaves sector · lower power'
              : shelfRisk ? 'Ridge before rival · Loft the barrel or breach the shelf'
              : state.turn === 0 && angle === 45 && power === 70
              ? narrowScreen ? 'Drag to aim · Fire to launch' : 'Drag up and outward · direction sets arc · distance sets power'
              : 'Drag the field or use the aim sliders · then Fire'}
          </span>
        </div>}
        {shotCallout && (
          <div
            className="pointer-events-none absolute inset-x-2 top-[35%] z-20 text-center sm:top-[42%]"
            style={{ opacity: calloutOpacity, transform: `translateY(${(1 - calloutOpacity) * 6}px)` }}
          >
            <span data-testid="artillery-shot-verdict" role="status" className="inline-grid max-w-full gap-0.5 border-2 border-ink-2 bg-s0/95 px-3 py-2 text-ink shadow-panel sm:px-4">
              <strong className="font-legend text-small uppercase tracking-legend sm:text-heading">{shotCallout.title}</strong>
              <small className="font-body text-small text-ink-2">{shotCallout.detail}</small>
            </span>
          </div>
        )}
        <Button
          type="button"
          size="xs"
          variant="ghost"
          className="absolute right-1 bottom-1 z-20 h-7 w-7 border border-edge-strong bg-s0/90 p-0"
          aria-label={coachVisible ? 'Hide aiming tips' : 'Show aiming tips'}
          aria-pressed={coachVisible}
          onClick={() => setCoachVisible((visible) => !visible)}
        >?</Button>
        <Button
          type="button"
          size="icon-xs"
          variant="ghost"
          className="absolute bottom-1 left-1 z-20 border border-edge-strong bg-s0/90"
          aria-label={soundOn ? 'Mute artillery audio' : 'Enable artillery audio'}
          aria-pressed={soundOn}
          title={soundOn ? 'Mute cockpit audio' : 'Enable cockpit audio'}
          onClick={() => {
            const next = !soundOn;
            sound.setEnabled(next);
            setSoundOn(next);
            onStatus(`Artillery sound ${next ? 'enabled' : 'muted'}.`);
          }}
        >{soundOn ? <Volume2 aria-hidden /> : <VolumeX aria-hidden />}</Button>
        {handoffPending && (
          <div className="absolute inset-0 z-30 grid place-items-center bg-s0/90 p-4 text-center">
            <div className="max-w-xs border border-edge-strong bg-s1 p-1.5 shadow-panel min-[390px]:p-4">
              <span className="type-micro text-ink-3">Pass the command</span>
              <p className="mt-1 mb-2 font-legend text-body uppercase tracking-legend min-[390px]:mb-3 min-[390px]:text-heading">{crewAt(state.current).name}</p>
              <p className="mb-3 hidden font-body text-small text-ink-2 min-[390px]:block">The field is ready. Hand over the device before revealing the next firing choice.</p>
              <Button type="button" className="w-full" onClick={() => {
                setHandoffPending(false);
                onStatus(`${crewAt(state.current).name} has command. Drag the range to aim.`);
              }}>Take command</Button>
            </div>
          </div>
        )}
        <svg
          ref={fieldRef}
          viewBox={cameraViewBox}
          className={`block h-full w-full touch-none overflow-hidden ${canFire ? 'cursor-crosshair' : ''}`}
          role="img"
          aria-label={`Two mobile range rigs on ${worldMeta.name}. Drag up and outward anywhere on the battlefield; direction sets angle and distance sets power.`}
          onPointerDown={beginDirectAim}
          onPointerMove={continueDirectAim}
          onPointerUp={finishDirectAim}
          onPointerCancel={cancelDirectAim}
          onLostPointerCapture={cancelDirectAim}
        >
          <defs aria-hidden>
            <clipPath id="artillery-ground-clip"><path d={terrainPath} /></clipPath>
            <pattern id="artillery-rock-grain" width="11" height="8" patternUnits="userSpaceOnUse">
              <path d="M0 2 L4 1 L7 3 M3 6 L7 5 L11 7 M7 3 L8 5" className="fill-none stroke-ink-4" strokeWidth="0.28" />
              <path d="M1 4 L3 3 M9 1 L10 2" className="stroke-ink-2" strokeWidth="0.2" opacity="0.4" />
            </pattern>
            <filter id="artillery-smoke-soft" x="-45%" y="-45%" width="190%" height="190%">
              <feGaussianBlur stdDeviation="0.58" />
            </filter>
          </defs>
          <rect y={ARTILLERY_SCENE_TOP} width={fieldWidth} height={ARTILLERY_HEIGHT - ARTILLERY_SCENE_TOP} className="fill-s0" />
          <image href={worldMeta.image} x="0" y={ARTILLERY_SCENE_TOP} width={fieldWidth} height={ARTILLERY_HEIGHT - ARTILLERY_SCENE_TOP} preserveAspectRatio="xMidYMid slice" opacity="0.58" aria-hidden />
          <rect y={ARTILLERY_SCENE_TOP} width={fieldWidth} height={ARTILLERY_HEIGHT - ARTILLERY_SCENE_TOP} className="fill-s0 opacity-40" />
          <g aria-hidden className={`${worldMeta.elementClass} opacity-20`}>
            <ellipse cx={fieldWidth * 0.18} cy={ARTILLERY_SCENE_TOP + 46} rx={fieldWidth * 0.26} ry="18" className="fill-el opacity-15" />
            <ellipse cx={fieldWidth * 0.82} cy={ARTILLERY_SCENE_TOP + 112} rx={fieldWidth * 0.34} ry="24" className="fill-el opacity-10" />
          </g>
          {RANGE_STARS.map(([x, y, radius], index) => <circle key={index} cx={x * (fieldWidth / 100)} cy={ARTILLERY_SKY_TOP + y * 1.8} r={radius} className="fill-ink-2 opacity-60" />)}
          {[0.25, 0.5, 0.75].map((ratio) => {
            const x = fieldWidth * ratio;
            return (
            <g key={x} aria-hidden>
              <line x1={x} y1="30" x2={x} y2="105" className="stroke-ink-4 opacity-40" strokeWidth="0.18" strokeDasharray="0.7 1.2" />
              <path d={`M ${x - 1.1} 28 L ${x} 26.5 L ${x + 1.1} 28`} className="fill-none stroke-ink-4 opacity-50" strokeWidth="0.25" />
              <text x={x} y="27" textAnchor="middle" className="fill-ink-4 font-mono" fontSize="1.25">{x}</text>
            </g>
          )})}
          <g transform={`translate(${shotShake} 0)`}>
          {animated?.phase === 'flight' && animated.progress < 0.08 && (
            <rect
              x="0"
              y={ARTILLERY_SCENE_TOP}
              width={fieldWidth}
              height={ARTILLERY_HEIGHT - ARTILLERY_SCENE_TOP}
              className={`${activePayloadMeta.elementClass} fill-el pointer-events-none`}
              opacity={Math.max(0, 0.24 * (1 - animated.progress / 0.08))}
              aria-hidden
            />
          )}
          <path d={terrainPath} className="fill-s2 stroke-ink-2" strokeWidth="0.42" />
          <path d={terrainPath} className={`${worldMeta.elementClass} fill-el opacity-15`} />
          <rect width={fieldWidth} height={ARTILLERY_HEIGHT} fill="url(#artillery-rock-grain)" clipPath="url(#artillery-ground-clip)" opacity={state.world === 'endessa' ? 0.18 : 0.55} aria-hidden />
          {terrainContours.map((contour, index) => <path key={index} d={contour} className="fill-none stroke-ink-4 opacity-40" strokeWidth="0.22" />)}
          {aftermath.map((mark) => {
            const age = Math.max(0, state.turn - mark.createdTurn);
            const y = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, mark.x);
            const slope = artilleryTerrainSlopeDegrees(displayTerrain, mark.x);
            return <PersistentPayloadAftermath key={mark.id} mark={mark} y={y} slope={slope} terrain={displayTerrain} age={age} />;
          })}
          {aimPreviews.some((preview) => preview.length > 1) && (
            <g className={activePayloadMeta.elementClass} data-testid="artillery-aim-preview">
              {aimPreviews.map((preview, index) => preview.length > 1 && (
                <polyline
                  key={index}
                  points={preview.map((point) => `${point.x},${ARTILLERY_HEIGHT - point.y}`).join(' ')}
                  className="fill-none stroke-el opacity-60"
                  strokeWidth="0.3"
                  strokeDasharray="1 1.4"
                />
              ))}
            </g>
          )}
          {dragGuide && (
            <g aria-hidden className="pointer-events-none">
              <line
                x1={dragGuide.start.x}
                y1={dragGuide.start.y}
                x2={dragGuide.end.x}
                y2={dragGuide.end.y}
                className="stroke-viable-hi opacity-70"
                strokeWidth="0.5"
                strokeDasharray="1 0.7"
              />
              <circle cx={dragGuide.start.x} cy={dragGuide.start.y} r="0.8" className="fill-s0 stroke-viable-hi" strokeWidth="0.35" />
              <circle cx={dragGuide.end.x} cy={dragGuide.end.y} r="1.1" className="fill-viable-hi opacity-90" />
            </g>
          )}
          {movement?.mobility === 'jet' && (
            <g className="el-electric" aria-hidden data-testid="artillery-jet-trajectory">
              <path
                d={`M ${movement.launchX} ${movement.launchY} Q ${(movement.launchX + state.tanks[movement.side].x) / 2} ${Math.min(movement.launchY, movement.flightY) - 7} ${state.tanks[movement.side].x} ${movement.flightY}`}
                className="fill-none stroke-el opacity-45"
                strokeWidth="0.36"
                strokeDasharray="0.8 0.7"
              />
              <circle cx={state.tanks[movement.side].x} cy={movement.flightY + 3.2} r="1.7" className="fill-none stroke-el opacity-25" strokeWidth="0.25" />
            </g>
          )}
          {tank('left')}{tank('right')}
          {launchVisual.visible && animated && (() => {
            const shooter = state.tanks[animated.shooter];
            const rigY = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, shooter.x) - 1.5;
            const barrel = artilleryBarrelEndpoint(shooter.x, rigY - 1.8, animated.shooter, animated.shot.angle);
            const x = barrel.x;
            const y = barrel.y - 0.9;
            const pulse = 1.8 + launchVisual.expansion * 5.4;
            return (
              <g className={activePayloadMeta.elementClass} aria-hidden data-testid="artillery-launch-charge" opacity={launchVisual.opacity}>
                <circle cx={x} cy={y} r={pulse} className="fill-none stroke-el opacity-60" strokeWidth="0.35" strokeDasharray="1.1 0.8" />
                <circle cx={x} cy={y} r={Math.max(0.8, pulse * 0.52)} className="fill-el opacity-15" />
                {[0, 90, 180, 270].map((degrees) => {
                  const radians = degrees * Math.PI / 180;
                  return <line key={degrees} x1={x + Math.cos(radians) * (pulse + 1.5)} y1={y + Math.sin(radians) * (pulse + 1.5)} x2={x + Math.cos(radians) * (pulse + 4)} y2={y + Math.sin(radians) * (pulse + 4)} className="stroke-el opacity-70" strokeWidth="0.4" />;
                })}
              </g>
            );
          })()}
          {animated?.phase === 'flight' && animatedProjectiles.map((projectile, index) => {
            if (projectile.arrived) return null;
            const priorPoint = projectile.path[Math.max(0, projectile.path.length - 2)] ?? projectile.point;
            const rotation = Math.atan2(-(projectile.point.y - priorPoint.y), projectile.point.x - priorPoint.x) * 180 / Math.PI;
            const trail = artilleryFlightTrail(projectile.path);
            return <g key={index} className={activePayloadMeta.elementClass}>
              {trail.length > 1 && <polyline points={trail.map((point) => `${point.x},${ARTILLERY_HEIGHT - point.y}`).join(' ')} className="fill-none stroke-el opacity-55" strokeWidth={activePayload === 'bore' ? 0.65 : 0.4} strokeDasharray={activePayload === 'barb' ? '0.6 0.8' : '1 0.7'} />}
              {[1, 2, 3].map((trail) => {
                const prior = projectile.path[Math.max(0, projectile.path.length - 1 - trail * 2)] ?? projectile.point;
                return <circle key={trail} cx={prior.x} cy={ARTILLERY_HEIGHT - prior.y} r={Math.max(0.22, 0.85 - trail * 0.18)} className="fill-el" style={{ opacity: 0.42 - trail * 0.09 }} />;
              })}
              <ProjectileArt payload={activePayload} x={projectile.point.x} y={ARTILLERY_HEIGHT - projectile.point.y} rotation={rotation} />
            </g>;
          })}
          {impactFrames.map((frame) => {
            const stageIndex = terrainStages.findIndex((stage) => stage.projectileIndex === frame.index);
            const preImpactTerrain = stageIndex > 0 ? terrainStages[stageIndex - 1].terrain : state.terrain;
            const detonationY = ARTILLERY_HEIGHT - terrainHeight(preImpactTerrain, frame.impact.x);
            const groundY = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, frame.impact.x);
            const slope = artilleryTerrainSlopeDegrees(preImpactTerrain, frame.impact.x);
            const groundSlope = artilleryTerrainSlopeDegrees(displayTerrain, frame.impact.x);
            const transition = frame.phase === 'settle' ? 1 : cinematicEase((frame.progress - 0.45) / 0.3);
            const liveMark: AftermathMark = {
              id: `active-${frame.index}`,
              x: frame.impact.x,
              payload: activePayload,
              createdTurn: state.turn,
            };
            return <React.Fragment key={frame.index}>
              {activePayload === 'tractor' && animated && animated.outcome.rigDisplacement !== 0 && (() => {
                const targetSide = animated.shooter === 'left' ? 'right' : 'left';
                const targetX = state.tanks[targetSide].x + animated.outcome.rigDisplacement * frame.reveal;
                const targetY = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, targetX) - 3;
                return <g className="el-chemical" opacity={Math.sin(Math.PI * Math.min(1, frame.progress)) * 0.8} aria-hidden data-testid="artillery-tractor-tether">
                  <path d={`M ${frame.impact.x} ${detonationY} Q ${(frame.impact.x + targetX) / 2} ${Math.min(detonationY, targetY) - 3} ${targetX} ${targetY}`} className="fill-none stroke-el" strokeWidth="0.8" />
                  <circle cx={targetX} cy={targetY} r="3.5" className="fill-none stroke-el" strokeWidth="0.5" />
                </g>;
              })()}
              {frame.phase === 'impact' && <ExcavationBurst payload={activePayload} x={frame.impact.x} y={detonationY} progress={frame.progress} visual={frame.visual} />}
              <PayloadImpactArt payload={activePayload} x={frame.impact.x} y={detonationY} groundY={groundY} slope={slope} progress={frame.progress} reveal={frame.reveal} visual={frame.visual} index={frame.index} />
              <PersistentPayloadAftermath mark={liveMark} y={groundY} slope={groundSlope} terrain={displayTerrain} age={0} visibility={transition} />
            </React.Fragment>;
          })}
          {resolutionMoment && impactReveal > 0.08 && animated && animated.outcome.damage > 0 && (() => {
            const targetSide: ArtillerySide = animated.shooter === 'left' ? 'right' : 'left';
            const target = state.tanks[targetSide];
            const targetY = ARTILLERY_HEIGHT - terrainHeight(displayTerrain, target.x) - 8;
            const labelOpacity = animated.phase === 'settle' ? Math.max(0, 1 - animated.progress / 0.38) : Math.min(1, impactReveal * 2);
            return (
              <g className={targetSide === 'left' ? 'el-fire' : 'el-water'} aria-hidden>
                <text x={target.x} y={targetY - Math.sin(Math.min(1, impactReveal) * Math.PI) * 5 - (animated.phase === 'settle' ? animated.progress * 2 : 0)} textAnchor="middle" className="fill-el font-mono" fontSize="2.2" fontWeight="700" opacity={labelOpacity}>−{Math.min(animated.outcome.damage, target.integrity)}</text>
                {animated.outcome.guardAbsorbed > 0 && <text x={target.x} y={targetY + 2} textAnchor="middle" className="fill-ink-2 font-mono" fontSize="1" opacity={labelOpacity}>GUARD {animated.outcome.guardAbsorbed}</text>}
              </g>
            );
          })()}
          </g>
        </svg>
      </section>

      <section aria-label="Command deck" className={`artillery-command cockpit-console mx-auto grid w-full min-w-0 border-2 border-edge-strong bg-s1 lg:grid-cols-[minmax(0,1fr)_auto] ${shortLandscape ? 'gap-1 p-1' : 'gap-1.5 p-1.5'}`}>
        {state.phase === 'finished' ? (
          <div className={`border p-3 sm:p-4 lg:col-span-2 ${mode === 'bot' && state.winner === 'right' ? 'border-plague-lo bg-plague-tint' : 'border-viable-lo bg-viable-tint'}`}>
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="type-legend m-0">{mode === 'range' ? 'Calibration complete' : mode === 'challenge' ? state.winner === 'left' ? 'Trial cleared' : 'Trial failed' : mode === 'local' ? 'Range secured' : state.winner === 'left' ? 'Contract cleared' : 'Battery disabled'}</p>
                <p className="mt-2 mb-0 font-body text-body">{mode === 'range' ? `Range record: ${resultStats.damage} damage in ${state.turn} shots.` : mode === 'challenge' ? `${ARTILLERY_MAX_INTEGRITY - state.tanks.right.integrity} damage dealt with the five-round field magazine.` : `${crewAt(state.winner!).name} holds Crater Sector after ${state.turn} shots.`}</p>
              </div>
              <div className="border border-current px-3 py-2 text-center">
                <span className="block type-micro">Grade</span>
                <span className="type-heading">{resultGrade}</span>
              </div>
            </div>
            <div className="mt-3 grid grid-cols-4 gap-2 border-y border-current/30 py-2 text-center">
              <span><b className="block type-data">{resultStats.damage}</b><small className="type-micro">damage</small></span>
              <span><b className="block type-data">{resultAccuracy}%</b><small className="type-micro">accuracy</small></span>
              <span><b className="block type-data">{state.tanks[resultSide].integrity}</b><small className="type-micro">hull</small></span>
              <span><b className="block type-data">{resultStats.payloads.length}</b><small className="type-micro">weapons</small></span>
            </div>
            <p className="mt-3 mb-2 font-body text-small text-ink-2"><span className="type-micro text-viable-hi">Next sortie</span> · {nextSortie}</p>
            {(mode === 'range' || mode === 'challenge') && <p className="mb-2 font-body text-tiny text-ink-3">{mode === 'range' ? 'Practice records no Arcade Credits.' : 'The five-round trial records no Arcade Credits.'}</p>}
            <p className="mb-3 font-body text-tiny text-ink-3">{resultStats.directHits} direct · {resultStats.closeBlocks} near blocks · {resultStats.shelfBlocks} shelf blocks · {resultSpecialsSpent} special rounds · {resultStats.terrainShift.toFixed(1)} terrain shift{mode === 'range' ? ` · best ${Math.max(rangeBest, resultStats.damage)}` : ''}</p>
            <div className="grid gap-2 sm:grid-cols-2">
              {onQuickRematch && <Button type="button" className="min-h-12 w-full" onClick={onQuickRematch}>{mode === 'range' ? 'Run range again' : mode === 'challenge' ? 'Retry trial' : 'Rematch'}</Button>}
              <Button type="button" variant="ghost" className="min-h-12 w-full border border-edge-strong" onClick={onRematch}>Change battlefield</Button>
            </div>
          </div>
        ) : (
          <>
            <div className="order-1 grid grid-cols-[minmax(0,1fr)_3.6rem] gap-1.5 sm:hidden" data-testid="artillery-mobile-actions">
              <Button type="button" variant="ghost" className="min-h-12 min-w-0 border-2 border-viable-lo bg-viable-tint px-2 text-left text-viable-hi" disabled={!canFire} aria-label={`Launch selected ${PAYLOAD_META[payload].shortLabel}, angle ${angle} degrees, power ${power}`} onClick={() => animateShot({ angle, power, payload, move: 0, system: 'none' })}>
                <span className="flex min-w-0 items-center gap-1.5"><PayloadGlyph payload={payload} className="h-7 w-8 shrink-0" /><span className="flex min-w-0 flex-col"><span className="truncate font-legend text-body uppercase">Fire {PAYLOAD_META[payload].shortLabel}</span><span className="truncate font-mono text-[10px] uppercase tracking-wide text-ink-2">{PAYLOAD_META[payload].rackHint}</span></span></span>
              </Button>
              <Button type="button" variant="ghost" className="min-h-12 border border-edge-strong bg-s0 p-0 font-mono text-[10px]" aria-label="Show mobility controls" aria-expanded={mobilePanel === 'mobility'} onClick={() => setMobilePanel((current) => current === 'mobility' ? 'none' : 'mobility')}>MOVE</Button>
            </div>
            <div className={`artillery-command-top order-0 grid min-w-0 gap-1.5 sm:order-none lg:col-span-2 ${shortLandscape ? '' : 'md:grid-cols-[minmax(0,1.55fr)_minmax(17rem,0.45fr)] lg:grid-cols-[minmax(0,1fr)_16rem_14rem]'}`}>
              <div className="cockpit-instrument grid min-w-0 sm:border sm:border-edge-strong sm:p-1.5" aria-label="Aim the cannon" data-testid="artillery-aim-deck">
                <div className="grid min-w-0 gap-1.5 sm:grid-cols-2">
                  <CommandMeter label="Barrel" value={angle} suffix="°" min={10} max={80} disabled={!canFire} guidance={angleGuidance} decreaseKey="S" increaseKey="W" compact={shortLandscape || narrowScreen} kind="angle" side={state.current} onChange={setAngle} />
                  <CommandMeter label="Power" value={power} min={15} max={100} disabled={!canFire} guidance={powerGuidance} decreaseKey="Q" increaseKey="E" compact={shortLandscape || narrowScreen} kind="power" side={state.current} onChange={setPower} />
                </div>
              </div>

              <div className={`cockpit-instrument cockpit-mobility order-first min-w-0 content-start gap-1.5 border border-edge-strong p-2 sm:order-none ${mobilePanel === 'mobility' ? 'grid' : 'hidden sm:grid'}`} role="group" aria-label="Mobility thrusters">
                <span className="flex items-center justify-between gap-2 type-legend">
                  <span>Thrust</span>
                  <span className="font-body text-[11px] normal-case tracking-normal text-ink-3">{mobilityHint}</span>
                </span>
                {(['drive', 'jet'] as const).map((choice) => {
                  const fuel = choice === 'drive' ? state.traction[state.current] : state.jetCharges[state.current];
                  return (
                    <div key={choice} className="grid grid-cols-[2.7rem_minmax(0,1fr)_2.7rem] items-center gap-1">
                      {([-1, 1] as const).map((direction, index) => {
                        const screenDirection = state.current === 'left' ? direction : -direction;
                        const label = `${choice === 'drive' ? 'Drive' : 'Jet'} ${direction === -1 ? 'backward' : 'forward'}`;
                        const active = movement?.mobility === choice && movement.direction === direction;
                        const button = (
                          <Button
                            key={direction}
                            type="button"
                            size="sm"
                            variant="ghost"
                            aria-label={`Hold to ${label.toLowerCase()}`}
                            aria-pressed={active}
                            disabled={!canOperate || fuel <= 0}
                            className={`cockpit-thrust h-11 touch-none border p-0 text-heading ${active ? 'is-active border-viable-hi text-viable-hi' : 'border-edge bg-s0'}`}
                            onPointerDown={(event) => beginThrust(event, direction, choice)}
                            onPointerUp={stopThrust}
                            onPointerCancel={stopThrust}
                          >
                            <span aria-hidden>{choice === 'jet' ? screenDirection < 0 ? '↖' : '↗' : screenDirection < 0 ? '◀' : '▶'}</span>
                          </Button>
                        );
                        if (index === 0) return button;
                        return (
                          <React.Fragment key={direction}>
                            <div className="min-w-0">
                              <span className="flex justify-between font-mono text-[10px] uppercase text-ink-2"><b>{choice === 'drive' ? 'Drive' : 'Jump jet · arc'}</b><b>{Math.round(fuel)}%</b></span>
                              <span className="mt-1 block h-1.5 overflow-hidden border border-edge bg-s0"><span className={`block h-full ${choice === 'drive' ? 'bg-viable-hi' : 'bg-el-electric'}`} style={{ width: `${fuel}%` }} /></span>
                            </div>
                            {button}
                          </React.Fragment>
                        );
                      })}
                    </div>
                  );
                })}
              </div>
              <Button
                type="button"
                size="lg"
                variant="ghost"
                className="hidden min-h-20 min-w-0 overflow-hidden border-2 border-viable-lo bg-viable-tint p-2 shadow-panel sm:flex lg:h-full"
                disabled={!canFire}
                aria-label={`Fire ${PAYLOAD_META[payload].shortLabel}, angle ${angle} degrees, power ${power}`}
                onClick={() => animateShot({ angle, power, payload, move: 0, system: 'none' })}
              >
                <span className="grid w-full grid-cols-[3rem_minmax(0,1fr)] items-center gap-2" aria-hidden>
                  <span className="grid size-12 place-items-center rounded-full border-2 border-viable-lo bg-s0 text-viable-hi"><PayloadGlyph payload={payload} className="size-9 overflow-visible" /></span>
                  <span className="min-w-0 text-left">
                    <span className="block font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">Weapon armed</span>
                    <span className="block font-legend text-body leading-tight uppercase tracking-legend text-viable-hi">Fire {PAYLOAD_META[payload].shortLabel}</span>
                    <span className="block font-mono text-[11px] text-ink-2">A{angle}° · P{power}</span>
                  </span>
                </span>
              </Button>
            </div>

            <div className="cockpit-instrument order-2 grid min-w-0 gap-1.5 border-t border-edge-strong p-1.5 sm:order-none sm:border sm:p-2 lg:col-span-2" role="group" aria-label="Choose a weapon">
              <div className="flex items-center justify-between gap-2 border-b border-edge pb-1">
                <span className="type-legend">Ordnance deck <span className="font-mono text-[10px] text-ink-3">/ {ARTILLERY_PAYLOADS.length} weapons</span></span>
                <span className="flex items-center gap-1">
                  <span className="mr-1 hidden font-body text-[11px] text-ink-3 sm:inline">Swipe or page</span>
                  {([-1, 1] as const).map((direction) => <Button key={direction} type="button" size="xs" variant="ghost" className="h-7 w-7 min-w-0 border border-edge-strong bg-s0 p-0 text-small" aria-label={`Browse weapons ${direction < 0 ? 'left' : 'right'}`} onClick={() => weaponRailRef.current?.scrollBy({ left: direction * weaponRailRef.current.clientWidth * 0.75, behavior: 'smooth' })}>{direction < 0 ? '‹' : '›'}</Button>)}
                </span>
              </div>
              <div className="order-last flex min-w-0 items-center gap-2 bg-s0 px-1 py-1 sm:order-none sm:border-l-2 sm:border-viable-hi sm:px-2 sm:py-1.5" data-testid="artillery-selected-weapon">
                <PayloadGlyph payload={payload} className="hidden h-8 w-9 shrink-0 overflow-visible sm:block" />
                <div className="min-w-0 flex-1">
                  <p className="m-0 hidden font-legend text-small uppercase tracking-legend text-ink sm:block">{PAYLOAD_META[payload].label} <span className="font-mono text-xs text-viable-hi">{Number.isFinite(payloadRemaining(state.current, payload)) ? `${payloadRemaining(state.current, payload)} left` : 'unlimited'}</span></p>
                  <p className="m-0 font-body text-small text-ink-2">{PAYLOAD_META[payload].purpose}<span className="hidden sm:inline"> · </span><span className="block text-xs text-ink-3 sm:inline sm:text-small">{payload === 'bloom' || payload === 'foam' ? 'Close lob loaded · adjust to place farther. ' : ''}{PAYLOAD_META[payload].detail}</span></p>
                </div>
              </div>
              <div ref={weaponRailRef} className="min-w-0 snap-x overflow-x-auto overscroll-x-contain pb-1" data-testid="artillery-weapon-rail">
                <div className="flex w-max gap-1.5 pr-4">
                {ARTILLERY_PAYLOADS.map((choice, index) => {
                  const remaining = payloadRemaining(state.current, choice);
                  const unavailable = remaining <= 0;
                  const selected = payload === choice;
                  return (
                    <Button
                      key={choice}
                      type="button"
                      size="xs"
                      variant="ghost"
                      disabled={!canFire || unavailable}
                      aria-pressed={selected}
                      title={`${PAYLOAD_META[choice].label}: ${PAYLOAD_META[choice].purpose}. ${PAYLOAD_META[choice].detail}`}
                      className={`artillery-ordnance-card relative h-16 w-[7.4rem] shrink-0 snap-start flex-col gap-0 border px-1.5 sm:h-[4.5rem] sm:w-[8.5rem] ${selected ? 'border-viable-lo bg-viable-tint text-viable-hi' : 'border-edge bg-s0'}`}
                      onClick={() => selectWeapon(choice)}
                    >
                      <PayloadGlyph payload={choice} className="size-7 shrink-0 overflow-visible" />
                      <span className="min-w-0 max-w-full text-center">
                        <span className="block max-w-full truncate text-xs tracking-normal">{PAYLOAD_META[choice].shortLabel} {Number.isFinite(remaining) ? remaining : '∞'}</span>
                        <span className="block max-w-full truncate font-body text-xs normal-case tracking-normal text-ink-2">{PAYLOAD_META[choice].rackHint}</span>
                      </span>
                      {index < 9 && <kbd className="sr-only">{index + 1}</kbd>}
                    </Button>
                  );
                })}
                </div>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}

export function ArtillerySetup({ mode, difficulty, mapSize, world, onMode, onDifficulty, onMapSize, onWorld, onStart }: {
  mode: ArtilleryMode;
  difficulty: ArtilleryDifficulty;
  mapSize: ArtilleryMapSize;
  world: ArtilleryWorld;
  onMode: (mode: ArtilleryMode) => void;
  onDifficulty: (difficulty: ArtilleryDifficulty) => void;
  onMapSize: (size: ArtilleryMapSize) => void;
  onWorld: (world: ArtilleryWorld) => void;
  onStart: () => void;
}) {
  const modeMeta: Array<{ value: ArtilleryMode; label: string; detail: string }> = [
    { value: 'bot', label: 'Versus bot', detail: 'A full rewarded duel' },
    { value: 'local', label: 'Two players', detail: 'Pass-and-play locally' },
    { value: 'range', label: 'Practice range', detail: 'Six shots, highest damage' },
    { value: 'challenge', label: 'Ordnance trial', detail: 'Five limited rounds' },
  ];
  return (
    <section className="mx-auto grid w-full max-w-6xl gap-3 border border-edge-strong bg-s1 p-4" aria-labelledby="crater-setup-title">
      <div>
        <p className="type-micro m-0 text-ink-3">New match</p>
        <h2 id="crater-setup-title" className="type-heading mt-1 mb-2">Choose your battlefield</h2>
        <p className="m-0 max-w-3xl font-body text-body text-ink-2">Pick a world, range, and match. Each planet changes the terrain and physics. Wind stays fixed for the match.</p>
      </div>

      <div className="grid gap-3 lg:grid-cols-[1fr_1fr]">
        <fieldset className="grid gap-2 border border-edge p-3">
          <legend className="type-legend px-1">Match type</legend>
          <div className="grid grid-cols-2 gap-2">
            {modeMeta.map((choice) => (
              <Button key={choice.value} type="button" variant="ghost" aria-pressed={mode === choice.value} className={`h-auto min-h-20 flex-col items-start justify-start gap-0.5 whitespace-normal border px-2 py-2 text-left sm:min-h-14 sm:px-3 ${mode === choice.value ? 'border-viable-lo bg-viable-tint text-viable-hi' : 'border-edge bg-s0'}`} onClick={() => onMode(choice.value)}>
                <span className="text-small">{choice.label}</span>
                <span className="font-body text-small normal-case tracking-normal opacity-75">{choice.detail}</span>
              </Button>
            ))}
          </div>
          {mode === 'bot' && (
            <div className="mt-1 grid gap-1.5">
              <div className="grid grid-cols-3 gap-2" role="group" aria-label="Bot difficulty">
                {(['rookie', 'standard', 'expert'] as const).map((choice) => (
                  <Button key={choice} type="button" size="sm" variant={difficulty === choice ? 'outline' : 'ghost'} className="min-w-0 px-1 text-xs tracking-normal sm:px-4 sm:text-legend sm:tracking-legend" aria-pressed={difficulty === choice} onClick={() => onDifficulty(choice)}>{choice}</Button>
                ))}
              </div>
              <p className="m-0 font-body text-small text-ink-3">{difficulty === 'rookie' ? 'Loose first range and slow corrections.' : difficulty === 'standard' ? 'Estimates the first shot, then corrects from impact.' : 'Ballistic computer with little aim error.'}</p>
            </div>
          )}
        </fieldset>

        <fieldset className="grid gap-2 border border-edge p-3">
          <legend className="type-legend px-1">Map size</legend>
          {(['compact', 'standard', 'wide'] as const).map((choice) => (
            <Button key={choice} type="button" variant="ghost" aria-pressed={mapSize === choice} className={`min-h-12 justify-between border px-3 text-left ${mapSize === choice ? 'border-viable-lo bg-viable-tint text-viable-hi' : 'border-edge bg-s0'}`} onClick={() => onMapSize(choice)}>
              <span>{MAP_META[choice].label}</span>
              <span className="font-body text-small normal-case tracking-normal opacity-75">{MAP_META[choice].detail}</span>
            </Button>
          ))}
        </fieldset>
      </div>

      <fieldset className="grid gap-3 border border-edge p-3">
        <legend className="type-legend px-1">Planet</legend>
        <div className="grid gap-3 min-[360px]:grid-cols-2 lg:grid-cols-4">
          {(Object.keys(WORLD_META) as ArtilleryWorld[]).map((choice) => {
            const meta = WORLD_META[choice];
            return (
              <button key={choice} type="button" aria-pressed={world === choice} className={`${meta.elementClass} overflow-hidden whitespace-normal border text-left transition-colors ${world === choice ? 'border-viable-lo bg-viable-tint' : 'border-edge bg-s0 hover:border-edge-strong'}`} onClick={() => onWorld(choice)}>
                <img src={meta.image} alt="" loading="lazy" className="h-16 w-full object-cover opacity-75" />
                <span className="block p-2.5">
                  <strong className="block font-legend text-body uppercase tracking-legend text-ink">{meta.name}</strong>
                  <span className="mt-1 block font-body text-small text-ink-2">{meta.terrain}</span>
                  <span className="mt-1 block font-body text-small text-ink-3">{meta.quirk}</span>
                </span>
              </button>
            );
          })}
        </div>
      </fieldset>

      <div className="sticky bottom-2 z-20 grid items-center gap-2 border border-edge-strong bg-s1 p-2 shadow-panel sm:static sm:grid-cols-[1fr_auto] sm:gap-3 sm:border-0 sm:border-t sm:border-edge sm:bg-transparent sm:p-0 sm:pt-4 sm:shadow-none">
        <p className="m-0 truncate font-body text-small text-ink-2 sm:text-body"><strong className="text-ink">{WORLD_META[world].name}</strong> · {MAP_META[mapSize].label} · {modeMeta.find((choice) => choice.value === mode)?.label}{mode === 'bot' ? ` · ${difficulty}` : ''}</p>
        <Button type="button" size="lg" className="min-h-14 px-8 text-heading" onClick={onStart}>Start match</Button>
      </div>
    </section>
  );
}

export default function ArtilleryGamePage() {
  React.useEffect(() => {
    // The camera renders a wider SVG world than the phone viewport. Clip its
    // off-camera geometry at the document edge while the game is mounted.
    const previous = document.documentElement.style.overflowX;
    document.documentElement.style.overflowX = 'hidden';
    return () => { document.documentElement.style.overflowX = previous; };
  }, []);
  const [mode, setMode] = React.useState<ArtilleryMode>('bot');
  const [difficulty, setDifficulty] = React.useState<ArtilleryDifficulty>('standard');
  const [mapSize, setMapSize] = React.useState<ArtilleryMapSize>('standard');
  const [world, setWorld] = React.useState<ArtilleryWorld>('stonera');
  const [setupOpen, setSetupOpen] = React.useState(true);
  const [seed, setSeed] = React.useState(() => dailyArcadeSeed('artillery'));
  const [status, setStatus] = React.useState('Choose a planet, map size, and match type.');
  const startedAt = React.useRef(performance.now());
  const sessionId = React.useRef(arcadeSessionId());

  const startGame = React.useCallback(() => {
    void track('arcade_game_started', { game_id: 'artillery' });
    setSeed(practiceArcadeSeed('artillery'));
    setSetupOpen(false);
    window.requestAnimationFrame(() => window.scrollTo({ top: 0, behavior: 'auto' }));
    const briefing = mode === 'challenge'
      ? 'Five-round trial: disable the target with the limited field magazine.'
      : mode === 'range'
        ? 'Six-shot range: score as much damage as possible.'
        : mode === 'bot'
          ? `${difficulty} rival range rig.`
          : 'Two-player local duel.';
    setStatus(`${WORLD_META[world].name} · ${MAP_META[mapSize].label}. ${briefing} Drag the battlefield to aim.`);
    startedAt.current = performance.now();
    sessionId.current = arcadeSessionId();
  }, [difficulty, mapSize, mode, world]);

  const openSetup = React.useCallback(() => {
    setSetupOpen(true);
    setStatus('Choose a planet, map size, and match type.');
  }, []);

  const complete = React.useCallback(async ({ score, actions }: { score: number; actions: ArtilleryAction[] }) => {
    setStatus('Match won. Verifying the firing record…');
    const reward = await completeArcadeGame('artillery', { gameId: 'artillery', sessionId: sessionId.current, seed, difficulty, mapSize, world, actions }, { score, timeMs: performance.now() - startedAt.current });
    setStatus(`Match won. ${reward.message}`);
  }, [difficulty, mapSize, seed, world]);

  return (
    <ArcadeGameShell game={GAME} status={status} onNewGame={openSetup} aside={!setupOpen ? <span className="font-mono text-small text-ink-2">{WORLD_META[world].name} · {MAP_META[mapSize].label}</span> : undefined}>
      {setupOpen ? (
        <ArtillerySetup mode={mode} difficulty={difficulty} mapSize={mapSize} world={world} onMode={setMode} onDifficulty={setDifficulty} onMapSize={setMapSize} onWorld={setWorld} onStart={startGame} />
      ) : (
        <ArtilleryBoard
          key={`${seed}:${mode}:${difficulty}:${mapSize}:${world}`}
          seed={seed}
          mode={mode}
          difficulty={difficulty}
          mapSize={mapSize}
          world={world}
          onStatus={setStatus}
          onComplete={complete}
          onRematch={openSetup}
          onQuickRematch={startGame}
        />
      )}
    </ArcadeGameShell>
  );
}
