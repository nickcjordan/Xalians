import { PACE_KEY } from "./pace";
import React from "react";
import { beforeEach, afterEach, describe, it, expect, vi } from "vitest";
import {
  render,
  fireEvent,
  screen,
  cleanup,
  act,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksBlendPage, {
  Result,
  RetainedDialog,
} from "./powerworksBlendPage";
import { createBlendRun } from "@xalians/rules/dungeon/blend";
import {
  SAVE_KEY,
  restoreSession,
  freshSession,
  saveSession,
  type Session,
} from "./session";
beforeEach(() => {
  cleanup();
  localStorage.clear();
  localStorage.setItem("xalians.powerworks.blend.stage","fixed");
  window.history.replaceState({}, "", "/powerworks/blend");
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
function mount(initialSession?: Session) {
  return render(
    <React.StrictMode>
      <MemoryRouter>
        <PowerworksBlendPage initialSession={initialSession} />
      </MemoryRouter>
    </React.StrictMode>
  );
}
function begin() {
  fireEvent.click(screen.getByRole("button", { name: "Begin" }));
}
describe("blend page input and completion", () => {
  it("opens the first decision directly and teaches one pointed effect without a modal", () => {
    vi.useFakeTimers();
    try {
      const { container } = mount();
      begin();
      expect(screen.queryByRole("button", { name: "Understood" })).toBeNull();
      expect(screen.queryByText("Retreated")).toBeNull();
      fireEvent.mouseEnter(container.querySelector('[data-move="2"]')!);
      expect(
        screen.getByRole("button", { name: "Dismiss effect tip" })
      ).toHaveTextContent("Fear halves outgoing harm.");
      act(() => vi.advanceTimersByTime(7000));
      expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).seen).toContain(
        "frightened"
      );
      expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
        0
      );
    } finally {
      vi.useRealTimers();
    }
  });
  it.each([false, true])(
    "aims with single-target=%s and commits only after Confirm",
    async (single) => {
      const session = freshSession(1);
      if (single) {
        session.run.enemies[1].hp = 0;
        delete session.run.orders.M2;
        session.run.slots = session.run.slots.filter((x) => x.actorId !== "M2");
      }
      const { container } = mount(session);
      const key = container.querySelector('[data-move="0"]')!;
      fireEvent.click(key);
      expect(container.querySelector("[data-console]")).toHaveAttribute("data-console-phase", "aiming");
      expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
        0
      );
      if (!single) fireEvent.click(container.querySelector('[data-battle-figure="M1"]')!);
      expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(0);
      fireEvent.click(container.querySelector("[data-confirm]")!);
      await act(async () => {});
      expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).commands).toHaveLength(
        1
      );
    }
  );
  it("retains dismissed dialog content and mounts a real ending only when opened", () => {
    const { rerender } = render(
      <RetainedDialog open>
        <p>Guide instructions</p>
      </RetainedDialog>
    );
    rerender(
      <RetainedDialog open={false}>
        <p>Retreated</p>
      </RetainedDialog>
    );
    expect(screen.getByText("Guide instructions")).toBeVisible();
    expect(screen.queryByText("Retreated")).toBeNull();
    rerender(
      <RetainedDialog open>
        <p>Facility cleared</p>
      </RetainedDialog>
    );
    expect(screen.getByText("Facility cleared")).toBeVisible();
  });
  it("puts outcome words and HP changes on the same impact frame, with paused inspection", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", () => ({
      matches: false,
      addEventListener() {},
      removeEventListener() {},
    }));
    try {
      const { container } = mount();
      begin();
      fireEvent.click(container.querySelector('[data-move="0"]')!);
      fireEvent.click(container.querySelector('[data-battle-figure="M1"]')!);
      fireEvent.click(container.querySelector("[data-confirm]")!);
      expect(container.querySelector('[data-health="M1"]')).toHaveTextContent(
        "14"
      );
      expect(screen.queryByText(/loses 6 health/)).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: "Menu" }));
      fireEvent.click(screen.getByRole("button", { name: "Inspect" }));
      fireEvent.click(screen.getByRole("button", { name: "Close" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(container.querySelector('[data-health="M1"]')).toHaveTextContent(
        "14"
      );
      fireEvent.click(screen.getByRole("button", { name: "Next beat" }));
      expect(container.querySelector('[data-health="M1"]')).toHaveTextContent(
        "8"
      );
      expect(screen.getByText(/loses 6 health/)).toBeVisible();
    } finally {
      cleanup();
      vi.useRealTimers();
    }
  });
  it("keeps a forced capped-cell fallback to one compact line", () => {
    const run = createBlendRun(1),
      u = run.enemies[0];
    const { container } = render(
      <Result
        row={{
          move: 0,
          recipient: u.id,
          cells: [{ move: 0, target: u.id, legal: true, capped: true }],
        }}
        u={u}
        highlight={null}
        aim={null}
        run={run}
      />
    );
    expect(screen.getByText("Preview limit")).toBeVisible();
    expect(container.querySelector("br")).toBeNull();
    expect(screen.getByText("Preview limit")).toHaveClass("whitespace-nowrap");
  });
  it.each(["Skip", "normal playback"])(
    "records one transaction with %s under StrictMode",
    async (mode) => {
      vi.useFakeTimers();
      vi.stubGlobal("matchMedia", () => ({
        matches: false,
        addEventListener() {},
        removeEventListener() {},
      }));
      try {
        const { container } = mount();
        begin();
        await act(async () =>
          fireEvent.click(screen.getByRole("button", { name: "Pass" }))
        );
        const expected = restoreSession(localStorage.getItem(SAVE_KEY)!);
        expect(expected.commands).toHaveLength(1);
        if (mode === "Skip")
          await act(async () =>
            fireEvent.click(screen.getByRole("button", { name: "Skip" }))
          );
        for (
          let i = 0;
          i < 40 &&
          container.querySelector("main")?.getAttribute("data-busy") === "true";
          i++
        )
          await act(async () => {
            await vi.runOnlyPendingTimersAsync();
          });
        expect(container.querySelector("main")).toHaveAttribute(
          "data-busy",
          "false"
        );
        const lesson = screen.queryByRole("button", { name: "Understood" });
        if (lesson) fireEvent.click(lesson);
        fireEvent.click(screen.getByRole("button", { name: "Record" }));
        expect(document.querySelectorAll('[role="dialog"] ol li')).toHaveLength(
          expected.record.length
        );
        expect(
          restoreSession(localStorage.getItem(SAVE_KEY)!).commands
        ).toHaveLength(1);
      } finally {
        cleanup();
        vi.useRealTimers();
      }
    }
  );
  it.each(["Guide", "Record", "Menu"])(
    "%s blocks both clicks and keyboard commands",
    async (name) => {
      const { container } = mount();
      begin();
      fireEvent.click(screen.getByRole("button", { name }));
      const before = localStorage.getItem(SAVE_KEY);
      fireEvent.keyDown(window, { key: "p" });
      fireEvent.click(
        screen.getByRole("button", { name: "Pass", hidden: true })
      );
      for (const b of container.querySelectorAll("[data-move]"))
        fireEvent.click(b);
      expect(localStorage.getItem(SAVE_KEY)).toBe(before);
      expect(
        container.querySelector('[aria-label="Facility battle"]')
      ).toHaveAttribute("inert");
      fireEvent.click(screen.getByRole("button", { name: "Close" }));
    }
  );
  it("saves a reduced-motion transaction once under StrictMode and restores its Record", async () => {
    mount();
    begin();
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "Pass" }))
    );
    const s = restoreSession(localStorage.getItem(SAVE_KEY)!);
    expect(s.commands).toHaveLength(1);
    expect(new Set(s.record.map((r) => r.id)).size).toBe(s.record.length);
    cleanup();
    mount();
    expect(screen.queryByRole("button", { name: "Begin" })).toBeNull();
    expect(restoreSession(localStorage.getItem(SAVE_KEY)!).record).toEqual(
      s.record
    );
  });
});

