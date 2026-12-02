import React from "react";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createTurnRun, turnCommand, roomsFor, DEFAULT_RULES, ENEMY_HP_FACTOR, PILLAR_SAVE_VERSION, type PEvent } from "@xalians/rules/dungeon/pillars";
import { Playback, beatTiming } from "./playback";
import { playback, type Beat } from "./view";
import { beatSounds } from "./sound";
import PowerworksTurnsPage from "./powerworksTurnsPage";
import { createPowerworksSound, SOUND_STORAGE_KEY } from "@/lib/sfx/powerworksSound";
import type { SoundEvent } from "@/lib/sfx/powerworksSound";

vi.mock("@/lib/sfx/powerworksSound", async (original) => {
  const module = await original<typeof import("@/lib/sfx/powerworksSound")>();
  return { ...module, createPowerworksSound: vi.fn(() => {
    const engine = module.createPowerworksSound();
    engine.play = vi.fn(engine.play);
    engine.unlock = vi.fn(engine.unlock);
    engine.stop = vi.fn(engine.stop);
    return engine;
  }) };
});

afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); vi.clearAllMocks(); localStorage.clear(); });
const rules = { ...DEFAULT_RULES, rooms: "roles" as const, timeline: "round" as const, enemyHpFactor: ENEMY_HP_FACTOR };
const before = () => createTurnRun(1, "starter", rules).state;

describe("turn sound adapter", () => {
  it("maps scripted hits, support, failure, redirects and knockouts without inventing pass cues", () => {
    const run = before(), actor = run.active!, target = run.enemies[0].id;
    const events: PEvent[] = [
      { kind: "hit", actor, target, move: "Strike", amount: 60, absorbed: 0, step: 2, fell: true },
      { kind: "hit", actor, target, move: "Strike", amount: 0, absorbed: 10, step: 1, fell: false },
      { kind: "heal", actor, target: actor, move: "Mend", amount: 3 },
      { kind: "shield", actor, target: actor, move: "Guard", amount: 3 },
      { kind: "hinder", actor, target, move: "Hinder", amount: 3 },
      { kind: "delay", actor, target, move: "Delay", amount: 0 },
      { kind: "boost", actor, target: actor, move: "Boost", amount: 3 },
      { kind: "lapsed", actor, move: "Guard" },
      { kind: "redirect", actor, from: target, to: actor },
      { kind: "pass", actor },
    ];
    const beats = playback(run, events);
    expect(beatSounds(beats)).toEqual([
      { kind: "hit", size: 1, strong: true }, { kind: "weakHit" },
      { kind: "heal" }, { kind: "guard" }, { kind: "statusApplied" }, { kind: "statusResisted" },
      { kind: "statusApplied" }, { kind: "statusResisted" },
    ]);
    expect(beatSounds(beats, "settle")).toEqual([{ kind: "knockout" }]);
    expect(beatSounds(beats, "approach")).toEqual([{ kind: "intentChanged" }]);
    expect(beatSounds([{ ...beats[0], weakened: 10 }])[0].kind).toBe("weakHit");
  });
});

