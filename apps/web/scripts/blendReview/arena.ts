// Development fixtures: the approved real two/three-enemy replays and explicit seated stress cases.
import {
  advanceBlend,
  seatBlendEncounter,
  type BlendCommand,
} from "@xalians/rules/dungeon/blend";
import { readCard } from "../../../../packages/rules/src/dungeon/reading";
import { MACHINE_HP_FACTOR } from "../../../../packages/rules/src/dungeon/levers";
import cards from "../../../../packages/rules/src/dungeon/cards.json";
import {
  freshSession,
  applyCommand,
} from "../../src/pages/games/powerworksBlend/session";
import { effectIntro } from "../../src/pages/games/powerworksBlend/view";
import replay from "./arena-replay.json";

export function arenaSession(name: string) {
  const recorded = name === "three" ? replay.three : replay.two;
  let s = freshSession(recorded.seed);
  for (const c of recorded.commands)
    s = applyCommand(s, c as BlendCommand).session;
  if (name === "self") s = freshSession(1);
  if (
    ["one", "four", "ally", "twins", "fallback"].includes(name) ||
    name.startsWith("four-")
  ) {
    const machine = (species: keyof typeof cards.templates, id: string) => {
      const card = cards.templates[species];
      return readCard(
        card as Parameters<typeof readCard>[0],
        species,
        id,
        species[0].toUpperCase() + species.slice(1),
        Math.round(card.hp * MACHINE_HP_FACTOR),
        { blendTempo: true }
      );
    };
    const base = freshSession(1);
    base.run.enemies =
      name === "one"
        ? [machine("guardian", "B4")]
        : [
            machine("crawler", "M4"),
            name === "twins"
              ? machine("crawler", "M5")
              : machine("drone", "D2"),
            machine("shield", "S2"),
            machine("discharge", "V3"),
          ];
    if (name === "ally")
      base.run.team
        .find((u) => u.id === "B")!
        .conditions.push(
          structuredClone(
            replay.coolingCondition
          ) as (typeof base.run.team)[number]["conditions"][number]
        );
    base.run = advanceBlend(seatBlendEncounter(base.run)).state;
    for (let i = 0; i < 8 && base.run.active?.actorId !== "H"; i++) {
      const r = applyCommand(base, {
        kind: "act",
        opportunity: base.run.active!.opportunity,
        order: null,
      });
      Object.assign(base, r.session);
    }
    s = base;
    if (name === "four-defeat") s.run.enemies[0].hp = 6;
    if (name.startsWith("four-") && name !== "four-defeat") {
      const target = name === "four-slow-B" ? "B" : name.slice(5);
      if (name === "four-slow-B")
        s = applyCommand(s, {
          kind: "act",
          opportunity: s.run.active!.opportunity,
          order: { move: 2, target: "D2" },
        }).session;
      for (let i = 0; i < 20 && s.run.active?.actorId !== target; i++) {
        s = applyCommand(s, {
          kind: "act",
          opportunity: s.run.active!.opportunity,
          order: null,
        }).session;
      }
      if (s.run.active?.actorId !== target)
        throw Error(`Review actor ${target} not reached`);
    }
  }
  // Exhausted Cannon leaves the engine's existing recoil fallback available.
  if (name === "fallback")
    s.run.team.find((u) => u.id === "H")!.cooldowns[0] = 1;
  s.seen = Object.keys(effectIntro);
  return s;
}
