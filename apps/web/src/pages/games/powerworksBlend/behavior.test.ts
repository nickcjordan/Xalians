import { describe, expect, it } from "vitest";
import {
  createBlendRun,
  blendCommand,
  greedyBlendPolicy,
} from "@xalians/rules/dungeon/blend";
import { criticSectorOne } from "../../../../../../packages/rules/src/dungeon/fixtures/blend-critic";
import {
  comparison,
  rowFacts,
  tacticalPayoff,
  recoveryAmounts,
  allUnits,
} from "./view";
import { damagePreview, moveAt } from "@xalians/rules/dungeon";
import { paceFrames } from "./playback";
import {
  harm,
  move,
  status,
  table,
} from "../../../../../../packages/rules/src/dungeon/fixtures/act-cases";
import { advanceBlend, seatBlendEncounter } from "@xalians/rules/dungeon/blend";
import { freshSession, applyCommand } from "./session";

describe("cold critic decision and playback regressions", () => {
  it("preserves a harmful reply status while suppressing unrelated enemy intent effects", () => {
    const f = table();
    f.actor.moves = [
      move([harm({ intensity: 30 })], { preparation: "immediate" }),
    ];
    f.foe.passives = [
      {
        key: "reply",
        name: "Reply",
        kind: "triggered",
        trigger: "harmed",
        signature: false,
        cooldown: 0,
        conditions: [],
        support: "supported",
        effects: [
          status("poisoned", "degrading", { statusElement: "chemical" }),
        ],
      },
    ];
    f.foe.passiveCooldowns = [0];
    const s = advanceBlend(seatBlendEncounter(f.state)).state;
    const own = comparison(s).rows.find(
      (r) => r.recipient === f.actor.id && r.move === 0
    )!;
    expect(
      rowFacts(own).effects.some((e) => e.effect.status === "poisoned")
    ).toBe(true);
  });
  it("shows unchanged incoming threats once, with only the chosen move in squad result rows", () => {
    const model = comparison(criticSectorOne());
    for (const r of model.rows.filter((r) =>
      ["H", "Vo", "Ve"].includes(r.recipient)
    )) {
      expect(rowFacts(r).label).toBe("–");
      expect(rowFacts(r).effects).toEqual([]);
    }
    const own = model.rows.filter((r) => r.recipient === "B");
    expect(rowFacts(own.find((r) => r.move === 1)!).label).toBe("+2");
    for (const r of own.filter((r) => r.move !== 1))
      expect(rowFacts(r).label).toBe("–");
  }, 15000);
  it("shows Fear payoff on the enemy and affected companion row", () => {
    const s = createBlendRun(1),
      enemy = s.enemies[0],
      victim = allUnits(s).find((u) => u.id === s.orders[enemy.id].target)!;
    const before = damagePreview(
      enemy,
      moveAt(enemy, s.orders[enemy.id].move),
      victim
    );
    const model = comparison(s),
      row = model.rows.find((r) => r.move === 2 && r.recipient === enemy.id)!;
    expect(tacticalPayoff(row)).toContain(
      `hit ${before} → ${Math.floor(before / 2)} if it lands`
    );
    expect(
      rowFacts(
        model.rows.find((r) => r.move === 2 && r.recipient === victim.id)!
      ).payoff
    ).toContain("if Fear lands");
  });
  it("includes the fallback actor recoil carried in the foe hit frame", () => {
    const s = createBlendRun(1),
      u = allUnits(s).find((u) => u.id === s.active!.actorId)!;
    u.cooldowns = u.moves.map(() => 9);
    u.signatureSpent = true;
    expect(
      rowFacts(
        comparison(s).rows.find((r) => r.move === -1 && r.recipient === u.id)!
      ).label
    ).toBe("−2");
  });
  it("explains an available zero-damage signature and keeps its element visible", () => {
    const first = createBlendRun(1),
      s = blendCommand(first, {
        kind: "act",
        opportunity: first.active!.opportunity,
        order: null,
      }).state;
    const row = comparison(s).rows.find(
      (r) => r.move === 0 && r.recipient === s.enemies[0].id
    )!;
    expect(rowFacts(row)).toMatchObject({
      label: "0",
      zeroReason: "matchup",
      element: "electric",
    });
    expect(row.cells.some((c) => c.legal)).toBe(true);
    expect(s.team.find((u) => u.id === s.active!.actorId)!.signatureSpent).toBe(
      false
    );
  });
  it("puts recovery at the sector-3 to sector-4 transition and matches the engine amounts", () => {
    let session = freshSession(1),
      seen = 0;
    while (session.run.phase === "planning" || session.run.phase === "camp") {
      const s = session.run;
      if (s.phase === "camp") {
        const recovery = recoveryAmounts(s);
        expect(recovery.length > 0).toBe(s.room === 2);
        const next = applyCommand(session, { kind: "continue" });
        if (recovery.length) {
          seen++;
          for (const row of recovery) {
            expect(row.amount).toBe(
              Math.min(
                10,
                Math.max(
                  0,
                  s.team.find((u) => u.id === row.id)!.max - row.before
                )
              ) * (row.before > 0 ? 1 : 0)
            );
            expect(
              next.session.record.some((r) =>
                r.text.includes(`${row.name} +${row.amount}`)
              )
            ).toBe(true);
          }
        }
        session = next.session;
      } else
        session = applyCommand(session, {
          kind: "act",
          opportunity: s.active!.opportunity,
          order: greedyBlendPolicy(s),
        }).session;
    }
    expect(seen).toBe(1);
  });
  it("groups simultaneous area results and keeps routine rolls and ticks out of full beats", () => {
    const s = createBlendRun(1),
      base = {
        team: structuredClone(s.team),
        enemies: structuredClone(s.enemies),
        time: s.time,
        text: "",
      };
    const a = structuredClone(base);
    a.enemies[0].hp -= 2;
    const b = structuredClone(a);
    b.enemies[1].hp -= 3;
    const raw = [
      {
        ...a,
        event: {
          kind: "hit" as const,
          actorId: "Ve",
          targetId: "M1",
          moveName: "Area",
          amount: 2,
        },
      },
      {
        ...b,
        event: {
          kind: "hit" as const,
          actorId: "Ve",
          targetId: "M2",
          moveName: "Area",
          amount: 3,
        },
      },
      {
        ...b,
        event: {
          kind: "resisted" as const,
          actorId: "Ve",
          targetId: "M2",
          status: "stunned",
        },
      },
    ];
    const paced = paceFrames(s, raw);
    expect(paced.frames).toHaveLength(1);
    expect(paced.frames[0].enemies.map((u) => u.hp)).toEqual(
      b.enemies.map((u) => u.hp)
    );
    expect(paced.frames[0].impactText).toContain("loses 2 health");
    expect(paced.frames[0].impactText).toContain("loses 3 health");
    expect(paced.frames[0].anticipationText).not.toMatch(/loses|landed|failed/);
    expect(paced.frames[0].impactText).toContain("resists Stun");
  });
});