describe("playback audio timing", () => {
  const script = () => {
    const run = before();
    const result = turnCommand(run, { kind: "act", order: { move: -2, target: run.active! } });
    return playback(run, result.events);
  };
  it.each([1, 2] as const)("emits the scripted cues on the visual impact at %sx", async (speed) => {
    vi.useFakeTimers();
    const beats = script(), impact = vi.fn(), visual = vi.fn();
    render(<Playback beats={beats} speed={speed} reducedMotion={false} skip={false} onBeat={visual} onCue={(i, phase) => { if (phase === "impact") impact(beatSounds([beats[i]], phase)); }} onDone={() => {}} />);
    const { impactMs, beatMs } = beatTiming(speed, false);
    await act(async () => { vi.advanceTimersByTime(impactMs - 1); });
    expect(impact).not.toHaveBeenCalled();
    await act(async () => { vi.advanceTimersByTime(1); });
    expect(visual).toHaveBeenLastCalledWith(0, "impact");
    expect(impact).toHaveBeenLastCalledWith(beatSounds([beats[0]]));
    for (let i = 1; i < beats.length; i++) {
      await act(async () => { vi.advanceTimersByTime(beatMs - impactMs); });
      await act(async () => { vi.advanceTimersByTime(impactMs); });
      expect(impact.mock.calls[i][0]).toEqual(beatSounds([beats[i]]));
    }
  });

  it("does not replay an impact after a speed change and silences all remaining Skip cues", async () => {
    vi.useFakeTimers();
    const beats = script(), impact = vi.fn(), done = vi.fn(), hold = vi.fn();
    const props = { beats, reducedMotion: false, onBeat: vi.fn(), onCue: (i: number, phase: string) => { if (phase === "impact") impact(i); }, onDone: done, onHold: hold, holdMs: 1500 };
    const { rerender } = render(<Playback {...props} speed={1} skip={false} />);
    await act(async () => { vi.advanceTimersByTime(600); });
    expect(impact).toHaveBeenCalledTimes(1);
    rerender(<Playback {...props} speed={2} skip={false} />);
    await act(async () => { vi.advanceTimersByTime(300); });
    expect(impact).toHaveBeenCalledTimes(1);
    rerender(<Playback {...props} speed={2} skip />);
    expect(done).toHaveBeenCalled();
    expect(impact).toHaveBeenCalledTimes(1);
    expect(hold).not.toHaveBeenCalled();
  });

  it("keeps sound with reduced motion, including StrictMode's repeated effect", () => {
    const beats = script(), impact = vi.fn();
    render(<React.StrictMode><Playback beats={beats} speed={1} reducedMotion skip={false} onBeat={() => {}} onCue={(i, phase) => impact(i, phase)} onDone={() => {}} /></React.StrictMode>);
    expect(impact).toHaveBeenCalledTimes(beats.length * 3);
  });

  it.each([1, 2] as const)("matches redirected intent at approach and knockout at settle at %sx", async (speed) => {
    vi.useFakeTimers();
    const run = before(), actor = run.active!, target = run.enemies[0].id;
    const beats = playback(run, [
      { kind: "redirect", actor, from: target, to: actor },
      { kind: "hit", actor, target, move: "Strike", amount: 60, absorbed: 0, step: 2, fell: true },
    ]);
    const cues = vi.fn(), visual = vi.fn(), held = vi.fn();
    render(<React.StrictMode><Playback beats={beats} speed={speed} reducedMotion={false} skip={false} knockouts={[false, true]} holdMs={1500} onBeat={visual} onCue={(i, phase) => { for (const event of beatSounds([beats[i]], phase)) cues(event.kind, phase); }} onHold={held} onDone={() => {}} /></React.StrictMode>);
    expect(cues.mock.calls).toEqual([["intentChanged", "approach"]]);
    const { beatMs, impactMs } = beatTiming(speed, false);
    await act(async () => { vi.advanceTimersByTime(beatMs); });
    await act(async () => { vi.advanceTimersByTime(impactMs); });
    expect(cues.mock.calls).toEqual([["intentChanged", "approach"], ["hit", "impact"]]);
    await act(async () => { vi.advanceTimersByTime(500); });
    expect(visual).toHaveBeenLastCalledWith(1, "settle");
    expect(cues.mock.calls).toEqual([["intentChanged", "approach"], ["hit", "impact"], ["knockout", "settle"]]);
    await act(async () => { vi.advanceTimersByTime(beatMs + 800 / speed); });
    expect(held).toHaveBeenCalledOnce();
  });
});

