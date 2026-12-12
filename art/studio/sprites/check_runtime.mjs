// Exercise the game reader on each sample, including mirroring around the ground socket.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { drawFrame, markersBetween, socketAt } from '../atlas/runtime/atlas-v2.mjs';

const root = process.argv[2];
const read = path => JSON.parse(readFileSync(join(root, path), 'utf8'));
const source = read('frames/frames.json');
const rows = read('source.json').rows;
const summary = [];
for (const scale of [1, 2]) {
  const manifest = read('atlas/' + scale + 'x/atlas.json');
  const atlas = { manifest, images: manifest.pages };
  let samples = 0, sockets = 0, events = 0, largestError = 0;
  for (const [name, clip] of Object.entries(manifest.clips)) {
    const row = rows.find(r => r.name === name);
    const markers = markersBetween(clip, -1, clip.durationMs - 0.00001);
    assert.deepEqual(markers.map(({ name, atMs }) => [name, atMs]),
      row.events.filter(e => e.timeMs < clip.durationMs).map(e => [e.name, e.timeMs]));
    events += markers.length;
    assert.equal(clip.travel?.distanceM ?? 0, row.travelMeters ?? 0);
    for (const [facing, view] of Object.entries(clip.facings)) {
      const { origin: [ox, oy], cell: [width] } = manifest.facings[facing];
      for (const flipX of [false, true]) {
        const x = flipX ? width - ox : ox;
        for (let i = 0; i < clip.frameCount; i++) {
          const ms = i * 1000 / clip.fps;
          const [page, sx, sy, w, h, dx, dy] = view.frames[i];
          let draws = 0;
          const ctx = {
            save() {}, restore() {},
            translate(a, b) { assert.deepEqual([a, b], [x, oy]); },
            scale(a, b) { assert.deepEqual([a, b], [flipX ? -1 : 1, 1]); },
            drawImage(image, ...args) {
              assert.equal(image, manifest.pages[page]);
              assert.deepEqual(args, [sx, sy, w, h, dx-ox, dy-oy, w, h]);
              draws++;
            }
          };
          drawFrame(ctx, atlas, name, facing, ms, x, oy, { flipX });
          assert.equal(draws, 1);
          samples++;
          for (const socket of manifest.sockets) {
            const [a, b] = socketAt(manifest, name, facing, ms, socket, { flipX });
            const [u, v] = source.clips[name].sockets[facing][socket][i]
              .map(n => n * scale / source.masterScale);
            const error = Math.max(Math.abs(x + a - (flipX ? width - u : u)), Math.abs(oy + b - v));
            largestError = Math.max(largestError, error);
            assert.ok(error <= 0.050001, [name, facing, ms, socket, error].join(' '));
            sockets++;
          }
        }
      }
    }
  }
  summary.push({ scale, samples, sockets, events, largestError });
}
console.log(JSON.stringify(summary, null, 2));
