const { chromium } = require("playwright-core");
const fs = require("node:fs"),
  path = require("node:path");
const root =
  process.env.ARENA_OUT ||
  "C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish2";
const base = process.env.ARENA_BASE || "http://127.0.0.1:5184";
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
(async () => {
  fs.mkdirSync(process.env.TEMP, { recursive: true });
  fs.mkdirSync(path.join(root, "after"), { recursive: true });
  const b = await chromium.launch({
    executablePath:
      process.env.PW_CHROME ||
      path.join(
        process.env.LOCALAPPDATA,
        "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
      ),
  });
  try {
    const views = process.argv.includes("--landscape")
      ? [["landscape", 844, 390]]
      : [
          ["phone", 390, 844],
          ["desktop", 1440, 900],
          ["landscape", 844, 390],
        ];
    for (const [tag, width, height] of views) {
      const p = await b.newPage({
        viewport: { width, height },
        userAgent: "xalians-research/1.0",
        reducedMotion: "reduce",
      });
      await p.goto(
        `${base}/scripts/blendReview/index.html?state=arena&case=four`,
        { waitUntil: "networkidle" }
      );
      await p.evaluate(() => document.fonts.ready);
      await p.getByRole("button", { name: "Menu", exact: true }).click();
      await p.getByRole("button", { name: "Inspect", exact: true }).click();
      await p.getByRole("button", { name: "Close", exact: true }).click();
      const shot = async (name) => {
        await p.waitForTimeout(350);
        await p.screenshot({
          path: path.join(root, "after", `${tag}-four-${name}.png`),
        });
      };
      await shot("choosing");
      await p.locator('[data-result="0-M4"]').click();
      await shot("aiming");
      await p.locator("[data-confirm]").click();
      await p.getByRole("button", { name: "Next beat", exact: true }).click();
      await shot("own-act");
      await p.getByRole("button", { name: "Next beat", exact: true }).click();
      await shot("enemy-turn");
      await p.close();
      console.log(`Four-enemy phases ${tag}`);
    }
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
