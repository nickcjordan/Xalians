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
    "161-phone-three-enemies-dense",
    "179-phone-interrupted-stale-threat",
    "204-phone-slow-preview",
  ] as const)("places each phone figure in its own header in %s", (name) => {
    const { container } = mount(name);
    expect(container.querySelector('[data-lane="figures"]')).toBeNull();
    const plates = container.querySelectorAll("[data-plate]");
    expect(plates.length).toBeGreaterThanOrEqual(6);
    expect(container.querySelectorAll("[data-battle-figure]")).toHaveLength(
      plates.length
    );
    for (const plate of plates) {
      const portrait = plate.querySelector(
        "[data-plate-header] [data-plate-portrait]"
      );
      expect(portrait).toHaveAttribute(
        "data-battle-figure",
        plate.getAttribute("data-plate")
      );
      expect(portrait).toHaveClass("h-8", "w-8");
    }
    for (const label of container.querySelectorAll("[data-result-label]")) {
      expect(label).toHaveClass("font-legend");
      expect(label).not.toHaveClass("font-data");
    }
  });
  it("keeps desktop standing figures outside the plates", () => {
    vi.stubGlobal("innerWidth", 1280);
    vi.stubGlobal("innerHeight", 720);
    const { container } = mount("161-phone-three-enemies-dense");
    expect(container.querySelectorAll("[data-plate-portrait]")).toHaveLength(0);
    expect(
      container.querySelectorAll("[data-battle-figure]").length
    ).toBeGreaterThanOrEqual(6);
    expect(
      container.querySelector("[data-plate] [data-battle-figure]")
    ).toBeNull();
  });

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
  it("maps each aim to its whole recipient group and preserves alternatives while previewing", () => {
    const s = critic3Session("157-phone-short-choice").run;
    const cells = comparison(s).cells.filter((c) => c.move === 2);
    const groups = aimGroups(s, cells);
    expect(groups.map((g) => g.recipients)).toEqual([
      ["S2", "D2"],
      ["D2", "M3"],
      ["M3"],
    ]);
    const { container } = mount("157-phone-short-choice");
    const chips = container.querySelectorAll("[data-aim-chip]");
    expect(chips).toHaveLength(3);
    expect(chips[0]).toHaveAccessibleName("Aim A: reaches A and B");
    fireEvent.click(chips[0]);
    expect(chips[0]).toHaveAttribute("aria-pressed", "true");
    expect(container.querySelectorAll("[data-aim-chip]")).toHaveLength(3);
    expect(container.querySelector('[data-result="D2-2"]')).toHaveClass(
      "bg-viable-tint"
    );
    expect(container.querySelector('[data-result="M3-2"]')).not.toHaveClass(
      "bg-viable-tint"
    );
    const before = container.querySelector('[data-result="D2-0"]')!.textContent;
    fireEvent.click(container.querySelector('[data-move="1"]')!);
    expect(container.querySelector('[data-result="D2-0"]')).toHaveTextContent(
      before!
    );
  });
  it("ties self healing to its exact aims with no invented odds", () => {
    const s = critic3Session("161-phone-three-enemies-dense").run;
    const row = comparison(s).rows.find(
      (r) => r.recipient === "B" && r.move === 1
    )!;
    expect(rowFacts(row).label).toBe("aim A/C: +2; aim B: 0");
    expect(rowFacts(row).label).not.toContain("%");
    expect(rowFacts(row, "D2").label).toBe("aim B: 0");
    const { container } = mount("161-phone-three-enemies-dense");
    fireEvent.click(container.querySelector('[data-move="1"]')!);
    fireEvent.mouseEnter(container.querySelector('[data-plate="D2"]')!);
    expect(container.querySelector('[data-result="B-1"]')).toHaveTextContent(
      "aim B: 0"
    );
    fireEvent.click(container.querySelector('[data-move="2"]')!);
    expect(container.querySelector('[data-result="B-0"]')).toHaveClass(
      "bg-viable-tint"
    );
    expect(container.querySelector('[data-result="B-0"]')).toHaveAccessibleName(
      /Move 1 and 3:/
    );
    fireEvent.click(screen.getByRole("button", { name: "Guide" }));
    expect(screen.getByText("Aim B → A+B+C")).toBeVisible();
    expect(screen.getByText(/means healing depends/)).toBeVisible();
  });
  it.each([
    [844, 390],
    [1280, 720],
  ])("names every committed act at %sx%s", (width, height) => {
    vi.stubGlobal("innerWidth", width);
    vi.stubGlobal("innerHeight", height);
    const s = critic3Session("028-standard-sector2-opening").run;
    const { container } = mount("028-standard-sector2-opening");
    for (const enemy of s.enemies) {
      const label = container.querySelector(
        `[data-committed-act="${enemy.id}"]`
      )!;
      expect(label).toBeVisible();
      expect(label.textContent).toMatch(/Strike|Beam|Ram/);
      expect(label.textContent).toContain("→");
    }
  });
  it("keeps a strong Slow origin, connector and named conditional destination", () => {
    const { container } = mount("204-phone-slow-preview");
    fireEvent.click(container.querySelector('[data-move="2"]')!);
    expect(container.querySelector("[data-slow-old-position]")).toHaveClass(
      "border-2",
      "border-dashed"
    );
    expect(container.querySelector("[data-slow-connector]")).toHaveClass(
      "border-b-4"
    );
    expect(container.querySelector("[data-slow-label]")).toHaveTextContent(
      "B Slow, if it lands"
    );
    fireEvent.click(container.querySelector('[data-plate="B4"]')!);
    expect(container.querySelector("[data-last-rail-cause]")).toHaveTextContent(
      "B delayed by Slow"
    );
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(container.querySelector("[data-last-rail-cause]")).toBeNull();
  });
  it("clears the previous run's causal acknowledgment when restarting", () => {
    const { container } = mount("204-phone-slow-preview");
    fireEvent.click(container.querySelector('[data-move="2"]')!);
    fireEvent.click(container.querySelector('[data-plate="B4"]')!);
    expect(container.querySelector("[data-last-rail-cause]")).toHaveTextContent(
      "B delayed by Slow"
    );
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Restart" }));
    fireEvent.click(screen.getByRole("button", { name: "Restart run" }));
    expect(container.querySelector("[data-last-rail-cause]")).toBeNull();
  });
  it("visibly distinguishes a hypothetical cancellation and keeps down figures gray", () => {
    const { container } = mount("204-phone-slow-preview");
    expect(container.querySelector('[data-battle-figure="M5"]')).toHaveClass(
      "grayscale"
    );
    cleanup();
    const before = mount("177-phone-short-choice");
    fireEvent.click(before.container.querySelector('[data-move="3"]')!);
    expect(
      before.container.querySelector("[data-cancel-cause]")
    ).toHaveTextContent("Repelling Lash cancels release, if it lands");
    expect(before.container.querySelector("[data-cancel-preview]")).toHaveClass(
      "border-dashed"
    );
  });
  it("keeps healing and every reply cost explicit in the dense post-Slow decision", () => {
    const { container } = mount("206-phone-inspect-slow-outcome");
    expect(container.querySelector('[data-result="B-0"]')).toHaveAccessibleName(
      /Move 1 and 3:/
    );
    expect(container.querySelector('[data-result="B-1"]')).toHaveTextContent(
      "+2"
    );
    expect(container.querySelector('[data-result="B-1"]')).toHaveTextContent(
      "B replies −6 on aim B"
    );
  });
  it("states charge lock, recovery and reveal before committing and while locked", () => {
    const s = critic3Session("005-standard-voltish-turn").run;
    const price = movePrice(s.team.find((u) => u.id === "Vo")!.moves[3]);
    const { container } = mount("005-standard-voltish-turn");
    for (const text of price)
      expect(container.querySelector('[data-move="3"]')).toHaveTextContent(
        text
      );
    expect(price.join("; ")).toContain("Locks other keys till release");
    expect(
      container.querySelector('[data-move="3"]')
    ).toHaveAccessibleDescription(
      /0 now; release next own turn.*Locks other keys till release.*rests 1 own turn.*Reveals concealment/
    );
    expect(price.join("; ")).toContain("Then rests 1 own turn");
    expect(container.querySelector('[data-move="2"]')).toHaveTextContent(
      "rests 1 own turn"
    );
    cleanup();
    const released = mount("023-standard-charge-release-choice");
    expect(
      released.container.querySelector('[data-move="3"]')
    ).toHaveTextContent("Release now");
    expect(
      released.container.querySelector('[data-move="3"]')
    ).not.toHaveTextContent("0 now");
    for (const text of price.slice(1))
      expect(
        released.container.querySelector('[data-move="3"]')
      ).toHaveTextContent(text);
    cleanup();
    const rested = mount("012-standard-vesper-repeat");
    expect(rested.container.querySelector('[data-move="0"]')).toHaveTextContent(
      "rests 1 own turn"
    );
    cleanup();
    const fallback = mount("204-phone-slow-preview");
    expect(
      fallback.container.querySelector('[data-move="-1"]')
    ).toHaveTextContent(movePrice(moveAt(s.team[0], -1)).join(""));
  });
});
