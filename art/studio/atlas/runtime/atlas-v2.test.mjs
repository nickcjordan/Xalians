import { test } from 'node:test';
import assert from 'node:assert/strict';
import { AtlasPlayer, validateManifest, frameIndexAt, resolveClip, markersBetween,
  drawFrame, socketAt, loadAtlas, loadClip } from './atlas-v2.mjs';

function fake() {
  const m = { format: 'xalians-frame-atlas-v2', species: 'probe', assetVersion: '1.0.0',
    scale: 2, pixelsPerMeter: 800, profile: 'test', finish: 'standard', look: 'test',
    sockets: ['ground', 'head'], pages: [], clips: {},
    facings: { side: { cell: [20, 20], origin: [10, 18], faces: 'right', azimuthDeg: 90, elevationDeg: 5 } } };
  for (const name of ['idle', 'guard', 'act.light', 'act.heavy', 'faint']) {
    const page = m.pages.length;
    m.pages.push({ file: name + '.side.0.png', size: [12, 14], bytes: 765, sha256: 'a'.repeat(64) });
    const frames = Array.from({ length: 4 }, (_, i) => [page, 2, 2, 8, 10, i + 1, 7]);
    const sockets = { head: frames.map((_, i) => [i, -9.5]), ground: frames.map(() => [0, 0]) };
    m.clips[name] = { loop: ['idle', 'guard'].includes(name), durationMs: 400, fps: 10, frameCount: 4,
      travel: null, markers: [{ timeMs: 0, name: 'open' }, { timeMs: 300, name: 'close' }],
      facings: { side: { frames, sockets } } };
  }
  return m;
}

test('reject bad page references, paths, tracks and timing', () => {
  const m = validateManifest(fake());
  for (const mutate of [
    a => a.pages[0].file = '../bad.png',
    a => a.clips.faint.loop = true,
    a => a.clips.faint.facings.side.sockets.head[0][0] = .015,
    a => a.clips.idle.facings.side.frames[1][0] = 999,
    a => a.clips.idle.facings.side.sockets.head.pop(),
    a => a.clips.idle.markers[1].timeMs = 400,
    a => a.clips.idle.durationMs = 900,
    a => a.facings.side.origin = null,
  ]) {
    const a = structuredClone(m);
    mutate(a);
    assert.throws(() => validateManifest(a));
  }
});

test('frame timing honors the declared period after decimation', () => {
  const { idle, faint } = fake().clips;
  assert.deepEqual([-2, 99, 100, 399, 400, 1200].map(t => frameIndexAt(idle, t)), [0, 0, 1, 3, 0, 0]);
  assert.equal(frameIndexAt(faint, 800), 3);
  assert.equal(frameIndexAt({ ...idle, durationMs: 375 }, 375), 0);
  assert.equal(frameIndexAt({ ...idle, durationMs: 450 }, 420), 3);
  assert.equal(frameIndexAt({ ...idle, fps: 24 }, 1000/24), 1);
});

test('markers use (previous, current], sorted through every wrap and long ticks', () => {
  const { idle, faint } = fake().clips;
  assert.deepEqual(markersBetween(idle, 299, 1200).map(e => e.atMs), [300, 400, 700, 800, 1100, 1200]);
  assert.equal(markersBetween(idle, -1, 40000).length, 201);
  assert.deepEqual(markersBetween(faint, 0, 5000).map(e => e.name), ['close']);
  assert.deepEqual(markersBetween(idle, 400, 400), []);
  assert.throws(() => markersBetween(idle, NaN, 400), /interval/);
});

