const fs = require("node:fs"),
  path = require("node:path"),
  assert = require("node:assert/strict"),
  { chromium } = require("playwright-core");
const root =
  process.env.LAYOUT_OUT ||
  "C:/dev/art-data/xalians-platform/powerworks/blend/visual-layout1";
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
(async () => {
  const b = await chromium.launch({
    executablePath: path.join(
      process.env.LOCALAPPDATA,
      "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
    ),
  });
  const checks = [];
  try {
    for (const [width, height] of [
      [390, 844],
      [1440, 900],
      [1280, 800],
      [844, 390],
    ])
      for (const layout of (process.env.LAYOUT_VERSIONS || "a,b,c").split(
        ","
      )) {
        const p = await b.newPage({
          viewport: { width, height },
          reducedMotion: "reduce",
          userAgent: "xalians-research/1.0",
        });
        await p.goto(
          `http://127.0.0.1:5186/scripts/blendReview/index.html?state=arena&case=fallback&results=visual&layout=${layout}`,
          { waitUntil: "networkidle" }
        );
        await p.evaluate(() => document.fonts.ready);
        assert.equal(await p.locator("[data-move-row]").count(), 5);
        const issues = await p.evaluate(() => {
          const out = [];
          for (const e of document.querySelectorAll(
            "[data-visual-grid] button"
          )) {
            const r = e.getBoundingClientRect();
            if (
              r.height < 43.9 ||
              r.width < 43.9 ||
              r.bottom > innerHeight + 0.5 ||
              r.right > innerWidth + 0.5
            )
              out.push([e.dataset.result, e.ariaLabel, r.toJSON()]);
          }
          const stage = [
            ...document.querySelectorAll("[data-plate],[data-battle-figure]"),
          ]
            .filter((e) => !e.closest("[data-unit]").hidden)
            .map((e) => ({
              id: e.closest("[data-unit]").dataset.unit,
              r: e.getBoundingClientRect(),
            }));
          for (let i = 0; i < stage.length; i++)
            for (let j = i + 1; j < stage.length; j++) {
              const a = stage[i],
                b = stage[j];
              if (
                a.id !== b.id &&
                Math.min(a.r.right, b.r.right) >
                  Math.max(a.r.left, b.r.left) + 1 &&
                Math.min(a.r.bottom, b.r.bottom) >
                  Math.max(a.r.top, b.r.top) + 1
              )
                out.push("stage overlap " + a.id + "/" + b.id);
            }
          return out;
        });
        checks.push({ layout, width, height, issues });
        assert.deepEqual(issues, [], `${layout}/${width} fallback`);
        await p.screenshot({
          path: path.join(root, `fallback-${layout}-${width}.png`),
        });
        await p.locator('[data-result="-1-M4"]').click();
        assert.ok(await p.locator("[data-confirm]").isEnabled());
        await p.close();
      }
  } finally {
    fs.writeFileSync(
      path.join(root, "fallback-checks.json"),
      JSON.stringify(checks, null, 2)
    );
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
