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
import PowerworksBlendPage from "./powerworksBlendPage";
import { SAVE_KEY, restoreSession } from "./session";
beforeEach(() => {
  cleanup();
  localStorage.clear();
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
function mount() {
  return render(
    <React.StrictMode>
      <MemoryRouter>
        <PowerworksBlendPage />
      </MemoryRouter>
    </React.StrictMode>
  );
}
function begin() {
  fireEvent.click(screen.getByRole("button", { name: "Begin" }));
  fireEvent.click(screen.getByRole("button", { name: "Understood" }));
}
describe("blend page input and completion", () => {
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
