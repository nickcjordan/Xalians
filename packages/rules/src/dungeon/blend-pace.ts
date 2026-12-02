/** Run-length tuning shared by the live blend and length experiments. */
import { command, type Run } from "./index.ts";
import { RECOVERY_STATION_HP } from "./levers.ts";

export const BLEND_PACES = ["standard", "challenge", "quick"] as const;
export type BlendPace = (typeof BLEND_PACES)[number];
export type BlendConfig = { pace?: BlendPace };
export type BlendTuning = {
  hp?: number; enemyHP?: number; enemyDamage?: number;
  repeatSignatures?: readonly string[]; reliableBind?: boolean;
};
export const BLEND_PACE_SETTINGS: Readonly<Record<BlendPace, BlendTuning>> = {
  standard: {},
  challenge: { hp: 0.5, enemyDamage: 1.35, repeatSignatures: ["vespersyn"], reliableBind: true },
  quick: { hp: 0.49, enemyHP: 0.96, enemyDamage: 1.25, repeatSignatures: ["hippochamp"], reliableBind: true },
};
export const isBlendPace = (value: unknown): value is BlendPace =>
  BLEND_PACES.some(pace => pace === value);

/** Apply once, before seating. Existing squad health and moves carry between sectors. */
export function applyBlendTuning(s: Run, tuning: BlendTuning, includeTeam: boolean): Run {
  for (const u of includeTeam ? [...s.team, ...s.enemies] : s.enemies) {
    const scale = (tuning.hp ?? 1) * (u.enemy ? tuning.enemyHP ?? 1 : 1);
    // Whole numbers only: a halved 71 shows 36, never 35.5.
    u.hp = Math.round(u.hp * scale); u.max = Math.round(u.max * scale);
    for (const m of [...u.moves, ...u.passives]) {
      if (!u.enemy && tuning.repeatSignatures?.includes(u.species)) m.signature = false;
      for (const e of m.effects) {
        if (tuning.reliableBind && !u.enemy && u.species === "voltish" && m === u.moves[1] && e.support === "bind")
          e.likelihood = "likely";
        if (u.enemy && (e.support === "harm" || e.support === "displace"))
          e.intensity *= tuning.enemyDamage ?? 1;
      }
    }
  }
  return s;
}
/** The station's proportional heal, shared with experimental fixtures. */
export function applyBlendRecovery(previous: Run, next: Run, tuning: BlendTuning): void {
  if (next.room !== 3 || tuning.hp === undefined || tuning.hp === 1) return;
  const recovery = Math.round(RECOVERY_STATION_HP * tuning.hp);
  for (const u of next.team) {
    const before = previous.team.find(t => t.id === u.id)!;
    if (before.hp > 0) u.hp = Math.min(u.max, before.hp + recovery);
  }
  next.log = next.log.map((line, index) => index >= previous.log.length && line.startsWith("Recovery station:")
    ? `Recovery station: +${recovery} HP to standing squad members.` : line);
}

/** Also used by the recovery preview, before any opening battle actions. */
export function advanceBlendBattle(previous: Run & BlendConfig, includeTeam = false): Run & BlendConfig {
  const pace = previous.pace ?? "standard";
  const next = command(previous, { kind: "advance" }) as Run & BlendConfig;
  if (pace === "standard") return next;
  if (!includeTeam) applyBlendRecovery(previous, next, BLEND_PACE_SETTINGS[pace]);
  return applyBlendTuning(next, BLEND_PACE_SETTINGS[pace], includeTeam);
}
