// @vitest-environment node
// Opt in with BLEND_BROWSER_URL and PW_CHROME pointing to a running Vite and Chromium.
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { chromium, type Browser, type Page } from "playwright-core";
import { critic3Cases } from "../../../../scripts/blendReview/critic3";
const base = process.env.BLEND_BROWSER_URL;
let browser: Browser;
async function settled(p: Page) {
  await p.waitForLoadState("networkidle");
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(500);
  await p.locator("main[data-blend-screen]").waitFor();
}
describe.skipIf(!base)("blend rendered layout and dialog contrast", () => {
  beforeAll(async () => {
    browser = await chromium.launch({ executablePath: process.env.PW_CHROME });
  });
  afterAll(async () => {
    await browser?.close();
  }, 60000);
  it.each([
    [844, 390],
    [1280, 720],
  ])(
    "protects all critic 3 comparison boxes at %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      const overlaps = (
        a: { left: number; right: number; top: number; bottom: number },
        b: typeof a
      ) =>
        Math.min(a.right, b.right) > Math.max(a.left, b.left) + 0.5 &&
        Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top) + 0.5;
      try {
        for (const name of Object.keys(critic3Cases)) {
          for (const preview of [false, true]) {
            await p.goto(
              `${base}/scripts/blendReview/index.html?state=critic3&case=${name}`
            );
            await settled(p);
            if (preview && name.includes("slow-preview"))
              await p.locator('[data-move="2"]').click();
            if (preview && name === "161-phone-three-enemies-dense") {
              await p.locator('[data-move="1"]').click();
              await p.locator('[data-plate="D2"]').hover();
            }
            const boxes = await p
              .locator(
                "[data-battle-figure], [data-plate], [data-result], [data-move], [aria-label=Timeline]"
              )
              .evaluateAll((es) =>
                es.map((e) => ({
                  kind: e.hasAttribute("data-battle-figure")
                    ? "figure"
                    : e.hasAttribute("data-plate")
                    ? "plate"
                    : e.hasAttribute("data-result")
                    ? "row"
                    : e.hasAttribute("data-move")
                    ? "key"
                    : "timeline",
                  owner: e.closest("[data-plate]")?.getAttribute("data-plate"),
                  id:
                    e.getAttribute("data-battle-figure") ??
                    e.getAttribute("data-plate") ??
                    e.getAttribute("data-result") ??
                    e.getAttribute("data-move"),
                  r: e.getBoundingClientRect().toJSON(),
                  clientWidth: e.clientWidth,
                  scrollWidth: e.scrollWidth,
                  clientHeight: e.clientHeight,
                  scrollHeight: e.scrollHeight,
                }))
              );
            const figures = boxes.filter((b) => b.kind === "figure");
            expect(figures.length).toBeGreaterThanOrEqual(6);
            for (let i = 0; i < figures.length; i++) {
              const figure = figures[i];
              for (const other of figures.slice(i + 1))
                expect(
                  overlaps(figure.r, other.r),
                  `${name}: figure ${figure.id} overlaps figure ${other.id}`
                ).toBe(false);
              for (const protectedBox of boxes.filter(
                (b) =>
                  b.kind !== "figure" &&
                  !(b.kind === "plate" && b.id === figure.owner)
              ))
                expect(
                  overlaps(figure.r, protectedBox.r),
                  `${name}: figure ${figure.id} covers ${protectedBox.kind} ${protectedBox.id}`
                ).toBe(false);
            }
            if (height === 390) {
              expect(await p.locator('[data-lane="figures"]').count()).toBe(0);
              const portraits = await p
                .locator("[data-plate]")
                .evaluateAll((plates) =>
                  plates.map((plate) => {
                    const portrait = plate.querySelector(
                      "[data-plate-portrait]"
                    );
                    const art = portrait?.querySelector("img, svg");
                    return {
                      id: plate.getAttribute("data-plate"),
                      portraitId: portrait?.getAttribute("data-plate-portrait"),
                      count: plate.querySelectorAll("[data-battle-figure]")
                        .length,
                      r: portrait?.getBoundingClientRect().toJSON(),
                      header: plate
                        .querySelector("[data-plate-header]")!
                        .getBoundingClientRect()
                        .toJSON(),
                      name: plate
                        .querySelector("[data-creature-name]")!
                        .getBoundingClientRect()
                        .toJSON(),
                      artLoaded:
                        art instanceof HTMLImageElement
                          ? art.complete && art.naturalHeight > 0
                          : !!art,
                    };
                  })
                );
              expect(portraits).toHaveLength(figures.length);
              for (const portrait of portraits) {
                expect(portrait.count, `${name} ${portrait.id}`).toBe(1);
                expect(portrait.portraitId).toBe(portrait.id);
                expect(portrait.artLoaded).toBe(true);
                expect(portrait.r!.height).toBeGreaterThanOrEqual(28);
                expect(portrait.r!.width).toBeGreaterThanOrEqual(28);
                expect(portrait.r!.left).toBeGreaterThanOrEqual(
                  portrait.header.left
                );
                expect(portrait.r!.right).toBeLessThanOrEqual(
                  portrait.name.left
                );
                expect(portrait.r!.top).toBeGreaterThanOrEqual(
                  portrait.header.top
                );
                expect(portrait.r!.bottom).toBeLessThanOrEqual(
                  portrait.header.bottom
                );
              }
            } else {
              expect(await p.locator("[data-plate-portrait]").count()).toBe(0);
            }
            const rowFonts = await p
              .locator("[data-result-label]")
              .evaluateAll((es) =>
                es.map((e) => ({
                  label: getComputedStyle(e).fontFamily,
                  row: getComputedStyle(e.closest("[data-result]")!).fontFamily,
                }))
              );
            expect(rowFonts.length).toBeGreaterThan(0);
            for (const fonts of rowFonts) expect(fonts.label).toBe(fonts.row);
            const plates = boxes.filter((b) => b.kind === "plate");
            for (let i = 0; i < plates.length; i++)
              for (const other of plates.slice(i + 1))
                expect(
                  overlaps(plates[i].r, other.r),
                  `${name}: ${plates[i].id} overlaps ${other.id}`
                ).toBe(false);
            for (const plate of plates)
              for (const key of boxes.filter((b) => b.kind === "key"))
                expect(
                  overlaps(plate.r, key.r),
                  `${name}: plate ${plate.id} covers key ${key.id}`
                ).toBe(false);
            for (const box of boxes.filter(
              (b) => b.kind === "key" || b.kind === "row"
            )) {
              expect(
                box.scrollWidth,
                `${name} ${box.id} horizontal overflow`
              ).toBeLessThanOrEqual(box.clientWidth + 1);
              if (box.kind === "key")
                expect(
                  box.scrollHeight,
                  `${name} key ${box.id} vertical overflow`
                ).toBeLessThanOrEqual(box.clientHeight + 1);
            }
            for (const label of await p.locator("[data-committed-act]").all()) {
              const r = await label.boundingBox();
              expect(
                r!.y + r!.height,
                `${name} rail label`
              ).toBeLessThanOrEqual(height === 390 ? 100 : 148);
              expect(await label.innerText()).toMatch(
                /Strike|Beam|Ram|Shield cycle|Core surge|Rush|Release interrupted/
              );
            }
            for (const chip of await p.locator("[data-aim-chip]").all()) {
              const r = await chip.boundingBox();
              expect(r!.width).toBeGreaterThanOrEqual(44);
              expect(r!.height).toBeGreaterThanOrEqual(44);
            }
          }
        }
      } finally {
        await p.close();
      }
    },
    120000
  );
  it.each(
    [
      "critic",
      "voltish",
      "hippochamp",
      "sector2",
      "sector2voltish",
      "sector3charge",
      "critic2-mobile&step=6",
      "critic2-mobile&step=15",
      "critic2-mobile&step=41",
      "critic2-mobile&step=56",
      "critic2-mobile&step=5",
    ].flatMap(
      (mode) =>
        [
          [mode, 1280, 720],
          [mode, 844, 390],
        ] as [string, number, number][]
    )
  )(
    "bounds every plate and result row in %s at %sx%s",
    async (mode, width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await p.goto(`${base}/scripts/blendReview/index.html?state=${mode}`);
        await settled(p);
        const boxes = await p.locator("[data-plate]").evaluateAll((es) =>
          es.map((e) => ({
            id: e.getAttribute("data-plate")!,
            side: e.closest("[data-lane]")!.getAttribute("data-lane"),
            r: e.getBoundingClientRect().toJSON(),
          }))
        );
        expect(boxes.length).toBeGreaterThanOrEqual(6);
        const rows = await p.locator("[data-result]").evaluateAll((es) =>
          es.map((e) => ({
            id: e.getAttribute("data-result"),
            width: e.clientWidth,
            scroll: e.scrollWidth,
          }))
        );
        for (const row of rows)
          expect(row.scroll, row.id ?? "").toBeLessThanOrEqual(row.width + 1);
        const fits = await p
          .locator("[data-move], [data-plate]")
          .evaluateAll((es) =>
            es.map((e) => ({
              move: e.hasAttribute("data-move"),
              text: e.textContent,
              width: e.clientWidth,
              scrollWidth: e.scrollWidth,
              height: e.clientHeight,
              scrollHeight: e.scrollHeight,
            }))
          );
        for (const e of fits) {
          expect(e.scrollWidth, e.text ?? "").toBeLessThanOrEqual(e.width + 1);
          if (e.move)
            expect(e.scrollHeight, e.text ?? "").toBeLessThanOrEqual(
              e.height + 1
            );
        }
        const contentBounds = await p
          .locator("[data-move]")
          .evaluateAll((keys) =>
            keys.flatMap((key) => {
              const b = key.getBoundingClientRect();
              return [...key.children]
                .filter((child) => child.textContent?.trim())
                .map((child) => {
                  const range = document.createRange();
                  range.selectNodeContents(child);
                  const r = range.getBoundingClientRect();
                  return {
                    text: child.textContent,
                    visible: getComputedStyle(child).display !== "none",
                    top: r.top - b.top,
                    bottom: r.bottom - b.top,
                    height: b.height,
                    right: r.right - b.left,
                    width: b.width,
                  };
                });
            })
          );
        for (const child of contentBounds) {
          expect(child.visible, child.text ?? "").toBe(true);
          expect(child.top, child.text ?? "").toBeGreaterThanOrEqual(0);
          expect(child.bottom, child.text ?? "").toBeLessThanOrEqual(
            child.height + 1
          );
          expect(child.right, child.text ?? "").toBeLessThanOrEqual(
            child.width + 1
          );
        }
        if (height === 390) {
          const figures = await p
            .locator("[data-battle-figure]")
            .evaluateAll((es) =>
              es.map((e) => {
                const r = e.getBoundingClientRect();
                return {
                  display: getComputedStyle(e).display,
                  width: r.width,
                  height: r.height,
                  top: r.top,
                  bottom: r.bottom,
                };
              })
            );
          expect(figures.length).toBeGreaterThanOrEqual(6);
          for (const figure of figures) {
            expect(figure.display).not.toBe("none");
            expect(figure.width).toBeGreaterThanOrEqual(28);
            expect(figure.height).toBeGreaterThanOrEqual(28);
            expect(figure.top).toBeGreaterThanOrEqual(100);
            expect(figure.bottom).toBeLessThanOrEqual(height - 80);
          }
        }
        const names = await p
          .locator("[data-creature-name]")
          .evaluateAll((es) =>
            es.map((e) => {
              const range = document.createRange();
              range.selectNodeContents(e);
              return {
                name: e.textContent,
                text: range.getBoundingClientRect().toJSON(),
                plate: e
                  .closest("[data-plate]")!
                  .getBoundingClientRect()
                  .toJSON(),
              };
            })
          );
        for (const n of names) {
          expect(n.text.left, n.name ?? "").toBeGreaterThanOrEqual(
            n.plate.left
          );
          expect(n.text.right, n.name ?? "").toBeLessThanOrEqual(n.plate.right);
          expect(n.text.bottom, n.name ?? "").toBeLessThanOrEqual(
            n.plate.bottom
          );
        }
        expect(await p.locator("main").innerText()).not.toMatch(
          /\d+t\b|%\d|\bOnce\b|\brepeatable\b|\bbrief\b|\bKO\b|\bXP\b/
        );
        const lanes = await p
          .locator("[data-lane]")
          .evaluateAll((es) =>
            Object.fromEntries(
              es.map((e) => [
                e.getAttribute("data-lane"),
                e.getBoundingClientRect().toJSON(),
              ])
            )
          );
        for (const box of boxes) {
          const lane = lanes[box.side!];
          expect(box.r.left, box.id).toBeGreaterThanOrEqual(0);
          expect(box.r.right, box.id).toBeLessThanOrEqual(width);
          expect(box.r.top, box.id).toBeGreaterThanOrEqual(lane.top);
          expect(box.r.bottom, box.id).toBeLessThanOrEqual(lane.bottom);
        }
        if (height === 390) {
          const figures = await p
            .locator("[data-battle-figure]")
            .evaluateAll((es) =>
              es.map((e) => ({
                id: e.getAttribute("data-battle-figure"),
                side: e.closest("[data-lane]")!.getAttribute("data-lane"),
                r: e.getBoundingClientRect().toJSON(),
              }))
            );
          for (const figure of figures)
            for (const box of boxes.filter((b) => b.side !== figure.side))
              expect(
                Math.min(figure.r.right, box.r.right) <=
                  Math.max(figure.r.left, box.r.left) ||
                  Math.min(figure.r.bottom, box.r.bottom) <=
                    Math.max(figure.r.top, box.r.top),
                `${figure.id} figure covers ${box.id}`
              ).toBe(true);
        }
        for (const enemy of boxes.filter((b) => b.side === "enemies"))
          for (const friend of boxes.filter((b) => b.side === "squad"))
            expect(
              Math.min(enemy.r.right, friend.r.right) <=
                Math.max(enemy.r.left, friend.r.left) ||
                Math.min(enemy.r.bottom, friend.r.bottom) <=
                  Math.max(enemy.r.top, friend.r.top),
              `${enemy.id}/${friend.id}`
            ).toBe(true);
        expect(
          await p.getByText("Too many outcomes", { exact: false }).count()
        ).toBe(0);
      } finally {
        await p.close();
      }
    },
    120000
  );
  it.each([
    [844, 390],
    [1280, 720],
  ])(
    "keeps the resolved Slow origin at its actual prior position at %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await p.goto(
          `${base}/scripts/blendReview/index.html?state=critic3&case=204-phone-slow-preview`
        );
        await settled(p);
        await p
          .getByRole("button", { name: "Inspect", exact: true })
          .first()
          .click();
        await p.locator('[data-move="2"]').click();
        await p.locator('[data-plate="B4"]').click();
        let found = false;
        for (let i = 0; i < 40; i++) {
          const before = await p
            .locator('[data-slot="B4"][data-ghost="false"]')
            .boundingBox();
          await p
            .getByRole("button", { name: "Next beat", exact: true })
            .click();
          if (await p.locator('[data-slow-origin="B4"]').count()) {
            const origin = await p
              .locator('[data-slow-origin="B4"]')
              .boundingBox();
            expect(origin!.x).toBeCloseTo(before!.x, 2);
            found = true;
            break;
          }
        }
        expect(found).toBe(true);
        await p.getByRole("button", { name: "Skip", exact: true }).click();
        expect(await p.locator("[data-last-rail-cause]").innerText()).toContain(
          "B delayed by Slow"
        );
      } finally {
        await p.close();
      }
    },
    120000
  );
  it.each([
    [1280, 720],
    [844, 390],
  ])(
    "keeps long combat and recovery handoffs inside %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        for (const mode of ["voltish", "camp3"]) {
          await p.goto(`${base}/scripts/blendReview/index.html?state=${mode}`);
          await settled(p);
          if (mode === "camp3")
            await p
              .getByRole("button", { name: "Continue", exact: true })
              .click();
          else {
            await p.locator('[data-move="2"]').click();
            await p.locator('[data-plate="M1"]').click();
          }
          await p.locator("main[data-busy=false]").waitFor();
          const boxes = await p
            .locator("[data-plate]")
            .evaluateAll((es) =>
              es.map((e) => e.getBoundingClientRect().toJSON())
            );
          for (const box of boxes) {
            expect(box.left).toBeGreaterThanOrEqual(0);
            expect(box.right).toBeLessThanOrEqual(width);
          }
        }
      } finally {
        await p.close();
      }
    },
    120000
  );
  it.each([
    [1280, 720],
    [844, 390],
  ])(
    "keeps Guide close fixed and its default reference fitted at %sx%s",
    async (width, height) => {
      const p = await browser.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await p.goto(`${base}/scripts/blendReview/index.html?state=voltish`);
        await settled(p);
        await p.getByRole("button", { name: "Guide", exact: true }).click();
        const metrics = await p.locator("[data-dialog-body]").evaluate((e) => ({
          client: e.clientHeight,
          scroll: e.scrollHeight,
        }));
        expect(metrics.scroll).toBeLessThanOrEqual(metrics.client + 1);
        await p.getByText("Effect reference", { exact: true }).click();
        await p.locator("[data-dialog-body]").evaluate((e) => {
          e.scrollTop = e.scrollHeight;
        });
        const close = await p
          .getByRole("button", { name: "Close", exact: true })
          .boundingBox();
        expect(close!.y).toBeGreaterThanOrEqual(0);
        expect(close!.y + close!.height).toBeLessThanOrEqual(height);
      } finally {
        await p.close();
      }
    }
  );
  it("shows a conditional Slow destination and marks displacement at the owned release slot", async () => {
    const p = await browser.newPage({
      viewport: { width: 844, height: 390 },
      userAgent: "xalians-research/1.0",
    });
    try {
      await p.goto(`${base}/scripts/blendReview/index.html?state=hippochamp`);
      await settled(p);
      await p.locator('[data-move="2"]').hover();
      await p.waitForTimeout(350);
      expect(
        await p.locator('[aria-label*="conditional timeline shift"]').count()
      ).toBeGreaterThan(0);
      const destinations = await p
        .locator("[data-slow-preview]")
        .evaluateAll((es) =>
          es.map((e) => ({
            x: e.getBoundingClientRect().x,
            label: e.getAttribute("aria-label"),
          }))
        );
      expect(new Set(destinations.map((x) => x.x)).size).toBe(
        destinations.length
      );
      for (const d of destinations) expect(d.label).toContain("75%");
      const railBounds = await p
        .locator("[data-slow-preview], [data-slot][data-ghost]")
        .evaluateAll((es) =>
          es.map((e) => ({
            left: e.getBoundingClientRect().left,
            right: e.getBoundingClientRect().right,
          }))
        );
      for (let i = 0; i < railBounds.length; i++)
        for (let j = i + 1; j < railBounds.length; j++)
          expect(
            Math.min(railBounds[i].right, railBounds[j].right) <=
              Math.max(railBounds[i].left, railBounds[j].left)
          ).toBe(true);
      await p.goto(
        `${base}/scripts/blendReview/index.html?state=sector3charge`
      );
      await settled(p);
      expect(await p.locator('[data-charge-owner="V3"]').count()).toBe(1);
      await p.locator('[data-move="3"]').click();
      await p.locator('[data-plate="V3"]').click();
      await p.getByRole("button", { name: "Inspect", exact: true }).click();
      for (
        let i = 0;
        i < 12 && (await p.locator('[data-rail-cause="V3"]').count()) === 0;
        i++
      )
        await p.getByRole("button", { name: "Next beat", exact: true }).click();
      expect(await p.locator('[data-rail-cause="V3"]').textContent()).toContain(
        "Charge broken"
      );
      expect(await p.locator('[data-blocked-slot="V3"]').textContent()).toBe(
        "×"
      );
      expect(await p.locator('[data-release-forecast="V3"]').count()).toBe(0);
    } finally {
      await p.close();
    }
  }, 120000);
  it("marks the actual stunned opportunity as blocked on the rail", async () => {
    const p = await browser.newPage({
      viewport: { width: 844, height: 390 },
      userAgent: "xalians-research/1.0",
    });
    try {
      await p.goto(
        `${base}/scripts/blendReview/index.html?state=voltish&seed=53`
      );
      await settled(p);
      await p.locator('[data-move="2"]').click();
      await p.locator('[data-plate="M1"]').click();
      await p.getByRole("button", { name: "Inspect", exact: true }).click();
      await p.getByRole("button", { name: "Skip", exact: true }).click();
      for (
        let i = 0;
        i < 40 && (await p.locator('[data-rail-cause="M1"]').count()) === 0;
        i++
      ) {
        if ((await p.locator("main").getAttribute("data-busy")) === "true")
          await p
            .getByRole("button", { name: "Next beat", exact: true })
            .click();
        else await p.getByRole("button", { name: "Pass", exact: true }).click();
      }
      expect(await p.locator('[data-rail-cause="M1"]').textContent()).toContain(
        "Stun: turn blocked"
      );
      expect(await p.locator('[data-blocked-slot="M1"]').count()).toBe(1);
    } finally {
      await p.close();
    }
  }, 120000);
  it.each(["fresh", "lesson", "camp", "ending"])(
    "%s dialog text meets 4.5:1 at both sizes",
    async (mode) => {
      for (const [width, height] of [
        [1280, 720],
        [844, 390],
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
