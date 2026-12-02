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
  it("attaches release numbers to the release portrait and names conditional replies and aims", () => {
    const s = criticSession(41),
      own = comparison(s.run).rows.find(
        (r) => r.recipient === "Ve" && r.move === 3
      )!;
    expect(replyCauses(own).join(" ")).toMatch(
      /B replies −4 if aimed at B \(Core discharge\)/
    );
    expect(replyCauses(own, "D4")).toEqual([]);
    expect(replyCauses(own).join(" ")).not.toContain("%");
    s.run.team.find((u) => u.id === "Ve")!.hp = 1;
    expect(
      replyCauses(
        comparison(s.run).rows.find(
          (r) => r.recipient === "Ve" && r.move === 3
        )!,
        "B4"
      ).join(" ")
    ).toContain("replies −1");
    s.run.team.find((u) => u.id === "Ve")!.hp = 26;
    const { container } = mount(s);
    expect(container.querySelector("[data-reply-cause]")).toHaveTextContent(
      "B replies"
    );
    expect(
      container.querySelector('[data-release-forecast="B4"]')
    ).toHaveAccessibleName(/27 on Bioflim/);
  });
  it("has visible phone figures, readable intent targets, grouped aim chips, and connected Slow destinations", () => {
    const { container } = mount(criticSession(2, desktopReplay));
    const figures = container.querySelectorAll("[data-battle-figure]");
    expect(figures).toHaveLength(6);
    for (const f of figures) expect(f.className).not.toContain("hidden");
    expect(
      container.querySelector('[aria-label="Target Hippochamp"]')
    ).toHaveTextContent("Hippo");
    fireEvent.click(container.querySelector('[data-move="2"]')!);
    expect(container.querySelectorAll("[data-aim-chip]")).toHaveLength(4);
    expect(container.querySelectorAll("[data-slow-preview]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-slow-connector]")).toHaveLength(2);
    expect(container.querySelector("[data-slow-preview]")).toHaveTextContent(
      "?Slow"
    );
    expect(
      container.querySelectorAll("[data-repeat-badge]").length
    ).toBeGreaterThan(0);
  });
  it("explains the recoil fallback on its key and before signature exhaustion", () => {
    const { container } = mount(criticSession(6));
    expect(container.querySelector('[data-move="-1"]')).toHaveTextContent(
      "Spent: fallback"
    );
    expect(container.querySelector('[data-move="-1"]')).toHaveTextContent(
      "Self recoil 2"
    );
    cleanup();
    const fresh = mount(criticSession(2, desktopReplay));
    expect(fresh.container.querySelector('[data-move="0"]')).toHaveTextContent(
      "After use: recoil fallback"
    );
  });
  it("covers every engine condition group and Blend Haste with consistent names and a visible Guide disclosure", () => {
    const statuses = [
      ...levers.BINDING_STATUSES,
      ...Object.keys(levers.DEGRADING_STATUS_ELEMENTS),
      ...levers.GUARDING_STATUSES,
      ...levers.ATTENTION_STATUSES,
      ...levers.CONCEALMENT_STATUSES,
      ...levers.MENDING_STATUSES,
      ...levers.SHOCK_STATUSES,
      ...levers.TEMPO_STATUSES,
      ...levers.SENSES_STATUSES,
      "hasted",
    ];
    for (const status of statuses) {
      expect(effectIntro, status).toHaveProperty(status);
      expect(
        introLine(status)
          .toLowerCase()
          .startsWith(shortStatus(status).toLowerCase()),
        status
      ).toBe(true);
    }
    expect(introLine("paralyzed")).toBe(
      "Paralyzed: closing moves blocked; stationary moves work."
    );
    const { container } = mount(criticSession(56));
    expect(container.querySelector('[data-plate="H"]')).toHaveTextContent(
      "Paralyzed"
    );
    expect(container.querySelector('[data-move="1"]')).toHaveTextContent(
      "Paralyzed"
    );
    fireEvent.click(screen.getByRole("button", { name: "Guide" }));
    expect(document.querySelector("[data-timeline-key]")).toHaveTextContent(
      "conditional destination"
    );
    expect(
      screen.getByText("Effect reference").querySelector("svg")
    ).not.toBeNull();
    expect(screen.getByText("Paralyzed:")).toBeInTheDocument();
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
      /A resists Slow.*slows Maintenance crawler B/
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
