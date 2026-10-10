"""The review page for Luminax: the planet large with layer toggles, at the map's sizes beside today's dot,
and what is in it. Run from the repo root after textures.py: python art/planets/luminax/demo.py  (writes demo.html)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from build import HERE, svg  # noqa: E402

PAGE = '''<title>Luminax, Living</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Martian+Mono:wght@400;600&family=Saira:wght@500;700&display=swap" rel="stylesheet">
<style>
/* One dark look, the site's own: a room of warm near-black, ink for text, the storm's blue as the only accent. Layout: the planet
   first and large, the controls under it, then the planet at map sizes beside today's dot, then what is in it. */
:root {
  --room: #121014; --s1: #1b181d; --edge: #2e2a31; --ink: #e9e3d6; --ink2: #b4ad9f; --ink3: #8a8478; --storm: #f0d8a0;
  --display: "Saira", "Arial Narrow", sans-serif; --body: "Atkinson Hyperlegible", system-ui, sans-serif; --mono: "Martian Mono", ui-monospace, monospace;
  color-scheme: dark;
}
body { background: var(--room); color: var(--ink); font: 16px/1.55 var(--body); }
.wrap { max-width: 1080px; margin: 0 auto; padding-inline: 20px; padding-block: 28px 64px; }
.kicker { font: 600 11px/1 var(--mono); letter-spacing: .12em; text-transform: uppercase; color: var(--ink3); margin: 0 0 10px; }
h1 { font: 700 clamp(40px, 7vw, 72px)/0.95 var(--display); letter-spacing: .02em; text-transform: uppercase; margin: 0; text-wrap: balance; }
h2 { font: 700 22px/1.1 var(--display); letter-spacing: .04em; text-transform: uppercase; margin: 0 0 14px; }
p { margin: 0; max-width: 64ch; }
.lede { color: var(--ink2); margin-top: 14px; }
.stage { display: grid; grid-template-columns: minmax(0, 1fr); justify-items: center; margin-top: 18px; }
.stage svg.big { width: min(640px, 100%%); height: auto; display: block; }
.controls { display: flex; flex-wrap: wrap; gap: 8px 10px; justify-content: center; margin-top: 6px; }
.controls label, .controls button { font: 600 11px/1 var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--ink2); border: 1px solid var(--edge); background: var(--s1); padding: 9px 11px; display: inline-flex; gap: 8px; align-items: center; cursor: pointer; }
.controls input { accent-color: var(--storm); margin: 0; }
.controls button:focus-visible, .controls label:focus-within { outline: 2px solid var(--storm); outline-offset: 2px; }
.controls button[aria-pressed="true"] { color: var(--room); background: var(--ink); }
section { margin-top: 56px; }
.sizes { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }
.cell { border: 1px solid var(--edge); background: #0a0a10; padding: 18px; display: grid; justify-items: center; align-content: center; gap: 12px; min-height: 230px; }
.cell .cap { font: 600 11px/1.3 var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--ink3); text-align: center; }
.dot { width: 22px; height: 22px; border-radius: 50%%; background: #e8dcb0; box-shadow: 0 0 0 1px #3a3640; }
.list { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px 28px; }
.list div { border-top: 1px solid var(--edge); padding-top: 12px; min-width: 0; }
.list b { font: 700 15px/1.3 var(--display); letter-spacing: .05em; text-transform: uppercase; display: block; margin-bottom: 6px; }
.list p { color: var(--ink2); font-size: 15px; }
.list q { color: var(--ink); font-style: italic; quotes: none; }
.notes p + p { margin-top: 10px; }
.notes p { color: var(--ink2); }
.hide-prism .lyr-prism, .hide-wind .lyr-wind, .hide-storm .lyr-storm, .hide-lightning .lyr-lightning, .hide-ion .lyr-ion, .hide-sun .lyr-sun, .hide-air .lyr-air { display: none; }
.motion-note { display: none; color: var(--ink3); font-size: 14px; margin-top: 8px; text-align: center; }
@media (prefers-reduced-motion: reduce) { .motion-note { display: block; } }
</style>
<div class="wrap">
  <p class="kicker">Living planet &middot; the light world</p>
  <h1>Luminax</h1>
  <p class="lede">The tidally locked world of twin suns, drawn as an animated SVG from its history. Its ground never turns: one face in eternal day, one in perpetual night. Hot wind streams off the day face and builds into storms over the dark side; pearly flora shimmers with prismatic color; silver solar farms catch both suns; and now and then ION-9 misfires, dragging concentrated sunlight across a blast zone.</p>
  <div class="stage">
    %(BIG)s
    <p class="motion-note">Your system asks for reduced motion, so it starts paused. Press Play to watch it move.</p>
    <div class="controls" role="group" aria-label="Layers and playback">
      <label><input type="checkbox" data-l="prism" checked>Prismatic canopies</label>
      <label><input type="checkbox" data-l="wind" checked>Hot wind</label>
      <label><input type="checkbox" data-l="storm" checked>Dark-side storms</label>
      <label><input type="checkbox" data-l="lightning" checked>Lightning</label>
      <label><input type="checkbox" data-l="ion" checked>ION-9 misfires</label>
      <label><input type="checkbox" data-l="sun" checked>Twin suns and night</label>
      <label><input type="checkbox" data-l="air" checked>Atmosphere</label>
      <button type="button" id="pause" aria-pressed="false">Pause</button>
      <button type="button" id="fast" aria-pressed="false">Speed 8&times;</button>
    </div>
  </div>

  <section>
    <h2>At the map's size</h2>
    <p class="lede" style="margin:0 0 16px">The home page map shows fourteen worlds at once, so each planet is small there. Here is the same planet at the sizes it would be drawn, beside the dot it would replace.</p>
    <div class="sizes">
      <div class="cell"><span class="dot" aria-hidden="true"></span><span class="cap">Today: Luminax on the map</span></div>
      <div class="cell">%(MID)s<span class="cap">Map on a wide screen, 150 px</span></div>
      <div class="cell">%(SMALL)s<span class="cap">Map on a phone, 76 px</span></div>
    </div>
  </section>

  <section>
    <h2>What is in it</h2>
    <div class="list">
      <div><b>Tidal lock, twin suns</b><p><q>Only one face of the world ever faces its suns ... half of the world is rendered in eternal daylight, the other in perpetual night.</q> The ground does not turn. Two suns, white-gold and blue-white, light it from a little apart, so dusk falls in two colored steps and the glassy ground holds two glints.</p></div>
      <div><b>The day face</b><p><q>A dry, sweltering landscape</q> with <q>patchy grasslands and short, scattered vegetation</q>: ochre plains bleached under the glare, sage and straw grass, dry salt flats in the basins.</p></div>
      <div><b>Prismatic oases</b><p><q>Oases of uniquely translucent and alabaster white flora ... pearly and glassy hues</q>, whose <q>prismatic canopies</q> lit the sky <q>in a perpetual rainbow</q>. Pearly patches where soft spectral color comes and goes, and a faintly iridescent rim of air.</p></div>
      <div><b>Silver grids</b><p><q>Massive solar farms so large they could be seen as great shining silver grids from space.</q> Silver ground laid out in fields, catching both suns.</p></div>
      <div><b>Wind and the dark side</b><p>Winds force <q>hot air to rapidly surge from one end of the world to the other</q>, with <q>freakish weather patterns on the dark side</q> that wore it <q>into a featureless, smooth surface dotted with lifeless oceans</q>. Thin hot streaks blow off the day face; a storm deck on the same wind thickens as it crosses into the dusk, with lightning in the night; the plain beneath is smooth, with still dark seas.</p></div>
      <div><b>ION-9 misfires</b><p><q>ION-9 has begun to haphazardly shift the panels of the Solar Cannon, resulting in misfirings toward Luminax's surface</q>, leaving <q>sun-scorched blast zones</q>. Seared ground with fused dark hearts; every so often concentrated sunlight gathers on one and drags across it, burning white-gold and cooling to amber. The Superstructure itself is far off and not drawn: only its light.</p></div>
    </div>
  </section>

  <section class="notes">
    <h2>How it is made</h2>
    <p>Built on the same engine as Zolton, Magmuth and Saiphus: flat maps generated from noise sit behind a lens that bends them onto a globe. Because Luminax is tidally locked, its ground and its light are fixed and baked together; only the weather, the canopies' colors and the misfires move, each on its own clock.</p>
  </section>
</div>
<script>
(function () {
  // Played at film rate: the animations are paused and stepped by hand twenty times a second (as the site's story plates are),
  // which halves the drawing work against the browser's own pace and looks the same for a slow turn and flickering light.
  const svgs = Array.from(document.querySelectorAll('svg'));
  document.querySelectorAll('[data-l]').forEach((box) => box.addEventListener('change', () => document.body.classList.toggle('hide-' + box.dataset.l, !box.checked)));
  let paused = false, speed = 1, t = 0, last = 0, acc = 0;
  const STEP = 1 / 20;
  svgs.forEach((s) => s.pauseAnimations());
  const pauseBtn = document.getElementById('pause'), fastBtn = document.getElementById('fast');
  function frame(now) {
    const dt = last ? Math.min(.25, (now - last) / 1000) : 0;
    last = now;
    if (!paused) {
      acc += dt;
      if (acc >= STEP) {
        t += acc * speed;
        acc = 0;
        svgs.forEach((s) => s.setCurrentTime(t));
      }
    }
    requestAnimationFrame(frame);
  }
  function label() {
    pauseBtn.textContent = paused ? 'Play' : 'Pause';
    pauseBtn.setAttribute('aria-pressed', String(paused));
    fastBtn.setAttribute('aria-pressed', String(speed > 1));
  }
  pauseBtn.addEventListener('click', () => { paused = !paused; label(); });
  fastBtn.addEventListener('click', () => { speed = speed > 1 ? 1 : 8; label(); });
  try { if (matchMedia('(prefers-reduced-motion: reduce)').matches) { paused = true; label(); } } catch (e) {}
  requestAnimationFrame(frame);
})();
</script>
'''

if __name__ == '__main__':
    page = PAGE % {
        'BIG': svg('lb', 'big', 'Luminax: a tidally locked world under twin suns, its day face of plains, pearly oases and silver solar farms, storms over its night side'),
        'MID': svg('lm', 'mid', 'Luminax at 150 pixels', with_stars=False, width=512).replace('<svg class="mid"', '<svg class="mid" width="150" height="150"'),
        'SMALL': svg('ls', 'small', 'Luminax at 76 pixels', with_stars=False, width=512).replace('<svg class="small"', '<svg class="small" width="76" height="76"'),
    }
    open(os.path.join(HERE, 'demo.html'), 'w', encoding='utf-8').write(page)
    print('demo', os.path.getsize(os.path.join(HERE, 'demo.html')) // 1024, 'KB')
