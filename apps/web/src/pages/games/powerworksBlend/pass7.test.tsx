import React from "react";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BlendFrame, BlendRun } from "@xalians/rules/dungeon/blend";
import { greedyBlendPolicy } from "@xalians/rules/dungeon/blend";
import type { BattleEvent } from "@xalians/rules/dungeon";
import { matchup } from "@xalians/rules/dungeon";
import {
  createPowerworksSound,
  SOUND_STORAGE_KEY,
  type SoundEvent,
} from "@/lib/sfx/powerworksSound";
import { track } from "@/lib/analytics";
import PowerworksBlendPage from "./powerworksBlendPage";
import { applyCommand, freshSession, type Session } from "./session";
import { paceFrames } from "./playback";
import { frameSounds } from "./sound";
import { frameWords, percent, threatHP } from "./view";

const { emitted } = vi.hoisted(() => ({ emitted: vi.fn() }));
vi.mock("@/lib/analytics", () => ({
  analyticsAllowed: () => true,
  track: vi.fn(),
}));
vi.mock("./session", async (original) => {
  const module = await original<typeof import("./session")>();
  return { ...module, applyCommand: vi.fn(module.applyCommand) };
});
vi.mock("@/lib/sfx/powerworksSound", async (original) => {
  const module = await original<typeof import("@/lib/sfx/powerworksSound")>();
  return {
    ...module,
    createPowerworksSound: vi.fn(() => {
      let gestured = false,
        muted = localStorage.getItem(module.SOUND_STORAGE_KEY) === "true";
      return {
        get muted() {
          return muted;
        },
        unlock: vi.fn(() => {
          gestured = true;
        }),
        setMuted: vi.fn((value: boolean) => {
          muted = value;
          localStorage.setItem(module.SOUND_STORAGE_KEY, String(value));
        }),
        play: vi.fn((event: SoundEvent) => {
          if (gestured && !muted)
            emitted(event, {
              landed: document
                .querySelector("main")
                ?.getAttribute("data-landed"),
              marks: document.querySelectorAll("[data-observed-break]").length,
              health: document.querySelector('[data-health="M1"]')?.textContent,
              phase: document.querySelector("main")?.getAttribute("data-phase"),
            });
        }),
        stop: vi.fn(),
        dispose: vi.fn(),
      };
    }),
  };
});

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem("xalians.powerworks.blend.stage","fixed");
  vi.clearAllMocks();
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
  }));
  window.history.replaceState({}, "", "/powerworks/blend");
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
const mount = (session?: Session) =>
  render(
    <React.StrictMode>
      <MemoryRouter>
        <PowerworksBlendPage initialSession={session} />
      </MemoryRouter>
    </React.StrictMode>
  );
