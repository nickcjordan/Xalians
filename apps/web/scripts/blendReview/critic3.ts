import standard from "./critic3-standard.json";
import challenge from "./critic3-challenge.json";
import {
  freshSession,
  applyCommand,
} from "../../src/pages/games/powerworksBlend/session";
import { effectIntro } from "../../src/pages/games/powerworksBlend/view";
import type { BlendCommand } from "@xalians/rules/dungeon/blend";

// Exact decision boundaries reconstructed from critic 3's recorded actions.
export const critic3Cases = {
  "005-standard-voltish-turn": ["standard", 1],
  "012-standard-vesper-repeat": ["standard", 4],
  "019-standard-guide": ["standard", 7],
  "023-standard-charge-release-choice": ["standard", 9],
  "028-standard-sector2-opening": ["standard", 13],
  "053-standard-broken-charge": ["standard", 33],
  "157-phone-short-choice": ["challenge", 6],
  "161-phone-three-enemies-dense": ["challenge", 8],
  "179-phone-interrupted-stale-threat": ["challenge", 15],
  "177-phone-short-choice": ["challenge", 14],
  "204-phone-slow-preview": ["challenge", 26],
  "206-phone-inspect-slow-outcome": ["challenge", 27],
} as const;
export type Critic3Case = keyof typeof critic3Cases;
export function critic3Session(name: Critic3Case) {
  const [pace, step] = critic3Cases[name];
  const data = pace === "standard" ? standard : challenge;
  let s = freshSession(data.seed, pace);
  for (const command of data.commands.slice(0, step))
    s = applyCommand(s, command as BlendCommand).session;
  s.seen = Object.keys(effectIntro);
  return s;
}
