import React from "react";
import { afterEach, expect, it } from "vitest";
import { cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksBlendPage from "./powerworksBlendPage";
import { arenaSession } from "../../../../scripts/blendReview/arena";
import { artExamples } from "../../../../scripts/blendReview/artExamples";
import { cellConcept } from "./resultCells";
import { ArtCell } from "./resultArt";
import { arenaResult } from "./arena";
import { comparison } from "./view";

afterEach(cleanup);
it("keeps the real Guardian within the twelve-piece health budget", () => {
  const run = arenaSession("one").run;
  const unit = run.enemies[0];
  const cell = comparison(run, false).cells.find(
    (c) => c.legal && c.target === unit.id
  )!;
  const { container } = render(
    <ArtCell
      direction="pips2"
      units={[unit]}
      enemies={run.enemies}
      cell={cell}
      result={arenaResult(run, cell)}
    />
  );
  expect(unit.hp).toBe(68);
  expect(container.querySelectorAll("[data-chunky-pip]")).toHaveLength(12);
});
it("exposes the three selected studies behind all exact opt-in flags", () => {
  for (const query of [
    "?cells=forecast",
    "?results=visual&cells=pips2",
    "?results=visual&layout=b&cells=forecast",
    "?results=visual&layout=a&cells=creature2",
  ]) {
    history.replaceState({}, "", query);
    expect(cellConcept()).toBeNull();
  }
  for (const study of ["forecast", "pips2", "pips3"]) {
    history.replaceState({}, "", `?results=visual&layout=a&cells=${study}`);
    expect(cellConcept()).toBe(study);
  }
});

for (const study of ["forecast", "pips2", "pips3"] as const) {
  it(`${study} retains engine outcomes, aim-specific area reach and one-tap confirmation`, () => {
    history.replaceState({}, "", `?results=visual&layout=a&cells=${study}`);
    localStorage.clear();
    const { container } = render(
      <MemoryRouter>
        <PowerworksBlendPage initialSession={arenaSession("four")} />
      </MemoryRouter>
    );
    const hit = container.querySelector('[data-result="0-M4"]')!;
    expect(hit).toHaveAccessibleName(/8 HP loss/);
    expect(hit).toHaveTextContent("−8");
    expect(hit).not.toHaveTextContent(/Health|HP|Hit|Defeat/);
    const stop = container.querySelector('[data-result="1-V3"]')!
      .parentElement!;
    expect(stop.querySelectorAll('[data-art-effect="broken"]')).toHaveLength(1);
    expect(stop).toHaveTextContent("40%");
    expect(stop.querySelector('[data-art-effect="bind"]')).toBeNull();
    expect(
      [
        ...container.querySelectorAll(
          '[data-result="2-D2"] [data-affected-unit]'
        ),
      ].map((e) => e.getAttribute("data-affected-unit"))
    ).toEqual(["M4", "D2", "S2"]);
    fireEvent.click(hit);
    expect(container.querySelector("[data-confirm]")).not.toBeDisabled();
    expect(container.querySelector("[data-console]")).toHaveAttribute(
      "data-aim-target",
      "M4"
    );
  });
}

it("distinguishes a real resting move from a real release-locked move and immunity from harm", () => {
  const examples = artExamples();
  for (const kind of [
    "cooldown unavailable",
    "unavailable while releasing",
    "immune to corrosion",
  ]) {
    const e = examples.find((e) => e.kind === kind)!;
    const { container, unmount } = render(
      <ArtCell
        direction="forecast"
        units={e.units}
        result={e.result}
        cell={e.cell}
        enemies={e.run.enemies}
      />
    );
    expect(
      container.querySelector(
        `[data-art-effect="${
          kind === "cooldown unavailable"
            ? "resting"
            : kind === "immune to corrosion"
            ? "immune"
            : "unavailable"
        }"]`
      )
    ).not.toBeNull();
    if (kind === "immune to corrosion") {
      expect(
        container.querySelector('[data-art-effect="corrosion"]')
      ).toHaveTextContent("0%");
      expect(
        container.querySelector('[data-art-effect="immune"]')
      ).not.toHaveTextContent("0%");
    }
    unmount();
  }
});

it("pips3 replaces a lethal enemy's pips with its portrait without changing the baseline", () => {
  const run = arenaSession("four-defeat").run;
  const cell = comparison(run, false).cells.find(c => c.move === 0 && c.target === "M4")!;
  const result = arenaResult(run, cell);
  expect(result.after).toBe(0);
  for (const direction of ["pips2", "pips3"] as const) {
    const { container, unmount } = render(<ArtCell direction={direction} units={[run.enemies[0]]} enemies={run.enemies} result={result} cell={cell} />);
    expect(!!container.querySelector("[data-creature-knockout]")).toBe(direction === "pips3");
    expect(!!container.querySelector("[data-health-art]")).toBe(direction === "pips2");
    expect(container).not.toHaveTextContent("Defeat");
    unmount();
  }
});

it("pips3 detaches a visible fragment for a real one-point hit and preserves fractional health", () => {
  const run = arenaSession("four-Ve").run;
  const cell = comparison(run, false).cells.find(c => c.move === 3 && c.target === "M4")!;
  const result = arenaResult(run, cell);
  expect(result.loss).toBe(1);
  expect(result.after).toBe(13);
  const { container } = render(<ArtCell direction="pips3" units={[run.enemies[0]]} enemies={run.enemies} result={result} cell={cell} />);
  expect(container.querySelector("[data-detached-chip]")).not.toBeNull();
  expect(container).toHaveTextContent("−1");
});
