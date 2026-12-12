import { AtlasPlayer, drawFrame, frameIndexAt, markersBetween, socketAt, loadAtlas, loadClip } from '../runtime/atlas-v2.mjs';

// Keep one compressed response per URL while the review page uses this profile.
// Decoded sheets live only as long as a visible selection needs them.
const libraries = new Map();
function libraryFor(base) {
  if (libraries.has(base)) return libraries.get(base);
  const requests = new Map();
  const bitmaps = new Map();
  const leases = new Map();
  const library = {
    users: 0,
    fetch(url) {
      if (!requests.has(url)) {
        const pending = fetch(url).then(async response => {
          if (!response.ok) throw new Error('Cannot load ' + url + ' (' + response.status + ')');
          const method = url.endsWith('.json') ? 'json' : 'blob';
          const value = await response[method]();
          return { ok: true, [method]: async () => value };
        }).catch(error => {
          requests.delete(url);
          throw error;
        });
        requests.set(url, pending);
      }
      return requests.get(url);
    },
    async createImageBitmap(blob) {
      if (!bitmaps.has(blob)) {
        bitmaps.set(blob, globalThis.createImageBitmap(blob).catch(error => {
          bitmaps.delete(blob);
          throw error;
        }));
      }
      const image = await bitmaps.get(blob);
      const entry = leases.get(image) ?? { blob, count: 0 };
      entry.count++;
      leases.set(image, entry);
      return image;
    },
    release(image) {
      const entry = leases.get(image);
      if (entry && --entry.count === 0) {
        bitmaps.delete(entry.blob);
        leases.delete(image);
        image.close();
      }
    },
    async discard(atlas) {
      // A sibling request may finish after a failed load or a destroyed mount.
      if (atlas.pending.size) await Promise.allSettled([...atlas.pending.values()]);
      atlas.images.forEach(library.release);
      atlas.images.length = 0;
    },
    leave() {
      if (--library.users === 0) {
        requests.clear();
        libraries.delete(base);
      }
    },
  };
  libraries.set(base, library);
  return library;
}

function glow(ctx, x, y, radiusX, radiusY, color, opacity, additive = false) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(radiusX, radiusY);
  if (additive) ctx.globalCompositeOperation = 'lighter';
  const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
  gradient.addColorStop(0, color);
  gradient.addColorStop(.25, color);
  gradient.addColorStop(1, 'transparent');
  ctx.globalAlpha = opacity;
  ctx.fillStyle = gradient;
  ctx.fillRect(-1, -1, 2, 2);
  ctx.restore();
}

const markup = `
  <header>
    <div class="av-title"><span class="av-glyph" aria-hidden="true"></span>
      <div><strong data-ui="title"></strong><small data-ui="details"></small></div>
    </div>
    <div class="av-tabs"><button data-ui="clip">Clip</button><button data-ui="stage">Stage</button></div>
  </header>
  <div class="av-tools">
    <label><span data-ui="selector">Clip</span><select data-ui="name"></select></label>
    <label>Facing<select data-ui="facing"></select></label>
    <label>Scale<select data-ui="scale"></select></label>
    <label>Background<select data-ui="background"></select></label>
    <label class="av-toggle"><input data-ui="flip" type="checkbox">Flip X</label>
  </div>
  <div class="av-scroll" data-ui="scroll">
    <canvas data-ui="canvas" aria-label="Animation preview"></canvas>
    <output data-ui="flash"></output>
  </div>
  <div class="av-inspect">
    <span data-ui="state"></span>
    <div class="av-options">
      <label data-ui="shadowLabel"><input data-ui="shadow" type="checkbox" checked>Shadow</label>
      <label data-ui="eventLabel"><input data-ui="event" type="checkbox" checked>Event flash</label>
      <label><input data-ui="origin" type="checkbox">Origin</label>
      <label><input data-ui="boxes" type="checkbox">Cell &amp; trim</label>
      <label><input data-ui="sockets" type="checkbox">Sockets</label>
    </div>
  </div>
  <div class="av-caption" data-ui="caption"></div>
  <div class="av-transport">
    <div data-ui="actions" class="av-actions"></div>
    <div class="av-track">
      <div data-ui="ticks"></div>
      <input type="range" min="0" step="any" value="0" aria-label="Clip time" data-ui="seek">
    </div>
    <div class="av-controls">
      <button data-ui="play"></button>
      <button data-ui="prev" title="Previous frame" aria-label="Previous frame">&#9666;|</button>
      <button data-ui="next" title="Next frame" aria-label="Next frame">|&#9656;</button>
      <select data-ui="speed" aria-label="Speed"></select>
      <output data-ui="readout"></output>
    </div>
  </div>
  <div class="av-error" data-ui="error" role="alert"></div>
`;

