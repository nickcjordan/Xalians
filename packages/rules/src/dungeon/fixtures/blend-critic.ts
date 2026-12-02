import { blendCommand, createBlendRun } from "../blend.ts";
import { condition } from "./act-cases.ts";
import { openActWindow } from "../index.ts";

/** Reconstruct the critic's documented sector-1 decision, not its unavailable
 * browser save. HP, live conditions and committed recipients are transcribed
 * from supplement-outcome-limit-phone.png and supplement-overflow-state.txt.
 * Reach the same open Bioflim window using ordinary commands first. Projection
 * enumerates categorical choices, so the hidden random cursor is immaterial.
 */
export function criticSectorOne() {
  let s = createBlendRun(1);
  for (const order of [
    { move: 0, target: "M1" },
    { move: 2, target: "M2" },
    null,
  ])
    s = blendCommand(s, {
      kind: "act",
      opportunity: s.active!.opportunity,
      order,
    }).state;
  const health: Record<string, number> = {
    Vo: 38,
    Ve: 19,
    H: 46,
    B: 53,
    M1: 8,
    M2: 9,
  };
  for (const u of [...s.team, ...s.enemies]) {
    u.hp = health[u.id];
    u.conditions = u.conditions.filter((c) => c.remaining === Infinity);
    if (u.id === "Vo" || u.id === "B")
      u.conditions.push(
        condition("corroding", "degrading", {
          remaining: 1,
          intensity: 50,
          element: "chemical",
          source: u.id === "Vo" ? "M1" : "M2",
        })
      );
  }
  s.orders.M1 = { move: 0, target: "H" };
  s.orders.M2 = { move: 0, target: "B" };
  // Both crawlers are immediately after Bioflim on the recorded rail and act
  // inside its brief preparation, before the Acid Slime transaction closes.
  for (const [i, id] of ["M1", "M2"].entries()) {
    s.slots = s.slots.filter((x) => x.actorId !== id);
    const { window } = openActWindow(s, id, {
      expiryAtClose: true,
      liveSourceSustain: true,
      passiveSignatures: true,
      canceledRelease: true,
      recoveryAtOpen: true,
      elapsedTime: s.time,
    });
    s.preparing.push({
      actorId: id,
      opportunity: s.nextOpportunity++,
      window,
      order: s.orders[id],
      due: s.time + 0.01 * (i + 1),
    });
  }
  return s;
}
