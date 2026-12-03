import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import type { BlendCommand } from "@xalians/rules/dungeon/blend";
import { moveAt } from "@xalians/rules/dungeon";
import * as levers from "../../../../../../packages/rules/src/dungeon/levers";
import replay from "../../../../scripts/blendReview/critic2-mobile-replay.json";
import desktopReplay from "../../../../scripts/blendReview/critic2-replay.json";
import { freshSession, applyCommand, type Session } from "./session";
import {
  comparison,
  effectIntro,
  forecast,
  intentWords,
  introLine,
  replyCauses,
  rollWords,
  squadOrder,
  shortStatus,
} from "./view";
import { paceFrames } from "./playback";
import PowerworksBlendPage from "./powerworksBlendPage";

export function criticSession(step: number, data = replay) {
  let s = freshSession(data.seed);
  for (const c of data.commands.slice(0, step))
    s = applyCommand(s, c as BlendCommand).session;
  s.seen = Object.keys(effectIntro);
  return s;
}
function mount(s: Session) {
  return render(
    <MemoryRouter>
      <PowerworksBlendPage initialSession={s} />
    </MemoryRouter>
  );
}
beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("innerWidth", 844);
  vi.stubGlobal("innerHeight", 390);
  vi.stubGlobal("matchMedia", () => ({
    matches: true,
    addEventListener() {},
    removeEventListener() {},
  }));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("critic 2 presentation regressions", () => {
  it("names preparation, actual release threat, interruption, and blocked intent without a bare zero", () => {
    const s = criticSession(36).run,
      u = s.enemies.find((u) => u.id === "V3")!;
    const data = forecast(s).data;
    expect(intentWords(s, u, data)).toMatch(
      /Preparing Rush.*no hit now; releases 24 on Vespersyn/
    );
    u.charge = moveAt(u, s.orders[u.id].move).key;
    expect(intentWords(s, u)).toMatch(/Release Rush.*24 on Vespersyn/);
    u.canceledRelease = true;
    expect(intentWords(s, u)).toBe("Release interrupted");
    delete u.canceledRelease;
    s.orders[u.id].move = -2;
    expect(intentWords(s, u)).toBe("Release interrupted");
    const base = freshSession().run,
      enemy = base.enemies[0],
      declared = forecast(base).data!;
    const intent = declared.intents.find((i) => i.actorId === enemy.id)!;
    for (const o of intent.outcomes)
      o.frames.push({
        team: base.team,
        enemies: base.enemies,
        time: base.time,
        text: "",
        event: { kind: "blocked", actorId: enemy.id, status: "paralyzed" },
      });
    expect(intentWords(base, enemy, declared)).toContain("blocked: Paralyzed");
  });
  it("keeps each mixed area outcome and its roll associated with its recipient", () => {
    const s = criticSession(2, desktopReplay);
    const result = applyCommand(s, {
      kind: "act",
      opportunity: s.run.active!.opportunity,
      order: { move: 2, target: "M1" },
    });
    const frames = paceFrames(s.run, result.frames).frames;
    const mixed = frames.find(
      (f) => f.events.filter((e) => e.roll).length > 1
    )!;
    expect(mixed.impactText).toMatch(
      /Crawler M1 resists Slow.*slows Crawler M2/
    );
    expect(mixed.impactText).not.toContain("failed");
    const rolls = mixed.events.filter((f) => f.roll).map(rollWords);
    expect(rolls).toEqual(
      expect.arrayContaining([
        expect.stringMatching(/^A: Slow.*Roll.*resisted/),
        expect.stringMatching(/^B: Slow.*Roll.*landed/),
      ])
    );
  });
  it("keeps squad screen order through every sector, casualties, and camp while leaving targeting arrays intact", () => {
    let s = freshSession(desktopReplay.seed);
    const sectors = new Set<number>();
    for (const c of desktopReplay.commands) {
      const before = s.run.team.map((u) => u.id);
      expect(squadOrder(s.run).map((u) => u.id)).toEqual([
        "Vo",
        "Ve",
        "H",
        "B",
      ]);
      expect(s.run.team.map((u) => u.id)).toEqual(before);
      sectors.add(s.run.room);
      s = applyCommand(s, c as BlendCommand).session;
    }
    expect(sectors.size).toBe(4);
  });
});