function choices(select, entries, selected) {
  select.replaceChildren(...entries.map(([value, label]) => new Option(label, value)));
  select.value = selected;
}

function drawGuides(ctx, ui, m, name, time, frame, x, y, zoom, dpr, palette) {
  const facing = ui.facing.value;
  const { cell: [w, h], origin: [ox, oy] } = m.facings[facing];
  const flipX = ui.flip.checked;
  const dx = flipX ? -zoom : zoom;
  const [, , , tw, th, tx, ty] = frame;
  const { blue, amber, ink, paper } = palette;
  ctx.save();
  ctx.scale(dpr, dpr);
  x /= dpr;
  y /= dpr;
  const width = ctx.canvas.width / dpr;
  const height = ctx.canvas.height / dpr;
  ctx.font = 'bold 12px system-ui';
  ctx.lineWidth = 1.5;
  function line(x1, y1, x2, y2, color) {
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
  }
  if (ui.boxes.checked) {
    ctx.strokeStyle = blue;
    ctx.strokeRect(x-ox*dx/dpr, y-oy*zoom/dpr, w*dx/dpr, h*zoom/dpr);
    ctx.strokeStyle = amber;
    ctx.setLineDash([5, 4]);
    if (tw) ctx.strokeRect(x+(tx-ox)*dx/dpr, y+(ty-oy)*zoom/dpr, tw*dx/dpr, th*zoom/dpr);
    ctx.setLineDash([]);
  }
  if (ui.origin.checked) {
    for (const color of [ink, amber]) {
      ctx.lineWidth = color === ink ? 4 : 2;
      line(x-14, y, x+14, y, color);
      line(x, y-14, x, y+14, color);
    }
  }
  if (ui.sockets.checked) {
    const points = m.sockets.map(key => {
      const [a, b] = socketAt(m, name, facing, time, key, { scale: zoom/dpr, flipX });
      return { key, px: x+a, py: y+b };
    });
    // Separate labels vertically in two gutters, even when tracks coincide.
    for (const right of [false, true]) {
      const group = points.filter(p => {
        const otherEye = points.find(q => q.key !== p.key && /^eye_[lr]$/.test(q.key));
        if (/^eye_[lr]$/.test(p.key) && otherEye) return (p.px > otherEye.px) === right;
        return (p.px >= x) === right;
      }).sort((a, b) => a.py-b.py);
      let last = -10;
      group.forEach(({ key, px, py }, i) => {
        const size = ctx.measureText(key).width + 14;
        const gap = w*zoom/dpr/2 + 24;
        const cx = right ? Math.min(width-size-13, x+gap) : Math.max(13, x-gap-size);
        const cy = Math.min(height-16-(group.length-i-1)*23, Math.max(last+23, py));
        last = cy;
        ctx.lineWidth = 2.5;
        line(px, py, right ? cx : cx+size, cy, ink);
        ctx.lineWidth = 1;
        line(px, py, right ? cx : cx+size, cy, blue);
        ctx.fillStyle = ink;
        ctx.fillRect(cx, cy-10, size, 20);
        ctx.fillStyle = paper;
        ctx.fillText(key, cx+7, cy+4);
      });
    }
    for (const { px, py } of points) {
      ctx.beginPath();
      ctx.arc(px, py, 4, 0, Math.PI*2);
      ctx.fillStyle = amber;
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = ink;
      ctx.stroke();
    }
  }
  ctx.restore();
}

