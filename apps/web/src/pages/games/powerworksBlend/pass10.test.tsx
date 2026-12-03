import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { moveAt } from "@xalians/rules/dungeon";
import {
  critic3Session,
  type Critic3Case,
} from "../../../../scripts/blendReview/critic3";
import {
  comparison,
  rowFacts,
  forecast,
  threatWords,
  aimGroups,
  movePrice,
} from "./view";
import PowerworksBlendPage from "./powerworksBlendPage";

function mount(name: Critic3Case) {
  return render(
    <MemoryRouter>
      <PowerworksBlendPage initialSession={critic3Session(name)} />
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

describe("critic 3 presentation corrections", () => {
  it.each([
    ["179-phone-interrupted-stale-threat", "V3", 21],
    ["053-standard-broken-charge", "V3", 24],
  ] as const)(
    "removes the canceled %s release from every payoff and threat",
    (name, id, damage) => {
      const s = critic3Session(name).run,
        enemy = s.enemies.find((u) => u.id === id)!;
      expect(enemy.canceledRelease).toBe(true);
      expect(s.orders[id].move).toBeGreaterThanOrEqual(0); // The critic's stale positive order is retained.
      const rows = comparison(s).rows;
      for (const row of rows)
        expect(rowFacts(row).payoff).not.toContain(`${damage} →`);
      for (const friend of s.team)
        expect(threatWords(forecast(s).data, id, friend.id)).not.toContain(
          `−${damage}`
        );
      const { container } = mount(name);
      expect(
        container.querySelector(`[data-release-forecast="${id}"]`)
      ).toBeNull();
      expect(container.textContent).not.toContain(`${damage} → 0`);
    }
  );
  it("uses blocked declared execution for prevention, even with a live raw move", () => {
    const s = critic3Session("005-standard-voltish-turn").run;
    const enemy = s.enemies[0];
    enemy.conditions.push({
      status: "stunned",
      group: "shock",
      remaining: 1,
      intensity: 1,
      source: "H",
      removable: [],
    });
    const rows = comparison(s).rows;
    const intent = forecast(s).data!.intents.find(
      (i) => i.actorId === enemy.id
    )!;
    expect(
      intent.outcomes.every((o) => o.recipients.every((r) => r.loss === 0))
    ).toBe(true);
    for (const row of rows.filter(
      (r) => !s.enemies.some((u) => u.id === r.recipient)
    ))
      expect(rowFacts(row).payoff).not.toContain("A ");
  });
});
