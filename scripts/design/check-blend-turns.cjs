// Actor readability evidence uses an unmodified seed-1 game transaction.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright-core");
const root =
  process.env.ARENA_OUT ||
  "C:/dev/art-data/xalians-platform/powerworks/blend/arena-polish2";
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
const base = process.env.ARENA_BASE || "http://127.0.0.1:5184";
const chrome =
  process.env.PW_CHROME ||
  path.join(
    process.env.LOCALAPPDATA,
    "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
  );
const baseline = process.argv.includes("--baseline");
// Recreate the exact merged #842 presentation in a temporary development entry.
const baselineRevision = "c7f8eb67";
const baselineDir = path.resolve(
  "apps/web/src/pages/games/powerworksBlendBaseline"
);
const reviewDir = path.resolve("apps/web/scripts/blendReview");
function prepareBaseline() {
  if (
    fs.existsSync(baselineDir) ||
    fs.existsSync(path.join(reviewDir, "baseline.html")) ||
    fs.existsSync(path.join(reviewDir, "baseline.tsx"))
  )
    throw Error(
      "Temporary baseline entry already exists; inspect it before running."
    );
  const prefix = "apps/web/src/pages/games/powerworksBlend/";
  const files = execFileSync(
    "git",
    ["ls-tree", "-r", "--name-only", baselineRevision, "--", prefix],
    { encoding: "utf8" }
  )
    .trim()
    .split(/\r?\n/)
    .filter((f) => !f.includes(".test."));
  fs.mkdirSync(baselineDir, { recursive: true });
  for (const f of files)
    fs.writeFileSync(
      path.join(baselineDir, path.basename(f)),
      execFileSync("git", ["show", `${baselineRevision}:${f}`])
    );
  fs.writeFileSync(
    path.join(reviewDir, "baseline.html"),
    fs
      .readFileSync(path.join(reviewDir, "index.html"), "utf8")
      .replace("/main.tsx", "/baseline.tsx")
  );
  fs.writeFileSync(
    path.join(reviewDir, "baseline.tsx"),
    fs
      .readFileSync(path.join(reviewDir, "main.tsx"), "utf8")
      .replace(
        "games/powerworksBlend/powerworksBlendPage",
        "games/powerworksBlendBaseline/powerworksBlendPage"
      )
  );
}
function cleanBaseline() {
  if (
    baselineDir !==
    path.resolve("apps/web/src/pages/games/powerworksBlendBaseline")
  )
    throw Error("Unsafe baseline cleanup path");
  for (const file of fs.readdirSync(baselineDir))
    fs.unlinkSync(path.join(baselineDir, file));
  fs.rmdirSync(baselineDir);
  for (const file of ["baseline.html", "baseline.tsx"])
    fs.unlinkSync(path.join(reviewDir, file));
}
if (baseline) prepareBaseline();
const measurements = [];
const inventories = [];
async function state(p) {
  return p.locator("main").evaluate((m) => ({
    busy: m.dataset.busy,
    actor: m.dataset.actor,
    beat: m.dataset.beat,
    landed: m.dataset.landed,
  }));
}
async function inventory(p, phase, view) {
  inventories.push(
    await p.locator("main").evaluate(
      (m, meta) => {
        const texts = [];
        const walker = document.createTreeWalker(m, NodeFilter.SHOW_TEXT);
        let n;
        while ((n = walker.nextNode())) {
          const e = n.parentElement;
          if (
            !n.textContent.trim() ||
            !e ||
            e.closest('.sr-only,[aria-hidden="true"]')
          )
            continue;
          const st = getComputedStyle(e);
          if (st.visibility === "hidden" || st.display === "none") continue;
          const r = e.getBoundingClientRect();
          if (!r.width || !r.height) continue;
          texts.push({
            text: n.textContent.trim(),
            region: e.closest("[data-console]")
              ? "console"
              : e.closest("[data-details-panel]")
              ? "details"
              : e.closest("[data-stage]")
              ? "stage"
              : e.closest('[aria-label="Timeline"]')
              ? "timeline"
              : "header",
            inViewport: r.bottom > 0 && r.top < innerHeight,
          });
        }
        return { ...meta, texts };
      },
      { phase, view }
    )
  );
}
async function measure(p, phase, view) {
  const r = await p.locator("[data-stage]").evaluate((stage) => {
    const lights = [...stage.querySelectorAll("[data-actor-light]")];
    const current = document.querySelector("[data-turn-current]");
    const marker = lights[0],
      unit = marker?.closest("[data-unit]");
    const box = (e) => e?.getBoundingClientRect().toJSON();
    const plate = unit?.querySelector("[data-plate]");
    return {
      count: lights.length,
      actor: unit?.dataset.unit,
      side: marker?.dataset.actorSide,
      rail: current?.getAttribute("data-turn"),
      marker: box(marker),
      figure: box(unit?.querySelector("[data-battle-figure]")),
      plate: box(plate),
      current: box(current),
      next: box(document.querySelectorAll("[data-turn]")[1]),
      inactive: [...stage.querySelectorAll("[data-unit]")]
        .filter((e) => e !== unit)
        .map((e) => ({
          id: e.dataset.unit,
          opacity: getComputedStyle(
            e.querySelector("[data-actor-light], [data-side-shape]")
          ).opacity,
        })),
    };
  });
  const truth = await p
    .locator("[data-turn]")
    .first()
    .getAttribute("data-turn");
  assert.equal(r.count, 1, `${view} ${phase} one actor`);
  assert.equal(r.actor, truth);
  assert.equal(r.rail, truth);
  assert.ok(r.current.height > r.next.height);
  assert.ok(
    Math.abs(
      r.marker.x + r.marker.width / 2 - (r.figure.x + r.figure.width / 2)
    ) < 1
  );
  assert.ok(r.marker.y >= r.figure.y);
  assert.ok(r.marker.y < r.plate.bottom);
  measurements.push({ phase, view, ...r });
}
async function sequence(browser, view, width, height) {
  const context = await browser.newContext({
    viewport: { width, height },
    userAgent: "xalians-research/1.0",
    reducedMotion: "reduce",
  });
  const p = await context.newPage();
  const dir = path.join(root, baseline ? "baseline" : "after");
  fs.mkdirSync(dir, { recursive: true });
  const entry = baseline ? "baseline" : "index";
  await p.goto(
    `${base}/scripts/blendReview/${entry}.html?state=arena&case=self${process.env.BLEND_QUERY || ""}`,
    { waitUntil: "networkidle" }
  );
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(400);
  await p.getByRole("button", { name: "Menu", exact: true }).click();
  await p.getByRole("button", { name: "Inspect", exact: true }).click();
  await p.getByRole("button", { name: "Close", exact: true }).click();
  const truths = [];
  const shot = async (i, phase) => {
    await p.waitForTimeout(350);
    const id = await p.locator("[data-turn]").first().getAttribute("data-turn");
    const side = ["Vo", "Ve", "H", "B"].includes(id) ? "squad" : "enemy";
    const file = `${view}-sequence-${i}.png`;
    await p.screenshot({ path: path.join(dir, file) });
    truths.push({ i, phase, id, side, file, state: await state(p) });
    if (!baseline) await measure(p, phase, view);
    await inventory(p, phase, view);
  };
  await shot(1, "choosing");
  await p.locator('[data-result="0-M1"]').click();
  await shot(2, "aiming");
  await p.locator("[data-confirm]").click();
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await shot(3, "own-act");
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await shot(4, "enemy-one");
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await shot(5, "enemy-two");
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await p.getByRole("button", { name: "Next beat", exact: true }).click();
  await shot(6, "next-choosing");
  assert.deepEqual(
    truths.map((t) => t.id),
    ["Ve", "Ve", "Ve", "M1", "M2", "Vo"]
  );
  fs.writeFileSync(
    path.join(root, `${baseline ? "baseline" : "new"}-${view}-truth.json`),
    JSON.stringify(truths, null, 2)
  );
  await context.close();
}
async function video(browser) {
  const c = await browser.newContext({
    viewport: { width: 390, height: 844 },
    userAgent: "xalians-research/1.0",
    recordVideo: {
      dir: path.join(root, "video-raw"),
      size: { width: 390, height: 844 },
    },
  });
  const p = await c.newPage();
  await p.goto(`${base}/scripts/blendReview/index.html?state=arena&case=self${process.env.BLEND_QUERY || ""}`, {
    waitUntil: "networkidle",
  });
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(800);
  await p.locator('[data-result="0-M1"]').click();
  await p.waitForTimeout(800);
  await p.locator("[data-confirm]").click();
  await p.waitForFunction(
    () => document.querySelector("main").dataset.busy === "true"
  );
  await p.waitForFunction(
    () => document.querySelector("main").dataset.busy === "false"
  );
  await p.waitForTimeout(1400);
  const v = p.video();
  await c.close();
  await v.saveAs(path.join(root, "video-camera.webm"));
}
(async () => {
  fs.mkdirSync(root, { recursive: true });
  fs.mkdirSync(process.env.TEMP, { recursive: true });
  const b = await chromium.launch({ executablePath: chrome });
  try {
    const views = process.argv.includes("--landscape")
      ? [["landscape", 844, 390]]
      : [
          ["phone", 390, 844],
          ["desktop", 1440, 900],
          ["landscape", 844, 390],
        ];
    for (const [view, w, h] of views) {
      await sequence(b, view, w, h);
      console.log(`Sequence ${baseline ? "baseline" : "new"} ${view}`);
    }
    if (!baseline) {
      if (!process.argv.includes("--landscape")) await video(b);
      fs.writeFileSync(
        path.join(
          root,
          process.argv.includes("--landscape")
            ? "landscape-actor-measurements.json"
            : "actor-measurements.json"
        ),
        JSON.stringify(measurements, null, 2)
      );
    }
    fs.writeFileSync(
      path.join(
        root,
        `${baseline ? "baseline" : "new"}${
          process.argv.includes("--landscape") ? "-landscape" : ""
        }-text-inventory.json`
      ),
      JSON.stringify(inventories, null, 2)
    );
  } finally {
    await b.close();
    if (baseline) cleanBaseline();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
