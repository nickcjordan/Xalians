// @vitest-environment node
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { chromium, type Browser, type Page } from "playwright-core";
const base = process.env.BLEND_BROWSER_URL;
let browser: Browser;
async function open(p: Page, name = "two") {
  await p.goto(
    `${base}/scripts/blendReview/index.html?state=arena&case=${name}${
      process.env.BLEND_QUERY || ""
    }`,
    { waitUntil: "networkidle" }
  );
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(350);
}
async function actor(p: Page, id: string, side: string) {
  const choosing =
    (await p.locator("main").getAttribute("data-busy")) === "false";
  const lighting = await p
    .locator("[data-unit]:not([hidden])")
    .evaluateAll((es) =>
      es.map((e) => {
        const f = getComputedStyle(e.querySelector("[data-battle-figure]")!);
        return {
          id: e.getAttribute("data-unit"),
          alive: Number(e.querySelector("[data-health]")?.textContent) > 0,
          enemy:
            e
              .querySelector("[data-side-shape]")
              ?.getAttribute("data-side-shape") === "angular",
          opacity: Number(f.opacity),
          filter: f.filter,
        };
      })
    );
  for (const unit of lighting.filter((u) => u.alive)) {
    expect(unit.opacity).toBe(1);
    if (unit.id !== id)
      expect(unit.filter).toBe(
        choosing && unit.enemy ? "none" : "brightness(0.58) contrast(0.88)"
      );
  }
  const markers = p.locator("[data-actor-light]");
  expect(await markers.count()).toBe(1);
  expect(await markers.getAttribute("data-actor-side")).toBe(side);
  expect(
    await markers.evaluate(
      (e) => e.closest<HTMLElement>("[data-unit]")!.dataset.unit
    )
  ).toBe(id);
  expect(await p.locator("[data-turn-current]").getAttribute("data-turn")).toBe(
    id
  );
  const m = (await markers.boundingBox())!,
    f = (await p.locator(`[data-battle-figure="${id}"]`).boundingBox())!;
  expect(Math.abs(m.x + m.width / 2 - f.x - f.width / 2)).toBeLessThan(1);
  expect(m.y).toBeGreaterThan(f.y);
  await expect
    .poll(
      async () => (await p.locator("[data-turn-current]").boundingBox())!.height
    )
    .toBe(44);
  const current = (await p.locator("[data-turn-current]").boundingBox())!,
    next = (await p.locator("[data-turn]").nth(1).boundingBox())!;
  expect(current.height).toBeGreaterThan(next.height);
  const clippedHP = await p.locator("[data-health]").evaluateAll((es) =>
    es
      .filter((e) => {
        const r = e.getBoundingClientRect(),
          plate = e.closest("[data-plate]")!.getBoundingClientRect();
        return (
          r.height > 1 &&
          (r.top < plate.top - 0.5 ||
            r.bottom > plate.bottom + 0.5 ||
            r.top < 88 ||
            r.bottom > innerHeight + 0.5)
        );
      })
      .map((e) => e.getAttribute("data-health"))
  );
  expect(clippedHP).toEqual([]);
  const coveredHealth = await p
    .locator("[data-actor-pointer]")
    .evaluate((e) => {
      const own = e.closest("[data-unit]")!.getAttribute("data-unit"),
        a = e.getBoundingClientRect();
      return [...document.querySelectorAll("[data-health]")]
        .filter(
          (h) => h.closest("[data-unit]")!.getAttribute("data-unit") !== own
        )
        .filter((h) => {
          const b = h.getBoundingClientRect();
          return (
            b.height > 1 &&
            Math.min(a.right, b.right) > Math.max(a.left, b.left) + 0.5 &&
            Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top) + 0.5
          );
        })
        .map((h) => h.getAttribute("data-health"));
    });
  expect(coveredHealth).toEqual([]);
  // Marker attributes must be absent on every other unit, including the aim target.
  expect(
    await p
      .locator(`[data-unit]:not([data-unit="${id}"]) [data-actor-light]`)
      .count()
  ).toBe(0);
}
describe.skipIf(!base)(
  "arena turn readability and polish 2 browser contract",
  () => {
    beforeAll(async () => {
      if (process.env.ARENA_CAPTURE_DIR)
        process.env.TEMP =
          process.env.TMP = `${process.env.ARENA_CAPTURE_DIR}/browser-temp`;
      browser = await chromium.launch({
        executablePath: process.env.PW_CHROME,
      });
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
    ])(
      "keeps names whole and help connectors strong at %sx%s",
      async (width, height) => {
        const p = await browser.newPage({
          viewport: { width, height },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        try {
          for (const name of ["one", "two", "three", "four", "ally"]) {
            await open(p, name);
            const broken = await p
              .locator("[data-creature-name]")
              .evaluateAll((es) =>
                es.flatMap((e) => {
                  const node = e.firstChild;
                  if (!node || node.nodeType !== Node.TEXT_NODE)
                    return [e.textContent];
                  const text = node.textContent!;
                  let offset = 0;
                  const failures = [];
                  for (const word of text.split(/(\s+)/)) {
                    if (word.trim()) {
                      const range = document.createRange();
                      range.setStart(node, offset);
                      range.setEnd(node, offset + word.length);
                      if (
                        range.getClientRects().length !== 1 ||
                        e.querySelector("wbr")
                      )
                        failures.push(word);
                      const r = range.getBoundingClientRect(),
                        p = e.getBoundingClientRect();
                      if (r.left < p.left - 0.5 || r.right > p.right + 0.5)
                        failures.push(`${word} spills`);
                    }
                    offset += word.length;
                  }
                  return failures;
                })
              );
            expect(broken, `${name} full words`).toEqual([]);
          }
          const connection = await p
            .locator('[data-friendly-tag="B"] [data-attachment-connector]')
            .evaluate((e) => {
              const stage = e.closest("[data-stage]")!.getBoundingClientRect(),
                st = getComputedStyle(e),
                scale = stage.width / 390;
              const lum = (s: string) => {
                const n = s
                  .match(/[\d.]+/g)!
                  .slice(0, 3)
                  .map(Number)
                  .map((n) => n / 255)
                  .map((n) =>
                    n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4
                  );
                return n.reduce(
                  (a, x, i) => a + x * [0.2126, 0.7152, 0.0722][i],
                  0
                );
              };
              const fg = lum(st.backgroundColor),
                bg = lum(
                  getComputedStyle(e.closest("[data-stage]")!.closest("main")!)
                    .backgroundColor
                );
              return {
                width: parseFloat(st.height) * scale,
                length: parseFloat(st.width) * scale,
                ratio: (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05),
                underlay: st.boxShadow,
              };
            });
          expect(connection.width).toBeGreaterThanOrEqual(2.98);
          expect(connection.length).toBeGreaterThan(2);
          expect(connection.ratio).toBeGreaterThan(4.5);
          expect(connection.underlay).not.toBe("none");
        } finally {
          await p.close();
        }
      },
      90000
    );
    it.each([
      [390, 844],
      [1440, 900],
    ])(
      "keeps waiting health readable and full names inspectable at %sx%s",
      async (width, height) => {
        const p = await browser.newPage({
          viewport: { width, height },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        try {
          await open(p, "four");
          const paint = await p.locator("[data-unit]").evaluateAll((es) => {
            const luminance = (value: string, overWhite = false) => {
              const values = value.match(/[\d.]+/g)!.map(Number);
              const alpha = values[3] ?? 1;
              const rgb = values
                .slice(0, 3)
                .map(
                  (x) => (overWhite ? x * alpha + 255 * (1 - alpha) : x) / 255
                )
                .map((x) =>
                  x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4
                );
              return rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
            };
            const contrast = (fg: string, bg: string) => {
              const a = luminance(fg),
                b = luminance(bg, true);
              return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
            };
            return es.map((e) => {
              const figure = getComputedStyle(
                e.querySelector("[data-battle-figure]")!
              );
              const plate = getComputedStyle(e.querySelector("[data-plate]")!);
              const hp = getComputedStyle(e.querySelector("[data-health]")!);
              return {
                id: e.getAttribute("data-unit"),
                opacity: Number(figure.opacity),
                filter: figure.filter,
                transition: figure.transitionProperty,
                healthContrast: contrast(hp.color, hp.backgroundColor),
                plateContrast: contrast(plate.color, plate.backgroundColor),
              };
            });
          });
          expect(paint.find((x) => x.id === "H")!.opacity).toBe(1);
          for (const unit of paint) {
            expect(unit.opacity).toBe(1);
            if (["M4", "D2", "S2", "V3"].includes(unit.id ?? ""))
              expect(unit.filter).toBe("none");
            else if (unit.id !== "H")
              expect(unit.filter).toContain("brightness(0.58)");
            expect(unit.healthContrast).toBeGreaterThanOrEqual(4.5);
            expect(unit.plateContrast).toBeGreaterThanOrEqual(4.5);
            expect(unit.transition).not.toContain("filter");
          }
          for (const [id, short] of [
            ["Vo", "Volt"],
            ["Ve", "Vesper"],
            ["H", "Hippo"],
            ["B", "Bio"],
          ]) {
            const plate = p.locator(`[data-plate="${id}"]`);
            expect(
              await plate.locator("[data-creature-name]").innerText()
            ).toBe(short);
            const full = (await plate.getAttribute("aria-label"))!.replace(
              /^Inspect /,
              ""
            );
            expect(full.length).toBeGreaterThan(short.length);
            await plate.click();
            const details =
              width >= 1280
                ? p.locator(`[data-creature-details="${id}"]`)
                : p
                    .getByRole("dialog")
                    .locator(`[data-creature-details="${id}"]`);
            expect(await details.locator("h3").innerText()).toBe(full);
            if (width < 1280)
              await p
                .getByRole("button", { name: "Close", exact: true })
                .click();
          }
        } finally {
          await p.close();
        }
      },
      45000
    );
    it.each(["camera", "fixed"])(
      "marks every actor through a real two-enemy round in %s",
      async (mode) => {
        const p = await browser.newPage({
          viewport: { width: 390, height: 844 },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        try {
          await p.goto(
            `${base}/scripts/blendReview/index.html?state=arena&case=self&stage=${mode}${
              process.env.BLEND_QUERY || ""
            }`,
            { waitUntil: "networkidle" }
          );
          await p.evaluate(() => document.fonts.ready);
          await p.getByRole("button", { name: "Menu", exact: true }).click();
          await p.getByRole("button", { name: "Inspect", exact: true }).click();
          await p.getByRole("button", { name: "Close", exact: true }).click();
          await actor(p, "Ve", "squad");
          const stage = await p.locator("[data-stage]").boundingBox();
          await p
            .locator('[data-target-chip="M1"],[data-result="0-M1"]')
            .first()
            .click();
          await actor(p, "Ve", "squad");
          expect(await p.locator("[data-aim-visual]").isVisible()).toBe(true);
          expect(await p.locator("[data-stage]").boundingBox()).toEqual(stage);
          await p.locator("[data-confirm]").click();
          await actor(p, "Ve", "squad");
          const step = () =>
            p.getByRole("button", { name: "Next beat", exact: true }).click();
          await step();
          await step();
          await actor(p, "M1", "enemy");
          expect(await p.locator("[data-act-line]").textContent()).not.toMatch(
            /Bioflim|Hippochamp|Voltish|Vespersyn/
          );
          await step();
          await step();
          await actor(p, "M2", "enemy");
          await step();
          await step();
          await actor(p, "Vo", "squad");
          if (mode === "fixed")
            expect(await p.locator("[data-stage]").boundingBox()).toEqual(
              stage
            );
        } finally {
          await p.close();
        }
      },
      45000
    );
    it("draws unclipped floor contours on every reached enemy while ownership stays on the actor", async () => {
      const p = await browser.newPage({
        viewport: { width: 390, height: 844 },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await open(p, "four");
        await p.locator('[data-result="2-D2"]').click();
        expect(
          await p
            .locator("[data-aim-outline]")
            .evaluateAll((es) =>
              es.map((e) => e.getAttribute("data-aim-outline")).sort()
            )
        ).toEqual(["D2", "M4", "S2"]);
        const shapes = await p.locator("[data-aim-outline]").evaluateAll((es) =>
          es.map((e) => ({
            clip: getComputedStyle(e).clipPath,
            stroke: getComputedStyle(e.querySelector("path")!).stroke,
            width: getComputedStyle(e.querySelector("path")!).strokeWidth,
          }))
        );
        for (const shape of shapes) {
          expect(shape.clip).toBe("none");
          expect(shape.stroke).not.toBe("none");
          expect(parseFloat(shape.width)).toBeGreaterThan(2);
        }
        await actor(p, "H", "squad");
      } finally {
        await p.close();
      }
    });
    it("fits full move choices through real landscape squad turns", async () => {
      const p = await browser.newPage({
        viewport: { width: 844, height: 390 },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        for (const name of ["self", "four"]) {
          await open(p, name);
          await p.getByRole("button", { name: "Menu", exact: true }).click();
          await p.getByRole("button", { name: "Inspect", exact: true }).click();
          await p.getByRole("button", { name: "Close", exact: true }).click();
          for (let turn = 0; turn < (name === "four" ? 8 : 1); turn++) {
            await p.waitForTimeout(350);
            const cut = await p.locator("[data-move-row]").evaluateAll((es) =>
              es
                .filter((e) => {
                  const r = e.getBoundingClientRect();
                  return (
                    r.bottom > innerHeight + 0.5 ||
                    e.scrollHeight > e.clientHeight + 2 ||
                    e.scrollWidth > e.clientWidth + 2
                  );
                })
                .map((e) => e.getAttribute("data-move-row"))
            );
            expect(cut, `${name} turn ${turn}`).toEqual([]);
            if (name === "self") break;
            if (name === "four" && turn === 0) {
              await p.locator("[data-result]:not(:disabled)").first().click();
              await p.locator("[data-confirm]").click();
            } else
              await p
                .getByRole("button", { name: "Pass", exact: true })
                .click();
            if ((await p.locator("main").getAttribute("data-busy")) === "true")
              await p
                .getByRole("button", { name: "Skip", exact: true })
                .click();
            await p.waitForFunction(
              () =>
                document.querySelector("main")!.getAttribute("data-busy") ===
                "false"
            );
          }
        }
      } finally {
        await p.close();
      }
    }, 90000);
    it("scrolls recent acts inside the desktop panel, newest first, and makes all move rules sentences", async () => {
      const p = await browser.newPage({
        viewport: { width: 1440, height: 900 },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      try {
        await open(p, "two");
        const result = await p
          .locator("[data-recent-acts]")
          .evaluate((list) => {
            const panel = list
                .closest("[data-details-panel]")!
                .getBoundingClientRect(),
              r = list.getBoundingClientRect(),
              first = list.firstElementChild!.getBoundingClientRect();
            list.scrollTop = list.scrollHeight;
            const last = list.lastElementChild!.getBoundingClientRect();
            return {
              inside: r.top >= panel.top && r.bottom <= panel.bottom,
              first: first.top >= r.top && first.bottom <= r.bottom,
              last: last.top >= r.top && last.bottom <= r.bottom,
              scroll: getComputedStyle(list).overflowY,
              text: list.firstElementChild!.textContent,
            };
          });
        expect(result.inside).toBe(true);
        expect(result.first).toBe(true);
        expect(result.last).toBe(true);
        expect(result.scroll).toBe("auto");
        expect(result.text).toMatch(/Hippochamp loses 1 health/);
        for (const id of ["Vo", "Ve", "H", "B"]) {
          await p.locator(`[data-battle-figure="${id}"]`).click();
          const moves = await p
            .locator("[data-creature-details] button")
            .count();
          for (let i = 0; i < moves; i++) {
            await p.locator("[data-creature-details] button").nth(i).click();
            const lower = await p
              .locator("[data-move-details] p")
              .evaluateAll((es) =>
                es
                  .map((e) => e.textContent!.trim())
                  .filter((s) => /^[a-z]/.test(s))
              );
            expect(lower, `${id} move ${i}`).toEqual([]);
          }
        }
      } finally {
        await p.close();
      }
    }, 45000);
    it.each([
      [390, 844],
      [1440, 900],
      [844, 390],
    ])(
      "marks the actor through four-enemy phases at %sx%s",
      async (width, height) => {
        const p = await browser.newPage({
          viewport: { width, height },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        try {
          await open(p, "four");
          await p.getByRole("button", { name: "Menu", exact: true }).click();
          await p.getByRole("button", { name: "Inspect", exact: true }).click();
          await p.getByRole("button", { name: "Close", exact: true }).click();
          await actor(p, "H", "squad");
          await p.locator('[data-result="0-M4"]').click();
          await actor(p, "H", "squad");
          await p.locator("[data-confirm]").click();
          await actor(p, "H", "squad");
          await p
            .getByRole("button", { name: "Next beat", exact: true })
            .click();
          await p
            .getByRole("button", { name: "Next beat", exact: true })
            .click();
          await actor(p, "S2", "enemy");
          const shapes = await p
            .locator("[data-actor-light]")
            .getAttribute("data-actor-side");
          expect(shapes).toBe("enemy");
          if (width === 1440)
            expect(
              await p
                .locator("[data-creature-details]")
                .getAttribute("data-creature-details")
            ).toBe("S2");
        } finally {
          await p.close();
        }
      },
      45000
    );
  }
);
