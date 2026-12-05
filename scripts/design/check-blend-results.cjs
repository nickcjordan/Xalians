// Matched real-page evidence for the visual-results1 experiment. No engine changes.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
const root = process.env.RESULTS_OUT;
if (!root) throw Error("RESULTS_OUT must name the task artifact directory");
const base = process.env.ARENA_BASE || "http://127.0.0.1:5186";
fs.mkdirSync(path.join(root, "browser-temp"), { recursive: true });
process.env.TEMP = process.env.TMP = path.join(root, "browser-temp");
const chrome =
  process.env.PW_CHROME ||
  path.join(
    process.env.LOCALAPPDATA,
    "ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe"
  );
const entries = [],
  errors = [];
const typeChecks = [];
const baselineLimits = [];

// Count only text actually painted inside the viewport and its clipping ancestors.
async function reading(page) {
  return page.evaluate(() => {
    const text = [];
    const regions = { main: [], reference: [], stage: [], console: [] };
    const walker = document.createTreeWalker(
      document.querySelector("main"),
      NodeFilter.SHOW_TEXT
    );
    while (walker.nextNode()) {
      const node = walker.currentNode,
        el = node.parentElement;
      if (
        !node.textContent.trim() ||
        el.closest(".sr-only,[aria-hidden=true],script,style")
      )
        continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      let rects = [...range.getClientRects()];
      let valid = rects.some(
        (r) =>
          r.width > 0 &&
          r.height > 0 &&
          r.right > 0 &&
          r.left < innerWidth &&
          r.bottom > 0 &&
          r.top < innerHeight
      );
      for (let parent = el; parent && valid; parent = parent.parentElement) {
        const s = getComputedStyle(parent),
          r = parent.getBoundingClientRect();
        if (
          s.display === "none" ||
          s.visibility === "hidden" ||
          Number(s.opacity) === 0
        )
          valid = false;
        if (s.overflowX !== "visible" || s.overflowY !== "visible")
          valid = rects.some(
            (t) =>
              t.left < r.right &&
              t.right > r.left &&
              t.top < r.bottom &&
              t.bottom > r.top
          );
      }
      if (valid) {
        const names = el.closest("[data-details-panel]")
          ? ["reference"]
          : [
              "main",
              ...(el.closest("[data-stage]")
                ? ["stage"]
                : el.closest("[data-console]")
                ? ["console"]
                : []),
            ];
        for (const name of names) {
          const group = regions[name];
          if (node.previousSibling?.nodeName === "WBR" && group.length)
            group[group.length - 1] += node.textContent.trim();
          else group.push(node.textContent.trim());
        }
        if (node.previousSibling?.nodeName === "WBR" && text.length)
          text[text.length - 1] += node.textContent.trim();
        else text.push(node.textContent.trim());
      }
    }
    const joined = text.join(" ");
    const tokens =
      joined.match(/[A-Za-z]+[A-Za-z0-9]*(?:'[A-Za-z]+)?|\d+(?:\.\d+)?%?/g) ||
      [];
    return {
      words: tokens.filter((t) => /^[A-Za-z]/.test(t)).length,
      numbers: tokens.filter((t) => /^\d/.test(t)).length,
      total: tokens.length,
      text,
      regions: Object.fromEntries(
        Object.entries(regions).map(([name, nodes]) => {
          const ts =
            nodes
              .join(" ")
              .match(/[A-Za-z]+[A-Za-z0-9]*(?:'[A-Za-z]+)?|\d+(?:\.\d+)?%?/g) ||
            [];
          return [
            name,
            {
              words: ts.filter((t) => /^[A-Za-z]/.test(t)).length,
              numbers: ts.filter((t) => /^\d/.test(t)).length,
              total: ts.length,
              text: nodes,
            },
          ];
        })
      ),
    };
  });
}
async function load(page, name, version, extra = "") {
  await page.goto(
    `${base}/scripts/blendReview/index.html?state=arena&case=${name}${
      version === "visual" ? "&results=visual" : ""
    }${extra}${process.env.BLEND_QUERY || ""}`,
    { waitUntil: "networkidle" }
  );
  await page.evaluate(() => document.fonts.ready);
  await page.mouse.move(1, 1);
  await page.waitForTimeout(350);
}
async function truth(page, name) {
  return page.evaluate(async (name) => {
    const { arenaSession } = await import("/scripts/blendReview/arena.ts");
    const { comparison } = await import(
      "/src/pages/games/powerworksBlend/view.ts"
    );
    const { arenaResult } = await import(
      "/src/pages/games/powerworksBlend/arena.tsx"
    );
    const s = arenaSession(name),
      actor = s.run.team.find((u) => u.id === s.run.active.actorId);
    return {
      actor: actor.name,
      enemies: s.run.enemies.map((u) => ({
        id: u.id,
        species: u.species,
        hp: u.hp,
        max: u.max,
        charge: u.charge,
      })),
      cells: comparison(s.run, false)
        .cells.filter(
          (c) => c.legal && s.run.enemies.some((u) => u.id === c.target)
        )
        .map((c) => ({
          move: actor.moves[c.move]?.name,
          target: c.target,
          ...arenaResult(s.run, c),
        })),
    };
  }, name);
}
async function shot(page, view, version, state) {
  const dir = path.join(root, view);
  fs.mkdirSync(dir, { recursive: true });
  if (
    version === "visual" &&
    (await page.locator("main [data-confirm]").count())
  )
    assert.deepEqual(
      await geometry(page),
      [],
      `${view} ${version} ${state} aiming controls`
    );
  await page.screenshot({
    path: path.join(dir, `${version}-${state}.png`),
    animations: "disabled",
  });
  entries.push({
    view,
    version,
    state,
    ...(await reading(page)),
    actor: await page.locator("main").getAttribute("data-actor"),
    landed: await page.locator("main").getAttribute("data-landed"),
  });
}
async function geometry(page) {
  return page.evaluate(() => {
    const issues = [];
    for (const e of document.querySelectorAll(
      "[data-result],[data-move],[data-confirm]"
    )) {
      const r = e.getBoundingClientRect();
      if (r.width < 43.9 || r.height < 43.9)
        issues.push(
          `small target ${e.getAttribute("data-result")}: ${r.width}x${
            r.height
          }`
        );
      if (r.bottom > innerHeight + 0.5 || r.right > innerWidth + 0.5)
        issues.push(`clipped target ${e.getAttribute("data-result")}`);
    }
    for (const e of document.querySelectorAll("[data-plate]")) {
      if (
        !e.closest("[data-unit]").hidden &&
        e.scrollHeight > e.clientHeight + 2
      )
        issues.push(`clipped plate contents ${e.dataset.plate}`);
    }
    for (const e of document.querySelectorAll(
      "[data-visual-grid] [data-result-health]"
    )) {
      const r = e.getBoundingClientRect(),
        cell = (e.closest("[data-result]") || e.closest("[data-merged]")).getBoundingClientRect();
      if (r.height < 10 || r.width < cell.width * 0.9)
        issues.push("result bar is not prominent");
      const value = e
        .querySelector("[data-bar-value]")
        ?.getBoundingClientRect();
      const change = e
        .querySelector("[data-bar-change]")
        ?.getBoundingClientRect();
      for (const label of [value, change].filter(Boolean))
        if (
          label.left < r.left - 0.5 ||
          label.right > r.right + 0.5 ||
          label.top < r.top - 0.5 ||
          label.bottom > r.bottom + 0.5
        )
          issues.push("damage number outside bar");
      if (
        value &&
        change &&
        Math.min(value.right, change.right) >
          Math.max(value.left, change.left) + 0.5 &&
        Math.min(value.bottom, change.bottom) >
          Math.max(value.top, change.top) + 0.5
      )
        issues.push("damage numbers overlap");
    }
    if (
      document.documentElement.scrollWidth > innerWidth ||
      document.documentElement.scrollHeight > innerHeight
    )
      issues.push("viewport scroll");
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
          Math.min(a.r.right, b.r.right) > Math.max(a.r.left, b.r.left) + 1 &&
          Math.min(a.r.bottom, b.r.bottom) > Math.max(a.r.top, b.r.top) + 1
        )
          issues.push(`stage overlap ${a.id}/${b.id}`);
      }
    return issues;
  });
}
async function typography(page, context) {
  const measurement = await page.evaluate(() => {
    const samples = [];
    const walker = document.createTreeWalker(
      document.querySelector("main"),
      NodeFilter.SHOW_TEXT
    );
    while (walker.nextNode()) {
      const node = walker.currentNode,
        el = node.parentElement;
      if (
        !node.textContent.trim() ||
        el.closest(".sr-only,[aria-hidden=true],script,style")
      )
        continue;
      const r = document.createRange();
      r.selectNodeContents(node);
      const box = r.getBoundingClientRect();
      if (
        !box.width ||
        !box.height ||
        box.top >= innerHeight ||
        box.bottom <= 0
      )
        continue;
      let scale = 1,
        visible = true;
      for (let parent = el; parent; parent = parent.parentElement) {
        const s = getComputedStyle(parent);
        if (
          s.display === "none" ||
          s.visibility === "hidden" ||
          Number(s.opacity) === 0
        )
          visible = false;
        if (s.transform !== "none") {
          const m = new DOMMatrixReadOnly(s.transform);
          scale *= Math.hypot(m.a, m.b);
        }
      }
      if (visible)
        samples.push({
          text: node.textContent.trim(),
          px: parseFloat(getComputedStyle(el).fontSize) * scale,
        });
    }
    return {
      minimum: Math.min(...samples.map((s) => s.px)),
      samples: samples.filter((s) => s.px < 12.01),
    };
  });
  typeChecks.push({ context, ...measurement });
  assert.ok(
    measurement.minimum >= 11.95,
    `${context}: minimum displayed text ${measurement.minimum}`
  );
}
async function advanceTo(page, actor) {
  for (let i = 0; i < 200; i++) {
    if (
      await page
        .locator("main")
        .evaluate(
          (e, id) => e.dataset.actor === id && e.dataset.landed === "true",
          actor
        )
    )
      return;
    await page.clock.runFor(20);
  }
  throw Error(`Did not reach landed actor ${actor}`);
}

(async () => {
  const browser = await chromium.launch({ executablePath: chrome });
  try {
    if (!process.argv.includes("--checks-only"))
      for (const [view, width, height] of [
        ["phone", 390, 844],
        ["desktop", 1440, 900],
      ]) {
        for (const version of ["current", "visual"]) {
          const page = await browser.newPage({
            viewport: { width, height },
            userAgent: "xalians-research/1.0",
            reducedMotion: "reduce",
          });
          page.on("pageerror", (e) => errors.push(e.message));
          for (const name of ["two", "four"]) {
            await load(page, name, version);
            assert.deepEqual(
              await geometry(page),
              [],
              `${view} ${version} ${name}`
            );
            await shot(page, view, version, `choosing-${name}`);
            if (version === "current")
              fs.writeFileSync(
                path.join(root, `truth-${name}.json`),
                JSON.stringify(await truth(page, name), null, 2)
              );
          }
          // At rest and focused are separate evidence. Hover must not choose an act.
          await page.locator('[data-result="2-D2"]').hover();
          if (version === "visual") {
            assert.equal(await page.locator("[data-aim-outline]").count(), 3);
            assert.equal(
              await page
                .locator("[data-console]")
                .getAttribute("data-console-phase"),
              "choosing"
            );
          }
          await shot(page, view, version, "area-focus");
          await page.locator('[data-result="2-D2"]').click();
          await shot(page, view, version, "area-aiming");
          await page
            .getByRole("button", { name: "Back to moves", exact: true })
            .click();
          await page.locator('[data-result="0-V3"]').click();
          await shot(page, view, version, "charge-stays");
          await page
            .getByRole("button", { name: "Back to moves", exact: true })
            .click();
          await page.locator('[data-result="1-V3"]').click();
          await shot(page, view, version, "charge-blocks");
          await page
            .getByRole("button", { name: "Back to moves", exact: true })
            .click();
          await page.locator('[data-result="0-M4"]').click();
          await shot(page, view, version, "aiming");
          await load(page, "two", version);
          await page.locator('[data-result="0-M4"]').click();
          await shot(page, view, version, "defeat");
          // A real recorded state contains a living charge that Cannon can break.
          const twoTruth = await truth(page, "two");
          const breakCell = twoTruth.cells.find((c) =>
            c.lines.includes("Breaks charge if effect lands")
          );
          if (breakCell) {
            await page
              .getByRole("button", { name: "Back to moves", exact: true })
              .click();
            const move = twoTruth.cells
              .filter((c, i, a) => a.findIndex((d) => d.move === c.move) === i)
              .findIndex((c) => c.move === breakCell.move);
            await page
              .locator(`[data-result="${move}-${breakCell.target}"]`)
              .click();
            await shot(page, view, version, "charge-breaks");
          }
          await load(page, "twins", version);
          await shot(page, view, version, "choosing-twins");
          await page.locator('[data-result="2-M5"]').click();
          await shot(page, view, version, "area-twins");
          for (const actor of ["B", "Ve", "Vo", "slow-B"]) {
            await load(page, `four-${actor}`, version);
            await shot(page, view, version, `choosing-${actor}`);
          }
          await page.close();

          // Freeze the normal automatic playback clock at actual impact, without Inspect copy.
          const playback = await browser.newPage({
            viewport: { width, height },
            userAgent: "xalians-research/1.0",
          });
          playback.on("pageerror", (e) => errors.push(e.message));
          await load(playback, "four", version);
          await playback.clock.install();
          await playback.clock.pauseAt(new Date(Date.now() + 100));
          await playback.locator('[data-result="0-M4"]').click();
          await playback.locator("[data-confirm]").click();
          await advanceTo(playback, "H");
          await playback.clock.runFor(220);
          await shot(playback, view, version, "your-act");
          await advanceTo(playback, "S2");
          await playback.clock.runFor(220);
          await shot(playback, view, version, "enemy-ward");
          for (
            let i = 0;
            i < 200 &&
            (await playback.locator("main").getAttribute("data-busy")) ===
              "true";
            i++
          )
            await playback.clock.runFor(20);
          await playback.clock.runFor(700);
          await playback
            .getByRole("button", { name: "Pass", exact: true })
            .click();
          await advanceTo(playback, "V3");
          await playback.clock.runFor(220);
          await shot(playback, view, version, "enemy-turn");
          await playback.close();
        }
      }
    // Extra sizes, enemy counts, camera/fixed and reduced motion share the same arrangements.
    if (!process.argv.includes("--captures-only"))
      for (const [width, height] of [
        [390, 844],
        [1440, 900],
        [844, 390],
        [768, 1024],
        [1280, 800],
      ]) {
        if (process.argv.includes("--landscape") && width !== 844) continue;
        if (
          process.env.RESULTS_SIZE &&
          process.env.RESULTS_SIZE !== `${width}x${height}`
        )
          continue;
        for (const version of ["current", "visual"]) {
          const p = await browser.newPage({
            viewport: { width, height },
            userAgent: "xalians-research/1.0",
            reducedMotion: "reduce",
          });
          p.on("pageerror", (e) => errors.push(e.message));
          for (const name of [
            "one",
            "two",
            "three",
            "four",
            "ally",
            "self",
            "twins",
            "four-B",
            "four-Ve",
            "four-Vo",
            "four-slow-B",
          ]) {
            await load(p, name, version, "&stage=fixed");
            const issues = await geometry(p);
            if (version === "current" && issues.length)
              baselineLimits.push({ width, height, name, issues });
            else
              assert.deepEqual(
                issues,
                [],
                `${width}x${height} ${version} ${name}`
              );
            await typography(p, `${width}x${height} ${version} ${name}`);
            const slots = () =>
              p
                .locator("[data-unit]")
                .evaluateAll((es) =>
                  es.map((e) => [e.dataset.unit, e.style.left, e.style.top])
                );
            const before = await slots();
            const results = await p
              .locator("[data-result]:not(:disabled)")
              .evaluateAll((es) =>
                es.map((e) => e.getAttribute("data-result"))
              );
            for (const id of process.argv.includes("--geometry-only") &&
            !name.startsWith("four-")
              ? results.slice(0, 1)
              : results) {
              await p.locator(`[data-result="${id}"]`).click();
              assert.equal(
                await p
                  .locator("[data-console]")
                  .getAttribute("data-console-phase"),
                "aiming"
              );
              assert.deepEqual(await slots(), before);
              await p
                .getByRole("button", { name: "Back to moves", exact: true })
                .click();
            }
          }
          // Real route flag and default boot, exit, keyboard focus, overlay trap/return.
          await p.goto(
            `${base}/powerworks/blend${
              version === "visual" ? `?results=visual${process.env.BLEND_QUERY || ""}` : ""
            }`,
            { waitUntil: "networkidle" }
          );
          const begin = p.getByRole("button", { name: "Begin", exact: true });
          if (await begin.count()) await begin.click();
          await p.waitForTimeout(400);
          assert.ok((await p.locator("[data-move-row]").count()) >= 4);
          await p.getByRole("button", { name: "Menu", exact: true }).click();
          await p.keyboard.press("Tab");
          assert.equal(
            await p.evaluate(
              () => !!document.activeElement.closest('[role="dialog"]')
            ),
            true
          );
          await p.keyboard.press("Escape");
          assert.equal(
            await p
              .getByRole("button", { name: "Menu", exact: true })
              .evaluate((e) => e === document.activeElement),
            true
          );
          await p.close();
        }
      }
    if (
      !process.argv.includes("--no-video") &&
      !process.argv.includes("--checks-only")
    )
      for (const version of ["current", "visual"]) {
        const context = await browser.newContext({
          viewport: { width: 390, height: 844 },
          userAgent: "xalians-research/1.0",
          recordVideo: {
            dir: path.join(root, "video-raw"),
            size: { width: 390, height: 844 },
          },
        });
        const p = await context.newPage();
        await load(p, "four", version);
        await p.locator('[data-result="0-M4"]').click();
        await p.waitForTimeout(600);
        await p.evaluate(() => {
          window.__drainSamples = [];
          window.__drainWatching = true;
          const tick = () => {
            for (const id of ["M4", "H"]) {
              const hp = document.querySelector(
                  `[data-plate="${id}"] [data-health]`
                ),
                bar = hp?.parentElement;
              const fill = bar?.querySelector("span");
              if (fill)
                window.__drainSamples.push({
                  time: performance.now(),
                  id,
                  hp: Number(hp.textContent),
                  percent:
                    (100 * fill.getBoundingClientRect().width) /
                    bar.getBoundingClientRect().width,
                });
            }
            if (window.__drainWatching) requestAnimationFrame(tick);
          };
          requestAnimationFrame(tick);
        });
        await p.locator("[data-confirm]").click();
        await p.waitForFunction(
          () => document.querySelector("main").dataset.busy === "true"
        );
        await p.waitForFunction(
          () => document.querySelector("main").dataset.busy === "false"
        );
        await p.waitForTimeout(700);
        await p.getByRole("button", { name: "Pass", exact: true }).click();
        await p.waitForFunction(
          () => document.querySelector("main").dataset.busy === "true"
        );
        await p.waitForFunction(
          () => document.querySelector("main").dataset.busy === "false"
        );
        await p.waitForTimeout(700);
        const drain = await p.evaluate(() => {
          window.__drainWatching = false;
          return window.__drainSamples;
        });
        fs.writeFileSync(
          path.join(root, `health-drain-${version}.json`),
          JSON.stringify(drain, null, 2)
        );
        if (version === "visual") {
          assert.ok(
            drain.some(
              (x) =>
                x.id === "M4" && x.hp === 6 && x.percent > 50 && x.percent < 95
            ),
            "own hit has intermediate health-drain frames"
          );
          assert.ok(
            drain.some(
              (x) =>
                x.id === "H" && x.hp === 24 && x.percent > 45 && x.percent < 80
            ),
            "enemy hit has intermediate health-drain frames"
          );
        }
        const video = p.video();
        await context.close();
        await video.saveAs(path.join(root, `video-${version}.webm`));
      }
    if (!process.argv.includes("--checks-only"))
      for (const version of ["current", "visual"]) {
        const p = await browser.newPage({
          viewport: { width: 390, height: 844 },
          deviceScaleFactor: 2,
          userAgent: "xalians-research/1.0",
          reducedMotion: "reduce",
        });
        await load(p, "four", version);
        await p
          .locator('[data-move-row="0"]')
          .screenshot({ path: path.join(root, `row-${version}.png`) });
        await p.locator('[data-move-row="1"]').screenshot({
          path: path.join(root, `binding-${version}-inspection.png`),
        });
        await p.close();
      }
    if (entries.length)
      fs.writeFileSync(
        path.join(root, "reading-load.json"),
        JSON.stringify(entries, null, 2)
      );
    if (entries.length) {
      const reductions = [];
      for (const view of ["phone", "desktop"])
        for (const state of ["choosing-two", "choosing-four"]) {
          const current = entries.find(
            (x) =>
              x.view === view && x.state === state && x.version === "current"
          );
          const visual = entries.find(
            (x) =>
              x.view === view && x.state === state && x.version === "visual"
          );
          const reduction = 1 - visual.total / current.total;
          reductions.push({
            view,
            state,
            current: current.total,
            visual: visual.total,
            words: { current: current.words, visual: visual.words },
            numbers: { current: current.numbers, visual: visual.numbers },
            reduction,
          });
          // Round3 restores reference rules and puts effects in every cell.
          // Report battle-area and reference counts separately.
        }
      fs.writeFileSync(
        path.join(root, "word-reduction.json"),
        JSON.stringify(reductions, null, 2)
      );
    }
    if (!process.argv.includes("--captures-only"))
      fs.writeFileSync(
        path.join(root, "browser-checks.json"),
        JSON.stringify(
          {
            errors,
            geometry: "pass",
            oneTap: "pass",
            fixedCast: "pass",
            keyboard: "pass",
            typeChecks,
            baselineLimits,
            versions: ["current", "visual"],
          },
          null,
          2
        )
      );
    assert.deepEqual(errors, []);
    console.log(
      `Captured ${entries.length} matched-state screens; geometry and one-tap checks passed.`
    );
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
