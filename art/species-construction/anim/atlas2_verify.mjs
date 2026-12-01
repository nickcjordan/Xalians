/** Exercise the delivered offline page, every game-sequence frame, and sheet filtering. */
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [input, output, pwDir = 'C:/dev/src/Xalians/node_modules/playwright-core'] = process.argv.slice(2);
const out = resolve(output);
mkdirSync(out, { recursive: true });
// Keep Playwright and Chromium scratch inside the authorized run.
const scratch = join(out, 'browser-temp');
mkdirSync(scratch, { recursive: true });
process.env.TEMP = process.env.TMP = process.env.TMPDIR = scratch;
const require = createRequire(import.meta.url);
const { chromium } = require(resolve(pwDir));
const context = await chromium.launchPersistentContext(join(out, 'browser-profile'), {
  headless: true, viewport: { width: 1440, height: 1000 },
  args: ['--disable-gpu', '--allow-file-access-from-files', `--disk-cache-dir=${join(scratch, 'cache')}`, `--crash-dumps-dir=${join(scratch, 'crashes')}`],
});
const page = await context.newPage();
const errors = [], requests = [];
page.on('pageerror', (error) => errors.push(String(error)));
page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
page.on('request', (request) => requests.push(request.url()));
const result = { views: {}, controls: {}, sequences: {}, filtering: {} };
try {
  await page.goto(pathToFileURL(resolve(input)).href);
  await page.waitForFunction(() => window.__atlas2?.ready === true);
  await page.evaluate(() => { window.__atlas2.state.playing = false; window.__atlas2.render(); });
  result.sequences = await page.evaluate(() => {
    const { manifest: m, makeSequence } = window.__atlas2, fd = 1000 / m.fps;
    const traces = {};
    for (const name of ['idle', 'guard', 'move', 'held', 'hurt', 'evade', 'displaced', 'act.light', 'act.heavy', 'sig.night-stalk', 'faint']) {
      const sequence = makeSequence(name), trace = [], events = [];
      const n = Math.round(sequence.durationMs / fd);
      for (let i = 0; i < n; i++) {
        trace.push(`${sequence.seq.clip}:${sequence.seq.frame()}`);
        events.push(...sequence.advance(fd).events.map((e) => `${e.clip}:${e.name}@${e.frame}`));
      }
      traces[name] = { trace, events, cycleFrames: n, next: `${sequence.seq.clip}:${sequence.seq.frame()}`, durationMs: sequence.durationMs };
    }
    return traces;
  });
  const frames = (clip, count, first = 0) => Array.from({ length: count }, (_, i) => `${clip}:${first + i}`);
  const counts = { guard: [7, 27, 8, 7], move: [6, 24, 10, 0], held: [6, 45, 10, 0] };
  for (const [name, proof] of Object.entries(result.sequences)) {
    let expected;
    if (name === 'idle') expected = frames('idle', 90);
    else if (name in counts) {
      const [start, loop, end, entry] = counts[name];
      expected = [...frames('idle', 90), ...frames(`${name}.start`, start),
        ...(entry ? frames(name, loop - entry, entry) : []), ...frames(name, loop), ...frames(name, loop),
        ...frames(`${name}.end`, end), ...frames('idle', 90)];
    } else {
      const n = { hurt: 15, evade: 18, displaced: 21, 'act.light': 27, 'act.heavy': 42, 'sig.night-stalk': 45, faint: 36 }[name];
      expected = [...frames('idle', 90), ...frames(name, n), ...(name === 'faint' ? Array(60).fill('faint:35') : frames('idle', 90))];
    }
    assert.deepEqual(proof.trace, expected, `${name}: complete frame sequence`);
    assert.equal(proof.next, 'idle:0', `${name}: repeat from idle`);
  }
  assert.equal(result.sequences.move.events.filter((s) => s.includes(':foot_down@')).length, 4);
  assert.equal(result.sequences.guard.events.filter((s) => s.includes(':set@')).length, 3);
  assert.equal(result.sequences.faint.events.filter((s) => s.includes(':down@')).length, 1);

  async function layout(name, width, height) {
    await page.setViewportSize({ width, height });
    const proof = await page.evaluate(() => {
      window.__atlas2.resize(); window.__atlas2.render();
      const rects = [...document.querySelectorAll('button,select,label.toggle')].map((el) => el.getBoundingClientRect());
      return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth,
        smallestTarget: { width: Math.min(...rects.map((r) => r.width)), height: Math.min(...rects.map((r) => r.height)) },
        canvas: [$('preview').width, $('preview').height], status: $('status').textContent,
        selectedClip: $('clip').value, displayedClip: window.__atlas2.state.clip };
      function $(id) { return document.getElementById(id); }
    });
    assert.equal(proof.scrollWidth, width, `${name}: horizontal overflow`);
    assert.equal(proof.selectedClip, proof.displayedClip, `${name}: picker and displayed clip disagree`);
    assert.ok(proof.smallestTarget.width >= 44 && proof.smallestTarget.height >= 44, `${name}: tap targets`);
    result.views[name] = proof;
    await page.screenshot({ path: join(out, `${name}.png`), fullPage: true });
  }
  await layout('desktop-1440', 1440, 1000);
  await layout('phone-390', 390, 844);
  await page.selectOption('#clip', 'faint');
  await page.click('#step');
  assert.equal(await page.evaluate(() => window.__atlas2.state.playing), false);
  assert.match(await page.locator('#status').innerText(), /faint \| frame 1 /);
  await page.selectOption('#speed', '0.25');
  assert.equal(await page.evaluate(() => window.__atlas2.state.speed), .25);
  await page.selectOption('#scale', '3');
  await page.selectOption('#facing', 'right');
  await page.selectOption('#background', 'light');
  await page.check('#overlay');
  await page.evaluate(() => { const a = window.__atlas2; a.state.elapsed = 35 * 1000 / 30; a.render(); });
  await layout('phone-390-3x-mirrored-light-overlays', 390, 844);
  assert.equal(await page.locator('#pan-hint').isVisible(), true);
  await page.locator('#preview').focus();
  await page.keyboard.press('ArrowLeft');
  result.controls.panAfterArrow = await page.evaluate(() => window.__atlas2.state.pan);
  assert.ok(result.controls.panAfterArrow > 0);
  await page.selectOption('#background', 'dark');
  await page.selectOption('#clip', 'held');
  await page.evaluate(() => { const a = window.__atlas2; a.state.elapsed = 12 * 1000 / 30; a.render(); });
  await page.screenshot({ path: join(out, 'phone-390-held12-3x-mirrored-dark-overlays.png'), fullPage: true });
  assert.equal(await page.locator('#clip option').count(), 17);
  assert.equal(await page.locator('.sequence').count(), 11);
  result.controls.choices = { clips: 17, sequences: 11, frameStep: 'faint:0 -> faint:1, paused', speed: .25, scale: 3, facing: 'right', background: 'dark', overlay: true };

  const phoneContext = await context.browser().newContext({ viewport: { width: 390, height: 844 },
    deviceScaleFactor: 3, isMobile: true, hasTouch: true, reducedMotion: 'no-preference' });
  const phone = await phoneContext.newPage();
  phone.on('pageerror', (error) => errors.push(String(error)));
  phone.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  phone.on('request', (request) => requests.push(request.url()));
  await phone.goto(pathToFileURL(resolve(input)).href);
  await phone.waitForFunction(() => window.__atlas2?.ready === true);
  await phone.locator('#pause').tap();
  assert.equal(await phone.evaluate(() => window.__atlas2.state.playing), false);
  await phone.selectOption('#clip', 'faint');
  await phone.locator('#step').tap();
  assert.match(await phone.locator('#status').innerText(), /faint \| frame 1 /);
  await phone.locator('label[for="overlay"]').tap();
  assert.equal(await phone.evaluate(() => window.__atlas2.state.overlay), true);
  await phone.selectOption('#scale', '3');
  await phone.locator('#preview').scrollIntoViewIfNeeded();
  const bounds = await phone.locator('#preview').boundingBox();
  const client = await phoneContext.newCDPSession(phone);
  async function dragTouch(from, to) {
    const point = (x) => ({ x, y: Math.min(744, Math.max(80, bounds.y + bounds.height / 2)), radiusX: 6, radiusY: 6, force: 1 });
    await client.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [point(from)] });
    for (let i = 1; i <= 12; i++) await client.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [point(from + (to - from) * i / 12)] });
    await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  }
  await dragTouch(bounds.x + 20, bounds.x + bounds.width - 20);
  const positive = await phone.evaluate(() => window.__atlas2.state.pan);
  await dragTouch(bounds.x + bounds.width - 20, bounds.x + 20);
  const negative = await phone.evaluate(() => window.__atlas2.state.pan);
  const limit = (208 * 3 - bounds.width) / 2;
  assert.ok(Math.abs(positive - limit) <= 1, `Touch positive pan limit: ${positive}/${limit}`);
  assert.ok(Math.abs(negative + limit) <= 1, `Touch negative pan limit: ${negative}/${limit}`);
  const mobileMetrics = await phone.evaluate(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth,
    touchPoints: navigator.maxTouchPoints, dpr: devicePixelRatio }));
  assert.equal(mobileMetrics.width, 390);
  assert.equal(mobileMetrics.scrollWidth, 390);
  assert.ok(mobileMetrics.touchPoints > 0);
  result.controls.touchPhone = { ...mobileMetrics, positivePan: positive, negativePan: negative, expectedLimit: limit,
    tapPause: true, tapFrameStep: true, tapOverlay: true };
  await phone.screenshot({ path: join(out, 'phone-390-touch-3x-pan-limit.png'), fullPage: true });
  await phoneContext.close();

  await page.selectOption('#scale', '1');
  await page.selectOption('#facing', 'left');
  await page.uncheck('#overlay');
  await page.selectOption('#clip', 'act.heavy');
  result.sequenceSnapshots = await page.evaluate(() => {
    const a = window.__atlas2, m = a.manifest, fd = 1000 / m.fps;
    const picks = { idle: 46, guard: 7, move: 6, held: 12, hurt: 3, evade: 5, displaced: 5,
      'act.light': 11, 'act.heavy': 19, 'sig.night-stalk': 18, faint: 35 };
    const shown = {};
    for (const record of a.records) {
      const name = record.name, frame = picks[name];record.sequence.reset();
      const start = m.clips[name + '.start'];
      const time = name === 'idle' ? frame * fd : m.clips.idle.durationMs + (start ? start.durationMs + (frame - start.then.frame) * fd : frame * fd);
      record.sequence.advance(time);shown[name] = { clip: record.sequence.seq.clip, frame: record.sequence.seq.frame() };
    }
    a.state.elapsed = 19 * fd;a.render();
    return shown;
  });
  for (const [name, shown] of Object.entries(result.sequenceSnapshots)) assert.equal(shown.clip, name, `${name}: sequence snapshot`);
  await layout('desktop-game-sequences', 1440, 1000);
  await layout('phone-game-sequences', 390, 844);

  // Compare the actual packed-sheet reader to loose cells under bilinear filtering,
  // at a fractional scale and anchor, on dark, light and checker backgrounds, both ways.
  result.filtering = await page.evaluate(async () => {
    const { manifest: m, atlas, api } = window.__atlas2;
    const left = document.createElement('canvas'), right = document.createElement('canvas');
    left.width = right.width = 320; left.height = right.height = 280;
    const a = left.getContext('2d', { willReadFrequently: true }), b = right.getContext('2d', { willReadFrequently: true });
    function background(ctx, kind) {
      ctx.clearRect(0, 0, 320, 280);ctx.fillStyle = kind === 'dark' ? '#18212a' : '#e8ecef';ctx.fillRect(0, 0, 320, 280);
      if (kind === 'checker') for (let y = 0; y < 280; y += 16) for (let x = 0; x < 320; x += 16) {
        ctx.fillStyle = ((x + y) / 16) % 2 ? '#b1bac0' : '#e8ecef';ctx.fillRect(x, y, 16, 16);
      }
      ctx.imageSmoothingEnabled = true;ctx.imageSmoothingQuality = 'low';
    }
    let comparisons = 0, maxDifference = 0, differingChannels = 0, worst = null;
    for (const [name, clip] of Object.entries(m.clips)) for (let frame = 0; frame < clip.frameCount; frame++) {
      const image = new Image();image.src = new URL(`../frames/${name}/${String(frame).padStart(4, '0')}.png`, location.href).href;await image.decode();
      for (const flip of [false, true]) for (const bg of ['dark', 'light', 'checker']) {
        background(a, bg);background(b, bg);
        api.drawFrame(a, atlas, name, 'side', frame, 160.25, 248.25, 1.25, flip);
        b.save();b.translate(160.25, 248.25);b.scale(flip ? -1.25 : 1.25, 1.25);b.drawImage(image, -m.anchor[0], -m.anchor[1]);b.restore();
        const aa = a.getImageData(0, 0, 320, 280).data, bb = b.getImageData(0, 0, 320, 280).data;
        let local = 0;
        for (let k = 0; k < aa.length; k++) { const d = Math.abs(aa[k] - bb[k]); if (d) differingChannels++;local = Math.max(local, d); }
        if (local > maxDifference) { maxDifference = local;worst = { clip: name, frame, flip, bg }; }
        comparisons++;
      }
    }
    return { comparisons, maxDifference, differingChannels, worst, scale: 1.25, anchor: [160.25, 248.25], backgrounds: ['dark', 'light', 'checker'], facings: ['left', 'mirrored right'] };
  });
  assert.equal(result.filtering.comparisons, 437 * 6);
  assert.ok(result.filtering.maxDifference <= 1, `Bilinear sheet/loose discrepancy: ${JSON.stringify(result.filtering)}`);
  // Pixel readback above needs file-origin access. The delivered page must also
  // open normally, without that testing-only browser flag.
  const normal = await chromium.launchPersistentContext(join(out, 'normal-file-profile'), {
    headless: true, viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true,
    args: ['--disable-gpu', `--disk-cache-dir=${join(scratch, 'normal-cache')}`],
  });
  try {
    const p = await normal.newPage();
    p.on('pageerror', (error) => errors.push(String(error)));
    p.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
    p.on('request', (request) => requests.push(request.url()));
    await p.goto(pathToFileURL(resolve(input)).href);
    await p.waitForFunction(() => window.__atlas2?.ready === true);
    result.normalFileOpen = await p.evaluate(() => ({ ready: window.__atlas2.ready, width: innerWidth,
      scrollWidth: document.documentElement.scrollWidth, sheetCount: Object.keys(window.__atlas2.atlas.images).length }));
    assert.equal(result.normalFileOpen.sheetCount, 17);
    assert.equal(result.normalFileOpen.width, 390);
    assert.equal(result.normalFileOpen.scrollWidth, 390);
    await p.screenshot({ path: join(out, 'phone-390-normal-file-open.png'), fullPage: true });
  } finally { await normal.close(); }
  assert.equal(errors.length, 0, JSON.stringify(errors));
  assert.ok(requests.every((url) => /^(file:|data:|about:)/.test(url)), 'Network request');
  result.errors = errors;
  result.networkRequests = requests.filter((url) => /^https?:/.test(url));
  result.localImageRequests = requests.filter((url) => url.endsWith('.png')).length;
  result.passed = true;
} catch (error) {
  result.passed = false;result.failure = String(error);result.errors = errors;
  throw error;
} finally {
  writeFileSync(join(out, 'browser-proof.json'), JSON.stringify(result, null, 2)+'\n');
  await context.close();
}
console.log(JSON.stringify({ passed: result.passed, views: result.views, filtering: result.filtering, networkRequests: result.networkRequests }));
