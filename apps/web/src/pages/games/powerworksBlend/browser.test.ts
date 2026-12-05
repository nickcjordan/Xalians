// @vitest-environment node
// BLEND_BROWSER_URL opts into real Chrome geometry, input and reduced-motion checks.
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { chromium, type Browser, type Page } from "playwright-core";
import fs from "node:fs";
const base = process.env.BLEND_BROWSER_URL;
let browser: Browser;
const arrangements = new Map<string, { id: string; x: number; y: number }[]>();
const root = process.env.ARENA_CAPTURE_DIR;
async function settled(p: Page) {
  await p.waitForLoadState("networkidle");
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(350);
}
async function open(p: Page, query: string) {
  await p.goto(
    `${base}/scripts/blendReview/index.html?${query}${
      process.env.BLEND_QUERY || ""
    }`
  );
  await p.waitForLoadState("networkidle");
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(350);
}
async function local(p: Page) {
  return p.locator("[data-unit]").evaluateAll((es) =>
    es.map((e) => {
      const h = e as HTMLElement;
      return {
        id: h.dataset.unit,
        x: h.style.left,
        y: h.style.top,
        w: h.style.width,
        h: h.querySelector<HTMLElement>("[data-battle-figure]")!.style.height,
      };
    })
  );
}
async function geometry(p: Page) {
  return p.locator("main").evaluate((main) => {
    const boxes = Array.from(
      main.querySelectorAll<HTMLElement>(
        "[data-battle-figure],[data-plate],[data-friendly-tag],[data-side-effect-for],[data-charge]"
      )
    )
      .filter((e) => e.getBoundingClientRect().height > 1)
      .map((e) => ({
        id: e.closest<HTMLElement>("[data-unit]")!.dataset.unit,
        kind: e.hasAttribute("data-battle-figure")
          ? "figure"
          : e.hasAttribute("data-plate")
          ? "plate"
          : e.hasAttribute("data-friendly-tag")
          ? "tag"
          : e.hasAttribute("data-charge")
          ? "charge"
          : "note",
        r: e.getBoundingClientRect().toJSON(),
      }));
    const overlaps = (a: DOMRect, b: DOMRect) =>
      Math.min(a.right, b.right) > Math.max(a.left, b.left) + 0.5 &&
      Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top) + 0.5;
    const collisions: string[] = [];
    for (let i = 0; i < boxes.length; i++)
      for (const b of boxes.slice(i + 1))
        if (boxes[i].id !== b.id && overlaps(boxes[i].r, b.r))
          collisions.push(
            `${boxes[i].kind} ${boxes[i].id} / ${b.kind} ${b.id}`
          );
    const console = main
      .querySelector("[data-console]")!
      .getBoundingClientRect();
    const covered = boxes
      .filter(
        (b) =>
          b.r.bottom > console.top + 0.5 &&
          b.r.right > console.left + 0.5 &&
          b.r.left < console.right - 0.5
      )
      .map((b) => `${b.kind} ${b.id}`);
    const targets = Array.from(
      main.querySelectorAll<HTMLElement>("button:not(:disabled),a")
    )
      .filter(
        (e) =>
          e.getBoundingClientRect().height > 1 &&
          !e.closest("[inert]") &&
          !e.classList.contains("sr-only")
      )
      .map((e) => ({
        text: e.getAttribute("aria-label") ?? e.textContent,
        r: e.getBoundingClientRect().toJSON(),
      }));
    const controlCollisions: string[] = [];
    for (let i = 0; i < targets.length; i++)
      for (const b of targets.slice(i + 1))
        if (overlaps(targets[i].r, b.r))
          controlCollisions.push(`${targets[i].text} / ${b.text}`);
    const clipped = boxes
      .filter(
        (b) =>
          b.r.left < -0.5 ||
          b.r.right > innerWidth + 0.5 ||
          b.r.top < 88 - 0.5 ||
          b.r.bottom > innerHeight + 0.5
      )
      .map((b) => `${b.kind} ${b.id}`);
    const fonts = Array.from(main.querySelectorAll<HTMLElement>("*"))
      .filter(
        (e) =>
          Array.from(e.childNodes).some(
            (n) => n.nodeType === 3 && n.textContent?.trim()
          ) &&
          e.getBoundingClientRect().height > 1 &&
          !e.classList.contains("sr-only")
      )
      .map((e) => ({
        text: e.textContent,
        size:
          parseFloat(getComputedStyle(e).fontSize) *
          (e.closest("[data-scene-fit]")
            ? main
                .querySelector<HTMLElement>("[data-scene-fit]")!
                .getBoundingClientRect().width / 390
            : 1),
      }));
    const spills = Array.from(
      main.querySelectorAll<HTMLElement>(
        "[data-console],[data-move-row],[data-result]"
      )
    )
      .filter(
        (e) =>
          e.scrollHeight > e.clientHeight + 2 ||
          e.scrollWidth > e.clientWidth + 2
      )
      .map(
        (e) =>
          e.getAttribute("data-move-row") ??
          e.getAttribute("data-result") ??
          "console"
      );
    const scene = main.querySelector("[data-stage]")!.getBoundingClientRect();
    const normalized = boxes
      .filter((b) => b.kind === "figure")
      .map((b) => ({
        id: b.id!,
        x: (b.r.x + b.r.width / 2 - scene.x) / scene.width,
        y: (b.r.y + b.r.height / 2 - scene.y) / scene.height,
      }));
    const attachments = boxes
      .filter((b) => ["note", "tag"].includes(b.kind))
      .map((b) => {
        const distance = (p: typeof b) =>
          Math.hypot(
            b.r.x + b.r.width / 2 - p.r.x - p.r.width / 2,
            b.r.y + b.r.height / 2 - p.r.y - p.r.height / 2
          );
        const own = boxes.find((p) => p.id === b.id && p.kind === "plate")!;
        return {
          id: b.id,
          kind: b.kind,
          own: distance(own),
          other: Math.min(
            ...boxes
              .filter((p) => p.id !== b.id && p.kind === "plate")
              .map(distance)
          ),
        };
      });
    return {
      healthClipped: [...main.querySelectorAll("[data-health]")]
        .filter((e) => {
          const r = e.getBoundingClientRect(),
            plate = e.closest("[data-plate]")!.getBoundingClientRect();
          return (
            r.height > 1 && (r.top < plate.top || r.bottom > plate.bottom + 0.5)
          );
        })
        .map((e) => e.getAttribute("data-health")),
      unplaced: [...main.querySelectorAll('[data-label-placement="pending"]')]
        .filter((e) => e.getBoundingClientRect().height > 1)
        .map((e) => e.textContent),
      normalized,
      attachments,
      collisions,
      covered,
      controlCollisions,
      clipped,
      targets,
      fonts,
      spills,
      scroll:
        document.documentElement.scrollHeight > innerHeight ||
        document.documentElement.scrollWidth > innerWidth,
    };
  });
}
async function dialogRatios(p: Page) {
  return await p.locator("[role=dialog]").evaluate((root) => {
    const rgb = (s: string) =>
      s
        .match(/[\d.]+/g)!
        .slice(0, 3)
        .map(Number);
    const lum = (c: number[]) =>
      c
        .map((n) => n / 255)
        .map((n) => (n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4))
        .reduce((n, v, i) => n + v * [0.2126, 0.7152, 0.0722][i], 0);
    return [...root.querySelectorAll("*")]
      .filter((e) =>
        [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent?.trim())
      )
      .map((e) => {
        let bg: Element | null = e;
        const surface = (el: Element) =>
          el.classList.contains("key-primary")
            ? getComputedStyle(el, "::before").backgroundColor
            : getComputedStyle(el).backgroundColor;
        while (bg && surface(bg) === "rgba(0, 0, 0, 0)") bg = bg.parentElement;
        const f = lum(rgb(getComputedStyle(e).color)),
          b = lum(rgb(surface(bg!)));
        return {
          text: e.textContent,
          ratio: (Math.max(f, b) + 0.05) / (Math.min(f, b) + 0.05),
        };
      });
  });
}
describe.skipIf(!base)("approved arena browser contract", () => {
  beforeAll(async () => {
    if (root) {
      fs.mkdirSync(`${root}/browser-temp`, { recursive: true });
      process.env.TEMP = process.env.TMP = `${root}/browser-temp`;
    }
    browser = await chromium.launch({ executablePath: process.env.PW_CHROME });
  });
  afterAll(async () => {
    await browser?.close();
  });
  it.each([
    [390, 844],
    [430, 932],
    [768, 1024],
    [1280, 800],
    [1440, 900],
    [1920, 1080],
    [844, 390],
    [600, 900],
  ])(
    "fits one to four enemies at %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      const measurements = [];
      try {
        for (const name of ["one", "two", "three", "four", "ally"]) {
          await open(p, `state=arena&case=${name}`);
          let g = await geometry(p);
          measurements.push({ name, phase: "choosing", ...g });
          expect(g.collisions, `${name} choosing`).toEqual([]);
          expect(g.unplaced, `${name} attachments`).toEqual([]);
          expect(g.covered, `${name} covered`).toEqual([]);
          expect(g.spills, `${name} overflow`).toEqual([]);
          expect(g.scroll).toBe(false);
          expect(g.controlCollisions, `${name} controls`).toEqual([]);
          expect(g.clipped, `${name} clipping`).toEqual([]);
          expect(g.healthClipped, `${name} readable health`).toEqual([]);
          expect(await p.locator("[data-details-panel]").count()).toBe(
            width >= 1280 ? 1 : 0
          );
          const reference = arrangements.get(name);
          if (!reference) arrangements.set(name, g.normalized);
          else
            for (const unit of g.normalized) {
              const prior = reference.find((u) => u.id === unit.id)!;
              expect(
                Math.abs(unit.x - prior.x),
                `${name} ${unit.id} normalized x`
              ).toBeLessThanOrEqual(0.01);
              expect(
                Math.abs(unit.y - prior.y),
                `${name} ${unit.id} normalized y`
              ).toBeLessThanOrEqual(0.01);
            }
          for (const a of g.attachments)
            expect(a.own, `${name} ${a.id} ${a.kind}`).toBeLessThan(a.other);
          for (const t of g.targets) {
            expect(t.r.width, t.text ?? "").toBeGreaterThanOrEqual(44);
            expect(t.r.height, t.text ?? "").toBeGreaterThanOrEqual(44);
          }
          for (const f of g.fonts)
            expect(f.size, f.text ?? "").toBeGreaterThanOrEqual(11.99);
          expect(
            await p
              .locator(
                "[data-committed-act],[data-release-forecast],[data-next-hit],[data-threat]"
              )
              .count()
          ).toBe(0);
          const initial = await local(p);
          await p.locator('[data-result^="0-"]').first().click();
          expect(await local(p)).toEqual(initial);
          g = await geometry(p);
          expect(g.collisions, `${name} aiming`).toEqual([]);
          expect(g.covered, `${name} aiming covered`).toEqual([]);
          await p.getByRole("button", { name: "Back to moves" }).click();
          expect(await local(p)).toEqual(initial);
        }
      } finally {
        if (root)
          fs.writeFileSync(
            `${root}/geometry-${width}x${height}.json`,
            JSON.stringify(measurements, null, 2)
          );
        await p.close();
      }
    },
    120000
  );
  it.each([
    [390, 844],
    [430, 932],
    [768, 1024],
    [1280, 800],
    [1440, 900],
    [1920, 1080],
    [844, 390],
  ])(
    "protects dense, fallback and imminent-preparation regressions at %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        for (const name of [
          "161-phone-three-enemies-dense",
          "204-phone-slow-preview",
          "206-phone-inspect-slow-outcome",
          "023-standard-charge-release-choice",
        ]) {
          await open(p, `state=critic3&case=${name}`);
          const g = await geometry(p);
          expect(g.covered, `${name} covered`).toEqual([]);
          expect(g.unplaced, `${name} attachments`).toEqual([]);
          for (const a of g.attachments)
            expect(a.own, `${name} ${a.id} ${a.kind}`).toBeLessThan(a.other);
          expect(g.collisions, `${name} collision`).toEqual([]);
          expect(g.spills, `${name} overflow`).toEqual([]);
          expect(g.controlCollisions, `${name} controls`).toEqual([]);
          expect(g.clipped, `${name} clipping`).toEqual([]);
          expect(g.healthClipped, `${name} readable health`).toEqual([]);
        }
        await open(p, "state=critic");
        expect(await p.locator('[data-turn="M1"]').count()).toBe(1);
        expect(await p.locator('[data-turn="M2"]').count()).toBe(1);
      } finally {
        await p.close();
      }
    },
    60000
  );
  it.each(["camera", "fixed"])(
    "keeps every source position through a complete turn in %s mode",
    async (mode) => {
      const p = await browser.newPage({
        viewport: { width: 390, height: 844 },
        userAgent: "xalians-research/1.0",
      });
      try {
        await open(p, `state=arena&case=two&stage=${mode}`);
        const start = await local(p);
        await p.locator('[data-result="0-M4"]').click();
        expect(await local(p)).toEqual(start);
        await p.locator("[data-confirm]").click();
        for (let i = 0; i < 14; i++) {
          await p.waitForTimeout(70);
          expect(await local(p)).toEqual(start);
          const g = await geometry(p);
          expect(g.clipped, `${mode} clipping`).toEqual([]);
          expect(g.collisions, `${mode} collisions`).toEqual([]);
          expect(g.covered, `${mode} console coverage`).toEqual([]);
        }
        await p.waitForFunction(
          () =>
            document.querySelector("main")?.getAttribute("data-busy") ===
            "false"
        );
        expect(await local(p)).toEqual(start);
        await p.getByRole("button", { name: "Pass", exact: true }).click();
        let observedEnemy = false;
        for (let i = 0; i < 160; i++) {
          await p.waitForTimeout(70);
          expect(await local(p)).toEqual(start);
          if ((await p.locator("main").getAttribute("data-actor")) === "V3")
            observedEnemy = true;
          const g = await geometry(p);
          expect(g.clipped, `${mode} enemy clipping`).toEqual([]);
          expect(g.collisions, `${mode} enemy collisions`).toEqual([]);
          expect(g.covered, `${mode} enemy console coverage`).toEqual([]);
          if (
            i >= 14 &&
            (await p.locator("main").getAttribute("data-busy")) === "false"
          )
            break;
        }
        expect(observedEnemy).toBe(true);
        await p.waitForFunction(
          () =>
            document.querySelector("main")?.getAttribute("data-busy") ===
            "false"
        );
        expect(await local(p)).toEqual(start);
        if (mode === "fixed")
          expect(
            await p
              .locator("[data-stage]")
              .evaluate((e) => getComputedStyle(e).transform)
          ).toBe("matrix(1, 0, 0, 1, 0, 0)");
      } finally {
        await p.close();
      }
    },
    60000
  );
  it("sets both move and target with one tap for every result type and the squadmate tag", async () => {
    const p = await browser.newPage({
      viewport: { width: 390, height: 844 },
      userAgent: "xalians-research/1.0",
      reducedMotion: "reduce",
    });
    const evidence: {
      name: string;
      choice: string;
      move: string | null;
      target: string | null;
    }[] = [];
    try {
      for (const name of ["one", "two", "three", "four", "ally", "self"]) {
        await open(p, `state=arena&case=${name}`);
        const keys = await p
          .locator("[data-result]:not(:disabled)")
          .evaluateAll((es) => es.map((e) => e.getAttribute("data-result")!));
        for (const key of keys) {
          await p.locator(`[data-result="${key}"]`).click();
          await p.waitForFunction(
            () =>
              document
                .querySelector("[data-console]")
                ?.getAttribute("data-console-phase") === "aiming"
          );
          const move = await p
            .locator("[data-console]")
            .getAttribute("data-selected-move");
          const target = await p
            .locator("[data-console]")
            .getAttribute("data-aim-target");
          evidence.push({ name, choice: key, move, target });
          const split = key.lastIndexOf("-");
          expect(move).toBe(key.slice(0, split));
          expect(target).toBe(key.slice(split + 1));
          expect(await p.locator("[data-confirm]").isEnabled()).toBe(true);
          expect(
            await p.locator("[data-console]").getAttribute("data-console-phase")
          ).toBe("aiming");
          await p
            .getByRole("button", { name: "Back to moves", exact: true })
            .click();
        }
      }
      await open(p, "state=arena&case=ally");
      await p.locator('[data-friendly-tag="B"]').click();
      expect(
        await p.locator("[data-console]").getAttribute("data-aim-target")
      ).toBe("B");
      expect(await p.locator("[data-confirm]").isEnabled()).toBe(true);
    } finally {
      if (root)
        fs.writeFileSync(
          `${root}/one-tap-choices.json`,
          JSON.stringify(evidence, null, 2)
        );
      await p.close();
    }
  }, 120000);
  it("focuses desktop details, keeps the panel still through the camera, and empties defeated slots", async () => {
    const p = await browser.newPage({
      viewport: { width: 1440, height: 900 },
      userAgent: "xalians-research/1.0",
    });
    try {
      await open(p, "state=arena&case=two");
      await p.locator('[data-battle-figure="V3"]').hover();
      expect(await p.locator('[data-creature-details="V3"]').count()).toBe(1);
      expect(
        await p.locator('[data-creature-details="V3"]').textContent()
      ).not.toMatch(/on Bioflim/);
      await p.locator('[data-battle-figure="B"]').click();
      expect(
        await p
          .locator('[data-creature-details="B"] [data-status-detail]')
          .count()
      ).toBeGreaterThan(0);
      const panel = await p.locator("[data-details-panel]").boundingBox();
      const start = await local(p);
      await p.locator('[data-result="0-M4"]').click();
      await p.locator("[data-confirm]").click();
      for (let i = 0; i < 10; i++) {
        await p.waitForTimeout(80);
        expect(await p.locator("[data-details-panel]").boundingBox()).toEqual(
          panel
        );
      }
      await p.waitForFunction(
        () =>
          document.querySelector("main")?.getAttribute("data-busy") === "false"
      );
      expect(await p.locator('[data-unit="M4"]').isVisible()).toBe(false);
      expect(await p.locator('[data-health="M4"]').isVisible()).toBe(false);
      expect(await local(p)).toEqual(start);
    } finally {
      await p.close();
    }
  }, 60000);
  it("keeps all four squad slots across every sector", async () => {
    const p = await browser.newPage({
      viewport: { width: 390, height: 844 },
      userAgent: "xalians-research/1.0",
      reducedMotion: "reduce",
    });
    try {
      let slots;
      for (const state of ["hippochamp", "sector2", "sector3charge", "boss"]) {
        await open(p, `state=${state}`);
        const current = (await local(p)).filter((x) =>
          ["Vo", "Ve", "H", "B"].includes(x.id!)
        );
        if (slots) expect(current).toEqual(slots);
        else slots = current;
      }
    } finally {
      await p.close();
    }
  }, 60000);
  it("cuts motion, traps and returns dialog focus, and persists the Fixed toggle", async () => {
    const p = await browser.newPage({
      viewport: { width: 390, height: 844 },
      userAgent: "xalians-research/1.0",
      reducedMotion: "reduce",
    });
    try {
      await open(p, "state=arena&case=two");
      expect(
        await p
          .locator("[data-stage]")
          .evaluate((e) => getComputedStyle(e).transitionProperty)
      ).toBe("none");
      await p.getByRole("button", { name: "Menu", exact: true }).click();
      await p.getByRole("radio", { name: "Fixed", exact: true }).click();
      await p.getByRole("button", { name: "Close", exact: true }).click();
      await p.reload();
      await p.waitForLoadState("networkidle");
      expect(await p.locator("main").getAttribute("data-stage-mode")).toBe(
        "fixed"
      );
      await p
        .getByRole("button", { name: "Details for Emergency Water Cannon" })
        .click();
      await p.keyboard.press("Tab");
      expect(
        await p.evaluate(
          () => !!document.activeElement?.closest("[role=dialog]")
        )
      ).toBe(true);
      await p.keyboard.press("Escape");
      await p.locator("[role=dialog]").waitFor({ state: "detached" });
      expect(await p.locator("[role=dialog]").count()).toBe(0);
    } finally {
      await p.close();
    }
  });
  it.each(["move", "enemy", "squadmate"])(
    "keeps the %s phone sheet opaque and readable",
    async (kind) => {
      const p = await browser.newPage({
        viewport: { width: 390, height: 844 },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await open(p, "state=arena&case=two");
        if (kind === "move")
          await p
            .getByRole("button", {
              name: "Details for Emergency Water Cannon",
              exact: true,
            })
            .click();
        else {
          await p.locator('[data-result="0-M4"]').click();
          await p
            .locator(`[data-creature-info="${kind === "enemy" ? "V3" : "B"}"]`)
            .click();
        }
        await p.waitForTimeout(350);
        expect(
          await p
            .locator("[role=dialog]")
            .evaluate((e) => getComputedStyle(e).opacity)
        ).toBe("1");
        const ratios = await dialogRatios(p);
        for (const r of ratios)
          expect(r.ratio, r.text ?? "").toBeGreaterThanOrEqual(4.5);
        await p.keyboard.press("Tab");
        expect(
          await p.evaluate(
            () => !!document.activeElement?.closest("[role=dialog]")
          )
        ).toBe(true);
        await p.keyboard.press("Escape");
        await p.locator("[role=dialog]").waitFor({ state: "detached" });
        expect(await p.locator("[role=dialog]").count()).toBe(0);
        if (kind !== "move")
          expect(
            await p.locator("[data-console]").getAttribute("data-aim-target")
          ).toBe("M4");
      } finally {
        await p.close();
      }
    },
    60000
  );
  it.each(["fresh", "lesson", "camp", "ending"])(
    "%s dialog text meets 4.5:1 at both sizes",
    async (mode) => {
      for (const [width, height] of [
        [1440, 900],
        [390, 844],
      ]) {
        const p = await browser.newPage({
          viewport: { width, height },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        try {
          await p.goto(
            `${base}/scripts/blendReview/index.html?state=${mode}${
              process.env.BLEND_QUERY || ""
            }`
          );
          await settled(p);
          if (mode === "lesson") {
            if (width < 520)
              await p
                .getByRole("button", { name: "Menu", exact: true })
                .click();
            await p.getByRole("button", { name: "Guide", exact: true }).click();
          }
          const ratios = await dialogRatios(p);
          expect(ratios.length).toBeGreaterThan(3);
          for (const r of ratios)
            expect(r.ratio, r.text ?? "").toBeGreaterThanOrEqual(4.5);
        } finally {
          await p.close();
        }
      }
    },
    120000
  );
});