const kinds = () => emitted.mock.calls.map(([e]) => e.kind);
function raw(s: BlendRun, event: BattleEvent): BlendFrame {
  return {
    team: structuredClone(s.team),
    enemies: structuredClone(s.enemies),
    time: s.time,
    text: "",
    event,
    rail: {
      slots: structuredClone(s.slots),
      orders: structuredClone(s.orders),
      tieCursor: s.tieCursor,
    },
  };
}
function script(
  session: Session,
  frames: BlendFrame[],
  phase = session.run.phase
) {
  const last = frames.at(-1)!;
  const after = {
    ...session,
    commands: [
      ...session.commands,
      {
        kind: "act" as const,
        opportunity: session.run.active!.opportunity,
        order: null,
      },
    ],
    run: { ...session.run, team: last.team, enemies: last.enemies, phase },
  };
  vi.mocked(applyCommand).mockReturnValueOnce({ session: after, frames });
  return after;
}
const cases: [BattleEvent["kind"], SoundEvent["kind"]][] = [
  ["restore", "heal"],
  ["ward", "guard"],
  ["status", "statusApplied"],
  ["resisted", "statusResisted"],
  ["charge", "chargeStart"],
  ["broken", "chargeBroken"],
  ["redirect", "intentChanged"],
  ["hit", "hit"],
];
describe("pass 7 sound and frame contract", () => {
  it.each(cases)("plays %s on its visual impact frame", async (kind, cue) => {
    vi.useFakeTimers();
    const s = freshSession(1);
    s.seen = ["frightened", "corroding"];
    const f = raw(s.run, {
      kind,
      actorId: "Ve",
      targetId: "M1",
      status: kind === "status" ? "slowed" : undefined,
      remaining: 2,
      moveName: s.run.team.find((u) => u.id === "Ve")!.moves[0].name,
    });
    if (kind === "restore") {
      s.run.enemies[0].hp -= 3;
    }
    if (kind === "hit") {
      f.enemies[0].hp -= 3;
    }
    if (kind === "broken") {
      s.run.enemies[0].charge = "Ve";
      f.enemies[0].charge = null;
    }
    script(s, [f]);
    mount(s);
    expect(emitted).not.toHaveBeenCalled();
    expect(
      vi.mocked(createPowerworksSound).mock.results.at(-1)!.value.unlock
    ).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(kinds()).not.toContain(cue);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(179);
    });
    expect(kinds()).not.toContain(cue);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1);
    });
    expect(emitted).toHaveBeenCalledWith(
      expect.objectContaining({ kind: cue }),
      expect.objectContaining({ landed: "true" })
    );
    if (kind === "broken")
      expect(emitted.mock.calls.find(([e]) => e.kind === cue)![1].marks).toBe(
        1
      );
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("button", { name: "1x" }));
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(30);
    });
    expect(kinds().filter((x) => x === cue)).toHaveLength(1);
  });

  it("uses size and matchup, keeps weak and zero hits, and groups area cues", () => {
    const s = freshSession(1).run,
      actor = s.team.find((u) => u.id === "Ve")!,
      target = s.enemies[0];
    const m = actor.moves[0];
    for (const amount of [6, 30, 60]) {
      const f = raw(s, {
        kind: "hit",
        actorId: actor.id,
        targetId: target.id,
        moveName: m.name,
        amount,
      });
      f.enemies[0].hp -= amount;
      expect(frameSounds(s, paceFrames(s, [f]).frames[0])).toContainEqual({
        kind: "hit",
        size: Math.min(1, amount / 60),
        strong: matchup(actor, target, m) > 1,
      });
    }
    const zero = raw(s, {
      kind: "hit",
      actorId: actor.id,
      targetId: target.id,
      moveName: m.name,
      amount: 0,
    });
    expect(frameSounds(s, paceFrames(s, [zero]).frames[0])).toContainEqual({
      kind: "weakHit",
    });
    const a = raw(s, {
      kind: "hit",
      actorId: actor.id,
      targetId: "M1",
      moveName: m.name,
    });
    a.enemies[0].hp -= 2;
    const b = structuredClone(a);
    b.event!.targetId = "M2";
    b.enemies[1].hp -= 3;
    expect(
      frameSounds(s, paceFrames(s, [a, b]).frames[0]).filter(
        (e) => e.kind === "hit"
      )
    ).toHaveLength(1);
    actor.conditions.push({ status: "frightened" } as never);
    expect(frameSounds(s, paceFrames(s, [a]).frames[0])[0]).toEqual({
      kind: "weakHit",
    });
  });

  it.each(["chargeRelease", "knockout"] as const)(
    "sounds %s with the state change",
    async (cue) => {
      vi.useFakeTimers();
      const s = freshSession(1),
        actor = s.run.team.find((u) => u.id === "Ve")!;
      if (cue === "chargeRelease") actor.charge = "M1";
      const f = raw(s.run, {
        kind: "hit",
        actorId: actor.id,
        targetId: "M1",
        moveName: actor.moves[0].name,
      });
      f.team.find((u) => u.id === actor.id)!.charge = null;
      f.enemies[0].hp = cue === "knockout" ? 0 : f.enemies[0].hp - 3;
      script(s, [f]);
      mount(s);
      fireEvent.click(screen.getByRole("button", { name: "Pass" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(180);
      });
      expect(emitted).toHaveBeenCalledWith(
        { kind: cue },
        expect.objectContaining({ landed: "true" })
      );
    }
  );

  it("shares the stored mute preference, unlocks only on gestures, and disposes audio", async () => {
    localStorage.setItem(SOUND_STORAGE_KEY, "true");
    const r = mount();
    expect(emitted).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Begin" }));
    expect(emitted).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Unmute sound" }));
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("false");
    expect(kinds()).toContain("tap");
    fireEvent.click(screen.getByRole("button", { name: "Mute sound" }));
    emitted.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(emitted).not.toHaveBeenCalled();
    r.unmount();
    expect(
      vi
        .mocked(createPowerworksSound)
        .mock.results.some((r) => r.value.dispose.mock.calls.length > 0)
    ).toBe(true);
  });
  it("lets the player mute in the briefing before entering the first sector", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: "Mute sound" }));
    fireEvent.click(screen.getByRole("button", { name: "Begin" }));
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(emitted).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Unmute sound" })).toBeVisible();
  });

  it.each(["camp", "won", "lost"] as const)(
    "sounds the %s arrival with the result and updates the header",
    async (phase) => {
      vi.useFakeTimers();
      const s = freshSession(1),
        f = raw(s.run, { kind: "result" });
      script(s, [f], phase);
      const r = mount(s);
      fireEvent.click(screen.getByRole("button", { name: "Pass" }));
      const cue =
        phase === "camp"
          ? "sectorCleared"
          : phase === "won"
          ? "victory"
          : "defeat";
      expect(kinds()).not.toContain(cue);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(180);
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(400);
      });
      expect(emitted).toHaveBeenCalledWith(
        { kind: cue },
        expect.objectContaining({ phase })
      );
      expect(
        r.container.querySelector("[data-preview-help]")
      ).not.toHaveTextContent("Choose a key");
      expect(
        r.container.querySelector("[data-preview-help]")
      ).toHaveTextContent(
        phase === "camp"
          ? "Sector cleared"
          : phase === "won"
          ? "Facility cleared"
          : "Squad defeated"
      );
      expect(track).toHaveBeenCalledWith("powerworks_encounter_finished", {
        index: 1,
        result: phase === "lost" ? "defeat" : "victory",
      });
      if (phase !== "camp")
        expect(track).toHaveBeenCalledWith(
          "powerworks_run_finished",
          expect.objectContaining({
            result: phase === "won" ? "victory" : "defeat",
          })
        );
    }
  );

  it("sounds boss arrival only as Continue opens the boss sector and announces your turn", () => {
    const s = freshSession(1);
    s.run.phase = "camp";
    s.run.room = 2;
    vi.mocked(applyCommand).mockReturnValueOnce({
      session: { ...s, run: { ...s.run, phase: "planning", room: 3 } },
      frames: [],
    });
    mount(s);
    expect(emitted).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(kinds()).toContain("bossArrives");
    expect(kinds()).toContain("yourTurn");
  });

  it("collapses reduced-motion cues once and never replays skipped impacts", async () => {
    vi.stubGlobal("matchMedia", () => ({
      matches: true,
      addEventListener() {},
      removeEventListener() {},
    }));
    const s = freshSession(1),
      f = raw(s.run, { kind: "ward", actorId: "Ve", targetId: "Ve" });
    script(s, [f]);
    mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    await act(async () => {});
    expect(kinds().filter((k) => k === "guard")).toHaveLength(1);
    expect(kinds()).toContain("yourTurn");
  });

  it("handles actual cross-sector frames with new enemy IDs through boss arrival", async () => {
    vi.stubGlobal("matchMedia", () => ({
      matches: true,
      addEventListener() {},
      removeEventListener() {},
    }));
    const actual = await vi.importActual<typeof import("./session")>(
      "./session"
    );
    let s = freshSession(1);
    while (!(s.run.phase === "camp" && s.run.room === 2)) {
      s = actual.applyCommand(
        s,
        s.run.phase === "camp"
          ? { kind: "continue" }
          : {
              kind: "act",
              opportunity: s.run.active!.opportunity,
              order: greedyBlendPolicy(s.run),
            }
      ).session;
    }
    const r = mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await act(async () => {});
    expect(r.container.querySelector("main")).toHaveAttribute(
      "data-phase",
      "planning"
    );
    expect(kinds().filter((k) => k === "bossArrives")).toHaveLength(1);
  });

  it("does not replay skipped impacts", async () => {
    vi.useFakeTimers();
    const s = freshSession(1),
      f = raw(s.run, { kind: "ward", actorId: "Ve", targetId: "Ve" });
    script(s, [f]);
    mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(kinds()).not.toContain("guard");
  });
  it("sounds manual inspection impacts under reduced motion without replaying them", () => {
    vi.stubGlobal("matchMedia", () => ({
      matches: true,
      addEventListener() {},
      removeEventListener() {},
    }));
    const s = freshSession(1),
      f = raw(s.run, { kind: "ward", actorId: "Ve", targetId: "Ve" });
    script(s, [f]);
    mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Inspect" }));
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(kinds()).not.toContain("guard");
    fireEvent.click(screen.getByRole("button", { name: "Next beat" }));
    expect(emitted).toHaveBeenCalledWith(
      { kind: "guard" },
      expect.objectContaining({ landed: "true" })
    );
    fireEvent.click(screen.getByRole("button", { name: "Next beat" }));
    expect(kinds().filter((k) => k === "guard")).toHaveLength(1);
  });
  it("sounds the boss on the frame that opens its sector before the decision handoff", async () => {
    vi.useFakeTimers();
    const actual = await vi.importActual<typeof import("./session")>(
      "./session"
    );
    let s = freshSession(1);
    while (!(s.run.phase === "camp" && s.run.room === 2)) {
      s = actual.applyCommand(
        s,
        s.run.phase === "camp"
          ? { kind: "continue" }
          : {
              kind: "act",
              opportunity: s.run.active!.opportunity,
              order: greedyBlendPolicy(s.run),
            }
      ).session;
    }
    vi.mocked(applyCommand).mockReturnValueOnce(
      actual.applyCommand(s, { kind: "continue" })
    );
    const r = mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(kinds()).not.toContain("bossArrives");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180);
    });
    expect(r.container.querySelector("header")).toHaveTextContent("Sector 4/4");
    expect(kinds().filter((k) => k === "bossArrives")).toHaveLength(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(400);
    });
    expect(kinds().filter((k) => k === "bossArrives")).toHaveLength(1);
  });
});

