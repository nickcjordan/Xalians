import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, cleanup, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import PowerworksTurnsPage from "./powerworksTurnsPage";
import { MarkChips } from "./plate";
import { createTurnRun, turnCommand, DEFAULT_RULES, ENEMY_HP_FACTOR, PILLAR_SAVE_VERSION, STALLED_LOG } from "@xalians/rules/dungeon/pillars";
import { playback, recordEntries } from "./view";

const SAVE_KEY = "xalians.powerworks.turns.v1";
const RULES = { ...DEFAULT_RULES, rooms: "roles" as const, timeline: "round" as const, enemyHpFactor: ENEMY_HP_FACTOR };

beforeEach(() => {
  cleanup();
  localStorage.clear();
  window.history.pushState({}, "", "/powerworks");
});

const mount = () =>
  render(
    <MemoryRouter>
      <PowerworksTurnsPage />
    </MemoryRouter>
  );

describe("Record completion under StrictMode", () => {
  it.each(["reduced motion", "Skip", "normal playback"])("records each command's beats once with %s", async (mode) => {
    vi.useFakeTimers();
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: mode === "reduced motion" && query === "(prefers-reduced-motion: reduce)",
      addEventListener: () => {},
      removeEventListener: () => {},
    }));
    try {
      render(<React.StrictMode><MemoryRouter><PowerworksTurnsPage /></MemoryRouter></React.StrictMode>);
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
      const expectedRecord: ReturnType<typeof recordEntries> = [];
      // A later command can legitimately repeat the same words. Compare every entry to
      // the command's actual beats, rather than removing matching lines from the Record.
      for (let i = 0; i < 5; i++) {
        const before = JSON.parse(localStorage.getItem(SAVE_KEY)!).state;
        const result = turnCommand(before, { kind: "act", order: { move: -2, target: before.active } });
        expectedRecord.push(...recordEntries(before.room, playback(before, result.events)));
        await act(async () => { fireEvent.click(screen.getByRole("button", { name: /^Pass$/ })); });
        if (mode === "Skip") {
          await act(async () => { fireEvent.click(screen.getByRole("button", { name: /skip to your next turn/i })); });
        }
        for (let beat = 0; beat < 20 && document.querySelector(".pwt")?.getAttribute("data-busy") === "true"; beat++) {
          await act(async () => { await vi.runOnlyPendingTimersAsync(); });
        }
        const saved = JSON.parse(localStorage.getItem(SAVE_KEY)!);
        expect(saved.state).toEqual(result.state);
        expect(saved.record).toEqual(expectedRecord);
      }
      expect(expectedRecord.filter((entry) => entry.words === expectedRecord[0].words).length).toBeGreaterThan(1);
    } finally {
      cleanup();
      vi.useRealTimers();
      vi.unstubAllGlobals();
    }
  });
});

describe("turn overlays", () => {
  it.each(["Guide", "Record", "Restart"])("%s blocks background moves and restores the selection on close", (name) => {
    const { state } = createTurnRun(1, "starter", RULES);
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    const { container } = mount();
    const moves = Array.from(container.querySelectorAll<HTMLButtonElement>(".pwt-moves .pwt-key"));
    const attack = moves.find((b) => b.classList.contains("attack"))!;
    fireEvent.click(attack);
    expect(attack).toHaveClass("selected");
    const saved = localStorage.getItem(SAVE_KEY);
    const trigger = screen.getByRole("button", { name });
    trigger.focus();
    fireEvent.click(trigger);
    for (const move of moves) fireEvent.click(move);
    fireEvent.click(container.querySelector<HTMLButtonElement>(".pwt-pass")!);
    fireEvent.keyDown(window, { key: "p" });
    expect(container.querySelector(".pwt-stage")).toHaveAttribute("inert");
    expect(attack).toHaveClass("selected");
    expect(localStorage.getItem(SAVE_KEY)).toBe(saved);
    fireEvent.click(screen.getByRole("button", { name: name === "Restart" ? "Cancel" : "Close" }));
    expect(container.querySelector(".pwt-stage")).not.toHaveAttribute("inert");
    expect(attack).toHaveClass("selected");
    expect(document.activeElement).toBe(trigger);
  });

  it.each(["won", "lost", "retreated", "forced"] as const)("opens the %s run's Record above its ending and closes back to it", (endingKind) => {
    const { state } = createTurnRun(1, "starter", RULES);
    const record = [{ room: 0, round: 1, actor: state.team[0].id, words: "A companion passed.", event: { kind: "pass", actor: state.team[0].id } }];
    const phase = endingKind === "forced" ? "retreated" : endingKind;
    const log = endingKind === "forced" ? [STALLED_LOG] : state.log;
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state: { ...state, phase, log }, record }));
    mount();
    const ending = screen.getByRole("dialog", { name: "Expedition report" });
    const trigger = within(ending).getByRole("button", { name: "Record" });
    trigger.focus();
    fireEvent.click(trigger);
    const panel = screen.getByRole("dialog", { name: "Record" });
    expect(within(panel).getByText(record[0].words)).toBeInTheDocument();
    expect(ending.closest(".pwt-overlay")).toHaveAttribute("inert");
    fireEvent.click(within(panel).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog", { name: "Record" })).toBeNull();
    expect(screen.getByRole("dialog", { name: "Expedition report" })).toBe(ending);
    expect(document.activeElement).toBe(trigger);
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).record).toEqual(record);
  });
});

/** The move keys the active companion can use now. */
const keys = (c: HTMLElement) => Array.from(c.querySelectorAll<HTMLButtonElement>(".pwt-moves button.pwt-key, .pwt-keybar button.pwt-key")).filter((b) => !b.disabled);
/** The enemy plates the selected key can be used on. */
const targets = (c: HTMLElement) => Array.from(c.querySelectorAll<HTMLElement>(".pwt-row.enemies .pwt-plate.pickable"));
/** Use a key the way a player does: press it, then, when it waits for a target, an enemy plate. */
async function useKey(c: HTMLElement, key: HTMLButtonElement | undefined = keys(c).find((k) => k.classList.contains("attack")) ?? keys(c)[0]) {
  await act(async () => {
    fireEvent.click(key!);
  });
  const plate = targets(c)[0];
  if (plate) {
    await act(async () => {
      fireEvent.click(plate);
    });
  }
}

