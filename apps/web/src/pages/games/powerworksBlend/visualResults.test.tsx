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
    "75% each"
  );
  expect(cell).not.toHaveTextContent("M4 + D2");
  fireEvent.click(cell);
  expect(container.querySelector("[data-confirm]")).toHaveTextContent(
    "Confirm Slowing Field on Drone D2"
  );
  expect(container.querySelector("[data-aim-copy]")).toHaveClass("sr-only");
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
  expect(bind).toHaveTextContent("40% stops rush");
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
  fireEvent.mouseEnter(container.querySelector('[data-result="2-M5"]')!);
  expect(
    [...container.querySelectorAll("[data-aim-outline]")].map((e) =>
      e.getAttribute("data-aim-outline")
    )
  ).toEqual(["M4", "M5", "S2"]);
});

it("shows Bioflim's shared wind-up timing once and retains target-specific charge effects", () => {
  const { container } = mount("four-B");
  const row = container.querySelector('[data-move-row="3"]')!;
  expect(row.querySelectorAll("[data-common-windup]")).toHaveLength(1);
  expect(row).toHaveTextContent("Wind up; release next own turn");
  expect(row.querySelectorAll("[data-result]")).toHaveLength(4);
  expect(row.querySelector('[data-result="3-V3"]')).toHaveTextContent(
    "Charge stays"
  );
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
