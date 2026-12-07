import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksBlendPage from "./powerworksBlendPage";
import { arenaSession } from "../../../../scripts/blendReview/arena";
import { visualLayout } from "./visualResults";

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("innerWidth", 390);
  vi.stubGlobal("innerHeight", 844);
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
function mount(query: string, state = "four") {
  window.history.replaceState({}, "", `/powerworks/blend${query}`);
  return render(
    <MemoryRouter>
      <PowerworksBlendPage initialSession={arenaSession(state)} />
    </MemoryRouter>
  );
}
it("requires both exact flags and preserves round 3 when layout is absent or unknown", () => {
  for (const query of [
    "?layout=a",
    "?results=text&layout=b",
    "?results=visual",
    "?results=visual&layout=A",
    "?results=visual&layout=d",
  ]) {
    const { container, unmount } = mount(query);
    expect(visualLayout()).toBeNull();
    expect(container.querySelector("[data-layout]")).toBeNull();
    unmount();
  }
});
for (const layout of ["a", "b", "c"]) {
  it(`${layout}: retains mixed damage effects and the engine's fifth recoil choice`, () => {
    const { container, unmount } = mount(
      `?results=visual&layout=${layout}`,
      "four-B"
    );
    expect(container.querySelector('[data-result="0-M4"]')).toHaveTextContent(
      "75% Corroding"
    );
    expect(container.querySelector('[data-result="0-V3"]')).toHaveTextContent(
      "Charge stays"
    );
    unmount();
    const fallback = mount(`?results=visual&layout=${layout}`, "fallback");
    expect(fallback.container.querySelectorAll("[data-move-row]")).toHaveLength(
      5
    );
    const choice = fallback.container.querySelector('[data-result="-1-M4"]')!;
    expect(choice).not.toBeDisabled();
    fireEvent.click(choice);
    expect(
      fallback.container.querySelector("[data-confirm]")
    ).toHaveTextContent("Desperate strike");
  });
  it(`${layout}: merges equal effects while each enemy remains a separate one-tap choice`, () => {
    const { container } = mount(`?results=visual&layout=${layout}`);
    expect(container.querySelector("[data-visual-actor]")).toBeNull();
    const fear = container.querySelector('[data-move-row="3"]')!;
    expect(fear.querySelectorAll("[data-odds]")).toHaveLength(1);
    expect(fear.querySelectorAll("[data-result]")).toHaveLength(4);
    expect(fear.querySelector("[data-merged]")).not.toBeNull();
    const slow = container.querySelector('[data-move-row="2"]')!;
    expect(slow.querySelectorAll("[data-odds]")).toHaveLength(1);
    expect(slow.querySelectorAll("[data-result-reach]")).toHaveLength(0);
    expect(slow.querySelector("[data-move-info] [data-odds]")).toBeNull();
    for (const id of ["M4", "D2", "S2", "V3"]) {
      fireEvent.click(container.querySelector(`[data-result="3-${id}"]`)!);
      expect(container.querySelector("[data-console]")).toHaveAttribute(
        "data-aim-target",
        id
      );
      expect(container.querySelector("[data-confirm]")).not.toBeDisabled();
      fireEvent.click(screen.getByRole("button", { name: "Back to moves" }));
    }
    fireEvent.click(
      screen.getByRole("button", { name: "Details for Frightening Signal" })
    );
    expect(screen.getByRole("dialog")).toHaveTextContent("Frightening Signal");
    expect(container.querySelector("[data-console]")).toHaveAttribute(
      "data-console-phase",
      "choosing"
    );
  });
  it(`${layout}: preserves lethal outcomes, named wind-ups, twins and aim-specific reach`, () => {
    const { container, unmount } = mount(
      `?results=visual&layout=${layout}`,
      "two"
    );
    expect(
      container.querySelector('[data-result="0-M4"] [data-bar-value]')
    ).toHaveTextContent("Defeat");
    expect(container.querySelector('[data-charge="V3"]')).toHaveTextContent(
      "Winding up"
    );
    expect(
      container
        .querySelector('[data-result="1-V3"]')
        ?.getAttribute("aria-label")
    ).toContain("if bind lands");
    unmount();
    const twins = mount(`?results=visual&layout=${layout}`, "self");
    expect(
      twins.container.querySelector('[data-result-column="M1"]')
    ).toHaveTextContent("M1");
    expect(
      twins.container.querySelector('[data-result-column="M2"]')
    ).toHaveTextContent("M2");
  });
}