describe("Powerworks turn by turn", () => {
  it("renders the first turn with four move keys for the active companion", () => {
    const { container } = mount();
    // Four move keys plus Pass.
    expect(container.querySelectorAll(".pwt-moves button.pwt-key, .pwt-keybar button.pwt-key").length).toBe(4);
    expect(screen.getByRole("button", { name: "Pass" })).toBeInTheDocument();
  });

  it("the moves stand on the stage above the acting companion; there is no bottom bar on a desktop", () => {
    const { container } = mount();
    const c = container as HTMLElement;
    expect(c.querySelector(".pwt-keybar")).toBeNull();
    const menu = c.querySelector(".pwt-stage .pwt-moves");
    expect(menu).toBeTruthy();
    expect(menu!.querySelectorAll("button.pwt-key").length).toBe(4);
    expect(menu!.querySelector(".pwt-pass")).toBeTruthy();
    // One menu, named for the acting companion.
    expect(c.querySelectorAll(".pwt-moves").length).toBe(1);
    expect(menu!.getAttribute("aria-label")).toMatch(/moves$/);
  });

  it("the menu is gone while the enemies act; Speed and Skip sit in the top bar", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    await useKey(c);
    expect(c.querySelector(".pwt-moves")).toBeNull();
    expect(c.querySelector(".pwt-top .pwt-playtools")).toBeTruthy();
    expect(c.querySelector("[data-turn-banner]")!.hasAttribute("data-playing")).toBe(true);
  });

  it("rule 4 and 5: a move card is a verb and a number with no glyph, and no hover tip ever appears", () => {
    const { container } = mount();
    const c = container as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    const cards = Array.from(c.querySelectorAll<HTMLButtonElement>(".pwt-moves button.pwt-key"));
    expect(cards.length).toBe(4);
    for (const card of cards) {
      expect(card.classList.contains("menu")).toBe(true);
      // The first act is the main one, each act is a verb then a number, and the accessible name says them.
      const acts = Array.from(card.querySelectorAll<HTMLElement>(".pwt-act"));
      expect(acts.length).toBeGreaterThan(0);
      expect(acts[0].classList.contains("main")).toBe(true);
      for (const a of acts) {
        expect(a.getAttribute("data-verb")).toMatch(/^(strike|sweep|mend|guard|boost|weaken|slow)$/);
        expect(a.querySelector(".pwt-act-verb")!.textContent).toBe(a.getAttribute("data-verb"));
        expect(a.querySelector(".pwt-act-n")!.getAttribute("data-n")).toMatch(/^\d+$/);
      }
      expect(card.getAttribute("aria-label")).toMatch(/^\d\. .+: (strike|sweep|mend|guard|boost|weaken|slow) \d+/);
      // No glyph on a card: the impact mark and the swords belong to enemy hits.
      expect(card.querySelector("svg")).toBeNull();
    }
    // Hovering or focusing a card adds no tip.
    fireEvent.pointerMove(window, { clientX: 300, clientY: 300 });
    fireEvent.mouseMove(cards[0]);
    fireEvent.focus(cards[0]);
    expect(c.querySelector("[data-moves-tip]")).toBeNull();
    expect(c.querySelector(".pwt-moves-tip")).toBeNull();
    expect(c.querySelector(".pwt-moves")!.querySelectorAll("p").length).toBe(0);
  });

  it("a card never repeats a number per enemy, and the move menu carries no note", () => {
    const { container } = mount();
    expect(container.querySelectorAll(".pwt-cell").length).toBe(0);
    expect(container.querySelector(".pwt-moves .pwt-note")).toBeNull();
  });

  it("an enemy's committed hit is a tag on the companion it will land on, never a chip on the enemy", () => {
    const { container } = mount();
    const c = container as HTMLElement;
    const enemies = c.querySelectorAll(".pwt-row.enemies .pwt-plate");
    // The old chip and the "can fall" mark are gone.
    expect(c.querySelector(".pwt-intent")).toBeNull();
    expect(c.querySelector(".pwt-ko")).toBeNull();
    // Each standing enemy has a tag on a companion's plate; its words name the enemy's letter, the companion and the number.
    const tags = Array.from(c.querySelectorAll<HTMLElement>(".pwt-row.squad .pwt-threat.attack"));
    expect(tags.length).toBeGreaterThanOrEqual(enemies.length);
    tags.forEach((tag) => {
      expect(tag.getAttribute("aria-label")).toMatch(/^[A-F]'s next hit on .+: (\d+|no effect)/);
      expect(tag.getAttribute("title")).toBe(tag.getAttribute("aria-label"));
      // no visible words: a letter box, the impact glyph, the number
      expect(tag.querySelector(".pwt-threat-letter")!.textContent).toMatch(/^[A-F]$/);
      expect(tag.querySelector(".pwt-impact")).toBeTruthy();
    });
    // An enemy's own plate names no companion.
    const squadNames = Array.from(c.querySelectorAll(".pwt-row.squad .pwt-name")).map((n) => n.textContent!.trim());
    c.querySelectorAll(".pwt-row.enemies .pwt-plaque").forEach((p) => squadNames.forEach((n) => expect(p.textContent).not.toContain(n)));
    expect(c.querySelectorAll(".pwt-row.enemies .pwt-threat.attack").length).toBe(0);
    // The matchup is said once per enemy, against the acting companion.
    expect(c.querySelectorAll(".pwt-row.enemies .pwt-match").length).toBeGreaterThan(0);
  });

  it("acting is a key, then an enemy: it plays a turn and advances the round strip", async () => {
    const { container } = mount();
    await useKey(container as HTMLElement);
    // Playback runs; the banner's Skip jumps straight to the next hand-off to the player.
    const skip = await screen.findByRole("button", { name: /skip to your next turn/i });
    await act(async () => {
      fireEvent.click(skip);
    });
    // Skip lives in the key bar only while beats play: back on the player's turn it is gone.
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: /skip to your next turn/i })).toBeNull();
    });
  });

  it("round 3: every plate carries its element, and the rail numbers the order after NEXT", () => {
    const { container } = mount();
    const plates = container.querySelectorAll(".pwt-plate");
    expect(plates.length).toBeGreaterThan(0);
    plates.forEach((pl) => expect(pl.querySelector(".pwt-el[data-element]")).toBeTruthy());
    // The acting companion is not repeated in a bar: its moves stand on the stage above it.
    expect(container.querySelector(".pwt-keybar-portrait")).toBeNull();
    const laters = Array.from(container.querySelectorAll('[data-slot][data-state="later"] .pwt-rail-order')).map((n) => Number(n.textContent));
    // Counted from NOW (1) and NEXT (2): the first numbered slot is 3, then rising by one.
    if (laters.length) {
      expect(laters[0]).toBe(3);
      laters.forEach((n, i) => expect(n).toBe(3 + i));
    }
  });

  it("hovering a key shows what it would change on each enemy's plate, in its health row; choosing it keeps them and lets a plate be pressed", () => {
    const { container } = mount();
    const c = container as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    const key = c.querySelector<HTMLButtonElement>(".pwt-moves button.pwt-key.attack, .pwt-keybar button.pwt-key.attack")!;
    fireEvent.pointerMove(window, { clientX: 300, clientY: 300 });
    fireEvent.mouseMove(key);
    const shown = c.querySelectorAll(".pwt-row.enemies [data-health-preview]");
    expect(shown.length).toBe(c.querySelectorAll(".pwt-row.enemies .pwt-plate").length);
    fireEvent.mouseLeave(key);
    expect(c.querySelectorAll(".pwt-stage [data-health-preview]").length).toBe(0);
    // Choosing it keeps the numbers and makes the enemy plates pressable.
    fireEvent.click(key);
    expect(key.getAttribute("aria-pressed")).toBe("true");
    expect(c.querySelector(".pwt-banner-line")!.textContent).toMatch(/^Now choose a target\./);
    expect(c.querySelectorAll(".pwt-row.enemies [data-health-preview]").length).toBeGreaterThan(0);
    expect(targets(c).length).toBeGreaterThan(0);
    // The pointer on a plate rings it; a unit the key cannot name steps back.
    const plate = targets(c)[0];
    fireEvent.mouseMove(plate);
    expect(plate.className).toContain("targeted");
    expect(c.querySelectorAll(".pwt-row.squad .pwt-plate.off-target").length).toBeGreaterThan(0);
    // The unit acting is never stepped back while its own key is chosen.
    expect(c.querySelector(".pwt-row.squad .pwt-plate.active")!.className).not.toContain("off-target");
    // Pressing the chosen key again backs out and clears the ring on the plate.
    fireEvent.click(key);
    expect(key.getAttribute("aria-pressed")).toBe("false");
    expect(c.querySelectorAll(".pwt-plate.targeted").length).toBe(0);
    fireEvent.click(key);
    fireEvent.mouseMove(targets(c)[0]);
    // Escape puts the key back.
    fireEvent.keyDown(window, { key: "Escape" });
    expect(c.querySelectorAll(".pwt-plate.targeted").length).toBe(0);
    expect(key.getAttribute("aria-pressed")).toBe("false");
    expect(c.querySelectorAll(".pwt-stage [data-health-preview]").length).toBe(0);
  });

  it("the header's revive count says the revives are for the camp, not for now", () => {
    const { container } = mount();
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    const r = (container as HTMLElement).querySelector(".pwt-revives")!;
    expect(r.querySelector(".pwt-revives-full")!.textContent).toMatch(/^Revives left \d+ · at camp$/);
    expect(r.querySelector(".pwt-revives-short")!.textContent).toMatch(/^Revive \d+ at camp$/);
  });

  it("the two hinders have two glyphs: an enemy's next hit cut (swords), your companion's next attack cut (falling line)", () => {
    const enemy = render(<MarkChips marks={{ shield: 0, boost: 0, hinder: 6 }} side="enemy" />).container;
    const mine = render(<MarkChips marks={{ shield: 0, boost: 0, hinder: 6 }} />).container;
    expect(enemy.querySelector(".pwt-chip.hit-cut svg")!.getAttribute("class")).toContain("lucide-swords");
    expect(mine.querySelector(".pwt-chip.own-cut svg")!.getAttribute("class")).toContain("lucide-trending-down");
    expect(enemy.querySelector(".pwt-chip")!.getAttribute("aria-label")).toMatch(/its next hit/);
    expect(mine.querySelector(".pwt-chip")!.getAttribute("aria-label")).toMatch(/your next attack/);
  });

  it("the keyboard is a key (1 to 4), then an enemy (A to F)", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    const index = keys(c).find((k) => k.classList.contains("attack"))!.getAttribute("data-key")!;
    fireEvent.keyDown(window, { key: index });
    expect(c.querySelector(`.pwt-moves button.pwt-key[data-key="${index}"]`)!.getAttribute("aria-pressed")).toBe("true");
    await act(async () => {
      fireEvent.keyDown(window, { key: "a" });
    });
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("true");
  });

  it("round 3: while a move plays the key bar shows one playing card and speed is a labeled 1x/2x control", async () => {
    const { container } = mount();
    await useKey(container as HTMLElement);
    expect(container.querySelector("[data-playing]")).toBeTruthy();
    const seg = screen.getByRole("group", { name: "Playback speed" });
    const buttons = Array.from(seg.querySelectorAll("button"));
    expect(buttons.map((b) => b.textContent)).toEqual(["1x", "2x"]);
    expect(buttons[0].getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(buttons[1]);
    expect(buttons[1].getAttribute("aria-pressed")).toBe("true");
  });

  it("shows Continue when a saved state is in camp", () => {
    let { state } = createTurnRun(1, "starter", RULES);
    // Force the run into camp by clearing the enemies' health.
    state = { ...state, phase: "camp" as const };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    mount();
    expect(screen.getByRole("button", { name: /continue/i })).toBeInTheDocument();
  });

  it("carries the harness's stable hooks: banner, spotlight, busy and rail slots", () => {
    const { container } = mount();
    const banner = container.querySelector("[data-turn-banner]");
    expect(banner).toBeTruthy();
    expect(banner!.getAttribute("data-side")).toBe("squad");
    const stage = container.querySelector(".pwt-stage");
    expect(stage!.hasAttribute("data-spotlight")).toBe(true);
    expect(stage!.getAttribute("data-spotlight")).not.toBe("");
    const root = container.querySelector('[data-busy]')!;
    expect(root.getAttribute("data-busy")).toBe("false");
    const rail = container.querySelector("[data-rail]");
    expect(rail).toBeTruthy();
    const slots = rail!.querySelectorAll("[data-slot]");
    expect(slots.length).toBeGreaterThan(0);
    slots.forEach((slot) => {
      expect(["now", "next", "done", "down", "later"]).toContain(slot.getAttribute("data-state"));
    });
  });

  it("sets data-busy=true while a command's beats are playing, and marks the acting enemy's spotlight", async () => {
    const { container } = mount();
    await useKey(container as HTMLElement);
    const root = document.querySelector('[data-busy]')!;
    expect(root.getAttribute("data-busy")).toBe("true");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /skip to your next turn/i }));
    });
    await waitFor(() => expect(root.getAttribute("data-busy")).toBe("false"));
  });

  it("offers Retreat at camp and ends with its own 'withdrew' text, not the stall text", async () => {
    let { state } = createTurnRun(1, "starter", RULES);
    state = { ...state, phase: "camp" as const };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /^retreat$/i }));
    });
    // Round 5: Retreat asks once, like Restart: Cancel first and the default, the danger action outlined.
    const dialog = screen.getByRole("dialog", { name: "Retreat" });
    const buttons = Array.from(dialog.querySelectorAll("button"));
    expect(buttons[0].textContent).toBe("Cancel");
    expect(document.activeElement).toBe(buttons[0]);
    expect(buttons[1].className).toContain("pwt-danger");
    expect(dialog.textContent).toMatch(/after sector 1 of 4/);
    expect(dialog.textContent).toMatch(/keep the 0 XP/);
    expect(screen.queryByText("Squad withdrew")).toBeNull();
    await act(async () => {
      fireEvent.click(buttons[1]);
    });
    expect(screen.getByText("Squad withdrew")).toBeInTheDocument();
    expect(screen.queryByText(/new low/i)).toBeNull();
  });

  it("round 5: cancelling the retreat dialog leaves the camp as it was", () => {
    let { state } = createTurnRun(1, "starter", RULES);
    state = { ...state, phase: "camp" as const };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    mount();
    fireEvent.click(screen.getByRole("button", { name: /^retreat$/i }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog", { name: "Retreat" })).toBeNull();
    expect(screen.getByRole("dialog", { name: "Camp" })).toBeInTheDocument();
    expect(screen.queryByText("Squad withdrew")).toBeNull();
  });

  it("round 5: camp puts its actions on one row and sets Retreat apart in the danger style", () => {
    let { state } = createTurnRun(1, "starter", RULES);
    state = { ...state, phase: "camp" as const, room: 2, team: state.team.map((u, i) => (i === 0 ? { ...u, hp: 0 } : u)) };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    mount();
    const camp = screen.getByRole("dialog", { name: "Camp" });
    const row = camp.querySelector(".pwt-camp-actions")!;
    expect(Array.from(row.querySelectorAll("button:not([data-sound-toggle])")).map((b) => (b.textContent || "").trim().split(" ")[0])).toEqual(["Revive", "Continue"]);
    const retreat = camp.querySelector(".pwt-camp-leave .pwt-danger")!;
    expect(retreat.textContent).toMatch(/Retreat/);
    expect(row.contains(retreat)).toBe(false);
    expect(camp.querySelector(".eyebrow")!.textContent).toBe("Last camp before the Guardian");
    expect(camp.textContent).toMatch(/sits out the Guardian's fight/);
  });

  it("an area key previews on every enemy at once and acts on the press alone", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    const area = keys(c).find((k) => k.querySelector('.pwt-act.main[data-verb="sweep"]'));
    if (!area) return; // this seed's first companion has no area key
    fireEvent.pointerMove(window, { clientX: 200, clientY: 200 });
    fireEvent.mouseMove(area);
    expect(c.querySelectorAll(".pwt-row.enemies [data-health-preview]").length).toBe(c.querySelectorAll(".pwt-row.enemies .pwt-plate:not(.down)").length);
    await act(async () => {
      fireEvent.click(area);
    });
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("true");
  });

  it("rule 5: there are no first-use notes: the banner holds only its prompt, and nothing is stored about notes", async () => {
    const { container } = mount();
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    expect(container.querySelector(".pwt-note")).toBeNull();
    expect(container.querySelector(".pwt-banner-status")).toBeNull();
    expect(container.querySelector(".pwt-key.noted")).toBeNull();
    expect(container.querySelector(".pwt-banner-line")!.textContent).toBe("Choose a move.");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    });
    expect(localStorage.getItem("xalians.powerworks.notes.v1")).toBeNull();
    expect(container.querySelector(".pwt-note")).toBeNull();
  });

  it("shows this sector's XP at camp, not the run total", () => {
    let { state } = createTurnRun(1, "starter", RULES);
    state = { ...state, phase: "camp" as const, xp: 30 };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
    mount();
    expect(screen.getByText("+10 XP this sector · 30 in all")).toBeInTheDocument();
  });

  it("tells a portrait phone to turn sideways and offers a way back to Xalians", () => {
    mount();
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    expect(screen.getByText("Turn your phone sideways to play")).toBeInTheDocument();
    const back = screen.getByRole("link", { name: /back to xalians/i });
    expect(back.getAttribute("href")).toBe("/");
  });

  it("the Record lists every beat under its sector and round after a turn is played", async () => {
    const { container } = mount();
    await useKey(container as HTMLElement);
    await act(async () => {
      fireEvent.click(await screen.findByRole("button", { name: /skip to your next turn/i }));
    });
    await waitFor(() => expect(document.querySelector('[data-busy]')!.getAttribute("data-busy")).toBe("false"));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });
    expect(screen.getAllByLabelText(/^Sector 1, round \d+$/).length).toBeGreaterThan(0);
  });
  describe("round 2: arrive, end and rest", () => {
    const saveRun = (mutate: (state: ReturnType<typeof createTurnRun>["state"]) => object) => {
      const { state } = createTurnRun(1, "starter", RULES);
      localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state: mutate(state) }));
    };

    it("shows the briefing on a new run and Begin dismisses it, showing the sector title card", () => {
      const { container } = mount();
      expect(screen.getByRole("dialog", { name: "Briefing" })).toBeInTheDocument();
      expect(screen.getByText("Clear all 4 sectors.")).toBeInTheDocument();
      expect(screen.getByText("Guardian")).toBeInTheDocument();
      // The lesson row shows a move as a verb and a number, and the enemy's health row changing in place once it is chosen.
      expect(document.querySelector("[data-lesson] button.pwt-key .pwt-act-n")).toBeTruthy();
      expect(document.querySelector("[data-lesson] [data-health-preview]")).toBeTruthy();
      expect(document.querySelector("[data-lesson]")!.textContent).toMatch(/health before and after/);
      // A run is not saved until it has begun.
      expect(localStorage.getItem(SAVE_KEY)).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
      expect(screen.queryByRole("dialog", { name: "Briefing" })).toBeNull();
      expect(container.querySelector("[data-title-card]")).toBeTruthy();
      expect(container.querySelector("[data-title-card]")!.textContent).toMatch(/Sector 1 of 4/);
      expect(localStorage.getItem(SAVE_KEY)).not.toBeNull();
    });

    it("skips the briefing for a saved run in progress", () => {
      saveRun((s) => s);
      mount();
      expect(screen.queryByRole("dialog", { name: "Briefing" })).toBeNull();
    });

    it("Restart's dialog puts Cancel first and default, and Restart in the danger style", async () => {
      saveRun((s) => s);
      const { container } = mount();
      fireEvent.click(screen.getByRole("button", { name: /^restart$/i }));
      const dialog = screen.getByRole("dialog", { name: "Restart" });
      const buttons = Array.from(dialog.querySelectorAll("button"));
      expect(buttons[0].textContent).toBe("Cancel");
      expect(document.activeElement).toBe(buttons[0]);
      const restart = buttons.find((b) => b.textContent === "Restart")!;
      expect(restart.className).toContain("pwt-danger");
      expect(restart.className).not.toContain("pwt-primary");
      fireEvent.click(buttons[0]);
      expect(screen.queryByRole("dialog", { name: "Restart" })).toBeNull();
      expect(container.querySelector("[data-notice]")!.textContent).toMatch(/Restart cancelled/);
      expect(screen.queryByRole("dialog", { name: "Briefing" })).toBeNull();
    });

    it("Restart brings the briefing back", () => {
      saveRun((s) => s);
      mount();
      fireEvent.click(screen.getByRole("button", { name: /^restart$/i }));
      const dialog = screen.getByRole("dialog", { name: "Restart" });
      fireEvent.click(Array.from(dialog.querySelectorAll("button")).find((b) => b.textContent === "Restart")!);
      expect(screen.getByRole("dialog", { name: "Briefing" })).toBeInTheDocument();
    });

    it("at camp with a fallen companion the revive is the primary action and Continue is secondary with a note", () => {
      saveRun((s) => ({ ...s, phase: "camp" as const, team: s.team.map((u, i) => (i === 0 ? { ...u, hp: 0 } : u)) }));
      mount();
      const camp = screen.getByRole("dialog", { name: "Camp" });
      const revive = Array.from(camp.querySelectorAll("button")).find((b) => /^Revive /.test((b.textContent || "").trim()))!;
      expect(revive.className).toContain("pwt-primary");
      // The button's words are the effect only (they never clip); the count is said once above them.
      expect(revive.textContent).toMatch(/to \d+ health$/);
      expect(camp.textContent).toMatch(/1 revive left\./);
      const cont = Array.from(camp.querySelectorAll("button")).find((b) => /^Continue/.test((b.textContent || "").trim()))!;
      expect(cont.className).toContain("pwt-secondary");
      expect(camp.textContent).toMatch(/leaves the revive unused/);
      fireEvent.click(revive);
      expect(screen.getByRole("status", { name: "" })).toBeTruthy();
      expect(camp.textContent).toMatch(/No revives left\./);
      // Nobody is down and no revive is left: Continue is the primary action again.
      const cont2 = Array.from(camp.querySelectorAll("button")).find((b) => /^Continue/.test((b.textContent || "").trim()))!;
      expect(cont2.className).toContain("pwt-primary");
    });

    it("the camp before the last sector states the recovery station's amount", () => {
      saveRun((s) => ({ ...s, phase: "camp" as const, room: 2 }));
      mount();
      expect(screen.getByRole("dialog", { name: "Camp" }).textContent).toMatch(/restores 20 health to each standing companion/);
    });

    it("the Guide is a legend drawn with the real components", () => {
      saveRun((s) => s);
      const { container } = mount();
      fireEvent.click(screen.getByRole("button", { name: /guide/i }));
      const guide = screen.getByRole("dialog", { name: "Guide" });
      expect(guide.querySelectorAll(".pwt-legend-row").length).toBeGreaterThanOrEqual(12);
      expect(guide.querySelector("button.pwt-key .pwt-act-n")).toBeTruthy();
      expect(guide.querySelector(".pwt-act-all")).toBeTruthy();
      // The before-and-after form, one example each: a strike on a health row (with a skull), a weaken on a next-act row, a guard chip.
      expect(guide.querySelector('.pwt-health[data-health-preview="lost"]')).toBeTruthy();
      expect(guide.querySelector(".pwt-health-skull")).toBeTruthy();
      expect(guide.querySelector(".pwt-next.struck")).toBeTruthy();
      expect(guide.querySelector(".pwt-chip.preview")).toBeTruthy();
      expect(guide.querySelector(".pwt-next")).toBeTruthy();
      expect(guide.querySelector(".pwt-preview")).toBeNull();
      expect(guide.querySelector(".pwt-threat")).toBeTruthy();
      expect(guide.querySelector(".pwt-intent")).toBeNull();
      expect(guide.querySelector(".pwt-match")).toBeTruthy();
      expect(guide.querySelector("[data-rail]")).toBeTruthy();
      expect(guide.textContent).toMatch(/along the top/);
      expect(guide.textContent).not.toMatch(/along the bottom/);
      expect(container).toBeTruthy();
    });

    it("a won run shows the surviving squad, the summary and a way out", () => {
      saveRun((s) => ({ ...s, phase: "won" as const, room: 3, xp: 30, team: s.team.map((u, i) => (i === 0 ? { ...u, hp: 0 } : u)) }));
      mount();
      const end = screen.getByRole("dialog", { name: "Expedition report" });
      expect(end.className).toContain("won");
      // Round 5: the whole squad, the fallen marked Down, and the Guardian's +30 named beside XP.
      expect(end.querySelectorAll(".pwt-end-unit").length).toBe(4);
      expect(end.querySelectorAll(".pwt-end-unit.down").length).toBe(1);
      expect(end.textContent).toMatch(/Sectors cleared4 of 4/);
      expect(end.textContent).toMatch(/XP earned30 \(\+30 for the Guardian\)/);
      expect(end.querySelector(".eyebrow")!.className).not.toContain("quiet");
      expect(screen.getAllByRole("link", { name: /back to xalians/i }).length).toBeGreaterThan(0);
    });

    it("a lost run shows the fallen squad and no X glyph as a control", () => {
      saveRun((s) => ({ ...s, phase: "lost" as const, room: 1, team: s.team.map((u) => ({ ...u, hp: 0 })) }));
      mount();
      const end = screen.getByRole("dialog", { name: "Expedition report" });
      expect(end.className).toContain("lost");
      // Mint is only for victory: a defeat's eyebrow is neutral.
      expect(end.querySelector(".eyebrow")!.className).toContain("quiet");
      expect(end.querySelectorAll(".pwt-end-unit.down").length).toBe(4);
      expect(end.querySelector(".pwt-end-mark")!.getAttribute("aria-hidden")).toBe("true");
      expect(end.textContent).toMatch(/Sectors cleared1 of 4/);
    });
  });
});