test('fallbacks limit react, require an explicit signature archetype and never mask missing required clips', () => {
  const m = fake();
  const react = resolveClip(m, 'react');
  assert.deepEqual([react.name, react.durationMs, react.loop, react.markers.length], ['guard', 300, false, 1]);
  assert.equal(frameIndexAt(react, 301), 2);
  assert.equal(resolveClip(m, 'celebrate').name, 'idle');
  for (const suffix of ['start', 'loop', 'end']) {
    assert.equal(resolveClip(m, 'spray.' + suffix).name, 'act.heavy');
  }
  assert.equal(resolveClip(m, 'sig.flash', 'act.light').name, 'act.light');
  assert.throws(() => resolveClip(m, 'sig.flash'), /Missing/);
  assert.throws(() => resolveClip(m, 'move'), /move/);
});

test('trim and sockets use the same flipped origin, empty frames skip painting', () => {
  const m = fake();
  const opts = { flipX: true, scale: 2 };
  assert.deepEqual(socketAt(m, 'idle', 'side', 200, 'head', opts), [-4, -19]);
  assert.deepEqual(socketAt(m, 'idle', 'side', 200, 'ground', opts), [0, 0]);
  const calls = [];
  const ctx = Object.fromEntries(['save', 'translate', 'scale', 'drawImage', 'restore']
    .map(key => [key, (...args) => calls.push([key, ...args])]));
  drawFrame(ctx, { manifest: m, images: ['sheet'] }, 'idle', 'side', 200, 45, 79, opts);
  assert.deepEqual(calls, [['save'], ['translate', 45, 79], ['scale', -2, 2],
    ['drawImage', 'sheet', 2, 2, 8, 10, -7, -11, 8, 10], ['restore']]);
  m.clips.idle.facings.side.frames[0] = [-1, 0, 0, 0, 0, 0, 0];
  drawFrame(null, { manifest: m }, 'idle', 'side', 0, 0, 0);
});

test('player includes time zero exactly once, carries overshoot to base and holds faint', () => {
  const p = new AtlasPlayer({ manifest: fake() });
  assert.equal(p.update(0).length, 1);
  assert.equal(p.update(0).length, 0);
  assert.throws(() => p.setBase('faint'));
  assert.throws(() => p.setFacing('absent'));
  p.setBase('guard');
  const calls = [];
  p.play('act.light', { onMarker: e => calls.push(e.name), onEnd: () => calls.push('end') });
  assert.deepEqual(p.update(750).map(e => e.name), ['open', 'close', 'open', 'close']);
  assert.deepEqual(calls, ['open', 'close', 'end']);
  assert.deepEqual([p.name, p.elapsedMs], ['guard', 350]);
  p.play('react');
  p.update(300);
  assert.equal(p.name, 'guard');
  p.play('faint', { onEnd: () => calls.push('down') });
  p.update(800);
  assert.deepEqual(p.update(900), []);
  assert.deepEqual([p.name, p.elapsedMs], ['faint', 400]);
  assert.equal(calls.filter(x => x === 'down').length, 1);
  p.setBase('idle');
  assert.equal(p.name, 'idle');
});

test('profile selection, lazy page coalescing and failed load retry', async () => {
  const requests = [];
  let fail = true;
  const fetch = async url => {
    requests.push(url);
    if (fail && url.includes('guard')) { fail = false; return { ok: false, status: 404 }; }
    return { ok: true, json: async () => url.endsWith('profile.json')
      ? { format: 'xalians-sprite-profile-v1', scales: [2] } : fake(), blob: async () => url };
  };
  const createImageBitmap = async () => ({ width: 12, height: 14 });
  const atlas = await loadAtlas('data/', { clips: ['idle'], fetch, createImageBitmap });
  assert.deepEqual(requests, ['data/profile.json', 'data/2x/atlas.json', 'data/2x/idle.side.0.png']);
  await assert.rejects(loadClip(atlas, 'react'), /404/);
  await Promise.all([loadClip(atlas, 'react'), loadClip(atlas, 'guard')]);
  assert.equal(requests.length, 5);
  assert.equal((await loadAtlas('data', { scale: 2, fetch, createImageBitmap })).images.length, 5);
});
