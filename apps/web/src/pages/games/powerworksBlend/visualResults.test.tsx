import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksBlendPage from "./powerworksBlendPage";
import { arenaSession } from "../../../../scripts/blendReview/arena";
import { comparison } from "./view";
import { arenaResult } from "./arena";
import { visualResultsEnabled } from "./visualResults";

beforeEach(() => {
  localStorage.clear();
  window.history.replaceState({}, "", "/powerworks/blend?results=visual");
  vi.stubGlobal("innerWidth", 1440);
  vi.stubGlobal("innerHeight", 900);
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
const mount = (name = "four") =>
  render(
    <MemoryRouter>
      <PowerworksBlendPage initialSession={arenaSession(name)} />
    </MemoryRouter>
  );

it("keeps the default comparison and unknown flags unchanged", () => {
  for (const query of ["", "?results=text", "?results=VISUAL"]) {
    window.history.replaceState({}, "", `/powerworks/blend${query}`);
    expect(visualResultsEnabled()).toBe(false);
    const { container, unmount } = mount();
    expect(container.querySelector("[data-result-health]")).toBeNull();
    expect(container.querySelector('[data-result="0-M4"]')).toHaveTextContent(
      "8 HP loss"
    );
    unmount();
  }
});

it("projects each damage cell and the focused arena plate from the engine", () => {
  const s = arenaSession("four"),
    { container } = mount();
  for (const target of s.run.enemies) {
    const cell = comparison(s.run, false).cells.find(
      (c) => c.move === 0 && c.target === target.id
    )!;
    const result = arenaResult(s.run, cell);
    const button = container.querySelector(`[data-result="0-${target.id}"]`)!;
    expect(button.querySelector("[data-bar-value]")).toHaveTextContent(
      `${result.after}`
    );
    expect(button.querySelector("[data-bar-change]")).toHaveTextContent(
      `\u2212${result.loss}`
    );
    expect(button).not.toHaveTextContent("HP");
    expect(button).not.toHaveTextContent("left");
    fireEvent.mouseEnter(button);
    const cut = container.querySelector<HTMLElement>(
      `[data-plate="${target.id}"] [data-aim-outcome]`
    )!;
    expect(parseFloat(cut.style.width)).toBeCloseTo(
      (100 * result.loss) / target.max
    );
    fireEvent.mouseLeave(button);
    expect(container.querySelector("[data-aim-outcome]")).toBeNull();
  }
});

it("shows real area reach on hover without choosing, then aims with a single tap", () => {
  const { container } = mount();
  const cell = container.querySelector('[data-result="2-D2"]')!;
  fireEvent.mouseEnter(cell);
  expect(
    [...container.querySelectorAll("[data-aim-outline]")].map((e) =>
      e.getAttribute("data-aim-outline")
    )
  ).toEqual(["M4", "D2", "S2"]);
  expect(container.querySelector("[data-console]")).toHaveAttribute(
    "data-console-phase",
    "choosing"
  );
  expect(container.querySelector('[data-move-row="2"]')).toHaveTextContent(
    "75% slows each"
  );
  expect(cell).not.toHaveTextContent("M4 + D2");
  fireEvent.click(cell);
  expect(container.querySelector("[data-confirm]")).toHaveTextContent(
    "Confirm Slowing Field on Drone D2"
  );
  expect(container.querySelector("[data-aim-copy]")).toHaveClass("sr-only");
  expect(
    container.querySelector("[data-aim-visual] [data-result-health]")
  ).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Back to moves" }));
});

it("retains defeat, conditional interruption, and an intact named charge at rest", () => {
  const { container } = mount("two");
  const lethal = container.querySelector('[data-result="0-M4"]')!;
  expect(lethal).toHaveTextContent("Defeat");
  const fill = lethal.querySelector<HTMLElement>(
    "[data-result-health] > span"
  )!;
  expect(fill.style.width).toBe("0%");
  expect(
    container.querySelector('[data-result="0-V3"] [data-windup-result]')
  ).toHaveAttribute("data-windup-result", "intact");
  expect(container.querySelector('[data-result="0-V3"]')).toHaveTextContent(
    "Charge stays"
  );
  const bind = container.querySelector('[data-result="1-V3"]')!;
  expect(bind).toHaveTextContent("40% binds; stops rush");
  expect(bind.querySelector("[data-windup-result]")).toHaveAttribute(
    "data-windup-result",
    "conditional"
  );
  fireEvent.mouseEnter(bind);
  expect(
    container.querySelector('[data-charge="V3"] .line-through')
  ).toHaveTextContent("Capacitor rush");
  // Enemy target and committed order remain absent from the named wind-up.
  expect(container.querySelector('[data-charge="V3"]')).not.toHaveTextContent(
    "Bio"
  );
});

it("labels identical enemies inside each at-rest area reach preview", () => {
  const { container } = mount("twins");
  const reach = container.querySelector(
    '[data-result="2-M5"] [data-result-reach]'
  )!;
  expect(reach).toHaveTextContent("M4");
  expect(reach).toHaveTextContent("M5");
  expect(container.querySelector('[data-plate="M4"]')).toHaveTextContent(
    "Crawler M4"
  );
  expect(container.querySelector('[data-plate="M5"]')).toHaveTextContent(
    "Crawler M5"
  );
  fireEvent.mouseEnter(container.querySelector('[data-result="2-M5"]')!);
  expect(
    [...container.querySelectorAll("[data-aim-outline]")].map((e) =>
      e.getAttribute("data-aim-outline")
    )
  ).toEqual(["M4", "M5", "S2"]);
});

it("puts wind-up preparation and charge consequences in each result", () => {
  const { container } = mount("four-B");
  const row = container.querySelector('[data-move-row="3"]')!;
  expect(row).toHaveTextContent("Release next own turn");
  for (const cell of row.querySelectorAll("[data-result]")) {
    expect(cell).toHaveTextContent("No hit now");
    expect(cell.querySelector("[data-result-health]")).toBeNull();
  }
  expect(row.querySelector('[data-result="3-V3"]')).toHaveTextContent(
    "Charge stays"
  );
});

it("shows each enemy's non-damage effect without an unchanged health bar", () => {
  const { container } = mount();
  for (const id of ["M4", "D2", "S2", "V3"]) {
    const bind = container.querySelector(`[data-result="1-${id}"]`)!;
    expect(bind).toHaveTextContent(
      id === "V3" ? "40% binds; stops rush" : "40% binds: blocks closing"
    );
    expect(
      container.querySelector(`[data-result="2-${id}"]`)
    ).toHaveTextContent("75% slows each");
    expect(
      container.querySelector(`[data-result="3-${id}"]`)
    ).toHaveTextContent("40% halves outgoing harm");
    for (const move of [1, 2, 3])
      expect(
        container.querySelector(
          `[data-result="${move}-${id}"] [data-result-health]`
        )
      ).toBeNull();
  }
});

it("keeps the full desktop reference open and wind-up words on the enemy", () => {
  const { container } = mount("two");
  const panel = container.querySelector("[data-details-panel]")!;
  expect(panel).toHaveTextContent("Moves");
  expect(panel).toHaveTextContent("Ranged attack");
  expect(
    panel.querySelector("[data-status-detail=corroding]")
  ).toHaveTextContent("own turn");
  expect(panel.querySelector("[data-recent-acts]")).not.toBeNull();
  expect(panel.querySelector("details")).toBeNull();
  expect(
    panel.querySelector("[data-status-detail=corroding] .sr-only")
  ).toBeNull();
  const windup = container.querySelector('[data-charge="V3"]')!;
  expect(windup).toHaveTextContent("Winding up");
  expect(windup.querySelector(".sr-only")).toBeNull();
});

it("retains No HP loss as a meaningful exception rather than leaving a bare bar", () => {
  const { container } = mount("four-Ve");
  expect(container.querySelector('[data-result="3-S2"]')).toHaveTextContent(
    "No HP loss"
  );
});

it("uses a single portrait header per enemy, retaining IDs for repeated species only", () => {
  const { container, unmount } = mount("four");
  expect(container.querySelectorAll("[data-result-column]")).toHaveLength(4);
  expect(container.querySelector("[data-visual-grid]")).not.toHaveTextContent(
    "M4"
  );
  expect(container.querySelector("[data-visual-grid]")).not.toHaveTextContent(
    "D2"
  );
  unmount();
  const twins = mount("twins");
  expect(
    twins.container.querySelector('[data-result-column="M4"]')
  ).toHaveTextContent("M4");
  expect(
    twins.container.querySelector('[data-result-column="M5"]')
  ).toHaveTextContent("M5");
});

it("names the actual charged consequence and follows keyboard plate focus", () => {
  const { container } = mount("one");
  const bind = container.querySelector('[data-result="1-B4"]')!;
  expect(bind).toHaveTextContent("40% binds; stops surge");
  fireEvent.click(bind);
  expect(container.querySelector("[data-aim-visual]")).toHaveTextContent(
    "Stops surge if bind lands"
  );
  fireEvent.click(screen.getByRole("button", { name: "Back to moves" }));
  fireEvent.focus(container.querySelector('[data-plate="B4"]')!);
  expect(
    container.querySelector("[data-details-panel] [data-creature-details]")
  ).toHaveAttribute("data-creature-details", "B4");
});