describe("game sound controls and handoff", () => {
  const engine = () => vi.mocked(createPowerworksSound).mock.results.at(-1)!.value;
  it("plays runStart once when Begin admits the squad, and never on a resumed run", () => {
    const page = render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    expect(engine().play).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /^Begin/ }));
    expect(vi.mocked(engine().play).mock.calls.filter(([event]: [SoundEvent]) => event.kind === "runStart")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: /Guide/ }));
    fireEvent.click(within(screen.getByRole("dialog", { name: "Guide" })).getByRole("button", { name: "Close" }));
    expect(vi.mocked(engine().play).mock.calls.filter(([event]: [SoundEvent]) => event.kind === "runStart")).toHaveLength(1);
    page.unmount();
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    expect(screen.queryByRole("button", { name: /^Begin/ })).toBeNull();
    expect(engine().play).not.toHaveBeenCalled();
  });

  it.each([false, true])("plays bossArrives only when Continue opens the final sector (boss: %s)", (boss) => {
    const state = before();
    state.phase = "camp";
    state.room = boss ? roomsFor(state.rules).length - 2 : 0;
    localStorage.setItem("xalians.powerworks.turns.v1", JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    expect(engine().play).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /^Continue/ }));
    const calls = vi.mocked(engine().play).mock.calls.filter(([event]: [SoundEvent]) => event.kind === "bossArrives");
    expect(calls).toHaveLength(boss ? 1 : 0);
    const saved = JSON.parse(localStorage.getItem("xalians.powerworks.turns.v1")!).state;
    expect(saved.room).toBe(state.room + 1);
    fireEvent.click(screen.getByRole("button", { name: /Guide/ }));
    expect(vi.mocked(engine().play).mock.calls.filter(([event]: [SoundEvent]) => event.kind === "bossArrives")).toHaveLength(boss ? 1 : 0);
  });

  it("unlocks on the first click, remembers mute, and triggers scripted visual impacts plus handoff", async () => {
    vi.useFakeTimers();
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    expect(engine().unlock).not.toHaveBeenCalled();
    expect(engine().play).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /^Begin/ }));
    expect(engine().unlock).toHaveBeenCalledOnce();
    expect(engine().play).toHaveBeenCalledWith({ kind: "yourTurn" });
    fireEvent.click(screen.getByRole("button", { name: "Mute sound" }));
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(screen.getByRole("button", { name: "Unmute sound" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Unmute sound" }));
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("false");
    const saved = JSON.parse(localStorage.getItem("xalians.powerworks.turns.v1")!).state;
    const result = turnCommand(saved, { kind: "act", order: { move: -2, target: saved.active } });
    const expected = beatSounds(playback(saved, result.events));
    vi.mocked(engine().play).mockClear();
    fireEvent.click(screen.getByRole("button", { name: /^Pass$/ }));
    for (let i = 0; i < 45; i++) await act(async () => { vi.advanceTimersByTime(500); });
    const calls = vi.mocked(engine().play).mock.calls.map(([event]: [SoundEvent]) => event);
    for (const event of expected) expect(calls).toContainEqual(event);
    expect(calls).toContainEqual({ kind: "yourTurn" });
  });

  it("Skip stops tails and emits no impact or handoff cues", () => {
    vi.useFakeTimers();
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /^Begin/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Pass$/ }));
    vi.mocked(engine().play).mockClear();
    fireEvent.click(screen.getByRole("button", { name: /Skip/ }));
    expect(engine().stop).toHaveBeenCalledOnce();
    expect(engine().play).not.toHaveBeenCalled();
  });

  it("keeps mute in the active dialog's focus boundary while playback continues", async () => {
    vi.useFakeTimers();
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /^Begin/ }));
    fireEvent.click(screen.getByRole("button", { name: /^Pass$/ }));
    fireEvent.click(screen.getByRole("button", { name: /Guide/ }));
    const guide = screen.getByRole("dialog", { name: "Guide" });
    const mute = within(guide).getByRole("button", { name: "Mute sound" });
    expect(mute.closest("[inert]")).toBeNull();
    fireEvent.click(mute);
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(within(guide).getByRole("button", { name: "Unmute sound" })).toBeTruthy();
    // Tab stays inside the dialog, and closing restores the top-bar control.
    within(guide).getByRole("button", { name: "Unmute sound" }).focus();
    fireEvent.keyDown(window, { key: "Tab" });
    expect(guide.contains(document.activeElement)).toBe(true);
    await act(async () => { vi.advanceTimersByTime(600); });
    fireEvent.click(within(guide).getByRole("button", { name: "Close" }));
    expect(screen.getByRole("button", { name: "Unmute sound" }).closest("header")).toBeTruthy();
  });

  it.each(["Briefing", "Camp"])("makes sound reachable inside %s", (dialogName) => {
    if (dialogName === "Camp") {
      const state = before();
      state.phase = "camp";
      state.team[0].hp = 0;
      localStorage.setItem("xalians.powerworks.turns.v1", JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    }
    render(<MemoryRouter><PowerworksTurnsPage /></MemoryRouter>);
    const dialog = screen.getByRole("dialog", { name: dialogName });
    fireEvent.click(within(dialog).getByRole("button", { name: "Mute sound" }));
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(within(dialog).getByRole("button", { name: "Unmute sound" })).toBeTruthy();
  });
});
