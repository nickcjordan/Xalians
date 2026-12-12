/** xalians-frame-atlas-v2. All public times are milliseconds. */
function expect(ok, message) {
  if (!ok) throw new Error(message);
}

const record = value => value && typeof value === 'object' && !Array.isArray(value);
const positive = value => Number.isFinite(value) && value > 0;
const integer = value => Number.isSafeInteger(value) && value > 0;
const pair = (value, test = Number.isFinite) => Array.isArray(value) && value.length === 2 && value.every(test);
const text = value => typeof value === 'string' && value.length > 0;
const identifier = value => text(value) && /^[\w-]+(?:\.[\w-]+)*$/.test(value);

export function validateManifest(m) {
  expect(m?.format === 'xalians-frame-atlas-v2', 'Unsupported atlas format');
  expect([m.species, m.profile, m.look, m.finish, m.assetVersion].every(text)
    && integer(m.scale) && positive(m.pixelsPerMeter), 'Invalid atlas metadata');
  expect(record(m.facings) && Object.keys(m.facings).length, 'Missing facings');
  for (const [name, f] of Object.entries(m.facings)) {
    expect(identifier(name) && pair(f?.cell, integer) && pair(f.origin) && text(f.faces)
      && [f.azimuthDeg, f.elevationDeg].every(Number.isFinite), 'Invalid facing ' + name);
  }
  expect(Array.isArray(m.sockets) && m.sockets.includes('ground') && m.sockets.every(identifier)
    && new Set(m.sockets).size === m.sockets.length, 'Invalid socket names');
  expect(Array.isArray(m.pages), 'Missing pages');
  for (const [i, page] of m.pages.entries()) {
    expect(identifier(page?.file) && /\.\d+\.(png|webp)$/.test(page.file) && pair(page.size, integer)
      && integer(page.bytes) && /^[a-f0-9]{64}$/.test(page.sha256), 'Invalid page ' + i);
  }
  expect(record(m.clips) && Object.keys(m.clips).length, 'Missing clips');
  for (const [name, c] of Object.entries(m.clips)) {
    if (['idle', 'guard', 'held', 'move'].includes(name)) expect(c?.loop === true, name + ' must loop');
    if (['hurt', 'evade', 'displaced', 'faint', 'act.light', 'act.heavy'].includes(name)) {
      expect(c?.loop === false, name + ' must be a one-shot');
    }
    expect(identifier(name) && typeof c?.loop === 'boolean' && positive(c.fps) && integer(c.frameCount)
      && positive(c.durationMs) && Math.abs(c.durationMs * c.fps / 1000 - c.frameCount) <= 1.000000001,
    'Invalid timing for ' + name);
    expect(Array.isArray(c.markers) && c.markers.every(e => text(e?.name) && Number.isFinite(e.timeMs)
      && e.timeMs >= 0 && e.timeMs < c.durationMs), 'Invalid markers for ' + name);
    const t = c.travel;
    expect(t === null || (record(t) && [t.distanceM, t.fromMs, t.toMs].every(Number.isFinite)
      && t.distanceM >= 0 && t.fromMs >= 0 && t.toMs > t.fromMs && t.toMs <= c.durationMs),
    'Invalid travel for ' + name);
    expect(record(c.facings) && Object.keys(c.facings).length === Object.keys(m.facings).length,
      'Invalid facings for ' + name);
    for (const [key, { cell }] of Object.entries(m.facings)) {
      const view = c.facings[key];
      const where = name + '/' + key;
      expect(Array.isArray(view?.frames) && view.frames.length === c.frameCount, 'Invalid frames for ' + where);
      for (const frame of view.frames) {
        expect(Array.isArray(frame) && frame.length === 7 && frame.every(Number.isSafeInteger),
          'Invalid frame in ' + where);
        const [page, x, y, w, h, dx, dy] = frame;
        if (page === -1 && frame.slice(1).every(v => v === 0)) continue;
        const [pw, ph] = m.pages[page]?.size ?? [];
        expect(Math.min(w, h) > 0 && Math.min(dx, dy) >= 0 && dx+w <= cell[0] && dy+h <= cell[1]
          && Math.min(x, y, pw-x-w, ph-y-h) >= 2, 'Invalid rectangle in ' + where);
      }
      expect(record(view.sockets) && Object.keys(view.sockets).length === m.sockets.length,
        'Invalid sockets for ' + where);
      for (const socket of m.sockets) {
        const track = view.sockets[socket];
        expect(Array.isArray(track) && track.length === c.frameCount && track.every(p => pair(p, n => Number.isSafeInteger(n * 10))
          && (socket !== 'ground' || p.every(n => n === 0))), 'Invalid ' + socket + ' in ' + where);
      }
    }
  }
  return m;
}

