const fs = require("node:fs"),
  path = require("node:path"),
  { chromium } = require("playwright-core");
const root = "C:/dev/art-data/xalians-platform/powerworks/blend/visual-layout1";
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
(async () => {
  const b = await chromium.launch({
    executablePath: path.join(
      process.env.LOCALAPPDATA,
      "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
    ),
  });
  try {
    for (const [view, width, height] of [
      ["phone", 390, 844],
      ["desktop", 1440, 900],
    ])
      for (const layout of ["a", "b", "c"]) {
        const p = await b.newPage({
          viewport: { width, height },
          reducedMotion: "reduce",
          userAgent: "xalians-research/1.0",
        });
        await p.goto(
          `http://127.0.0.1:5186/scripts/blendReview/index.html?state=arena&case=four&results=visual&layout=${layout}`,
          { waitUntil: "networkidle" }
        );
        await p.evaluate(() => document.fonts.ready);
        await p.locator('[data-result="2-D2"]').focus();
        await p.waitForFunction(
          () => document.querySelectorAll("[data-aim-outline]").length === 3
        );
        await p.evaluate(
          () =>
            new Promise((r) =>
              requestAnimationFrame(() => requestAnimationFrame(r))
            )
        );
        await p.screenshot({
          path: path.join(root, layout, view, "area-focus.png"),
        });
        const e = p.locator('[data-result="3-D2"]'),
          r = await e.boundingBox();
        await p.mouse.move(r.x + r.width / 2, r.y + r.height / 2);
        await p.mouse.down();
        await p.waitForFunction(
          () => document.querySelectorAll("[data-aim-outline]").length === 1
        );
        await p.evaluate(
          () =>
            new Promise((r) =>
              requestAnimationFrame(() => requestAnimationFrame(r))
            )
        );
        await p.screenshot({
          path: path.join(root, layout, view, "press.png"),
        });
        await p.mouse.up();
        await p.close();
      }
  } finally {
    await b.close();
  }
})();
