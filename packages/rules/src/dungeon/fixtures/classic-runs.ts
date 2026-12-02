// B01 baseline recorder. Hash the complete ordered data, retaining permanent values.
import { createHash } from "node:crypto";
import {
  command, createRun, legalMoves, legalTargets, resolveRound, restoreRun,
  SAVE_VERSION, type Command, type Order, type Run, type Squad,
} from "../index.ts";
import { greedyDraft, randomDraft } from "../devtools/powerworksSim.ts";
import { projectOrders } from "../value.ts";
import { condition, harm, move, status, table } from "./act-cases.ts";

export const digest = (value: unknown): string => createHash("sha256")
  .update(JSON.stringify(value, (_, v) => v === Infinity ? "$Infinity" : v))
  .digest("hex");

export function classicRuns() {
  const coverage: Record<string, number> = {};
  const runs = [1, 2, 7, 19, 42, 2718].flatMap((seed) =>
    (["starter", "random", "greedy"] as const).map((draft) => {
      const squad: Squad = draft === "starter" ? "starter"
        : draft === "random" ? randomDraft(seed) : greedyDraft(seed);
      let state = createRun(seed, squad);
      let dice = seed;
      const draw = (n: number) => {
        dice = (Math.imul(dice, 1664525) + 1013904223) >>> 0;
        return Math.floor(dice / 4294967296 * n);
      };
      const history: Command[] = [{ kind: "draft", squad }];
      const steps: { state: string; frames: string; save: string; projection: string }[] = [];
      for (let step = 0; step < 180; step++) {
        if (state.phase !== "planning" && state.phase !== "camp") break;
        let frames: unknown = [];
        let projection: unknown = null;
        if (state.phase === "camp") {
          const down = state.team.find((u) => u.hp <= 0);
          const action: Command = down && state.revival
            ? { kind: "revive", id: down.id } : { kind: "advance" };
          history.push(action);
          state = command(state, action);
        } else {
          const orders: Record<string, Order> = {};
          for (const u of state.team.filter((u) => u.hp > 0)) {
            const moves = legalMoves(u, state);
            const move = moves.length ? moves[draw(moves.length)] : -2;
            const targets = move === -2 ? state.enemies : legalTargets(state, u, move);
            orders[u.id] = { move, target: targets[draw(targets.length)].id };
          }
          projection = projectOrders(state, orders);
          const result = resolveRound(state, orders);
          for (const f of result.frames) {
            const key = f.event?.kind;
            if (key) coverage[key] = (coverage[key] ?? 0) + 1;
            if (f.event?.area) coverage.area = (coverage.area ?? 0) + 1;
          }
          history.push({ kind: "round", orders });
          frames = result.frames;
          state = result.state;
        }
        const save = JSON.stringify({ version: SAVE_VERSION, seed, history });
        // Replay every intermediate save, including camp and terminal boundaries.
        if (digest(restoreRun(save).state) !== digest(state))
          throw new Error(`Save replay diverged: ${seed}/${draft}/${step}`);
        steps.push({ state: digest(state), frames: digest(frames), save: digest(save), projection: digest(projection) });
      }
      if (state.phase === "planning" || state.phase === "camp")
        throw new Error(`Unfinished baseline: ${seed}/${draft}`);
      return { seed, draft, squad, steps, final: state.phase };
    }));
  const discrepancies = ["expiry", "sustain", "passive-signature", "refresh-merge", "dependent-harm"].map((name) => {
    const { state, actor, foe } = table();
    if (name === "expiry") actor.conditions = [condition("frightened", "attention")];
    if (name === "sustain") actor.conditions = [condition("mending", "mending", { source: foe.id, sustained: true })];
    if (name === "passive-signature") {
      foe.passives = [{ key: "reply", name: "Signature reply", signature: true, kind: "triggered",
        trigger: "harmed", effects: [harm()], cooldown: 0, conditions: [], support: "supported" }];
      foe.passiveCooldowns = [0];
    }
    if (name === "refresh-merge") {
      actor.conditions = [condition("protected", "guarding", { remaining: Infinity,
        protection: { type: "harm", mechanism: "impact", degree: "resistant" } })];
      actor.moves = [move([status("protected", "guarding", { recipient: "self",
        protection: { type: "harm", mechanism: "elemental", element: "fire", degree: "immune" } })])];
    }
    if (name === "dependent-harm") actor.moves = [move([harm({ requires: "missing" })])];
    const rounds = [];
    let s = state;
    for (let n = 0; n < 3; n++) {
      const result = resolveRound(s, { [actor.id]: { move: 0, target: foe.id } });
      rounds.push(digest(result));
      s = result.state;
    }
    return { name, rounds };
  });
  return { runs, coverage, discrepancies };
}

