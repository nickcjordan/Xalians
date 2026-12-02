import { displayHP } from "./view";
import { describe, expect, it } from "vitest";
import {
  createBlendRun,
  blendCommand,
  greedyBlendPolicy,
} from "@xalians/rules/dungeon/blend";
import {
  comparison,
  timeline,
  allUnits,
  rowFacts,
  effectWords,
  frameWords,
  playbackActor,
  statusMark,
} from "./view";

describe("blend comparison surface", () => {
  it('distinguishes an empty clear from a landed or failed condition',()=>{
    const s=createBlendRun(1), f={team:s.team,enemies:s.enemies,time:s.time,text:''};
    expect(statusMark({...f,event:{kind:'removed'}})).toBe('No change');
    expect(statusMark({...f,event:{kind:'resisted',status:'corroding'}})).toBe('Corrosion resisted');
    expect(statusMark({...f,event:{kind:'status',status:'corroding'}})).toBe('corroding');
  });
  it("describes capped health loss and identifies a tick owner", () => {
    const before = createBlendRun(1);
    before.enemies[0].hp = 1;
    const frame = {
      team: structuredClone(before.team),
      enemies: structuredClone(before.enemies),
      time: before.time,
      text: "Raw harm 6.",
      event: {
        kind: "hit" as const,
        actorId: before.active!.actorId,
        targetId: before.enemies[0].id,
        amount: 6,
        moveName: "Strike",
      },
    };
    frame.enemies[0].hp = 0;
    expect(frameWords(before, frame)).toContain("loses 1 health. Knocked out.");
    expect(
      playbackActor({
        ...frame,
        event: {
          kind: "tick",
          targetId: before.team[0].id,
          group: "mending",
          amount: 2,
        },
      })
    ).toBe(before.team[0].id);
  });
  it("labels pending harm unknown when another companion decision intervenes", () => {
    const s = createBlendRun(1),
      slot = s.slots.find((x) => s.team.some((u) => u.id === x.actorId))!;
    allUnits(s).find((u) => u.id === s.active!.actorId)!.moves[0].preparation =
      "brief";
    slot.due = s.time + 0.01;
    const row = comparison(s).rows.find(
      (r) => r.recipient === s.enemies[0].id && r.move === 0
    )!;
    expect(rowFacts(row).label).toContain("? later");
  });
  it("maps every authored move/aim cell to its recipient row, without consuming live RNG", () => {
    const s = createBlendRun(1),
      before = structuredClone(s),
      model = comparison(s);
    expect(model.cells).toHaveLength(allUnits(s).length * 4);
    for (const c of model.cells) {
      const row = model.rows.find(
        (r) => r.recipient === c.target && r.move === c.move
      )!;
      expect(row.cells).toContain(c);
    }
    for (const u of allUnits(s))
      expect(
        model.rows.filter((r) => r.recipient === u.id).map((r) => r.move)
      ).toEqual([0, 1, 2, 3]);
    expect(s).toEqual(before);
  });
  it("maps the legal desperate strike into a fifth result row", () => {
    const s = createBlendRun(1),
      actor = allUnits(s).find((u) => u.id === s.active!.actorId)!;
    actor.cooldowns = actor.moves.map(() => 9);
    actor.signatureSpent = true;
    const model = comparison(s);
    for (const c of model.cells.filter((c) => c.move === -1))
      expect(
        model.rows.find((r) => r.recipient === c.target && r.move === -1)?.cells
      ).toContain(c);
    expect(model.rows.filter((r) => r.move === -1)).toHaveLength(
      allUnits(s).length
    );
  });
  it("preserves distinct edge and center aim vectors for an area move", () => {
    let s = createBlendRun(1);
    while (
      !(
        s.room === 1 &&
        s.team.find((u) => u.id === s.active?.actorId)?.species === "hippochamp"
      )
    )
      s = blendCommand(
        s,
        s.phase === "camp"
          ? { kind: "continue" }
          : {
              kind: "act",
              opportunity: s.active!.opportunity,
              order: greedyBlendPolicy(s),
            }
      ).state;
    const model = comparison(s),
      actor = allUnits(s).find((u) => u.id === s.active!.actorId)!;
    const move = actor.moves.findIndex(
      (m) => !!m.area && m.effects.some((e) => e.status === "slowed")
    );
    const changes = (target: string) =>
      model.cells
        .find((c) => c.move === move && c.target === target)!
        .projection!.branches.flatMap((b) =>
          b.recipients
            .filter((r) => r.loss || r.added.some((c) => c.status === "slowed"))
            .map((r) => r.id)
        );
    expect(new Set(changes(s.enemies[1].id)).size).toBe(3);
    expect(new Set(changes(s.enemies[0].id)).size).toBe(2);
    expect(
      model.rows.find(
        (r) => r.move === move && r.recipient === s.enemies[0].id
      )!.area
    ).toBe(true);
  });
  it("shows guaranteed exact health loss and effective status odds in the unselected grid", () => {
    const s = createBlendRun(1),
      model = comparison(s),
      enemy = s.enemies[0];
    expect(
      rowFacts(
        model.rows.find((r) => r.recipient === enemy.id && r.move === 0)!
      )
    ).toMatchObject({ label: "−6" });
    expect(
      rowFacts(
        model.rows.find((r) => r.recipient === enemy.id && r.move === 2)!
      )
        .effects.map(effectWords)
        .join(" ")
    ).toContain("40% 1 turn");
  });
  it.each([844, 1280])(
    "keeps portraits apart and ghosts every repeat at width %s",
    (width) => {
      const s = createBlendRun(1),
        slots = timeline(s, width);
      expect(slots.filter((x) => !x.ghost)).toHaveLength(allUnits(s).length);
      expect(slots.filter((x) => x.ghost)).toHaveLength(allUnits(s).length);
      for (let i = 1; i < slots.length; i++)
        expect(slots[i].x - slots[i - 1].x).toBeGreaterThanOrEqual(38);
      expect(slots.at(-1)!.x + 32).toBeLessThanOrEqual(width);
    }
  );
  it("removes a knocked-out actor and its repeat from the timeline", () => {
    const s = createBlendRun(1);
    s.enemies[0].hp = 0;
    expect(timeline(s, 844).some((x) => x.id === s.enemies[0].id)).toBe(false);
  });
});

it("displays fractional pace health without floating point tails", () => {
  expect(displayHP(6.5855999999999995)).toBe(6.5856);
  expect(displayHP(31.849999999999998)).toBe(31.85);
  expect(displayHP(14)).toBe(14);
});
