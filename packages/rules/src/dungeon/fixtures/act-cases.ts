import { createRun, type Condition, type Move, type MoveEffect, type Run, type Unit } from "../index.ts";

export const harm = (over: Partial<MoveEffect> = {}): MoveEffect => ({
  key: "harm", type: "harm", support: "harm", recipient: "target",
  likelihood: "consistent", intensity: 100, mechanism: "impact", ...over,
});
export const status = (name: string, group: Condition["group"], over: Partial<MoveEffect> = {}): MoveEffect => ({
  key: name, type: "status", support: group === "binding" ? "bind" : "status",
  recipient: "target", likelihood: "consistent", intensity: 50,
  status: name, group, opportunities: 1, removable: ["cleansing"], ...over,
});
export const move = (effects: MoveEffect[] = [harm()], over: Partial<Move> = {}): Move => ({
  key: "test", name: "Test act", signature: false, approach: "stationary",
  range: "short", preparation: "brief", recovery: "repeatable", effects, ...over,
});
export const condition = (name: string, group: Condition["group"], over: Partial<Condition> = {}): Condition => ({
  status: name, group, intensity: 50, remaining: 1, source: "source",
  removable: ["cleansing"], ...over,
});
export function table(): { state: Run; actor: Unit; foe: Unit } {
  const state = createRun(17);
  state.team = [state.team[0]];
  state.enemies = [state.enemies[0]];
  const actor = state.team[0], foe = state.enemies[0];
  for (const u of [actor, foe]) {
    u.hp = u.max = 500;
    u.conditions = [];
    u.passives = [];
    u.passiveCooldowns = [];
    u.moves = [move()];
    u.cooldowns = [0];
    u.speed = 50;
  }
  actor.speed = 100;
  state.orders = { [foe.id]: { move: 0, target: actor.id } };
  return { state, actor, foe };
}
