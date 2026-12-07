import React from "react";
import { afterEach, expect, it } from "vitest";
import { cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import {
  cellConcept,
  cellConcepts,
  cellMeaning,
  ResultCell,
} from "./resultCells";
import PowerworksBlendPage from "./powerworksBlendPage";
import { arenaSession } from "../../../../scripts/blendReview/arena";
import { arenaResult } from "./arena";
import { comparison } from "./view";
import { cellExamples } from "../../../../scripts/blendReview/cellSheet";

afterEach(cleanup);
it("requires all three exact flags, leaving the default and other layout studies intact", () => {
  for (const query of [
    "?cells=plate",
    "?results=visual&cells=plate",
    "?results=visual&layout=b&cells=plate",
    "?results=visual&layout=a&cells=Plate",
    "?results=visual&layout=a&cells=unknown",
  ]) {
    window.history.replaceState({}, "", query);
    expect(cellConcept()).toBeNull();
  }
  for (const concept of cellConcepts) {
    window.history.replaceState(
      {},
      "",
      `?results=visual&layout=a&cells=${concept}`
    );
    expect(cellConcept()).toBe(concept);
  }
});

for (const concept of cellConcepts)
  it(`${concept}: real engine damage, conditional stop, aim-specific reach and one-tap aiming`, () => {
    window.history.replaceState(
      {},
      "",
      `?results=visual&layout=a&cells=${concept}`
    );
    localStorage.clear();
    const { container } = render(
      <MemoryRouter>
        <PowerworksBlendPage initialSession={arenaSession("four")} />
      </MemoryRouter>
    );
    const damage = container.querySelector('[data-result="0-M4"]')!;
    expect(damage.querySelector("[data-cell-concept]")).toHaveAttribute(
      "data-cell-concept",
      concept
    );
    expect(damage).toHaveTextContent(
      concept === "impact"
        ? "−8"
        : concept === "creature"
        ? "−8 HP"
        : concept === "pips"
        ? "14 → 6"
        : concept === "plate"
        ? "−8"
        : "Health −8"
    );
    expect(
      container.querySelector('[data-result="1-V3"]')?.parentElement
    ).toHaveTextContent("Stops rush");
    expect(
      [
        ...container.querySelectorAll(
          '[data-result="2-D2"] [data-affected-unit]'
        ),
      ].map((e) => e.getAttribute("data-affected-unit"))
    ).toEqual(["M4", "D2", "S2"]);
    expect(
      [
        ...container.querySelectorAll(
          '[data-result="2-M4"] [data-affected-unit]'
        ),
      ].map((e) => e.getAttribute("data-affected-unit"))
    ).toEqual(["M4", "D2"]);
    fireEvent.click(damage);
    expect(container.querySelector("[data-confirm]")).not.toBeDisabled();
    expect(container.querySelector("[data-console]")).toHaveAttribute(
      "data-aim-target",
      "M4"
    );
  });

it("keeps no-effect, immune odds and mixed damage/status outcomes distinct", () => {
  const run = arenaSession("four-B").run;
  const cells = comparison(run, false).cells;
  const result = (target: string) =>
    arenaResult(run, cells.find((c) => c.move === 0 && c.target === target)!);
  expect(cellMeaning(result("D2"))).toMatchObject({
    chance: 0,
    status: "Corroding",
  });
  expect(cellMeaning(result("M4"))).toMatchObject({
    chance: 75,
    status: "Corroding",
  });
  expect(result("M4").loss).toBe(2);
});

it("retains real engine restoration and selectable self protection", () => {
  const run = arenaSession("four-B").run;
  const self = comparison(run, false).cells.find(
    (c) =>
      c.legal &&
      c.projection?.effects.some((e) => e.effect.support === "restore")
  );
  expect(
    self?.projection?.effects.some(
      (e) => e.effect.support === "restore" && e.targetId === "B"
    )
  ).toBe(true);
  const guardRun = arenaSession("self").run;
  const guard = comparison(guardRun, false).cells.find(
    (c) => c.move === 1 && c.legal
  )!;
  const actor = guardRun.team.find((u) => u.id === guardRun.active?.actorId)!;
  const r = arenaResult(guardRun, guard, actor.id);
  expect(cellMeaning(r).protect).toBe(true);
  render(
    <ResultCell
      concept="plate"
      units={[actor]}
      enemies={guardRun.enemies}
      result={r}
    />
  );
});

it("counts one HP per pip and distinguishes newly restored HP from retained HP", () => {
  const examples = cellExamples();
  for (const kind of ["heavy hit", "self healing"]) {
    const example = examples.find((e) => e.kind === kind)!;
    const { container, unmount } = render(
      <ResultCell
        concept="pips"
        units={example.units}
        enemies={example.run.enemies}
        result={example.result}
      />
    );
    expect(container.querySelectorAll('[data-health-pip="lost"]')).toHaveLength(
      example.result.loss
    );
    expect(
      container.querySelectorAll('[data-health-pip="gained"]')
    ).toHaveLength(example.result.gain);
    unmount();
  }
});