describe("next-run pace choice", () => {
  it("defaults to Standard and starts the selected short pace", () => {
    mount();
    expect(screen.getByRole("radio", { name: "Standard" })).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByRole("radio", { name: "Short (challenge)" }));
    expect(localStorage.getItem(PACE_KEY)).toBe("challenge"); begin();
    expect(restoreSession(localStorage.getItem(SAVE_KEY)!).run).toEqual(createBlendRun(1, { pace: "challenge" }));
  });
  it.each(["standard", "challenge", "quick"] as const)("persists URL pace %s", pace => {
    localStorage.setItem(PACE_KEY, "challenge");
    window.history.replaceState({}, "", `/powerworks/blend?pace=${pace}`);
    mount(); begin(); expect(localStorage.getItem(PACE_KEY)).toBe(pace);
    expect(restoreSession(localStorage.getItem(SAVE_KEY)!).run).toEqual(createBlendRun(1, { pace }));
  });
  it("uses browser choice on a fresh visit and ignores an invalid URL value", () => {
    localStorage.setItem(PACE_KEY, "quick");
    window.history.replaceState({}, "", "/powerworks/blend?pace=invalid");
    mount(); begin(); expect(restoreSession(localStorage.getItem(SAVE_KEY)!).run.pace).toBe("quick");
  });
  it("keeps saved pace while changing the next-run preference in Menu", () => {
    localStorage.setItem(SAVE_KEY, saveSession(freshSession(7, "challenge")));
    window.history.replaceState({}, "", "/powerworks/blend?pace=quick"); mount();
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("radio", { name: "Standard" }));
    expect(restoreSession(localStorage.getItem(SAVE_KEY)!).run.pace).toBe("challenge");
    fireEvent.click(screen.getByRole("button", { name: "Restart" }));
    fireEvent.click(screen.getByRole("button", { name: "Restart run" })); begin();
    expect(restoreSession(localStorage.getItem(SAVE_KEY)!).run).toEqual(createBlendRun(7));
  });
});