describe("pass 7 plain language and run events", () => {
  it("uses the exact approved briefing and starts a blend run once on Begin", () => {
    mount();
    expect(
      screen.getByText(
        "Fight your way through the dungeon, one battle at a time, and take down the boss."
      )
    ).toBeVisible();
    expect(track).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Begin" }));
    expect(track).toHaveBeenCalledExactlyOnceWith("powerworks_run_started", {
      mode: "blend",
      pace: "standard",
    });
    expect(kinds()).toEqual(["tap", "runStart", "yourTurn"]);
  });
  it("uses spaced odds, defined turn marks, complete use limits and readable captions", () => {
    const r = mount(freshSession(1));
    const text = r.container.textContent!;
    expect(text).not.toMatch(
      /\d+t\b|%\d|\bOnce\b|\brepeatable\b|\bbrief\b|\bKO\b|\bXP\b/
    );
    fireEvent.click(screen.getByRole("button", { name: "Details for Toothed Swarm" }));
    expect(screen.getByRole("dialog")).toHaveTextContent(/rests 1 own turn/i);
    fireEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);
    const s = freshSession(1).run;
    const f = raw(s, {
      kind: "status",
      actorId: "H",
      targetId: "M1",
      moveName: "Slowing Field",
      status: "slowed",
      remaining: 2,
    });
    expect(frameWords(s, f)).toBe(
      "Hippochamp's Slowing Field slows Crawler M1 for 2 turns."
    );
    expect(percent(null)).toBe("?");
    expect(threatHP(undefined, "Ve", "M1")).toBe("?");
  });
  it("shows roll numbers only during Inspect and in the Record", async () => {
    vi.useFakeTimers();
    const s = freshSession(1),
      f = raw(s.run, {
        kind: "status",
        actorId: "H",
        targetId: "M1",
        moveName: "Slowing Field",
        status: "slowed",
        remaining: 2,
      });
    f.roll = {
      actorId: "H",
      targetId: "M1",
      status: "slowed",
      roll: 23.5,
      chance: 75,
      applied: true,
    };
    const after = script(s, [f]);
    after.record.push({
      id: "roll",
      room: 0,
      text: frameWords(s.run, f),
      frame: f,
    });
    mount(s);
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180);
    });
    expect(screen.queryByText(/Roll 23.5/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Inspect" }));
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.getByText(/Roll 23.5/)).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    fireEvent.click(screen.getByRole("button", { name: "Record" }));
    expect(screen.getByText(/Roll 23.5/)).toBeVisible();
    expect(track).not.toHaveBeenCalled();
  });
  it("has no new run event when restoring and reports retreat once", () => {
    const s = freshSession(1);
    s.run.phase = "camp";
    mount(s);
    expect(track).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Retreat" }));
    fireEvent.click(screen.getByRole("button", { name: "Retreat" }));
    expect(track).toHaveBeenCalledExactlyOnceWith(
      "powerworks_run_finished",
      expect.objectContaining({ result: "retreat", encounters_cleared: 1 })
    );
  });
});