/** UX pass 2, round 4: the phone. jsdom has no layout, so these check the mode and its behavior. */
describe("Powerworks on a landscape phone", () => {
  const size = (w: number, h: number, noHover: boolean) => {
    Object.defineProperty(window, "innerWidth", { configurable: true, value: w });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: h });
    window.matchMedia = ((q: string) => ({
      matches: noHover && q.includes("hover: none"),
      media: q,
      addEventListener: () => {},
      removeEventListener: () => {},
    })) as unknown as typeof window.matchMedia;
  };
  const restore = () => {
    Object.defineProperty(window, "innerWidth", { configurable: true, value: 1024 });
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 768 });
    // @ts-expect-error the stub is removed again
    delete window.matchMedia;
  };

  it.each(["Guide", "Record", "Restart"])("touch tools preserve the chosen move through %s", (name) => {
    size(844, 390, true);
    try {
      const { state } = createTurnRun(1, "starter", RULES);
      localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state }));
      const { container } = mount();
      const move = container.querySelector<HTMLButtonElement>(".pwt-keybar .pwt-key.attack")!;
      fireEvent.pointerDown(move, { pointerType: "touch" });
      fireEvent.click(move);
      expect(move).toHaveClass("selected");
      const menu = container.querySelector<HTMLButtonElement>(".pwt-menu-btn")!;
      fireEvent.pointerDown(menu, { pointerType: "touch" });
      fireEvent.click(menu);
      const item = screen.getByRole("menuitem", { name });
      fireEvent.pointerDown(item, { pointerType: "touch" });
      fireEvent.click(item);
      expect(move).toHaveClass("selected");
      fireEvent.click(screen.getByRole("button", { name: name === "Restart" ? "Cancel" : "Close" }));
      expect(move).toHaveClass("selected");
      expect(document.activeElement).toBe(menu);
    } finally {
      cleanup();
      restore();
    }
  });

  it("composes the console at the screen's own size, and a desktop keeps the scaled console", () => {
    size(844, 390, true);
    const { container, unmount } = mount();
    const phone = container.querySelector(".pwt-console")!;
    expect(phone.className).toContain("phone");
    expect((phone as HTMLElement).style.width).toBe("844px");
    expect((phone as HTMLElement).style.height).toBe("390px");
    expect(phone.getAttribute("style") ?? "").not.toContain("zoom");
    unmount();
    restore();
    const desk = mount().container.querySelector(".pwt-console") as HTMLElement;
    expect(desk.className).not.toContain("phone");
    expect(desk.style.width).toBe("1280px");
    restore();
  });

  it("folds Guide, Record and Restart into one Menu, and the banner line becomes plain text", async () => {
    size(844, 390, true);
    const { container } = mount();
    expect(container.querySelector(".pwt-banner-line.since")).toBeNull();
    const menu = container.querySelector<HTMLButtonElement>(".pwt-menu-btn")!;
    expect(screen.queryByRole("menuitem")).toBeNull();
    fireEvent.click(menu);
    expect(screen.getAllByRole("menuitem").map((n) => n.textContent?.trim())).toEqual(["Guide", "Record", "Restart"]);
    fireEvent.click(screen.getByRole("menuitem", { name: /guide/i }));
    expect(screen.queryByRole("menuitem")).toBeNull();
    expect(screen.getByRole("dialog", { name: "Guide" })).toBeInTheDocument();
    // The Guide says tap, not hover, on a touch screen.
    expect(screen.getByText(/Tap a key and each plate it would change shows the change in the row that already carries that number/i)).toBeInTheDocument();
    expect(screen.getByText(/Acting takes two taps: a key, then an enemy/i)).toBeInTheDocument();
    restore();
  });

  it("a tap on a key selects it and shows its numbers on the plates; a tap on an enemy uses it", async () => {
    size(844, 390, true);
    const { container } = mount();
    const c = container as HTMLElement;
    const key = keys(c).find((k) => k.classList.contains("attack"))!;
    fireEvent.click(key);
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("false");
    expect(c.querySelectorAll(".pwt-moves button.pwt-key.selected, .pwt-keybar button.pwt-key.selected").length).toBe(1);
    expect(c.querySelectorAll(".pwt-row.enemies [data-health-preview]").length).toBeGreaterThan(0);
    // The phone's cards carry the same verbs and numbers.
    expect(c.querySelector(".pwt-keybar .pwt-act.main .pwt-act-n")).toBeTruthy();
    expect(screen.getByText("pick a target")).toBeInTheDocument();
    // Another key moves the selection; nothing has been used yet.
    const other = keys(c).find((k) => k !== key)!;
    fireEvent.click(other);
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("false");
    fireEvent.click(key);
    await act(async () => {
      fireEvent.click(targets(c)[0]);
    });
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("true");
    restore();
  });

  it("a key that acts on its own takes a second tap on a touch screen", async () => {
    size(844, 390, true);
    const { container } = mount();
    const c = container as HTMLElement;
    const own = keys(c).find((k) => k.querySelector(".pwt-act-all"));
    if (!own) {
      restore();
      return; // this seed's first companion has no key that acts on its own
    }
    fireEvent.click(own);
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("false");
    expect(own.getAttribute("aria-pressed")).toBe("true");
    // It is not asked for a target: the key and the banner say a second tap uses it.
    expect(own.querySelector(".pwt-key-foot-words")!.textContent).toBe("tap again to use");
    expect(c.querySelector(".pwt-banner-line")!.textContent).toBe("Tap again to use it.");
    await act(async () => {
      fireEvent.click(own);
    });
    expect(c.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("true");
    restore();
  });

  it("with a mouse (a phone-sized window that can hover) a key then an enemy still uses the move", async () => {
    size(844, 390, false);
    const { container } = mount();
    await useKey(container as HTMLElement);
    expect(container.querySelector("[data-busy]")!.getAttribute("data-busy")).toBe("true");
    restore();
  });
});