export async function mount(element, options = {}) {
  const { atlasBase, scale, fitScale, mode: initialMode = 'clip', controls = 'full', autoplay = true,
    background = 'arena', flipX = false, speed: initialSpeed = 1 } = options;
  expectRelative(atlasBase);
  if (!['clip', 'stage'].includes(initialMode) || !['full', 'minimal', 'none'].includes(controls)
    || !Number.isFinite(initialSpeed) || initialSpeed <= 0) throw new Error('Invalid viewer options');
  const base = atlasBase.replace(/^(\.\/)+(?=.)/, '').replace(/\/?$/, '/');
  expectRelative(base);
  const library = libraryFor(base);
  library.users++;
  const root = document.createElement('section');
  root.className = 'xav';
  root.dataset.controls = controls;
  root.tabIndex = 0;
  root.innerHTML = markup;
  element.replaceChildren(root);
  const ui = Object.fromEntries([...root.querySelectorAll('[data-ui]')].map(el => [el.dataset.ui, el]));
  const ctx = ui.canvas.getContext('2d');
  let atlas, player, m, names, loops, mode = 'clip', playing = true, time = 0;
  let last, raf, serial = 0, busy = false, closed = false, flashUntil = 0;
  let tickClip, lastLayout, selected, resolutionMode, burst;
  let sequence, visible = false, headroom;
  const isStage = () => mode === 'stage';
  const current = () => isStage() ? player.name : ui.name.value;
  const elapsed = () => isStage() ? player.elapsedMs : time;
  const speed = () => Number(ui.speed.value);
  const info = (value) => { ui.error.textContent = value; };
  const entries = values => values.map(n => [n, n.replaceAll('_', ' ')]);
  const palette = {};
  function refreshColors() {
    const styles = getComputedStyle(root);
    for (const key of ['blue', 'amber', 'ink', 'paper', 'floor', 'shade']) {
      palette[key] = styles.getPropertyValue('--av-' + key).trim();
    }
  }
  function pause(value) {
    playing = !value;
    ui.play.textContent = playing ? 'Ⅱ  Pause' : '▶  Play';
    last = undefined;
  }
  function flash(markers) {
    if (!markers.length) return;
    const emit = markers.findLast(e => e.name === 'emit');
    const effect = isStage() && ui.event.checked && emit && m.sockets.includes('emitter');
    if (effect) burst = { start: performance.now(), clip: current(), time: emit.timeMs };
    ui.flash.textContent = markers.filter(e => !effect || e.name !== 'emit').map(e => e.name).join(' · ');
    flashUntil = performance.now() + 360;
  }
  function timeline(clip) {
    if (tickClip === clip) return;
    tickClip = clip;
    ui.seek.max = clip.durationMs;
    ui.ticks.replaceChildren();
    const ends = [];
    const width = ui.ticks.clientWidth;
    for (const marker of [...clip.markers].sort((a, b) => a.timeMs-b.timeMs)) {
      const tick = document.createElement('span');
      tick.textContent = marker.name;
      tick.title = marker.name + ' · ' + marker.timeMs + ' ms';
      ui.ticks.append(tick);
      const offset = marker.timeMs / clip.durationMs * width;
      const left = Math.max(0, Math.min(width-tick.offsetWidth, offset - tick.offsetWidth/2));
      let row = ends.findIndex(end => end+6 <= left);
      if (row < 0) row = ends.length;
      ends[row] = left + tick.offsetWidth;
      tick.style.left = left + 'px';
      tick.style.bottom = (row*17 + 9) + 'px';
      tick.style.setProperty('--tick', (offset-left) + 'px');
      tick.style.setProperty('--stem', (row*17 + 8) + 'px');
    }
    ui.ticks.style.height = Math.max(1, ends.length)*17 + 9 + 'px';
  }
  function paint() {
    if (!player || busy || closed) return;
    const name = current();
    const c = m.clips[name];
    const facing = ui.facing.value;
    const { cell: [w, h], origin: [ox, oy] } = m.facings[facing];
    const dpr = window.devicePixelRatio || 1;
    const fit = ui.scale.value === 'fit';
    const width = Math.round(ui.scroll.clientWidth * dpr);
    // A socket may sit above the artwork. Use one fixed ceiling per facing so
    // switching clips cannot move the floor. Leave the game cell untouched.
    const top = ui.sockets.checked ? headroom[facing] : 0;
    const viewHeight = h + top;
    const minHeight = fit ? '' : Math.ceil(viewHeight/dpr + 32) + 'px';
    if (ui.scroll.style.minHeight !== minHeight) ui.scroll.style.minHeight = minHeight;
    const height = Math.round(ui.scroll.clientHeight * dpr);
    if (!width || !height) return;
    const cw = fit ? width : Math.max(width, w + Math.round(32*dpr));
    const ch = fit ? height : Math.max(height, viewHeight + Math.round(32*dpr));
    const layout = [cw, ch, width, height, dpr].join('/');
    if (layout !== lastLayout) {
      lastLayout = layout;
      ui.canvas.width = cw;
      ui.canvas.height = ch;
      ui.canvas.style.width = cw/dpr + 'px';
      ui.canvas.style.height = ch/dpr + 'px';
      ui.scroll.scrollLeft = (cw-width)/dpr/2;
      ui.scroll.scrollTop = (ch-height)/dpr/2;
      tickClip = null;
      refreshColors();
    }
    const zoom = fit ? Math.max(.01, Math.min((cw-32*dpr)/w, (ch-32*dpr)/viewHeight,
      isStage() ? dpr/m.scale : Infinity)) : 1;
    const flipX = ui.flip.checked;
    const x = Math.round((cw-w*zoom)/2) + (flipX ? w-ox : ox)*zoom;
    const y = Math.round((ch-viewHeight*zoom)/2) + (oy+top)*zoom;
    ctx.clearRect(0, 0, cw, ch);
    ctx.imageSmoothingEnabled = zoom !== 1;
    if (isStage()) {
      ctx.fillStyle = palette.floor;
      ctx.fillRect(0, Math.round(y), cw, dpr);
      const trim = c.facings[facing].frames[frameIndexAt(c, elapsed())];
      if (ui.shadow.checked && trim[3]) {
        const radius = trim[3]*zoom/2;
        glow(ctx, x, y, radius, radius*.12, palette.shade, .58);
      }
    }
    player.flipX = flipX;
    const frame = isStage() ? player.draw(ctx, x, y, { scale: zoom })
      : drawFrame(ctx, atlas, name, facing, time, x, y, { flipX, scale: zoom });
    if (!ui.event.checked || burst?.clip !== name) burst = null;
    if (burst) {
      const age = (performance.now() - burst.start) / 250;
      if (age < 1) {
        const [ex, ey] = socketAt(m, name, facing, burst.time, 'emitter', { flipX, scale: zoom });
        const radius = Math.min(w, h)*zoom*(.12 + .1*age);
        glow(ctx, x+ex, y+ey, radius, radius, palette.amber, 1-age, true);
        glow(ctx, x+ex, y+ey, radius*.48, radius*.48, palette.paper, 1-age, true);
      } else burst = null;
    }
    drawGuides(ctx, ui, m, name, elapsed(), frame, x, y, zoom, dpr, palette);
    const ms = c.loop ? elapsed() % c.durationMs : Math.min(c.durationMs, elapsed());
    if (controls !== 'full') {
      if (controls === 'minimal') {
        ui.caption.textContent = name + '  ·  Frame ' + (frameIndexAt(c, ms)+1) + '  ·  ' + Math.round(ms) + ' ms';
      }
      return;
    }
    timeline(c);
    ui.seek.value = ms;
    ui.readout.textContent = 'Frame ' + (frameIndexAt(c, ms)+1) + ' / ' + c.frameCount
      + '   ·   ' + Math.round(ms) + ' / ' + Math.round(c.durationMs) + ' ms';
    ui.state.textContent = name + '   /   ' + (c.loop ? 'Loop' : 'One-shot') + '   /   ' + c.fps + ' fps';
    ui.details.textContent = m.profile + '   /   ' + m.scale + 'x atlas, shown at ' + Math.round(zoom*100) + '%';
    for (const button of ui.actions.children) {
      button.setAttribute('aria-pressed', button === ui.all ? !!sequence : button.textContent === name);
    }
  }

  async function change(action) {
    if (closed) return;
    const ticket = ++serial;
    const focused = root.contains(document.activeElement);
    busy = true;
    root.inert = true;
    root.setAttribute('aria-busy', 'true');
    info('');
    burst = null;
    ui.flash.textContent = '';
    try {
      await action(() => ticket === serial && !closed);
      if (ticket !== serial || closed) return;
      busy = false;
      root.inert = false;
      if (focused) root.focus({ preventScroll: true });
      releaseUnused();
      last = undefined;
      root.setAttribute('aria-busy', 'false');
      paint();
    } catch (error) {
      if (atlas?.pending.size) await Promise.allSettled([...atlas.pending.values()]);
      if (ticket !== serial || closed) return;
      root.setAttribute('aria-busy', 'false');
      info(error.message);
      pause(true);
      sequence = null;
      root.inert = false;
      if (!player) throw error;
      ui.name.value = selected;
      ui.scale.value = resolutionMode;
      releaseUnused();
      busy = false;
      paint();
    }
  }
  function releaseUnused() {
    const keep = new Set();
    for (const name of new Set([selected, current()])) {
      for (const view of Object.values(m.clips[name].facings)) {
        for (const frame of view.frames) keep.add(frame[0]);
      }
    }
    atlas.images.forEach((image, i) => {
      if (keep.has(i)) return;
      library.release(image);
      delete atlas.images[i];
    });
  }
  function activate(name, stage) {
    sequence = null;
    selected = name;
    mode = stage ? 'stage' : 'clip';
    ui.clip.setAttribute('aria-pressed', !stage);
    ui.stage.setAttribute('aria-pressed', stage);
    ui.selector.textContent = stage ? 'Base' : 'Clip';
    choices(ui.name, entries(stage ? loops : names), name);
    ui.actions.hidden = !stage;
    ui.shadowLabel.hidden = ui.eventLabel.hidden = !stage;
    if (stage) player.setBase(name);
    time = 0;
    pause(false);
    flash(markersBetween(m.clips[name], -1, 0));
  }
  function selectClip(name, stage = isStage()) {
    return change(async valid => {
      await loadClip(atlas, name);
      if (valid()) activate(name, stage);
    });
  }
  function trigger(name, automatic = false) {
    if (!automatic) sequence = null;
    return change(async valid => {
      await loadClip(atlas, name);
      if (!valid()) return;
      player.play(name);
      pause(false);
    });
  }
  async function playAll() {
    const base = loops.includes('idle') ? 'idle' : loops[0];
    if (sequence) return selectClip(base, true);
    await selectClip(base, true);
    if (closed || ui.error.textContent) return;
    sequence = { names: names.filter(n => !m.clips[n].loop), gap: 0 };
  }
  function advanceSequence(dt) {
    if (!sequence || busy) return;
    if (player.active && !player.active.ended) return;
    if (player.active) {
      // Only automatic review releases faint after its final pose.
      sequence.hold = (sequence.hold ?? 0) + dt;
      if (sequence.hold < 400) return;
      player.setBase(selected);
      sequence.hold = 0;
      releaseUnused();
    }
    sequence.gap += dt;
    if (sequence.gap < 600) return;
    sequence.gap = 0;
    const next = sequence.names.shift();
    if (next) trigger(next, true);
    else sequence = null;
  }
  async function resolution() {
    const target = ui.scale.value === 'fit' ? (fitScale ?? Math.max(...profile.scales)) : Number(ui.scale.value);
    await change(async valid => {
      const next = await loadAtlas(base, { scale: target, clips: [],
        fetch: library.fetch, createImageBitmap: library.createImageBitmap });
      const manifest = next.manifest;
      const list = Object.keys(manifest.clips);
      const bases = list.filter(n => manifest.clips[n].loop);
      const start = bases.includes('idle') ? 'idle' : bases[0];
      const first = options.clip ?? start ?? list[0];
      const stage = player ? isStage() : initialMode === 'stage';
      if (stage && !start) throw new Error('Stage requires a loop');
      if (!player && !list.includes(first)) throw new Error('Unknown clip ' + first);
      const name = selected ?? (stage && !bases.includes(first) ? start : first);
      const shot = player ? (stage && player.active ? player.name : null) : (name === first ? null : first);
      const facings = Object.keys(manifest.facings);
      const facing = ui.facing.value || options.facing || facings[0];
      if (!facings.includes(facing)) throw new Error('Unknown facing ' + facing);
      try {
        await loadClip(next, name);
        if (shot) await loadClip(next, shot);
      } catch (error) {
        await library.discard(next);
        throw error;
      }
      if (!valid()) { await library.discard(next); return; }
      if (atlas) library.discard(atlas);
      atlas = next;
      resolutionMode = ui.scale.value;
      m = manifest;
      headroom = Object.fromEntries(facings.map(view => {
        let high = 0;
        for (const clip of Object.values(m.clips)) {
          for (const track of Object.values(clip.facings[view].sockets ?? {})) {
            for (const [, y] of track) high = Math.max(high, -y);
          }
        }
        return [view, Math.max(0, Math.ceil(high - m.facings[view].origin[1]))];
      }));
      names = list;
      loops = bases;
      ui.stage.disabled = !start;
      choices(ui.facing, entries(facings), facing);
      const previous = player;
      player = start ? new AtlasPlayer(atlas, { base: isStage() ? name : start, facing: ui.facing.value }) : {};
      if (isStage()) {
        if (previous.active) {
          player.play(previous.name);
          player.active.ended = previous.active.ended;
        }
        player.elapsedMs = previous.elapsedMs;
        player.fresh = previous.fresh;
      }
      ui.title.textContent = m.species;
      ui.actions.replaceChildren(...names.filter(n => !m.clips[n].loop).map(n => {
        const button = document.createElement('button');
        button.textContent = n;
        button.onclick = () => trigger(n);
        return button;
      }));
      ui.all = document.createElement('button');
      ui.all.textContent = 'Play all';
      ui.all.onclick = playAll;
      ui.actions.prepend(ui.all);
      if (!previous) {
        activate(name, stage);
        if (shot) player.play(shot);
        pause(!autoplay);
      }
    });
  }
  function seek(ms) {
    if (busy) return;
    pause(true);
    const clip = m.clips[current()];
    const t = Math.max(0, Math.min(ms, clip.durationMs - .000001));
    if (isStage()) {
      player.elapsedMs = t;
      player.fresh = false;
      if (player.active) player.active.ended = false;
    } else time = t;
    ui.flash.textContent = '';
    burst = null;
    paint();
  }
  function step(direction) {
    if (busy) return;
    const c = m.clips[current()];
    const index = (frameIndexAt(c, elapsed()) + c.frameCount + direction) % c.frameCount;
    seek(index * 1000/c.fps);
  }
  function keydown(e) {
    if (busy || e.altKey || e.metaKey || e.ctrlKey || e.target.tagName === 'SELECT') return;
    if (e.key === ' ') pause(playing);
    else if (['ArrowLeft', 'ArrowRight'].includes(e.key)) step(e.key === 'ArrowLeft' ? -1 : 1);
    else if (['ArrowUp', 'ArrowDown'].includes(e.key)) {
      const list = isStage() ? loops : names;
      selectClip(list[(list.indexOf(ui.name.value) + list.length + (e.key === 'ArrowUp' ? -1 : 1)) % list.length]);
    } else return;
    e.preventDefault();
  }
  function tick(now) {
    if (closed || !visible || document.hidden) return;
    if (now > flashUntil && ui.flash.textContent) ui.flash.textContent = '';
    if (playing && !busy) {
      const dt = (now - (last ?? now)) * speed();
      if (isStage()) {
        const before = player.name;
        flash(player.update(dt));
        if (before !== player.name) releaseUnused();
        advanceSequence(dt);
      }
      else {
        const c = m.clips[current()];
        const period = c.durationMs + (c.loop ? 0 : 400);
        const markers = markersBetween({ ...c, loop: true, durationMs: period }, time, time + dt);
        flash(markers);
        time = (time + dt) % period;
      }
      paint();
    } else if (burst && !busy) paint();
    last = now;
    raf = requestAnimationFrame(tick);
  }
  function visibility() {
    cancelAnimationFrame(raf);
    last = undefined;
    if (!closed && visible && !document.hidden) raf = requestAnimationFrame(tick);
  }
  let profile;
  try {
    profile = await (await library.fetch(base + 'profile.json')).json();
    if (profile.format !== 'xalians-sprite-profile-v1' || !Array.isArray(profile.scales)
      || !profile.scales.length || !profile.scales.every(s => Number.isSafeInteger(s) && s > 0)) {
      throw new Error('Invalid sprite profile');
    }
    if (fitScale !== undefined && !profile.scales.includes(fitScale)) {
      throw new Error('fitScale must be a number from the profile scales');
    }
    choices(ui.background, [['arena', 'Dark arena'], ['gray', 'Mid gray'], ['light', 'Light'], ['check', 'Checker']], background);
    if (!ui.background.value) throw new Error('Unknown background ' + background);
    ui.scroll.dataset.bg = background;
    ui.flip.checked = flipX;
    const speeds = [...new Set([.25, .5, 1, initialSpeed])].sort((a, b) => a-b);
    choices(ui.speed, speeds.map(n => [n, n + '×']), initialSpeed);
    const sizes = [...profile.scales].sort((a, b) => a-b);
    const gameScale = sizes.find(n => n >= window.devicePixelRatio) ?? sizes.at(-1);
    choices(ui.scale, [['fit', 'Fit'], ...sizes.map(s => [s, s + 'x'])],
      scale ?? (initialMode === 'stage' ? gameScale : 'fit'));
    if (!ui.scale.value) throw new Error('Scale not in profile');
    await resolution();
  } catch (error) {
    if (atlas) await library.discard(atlas);
    library.leave();
    root.textContent = error.message;
    throw error;
  }
  ui.background.onchange = () => { ui.scroll.dataset.bg = ui.background.value; };
  ui.play.onclick = () => pause(playing);
  ui.prev.onclick = () => step(-1);
  ui.next.onclick = () => step(1);
  ui.seek.oninput = () => seek(Number(ui.seek.value));
  ui.name.onchange = () => selectClip(ui.name.value);
  ui.clip.onclick = () => selectClip(ui.name.value, false);
  ui.stage.onclick = () => selectClip(loops.includes('idle') ? 'idle' : loops[0], true);
  ui.facing.onchange = () => { player?.setFacing?.(ui.facing.value); paint(); };
  ui.scale.onchange = resolution;
  for (const control of [ui.flip, ui.sockets, ui.origin, ui.boxes, ui.shadow, ui.event]) control.onchange = paint;
  if (controls === 'minimal') ui.canvas.onclick = () => pause(playing);
  // Changing native scale can alter the viewport's minimum height.
  const observer = new ResizeObserver(() => requestAnimationFrame(paint));
  observer.observe(ui.scroll);
  root.addEventListener('keydown', keydown);
  root.addEventListener('pointerdown', e => {
    if (e.target === ui.canvas) root.focus({ preventScroll: true });
  });
  const intersection = new IntersectionObserver(entries => {
    visible = entries.at(-1).isIntersecting;
    visibility();
  });
  intersection.observe(root);
  document.addEventListener('visibilitychange', visibility);
  return {
    play(name) {
      if (!names.includes(name)) throw new Error('Unknown clip ' + name);
      return isStage() && !m.clips[name].loop ? trigger(name) : selectClip(name);
    },
    setBase(name) {
      if (!loops.includes(name)) throw new Error('Expected a loop');
      return selectClip(name, true);
    },
    setFacing(name) {
      if (!Object.hasOwn(m.facings, name)) throw new Error('Unknown facing ' + name);
      ui.facing.value = name;
      ui.facing.onchange();
    },
    pause() { pause(true); },
    resume() { pause(false); },
    destroy() {
      if (closed) return;
      closed = true;
      observer.disconnect();
      intersection.disconnect();
      document.removeEventListener('visibilitychange', visibility);
      cancelAnimationFrame(raf);
      library.discard(atlas);
      library.leave();
      root.remove();
    },
  };
}

function expectRelative(base) {
  if (typeof base !== 'string' || !base || base.trim() !== base || /^[\\/]/.test(base)
    || /[:?#\\\x00-\x1f]/.test(base)) {
    throw new Error('Expected a relative atlas folder');
  }
}
