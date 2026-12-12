// Exercise the built embed with a small DOM stand-in and the actual profile and track data.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const [, , product, embed = path.join(product, 'viewer-embed.js')] = process.argv;
const requests = [], decoded = [], arcs = [], loops = new Map(), observers = [];
let id = 0;
const read = url => JSON.parse(fs.readFileSync(path.join(product, url), 'utf8'));
class Element {
  dataset = {};
  style = { setProperty() {} };
  children = [];
  clientWidth = 1050;
  clientHeight = 590;
  offsetWidth = 40;
  setAttribute() {}
  addEventListener() {}
  removeEventListener() {}
  remove() {}
  append(el) { this.children.push(el); }
  replaceChildren(...elements) { this.children = elements; }
  prepend(el) { this.children.unshift(el); }
  contains() { return false; }
  querySelectorAll() {
    this.ui = {};
    return Array.from(this.innerHTML.matchAll(/data-ui="([^"]+)"/g), ([, key]) => {
      const el = this.ui[key] = new Element();
      el.dataset.ui = key;
      return el;
    });
  }
  getContext() {
    return new Proxy({ canvas: this, measureText: () => ({width: 50}),
      arc: (x, y) => arcs.push([x, y]) }, { get: (o, k) => o[k] ?? (() => {}) });
  }
}
const browser = {
  window: {devicePixelRatio: 1}, Option: class {},
  document: Object.assign(new Element(), {createElement: () => new Element()}),
  getComputedStyle: () => ({getPropertyValue: () => ''}),
  requestAnimationFrame(fn) { loops.set(++id, fn); return id; },
  cancelAnimationFrame(i) { loops.delete(i); },
  ResizeObserver: class { observe() {} disconnect() {} },
  IntersectionObserver: class {
    constructor(fn) { observers.push(value => fn([{isIntersecting:value}])); }
    observe() {} disconnect() {}
  },
  async fetch(url) {
    requests.push(url);
    return {ok: true, json: () => read(url), blob: () => url};
  },
  async createImageBitmap(url) {
    decoded.push(url);
    const [width, height] = read(path.join(path.dirname(url), 'atlas.json')).pages
      .find(p => p.file === path.basename(url)).size;
    return {width, height, close() {}};
  },
};
vm.runInNewContext(fs.readFileSync(embed, 'utf8'), browser);
const mount = options => browser.window.XaliansAtlasViewer.mount(new Element(),
  {atlasBase:'./atlas', controls:'minimal', clip:'displaced', ...options});
const first = await mount({fitScale:1});
assert(requests.includes('atlas/1x/atlas.json') && !requests.some(s => s.includes('/2x/')));
const count = decoded.length;
const second = await mount({fitScale:1});
assert(count > 0);
assert.equal(decoded.length, count);
observers[0](true);
observers[1](true);
assert.equal(loops.size, 2);
observers[0](false);
assert.equal(loops.size, 1);
observers[1](false);
assert.equal(loops.size, 0);
observers[0](true);
assert.equal(loops.size, 1);
const host = new Element();
const big = await browser.window.XaliansAtlasViewer.mount(host, {atlasBase:'./atlas', clip:'displaced'});
assert(requests.includes('atlas/2x/atlas.json'));
const ui = host.children[0].ui;
ui.sockets.checked = true;
for (const facing of ['side','three_quarter']) {
  big.setFacing(facing);
  for (const flip of [false, true]) {
    ui.flip.checked = flip;
    arcs.length = 0;
    ui.seek.value = 250;
    ui.seek.oninput();
    assert.equal(arcs.length, 7);
    assert(arcs.every(([x,y]) => x >= 4 && y >= 4 && x+4 <= ui.canvas.width && y+4 <= ui.canvas.height));
  }
}
const clips = read('atlas/2x/atlas.json').clips;
for (const [name, clip] of Object.entries(clips)) {
  await big.play(name);
  assert.equal(ui.seek.max, clip.durationMs);
  const markers = [...clip.markers].sort((a,b) => a.timeMs - b.timeMs);
  assert.deepEqual(ui.ticks.children.map(el => el.textContent), markers.map(m => m.name));
  markers.forEach((m, i) => assert(ui.ticks.children[i].title.endsWith(' ' + m.timeMs + ' ms')));
}
console.log('Checked viewer playback and timeline markers for', Object.keys(clips).length, 'clips');
await assert.rejects(mount({fitScale:'1'}), /fitScale/);
await assert.rejects(mount({fitScale:4}), /fitScale/);
first.destroy();
second.destroy();
big.destroy();
assert.equal(loops.size, 0);
console.log('PASS: numeric fitScale, largest default, shared bitmaps, suspend/resume, 4 socket overlays');

