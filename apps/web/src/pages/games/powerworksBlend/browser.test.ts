// @vitest-environment node
// BLEND_BROWSER_URL opts into real Chrome geometry, input and reduced-motion checks.
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { chromium, type Browser, type Page } from "playwright-core";
import fs from "node:fs";
const base = process.env.BLEND_BROWSER_URL;
let browser: Browser;
const root = process.env.ARENA_CAPTURE_DIR;
async function settled(p: Page) {
  await p.waitForLoadState("networkidle");
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(350);
}
async function open(p: Page, query: string) {
  await p.goto(`${base}/scripts/blendReview/index.html?${query}`);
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
        x: h.offsetLeft,
        y: h.offsetTop,
        w: h.offsetWidth,
        h: h.querySelector<HTMLElement>("[data-battle-figure]")!.offsetHeight,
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
    ).map((e) => ({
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
        size: parseFloat(getComputedStyle(e).fontSize),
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
    return {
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
    [1440, 900],
    [844, 390],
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
          expect(g.covered, `${name} covered`).toEqual([]);
          expect(g.spills, `${name} overflow`).toEqual([]);
          expect(g.scroll).toBe(false);
          expect(g.controlCollisions, `${name} controls`).toEqual([]);
          expect(g.clipped, `${name} clipping`).toEqual([]);
          for (const t of g.targets) {
            expect(t.r.width, t.text ?? "").toBeGreaterThanOrEqual(44);
            expect(t.r.height, t.text ?? "").toBeGreaterThanOrEqual(44);
          }
          for (const f of g.fonts)
            expect(f.size, f.text ?? "").toBeGreaterThanOrEqual(12);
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
    [1440, 900],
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
          expect(g.collisions, `${name} collision`).toEqual([]);
          expect(g.spills, `${name} overflow`).toEqual([]);
          expect(g.controlCollisions, `${name} controls`).toEqual([]);
          expect(g.clipped, `${name} clipping`).toEqual([]);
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
        for (let i = 0; i < 14; i++) {
          await p.waitForTimeout(70);
          expect(await local(p)).toEqual(start);
          if ((await p.locator("main").getAttribute("data-actor")) === "V3")
            observedEnemy = true;
          const g = await geometry(p);
          expect(g.clipped, `${mode} enemy clipping`).toEqual([]);
          expect(g.collisions, `${mode} enemy collisions`).toEqual([]);
          expect(g.covered, `${mode} enemy console coverage`).toEqual([]);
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
          await p.goto(`${base}/scripts/blendReview/index.html?state=${mode}`);
          await settled(p);
          if (mode === "lesson")
            await p.getByRole("button", { name: "Guide", exact: true }).click();
          const ratios = await p.locator("[role=dialog]").evaluate((root) => {
            const rgb = (s: string) =>
              s
                .match(/[\d.]+/g)!
                .slice(0, 3)
                .map(Number);
            const lum = (c: number[]) =>
              c
                .map((n) => n / 255)
                .map((n) =>
                  n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4
                )
                .reduce((n, v, i) => n + v * [0.2126, 0.7152, 0.0722][i], 0);
            return [...root.querySelectorAll("*")]
              .filter((e) =>
                [...e.childNodes].some(
                  (n) => n.nodeType === 3 && n.textContent?.trim()
                )
              )
              .map((e) => {
                let bg: Element | null = e;
                const surface = (el: Element) =>
                  el.classList.contains("key-primary")
                    ? getComputedStyle(el, "::before").backgroundColor
                    : getComputedStyle(el).backgroundColor;
                while (bg && surface(bg) === "rgba(0, 0, 0, 0)")
                  bg = bg.parentElement;
                const f = lum(rgb(getComputedStyle(e).color)),
                  b = lum(rgb(surface(bg!)));
                return {
                  text: e.textContent,
                  ratio: (Math.max(f, b) + 0.05) / (Math.min(f, b) + 0.05),
                };
              });
          });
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
