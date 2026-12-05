// Frozen stage-only evidence for the December 4 round2-glance protocol.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { chromium } = require("playwright-core");
const out = process.env.ARENA_OUT;
if (!out)
  throw Error("ARENA_OUT must name this experiment's artifact directory");
const root = path.resolve(out);
const mode = process.argv.includes("--baseline")
  ? "baseline"
  : process.env.GLANCE_VERSION || "initial";
const base = process.env.ARENA_BASE || "http://127.0.0.1:5184";
const baselineDir = path.resolve(
  "apps/web/src/pages/games/powerworksBlendBaseline"
);
const reviewDir = path.resolve("apps/web/scripts/blendReview");
const baselineFiles = [];
let deployedCss;
fs.mkdirSync(path.join(root, "browser-temp"), { recursive: true });
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
function prepareBaseline() {
  if (
    fs.existsSync(baselineDir) ||
    ["baseline.html", "baseline.tsx"].some((f) =>
      fs.existsSync(path.join(reviewDir, f))
    )
  )
    throw Error("Baseline entry exists; inspect it before running");
  const prefix = "apps/web/src/pages/games/powerworksBlend/";
  const files = execFileSync(
    "git",
    ["ls-tree", "-r", "--name-only", "c7f8eb67", "--", prefix],
    { encoding: "utf8" }
  )
    .trim()
    .split(/\r?\n/)
    .filter((f) => !f.includes(".test."));
  fs.mkdirSync(baselineDir);
  for (const f of files) {
    const target = path.join(baselineDir, path.basename(f));
    fs.writeFileSync(target, execFileSync("git", ["show", `c7f8eb67:${f}`]));
    baselineFiles.push(target);
  }
  for (const [source, target, from, to] of [
    ["index.html", "baseline.html", "/main.tsx", "/baseline.tsx"],
    [
      "main.tsx",
      "baseline.tsx",
      "games/powerworksBlend/powerworksBlendPage",
      "games/powerworksBlendBaseline/powerworksBlendPage",
    ],
  ]) {
    const dest = path.join(reviewDir, target);
    fs.writeFileSync(
      dest,
      fs.readFileSync(path.join(reviewDir, source), "utf8").replace(from, to)
    );
    baselineFiles.push(dest);
  }
}
function cleanupBaseline() {
  const allowed = [baselineDir, reviewDir];
  for (const file of baselineFiles) {
    const resolved = path.resolve(file);
    if (!allowed.includes(path.dirname(resolved)))
      throw Error("Unsafe cleanup path");
    fs.unlinkSync(resolved);
  }
  if (baselineFiles.length) fs.rmdirSync(baselineDir);
}
async function inspect(p) {
  await p.getByRole("button", { name: "Menu", exact: true }).click();
  await p.getByRole("button", { name: "Inspect", exact: true }).click();
  await p.getByRole("button", { name: "Close", exact: true }).click();
}
async function capture(b, view, width, height) {
  const p = await b.newPage({
    viewport: { width, height },
    userAgent: "xalians-research/1.0",
    reducedMotion: "reduce",
  });
  const dir = path.join(root, "sources", mode);
  fs.mkdirSync(dir, { recursive: true });
  const frames = [];
  const load = async (name) => {
    await p.goto(
      `${base}/scripts/blendReview/${
        mode === "baseline" ? "baseline" : "index"
      }.html?state=arena&case=${name}${process.env.BLEND_QUERY || ""}`,
      { waitUntil: "networkidle" }
    );
    if (mode === "baseline") {
      if (!deployedCss) {
        const response = await p.request.get(
          "https://xalians.com/assets/index-PetL-8zc.css"
        );
        assert.ok(response.ok(), "Exact deployed #842 stylesheet is available");
        deployedCss = await response.text();
        fs.writeFileSync(
          path.join(dir, "deployed-index-PetL-8zc.css"),
          deployedCss
        );
      }
      // Use the deployed CSS, not Tailwind's incremental development class scan.
      await p.evaluate((css) => {
        document.querySelectorAll("style").forEach((e) => e.remove());
        const style = document.createElement("style");
        style.textContent = css;
        document.head.append(style);
      }, deployedCss);
    }
    await p.evaluate(() => document.fonts.ready);
    await inspect(p);
  };
  const next = () =>
    p.getByRole("button", { name: "Next beat", exact: true }).click();
  const shot = async (index, phase, expected) => {
    await p.waitForTimeout(400);
    const meta = await p.evaluate(() => {
      const box = (e) => e.getBoundingClientRect().toJSON();
      const viewport = document.querySelector('[aria-label="Facility battle"]');
      const r = box(viewport),
        c = box(document.querySelector("[data-console]"));
      const actor = document
        .querySelector("[data-turn]")
        .getAttribute("data-turn");
      return {
        actor,
        crop: {
          left: Math.ceil(r.left),
          top: Math.ceil(r.top),
          right: Math.floor(r.right),
          bottom: Math.floor(Math.min(c.top, r.bottom, innerHeight)),
        },
        masks: [...document.querySelectorAll("[data-plate] strong")]
          .filter((e) => e.getBoundingClientRect().height > 0)
          .map((e) => ({
            id: e.closest("[data-plate]").getAttribute("data-plate"),
            rect: box(e),
            text: e.textContent,
          })),
        units: [...document.querySelectorAll("[data-unit]")]
          .filter((e) => !e.hidden)
          .map((e) => ({
            id: e.getAttribute("data-unit"),
            figure: box(e.querySelector("[data-battle-figure]")),
            plate: box(e.querySelector("[data-plate]")),
          })),
        camera: document
          .querySelector("[data-stage]")
          .getAttribute("data-camera"),
      };
    });
    assert.equal(meta.actor, expected, `${view} ${phase}`);
    const file = `${view}-${index}.png`;
    await p.screenshot({ path: path.join(dir, file) });
    frames.push({ index, phase, file, view, width, height, ...meta });
  };
  try {
    await load("self");
    await shot(1, "two-choosing", "Ve");
    await p.locator('[data-result="0-M1"]').click();
    await p.locator("[data-confirm]").click();
    await next();
    await shot(2, "two-own-act", "Ve");
    await next();
    await shot(3, "two-enemy-one", "M1");
    await next();
    await next();
    await shot(4, "two-enemy-two", "M2");
    await next();
    await next();
    await shot(5, "two-next-choosing", "Vo");
    await load("four");
    await shot(6, "four-choosing", "H");
    await p.locator('[data-result="0-M4"]').click();
    await p.locator("[data-confirm]").click();
    await next();
    await shot(7, "four-own-act", "H");
    await next();
    await shot(8, "four-enemy", "S2");
    fs.writeFileSync(
      path.join(dir, `${view}-truth.json`),
      JSON.stringify(frames, null, 2)
    );
  } finally {
    await p.close();
  }
}
(async () => {
  let b;
  try {
    if (mode === "baseline") prepareBaseline();
    b = await chromium.launch({
      executablePath:
        process.env.PW_CHROME ||
        path.join(
          process.env.LOCALAPPDATA,
          "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
        ),
    });
    await capture(b, "phone", 390, 844);
    await capture(b, "desktop", 1440, 900);
    console.log(
      `Captured immutable ${mode}: 16 frames with crop, mask and actor truth`
    );
  } finally {
    if (b) await b.close();
    if (mode === "baseline") cleanupBaseline();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