/** UX pass 2, round 6: the forecast agrees with the result. */
describe("round 6: hand-off, holds and forecast chips", () => {
  type Saved = ReturnType<typeof createTurnRun>["state"];
  const saveRun = (mutate: (state: Saved) => object) => {
    const { state } = createTurnRun(1, "starter", RULES);
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state: mutate(state) }));
  };
  /** Every enemy but the first is already down and the first has 1 health: any hit clears the sector. */
  const lastEnemyStanding = (room: number) => (s: Saved) => ({
    ...s,
    room,
    enemies: s.enemies.map((e, i) => (i === 0 ? { ...e, hp: 1 } : { ...e, hp: 0 })),
  });
  /** Every enemy hits for 999 and only the acting companion stands, on 1 health. */
  const lastCompanionStanding = (s: Saved) => ({
    ...s,
    intents: Object.fromEntries(s.enemies.map((e) => [e.id, { move: Math.max(0, e.moves.findIndex((m) => m.power > 0)), target: s.active }])),
    team: s.team.map((u) => (u.id === s.active ? { ...u, hp: 1, shields: [] } : { ...u, hp: 0 })),
    enemies: s.enemies.map((e) => ({
      ...e,
      boost: 0,
      hinder: 0,
      cooldowns: e.moves.map(() => 0),
      moves: e.moves.map((m) => (m.power > 0 ? { ...m, power: 999, rests: 0, parts: [], area: false } : m)),
    })),
  });
  /** Choose keys one at a time until a plate shows a finishing preview (a skull), and use the key on it. */
  const finishOne = async (c: HTMLElement) => {
    for (const key of keys(c).filter((k) => k.classList.contains("attack"))) {
      await act(async () => {
        fireEvent.click(key);
      });
      const finishing = c.querySelector<HTMLElement>(".pwt-row.enemies .pwt-health-num.skull");
      const plate = finishing?.closest<HTMLElement>(".pwt-plate.pickable");
      if (plate) {
        await act(async () => {
          fireEvent.click(plate);
        });
        return true;
      }
      if (c.querySelector("[data-busy]")!.getAttribute("data-busy") === "true") return true;
      if (key.getAttribute("aria-pressed") === "true")
        await act(async () => {
          fireEvent.click(key);
        });
    }
    return false;
  };
  const tick = async (ms: number) => {
    await act(async () => {
      vi.advanceTimersByTime(ms);
    });
  };
  const card = (c: HTMLElement) => c.querySelector<HTMLElement>("[data-playing]")?.textContent ?? "";
  const bannerLine = (c: HTMLElement) => c.querySelector(".pwt-banner-line")?.textContent ?? "";
  const hasTools = (c: HTMLElement) => !!c.querySelector(".pwt-top-right .pwt-playtools") || !!screen.queryByRole("button", { name: /skip to your next turn/i });

  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("item 1: after the enemies act, the keys are there at once and no card covers them", async () => {
    const { container } = mount();
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    await useKey(container as HTMLElement);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /skip to your next turn/i }));
    });
    expect(container.querySelector('[data-busy]')!.getAttribute("data-busy")).toBe("false");
    // The hand-off frame: keys live, no card over them, the cue is a class on the bar.
    expect(container.querySelector(".pwt-keybar-wait")).toBeNull();
    expect(container.querySelectorAll(".pwt-key").length).toBe(4);
    expect(keys(container as HTMLElement).length).toBeGreaterThan(0);
    expect(container.querySelector(".pwt-moves")!.className).toContain("handing-off");
    await tick(1000);
    expect(container.querySelector(".pwt-moves")!.className).not.toContain("handing-off");
    expect(container.querySelector(".pwt-keybar-wait")).toBeNull();
    expect(container.querySelectorAll(".pwt-key").length).toBe(4);
  });

  it("item 5: a sector-clearing blow names no next turn, and the hold shows no turn text and no Speed or Skip", async () => {
    saveRun(lastEnemyStanding(0));
    const { container } = mount();
    expect(await finishOne(container as HTMLElement)).toBe(true);
    // The final blow itself.
    await tick(500);
    expect(card(container as HTMLElement)).not.toMatch(/next turn/i);
    expect(card(container as HTMLElement)).not.toMatch(/choose a move/i);
    // The stage holds on "Sector cleared".
    await tick(2200);
    expect(container.querySelector("[data-hold-card]")!.textContent).toBe("Sector cleared");
    const c = container as HTMLElement;
    // Round 8, item 9: the words are on the stage once; the band shows the blow's sentence and the banner keeps the round.
    expect((c.textContent!.match(/Sector cleared/g) ?? []).length).toBe(1);
    expect(card(c)).toMatch(/fell\./);
    expect(card(c)).not.toMatch(/next turn/i);
    expect(c.querySelector("[data-turn-banner]")!.textContent).not.toMatch(/Sector cleared/);
    expect(c.querySelector("[data-turn-banner]")!.textContent).not.toMatch(/choose a move|pick a cell|your turn|next turn/i);
    expect(hasTools(c)).toBe(false);
    expect(screen.queryByRole("group", { name: "Playback speed" })).toBeNull();
    await tick(2000);
    expect(screen.getByRole("dialog", { name: "Camp" })).toBeInTheDocument();
  });

  it("item 5: the Guardian's fall holds as Guardian down with the same quiet", async () => {
    saveRun(lastEnemyStanding(3));
    const { container } = mount();
    const c = container as HTMLElement;
    expect(await finishOne(c)).toBe(true);
    await tick(500);
    expect(card(c)).not.toMatch(/next turn/i);
    await tick(2200);
    expect((c.textContent!.match(/Guardian down/g) ?? []).length).toBe(1);
    expect(card(c)).toMatch(/fell\./);
    expect(c.querySelector("[data-turn-banner]")!.textContent).not.toMatch(/choose a move|pick a cell|your turn|next turn/i);
    expect(hasTools(c)).toBe(false);
  });

  it("item 5: the squad's fall names no next turn while the killing blow lands, and holds quiet", async () => {
    saveRun(lastCompanionStanding);
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    });
    // Every beat of the command, the pass and the killing blows, then the hold: never a next turn.
    let held = false;
    let sawEnemy = false;
    for (let i = 0; i < 40 && !held; i++) {
      await tick(300);
      held = !!c.querySelector("[data-hold-card]");
      if (/Enemy turn/.test(card(c))) sawEnemy = true;
      expect(card(c)).not.toMatch(/next turn/i);
    }
    expect(sawEnemy).toBe(true);
    expect(held).toBe(true);
    expect((c.textContent!.match(/The squad has fallen/gi) ?? []).length).toBe(1);
    expect(card(c)).toMatch(/fell\./);
    expect(c.querySelector("[data-turn-banner]")!.textContent).not.toMatch(/choose a move|pick a cell|your turn|next turn/i);
    expect(hasTools(c)).toBe(false);
  });

  it("item 2: threat tags stay while enemies act (the acting enemy's lit, the rest stepped back, its own gone once it has hit) and come back live at the settled hand-off", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    const live = c.querySelectorAll(".pwt-threat").length;
    expect(live).toBeGreaterThan(0);
    expect(c.querySelectorAll(".pwt-threat.dim, .pwt-threat.lit").length).toBe(0);
    await useKey(c);
    // While beats play every tag is lit (the acting enemy's) or stepped back (the rest).
    await tick(200);
    const chips = c.querySelectorAll(".pwt-threat");
    expect(chips.length).toBeGreaterThan(0);
    chips.forEach((chip) => expect(chip.classList.contains("dim") || chip.classList.contains("lit")).toBe(true));
    const litFrom = new Set(Array.from(c.querySelectorAll(".pwt-threat.lit")).map((x) => x.getAttribute("data-from-id")));
    expect(litFrom.size).toBeLessThanOrEqual(1);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /skip to your next turn/i }));
    });
    expect(c.querySelectorAll(".pwt-threat").length).toBeGreaterThan(0);
    expect(c.querySelectorAll(".pwt-threat.dim, .pwt-threat.lit").length).toBe(0);
  });

  it("an enemy's tag goes once its hit has landed, while the rest stay", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    const fromAtRest = new Set(Array.from(c.querySelectorAll(".pwt-threat")).map((x) => x.getAttribute("data-from-id")));
    await useKey(c);
    // Step the beats until a tag has gone (an enemy has hit) while another enemy's tag is still there.
    let sawGone = false;
    for (let i = 0; i < 40 && !sawGone; i++) {
      await tick(150);
      const now = new Set(Array.from(c.querySelectorAll(".pwt-threat")).map((x) => x.getAttribute("data-from-id")));
      if (now.size > 0 && now.size < fromAtRest.size) sawGone = true;
      if (c.querySelector("[data-busy]")!.getAttribute("data-busy") !== "true") break;
    }
    expect(sawGone).toBe(true);
  });

  it("when an enemy's target has fallen, its tag moves to the companion it turns to when its beat starts, and goes once its hit has landed", async () => {
    saveRun((s) => {
      const victim = s.team.find((u) => u.id !== s.active)!;
      return {
        ...s,
        intents: Object.fromEntries(s.enemies.map((e) => [e.id, { move: Math.max(0, e.moves.findIndex((m) => m.power > 0)), target: victim.id }])),
        team: s.team.map((u) => (u.id === victim.id ? { ...u, hp: 1, shields: [] } : u)),
        enemies: s.enemies.map((e) => ({
          ...e,
          boost: 0,
          hinder: 0,
          cooldowns: e.moves.map(() => 0),
          moves: e.moves.map((m) => (m.power > 0 ? { ...m, power: 5, rests: 0, parts: [], area: false } : m)),
        })),
      };
    });
    const { container } = mount();
    const c = container as HTMLElement;
    const victimId = JSON.parse(localStorage.getItem(SAVE_KEY)!).state.team.find((u: { id: string }) => u.id !== JSON.parse(localStorage.getItem(SAVE_KEY)!).state.active).id;
    const plateOf = (tag: Element) => tag.closest("[data-unit]")!.getAttribute("data-unit");
    // At rest every enemy's tag is on the victim's plate.
    const rest = Array.from(c.querySelectorAll(".pwt-threat.attack"));
    expect(rest.length).toBeGreaterThan(1);
    rest.forEach((tag) => expect(plateOf(tag)).toBe(victimId));
    await useKey(c);
    let moved = false;
    for (let i = 0; i < 80 && !moved; i++) {
      await tick(150);
      if (/turned from/.test(bannerLine(c))) {
        const tags = Array.from(c.querySelectorAll(".pwt-threat.attack.lit"));
        if (tags.length) {
          moved = true;
          // the tag of the enemy that turned is now on another companion's plate
          tags.forEach((tag) => expect(plateOf(tag)).not.toBe(victimId));
        }
      }
      if (c.querySelector("[data-busy]")!.getAttribute("data-busy") !== "true") break;
    }
    expect(moved).toBe(true);
  });

  it("during playback the tags follow the beat: a landed hinder lowers the enemy's tag to what will land now, so the later hit matches", async () => {
    saveRun((s) => {
      const victim = s.team.find((u) => u.id !== s.active)!;
      return {
        ...s,
        intents: Object.fromEntries(s.enemies.map((e) => [e.id, { move: Math.max(0, e.moves.findIndex((m) => m.power > 0)), target: victim.id }])),
        team: s.team.map((u) =>
          u.id === s.active
            ? { ...u, cooldowns: u.moves.map(() => 0), moves: u.moves.map((m, i) => (i === 0 ? { ...m, power: 0, rests: 0, signature: false, area: false, parts: [{ kind: "hinder", n: 50, aim: "enemy", all: false }] } : m)) }
            : u.id === victim.id
              ? { ...u, hp: u.max, shields: [] }
              : u
        ),
        enemies: s.enemies.map((e) => ({
          ...e,
          boost: 0,
          hinder: 0,
          cooldowns: e.moves.map(() => 0),
          moves: e.moves.map((m) => (m.power > 0 ? { ...m, power: 9, element: null, rests: 0, parts: [], area: false } : m)),
        })),
      };
    });
    const { container } = mount();
    const c = container as HTMLElement;
    const keyOne = keys(c)[0];
    const firstFoe = JSON.parse(localStorage.getItem(SAVE_KEY)!).state.enemies[0].id as string;
    const nOf = (c2: HTMLElement) => {
      const tag = c2.querySelector(`.pwt-threat.attack[data-from-id="${firstFoe}"]`);
      return tag ? tag.querySelector(".pwt-threat-n")?.textContent ?? "0" : null;
    };
    expect(nOf(c)).toBe("9");
    await act(async () => {
      fireEvent.click(keyOne);
    });
    await act(async () => {
      fireEvent.click(targets(c)[0]);
    });
    let afterHinder: string | null | undefined;
    for (let i = 0; i < 80; i++) {
      await tick(100);
      // Nothing floats for a weaken: the number changes in its own row, in place.
      expect(c.querySelector(".pwt-float")?.textContent ?? "").not.toMatch(/next hit/i);
      if (/weakened/.test(bannerLine(c)) && afterHinder === undefined) {
        afterHinder = nOf(c);
        // the enemy's own next-act row reads the same 0 as its tag does
        expect(c.querySelector(`.pwt-row.enemies [data-unit="${firstFoe}"] .pwt-next-n`)?.textContent).toBe("0");
      }
      if (c.querySelector("[data-busy]")!.getAttribute("data-busy") !== "true") break;
    }
    // the hinder of 50 takes the 9 to nothing before the enemy acts
    expect(afterHinder).toBe("0");
  });

  it("hovering a tag draws one line from its enemy to the plate it lands on and rings both; a lethal tag rings in the danger tone", async () => {
    saveRun((s) => ({
      ...s,
      team: s.team.map((u, i) => (i === 0 ? { ...u, hp: 3, shields: [] } : u)),
      intents: Object.fromEntries(s.enemies.map((e) => [e.id, { move: Math.max(0, e.moves.findIndex((m) => m.power > 0)), target: s.team[0].id }])),
    }));
    const { container } = mount();
    const c = container as HTMLElement;
    expect(c.querySelector(".pwt-threat-line")).toBeNull();
    const tag = c.querySelector<HTMLElement>(".pwt-row.squad .pwt-threat.attack")!;
    await act(async () => {
      fireEvent.mouseEnter(tag);
    });
    expect(c.querySelectorAll(".pwt-threat-line").length).toBeGreaterThan(0);
    expect(c.querySelectorAll(".pwt-plate.ring-threat, .pwt-plate.ring-danger").length).toBe(2);
    if (tag.classList.contains("lethal")) expect(c.querySelectorAll(".pwt-plate.ring-danger").length).toBe(2);
    await act(async () => {
      fireEvent.mouseLeave(tag);
    });
    expect(c.querySelector(".pwt-threat-line")).toBeNull();
    expect(c.querySelectorAll(".pwt-plate.ring-threat, .pwt-plate.ring-danger").length).toBe(0);
  });

  it("a chosen single-target hinder leaves every tag plain until an enemy is hovered; then only that enemy's tags read old then new", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    expect(c.querySelectorAll(".pwt-threat-before").length).toBe(0);
    let saw = false;
    for (const key of keys(c)) {
      await act(async () => {
        fireEvent.click(key);
      });
      const tags = (id?: string) => Array.from(c.querySelectorAll(`.pwt-row.squad .pwt-threat s.pwt-threat-before`)).filter((x) => !id || x.closest(".pwt-threat")!.getAttribute("data-from-id") === id);
      // chosen, nothing hovered: plain numbers
      expect(tags().length).toBe(0);
      const plate = targets(c)[0];
      if (plate) {
        await act(async () => {
          fireEvent.pointerMove(window, { clientX: 300, clientY: 300 });
        });
        await act(async () => {
          fireEvent.mouseMove(plate);
        });
        const hovered = plate.getAttribute("data-unit")!;
        const struck = tags();
        if (struck.length) {
          saw = true;
          // only the hovered enemy's tags are struck
          struck.forEach((s) => expect(s.closest(".pwt-threat")!.getAttribute("data-from-id")).toBe(hovered));
          // the changed tag is joined to the cursor's enemy by the link line, and the struck number carries the preview's arrow
          expect(c.querySelectorAll(".pwt-threat-line").length).toBeGreaterThan(0);
          expect(c.querySelector(".pwt-threat s.pwt-threat-before + .pwt-threat-arrow")).toBeTruthy();
        }
        await act(async () => {
          fireEvent.mouseLeave(plate);
        });
        expect(tags().length).toBe(0);
        expect(c.querySelector(".pwt-threat-line")).toBeNull();
      }
      if (key.getAttribute("aria-pressed") === "true")
        await act(async () => {
          fireEvent.click(key);
        });
      if (saw) break;
    }
    expect(saw).toBe(true);
  });

  it("a move that would finish an enemy strikes its tags through and steps them back", async () => {
    // Enemy A is on 1 health and B is whole: two targets, so a key selects (and previews) rather than acting on the press.
    saveRun((s) => ({ ...s, enemies: s.enemies.map((e, k) => (k === 0 ? { ...e, hp: 1 } : e)) }));
    const { container } = mount();
    const c = container as HTMLElement;
    expect(c.querySelectorAll(".pwt-threat.cancelled").length).toBe(0);
    expect(c.querySelectorAll(".pwt-threat").length).toBeGreaterThan(0);
    let saw = false;
    for (const key of keys(c).filter((k) => k.classList.contains("attack"))) {
      await act(async () => {
        fireEvent.click(key);
      });
      expect(c.querySelector(".pwt-threat.cancelled")).toBeNull(); // chosen, nothing hovered: plain
      await act(async () => {
        fireEvent.pointerMove(window, { clientX: 300, clientY: 300 });
      });
      await act(async () => {
        fireEvent.mouseMove(c.querySelector<HTMLElement>(".pwt-row.enemies .pwt-plate")!);
      });
      if (c.querySelector(".pwt-threat.cancelled")) {
        saw = true;
        expect(c.querySelector(".pwt-threat.cancelled")!.getAttribute("aria-label")).toMatch(/will not come/);
        break;
      }
      if (key.getAttribute("aria-pressed") === "true")
        await act(async () => {
          fireEvent.click(key);
        });
    }
    expect(saw).toBe(true);
  });

  it("item 4: the sector card is a line along the stage's top edge", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    const stage = c.querySelector(".pwt-stage")!;
    const title = c.querySelector("[data-title-card]")!;
    expect(stage.contains(title)).toBe(true);
    expect(title.className).toContain("pwt-titlecard");
  });

  it("item 12: the chosen speed persists in this browser, and a blocked store does not break the control", async () => {
    const { container, unmount } = mount();
    await useKey(container as HTMLElement);
    const seg = screen.getByRole("group", { name: "Playback speed" });
    fireEvent.click(seg.querySelectorAll("button")[1]);
    expect(localStorage.getItem("xalians.powerworks.speed.v1")).toBe("2");
    unmount();
    cleanup();
    const again = mount().container as HTMLElement;
    await useKey(again);
    expect(screen.getByRole("group", { name: "Playback speed" }).querySelectorAll("button")[1].getAttribute("aria-pressed")).toBe("true");
    // Storage that throws leaves the default, and the control still works.
    cleanup();
    const spy = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const blocked = mount().container as HTMLElement;
    await useKey(blocked);
    expect(screen.getByRole("group", { name: "Playback speed" }).querySelectorAll("button")[0].getAttribute("aria-pressed")).toBe("true");
    spy.mockRestore();
  });

  it("round 7, item 2: a new active companion arrives with no key hovered or chosen, and a hover waits for the pointer to move", async () => {
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    });
    const shown = () => ({
      previews: c.querySelectorAll(".pwt-stage [data-health-preview]").length,
      selected: c.querySelectorAll(".pwt-moves button.pwt-key.selected, .pwt-keybar button.pwt-key.selected").length,
      rings: c.querySelectorAll(".pwt-plate.targeted").length,
    });
    const attack = () => keys(c).find((k) => k.classList.contains("attack"))!;
    // Idle pointer: a move event with no travel changes nothing.
    fireEvent.mouseMove(attack());
    expect(shown()).toEqual({ previews: 0, selected: 0, rings: 0 });
    expect(c.querySelector("main")!.getAttribute("data-pointer")).toBe("idle");
    // Once it travels, hover applies.
    fireEvent.pointerMove(window, { clientX: 400, clientY: 500 });
    fireEvent.mouseMove(attack());
    expect(c.querySelector("main")!.getAttribute("data-pointer")).toBe("live");
    expect(shown().previews).toBeGreaterThan(0);
    const first = c.querySelector("[data-turn-banner] .pwt-banner-who")!.textContent;
    // Use the key with the pointer resting on it, then let the enemies finish: the next companion's keys
    // arrive under the same resting pointer.
    await useKey(c);
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /skip to your next turn/i }));
    });
    expect(c.querySelector("[data-turn-banner] .pwt-banner-who")!.textContent).not.toBe(first);
    expect(shown()).toEqual({ previews: 0, selected: 0, rings: 0 });
    expect(c.querySelector("main")!.getAttribute("data-pointer")).toBe("idle");
    // A stray move event under the resting pointer still does nothing.
    fireEvent.mouseMove(attack());
    expect(shown()).toEqual({ previews: 0, selected: 0, rings: 0 });
  });

  it("item 12: camp names the next sector", () => {
    saveRun((s) => ({ ...s, phase: "camp" as const }));
    mount();
    const camp = screen.getByRole("dialog", { name: "Camp" });
    expect(camp.querySelector("[data-next-sector]")!.textContent).toMatch(/^Next: sector 2, /);
  });

  it("the desktop Guide and briefing say the moves stand above the companion, not in a key bar", () => {
    mount();
    // The briefing's lesson row.
    expect(document.querySelector("[data-lesson]")!.textContent).toMatch(/row above the companion whose turn it is/);
    fireEvent.click(screen.getByRole("button", { name: /begin/i }));
    fireEvent.click(screen.getByRole("button", { name: /guide/i }));
    const text = screen.getByRole("dialog", { name: "Guide" }).textContent!;
    expect(text).toContain("Moves and targets");
    expect(text).toMatch(/a move from the row above your companion, then an enemy/);
    expect(text).not.toMatch(/key bar/);
  });

  it("item 12: the Guide names Pass, Down, strike lines, the playing card, the Record and both color rules", () => {
    saveRun((s) => s);
    mount();
    fireEvent.click(screen.getByRole("button", { name: /guide/i }));
    const text = screen.getByRole("dialog", { name: "Guide" }).textContent!;
    expect(text).toMatch(/Pass ends a turn/);
    expect(text).toMatch(/Down:/);
    expect(text).toMatch(/the top bar shows whose turn it is and your next one/);
    expect(text).toContain("The Record (top right)");
    expect(text).toContain("Squad health: raspberry is lost, green gained.");
    expect(text).toContain("green when strong, raspberry when weak");
    expect(text).toContain("on the companion it will land on");
    expect(text).toContain("The row under an enemy's health is its next act");
    // The two hinders are in the Guide, and the verbs and the before-and-after form are taught once each.
    expect(text).toContain("Swords on an enemy: its next hit is cut");
    expect(text).toContain("Falling line on yours: its next attack is cut");
    expect(text).toContain("Strike hits one enemy, Sweep hits all of them");
    expect(text).toContain("before, then after (14 to 0)");
    expect(text).not.toMatch(/hover a move for its detail/i);
    expect(text).not.toMatch(/Green is good for you/);
  });
});