export function resolveClip(manifest, name, archetype) {
  const clips = manifest.clips;
  let key = name;
  if (!Object.hasOwn(clips, key)) {
    if (name === 'react') key = 'guard';
    else if (name === 'celebrate') key = 'idle';
    else if (/\.(start|loop|end)$/.test(name)) key = 'act.heavy';
    else if (name.startsWith('sig.') && archetype) key = archetype;
  }
  expect(Object.hasOwn(clips, key), 'Missing clip ' + key + ' for ' + name);
  const clip = clips[key];
  if (name === 'react' && key === 'guard') {
    const durationMs = Math.min(300, clip.durationMs);
    return { ...clip, name: key, durationMs, loop: false,
      frameCount: Math.min(clip.frameCount, Math.ceil(durationMs * clip.fps / 1000)),
      markers: clip.markers.filter(e => e.timeMs < durationMs) };
  }
  return { ...clip, name: key };
}

export function frameIndexAt(clip, elapsedMs) {
  const time = Math.max(0, elapsedMs);
  if (!clip.loop && time >= clip.durationMs) return clip.frameCount - 1;
  const local = clip.loop ? time % clip.durationMs : time;
  return Math.min(clip.frameCount - 1, Math.floor(local * clip.fps / 1000 + 1e-10));
}

export function markersBetween(clip, previousMs, currentMs) {
  expect(Number.isFinite(previousMs) && Number.isFinite(currentMs) && positive(clip.durationMs)
    && currentMs / clip.durationMs < Number.MAX_SAFE_INTEGER, 'Invalid marker interval');
  if (currentMs <= previousMs || currentMs < 0) return [];
  const events = [];
  for (const marker of clip.markers) {
    let cycle = clip.loop ? Math.max(0, Math.floor((previousMs - marker.timeMs) / clip.durationMs)) : 0;
    for (;;) {
      const atMs = cycle * clip.durationMs + marker.timeMs;
      if (atMs > currentMs) break;
      if (atMs > previousMs) events.push({ ...marker, atMs });
      if (!clip.loop) break;
      cycle++;
    }
  }
  return events.sort((a, b) => a.atMs - b.atMs);
}

function sample(m, name, facing, elapsedMs, archetype) {
  const clip = resolveClip(m, name, archetype);
  expect(Object.hasOwn(clip.facings, facing), 'Unknown facing ' + facing);
  return [clip.facings[facing], frameIndexAt(clip, elapsedMs)];
}

export function socketAt(m, name, facing, elapsedMs, socket, { flipX = false, scale = 1, archetype } = {}) {
  const [view, i] = sample(m, name, facing, elapsedMs, archetype);
  expect(Object.hasOwn(view.sockets, socket), 'Unknown socket ' + socket);
  const [x, y] = view.sockets[socket][i];
  return [x * (flipX ? -scale : scale) || 0, y * scale];
}

export function drawFrame(ctx, atlas, name, facing, elapsedMs, x, y, { scale = 1, flipX = false, archetype } = {}) {
  const [view, i] = sample(atlas.manifest, name, facing, elapsedMs, archetype);
  const frame = view.frames[i];
  const [page, sx, sy, w, h, dx, dy] = frame;
  if (page === -1) return frame;
  const image = atlas.images[page];
  expect(image, 'Page not loaded for ' + name + ': ' + page);
  const [ox, oy] = atlas.manifest.facings[facing].origin;
  ctx.save();
  try {
    ctx.translate(x, y);
    ctx.scale(flipX ? -scale : scale, scale);
    ctx.drawImage(image, sx, sy, w, h, dx - ox, dy - oy, w, h);
  } finally {
    ctx.restore();
  }
  return frame;
}

async function request(fetcher, url) {
  const response = await fetcher(url);
  expect(response.ok, 'Could not load ' + url + ' (' + response.status + ')');
  return response;
}

