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
  if (["one", "four", "ally"].includes(name)) {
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
            machine("drone", "D2"),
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
  }
  s.seen = Object.keys(effectIntro);
  return s;
}
