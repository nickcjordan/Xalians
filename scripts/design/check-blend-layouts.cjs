// Matched layout evidence and engine truth for the frozen visual-layout1 protocol.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
const root = process.env.LAYOUT_OUT;
if (!root)
  throw Error("LAYOUT_OUT must name the visual-layout1 artifact folder");
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
fs.mkdirSync(process.env.TEMP, { recursive: true });
const base = process.env.ARENA_BASE || "http://127.0.0.1:5186";
const chrome =
  process.env.PW_CHROME ||
  path.join(
    process.env.LOCALAPPDATA,
    "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
  );
const states = [
  "two",
  "three",
  "four",
  "twins",
  "four-B",
  "four-Ve",
  "four-Vo",
  "four-slow-B",
];
const versions = (process.env.LAYOUT_VERSIONS || "baseline,a,b,c").split(",");
const readings = [];
const metrics = [],
  truths = {},
  captures = [],
  checks = [],
  errors = [],
  manifest = [];
const write = (file, value) =>
  fs.writeFileSync(path.join(root, file), JSON.stringify(value, null, 2));
async function load(p, state, version, extra = "") {
  await p.goto(
    `${base}/scripts/blendReview/index.html?state=arena&case=${state}&results=visual${
      version === "baseline" ? "" : `&layout=${version}`
    }${extra}`,
    { waitUntil: "networkidle" }
  );
  await p.evaluate(() => document.fonts.ready);
  await p.mouse.move(1, 1);
}
async function truth(p, state) {
  return p.evaluate(async (state) => {
    const { arenaSession } = await import("/scripts/blendReview/arena.ts");
    const { comparison } = await import(
      "/src/pages/games/powerworksBlend/view.ts"
    );
    const { arenaResult } = await import(
      "/src/pages/games/powerworksBlend/arena.tsx"
    );
    const { moveAt } = await import(
      "/@fs/C:/dev/src/xalians-powerworks-visual-results1/packages/rules/src/dungeon/index.ts"
    );
    const s = arenaSession(state).run,
      actor = s.team.find((u) => u.id === s.active.actorId);
    const enemies = s.enemies.filter((u) => u.hp > 0);
    const cells = comparison(s, false)
      .cells.filter((c) => c.legal && enemies.some((u) => u.id === c.target))
      .map((c) => {
        const stop = enemies
          .filter((u) => u.charge !== null)
          .map((u) => {
            const closing = moveAt(u, u.chargeMove).approach === "closing";
            return {
              enemy: u.id,
              probability: c.projection.branches.reduce((n, b) => {
                const r = b.recipients.find((r) => r.id === u.id);
                const stopped =
                  r &&
                  (r.after === 0 ||
                    r.chargeAfter === null ||
                    r.conditionsAfter.some(
                      (c) =>
                        ["stunned", "entranced"].includes(c.status) ||
                        (closing && c.status === "restrained")
                    ));
                return n + (stopped ? b.probability : 0);
              }, 0),
            };
          });
        return {
          move: actor.moves[c.move]?.name ?? "Recoil",
          index: c.move,
          target: c.target,
          ...arenaResult(s, c),
          stop,
        };
      });
    const damaging = cells.find((c) => c.loss > 0)?.index;
    const top = cells.filter((c) => c.index === damaging);
    const maxLoss = Math.max(0, ...top.map((c) => c.loss));
    const maxStop = Math.max(
      0,
      ...cells.flatMap((c) => c.stop.map((s) => s.probability))
    );
    return {
      actor: actor.name,
      enemies: enemies.map((u) => ({
        id: u.id,
        species: u.species,
        hp: u.hp,
        max: u.max,
        charging: u.charge !== null,
      })),
      cells,
      answers: {
        defeat: cells
          .filter((c) => c.lines.includes("Defeat"))
          .map((c) => ({ move: c.move, target: c.target })),
        hurtsMost: top.filter((c) => c.loss === maxLoss).map((c) => c.target),
        topMove: top[0]?.move ?? null,
        stop:
          maxStop === 0
            ? []
            : cells
                .filter((c) =>
                  c.stop.some((s) => s.probability >= maxStop - 1e-6)
                )
                .map((c) => ({
                  move: c.move,
                  target: c.target,
                  probability: maxStop,
                })),
        hasCharge: enemies.some((u) => u.charge !== null),
      },
    };
  }, state);
}
async function inspect(p, label) {
  const data = await p.evaluate(() => {
    const issues = [],
      grid = document.querySelector("[data-visual-grid]"),
      g = grid.getBoundingClientRect();
    const box = (e) => {
      const r = e.getBoundingClientRect();
      return { x: r.x, y: r.y, width: r.width, height: r.height };
    };
    for (const e of grid.querySelectorAll("button")) {
      const r = e.getBoundingClientRect();
      if (r.width < 43.9 || r.height < 43.9)
        issues.push(
          `small target ${e.dataset.result || e.ariaLabel}: ${r.width} x ${
            r.height
          }`
        );
      if (
        r.left < -0.5 ||
        r.right > innerWidth + 0.5 ||
        r.bottom > innerHeight + 0.5
      )
        issues.push(`clipped target ${e.dataset.result || e.ariaLabel}`);
      const row = e.closest("[data-move-row]")?.getBoundingClientRect();
      if (row && (r.top < row.top - 0.5 || r.bottom > row.bottom + 0.5))
        issues.push(
          `target outside own row ${e.dataset.result || e.ariaLabel}`
        );
    }
    if (grid.dataset.layout) {
      const buttons = [...grid.querySelectorAll("button")];
      for (let i = 0; i < buttons.length; i++) {
        const a = buttons[i].getBoundingClientRect();
        for (const other of buttons.slice(i + 1)) {
          const b = other.getBoundingClientRect();
          if (
            Math.min(a.right, b.right) > Math.max(a.left, b.left) + 0.5 &&
            Math.min(a.bottom, b.bottom) > Math.max(a.top, b.top) + 0.5
          )
            issues.push("overlapping grid controls");
        }
      }
      for (const span of grid.querySelectorAll("[data-merged]")) {
        for (const target of span.querySelectorAll(":scope > button")) {
          const css = getComputedStyle(target);
          if (
            parseFloat(css.borderLeftWidth) ||
            parseFloat(css.borderRightWidth)
          )
            issues.push("inner merged divider at rest");
        }
      }
      for (const odds of grid.querySelectorAll("[data-odds]")) {
        const o = odds.getBoundingClientRect();
        const band = odds
          .closest("[data-merged], [data-move-row] > div")
          .getBoundingClientRect();
        if (o.top < band.top || o.bottom > band.bottom)
          issues.push("odds outside result band");
      }
      for (const note of grid.querySelectorAll(
        "[data-cell-effect],[data-windup-result]"
      )) {
        const band =
          note.closest("[data-result]") ||
          note.closest("[data-move-row] > div");
        if (!band) continue;
        const bounds = band.getBoundingClientRect();
        const range = document.createRange();
        range.selectNodeContents(note);
        for (const ink of range.getClientRects())
          if (ink.top < bounds.top - 1 || ink.bottom > bounds.bottom + 1)
            issues.push(`result note outside its band: ${note.textContent}`);
      }
    }
    for (const e of grid.querySelectorAll("[data-result-health]")) {
      const value = e
          .querySelector("[data-bar-value]")
          ?.getBoundingClientRect(),
        loss = e.querySelector("[data-bar-change]")?.getBoundingClientRect();
      if (
        value &&
        loss &&
        Math.min(value.right, loss.right) >
          Math.max(value.left, loss.left) + 0.5 &&
        Math.min(value.bottom, loss.bottom) >
          Math.max(value.top, loss.top) + 0.5
      )
        issues.push("damage number overlap");
      if (grid.dataset.layout && loss) {
        const lead = parseFloat(
          getComputedStyle(e.querySelector("[data-bar-change]")).fontSize
        );
        const secondary = parseFloat(
          getComputedStyle(e.querySelector("[data-bar-value]")).fontSize
        );
        if (lead < 19 || lead <= secondary)
          issues.push("damage is not the lead figure");
      }
    }
    if (
      document.documentElement.scrollWidth > innerWidth ||
      document.documentElement.scrollHeight > innerHeight
    )
      issues.push("viewport scroll");
    const samples = [],
      text = [];
    const walker = document.createTreeWalker(grid, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const n = walker.currentNode,
        e = n.parentElement;
      if (!n.textContent.trim() || e.closest(".sr-only,[aria-hidden=true]"))
        continue;
      const r = document.createRange();
      r.selectNodeContents(n);
      if (!r.getBoundingClientRect().height) continue;
      samples.push({
        text: n.textContent.trim(),
        font: parseFloat(getComputedStyle(e).fontSize),
        height: r.getBoundingClientRect().height,
      });
      text.push(n.textContent.trim());
    }
    if (samples.some((s) => s.font < 11.95))
      issues.push("grid text below 12 px");
    const baselineOdds = [];
    if (!grid.dataset.layout) {
      const walker = document.createTreeWalker(grid, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const n = walker.currentNode;
        if (n.parentElement.closest(".sr-only,[aria-hidden=true]")) continue;
        const match = n.textContent.match(/^(\d+%)/);
        if (!match) continue;
        const range = document.createRange();
        range.setStart(n, 0);
        range.setEnd(n, match[1].length);
        const r = range.getBoundingClientRect();
        baselineOdds.push({
          text: match[1],
          x: r.x,
          y: r.y,
          width: r.width,
          height: r.height,
          glyphHeight: r.height,
          fontPx: parseFloat(getComputedStyle(n.parentElement).fontSize),
        });
      }
    }
    const important = [
      ...grid.querySelectorAll("[data-result-health],[data-odds]"),
    ]
      .map(box)
      .concat(baselineOdds);
    // Rectangular region union, so values on bars are counted once.
    const xs = [
      ...new Set(important.flatMap((r) => [r.x, r.x + r.width])),
    ].sort((a, b) => a - b);
    let area = 0;
    for (let i = 1; i < xs.length; i++) {
      const ys = important
        .filter((r) => r.x < xs[i] && r.x + r.width > xs[i - 1])
        .map((r) => [r.y, r.y + r.height])
        .sort((a, b) => a[0] - b[0]);
      let total = 0,
        end = -Infinity;
      for (const [a, b] of ys) {
        total += Math.max(0, b - Math.max(a, end));
        end = Math.max(end, b);
      }
      area += total * (xs[i] - xs[i - 1]);
    }
    const tokens =
      text
        .join(" ")
        .match(/[A-Za-z]+[A-Za-z0-9]*(?:'[A-Za-z]+)?|\d+(?:\.\d+)?%?/g) || [];
    const measure = (selector) =>
      [...grid.querySelectorAll(selector)].map((e) => {
        const r = document.createRange();
        r.selectNodeContents(e);
        return {
          text: e.textContent,
          ...box(e),
          glyphHeight: r.getBoundingClientRect().height,
          fontPx: parseFloat(getComputedStyle(e).fontSize),
        };
      });
    return {
      issues,
      grid: box(grid),
      arena: box(document.querySelector("[data-stage]")),
      resultArea: area,
      resultShare: area / (g.width * g.height),
      bars: measure("[data-result-health]"),
      remaining: measure("[data-bar-value]"),
      loss: measure("[data-bar-change]"),
      odds: measure("[data-odds]").concat(baselineOdds),
      words: tokens.filter((s) => /^[A-Za-z]/.test(s)).length,
      numbers: tokens.filter((s) => /^\d/.test(s)).length,
      text,
      samples,
    };
  });
  checks.push({ label, issues: data.issues });
  assert.deepEqual(data.issues, [], label);
  return data;
}
async function reading(p, version, view, state) {
  const counts = await p.evaluate(() => {
    const regions = { main: [], stage: [], console: [], reference: [] };
    const walker = document.createTreeWalker(
      document.querySelector("main"),
      NodeFilter.SHOW_TEXT
    );
    while (walker.nextNode()) {
      const n = walker.currentNode,
        e = n.parentElement;
      if (
        !n.textContent.trim() ||
        e.closest(".sr-only,[aria-hidden=true],script,style")
      )
        continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      const boxes = [...range.getClientRects()];
      let visible = boxes.some(
        (r) =>
          r.width > 0 &&
          r.height > 0 &&
          r.right > 0 &&
          r.left < innerWidth &&
          r.bottom > 0 &&
          r.top < innerHeight
      );
      for (let parent = e; parent && visible; parent = parent.parentElement) {
        const s = getComputedStyle(parent),
          r = parent.getBoundingClientRect();
        if (
          s.display === "none" ||
          s.visibility === "hidden" ||
          Number(s.opacity) === 0
        )
          visible = false;
        if (s.overflowX !== "visible" || s.overflowY !== "visible")
          visible =
            visible &&
            boxes.some(
              (b) =>
                b.left < r.right &&
                b.right > r.left &&
                b.top < r.bottom &&
                b.bottom > r.top
            );
      }
      if (!visible) continue;
      const keys = e.closest("[data-details-panel]")
        ? ["reference"]
        : [
            "main",
            ...(e.closest("[data-stage]")
              ? ["stage"]
              : e.closest("[data-console]")
              ? ["console"]
              : []),
          ];
      for (const key of keys) {
        const list = regions[key];
        if (n.previousSibling?.nodeName === "WBR" && list.length)
          list[list.length - 1] += n.textContent.trim();
        else list.push(n.textContent.trim());
      }
    }
    return Object.fromEntries(
      Object.entries(regions).map(([key, text]) => {
        const ts =
          text
            .join(" ")
            .match(/[A-Za-z]+[A-Za-z0-9]*(?:'[A-Za-z]+)?|\d+(?:\.\d+)?%?/g) ||
          [];
        return [
          key,
          {
            words: ts.filter((t) => /^[A-Za-z]/.test(t)).length,
            numbers: ts.filter((t) => /^\d/.test(t)).length,
            total: ts.length,
            text,
          },
        ];
      })
    );
  });
  readings.push({ version, view, state, ...counts });
}
async function shot(p, version, view, name) {
  await p.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))
      )
  );
  const dir = path.join(root, version, view);
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `${name}.png`);
  await p.screenshot({ path: file, animations: "disabled" });
  captures.push(file);
}
function shuffle(seed) {
  const a = [...states];
  for (let i = a.length - 1; i > 0; i--) {
    seed = (1664525 * seed + 1013904223) >>> 0;
    const j = seed % (i + 1);
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
(async () => {
  const browser = await chromium.launch({ executablePath: chrome });
  try {
    let set = 0;
    for (const version of versions)
      for (const [view, width, height] of [
        ["phone", 390, 844],
        ["desktop", 1440, 900],
      ]) {
        const p = await browser.newPage({
          viewport: { width, height },
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        p.on("pageerror", (e) => errors.push(e.message));
        if (process.env.LAYOUT_MEASURE_ONLY) {
          for (const state of ["two", "four"]) {
            await load(p, state, version);
            await reading(p, version, view, state);
            if (state === "four")
              metrics.push({
                version,
                view,
                ...(await inspect(p, `${version}/${view}/measure`)),
              });
          }
          await p.close();
          continue;
        }
        for (const [state, name] of [
          ["two", "choosing-two"],
          ["four", "choosing-four"],
          ["self", "choosing-two-crawlers"],
        ]) {
          await load(p, state, version);
          const m = await inspect(p, `${version}/${view}/${state}`);
          if (state === "four") metrics.push({ version, view, ...m });
          await shot(p, version, view, name);
          if (state === "four") {
            await p.addStyleTag({ content: "html { filter: grayscale(1); }" });
            await shot(p, version, view, "choosing-four-gray");
          }
        }
        await load(p, "four", version);
        await p.locator('[data-result="2-D2"]').focus();
        assert.equal(await p.locator("[data-aim-outline]").count(), 3);
        await shot(p, version, view, "area-focus");
        await p.locator('[data-result="2-D2"]').click();
        assert.ok(await p.locator("[data-confirm]").isEnabled());
        await shot(p, version, view, "aiming");
        await load(p, "two", version);
        await p.locator('[data-result="0-M4"]').focus();
        await shot(p, version, view, "defeat");
        await load(p, "four", version);
        const press = p.locator('[data-result="3-D2"]');
        const r = await press.boundingBox();
        await p.mouse.move(r.x + r.width / 2, r.y + r.height / 2);
        await p.mouse.down();
        await shot(p, version, view, "press");
        await p.mouse.up();
        // Each reader receives its own immutable anonymous packet and shuffle.
        for (const mode of ["color", "gray"]) {
          set =
            ["baseline", "a", "b", "c"].indexOf(version) * 4 +
            (view === "desktop" ? 2 : 0) +
            (mode === "gray" ? 2 : 1);
          const id = `set-${String(set).padStart(2, "0")}`,
            dir = path.join(root, "reader-packets", id);
          fs.mkdirSync(dir, { recursive: true });
          const frames = [];
          for (const [index, state] of shuffle(12052026 + set).entries()) {
            await load(p, state, version);
            await inspect(p, `${version}/${view}/${mode}/${state}`);
            if (!truths[state]) truths[state] = await truth(p, state);
            if (mode === "gray")
              await p.addStyleTag({
                content: "html { filter: grayscale(1); }",
              });
            const g = await p.locator("[data-visual-grid]").boundingBox();
            const file = `frame-${String(index + 1).padStart(2, "0")}.png`;
            await p.screenshot({
              path: path.join(dir, file),
              clip: {
                x: 0,
                y: 88,
                width: width === 1440 ? 1080 : width,
                height: Math.min(height, g.y + g.height) - 88,
              },
              animations: "disabled",
            });
            frames.push({ file, state });
          }
          fs.writeFileSync(
            path.join(dir, "instructions.txt"),
            `This is a squad turn battle: your creatures are at the front, enemies at the back, and the grid shows what each of your moves would do to each enemy; tap a box to act.\n\nOpen frame-01.png through frame-08.png ONE AT A TIME. From first impression, answer each frame before opening the next and do not revise: Q1 which box defeats an enemy, or none? Q2 which enemy does the top damaging move hurt most, or no damaging move? Q3 which move is most likely to stop the charging enemy, or no charging enemy/no stopping move? Give high/medium/low confidence for EACH answer. Name the full move and target or column. Do not inspect code, truth manifests, other packets, or other reader reports. Save sequential answers to answers.md in this packet. Report only your observations, do not tune or propose changes.\n`
          );
          manifest.push({ id, version, view, mode, frames });
        }
        await p.close();
        console.log(`Captured ${version}/${view}`);
      }
    const priorMetrics = fs.existsSync(path.join(root, "space.json"))
      ? JSON.parse(fs.readFileSync(path.join(root, "space.json")))
      : [];
    const priorManifest = fs.existsSync(
      path.join(root, "private-reader-manifest.json")
    )
      ? JSON.parse(
          fs.readFileSync(path.join(root, "private-reader-manifest.json"))
        )
      : [];
    write("space.json", [
      ...priorMetrics.filter((m) => !versions.includes(m.version)),
      ...metrics,
    ]);
    if (process.env.LAYOUT_MEASURE_ONLY) {
      write("reading-load.json", readings);
      console.log("Measured all grid rectangles, glyph heights and counts");
      return;
    }
    write("engine-truth.json", truths);
    write("private-reader-manifest.json", [
      ...priorManifest.filter((m) => !versions.includes(m.version)),
      ...manifest,
    ]);
    write("capture-manifest.json", captures);
    write("layout-browser-checks.json", { checks, errors });
    assert.deepEqual(errors, []);
    console.log(
      `PASS: ${captures.length} comparison captures and ${manifest.length} reader sets`
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
