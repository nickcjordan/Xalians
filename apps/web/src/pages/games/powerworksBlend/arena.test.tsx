import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  act,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksBlendPage from "./powerworksBlendPage";
import { arenaSession } from "../../../../scripts/blendReview/arena";
import { arenaResult, STAGE_KEY, readStage } from "./arena";
import {
  comparison,
  effectIntro,
  introLine,
  shortStatus,
  squadOrder,
} from "./view";
import { freshSession, SAVE_KEY } from "./session";
import { moveAt } from "@xalians/rules/dungeon";
import { critic3Session } from "../../../../scripts/blendReview/critic3";
function mount(s = arenaSession("two")) {
  return render(
    <MemoryRouter>
      <PowerworksBlendPage initialSession={s} />
    </MemoryRouter>
  );
}
beforeEach(() => {
  localStorage.clear();
  window.history.replaceState({}, "", "/powerworks/blend");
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
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
describe("approved arena interaction", () => {
  it("keeps living targets opaque in choosing and aiming, darkening waiting squadmates", () => {
    const { container } = mount(arenaSession("four"));
    const verify = () => {
      for (const e of container.querySelectorAll<HTMLElement>(
        "[data-battle-figure]"
      )) {
        expect(e.style.opacity).toBe("1");
        if (["M4", "D2", "S2", "V3"].includes(e.dataset.battleFigure!))
          expect(e.style.filter).toBe("none");
        else if (e.dataset.battleFigure !== "H")
          expect(e.style.filter).toBe("brightness(0.58) contrast(0.88)");
      }
    };
    verify();
    fireEvent.click(container.querySelector('[data-result="0-M4"]')!);
    verify();
  });
  it.each(["one", "two", "three", "four"])(
    "shows every full move and a fixed cast with %s enemies",
    (name) => {
      const s = arenaSession(name),
        { container } = mount(s),
        a = s.run.team.find((u) => u.id === s.run.active!.actorId)!;
      expect(container.querySelectorAll("[data-battle-figure]")).toHaveLength(
        4 + s.run.enemies.length
      );
      expect(
        container.querySelectorAll("[data-move-row]").length
      ).toBeGreaterThanOrEqual(4);
      for (const m of a.moves)
        expect(screen.getByRole("button", { name: m.name })).toBeVisible();
      const positions = () =>
        Array.from(container.querySelectorAll<HTMLElement>("[data-unit]")).map(
          (e) => [e.dataset.unit, e.style.left, e.style.top, e.style.width]
        );
      const before = positions();
      fireEvent.click(container.querySelector('[data-result^="0-"]')!);
      expect(positions()).toEqual(before);
      fireEvent.click(screen.getByRole("button", { name: "Back to moves" }));
      expect(positions()).toEqual(before);
      fireEvent.click(screen.getByRole("button", { name: "Menu" }));
      expect(positions()).toEqual(before);
    }
  );
  it("aims, retargets, backs out, and records only on explicit Confirm", async () => {
    const { container } = mount();
    fireEvent.click(container.querySelector('[data-result="0-M4"]')!);
    expect(container.querySelector("[data-aim-copy]")).toHaveTextContent(
      "Defeat"
    );
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
      31
    );
    fireEvent.click(container.querySelector('[data-battle-figure="V3"]')!);
    expect(container.querySelector("[data-confirm]")).toHaveTextContent(
      "Discharge V3"
    );
    fireEvent.click(container.querySelector('[data-battle-figure="M4"]')!);
    await act(async () =>
      fireEvent.click(container.querySelector("[data-confirm]")!)
    );
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
      32
    );
  });
  it("uses a squadmate tag for Cannon and preserves its harmless clearing alternative", () => {
    const s = arenaSession("ally"),
      { container } = mount(s);
    const tag = container.querySelector('[data-friendly-tag="B"]')!;
    expect(tag).toHaveTextContent(/Bioflim: Clears Overheated/);
    fireEvent.click(tag);
    expect(container.querySelector("[data-confirm]")).toHaveTextContent(
      "Emergency Water Cannon on Bioflim"
    );
    const cell = comparison(s.run, false).cells.find(
      (c) => c.move === 0 && c.target === "B"
    )!;
    expect(arenaResult(s.run, cell).loss).toBe(0);
  });
  it("shares identical enemy results while preserving each distinct area reach", () => {
    const { container } = mount(arenaSession("four"));
    expect(
      container.querySelectorAll('[data-move-row="3"] [data-shared-result]')
    ).toHaveLength(1);
    expect(
      container.querySelectorAll('[data-move-row="3"] [data-target-chip]')
    ).toHaveLength(4);
    const slow = container.querySelectorAll(
      '[data-move-row="2"] [data-result]'
    );
    expect(slow.length).toBeGreaterThan(1);
    fireEvent.click(container.querySelector('[data-result="2-D2"]')!);
    expect(container.querySelector("[data-aim-copy]")).toHaveTextContent(
      "M4 + D2 + S2"
    );
    expect(container.querySelector("[data-aim-copy]")).toHaveTextContent(
      "If slow lands, delay the enemy's next turn"
    );
  });
  it.each(["one", "two", "three", "four", "ally", "self"])(
    "sets move and target with one tap on every %s result",
    (name) => {
      const s = arenaSession(name),
        { container } = mount(s);
      const choices = Array.from(
        container.querySelectorAll<HTMLElement>("[data-result]")
      )
        .filter((e) => !(e as HTMLButtonElement).disabled)
        .map((e) => e.dataset.result!);
      for (const key of choices) {
        fireEvent.click(container.querySelector(`[data-result="${key}"]`)!);
        const split = key.lastIndexOf("-"),
          move = key.slice(0, split),
          target = key.slice(split + 1);
        expect(container.querySelector("[data-console]")).toHaveAttribute(
          "data-selected-move",
          move
        );
        expect(container.querySelector("[data-console]")).toHaveAttribute(
          "data-aim-target",
          target
        );
        expect(container.querySelector("[data-confirm]")).not.toBeDisabled();
        fireEvent.click(screen.getByRole("button", { name: "Back to moves" }));
      }
    }
  );
  it("opens a creature sheet on the phone and focuses the stationary desktop panel", () => {
    const first = mount();
    fireEvent.click(
      first.container.querySelector('[data-battle-figure="V3"]')!
    );
    expect(screen.getByRole("dialog")).toHaveTextContent("Discharge V3");
    expect(screen.getByRole("dialog")).not.toHaveTextContent("on Bioflim");
    first.unmount();
    vi.stubGlobal("innerWidth", 1280);
    const next = mount();
    expect(
      next.container.querySelector("[data-creature-details]")
    ).toHaveAttribute("data-creature-details", "H");
    fireEvent.mouseEnter(next.container.querySelector('[data-unit="V3"]')!);
    expect(
      next.container.querySelector("[data-creature-details]")
    ).toHaveAttribute("data-creature-details", "V3");
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(
      screen.getByRole("button", { name: "Details for Slowing Field" })
    );
    expect(
      next.container.querySelector("[data-details-panel]")
    ).toHaveTextContent("If slow lands, delay the enemy's next turn");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
  it("names a squadmate move sheet for the inspected move", () => {
    const { container } = mount();
    fireEvent.click(container.querySelector('[data-creature-info="B"]')!);
    fireEvent.click(screen.getByRole("button", { name: "Chemical Touch" }));
    expect(
      screen.getByRole("dialog", { name: "Chemical Touch" })
    ).toHaveTextContent("Melee attack");
  });
  it("shows fear and wind-up identity with no enemy plans or predicted hits in the DOM", () => {
    const s = arenaSession("two"),
      { container } = mount(s);
    expect(container.querySelector('[data-charge="V3"]')).toHaveTextContent(
      "Winding up · Capacitor rush"
    );
    expect(container.querySelector('[data-charge="V3"]')).not.toHaveTextContent(
      "Bioflim"
    );
    expect(
      container.querySelectorAll(
        "[data-release-forecast], [data-committed-act], [data-threat], [data-next-hit]"
      )
    ).toHaveLength(0);
    expect(container.textContent).toContain("40% weaker: harm halved");
    expect(container.textContent).not.toMatch(/next hit|24 on Bioflim|24 →/);
    expect(
      comparison(s.run, false).rows.every((r) => r.declared === undefined)
    ).toBe(true);
  });
  it("keeps move cost, charge lock and fallback details in the info tap", () => {
    const s = critic3Session("005-standard-voltish-turn"),
      a = s.run.team.find((u) => u.id === s.run.active!.actorId)!;
    mount(s);
    fireEvent.click(
      screen.getByRole("button", { name: `Details for ${a.moves[3].name}` })
    );
    expect(screen.getByRole("dialog")).toHaveTextContent(
      /Locks other keys till release/
    );
    expect(screen.getByRole("dialog")).toHaveTextContent(/rests 1 own turn/);
  });
  it("shows and aims self protection while preserving the engine's nominal target", async () => {
    const s = freshSession(),
      { container } = mount(s);
    expect(container.querySelector('[data-move-row="1"]')).toHaveTextContent(
      "Protects Vespersyn: harm halved"
    );
    fireEvent.click(
      container.querySelector('[data-move-row="1"] [data-result]')!
    );
    expect(container.querySelector("[data-confirm]")).toHaveTextContent(
      "Confirm Swarm Guard on Vespersyn"
    );
    expect(
      container.querySelector('[data-battle-figure="Ve"]')
    ).not.toBeDisabled();
    expect(container.querySelector('[data-battle-figure="M1"]')).toBeDisabled();
    await act(async () =>
      fireEvent.click(container.querySelector("[data-confirm]")!)
    );
    const saved = JSON.parse(localStorage.getItem(SAVE_KEY)!);
    expect(saved.commands.at(-1).order).toEqual({ move: 1, target: "M1" });
  });
  it("blocks gameplay keys while move details are open", () => {
    mount();
    fireEvent.click(
      screen.getByRole("button", { name: "Details for Emergency Water Cannon" })
    );
    const before = localStorage.getItem(SAVE_KEY);
    fireEvent.keyDown(window, { key: "p" });
    fireEvent.keyDown(window, { key: "1" });
    fireEvent.keyDown(window, { key: "Enter" });
    expect(localStorage.getItem(SAVE_KEY)).toBe(before);
  });
  it("opens creature details from its plate in one tap while preserving an aim", () => {
    const { container } = mount();
    fireEvent.click(container.querySelector('[data-result="0-M4"]')!);
    fireEvent.click(container.querySelector('[data-creature-info="B"]')!);
    expect(screen.getByRole("dialog")).toHaveTextContent("Bioflim");
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(container.querySelector("[data-console]")).toHaveAttribute(
      "data-aim-target",
      "M4"
    );
    expect(container.querySelector("[data-confirm]")).not.toBeDisabled();
  });
  it("keeps exact aim-dependent healing and conditional reply costs in act vectors", () => {
    const s = critic3Session("161-phone-three-enemies-dense").run;
    const cells = comparison(s, false).cells;
    expect(
      arenaResult(
        s,
        cells.find((c) => c.move === 1 && c.target === "S2")!,
        "B"
      ).lines.join(" ")
    ).toContain("Restores 2 HP");
    expect(
      arenaResult(
        s,
        cells.find((c) => c.move === 1 && c.target === "D2")!,
        "B"
      ).lines.join(" ")
    ).not.toContain("Restores");
  });
  it("remembers Camera / Fixed and accepts a URL override with unavailable storage", () => {
    const r = mount();
    expect(r.container.querySelector("main")).toHaveAttribute(
      "data-stage-mode",
      "camera"
    );
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("radio", { name: "Fixed" }));
    expect(localStorage.getItem(STAGE_KEY)).toBe("fixed");
    r.unmount();
    mount();
    expect(document.querySelector("main")).toHaveAttribute(
      "data-stage-mode",
      "fixed"
    );
    window.history.replaceState({}, "", "?stage=camera");
    expect(readStage()).toBe("camera");
    window.history.replaceState({}, "", "?stage=fixed");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    expect(readStage()).toBe("fixed");
    vi.restoreAllMocks();
  });
  it("holds act input while the rigid camera settles and cuts under reduced motion", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", () => ({
      matches: false,
      addEventListener() {},
      removeEventListener() {},
    }));
    const { container } = mount(freshSession());
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(container.querySelector("main")).toHaveAttribute(
      "data-camera-held",
      "true"
    );
    await act(async () => {
      await vi.advanceTimersByTimeAsync(319);
    });
    expect(container.querySelector("main")).toHaveAttribute(
      "data-landed",
      "false"
    );
    for (
      let i = 0;
      i < 25 &&
      container.querySelector("main")?.getAttribute("data-camera-held") ===
        "true";
      i++
    )
      await act(async () => {
        await vi.advanceTimersByTimeAsync(20);
      });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180);
    });
    expect(container.querySelector("main")).toHaveAttribute(
      "data-landed",
      "true"
    );
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    const count = JSON.parse(localStorage.getItem(SAVE_KEY)!).commands.length;
    fireEvent.keyDown(window, { key: "p" });
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
      count
    );
    cleanup();
    vi.stubGlobal("matchMedia", () => ({
      matches: true,
      addEventListener() {},
      removeEventListener() {},
    }));
    mount();
    expect(
      (document.querySelector("[data-stage]") as HTMLElement).style.transition
    ).toBe("none");
  });
  it("retains the complete condition teaching vocabulary", () => {
    for (const name of Object.keys(effectIntro))
      expect(introLine(name).length, name).toBeGreaterThan(8);
    expect(squadOrder(freshSession().run).map((u) => u.id)).toEqual([
      "Vo",
      "Ve",
      "H",
      "B",
    ]);
  });
});