export async function loadAtlas(baseUrl, { scale, clips, fetch = globalThis.fetch,
  createImageBitmap = globalThis.createImageBitmap } = {}) {
  const base = String(baseUrl).replace(/\/?$/, '/');
  if (scale == null) {
    const profile = await (await request(fetch, base + 'profile.json')).json();
    expect(profile.format === 'xalians-sprite-profile-v1' && profile.scales?.every(integer)
      && profile.scales.length, 'Invalid profile');
    const target = globalThis.devicePixelRatio || 1;
    const sizes = [...profile.scales].sort((a, b) => a - b);
    scale = sizes.find(n => n >= target) ?? sizes.at(-1);
  }
  expect(integer(scale), 'Invalid scale');
  const folder = base + scale + 'x/';
  const manifest = validateManifest(await (await request(fetch, folder + 'atlas.json')).json());
  expect(manifest.scale === scale, 'Unexpected manifest scale');
  const atlas = { manifest, images: [], pending: new Map(), folder, fetch, createImageBitmap };
  await Promise.all((clips ?? Object.keys(manifest.clips)).map(name => loadClip(atlas, name)));
  return atlas;
}

export async function loadClip(atlas, name, archetype) {
  const clip = resolveClip(atlas.manifest, name, archetype);
  const pages = new Set(Object.values(clip.facings).flatMap(view => view.frames.map(f => f[0])));
  const { fetch, createImageBitmap } = atlas;
  async function load(index) {
    const page = atlas.manifest.pages[index];
    const response = await request(fetch, atlas.folder + page.file);
    const image = await createImageBitmap(await response.blob());
    if (image.width !== page.size[0] || image.height !== page.size[1]) {
      image.close?.();
      throw new Error('Wrong size: ' + page.file);
    }
    atlas.images[index] = image;
  }
  await Promise.all([...pages].map(index => {
    if (index < 0 || atlas.images[index]) return;
    if (!atlas.pending.has(index)) {
      atlas.pending.set(index, load(index).finally(() => atlas.pending.delete(index)));
    }
    return atlas.pending.get(index);
  }));
  return atlas;
}

export class AtlasPlayer {
  constructor(atlas, { base = 'idle', facing = Object.keys(atlas.manifest.facings)[0], flipX = false } = {}) {
    this.atlas = atlas;
    this.flipX = flipX;
    this.setFacing(facing);
    this.setBase(base);
  }

  setFacing(name) {
    expect(Object.hasOwn(this.atlas.manifest.facings, name), 'Unknown facing ' + name);
    this.facing = name;
  }

  setBase(name) {
    const clip = resolveClip(this.atlas.manifest, name);
    expect(clip.loop, 'Base must loop: ' + name);
    this.base = name;
    this.active = null;
    this.elapsedMs = 0;
    this.fresh = true;
  }

  get name() { return this.active?.name ?? this.base; }

  play(name, { onMarker, onEnd, archetype } = {}) {
    const clip = resolveClip(this.atlas.manifest, name, archetype);
    this.active = { name, clip, onMarker, onEnd, archetype, ended: false };
    this.elapsedMs = 0;
    this.fresh = true;
  }

  update(dtMs) {
    expect(Number.isFinite(dtMs) && dtMs >= 0, 'Invalid tick');
    const shot = this.active;
    if (shot?.ended) return [];
    const clip = shot?.clip ?? resolveClip(this.atlas.manifest, this.base);
    const end = this.elapsedMs + dtMs;
    const until = shot ? Math.min(end, clip.durationMs) : end;
    // Even a looping fallback such as celebrate plays just one cycle over the base.
    const fired = markersBetween(shot ? { ...clip, loop: false } : clip,
      this.fresh ? -1 : this.elapsedMs, until);
    this.fresh = false;
    this.elapsedMs = until;
    if (!shot) return fired;
    for (const marker of fired) shot.onMarker?.(marker);
    if (shot !== this.active || end < clip.durationMs) return fired;
    shot.ended = true;
    if (shot.name !== 'faint') this.setBase(this.base);
    shot.onEnd?.();
    if (this.active !== shot) fired.push(...this.update(end - until));
    return fired;
  }

  draw(ctx, x, y, opts = {}) {
    return drawFrame(ctx, this.atlas, this.name, this.facing, this.elapsedMs, x, y,
      { flipX: this.flipX, archetype: this.active?.archetype, ...opts });
  }
}
