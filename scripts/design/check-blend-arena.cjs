// Browser acceptance and evidence for the December 3 arena polish brief.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
const out =
  process.env.ARENA_OUT ||
  "C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish1";
const base = process.env.ARENA_BASE || "http://127.0.0.1:5183";
const before = process.argv.includes("--before");
const entry = process.env.ARENA_ENTRY || "index.html";
const chrome =
  process.env.PW_CHROME ||
  path.join(
    process.env.LOCALAPPDATA,
    "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
  );
const url = (name, extra = "") =>
  `${base}/scripts/blendReview/${entry}?state=arena&case=${name}${extra}`;
async function load(page, name, extra = "") {
  await page.goto(url(name, extra), { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(400);
}
async function main() {
  const dir = path.join(out, before ? "before" : "after");
  fs.mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch({ executablePath: chrome });
  try {
    const views = before
      ? [
          [390, 844, "phone"],
          [1440, 900, "desktop"],
        ]
      : [
          [390, 844, "phone"],
          [1440, 900, "desktop"],
          [430, 932, "430x932"],
          [768, 1024, "768x1024"],
          [1280, 800, "1280x800"],
          [1920, 1080, "1920x1080"],
          [844, 390, "landscape-844x390"],
          [600, 900, "narrow-600x900"],
        ];
    const errors = [];
    for (const [width, height, tag] of views.filter(
      (v) =>
        !process.argv.includes("--landscape") || v[2] === "landscape-844x390"
    )) {
      const context = await browser.newContext({
        viewport: { width, height },
        reducedMotion: "reduce",
        userAgent: "xalians-research/1.0",
      });
      const page = await context.newPage();
      page.on("pageerror", (e) => errors.push({ tag, error: e.message }));
      const shot = async (name) => {
        await page.waitForTimeout(350);
        await page.screenshot({ path: path.join(dir, `${tag}-${name}.png`) });
      };
      for (const name of ["phone", "desktop"].includes(tag) || before
        ? ["one", "two", "three", "four", "ally"]
        : ["two", "four"]) {
        await load(page, name);
        await shot(`choosing-${name}`);
      }
      if (["phone", "desktop"].includes(tag)) {
        await load(page, "four");
        if (before)
          await page
            .locator('[data-move-row="3"] [data-result]')
            .first()
            .click();
        else await page.locator('[data-target-chip="V3"]').last().click();
        await shot("wide-cell-chip-aim");
        await load(page, "two");
        await page.locator('[data-result="0-M4"]').click();
        await shot("aiming");
        await load(page, "four");
        await page.locator('[data-result="2-D2"]').click();
        await shot("aiming-slow");
        await load(page, "ally");
        await shot("squadmate-tag");
        await page.locator('[data-friendly-tag="B"]').click();
        await shot("squadmate-aim");
        for (const name of [
          "161-phone-three-enemies-dense",
          "204-phone-slow-preview",
          "206-phone-inspect-slow-outcome",
        ]) {
          await page.goto(
            `${base}/scripts/blendReview/${entry}?state=critic3&case=${name}`,
            { waitUntil: "networkidle" }
          );
          await page.evaluate(() => document.fonts.ready);
          await page.waitForTimeout(400);
          await shot(name);
        }
        await load(page, "two");
        await page
          .getByRole("button", {
            name: "Details for Emergency Water Cannon",
            exact: true,
          })
          .click();
        await shot("move-info");
        if (!before && width < 1280) {
          await page
            .getByRole("button", { name: "Close", exact: true })
            .click();
          await page.locator('[role="dialog"]').waitFor({ state: "detached" });
        }
        if (!before) {
          await page.locator('[data-battle-figure="V3"]').click();
          await shot("details-enemy");
          if (width < 1280) {
            await page
              .getByRole("button", { name: "Close", exact: true })
              .click();
            await page
              .locator('[role="dialog"]')
              .waitFor({ state: "detached" });
          }
          await page.locator('[data-battle-figure="B"]').click();
          await shot("details-squadmate");
        }
        await load(page, "two");
        await page.getByRole("button", { name: "Menu", exact: true }).click();
        await page
          .getByRole("button", { name: "Inspect", exact: true })
          .click();
        await page.getByRole("button", { name: "Close", exact: true }).click();
        await page.locator('[data-result="0-M4"]').click();
        await page.locator("[data-confirm]").click();
        await page
          .getByRole("button", { name: "Next beat", exact: true })
          .click();
        await page.waitForFunction(
          () => document.querySelector("main").dataset.landed === "true"
        );
        await shot("your-act");
        await page.getByRole("button", { name: "Skip", exact: true }).click();
        await page.waitForFunction(
          () => document.querySelector("main").dataset.busy === "false"
        );
        await page.waitForTimeout(400);
        await shot("defeated-slot");
        await page.getByRole("button", { name: "Pass", exact: true }).click();
        await page
          .getByRole("button", { name: "Next beat", exact: true })
          .click();
        await page.waitForFunction(
          () => document.querySelector("main").dataset.landed === "true"
        );
        for (
          let beat = 0;
          beat < 20 &&
          !(await page
            .locator("main")
            .evaluate(
              (e) => e.dataset.actor === "V3" && e.dataset.landed === "true"
            ));
          beat++
        ) {
          await page
            .getByRole("button", { name: "Next beat", exact: true })
            .click();
          await page.waitForTimeout(80);
        }
        assert.equal(
          await page.locator("main").getAttribute("data-actor"),
          "V3"
        );
        await shot("enemy-turn");
        for (const state of ["camp", "ending", "one-enemy"]) {
          await page.goto(
            `${base}/scripts/blendReview/${entry}?state=${state}`,
            { waitUntil: "networkidle" }
          );
          await page.evaluate(() => document.fonts.ready);
          await page.waitForTimeout(400);
          await shot(state);
        }
        await page.goto(`${base}/powerworks/blend`, {
          waitUntil: "networkidle",
        });
        const begin = page.getByRole("button", { name: "Begin", exact: true });
        if (await begin.count()) await begin.click();
        await page.waitForTimeout(700);
        await shot("live-choosing");
      }
      console.log(`Captured ${tag}`);
      await context.close();
    }
    fs.writeFileSync(
      path.join(out, "capture-errors.json"),
      JSON.stringify(errors, null, 2)
    );
    assert.deepEqual(errors, []);
    if (!before && process.argv.includes("--video")) {
      const context = await browser.newContext({
        viewport: { width: 390, height: 844 },
        userAgent: "xalians-research/1.0",
        recordVideo: {
          dir: path.join(out, "video-raw"),
          size: { width: 390, height: 844 },
        },
      });
      const page = await context.newPage();
      await load(page, "two");
      await page.locator('[data-result="0-M4"]').click();
      await page.waitForTimeout(500);
      await page.locator("[data-confirm]").click();
      await page.waitForFunction(
        () => document.querySelector("main").dataset.busy === "true"
      );
      await page.waitForFunction(
        () => document.querySelector("main").dataset.busy === "false"
      );
      await page.waitForTimeout(600);
      await page.getByRole("button", { name: "Pass", exact: true }).click();
      await page.waitForFunction(
        () => document.querySelector("main").dataset.busy === "true"
      );
      await page.waitForFunction(
        () => document.querySelector("main").dataset.busy === "false"
      );
      await page.waitForTimeout(800);
      const video = page.video();
      await context.close();
      await video.saveAs(path.join(out, "video-camera.webm"));
    }
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