describe("one number, one meaning, one place (docs/design/powerworks-one-number-one-meaning.md)", () => {
  type Saved = ReturnType<typeof createTurnRun>["state"];
  /**
    The first turn, arranged so every move reads: key 1 a strike of 3, key 2 a weaken of 14, key 3 a guard of 6 on a squadmate and
    key 4 a mend of 9 on a squadmate. Every enemy hits the first other companion for 14, whose health is 60 of 126.
  */
  const arrange = () => {
    const { state } = createTurnRun(1, "starter", RULES);
    const victim = state.team.find((u) => u.id !== state.active)!;
    const move = (m: object, parts: object[], power = 0) => ({ ...m, power, rests: 0, signature: false, area: false, parts });
    const next = {
      ...state,
      intents: Object.fromEntries(state.enemies.map((e) => [e.id, { move: Math.max(0, e.moves.findIndex((m) => m.power > 0)), target: victim.id }])),
      team: state.team.map((u) =>
        u.id === state.active
          ? {
              ...u,
              cooldowns: u.moves.map(() => 0),
              signatureSpent: false,
              hinder: 0,
              boost: 0,
              moves: [
                move(u.moves.find((m) => m.power > 0) ?? u.moves[0], [], 3),
                move(u.moves[1], [{ kind: "hinder", n: 14, aim: "enemy", all: false }]),
                move(u.moves[2], [{ kind: "shield", n: 6, aim: "ally", all: false }]),
                move(u.moves[3], [{ kind: "heal", n: 9, aim: "ally", all: false }]),
              ],
            }
          : u.id === victim.id
            ? { ...u, hp: 60, shields: [] }
            : u
      ),
      enemies: state.enemies.map((e) => ({
        ...e,
        boost: 0,
        hinder: 0,
        shields: [],
        cooldowns: e.moves.map(() => 0),
        moves: e.moves.map((m) => (m.power > 0 ? { ...m, power: 14, element: null, rests: 0, parts: [], area: false } : m)),
      })),
    };
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: PILLAR_SAVE_VERSION, state: next }));
    return { victim: victim.id, enemies: next.enemies.map((e) => e.id) };
  };
  const hover = async (el: Element) => {
    await act(async () => {
      fireEvent.pointerMove(window, { clientX: 300 + Math.random() * 50, clientY: 300 });
    });
    await act(async () => {
      fireEvent.mouseMove(el);
    });
  };
  const text = (el: Element | null | undefined) => el?.textContent?.replace(/\s+/g, " ").trim() ?? "";
  const card = (c: HTMLElement, n: number) => c.querySelector<HTMLButtonElement>(`.pwt-moves button.pwt-key[data-key="${n}"]`)!;
  const enemyPlates = (c: HTMLElement) => Array.from(c.querySelectorAll<HTMLElement>(".pwt-row.enemies .pwt-plate"));

  it("decision 1: at rest each enemy's plate says its next act under its health, matching the tag on the companion, and names no companion", () => {
    const { victim } = arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    for (const plate of enemyPlates(c)) {
      const row = plate.querySelector(".pwt-plaque .pwt-health + .pwt-next")!;
      expect(row).toBeTruthy();
      expect(row.querySelector(".pwt-impact")).toBeTruthy();
      expect(text(row.querySelector(".pwt-next-n"))).toBe("14");
      expect(row.getAttribute("aria-label")).toMatch(/^[A-F]'s next hit: 14$/);
      const tag = c.querySelector(`[data-unit="${victim}"] .pwt-threat[data-from-id="${plate.getAttribute("data-unit")}"] .pwt-threat-n`);
      expect(text(tag)).toBe("14");
    }
    // Every companion plate keeps its tags; no enemy plaque names a companion.
    expect(c.querySelectorAll(".pwt-row.squad .pwt-threat.attack").length).toBe(enemyPlates(c).length);
    const names = Array.from(c.querySelectorAll(".pwt-row.squad .pwt-name")).map((n) => text(n));
    enemyPlates(c).forEach((p) => names.forEach((n) => expect(text(p.querySelector(".pwt-plaque"))).not.toContain(n)));
    // The cards at rest: verbs and numbers, in order.
    const said = (n: number) => Array.from(card(c, n).querySelectorAll<HTMLElement>(".pwt-act")).map((x) => `${x.getAttribute("data-verb")} ${x.querySelector(".pwt-act-n")!.getAttribute("data-n")}`).join(" / ");
    expect([1, 2, 3, 4].map(said)).toEqual(["strike 3", "weaken 14", "guard 6", "mend 9"]);
  });

  it("decisions 2 and 4: hovering the strike changes each enemy's health row, before then after, with the lost segment and the matchup lit; nothing else floats", async () => {
    arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    await hover(card(c, 1));
    for (const plate of enemyPlates(c)) {
      const health = plate.querySelector<HTMLElement>(".pwt-health")!;
      expect(health.getAttribute("data-health-preview")).toBe("lost");
      const num = health.querySelector<HTMLElement>(".pwt-health-num.changing")!;
      const from = Number(num.getAttribute("data-from"));
      const to = Number(num.getAttribute("data-to"));
      expect(from).toBeGreaterThan(to);
      expect(text(num.querySelector("s"))).toBe(String(from));
      expect(text(num)).toBe(`${from}→${to}`);
      expect(health.querySelector(".pwt-health-seg.lost")).toBeTruthy();
      // The enemy's next act is unchanged by a plain strike, and the matchup tab, when there is one, is the lit factor.
      expect(text(plate.querySelector(".pwt-next-n"))).toBe("14");
      expect(plate.querySelector(".pwt-next.struck")).toBeNull();
      const tab = plate.querySelector(".pwt-match");
      if (tab) expect(tab.classList.contains("lit")).toBe(true);
    }
    // The old floating badge and its notes are gone everywhere.
    expect(c.querySelector(".pwt-preview, [data-preview]")).toBeNull();
    // Companion plates are untouched by an attack: no health change, no chip.
    expect(c.querySelectorAll(".pwt-row.squad [data-health-preview], .pwt-row.squad .pwt-chip.preview").length).toBe(0);
    // Leaving puts every number back.
    await act(async () => {
      fireEvent.mouseLeave(card(c, 1));
    });
    expect(c.querySelectorAll(".pwt-stage [data-health-preview], .pwt-match.lit").length).toBe(0);
  });

  it("decisions 2 and 5: hovering the weaken changes each enemy's next-act row, old then new, and nothing else; the card's 14 is not repeated on the plate as a different number", async () => {
    arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    await hover(card(c, 2));
    for (const plate of enemyPlates(c)) {
      const row = plate.querySelector(".pwt-next")!;
      expect(row.classList.contains("struck")).toBe(true);
      expect(text(row.querySelector("s"))).toBe("14");
      expect(text(row.querySelector(".pwt-next-n"))).toBe("0");
      expect(text(row)).toBe("14→0");
      expect(row.getAttribute("aria-label")).toMatch(/^[A-F]'s next hit: 0, from 14$/);
      // The health row does not change, and the matchup tab is not lit.
      expect(plate.querySelector("[data-health-preview]")).toBeNull();
      expect(plate.querySelector(".pwt-match.lit")).toBeNull();
    }
    expect(c.querySelector(".pwt-preview, [data-preview]")).toBeNull();
    expect(c.querySelector("[data-moves-tip], .pwt-moves-tip")).toBeNull();
    // Hovering the key alone leaves the companion's own tags plain (a single-target move reads only the pointed target).
    expect(c.querySelectorAll(".pwt-row.squad .pwt-threat s.pwt-threat-before").length).toBe(0);
  });

  it("decision 5: with the weaken chosen, pointing at an enemy re-reads only its tag on the companion, joined by the line, while every enemy's row keeps reading old then new", async () => {
    const { victim, enemies } = arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    await act(async () => {
      fireEvent.click(card(c, 2));
    });
    expect(c.querySelectorAll(".pwt-next.struck").length).toBe(enemies.length);
    expect(c.querySelectorAll(".pwt-row.squad .pwt-threat s.pwt-threat-before").length).toBe(0);
    await hover(c.querySelector(`.pwt-row.enemies [data-unit="${enemies[1]}"]`)!);
    const struck = Array.from(c.querySelectorAll(`.pwt-row.squad [data-unit="${victim}"] .pwt-threat`)).filter((t) => t.querySelector("s.pwt-threat-before"));
    expect(struck.map((t) => t.getAttribute("data-from-id"))).toEqual([enemies[1]]);
    expect(text(struck[0].querySelector("s"))).toBe("14");
    expect(c.querySelectorAll(".pwt-next.struck").length).toBe(enemies.length);
    expect(c.querySelectorAll(".pwt-threat-line").length).toBeGreaterThan(0);
  });

  it("decision 5: a finishing strike crosses out the enemy's next-act row on its own plate, with a skull on the health row", async () => {
    const { enemies } = arrange();
    const saved = JSON.parse(localStorage.getItem(SAVE_KEY)!);
    saved.state.enemies[0].hp = 3;
    localStorage.setItem(SAVE_KEY, JSON.stringify(saved));
    const { container } = mount();
    const c = container as HTMLElement;
    await hover(card(c, 1));
    const a = c.querySelector(`.pwt-row.enemies [data-unit="${enemies[0]}"]`)!;
    expect(a.querySelector(".pwt-next.cancelled")).toBeTruthy();
    expect(a.querySelector(".pwt-health-num.skull .pwt-health-skull")).toBeTruthy();
    expect(text(a.querySelector(".pwt-health-num"))).toBe("3→0");
    const b = c.querySelector(`.pwt-row.enemies [data-unit="${enemies[1]}"]`)!;
    expect(b.querySelector(".pwt-next.cancelled")).toBeNull();
  });

  it("decision 6: a mend is a gain on the ally's health row; a guard is a shield chip in its marks row, and the ally's threat tags re-read after the shield for the pointed target", async () => {
    const { victim } = arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    const plate = c.querySelector(`.pwt-row.squad [data-unit="${victim}"]`)!;
    await hover(card(c, 4));
    const health = plate.querySelector<HTMLElement>(".pwt-health")!;
    expect(health.getAttribute("data-health-preview")).toBe("gain");
    expect(text(health.querySelector(".pwt-health-num"))).toBe("60→69");
    expect(health.querySelector(".pwt-health-seg.gain")).toBeTruthy();
    expect(c.querySelector(".pwt-preview, [data-preview]")).toBeNull();
    // Enemy rows do not move for a mend.
    expect(c.querySelectorAll(".pwt-next.struck").length).toBe(0);
    await act(async () => {
      fireEvent.mouseLeave(card(c, 4));
    });
    await hover(card(c, 3));
    const chip = plate.querySelector(".pwt-marks .pwt-chip.preview[data-preview-chip='shield']")!;
    expect(chip).toBeTruthy();
    expect(text(chip)).toBe("6");
    // The enemy's numbers are not changed by a guard (the enemy still acts the same); only the ally's tags are, once it is pointed at.
    expect(c.querySelectorAll(".pwt-next.struck").length).toBe(0);
    await act(async () => {
      fireEvent.click(card(c, 3));
    });
    await hover(plate);
    const tags = Array.from(plate.querySelectorAll(".pwt-threat.attack"));
    expect(tags.length).toBeGreaterThan(0);
    for (const t of tags) expect(text(t.querySelector(".pwt-threat-n"))).toBe("8");
    for (const t of tags) expect(text(t.querySelector("s.pwt-threat-before"))).toBe("14");
  });

  it("glance-test fixes: no caret on the next-act row, no dotted aim line, and the matchup tab opens with the acting companion's element dot", async () => {
    arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    expect(c.querySelector(".pwt-next-ptr")).toBeNull();
    const active = c.querySelector(".pwt-row.squad .pwt-plate.active .pwt-el")!.getAttribute("data-element")!;
    const tab = c.querySelector(".pwt-row.enemies .pwt-match")!;
    expect(tab.querySelector("i.pwt-match-dot")!.className).toContain(`el-${active}`);
    expect(tab.firstElementChild!.classList.contains("pwt-match-dot")).toBe(true);
    await act(async () => {
      fireEvent.click(card(c, 2));
    });
    await hover(c.querySelector(".pwt-row.enemies .pwt-plate")!);
    expect(c.querySelector(".pwt-aim-line")).toBeNull();
  });

  it("glance-test fixes: with a single-target move chosen and one candidate pointed at, the other candidates' previews step back; with none pointed, all stay full; an area move dims none", async () => {
    const { enemies } = arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    const plate = (id: string) => c.querySelector(`.pwt-row.enemies [data-unit="${id}"]`)!;
    await act(async () => {
      fireEvent.click(card(c, 2));
    });
    expect(c.querySelectorAll(".pwt-plate.preview-dim").length).toBe(0);
    await hover(plate(enemies[1]));
    expect(plate(enemies[0]).classList.contains("preview-dim")).toBe(true);
    expect(plate(enemies[1]).classList.contains("preview-dim")).toBe(false);
    await act(async () => {
      fireEvent.mouseLeave(plate(enemies[1]));
    });
    expect(c.querySelectorAll(".pwt-plate.preview-dim").length).toBe(0);
  });

  it("critic fixes: a capped mend lights the bar's end cap and draws the spill beyond it; an uncapped one does not", async () => {
    const { victim } = arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    const plate = c.querySelector(`.pwt-row.squad [data-unit="${victim}"]`)!;
    await hover(card(c, 4)); // mend 9 on 60 of 126: no cap
    expect(plate.querySelector(".pwt-health-cap, .pwt-health-over")).toBeNull();
    const saved = JSON.parse(localStorage.getItem(SAVE_KEY)!);
    saved.state.team.find((u: { id: string }) => u.id === victim).hp = 121; // 5 missing, 9 heals: 4 spill
    localStorage.setItem(SAVE_KEY, JSON.stringify(saved));
    cleanup();
    const again = mount().container as HTMLElement;
    const p2 = again.querySelector(`.pwt-row.squad [data-unit="${victim}"]`)!;
    await hover(card(again, 4));
    expect(p2.querySelector(".pwt-health-track.capped .pwt-health-cap")).toBeTruthy();
    expect(p2.querySelector(".pwt-health-over")!.getAttribute("data-over")).toBe("4");
    expect(text(p2.querySelector(".pwt-health-num"))).toBe("121→126");
  });

  it("critic fixes: the matchup tab is quiet (no lit class) at rest and for weaken, and lit only while an attack preview shows; no caret; the kill preview carries no amber", async () => {
    arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    const tabs = () => Array.from(c.querySelectorAll(".pwt-row.enemies .pwt-match"));
    expect(tabs().length).toBeGreaterThan(0);
    expect(tabs().every((t) => !t.classList.contains("lit"))).toBe(true);
    expect(c.querySelector(".pwt-match svg")).toBeNull();
    await hover(card(c, 2));
    expect(tabs().every((t) => !t.classList.contains("lit"))).toBe(true);
    await act(async () => {
      fireEvent.mouseLeave(card(c, 2));
    });
    await hover(card(c, 1));
    expect(tabs().every((t) => t.classList.contains("lit"))).toBe(true);
    expect(c.querySelector(".pwt-match .pwt-match-dot")).toBeTruthy();
  });

  it("decision 7: no banner note, no tip, no preview badge or chevron, no 'its hit' caption, in any state", async () => {
    arrange();
    const { container } = mount();
    const c = container as HTMLElement;
    for (const n of [1, 2, 3, 4]) {
      await hover(card(c, n));
      await act(async () => {
        fireEvent.click(card(c, n));
      });
      expect(c.querySelector(".pwt-note, .pwt-banner-status, .pwt-moves-tip, [data-moves-tip], .pwt-preview, [data-preview], .pwt-cell-chevron-wrap")).toBeNull();
      expect(c.textContent).not.toMatch(/its hit/i);
      expect(c.querySelector(".pwt-banner-line")!.textContent).toMatch(/^(Now choose a target\.|Tap again to use it\.)$/);
      await act(async () => {
        fireEvent.keyDown(window, { key: "Escape" });
      });
    }
  });
});
